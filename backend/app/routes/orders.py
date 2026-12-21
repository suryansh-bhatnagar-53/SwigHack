"""Order placement, tracking and history (Phase 6). Owner: Person B.

    POST /api/carts/{code}/order   {host_confirmed, place_anyway}: host only, cart locked, restaurant
                                   open, everyone's money received unless place_anyway=true, and
                                   host_confirmed=true (only the final confirm screen sends it)
    GET  /api/orders               my orders (as host or member), newest first, with my share
    GET  /api/orders/{id}          tracking: stages, rider position, ETA, deadline (squad members only)

Safety: orders are SIMULATED. Placing one saves a row in our database and closes the cart; it
never calls Swiggy (or any provider write) in any DATA_MODE. Providers are read-only and have no
"place order" method, so there is no code path that could send one.
"""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import DeadlineOwner, OrderRequest, OrderSummary, OrderView
from ..services import cart_logic as rules
from ..services import clock, order_logic, squad_chat
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/carts/{code}/order", response_model=OrderView, status_code=201)
def place_order(
    code: str,
    body: Optional[OrderRequest] = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    body = body or OrderRequest()
    now = clock.now()
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    # Reading the restaurant again (cached, read-only) is how we know it is still open.
    card, group, _ = rules.squad_card(session, cart, provider, now)
    bill = rules.current_bill(session, cart, user.id)
    problem = rules.order_problem(cart, member, card, bill, body.place_anyway)
    if problem is None:
        problem = order_logic.confirm_problem(body.host_confirmed)
    if problem:
        raise problem
    owner = None
    if group:
        owner_user = session.get(User, group[0])
        owner = DeadlineOwner(user_id=group[0], name=owner_user.name if owner_user else "Someone", deadline=group[1])
    # Tracking map: the restaurant's point, mock only (Swiggy shares no restaurant coordinates).
    restaurant = provider.get_restaurant(cart.restaurant_id, cart.delivery_lat, cart.delivery_lng)
    point = (restaurant.lat, restaurant.lng) if restaurant and restaurant.swiggy is None and restaurant.lat is not None else None
    squad_chat.add_event(session, cart, "ordered", user.id)  # saved by place()'s commit, with the order
    order = order_logic.place(session, cart, card, owner, now, restaurant_point=point)
    return order_logic.order_view(session, order, user, now)


@router.get("/orders", response_model=list[OrderSummary])
def my_orders(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    now = clock.now()
    return [order_logic.order_summary(session, order, user, now) for order in order_logic.orders_of(session, user)]


@router.get("/orders/{order_id}", response_model=OrderView)
def get_order(order_id: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    order = order_logic.get_order_for(session, order_id, user)
    return order_logic.order_view(session, order, user, clock.now())
