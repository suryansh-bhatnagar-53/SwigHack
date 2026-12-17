"""SwiggyMCPProvider: STUB ONLY. Real implementation comes in Phase 6.5 (read-only).

Rules for when we build it:
1. First connect to https://mcp.swiggy.com/food, list the REAL tools and their
   input/output schemas, and show them to the team before mapping anything.
2. Never invent tool names or parameters. Every call must match a tool we listed.
3. Translate Swiggy's responses into our Restaurant / MenuItem shapes (schemas.py),
   so nothing outside this file changes.
4. Read-only: restaurant discovery and menus only. place_order stays blocked.
5. Login in live mode will be Swiggy's own OAuth (phone + OTP on Swiggy's side).
   TODO (Phase 6.5): decide how the user's Swiggy session reaches this provider.
"""
from typing import Optional

from .. import config
from ..schemas import MenuItem, PlaceOrderRequest, PlaceOrderResult, Restaurant
from .base import DataProvider

_NOT_YET = "Live Swiggy MCP mode is not built yet (Phase 6.5). Set DATA_MODE=mock in backend/.env."


class SwiggyMCPProvider(DataProvider):
    name = "live"

    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        # TODO (Phase 6.5): map to the real discovery tool, once listed from the server.
        raise NotImplementedError(_NOT_YET)

    def get_restaurant(self, restaurant_id: str) -> Optional[Restaurant]:
        # TODO (Phase 6.5): map to the real tool, once listed from the server.
        raise NotImplementedError(_NOT_YET)

    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        # TODO (Phase 6.5): map to the real menu tool, once listed from the server.
        raise NotImplementedError(_NOT_YET)

    def place_order(self, request: PlaceOrderRequest) -> PlaceOrderResult:
        # Safety gate: BOTH must be true before a real order could ever be attempted.
        # (The orders route checks host_confirmed too. Two checks on purpose.)
        if not config.ALLOW_REAL_ORDERS:
            raise PermissionError("Real orders are disabled (ALLOW_REAL_ORDERS=false).")
        if not request.host_confirmed:
            raise PermissionError("The host has not confirmed this order on the final screen.")
        # Out of scope for this prototype, even with the flag on.
        raise NotImplementedError("Placing real Swiggy orders is not part of this prototype.")
