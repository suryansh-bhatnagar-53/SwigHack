"""TomTom: address search (search as you type) and reverse geocoding (a pin -> a readable address).
Live-traffic routing (UI Step 5) lives in services/traffic.py and uses the same `call()` below.

Every TomTom call in the app goes through this file, on the SERVER: the API key never reaches the
browser. Endpoints and parameters were taken from TomTom's docs (docs.tomtom.com, Dec 2026):
  Fuzzy Search      GET https://api.tomtom.com/search/2/search/{query}.json
                    ?key&typeahead=true&limit&countrySet=IN&lat&lon&language
                    (lat/lon without radius = rank results near the pin, don't filter)
                    -> results[].poi.name, results[].address.freeformAddress, results[].position{lat,lon}
  Reverse Geocode   GET https://api.tomtom.com/search/2/reverseGeocode/{lat},{lon}.json?key&radius&language
                    -> addresses[0].address.freeformAddress (at most 1 result)

Guards, so a demo can never run up a bill or hang a page:
  - no key -> TomTomUnavailable (the feature is simply off);
  - 5-minute cache, keyed on the query / coordinates rounded to 3 decimals (~100 m);
  - daily caps: TOMTOM_DAILY_CAP for everything, and per API its free MONTHLY amount / 30
    (TomTom's free tier is counted per API per month: Search 2,500, Reverse Geocoding and
    Routing 20,000). Counts live in backend/.tomtom_usage.json (git-ignored) so a restart doesn't reset them;
  - pacing, for all APIs together: up to BURST requests at once, then PER_SECOND more per second
    (a bucket of BURST tickets, refilled at PER_SECOND a second; a request without a ticket waits).
    TomTom answers HTTP 429 "TooManyRequests" with "Retry-After: 1" when we go too fast. Its docs say
    5 queries per second per API by default (docs.tomtom.com "QPS limits", checked 19 Dec 2026), but
    measured with our key on 19 Dec: 4 at once passed, a steady 4 per second got 429s, a steady 2 per
    second passed. Before pacing, a page's 8 parallel traffic lookups got 429s and the 60 s rest turned
    live traffic and road routes off for a minute;
  - any error (timeout, network, HTTP 403 "not authorized", 429 "too fast" or "free quota used up")
    -> leave TomTom alone for 60 s (like the Swiggy breaker), or for TomTom's Retry-After if it sends
    one (1 s when we only went too fast), and the caller falls back. Not after HTTP 400: that is
    about one request (e.g. no route between two points).
Time here is REAL time on purpose (cache expiry, TomTom's day), not clock.now(): DEMO_CLOCK must not
change how often we call a real service.

Privacy: typed addresses and pin positions are sent to TomTom (README says so). We never log them:
log lines say only which API failed and why.
"""
import json
import logging
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from typing import Callable, Optional

from .. import config

log = logging.getLogger("squadsync.tomtom")

BASE_URL = "https://api.tomtom.com"
TIMEOUT_SECONDS = 3.0  # a page never waits longer than this for TomTom
CACHE_SECONDS = 5 * 60
REST_SECONDS = 60  # after an error, don't call TomTom for this long
BURST = 4  # requests that may start at once (measured: 4 at once pass)
PER_SECOND = 2  # then this many more per second (measured: a steady 2 per second passes, 4 doesn't)
LANGUAGE = "en-GB"  # English labels (Indian addresses are also written in Latin script this way)
MONTHLY_FREE = {"search": 2500, "reverse": 20000, "routing": 20000}  # TomTom free tier, per API
USAGE_FILE = config.BACKEND_DIR / ".tomtom_usage.json"


class TomTomUnavailable(Exception):
    """TomTom can't answer right now: no key, daily cap reached, resting after an error, or an error."""


_lock = threading.Lock()
_cache: dict[tuple, tuple[float, object]] = {}  # key -> (expires at, answer)
_resting_until = 0.0
_tickets = float(BURST)  # pacing: tickets left in the bucket
_refilled_at = time.monotonic()


def wait_for_slot() -> None:
    """Block until a request may start: take a ticket, or wait for the bucket to refill one.
    Never sleeps while holding the lock, so other threads (and cache hits) aren't held up."""
    global _tickets, _refilled_at
    while True:
        with _lock:
            now = time.monotonic()
            _tickets = min(BURST, _tickets + (now - _refilled_at) * PER_SECOND)
            _refilled_at = now
            if _tickets >= 1:
                _tickets -= 1
                return
            pause = (1 - _tickets) / PER_SECOND  # until the next ticket
        time.sleep(pause)


def rest_seconds(error: urllib.error.HTTPError) -> int:
    """How long to leave TomTom alone after this error: its Retry-After (1 s when we only went too
    fast), else REST_SECONDS (no header, e.g. a bad key or a used-up quota)."""
    try:
        wait = int((error.headers or {}).get("Retry-After", ""))
    except (TypeError, ValueError):
        return REST_SECONDS
    return wait if 1 <= wait <= REST_SECONDS else REST_SECONDS


def fetch_json(url: str) -> dict:
    """One HTTP GET, paced (wait_for_slot). Tests replace this function, so tests never touch the network."""
    wait_for_slot()
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "SquadSync-prototype"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


# --- Daily counting ----------------------------------------------------------------------


