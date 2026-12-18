"""The ONE interface the app uses to get restaurant data (READ-ONLY).

Routes and services call these methods and never open JSON files or call Swiggy directly.
Which class answers is decided once, by DATA_MODE in .env (see providers/__init__.py).

There is deliberately no "place order" method (removed in Phase 6): orders are simulated in our
own database (services/order_logic.py), so no code path can send an order to Swiggy.

    DataProvider (this file)
      ├── MockProvider        reads mock_data/*.json           DATA_MODE=mock
      └── SwiggyMCPProvider   Swiggy's MCP server, read-only   DATA_MODE=live
                              or its recorded answers          DATA_MODE=replay
"""
import re
from abc import ABC, abstractmethod
from typing import Optional

from ..schemas import MenuExtras, MenuItem, Restaurant


class DataProvider(ABC):
    name: str = "base"  # "mock", "live" or "replay"; shown in /api/health and the footer

    @abstractmethod
    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        """Restaurants that deliver to this location."""

    @abstractmethod
    def search_restaurants(self, query: str, lat: float, lng: float) -> list[Restaurant]:
        """Restaurants for one search word, e.g. "biryani" (Phase 6.7: "Plan our order")."""

    @abstractmethod
    def get_restaurant(
        self, restaurant_id: str, lat: Optional[float] = None, lng: Optional[float] = None
    ) -> Optional[Restaurant]:
        """One restaurant, or None if the id is unknown. lat/lng = the delivery location, when known:
        mock restaurants move to sit around a far-away pin (MOCK_FOLLOWS_LOCATION); Swiggy ignores it."""

    @abstractmethod
    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        """All menu items of a restaurant (empty list if unknown)."""

    def get_menu_extras(self, restaurant_id: str) -> MenuExtras:
        """Extras for the menu page (dishes the provider didn't send, coupons). Mock has none."""
        return MenuExtras()


def text_matches(query: str, *texts: str) -> bool:
    """Our own simple search, for data we already have (mock, or recorded Swiggy answers):
    True if any word of the query (3+ letters) appears in any of the texts.
    "paneer rolls" matches "Paneer Tikka Roll" (via "paneer") and the cuisine "Rolls"."""
    words = [w for w in re.findall(r"[a-z]+", query.lower()) if len(w) >= 3]
    haystack = " ".join(texts).lower()
    singular = [w[:-1] if w.endswith("s") and len(w) > 3 else w for w in words]  # "momos" -> "momo"
    return any(word in haystack for word in words + singular)
