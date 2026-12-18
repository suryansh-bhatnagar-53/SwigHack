"""Order placement, tracking and history (Phase 6). Owner: Person B.

Planned endpoints:
    POST  /api/carts/{code}/order   {host_confirmed, place_anyway} -> host only, cart must be locked
    GET   /api/orders               my past orders (as host or member), with my share
    GET   /api/orders/{id}          order + simulated delivery status (services/delivery_sim.py)
    PATCH /api/orders/{id}/speed    demo speed-up toggle

Phase 4 already adds the ORDER route with its permission checks (host only, cart locked,
restaurant open), so they are tested now; after the checks it answers 501 until Phase 6.

Safety: in mock mode no real order is ever sent. In live mode the provider refuses
unless ALLOW_REAL_ORDERS=true AND host_confirmed=true.
"""
from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..services import cart_logic as rules
from ..services import clock
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/carts/{code}/order")
def place_order(
    code: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    card, _, _ = rules.squad_card(session, cart, provider, clock.now())
    problem = rules.order_problem(cart, member, card)
    if problem:
        raise problem
    raise NotImplementedError("Placing the order arrives in Phase 6.")  # -> 501 (see main.py)
