"""The ONE interface the app uses to get restaurant data and place orders.

Routes and services call these methods and never open JSON files or call Swiggy directly.
Which class answers is decided once, by DATA_MODE in .env (see providers/__init__.py).

    DataProvider (this file)
      ├── MockProvider        reads mock_data/*.json           DATA_MODE=mock
      └── SwiggyMCPProvider   Swiggy's MCP server, read-only   DATA_MODE=live
                              or its recorded answers          DATA_MODE=replay
"""
import re
from abc import ABC, abstractmethod
from typing import Optional

from ..schemas import MenuExtras, MenuItem, PlaceOrderRequest, PlaceOrderResult, Restaurant


class DataProvider(ABC):
    name: str = "base"  # "mock", "live" or "replay"; shown in /api/health and the footer

    @abstractmethod
    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        """Restaurants that deliver to this location."""

    @abstractmethod
    def search_restaurants(self, query: str, lat: float, lng: float) -> list[Restaurant]:
        """Restaurants for one search word, e.g. "biryani" (Phase 6.7: "Plan our order")."""

    @abstractmethod
    def get_restaurant(self, restaurant_id: str) -> Optional[Restaurant]:
        """One restaurant, or None if the id is unknown."""

    @abstractmethod
    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        """All menu items of a restaurant (empty list if unknown)."""

    def get_menu_extras(self, restaurant_id: str) -> MenuExtras:
        """Extras for the menu page (dishes the provider didn't send, coupons). Mock has none."""
        return MenuExtras()

    @abstractmethod
    def place_order(self, request: PlaceOrderRequest) -> PlaceOrderResult:
        """Place an order. MockProvider only pretends; the live one is locked behind ALLOW_REAL_ORDERS."""

    # Later: track_order(order_id) -> status, once we know what Swiggy's MCP offers.


def text_matches(query: str, *texts: str) -> bool:
    """Our own simple search, for data we already have (mock, or recorded Swiggy answers):
    True if any word of the query (3+ letters) appears in any of the texts.
    "paneer rolls" matches "Paneer Tikka Roll" (via "paneer") and the cuisine "Rolls"."""
    words = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) >= 3]
    haystack = " ".join(texts).lower()
    singular = [w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words]  # "momos" -> "momo"
    return any(word in haystack for word in words + singular)
