"""Campus + restaurant discovery routes (Phase 2) with deadline badges (Phase 3). Owner: Person B.

    GET /api/campus                  campus spots, hostel gate times, class slots
    GET /api/location/resolve        GPS reading -> delivery location (with outside-campus fallback)
    GET /api/restaurants             restaurants near a location: distance, ETA, open/closed, badge
    GET /api/restaurants/{id}        one restaurant + its menu grouped into sections

Deadline ("need by") query parameters, on both restaurant routes:
    need_by=gate&gate_spot=girls-hostel-b    that hostel's gate closing time
    need_by=class                            the next class (minus a few minutes)
    need_by=custom&by=21:30                  a time the user picked
All time maths happens here with clock.now(). The frontend refetches every 60 s, so badges
and open/closed stay correct on a page left open while the clock moves toward gate time.

Rule: restaurant data comes only from the provider (Depends(get_provider)), never from JSON files.
Filtering and sorting happen in the browser (frontend/src/lib/filters.js): the list is small,
and chips should react instantly.
"""
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import Campus, MenuSection, ResolvedLocation, RestaurantDetail, RestaurantList
from ..services import campus, clock, time_filter
from ..services.cards import to_card

router = APIRouter(prefix="/api", tags=["discovery"])

# Menu sections in the order we show them. "Recommended" (bestsellers) always comes first.
MENU_SECTION_ORDER = ["Starters", "Mains", "Combos", "Desserts", "Drinks"]

# Reused query parameters, with limits so nonsense coordinates get a clear 422 error.
LAT = Query(..., ge=-90, le=90, description="Delivery latitude")
LNG = Query(..., ge=-180, le=180, description="Delivery longitude")
NEED_BY = Query(None, description="Deadline kind: gate, class or custom (leave out for no deadline)")
GATE_SPOT = Query(None, description="Hostel spot id, for need_by=gate")
BY = Query(None, description="Time like 21:30, for need_by=custom")


def deadline_or_422(need_by: Optional[str], gate_spot: Optional[str], by: Optional[str], now: datetime):
    try:
        return time_filter.deadline_for(need_by, gate_spot, by, now, campus.get_campus())
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.get("/campus", response_model=Campus)
def get_campus_info():
    return campus.get_campus()


@router.get("/location/resolve", response_model=ResolvedLocation)
def resolve_location(lat: float = LAT, lng: float = LNG):
    return campus.resolve_gps(lat, lng)


@router.get("/restaurants", response_model=RestaurantList)
def list_restaurants(
    lat: float = LAT,
    lng: float = LNG,
    need_by: Optional[Literal["gate", "class", "custom"]] = NEED_BY,
    gate_spot: Optional[str] = GATE_SPOT,
    by: Optional[str] = BY,
    provider: DataProvider = Depends(get_provider),
):
    now = clock.now()  # one timestamp for the whole list, so every card agrees
    deadline = deadline_or_422(need_by, gate_spot, by, now)
    return RestaurantList(
        now_label=clock.format_time(now),
        deadline=deadline,
        restaurants=[to_card(r, lat, lng, now, deadline) for r in provider.list_restaurants(lat, lng)],
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantDetail)
def restaurant_detail(
    restaurant_id: str,
    lat: float = LAT,
    lng: float = LNG,
    need_by: Optional[Literal["gate", "class", "custom"]] = NEED_BY,
    gate_spot: Optional[str] = GATE_SPOT,
    by: Optional[str] = BY,
    provider: DataProvider = Depends(get_provider),
):
    now = clock.now()
    deadline = deadline_or_422(need_by, gate_spot, by, now)
    restaurant = provider.get_restaurant(restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="We couldn't find that restaurant.")

    items = provider.get_menu(restaurant_id)
    sections = [MenuSection(name="Recommended", items=[item for item in items if item.bestseller])]
    for section_name in MENU_SECTION_ORDER:
        sections.append(MenuSection(name=section_name, items=[item for item in items if item.section == section_name]))

    return RestaurantDetail(
        now_label=clock.format_time(now),
        deadline=deadline,
        restaurant=to_card(restaurant, lat, lng, now, deadline),
        sections=[section for section in sections if section.items],  # hide empty sections
    )
