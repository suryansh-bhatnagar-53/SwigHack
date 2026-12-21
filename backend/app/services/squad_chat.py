"""Squad chat (21 Dec): one feed per squad (a lobby or a group cart). It holds typed messages,
ready-made quick replies ("I'm in") and lines the app writes itself when something happens
("Riya joined", "Arjun locked the cart"). Used by routes/squad_chat.py, routes/carts.py
(/api/carts/mine carries the chat) and the routes that write events.

Who sees it: the squad's CURRENT members. Leaving deletes the member row, so someone who left can
neither read nor post. Pay lines ("marked paid", "received", "received taken back") go only to the
host and the member they're about: the others don't see who has or hasn't paid.

What events say: names and actions only. An event row holds who did it, whom it's about and a
restaurant name or an option count, so it CAN'T carry money, budgets, diets or cravings.
The words are made for each viewer when the chat is read ("You locked the cart" / "Arjun locked the cart").

Fetching: the 2.5 s poll (/api/carts/mine?chat=CODE&after=ID) carries ONE squad's chat: my active
group cart (a lobby counts), else the squad of my newest group order whose chat is still open.
No WebSockets.

Posting: members only; 1 message a second and 60 an hour per person; open while the squad plans
(lobby, open, locked) and after ordering until 2 hours after the food arrives.

The AI never reads this chat: no AI code imports this file (tests/test_squad_chat.py checks).
Like cart_logic.py, each "..._problem()" returns the error to raise, or None if allowed.
"""
import math
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..models import Cart, CartMember, Order, SquadMessage, User
from ..schemas import ChatMessageView, PostMessageRequest, QuickReply, SquadChatView
from . import clock, delivery_sim
from .errors import api_error

MAX_LENGTH = 300  # characters in a typed message
MIN_GAP = timedelta(seconds=1)  # one message a second per person
PER_HOUR = 60  # and at most 60 an hour (events don't count)
OPEN_AFTER_DELIVERY = timedelta(hours=2)  # posting stays open this long after the food arrives
FIRST_LOAD = 50  # opening a chat sends its newest 50 lines; after that, only new ones
PLANNING = ("lobby", "open", "locked")  # = cart_logic.ACTIVE (not imported: cart_logic imports this file)

# The ready-made replies (key -> what everyone sees). Before ordering the first three are offered,
# after ordering the last one; the server accepts any of them.
QUICK_REPLIES = {
    "im_in": "I'm in",
    "cheaper": "Make it cheaper?",
    "order_now": "Order now!",
    "rider": "Where's the rider?",
}
QUICK_BEFORE_ORDER = ("im_in", "cheaper", "order_now")
QUICK_AFTER_ORDER = ("rider",)

# What each event says. {actor} = who did it ("You" for themself), {own} = "your"/"their",
# {about} = whose payment ("your"/"Riya's"), {detail} = a restaurant name or an option count.
EVENTS = {
    "started": "{actor} started the squad",
    "joined": "{actor} joined the squad",
    "left": "{actor} left the squad",
    "ready": "{actor} filled in {own} preferences",
    "prefs_changed": "{actor} changed {own} preferences",
    "planned": "{actor} asked for a plan: {detail}",
    "plan_used": "{actor} picked {detail} from the plan",
    "restaurant_chosen": "{actor} picked {detail}: everyone adds their own dishes",
    "locked": "{actor} locked the cart: the bill is final",
    "unlocked": "{actor} unlocked the cart",
    "marked_paid": "{actor} marked {own} share as paid",
    "received": "{actor} ticked {about} payment as received",
    "received_undone": "{actor} took back the received tick on {about} payment",
    "ordered": "{actor} placed the order (simulated)",
    "delivered": "The order was delivered to {detail}",
}
# Seen only by the host and the member they're about (decided 21 Dec).
PAY_EVENTS = ("marked_paid", "received", "received_undone")


# --- Writing --------------------------------------------------------------------------


def add_event(
    session: Session,
    cart: Cart,
    key: str,
    actor_id: Optional[int] = None,
    about_id: Optional[int] = None,
    detail: Optional[str] = None,
) -> None:
    """An app line in the squad's chat. Only for squads: a solo cart has nobody to tell.
    The route's own commit saves it together with the change it describes."""
    if cart.mode != "group":
        return
    session.add(
        SquadMessage(
            cart_id=cart.id,
            kind="event",
            body=key,
            user_id=actor_id,
            about_user_id=about_id,
            detail=detail,
            created_at=clock.now(),
        )
    )


def plan_detail(option_count: int, planned_by: str) -> str:
    """ "3 options (with AI)" for the "asked for a plan" line: a count, never prices."""
    if option_count == 0:
        return "no options this time"
    how = "with AI" if planned_by == "ai" else "without AI"
    return f"{option_count} {'option' if option_count == 1 else 'options'} ({how})"


