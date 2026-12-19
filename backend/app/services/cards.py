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

from ..schemas import Deadline, EtaBreakdown, Restaurant, RestaurantCard
from . import categories, clock, geo, time_filter, traffic


def eta_breakdown(prep_minutes: int, road_km: float, traffic_min: Optional[int]) -> EtaBreakdown:
    """The mock ETA in parts (UI Steps 4 + 5): cooking + ride + live traffic + handover.
    traffic_min None = no live traffic (no TomTom key, or TomTom didn't answer in time)."""
    cooking, ride, handover = prep_minutes, geo.ride_minutes(road_km), geo.HANDOVER_BUFFER_MIN
    delay = traffic_min or 0
    total = cooking + ride + delay + handover
    low, high = geo.eta_range(total)
    ride_text = f"🛵 ~{ride} min ride" + (f" (+{delay} min traffic)" if traffic_min is not None else "")
    return EtaBreakdown(
        cooking_min=cooking,
        ride_min=ride,
        traffic_min=delay,
        live_traffic=traffic_min is not None,
        handover_min=handover,
        total_min=total,
        planned_min=high,
        label=f"🍳 ~{cooking} min cooking + {ride_text} + {handover} min handover",
        traffic_label="Live traffic (TomTom)" if traffic_min is not None else "Estimate (no live traffic)",
        total_label=f"≈ {total} min. Deadlines use {high} min, the slow end of {low}–{high} min.",
    )


def make_cards(restaurants: list[Restaurant], lat: float, lng: float, now: datetime, deadline: Optional[Deadline]) -> list[RestaurantCard]:
    """Cards WITH live traffic (UI Step 5): what every page, the cart, the planner and ordering use,
    so badges, deadlines and the delivery sim all race the same number. Waits at most ~3 s."""
    delays = traffic.delays_for(restaurants, lat, lng)
    return [to_card(r, lat, lng, now, deadline, delays.get(r.id)) for r in restaurants]


def make_card(restaurant: Restaurant, lat: float, lng: float, now: datetime, deadline: Optional[Deadline]) -> RestaurantCard:
    return make_cards([restaurant], lat, lng, now, deadline)[0]


def to_card(
    restaurant: Restaurant,
    lat: float,
    lng: float,
    now: datetime,
    deadline: Optional[Deadline],
    traffic_min: Optional[int] = None,  # live traffic minutes (mock only); None = none known
) -> RestaurantCard:
    breakdown = None  # Swiggy's ETA is one number: we can't split it
    if restaurant.swiggy is not None:
        facts = restaurant.swiggy
        distance, eta, low, high, is_open = facts.distance_km, facts.eta_minutes, facts.eta_low, facts.eta_high, facts.is_open
    else:
        straight = geo.haversine_km(lat, lng, restaurant.lat, restaurant.lng)
        road = geo.road_km(straight)  # riders follow roads, so estimate the longer road distance
        distance = round(road, 1)
        breakdown = eta_breakdown(restaurant.prep_minutes, road, traffic_min)
        eta = breakdown.total_min  # = geo.eta_minutes(...) + live traffic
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
        eta_breakdown=breakdown,
        is_open=is_open,
        opens_at_label=clock.format_hhmm(restaurant.opens_at) if restaurant.opens_at else None,
        closes_at_label=clock.format_hhmm(restaurant.closes_at) if restaurant.closes_at else None,
        badge=badge,
        badge_label=badge_label,
        category_id=categories.first_match(restaurant),
        veg_photos_only=categories.veg_photos_only(restaurant),
    )
