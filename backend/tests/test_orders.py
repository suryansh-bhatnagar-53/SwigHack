"""Placing a simulated order, tracking it, and order history (Phase 6).

Orders never leave our database (tests/test_swiggy_provider.py proves no Swiggy write call is
made in live mode). Every test runs at 7:00 PM app time with real time frozen, so a test moves
the delivery on by moving real time: at DEMO_SPEED=60, one real second = one simulated minute.
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services import clock, delivery_sim
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
WHERE = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
TAWA = "r-tawa-tales"  # mock data: open 07:00-23:30
ARJUNS_GATE = "sai-hostel-boys"  # gate closes 21:00 (the squad's earliest deadline below)


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock  # move time on with evening["now"] += timedelta(...)


# --- Helpers ----------------------------------------------------------------------


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def dishes(client) -> list[str]:
    sections = client.get(f"/api/restaurants/{TAWA}", params=NEAR).json()["sections"]
    return list(dict.fromkeys(item["id"] for section in sections for item in section["items"]))


def add(client, headers, code, dish):
    response = client.post(f"/api/carts/{code}/items", json={"menu_item_id": dish, "quantity": 1}, headers=headers)
    assert response.status_code == 201, response.text


def place(client, squad, **body):
    return client.post(f"/api/carts/{squad.code}/order", json=body, headers=squad.riya)


def mine(client, headers) -> dict:
    return client.get("/api/carts/mine", headers=headers).json()


@pytest.fixture
def squad(client, login):
    """Riya hosts a Tawa Tales cart (her deadline 10 PM); Arjun joined (his gate, 9 PM, is the
    squad's deadline). Each added a dish and Riya locked it. Kabir is logged in but not in it."""
    s = SimpleNamespace(riya=login("riya"), arjun=login("arjun"), kabir=login("kabir"))
    body = {"restaurant_id": TAWA, "mode": "solo", "need_by": "custom", "by": "22:00", **WHERE}
    s.code = client.post("/api/carts", json=body, headers=s.riya).json()["code"]
    joined = client.post(f"/api/carts/{s.code}/join", json={"need_by": "gate", "gate_spot": ARJUNS_GATE}, headers=s.arjun)
    assert joined.status_code == 200, joined.text
    menu = dishes(client)
    add(client, s.riya, s.code, menu[0])
    add(client, s.arjun, s.code, menu[1])
    s.locked = client.post(f"/api/carts/{s.code}/lock", headers=s.riya).json()
    assert s.locked["status"] == "locked"
    return s


@pytest.fixture
def ordered(client, squad):
    """The squad above, ordered ("anyway": Arjun hasn't paid) from the confirm screen."""
    response = place(client, squad, host_confirmed=True, place_anyway=True)
    assert response.status_code == 201, response.text
    squad.order = response.json()
    return squad


# --- Placing ----------------------------------------------------------------------


def test_the_order_freezes_the_eta_breakdown_the_badge_used(client, ordered):
    """UI Step 4: tracking shows the same cooking/ride/handover split as the menu page, and the
    delivery sim runs to planned_min (eta_high), the number the badge raced."""
    card = ordered.locked["restaurant"]
    frozen = ordered.order["eta_breakdown"]
    assert frozen == card["eta_breakdown"]
    assert frozen["planned_min"] == card["eta_high"]
    tracked = client.get(f"/api/orders/{ordered.order['id']}", headers=ordered.riya).json()
    assert tracked["eta_breakdown"] == frozen


def test_placing_needs_the_final_confirm_screen(client, squad):
    assert error_code(place(client, squad, place_anyway=True)) == "not_confirmed"
    assert error_code(place(client, squad, host_confirmed=True)) == "not_everyone_paid"  # the money check still runs
    member = client.post(f"/api/carts/{squad.code}/order", json={"host_confirmed": True, "place_anyway": True}, headers=squad.arjun)
    assert error_code(member) == "not_host"
    assert client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()["status"] == "locked"  # nothing happened


def test_the_order_freezes_the_bill_and_who_had_what(client, ordered):
    order, bill = ordered.order, ordered.locked["bill"]
    assert order["restaurant_name"] == ordered.locked["restaurant"]["name"] and order["delivery_label"] == "Main Gate"
    assert order["restaurant_emoji"] == ordered.locked["restaurant"]["emoji"]
    assert order["total"] == bill["total"] and order["is_host"]
    assert [line["label"] for line in order["bill_lines"]] == [line["label"] for line in bill["lines"]]
    shares = {s["name"]: s["pays"] for s in bill["shares"]}
    assert [(p["name"], p["pays"], p["settled"]) for p in order["people"]] == [
        ("Riya", shares["Riya"], True),  # the host is always settled
        ("Arjun", shares["Arjun"], False),  # placed "anyway": not received yet
    ]
    assert order["my_share"] == shares["Riya"] and all(len(p["dishes"]) == 1 for p in order["people"])
    assert order["simulated_label"] == "Simulated order (mock data)"
    assert order["stage"] == "placed" and order["progress"] == 0 and not order["delivered"]

    # The cart is closed: it can't be ordered twice, and nobody can change it.
    assert client.get(f"/api/carts/{ordered.code}", headers=ordered.arjun).json()["status"] == "ordered"
    assert error_code(place(client, ordered, host_confirmed=True, place_anyway=True)) == "cart_not_locked"
    assert error_code(client.post(f"/api/carts/{ordered.code}/unlock", headers=ordered.riya)) == "cart_not_locked"


def test_tracking_shows_who_paid_only_to_the_host_and_that_person(client, squad):
    """21 Dec: like the squad chat's pay lines, "paid ✓ / owes the host" is between the host and
    that member. Kabir joins too; Arjun pays and Riya ticks him received; Kabir doesn't pay."""
    unlocked = client.post(f"/api/carts/{squad.code}/unlock", headers=squad.riya)
    assert unlocked.status_code == 200, unlocked.text
    joined = client.post(f"/api/carts/{squad.code}/join", json={"need_by": "custom", "by": "22:30"}, headers=squad.kabir)
    assert joined.status_code == 200, joined.text
    add(client, squad.kabir, squad.code, dishes(client)[2])
    bill = client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya).json()["bill"]
    ids = {s["name"]: s["user_id"] for s in bill["shares"]}
    assert client.post(f"/api/carts/{squad.code}/paid", headers=squad.arjun).status_code == 200
    received = client.post(f"/api/carts/{squad.code}/members/{ids['Arjun']}/received", json={"received": True}, headers=squad.riya)
    assert received.status_code == 200, received.text
    order_id = place(client, squad, host_confirmed=True, place_anyway=True).json()["id"]

    def settled_seen_by(headers) -> dict:
        people = client.get(f"/api/orders/{order_id}", headers=headers).json()["people"]
        return {p["name"]: p["settled"] for p in people}

    assert settled_seen_by(squad.riya) == {"Riya": True, "Arjun": True, "Kabir": False}  # the host sees everyone
    assert settled_seen_by(squad.arjun) == {"Riya": None, "Arjun": True, "Kabir": None}  # only his own
    assert settled_seen_by(squad.kabir) == {"Riya": None, "Arjun": None, "Kabir": False}  # only his own


