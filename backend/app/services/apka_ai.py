"""Apka AI (C3): a chat that finds out what someone wants, then offers carts that fit their budget.

The conversation (routes/assistant.py) works like this:
  1. Each message: the AI (ai_mediator.chat) replies and fills in a "brief": who is eating (me or a
     squad), taste/mood, food, veg, a strict budget and a time. Without an AI key (or when the AI
     fails, or a person has sent too many messages this hour) simple rules below do the same job,
     labelled "without AI". EVERY field is cleaned here, whoever filled it in.
  2. When the brief is complete the page asks for carts: the same planner as "Plan our order"
     (squad_planner.plan_order) runs for one person, with the brief as their preferences, at their
     delivery location, against their time. "Show other carts" runs it again without the
     restaurants already shown.
  3. "Use this cart" re-checks the cart (menu, stock, veg, total vs budget, deadline) and makes a
     normal solo cart. A squad brief starts a squad lobby instead (the page does that with the
     existing lobby API), where friends add their own preferences.

The AI never sees restaurants, dishes or prices in the chat, never does money maths, and never
orders or pays: the person always confirms on the normal cart screens.
"""
import re
import time
from collections import defaultdict, deque
from typing import Optional

from ..schemas import AssistantBrief

MAX_MESSAGES = 12  # only the newest messages go to the AI
MAX_TEXT = 300  # characters per message
AI_TURNS_PER_HOUR = 40  # per person; after that the rules answer (keeps the AI bill predictable)
MAX_REFRESHES = 3  # "Show other carts" per brief (the page counts; the server caps excluded ids)

BUDGET_MIN, BUDGET_MAX = 50, 5000
QUESTIONS = {
    "who": "Hi! I'm Apka AI. Is this just for you, or shall I make a squad with your friends?",
    "food": "What are you in the mood for? A dish (biryani, rolls, pizza…) or a feeling (spicy, light, comfort food) is enough.",
    "veg": "Veg or non-veg?",
    "budget": "What's your strict budget in rupees? It's the most you'll pay, delivery and tax included.",
    "time": "By when do you need it? Say a time like 9:30 PM, or 'no rush'.",
}
READY_REPLY = "Got it! Finding carts that fit your budget and time…"
SQUAD_READY_REPLY = "Got it! I'll start a squad for you: share the code, and I'll plan once your friends add what they want."


def clean_brief(brief: AssistantBrief) -> AssistantBrief:
    """Whatever filled the brief in (the AI or the rules), keep only values that make sense."""
    who = brief.who if brief.who in ("me", "squad") else None
    budget = brief.budget if brief.budget is not None and BUDGET_MIN <= brief.budget <= BUDGET_MAX else None
    by = brief.by if brief.by and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", brief.by) else None
    return AssistantBrief(
        who=who,
        veg=brief.veg,
        mood=one_line(brief.mood, 60),
        food=one_line(brief.food, 100),
        budget=budget,
        by=by,
        no_deadline=bool(brief.no_deadline) and by is None,
    )


def one_line(text: Optional[str], limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


def missing(brief: AssistantBrief) -> Optional[str]:
    """The next thing to ask about, or None when the brief is complete."""
    if brief.who is None:
        return "who"
    if not (brief.food or brief.mood):
        return "food"
    if brief.veg is None:
        return "veg"
    if brief.budget is None:
        return "budget"
    if brief.by is None and not brief.no_deadline:
        return "time"
    return None


def cravings_of(brief: AssistantBrief) -> str:
    """What the planner treats as this person's cravings (searched, and matched to dish names)."""
    return one_line(f"{brief.food} {brief.mood}", 100)


# --- Without AI: simple rules ---------------------------------------------------------

VEG_WORDS = re.compile(r"\b(pure veg|veg only|vegetarian|veggie|veg)\b")
NONVEG_WORDS = re.compile(r"\b(non[- ]?veg|chicken|mutton|egg|fish|meat|prawn)\b")
SQUAD_WORDS = re.compile(r"\b(squad|friends|group|together|us|we)\b")
ME_WORDS = re.compile(r"\b(me|myself|alone|solo|just me|only me|single)\b")
NO_RUSH = re.compile(r"\b(no rush|anytime|any time|no deadline|whenever|no hurry)\b")
MOODS = ("spicy", "light", "healthy", "comfort", "sweet", "cheesy", "filling", "crispy", "hot", "cold")


def rules_turn(text: str, brief: AssistantBrief) -> AssistantBrief:
    """Fill the brief from one message with plain rules (no AI). Anything not understood is taken
    as the food when we were asking about food."""
    words = text.lower()
    asking = missing(brief)
    data = brief.model_dump()

    if SQUAD_WORDS.search(words):
        data["who"] = "squad"
    elif ME_WORDS.search(words):
        data["who"] = "me"
    if NONVEG_WORDS.search(words):
        data["veg"] = False
    elif VEG_WORDS.search(words):
        data["veg"] = True

    budget = re.search(r"(?:₹|rs\.?|inr)\s*(\d{2,4})|(\d{2,4})\s*(?:₹|rs|rupees|bucks)", words)
    if budget is None and asking == "budget":
        budget = re.search(r"\b(\d{2,4})\b", words)
    if budget:
        data["budget"] = int(next(g for g in budget.groups() if g))

    if NO_RUSH.search(words):
        data["no_deadline"], data["by"] = True, None
    else:
        hhmm = parse_time(words, expecting=asking == "time")
        if hhmm:
            data["by"], data["no_deadline"] = hhmm, False

    moods = [m for m in MOODS if m in words]
    if moods:
        data["mood"] = ", ".join(moods)
    if asking == "food":  # the whole answer is the food ("something spicy, maybe momos")
        food = re.sub(r"[^a-z ]", " ", words)
        data["food"] = one_line(food, 100)
    return clean_brief(AssistantBrief(**data))


def parse_time(words: str, expecting: bool) -> Optional[str]:
    """"9:30 pm", "by 9", "21:00" -> "HH:MM". A bare hour (1-11) without am/pm means the evening
    (students order dinner); "by 9" counts only with "by" or when we just asked for the time."""
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", words) or re.search(r"\b(\d{1,2}):(\d{2})\b()", words)
    if match is None and (expecting or "by " in words):
        match = re.search(r"\bby\s+(\d{1,2})()()\b", words) or (re.search(r"\b(\d{1,2})()()\b", words) if expecting else None)
    if match is None:
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if half == "pm" and hour < 12:
        hour += 12
    elif half == "am" and hour == 12:
        hour = 0
    elif not half and 1 <= hour <= 11 and not match.group(2):
        hour += 12  # "by 9" = 9 PM
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def rules_reply(brief: AssistantBrief) -> str:
    asking = missing(brief)
    if asking is None:
        return SQUAD_READY_REPLY if brief.who == "squad" else READY_REPLY
    return QUESTIONS[asking]


# --- A per-person limit on AI messages (memory only; resets when the server restarts) --------

_turns: dict[int, deque] = defaultdict(deque)


def ai_turn_allowed(user_id: int) -> bool:
    """At most AI_TURNS_PER_HOUR AI messages per person per hour (real time, like the TomTom caps)."""
    now = time.monotonic()
    turns = _turns[user_id]
    while turns and now - turns[0] > 3600:
        turns.popleft()
    if len(turns) >= AI_TURNS_PER_HOUR:
        return False
    turns.append(now)
    return True
