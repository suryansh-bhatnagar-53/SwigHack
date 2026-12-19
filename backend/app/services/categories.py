"""Food categories for the home page's "What's on your mind?" row and the category pages.

This is OUR data (app/data/categories.json), like campus.json: the same in mock, live and replay
mode, so it does not go through the provider layer. A restaurant belongs to a category when one of
its cuisines is in the category's list, or a keyword appears in its name ("Biryani Bandits").
The category's photo is one of our mock dish photos (credited in IMAGE_CREDITS.md); Swiggy
restaurants get their first category's photo instead of Swiggy's images.
"""
import json
from pathlib import Path
from typing import Optional

from ..schemas import Category, Restaurant

CATEGORIES_FILE = Path(__file__).resolve().parent.parent / "data" / "categories.json"


def _load() -> list[Category]:
    with open(CATEGORIES_FILE, encoding="utf-8") as f:
        return [Category(**c) for c in json.load(f)]


_categories = _load()  # read once when the server starts


def all_categories() -> list[Category]:
    return _categories


def find(category_id: str) -> Optional[Category]:
    return next((c for c in _categories if c.id == category_id), None)


def matches(category: Category, restaurant: Restaurant) -> bool:
    cuisines = {c.lower() for c in restaurant.cuisines}
    name = restaurant.name.lower()
    return any(c.lower() in cuisines for c in category.cuisines) or any(k in name for k in category.keywords)


# Cuisines that only ever mean vegetarian food. Swiggy sometimes leaves "veg" unset for such places, and
# a meat photo on a Jain restaurant would be a real offence, so photos treat them as pure veg.
VEG_ONLY_CUISINES = {"jain", "pure veg", "vegetarian", "vegan", "satvik", "sattvik"}


def veg_photos_only(restaurant: Restaurant) -> bool:
    """True = this place may only show veg photos (pure veg, or a veg-only cuisine)."""
    return restaurant.pure_veg or any(c.strip().lower() in VEG_ONLY_CUISINES for c in restaurant.cuisines)


def first_match(restaurant: Restaurant) -> Optional[str]:
    """The restaurant's main category id (its photo stands in for a Swiggy restaurant's)."""
    # Name keywords first ("Biryani Bandits" -> biryani, not its "Hyderabadi" cuisine), then cuisines.
    name = restaurant.name.lower()
    for category in _categories:
        if any(k in name for k in category.keywords):
            return category.id
    for category in _categories:
        if matches(category, restaurant):
            return category.id
    return None