def test_everyone_in_the_squad_sees_the_order_on_its_way(client, ordered):
    for headers in (ordered.riya, ordered.arjun):
        data = mine(client, headers)
        assert data["cart"] is None  # an ordered cart is no longer "my cart"
        assert data["live_order"]["id"] == ordered.order["id"] and data["live_order"]["cart_code"] == ordered.code
        assert data["live_order"]["stage_label"] == "Order placed"
    tracking = client.get(f"/api/orders/{ordered.order['id']}", headers=ordered.arjun).json()
    assert tracking["my_share"] == ordered.order["people"][1]["pays"] and not tracking["is_host"]
    assert [p["is_me"] for p in tracking["people"]] == [False, True]


def test_only_squad_members_can_see_an_order(client, ordered, login):
    assert error_code(client.get(f"/api/orders/{ordered.order['id']}", headers=ordered.kabir)) == "order_not_found"
    assert error_code(client.get("/api/orders/9999", headers=ordered.riya)) == "order_not_found"
    assert client.get("/api/orders", headers=ordered.kabir).json() == []
    assert mine(client, ordered.kabir)["live_order"] is None
    assert client.get(f"/api/orders/{ordered.order['id']}").status_code == 401


# --- The one-cart rule after ordering ---------------------------------------------


def test_after_ordering_riya_starts_a_new_lobby_and_arjun_joins_it(client, ordered):
    """An ordered cart doesn't count as active, so the squad can plan the next order right away
    while this one is still being tracked."""
    lobby = client.post("/api/carts/lobby", json=WHERE, headers=ordered.riya)
    assert lobby.status_code == 201, lobby.text  # not 409 already_in_cart
    code = lobby.json()["code"]
    joined = client.post(f"/api/carts/{code}/join", json={}, headers=ordered.arjun)
    assert joined.status_code == 200, joined.text

    for headers in (ordered.riya, ordered.arjun):
        data = mine(client, headers)
        assert data["cart"]["code"] == code and data["cart"]["status"] == "lobby"
        assert data["live_order"]["id"] == ordered.order["id"]  # still tracking the first order
    assert client.get(f"/api/orders/{ordered.order['id']}", headers=ordered.arjun).status_code == 200


