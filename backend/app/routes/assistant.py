"""Apka AI (C3): a chat that finds out what you want, then offers carts within your budget.

    POST /api/assistant/chat   {messages, brief} -> {reply, brief, ready, by_ai, note}
                               one AI call per message (or the rules in services/apka_ai.py)
    POST /api/assistant/carts  {brief, delivery_lat/lng, exclude} -> 1-3 checked carts for ONE person
                               (the "Plan our order" planner; exclude = "Show other carts")
    POST /api/assistant/use    {brief, restaurant_id, dishes, delivery...} -> checked again, then a
                               normal solo cart (409 already_in_cart like any new cart)

A squad brief doesn't come here for carts: the page starts a squad lobby with the existing lobby
API (the person's brief becomes their preferences), and the lobby plans for everyone.
Nothing here orders or pays: the person locks and confirms on the normal cart screens.
"""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import Cart, CartItem, CartMember, User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import (
    AssistantBrief,
    AssistantCarts,
    AssistantCartsRequest,
    AssistantUseRequest,
    CartView,
    ChatReply,
    ChatRequest,
    Deadline,
    PlanOption,
)
from ..services import apka_ai, clock, metrics, squad_planner, time_filter
from ..services import cart_logic as rules
from ..services.ai_mediator import BaseMediator, ChatTurn, get_mediator
from ..services.cards import make_card
from ..services.errors import api_error
from ..services.squad_planner import Candidate, Diner, Idea, MediatorError
from .auth import get_current_user

router = APIRouter(prefix="/api/assistant", tags=["apka-ai"])


@router.post("/chat", response_model=ChatReply)
def chat(
    body: ChatRequest,
    user: User = Depends(get_current_user),
    mediator: Optional[BaseMediator] = Depends(get_mediator),
):
    messages = [{"role": m.role, "text": m.text[: apka_ai.MAX_TEXT]} for m in body.messages][-apka_ai.MAX_MESSAGES :]
    last = next((m["text"] for m in reversed(messages) if m["role"] == "user"), "")
    known = apka_ai.clean_brief(body.brief)
    if not last.strip():  # the page opening the chat: the greeting + the first question (said once)
        return ChatReply(reply=apka_ai.rules_reply(known), brief=known, ready=False, by_ai=False, lang=body.lang or "en")

    note = None
    if mediator is None:
        note = "No AI key is set, so I'm answering with simple rules."
    elif not apka_ai.ai_turn_allowed(user.id):
        note = "You've sent a lot of messages this hour, so I'm answering with simple rules for now."
    else:
        try:
            turn = mediator.chat(messages, known.model_dump())
            typed = apka_ai.typed_numbers(messages, known)
            # The AI's budget/time only if the user typed those numbers (no AI money maths).
            brief = apka_ai.clean_brief(apka_ai.keep_typed_numbers(brief_from(turn, known), known, typed))
            metrics.log.info(
                "assistant chat by=ai model=%s tokens_in=%s tokens_out=%s",
                mediator.model,
                mediator.input_tokens,
                mediator.output_tokens,
            )
            lang = apka_ai.pick_lang(last, body.lang, turn.lang)
            # The AI acknowledges in the user's style; the APP asks the one next question (or says
            # "ready") in their language, so nothing answered is asked again.
            ack = apka_ai.clean_ack(turn.reply, typed, lang)
            reply = apka_ai.turn_reply(brief, lang, ack=ack, sorry=brief == known)
            return ChatReply(reply=reply, brief=brief, ready=apka_ai.missing(brief) is None, by_ai=True, lang=lang)
        except MediatorError as error:
            note = f"The AI couldn't answer ({error}), so I'm using simple rules."

    lang = apka_ai.pick_lang(last, body.lang)
    brief = apka_ai.rules_turn(last, known)
    return ChatReply(
        reply=apka_ai.turn_reply(brief, lang, sorry=brief == known),
        brief=brief,
        ready=apka_ai.missing(brief) is None,
        by_ai=False,
        note=note,
        lang=lang,
    )


def brief_from(turn: ChatTurn, known: AssistantBrief) -> AssistantBrief:
    """The AI's fields over what we knew (a field it leaves out keeps its old value)."""
    data = known.model_dump()
    for field in ("veg", "mood", "food", "budget", "by", "no_deadline"):
        value = getattr(turn, field)
        if value is not None:
            data[field] = value
    if turn.who in ("me", "squad"):
        data["who"] = turn.who
    return AssistantBrief(**data)


def brief_deadline(brief: AssistantBrief) -> Optional[Deadline]:
    """The person's own time from the chat; None = no rush."""
    return time_filter.custom_deadline(brief.by, clock.now()) if brief.by else None


