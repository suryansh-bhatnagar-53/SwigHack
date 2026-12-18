"""Plan our order (Phase 6.7): from the squad's preferences to 1-3 checked cart options.

    a. Search words: the AI turns the squad's cravings into at most 3 words (or, without AI,
       we take the home page's search words that appear in the cravings).
    b. The APP finds restaurants: at most 3 searches; keeps open places whose badge is 🟢 or 🟠
       against the squad deadline; ranks them like the home page's "Relevance" (rating x 20 -
       minutes); reads at most 3 menus. These caps are counted here, in code.
    c. The AI proposes 2-3 options: a restaurant and dishes per member (menu ids only).
    d. The APP checks every option (check_option): the dishes exist on THAT menu and are in stock,
       veg members get only veg dishes, and each person's share - worked out by bill_split.py
       with the fees and GST, exactly like the real cart - is within their budget. Bad options are
       dropped. If none is left, the AI gets ONE retry with the list of problems; if that fails
       too (or there's no AI), the non-AI fallback picks dishes itself (fallback_option).
    e. The route stores the options; the host taps "Use this" (recheck_option runs first).

The AI never does money maths and never touches carts or orders: it only suggests ids, and
everything it suggests is checked here. This file has no AI code (that's ai_mediator.py), so
the planner works the same with a real LLM, a fake one in tests, or none at all.
"""
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Protocol

from .. import config
from ..providers.base import DataProvider
from ..schemas import Deadline, MenuItem, RestaurantCard
from .bill_split import Dish, split_bill
from .cards import make_cards

MAX_SEARCHES = 3  # hard caps per run (Swiggy rate-limits us; see providers/)
MAX_MENUS = 3  # menus the AI gets (restaurants with dishes in stock)
# Menus we may READ (per pass) to find those 3: a menu can come back empty (Swiggy busy and nothing recorded,
# or everything sold out), and then we try the next restaurant instead of giving up (18 Dec).
MAX_MENU_TRIES = 8
MAX_OPTIONS = 3
MAX_DISHES_EACH = 3  # different dishes per person in one option
MAX_QTY = 3
FALLBACK_MIN_PRICE = 50  # the fallback skips cheap extras (a ₹20 chutney isn't a meal) when it can

NO_KEY_NOTE = "No AI key is set, so this plan was made without AI."
AI_INVALID_NOTE = "The AI's suggestions didn't pass our checks (twice), so this plan was made without AI."
FALLBACK_WHY = "Each person's cheapest suitable dish (or one they're craving), from the best-rated place that makes the deadline."
NO_RESTAURANT_MESSAGE = "No open restaurant can make the squad's deadline right now. Try a later deadline."
NO_MENUS_MESSAGE = (
    "Restaurants were found, but their menus couldn't be loaded right now (Swiggy may be busy). "
    "Try again in a few minutes."
)


class MediatorError(Exception):
    """The AI couldn't give a usable answer (no network, refused, cut off...). The message says
    why in plain words; the planner then carries on without AI."""


@dataclass
class Diner:
    """A squad member who filled in their preferences."""

    ref: str  # "m1", "m2"...: how the AI refers to them (it never sees names or user ids)
    user_id: int
    name: str
    budget: int  # whole rupees, fees + GST included
    veg: bool
    cravings: str


@dataclass
class Candidate:
    """A restaurant that passed the filters, with its menu."""

    card: RestaurantCard  # badge raced against the squad deadline
    menu: list[MenuItem]


@dataclass
class Idea:
    """An option BEFORE checking: from the AI, or built by the fallback."""

    restaurant_id: str
    dishes: dict[str, list[tuple[str, int]]]  # diner ref -> [(menu_item_id, qty)]
    why: str


class Mediator(Protocol):
    """What the planner needs from an AI (ai_mediator's Claude/Gemini mediators, or a fake in tests)."""

    model: str
    calls: int
    input_tokens: int
    output_tokens: int

    def search_words(self, diners: list[Diner]) -> list[str]: ...

    def propose(self, candidates: list[Candidate], diners: list[Diner], problems: list[str]) -> list[Idea]: ...

    def cost_usd(self) -> Optional[float]: ...


