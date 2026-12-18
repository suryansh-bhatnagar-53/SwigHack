"""The road route on the tracking map (services/road_route.py), frozen on the order when placed.
TomTom is ALWAYS faked: `tomtom.fetch_json` is replaced, so no test touches the network."""
import logging
import time
import urllib.error
from datetime import timedelta

import pytest

from app import config
from app.services import clock, delivery_sim, road_route, tomtom
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
WHERE = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
TAWA = "r-tawa-tales"  # mock data: open 07:00-23:30


def polyline_answer(points):
    # Shape from TomTom's docs: routes[].legs[].points[] = {latitude, longitude} (+ summaries)
    return {"formatVersion": "0.0.12", "routes": [{
        "summary": {"lengthInMeters": 1800, "travelTimeInSeconds": 300, "trafficDelayInSeconds": 0},
        "legs": [{"summary": {"lengthInMeters": 1800}, "points": [{"latitude": a, "longitude": b} for a, b in points]}],
    }]}


class FakeTomTom:
    def __init__(self):
        self.urls = []
        self.points = [(30.2700 + i / 10000, 77.9900 + i / 10000) for i in range(20)]
        self.fail = None
        self.sleep = 0.0

    def __call__(self, url):
        self.urls.append(url)
        if self.sleep:
            time.sleep(self.sleep)
        if self.fail:
            raise self.fail
        if "routeRepresentation=summaryOnly" in url:  # the cards' traffic lookups (services/traffic.py)
            return polyline_answer([])
        return polyline_answer(self.points)


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock


@pytest.fixture
def fake(monkeypatch, tmp_path):
    fake = FakeTomTom()
    monkeypatch.setattr(tomtom, "fetch_json", fake)
    monkeypatch.setattr(tomtom, "USAGE_FILE", tmp_path / "usage.json")
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "test-key")
    monkeypatch.setattr(config, "TOMTOM_DAILY_CAP", 2000)
    tomtom.reset_for_tests()
    yield fake
    tomtom.reset_for_tests()


def order_from_tawa(client, login) -> dict:
    """Riya orders one dish from Tawa Tales (mock) to Main Gate, via the confirm screen."""
    riya = login("riya")
    code = client.post("/api/carts", json={"restaurant_id": TAWA, "mode": "solo", **WHERE}, headers=riya).json()["code"]
    sections = client.get(f"/api/restaurants/{TAWA}", params=NEAR).json()["sections"]
    dish = sections[0]["items"][0]["id"]
    assert client.post(f"/api/carts/{code}/items", json={"menu_item_id": dish}, headers=riya).status_code == 201
    assert client.post(f"/api/carts/{code}/lock", headers=riya).status_code == 200
    placed = client.post(f"/api/carts/{code}/order", json={"host_confirmed": True}, headers=riya)
    assert placed.status_code == 201, placed.text
    return {**placed.json(), "headers": riya}


def route_calls(fake) -> list[str]:
    return [u for u in fake.urls if "routeRepresentation=polyline" in u]


def test_a_mock_order_freezes_tomtoms_road_route(client, login, fake):
    order = order_from_tawa(client, login)
    assert order["route_source"] == "tomtom"
    route = order["route"]
    assert route[0] == order["restaurant_point"] and route[-1] == order["delivery_point"] == [CENTRE.lat, CENTRE.lng]
    assert route[1:-1] == [[round(a, 5), round(b, 5)] for a, b in fake.points]
    [url] = route_calls(fake)  # asked ONCE, when placing
    for param in ("traffic=true", "departAt=now", "travelMode=car", "routeRepresentation=polyline"):
        assert param in url
    # Polling the order never asks TomTom again: the route is frozen on it.
    client.get(f"/api/orders/{order['id']}", headers=order["headers"])
    assert len(route_calls(fake)) == 1


def test_long_routes_are_simplified_to_300_points_keeping_both_ends():
    points = [[i, i] for i in range(1000)]
    short = road_route.simplify(points)
    assert len(short) == road_route.MAX_POINTS and short[0] == [0, 0] and short[-1] == [999, 999]
    assert road_route.simplify(points[:10]) == points[:10]


def test_a_huge_detour_is_not_believed_and_falls_back_to_a_straight_line(client, login, fake):
    # TomTom found no road near a (fictional) restaurant: 20 km away and back for a ~2 km trip.
    fake.points = [(30.27, 77.99), (30.10, 77.85), (30.27, 77.99)]
    order = order_from_tawa(client, login)
    assert order["route_source"] == "straight" and len(order["route"]) == 2


def test_without_a_key_the_route_is_a_straight_line(client, login, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "")
    order = order_from_tawa(client, login)
    assert order["route_source"] == "straight"
    assert order["route"] == [order["restaurant_point"], order["delivery_point"]]


def test_a_tomtom_error_still_places_the_order_with_a_straight_line(client, login, fake, caplog):
    fake.fail = urllib.error.HTTPError("https://api.tomtom.com", 500, "Server error", {}, None)
    with caplog.at_level(logging.INFO):
        order = order_from_tawa(client, login)
    assert order["route_source"] == "straight" and len(order["route"]) == 2
    ours = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("squadsync"))
    assert "routing failed" in ours  # our log names the API and the error...
    assert str(CENTRE.lat)[:5] not in ours and str(CENTRE.lng)[:5] not in ours  # ...never coordinates


def test_a_slow_tomtom_doesnt_hold_up_the_order(client, login, fake, monkeypatch):
    monkeypatch.setattr(road_route, "ROUTE_WAIT_SECONDS", 0.2)
    monkeypatch.setattr("app.services.traffic.PAGE_WAIT_SECONDS", 0.05)  # the menu page's traffic too
    fake.sleep = 1.0
    started = time.monotonic()
    order = order_from_tawa(client, login)
    assert order["route_source"] == "straight"
    assert time.monotonic() - started < 8  # several page loads, but the order itself didn't wait 1 s+


def test_a_swiggy_restaurant_gets_no_route_and_no_invented_point():
    assert road_route.route_for_order(None, None, CENTRE.lat, CENTRE.lng) == (None, None)


def test_rider_progress_per_stage(client, login, fake, evening):
    order = order_from_tawa(client, login)
    url, headers = f"/api/orders/{order['id']}", order["headers"]
    assert order["stage"] == "placed" and order["rider_progress"] == 0  # waits at the restaurant
    prep = order["eta_breakdown"]["cooking_min"]
    cook_end, pickup_end, total = delivery_sim.timeline(prep, order["eta_breakdown"]["planned_min"])

    evening["now"] += timedelta(seconds=cook_end)  # DEMO_SPEED 60: 1 s = 1 simulated minute
    picked = client.get(url, headers=headers).json()
    assert picked["stage"] == "picked_up" and picked["rider_progress"] == 0

    evening["now"] += timedelta(seconds=pickup_end - cook_end + (total - pickup_end) / 2)
    riding = client.get(url, headers=headers).json()
    assert riding["stage"] == "on_the_way" and riding["rider_progress"] == pytest.approx(0.5, abs=0.01)
    assert riding["rider_progress"] == riding["progress"]

    evening["now"] += timedelta(seconds=total)
    done = client.get(url, headers=headers).json()
    assert done["delivered"] and done["rider_progress"] == 1
