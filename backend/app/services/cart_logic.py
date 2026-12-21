"""Cart rules, the bill + manual pay, and the cart view (Phases 4-5). Used by routes/carts.py,
routes/orders.py and routes/discovery.py. Owner: Person C.

The rules live here, on the server. The UI only hides buttons; someone using the browser's
dev tools still can't lock another person's cart or edit another person's items.
Each "..._problem()" function returns the error to raise (or None if allowed). The cart view
uses the SAME functions to explain greyed-out buttons, so the UI and the server always agree.

Life of a cart:   open --(host locks)--> locked --(host places the order, Phase 6)--> ordered
                    ^----(host unlocks)----/          (or the host cancels it: cancelled)
Phase 6.7 adds a step before "open": a LOBBY (no restaurant yet). Members join, fill in their
preferences, the host plans the order, and "Use this" turns the lobby into an open cart.
A user is in at most ONE active (lobby, open or locked) cart at a time. A solo cart is a squad of
one; it becomes a group order when someone joins with its code.

The bill (Phase 5): while the cart is open everyone sees a live estimate. Locking FREEZES it:
members then pay the host their share (outside the app) and tap "I've paid"; the host ticks
"Received". If the host unlocks, changes happen, and the next lock gives someone a different
share, that person's paid/received mark is reset and they're told why.
"""
import json
import secrets
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from .. import config
from ..models import Cart, CartItem, CartMember, SharedItemMember, User
from ..providers.base import DataProvider
from ..schemas import (
    Bill,
    BillLine,
    BillShare,
    CartItemView,
    CartMemberView,
    CartPreview,
    CartView,
    Deadline,
    DeadlineOwner,
    DeliveryHint,
    MyCartRights,
    NeedByChoice,
    RestaurantCard,
    SetDeliveryRequest,
)
from . import campus, clock, demo_users, lobby, squad_chat, squad_planner, time_filter
from .bill_split import BillMaths, Dish, split_bill, to_paise
from .cards import make_card
from .errors import api_error

ACTIVE = ("lobby", "open", "locked")
PAID = ("marked_paid", "received")
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I: easy to read out to a friend


def new_code(session: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(6))
        if session.exec(select(Cart).where(Cart.code == code)).first() is None:
            return code


# --- Finding things ---------------------------------------------------------------


def get_cart(session: Session, code: str) -> Cart:
    cart = session.exec(select(Cart).where(Cart.code == code.strip().upper())).first()
    if cart is None:
        raise api_error(404, "cart_not_found", "We couldn't find a squad with that code. Check it and try again.")
    return cart


def members_of(session: Session, cart: Cart) -> list[CartMember]:
    """Host first, then in the order people joined (so ties in the group deadline go to the host)."""
    query = (
        select(CartMember)
        .where(CartMember.cart_id == cart.id)
        .order_by(col(CartMember.is_host).desc(), col(CartMember.joined_at), col(CartMember.id))
    )
    return list(session.exec(query).all())


def items_of(session: Session, cart: Cart) -> list[CartItem]:
    query = select(CartItem).where(CartItem.cart_id == cart.id).order_by(col(CartItem.created_at), col(CartItem.id))
    return list(session.exec(query).all())


def find_member(session: Session, cart: Cart, user: User) -> Optional[CartMember]:
    query = select(CartMember).where(CartMember.cart_id == cart.id, CartMember.user_id == user.id)
    return session.exec(query).first()


def get_item(session: Session, cart: Cart, item_id: int) -> CartItem:
    item = session.get(CartItem, item_id)
    if item is None or item.cart_id != cart.id:
        raise api_error(404, "item_not_found", "That item isn't in this cart any more.")
    return item


def active_membership(session: Session, user: User) -> Optional[tuple[Cart, CartMember]]:
    """The user's one open or locked cart (and their row in it), if any."""
    query = (
        select(Cart, CartMember)
        .join(CartMember, col(CartMember.cart_id) == col(Cart.id))
        .where(CartMember.user_id == user.id, col(Cart.status).in_(ACTIVE))
    )
    row = session.exec(query).first()
    return (row[0], row[1]) if row else None


# --- Rules: each returns the error to raise, or None if allowed --------------------


def require_member(session: Session, cart: Cart, user: User) -> CartMember:
    member = find_member(session, cart, user)
    if member is None:
        raise api_error(403, "not_member", "You're not in this squad.")
    return member


def require_host(member: CartMember) -> None:
    if not member.is_host:
        raise api_error(403, "not_host", "Only the host can do this.")


def edit_problem(cart: Cart) -> Optional[HTTPException]:
    """Items can only change while the cart is open."""
    if cart.status == "lobby":
        return api_error(409, "no_restaurant_yet", "This squad hasn't picked a restaurant yet: plan the order first.")
    if cart.status == "locked":
        return api_error(409, "cart_locked", "The host has locked the cart, so nothing can change. Ask them to unlock it.")
    if cart.status != "open":
        return api_error(409, "cart_closed", "This cart is closed (it was ordered or cancelled).")
    return None


