"""Tests for services/time_filter.py. Phase 2: opening hours. Phase 3: deadlines and badges."""
from datetime import datetime

import pytest

from app.services.time_filter import (
    TIGHT_SPARE_MIN,
    class_deadline,
    closes_too_soon,
    custom_deadline,
    deadline_badge,
    gate_deadline,
    group_deadline,
    is_open_at,
    next_occurrence,
)

SLOTS = ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00"]


def at(hhmm: str, day: int = 18) -> datetime:
    hour, minute = map(int, hhmm.split(":"))
    return datetime(2026, 12, day, hour, minute)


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


# --- Phase 3: deadlines -------------------------------------------------------


def test_next_occurrence_is_later_today_or_tomorrow():
    assert next_occurrence("21:00", at("20:00")) == at("21:00")
    assert next_occurrence("00:30", at("23:30")) == at("00:30", day=19)  # after midnight = tomorrow
    assert next_occurrence("21:00", at("21:00")) == at("21:00", day=19)  # exactly now = gone


def test_gate_deadline_before_closing_counts_down():
    deadline = gate_deadline("Girls Hostel B", "21:00", "06:00", at("20:18"))
    assert deadline.status == "upcoming"
    assert deadline.minutes_left == 42
    assert deadline.message == "42 min left"
    assert deadline.due_label == "9:00 PM"


def test_gate_deadline_that_has_passed():
    deadline = gate_deadline("Girls Hostel B", "21:00", "06:00", at("21:20"))
    assert deadline.status == "passed"
    assert deadline.message == "Girls Hostel B gate closed at 9:00 PM"
    assert deadline.due_at == at("21:00")


def test_gate_deadline_after_midnight_is_still_passed():
    # 12:30 AM: the 10 PM gate closed 2.5 hours ago, it is NOT "21.5 hours from now".
    deadline = gate_deadline("Boys Hostel A", "22:00", "06:00", at("00:30", day=19))
    assert deadline.status == "passed"
    assert deadline.due_at == at("22:00", day=18)


def test_gate_deadline_in_the_morning_means_tonight():
    deadline = gate_deadline("Boys Hostel A", "22:00", "06:00", at("09:30"))
    assert deadline.status == "upcoming"
    assert deadline.minutes_left == 12 * 60 + 30
    assert deadline.message == "12 h 30 min left"


def test_class_deadline_is_the_next_class_minus_ten_minutes():
    deadline = class_deadline(SLOTS, 10, at("10:30"))
    assert deadline.label == "11:00 AM class"
    assert deadline.due_label == "10:50 AM"
    assert deadline.minutes_left == 20


def test_class_deadline_skips_a_class_that_is_too_close():
    deadline = class_deadline(SLOTS, 10, at("10:55"))  # 11:00 needs food by 10:50: gone
    assert deadline.label == "12:00 PM class"


def test_no_class_deadline_after_the_last_class():
    deadline = class_deadline(SLOTS, 10, at("17:30"))
    assert deadline.status == "none"
    assert deadline.message == "No more classes today"


def test_class_deadline_after_midnight_is_the_morning_class():
    deadline = class_deadline(SLOTS, 10, at("00:30", day=19))
    assert deadline.due_at == at("08:50", day=19)


def test_custom_deadline_after_midnight():
    deadline = custom_deadline("00:30", at("23:30"))
    assert deadline.minutes_left == 60
    assert deadline.due_label == "12:30 AM"


# --- Phase 3: badges ------------------------------------------------------------


def badge(minutes_left: int, eta_high: int, **overrides):
    """Badge for a restaurant open 11:00-23:00 at 8:00 PM, with a deadline `minutes_left` away."""
    now = at("20:00")
    options = dict(
        is_open=True,
        opens_at="11:00",
        closes_at="23:00",
        prep_minutes=15,
        eta_high=eta_high,
        deadline=custom_deadline(f"{20 + minutes_left // 60}:{minutes_left % 60:02d}", now),
        now=now,
    )
    options.update(overrides)
    return deadline_badge(**options)


