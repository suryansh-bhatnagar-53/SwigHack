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


class EtaBreakdown(BaseModel):
    """UI Step 4, mock restaurants only: where the delivery minutes come from.
    cooking + ride + traffic + handover = total (eta_minutes). Deadlines, badges and the delivery
    sim use planned (eta_high, the slow end of the window), which is always a bit more."""

    cooking_min: int  # the restaurant's prep time
    ride_min: int  # road distance at city speed, rounded up
    traffic_min: int = 0  # extra minutes from live traffic (TomTom, Step 5); 0 when not live
    live_traffic: bool = False  # True: traffic_min is TomTom's live delay; False: our estimate only
    handover_min: int  # parking, finding the gate, handing over
    total_min: int  # the sum of the parts = eta_minutes
    planned_min: int  # eta_high: the number deadlines use
    label: str  # "🍳 ~15 min cooking + 🛵 ~12 min ride (+3 min traffic) + 5 min handover"
    traffic_label: str  # "Live traffic (TomTom)" | "Estimate (no live traffic)"
    total_label: str  # "≈ 32 min. Deadlines use 35 min, the slow end of 30–35 min."


class RestaurantCard(Restaurant):
    """A restaurant plus facts the backend works out for the user's location and the current time."""

    # Mock: estimated ROAD distance (straight line x ROAD_FACTOR). Live: Swiggy's distanceKm as-is.
    # Shown as "~2.4 km"; None when unknown (a restaurant we only know from its menu).
    distance_km: Optional[float] = None
    eta_minutes: int  # mock: point estimate (prep + ride + buffer); live: Swiggy's minutes
    eta_low: int  # window shown to users, e.g. 25-30
    eta_high: int
    eta_label: str  # "25–30 min"
    eta_breakdown: Optional[EtaBreakdown] = None  # mock only; None = Swiggy's own estimate
    is_open: bool  # open right now (mock: opening hours + app clock; live: Swiggy says so)
    opens_at_label: Optional[str] = None  # "6:30 AM"; None when the provider has no opening hours
    closes_at_label: Optional[str] = None  # "11:00 PM"
    badge: Optional[str] = None  # "ok" | "tight" | "late"; None when no deadline is set
    badge_label: Optional[str] = None  # "Arrives by 8:45 PM · 15 min spare"
    category_id: Optional[str] = None  # its main food category (services/categories.py), for photos
    # True = show only veg photos for this place: pure veg, or a veg-only cuisine like "Jain" that Swiggy
    # didn't mark veg (categories.veg_photos_only). Photos only; the "Pure Veg" filter still uses pure_veg.
    veg_photos_only: bool = False


class CategoryPhoto(BaseModel):
    src: str  # one of our mock dish photos, e.g. "/images/dishes/m-bz-3.jpg"
    veg: bool  # True = no meat, fish or egg in the photo (= shows_meat false in credits.json)


class Category(BaseModel):
    """A food category (app/data/categories.json, our own data): "What's on your mind?"."""

    id: str
    name: str
    tagline: str
    image: str  # the tile photo (= photos[0]), e.g. "/images/dishes/m-cc-1.jpg"
    # Every photo that may stand for this food type, one per source file. Swiggy restaurants and dishes
    # get one of these; veg food only the veg ones (lib/photoPick.js).
    photos: list[CategoryPhoto]
    # True = this food is never veg (Seafood): its tile is hidden while the VEG switch is on. Every other
    # category has at least one veg photo for that case (tests/test_photos.py).
    meat_only: bool = False
    cuisines: list[str]  # a restaurant with any of these cuisines belongs here
    keywords: list[str]  # ... or with any of these words in its name (lower case)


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
    area_note: Optional[str] = None  # UI Step 3: e.g. "Demo restaurants (fictional) near your pin"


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
    area_note: Optional[str] = None  # UI Step 3: banner when the pin is far from campus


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
    outside_campus_km: float  # farther than this from the centre = off campus: no gate/class deadlines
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
    spot_id: Optional[str] = None  # set when the GPS point is at a campus spot
    source: str  # "gps"
    near_campus: bool = True  # False: far from campus, so only a custom deadline time applies
    note: Optional[str] = None  # friendly explanation, e.g. "Looks like you're at Sai Hostel"


class GeoPlace(BaseModel):
    """One address-search suggestion (TomTom, via services/tomtom.py)."""

    label: str  # place name, or the address when it's just an address
    detail: str = ""  # the address under a place name
    lat: float
    lng: float


