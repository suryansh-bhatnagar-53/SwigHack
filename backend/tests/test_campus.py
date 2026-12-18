"""Tests for services/campus.py (GPS -> delivery location) and scripts/move_campus.py."""
import pytest

from app.services.campus import find_spot, get_campus, resolve_gps
from app.services.geo import haversine_km
from scripts.move_campus import shift

KM_PER_DEGREE_LAT = 111.195


def test_far_from_campus_keeps_the_real_location():
    """Any city (UI Step 3): no snapping back to campus; it just says it's off campus."""
    campus = get_campus()
    lat = campus.centre.lat + 5  # ~556 km north
    result = resolve_gps(lat, campus.centre.lng)
    assert result.source == "gps"
    assert result.spot_id is None
    assert result.lat == lat
    assert result.near_campus is False
    assert result.label == "Current location"


def test_standing_at_a_hostel_snaps_to_that_hostel():
    hostel = find_spot("sai-hostel-boys")
    result = resolve_gps(hostel.lat + 0.0005, hostel.lng)  # ~55 m away
    assert result.spot_id == "sai-hostel-boys"
    assert result.label == "Sai Hostel (Boys)"
    assert result.source == "gps"


def test_on_campus_but_not_near_a_spot_keeps_raw_gps():
    centre = get_campus().centre
    lat = centre.lat - 1.5 / KM_PER_DEGREE_LAT  # 1.5 km south: inside campus radius, far from every spot
    result = resolve_gps(lat, centre.lng)
    assert result.spot_id is None
    assert result.label == "Current location (on campus)"
    assert result.lat == lat
    assert result.near_campus is True


def test_every_hostel_has_a_gate_time_and_default_spot_exists():
    campus = get_campus()
    assert find_spot(campus.default_spot_id) is not None
    for spot in campus.spots:
        if spot.type in ("boys_hostel", "girls_hostel"):
            assert spot.gate_closes, f"{spot.name} needs gate_closes"


@pytest.mark.parametrize("new_centre", [(30.27, 77.99), (12.97, 77.59), (20.0, 78.0)])
def test_move_campus_keeps_distances_from_the_centre(new_centre):
    old_centre = (20.0, 78.0)
    point = (20.0, 78.0 + 5 / (KM_PER_DEGREE_LAT * 0.9397))  # ~5 km east of the old centre
    original_km = haversine_km(*old_centre, *point)

    moved = shift(*point, old_centre, new_centre)

    assert haversine_km(*new_centre, *moved) == pytest.approx(original_km, rel=0.01)
