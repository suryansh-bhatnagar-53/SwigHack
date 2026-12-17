"""Order placement, tracking and history (Phase 6). Owner: Person B.

Planned endpoints:
    POST  /api/carts/{code}/order   {host_confirmed, place_anyway} -> host only, cart must be locked
    GET   /api/orders               my past orders (as host or member), with my share
    GET   /api/orders/{id}          order + simulated delivery status (services/delivery_sim.py)
    PATCH /api/orders/{id}/speed    demo speed-up toggle

Safety: in mock mode no real order is ever sent. In live mode the provider refuses
unless ALLOW_REAL_ORDERS=true AND host_confirmed=true.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["orders"])