@dataclass
class PlanResult:
    planned_by: str  # "ai" | "fallback"
    options: list[dict]  # PlanOption-shaped, ready to store in Cart.plan_json
    note: Optional[str] = None  # why it was planned without AI
    message: Optional[str] = None  # why there are no options
    stats: dict = field(default_factory=dict)  # for the METRICS log line

    def stored(self) -> dict:
        return {
            "planned_by": self.planned_by,
            "note": self.note,
            "message": self.message,
            "options": self.options,
            "stats": self.stats,
        }


# --- The run ----------------------------------------------------------------------


def plan_order(
    provider: DataProvider,
    mediator: Optional[Mediator],
    diners: list[Diner],
    people: list[tuple[int, str]],  # every squad member (user id, name), host first
    host_id: int,
    lat: float,
    lng: float,
    deadline: Optional[Deadline],
    now: datetime,
    exclude_ids: Optional[set[str]] = None,  # Apka AI "Show other carts": restaurants already shown
) -> PlanResult:
    note = None if mediator else NO_KEY_NOTE  # set as soon as we stop using the AI, saying why
    stats = {"searches": 0, "menus": 0, "proposed": 0, "valid": 0, "retry": "no"}

    # a. Search words
    words: list[str] = []
    if mediator:
        try:
            words = clean_words(mediator.search_words(diners))
        except MediatorError as error:
            note = ai_failed_note(error)
    if not words:
        words = keyword_words(diners)

    # b. Restaurants: at most MAX_SEARCHES searches; up to MAX_MENUS usable menus (MAX_MENU_TRIES reads)
    found = {}
    for word in words[:MAX_SEARCHES]:
        stats["searches"] += 1
        for restaurant in provider.search_restaurants(word, lat, lng):
            found.setdefault(restaurant.id, restaurant)
    skip = set(exclude_ids or set())
    in_time_count = [0]

    def read_menus(restaurants: list, candidates: list) -> None:
        cards = make_cards(restaurants, lat, lng, now, deadline)
        in_time = [c for c in cards if makes_deadline(c) and c.id not in skip]
        in_time_count[0] += len(in_time)
        tries = 0  # each pass (search words, then the home list) gets its own MAX_MENU_TRIES
        for card in sorted(in_time, key=relevance, reverse=True):
            if len(candidates) >= MAX_MENUS or tries >= MAX_MENU_TRIES:
                return
            tries += 1
            skip.add(card.id)
            stats["menus"] += 1
            menu = provider.get_menu(card.id)
            if any(item.in_stock for item in menu):
                candidates.append(Candidate(card=card, menu=menu))

    candidates: list[Candidate] = []
    read_menus(list(found.values()), candidates)
    if not candidates:
        # Nothing usable for these search words: widen to the home page's restaurants (same list the
        # user sees; cached). The cravings still steer which dishes are picked.
        read_menus(provider.list_restaurants(lat, lng), candidates)

    options: list[dict] = []
    message = None
    if not candidates:
        message = NO_MENUS_MESSAGE if in_time_count[0] else NO_RESTAURANT_MESSAGE
    else:
        # c + d. AI options, checked; one retry with the problems
        if mediator and note is None:
            problems: list[str] = []
            for attempt in (1, 2):
                try:
                    ideas = mediator.propose(candidates, diners, problems)
                except MediatorError as error:
                    note = ai_failed_note(error)
                    break
                stats["proposed"] += len(ideas)
                options, problems = check_all(ideas, candidates, diners, people, host_id)
                if not options:  # often just a budget overshoot: fix it ourselves before asking again
                    options = repair_all(ideas, candidates, diners, people, host_id)
                    stats["repaired"] = len(options)
                if options:
                    break
                if attempt == 1:
                    stats["retry"] = "yes"
            if not options and note is None:
                note = AI_INVALID_NOTE
        stats["valid"] = len(options)
        if not options:  # no AI, the AI failed, or nothing it proposed passed the checks
            option, message = fallback_option(candidates, diners, people, host_id)
            options = [option] if option else []

    planned_by = "ai" if mediator and note is None else "fallback"
    stats = {"by": planned_by, **stats}
    if mediator:
        cost = mediator.cost_usd()
        stats.update(
            model=mediator.model,
            llm_calls=mediator.calls,
            tokens_in=mediator.input_tokens,
            tokens_out=mediator.output_tokens,
            cost_usd=f"{cost:.4f}" if cost is not None else "?",
        )
    return PlanResult(planned_by=planned_by, options=options, note=note, message=message, stats=stats)