def diner_for(user: User, brief: AssistantBrief) -> Diner:
    return Diner(
        ref="m1",
        user_id=user.id,
        name=user.name,
        budget=brief.budget,
        veg=bool(brief.veg),
        cravings=apka_ai.cravings_of(brief),
    )


def require_complete(brief: AssistantBrief) -> AssistantBrief:
    brief = apka_ai.clean_brief(brief)
    if apka_ai.missing(brief) is not None or brief.who != "me":
        raise api_error(422, "brief_incomplete", "Tell Apka AI what you'd like, your budget and your time first.")
    return brief


@router.post("/carts", response_model=AssistantCarts)
def carts(
    body: AssistantCartsRequest,
    user: User = Depends(get_current_user),
    provider: DataProvider = Depends(get_provider),
    mediator: Optional[BaseMediator] = Depends(get_mediator),
):
    brief = require_complete(body.brief)
    now = clock.now()
    deadline = brief_deadline(brief)
    result = squad_planner.plan_order(
        provider,
        mediator,
        [diner_for(user, brief)],
        [(user.id, user.name)],
        user.id,
        body.delivery_lat,
        body.delivery_lng,
        deadline,
        now,
        exclude_ids=set(body.exclude),
    )
    metrics.log.info("assistant carts %s", " ".join(f"{k}={v}" for k, v in result.stats.items()))
    options = []
    for option in result.options:
        shown = PlanOption(**option)
        for line in shown.people:
            line.is_me, line.my_budget = True, brief.budget
        if shown.why == squad_planner.FALLBACK_WHY:  # worded for a squad ("Each person's...")
            shown.why = apka_ai.SOLO_FALLBACK_WHY
        options.append(shown)
    message = result.message
    if not options and body.exclude and message:
        message = "No other carts fit right now. Try another mood, a higher budget or a later time."
    return AssistantCarts(
        planned_by=result.planned_by,
        note=result.note,
        message=message.replace("the squad's deadline", "your time") if message else None,
        deadline_label=f"By {deadline.due_label} · {deadline.message}" if deadline else None,
        options=options,
    )


@router.post("/use", response_model=CartView, status_code=201)
def use_cart(
    body: AssistantUseRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    """Check the chosen cart again NOW (open, makes the time, dishes on the menu and in stock, veg,
    total within budget), then make it a normal solo cart. The budget is kept on the member, so the
    cart warns privately if they add more than it allows (C2)."""
    brief = require_complete(body.brief)
    now = clock.now()
    deadline = brief_deadline(brief)
    restaurant = provider.get_restaurant(body.restaurant_id, body.delivery_lat, body.delivery_lng)
    if restaurant is None:
        raise api_error(404, "restaurant_not_found", "That restaurant isn't available any more. Ask for other carts.")
    card = make_card(restaurant, body.delivery_lat, body.delivery_lng, now, deadline)
    if not squad_planner.makes_deadline(card):
        raise api_error(409, "deadline_changed", "This place can't make your time any more. Ask for other carts.")
    diner = diner_for(user, brief)
    idea = Idea(restaurant_id=restaurant.id, dishes={"m1": [(d.menu_item_id, d.qty) for d in body.dishes]}, why="")
    candidate = Candidate(card=card, menu=provider.get_menu(restaurant.id))
    checked, problems = squad_planner.check_option(idea, {restaurant.id: candidate}, [diner], [(user.id, user.name)], user.id)
    if checked is None:
        raise api_error(409, "plan_stale", f"This cart doesn't work any more ({problems[0]}). Ask for other carts.")

    rules.make_room_for_new_cart(session, user, body.replace_current)  # 409 already_in_cart, as for any cart
    cart = Cart(
        code=rules.new_code(session),
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        host_id=user.id,
        mode="solo",
        delivery_label=body.delivery_label.strip(),
        delivery_spot_id=body.delivery_spot_id,
        delivery_lat=body.delivery_lat,
        delivery_lng=body.delivery_lng,
    )
    session.add(cart)
    session.flush()
    me = CartMember(
        cart_id=cart.id,
        user_id=user.id,
        is_host=True,
        budget=brief.budget,
        diet="veg" if brief.veg else "nonveg",
        cravings=apka_ai.cravings_of(brief),
    )
    rules.apply_deadline(me, deadline)
    session.add(me)
    for dish in checked["people"][0]["dishes"]:  # prices from the menu as it is now
        session.add(
            CartItem(
                cart_id=cart.id,
                menu_item_id=dish["menu_item_id"],
                name=dish["name"],
                price=dish["price"],
                is_veg=dish["is_veg"],
                quantity=dish["qty"],
                added_by=user.id,
            )
        )
    session.commit()
    return rules.build_view(session, cart, user, provider)
