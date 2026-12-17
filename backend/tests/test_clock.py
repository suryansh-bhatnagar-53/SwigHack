"""Tests for services/clock.py (the demo clock must never silently do the wrong thing)."""
from datetime import datetime, timedelta

import pytest

from app.services.clock import demo_offset, format_time, parse_hhmm


def test_parse_hhmm_reads_24h_times():
    assert parse_hhmm("21:05") == (21, 5)
    assert parse_hhmm(" 9:30 ") == (9, 30)
    assert parse_hhmm("00:00") == (0, 0)


@pytest.mark.parametrize("bad", ["25:00", "21:60", "9pm", "", "21"])
def test_parse_hhmm_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_hhmm(bad)


def test_demo_offset_makes_server_start_look_like_demo_time():
    real_start = datetime(2026, 12, 18, 15, 0, 30)  # we hit "start" at 3:00:30 PM
    assert real_start + demo_offset("21:05", real_start) == datetime(2026, 12, 18, 21, 5)


def test_empty_demo_clock_means_real_time():
    assert demo_offset("", datetime(2026, 12, 18, 15, 0)) == timedelta(0)


def test_format_time_is_12_hour_without_leading_zero():
    assert format_time(datetime(2026, 12, 18, 21, 5)) == "9:05 PM"
    assert format_time(datetime(2026, 12, 18, 0, 30)) == "12:30 AM"
    assert format_time(datetime(2026, 12, 18, 12, 0)) == "12:00 PM"
