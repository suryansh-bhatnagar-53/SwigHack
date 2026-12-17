"""Time rules: is a restaurant open now, and (Phase 3) will the food arrive before a deadline?

Opening hours are "HH:MM" strings in campus local time and may run past midnight,
e.g. a late-night place open 18:00-02:00.
"""
from datetime import datetime

from .clock import parse_hhmm


def minutes_of_day(hhmm: str) -> int:
    """'18:30' -> 1110 (minutes since midnight)."""
    hour, minute = parse_hhmm(hhmm)
    return hour * 60 + minute


def is_open_at(opens_at: str, closes_at: str, moment: datetime) -> bool:
    """Is a restaurant with these opening hours open at `moment`?"""
    open_min = minutes_of_day(opens_at)
    close_min = minutes_of_day(closes_at)
    now_min = moment.hour * 60 + moment.minute

    if open_min == close_min:  # same opening and closing time = open all day
        return True
    if open_min < close_min:  # a normal day, e.g. 11:00-23:00
        return open_min <= now_min < close_min
    # Past midnight, e.g. 18:00-02:00: open late tonight OR early this morning.
    return now_min >= open_min or now_min < close_min
