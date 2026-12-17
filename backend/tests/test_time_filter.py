"""Tests for services/time_filter.py. Phase 2: opening hours. Phase 3 adds deadline badges."""
from datetime import datetime

import pytest

from app.services.time_filter import is_open_at


def at(hhmm: str) -> datetime:
    hour, minute = map(int, hhmm.split(":"))
    return datetime(2026, 12, 18, hour, minute)


@pytest.mark.parametrize(
    "moment, expected",
    [("10:59", False), ("11:00", True), ("15:00", True), ("22:59", True), ("23:00", False)],
)
def test_normal_day_hours(moment, expected):
    assert is_open_at("11:00", "23:00", at(moment)) is expected


@pytest.mark.parametrize(
    "moment, expected",
    [("17:59", False), ("18:00", True), ("23:30", True), ("00:15", True), ("01:59", True), ("02:00", False), ("12:00", False)],
)
def test_hours_that_run_past_midnight(moment, expected):
    assert is_open_at("18:00", "02:00", at(moment)) is expected


def test_closing_exactly_at_midnight():
    assert is_open_at("11:00", "00:00", at("23:59")) is True
    assert is_open_at("11:00", "00:00", at("00:00")) is False


def test_same_open_and_close_time_means_open_all_day():
    assert is_open_at("00:00", "00:00", at("03:30")) is True
