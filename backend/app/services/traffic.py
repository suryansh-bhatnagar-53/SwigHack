"""Live traffic for the ride part of the ETA (UI Step 5). Mock restaurants only: Swiggy's own ETA
already includes its view of the roads, and Swiggy restaurants have no coordinates for us anyway.

What we ask TomTom (Routing API v1, Calculate Route; checked in docs.tomtom.com, Dec 2026):
    GET https://api.tomtom.com/routing/1/calculateRoute/{lat,lon}:{lat,lon}/json
        ?key&traffic=true&departAt=now&travelMode=car&routeRepresentation=summaryOnly
    -> routes[0].summary.trafficDelayInSeconds
       "The delay in seconds compared to free-flow conditions according to real-time traffic information."

We use ONLY that delay and keep our own ride estimate (road km at 20 km/h): TomTom's travel time
is for a car, and riders are on two-wheelers. `motorcycle` exists but is BETA in TomTom's docs
("full restriction data is not available in all areas"), so we ask for `car`, which is fine for
"how jammed are the roads right now". summaryOnly drops the route's points (a much smaller answer).

Guards (on top of services/tomtom.py's key check, 5-min cache, daily caps and 60 s rest):
  - one call per restaurant + pin (both rounded to ~100 m) per 5 minutes: the cache key;
  - at most MAX_LOOKUPS_PER_PAGE restaurants per page (the nearest ones);
  - a page waits at most PAGE_WAIT_SECONDS for all of them together; anything not back by then
    (or failed) uses the estimate without live traffic. Calls run in parallel, nearest first, but
    tomtom.py paces them (4 at once, then 2 per second: TomTom answers 429 above that): on a fresh
    page about 10 are back in time; the rest finish in the background and come from the cache on
    the next refresh (pages refetch every 60 s).
"""
import math
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Optional

from ..schemas import Restaurant
from . import geo, tomtom

MAX_LOOKUPS_PER_PAGE = 20
PAGE_WAIT_SECONDS = 3.0  # the whole page, not each call
PARALLEL_CALLS = 8
TRAVEL_MODE = "car"  # motorcycle is BETA in TomTom's docs: see above


def delay_minutes(from_lat: float, from_lng: float, to_lat: float, to_lng: float) -> int:
    """Live traffic delay from the restaurant to the pin, in whole minutes (rounded up).
    Raises tomtom.TomTomUnavailable when TomTom can't answer (no key, cap, rest, error)."""
    start, end = tomtom._rounded(from_lat, from_lng), tomtom._rounded(to_lat, to_lng)

    def read(body: dict) -> int:
        seconds = float(body["routes"][0]["summary"].get("trafficDelayInSeconds", 0))
        return max(0, math.ceil(seconds / 60))

    path = f"/routing/1/calculateRoute/{start[0]},{start[1]}:{end[0]},{end[1]}/json"
    params = {"traffic": "true", "departAt": "now", "travelMode": TRAVEL_MODE, "routeRepresentation": "summaryOnly"}
    return tomtom.call("routing", path, params, ("routing", start, end), read)


def _safe_delay(restaurant: Restaurant, lat: float, lng: float) -> Optional[int]:
    try:
        return delay_minutes(restaurant.lat, restaurant.lng, lat, lng)
    except tomtom.TomTomUnavailable:
        return None


def delays_for(restaurants: list[Restaurant], lat: float, lng: float) -> dict[str, int]:
    """{restaurant id: live traffic minutes} for the mock restaurants on a page. A restaurant
    missing from the answer has no live traffic (its card says "estimate (no live traffic)")."""
    if not tomtom.enabled():
        return {}
    mock = [r for r in restaurants if r.swiggy is None]
    nearest = sorted(mock, key=lambda r: geo.haversine_km(lat, lng, r.lat, r.lng))[:MAX_LOOKUPS_PER_PAGE]
    if not nearest:
        return {}
    pool = ThreadPoolExecutor(max_workers=PARALLEL_CALLS)
    futures = {pool.submit(_safe_delay, r, lat, lng): r.id for r in nearest}
    done, _ = wait(futures, timeout=PAGE_WAIT_SECONDS)
    # Don't wait for slow calls: they finish in the background (and fill the cache for next time).
    pool.shutdown(wait=False, cancel_futures=True)
    delays = {}
    for future in done:
        minutes = future.result()  # _safe_delay never raises
        if minutes is not None:
            delays[futures[future]] = minutes
    return delays
