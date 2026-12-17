"""Distance and delivery-time estimates.

ETA = time to cook + time to ride + a small buffer.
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


def road_km(straight_km: float, factor: float = ROAD_FACTOR) -> float:
    """Estimated road distance: the straight line times ROAD_FACTOR.

    We have no road map in the prototype, so this is an estimate; the UI shows it as "~2.4 km".
    """
    return straight_km * factor


def travel_minutes(distance_km: float) -> float:
    return distance_km / CITY_SPEED_KMPH * 60


def eta_minutes(prep_minutes: int, distance_km: float) -> int:
    """Minutes from ordering to food at the door. Pass the ROAD distance (road_km()).

    Rounded UP: better early than late.
    """
    return math.ceil(prep_minutes + travel_minutes(distance_km) + HANDOVER_BUFFER_MIN)


def eta_range(eta: int) -> tuple[int, int]:
    """Show ETAs as 5-minute windows, like "25-30 min": 27 -> (25, 30), 30 -> (30, 35).

    Deadline checks (services/time_filter.py) use the HIGH end, so we never promise too much.
    """
    low = eta // 5 * 5
    return low, low + 5
