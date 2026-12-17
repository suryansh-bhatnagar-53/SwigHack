"""Solo + group cart routes, bill and manual pay (Phases 4-5). Owner: Person C.

Planned endpoints (all need login):
    POST   /api/carts                          start a cart (solo or group) at one restaurant
    GET    /api/carts/mine                     my open cart, if any
    GET    /api/carts/{code}                   full cart view; the frontend polls this every 2.5 s
    POST   /api/carts/{code}/join | /leave
    POST   /api/carts/{code}/items             add an item (tagged with who added it)
    PATCH  /api/carts/{code}/items/{item_id}   quantity, shared on/off, shared_with
    DELETE /api/carts/{code}/items/{item_id}   own items; the host can remove anyone's
    PATCH  /api/carts/{code}/me                my "Need it by" deadline
    POST   /api/carts/{code}/lock | /unlock | /cancel      host only
    GET    /api/carts/{code}/bill              bill + each member's share (services/bill_split.py)
    POST   /api/carts/{code}/paid              member: "I've paid"
    POST   /api/carts/{code}/members/{user_id}/received    host: "Received ✓"

The server enforces the rules (only host locks/places, locked carts can't change),
not just the UI.

Leaving (decided 17 Dec): leaving deletes the member's CartMember row and their items, and
removes them from shared items. It is BLOCKED (409 with a clear message) once the cart is
locked, or once the member's pay_status is "marked_paid" or "received". The UI hides the
Leave button in those cases. The host can't leave; the host cancels the cart instead.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["carts"])
