"""The road route for the tracking map, asked ONCE when an order is placed and frozen on it.

What we ask TomTom (Routing API v1, Calculate Route; checked in docs.tomtom.com, Dec 2026):
    GET https://api.tomtom.com/routing/1/calculateRoute/{lat,lon}:{lat,lon}/json
        ?key&traffic=true&departAt=now&travelMode=car&routeRepresentation=polyline
    -> routes[0].legs[].points[] = {latitude, longitude}
       ("polyline: includes routes in the response as polylines ... returned in the points fields")
Same call as services/traffic.py, but with routeRepresentation=polyline (the default) instead
of summaryOnly, so the answer has the route's points. `car` for the same reason as traffic.py.

Mock restaurants only: Swiggy gives no restaurant coordinates, and we never guess one.
Fallback (no key, daily cap, TomTom resting, error, or not back within ROUTE_WAIT_SECONDS):
a straight line, marked "straight" so the map says "Approximate route". Placing an order never
fails or waits longer than that because of this.

Privacy: the route and the coordinates are never logged (tomtom.call logs only the API name and
the error) and only ever stored on the order.
"""
from concurrent.futures import ThreadPoolExecutor, wait
from typing import Optional

from . import geo, tomtom

MAX_POINTS = 300  # plenty for a smooth line; keeps the order row and each poll small
# A road route much longer than the straight line means TomTom found no road near one end (seen on
# 18 Dec: a fictional mock restaurant off the roads got a 44.8 km route for 1.8 km). Our ride time
# assumes ~ROAD_FACTOR × straight, so such a route would show a rider who can't arrive in time:
# use the straight line ("Approximate route") instead.
MAX_DETOUR_FACTOR = 2.5
MAX_DETOUR_EXTRA_KM = 1.0
ROUTE_WAIT_SECONDS = 3.0
TRAVEL_MODE = "car"

Point = list[float]  # [lat, lng]


def simplify(points: list[Point], limit: int = MAX_POINTS) -> list[Point]:
    """At most `limit` points: every n-th one, always keeping the first and the last."""
    if len(points) <= limit:
        return points
    step = (len(points) - 1) / (limit - 1)
    return [points[round(i * step)] for i in range(limit)]


def length_km(points: list[Point]) -> float:
    return sum(geo.haversine_km(a[0], a[1], b[0], b[1]) for a, b in zip(points, points[1:]))


def believable(points: list[Point]) -> bool:
    """False when the road route is far longer than the straight line (see MAX_DETOUR_FACTOR)."""
    straight = geo.haversine_km(points[0][0], points[0][1], points[-1][0], points[-1][1])
    return length_km(points) <= straight * MAX_DETOUR_FACTOR + MAX_DETOUR_EXTRA_KM


def _tomtom_route(from_lat: float, from_lng: float, to_lat: float, to_lng: float) -> list[Point]:
    """TomTom's road route as [[lat, lng], ...]. Raises tomtom.TomTomUnavailable."""

    def read(body: dict) -> list[Point]:
        points = [
            [round(p["latitude"], 5), round(p["longitude"], 5)]
            for leg in body["routes"][0]["legs"]
            for p in leg.get("points", [])
        ]
        if len(points) < 2:
            raise ValueError("no points in the route")
        return points

    path = f"/routing/1/calculateRoute/{from_lat},{from_lng}:{to_lat},{to_lng}/json"
    params = {"traffic": "true", "departAt": "now", "travelMode": TRAVEL_MODE, "routeRepresentation": "polyline"}
    cache_key = ("route", round(from_lat, 5), round(from_lng, 5), round(to_lat, 5), round(to_lng, 5))
    return tomtom.call("routing", path, params, cache_key, read)


def route_for(from_lat: float, from_lng: float, to_lat: float, to_lng: float) -> tuple[list[Point], str]:
    """(points from the restaurant to the door, "tomtom" | "straight"). Never raises, never waits
    more than ROUTE_WAIT_SECONDS. The exact end points are added so the line meets both markers."""
    start, end = [from_lat, from_lng], [to_lat, to_lng]
    straight = ([start, end], "straight")
    if not tomtom.enabled():
        return straight
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_tomtom_route, from_lat, from_lng, to_lat, to_lng)
    done, _ = wait([future], timeout=ROUTE_WAIT_SECONDS)
    pool.shutdown(wait=False, cancel_futures=True)  # a slow call finishes in the background
    if not done:
        return straight
    try:
        points = future.result()
    except (tomtom.TomTomUnavailable, ValueError, KeyError, TypeError, IndexError):
        return straight
    route = [start, *points, end]
    if not believable(route):
        return straight
    return simplify(route), "tomtom"


def route_for_order(restaurant_lat: Optional[float], restaurant_lng: Optional[float],
                    to_lat: Optional[float], to_lng: Optional[float]) -> tuple[Optional[list[Point]], Optional[str]]:
    """None, None when we don't know where the restaurant is (Swiggy) or where it goes."""
    if None in (restaurant_lat, restaurant_lng, to_lat, to_lng):
        return None, None
    return route_for(restaurant_lat, restaurant_lng, to_lat, to_lng)
