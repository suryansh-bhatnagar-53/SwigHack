"""MockProvider: serves fictional restaurants and menus from app/mock_data/*.json.

All names, dishes and places in the JSON are invented (no real Swiggy listings or brands).
This is the only file in the app that reads mock_data/.
"""
import json
import uuid
from pathlib import Path
from typing import Optional

from ..schemas import MenuItem, PlaceOrderRequest, PlaceOrderResult, Restaurant
from .base import DataProvider

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"


def _load_json(file_name: str):
    with open(MOCK_DIR / file_name, encoding="utf-8") as f:
        return json.load(f)


class MockProvider(DataProvider):
    name = "mock"

    def __init__(self):
        # Read the files once at startup; they don't change while the server runs.
        # Pydantic checks every record, so a typo in the JSON fails loudly here.
        self._restaurants = [Restaurant(**r) for r in _load_json("restaurants.json")]
        self._menu_items = [MenuItem(**m) for m in _load_json("menus.json")]

    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        # Phase 1: return everything. Phase 2 adds distance (services/geo.py) and an 8 km limit.
        return list(self._restaurants)

    def get_restaurant(self, restaurant_id: str) -> Optional[Restaurant]:
        for restaurant in self._restaurants:
            if restaurant.id == restaurant_id:
                return restaurant
        return None

    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        return [item for item in self._menu_items if item.restaurant_id == restaurant_id]

    def place_order(self, request: PlaceOrderRequest) -> PlaceOrderResult:
        # Nothing is sent anywhere: we only make up an order id.
        return PlaceOrderResult(provider_order_id=f"MOCK-{uuid.uuid4().hex[:8].upper()}", status="placed")
