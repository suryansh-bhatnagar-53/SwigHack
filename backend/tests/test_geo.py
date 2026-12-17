"""Tests for services/geo.py: distance and delivery time."""
import pytest

from app import config
from app.services.geo import ROAD_FACTOR, eta_minutes, eta_range, haversine_km, road_km, travel_minutes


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


# --- Road factor: roads are longer than the straight line --------------------


def test_default_road_factor_is_1_35():
    assert ROAD_FACTOR == 1.35  # conftest.py pins it, so a teammate's .env can't change this test


def test_road_distance_is_straight_line_times_road_factor():
    assert road_km(2.0) == pytest.approx(2.7)  # 2 km x 1.35
    assert road_km(2.0, factor=1.0) == 2.0  # factor 1.0 = "roads are perfectly straight"


def test_eta_uses_the_road_distance():
    # 2 km straight -> 2.7 km of road -> 8.1 min ride. 12 + 8.1 + 5 = 25.1 -> 26 (was 23 straight-line)
    assert eta_minutes(prep_minutes=12, distance_km=road_km(2.0)) == 26


def test_road_factor_can_be_changed_in_env(monkeypatch):
    monkeypatch.setenv("ROAD_FACTOR", "1.5")
    assert config._number("ROAD_FACTOR", "1.35", 1.0, 3.0) == 1.5


@pytest.mark.parametrize("bad", ["0.8", "5", "abc"])
def test_silly_road_factor_stops_the_server_with_a_clear_message(monkeypatch, bad):
    monkeypatch.setenv("ROAD_FACTOR", bad)
    with pytest.raises(ValueError, match="ROAD_FACTOR"):
        config._number("ROAD_FACTOR", "1.35", 1.0, 3.0)


@pytest.mark.parametrize("eta, expected", [(25, (25, 30)), (27, (25, 30)), (29, (25, 30)), (30, (30, 35))])
def test_eta_range_is_a_five_minute_window(eta, expected):
    assert eta_range(eta) == expected
