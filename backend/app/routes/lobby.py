"""Squad lobby + "Plan our order" (Phase 6.7). Owner: Person C (planner: Person B).

All need login. Every change answers with the fresh cart view (CartView.lobby holds the lobby's
part), and the frontend polls GET /api/carts/mine as for any cart.

    POST  /api/carts/lobby              start a lobby: a squad with no restaurant yet. Delivery goes
                                        to the HOST's spot for everyone (the lobby screen says so).
    PATCH /api/carts/{code}/prefs       my budget (₹, fees included), veg/non-veg, cravings
    POST  /api/carts/{code}/plan        host: make 1-3 options (AI, or the non-AI fallback)
    POST  /api/carts/{code}/restaurant  host: {restaurant_id} -> "Pick food ourselves" (C2): an open
                                        squad cart, everyone adds their own dishes (budget warnings)
    POST  /api/carts/{code}/plan/use    host: {option} -> checked again (409 deadline_changed if the
                                        restaurant is now 🔴, 409 plan_stale if dishes/budgets fail),
                                        then the lobby becomes an open squad cart, each member's
                                        dishes added and tagged to them

Joining, leaving, deadlines and cancelling work exactly as for any squad (routes/carts.py).
After "Use this" it's a normal cart: members edit their items, then lock -> bill -> pay.
"""
import json
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import Cart, CartItem, CartMember, User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import CartView, ChooseRestaurantRequest, CreateLobbyRequest, PrefsRequest, UsePlanRequest, VoteRequest
from ..services import cart_logic as rules
from ..services import clock, lobby, metrics, squad_chat, squad_planner
from ..services.ai_mediator import BaseMediator, get_mediator
from ..services.cards import make_card
from ..services.errors import api_error
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["squad lobby"])


