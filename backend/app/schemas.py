"""Shapes of data that providers return (and the API sends), as Pydantic models.

This is the contract between "where data comes from" and the rest of the app:
- MockProvider builds these from our JSON files.
- SwiggyMCPProvider (Phase 6.5) translates Swiggy's real responses into these SAME shapes
  (providers/swiggy_mapping.py).
So routes, services and the frontend never care which provider is active.
"""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class SwiggyFacts(BaseModel):
    """What Swiggy tells us directly (live or replayed), so we don't estimate it (Phase 6.5)."""

    is_open: bool  # availabilityStatus == "OPEN" (search) or isOpen (menu)
    eta_minutes: int  # Swiggy's delivery time: cooking + ride
    eta_low: int  # from "25-30 MINS"
    eta_high: int  # the higher of the range's end and eta_minutes (Swiggy's minutes can exceed its range)
    distance_km: Optional[float] = None  # Swiggy's distanceKm from where we searched, shown as-is; menus have none


class Restaurant(BaseModel):
    id: str
    name: str
    emoji: str  # stands in for a photo (no copyrighted images)
    cuisines: list[str]  # e.g. ["North Indian", "Chinese"]
    pure_veg: bool  # True = serves only veg food
    rating: Optional[float] = None  # 3.2 - 4.8 in mock data; None = new on Swiggy, no rating yet
    rating_count: int = 0
    cost_for_two: int  # whole rupees
    # Mock data has these; Swiggy doesn't send them (no coordinates, no opening hours).
    prep_minutes: Optional[int] = None  # average time to prepare an order
    opens_at: Optional[str] = None  # "11:00" (24h, campus local time)
    closes_at: Optional[str] = None  # "23:30"; may be past midnight, e.g. "02:00"
    lat: Optional[float] = None
    lng: Optional[float] = None
    locality: str = ""  # area name shown under the restaurant name
    offer: Optional[str] = None  # e.g. "20% off up to ₹60"
    swiggy: Optional[SwiggyFacts] = None  # None = mock: we estimate from coordinates and opening hours
    data_source: str = "mock"  # "live" | "replay" | "mock": where this record came from (page badge)


class MenuItem(BaseModel):
    id: str
    restaurant_id: str
    name: str
    description: str = ""
    price: int  # whole rupees (Swiggy prices like 157.5 are rounded half up: see swiggy_mapping.py)
    is_veg: bool
    section: str  # mock: "Starters" | "Mains" | "Combos" | "Desserts" | "Drinks"; live: Swiggy's category
    bestseller: bool = False  # mock: bestsellers also appear in the "Recommended" section
    emoji: str = "🍽️"
    in_stock: bool = True  # False = "Sold out": can't be added to a cart
    data_source: str = "mock"  # "live" | "replay" | "mock"


class CouponSummary(BaseModel):
    """Swiggy coupons for one restaurant (fetch_food_coupons, read-only). Shown, never applied."""

    total: int  # summary.total_coupons
    applicable: int  # summary.applicable_coupons
    filter_label: str = ""  # summary.filter_applied, e.g. "COD only"
    message: str  # ready to show


class MenuExtras(BaseModel):
    """Optional extras a provider may know about a menu (mock knows none)."""

    more_per_section: dict[str, int] = {}  # dishes Swiggy didn't send: "+12 more on Swiggy"
    coupons: Optional[CouponSummary] = None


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

    # Mock: estimated ROAD distance (straight line x ROAD_FACTOR). Live: Swiggy's distanceKm as-is.
    # Shown as "~2.4 km"; None when unknown (a restaurant we only know from its menu).
    distance_km: Optional[float] = None
    eta_minutes: int  # mock: point estimate (prep + ride + buffer); live: Swiggy's minutes
    eta_low: int  # window shown to users, e.g. 25-30
    eta_high: int
    eta_label: str  # "25–30 min"
    is_open: bool  # open right now (mock: opening hours + app clock; live: Swiggy says so)
    opens_at_label: Optional[str] = None  # "6:30 AM"; None when the provider has no opening hours
    closes_at_label: Optional[str] = None  # "11:00 PM"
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
    data_source: str  # "live" | "replay" | "mock": the least-live source on this page (badge)


