"""Cart rules and the cart view (Phase 4). Used by routes/carts.py and routes/orders.py. Owner: Person C.

The rules live here, on the server. The UI only hides buttons; someone using the browser's
dev tools still can't lock another person's cart or edit another person's items.
Each "..._problem()" function returns the error to raise (or None if allowed). The cart view
uses the SAME functions to explain greyed-out buttons, so the UI and the server always agree.

Life of a cart:   open --(host locks)--> locked --(host places the order, Phase 6)--> ordered
                    ^----(host unlocks)----/          (or the host cancels it: cancelled)
A user is in at most ONE active (open or locked) cart at a time. A solo cart is a squad of one;
it becomes a group order when someone joins with its code.
"""
import secrets
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from ..models import Cart, CartItem, CartMember, SharedItemMember, User
from ..providers.base import DataProvider
from ..schemas import (
    CartItemView,
    CartMemberView,
    CartPreview,
    CartView,
    Deadline,
    DeadlineOwner,
    MyCartRights,
    NeedByChoice,
    RestaurantCard,
)
from . import campus, clock, time_filter
from .cards import to_card
from .errors import api_error

ACTIVE = ("open", "locked")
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
    """Items and deadlines can only change while the cart is open."""
    if cart.status == "locked":
        return api_error(409, "cart_locked", "The host has locked the cart, so nothing can change. Ask them to unlock it.")
    if cart.status != "open":
        return api_error(409, "cart_closed", "This cart is closed (it was ordered or cancelled).")
    return None


def require_open(cart: Cart) -> None:
    problem = edit_problem(cart)
    if problem:
        raise problem


def require_own_item(item: CartItem, user: User) -> None:
    if item.added_by != user.id:
        raise api_error(403, "not_your_item", "Only the person who added this item can change it.")


def leave_problem(cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if member.is_host:
        return api_error(409, "host_cannot_leave", "You're the host, so you can't leave. Cancel the cart instead.")
    if cart.status == "locked":
        return api_error(409, "cart_locked", "The host has locked the cart, so you can't leave now.")
    if member.pay_status in PAID:
        return api_error(409, "already_paid", "You've already marked your share as paid, so you can't leave.")
    if cart.status != "open":
        return api_error(409, "cart_closed", "This cart is closed.")
    return None


def cancel_problem(session: Session, cart: Cart, member: CartMember) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can cancel the cart.")
    if cart.status not in ACTIVE:
        return api_error(409, "cart_closed", "This cart is already closed.")
    if any(m.pay_status in PAID for m in members_of(session, cart)):
        return api_error(409, "already_paid", "Someone has already paid, so the cart can't be cancelled.")
    return None


def closed_message(card: RestaurantCard) -> str:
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


def order_problem(cart: Cart, member: CartMember, card: RestaurantCard) -> Optional[HTTPException]:
    if not member.is_host:
        return api_error(403, "not_host", "Only the host can place the order.")
    if cart.status != "locked":
        return api_error(409, "cart_not_locked", "Lock the cart first, so nobody changes it while you order.")
    if not card.is_open:
        return api_error(409, "restaurant_closed", closed_message(card))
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
    session.delete(member)


def already_in_cart_error(session: Session, cart: Cart, member: CartMember) -> HTTPException:
    """409 with what the "Discard it and join?" dialog needs to ask the right question."""
    host = session.get(User, cart.host_id)
    blocked = cancel_problem(session, cart, member) if member.is_host else leave_problem(cart, member)
    return api_error(
        409,
        "already_in_cart",
        f"You already have a cart from {cart.restaurant_name}.",
        current={
            "code": cart.code,
            "restaurant_name": cart.restaurant_name,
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


# --- Deadlines ----------------------------------------------------------------------


def resolve_choice(choice: NeedByChoice, now: datetime) -> Optional[Deadline]:
    """The member's "need by" choice -> a real deadline right now (422 if it makes no sense)."""
    try:
        return time_filter.deadline_for(choice.need_by, choice.gate_spot, choice.by, now, campus.get_campus())
    except ValueError as error:
        raise api_error(422, "bad_deadline", str(error)) from None


def apply_deadline(member: CartMember, deadline: Optional[Deadline]) -> None:
    """Pin the deadline to its time. "No deadline" and "no more classes today" store nothing."""
    if deadline is None or deadline.due_at is None:
        member.need_by_kind = member.need_by_at = member.need_by_label = None
    else:
        member.need_by_kind = deadline.kind
        member.need_by_at = deadline.due_at
        # "Your time" reads wrong when a squad-mate sees it, so a custom time is stored as "Own time".
        member.need_by_label = "Own time" if deadline.kind == "custom" else deadline.label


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
    members = members_of(session, cart)
    group = time_filter.group_deadline([(m.user_id, member_deadline(m, now)) for m in members])
    restaurant = provider.get_restaurant(cart.restaurant_id)
    if restaurant is None:
        raise api_error(404, "restaurant_gone", "This cart's restaurant isn't available any more.")
    card = to_card(restaurant, cart.delivery_lat, cart.delivery_lng, now, group[1] if group else None)
    return card, group, members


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


# --- Views ------------------------------------------------------------------------


def build_view(session: Session, cart: Cart, viewer: User, provider: DataProvider) -> CartView:
    now = clock.now()
    card, group, members = squad_card(session, cart, provider, now)
    items = items_of(session, cart)
    me = next(m for m in members if m.user_id == viewer.id)

    user_ids = {m.user_id for m in members} | {item.added_by for item in items} | {cart.host_id}
    names = {u.id: u.name for u in session.exec(select(User).where(col(User.id).in_(user_ids))).all()}
    shares: dict[int, list[int]] = {}
    item_ids = [item.id for item in items]
    for share in session.exec(select(SharedItemMember).where(col(SharedItemMember.cart_item_id).in_(item_ids))).all():
        shares.setdefault(share.cart_item_id, []).append(share.user_id)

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

    owner = DeadlineOwner(user_id=group[0], name=names.get(group[0], "Someone"), deadline=group[1]) if group else None
    leave = leave_problem(cart, me)
    cancel = cancel_problem(session, cart, me)
    lock = lock_problem(cart, me, items, card)
    order = order_problem(cart, me, card)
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
        order_blocked_reason=order.detail["message"] if order else None,
    )

    return CartView(
        code=cart.code,
        status=cart.status,
        mode=cart.mode,
        now_label=clock.format_time(now),
        restaurant=card,
        delivery_label=cart.delivery_label,
        host_name=names.get(cart.host_id, "Host"),
        members=member_views,
        items=item_views,
        item_count=sum(v.quantity for v in item_views),
        item_total=sum(v.line_total for v in item_views),
        group_deadline=owner,
        warning=squad_warning(card, owner, viewer.id, now),
        me=rights,
    )


def build_preview(session: Session, cart: Cart, viewer: User, provider: DataProvider) -> CartPreview:
    members = members_of(session, cart)
    host = session.get(User, cart.host_id)
    restaurant = provider.get_restaurant(cart.restaurant_id)
    is_member = any(m.user_id == viewer.id for m in members)
    reason = None
    if cart.status == "locked":
        reason = "The host has locked this cart, so nobody new can join."
    elif cart.status != "open":
        reason = "This squad has closed (ordered or cancelled)."
    return CartPreview(
        code=cart.code,
        status=cart.status,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant_name,
        restaurant_emoji=restaurant.emoji if restaurant else "🍽️",
        host_name=host.name if host else "Someone",
        member_count=len(members),
        is_member=is_member,
        joinable=not is_member and reason is None,
        reason=reason,
    )
