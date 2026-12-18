"""Live Swiggy data (Phase 6.5): mapping, caching, replay and the fallback chain.

The samples below use Swiggy's REAL field names (seen 18 Dec 2026, see docs/swiggy_mcp_tools.md)
with made-up restaurants and dishes. No test touches the network: a fake client stands in.
"""
import json
from datetime import datetime

import pytest

from app import config
from app.main import app
from app.providers import get_provider, swiggy_mapping
from app.providers.live_fixtures import Fixtures
from app.providers.mcp_client import McpError, ToolError
from app.providers.swiggy_mcp_provider import SwiggyMCPProvider
from app.services.ai_mediator import plan_prompt
from app.services.campus import get_campus
from app.services.cards import to_card
from app.services.squad_planner import Candidate, Diner

CENTRE = get_campus().centre
ADDRESS_ID = "test-address-id"

SEARCH = {
    "restaurants": [
        {
            "id": "1001", "name": "Test Biryani Point (Ad)", "cuisines": ["Biryani", "Mughlai"],
            "avgRating": 4.2, "totalRatings": "3.3K+", "costForTwo": "₹400 for two", "areaName": "Test Nagar",
            "distanceKm": 5, "deliveryTimeMinutes": 42, "deliveryTimeRange": "35-40 MINS",
            "imageUrl": "https://example.invalid/1.jpg", "availabilityStatus": "OPEN", "freeDelivery": "FREE DELIVERY",
        },
        {
            "id": "1002", "name": "Test Veg Thali", "cuisines": ["North Indian"], "costForTwo": "₹150 for two",
            "areaName": "Test Nagar", "distanceKm": 1.3, "deliveryTimeMinutes": 23, "deliveryTimeRange": "20-25 MINS",
            "imageUrl": "https://example.invalid/2.jpg", "availabilityStatus": "UNAVAILABLE", "veg": True,
        },
    ],
    "dishes": [], "total": 2, "query": "biryani", "hasMore": False, "nextOffset": 2,
}

DOSA = {"id": "9001", "name": "Masala Dosa", "price": 157.5, "inStock": 1, "isVeg": True, "isBestseller": True,
        "hasVariants": False, "hasAddons": True, "description": "Crisp.", "imageUrl": "https://example.invalid/d.jpg"}
MUTTON = {"id": "9002", "name": "Mutton Biryani", "price": 523.95, "isVeg": False, "hasVariants": False,
          "hasAddons": True, "description": "", "imageUrl": "https://example.invalid/m.jpg"}  # no inStock
EGG = {"id": "9003", "name": "Egg Biryani", "price": 300, "inStock": 1, "hasVariants": False,
       "hasAddons": False, "description": "", "imageUrl": "https://example.invalid/e.jpg"}  # no isVeg
COMBO = {"id": "9004", "name": "Thali Combo", "price": 262.5, "inStock": 1, "isVeg": True, "hasVariants": False,
         "hasAddons": False, "description": "", "imageUrl": "https://example.invalid/c.jpg"}

MENU_PAGE = {
    "restaurant": {
        "id": "1001", "name": "Test Biryani Point", "city": "Test City", "areaName": "Test Nagar",
        "cuisines": ["Biryani"], "avgRating": 4.2, "avgRatingString": "4.2", "totalRatingsString": "3.3K+ ratings",
        "costForTwoMessage": "₹400 for two", "isOpen": True, "deliveryTime": 29, "slaString": "25-30 MINS",
        "address": "1 Test Road", "imageUrl": "https://example.invalid/r.jpg",
    },
    "categories": [
        {"title": "Recommended", "totalItems": 12, "hasMoreItems": True, "items": [DOSA]},
        {"title": "Biryanis", "categoryId": "1", "totalItems": 2, "hasMoreItems": False, "items": [MUTTON, EGG]},
        {"title": "Desserts", "categoryId": "3", "totalItems": 1, "hasMoreItems": False, "items": [DOSA]},
        {"title": "Combos", "categoryId": "2", "totalItems": 1, "subcategories": [{"items": [COMBO]}]},
    ],
    "totalCategories": 4, "page": 1, "pageSize": 8, "hasMore": False,
}
COUPONS = {"status_message": "done successfully", "coupon_sections": [],
           "summary": {"total_coupons": 0, "applicable_coupons": 0, "sections_count": 0, "filter_applied": "COD only"}}
