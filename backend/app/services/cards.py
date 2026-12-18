"""Turn a Restaurant into a RestaurantCard: the facts that depend on WHERE the food goes,
WHAT time it is, and WHICH deadline we're racing. Used by the restaurant list, the menu page
and the cart (which races the squad's earliest deadline).

Two sources of distance / ETA / open-now:
- Swiggy (live or replayed data): its own numbers, used as-is. Its ETA already includes cooking
  and the ride, and its distance is NOT multiplied by ROAD_FACTOR (decided 18 Dec).
- Mock data: our estimate from coordinates (straight line x ROAD_FACTOR) and opening hours.
"""
from datetime import datetime
from typing import Optional

from ..schemas import Deadline, Restaurant, RestaurantCard
from . import clock, geo, time_filter


def to_card(restaurant: Restaurant, lat: float, lng: float, now: datetime, deadline: Optional[Deadline]) -> RestaurantCard:
    if restaurant.swiggy is not None:
        facts = restaurant.swiggy
        distance, eta, low, high, is_open = facts.distance_km, facts.eta_minutes, facts.eta_low, facts.eta_high, facts.is_open
    else:
        straight = geo.haversine_km(lat, lng, restaurant.lat, restaurant.lng)
        road = geo.road_km(straight)  # riders follow roads, so estimate the longer road distance
        distance = round(road, 1)
        eta = geo.eta_minutes(restaurant.prep_minutes, road)
        low, high = geo.eta_range(eta)
        is_open = time_filter.is_open_at(restaurant.opens_at, restaurant.closes_at, now)

    badge, badge_label = time_filter.deadline_badge(
        is_open=is_open,
        opens_at=restaurant.opens_at,
        closes_at=restaurant.closes_at,
        prep_minutes=restaurant.prep_minutes,
        eta_high=high,
        deadline=deadline,
        now=now,
    )
    return RestaurantCard(
        **restaurant.model_dump(),
        distance_km=distance,
        eta_minutes=eta,
        eta_low=low,
        eta_high=high,
        eta_label=f"{low}–{high} min" if low != high else f"{high} min",
        is_open=is_open,
        opens_at_label=clock.format_hhmm(restaurant.opens_at) if restaurant.opens_at else None,
        closes_at_label=clock.format_hhmm(restaurant.closes_at) if restaurant.closes_at else None,
        badge=badge,
        badge_label=badge_label,
    )
