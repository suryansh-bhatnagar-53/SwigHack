"""Food categories (app/data/categories.json + services/categories.py) and their API."""
import json
from pathlib import Path

from app.schemas import Restaurant
from app.services import categories
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"


def a_restaurant(name: str, cuisines: list[str]) -> Restaurant:
    return Restaurant(id="x", name=name, emoji="🍽️", cuisines=cuisines, pure_veg=False, cost_for_two=300)


def test_categories_endpoint_lists_them_with_photos(client):
    body = client.get("/api/categories").json()
    assert len(body) >= 10
    assert {"id", "name", "tagline", "image"} <= set(body[0])


def test_every_category_photo_exists_and_is_credited():
    credits = json.loads((PUBLIC / "images" / "credits.json").read_text(encoding="utf-8"))
    for category in categories.all_categories():
        assert (PUBLIC / category.image.lstrip("/")).is_file(), category.image
        dish_id = Path(category.image).stem
        assert f"dish:{dish_id}" in credits, category.id


def test_match_by_cuisine_or_name_keyword():
    biryani = categories.find("biryani")
    assert categories.matches(biryani, a_restaurant("Paradise Grill", ["Biryani", "Kebabs"]))
    assert categories.matches(biryani, a_restaurant("Biryani Bandits", ["Hyderabadi"]))
    assert not categories.matches(biryani, a_restaurant("Dosa Dynamics", ["South Indian"]))


def test_first_match_prefers_the_name():
    assert categories.first_match(a_restaurant("Burger Point", ["Fast Food", "Chinese"])) == "burgers"
    assert categories.first_match(a_restaurant("Somewhere", ["Chinese"])) == "noodles"
    assert categories.first_match(a_restaurant("Somewhere", ["Bakery"])) is None


def test_restaurant_list_filtered_by_category(client):
    every = client.get("/api/restaurants", params=NEAR).json()["restaurants"]
    momos = client.get("/api/restaurants", params={**NEAR, "category": "momos"}).json()["restaurants"]
    assert 0 < len(momos) < len(every)
    assert all(r["category_id"] is not None or "Tibetan" in r["cuisines"] for r in momos)
    assert all(categories.matches(categories.find("momos"), Restaurant(**r)) for r in momos)


def test_unknown_category_is_404(client):
    assert client.get("/api/restaurants", params={**NEAR, "category": "nope"}).status_code == 404
