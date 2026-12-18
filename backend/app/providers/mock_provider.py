"""MockProvider: serves fictional restaurants and menus from app/mock_data/*.json.

All names, dishes and places in the JSON are invented (no real Swiggy listings or brands).
This is the only file in the app that reads mock_data/.

Any city (UI Step 3): the JSON places the restaurants around our campus. When the delivery pin is
far from campus and MOCK_FOLLOWS_LOCATION is on, we move copies of them (in memory, never the file)
so each sits the same distance and direction from the pin as it does from the campus centre.
Near campus nothing moves, so campus demos and tests see the real JSON positions.
"""
import json
from pathlib import Path
from typing import Optional

from ..schemas import MenuItem, Restaurant
from .. import config
from ..services import campus, geo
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

    def follows_pin(self, lat: float, lng: float) -> bool:
        """True when the restaurants are moved to this pin (far from campus, setting on)."""
        return config.MOCK_FOLLOWS_LOCATION and not campus.is_near_campus(lat, lng)

    def _placed(self, restaurant: Restaurant, lat: Optional[float], lng: Optional[float]) -> Restaurant:
        """The restaurant as seen from this delivery location: moved next to a far pin, else as in the JSON."""
        if lat is None or lng is None or not self.follows_pin(lat, lng):
            return restaurant
        centre = campus.get_campus().centre
        moved_lat, moved_lng = geo.shift_point(restaurant.lat, restaurant.lng, (centre.lat, centre.lng), (lat, lng))
        return restaurant.model_copy(update={"lat": moved_lat, "lng": moved_lng})

    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        placed = [self._placed(r, lat, lng) for r in self._restaurants]
        return [r for r in placed if geo.haversine_km(lat, lng, r.lat, r.lng) <= DELIVERY_RADIUS_KM]

    def search_restaurants(self, query: str, lat: float, lng: float) -> list[Restaurant]:
        """A word matches a restaurant's name, a cuisine, or one of its dishes ("momos")."""
        return [
            r for r in self.list_restaurants(lat, lng)
            if text_matches(query, r.name, *r.cuisines, *(i.name for i in self._menu_items if i.restaurant_id == r.id))
        ]

    def get_restaurant(
        self, restaurant_id: str, lat: Optional[float] = None, lng: Optional[float] = None
    ) -> Optional[Restaurant]:
        for restaurant in self._restaurants:
            if restaurant.id == restaurant_id:
                return self._placed(restaurant, lat, lng)
        return None

    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        return [item for item in self._menu_items if item.restaurant_id == restaurant_id]