def clean_text(text: str) -> str:
    """One line (runs of spaces and line breaks become one space), 1-300 characters."""
    tidy = " ".join(text.split())
    if not tidy:
        raise api_error(422, "empty_message", "Type a message first.")
    if len(tidy) > MAX_LENGTH:
        raise api_error(422, "message_too_long", f"Keep it to {MAX_LENGTH} characters ({len(tidy)} now).")
    return tidy


def make_message(cart: Cart, user_id: int, body: PostMessageRequest, now: datetime) -> SquadMessage:
    """The member's message, checked (422 if empty, too long or an unknown quick reply)."""
    if body.kind == "quick":
        if body.quick not in QUICK_REPLIES:
            raise api_error(422, "bad_quick", "That quick reply doesn't exist.")
        return SquadMessage(cart_id=cart.id, kind="quick", body=body.quick, user_id=user_id, created_at=now)
    return SquadMessage(cart_id=cart.id, kind="text", body=clean_text(body.text), user_id=user_id, created_at=now)


# --- Rules ----------------------------------------------------------------------------


def order_of(session: Session, cart: Cart) -> Optional[Order]:
    return session.exec(select(Order).where(Order.cart_id == cart.id)).first()


def delivered_at(order: Order) -> datetime:
    """When the simulated trip reaches the door, on the app clock (delivery_sim runs DEMO_SPEED
    simulated minutes per real minute, so a 35-minute trip at 60x ends 35 s after placing).
    This decides WHEN the line is written and when posting closes; the time the line SHOWS is
    the tracking page's (order_times)."""
    _, _, total = delivery_sim.timeline(order.prep_minutes, order.total_minutes)
    return order.placed_at + timedelta(minutes=total / max(1, order.sim_speed))


def order_times(order: Order) -> dict[str, str]:
    """The times the order lines show: exactly what the tracking page says (order_logic.order_view
    uses the same two functions), for every viewer. "Placed the order" = the order's placed time;
    "delivered" = its arrival in story time ("Delivered at 8:53 PM"), not the moment the sped-up
    trip ended on the app clock (8:23 PM at DEMO_SPEED 60), which would contradict tracking."""
    arrival = delivery_sim.arrives_at(order.placed_at, order.prep_minutes, order.total_minutes)
    return {"ordered": clock.format_time(order.placed_at), "delivered": clock.format_time(arrival)}


def closed_reason(session: Session, cart: Cart, now: datetime) -> Optional[str]:
    """Why nobody can post in this squad's chat right now (None = open)."""
    if cart.mode != "group":
        return "Chat is for squads: invite someone first."
    if cart.status in PLANNING:
        return None
    if cart.status == "ordered":
        order = order_of(session, cart)
        if order is None or now < delivered_at(order) + OPEN_AFTER_DELIVERY:
            return None
        return "This squad's chat closed 2 hours after the food arrived."
    if cart.status == "cancelled":
        return "This squad was cancelled, so its chat is closed."
    return "This squad's chat is closed."


def post_problem(session: Session, cart: Cart, now: datetime) -> Optional[HTTPException]:
    """The caller has already checked the poster is a member (cart_logic.require_member)."""
    reason = closed_reason(session, cart, now)
    if reason:
        return api_error(409, "chat_closed", reason)
    return None


def rate_problem(session: Session, user_id: int, now: datetime) -> Optional[HTTPException]:
    """1 message a second and 60 an hour per person, in every squad together. Only what people
    send counts (typed + quick), not the app's event lines."""
    hour_ago = now - timedelta(hours=1)
    query = (
        select(SquadMessage)
        .where(
            SquadMessage.user_id == user_id,
            col(SquadMessage.kind).in_(("text", "quick")),
            SquadMessage.created_at > hour_ago,
            SquadMessage.created_at <= now,  # ignore "future" rows if a restart moved DEMO_CLOCK back
        )
        .order_by(col(SquadMessage.created_at), col(SquadMessage.id))
    )
    recent = list(session.exec(query).all())
    if recent and now - recent[-1].created_at < MIN_GAP:
        return api_error(429, "too_fast", "One message a second, please.")
    if len(recent) >= PER_HOUR:
        free_at = recent[-PER_HOUR].created_at + timedelta(hours=1)
        minutes = max(1, math.ceil((free_at - now).total_seconds() / 60))
        return api_error(
            429, "too_many_messages", f"You've sent {PER_HOUR} messages in the last hour. Try again in {minutes} min."
        )
    return None


# --- Which chat the poll carries --------------------------------------------------------


def my_chat_cart(session: Session, user: User, active: Optional[Cart], now: datetime) -> Optional[Cart]:
    """My active GROUP cart (a lobby counts); else the squad of my newest group order whose chat
    is still open (posting allowed until 2 h after delivery). A solo cart has no chat."""
    if active is not None and active.mode == "group":
        return active
    query = (
        select(Order)
        .join(CartMember, col(CartMember.cart_id) == col(Order.cart_id))
        .where(CartMember.user_id == user.id)
        .order_by(col(Order.placed_at).desc(), col(Order.id).desc())
        .limit(3)  # like order_logic.live_order: older orders' chats have long closed
    )
    for order in session.exec(query).all():
        cart = session.get(Cart, order.cart_id)
        if cart is not None and cart.mode == "group" and closed_reason(session, cart, now) is None:
            return cart
    return None


