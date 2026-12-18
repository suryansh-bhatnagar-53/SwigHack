"""Address search and pin labels for the location picker (UI port Step 2). Owner: Person B.

    GET /api/geo/search?q=&lat=&lng=   suggestions as you type (3+ characters), near the pin first
    GET /api/geo/reverse?lat=&lng=     a readable name for a pin: campus spot, address, or a fallback

Both call TomTom through services/tomtom.py, so the API key stays on the server. If TomTom
can't answer (no key, daily limit, error) the answers still arrive: search says
"Address search unavailable", and the pin is called "Pinned location (lat, lng)".
The map, the pin and GPS work without TomTom.
"""
from fastapi import APIRouter, Query

from ..schemas import GeoSearchAnswer, PinLabel
from ..services import campus, tomtom

router = APIRouter(prefix="/api/geo", tags=["geo"])

LAT = Query(..., ge=-90, le=90)
LNG = Query(..., ge=-180, le=180)


@router.get("/search", response_model=GeoSearchAnswer)
def search_addresses(
    q: str = Query(..., min_length=3, max_length=100, description="What the user typed"),
    lat: float = LAT,
    lng: float = LNG,
):
    try:
        return GeoSearchAnswer(available=True, results=tomtom.search(q, lat, lng))
    except tomtom.TomTomUnavailable as why:
        return GeoSearchAnswer(available=False, message=f"Address search unavailable: {why}")


@router.get("/reverse", response_model=PinLabel)
def label_for_pin(lat: float = LAT, lng: float = LNG):
    # A campus spot needs no TomTom call, and keeps hostel gate deadlines working.
    spot = campus.spot_near(lat, lng)
    if spot is not None:
        return PinLabel(label=spot.name, spot_id=spot.id, source="spot")
    fallback = f"Pinned location ({lat:.4f}, {lng:.4f})"
    try:
        address = tomtom.reverse(lat, lng)
    except tomtom.TomTomUnavailable as why:
        return PinLabel(label=fallback, source="fallback", message=str(why))
    if not address:
        return PinLabel(label=fallback, source="fallback", message="TomTom has no address for this spot")
    return PinLabel(label=address, source="tomtom")