class MenuSection(BaseModel):
    name: str  # "Recommended", "Starters", ...
    items: list[MenuItem]
    more_on_swiggy: int = 0  # dishes in this section that Swiggy didn't send (it sends up to 10)


class RestaurantDetail(BaseModel):
    now_label: str
    deadline: Optional[Deadline] = None
    squad_deadline: Optional[SquadDeadlineInfo] = None
    restaurant: RestaurantCard
    sections: list[MenuSection]  # only non-empty sections, in menu order
    coupons: Optional[CouponSummary] = None  # live/replay only
    data_source: str  # "live" | "replay" | "mock" (badge)


# --- Our campus (app/data/campus.json): the same in mock and live mode -------


class LatLng(BaseModel):
    lat: float
    lng: float


class CampusSpot(BaseModel):
    id: str  # "sai-hostel-boys"
    name: str  # "Sai Hostel (Boys)"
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


class CreateLobbyRequest(NeedByChoice):
    """Phase 6.7: "Plan with squad" starts a squad with no restaurant yet. The host's delivery
    spot is everyone's (the lobby screen says "Delivering to ...")."""

    delivery_label: str = Field(min_length=1, max_length=80)
    delivery_spot_id: Optional[str] = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)
    replace_current: bool = False


class PrefsRequest(BaseModel):
    """My lobby preferences. The budget includes my part of the fees and GST."""

    budget: int = Field(ge=50, le=5000)
    diet: Literal["veg", "nonveg"]
    cravings: str = Field("", max_length=100)


class UsePlanRequest(BaseModel):
    option: int = Field(ge=0, le=2)  # which option card the host tapped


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
    prefs_ready: bool = False  # lobby: has filled in budget + diet (their budget stays private)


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


# --- Squad lobby + "Plan our order" (Phase 6.7) ----------------------------------


class MyPrefs(BaseModel):
    budget: int
    diet: str  # "veg" | "nonveg"
    cravings: str


class PlanDish(BaseModel):
    menu_item_id: str
    name: str
    price: int
    qty: int
    is_veg: bool


class PlanMemberLine(BaseModel):
    """One person in a plan option: their dishes and exactly what they'd pay (bill_split)."""

    user_id: int
    name: str
    is_me: bool = False
    dishes: list[PlanDish]
    pays: int  # whole rupees, fees + GST included (the host also absorbs the rounding)
    my_budget: Optional[int] = None  # only on MY line: budgets stay private


class PlanOption(BaseModel):
    restaurant: RestaurantCard  # as it was when the plan was made (badge vs the squad deadline)
    people: list[PlanMemberLine]  # host first
    total: int
    why: str  # one line: AI-written, or our own sentence for the fallback


class PlanView(BaseModel):
    planned_by: str  # "ai" | "fallback"
    note: Optional[str] = None  # why it was planned without AI, in plain words
    message: Optional[str] = None  # when there are no options: why not
    options: list[PlanOption]


class LobbyView(BaseModel):
    my_prefs: Optional[MyPrefs] = None
    ready_count: int  # members who have filled in their preferences
    can_plan: bool  # host only, 2+ ready
    plan_blocked_reason: Optional[str] = None
    ai_available: bool  # False = the button says "Plan our order (without AI)"
    plan: Optional[PlanView] = None


class CartView(BaseModel):
    """GET /api/carts/mine and /api/carts/{code}. The frontend polls it every 2.5 s."""

    code: str
    status: str  # "lobby" | "open" | "locked" | "ordered" | "cancelled"
    mode: str  # "solo" | "group"
    now_label: str
    restaurant: Optional[RestaurantCard] = None  # None in a lobby; its badge races the squad's earliest deadline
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
    lobby: Optional[LobbyView] = None  # only while status == "lobby"
    planned_in_label: Optional[str] = None  # "Planned in 3m 15s": lobby started -> first lock