def require_open(cart: Cart) -> None:
    problem = edit_problem(cart)
    if problem:
        raise problem


def require_deadline_editable(cart: Cart) -> None:
    """A member's "need by" can change in a lobby too (the planner races the squad deadline)."""
    if cart.status != "lobby":
        require_open(cart)


def require_own_item(item: CartItem, user: User) -> None:
    if item.added_by != user.id:
        raise api_error(403, "not_your_item", "Only the person who added this item can change it.")


def has_paid(member: CartMember) -> bool:
    """Marked paid/received now, OR paid before the bill changed (their mark was reset, but the
    host still has their money). Either way, they can't just leave and the cart can't be cancelled."""
    return member.pay_status in PAID or member.marked_share is not None


def leave_problem(cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if member.is_host:
        return api_error(409, "host_cannot_leave", "You're the host, so you can't leave. Cancel the cart instead.")
    if cart.status == "locked":
        return api_error(409, "cart_locked", "The host has locked the cart, so you can't leave now.")
    if has_paid(member):
        return api_error(409, "already_paid", "You've already paid the host, so you can't leave.")
    if cart.status not in ("open", "lobby"):
        return api_error(409, "cart_closed", "This cart is closed.")
    return None


def cancel_problem(session: Session, cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can cancel the cart.")
    if cart.status not in ACTIVE:
        return api_error(409, "cart_closed", "This cart is already closed.")
    if any(has_paid(m) for m in members_of(session, cart)):
        return api_error(409, "already_paid", "Someone has already paid, so the cart can't be cancelled.")
    return None


def closed_message(card: RestaurantCard) -> str:
    if card.opens_at_label is None:  # Swiggy data: we know "closed", not when it opens
        return f"{card.name} is closed now."
    return f"{card.name} is closed now (opens {card.opens_at_label})."


def lock_problem(cart: Cart, member: CartMember, items: list[CartItem], card: RestaurantCard) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can lock the cart.")
    if cart.status != "open":
        return api_error(409, "cart_not_open", "The cart isn't open.")
    if not items:
        return api_error(409, "empty_cart", "Add at least one item first.")
    if not card.is_open:  # a 🔴 deadline only warns; a closed restaurant really can't take the order
        return api_error(409, "restaurant_closed", closed_message(card))
    return None


def unlock_problem(cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can unlock the cart.")
    if cart.status != "locked":
        return api_error(409, "cart_not_locked", "The cart isn't locked.")
    return None


def order_problem(
    cart: Cart, member: CartMember, card: RestaurantCard, bill: Optional[Bill], place_anyway: bool
) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can place the order.")
    if cart.status != "locked":
        return api_error(409, "cart_not_locked", "Lock the cart first, so nobody changes it while you order.")
    if not card.is_open:
        return api_error(409, "restaurant_closed", closed_message(card))
    if bill and not bill.everyone_settled and not place_anyway:
        unpaid = ", ".join(f"{s.name} (₹{s.pays})" for s in bill.shares if not s.settled)
        return api_error(
            409, "not_everyone_paid", f"Not received yet: {unpaid}. Collect it first, or place the order anyway."
        )
    return None


# --- Changing things ----------------------------------------------------------------


def delete_item(session: Session, item: CartItem) -> None:
    for share in session.exec(select(SharedItemMember).where(SharedItemMember.cart_item_id == item.id)).all():
        session.delete(share)
    session.delete(item)


def set_sharing(session: Session, cart: Cart, item: CartItem, shared: bool, shared_with: Optional[list[int]]) -> None:
    """Who splits an item. shared=False: nobody (the adder pays it all).
    shared=True: the people in `shared_with` (everyone in the squad if not given), plus the
    adder, who always pays their part. The caller has already checked the user IS the adder."""
    for share in session.exec(select(SharedItemMember).where(SharedItemMember.cart_item_id == item.id)).all():
        session.delete(share)
    session.flush()  # old rows go first, so re-adding the same person doesn't clash
    if not shared:
        item.is_shared = False
        return
    member_ids = {m.user_id for m in members_of(session, cart)}
    wanted = set(shared_with) if shared_with is not None else set(member_ids)
    if not wanted <= member_ids:
        raise api_error(422, "not_a_member", "You can only split an item with people in this squad.")
    wanted.add(item.added_by)
    for user_id in wanted:
        session.add(SharedItemMember(cart_item_id=item.id, user_id=user_id))
    item.is_shared = True


def remove_member(session: Session, cart: Cart, member: CartMember) -> None:
    """Leaving: the member drops out of EVERY shared item's split, and their own items go."""
    items = items_of(session, cart)
    item_ids = [item.id for item in items]
    shares = session.exec(select(SharedItemMember).where(col(SharedItemMember.cart_item_id).in_(item_ids))).all()
    for share in shares:
        if share.user_id == member.user_id:
            session.delete(share)
    for item in items:
        if item.added_by == member.user_id:
            delete_item(session, item)
    session.delete(member)  # no member row = no more reading or posting in the squad chat
    # Here, not in the leave route, so leaving by switching squads ("Discard it and join?") says it too.
    squad_chat.add_event(session, cart, "left", member.user_id)


def already_in_cart_error(session: Session, cart: Cart, member: CartMember) -> HTTPException:
    """409 with what the "Discard it and join?" dialog needs to ask the right question."""
    host = session.get(User, cart.host_id)
    blocked = cancel_problem(session, cart, member) if member.is_host else leave_problem(cart, member)
    is_lobby = cart.status == "lobby"
    message = (
        f"You're already planning an order with {host.name if host else 'a'}'s squad."
        if is_lobby
        else f"You already have a cart from {cart.restaurant_name}."
    )
    return api_error(
        409,
        "already_in_cart",
        message,
        current={
            "code": cart.code,
            "restaurant_name": cart.restaurant_name,
            "is_lobby": is_lobby,
            "is_host": member.is_host,
            "host_name": host.name if host else "",
            "other_members": len(members_of(session, cart)) - 1,
            "can_switch": blocked is None,
            "blocked_reason": blocked.detail["message"] if blocked else None,
        },
    )


def make_room_for_new_cart(session: Session, user: User, replace_current: bool) -> None:
    """Before starting or joining a cart: the user may be in only one active cart.

    Without replace_current -> 409 "already_in_cart" (the UI asks "Discard it and join?").
    With it -> the host's current cart is cancelled (discarded), or a member leaves their squad,
    if the usual rules allow it; otherwise 409 "cannot_switch" with the reason.
    """
    current = active_membership(session, user)
    if current is None:
        return
    cart, member = current
    if not replace_current:
        raise already_in_cart_error(session, cart, member)
    problem = cancel_problem(session, cart, member) if member.is_host else leave_problem(cart, member)
    if problem:
        raise api_error(409, "cannot_switch", problem.detail["message"])
    if member.is_host:
        cart.status = "cancelled"
        session.add(cart)
    else:
        remove_member(session, cart, member)


# --- The squad's delivery spot ---------------------------------------------------------
# One spot for the whole squad (the food arrives once). Default: the host's location when the
# squad started. The host may change it in the lobby or on the open cart, e.g. to Main Gate when
# the squad lives in different hostels. Each member keeps their own deadline.

SHARED_SPOT_ID = "main-gate"  # campus.json: the spot everyone can walk to


def delivery_problem(cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can change where the squad's food goes.")
    if cart.status == "locked":
        return api_error(409, "cart_locked", "The cart is locked. Unlock it to change the delivery spot.")
    if cart.status not in ("lobby", "open"):
        return api_error(409, "cart_closed", "This cart is closed (it was ordered or cancelled).")
    return None


def set_delivery(cart: Cart, body: SetDeliveryRequest) -> None:
    """Move the squad's delivery spot. A campus spot id uses the spot's own name and position."""
    if body.delivery_spot_id:
        spot = campus.find_spot(body.delivery_spot_id)
        if spot is None:
            raise api_error(422, "bad_spot", "That campus spot doesn't exist.")
        cart.delivery_label, cart.delivery_spot_id = spot.name, spot.id
        cart.delivery_lat, cart.delivery_lng = spot.lat, spot.lng
    else:
        cart.delivery_label, cart.delivery_spot_id = body.delivery_label.strip(), None
        cart.delivery_lat, cart.delivery_lng = body.delivery_lat, body.delivery_lng
    cart.updated_at = clock.now()


def delivery_hint(cart: Cart, members: list[CartMember]) -> Optional[DeliveryHint]:
    """Suggest the shared spot when the squad's known hostels differ from each other or from the
    delivery spot. Never when the food already goes to the shared spot, or for a squad of one."""
    shared = campus.find_spot(SHARED_SPOT_ID)
    if shared is None or cart.delivery_spot_id == SHARED_SPOT_ID or len(members) < 2:
        return None
    homes = {m.home_spot_id for m in members if m.home_spot_id}
    if not homes or (len(homes) == 1 and cart.delivery_spot_id in homes):
        return None
    return DeliveryHint(
        message=f"Your squad lives in different hostels. Deliver to {shared.name} so everyone can collect?",
        spot_id=shared.id,
        label=shared.name,
        lat=shared.lat,
        lng=shared.lng,
    )


# --- Deadlines ----------------------------------------------------------------------


def resolve_choice(choice: NeedByChoice, now: datetime) -> Optional[Deadline]:
    """The member's "need by" choice -> a real deadline right now (422 if it makes no sense)."""
    try:
        return time_filter.deadline_for(
            choice.need_by, choice.gate_spot, choice.by, now, campus.get_campus(), choice.label
        )
    except ValueError as error:
        raise api_error(422, "bad_deadline", str(error)) from None


def apply_deadline(member: CartMember, deadline: Optional[Deadline]) -> None:
    """Pin the deadline to its time. "No deadline" and "no more classes today" store nothing."""
    if deadline is None or deadline.due_at is None:
        member.need_by_kind = member.need_by_at = member.need_by_label = None
    else:
        member.need_by_kind = deadline.kind
        member.need_by_at = deadline.due_at
        # "Your time" reads wrong when a squad-mate sees it, so an unnamed custom time is stored as
        # "Own time"; a saved time keeps its name ("Hostel curfew").
        unnamed = deadline.kind == "custom" and deadline.label == "Your time"
        member.need_by_label = "Own time" if unnamed else deadline.label


def remember_home(member: CartMember, user: User, choice: NeedByChoice) -> None:
    """Where this member lives, if we can tell: the hostel of their gate deadline, else (first
    time) a demo user's hostel. A later custom/class deadline keeps what we knew."""
    if choice.need_by == "gate" and choice.gate_spot and campus.find_spot(choice.gate_spot):
        member.home_spot_id = choice.gate_spot
    elif member.home_spot_id is None:
        demo = next((d for d in demo_users.DEMO_USERS if d["phone"] == user.phone), None)
        member.home_spot_id = demo["hostel"] if demo else None


def member_deadline(member: CartMember, now: datetime) -> Optional[Deadline]:
    if member.need_by_at is None:
        return None
    return time_filter.fixed_deadline(member.need_by_kind or "custom", member.need_by_label or "Deadline", member.need_by_at, now)


def squad_card(
    session: Session, cart: Cart, provider: DataProvider, now: datetime
) -> tuple[RestaurantCard, Optional[tuple[int, Deadline]], list[CartMember]]:
    """The cart's restaurant, with its badge racing the squad's EARLIEST deadline.

    Worked out fresh on every request, so joins, leaves and deadline changes show up for
    everyone at their next poll (2.5 s).
    """
    group, members = squad_group(session, cart, now)
    if cart.restaurant_id is None:  # a lobby: lock/order/add-item routes end up here
        raise api_error(409, "no_restaurant_yet", "This squad hasn't picked a restaurant yet: plan the order first.")
    restaurant = provider.get_restaurant(cart.restaurant_id, cart.delivery_lat, cart.delivery_lng)
    if restaurant is None:
        raise api_error(404, "restaurant_gone", "This cart's restaurant isn't available any more.")
    card = make_card(restaurant, cart.delivery_lat, cart.delivery_lng, now, group[1] if group else None)
    return card, group, members


def squad_group(session: Session, cart: Cart, now: datetime) -> tuple[Optional[tuple[int, Deadline]], list[CartMember]]:
    """The squad's earliest deadline (user id, deadline), and its members (host first)."""
    members = members_of(session, cart)
    group = time_filter.group_deadline([(m.user_id, member_deadline(m, now)) for m in members])
    return group, members


def squad_warning(card: RestaurantCard, owner: Optional[DeadlineOwner], viewer_id: int, now: datetime) -> Optional[str]:
    """One sentence for EVERY member when the order is in trouble, naming whose deadline it is."""
    if not card.is_open:
        return f"{closed_message(card)} You can keep adding items, but the host can't lock or order until it opens."
    if card.badge != "late" or owner is None:
        return None
    if time_filter.closes_too_soon(card.opens_at, card.closes_at, card.prep_minutes, now):
        return f"{card.name} closes at {card.closes_at_label}, too soon to cook this order."
    whose = "your" if owner.user_id == viewer_id else f"{owner.name}'s"
    deadline = f"({owner.deadline.label}, {owner.deadline.due_label})"  # e.g. "(Girls Hostel B gate, 9:00 PM)"
    if owner.deadline.status == "passed":
        return f"{whose[0].upper()}{whose[1:]} deadline {deadline} has passed, so this order would be late."
    return f"Food would arrive after {whose} deadline {deadline}. You can still add items, or pick a faster restaurant."


def squad_deadline_for(session: Session, code: Optional[str], user: Optional[User], now: datetime) -> Optional[DeadlineOwner]:
    """Home/restaurant badges for someone in a squad race the SQUAD's earliest deadline.

    Only for a logged-in member of an active cart of 2+ people. Anything else (no code, wrong
    code, not logged in, not a member, nobody set a deadline) returns None, and the page
    quietly uses the person's own deadline instead.
    """
    if user is None or not code:
        return None
    cart = session.exec(select(Cart).where(Cart.code == code.strip().upper())).first()
    if cart is None or cart.status not in ACTIVE:
        return None
    members = members_of(session, cart)
    if len(members) < 2 or all(m.user_id != user.id for m in members):
        return None
    group = time_filter.group_deadline([(m.user_id, member_deadline(m, now)) for m in members])
    if group is None:
        return None
    owner = session.get(User, group[0])
    return DeadlineOwner(user_id=group[0], name=owner.name if owner else "Someone", deadline=group[1])


# --- The bill and manual pay (Phase 5) -----------------------------------------------
# A bill "snapshot" is plain numbers, saved as JSON in cart.bill_json when the host locks:
#   {item_total, delivery_fee, platform_fee, gst_percent, gst_paise, rounding_paise, total,
#    shares: {"<user id>": {food_paise, exact_paise, pays}}}
# The live estimate (open cart) has the same shape, so both are shown by the same code.


def sharers_by_item(session: Session, items: list[CartItem]) -> dict[int, list[int]]:
    """item id -> user ids splitting it."""
    item_ids = [item.id for item in items]
    sharers: dict[int, list[int]] = {}
    for share in session.exec(select(SharedItemMember).where(col(SharedItemMember.cart_item_id).in_(item_ids))).all():
        sharers.setdefault(share.cart_item_id, []).append(share.user_id)
    return sharers


def make_snapshot(cart: Cart, members: list[CartMember], items: list[CartItem], sharers: dict[int, list[int]]) -> dict:
    """The bill as the cart stands right now (bill_split.py does the maths)."""
    dishes = [
        Dish(item.price * item.quantity, item.added_by, sharers.get(item.id, []) if item.is_shared else [])
        for item in items
    ]
    maths: BillMaths = split_bill(
        dishes, [m.user_id for m in members], cart.host_id, config.DELIVERY_FEE, config.PLATFORM_FEE, config.GST_PERCENT
    )
    return {
        "item_total": maths.item_total,
        "delivery_fee": maths.delivery_fee,
        "platform_fee": maths.platform_fee,
        "gst_percent": maths.gst_percent,
        "gst_paise": maths.gst_paise,
        "rounding_paise": maths.rounding_paise,
        "total": maths.total,
        "shares": {
            str(user_id): {"food_paise": to_paise(s.food), "exact_paise": to_paise(s.exact), "pays": s.pays}
            for user_id, s in maths.shares.items()
        },
    }


def current_snapshot(cart: Cart, members: list[CartMember], items: list[CartItem], sharers: dict[int, list[int]]) -> Optional[dict]:
    """Locked: the frozen bill. Open: a live estimate. None: nothing in the cart yet."""
    if cart.status != "open" and cart.bill_json:
        return json.loads(cart.bill_json)
    if not items:
        return None
    return make_snapshot(cart, members, items, sharers)


def freeze_bill(session: Session, cart: Cart) -> None:
    """Called when the host locks. If the bill differs from the last frozen one, it becomes a new
    version, and anyone already marked paid/received whose share CHANGED goes back to "pending"
    (their marked_share stays, so we can tell them how much more to pay, or get back).
    People whose share didn't change keep their mark."""
    members = members_of(session, cart)
    items = items_of(session, cart)
    new = make_snapshot(cart, members, items, sharers_by_item(session, items))
    old = json.loads(cart.bill_json) if cart.bill_json else None
    if new != old:
        cart.bill_version += 1
        old_shares = old["shares"] if old else {}
        for m in members:
            old_pays = old_shares.get(str(m.user_id), {}).get("pays")
            if m.pay_status in PAID and old_pays != new["shares"][str(m.user_id)]["pays"]:
                m.pay_status = "pending"
                session.add(m)
    cart.bill_json = json.dumps(new)
    session.add(cart)


def bill_lines(snap: dict) -> list[BillLine]:
    """The bill's lines (they add up to the total). Also used for placed orders (order_logic.py)."""
    lines = [
        BillLine(label="Item total", paise=snap["item_total"] * 100),
        BillLine(label="Delivery fee", paise=snap["delivery_fee"] * 100),
        BillLine(label="Platform fee", paise=snap["platform_fee"] * 100),
        BillLine(label=f"GST ({snap['gst_percent']}% on food)", paise=snap["gst_paise"]),
    ]
    if snap["rounding_paise"]:
        lines.append(BillLine(label="Rounding", paise=snap["rounding_paise"]))
    return lines


def bill_view(cart: Cart, members: list[CartMember], names: dict[int, str], snap: dict, viewer_id: int) -> Bill:
    lines = bill_lines(snap)
    shares = []
    for m in members:  # host first
        share = snap["shares"].get(str(m.user_id))
        if share is None:  # can't happen: nobody joins or leaves a locked cart (just in case)
            continue
        pays = share["pays"]
        shares.append(
            BillShare(
                user_id=m.user_id,
                name=names.get(m.user_id, "Someone"),
                is_host=m.is_host,
                is_me=m.user_id == viewer_id,
                food_paise=share["food_paise"],
                extras_paise=share["exact_paise"] - share["food_paise"],
                rounding_paise=pays * 100 - share["exact_paise"],  # so food + extras + rounding = pays
                pays=pays,
                pay_status=m.pay_status,
                settled=m.is_host or pays == 0 or m.pay_status == "received",
                marked_share=m.marked_share,
            )
        )
    return Bill(
        frozen=cart.status != "open",
        version=cart.bill_version,
        lines=lines,
        total=snap["total"],
        shares=shares,
        everyone_settled=all(s.settled for s in shares),
    )


def pay_notice(cart: Cart, me: CartMember, my_pays: int, host_name: str, members: list[CartMember]) -> Optional[str]:
    """A sentence for ME when my payment and the bill don't match any more."""
    if me.is_host:
        if cart.status == "open" and any(m.pay_status in PAID for m in members if not m.is_host):
            return (
                "Some people have already paid you. If a change alters their share, "
                "their paid mark is cleared when you lock the cart again."
            )
        return None
    if cart.status == "open" and me.pay_status in PAID:
        return (
            f"You've paid ₹{me.marked_share}. {host_name} unlocked the cart: "
            "if your share changes, your mark is cleared when they lock it again."
        )
    if cart.status == "locked" and me.pay_status == "pending" and me.marked_share is not None:
        paid = me.marked_share
        if my_pays > paid:
            return (
                f"The cart changed after you paid, so the bill changed. Your share is now ₹{my_pays} "
                f"(you'd paid ₹{paid}): pay ₹{my_pays - paid} more to {host_name}, then tap I've paid again."
            )
        if my_pays == 0:
            return f"The cart changed after you paid. Your share is now ₹0 (you'd paid ₹{paid}): {host_name} owes you ₹{paid} back."
        if my_pays < paid:
            return (
                f"The cart changed after you paid. Your share is now ₹{my_pays} (you'd paid ₹{paid}): "
                f"{host_name} owes you ₹{paid - my_pays} back. Tap I've paid again."
            )
        return f"Your share is back to ₹{my_pays}, which you'd already paid. Tap I've paid again so {host_name} can tick it."
    return None


def mark_paid_problem(cart: Cart, member: CartMember, pays: int) -> Optional[HTTPException]:
    if member.is_host:
        return api_error(403, "host_does_not_pay", "You're the host: the others pay you.")
    if cart.status == "open":
        return api_error(409, "bill_not_final", "Wait until the host locks the cart: until then the bill can still change.")
    if cart.status != "locked":
        return api_error(409, "cart_closed", "This cart is closed.")
    if pays <= 0:
        return api_error(409, "nothing_to_pay", "Your share is ₹0, so there's nothing to pay.")
    return None


def received_problem(cart: Cart, me: CartMember, target: Optional[CartMember], pays: int, received: bool) -> Optional[HTTPException]:
    if not me.is_host:
        return api_error(403, "not_host", "Only the host ticks off who has paid.")
    if target is None:
        return api_error(404, "not_member", "That person isn't in this squad.")
    if target.is_host:
        return api_error(409, "host_does_not_pay", "You're the host, so you don't pay yourself.")
    if cart.status == "open":
        return api_error(409, "bill_not_final", "Lock the cart first: until then the bill can still change.")
    if cart.status != "locked":
        return api_error(409, "cart_closed", "This cart is closed.")
    if received and pays <= 0:
        return api_error(409, "nothing_to_pay", "Their share is ₹0, so there's nothing to collect.")
    return None


def share_of(session: Session, cart: Cart, user_id: int) -> int:
    """What this person pays on the cart's current bill (frozen if locked), in whole rupees."""
    members = members_of(session, cart)
    items = items_of(session, cart)
    snap = current_snapshot(cart, members, items, sharers_by_item(session, items))
    if snap is None:
        return 0
    return snap["shares"].get(str(user_id), {}).get("pays", 0)


def current_bill(session: Session, cart: Cart, viewer_id: int) -> Optional[Bill]:
    """The bill as build_view shows it (used by the order route)."""
    members = members_of(session, cart)
    items = items_of(session, cart)
    snap = current_snapshot(cart, members, items, sharers_by_item(session, items))
    if snap is None:
        return None
    ids = [m.user_id for m in members]
    names = {u.id: u.name for u in session.exec(select(User).where(col(User.id).in_(ids))).all()}
    return bill_view(cart, members, names, snap, viewer_id)


# --- Views ------------------------------------------------------------------------


def names_of(session: Session, user_ids: set[int]) -> dict[int, str]:
    return {u.id: u.name for u in session.exec(select(User).where(col(User.id).in_(user_ids))).all()}


def build_lobby_view(session: Session, cart: Cart, viewer: User) -> CartView:
    """A squad that hasn't picked a restaurant yet (Phase 6.7): members, deadlines, preferences
    and the plan. No items, no bill: those start when the host taps "Use this"."""
    now = clock.now()
    group, members = squad_group(session, cart, now)
    me = next(m for m in members if m.user_id == viewer.id)
    names = names_of(session, {m.user_id for m in members} | {cart.host_id})
    member_views = [
        CartMemberView(
            user_id=m.user_id,
            name=names.get(m.user_id, "Someone"),
            is_host=m.is_host,
            is_me=m.user_id == viewer.id,
            pay_status=m.pay_status,
            deadline=member_deadline(m, now),
            added_total=0,
            item_count=0,
            prefs_ready=lobby.prefs_ready(m),
        )
        for m in members
    ]
    owner = DeadlineOwner(user_id=group[0], name=names.get(group[0], "Someone"), deadline=group[1]) if group else None
    leave = leave_problem(cart, me)
    cancel = cancel_problem(session, cart, me)
    no_restaurant = "Plan the order first: the squad hasn't picked a restaurant yet."
    rights = MyCartRights(
        is_host=me.is_host,
        can_edit_items=False,
        can_leave=leave is None,
        leave_blocked_reason=leave.detail["message"] if leave else None,
        can_lock=False,
        lock_blocked_reason=no_restaurant,
        can_unlock=False,
        can_cancel=cancel is None,
        can_order=False,
        order_blocked_reason=no_restaurant,
        can_change_delivery=delivery_problem(cart, me) is None,
    )
    return CartView(
        code=cart.code,
        status=cart.status,
        mode=cart.mode,
        now_label=clock.format_time(now),
        restaurant=None,
        delivery_label=cart.delivery_label,
        delivery_spot_id=cart.delivery_spot_id,
        delivery_lat=cart.delivery_lat,
        delivery_lng=cart.delivery_lng,
        delivery_hint=delivery_hint(cart, members),
        host_name=names.get(cart.host_id, "Host"),
        members=member_views,
        items=[],
        item_count=0,
        item_total=0,
        group_deadline=owner,
        me=rights,
        lobby=lobby.lobby_view(cart, me, members),
    )


def squad_signature(cart: Cart, members: list[CartMember], group: Optional[tuple[int, Deadline]]) -> str:
    """Everything a plan depends on: who is in, their preferences, the spot and the squad deadline.
    A plan stores the signature it was made (or last updated) for; a different one = update it."""
    return json.dumps(
        {
            "people": sorted([m.user_id, m.budget, m.diet, m.cravings or ""] for m in members),
            "spot": [round(cart.delivery_lat, 5), round(cart.delivery_lng, 5)],
            "due": group[1].due_at.isoformat() if group and group[1].due_at else None,
        }
    )


def stamp_plan(stored: dict, diners: list, signature: str) -> dict:
    """Remember what the plan was made for, so refresh_lobby_plan can tell what changed."""
    return {**stored, "signature": signature, "prefs": {str(d.user_id): squad_planner.prefs_key(d) for d in diners}}


def refresh_lobby_plan(session: Session, cart: Cart, provider: DataProvider) -> None:
    """C1: someone changed their preferences, joined or left (or the spot/deadline moved) since the
    plan was shown: update the options in place, without AI (squad_planner.refresh_options).
    Runs when the cart view is built, only when the squad's signature changed, so any route that
    changes the squad (prefs, join, leave, switch, deadline, spot) is covered by the next poll."""
    plan = lobby.stored_plan(cart)
    if not plan or not plan.get("options"):
        return
    now = clock.now()
    group, members = squad_group(session, cart, now)
    signature = squad_signature(cart, members, group)
    if plan.get("signature") == signature:
        return
    deadline = group[1] if group else None

    def card_for(restaurant_id: str) -> Optional[RestaurantCard]:
        restaurant = provider.get_restaurant(restaurant_id, cart.delivery_lat, cart.delivery_lng)
        return make_card(restaurant, cart.delivery_lat, cart.delivery_lng, now, deadline) if restaurant else None

    diners, people = lobby.diners_of(members, names_of(session, {m.user_id for m in members}))
    updated = squad_planner.refresh_options(provider, plan, diners, people, cart.host_id, card_for)
    cart.plan_json = json.dumps({**updated, "signature": signature})
    session.add(cart)
    session.commit()


def build_view(session: Session, cart: Cart, viewer: User, provider: DataProvider) -> CartView:
    if cart.status == "lobby":
        refresh_lobby_plan(session, cart, provider)
        return build_lobby_view(session, cart, viewer)
    now = clock.now()
    card, group, members = squad_card(session, cart, provider, now)
    items = items_of(session, cart)
    me = next(m for m in members if m.user_id == viewer.id)

    user_ids = {m.user_id for m in members} | {item.added_by for item in items} | {cart.host_id}
    users = {u.id: u for u in session.exec(select(User).where(col(User.id).in_(user_ids))).all()}
    names = {uid: u.name for uid, u in users.items()}
    shares = sharers_by_item(session, items)

    item_views = []
    for item in items:
        sharers = sorted(shares.get(item.id, []), key=lambda uid: (uid != item.added_by, uid))  # adder first
        item_views.append(
            CartItemView(
                id=item.id,
                menu_item_id=item.menu_item_id,
                name=item.name,
                price=item.price,
                is_veg=item.is_veg,
                quantity=item.quantity,
                line_total=item.price * item.quantity,
                added_by_id=item.added_by,
                added_by_name=names.get(item.added_by, "Someone"),
                is_mine=item.added_by == viewer.id,
                is_shared=item.is_shared,
                shared_with=sharers if item.is_shared else [],
                shared_with_names=[names.get(uid, "?") for uid in sharers] if item.is_shared else [],
            )
        )

    member_views = []
    for m in members:
        mine = [v for v in item_views if v.added_by_id == m.user_id]
        member_views.append(
            CartMemberView(
                user_id=m.user_id,
                name=names.get(m.user_id, "Someone"),
                is_host=m.is_host,
                is_me=m.user_id == viewer.id,
                pay_status=m.pay_status,
                deadline=member_deadline(m, now),
                added_total=sum(v.line_total for v in mine),
                item_count=sum(v.quantity for v in mine),
            )
        )

    snap = current_snapshot(cart, members, items, shares)
    bill = bill_view(cart, members, names, snap, viewer.id) if snap else None
    my_pays = next((s.pays for s in bill.shares if s.is_me), 0) if bill else 0
    host_name = names.get(cart.host_id, "Host")
    host = users.get(cart.host_id)

    owner = DeadlineOwner(user_id=group[0], name=names.get(group[0], "Someone"), deadline=group[1]) if group else None
    leave = leave_problem(cart, me)
    cancel = cancel_problem(session, cart, me)
    lock = lock_problem(cart, me, items, card)
    order = order_problem(cart, me, card, bill, place_anyway=False)
    # "Place anyway" is offered only when the money is the ONLY thing missing.
    order_anyway = order_problem(cart, me, card, bill, place_anyway=True) if order else None
    rights = MyCartRights(
        is_host=me.is_host,
        can_edit_items=edit_problem(cart) is None,
        can_leave=leave is None,
        leave_blocked_reason=leave.detail["message"] if leave else None,
        can_lock=lock is None,
        lock_blocked_reason=lock.detail["message"] if lock else None,
        can_unlock=unlock_problem(cart, me) is None,
        can_cancel=cancel is None,
        can_order=order is None,
        can_order_anyway=order is not None and order_anyway is None,
        order_blocked_reason=order.detail["message"] if order else None,
        can_mark_paid=me.pay_status == "pending" and mark_paid_problem(cart, me, my_pays) is None,
        can_mark_received=me.is_host and cart.status == "locked",
        can_change_delivery=cart.mode == "group" and delivery_problem(cart, me) is None,
    )

    return CartView(
        code=cart.code,
        status=cart.status,
        mode=cart.mode,
        now_label=clock.format_time(now),
        restaurant=card,
        delivery_label=cart.delivery_label,
        delivery_spot_id=cart.delivery_spot_id,
        delivery_lat=cart.delivery_lat,
        delivery_lng=cart.delivery_lng,
        delivery_hint=delivery_hint(cart, members) if cart.status == "open" else None,
        host_name=host_name,
        members=member_views,
        items=item_views,
        item_count=sum(v.quantity for v in item_views),
        item_total=sum(v.line_total for v in item_views),
        group_deadline=owner,
        warning=squad_warning(card, owner, viewer.id, now),
        bill=bill,
        host_upi_id=host.upi_id if host else None,
        pay_notice=pay_notice(cart, me, my_pays, host_name, members),
        me=rights,
        planned_in_label=lobby.planned_in_label(cart),
        my_budget=me.budget,
        budget_note=budget_note(me.budget, my_pays, cart.mode == "group"),
    )


def budget_note(budget: Optional[int], my_pays: int, squad: bool) -> Optional[str]:
    """C2: a private warning, never a block: my share (fees + GST included, the bill's own maths)
    against the budget I gave in the lobby. Others never see my budget or this line."""
    if budget is None or my_pays <= budget:
        return None
    share = "Your share" if squad else "Your total"
    return f"{share} is ₹{my_pays}, ₹{my_pays - budget} over your ₹{budget} budget."


def build_preview(session: Session, cart: Cart, viewer: User, provider: DataProvider) -> CartPreview:
    members = members_of(session, cart)
    host = session.get(User, cart.host_id)
    restaurant = provider.get_restaurant(cart.restaurant_id, cart.delivery_lat, cart.delivery_lng) if cart.restaurant_id else None  # None: a lobby
    is_member = any(m.user_id == viewer.id for m in members)
    reason = None
    if cart.status == "locked":
        reason = "The host has locked this cart, so nobody new can join."
    elif cart.status not in ("open", "lobby"):
        reason = "This squad has closed (ordered or cancelled)."
    return CartPreview(
        code=cart.code,
        status=cart.status,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant_name,
        restaurant_emoji=restaurant.emoji if restaurant else ("✨" if cart.status == "lobby" else "🍽️"),
        host_name=host.name if host else "Someone",
        delivery_label=cart.delivery_label,
        member_count=len(members),
        is_member=is_member,
        joinable=not is_member and reason is None,
        reason=reason,
    )
