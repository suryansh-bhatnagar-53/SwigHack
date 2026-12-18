"""Simulated delivery (Phase 6). Pure maths: no database, and no clock of its own (callers pass
clock.now()). Owner: Person B.

Orders are SIMULATED, so the delivery is a story told faster than real time:
    simulated minutes = real minutes since placing × speed
With DEMO_SPEED=60 one real second is one simulated minute, so a 35-minute delivery plays out
in 35 seconds on the demo video.

Stages, in simulated minutes after placing (prep = cooking time, total = at the door):
    Order placed   0 -> 1             the restaurant accepts it
    Preparing      1 -> prep
    Picked up      prep -> prep + 2   the rider collects it
    On the way     prep + 2 -> total
    Delivered      total ->

`total` is the SLOW end of the ETA window: the same number the 🟢🟠🔴 badge raced against the
deadline, so tracking never promises more than the badge did. Arrival is told in story time:
placed_at + total (when a real order placed then would arrive), compared with the squad's
deadline as it was when the order was placed.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from .clock import format_minutes, format_time
from .time_filter import minutes_between, round_up_to_minute

PLACED_MINUTES = 1  # "Order placed" lasts the first simulated minute
PICKUP_MINUTES = 2  # the rider at the restaurant
MIN_TOTAL_MINUTES = 5  # room for every stage, whatever the inputs

STAGES = [
    ("placed", "Order placed"),
    ("preparing", "Preparing your food"),
    ("picked_up", "Rider picked it up"),
    ("on_the_way", "On the way"),
    ("delivered", "Delivered"),
]
STAGE_LABELS = dict(STAGES)


@dataclass
class Trip:
    stage: str  # a key from STAGES
    progress: float  # 0..1: the rider between the restaurant (0) and the door (1)
    minutes_left: int  # simulated minutes to the door, rounded up; 0 once delivered
    delivered: bool


def prep_for(prep_minutes: Optional[int], total_minutes: int) -> int:
    """Cooking time. Mock restaurants have their own; Swiggy only gives a delivery time, so we
    call half of it cooking and half the ride."""
    return prep_minutes if prep_minutes is not None else total_minutes // 2


def timeline(prep_minutes: int, total_minutes: int) -> tuple[int, int, int]:
    """(cooking ends, pickup ends, at the door) in simulated minutes, each stage at least a minute."""
    total = max(total_minutes, MIN_TOTAL_MINUTES)
    cook_end = min(max(prep_minutes, PLACED_MINUTES + 1), total - PICKUP_MINUTES - 1)
    return cook_end, cook_end + PICKUP_MINUTES, total


def simulated_minutes(placed_at: datetime, now: datetime, speed: int) -> float:
    return max(0.0, (now - placed_at).total_seconds() / 60 * speed)


def trip_at(elapsed: float, prep_minutes: int, total_minutes: int) -> Trip:
    """Where the order is after `elapsed` simulated minutes."""
    cook_end, pickup_end, total = timeline(prep_minutes, total_minutes)
    if elapsed >= total:
        return Trip("delivered", 1.0, 0, True)
    if elapsed < PLACED_MINUTES:
        stage = "placed"
    elif elapsed < cook_end:
        stage = "preparing"
    elif elapsed < pickup_end:
        stage = "picked_up"
    else:
        stage = "on_the_way"
    # The rider waits at the restaurant until pickup, then rides at a steady pace.
    progress = 0.0 if elapsed < pickup_end else (elapsed - pickup_end) / (total - pickup_end)
    return Trip(stage, round(progress, 3), math.ceil(total - elapsed), False)


def stage_states(current: str) -> list[tuple[str, str, str]]:
    """(key, label, "done" | "now" | "next") for the stage list on the tracking screen."""
    keys = [key for key, _ in STAGES]
    at = keys.index(current)
    return [
        (key, label, "done" if i < at or current == "delivered" else "now" if i == at else "next")
        for i, (key, label) in enumerate(STAGES)
    ]


def arrives_at(placed_at: datetime, prep_minutes: int, total_minutes: int) -> datetime:
    """When the food reaches the door, in story time (rounded up, like the badge's "arrives by")."""
    _, _, total = timeline(prep_minutes, total_minutes)
    return round_up_to_minute(placed_at + timedelta(minutes=total))


def deadline_note(
    placed_at: datetime,
    prep_minutes: int,
    total_minutes: int,
    need_by_at: datetime,
    kind: str,
    label: str,
    whose: str,
) -> tuple[str, bool]:
    """("13 min before Arjun's gate closes (9:00 PM)", late?) against the deadline frozen at ordering.

    Spare = minutes left at ordering (rounded down) - delivery minutes: the same sum as the
    badge, so a 🟢 "15 min spare" at ordering reads "15 min before ..." here. `whose` is
    "your" or "Arjun's".
    """
    _, _, total = timeline(prep_minutes, total_minutes)
    spare = minutes_between(placed_at, need_by_at) - total
    due = format_time(need_by_at)
    if kind == "gate":
        before, missed = f"{whose} gate closes", f"{whose} gate"
    elif kind == "class":
        before = missed = f"{whose} {label} deadline"  # label: "11:00 AM class"
    elif label and label not in ("Own time", "Your time"):
        before = missed = f"{whose} {label}"  # a saved time: "Arjun's Hostel curfew"
    else:
        before = missed = f"{whose} own deadline"
    if spare > 0:
        return f"{format_minutes(spare)} before {before} ({due})", False
    if spare == 0:
        return f"just in time for {missed} ({due})", False
    return f"{format_minutes(-spare)} late for {missed} ({due})", True


def speed_label(speed: int) -> str:
    if speed <= 1:
        return "Real time"
    if speed == 60:
        return "Demo speed: 1 minute = 1 second"
    return f"Demo speed: {speed}× real time"