@router.post("/carts/lobby", response_model=CartView, status_code=201)
def create_lobby(
    body: CreateLobbyRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    deadline = rules.resolve_choice(body, clock.now())  # check it BEFORE discarding anything
    rules.make_room_for_new_cart(session, user, body.replace_current)
    cart = Cart(
        code=rules.new_code(session),
        host_id=user.id,
        mode="group",
        status="lobby",
        delivery_label=body.delivery_label.strip(),
        delivery_spot_id=body.delivery_spot_id,
        delivery_lat=body.delivery_lat,
        delivery_lng=body.delivery_lng,
    )
    session.add(cart)
    session.flush()  # gives the cart its id
    host = CartMember(cart_id=cart.id, user_id=user.id, is_host=True)
    rules.apply_deadline(host, deadline)
    rules.remember_home(host, user, body)
    session.add(host)
    squad_chat.add_event(session, cart, "started", user.id)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.patch("/carts/{code}/prefs", response_model=CartView)
def set_my_prefs(
    code: str,
    body: PrefsRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    problem = lobby.prefs_problem(cart)
    if problem:
        raise problem
    was_ready = lobby.prefs_ready(member)
    before = (member.budget, member.diet, member.cravings)
    member.budget = body.budget
    member.diet = body.diet
    member.cravings = " ".join(body.cravings.split())  # one line, no runs of spaces
    session.add(member)
    # Squad chat: says THAT they're ready or changed something, never what (budgets stay private).
    if not was_ready:
        squad_chat.add_event(session, cart, "ready", user.id)
    elif (member.budget, member.diet, member.cravings) != before:
        squad_chat.add_event(session, cart, "prefs_changed", user.id)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/plan", response_model=CartView)
def plan_our_order(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
    mediator: Optional[BaseMediator] = Depends(get_mediator),
):
    cart = rules.get_cart(session, code)
    me = rules.require_member(session, cart, user)
    now = clock.now()
    group, members = rules.squad_group(session, cart, now)
    problem = lobby.plan_problem(cart, me, members)
    if problem:
        raise problem

    diners, people = lobby.diners_of(members, rules.names_of(session, {m.user_id for m in members}))
    result = squad_planner.plan_order(
        provider,
        mediator,
        diners,
        people,
        cart.host_id,
        cart.delivery_lat,
        cart.delivery_lng,
        group[1] if group else None,
        now,
    )
    signature = rules.squad_signature(cart, members, group)
    stored = rules.stamp_plan(result.stored(), diners, signature)
    stored["asked_by_id"] = me.user_id
    stored["asked_by_name"] = rules.names_of(session, {me.user_id}).get(me.user_id)
    cart.plan_json = json.dumps(stored)
    cart.planned_by = result.planned_by
    if result.options and cart.plan_shown_at is None:  # measurement: the FIRST plan shown
        cart.plan_shown_at = now
    session.add(cart)
    squad_chat.add_event(session, cart, "planned", user.id, detail=squad_chat.plan_detail(len(result.options), result.planned_by))
    session.commit()
    metrics.plan_made(cart, result.stats)
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/plan/vote", response_model=CartView)
def vote_for_option(
    code: str,
    body: VoteRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    """ "I want this": any member marks the option they'd like (one at a time; None = take it back).
    The squad sees who wants what; the host still uses ONE option (one restaurant, one bill)."""
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)
    rules.refresh_lobby_plan(session, cart, provider)  # vote on the options as they are now
    problem = lobby.vote_problem(cart, body.option)
    if problem:
        raise problem
    lobby.set_vote(cart, user.id, body.option)
    session.add(cart)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/plan/use", response_model=CartView)
def use_plan(
    code: str,
    body: UsePlanRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    me = rules.require_member(session, cart, user)
    rules.refresh_lobby_plan(session, cart, provider)  # C1: the options as they are for the squad NOW
    problem = lobby.use_plan_problem(cart, me, body.option)
    if problem:
        raise problem

    option = lobby.stored_plan(cart)["options"][body.option]
    restaurant = provider.get_restaurant(option["restaurant"]["id"], cart.delivery_lat, cart.delivery_lng)
    if restaurant is None:
        raise api_error(404, "restaurant_gone", "That restaurant isn't available any more. Plan the order again.")

    # Check the option again. Time has passed since planning, or someone changed their deadline:
    # the restaurant must still be open and 🟢/🟠 for the squad deadline (the same rule as planning).
    now = clock.now()
    group, members = rules.squad_group(session, cart, now)
    card = make_card(restaurant, cart.delivery_lat, cart.delivery_lng, now, group[1] if group else None)
    if not squad_planner.makes_deadline(card):
        raise api_error(409, "deadline_changed", "Deadline changed — plan again")
    # Dishes may have sold out, or someone changed their budget or left.
    diners, people = lobby.diners_of(members, rules.names_of(session, {m.user_id for m in members}))
    checked, problems = squad_planner.recheck_option(provider, option, diners, people, cart.host_id)
    if checked is None:
        raise api_error(409, "plan_stale", f"This option doesn't work any more ({problems[0]}). Plan the order again.")

    cart.restaurant_id = restaurant.id
    cart.restaurant_name = restaurant.name
    cart.status = "open"  # a normal squad cart from here on
    for person in checked["people"]:
        for dish in person["dishes"]:  # prices from the menu as it is now (recheck read it)
            session.add(
                CartItem(
                    cart_id=cart.id,
                    menu_item_id=dish["menu_item_id"],
                    name=dish["name"],
                    price=dish["price"],
                    is_veg=dish["is_veg"],
                    quantity=dish["qty"],
                    added_by=person["user_id"],  # tagged to them: they can change or remove it
                )
            )
    session.add(cart)
    squad_chat.add_event(session, cart, "plan_used", user.id, detail=restaurant.name)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/restaurant", response_model=CartView)
def choose_restaurant(
    code: str,
    body: ChooseRestaurantRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    """C2, "Pick food ourselves": the host chose a restaurant on the normal menu page. The lobby
    becomes an open squad cart with no dishes yet; everyone adds their own, as in any squad cart.
    Each person's lobby budget stays private and only warns them (CartView.budget_note)."""
    cart = rules.get_cart(session, code)
    me = rules.require_member(session, cart, user)
    if not me.is_host:
        raise api_error(403, "not_host", "Only the host can choose the restaurant.")
    if cart.status != "lobby":
        raise api_error(409, "not_lobby", "This squad has already picked a restaurant.")
    restaurant = provider.get_restaurant(body.restaurant_id, cart.delivery_lat, cart.delivery_lng)
    if restaurant is None:
        raise api_error(404, "restaurant_not_found", "We couldn't find that restaurant.")
    now = clock.now()
    group, _ = rules.squad_group(session, cart, now)
    card = make_card(restaurant, cart.delivery_lat, cart.delivery_lng, now, group[1] if group else None)
    if not card.is_open:
        raise api_error(409, "restaurant_closed", rules.closed_message(card))

    cart.restaurant_id = restaurant.id
    cart.restaurant_name = restaurant.name
    cart.status = "open"
    session.add(cart)
    squad_chat.add_event(session, cart, "restaurant_chosen", user.id, detail=restaurant.name)
    session.commit()
    return rules.build_view(session, cart, user, provider)