ANSWERS = {"search_restaurants": SEARCH, "get_restaurant_menu": MENU_PAGE, "fetch_food_coupons": COUPONS}


class FakeClient:
    """Answers like Swiggy (or fails like it), and remembers every call."""

    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if self.error:
            raise self.error
        return ANSWERS[name]


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """make(mode, error) -> (provider, fake client). One search word, an address id, empty recordings."""
    monkeypatch.setattr(config, "LIVE_SEARCH_QUERIES", ["biryani"])
    monkeypatch.setattr(config, "SWIGGY_ADDRESS_ID", ADDRESS_ID)
    fixtures = Fixtures(tmp_path / "live_fixtures")

    def make(mode="live", error=None):
        client = FakeClient(error)
        return SwiggyMCPProvider(mode=mode, client=client, fixtures=fixtures), client

    return make


# --- Mapping ------------------------------------------------------------------------------
def test_search_result_maps_to_our_restaurant():
    r = swiggy_mapping.restaurant_from_search(SEARCH["restaurants"][0], "live")
    assert r.name == "Test Biryani Point"  # " (Ad)" dropped
    assert (r.cost_for_two, r.rating, r.rating_count, r.locality) == (400, 4.2, 3300, "Test Nagar")
    assert r.pure_veg is False and r.offer == "Free delivery" and r.emoji == "🍛"
    # deliveryTimeMinutes (42) is above the range (35-40): the window stretches to 42.
    assert (r.swiggy.eta_low, r.swiggy.eta_high, r.swiggy.eta_minutes) == (35, 42, 42)
    assert r.swiggy.is_open is True and r.swiggy.distance_km == 5
    assert r.lat is None and r.opens_at is None and r.data_source == "live"


def test_unavailable_new_veg_restaurant():
    r = swiggy_mapping.restaurant_from_search(SEARCH["restaurants"][1], "replay")
    assert r.swiggy.is_open is False  # UNAVAILABLE counts as closed
    assert r.rating is None and r.rating_count == 0  # new: no rating yet
    assert r.pure_veg is True and r.offer is None


def test_restaurant_without_a_delivery_time_is_skipped():
    raw = {**SEARCH["restaurants"][0], "deliveryTimeMinutes": None, "deliveryTimeRange": ""}
    assert swiggy_mapping.restaurant_from_search(raw, "live") is None


def test_menu_dishes_prices_veg_stock_and_missing_counts():
    items, more = swiggy_mapping.menu_items(MENU_PAGE["categories"], "1001", "live")
    by_id = {item.id: item for item in items if item.section != "Recommended"}
    assert by_id["9002"].price == 524 and by_id["9004"].price == 263  # half up: 523.95, 262.5
    assert [i.price for i in items if i.id == "9001"] == [158, 158]  # 157.5, in Recommended AND Desserts
    assert by_id["9003"].is_veg is False  # no isVeg (egg) -> non-veg
    assert by_id["9002"].in_stock is False and by_id["9003"].in_stock is True  # no inStock -> sold out
    assert by_id["9004"].section == "Combos"  # dishes from subcategories[] go under the category
    assert more == {"Recommended": 11}  # 12 dishes, Swiggy sent 1


def test_the_sold_out_rule_is_a_one_line_flip(monkeypatch):
    monkeypatch.setattr(swiggy_mapping, "MISSING_IN_STOCK_MEANS_SOLD_OUT", False)
    assert swiggy_mapping.in_stock(MUTTON) is True


def test_half_up_rounding_and_helpers():
    assert [swiggy_mapping.whole_rupees(p) for p in (0.5, 2.5, 157.49, 99)] == [1, 3, 157, 99]  # round() gives 0, 2
    assert swiggy_mapping.count_from("85K+") == 85000 and swiggy_mapping.count_from("338") == 338
    assert swiggy_mapping.emoji_for("Grilled Steak") == "🍽️"  # "tea" must not match "steak"
    assert swiggy_mapping.emoji_for("Test House", "South Indian", "Biryani") == "🫓"  # first cuisine wins


