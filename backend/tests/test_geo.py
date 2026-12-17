"""Tests for services/geo.py: distance and delivery time."""
import pytest

from app.services.geo import eta_minutes, eta_range, haversine_km, travel_minutes


def test_same_point_is_zero_km():
    assert haversine_km(20.0, 78.0, 20.0, 78.0) == 0


def test_one_degree_of_latitude_is_about_111_km():
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.19, abs=0.01)


def test_distance_is_the_same_both_ways():
    assert haversine_km(20.0, 78.0, 20.03, 78.04) == pytest.approx(haversine_km(20.03, 78.04, 20.0, 78.0))


def test_travel_time_at_20_kmph():
    assert travel_minutes(2) == pytest.approx(6.0)  # 2 km at 20 km/h = 6 minutes


def test_eta_is_prep_plus_ride_plus_buffer_rounded_up():
    assert eta_minutes(prep_minutes=12, distance_km=2) == 23  # 12 + 6 + 5
    assert eta_minutes(prep_minutes=10, distance_km=0.5) == 17  # 10 + 1.5 + 5 = 16.5 -> 17


@pytest.mark.parametrize("eta, expected", [(25, (25, 30)), (27, (25, 30)), (29, (25, 30)), (30, (30, 35))])
def test_eta_range_is_a_five_minute_window(eta, expected):
    assert eta_range(eta) == expected
