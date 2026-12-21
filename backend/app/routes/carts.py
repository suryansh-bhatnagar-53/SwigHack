"""Solo + group cart routes (Phase 4; Phase 5 adds the bill and manual pay). Owner: Person C.

All need login. Every change answers with the fresh cart view, and the frontend also polls
GET /api/carts/mine every 2.5 s, so everyone in the squad sees changes within seconds.

    POST   /api/carts                          start a cart at one restaurant (solo; becomes a group when someone joins)
    GET    /api/carts/mine                     my lobby/open/locked cart (or null) + my squad's order on its way
    GET    /api/carts/{code}                   the cart view (members only)
    GET    /api/carts/{code}/preview           what the join screen shows
    POST   /api/carts/{code}/join              {need_by..., replace_current}
    POST   /api/carts/{code}/leave
    PATCH  /api/carts/{code}/me                my "need by" deadline
    PATCH  /api/carts/{code}/delivery          host, lobby or open cart: the squad's delivery spot
    POST   /api/carts/{code}/items             add an item (tagged with who added it)
    PATCH  /api/carts/{code}/items/{item_id}   quantity, shared on/off, who splits it (adder only)
    DELETE /api/carts/{code}/items/{item_id}   (adder only)
    POST   /api/carts/{code}/lock | /unlock | /cancel      host only (locking freezes the bill)
    POST   /api/carts/{code}/paid                          member: "I've paid" my share to the host
    POST   /api/carts/{code}/members/{user_id}/received    host: {received: true|false} (false = undo)
    (placing the order: routes/orders.py; posting in the squad chat: routes/squad_chat.py)

Squad chat (21 Dec): /mine?chat=CODE&after=ID also carries my squad's chat (new lines only), and the
routes below write the app's lines ("Riya joined", "Arjun locked the cart"; services/squad_chat.py).

The bill is part of the cart view (CartView.bill): a live estimate while open, frozen once locked.

The rules are in services/cart_logic.py. In short: only the host locks, unlocks, cancels and
orders; everyone (host included) changes only their OWN items; nothing changes on a locked cart.

Leaving (decided 17 Dec): deletes the member's row and items and removes them from every shared
item's split. Blocked (409) once the cart is locked or the member has marked paid; the host can't
leave (they cancel instead). Being in another cart when starting/joining one: 409 "already_in_cart",
unless the request says replace_current=true (the user confirmed "Discard it and join?").
"""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import Cart, CartItem, CartMember, User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import (
    SetDeliveryRequest,
    AddItemRequest,
    CartPreview,
    CartView,
    CreateCartRequest,
    JoinCartRequest,
    MarkReceived,
    MyCart,
    NeedByChoice,
    UpdateItemRequest,
)
from ..services import cart_logic as rules
from ..services import clock, metrics, order_logic, squad_chat
from ..services.errors import api_error
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["carts"])


