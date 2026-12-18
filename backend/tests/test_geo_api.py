"""Address search + pin labels (routes/geo.py, services/tomtom.py). TomTom is ALWAYS faked here:
`tomtom.fetch_json` is replaced, so no test touches the network."""
import logging
import urllib.error
import urllib.parse

import pytest

from app import config
from app.services import tomtom
from app.services.campus import get_campus

CENTRE = get_campus().centre
HOSTEL = next(spot for spot in get_campus().spots if spot.gate_closes)
FAR_AWAY = {"lat": 28.6139, "lng": 77.2090}  # New Delhi: no campus spot nearby

SEARCH_ANSWER = {
    "summary": {"numResults": 2},
    "results": [
        {"type": "POI", "poi": {"name": "Clock Tower"}, "address": {"freeformAddress": "Rajpur Road, Dehradun"},
         "position": {"lat": 30.3243, "lon": 78.0418}},
        {"type": "Street", "address": {"freeformAddress": "Bidholi Road, Dehradun"}, "position": {"lat": 30.41, "lon": 77.97}},
    ],
}
REVERSE_ANSWER = {"summary": {"numResults": 1},
                  "addresses": [{"address": {"freeformAddress": "Connaught Place, New Delhi"}, "position": "28.6139,77.2090"}]}


class FakeTomTom:
    """Stands in for TomTom's HTTP API: records the URLs asked for, answers or fails on demand."""

    def __init__(self):
        self.urls = []
        self.fail = None  # an exception to raise instead of answering

    def __call__(self, url):
        self.urls.append(url)
        if self.fail:
            raise self.fail
        return REVERSE_ANSWER if "/reverseGeocode/" in url else SEARCH_ANSWER


@pytest.fixture
def fake(monkeypatch, tmp_path):
    fake = FakeTomTom()
    monkeypatch.setattr(tomtom, "fetch_json", fake)
    monkeypatch.setattr(tomtom, "USAGE_FILE", tmp_path / "usage.json")  # never the real counter file
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "test-key")
    monkeypatch.setattr(config, "TOMTOM_DAILY_CAP", 2000)
    tomtom.reset_for_tests()
    yield fake
    tomtom.reset_for_tests()


def search(client, q="clock tower", lat=CENTRE.lat, lng=CENTRE.lng):
    response = client.get("/api/geo/search", params={"q": q, "lat": lat, "lng": lng})
    assert response.status_code == 200, response.text
    return response.json()


def reverse(client, lat, lng):
    response = client.get("/api/geo/reverse", params={"lat": lat, "lng": lng})
    assert response.status_code == 200, response.text
    return response.json()


# --- Search -------------------------------------------------------------------------


def test_search_returns_places_biased_to_india_and_the_pin(client, fake):
    body = search(client)
    assert body["available"] is True
    assert body["results"][0] == {"label": "Clock Tower", "detail": "Rajpur Road, Dehradun", "lat": 30.3243, "lng": 78.0418}
    assert body["results"][1]["label"] == "Bidholi Road, Dehradun"  # no POI name: the address is the label
    url = urllib.parse.urlsplit(fake.urls[0])
    params = dict(urllib.parse.parse_qsl(url.query))
    assert url.path == "/search/2/search/clock%20tower.json"
    assert params["countrySet"] == "IN" and params["typeahead"] == "true"
    assert (params["lat"], params["lon"]) == (str(round(CENTRE.lat, 3)), str(round(CENTRE.lng, 3)))
    assert "radius" not in params  # bias towards the pin, don't cut off places further away


def test_search_needs_three_characters(client, fake):
    assert client.get("/api/geo/search", params={"q": "ab", "lat": 1, "lng": 1}).status_code == 422
    assert fake.urls == []


def test_without_a_key_search_is_unavailable_and_nothing_is_called(client, fake, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "")
    body = search(client)
    assert body["available"] is False and body["results"] == []
    assert body["message"].startswith("Address search unavailable")
    assert fake.urls == []


def test_same_search_nearby_is_cached(client, fake):
    search(client, q="Clock  Tower")
    search(client, q="clock tower", lat=CENTRE.lat + 0.0001)  # ~10 m away, same words
    assert len(fake.urls) == 1


# --- Reverse geocoding -----------------------------------------------------------------


def test_pin_far_from_campus_gets_tomtoms_address(client, fake):
    body = reverse(client, **FAR_AWAY)
    assert body == {"label": "Connaught Place, New Delhi", "spot_id": None, "source": "tomtom", "message": None}
    assert "/search/2/reverseGeocode/28.614,77.209.json" in fake.urls[0]


def test_pin_at_a_campus_spot_is_that_spot_without_calling_tomtom(client, fake):
    body = reverse(client, lat=HOSTEL.lat + 0.0003, lng=HOSTEL.lng)  # ~33 m from the hostel
    assert body["spot_id"] == HOSTEL.id and body["label"] == HOSTEL.name and body["source"] == "spot"
    assert fake.urls == []


def test_no_key_gives_the_pinned_location_fallback(client, fake, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_API_KEY", "")
    body = reverse(client, **FAR_AWAY)
    assert body["label"] == "Pinned location (28.6139, 77.2090)" and body["source"] == "fallback"


# --- Failures, resting, caps --------------------------------------------------------------


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.HTTPError("u", 403, "Forbidden", {}, None),  # bad key or over quota
        urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None),
        TimeoutError("timed out"),
        urllib.error.URLError("no network"),
    ],
)
def test_an_error_falls_back_and_rests_for_a_minute(client, fake, failure):
    fake.fail = failure
    assert reverse(client, **FAR_AWAY)["source"] == "fallback"
    fake.fail = None
    assert search(client)["available"] is False  # resting: no new call for 60 s
    assert len(fake.urls) == 1


def test_a_strange_answer_counts_as_an_error(client, fake, monkeypatch):
    monkeypatch.setattr(tomtom, "fetch_json", lambda url: {"results": [{"address": {}}]})  # no position
    assert search(client)["available"] is False


def test_per_api_daily_limit_is_a_thirtieth_of_the_free_month(client, fake):
    assert tomtom.daily_limit("search") == 2500 // 30
    assert tomtom.daily_limit("reverse") == 20000 // 30


def test_daily_cap_stops_calls_with_a_clear_message(client, fake, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_DAILY_CAP", 2)
    search(client, q="first place")
    search(client, q="second place")
    body = search(client, q="third place")
    assert body["available"] is False and "limit" in body["message"]
    assert reverse(client, **FAR_AWAY)["source"] == "fallback"  # the cap covers every API together
    assert len(fake.urls) == 2
    assert tomtom.calls_today() == {"search": 2}


def test_logs_never_contain_queries_or_positions(client, fake, caplog):
    fake.fail = TimeoutError("timed out")
    with caplog.at_level(logging.WARNING, logger="squadsync.tomtom"):
        search(client, q="Room 214 Sai Hostel")
    text = caplog.text
    assert "TomTom search failed" in text
    assert "Room 214" not in text and f"{round(CENTRE.lat, 3)}" not in text


def test_access_log_hides_query_strings():
    from app.main import HideQueryStrings

    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                               ("127.0.0.1:5000", "GET", "/api/geo/search?q=Room+214&lat=30.1&lng=77.9", "1.1", 200), None)
    HideQueryStrings().filter(record)
    assert record.getMessage() == '127.0.0.1:5000 - "GET /api/geo/search HTTP/1.1" 200'
