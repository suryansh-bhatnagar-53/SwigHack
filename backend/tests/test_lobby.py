"""Squad lobby + "Plan our order" through the API (Phase 6.7): who may do what, budget privacy,
"Use this", stale plans, and the "Planned in" measurement.

Tests have no AI key, so a plain run uses the non-AI fallback; tests that need "AI" plug in a
fake (conftest.FakeMediator) in place of services/ai_mediator.get_mediator. No network.
Every test runs at 7:00 PM app time, when Momo Lab and Midnight Maggi are open.
"""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.main import app
from app.services import clock, metrics
from app.services.ai_mediator import get_mediator
from app.services.campus import get_campus
from app.services.squad_planner import NO_KEY_NOTE, Idea

CENTRE = get_campus().centre
WHERE = {"delivery_label": "Sai Hostel (Boys)", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
MOMO = "r-momo-lab"


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock  # move time on with evening["now"] += timedelta(...)


@pytest.fixture
def lobby(client, login):
    """Riya hosts a lobby; Arjun and Kabir have joined. Nobody has filled in preferences yet."""
    riya, arjun, kabir = login("riya"), login("arjun"), login("kabir")
    started = client.post("/api/carts/lobby", json=WHERE, headers=riya)
    assert started.status_code == 201, started.text
    code = started.json()["code"]
    for headers in (arjun, kabir):
        assert client.post(f"/api/carts/{code}/join", json={}, headers=headers).status_code == 200
    return SimpleNamespace(code=code, riya=riya, arjun=arjun, kabir=kabir)


@pytest.fixture
def metric_lines(monkeypatch):
    lines = []
    monkeypatch.setattr(metrics.log, "info", lambda message, *args: lines.append(message % args))
    return lines


@pytest.fixture
def with_ai(fake_ai):
    """with_ai(answers...) plugs a fake AI into the app for this test."""

    def plug(*answers, words=("momos",)):
        ai = fake_ai(words=words, answers=answers)
        app.dependency_overrides[get_mediator] = lambda: ai
        return ai

    yield plug
    app.dependency_overrides.pop(get_mediator, None)


def momos_for_two(candidates, diners):
    """What a sensible AI would say: m1 = Riya (veg), m2 = Arjun."""
    return [Idea(restaurant_id=MOMO, dishes={"m1": [("m-ml-1", 1)], "m2": [("m-ml-2", 2)]}, why="Momos all round")]


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def prefs(client, headers, code, budget=300, diet="nonveg", cravings="momos"):
    return client.patch(f"/api/carts/{code}/prefs", json={"budget": budget, "diet": diet, "cravings": cravings}, headers=headers)


def ready_two(client, lobby):
    """Riya (veg, maggi) and Arjun (non-veg, momos) fill in; Kabir doesn't."""
    assert prefs(client, lobby.riya, lobby.code, diet="veg", cravings="maggi").status_code == 200
    assert prefs(client, lobby.arjun, lobby.code).status_code == 200


def plan(client, lobby, headers=None):
    return client.post(f"/api/carts/{lobby.code}/plan", headers=headers or lobby.riya)


def use(client, lobby, option=0, headers=None):
    return client.post(f"/api/carts/{lobby.code}/plan/use", json={"option": option}, headers=headers or lobby.riya)


def view(client, headers, code) -> dict:
    return client.get(f"/api/carts/{code}", headers=headers).json()


# --- The lobby ----------------------------------------------------------------------


def test_a_lobby_is_a_squad_without_a_restaurant(client, lobby):
    data = view(client, lobby.riya, lobby.code)
    assert data["status"] == "lobby" and data["mode"] == "group"
    assert data["restaurant"] is None and data["items"] == [] and data["bill"] is None
    assert data["delivery_label"] == "Sai Hostel (Boys)"  # the host's spot, for everyone
    assert [m["name"] for m in data["members"]] == ["Riya", "Arjun", "Kabir"]
    assert data["lobby"] == {
        "my_prefs": None,
        "ready_count": 0,
        "can_plan": False,
        "plan_blocked_reason": "Wait until at least 2 people have filled in their preferences (0 so far).",
        "ai_available": False,
        "plan": None,
    }
    preview = client.get(f"/api/carts/{lobby.code}/preview", headers=lobby.kabir).json()
    assert preview["status"] == "lobby" and preview["restaurant_name"] is None
    assert preview["delivery_label"] == "Sai Hostel (Boys)" and preview["restaurant_emoji"] == "✨"


def test_items_lock_and_order_wait_for_a_restaurant(client, lobby):
    for path, body in (("items", {"menu_item_id": "m-ml-1"}), ("lock", None), ("order", None)):
        response = client.post(f"/api/carts/{lobby.code}/{path}", json=body, headers=lobby.riya)
        assert response.status_code == 409 and error_code(response) == "no_restaurant_yet", path
    assert view(client, lobby.riya, lobby.code)["me"]["can_lock"] is False


def test_preferences_are_checked_and_budgets_stay_private(client, lobby):
    assert prefs(client, lobby.arjun, lobby.code, budget=10).status_code == 422  # ₹50 minimum
    assert prefs(client, lobby.arjun, lobby.code, diet="vegan").status_code == 422
    assert prefs(client, lobby.arjun, lobby.code, cravings="x" * 101).status_code == 422

    saved = prefs(client, lobby.arjun, lobby.code, budget=777, cravings="  spicy \n momos ")
    assert saved.json()["lobby"]["my_prefs"] == {"budget": 777, "diet": "nonveg", "cravings": "spicy momos"}
    riya_sees = client.get(f"/api/carts/{lobby.code}", headers=lobby.riya)
    assert "777" not in riya_sees.text  # others see only "ready"
    assert [m["prefs_ready"] for m in riya_sees.json()["members"]] == [False, True, False]
    assert riya_sees.json()["lobby"]["ready_count"] == 1


def test_any_member_plans_once_two_are_ready_but_only_the_host_picks(client, lobby):
    prefs(client, lobby.arjun, lobby.code)
    early = plan(client, lobby, headers=lobby.arjun)
    assert early.status_code == 409 and error_code(early) == "not_enough_prefs"
    prefs(client, lobby.riya, lobby.code, diet="veg", cravings="maggi")
    assert view(client, lobby.arjun, lobby.code)["lobby"]["can_plan"] is True  # members get the button too
    asked = plan(client, lobby, headers=lobby.arjun)
    assert asked.status_code == 200
    assert view(client, lobby.arjun, lobby.code)["lobby"]["plan"]["asked_by"] == "you"
    host_sees = view(client, lobby.riya, lobby.code)["lobby"]["plan"]
    assert host_sees["asked_by"] == "Arjun" and host_sees["options"]
    assert error_code(use(client, lobby, headers=lobby.arjun)) == "not_host"  # picking stays with the host


def test_without_a_key_the_plan_is_made_without_ai_and_says_so(client, lobby, metric_lines):
    ready_two(client, lobby)
    planned = plan(client, lobby)
    assert planned.status_code == 200, planned.text
    made = planned.json()["lobby"]["plan"]
    assert made["planned_by"] == "fallback" and made["note"] == NO_KEY_NOTE
    option = made["options"][0]
    lines = {p["name"]: p for p in option["people"]}
    assert sum(p["pays"] for p in option["people"]) == option["total"]
    assert all(d["is_veg"] for d in lines["Riya"]["dishes"]) and lines["Kabir"]["dishes"] == []
    # My own budget on my own line only
    assert lines["Riya"]["is_me"] and lines["Riya"]["my_budget"] == 300 and lines["Arjun"]["my_budget"] is None
    seen_by_arjun = {p["name"]: p for p in view(client, lobby.arjun, lobby.code)["lobby"]["plan"]["options"][0]["people"]}
    assert seen_by_arjun["Arjun"]["my_budget"] == 300 and seen_by_arjun["Riya"]["my_budget"] is None
    assert metric_lines[0].startswith(f"plan {lobby.code} by=fallback searches=2 menus=")


def test_use_this_fills_the_cart_and_planned_in_is_measured(client, lobby, with_ai, evening, metric_lines):
    ready_two(client, lobby)
    evening["now"] += timedelta(minutes=2)
    ai = with_ai(momos_for_two)
    made = plan(client, lobby).json()["lobby"]["plan"]
    assert made["planned_by"] == "ai" and made["note"] is None and made["options"][0]["why"] == "Momos all round"
    assert ai.calls == 2 and "by=ai" in metric_lines[0] and "llm_calls=2" in metric_lines[0]

    assert error_code(use(client, lobby, headers=lobby.arjun)) == "not_host"
    assert use(client, lobby, option=5).status_code == 422
    assert error_code(use(client, lobby, option=2)) == "no_such_option"  # only 1 option today

    used = use(client, lobby)
    assert used.status_code == 200, used.text
    cart = used.json()
    assert cart["status"] == "open" and cart["restaurant"]["id"] == MOMO and cart["lobby"] is None
    assert {(i["added_by_name"], i["menu_item_id"], i["quantity"]) for i in cart["items"]} == {
        ("Riya", "m-ml-1", 1),
        ("Arjun", "m-ml-2", 2),
    }
    arjuns = next(i for i in cart["items"] if i["added_by_name"] == "Arjun")
    changed = client.patch(f"/api/carts/{lobby.code}/items/{arjuns['id']}", json={"quantity": 1}, headers=lobby.arjun)
    assert changed.status_code == 200  # members edit their planned items as usual

    evening["now"] += timedelta(minutes=1, seconds=15)
    locked = client.post(f"/api/carts/{lobby.code}/lock", headers=lobby.riya).json()
    assert locked["planned_in_label"] == "Planned in 3m 15s"
    assert metric_lines[-1] == f"planned {lobby.code} lobby->plan 2m 0s, plan->lock 1m 15s, total 3m 15s (ai)"


def test_a_plan_that_no_longer_fits_says_so_without_planning_again(client, lobby, with_ai):
    ready_two(client, lobby)
    ai = with_ai(momos_for_two)
    plan(client, lobby)
    calls = ai.calls
    prefs(client, lobby.arjun, lobby.code, budget=50)  # Arjun lowered his budget after the plan (C1)
    shown = view(client, lobby.riya, lobby.code)["lobby"]["plan"]
    assert shown["options"] == []
    assert shown["message"].startswith("The plan doesn't work any more") and "Arjun would pay" in shown["message"]
    assert ai.calls == calls  # updating a plan never calls the AI
    assert error_code(use(client, lobby)) == "no_such_option"
    assert view(client, lobby.riya, lobby.code)["status"] == "lobby"


def test_use_this_refuses_a_restaurant_that_is_now_red(client, lobby, with_ai, evening):
    ready_two(client, lobby)
    with_ai(momos_for_two, momos_for_two)
    assert plan(client, lobby).json()["lobby"]["plan"]["options"][0]["restaurant"]["badge"] is None  # no deadlines yet

    # Arjun now needs it by 7:10 PM: Momo Lab can't make that -> the option is dropped at once (C1)
    me = client.patch(f"/api/carts/{lobby.code}/me", json={"need_by": "custom", "by": "19:10"}, headers=lobby.arjun)
    assert me.status_code == 200, me.text
    shown = me.json()["lobby"]["plan"]
    assert shown["options"] == [] and "can't make the squad deadline" in shown["message"]

    # No deadline again and a new plan; then it's 11:30 PM: Momo Lab (closes 11 PM) is closed.
    # Nothing about the squad changed, so "Use this" itself catches it.
    client.patch(f"/api/carts/{lobby.code}/me", json={}, headers=lobby.arjun)
    assert plan(client, lobby).json()["lobby"]["plan"]["options"]
    evening["now"] += timedelta(hours=4, minutes=30)
    late = use(client, lobby)
    assert late.status_code == 409 and error_code(late) == "deadline_changed"
    assert late.json()["detail"]["message"] == "Deadline changed — plan again"
    assert view(client, lobby.riya, lobby.code)["status"] == "lobby"  # nothing was added


def dishes_of(option: dict) -> dict:
    return {p["name"]: [d["menu_item_id"] for d in p["dishes"]] for p in option["people"]}


def test_a_change_updates_only_that_persons_dishes(client, lobby, with_ai):
    ready_two(client, lobby)
    ai = with_ai(momos_for_two)
    before = plan(client, lobby).json()["lobby"]["plan"]["options"][0]
    calls = ai.calls
    changed = prefs(client, lobby.arjun, lobby.code, budget=300, diet="veg", cravings="momos")  # Arjun goes veg
    option = changed.json()["lobby"]["plan"]["options"][0]
    assert option["restaurant"]["id"] == before["restaurant"]["id"]
    assert dishes_of(option)["Riya"] == dishes_of(before)["Riya"]  # Riya's dishes stay
    assert dishes_of(option)["Arjun"] != dishes_of(before)["Arjun"]  # Arjun's are picked again: veg now
    assert all(d["is_veg"] for p in option["people"] if p["name"] == "Arjun" for d in p["dishes"])
    assert option["updated_note"] == "Updated for Arjun's change"
    assert ai.calls == calls
    assert use(client, lobby).status_code == 200  # and it is usable straight away


def test_joining_and_leaving_update_the_plan(client, lobby, with_ai):
    ready_two(client, lobby)
    with_ai(momos_for_two)
    plan(client, lobby)
    # Kabir (already in) fills in his preferences: he gets dishes in every option
    joined = prefs(client, lobby.kabir, lobby.code, budget=300, diet="nonveg", cravings="anything")
    option = joined.json()["lobby"]["plan"]["options"][0]
    assert dishes_of(option)["Kabir"] and option["updated_note"] == "Updated for Kabir's change"
    # Kabir leaves: his dishes go, the shares are worked out again
    assert client.post(f"/api/carts/{lobby.code}/leave", headers=lobby.kabir).status_code == 200
    option = view(client, lobby.riya, lobby.code)["lobby"]["plan"]["options"][0]
    assert "Kabir" not in dishes_of(option)
    assert option["updated_note"] == "Updated for Kabir leaving"
    assert sum(p["pays"] for p in option["people"]) == option["total"]


def test_preferences_and_plans_only_in_a_lobby(client, lobby, with_ai):
    ready_two(client, lobby)
    with_ai(momos_for_two)
    plan(client, lobby)
    use(client, lobby)
    assert error_code(prefs(client, lobby.arjun, lobby.code)) == "not_lobby"
    assert error_code(plan(client, lobby)) == "not_lobby"
    assert error_code(use(client, lobby)) == "not_lobby"


def test_leaving_and_switching_work_like_any_squad(client, lobby):
    assert client.post(f"/api/carts/{lobby.code}/leave", headers=lobby.kabir).json() == {"left": True}
    start = {"restaurant_id": MOMO, "mode": "solo", **WHERE}
    busy = client.post("/api/carts", json=start, headers=lobby.riya)
    assert busy.status_code == 409 and error_code(busy) == "already_in_cart"
    assert busy.json()["detail"]["current"]["is_lobby"] is True
    assert busy.json()["detail"]["message"] == "You're already planning an order with Riya's squad."
    assert client.post("/api/carts", json={**start, "replace_current": True}, headers=lobby.riya).status_code == 201
    assert client.get("/api/carts/mine", headers=lobby.arjun).json()["cart"] is None  # the lobby was discarded


# --- C2: "Pick food ourselves" + private budget warnings -----------------------------


def test_pick_food_ourselves_opens_a_squad_cart_with_private_budget_warnings(client, lobby):
    ready_two(client, lobby)  # Riya ₹300 veg, Arjun ₹300 non-veg
    refused = client.post(f"/api/carts/{lobby.code}/restaurant", json={"restaurant_id": MOMO}, headers=lobby.arjun)
    assert refused.status_code == 403 and error_code(refused) == "not_host"
    chosen = client.post(f"/api/carts/{lobby.code}/restaurant", json={"restaurant_id": MOMO}, headers=lobby.riya)
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()["status"] == "open" and chosen.json()["restaurant"]["id"] == MOMO
    assert chosen.json()["items"] == []

    # Arjun adds a lot: only HE sees the warning, and adding still works (a warning, never a block)
    added = client.post(f"/api/carts/{lobby.code}/items", json={"menu_item_id": "m-ml-2", "quantity": 3}, headers=lobby.arjun)
    assert added.status_code == 201, added.text
    client.post(f"/api/carts/{lobby.code}/items", json={"menu_item_id": "m-ml-4", "quantity": 3}, headers=lobby.arjun)
    mine = view(client, lobby.arjun, lobby.code)
    my_pays = next(s["pays"] for s in mine["bill"]["shares"] if s["is_me"])
    assert my_pays > 300, "the test needs Arjun over budget"
    assert mine["my_budget"] == 300
    assert mine["budget_note"] == f"Your share is ₹{my_pays}, ₹{my_pays - 300} over your ₹300 budget."
    riya = view(client, lobby.riya, lobby.code)
    assert riya["budget_note"] is None and riya["my_budget"] == 300  # her own budget, no warning

    again = client.post(f"/api/carts/{lobby.code}/restaurant", json={"restaurant_id": MOMO}, headers=lobby.riya)
    assert error_code(again) == "not_lobby"


def two_places(candidates, diners):
    """Two options at two restaurants: each person's cheapest suitable dish there."""
    ideas = []
    for c in candidates[:2]:
        veg = min((i for i in c.menu if i.in_stock and i.is_veg and i.price >= 50), key=lambda i: i.price)
        any_dish = min((i for i in c.menu if i.in_stock and i.price >= 50), key=lambda i: i.price)
        ideas.append(Idea(restaurant_id=c.card.id, dishes={"m1": [(veg.id, 1)], "m2": [(any_dish.id, 1)]}, why="Cheap"))
    return ideas


def vote(client, lobby, headers, option):
    return client.post(f"/api/carts/{lobby.code}/plan/vote", json={"option": option}, headers=headers)


def test_members_vote_for_the_option_they_want_and_the_host_still_uses_one(client, lobby, with_ai):
    ready_two(client, lobby)
    with_ai(two_places, words=("momos", "maggi"))
    options = plan(client, lobby).json()["lobby"]["plan"]["options"]
    assert len(options) == 2 and all(o["votes"] == [] for o in options)

    vote(client, lobby, lobby.arjun, 0)
    vote(client, lobby, lobby.riya, 1)
    seen_by_arjun = view(client, lobby.arjun, lobby.code)["lobby"]["plan"]["options"]
    assert [o["votes"] for o in seen_by_arjun] == [["you"], ["Riya"]]
    assert [o["my_vote"] for o in seen_by_arjun] == [True, False]
    assert not any(o["most_wanted"] for o in seen_by_arjun)  # a tie: nobody's "most wanted"

    vote(client, lobby, lobby.kabir, 1)  # Kabir has no preferences, but may still say what he wants
    vote(client, lobby, lobby.arjun, 1)  # changing my mind moves my vote (one at a time)
    seen = view(client, lobby.riya, lobby.code)["lobby"]["plan"]["options"]
    assert seen[0]["votes"] == [] and seen[1]["votes"] == ["you", "Arjun", "Kabir"] and seen[1]["most_wanted"]

    taken_back = vote(client, lobby, lobby.kabir, None).json()["lobby"]["plan"]["options"]
    assert taken_back[1]["votes"] == ["Riya", "Arjun"]

    assert error_code(vote(client, lobby, lobby.arjun, 2)) == "no_such_option"
    assert error_code(use(client, lobby, option=1, headers=lobby.arjun)) == "not_host"  # voting isn't choosing
    assert use(client, lobby, option=1).json()["status"] == "open"  # the host uses one: one restaurant, one bill
    assert error_code(vote(client, lobby, lobby.arjun, 0)) == "not_lobby"


def test_a_new_plan_starts_without_votes_and_leavers_votes_go(client, lobby, with_ai):
    ready_two(client, lobby)
    with_ai(two_places, words=("momos", "maggi"))
    plan(client, lobby)
    vote(client, lobby, lobby.kabir, 0)
    assert view(client, lobby.riya, lobby.code)["lobby"]["plan"]["options"][0]["votes"] == ["Kabir"]
    assert client.post(f"/api/carts/{lobby.code}/leave", headers=lobby.kabir).status_code == 200
    assert view(client, lobby.riya, lobby.code)["lobby"]["plan"]["options"][0]["votes"] == []
    vote(client, lobby, lobby.arjun, 0)
    plan(client, lobby)  # plan again
    assert all(o["votes"] == [] for o in view(client, lobby.riya, lobby.code)["lobby"]["plan"]["options"])