def ai_failed_note(error: MediatorError) -> str:
    return f"The AI couldn't help this time ({error}), so this plan was made without AI."


def makes_deadline(card: RestaurantCard) -> bool:
    """Open and 🟢/🟠 against the squad deadline (badge None = nobody set a deadline).
    Planning keeps only these restaurants; "Use this" checks it again (routes/lobby.py)."""
    return card.is_open and card.badge in (None, "ok", "tight")


def relevance(card: RestaurantCard) -> tuple:
    """Like the home page's "Relevance" sort: rating x 20 - minutes; 🟢 beats 🟠 on a tie."""
    return ((card.rating or 0) * 20 - card.eta_minutes, card.badge != "tight")


# --- a. Search words ---------------------------------------------------------------


def clean_words(words: list[str]) -> list[str]:
    """The AI's words, made safe for a search box: letters and spaces, short, no repeats."""
    cleaned = []
    for word in words:
        text = " ".join(re.sub(r"[^a-z ]", " ", str(word).lower()).split())[:30]
        if text and text not in cleaned:
            cleaned.append(text)
    return cleaned[:MAX_SEARCHES]


def keyword_words(diners: list[Diner]) -> list[str]:
    """Without AI: the home page's search words that appear in someone's cravings
    ("biryani pls" -> "biryani"); if none do, the first three home words."""
    cravings = " ".join(d.cravings.lower() for d in diners)
    picked = [w for w in config.LIVE_SEARCH_QUERIES if w.lower() in cravings or w.lower().rstrip("s") in cravings]
    return (picked or config.LIVE_SEARCH_QUERIES)[:MAX_SEARCHES]