# --- Tracking -------------------------------------------------------------------------


def test_the_delivery_plays_out_at_demo_speed(client, ordered, evening):
    card = ordered.locked["restaurant"]
    total, prep = card["eta_high"], card["prep_minutes"]
    cook_end, pickup_end, total = delivery_sim.timeline(prep, total)
    url = f"/api/orders/{ordered.order['id']}"
    assert client.get(url, headers=ordered.riya).json()["minutes_left"] == total
    assert ordered.order["eta_label"] == f"{total} min"

    evening["now"] += timedelta(seconds=cook_end)  # = cook_end simulated minutes
    picked = client.get(url, headers=ordered.riya).json()
    assert picked["stage"] == "picked_up" and picked["progress"] == 0  # the rider is at the restaurant
    assert [s["state"] for s in picked["stages"]] == ["done", "done", "now", "next", "next"]

    evening["now"] += timedelta(seconds=total - cook_end - 1)
    riding = client.get(url, headers=ordered.arjun).json()
    assert riding["stage"] == "on_the_way" and 0 < riding["progress"] < 1 and riding["minutes_left"] == 1
    assert mine(client, ordered.arjun)["live_order"]["minutes_left"] == 1

    evening["now"] += timedelta(seconds=1)
    done = client.get(url, headers=ordered.arjun).json()
    assert done["delivered"] and done["stage"] == "delivered" and done["progress"] == 1
    assert done["minutes_left"] == 0 and done["eta_label"] == "Delivered"
    assert all(s["state"] == "done" for s in done["stages"])
    assert mine(client, ordered.arjun)["live_order"] is None  # the "on the way" bar goes away
    assert client.get("/api/orders", headers=ordered.arjun).json()[0]["status_label"] == "Delivered"


def test_the_deadline_line_counts_like_the_badge(client, ordered):
    total = ordered.locked["restaurant"]["eta_high"]
    spare = 120 - total  # placed at 7:00 PM; Arjun's gate closes at 9:00 PM
    arrive = clock.format_time(datetime(2026, 12, 18, 19, 0) + timedelta(minutes=total))
    assert ordered.order["arrive_label"] == arrive
    assert ordered.order["deadline_note"] == f"{clock.format_minutes(spare)} before Arjun's gate closes (9:00 PM)"
    assert not ordered.order["deadline_late"]
    arjun = client.get(f"/api/orders/{ordered.order['id']}", headers=ordered.arjun).json()
    assert arjun["deadline_note"] == f"{clock.format_minutes(spare)} before your gate closes (9:00 PM)"


def test_a_squad_without_deadlines_has_no_deadline_line(client, login):
    riya = login("riya")
    body = {"restaurant_id": TAWA, "mode": "solo", **WHERE}
    code = client.post("/api/carts", json=body, headers=riya).json()["code"]
    add(client, riya, code, dishes(client)[0])
    client.post(f"/api/carts/{code}/lock", headers=riya)
    order = client.post(f"/api/carts/{code}/order", json={"host_confirmed": True}, headers=riya).json()
    assert order["deadline_note"] is None and order["mode"] == "solo" and order["my_share"] == order["total"]


# --- History ----------------------------------------------------------------------------


