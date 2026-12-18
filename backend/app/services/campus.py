"""Our campus: spots (hostels, gates, blocks), hostel gate times and class slots.

This is OUR data (app/data/campus.json), not Swiggy's, so it is the same in mock and
live mode and does not go through the provider layer.
"""
import json
from pathlib import Path
from typing import Optional

from ..schemas import Campus, CampusSpot, ResolvedLocation
from . import geo

CAMPUS_FILE = Path(__file__).resolve().parent.parent / "data" / "campus.json"


def load_campus() -> Campus:
    with open(CAMPUS_FILE, encoding="utf-8") as f:
        return Campus(**json.load(f))  # Pydantic checks every field, so typos fail loudly


_campus = load_campus()  # read once when the server starts


def get_campus() -> Campus:
    return _campus


def find_spot(spot_id: str, campus: Optional[Campus] = None) -> Optional[CampusSpot]:
    campus = campus or _campus
    for spot in campus.spots:
        if spot.id == spot_id:
            return spot
    return None


def spot_near(lat: float, lng: float, campus: Optional[Campus] = None) -> Optional[CampusSpot]:
    """The campus spot within `nearby_spot_m` of this point (the closest one), or None.
    A pin or GPS reading that close counts as that spot, so its hostel gate time applies."""
    campus = campus or _campus
    nearest = min(campus.spots, key=lambda spot: geo.haversine_km(lat, lng, spot.lat, spot.lng))
    metres = geo.haversine_km(lat, lng, nearest.lat, nearest.lng) * 1000
    return nearest if metres <= campus.nearby_spot_m else None


def is_near_campus(lat: float, lng: float, campus: Optional[Campus] = None) -> bool:
    """True within `outside_campus_km` of the campus centre. Only there do campus things apply:
    hostel gate and class deadlines, campus spot chips. Elsewhere (any city) the app works too,
    with a custom deadline time only."""
    campus = campus or _campus
    return geo.haversine_km(lat, lng, campus.centre.lat, campus.centre.lng) <= campus.outside_campus_km


def resolve_gps(lat: float, lng: float, campus: Optional[Campus] = None) -> ResolvedLocation:
    """Turn the browser's GPS reading into a delivery location (any city, no snapping to campus).

    1. Very close to a known campus spot -> that spot (so its hostel gate time applies).
    2. Otherwise -> "Current location" with the raw coordinates, near campus or not.
    """
    campus = campus or _campus
    near = is_near_campus(lat, lng, campus)
    nearest = spot_near(lat, lng, campus)
    if nearest is not None:
        return ResolvedLocation(
            label=nearest.name,
            lat=nearest.lat,
            lng=nearest.lng,
            spot_id=nearest.id,
            source="gps",
            near_campus=True,
            note=f"Looks like you're at {nearest.name}.",
        )
    label = "Current location (on campus)" if near else "Current location"
    return ResolvedLocation(label=label, lat=lat, lng=lng, source="gps", near_campus=near)
