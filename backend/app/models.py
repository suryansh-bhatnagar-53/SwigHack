"""Database tables (SQLite via SQLModel). Each class below is one table.

All tables are defined now (Phase 1) so the three of us can work in parallel without
editing this file at the same time. Phases 4-6 fill in the code that uses them.

Conventions:
- Money is whole rupees (int). The bill split service does exact maths, then rounds once.
- Datetimes are campus local time (IST) without timezone info; see services/clock.py.
- Status fields are plain strings; the allowed values are listed in the comment.
"""
from typing import Optional

# NaiveDatetime = a datetime WITHOUT timezone info. This SQLModel version refuses to store a plain
# datetime unless it is timezone-aware; our rule is naive campus time (IST), so we say so here.
from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

from .services.clock import now


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    phone: str = Field(index=True, unique=True)  # login identity (mock OTP in mock mode)
    upi_id: Optional[str] = None  # mock UPI ID a host shows to members ("Pay ₹X to ...")
    created_at: NaiveDatetime = Field(default_factory=now)


class AuthToken(SQLModel, table=True):
    """A login session. The frontend keeps `token` in localStorage and sends it on every request."""

    token: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    created_at: NaiveDatetime = Field(default_factory=now)


class Cart(SQLModel, table=True):
    """One cart = one restaurant. A solo cart is simply a group of one (mode="solo").

    Phase 6.7: a squad can also start as a LOBBY (status "lobby", no restaurant yet). Members
    join with the same code and fill in their preferences; the host plans the order, and "Use
    this" picks the restaurant, adds everyone's dishes, and turns the lobby into an open cart.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)  # 6-char join code, e.g. "K7QX2M"
    restaurant_id: Optional[str] = None  # None while the squad is still a lobby
    restaurant_name: Optional[str] = None  # copied so lists don't need a provider call
    host_id: int = Field(foreign_key="user.id")
    mode: str = "solo"  # "solo" | "group"
    status: str = "open"  # ("lobby" ->) "open" -> "locked" -> "ordered"   (or "cancelled")
    # Where the food goes (the host's chosen location)
    delivery_label: str  # e.g. "Sai Hostel (Boys)"
    delivery_spot_id: Optional[str] = None  # campus spot id, if picked from campus.json
    delivery_lat: float
    delivery_lng: float
    # Phase 5: the bill everyone pays against, saved (as JSON text) when the host locks. It is
    # kept after unlocking, so the next lock can tell whether anyone's share changed.
    bill_json: Optional[str] = None
    bill_version: int = 0  # 1 at the first lock; +1 each time a lock produces a different bill
    # Phase 6.7: the options "Plan our order" showed (JSON text, see services/squad_planner.py)
    plan_json: Optional[str] = None
    planned_by: Optional[str] = None  # "ai" | "fallback" (planned without AI)
    # Measurement for the pitch: created_at (lobby started) -> plan_shown_at -> first_locked_at
    plan_shown_at: Optional[NaiveDatetime] = None  # the FIRST time a plan was shown
    first_locked_at: Optional[NaiveDatetime] = None
    created_at: NaiveDatetime = Field(default_factory=now)
    updated_at: NaiveDatetime = Field(default_factory=now)


class CartMember(SQLModel, table=True):
    """A person in a cart. Leaving a cart deletes the row (and that person's items).

    Leaving is not allowed once the cart is locked or after the member has paid (see routes/carts.py).
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id", index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    is_host: bool = False
    # This member's own "Need it by", fixed to a real time when they set it (so "next class"
    # doesn't jump to the class after once it passes). The group deadline = earliest of these.
    need_by_kind: Optional[str] = None  # "gate" | "class" | "custom"
    need_by_at: Optional[NaiveDatetime] = None
    need_by_label: Optional[str] = None  # e.g. "Girls Hostel B gate"
    # Where they live (a campus hostel spot id), if we know: the hostel of their gate deadline, or a
    # demo user's hostel. Only used for the "deliver to Main Gate?" hint in mixed-hostel squads.
    home_spot_id: Optional[str] = None
    pay_status: str = "pending"  # "pending" -> "marked_paid" (member) -> "received" (host)
    # Their share (₹) when they were last marked paid or received. If a new bill changes their
    # share, the mark is reset and this explains it: "you'd paid ₹120; it's now ₹130".
    marked_share: Optional[int] = None
    # Phase 6.7 lobby preferences. Only the member themself sees their budget; others see "ready".
    budget: Optional[int] = None  # the most they want to pay, whole rupees (fees + GST included)
    diet: Optional[str] = None  # "veg" | "nonveg"
    cravings: Optional[str] = None  # free text, up to 100 characters
    joined_at: NaiveDatetime = Field(default_factory=now)


class CartItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id", index=True)
    menu_item_id: str
    # Copied from the menu when added, so the cart doesn't change if the menu does
    name: str
    price: int  # per unit, whole rupees
    is_veg: bool
    quantity: int = 1
    added_by: int = Field(foreign_key="user.id")  # every item is tagged with who added it
    is_shared: bool = False  # True -> split among the users in SharedItemMember
    created_at: NaiveDatetime = Field(default_factory=now)


class SharedItemMember(SQLModel, table=True):
    """Who splits a shared item. One row per (item, person): a plain many-to-many table."""

    cart_item_id: int = Field(foreign_key="cartitem.id", primary_key=True)
    user_id: int = Field(foreign_key="user.id", primary_key=True)


class SquadMessage(SQLModel, table=True):
    """One line in a squad's chat (services/squad_chat.py). Only the squad's CURRENT members read it.

    A new table (21 Dec): the app creates missing tables at startup, so an existing squadsync.db
    keeps working without being deleted.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id", index=True)
    kind: str  # "text" (typed) | "quick" (a ready-made reply) | "event" (written by the app)
    # text: what they typed · quick: the quick reply's key · event: the event's key ("locked", "joined"...)
    body: str
    user_id: Optional[int] = Field(default=None, foreign_key="user.id", index=True)  # who wrote it / did it
    about_user_id: Optional[int] = Field(default=None, foreign_key="user.id")  # events about someone: "Arjun ticked Riya's payment"
    detail: Optional[str] = None  # events only: a restaurant name or an option count. Never money, budgets or diets.
    # Set only for lines that must exist once ("delivered:<order id>"): the database refuses a second copy
    # when two members poll at the same moment.
    once_key: Optional[str] = Field(default=None, unique=True)
    created_at: NaiveDatetime = Field(default_factory=now)


class Order(SQLModel, table=True):
    """A placed order (Phase 6). It is SIMULATED: it exists only in this database and is never
    sent to Swiggy, in any DATA_MODE. The cart (members, items) stays in the DB with status
    "ordered"; this row freezes everything history and tracking show, so they never change."""

    __tablename__ = "orders"  # "order" is a reserved word in SQL

    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id", index=True)
    host_id: int = Field(foreign_key="user.id")
    restaurant_id: str
    restaurant_name: str
    restaurant_emoji: str = "🍽️"
    mode: str  # "solo" | "group"
    data_mode: str  # DATA_MODE when placed: "live"/"replay" -> "Simulated order — not sent to Swiggy"
    delivery_label: str
    total: int  # whole rupees
    # The bill (JSON text, same shape as Cart.bill_json) and who had what (JSON list, see
    # services/order_logic.py), as they were when the order was placed.
    bill_json: str
    people_json: str
    placed_at: NaiveDatetime = Field(default_factory=now)
    # The squad deadline at the moment of ordering (the earliest member's), for
    # "arrives 13 min before Arjun's gate closes (9:00 PM)". None = nobody had a deadline.
    need_by_at: Optional[NaiveDatetime] = None
    need_by_kind: Optional[str] = None  # "gate" | "class" | "custom"
    need_by_label: Optional[str] = None  # "Sai Hostel (Boys) gate", "11:00 AM class", "Own time"
    need_by_owner_id: Optional[int] = None
    need_by_owner_name: Optional[str] = None
    # Delivery simulation (services/delivery_sim.py), in simulated minutes
    prep_minutes: int  # cooking time
    total_minutes: int  # placed -> at the door: the slow end of the ETA the badge used
    sim_speed: int = 60  # simulated minutes per real minute (DEMO_SPEED when placed)
    # UI Step 4: the ETA breakdown (schemas.EtaBreakdown as JSON) as it was when placed; None for
    # Swiggy restaurants (their ETA is one number). Its planned_min == total_minutes.
    eta_breakdown_json: Optional[str] = None
    # Tracking map (frozen when placed; services/road_route.py). Mock restaurants only get a
    # restaurant point and a route: Swiggy gives no restaurant coordinates, and we never guess one.
    restaurant_lat: Optional[float] = None
    restaurant_lng: Optional[float] = None
    delivery_lat: Optional[float] = None
    delivery_lng: Optional[float] = None
    route_json: Optional[str] = None  # [[lat, lng], ...] restaurant -> door, ≤ 300 points; None = no route
    route_source: Optional[str] = None  # "tomtom" (road route) | "straight" (fallback) | None
