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


def resolve_gps(lat: float, lng: float, campus: Optional[Campus] = None) -> ResolvedLocation:
    """Turn the browser's GPS reading into a delivery location.

    1. Far from campus (e.g. testing from home) -> use the campus default spot, and say so.
    2. Very close to a known spot -> use that spot (so hostel gate times apply).
    3. Otherwise -> "Current location" with the raw coordinates.
    """
    campus = campus or _campus
    km_from_centre = geo.haversine_km(lat, lng, campus.centre.lat, campus.centre.lng)

    if km_from_centre > campus.outside_campus_km:
        default = find_spot(campus.default_spot_id, campus)
        return ResolvedLocation(
            label=default.name,
            lat=default.lat,
            lng=default.lng,
            spot_id=default.id,
            source="campus_default",
            note=f"You seem to be about {km_from_centre:.0f} km from campus, so we're delivering to "
            f"{default.name}. You can pick a different spot anytime.",
        )

    nearest = min(campus.spots, key=lambda spot: geo.haversine_km(lat, lng, spot.lat, spot.lng))
    metres_to_nearest = geo.haversine_km(lat, lng, nearest.lat, nearest.lng) * 1000
    if metres_to_nearest <= campus.nearby_spot_m:
        return ResolvedLocation(
            label=nearest.name,
            lat=nearest.lat,
            lng=nearest.lng,
            spot_id=nearest.id,
            source="gps",
            note=f"Looks like you're at {nearest.name}.",
        )

    return ResolvedLocation(label="Current location (on campus)", lat=lat, lng=lng, source="gps")
