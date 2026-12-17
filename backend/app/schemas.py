"""Shapes of data that providers return (and the API sends), as Pydantic models.

This is the contract between "where data comes from" and the rest of the app:
- MockProvider builds these from our JSON files.
- SwiggyMCPProvider (Phase 6.5) will translate Swiggy's real responses into these SAME shapes.
So routes, services and the frontend never care which provider is active.
"""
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