class MyCart(BaseModel):
    cart: Optional[CartView] = None  # None = not in a lobby, open or locked cart
    # Phase 6: my squad's newest order that hasn't been delivered yet (an ordered cart no longer
    # counts as "my cart", so I can start a new one while this is still on its way).
    live_order: Optional["LiveOrder"] = None


class CartPreview(BaseModel):
    """What the join screen shows before you join."""

    code: str
    status: str  # "lobby" = no restaurant yet: the squad is planning together
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    restaurant_emoji: str
    host_name: str
    delivery_label: str = ""  # where the food goes: the host's spot, the same for everyone
    member_count: int
    is_member: bool
    joinable: bool
    reason: Optional[str] = None  # why you can't join, in plain words


class MarkReceived(BaseModel):
    received: bool = True  # False = undo (back to "not received yet")


# --- Orders (Phase 6) ------------------------------------------------------


class OrderRequest(BaseModel):
    """POST /api/carts/{code}/order (from the host's final confirm screen)."""

    host_confirmed: bool = False  # must be True: only the "Place order" button on /cart/confirm sends it
    place_anyway: bool = False  # the host accepts that some members haven't been marked received


class OrderDish(BaseModel):
    name: str
    quantity: int
    is_veg: bool
    shared_with: int = 1  # how many people split it (1 = not shared)


class OrderPerson(BaseModel):
    """Who had what, and what they paid: frozen when the order was placed."""

    user_id: int
    name: str
    is_host: bool
    is_me: bool = False
    dishes: list[OrderDish]
    pays: int  # whole rupees (the host's share absorbs the rounding)
    settled: bool  # money received by the host when the order was placed (the host is always settled)


class OrderStage(BaseModel):
    key: str  # "placed" | "preparing" | "picked_up" | "on_the_way" | "delivered"
    label: str  # "Order placed", "Preparing your food", ...
    state: str  # "done" | "now" | "next"


class OrderView(BaseModel):
    """GET /api/orders/{id}: the tracking screen. Polled every 2.5 s until delivered.

    Every number is worked out on the server (services/delivery_sim.py), so the browser
    never does time maths: it just draws the rider at `progress` and shows the labels.
    """

    id: int
    cart_code: str
    restaurant_id: str
    restaurant_name: str
    restaurant_emoji: str
    delivery_label: str
    mode: str  # "solo" | "group"
    placed_label: str  # "8:12 PM"
    placed_date_label: str  # "Fri 18 Dec"
    total: int
    my_share: int
    is_host: bool
    stage: str  # the current stage key
    stage_label: str
    stages: list[OrderStage]
    progress: float  # 0..1: where the rider is between the restaurant (0) and the door (1)
    minutes_left: int  # simulated minutes to the door; 0 once delivered
    eta_label: str  # "12 min" / "Delivered"
    arrive_label: str  # "8:47 PM": when it reaches the door (or reached it)
    delivered: bool
    deadline_note: Optional[str] = None  # "13 min before Arjun's gate closes (9:00 PM)"; None = no deadline
    deadline_late: bool = False
    speed_label: str  # "Demo speed: 1 min = 1 s"
    simulated_label: str  # "Simulated order — not sent to Swiggy" (live/replay) or "Simulated order (mock data)"
    people: list[OrderPerson]  # host first
    bill_lines: list[BillLine]
    planned_in_label: Optional[str] = None  # "Planned in 3m 15s" (squads that started as a lobby)


class OrderSummary(BaseModel):
    """One row of GET /api/orders (history, newest first)."""

    id: int
    restaurant_name: str
    restaurant_emoji: str
    placed_label: str  # "Fri 18 Dec · 8:12 PM"
    total: int
    my_share: int
    people_count: int
    status_label: str  # "Delivered" / "On the way · 12 min"
    delivered: bool
    planned_in_label: Optional[str] = None


class LiveOrder(BaseModel):
    """My squad's order that is still on its way: the "🛵 Order on the way" bar on every page."""

    id: int
    cart_code: str
    restaurant_name: str
    restaurant_emoji: str
    stage_label: str  # "Preparing your food"
    minutes_left: int


MyCart.model_rebuild()  # MyCart (above) names LiveOrder before it is defined