def test_green_when_food_arrives_with_time_to_spare():
    kind, label = badge(minutes_left=45, eta_high=30)
    assert kind == "ok"
    assert label == "🟢 Arrives by 8:30 PM · 15 min spare"


def test_tight_when_spare_time_is_under_the_threshold():
    assert badge(minutes_left=30 + TIGHT_SPARE_MIN, eta_high=30)[0] == "ok"  # exactly 10 spare
    assert badge(minutes_left=30 + TIGHT_SPARE_MIN - 1, eta_high=30)[0] == "tight"  # 9 spare
    assert badge(minutes_left=30, eta_high=30)[0] == "tight"  # arrives right on time


def test_late_when_food_arrives_after_the_deadline():
    kind, label = badge(minutes_left=29, eta_high=30)
    assert kind == "late"
    assert label == "🔴 Arrives ~8:30 PM, 1 min too late"


def test_labels_add_up_when_the_clock_is_between_minutes():
    # 8:30:05 PM, deadline 9:00 PM: 29 min left (rounded down), ETA 20 -> 9 min spare.
    # Arrival 8:50:05 rounds UP to 8:51, so the label agrees: 8:51 + 9 min = 9:00.
    now = datetime(2026, 12, 18, 20, 30, 5)
    kind, label = badge(minutes_left=0, eta_high=20, deadline=custom_deadline("21:00", now), now=now)
    assert kind == "tight"
    assert label == "🟠 Tight · arrives by 8:51 PM, 9 min spare"


def test_closed_restaurant_is_late():
    assert badge(minutes_left=60, eta_high=30, is_open=False) == ("late", "🔴 Closed now")


def test_restaurant_closing_before_it_can_cook_is_late():
    # 8:00 PM, closes 8:10 PM, needs 15 min to cook -> can't take the order.
    kind, label = badge(minutes_left=60, eta_high=30, closes_at="20:10")
    assert kind == "late"
    assert "too soon to cook" in label
    assert closes_too_soon("11:00", "20:20", 15, at("20:00")) is False  # 20 min is enough
    assert closes_too_soon("18:00", "02:00", 15, at("23:30")) is False  # closes after midnight


def test_no_badge_without_a_deadline():
    assert badge(minutes_left=60, eta_high=30, deadline=None) == (None, None)
    no_class = class_deadline(SLOTS, 10, at("17:30"))
    assert badge(minutes_left=60, eta_high=30, deadline=no_class) == (None, None)


def test_passed_deadline_makes_every_open_restaurant_late():
    gate = gate_deadline("Girls Hostel B", "21:00", "06:00", at("21:20"))
    kind, label = badge(minutes_left=60, eta_high=30, deadline=gate, now=at("21:20"))
    assert kind == "late"
    assert label == "🔴 Girls Hostel B gate closed at 9:00 PM"


# --- Phase 3: group deadline = the earliest member ------------------------------


def test_group_deadline_is_the_earliest_and_says_whose():
    now = at("20:00")
    riya = gate_deadline("Girls Hostel B", "21:00", "06:00", now)
    arjun = gate_deadline("Boys Hostel A", "22:00", "06:00", now)
    whose, deadline = group_deadline([("Arjun", arjun), ("Riya", riya), ("Kabir", None)])
    assert whose == "Riya"
    assert deadline.due_label == "9:00 PM"


def test_group_deadline_ignores_members_without_one():
    no_class = class_deadline(SLOTS, 10, at("17:30"))
    assert group_deadline([("Kabir", None), ("Riya", no_class)]) is None


def test_group_deadline_tie_goes_to_the_first_member():
    now = at("20:00")
    same = custom_deadline("21:00", now)
    assert group_deadline([("Host", same), ("Guest", same)])[0] == "Host"