def daily_limit(api: str) -> int:
    return min(config.TOMTOM_DAILY_CAP, MONTHLY_FREE[api] // 30)


def _read_usage() -> dict:
    """{"day": "2026-12-18", "search": 12, "reverse": 40, ...}; a new day starts from zero."""
    today = date.today().isoformat()  # TomTom's day, in real time
    try:
        usage = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        usage = {}
    return usage if usage.get("day") == today else {"day": today}


def _count_call(api: str) -> None:
    """Count one call, or refuse it if a cap is reached. Counted BEFORE calling (a failed call counts too)."""
    usage = _read_usage()
    total = sum(v for k, v in usage.items() if k != "day")
    if total >= config.TOMTOM_DAILY_CAP or usage.get(api, 0) >= daily_limit(api):
        raise TomTomUnavailable("Today's TomTom limit is reached; try again tomorrow")
    usage[api] = usage.get(api, 0) + 1
    USAGE_FILE.write_text(json.dumps(usage), encoding="utf-8")


def calls_today() -> dict:
    """For /api/health and tests: how many calls each API made today."""
    with _lock:
        return {k: v for k, v in _read_usage().items() if k != "day"}


# --- The one way to call TomTom ----------------------------------------------------------


def call(api: str, path: str, params: dict, cache_key: tuple, read: Callable[[dict], object]):
    """GET {BASE_URL}{path}?key=…&params, turned into our shape by `read`, cached for 5 minutes."""
    global _resting_until
    if not config.TOMTOM_API_KEY:
        raise TomTomUnavailable("No TomTom key in backend/.env")

    now = time.monotonic()
    with _lock:
        cached = _cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]
        if now < _resting_until:
            raise TomTomUnavailable("TomTom had a problem a moment ago; trying again in a minute")
        _count_call(api)

    url = f"{BASE_URL}{path}?{urllib.parse.urlencode({'key': config.TOMTOM_API_KEY, **params})}"
    rest = REST_SECONDS
    try:
        answer = read(fetch_json(url))
    except urllib.error.HTTPError as error:
        if error.code == 400:  # about THIS request (e.g. Routing: a point not near any road): no rest
            log.warning("TomTom %s refused one request (HTTP 400)", api)
            raise TomTomUnavailable("TomTom couldn't answer this one") from None
        reason = f"HTTP {error.code}"  # 403 = bad key, 429 = too fast or free quota used up
        rest = rest_seconds(error)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = f"network: {type(error).__name__}"
    except (ValueError, KeyError, TypeError) as error:
        reason = f"unexpected answer: {type(error).__name__}"
    else:
        with _lock:
            _cache[cache_key] = (time.monotonic() + CACHE_SECONDS, answer)
        return answer

    log.warning("TomTom %s failed (%s); resting for %d s", api, reason, rest)  # no query, no position
    with _lock:
        _resting_until = max(_resting_until, time.monotonic() + rest)
    raise TomTomUnavailable("TomTom isn't answering right now")


def enabled() -> bool:
    return bool(config.TOMTOM_API_KEY)


def reset_for_tests() -> None:
    global _resting_until
    global _tickets, _refilled_at
    with _lock:
        _cache.clear()
        _tickets, _refilled_at = float(BURST), time.monotonic()
        _resting_until = 0.0


# --- Search and reverse geocoding ---------------------------------------------------------


def _rounded(lat: float, lng: float) -> tuple[float, float]:
    return round(lat, 3), round(lng, 3)  # 0.001° ≈ 100 m: nearby pins share a cache entry


def search(query: str, near_lat: float, near_lng: float, limit: int = 5) -> list[dict]:
    """Places matching what was typed, in India, the ones near the pin first.
    Each: {"label": "Sai Hostel", "detail": "Bidholi, Dehradun, Uttarakhand", "lat": …, "lng": …}."""
    query = " ".join(query.split())[:100]
    lat, lng = _rounded(near_lat, near_lng)

    def read(body: dict) -> list[dict]:
        places = []
        for result in body.get("results", []):
            address = result.get("address", {}).get("freeformAddress", "")
            name = result.get("poi", {}).get("name")
            position = result["position"]  # an object {lat, lon} in search answers
            places.append(
                {
                    "label": name or address,
                    "detail": address if name else "",
                    "lat": float(position["lat"]),
                    "lng": float(position["lon"]),
                }
            )
        return places

    params = {"typeahead": "true", "limit": limit, "countrySet": "IN", "lat": lat, "lon": lng, "language": LANGUAGE}
    path = f"/search/2/search/{urllib.parse.quote(query, safe='')}.json"
    return call("search", path, params, ("search", query.lower(), lat, lng), read)


def reverse(lat: float, lng: float) -> Optional[str]:
    """A readable address for a point ("Bidholi Road, Dehradun, Uttarakhand"), or None if TomTom has none."""
    lat, lng = _rounded(lat, lng)

    def read(body: dict) -> Optional[str]:
        addresses = body.get("addresses", [])
        return addresses[0].get("address", {}).get("freeformAddress") or None if addresses else None

    params = {"radius": 100, "language": LANGUAGE}
    return call("reverse", f"/search/2/reverseGeocode/{lat},{lng}.json", params, ("reverse", lat, lng), read)