def test_coupons_line_only_when_swiggy_has_coupons():
    assert swiggy_mapping.coupons_from(COUPONS) is None  # 0 coupons → no 🎟️ line
    some = {"summary": {"total_coupons": 2, "applicable_coupons": 1, "filter_applied": "COD only"}}
    summary = swiggy_mapping.coupons_from(some)
    assert (summary.total, summary.applicable, summary.filter_label) == (2, 1, "COD only")
    assert summary.message == "Swiggy has 2 coupons here, 1 applicable (COD only). See them in the Swiggy app."


# --- Provider: live, cache, recordings, fallback ------------------------------------------
def test_live_answers_are_recorded_without_anything_about_the_user(setup, tmp_path):
    provider, client = setup()
    restaurants = provider.list_restaurants(CENTRE.lat, CENTRE.lng)
    provider.get_menu("1001")
    provider.get_menu_extras("1001")

    assert [r.data_source for r in restaurants] == ["live", "live"]
    assert ("get_restaurant_menu", {"restaurantId": "1001", "addressId": ADDRESS_ID, "page": 1, "pageSize": 8}) in client.calls
    recorded = {path.relative_to(tmp_path).as_posix(): path.read_text(encoding="utf-8")
                for path in (tmp_path / "live_fixtures").rglob("*.json")}
    assert sorted(recorded) == ["live_fixtures/coupons/1001.json", "live_fixtures/menu/1001.json",
                                "live_fixtures/search/biryani.json"]
    everything = "".join(recorded.values())
    assert ADDRESS_ID not in everything and str(round(CENTRE.lat, 2)) not in everything


def test_answers_are_cached(setup):
    provider, client = setup()
    for _ in range(3):
        provider.list_restaurants(CENTRE.lat, CENTRE.lng)
        provider.get_restaurant("1001")  # the cart screen asks for this every 2.5 s
    assert [name for name, _ in client.calls] == ["search_restaurants", "get_restaurant_menu"]


def test_search_uses_a_1_km_grid_so_nearby_spots_share_it(setup):
    provider, client = setup()
    provider.list_restaurants(30.27216, 77.98981)
    provider.list_restaurants(30.26884, 77.99314)  # ~400 m away: same grid point
    assert len(client.calls) == 1
    assert client.calls[0][1] == {"query": "biryani", "latitude": 30.27, "longitude": 77.99}


def test_swiggy_down_falls_back_to_the_recording_then_rests(setup):
    recorder, _ = setup()
    recorder.list_restaurants(CENTRE.lat, CENTRE.lng)  # records search/biryani.json

    provider, client = setup(error=McpError("Could not reach Swiggy"))
    restaurants = provider.list_restaurants(CENTRE.lat, CENTRE.lng)
    assert {r.data_source for r in restaurants} == {"replay"}
    provider.get_menu("1001")  # within the next minute: no new attempt to reach Swiggy
    assert len(client.calls) == 1


