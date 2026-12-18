"""Shapes of data that providers return (and the API sends), as Pydantic models.

This is the contract between "where data comes from" and the rest of the app:
- MockProvider builds these from our JSON files.
- SwiggyMCPProvider (Phase 6.5) will translate Swiggy's real responses into these SAME shapes.
So routes, services and the frontend never care which provider is active.
"""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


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


class SquadDeadlineInfo(BaseModel):
    """Set when the badges race my SQUAD's deadline (the earliest member's), not just mine."""

    name: str  # whose deadline it is, e.g. "Kabir"
    is_me: bool


class RestaurantList(BaseModel):
    """GET /api/restaurants. The frontend refetches this every 60 s, so badges follow the clock."""

    now_label: str  # app time when this was worked out, e.g. "8:52 PM"
    deadline: Optional[Deadline] = None
    squad_deadline: Optional[SquadDeadlineInfo] = None  # Phase 5: "Squad deadline · Kabir's"
    restaurants: list[RestaurantCard]


class MenuSection(BaseModel):
    name: str  # "Recommended", "Starters", ...
    items: list[MenuItem]


class RestaurantDetail(BaseModel):
    now_label: str
    deadline: Optional[Deadline] = None
    squad_deadline: Optional[SquadDeadlineInfo] = None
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


# --- Login (Phase 4) ---------------------------------------------------------


class UserOut(BaseModel):
    id: int
    name: str
    phone: str
    upi_id: Optional[str] = None


class LoginResult(BaseModel):
    token: str  # the frontend keeps it in localStorage and sends "Authorization: Bearer <token>"
    user: UserOut


class OtpRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    phone: str = Field(max_length=20, description="10-digit mobile number (checked in routes/auth.py)")


class OtpVerify(OtpRequest):
    otp: str


class DemoUserOut(BaseModel):
    key: str  # "riya"
    name: str
    hostel_spot_id: Optional[str] = None  # their hostel in campus.json, if it exists
    hostel_label: str = ""  # "Girls Hostel B · gate 9:00 PM"


class DemoLogin(BaseModel):
    key: str


class ProfileUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=40)
    upi_id: Optional[str] = Field(None, max_length=60)


# --- Carts (Phase 4) -----------------------------------------------------------


class NeedByChoice(BaseModel):
    """A member's "need by" choice, as the frontend saves it (resolved to a real time on the server)."""

    need_by: Optional[Literal["gate", "class", "custom"]] = None  # None = no deadline
    gate_spot: Optional[str] = None  # hostel spot id, for "gate"
    by: Optional[str] = None  # "21:30", for "custom"


class CreateCartRequest(NeedByChoice):
    restaurant_id: str
    mode: Literal["solo", "group"] = "solo"
    delivery_label: str = Field(min_length=1, max_length=80)
    delivery_spot_id: Optional[str] = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)
    replace_current: bool = False  # True = the user confirmed "discard / leave my current cart first"


class JoinCartRequest(NeedByChoice):
    replace_current: bool = False


class AddItemRequest(BaseModel):
    menu_item_id: str
    quantity: int = Field(1, ge=1, le=20)


class UpdateItemRequest(BaseModel):
    """Only the person who added the item may change it. Leave a field out to keep it."""

    quantity: Optional[int] = Field(None, ge=1, le=20)
    is_shared: Optional[bool] = None
    shared_with: Optional[list[int]] = None  # user ids; the adder is always included


class DeadlineOwner(BaseModel):
    """The squad's deadline: the earliest member deadline, and whose it is."""

    user_id: int
    name: str
    deadline: Deadline


class CartMemberView(BaseModel):
    user_id: int
    name: str
    is_host: bool
    is_me: bool
    pay_status: str  # "pending" | "marked_paid" | "received"
    deadline: Optional[Deadline] = None
    added_total: int  # rupees of items this person added (what they PAY is in CartView.bill)
    item_count: int


class CartItemView(BaseModel):
    id: int
    menu_item_id: str
    name: str
    price: int
    is_veg: bool
    quantity: int
    line_total: int
    added_by_id: int
    added_by_name: str
    is_mine: bool
    is_shared: bool
    shared_with: list[int]  # user ids splitting it (always includes the adder)
    shared_with_names: list[str]


