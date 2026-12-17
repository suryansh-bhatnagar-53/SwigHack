"""The app's one clock. All code asks clock.now(), never datetime.now() directly.

Why one clock:
- DEMO_CLOCK (in .env) lets us record the demo at 3 PM while the app behaves as if it
  were, say, 9:05 PM, so gate-closing deadlines actually matter on screen.
  The demo clock keeps ticking in real time; it is just shifted.
- The browser's clock would be wrong in demo mode, so the frontend never does time
  maths. The backend sends ready-made labels ("9:32 PM") and minute counts.

All times are campus local time (IST) stored WITHOUT timezone info. Keeping every
datetime "naive IST" means any two of them can be compared safely.
"""
from datetime import datetime, timedelta, timezone

from .. import config

# India has no daylight saving time, so a fixed +05:30 offset is always correct
# (and avoids needing the extra 'tzdata' package on Windows).
IST = timezone(timedelta(hours=5, minutes=30))


def parse_hhmm(text: str) -> tuple[int, int]:
    """'21:05' -> (21, 5). Raises ValueError with a readable message if invalid."""
    try:
        hour_text, minute_text = text.strip().split(":")
        hour, minute = int(hour_text), int(minute_text)
    except ValueError:
        raise ValueError(f"Expected a time like '21:05', got '{text}'") from None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Expected a time like '21:05', got '{text}'")
    return hour, minute


def demo_offset(demo_clock: str, real_start: datetime) -> timedelta:
    """How far to shift real time so that `real_start` shows as `demo_clock` today.

    Empty demo_clock -> no shift (real time).
    """
    if not demo_clock:
        return timedelta(0)
    hour, minute = parse_hhmm(demo_clock)
    demo_start = real_start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return demo_start - real_start


def real_now() -> datetime:
    """Current real IST time, without timezone info."""
    return datetime.now(IST).replace(tzinfo=None)


# Worked out once when the server starts. Restarting the server restarts the demo clock.
_OFFSET = demo_offset(config.DEMO_CLOCK, real_now())


def now() -> datetime:
    """Current app time (IST, naive). Shifted if DEMO_CLOCK is set."""
    return real_now() + _OFFSET


def is_demo_clock() -> bool:
    return bool(config.DEMO_CLOCK)


def format_time(moment: datetime) -> str:
    """datetime -> '9:05 PM' (strip the leading zero by hand; Windows has no %-I)."""
    return moment.strftime("%I:%M %p").lstrip("0")


def format_hhmm(hhmm: str) -> str:
    """'18:00' -> '6:00 PM' (for opening hours and gate times)."""
    hour, minute = parse_hhmm(hhmm)
    return format_time(datetime(2000, 1, 1, hour, minute))
