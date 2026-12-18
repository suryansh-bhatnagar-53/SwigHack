"""Campus + restaurant discovery routes (Phase 2) with deadline badges (Phase 3). Owner: Person B.

    GET /api/campus                  campus spots, hostel gate times, class slots
    GET /api/location/resolve        GPS reading -> delivery location (any city; a campus spot if at one)
    GET /api/restaurants             restaurants near a location: distance, ETA, open/closed, badge
    GET /api/restaurants/{id}        one restaurant + its menu grouped into sections
    GET /api/categories              food categories ("What's on your mind?"), our own data
    GET /api/restaurants?category=ID only the restaurants in that category (category page)

Deadline ("need by") query parameters, on both restaurant routes:
    need_by=gate&gate_spot=girls-hostel-b    that hostel's gate closing time
    need_by=class                            the next class (minus a few minutes)
    need_by=custom&by=21:30                  a time the user picked
    need_by=custom&by=21:00&label=Curfew     a time the user SAVED under a name (frontend, localStorage)
All time maths happens here with clock.now(). The frontend refetches every 60 s, so badges
and open/closed stay correct on a page left open while the clock moves toward gate time.

Squad deadline (Phase 5): while I'm in a squad of 2+ people, the frontend also sends
squad=CODE (with my login token). The badges then race the SQUAD's earliest deadline, and the
answer says whose it is (squad_deadline: {name, is_me}) for the "Squad deadline · Kabir's" label.
If the code is wrong or I'm not in that squad, it quietly falls back to my own deadline.

Data source (Phase 6.5): every answer says data_source = "live" | "replay" | "mock", the least-live
source among what's on the page, for the "Live Swiggy data" / "Replay" / "Mock data" badge.

Any city (UI Step 3): hostel gate and class deadlines only apply near campus; far from it they are
ignored (the picker offers only a custom time there). area_note explains what the data means far
from campus: mock restaurants moved to the pin, no mock restaurants, or replayed campus answers.

Rule: restaurant data comes only from the provider (Depends(get_provider)), never from JSON files.
Filtering and sorting happen in the browser (frontend/src/lib/filters.js): the list is small,
and chips should react instantly.
"""
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from .. import config
from ..db import get_session
from ..models import User
from ..providers import get_provider
from ..providers.base import DataProvider
from ..schemas import (
    Campus,
    Category,
    Deadline,
    MenuItem,
    MenuSection,
    ResolvedLocation,
    RestaurantDetail,
    RestaurantList,
    SquadDeadlineInfo,
)
from ..services import campus, cart_logic, categories, clock, time_filter
from ..services.cards import make_card, make_cards
from .auth import optional_user

router = APIRouter(prefix="/api", tags=["discovery"])

# Mock menu sections in the order we show them. Swiggy's own sections keep Swiggy's order.
MENU_SECTION_ORDER = ["Starters", "Mains", "Combos", "Desserts", "Drinks"]
# The badge shows the LEAST live source on a page: one replayed dish makes the page "Replay".
SOURCES_BEST_FIRST = ["live", "replay", "mock"]

# Reused query parameters, with limits so nonsense coordinates get a clear 422 error.
LAT = Query(..., ge=-90, le=90, description="Delivery latitude")
LNG = Query(..., ge=-180, le=180, description="Delivery longitude")
NEED_BY = Query(None, description="Deadline kind: gate, class or custom (leave out for no deadline)")
GATE_SPOT = Query(None, description="Hostel spot id, for need_by=gate")
BY = Query(None, description="Time like 21:30, for need_by=custom")
LABEL = Query(None, max_length=30, description="need_by=custom: the saved time's name, e.g. Hostel curfew")
SQUAD = Query(None, description="My squad's code: badges then use the squad's earliest deadline")
CATEGORY = Query(None, description="Food category id (GET /api/categories): only restaurants in it")


def deadline_or_422(
    need_by: Optional[str],
    gate_spot: Optional[str],
    by: Optional[str],
    now: datetime,
    lat: float,
    lng: float,
    label: Optional[str] = None,
):
    if need_by in ("gate", "class") and not campus.is_near_campus(lat, lng):
        return None  # campus deadlines mean nothing far from campus; only a custom time does
    try:
        return time_filter.deadline_for(need_by, gate_spot, by, now, campus.get_campus(), label)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


def area_note(source: str, lat: float, lng: float, shown: int) -> Optional[str]:
    """A banner line when the pin is far from campus, so nobody mistakes what they see. None near campus."""
    if campus.is_near_campus(lat, lng):
        return None
    if source == "mock":
        if config.MOCK_FOLLOWS_LOCATION:
            return "Demo restaurants (fictional) near your pin."
        return None if shown else "No demo restaurants here: use live mode."
    if source == "replay":
        return ("Replay: these Swiggy answers were recorded near campus, so distances and times "
                "are for campus, not your pin.")
    return ("Live Swiggy restaurants near your pin. Menus load for the saved Swiggy address "
            "(near campus), so a few may not open.")


