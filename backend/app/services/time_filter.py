"""Time rules: is a restaurant open, when is the deadline, and will the food make it?

All times are campus local time (naive IST from services/clock.py). Opening hours, gate
times and class slots are "HH:MM" strings, and opening hours may run past midnight
(a late-night place open 18:00-02:00).

Three kinds of deadline ("need by"):
    gate    a hostel gate's closing time. From closing until the gates reopen in the
            morning, the deadline has PASSED (you can't get food in after the gate shuts).
    class   the next class start minus a few minutes (campus.json: minutes_before_class).
            After the last class of the day there is no class deadline.
    custom  a time the user types; it means the NEXT time the clock shows it
            (at 11:30 PM, "00:30" means in an hour).

Badges, using the HIGH end of the ETA window so we never over-promise:
    🟢 ok     food arrives with at least TIGHT_SPARE_MIN minutes to spare
    🟠 tight  food arrives before the deadline, but with less than that to spare
    🔴 late   food arrives after the deadline, the deadline has passed, the restaurant
              is closed, or it closes before it could cook the order
"""
import math
from datetime import datetime, timedelta
from typing import Any, Optional

from ..schemas import Campus, Deadline
from .clock import format_hhmm, format_minutes, format_time, parse_hhmm

TIGHT_SPARE_MIN = 10  # less spare time than this = 🟠 tight
NEED_BY_KINDS = ("gate", "class", "custom")


# --- Clock helpers ------------------------------------------------------------


def minutes_of_day(hhmm: str) -> int:
    """'18:30' -> 1110 (minutes since midnight)."""
    hour, minute = parse_hhmm(hhmm)
    return hour * 60 + minute


def in_time_window(start: str, end: str, moment: datetime) -> bool:
    """Is `moment` inside the daily window start..end (start included, end not)?

    The window may run past midnight (18:00-02:00). Same start and end = all day.
    """
    start_min = minutes_of_day(start)
    end_min = minutes_of_day(end)
    now_min = moment.hour * 60 + moment.minute

    if start_min == end_min:
        return True
    if start_min < end_min:  # a normal window, e.g. 11:00-23:00
        return start_min <= now_min < end_min
    # Past midnight, e.g. 18:00-02:00: late tonight OR early this morning.
    return now_min >= start_min or now_min < end_min


def is_open_at(opens_at: str, closes_at: str, moment: datetime) -> bool:
    """Is a restaurant with these opening hours open at `moment`?"""
    return in_time_window(opens_at, closes_at, moment)


def next_occurrence(hhmm: str, now: datetime) -> datetime:
    """The next time the clock shows `hhmm`: later today, or tomorrow if it has gone."""
    hour, minute = parse_hhmm(hhmm)
    moment = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return moment if moment > now else moment + timedelta(days=1)


def minutes_between(start: datetime, end: datetime) -> int:
    """Whole minutes from start to end, rounded DOWN (9 min 50 s away = "9 min left")."""
    return math.floor((end - start).total_seconds() / 60)


def round_up_to_minute(moment: datetime) -> datetime:
    """8:50:05 PM -> 8:51 PM. Arrival times round UP (and minutes left round down), so the
    labels always add up: "arrives by 8:51 PM, 9 min spare" before a 9:00 PM deadline."""
    if moment.second or moment.microsecond:
        moment = moment.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return moment


# --- Deadlines ------------------------------------------------------------------


def _upcoming(kind: str, label: str, due: datetime, now: datetime) -> Deadline:
    left = minutes_between(now, due)
    return Deadline(
        kind=kind,
        label=label,
        status="upcoming",
        due_at=due,
        due_label=format_time(due),
        minutes_left=left,
        message=f"{format_minutes(left)} left",
    )


def gate_deadline(hostel_name: str, gate_closes: str, gates_reopen_at: str, now: datetime) -> Deadline:
    label = f"{hostel_name} gate"
    if in_time_window(gate_closes, gates_reopen_at, now):
        # The gate is shut (e.g. 9:20 PM, or 12:30 AM after midnight). due_at = when it closed.
        return Deadline(
            kind="gate",
            label=label,
            status="passed",
            due_at=next_occurrence(gate_closes, now) - timedelta(days=1),
            due_label=format_hhmm(gate_closes),
            message=f"{hostel_name} gate closed at {format_hhmm(gate_closes)}",
        )
    return _upcoming("gate", label, next_occurrence(gate_closes, now), now)


def class_deadline(class_slots: list[str], minutes_before: int, now: datetime) -> Deadline:
    """Food must arrive `minutes_before` the next class we can still make it to."""
    for slot in sorted(class_slots, key=minutes_of_day):
        hour, minute = parse_hhmm(slot)
        class_start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        due = class_start - timedelta(minutes=minutes_before)
        if due > now:
            return _upcoming("class", f"{format_time(class_start)} class", due, now)
    return Deadline(kind="class", label="Next class", status="none", message="No more classes today")


