"""Distance and delivery-time estimates (mock data; Swiggy gives its own).

ETA = cooking + ride + handover (UI Step 4 shows it as exactly that breakdown).
Each part is a whole number of minutes, so the parts always add up to the ETA.
The numbers below are assumptions from our brief, kept as named constants so they
are easy to find, explain and change.
"""
import math

from .. import config

EARTH_RADIUS_KM = 6371.0
CITY_SPEED_KMPH = 20  # average rider speed in city traffic
HANDOVER_BUFFER_MIN = 5  # parking, finding the hostel gate, handing over
ROAD_FACTOR = config.ROAD_FACTOR  # roads are ~35% longer than the straight line (ROAD_FACTOR in .env)


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line ("as the crow flies") distance between two points on Earth, in km.

    Riders follow roads, which are longer: see road_km().
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def shift_point(lat: float, lng: float, old_centre: tuple, new_centre: tuple) -> tuple:
    """Move a point so it sits the same km north/south and east/west of new_centre as it did of
    old_centre. Used by scripts/move_campus.py and by the mock provider (mock follows the pin)."""
    old_lat, old_lng = old_centre
    new_lat, new_lng = new_centre
    # A degree of latitude is ~111 km everywhere, so north/south offsets copy across as-is.
    moved_lat = new_lat + (lat - old_lat)
    # A degree of longitude gets shorter away from the equator, so rescale the east/west
    # offset to keep the same distance in km.
    scale = math.cos(math.radians(old_lat)) / math.cos(math.radians(new_lat))
    moved_lng = new_lng + (lng - old_lng) * scale
    return round(moved_lat, 6), round(moved_lng, 6)


def road_km(straight_km: float, factor: float = ROAD_FACTOR) -> float:
    """Estimated road distance: the straight line times ROAD_FACTOR.

    We have no road map in the prototype, so this is an estimate; the UI shows it as "~2.4 km".
    """
    return straight_km * factor


def travel_minutes(distance_km: float) -> float:
    return distance_km / CITY_SPEED_KMPH * 60


def ride_minutes(distance_km: float) -> int:
    """Whole minutes on the road for the ROAD distance, rounded UP: better early than late."""
    return math.ceil(travel_minutes(distance_km))


def eta_minutes(prep_minutes: int, distance_km: float) -> int:
    """Minutes from ordering to food at the door. Pass the ROAD distance (road_km()).
    = cooking + ride (rounded up) + handover, the same parts the breakdown shows."""
    return prep_minutes + ride_minutes(distance_km) + HANDOVER_BUFFER_MIN


def eta_range(eta: int) -> tuple[int, int]:
    """Show ETAs as 5-minute windows, like "25-30 min": 27 -> (25, 30), 30 -> (30, 35).

    Deadline checks (services/time_filter.py) use the HIGH end, so we never promise too much.
    """
    low = eta // 5 * 5
    return low, low + 5
