"""API tests for routes/discovery.py (uses the `client` fixture from conftest.py)."""
from datetime import datetime, timedelta

import pytest

from app.services import clock, geo, time_filter
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
# The first hostel with a gate time in campus.json (tests read it, so editing campus.json is safe).
HOSTEL = next(spot for spot in get_campus().spots if spot.gate_closes)
AT_HOSTEL = {"lat": HOSTEL.lat, "lng": HOSTEL.lng}
GATE_PARAMS = {**AT_HOSTEL, "need_by": "gate", "gate_spot": HOSTEL.id}
NOT_A_HOSTEL = next(spot for spot in get_campus().spots if not spot.gate_closes)


@pytest.fixture
def frozen_clock(monkeypatch):
    """Freeze REAL time at 3:00 PM so a test decides exactly how many minutes pass.

    Then clock.start_demo_clock("20:30") works like DEMO_CLOCK=20:30 in .env:
    the app clock shows 8:30 PM and moves when the test moves real time forward.
    """
    real = {"now": datetime(2026, 12, 18, 15, 0)}
    monkeypatch.setattr(clock, "real_now", lambda: real["now"])
    yield real
    clock.start_demo_clock("")  # back to real time for the other tests


def tonight_at(hhmm: str) -> datetime:
    hour, minute = clock.parse_hhmm(hhmm)
    return datetime(2026, 12, 18, hour, minute)


def cards_by_id(response) -> dict:
    assert response.status_code == 200, response.text
    return {card["id"]: card for card in response.json()["restaurants"]}


# --- Phase 2: discovery ---------------------------------------------------------


def test_campus_endpoint_lists_spots_and_class_slots(client):
    body = client.get("/api/campus").json()
    assert len(body["spots"]) >= 4
    assert "09:00" in body["class_slots"]


def test_restaurant_list_has_distance_eta_and_open_status(client):
    response = client.get("/api/restaurants", params=NEAR)
    assert response.status_code == 200
    body = response.json()
    assert body["deadline"] is None  # no need_by -> no deadline and no badges
    assert len(body["restaurants"]) == 15
    for card in body["restaurants"]:
        assert card["eta_low"] <= card["eta_minutes"] <= card["eta_high"]
        assert card["eta_label"] == f"{card['eta_low']}–{card['eta_high']} min"
        assert isinstance(card["is_open"], bool)
        assert card["badge"] is None


def test_distance_shown_is_the_road_estimate(client):
    card = cards_by_id(client.get("/api/restaurants", params=NEAR))["r-butter-and-bones"]
    straight = geo.haversine_km(CENTRE.lat, CENTRE.lng, card["lat"], card["lng"])
    assert card["distance_km"] == round(straight * 1.35, 1)
    assert card["eta_minutes"] == geo.eta_minutes(card["prep_minutes"], straight * 1.35)


def test_far_away_location_gets_no_restaurants(client):
    body = client.get("/api/restaurants", params={"lat": CENTRE.lat + 1, "lng": CENTRE.lng}).json()
    assert body["restaurants"] == []  # ~111 km away: outside the mock delivery radius


def test_bad_coordinates_are_rejected(client):
    assert client.get("/api/restaurants", params={"lat": 200, "lng": 0}).status_code == 422


def test_menu_sections_come_in_order_and_are_never_empty(client):
    body = client.get("/api/restaurants/r-dosa-dynamics", params=NEAR).json()
    names = [section["name"] for section in body["sections"]]
    assert names[0] == "Recommended"
    assert names == ["Recommended"] + [n for n in ["Starters", "Mains", "Combos", "Desserts", "Drinks"] if n in names]
    assert all(section["items"] for section in body["sections"])
    assert body["restaurant"]["name"] == "Dosa Dynamics"


def test_unknown_restaurant_is_a_friendly_404(client):
    response = client.get("/api/restaurants/r-does-not-exist", params=NEAR)
    assert response.status_code == 404
    assert "couldn't find" in response.json()["detail"]


