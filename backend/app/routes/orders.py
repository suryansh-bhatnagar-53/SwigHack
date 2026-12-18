"""Order placement, tracking and history (Phase 6). Owner: Person B.

Planned endpoints:
    POST  /api/carts/{code}/order   {host_confirmed, place_anyway} -> host only, cart must be locked
    GET   /api/orders               my past orders (as host or member), with my share
    GET   /api/orders/{id}          order + simulated delivery status (services/delivery_sim.py)
    PATCH /api/orders/{id}/speed    demo speed-up toggle

The ORDER route already runs its checks (host only, cart locked, restaurant open, and since
Phase 5 everyone's money received unless place_anyway=true), so they are tested now; after
the checks it answers 501 until Phase 6.

Safety: in mock mode no real order is ever sent. In live mode the provider refuses
unless ALLOW_REAL_ORDERS=true AND host_confirmed=true.
"""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..models import User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import OrderRequest
from ..services import cart_logic as rules
from ..services import clock
from .auth import get_current_user

router = APIRouter(prefix="/api", tags=["orders"])


@router.post("/carts/{code}/order")
def place_order(
    code: str,
    body: Optional[OrderRequest] = None,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
    provider: DataProvider = Depends(get_provider),
):
    body = body or OrderRequest()
    cart = rules.get_cart(session, code)
    member = rules.require_member(session, cart, user)
    card, _, _ = rules.squad_card(session, cart, provider, clock.now())
    bill = rules.current_bill(session, cart, user.id)
    problem = rules.order_problem(cart, member, card, bill, body.place_anyway)
    if problem:
        raise problem
    raise NotImplementedError("Placing the order arrives in Phase 6.")  # -> 501 (see main.py)
