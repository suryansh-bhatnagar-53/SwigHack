"""The squad's delivery spot (Phase 7, Step A): the host may move it in the lobby or on the open
cart; a mixed-hostel squad gets a gentle "Deliver to Main Gate?" hint; everyone keeps their own
deadline; badges, "Use this" and the order follow the spot. No network (mock mode, no AI key).
"""
from types import SimpleNamespace

import pytest

from app import config
from app.services import clock
from app.services.campus import find_spot, get_campus

CENTRE = get_campus().centre
MAIN_GATE = find_spot("main-gate")
RIYA_HOSTEL = find_spot("girls-hostel-a")
MOMO = "r-momo-lab"
FAR_AWAY = {"delivery_label": "A friend's flat", "delivery_lat": CENTRE.lat + 0.135, "delivery_lng": CENTRE.lng}  # ~15 km north


def at_spot(spot) -> dict:
    return {"delivery_label": spot.name, "delivery_spot_id": spot.id, "delivery_lat": spot.lat, "delivery_lng": spot.lng}


def gate(spot_id: str) -> dict:
    return {"need_by": "gate", "gate_spot": spot_id}


def error_code(response) -> str:
    return response.json()["detail"]["code"]


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock


@pytest.fixture
def squad(client, login):
    """Riya hosts a lobby at her own hostel; Arjun and Kabir join with their hostel gates."""
    riya, arjun, kabir = login("riya"), login("arjun"), login("kabir")
    started = client.post("/api/carts/lobby", json={**at_spot(RIYA_HOSTEL), **gate("girls-hostel-a")}, headers=riya)
    assert started.status_code == 201, started.text
    code = started.json()["code"]
    assert client.post(f"/api/carts/{code}/join", json=gate("sai-hostel-boys"), headers=arjun).status_code == 200
    assert client.post(f"/api/carts/{code}/join", json=gate("boys-hostel-b"), headers=kabir).status_code == 200
    return SimpleNamespace(code=code, riya=riya, arjun=arjun, kabir=kabir)


def view(client, headers, code) -> dict:
    return client.get(f"/api/carts/{code}", headers=headers).json()


def move(client, squad, where, headers=None):
    return client.patch(f"/api/carts/{squad.code}/delivery", json=where, headers=headers or squad.riya)


def test_mixed_hostels_get_a_main_gate_hint_that_one_tap_accepts(client, squad):
    before = view(client, squad.arjun, squad.code)
    assert before["delivery_label"] == RIYA_HOSTEL.name  # default: the host's spot
    hint = before["delivery_hint"]
    assert hint["spot_id"] == "main-gate" and hint["label"] == MAIN_GATE.name
    assert hint["message"] == "Your squad lives in different hostels. Deliver to Main Gate so everyone can collect?"

    moved = move(client, squad, at_spot(MAIN_GATE))
    assert moved.status_code == 200, moved.text
    after = moved.json()
    assert after["delivery_label"] == "Main Gate" and after["delivery_spot_id"] == "main-gate"
    assert after["delivery_hint"] is None  # already at the shared spot
    assert view(client, squad.kabir, squad.code)["delivery_label"] == "Main Gate"  # everyone sees it


def test_no_hint_when_everyone_lives_where_the_food_goes(client, login):
    riya, arjun = login("riya"), login("arjun")
    hostel = find_spot("sai-hostel-boys")
    code = client.post("/api/carts/lobby", json={**at_spot(hostel), **gate("sai-hostel-boys")}, headers=arjun).json()["code"]
    assert view(client, arjun, code)["delivery_hint"] is None  # a squad of one
    # Riya picks Arjun's gate as her deadline: we now think she lives there too
    assert client.post(f"/api/carts/{code}/join", json=gate("sai-hostel-boys"), headers=riya).status_code == 200
    assert view(client, arjun, code)["delivery_hint"] is None


def test_only_the_host_moves_it_and_never_once_locked(client, squad):
    refused = move(client, squad, at_spot(MAIN_GATE), headers=squad.arjun)
    assert refused.status_code == 403 and error_code(refused) == "not_host"
    assert view(client, squad.arjun, squad.code)["me"]["can_change_delivery"] is False
    assert view(client, squad.riya, squad.code)["me"]["can_change_delivery"] is True

    assert error_code(move(client, squad, {**at_spot(MAIN_GATE), "delivery_spot_id": "no-such-spot"})) == "bad_spot"

    # Make it an open cart with an item, lock it, and try again
    client.post(f"/api/carts/{squad.code}/leave", headers=squad.arjun)
    client.post(f"/api/carts/{squad.code}/leave", headers=squad.kabir)
    client.post(f"/api/carts/{squad.code}/cancel", headers=squad.riya)
    cart = client.post(
        "/api/carts", json={"restaurant_id": MOMO, "mode": "group", **at_spot(RIYA_HOSTEL)}, headers=squad.riya
    ).json()
    client.post(f"/api/carts/{cart['code']}/items", json={"menu_item_id": "m-ml-1", "quantity": 1}, headers=squad.riya)
    locked = client.post(f"/api/carts/{cart['code']}/lock", headers=squad.riya)
    assert locked.status_code == 200, locked.text
    late = client.patch(f"/api/carts/{cart['code']}/delivery", json=at_spot(MAIN_GATE), headers=squad.riya)
    assert late.status_code == 409 and error_code(late) == "cart_locked"
    assert locked.json()["me"]["can_change_delivery"] is False