def test_refusals_in_a_row_rest_longer_and_one_answer_resets_it(setup, monkeypatch):
    # Retrying a 429 every minute keeps Swiggy's limit from resetting: 60 s, 120 s, 240 s ... 10 min.
    import app.providers.swiggy_mcp_provider as module

    now = [1000.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    provider, client = setup(error=McpError("Swiggy says too many requests (HTTP 429)"))
    rests = []
    for _ in range(6):
        now[0] = max(now[0], provider._swiggy_down_until)  # wait out the rest, then try again
        provider._cache.clear()
        provider.get_menu("1001")
        rests.append(round(provider._swiggy_down_until - now[0]))
    assert rests == [60, 120, 240, 480, 600, 600]

    client.error = None  # Swiggy answers again
    now[0] = provider._swiggy_down_until
    provider._cache.clear()
    provider.get_menu("1001")
    assert provider._failures_in_a_row == 0 and provider._rest_seconds() == 60


def test_a_refused_request_falls_back_without_resting(setup):
    provider, client = setup(error=ToolError("unknown restaurant"))
    assert provider.get_menu("1001") == []  # nothing recorded either
    provider.get_menu("1002")
    assert len(client.calls) == 2  # still asking Swiggy for other requests


def test_no_swiggy_and_no_recording_shows_mock_restaurants(setup):
    provider, _ = setup(error=McpError("down"))
    restaurants = provider.list_restaurants(CENTRE.lat, CENTRE.lng)
    assert restaurants and {r.data_source for r in restaurants} == {"mock"}


def test_replay_mode_never_calls_swiggy(setup):
    recorder, _ = setup()
    recorder.list_restaurants(CENTRE.lat, CENTRE.lng)
    recorder.get_menu("1001")

    provider, client = setup(mode="replay")
    assert {r.data_source for r in provider.list_restaurants(CENTRE.lat, CENTRE.lng)} == {"replay"}
    assert len(provider.get_menu("1001")) == 5
    assert client.calls == []


def test_missing_address_id_falls_back(setup, monkeypatch):
    provider, client = setup()
    monkeypatch.setattr(config, "SWIGGY_ADDRESS_ID", "")
    assert provider.get_menu("1001") == []
    assert client.calls == []  # refused before asking Swiggy


def test_restaurant_keeps_the_search_distance_with_the_menus_open_state(setup):
    provider, _ = setup()
    provider.list_restaurants(CENTRE.lat, CENTRE.lng)
    restaurant = provider.get_restaurant("1001")
    assert restaurant.swiggy.distance_km == 5 and restaurant.swiggy.is_open is True


def test_mock_ids_still_work_in_live_mode(setup):
    provider, client = setup()
    assert provider.get_restaurant("r-momo-lab").name == "The Momo Lab"
    assert client.calls == []


# --- Phase 6.7: search by word, and what the AI may see ----------------------------------
def test_search_by_word_live_then_offline_from_the_recordings(setup):
    live, _ = setup()
    assert [r.name for r in live.search_restaurants("biryani", CENTRE.lat, CENTRE.lng)] == ["Test Biryani Point", "Test Veg Thali"]

    replay, client = setup(mode="replay")
    # A word nobody searched for while recording: matched against every recorded restaurant.
    found = replay.search_restaurants("mughlai", CENTRE.lat, CENTRE.lng)
    assert [(r.name, r.data_source) for r in found] == [("Test Biryani Point", "replay")]
    assert client.calls == []


def test_the_ai_prompt_never_gets_swiggys_text_fields(setup):
    """Only structured fields go in: no descriptions, image links, addresses or offer texts."""
    provider, _ = setup()
    provider.list_restaurants(CENTRE.lat, CENTRE.lng)
    card = to_card(provider.get_restaurant("1001"), CENTRE.lat, CENTRE.lng, datetime(2026, 12, 18, 19, 0), None)
    assert card.eta_breakdown is None  # UI Step 4: Swiggy's ETA is one number, never split
    menu = provider.get_menu("1001")
    diner = Diner(ref="m1", user_id=1, name="Riya", budget=300, veg=False, cravings="")
    prompt = plan_prompt([Candidate(card=card, menu=menu)], [diner], [])
    assert "Masala Dosa" in prompt  # a dish name: structured data, inside the <data> block
    for text in ("Crisp.", "example.invalid", "Test Nagar", "1 Test Road", "3.3K+", "for two", "Free delivery", "Riya"):
        assert text not in prompt


# --- Through the API (a recorded "replay" provider swapped in) ----------------------------
@pytest.fixture
def replay_api(client, setup):
    recorder, _ = setup()
    recorder.list_restaurants(CENTRE.lat, CENTRE.lng)
    recorder.get_menu("1001")
    recorder.get_menu_extras("1001")
    provider, _ = setup(mode="replay")
    app.dependency_overrides[get_provider] = lambda: provider
    yield client
    app.dependency_overrides.clear()


def test_list_uses_swiggys_eta_and_distance_as_is(replay_api):
    params = {"lat": CENTRE.lat, "lng": CENTRE.lng, "need_by": "custom", "by": "23:59"}
    data = replay_api.get("/api/restaurants", params=params).json()
    assert data["data_source"] == "replay"
    card = next(r for r in data["restaurants"] if r["id"] == "1001")
    assert card["distance_km"] == 5  # no ROAD_FACTOR on Swiggy's distance
    assert (card["eta_low"], card["eta_high"], card["eta_label"]) == (35, 42, "35–42 min")
    assert card["opens_at_label"] is None and card["is_open"] is True


def test_menu_page_keeps_swiggys_sections_and_hides_empty_coupons(replay_api):
    data = replay_api.get("/api/restaurants/1001", params={"lat": CENTRE.lat, "lng": CENTRE.lng}).json()
    assert [s["name"] for s in data["sections"]] == ["Recommended", "Biryanis", "Desserts", "Combos"]
    assert data["sections"][0]["more_on_swiggy"] == 11
    assert data["coupons"] is None  # Swiggy had 0 coupons
    assert data["data_source"] == "replay"


@pytest.fixture
def live_api(client, setup, monkeypatch):
    """The app in live mode, talking to a fake Swiggy that remembers every call."""
    monkeypatch.setattr(config, "DATA_MODE", "live")
    provider, fake = setup(mode="live")
    app.dependency_overrides[get_provider] = lambda: provider
    yield client, fake
    app.dependency_overrides.clear()


def order_at_test_biryani_point(api, login) -> dict:
    """Riya orders a Masala Dosa from the (fake) Swiggy restaurant 1001, via the confirm screen."""
    riya = login("riya")
    where = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
    code = api.post("/api/carts", json={"restaurant_id": "1001", "mode": "solo", **where}, headers=riya).json()["code"]
    assert api.post(f"/api/carts/{code}/items", json={"menu_item_id": "9001"}, headers=riya).status_code == 201
    assert api.post(f"/api/carts/{code}/lock", headers=riya).status_code == 200
    placed = api.post(f"/api/carts/{code}/order", json={"host_confirmed": True}, headers=riya)
    assert placed.status_code == 201, placed.text
    return placed.json()


def test_a_live_order_never_calls_swiggy_to_place_it(live_api, login):
    api, fake = live_api
    api.get("/api/restaurants", params={"lat": CENTRE.lat, "lng": CENTRE.lng})
    order = order_at_test_biryani_point(api, login)
    assert order["simulated_label"] == "Simulated order — not sent to Swiggy"
    assert order["restaurant_name"] == "Test Biryani Point"
    # Only read-only tools were asked, ever (the allowlist would refuse anything else anyway).
    assert {name for name, _ in fake.calls} <= {"search_restaurants", "get_restaurant_menu", "fetch_food_coupons"}
    # Swiggy's delivery time (35-42 min): the slow end, half cooking and half riding.
    assert order["eta_label"] == "42 min"
    # Tracking map: Swiggy shares no restaurant location, so no route and no invented point.
    assert order["route"] is None and order["restaurant_point"] is None and order["route_source"] is None
    assert order["delivery_point"] == [CENTRE.lat, CENTRE.lng]


def test_a_replay_order_is_labelled_simulated_too(replay_api, login, monkeypatch):
    monkeypatch.setattr(config, "DATA_MODE", "replay")
    order = order_at_test_biryani_point(replay_api, login)
    assert order["simulated_label"] == "Simulated order — not sent to Swiggy"


def test_a_sold_out_dish_cannot_be_added(replay_api, login):
    riya = login("riya")
    where = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
    cart = replay_api.post("/api/carts", json={"restaurant_id": "1001", "mode": "solo", **where}, headers=riya)
    assert cart.status_code == 201, cart.text
    code = cart.json()["code"]
    sold_out = replay_api.post(f"/api/carts/{code}/items", json={"menu_item_id": "9002"}, headers=riya)
    assert sold_out.status_code == 409 and sold_out.json()["detail"]["code"] == "sold_out"
    added = replay_api.post(f"/api/carts/{code}/items", json={"menu_item_id": "9001"}, headers=riya)
    assert added.status_code == 201 and added.json()["items"][0]["price"] == 158
