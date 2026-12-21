"""Placing a (simulated) order, and the order views: tracking, history and the "on the way" bar.
Phase 6. Used by routes/orders.py and routes/carts.py (/api/carts/mine). Owner: Person B.

Placing an order NEVER calls Swiggy, in any DATA_MODE: providers are read-only and have no
"place order" method at all. An order is a row in our database, and its delivery is simulated
(services/delivery_sim.py). In live/replay mode the screens say "Simulated order — not sent to
Swiggy".

Once ordered, the cart's status is "ordered", which is not ACTIVE (cart_logic.ACTIVE), so the
host and every member can start or join a new cart or lobby straight away while this order is
still being tracked. Tracking and history find orders through the cart's member rows, which
never change after ordering (nobody can leave a locked or ordered cart).
"""
import json
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, col, select

from .. import config
from ..models import Cart, CartMember, Order, User
from ..schemas import (
    DeadlineOwner,
    EtaBreakdown,
    LiveOrder,
    OrderDish,
    OrderPerson,
    OrderStage,
    OrderSummary,
    OrderView,
    RestaurantCard,
)
from . import cart_logic as rules
from . import delivery_sim, lobby, road_route
from .clock import format_time
from .errors import api_error

SWIGGY_MODES = ("live", "replay")


def confirm_problem(host_confirmed: bool) -> Optional[HTTPException]:
    """Checked after cart_logic.order_problem: the API places an order only when the host's
    final confirm screen (/cart/confirm) says so, never straight from the cart page."""
    if not host_confirmed:
        return api_error(409, "not_confirmed", "Confirm the order on the final screen first.")
    return None


# --- Placing ------------------------------------------------------------------------


def people_lines(session: Session, cart: Cart, snap: dict) -> list[dict]:
    """Who had what and what they pay, host first (saved as JSON in Order.people_json)."""
    members = rules.members_of(session, cart)
    items = rules.items_of(session, cart)
    sharers = rules.sharers_by_item(session, items)
    names = rules.names_of(session, {m.user_id for m in members})
    people = []
    for m in members:
        dishes = []
        for item in items:
            splitters = sharers.get(item.id, []) if item.is_shared else []
            if item.added_by == m.user_id or m.user_id in splitters:
                dishes.append(
                    {"name": item.name, "quantity": item.quantity, "is_veg": item.is_veg, "shared_with": max(1, len(splitters))}
                )
        pays = snap["shares"].get(str(m.user_id), {}).get("pays", 0)
        people.append(
            {
                "user_id": m.user_id,
                "name": names.get(m.user_id, "Someone"),
                "is_host": m.is_host,
                "dishes": dishes,
                "pays": pays,
                "settled": m.is_host or pays == 0 or m.pay_status == "received",
            }
        )
    return people


def place(
    session: Session,
    cart: Cart,
    card: RestaurantCard,
    owner: Optional[DeadlineOwner],
    now: datetime,
    restaurant_point: Optional[tuple[float, float]] = None,  # mock only; None for Swiggy restaurants
) -> Order:
    """Save the order (the cart is locked, so its bill is frozen) and close the cart.

    The caller has already run every check (cart_logic.order_problem + host_confirmed).
    """
    members = rules.members_of(session, cart)
    items = rules.items_of(session, cart)
    snap = rules.current_snapshot(cart, members, items, rules.sharers_by_item(session, items))
    total_minutes = card.eta_high  # the slow end: what the badge raced against the deadline
    deadline = owner.deadline if owner and owner.deadline.due_at else None
    r_lat, r_lng = restaurant_point or (None, None)
    route, route_source = road_route.route_for_order(r_lat, r_lng, cart.delivery_lat, cart.delivery_lng)
    order = Order(
        cart_id=cart.id,
        host_id=cart.host_id,
        restaurant_id=card.id,
        restaurant_name=card.name,
        restaurant_emoji=card.emoji,
        mode=cart.mode,
        data_mode=config.DATA_MODE,
        delivery_label=cart.delivery_label,
        total=snap["total"],
        bill_json=json.dumps(snap),
        people_json=json.dumps(people_lines(session, cart, snap)),
        placed_at=now,
        need_by_at=deadline.due_at if deadline else None,
        need_by_kind=deadline.kind if deadline else None,
        need_by_label=deadline.label if deadline else None,
        need_by_owner_id=owner.user_id if deadline else None,
        need_by_owner_name=owner.name if deadline else None,
        prep_minutes=delivery_sim.prep_for(card.prep_minutes, total_minutes),
        total_minutes=total_minutes,
        sim_speed=max(1, config.DEMO_SPEED),
        eta_breakdown_json=card.eta_breakdown.model_dump_json() if card.eta_breakdown else None,
        restaurant_lat=r_lat,
        restaurant_lng=r_lng,
        delivery_lat=cart.delivery_lat,
        delivery_lng=cart.delivery_lng,
        route_json=json.dumps(route) if route else None,
        route_source=route_source,
    )
    cart.status = "ordered"  # no longer ACTIVE: everyone is free to start or join a new cart
    cart.updated_at = now
    session.add(order)
    session.add(cart)
    session.commit()
    session.refresh(order)
    return order


# --- Finding orders -------------------------------------------------------------------


def orders_of(session: Session, user: User, limit: Optional[int] = None) -> list[Order]:
    """Orders from squads I was in (as host or member), newest first."""
    query = (
        select(Order)
        .join(CartMember, col(CartMember.cart_id) == col(Order.cart_id))
        .where(CartMember.user_id == user.id)
        .order_by(col(Order.placed_at).desc(), col(Order.id).desc())
    )
    if limit:
        query = query.limit(limit)
    return list(session.exec(query).all())