class MyCartRights(BaseModel):
    """What the person asking may do right now, and why not. The UI hides or explains buttons
    with this; the server checks the same rules again on every request."""

    is_host: bool
    can_edit_items: bool
    can_leave: bool
    leave_blocked_reason: Optional[str] = None
    can_lock: bool
    lock_blocked_reason: Optional[str] = None
    can_unlock: bool
    can_cancel: bool
    can_order: bool  # everything is ready, including everyone's money received
    can_order_anyway: bool = False  # only the money is missing: the host may "Place anyway"
    order_blocked_reason: Optional[str] = None
    can_mark_paid: bool = False  # member: the bill is frozen and I owe something I haven't marked
    can_mark_received: bool = False  # host: the bill is frozen, so the checklist works


# --- The bill (Phase 5) --------------------------------------------------------
# Amounts in "paise" are hundredths of a rupee, so GST can show to the paisa (₹9.90 = 990).
# What people actually pay ("pays", "total") is always whole rupees.


class BillLine(BaseModel):
    label: str  # "Item total", "Delivery fee", "Platform fee", "GST (5% on food)", "Rounding"
    paise: int  # can be negative (Rounding)


class BillShare(BaseModel):
    user_id: int
    name: str
    is_host: bool
    is_me: bool
    food_paise: int  # their dishes + their part of shared dishes (to the paisa)
    extras_paise: int  # their part of the fees + GST, in proportion to their food
    rounding_paise: int  # pays − exact share: ≤ 0 for members (rounded down); the host absorbs the rest
    pays: int  # whole rupees
    pay_status: str  # "pending" | "marked_paid" | "received"
    settled: bool  # nothing more to collect: the host, a ₹0 share, or received
    marked_share: Optional[int] = None  # the share (₹) when they were last marked paid/received


class Bill(BaseModel):
    """Open cart: a live estimate. Locked cart: the frozen bill everyone pays against."""

    frozen: bool
    version: int  # 0 = never locked; +1 each time the host locks with a bill that changed
    lines: list[BillLine]  # add up to exactly `total` (in paise)
    total: int  # whole rupees
    shares: list[BillShare]  # host first; add up to exactly `total`
    everyone_settled: bool


class CartView(BaseModel):
    """GET /api/carts/mine and /api/carts/{code}. The frontend polls it every 2.5 s."""

    code: str
    status: str  # "open" | "locked" | "ordered" | "cancelled"
    mode: str  # "solo" | "group"
    now_label: str
    restaurant: RestaurantCard  # its badge races the squad's earliest deadline
    delivery_label: str
    host_name: str
    members: list[CartMemberView]  # host first
    items: list[CartItemView]
    item_count: int
    item_total: int
    group_deadline: Optional[DeadlineOwner] = None
    warning: Optional[str] = None  # shown to everyone: closed restaurant, or whose deadline is at risk
    bill: Optional[Bill] = None  # None while the cart is empty
    host_upi_id: Optional[str] = None  # where members pay the host (manual pay, Phase 5)
    pay_notice: Optional[str] = None  # to me: "the bill changed after you paid..."
    me: MyCartRights


class MyCart(BaseModel):
    cart: Optional[CartView] = None  # None = not in an open or locked cart


class CartPreview(BaseModel):
    """What the join screen shows before you join."""

    code: str
    status: str
    restaurant_id: str
    restaurant_name: str
    restaurant_emoji: str
    host_name: str
    member_count: int
    is_member: bool
    joinable: bool
    reason: Optional[str] = None  # why you can't join, in plain words


class MarkReceived(BaseModel):
    received: bool = True  # False = undo (back to "not received yet")


# --- Orders (Phase 6) ------------------------------------------------------


class OrderRequest(BaseModel):
    """POST /api/carts/{code}/order (from the host's cart screen)."""

    host_confirmed: bool = False  # Phase 6: set only by the final confirm screen
    place_anyway: bool = False  # the host accepts that some members haven't been marked received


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
