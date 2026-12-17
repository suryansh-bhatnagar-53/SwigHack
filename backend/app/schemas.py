"""Shapes of data that providers return (and the API sends), as Pydantic models.

This is the contract between "where data comes from" and the rest of the app:
- MockProvider builds these from our JSON files.
- SwiggyMCPProvider (Phase 6.5) will translate Swiggy's real responses into these SAME shapes.
So routes, services and the frontend never care which provider is active.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class Restaurant(BaseModel):
    id: str
    name: str
    emoji: str  # stands in for a photo (no copyrighted images)
    cuisines: list[str]  # e.g. ["North Indian", "Chinese"]
    pure_veg: bool  # True = serves only veg food
    rating: float  # 3.2 - 4.8 in mock data
    rating_count: int
    cost_for_two: int  # whole rupees
    prep_minutes: int  # average time to prepare an order
    opens_at: str  # "11:00" (24h, campus local time)
    closes_at: str  # "23:30"; may be past midnight, e.g. "02:00"
    lat: float
    lng: float
    locality: str = ""  # area name shown under the restaurant name
    offer: Optional[str] = None  # e.g. "20% off up to ₹60"


class MenuItem(BaseModel):
    id: str
    restaurant_id: str
    name: str
    description: str = ""
    price: int  # whole rupees
    is_veg: bool
    section: str  # "Starters" | "Mains" | "Combos" | "Desserts" | "Drinks"
    bestseller: bool = False  # bestsellers also appear in the "Recommended" section
    emoji: str = "🍽️"


# --- What the discovery API sends (Phase 2) ------------------------------------


class Deadline(BaseModel):
    """When the food must arrive (Phase 3). Worked out on the server with the app clock."""

    kind: str  # "gate" | "class" | "custom"
    label: str  # what the deadline is: "Girls Hostel B gate", "11:00 AM class", "Your time"
    status: str  # "upcoming" | "passed" (the gate has already closed) | "none" (no more classes today)
    due_at: Optional[datetime] = None  # naive IST; for comparing deadlines on the server only
    due_label: str = ""  # "9:00 PM"
    minutes_left: Optional[int] = None  # only when upcoming
    message: str  # ready to show: "42 min left", "Girls Hostel B gate closed at 9:00 PM"


class RestaurantCard(Restaurant):
    """A restaurant plus facts the backend works out for the user's location and the current time."""

    distance_km: float  # estimated ROAD distance (straight line x ROAD_FACTOR); shown as "~2.4 km"
    eta_minutes: int  # point estimate (prep + ride + buffer)
    eta_low: int  # 5-minute window shown to users, e.g. 25-30
    eta_high: int
    eta_label: str  # "25–30 min"
    is_open: bool  # open right now (app clock)
    opens_at_label: str  # "6:30 AM"
    closes_at_label: str  # "11:00 PM"
    badge: Optional[str] = None  # "ok" | "tight" | "late"; None when no deadline is set
    badge_label: Optional[str] = None  # "🟢 Arrives by 8:45 PM · 15 min spare"


class RestaurantList(BaseModel):
    """GET /api/restaurants. The frontend refetches this every 60 s, so badges follow the clock."""

    now_label: str  # app time when this was worked out, e.g. "8:52 PM"
    deadline: Optional[Deadline] = None
    restaurants: list[RestaurantCard]


class MenuSection(BaseModel):
    name: str  # "Recommended", "Starters", ...
    items: list[MenuItem]


class RestaurantDetail(BaseModel):
    now_label: str
    deadline: Optional[Deadline] = None
    restaurant: RestaurantCard
    sections: list[MenuSection]  # only non-empty sections, in menu order


# --- Our campus (app/data/campus.json): the same in mock and live mode -------


class LatLng(BaseModel):
    lat: float
    lng: float


class CampusSpot(BaseModel):
    id: str  # "boys-hostel-a"
    name: str  # "Boys Hostel A"
    type: str  # "boys_hostel" | "girls_hostel" | "academic" | "gate" | "other"
    lat: float
    lng: float
    gate_closes: Optional[str] = None  # hostels only, "22:00"


class Campus(BaseModel):
    name: str
    is_placeholder_location: bool  # True until scripts/move_campus.py sets the real centre
    centre: LatLng
    outside_campus_km: float  # GPS farther than this from the centre -> use the default spot
    nearby_spot_m: int  # GPS this close to a spot -> treat it as that spot
    default_spot_id: str
    minutes_before_class: int  # "Before class" deadlines want food this many minutes early
    class_slots: list[str]  # ["09:00", "10:00", ...]
    # Hostel gates reopen in the morning. Between a gate's closing time and this, its deadline
    # has passed. Optional in campus.json (default 6:00 AM).
    gates_reopen_at: str = "06:00"
    spots: list[CampusSpot]


class ResolvedLocation(BaseModel):
    """Where to deliver, worked out from raw GPS coordinates."""

    label: str  # shown as "Delivering to: <label>"
    lat: float
    lng: float
    spot_id: Optional[str] = None  # set when the GPS point is at (or defaulted to) a campus spot
    source: str  # "gps" | "campus_default"
    note: Optional[str] = None  # friendly explanation, e.g. why we used the default spot


# --- Orders (Phase 6) ------------------------------------------------------


class OrderLine(BaseModel):
    menu_item_id: str
    quantity: int


class PlaceOrderRequest(BaseModel):
    """What the app hands a provider when the host places an order."""

    restaurant_id: str
    lines: list[OrderLine]
    delivery_label: str
    delivery_lat: float
    delivery_lng: float
    total: int
    host_confirmed: bool  # must be True: set only by the final "Place order" screen


class PlaceOrderResult(BaseModel):
    provider_order_id: str
    status: str  # "placed"