def get_order_for(session: Session, order_id: int, user: User) -> Order:
    """The order, if I was in its squad. Anyone else gets the same 404 as a missing order."""
    order = session.get(Order, order_id)
    if order is not None:
        query = select(CartMember).where(CartMember.cart_id == order.cart_id, CartMember.user_id == user.id)
        if session.exec(query).first() is not None:
            return order
    raise api_error(404, "order_not_found", "We couldn't find that order.")


# --- Views -----------------------------------------------------------------------------


def trip(order: Order, now: datetime) -> delivery_sim.Trip:
    elapsed = delivery_sim.simulated_minutes(order.placed_at, now, order.sim_speed)
    return delivery_sim.trip_at(elapsed, order.prep_minutes, order.total_minutes)


def simulated_label(order: Order) -> str:
    if order.data_mode in SWIGGY_MODES:
        return "Simulated order — not sent to Swiggy"
    return "Simulated order (mock data)"


def my_share(people: list[dict], viewer_id: int) -> int:
    return next((p["pays"] for p in people if p["user_id"] == viewer_id), 0)


def status_label(t: delivery_sim.Trip) -> str:
    if t.delivered:
        return "Delivered"
    return f"{delivery_sim.STAGE_LABELS[t.stage]} · {t.minutes_left} min"


def deadline_note(order: Order, viewer_id: int) -> tuple[Optional[str], bool]:
    if order.need_by_at is None:
        return None, False
    whose = "your" if order.need_by_owner_id == viewer_id else f"{order.need_by_owner_name}'s"
    return delivery_sim.deadline_note(
        order.placed_at,
        order.prep_minutes,
        order.total_minutes,
        order.need_by_at,
        order.need_by_kind or "custom",
        order.need_by_label or "",
        whose,
    )


def order_view(session: Session, order: Order, viewer: User, now: datetime) -> OrderView:
    t = trip(order, now)
    people = json.loads(order.people_json)
    cart = session.get(Cart, order.cart_id)
    note, late = deadline_note(order, viewer.id)
    return OrderView(
        id=order.id,
        cart_code=cart.code if cart else "",
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        restaurant_emoji=order.restaurant_emoji,
        delivery_label=order.delivery_label,
        mode=order.mode,
        placed_label=format_time(order.placed_at),
        placed_date_label=order.placed_at.strftime("%a %d %b"),
        total=order.total,
        my_share=my_share(people, viewer.id),
        is_host=order.host_id == viewer.id,
        stage=t.stage,
        stage_label=delivery_sim.STAGE_LABELS[t.stage],
        stages=[OrderStage(key=k, label=label, state=s) for k, label, s in delivery_sim.stage_states(t.stage)],
        progress=t.progress,
        minutes_left=t.minutes_left,
        eta_label="Delivered" if t.delivered else f"{t.minutes_left} min",
        eta_breakdown=EtaBreakdown.model_validate_json(order.eta_breakdown_json) if order.eta_breakdown_json else None,
        arrive_label=format_time(delivery_sim.arrives_at(order.placed_at, order.prep_minutes, order.total_minutes)),
        delivered=t.delivered,
        deadline_note=note,
        deadline_late=late,
        speed_label=delivery_sim.speed_label(order.sim_speed),
        simulated_label=simulated_label(order),
        people=[
            OrderPerson(
                user_id=p["user_id"],
                name=p["name"],
                is_host=p["is_host"],
                is_me=p["user_id"] == viewer.id,
                dishes=[OrderDish(**d) for d in p["dishes"]],
                pays=p["pays"],
                # Who has paid is between the host and that person (as in the squad chat's pay lines).
                settled=p["settled"] if order.host_id == viewer.id or p["user_id"] == viewer.id else None,
            )
            for p in people
        ],
        bill_lines=rules.bill_lines(json.loads(order.bill_json)),
        planned_in_label=lobby.planned_in_label(cart) if cart else None,
        restaurant_point=[order.restaurant_lat, order.restaurant_lng] if order.restaurant_lat is not None else None,
        delivery_point=[order.delivery_lat, order.delivery_lng] if order.delivery_lat is not None else None,
        route=json.loads(order.route_json) if order.route_json else None,
        route_source=order.route_source,
        rider_progress=t.progress,  # delivery_sim: 0 until picked up, then steady, 1 at the door
    )


def order_summary(session: Session, order: Order, viewer: User, now: datetime) -> OrderSummary:
    t = trip(order, now)
    people = json.loads(order.people_json)
    cart = session.get(Cart, order.cart_id)
    return OrderSummary(
        id=order.id,
        restaurant_name=order.restaurant_name,
        restaurant_emoji=order.restaurant_emoji,
        placed_label=f"{order.placed_at.strftime('%a %d %b')} · {format_time(order.placed_at)}",
        total=order.total,
        my_share=my_share(people, viewer.id),
        people_count=len(people),
        status_label=status_label(t),
        delivered=t.delivered,
        planned_in_label=lobby.planned_in_label(cart) if cart else None,
    )


def live_order(session: Session, user: User, now: datetime) -> Optional[LiveOrder]:
    """My squad's newest order that is still on its way, for the bar on every page.
    Only the last few orders are checked: anything older has long been delivered."""
    for order in orders_of(session, user, limit=3):
        t = trip(order, now)
        if t.delivered:
            continue
        cart = session.get(Cart, order.cart_id)
        return LiveOrder(
            id=order.id,
            cart_code=cart.code if cart else "",
            restaurant_name=order.restaurant_name,
            restaurant_emoji=order.restaurant_emoji,
            stage_label=delivery_sim.STAGE_LABELS[t.stage],
            minutes_left=t.minutes_left,
        )
    return None
