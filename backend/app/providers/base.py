"""The ONE interface the app uses to get restaurant data and place orders.

Routes and services call these methods and never open JSON files or call Swiggy directly.
Which class answers is decided once, by DATA_MODE in .env (see providers/__init__.py).

    DataProvider (this file)
      ├── MockProvider        reads mock_data/*.json        DATA_MODE=mock
      └── SwiggyMCPProvider   talks to Swiggy's MCP server  DATA_MODE=live (Phase 6.5)
"""
from abc import ABC, abstractmethod
from typing import Optional

from ..schemas import MenuItem, PlaceOrderRequest, PlaceOrderResult, Restaurant


class DataProvider(ABC):
    name: str = "base"  # "mock" or "live"; shown in /api/health and the footer

    @abstractmethod
    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        """Restaurants that deliver to this location."""

    @abstractmethod
    def get_restaurant(self, restaurant_id: str) -> Optional[Restaurant]:
        """One restaurant, or None if the id is unknown."""

    @abstractmethod
    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        """All menu items of a restaurant (empty list if unknown)."""

    @abstractmethod
    def place_order(self, request: PlaceOrderRequest) -> PlaceOrderResult:
        """Place an order. MockProvider only pretends; the live one is locked behind ALLOW_REAL_ORDERS."""

    # Later: track_order(order_id) -> status, once we know what Swiggy's MCP offers.