def test_location_resolve_falls_back_when_far_away(client):
    body = client.get("/api/location/resolve", params={"lat": CENTRE.lat + 5, "lng": CENTRE.lng}).json()
    assert body["source"] == "campus_default"


# --- Phase 3: deadlines and badges ----------------------------------------------


def test_badge_goes_green_then_tight_then_late_as_the_demo_clock_ticks(client, frozen_clock):
    """The page-left-open case: same request, later clock -> the badge must change."""
    gate = tonight_at(HOSTEL.gate_closes)

    # Pick a restaurant that stays open from an hour before the gate closes until well after.
    clock.start_demo_clock((gate - timedelta(hours=1)).strftime("%H:%M"))
    cards = cards_by_id(client.get("/api/restaurants", params=GATE_PARAMS))
    target = next(
        card
        for card in cards.values()
        if time_filter.is_open_at(card["opens_at"], card["closes_at"], gate - timedelta(hours=1))
        and time_filter.is_open_at(card["opens_at"], card["closes_at"], gate + timedelta(minutes=30))
    )
    eta_high = target["eta_high"]

    # DEMO_CLOCK = gate time minus (ETA + 11 min): food would arrive with 11 min spare -> 🟢
    clock.start_demo_clock((gate - timedelta(minutes=eta_high + time_filter.TIGHT_SPARE_MIN + 1)).strftime("%H:%M"))
    response = client.get("/api/restaurants", params=GATE_PARAMS)
    assert response.json()["deadline"]["status"] == "upcoming"
    assert cards_by_id(response)[target["id"]]["badge"] == "ok"

    frozen_clock["now"] += timedelta(minutes=2)  # 2 minutes pass: 9 min spare -> 🟠
    card = cards_by_id(client.get("/api/restaurants", params=GATE_PARAMS))[target["id"]]
    assert card["badge"] == "tight"
    assert card["badge_label"].startswith("🟠 Tight")

    frozen_clock["now"] += timedelta(minutes=10)  # 10 more: food would arrive 1 min late -> 🔴
    card = cards_by_id(client.get("/api/restaurants", params=GATE_PARAMS))[target["id"]]
    assert card["badge"] == "late"

    # The restaurant page follows the same clock.
    detail = client.get(f"/api/restaurants/{target['id']}", params=GATE_PARAMS).json()
    assert detail["restaurant"]["badge"] == "late"


def test_after_the_gate_closes_every_restaurant_is_late(client, frozen_clock):
    clock.start_demo_clock((tonight_at(HOSTEL.gate_closes) + timedelta(minutes=20)).strftime("%H:%M"))
    body = client.get("/api/restaurants", params=GATE_PARAMS).json()
    assert body["deadline"]["status"] == "passed"
    assert "closed at" in body["deadline"]["message"]
    assert {card["badge"] for card in body["restaurants"]} == {"late"}


def test_class_and_custom_deadlines(client, frozen_clock):
    clock.start_demo_clock("10:30")
    body = client.get("/api/restaurants", params={**NEAR, "need_by": "class"}).json()
    assert body["deadline"]["status"] == "upcoming"
    assert body["now_label"] == "10:30 AM"

    body = client.get("/api/restaurants", params={**NEAR, "need_by": "custom", "by": "11:00"}).json()
    assert body["deadline"]["minutes_left"] == 30
    assert body["deadline"]["message"] == "30 min left"


@pytest.mark.parametrize(
    "params",
    [
        {"need_by": "gate"},  # no hostel picked
        {"need_by": "gate", "gate_spot": NOT_A_HOSTEL.id},  # not a hostel: no gate time
        {"need_by": "custom", "by": "9pm"},  # not HH:MM
        {"need_by": "lunch"},  # not a deadline kind
    ],
)
def test_bad_need_by_is_a_clear_422(client, params):
    response = client.get("/api/restaurants", params={**NEAR, **params})
    assert response.status_code == 422
