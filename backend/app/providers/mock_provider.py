"""MockProvider: serves fictional restaurants and menus from app/mock_data/*.json.

All names, dishes and places in the JSON are invented (no real Swiggy listings or brands).
This is the only file in the app that reads mock_data/.
"""
import json
import uuid
from pathlib import Path
from typing import Optional

from ..schemas import MenuItem, PlaceOrderRequest, PlaceOrderResult, Restaurant
from ..services import geo
from .base import DataProvider, text_matches

MOCK_DIR = Path(__file__).resolve().parent.parent / "mock_data"

# Pretend delivery area: restaurants farther than this from the user don't deliver there.
DELIVERY_RADIUS_KM = 10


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
        return [r for r in self._restaurants if geo.haversine_km(lat, lng, r.lat, r.lng) <= DELIVERY_RADIUS_KM]

    def search_restaurants(self, query: str, lat: float, lng: float) -> list[Restaurant]:
        """A word matches a restaurant's name, a cuisine, or one of its dishes ("momos")."""
        return [
            r for r in self.list_restaurants(lat, lng)
            if text_matches(query, r.name, *r.cuisines, *(i.name for i in self._menu_items if i.restaurant_id == r.id))
        ]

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