@router.post("/carts", response_model=CartView, status_code=201)
def create_cart(
    body: CreateCartRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    restaurant = provider.get_restaurant(body.restaurant_id, body.delivery_lat, body.delivery_lng)
    if restaurant is None:
        raise api_error(404, "restaurant_not_found", "We couldn't find that restaurant.")
    deadline = rules.resolve_choice(body, clock.now())  # check it BEFORE discarding anything
    rules.make_room_for_new_cart(session, user, body.replace_current)

    cart = Cart(
        code=rules.new_code(session),
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        host_id=user.id,
        mode=body.mode,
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
    squad_chat.add_event(session, cart, "started", user.id)  # "Start Group Order" only (solo carts: no chat)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.get("/carts/mine", response_model=MyCart)
def my_cart(
    chat: Optional[str] = None,
    after: int = 0,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    """chat + after: the squad chat the page already has and its newest line's id (only newer
    lines come back). Without them, the chat's newest lines."""
    current = rules.active_membership(session, user)
    view = rules.build_view(session, current[0], user, provider) if current else None
    now = clock.now()
    chat_cart = squad_chat.my_chat_cart(session, user, current[0] if current else None, now)
    return MyCart(
        cart=view,
        live_order=order_logic.live_order(session, user, now),  # Phase 6: "🛵 Order on the way"
        chat=squad_chat.chat_view(session, chat_cart, user, chat, after, now) if chat_cart else None,
    )


@router.get("/carts/{code}", response_model=CartView)
def get_cart(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)
    return rules.build_view(session, cart, user, provider)


@router.get("/carts/{code}/preview", response_model=CartPreview)
def preview_cart(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    return rules.build_preview(session, rules.get_cart(session, code), user, provider)


@router.post("/carts/{code}/join", response_model=CartView)
def join_cart(
    code: str,
    body: JoinCartRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    if rules.find_member(session, cart, user):  # already in: joining twice is harmless
        return rules.build_view(session, cart, user, provider)
    if cart.status == "locked":
        raise api_error(409, "cart_locked", "The host has locked this cart, so nobody new can join.")
    if cart.status not in ("open", "lobby"):  # a lobby (Phase 6.7) is joined the same way
        raise api_error(409, "cart_closed", "This squad has closed (ordered or cancelled).")
    deadline = rules.resolve_choice(body, clock.now())
    rules.make_room_for_new_cart(session, user, body.replace_current)

    member = CartMember(cart_id=cart.id, user_id=user.id)
    rules.apply_deadline(member, deadline)
    rules.remember_home(member, user, body)
    cart.mode = "group"  # a second person makes it a group order
    session.add(member)
    session.add(cart)
    squad_chat.add_event(session, cart, "joined", user.id)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/leave")
def leave_cart(code: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    problem = rules.leave_problem(cart, member)
    if problem:
        raise problem
    rules.remove_member(session, cart, member)
    session.commit()
    return {"left": True}


@router.patch("/carts/{code}/me", response_model=CartView)
def set_my_deadline(
    code: str,
    body: NeedByChoice,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    rules.require_deadline_editable(cart)
    rules.apply_deadline(member, rules.resolve_choice(body, clock.now()))
    rules.remember_home(member, user, body)
    session.add(member)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.patch("/carts/{code}/delivery", response_model=CartView)
def set_squad_delivery(
    code: str,
    body: SetDeliveryRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    """Host: move the squad's delivery spot (lobby or open cart). Badges, the planner, "Use this"
    and the order all read the cart's spot, so they follow it on the next request."""
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    problem = rules.delivery_problem(cart, member)
    if problem:
        raise problem
    rules.set_delivery(cart, body)
    session.add(cart)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/items", response_model=CartView, status_code=201)
def add_item(
    code: str,
    body: AddItemRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)
    rules.require_open(cart)
    menu_item = next((m for m in provider.get_menu(cart.restaurant_id) if m.id == body.menu_item_id), None)
    if menu_item is None:
        raise api_error(404, "menu_item_not_found", "That dish isn't on this restaurant's menu.")
    if not menu_item.in_stock:
        raise api_error(409, "sold_out", f"{menu_item.name} is sold out right now.")

    # Pressing ADD again on a dish you already have (not shared) just adds one more.
    mine = next(
        (i for i in rules.items_of(session, cart) if i.added_by == user.id and i.menu_item_id == menu_item.id and not i.is_shared),
        None,
    )
    if mine:
        mine.quantity = min(20, mine.quantity + body.quantity)
        session.add(mine)
    else:
        session.add(
            CartItem(
                cart_id=cart.id,
                menu_item_id=menu_item.id,
                name=menu_item.name,
                price=menu_item.price,
                is_veg=menu_item.is_veg,
                quantity=body.quantity,
                added_by=user.id,
            )
        )
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.patch("/carts/{code}/items/{item_id}", response_model=CartView)
def update_item(
    code: str,
    item_id: int,
    body: UpdateItemRequest,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)
    rules.require_open(cart)
    item = rules.get_item(session, cart, item_id)
    rules.require_own_item(item, user)  # only the adder changes quantity or who splits it

    if body.quantity is not None:
        item.quantity = body.quantity
    if body.is_shared is False:
        rules.set_sharing(session, cart, item, shared=False, shared_with=None)
    elif body.is_shared or body.shared_with is not None:
        rules.set_sharing(session, cart, item, shared=True, shared_with=body.shared_with)

    session.add(item)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.delete("/carts/{code}/items/{item_id}", response_model=CartView)
def delete_item(
    code: str,
    item_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    rules.require_member(session, cart, user)
    rules.require_open(cart)
    item = rules.get_item(session, cart, item_id)
    rules.require_own_item(item, user)
    rules.delete_item(session, item)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/lock", response_model=CartView)
def lock_cart(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    card, _, _ = rules.squad_card(session, cart, provider, clock.now())
    problem = rules.lock_problem(cart, member, rules.items_of(session, cart), card)
    if problem:
        raise problem
    cart.status = "locked"
    rules.freeze_bill(session, cart)  # members now pay against this exact bill
    if cart.first_locked_at is None:  # Phase 6.7 measurement: "Planned in Xm Ys"
        cart.first_locked_at = clock.now()
        metrics.planning_finished(cart)
    session.add(cart)
    squad_chat.add_event(session, cart, "locked", user.id)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/unlock", response_model=CartView)
def unlock_cart(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    problem = rules.unlock_problem(cart, member)
    if problem:
        raise problem
    cart.status = "open"
    session.add(cart)
    squad_chat.add_event(session, cart, "unlocked", user.id)
    session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/cancel")
def cancel_cart(code: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    problem = rules.cancel_problem(session, cart, member)
    if problem:
        raise problem
    cart.status = "cancelled"
    session.add(cart)
    session.commit()
    return {"cancelled": True}


# --- Manual pay (Phase 5): money moves OUTSIDE the app (e.g. the member's own UPI app). ---
# We only record who says they paid and whom the host has ticked off. No real payments.


@router.post("/carts/{code}/paid", response_model=CartView)
def mark_paid(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    pays = rules.share_of(session, cart, user.id)
    problem = rules.mark_paid_problem(cart, member, pays)
    if problem:
        raise problem
    if member.pay_status == "pending":  # tapping twice, or after "Received", changes nothing
        member.pay_status = "marked_paid"
        member.marked_share = pays
        session.add(member)
        # Seen only by the host and this member (squad_chat.PAY_EVENTS); never the amount.
        squad_chat.add_event(session, cart, "marked_paid", user.id, about_id=user.id)
        session.commit()
    return rules.build_view(session, cart, user, provider)


@router.post("/carts/{code}/members/{user_id}/received", response_model=CartView)
def mark_received(
    code: str,
    user_id: int,
    body: MarkReceived,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    me = rules.require_member(session, cart, user)
    target = next((m for m in rules.members_of(session, cart) if m.user_id == user_id), None)
    pays = rules.share_of(session, cart, user_id)
    problem = rules.received_problem(cart, me, target, pays, body.received)
    if problem:
        raise problem
    before = target.pay_status
    if body.received:
        target.pay_status = "received"  # the host can tick this even before the member taps "I've paid"
        target.marked_share = pays
    else:  # Undo: back to "not paid yet"
        target.pay_status = "pending"
        target.marked_share = None
    session.add(target)
    if target.pay_status != before:  # ticking twice isn't news; seen only by the host and this member
        squad_chat.add_event(session, cart, "received" if body.received else "received_undone", user.id, about_id=user_id)
    session.commit()
    return rules.build_view(session, cart, user, provider)