def test_everyone_keeps_their_own_deadline(client, squad):
    def deadlines():
        return {m["name"]: m["deadline"]["label"] for m in view(client, squad.riya, squad.code)["members"]}

    before = deadlines()
    move(client, squad, at_spot(MAIN_GATE))
    assert deadlines() == before
    owner = view(client, squad.riya, squad.code)["group_deadline"]
    assert owner["name"] == "Arjun"  # 9:00 PM is still the earliest


def test_the_open_cart_badge_follows_the_spot(client, login, monkeypatch):
    monkeypatch.setattr(config, "MOCK_FOLLOWS_LOCATION", False)  # far pins keep the campus restaurants
    riya, arjun = login("riya"), login("arjun")
    code = client.post(
        "/api/carts", json={"restaurant_id": MOMO, "mode": "group", **at_spot(RIYA_HOSTEL), "need_by": "custom", "by": "19:50"},
        headers=riya,
    ).json()["code"]
    client.post(f"/api/carts/{code}/join", json={}, headers=arjun)
    near = view(client, riya, code)["restaurant"]
    assert near["badge"] in ("ok", "tight")

    moved = client.patch(f"/api/carts/{code}/delivery", json=FAR_AWAY, headers=riya)
    assert moved.status_code == 200, moved.text
    far = moved.json()["restaurant"]
    assert far["distance_km"] > near["distance_km"] + 10
    assert far["badge"] == "late"
    assert moved.json()["delivery_label"] == "A friend's flat" and moved.json()["delivery_spot_id"] is None


def test_moving_the_spot_rechecks_the_plan(client, squad, monkeypatch):
    monkeypatch.setattr(config, "MOCK_FOLLOWS_LOCATION", False)
    for headers, diet in ((squad.riya, "veg"), (squad.arjun, "nonveg")):
        body = {"budget": 300, "diet": diet, "cravings": "momos"}
        assert client.patch(f"/api/carts/{squad.code}/prefs", json=body, headers=headers).status_code == 200
    # Arjun needs it within 50 minutes: fine from campus, impossible from 15 km away
    client.patch(f"/api/carts/{squad.code}/me", json={"need_by": "custom", "by": "19:50"}, headers=squad.arjun)
    planned = client.post(f"/api/carts/{squad.code}/plan", headers=squad.riya)
    assert planned.status_code == 200, planned.text
    assert planned.json()["lobby"]["plan"]["options"], "the fallback should find something near campus"

    moved = move(client, squad, FAR_AWAY)
    assert moved.status_code == 200
    shown = moved.json()["lobby"]["plan"]  # C1: the plan is checked again for the new spot at once
    assert shown["options"] == [] and "can't make the squad deadline" in shown["message"]
    stale = client.post(f"/api/carts/{squad.code}/plan/use", json={"option": 0}, headers=squad.riya)
    assert error_code(stale) == "no_such_option"


def test_the_order_goes_to_the_squad_spot(client, squad):
    move(client, squad, at_spot(MAIN_GATE))
    for headers, diet in ((squad.riya, "veg"), (squad.arjun, "nonveg")):
        client.patch(f"/api/carts/{squad.code}/prefs", json={"budget": 400, "diet": diet, "cravings": "momos"}, headers=headers)
    assert client.post(f"/api/carts/{squad.code}/plan", headers=squad.riya).status_code == 200
    used = client.post(f"/api/carts/{squad.code}/plan/use", json={"option": 0}, headers=squad.riya)
    assert used.status_code == 200, used.text
    assert used.json()["delivery_label"] == "Main Gate"
    assert client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya).status_code == 200
    placed = client.post(
        f"/api/carts/{squad.code}/order", json={"host_confirmed": True, "place_anyway": True}, headers=squad.riya
    )
    assert placed.status_code in (200, 201), placed.text
    assert placed.json()["delivery_label"] == "Main Gate"