class GeoSearchAnswer(BaseModel):
    """GET /api/geo/search: suggestions as you type, or why there are none."""

    available: bool  # False = no key / daily limit / TomTom error: "Address search unavailable"
    message: Optional[str] = None
    results: list[GeoPlace] = []


class PinLabel(BaseModel):
    """GET /api/geo/reverse: what to call a pin on the map."""

    label: str  # campus spot name, TomTom's address, or "Pinned location (30.2688, 77.9931)"
    spot_id: Optional[str] = None  # set when the pin is within nearby_spot_m of a campus spot
    source: Literal["spot", "tomtom", "fallback"]
    message: Optional[str] = None  # why it's a fallback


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
    label: Optional[str] = Field(None, max_length=30)  # custom: the saved time's name ("Hostel curfew")


class CreateCartRequest(NeedByChoice):
    restaurant_id: str
    mode: Literal["solo", "group"] = "solo"
    delivery_label: str = Field(min_length=1, max_length=80)
    delivery_spot_id: Optional[str] = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)
    replace_current: bool = False  # True = the user confirmed "discard / leave my current cart first"


class SetDeliveryRequest(BaseModel):
    """Host: where the squad's food goes (lobby or open cart). A campus spot id wins over the
    label/coordinates (the server uses the spot's own name and position)."""

    delivery_label: str = Field(min_length=1, max_length=80)
    delivery_spot_id: Optional[str] = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)


class DeliveryHint(BaseModel):
    """A gentle suggestion for a mixed-hostel squad: deliver to a shared spot (never forced)."""

    message: str  # "Your squad lives in different hostels. Deliver to Main Gate so everyone can collect?"
    spot_id: str  # "main-gate"
    label: str  # "Main Gate"
    lat: float
    lng: float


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


class ChooseRestaurantRequest(BaseModel):
    """C2, "Pick food ourselves": the host picks the restaurant; everyone adds their own dishes."""

    restaurant_id: str = Field(min_length=1, max_length=80)


class UsePlanRequest(BaseModel):
    option: int = Field(ge=0, le=2)  # which option card the host tapped


class VoteRequest(BaseModel):
    option: Optional[int] = Field(default=None, ge=0, le=2)  # the option I want; None = take my vote back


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
    can_change_delivery: bool = False  # host, lobby or open cart: change the squad's delivery spot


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
    updated_note: Optional[str] = None  # "Updated for Riya's change": refreshed without AI (C1)
    votes: list[str] = []  # who tapped "I want this" ("you" for me), in member order
    my_vote: bool = False
    most_wanted: bool = False  # the most votes (a tie: none of them)


class PlanView(BaseModel):
    planned_by: str  # "ai" | "fallback"
    note: Optional[str] = None  # why it was planned without AI, in plain words
    message: Optional[str] = None  # when there are no options: why not
    dropped: list[str] = []  # options removed by an update, with the reason ("Momo Lab can't make...")
    asked_by: Optional[str] = None  # a member (not the host) asked for this plan: their name, or "you"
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
    delivery_spot_id: Optional[str] = None
    delivery_lat: Optional[float] = None  # where the map picker starts when the host changes the spot
    delivery_lng: Optional[float] = None
    delivery_hint: Optional[DeliveryHint] = None  # mixed-hostel squad: "Deliver to Main Gate?"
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
    # C2: MY budget from the lobby (only ever sent to me) and a private warning when my share is over it
    my_budget: Optional[int] = None
    budget_note: Optional[str] = None  # "Your share is ₹212, over your ₹180 budget."


class MyCart(BaseModel):
    cart: Optional[CartView] = None  # None = not in a lobby, open or locked cart
    # Phase 6: my squad's newest order that hasn't been delivered yet (an ordered cart no longer
    # counts as "my cart", so I can start a new one while this is still on its way).
    live_order: Optional["LiveOrder"] = None
    # Squad chat (21 Dec): my squad's chat, new messages only when the poll sends ?chat=CODE&after=ID
    chat: Optional["SquadChatView"] = None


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
    # Money received by the host when the order was placed (the host is always settled). Sent only to the host
    # and to that person; None for everyone else, so squad-mates can't see who has or hasn't paid (21 Dec).
    settled: Optional[bool] = None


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
    eta_breakdown: Optional[EtaBreakdown] = None  # frozen at ordering; None = Swiggy's estimate
    arrive_label: str  # "8:47 PM": when it reaches the door (or reached it)
    delivered: bool
    deadline_note: Optional[str] = None  # "13 min before Arjun's gate closes (9:00 PM)"; None = no deadline
    deadline_late: bool = False
    speed_label: str  # "Demo speed: 1 min = 1 s"
    simulated_label: str  # "Simulated order — not sent to Swiggy" (live/replay) or "Simulated order (mock data)"
    people: list[OrderPerson]  # host first
    bill_lines: list[BillLine]
    planned_in_label: Optional[str] = None  # "Planned in 3m 15s" (squads that started as a lobby)
    # Tracking map (frozen on the order). Mock: both points + a route. Swiggy: delivery point only.
    restaurant_point: Optional[list[float]] = None  # [lat, lng]
    delivery_point: Optional[list[float]] = None
    route: Optional[list[list[float]]] = None  # restaurant -> door
    route_source: Optional[str] = None  # "tomtom" | "straight" ("Approximate route") | None
    rider_progress: float = 0.0  # 0..1 along the RIDE: 0 until picked up, 1 delivered (= progress)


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


