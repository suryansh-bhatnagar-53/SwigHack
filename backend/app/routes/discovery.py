"""Campus + restaurant discovery routes (Phase 2; Phase 3 adds deadline badges). Owner: Person B.

    GET /api/campus                  campus spots, hostel gate times, class slots
    GET /api/location/resolve        GPS reading -> delivery location (with outside-campus fallback)
    GET /api/restaurants             restaurants near a location, with distance, ETA and open/closed
    GET /api/restaurants/{id}        one restaurant + its menu grouped into sections

Rule: restaurant data comes only from the provider (Depends(get_provider)), never from JSON files.
Filtering and sorting happen in the browser (frontend/src/lib/filters.js): the list is small,
and chips should react instantly.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import Campus, MenuSection, ResolvedLocation, Restaurant, RestaurantCard, RestaurantDetail
from ..services import campus, clock, geo, time_filter

router = APIRouter(prefix="/api", tags=["discovery"])

# Menu sections in the order we show them. "Recommended" (bestsellers) always comes first.
MENU_SECTION_ORDER = ["Starters", "Mains", "Combos", "Desserts", "Drinks"]

# Reused query parameters, with limits so nonsense coordinates get a clear 422 error.
LAT = Query(..., ge=-90, le=90, description="Delivery latitude")
LNG = Query(..., ge=-180, le=180, description="Delivery longitude")


def to_card(restaurant: Restaurant, lat: float, lng: float, now: datetime) -> RestaurantCard:
    """Add the facts that depend on WHERE the user is and WHAT time it is."""
    distance = geo.haversine_km(lat, lng, restaurant.lat, restaurant.lng)
    eta = geo.eta_minutes(restaurant.prep_minutes, distance)
    low, high = geo.eta_range(eta)
    return RestaurantCard(
        **restaurant.model_dump(),
        distance_km=round(distance, 1),
        eta_minutes=eta,
        eta_low=low,
        eta_high=high,
        eta_label=f"{low}–{high} min",
        is_open=time_filter.is_open_at(restaurant.opens_at, restaurant.closes_at, now),
        opens_at_label=clock.format_hhmm(restaurant.opens_at),
        closes_at_label=clock.format_hhmm(restaurant.closes_at),
    )


@router.get("/campus", response_model=Campus)
def get_campus_info():
    return campus.get_campus()


@router.get("/location/resolve", response_model=ResolvedLocation)
def resolve_location(lat: float = LAT, lng: float = LNG):
    return campus.resolve_gps(lat, lng)


@router.get("/restaurants", response_model=list[RestaurantCard])
def list_restaurants(lat: float = LAT, lng: float = LNG, provider: DataProvider = Depends(get_provider)):
    now = clock.now()  # one timestamp for the whole list, so every card agrees
    return [to_card(r, lat, lng, now) for r in provider.list_restaurants(lat, lng)]


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantDetail)
def restaurant_detail(
    restaurant_id: str, lat: float = LAT, lng: float = LNG, provider: DataProvider = Depends(get_provider)
):
    restaurant = provider.get_restaurant(restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="We couldn't find that restaurant.")

    items = provider.get_menu(restaurant_id)
    sections = [MenuSection(name="Recommended", items=[item for item in items if item.bestseller])]
    for section_name in MENU_SECTION_ORDER:
        sections.append(MenuSection(name=section_name, items=[item for item in items if item.section == section_name]))

    return RestaurantDetail(
        restaurant=to_card(restaurant, lat, lng, clock.now()),
        sections=[section for section in sections if section.items],  # hide empty sections
    )
