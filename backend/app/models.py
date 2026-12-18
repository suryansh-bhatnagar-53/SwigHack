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
    """One cart = one restaurant. A solo cart is simply a group of one (mode="solo")."""

    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)  # 6-char join code, e.g. "K7QX2M"
    restaurant_id: str
    restaurant_name: str  # copied so lists don't need a provider call
    host_id: int = Field(foreign_key="user.id")
    mode: str = "solo"  # "solo" | "group"
    status: str = "open"  # "open" -> "locked" -> "ordered"   (or "cancelled")
    # Where the food goes (the host's chosen location)
    delivery_label: str  # e.g. "Sai Hostel (Boys)"
    delivery_spot_id: Optional[str] = None  # campus spot id, if picked from campus.json
    delivery_lat: float
    delivery_lng: float
    # Phase 5: the bill everyone pays against, saved (as JSON text) when the host locks. It is
    # kept after unlocking, so the next lock can tell whether anyone's share changed.
    bill_json: Optional[str] = None
    bill_version: int = 0  # 1 at the first lock; +1 each time a lock produces a different bill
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
    pay_status: str = "pending"  # "pending" -> "marked_paid" (member) -> "received" (host)
    # Their share (₹) when they were last marked paid or received. If a new bill changes their
    # share, the mark is reset and this explains it: "you'd paid ₹120; it's now ₹130".
    marked_share: Optional[int] = None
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


class Order(SQLModel, table=True):
    """A placed order. The cart (and its members/items) stays in the DB with status "ordered"."""

    __tablename__ = "orders"  # "order" is a reserved word in SQL

    id: Optional[int] = Field(default=None, primary_key=True)
    cart_id: int = Field(foreign_key="cart.id", index=True)
    host_id: int = Field(foreign_key="user.id")
    restaurant_id: str
    restaurant_name: str
    mode: str  # "solo" | "group"
    delivery_label: str
    total: int  # whole rupees
    # The bill as it was when the order was placed (JSON text), so history never changes.
    bill_json: str
    provider_order_id: Optional[str] = None  # "MOCK-..." in mock mode
    placed_at: NaiveDatetime = Field(default_factory=now)
    # The group deadline at the moment of ordering, for "arrives X min before gate closes"
    need_by_at: Optional[NaiveDatetime] = None
    need_by_label: Optional[str] = None
    # Delivery simulation inputs (used by services/delivery_sim.py in Phase 6)
    prep_minutes: int
    travel_minutes: int
    sim_speed: int = 1  # 1 = real time, 60 = one minute per second
    sim_elapsed_before: float = 0.0  # simulated seconds that passed before the last speed change
    sim_rebased_at: NaiveDatetime = Field(default_factory=now)  # app time when the current speed started