def page_source(sources: list[str], fallback: str) -> str:
    return max(sources, key=SOURCES_BEST_FIRST.index) if sources else fallback


def menu_sections(items: list[MenuItem], more_per_section: dict[str, int]) -> list[MenuSection]:
    """Group dishes into sections.

    Mock menus: MENU_SECTION_ORDER, with the bestsellers in a "Recommended" section on top.
    Swiggy menus: Swiggy's own sections in Swiggy's order, including its own "Recommended".
    """
    names = list(dict.fromkeys(item.section for item in items))  # in the provider's order, once each
    sections = []
    if all(item.data_source == "mock" for item in items):
        names.sort(key=lambda name: MENU_SECTION_ORDER.index(name) if name in MENU_SECTION_ORDER else len(MENU_SECTION_ORDER))
        sections.append(MenuSection(name="Recommended", items=[item for item in items if item.bestseller]))
    for name in names:
        section_items = [item for item in items if item.section == name]
        sections.append(MenuSection(name=name, items=section_items, more_on_swiggy=more_per_section.get(name, 0)))
    return [section for section in sections if section.items]  # hide empty sections


def pick_deadline(
    session: Session, user: Optional[User], squad: Optional[str], mine: Optional[Deadline], now: datetime
) -> tuple[Optional[Deadline], Optional[SquadDeadlineInfo]]:
    """My squad's earliest deadline if I'm in a squad (and someone set one), else my own."""
    owner = cart_logic.squad_deadline_for(session, squad, user, now)
    if owner is None:
        return mine, None
    return owner.deadline, SquadDeadlineInfo(name=owner.name, is_me=user is not None and owner.user_id == user.id)


@router.get("/campus", response_model=Campus)
def get_campus_info():
    return campus.get_campus()


@router.get("/location/resolve", response_model=ResolvedLocation)
def resolve_location(lat: float = LAT, lng: float = LNG):
    return campus.resolve_gps(lat, lng)


@router.get("/categories", response_model=list[Category])
def list_categories():
    return categories.all_categories()


@router.get("/restaurants", response_model=RestaurantList)
def list_restaurants(
    lat: float = LAT,
    lng: float = LNG,
    need_by: Optional[Literal["gate", "class", "custom"]] = NEED_BY,
    gate_spot: Optional[str] = GATE_SPOT,
    by: Optional[str] = BY,
    label: Optional[str] = LABEL,
    squad: Optional[str] = SQUAD,
    category: Optional[str] = CATEGORY,
    provider: DataProvider = Depends(get_provider),
    user: Optional[User] = Depends(optional_user),
    session: Session = Depends(get_session),
):
    now = clock.now()  # one timestamp for the whole list, so every card agrees
    deadline, squad_info = pick_deadline(session, user, squad, deadline_or_422(need_by, gate_spot, by, now, lat, lng, label), now)
    restaurants = provider.list_restaurants(lat, lng)
    if category is not None:
        chosen = categories.find(category)
        if chosen is None:
            raise HTTPException(status_code=404, detail="We don't have that food category.")
        restaurants = [r for r in restaurants if categories.matches(chosen, r)]
    source = page_source([r.data_source for r in restaurants], provider.name)
    return RestaurantList(
        now_label=clock.format_time(now),
        deadline=deadline,
        squad_deadline=squad_info,
        restaurants=make_cards(restaurants, lat, lng, now, deadline),
        data_source=source,
        area_note=area_note(source, lat, lng, len(restaurants)),
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantDetail)
def restaurant_detail(
    restaurant_id: str,
    lat: float = LAT,
    lng: float = LNG,
    need_by: Optional[Literal["gate", "class", "custom"]] = NEED_BY,
    gate_spot: Optional[str] = GATE_SPOT,
    by: Optional[str] = BY,
    label: Optional[str] = LABEL,
    squad: Optional[str] = SQUAD,
    provider: DataProvider = Depends(get_provider),
    user: Optional[User] = Depends(optional_user),
    session: Session = Depends(get_session),
):
    now = clock.now()
    deadline, squad_info = pick_deadline(session, user, squad, deadline_or_422(need_by, gate_spot, by, now, lat, lng, label), now)
    restaurant = provider.get_restaurant(restaurant_id, lat, lng)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="We couldn't find that restaurant.")

    items = provider.get_menu(restaurant_id)
    extras = provider.get_menu_extras(restaurant_id)
    source = page_source([restaurant.data_source] + [item.data_source for item in items], provider.name)
    return RestaurantDetail(
        now_label=clock.format_time(now),
        deadline=deadline,
        squad_deadline=squad_info,
        restaurant=make_card(restaurant, lat, lng, now, deadline),
        sections=menu_sections(items, extras.more_per_section),
        coupons=extras.coupons,
        data_source=source,
        area_note=area_note(source, lat, lng, 1),
    )
