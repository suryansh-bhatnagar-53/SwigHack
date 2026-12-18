"""Squad lobby rules and what the lobby screen shows (Phase 6.7).

A lobby is a squad cart with status "lobby" and no restaurant yet. It reuses everything a squad
already has: the code + link, joining, each member's deadline, the squad deadline (earliest),
leaving and the "one active cart per person" rule. On top of that each member fills in
their preferences (budget, veg/non-veg, cravings), and the host taps "Plan our order".

Privacy (decided 18 Dec): nobody sees anyone else's budget. Others see only "ready"; your own
budget appears on your own line of each plan option.

Like cart_logic.py, each "..._problem()" returns the error to raise, or None if allowed.
"""
import json
from datetime import datetime
from typing import Optional

from fastapi import HTTPException

from .. import config
from ..models import Cart, CartMember
from ..schemas import LobbyView, MyPrefs, PlanMemberLine, PlanOption, PlanView
from .errors import api_error
from .squad_planner import Diner

MIN_READY_TO_PLAN = 2  # planning for one person is just ordering


def prefs_ready(member: CartMember) -> bool:
    """Budget + diet are needed; cravings may stay empty ("anything is fine")."""
    return member.budget is not None and member.diet is not None


def diners_of(members: list[CartMember], names: dict[int, str]) -> tuple[list[Diner], list[tuple[int, str]]]:
    """Who the plan is for. Members with preferences become diners m1, m2... (host first, then in
    join order); members without preferences get no dishes (decided 18 Dec) but are still in the
    bill split. Also returns every member as (user id, name)."""
    people = [(m.user_id, names.get(m.user_id, "Someone")) for m in members]
    ready = [m for m in members if prefs_ready(m)]
    diners = [
        Diner(
            ref=f"m{number}",
            user_id=m.user_id,
            name=names.get(m.user_id, "Someone"),
            budget=m.budget,
            veg=m.diet == "veg",
            cravings=m.cravings or "",
        )
        for number, m in enumerate(ready, start=1)
    ]
    return diners, people


def prefs_problem(cart: Cart) -> Optional[HTTPException]:
    if cart.status != "lobby":
        return api_error(409, "not_lobby", "Preferences are for planning together: this squad has already picked a restaurant.")
    return None


def plan_problem(cart: Cart, me: CartMember, members: list[CartMember]) -> Optional[HTTPException]:
    # Any member may ask for a plan (changed 18 Dec: it only SUGGESTS carts). Picking one ("Use this")
    # stays with the host, below.
    if cart.status != "lobby":
        return api_error(409, "not_lobby", "This squad has already picked a restaurant.")
    ready = sum(prefs_ready(m) for m in members)
    if ready < MIN_READY_TO_PLAN:
        return api_error(
            409,
            "not_enough_prefs",
            f"Wait until at least {MIN_READY_TO_PLAN} people have filled in their preferences ({ready} so far).",
        )
    return None


def use_plan_problem(cart: Cart, me: CartMember, option: int) -> Optional[HTTPException]:
    if not me.is_host:
        return api_error(403, "not_host", "Only the host can pick a plan.")
    if cart.status != "lobby":
        return api_error(409, "not_lobby", "This squad has already picked a restaurant.")
    plan = stored_plan(cart)
    if plan is None or option >= len(plan["options"]):
        return api_error(404, "no_such_option", "That plan option isn't there any more. Plan the order again.")
    return None


def vote_problem(cart: Cart, option: Optional[int]) -> Optional[HTTPException]:
    """Any member may say which option they want ("I want this"); only the host uses one."""
    if cart.status != "lobby":
        return api_error(409, "not_lobby", "This squad has already picked a restaurant.")
    plan = stored_plan(cart)
    if plan is None or (option is not None and option >= len(plan["options"])):
        return api_error(404, "no_such_option", "That plan option isn't there any more.")
    return None


def set_vote(cart: Cart, user_id: int, option: Optional[int]) -> None:
    """Votes live in the stored plan, keyed by the option's RESTAURANT (an update may drop or
    reorder options). A new plan starts with no votes; a dropped option loses its votes."""
    plan = stored_plan(cart)
    votes = plan.get("votes") or {}
    if option is None:
        votes.pop(str(user_id), None)
    else:
        votes[str(user_id)] = plan["options"][option]["restaurant"]["id"]
    plan["votes"] = votes
    cart.plan_json = json.dumps(plan)


def stored_plan(cart: Cart) -> Optional[dict]:
    return json.loads(cart.plan_json) if cart.plan_json else None


# --- What the lobby screen shows -------------------------------------------------


def lobby_view(cart: Cart, me: CartMember, members: list[CartMember]) -> LobbyView:
    problem = plan_problem(cart, me, members)
    my_prefs = (
        MyPrefs(budget=me.budget, diet=me.diet, cravings=me.cravings or "") if prefs_ready(me) else None
    )
    return LobbyView(
        my_prefs=my_prefs,
        ready_count=sum(prefs_ready(m) for m in members),
        can_plan=problem is None,
        plan_blocked_reason=problem.detail["message"] if problem else None,
        ai_available=config.ai_available(),
        plan=plan_view(cart, me),
    )


def plan_view(cart: Cart, me: CartMember) -> Optional[PlanView]:
    """The stored plan, as THIS viewer sees it: their own budget on their own line only."""
    plan = stored_plan(cart)
    if plan is None:
        return None
    votes = {int(uid): rid for uid, rid in (plan.get("votes") or {}).items()}
    counted: set[str] = set()  # each restaurant's votes go to its FIRST option only
    options = []
    for option in plan["options"]:
        rid = option["restaurant"]["id"]
        voters = []
        if rid not in counted:
            counted.add(rid)
            # People in the option are the members now (refresh drops leavers), in squad order.
            voters = [p["user_id"] for p in option["people"] if votes.get(p["user_id"]) == rid]
        names = {p["user_id"]: p["name"] for p in option["people"]}
        people = []
        for person in option["people"]:
            line = PlanMemberLine(**person)
            if line.user_id == me.user_id:
                line.is_me = True
                line.my_budget = me.budget
            people.append(line)
        options.append(
            PlanOption(
                restaurant=option["restaurant"],
                people=people,
                total=option["total"],
                why=option["why"],
                updated_note=option.get("updated_note"),
                votes=["you" if uid == me.user_id else names[uid] for uid in voters],
                my_vote=me.user_id in voters,
            )
        )
    counts = [len(o.votes) for o in options]
    if counts and max(counts) > 0 and counts.count(max(counts)) == 1:
        options[counts.index(max(counts))].most_wanted = True
    return PlanView(
        planned_by=plan["planned_by"],
        note=plan.get("note"),
        message=plan.get("message"),
        dropped=plan.get("dropped") or [],
        asked_by=None if plan.get("asked_by_id") in (None, cart.host_id) else (
            "you" if plan.get("asked_by_id") == me.user_id else plan.get("asked_by_name")
        ),
        options=options,
    )


# --- Measurement for the pitch: how long did planning take? -----------------------


def planned_in_label(cart: Cart) -> Optional[str]:
    """ "Planned in 3m 15s" = lobby started -> the host first locked the cart. Only for squads that
    started as a lobby and were planned (plan_shown_at is set), once they have been locked."""
    if cart.plan_shown_at is None or cart.first_locked_at is None:
        return None
    return f"Planned in {format_duration(cart.created_at, cart.first_locked_at)}"


def format_duration(start: datetime, end: datetime) -> str:
    seconds = max(0, int((end - start).total_seconds()))
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes}m {seconds}s" if minutes else f"{seconds}s"