CUSTOM_LABEL_MAX = 30  # a saved time's name, e.g. "Hostel curfew" (the user's own words)


def clean_label(label: Optional[str]) -> Optional[str]:
    """A user's name for a saved time: spaces tidied, at most CUSTOM_LABEL_MAX characters, or None."""
    text = " ".join((label or "").split())[:CUSTOM_LABEL_MAX]
    return text or None


def custom_deadline(hhmm: str, now: datetime, label: Optional[str] = None) -> Deadline:
    """A time the user picked. label = the name they saved it under ("Hostel curfew"), else "Your time"."""
    return _upcoming("custom", clean_label(label) or "Your time", next_occurrence(hhmm, now), now)


def fixed_deadline(kind: str, label: str, due_at: datetime, now: datetime) -> Deadline:
    """A deadline already pinned to a time (what a squad member stores when they join).

    Unlike the choices above, it never moves: once its time has gone, it has PASSED.
    """
    if due_at > now:
        return _upcoming(kind, label, due_at, now)
    due = format_time(due_at)
    message = f"{label} closed at {due}" if kind == "gate" else f"{label} ({due}) has passed"
    return Deadline(kind=kind, label=label, status="passed", due_at=due_at, due_label=due, message=message)


def deadline_for(
    need_by: Optional[str],
    gate_spot_id: Optional[str],
    by: Optional[str],
    now: datetime,
    campus: Campus,
    label: Optional[str] = None,  # custom only: the saved time's name
) -> Optional[Deadline]:
    """Turn the user's "need by" choice into a Deadline. None = no deadline chosen.

    Raises ValueError with a message the user can read if the choice doesn't make sense.
    """
    if need_by is None:
        return None
    if need_by == "gate":
        spot = next((s for s in campus.spots if s.id == gate_spot_id), None)
        if spot is None or not spot.gate_closes:
            raise ValueError("Pick a hostel for the gate deadline.")
        return gate_deadline(spot.name, spot.gate_closes, campus.gates_reopen_at, now)
    if need_by == "class":
        return class_deadline(campus.class_slots, campus.minutes_before_class, now)
    if need_by == "custom":
        try:
            parse_hhmm(by or "")
        except ValueError:
            raise ValueError("Custom time must look like 21:30.") from None
        return custom_deadline(by, now, label)
    raise ValueError(f"need_by must be one of {', '.join(NEED_BY_KINDS)}.")


def group_deadline(member_deadlines: list[tuple[Any, Optional[Deadline]]]) -> Optional[tuple[Any, Deadline]]:
    """A squad must beat its EARLIEST deadline. Returns (whose it is, the deadline), or None.

    "Whose" is whatever the caller uses to name a member (a name in tests, a user id in carts).

    Members with no deadline (or "no more classes today") don't constrain the group.
    A deadline that has already passed is the earliest of all, so it wins: the UI shows it.
    Ties go to the member listed first (the host is listed first).
    """
    real = [(name, d) for name, d in member_deadlines if d is not None and d.due_at is not None]
    if not real:
        return None
    return min(real, key=lambda pair: pair[1].due_at)


# --- Badges ---------------------------------------------------------------------


def closes_too_soon(opens_at: Optional[str], closes_at: Optional[str], prep_minutes: Optional[int], now: datetime) -> bool:
    """An open restaurant that closes before it could finish cooking can't take the order.

    Swiggy sends no opening hours (only "open now"), so for live data we can't tell: False.
    """
    if not closes_at or prep_minutes is None:
        return False
    if opens_at == closes_at:  # open all day
        return False
    return minutes_between(now, next_occurrence(closes_at, now)) < prep_minutes


def deadline_badge(
    *,
    is_open: bool,
    opens_at: Optional[str],
    closes_at: Optional[str],
    prep_minutes: Optional[int],
    eta_high: int,
    deadline: Optional[Deadline],
    now: datetime,
) -> tuple[Optional[str], Optional[str]]:
    """(badge, label) for one restaurant, e.g. ("ok", "Arrives by 8:45 PM · 15 min spare").

    (None, None) when there's no deadline to check against.
    """
    if deadline is None or deadline.status == "none":
        return None, None
    if not is_open:
        return "late", "Closed now"
    if closes_too_soon(opens_at, closes_at, prep_minutes, now):
        return "late", f"Closes at {format_hhmm(closes_at)}, too soon to cook"
    if deadline.status == "passed":
        return "late", f"{deadline.message}"

    arrive = format_time(round_up_to_minute(now + timedelta(minutes=eta_high)))
    spare = deadline.minutes_left - eta_high
    if spare >= TIGHT_SPARE_MIN:
        return "ok", f"Arrives by {arrive} · {format_minutes(spare)} spare"
    if spare >= 0:
        return "tight", f"Tight · arrives by {arrive} · {spare} min spare"
    return "late", f"Late · arrives ~{arrive} · {format_minutes(-spare)} over"