# --- Reading ----------------------------------------------------------------------------


def write_delivered(session: Session, cart: Cart, now: datetime) -> None:
    """Delivery is simulated by time, so no request "delivers" the order. The first poll after the
    trip ends writes the line. once_key makes it one row even if two members poll at that moment."""
    if cart.status != "ordered" or cart.mode != "group":
        return
    order = order_of(session, cart)
    if order is None or now < delivered_at(order):
        return
    key = f"delivered:{order.id}"
    if session.exec(select(SquadMessage).where(SquadMessage.once_key == key)).first() is not None:
        return
    session.add(
        SquadMessage(
            cart_id=cart.id,
            kind="event",
            body="delivered",
            detail=order.delivery_label,
            once_key=key,
            created_at=delivered_at(order),
        )
    )
    try:
        session.commit()
    except IntegrityError:  # another member's poll wrote it a moment ago
        session.rollback()


def visible_to(message: SquadMessage, viewer_id: int, host_id: int) -> bool:
    """Pay lines: only the host and the member they're about. Everything else: every member."""
    if message.kind == "event" and message.body in PAY_EVENTS:
        return viewer_id in (host_id, message.about_user_id)
    return True


def event_text(message: SquadMessage, viewer_id: int, names: dict[int, str]) -> str:
    def name(user_id: Optional[int]) -> str:
        return names.get(user_id, "Someone") if user_id is not None else "Someone"

    template = EVENTS.get(message.body, "{actor} updated the squad")
    return template.format(
        actor="You" if message.user_id == viewer_id else name(message.user_id),
        own="your" if message.user_id == viewer_id else "their",
        about="your" if message.about_user_id == viewer_id else f"{name(message.about_user_id)}'s",
        detail=message.detail or "",
    )


def line(
    message: SquadMessage, viewer_id: int, names: dict[int, str], stage_times: Optional[dict[str, str]] = None
) -> ChatMessageView:
    """One chat line as THIS viewer sees it. `stage_times` (order_times) dates the order lines
    like the tracking page; every other line shows when it was written."""
    time_label = clock.format_time(message.created_at)
    if message.kind == "event":
        text, author = event_text(message, viewer_id, names), None
        time_label = (stage_times or {}).get(message.body, time_label)
    elif message.kind == "quick":
        text, author = QUICK_REPLIES.get(message.body, message.body), names.get(message.user_id, "Someone")
    else:
        text, author = message.body, names.get(message.user_id, "Someone")
    return ChatMessageView(
        id=message.id,
        kind=message.kind,
        text=text,
        author_name=author,
        is_mine=message.user_id == viewer_id,
        time_label=time_label,
    )


def chat_view(session: Session, cart: Cart, viewer: User, code: Optional[str], after: int, now: datetime) -> SquadChatView:
    """The chat for the poll. `code` + `after` = the squad the page already has and its newest
    line's id: then only newer lines come back. Otherwise (first poll, another squad) the newest
    FIRST_LOAD lines, and fresh=True tells the page to replace what it had."""
    write_delivered(session, cart, now)
    fresh = not after or (code or "").strip().upper() != cart.code
    query = select(SquadMessage).where(SquadMessage.cart_id == cart.id)
    if not fresh:
        query = query.where(SquadMessage.id > after)
    rows = session.exec(query.order_by(col(SquadMessage.id))).all()
    shown = [m for m in rows if visible_to(m, viewer.id, cart.host_id)]
    if fresh:
        shown = shown[-FIRST_LOAD:]

    user_ids = {cart.host_id} | {m.user_id for m in shown if m.user_id} | {m.about_user_id for m in shown if m.about_user_id}
    names = {u.id: u.name for u in session.exec(select(User).where(col(User.id).in_(user_ids))).all()}
    reason = closed_reason(session, cart, now)
    order = order_of(session, cart) if cart.status == "ordered" else None
    stage_times = order_times(order) if order else {}
    return SquadChatView(
        code=cart.code,
        status=cart.status,
        order_id=order.id if order else None,
        title="Your squad" if cart.host_id == viewer.id else f"{names.get(cart.host_id, 'Someone')}'s squad",
        fresh=fresh,
        messages=[line(m, viewer.id, names, stage_times) for m in shown],
        can_post=reason is None,
        post_blocked_reason=reason,
        quick_replies=[
            QuickReply(key=key, label=QUICK_REPLIES[key])
            for key in (QUICK_AFTER_ORDER if cart.status == "ordered" else QUICK_BEFORE_ORDER)
        ],
    )