# --- Squad chat (21 Dec; services/squad_chat.py) -------------------------------------------


class PostMessageRequest(BaseModel):
    """POST /api/carts/{code}/messages. A typed message, or one of the ready-made quick replies."""

    kind: Literal["text", "quick"]
    text: str = Field("", max_length=2000)  # "text": tidied to one line, then 1-300 characters (squad_chat checks)
    quick: Optional[str] = None  # "quick": a key from squad_chat.QUICK_REPLIES, e.g. "im_in"


class ChatMessageView(BaseModel):
    id: int
    kind: str  # "text" | "quick" | "event"
    text: str  # ready to show; events are worded for the viewer ("You locked the cart")
    author_name: Optional[str] = None  # who wrote it (None for events)
    is_mine: bool = False  # I wrote it (my events too)
    time_label: str  # "8:42 PM" (app clock)


class QuickReply(BaseModel):
    key: str
    label: str


class SquadChatView(BaseModel):
    code: str  # the squad's code: the page shows this chat only on that squad's screens
    status: str  # the cart's status: "lobby" | "open" | "locked" | "ordered"
    order_id: Optional[int] = None  # once ordered: the tracking page that shows this chat
    title: str  # "Arjun's squad" / "Your squad"
    fresh: bool  # True = the newest messages (replace what you have); False = only the ones after `after`
    messages: list[ChatMessageView]
    can_post: bool
    post_blocked_reason: Optional[str] = None
    quick_replies: list[QuickReply]


MyCart.model_rebuild()  # MyCart (above) names LiveOrder and SquadChatView before they are defined


# --- Apka AI (C3): the chat and its carts ------------------------------------------------


class AssistantBrief(BaseModel):
    """What the person wants, filled in during the chat (services/apka_ai.py cleans it)."""

    who: Optional[Literal["me", "squad"]] = None
    veg: Optional[bool] = None
    mood: str = ""
    food: str = ""
    budget: Optional[int] = None  # whole rupees, fees + GST included: the most they'll pay
    by: Optional[str] = None  # "21:30"
    no_deadline: bool = False


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=600)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(max_length=40)  # the page keeps the chat; newest last
    brief: AssistantBrief = AssistantBrief()
    lang: Optional[Literal["en", "hinglish", "hi"]] = None  # the chat's language so far (the page keeps it)


class ChatReply(BaseModel):
    reply: str
    brief: AssistantBrief
    ready: bool  # the brief is complete: the page asks for carts (me) or starts a squad (squad)
    by_ai: bool
    note: Optional[str] = None  # why this answer came without AI
    lang: str = "en"  # the language this reply is in: "en" | "hinglish" | "hi"


class AssistantCartsRequest(BaseModel):
    brief: AssistantBrief
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)
    exclude: list[str] = Field(default_factory=list, max_length=12)  # restaurant ids already shown


class AssistantCarts(BaseModel):
    planned_by: str  # "ai" | "fallback"
    note: Optional[str] = None
    message: Optional[str] = None  # no carts: why not
    deadline_label: Optional[str] = None  # "By 9:30 PM · 2 h 10 min left"
    options: list[PlanOption]


class AssistantDish(BaseModel):
    menu_item_id: str = Field(max_length=80)
    qty: int = Field(ge=1, le=3)


class AssistantUseRequest(BaseModel):
    brief: AssistantBrief
    restaurant_id: str = Field(max_length=80)
    dishes: list[AssistantDish] = Field(min_length=1, max_length=3)
    delivery_label: str = Field(min_length=1, max_length=80)
    delivery_spot_id: Optional[str] = None
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)
    replace_current: bool = False
