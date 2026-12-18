"""Live traffic in the ride time (UI Step 5, services/traffic.py). TomTom is ALWAYS faked here:
`tomtom.fetch_json` is replaced, so no test touches the network."""
import logging
import threading
import time
import urllib.error

import pytest

from app import config
from app.providers.mock_provider import MockProvider
from app.services import clock, tomtom, traffic
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
MOMO = "r-momo-lab"


def route_answer(delay_seconds):
    # Shape from TomTom's docs: routes[0].summary (+ legs); we read only trafficDelayInSeconds.
    return {"formatVersion": "0.0.12", "routes": [{"summary": {
        "lengthInMeters": 1147, "travelTimeInSeconds": 161 + delay_seconds, "trafficDelayInSeconds": delay_seconds},
        "legs": []}]}


class FakeRouting:
    def __init__(self):
        self.urls = []
        self.delay_seconds = 130  # 2 min 10 s -> +3 min (rounded up)
        self.fail = None
        self.sleep = 0.0
        self._lock = threading.Lock()

    def __call__(self, url):
        with self._lock:
            self.urls.append(url)
        if self.sleep:
            time.sleep(self.sleep)
        if self.fail:
            raise self.fail
        return route_answer(self.delay_seconds)


@pytest.fixture
def fake(monkeypatch, tmp_path):
    fake = FakeRouting()
    monkeypatch.setattr(tomtom, "fetch_json", fake)
    monkeypatch.setattr(tomtom, "USAGE_FILE", tmp_path / "usage.json")
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "test-key")
    monkeypatch.setattr(config, "TOMTOM_DAILY_CAP", 2000)
    tomtom.reset_for_tests()
    yield fake
    tomtom.reset_for_tests()


def momo_card(client):
    response = client.get(f"/api/restaurants/{MOMO}", params=NEAR)
    assert response.status_code == 200, response.text
    return response.json()["restaurant"]


def test_live_traffic_is_added_to_the_ride(client, fake):
    card = momo_card(client)
    parts = card["eta_breakdown"]
    assert parts["live_traffic"] is True and parts["traffic_min"] == 3
    assert "(+3 min traffic)" in parts["label"] and parts["traffic_label"] == "Live traffic (TomTom)"
    assert card["eta_minutes"] == parts["total_min"] == parts["cooking_min"] + parts["ride_min"] + 3 + parts["handover_min"]
    assert card["eta_high"] == parts["planned_min"]  # the badge races the number with traffic in it


def test_the_request_matches_tomtoms_docs(client, fake):
    momo_card(client)
    url = fake.urls[0]
    assert url.startswith("https://api.tomtom.com/routing/1/calculateRoute/")
    assert "/json?" in url and "key=test-key" in url
    for param in ("traffic=true", "departAt=now", "travelMode=car", "routeRepresentation=summaryOnly"):
        assert param in url


def test_no_key_means_the_estimate_and_no_calls(client, fake, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "")
    parts = momo_card(client)["eta_breakdown"]
    assert parts["live_traffic"] is False and parts["traffic_min"] == 0
    assert parts["traffic_label"] == "Estimate (no live traffic)"
    assert fake.urls == []


def test_cache_one_call_per_restaurant_and_pin(client, fake):
    momo_card(client)
    momo_card(client)
    client.get(f"/api/restaurants/{MOMO}", params={"lat": CENTRE.lat + 0.0001, "lng": CENTRE.lng})  # ~10 m away
    assert len(fake.urls) == 1


@pytest.mark.parametrize("error", [
    TimeoutError("timed out"),
    urllib.error.URLError("no network"),
    urllib.error.HTTPError("u", 403, "Forbidden", {}, None),
    urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None),
])
def test_errors_fall_back_and_rest(client, fake, error):
    fake.fail = error
    assert momo_card(client)["eta_breakdown"]["traffic_label"] == "Estimate (no live traffic)"
    fake.fail = None
    tomtom._cache.clear()
    momo_card(client)  # resting for 60 s: no new call
    assert len(fake.urls) == 1


def test_http_400_is_about_one_route_and_does_not_rest(client, fake):
    fake.fail = urllib.error.HTTPError("u", 400, "Bad Request", {}, None)
    assert momo_card(client)["eta_breakdown"]["live_traffic"] is False
    fake.fail = None
    assert momo_card(client)["eta_breakdown"]["live_traffic"] is True


def test_daily_cap_stops_calls(client, fake, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_DAILY_CAP", 1)
    momo_card(client)
    tomtom._cache.clear()
    assert momo_card(client)["eta_breakdown"]["live_traffic"] is False
    assert len(fake.urls) == 1


def test_the_page_limit_is_20():
    assert traffic.MAX_LOOKUPS_PER_PAGE == 20


def test_only_the_nearest_restaurants_up_to_the_page_limit(fake, monkeypatch):
    monkeypatch.setattr(traffic, "MAX_LOOKUPS_PER_PAGE", 5)
    restaurants = MockProvider().list_restaurants(CENTRE.lat, CENTRE.lng)
    assert len(restaurants) > 5
    delays = traffic.delays_for(restaurants, CENTRE.lat, CENTRE.lng)
    assert len(fake.urls) == 5 and len(delays) == 5


def test_a_slow_tomtom_never_holds_the_page(fake, monkeypatch):
    monkeypatch.setattr(traffic, "PAGE_WAIT_SECONDS", 0.2)
    fake.sleep = 1.0
    restaurants = MockProvider().list_restaurants(CENTRE.lat, CENTRE.lng)
    started = time.monotonic()
    assert traffic.delays_for(restaurants, CENTRE.lat, CENTRE.lng) == {}
    assert time.monotonic() - started < 0.8


def test_the_order_freezes_the_traffic_eta(client, fake, login, frozen_clock):
    clock.start_demo_clock("19:00")  # The Momo Lab must be open, whatever the real time is
    headers = login("riya")
    where = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
    code = client.post("/api/carts", json={"restaurant_id": MOMO, "mode": "solo", **where}, headers=headers).json()["code"]
    dish = client.get(f"/api/restaurants/{MOMO}", params=NEAR).json()["sections"][0]["items"][0]["id"]
    client.post(f"/api/carts/{code}/items", json={"menu_item_id": dish}, headers=headers)
    locked = client.post(f"/api/carts/{code}/lock", headers=headers).json()
    order = client.post(f"/api/carts/{code}/order", json={"host_confirmed": True}, headers=headers).json()
    assert order["eta_breakdown"]["traffic_min"] == 3
    assert order["eta_breakdown"]["planned_min"] == locked["restaurant"]["eta_high"]


def test_logs_never_contain_coordinates(client, fake, caplog):
    fake.fail = TimeoutError("timed out")
    with caplog.at_level(logging.INFO):
        momo_card(client)
    # Only our own loggers (the test client's httpx logger prints the test request URL itself).
    text = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("squadsync"))
    assert "routing" in text
    assert f"{CENTRE.lat:.3f}" not in text and f"{CENTRE.lng:.3f}" not in text and "test-key" not in text
