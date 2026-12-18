"""Swiggy's JSON -> our shapes (schemas.py). Pure functions: no network, no files, easy to test.

Every field name here is one Swiggy really returned in read-only calls on 18 Dec 2026
(listed in docs/swiggy_mcp_tools.md, "Notes for SquadSync"). Nothing is guessed.
We read only the structured JSON (structuredContent), never Swiggy's text replies.

Decisions (team, 18 Dec):
- Names: Swiggy marks sponsored results "KFC (Ad)"; we drop the " (Ad)": our ranking is our own.
- Prices: Swiggy has prices like 157.5; we keep whole rupees, rounded half up (157.5 -> 158).
- ETA window: from "35-40 MINS" plus deliveryTimeMinutes, which is sometimes higher (42):
  low = the range's start, high = the larger of the two. Badges use the high end.
- Veg: a dish without isVeg (egg dishes) counts as non-veg. A restaurant is pure veg only if veg is true.
- Missing inStock = sold out (see MISSING_IN_STOCK_MEANS_SOLD_OUT).
- Photos are never used: an emoji stands in, picked from the dish name / cuisines.
"""
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from ..schemas import CouponSummary, MenuItem, Restaurant, SwiggyFacts

# The team is checking 5 dishes without "inStock" in the Swiggy app. Until then they count as
# sold out. ONE-LINE FLIP: set this to False to show such dishes as available.
MISSING_IN_STOCK_MEANS_SOLD_OUT = True

AD_SUFFIX = re.compile(r"\s*\(Ad\)\s*$")

# First match wins, so specific dishes come before broad words ("Chicken Biryani" -> 🍛).
EMOJI_WORDS = [
    ("biryani", "🍛"), ("pizza", "🍕"), ("burger", "🍔"), ("roll", "🌯"), ("wrap", "🌯"),
    ("momo", "🥟"), ("maggi", "🍜"), ("noodle", "🍜"), ("thali", "🍱"), ("sandwich", "🥪"),
    ("dosa", "🫓"), ("idli", "🫓"), ("uttapam", "🫓"), ("paratha", "🫓"), ("south indian", "🫓"),
    ("fries", "🍟"), ("cake", "🍰"), ("bakery", "🧁"), ("dessert", "🍨"), ("ice cream", "🍨"),
    ("shake", "🥤"), ("juice", "🧃"), ("beverage", "🥤"), ("coffee", "☕"), ("tea", "☕"), ("chai", "☕"),
    ("pakod", "🧆"), ("rice", "🍚"), ("paneer", "🧀"), ("chicken", "🍗"), ("egg", "🥚"),
    ("chinese", "🥡"), ("fast food", "🍔"), ("dhaba", "🍛"), ("mughlai", "🍛"), ("indian", "🍛"),
]


def emoji_for(*texts: str) -> str:
    """The name first, then the cuisines in Swiggy's order (the first cuisine is the main one)."""
    for text in texts:
        for word, emoji in EMOJI_WORDS:
            if re.search(r"\b" + re.escape(word), text.lower()):  # word START only: "tea" must not match "steak"
                return emoji
    return "🍽️"


def clean_name(name: str) -> str:
    return AD_SUFFIX.sub("", name).strip()


def first_number(text: Optional[str]) -> Optional[int]:
    """'₹400 for two' -> 400. None if there is no number."""
    match = re.search(r"\d+", text or "")
    return int(match.group()) if match else None


def count_from(text: Optional[str]) -> int:
    """Swiggy writes rating counts like '3.3K+', '3.9K+ ratings' or '338'. -> 3300, 3900, 338."""
    match = re.search(r"(\d+(?:\.\d+)?)\s*(K?)", text or "", re.IGNORECASE)
    if not match:
        return 0
    number = float(match.group(1))
    return int(number * 1000) if match.group(2) else int(number)