def test_history_is_newest_first_with_my_share_and_planned_in(client, ordered, evening):
    # A second order, planned in a lobby (no AI key in tests: the non-AI fallback plans it).
    code = client.post("/api/carts/lobby", json=WHERE, headers=ordered.riya).json()["code"]
    client.post(f"/api/carts/{code}/join", json={}, headers=ordered.arjun)
    for headers, diet in ((ordered.riya, "veg"), (ordered.arjun, "nonveg")):
        prefs = {"budget": 400, "diet": diet, "cravings": "maggi"}
        assert client.patch(f"/api/carts/{code}/prefs", json=prefs, headers=headers).status_code == 200
    planned = client.post(f"/api/carts/{code}/plan", headers=ordered.riya).json()
    assert planned["lobby"]["plan"]["options"], planned["lobby"]["plan"]
    assert client.post(f"/api/carts/{code}/plan/use", json={"option": 0}, headers=ordered.riya).status_code == 200
    evening["now"] += timedelta(seconds=40)
    locked = client.post(f"/api/carts/{code}/lock", headers=ordered.riya).json()
    second = client.post(f"/api/carts/{code}/order", json={"host_confirmed": True, "place_anyway": True}, headers=ordered.riya)
    assert second.status_code == 201, second.text

    history = client.get("/api/orders", headers=ordered.arjun).json()
    assert [h["id"] for h in history] == [second.json()["id"], ordered.order["id"]]
    arjun_pays = next(s["pays"] for s in locked["bill"]["shares"] if s["name"] == "Arjun")
    assert history[0]["my_share"] == arjun_pays and history[0]["people_count"] == 2
    assert history[0]["planned_in_label"] == "Planned in 40s"
    assert history[1]["planned_in_label"] is None  # that squad didn't start as a lobby
    assert history[1]["placed_label"] == "Fri 18 Dec · 7:00 PM"
    # The newest undelivered order is the one in the "on the way" bar.
    assert mine(client, ordered.arjun)["live_order"]["id"] == second.json()["id"]


# --- delivery_sim on its own (pure maths) -----------------------------------------------


def test_every_stage_gets_at_least_a_minute():
    assert delivery_sim.timeline(15, 35) == (15, 17, 35)
    assert delivery_sim.timeline(30, 20) == (17, 19, 20)  # cooking can't eat the whole ride
    assert delivery_sim.timeline(0, 2) == (2, 4, 5)  # tiny inputs still leave room for every stage
    assert delivery_sim.prep_for(None, 42) == 21  # Swiggy: half cooking, half riding
    assert delivery_sim.prep_for(12, 42) == 12  # mock: the restaurant's own prep time


@pytest.mark.parametrize(
    "elapsed, stage, progress, left",
    [
        (0, "placed", 0, 35),
        (0.99, "placed", 0, 35),
        (1, "preparing", 0, 34),
        (15, "picked_up", 0, 20),
        (17, "on_the_way", 0, 18),
        (26, "on_the_way", 0.5, 9),
        (34.5, "on_the_way", 0.972, 1),
        (35, "delivered", 1, 0),
        (90, "delivered", 1, 0),
    ],
)
def test_stage_boundaries(elapsed, stage, progress, left):
    trip = delivery_sim.trip_at(elapsed, 15, 35)
    assert (trip.stage, trip.progress, trip.minutes_left) == (stage, progress, left)


def test_simulated_minutes_follow_the_speed():
    placed = datetime(2026, 12, 18, 19, 0)
    assert delivery_sim.simulated_minutes(placed, placed + timedelta(seconds=30), 60) == 30
    assert delivery_sim.simulated_minutes(placed, placed + timedelta(minutes=30), 1) == 30
    assert delivery_sim.simulated_minutes(placed, placed - timedelta(seconds=5), 60) == 0  # never negative


@pytest.mark.parametrize(
    "due, kind, label, note, late",
    [
        ((21, 0), "gate", "Sai Hostel (Boys) gate", "1 h 25 min before Arjun's gate closes (9:00 PM)", False),
        ((19, 35), "gate", "Sai Hostel (Boys) gate", "just in time for Arjun's gate (7:35 PM)", False),
        ((19, 30), "gate", "Sai Hostel (Boys) gate", "5 min late for Arjun's gate (7:30 PM)", True),
        ((19, 50), "class", "8:00 PM class", "15 min before Arjun's 8:00 PM class deadline (7:50 PM)", False),
        ((19, 20), "custom", "Own time", "15 min late for Arjun's own deadline (7:20 PM)", True),
    ],
)
def test_deadline_note_wording(due, kind, label, note, late):
    placed = datetime(2026, 12, 18, 19, 0)
    need_by = placed.replace(hour=due[0], minute=due[1])
    assert delivery_sim.deadline_note(placed, 15, 35, need_by, kind, label, "Arjun's") == (note, late)