def food_budget(diner: Diner, diner_count: int) -> int:
    """A HINT for the AI and the fallback: roughly how much food fits the budget once an equal
    part of the fees and the GST are taken off. The exact check is check_option's job."""
    fees = config.DELIVERY_FEE + config.PLATFORM_FEE
    return max(0, (diner.budget * diner_count - fees) * 100 // (diner_count * (100 + config.GST_PERCENT)))


# --- d. Checking an option (the AI's or the fallback's) -----------------------------


def check_all(
    ideas: list[Idea], candidates: list[Candidate], diners: list[Diner], people: list[tuple[int, str]], host_id: int
) -> tuple[list[dict], list[str]]:
    """The options that pass (at most MAX_OPTIONS, no duplicates), and every problem found."""
    by_id = {c.card.id: c for c in candidates}
    options, problems, seen = [], [], set()
    for number, idea in enumerate(ideas, start=1):
        option, found = check_option(idea, by_id, diners, people, host_id, for_ai=True)
        problems += [f"option {number}: {p}" for p in found]
        if option is None:
            continue
        key = (idea.restaurant_id, tuple(sorted((ref, tuple(sorted(d))) for ref, d in idea.dishes.items())))
        if key not in seen and len(options) < MAX_OPTIONS:
            seen.add(key)
            options.append(option)
    return options, problems


def repair_all(
    ideas: list[Idea], candidates: list[Candidate], diners: list[Diner], people: list[tuple[int, str]], host_id: int
) -> list[dict]:
    """The AI's options failed the checks (seen most: someone ₹10-60 over budget). Keep the AI's
    restaurant and everyone else's dishes; give each person with a problem the fallback's dish
    (pick_dish: a craving that fits, else the cheapest meal). If that still fails, re-pick everyone
    once. No AI call; the app's own checker decides, and the card says what was changed."""
    by_id = {c.card.id: c for c in candidates}
    options, seen = [], set()
    for idea in ideas:
        candidate = by_id.get(idea.restaurant_id)
        if candidate is None or len(options) >= MAX_OPTIONS:
            continue
        _, problems = check_option(idea, by_id, diners, people, host_id, for_ai=True)
        named = {d.ref for d in diners if any(p.startswith(f"{d.ref} ") or f" {d.ref} " in p for p in problems)}
        for fix in (named, {d.ref for d in diners if d.budget}):
            if not fix:
                continue
            dishes = dict(idea.dishes)
            for diner in diners:
                if diner.ref in fix and diner.budget:
                    item = pick_dish(candidate.menu, diner, food_budget(diner, len(diners)))
                    dishes[diner.ref] = [(item.id, 1)] if item else []
            option, _ = check_option(Idea(idea.restaurant_id, dishes, idea.why), by_id, diners, people, host_id)
            if option is not None:
                key = (idea.restaurant_id, tuple(sorted((ref, tuple(sorted(d))) for ref, d in dishes.items())))
                if key not in seen:
                    seen.add(key)
                    names = [d.name for d in diners if d.ref in fix]
                    option["updated_note"] = f"Adjusted by the app (budget/diet check): other dishes for {', '.join(names)}"
                    options.append(option)
                break
    return options


def check_option(
    idea: Idea,
    candidates: dict[str, Candidate],
    diners: list[Diner],
    people: list[tuple[int, str]],
    host_id: int,
    for_ai: bool = False,
) -> tuple[Optional[dict], list[str]]:
    """(the option ready to show, []) or (None, problems). Problems name members as m1/m2 and
    dishes by id for the AI's retry (no restaurant or dish names: those are Swiggy data and only
    go inside the prompt's data block), and use real names for people (for_ai=False)."""
    candidate = candidates.get(idea.restaurant_id)
    if candidate is None:
        return None, [f"restaurant_id {safe_id(idea.restaurant_id)} is not one of the restaurants in the data"]
    menu = {item.id: item for item in candidate.menu}
    refs = {d.ref for d in diners}
    problems = [f"{safe_id(ref)} is not a member to plan for" for ref in idea.dishes if ref not in refs]

    chosen: dict[int, list[tuple[MenuItem, int]]] = {}
    for diner in diners:
        who = diner.ref if for_ai else diner.name
        picks: dict[str, int] = {}  # the same dish twice = one line with both quantities
        for item_id, qty in idea.dishes.get(diner.ref, []):
            picks[item_id] = picks.get(item_id, 0) + qty
        if not picks:
            problems.append(f"{who} has no dishes")
            continue
        if len(picks) > MAX_DISHES_EACH:
            problems.append(f"{who} has more than {MAX_DISHES_EACH} different dishes")
        for item_id, qty in picks.items():
            item = menu.get(item_id)
            dish = f"dish {safe_id(item_id)}" if for_ai or item is None else item.name
            if item is None:
                problems.append(f"{who}: {dish} is not on this restaurant's menu")
                continue
            if not item.in_stock:
                problems.append(f"{who}: {dish} is sold out")
            if diner.veg and not item.is_veg:
                problems.append(f"{who} is vegetarian, but {dish} is not veg")
            if not 1 <= qty <= MAX_QTY:
                problems.append(f"{who}: the qty of {dish} must be 1 to {MAX_QTY}")
            chosen.setdefault(diner.user_id, []).append((item, qty))
    if problems:
        return None, problems

    # Money: the SAME maths as the real cart bill (fees + GST shared by food; host absorbs rounding).
    dishes = [Dish(item.price * qty, user_id) for user_id, picks in chosen.items() for item, qty in picks]
    maths = split_bill(
        dishes, [uid for uid, _ in people], host_id, config.DELIVERY_FEE, config.PLATFORM_FEE, config.GST_PERCENT
    )
    for diner in diners:
        pays = maths.shares[diner.user_id].pays
        if pays > diner.budget:
            who = diner.ref if for_ai else diner.name
            problems.append(f"{who} would pay ₹{pays}, over their budget of ₹{diner.budget}: choose cheaper dishes")
    if problems:
        return None, problems

    return {
        "restaurant": candidate.card.model_dump(mode="json"),
        "people": [
            {
                "user_id": user_id,
                "name": name,
                "dishes": [
                    {"menu_item_id": item.id, "name": item.name, "price": item.price, "qty": qty, "is_veg": item.is_veg}
                    for item, qty in chosen.get(user_id, [])
                ],
                "pays": maths.shares[user_id].pays,
            }
            for user_id, name in people
        ],
        "total": maths.total,
        "why": " ".join(str(idea.why).split())[:140] or FALLBACK_WHY,
    }, []


def safe_id(text: str) -> str:
    """Echo an id from the AI back to it without echoing anything else it might contain."""
    return re.sub(r"[^\w-]", "", str(text))[:40] or "?"


# --- The non-AI fallback -------------------------------------------------------------


def fallback_option(
    candidates: list[Candidate], diners: list[Diner], people: list[tuple[int, str]], host_id: int
) -> tuple[Optional[dict], Optional[str]]:
    """Best-rated restaurant first: one dish per person (pick_dish). If someone's share doesn't
    fit their budget there, try the next restaurant. (option, None) or (None, why not)."""
    first_problem = None
    for candidate in sorted(candidates, key=lambda c: (c.card.rating or 0, -c.card.eta_high), reverse=True):
        dishes = {}
        for diner in diners:
            item = pick_dish(candidate.menu, diner, food_budget(diner, len(diners)))
            if item is None:
                first_problem = first_problem or f"{candidate.card.name} has nothing that suits {diner.name}."
                break
            dishes[diner.ref] = [(item.id, 1)]
        else:
            idea = Idea(restaurant_id=candidate.card.id, dishes=dishes, why=FALLBACK_WHY)
            option, problems = check_option(idea, {candidate.card.id: candidate}, diners, people, host_id)
            if option:
                return option, None
            first_problem = first_problem or f"at {candidate.card.name}, {problems[0]}."
    return None, f"No plan fits everyone at the restaurants found: {first_problem} Try a higher budget, or pick a restaurant yourself."


def pick_dish(menu: list[MenuItem], diner: Diner, budget_hint: int) -> Optional[MenuItem]:
    """In stock and right for their diet. The cheapest dish they're craving if one fits the budget
    hint; otherwise the cheapest "meal" (see is_meal); then anything ₹50+; then anything."""
    suitable = [i for i in menu if i.in_stock and (i.is_veg or not diner.veg)]
    if not suitable:
        return None
    words = [w for w in re.findall(r"[a-z]+", diner.cravings.lower()) if len(w) >= 3]
    craved = [i for i in suitable if any(w in i.name.lower() for w in words) and i.price <= budget_hint]
    meals = [i for i in suitable if is_meal(i)]
    not_cheap = [i for i in suitable if i.price >= FALLBACK_MIN_PRICE]
    return min(craved or meals or not_cheap or suitable, key=lambda i: (i.price, i.name))  # name breaks ties


NOT_A_MEAL = ("drink", "beverage", "shake", "juice", "dessert", "sweet", "add on", "add-on", "extra", "dip", "sauce")


def is_meal(item: MenuItem) -> bool:
    """A rough "proper dish" test, so the fallback doesn't serve someone only a ₹59 iced tea:
    ₹50 or more, and not from a drinks / desserts / extras section of the menu."""
    section = item.section.lower()
    return item.price >= FALLBACK_MIN_PRICE and not any(word in section for word in NOT_A_MEAL)


# --- e. "Use this": check the stored option again, against the menu as it is NOW -----


def recheck_option(
    provider: DataProvider, option: dict, diners: list[Diner], people: list[tuple[int, str]], host_id: int
) -> tuple[Optional[dict], list[str]]:
    """Dishes may have sold out, or someone may have changed their budget or left, since the plan
    was made. Same checks as before; problems are worded for people."""
    restaurant_id = option["restaurant"]["id"]
    by_user = {d.user_id: d for d in diners}
    problems = []
    dishes: dict[str, list[tuple[str, int]]] = {}
    for person in option["people"]:
        if not person["dishes"]:
            continue
        diner = by_user.get(person["user_id"])
        if diner is None:
            problems.append(f"{person['name']} left the squad or changed their preferences")
            continue
        dishes[diner.ref] = [(d["menu_item_id"], d["qty"]) for d in person["dishes"]]
    if problems:
        return None, problems
    candidate = Candidate(card=RestaurantCard(**option["restaurant"]), menu=provider.get_menu(restaurant_id))
    idea = Idea(restaurant_id=restaurant_id, dishes=dishes, why=option["why"])
    return check_option(idea, {restaurant_id: candidate}, diners, people, host_id)


# --- C1: keep a shown plan up to date (no AI) -------------------------------------------
# When someone changes their preferences, joins or leaves, the options on screen are updated in
# place instead of asking the host to plan again: each option keeps its restaurant and the dishes
# of everyone whose preferences didn't change; people who changed (or are new) get dishes picked
# by the same rules as the non-AI fallback (pick_dish); people who left drop out. Then the usual
# check_option runs (menu, veg, exact shares vs budgets). An option that can't work any more is
# dropped with a reason. No LLM call: instant and free.


def prefs_key(diner: Diner) -> str:
    """What a person's dishes were picked for. A different key = pick their dishes again."""
    return f"{diner.budget}|{int(diner.veg)}|{diner.cravings}"


def refresh_options(
    provider: DataProvider,
    plan: dict,
    diners: list[Diner],
    people: list[tuple[int, str]],
    host_id: int,
    card_for,  # restaurant id -> its RestaurantCard now (raced against the squad deadline), or None
) -> dict:
    """The stored plan, updated for the squad as it is now. Returns a new plan dict."""
    old_keys = {int(uid): key for uid, key in (plan.get("prefs") or {}).items()}
    in_squad = {uid for uid, _ in people}
    options, reasons = [], []
    for option in plan["options"]:
        restaurant_id = option["restaurant"]["id"]
        name = option["restaurant"]["name"]
        card = card_for(restaurant_id)
        if card is None or not makes_deadline(card):
            reasons.append(f"{name} can't make the squad deadline any more")
            continue
        candidate = Candidate(card=card, menu=provider.get_menu(restaurant_id))
        before = {p["user_id"]: p for p in option["people"]}
        left = [p["name"] for p in option["people"] if p["dishes"] and p["user_id"] not in in_squad]

        changed, dishes = [], {}
        for diner in diners:
            kept = before.get(diner.user_id, {}).get("dishes") or []
            if kept and old_keys.get(diner.user_id) == prefs_key(diner):
                dishes[diner.ref] = [(d["menu_item_id"], d["qty"]) for d in kept]
                continue
            changed.append(diner.name)
            item = pick_dish(candidate.menu, diner, food_budget(diner, len(diners)))
            if item is not None:
                dishes[diner.ref] = [(item.id, 1)]
        if not changed and not left and len(before) == len(people):
            options.append({**option, "restaurant": card.model_dump(mode="json")})  # nothing to redo
            continue

        idea = Idea(restaurant_id=restaurant_id, dishes=dishes, why=option["why"])
        checked, problems = check_option(idea, {restaurant_id: candidate}, diners, people, host_id)
        if checked is None:  # e.g. a kept dish no longer fits now the fees split differently:
            redo = {d.ref: [(i.id, 1)] for d in diners if (i := pick_dish(candidate.menu, d, food_budget(d, len(diners))))}
            idea = Idea(restaurant_id=restaurant_id, dishes=redo, why=FALLBACK_WHY)
            checked, problems = check_option(idea, {restaurant_id: candidate}, diners, people, host_id)
        if checked is None:
            reasons.append(f"at {name}, {problems[0]}")
            continue
        what = [f"{n}'s change" for n in changed] + [f"{n} leaving" for n in left]
        checked["updated_note"] = f"Updated for {', '.join(what)}" if what else "Updated for the squad"
        options.append(checked)

    message = plan.get("message")
    if plan["options"] and not options:
        message = f"The plan doesn't work any more ({reasons[0]}). Plan again."
    return {
        **plan,
        "options": options,
        "message": message,
        "dropped": reasons,
        "prefs": {str(d.user_id): prefs_key(d) for d in diners},
    }