def whole_rupees(price) -> int:
    """157.5 -> 158 and 523.95 -> 524: half up, the way people round money (not Python's round())."""
    return int(Decimal(str(price)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def eta_window(minutes: Optional[int], range_text: Optional[str]) -> Optional[tuple[int, int, int]]:
    """(eta, low, high) from deliveryTimeMinutes and "35-40 MINS". None if Swiggy gave no time."""
    numbers = [int(n) for n in re.findall(r"\d+", range_text or "")]
    if minutes is None and not numbers:
        return None
    if minutes is None:
        minutes = numbers[-1]
    if len(numbers) >= 2:
        return minutes, numbers[0], max(numbers[1], minutes)
    return minutes, minutes, minutes


def in_stock(raw_item: dict) -> bool:
    if "inStock" in raw_item:
        return raw_item["inStock"] == 1
    return not MISSING_IN_STOCK_MEANS_SOLD_OUT


def _restaurant(raw: dict, source: str, *, is_open: bool, eta, rating_text, cost_text, distance) -> Optional[Restaurant]:
    if not raw.get("id") or not raw.get("name") or eta is None:
        return None  # no id, name or delivery time: we can't list it or promise a time for it
    eta_minutes, low, high = eta
    cuisines = raw.get("cuisines") or []
    return Restaurant(
        id=str(raw["id"]),
        name=clean_name(raw["name"]),
        emoji=emoji_for(raw["name"], *cuisines),
        cuisines=cuisines,
        pure_veg=raw.get("veg") is True,
        rating=raw.get("avgRating"),
        rating_count=count_from(rating_text),
        cost_for_two=first_number(cost_text) or 0,
        locality=raw.get("areaName") or "",
        offer=raw["freeDelivery"].capitalize() if raw.get("freeDelivery") else None,  # "FREE DELIVERY"
        swiggy=SwiggyFacts(is_open=is_open, eta_minutes=eta_minutes, eta_low=low, eta_high=high, distance_km=distance),
        data_source=source,
    )


def restaurant_from_search(raw: dict, source: str) -> Optional[Restaurant]:
    """One entry of search_restaurants' restaurants[]."""
    return _restaurant(
        raw,
        source,
        is_open=raw.get("availabilityStatus") == "OPEN",  # CLOSED and UNAVAILABLE both mean: can't order now
        eta=eta_window(raw.get("deliveryTimeMinutes"), raw.get("deliveryTimeRange")),
        rating_text=raw.get("totalRatings"),
        cost_text=raw.get("costForTwo"),
        distance=raw.get("distanceKm"),
    )


def restaurant_from_menu(raw: dict, source: str) -> Optional[Restaurant]:
    """The restaurant{} block of get_restaurant_menu (same facts, other field names, no distance)."""
    return _restaurant(
        raw,
        source,
        is_open=raw.get("isOpen") is True,
        eta=eta_window(raw.get("deliveryTime"), raw.get("slaString")),
        rating_text=raw.get("totalRatingsString"),
        cost_text=raw.get("costForTwoMessage"),
        distance=None,
    )


def menu_items(categories: list[dict], restaurant_id: str, source: str) -> tuple[list[MenuItem], dict[str, int]]:
    """All dishes of get_restaurant_menu's categories[], and how many each section is missing.

    Swiggy sends at most 10 dishes per category (totalItems says how many there are). Nested
    categories carry subcategories[], each with items[]: their dishes go under the category's title.
    "Recommended" repeats dishes from other sections: we keep it (same id = same cart line).
    """
    items, more = [], {}
    for category in categories:
        title = category.get("title") or "Menu"
        raw_items = list(category.get("items") or [])
        for sub in category.get("subcategories") or []:
            raw_items += sub.get("items") or []
        for raw in raw_items:
            if not raw.get("id") or not raw.get("name") or raw.get("price") is None:
                continue
            items.append(
                MenuItem(
                    id=str(raw["id"]),
                    restaurant_id=restaurant_id,
                    name=raw["name"],
                    description=raw.get("description") or "",
                    price=whole_rupees(raw["price"]),
                    is_veg=raw.get("isVeg") is True,
                    section=title,
                    bestseller=raw.get("isBestseller") is True,
                    emoji=emoji_for(raw["name"]),
                    in_stock=in_stock(raw),
                    data_source=source,
                )
            )
        missing = (category.get("totalItems") or 0) - len(raw_items)
        if missing > 0:
            more[title] = missing
    return items, more


def coupons_from(data: dict) -> Optional[CouponSummary]:
    """fetch_food_coupons. So far every reply had 0 coupons, so we only know the summary{} fields:
    we show counts, not coupon details. Shown only: SquadSync never applies a coupon.
    Coupons are out of scope (decided 18 Dec: Swiggy's COD-only list is always empty), so 0 coupons
    gives None and the menu page shows no coupons line at all."""
    summary = data.get("summary")
    if not isinstance(summary, dict):
        return None
    total = summary.get("total_coupons") or 0
    if total == 0:
        return None
    applicable = summary.get("applicable_coupons") or 0
    filter_label = summary.get("filter_applied") or ""
    note = f" ({filter_label})" if filter_label else ""
    message = f"Swiggy has {total} coupon{'s' if total != 1 else ''} here, {applicable} applicable{note}. See them in the Swiggy app."
    return CouponSummary(total=total, applicable=applicable, filter_label=filter_label, message=message)
