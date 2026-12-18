"""Measurement for the pitch (Phase 6.7): one log line per plan and per finished planning.

The times are also saved on the cart (created_at -> plan_shown_at -> first_locked_at), so they
survive a restart; these lines just make them easy to see while testing or recording:

    METRICS plan K7QX2M by=ai searches=3 menus=3 llm_calls=2 proposed=3 valid=2 retry=no ...
    METRICS planned K7QX2M lobby->plan 2m 5s, plan->lock 1m 10s, total 3m 15s (ai)

Our own logger with its own handler, so these show in the uvicorn window without turning on
INFO logs for every library (those would print every web request).
"""
import logging

from ..models import Cart
from .lobby import format_duration

log = logging.getLogger("squadsync.metrics")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("METRICS %(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def plan_made(cart: Cart, stats: dict) -> None:
    """After "Plan our order": how the plan was made and what it cost."""
    since_lobby = format_duration(cart.created_at, cart.plan_shown_at) if cart.plan_shown_at else "?"
    details = " ".join(f"{key}={value}" for key, value in stats.items())
    log.info("plan %s %s lobby->first plan %s", cart.code, details, since_lobby)


def planning_finished(cart: Cart) -> None:
    """At the first lock of a squad that started as a lobby."""
    if cart.plan_shown_at is None or cart.first_locked_at is None:
        return  # a squad that started at a restaurant: nothing to measure
    log.info(
        "planned %s lobby->plan %s, plan->lock %s, total %s (%s)",
        cart.code,
        format_duration(cart.created_at, cart.plan_shown_at),
        format_duration(cart.plan_shown_at, cart.first_locked_at),
        format_duration(cart.created_at, cart.first_locked_at),
        cart.planned_by or "?",
    )
