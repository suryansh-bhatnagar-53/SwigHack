"""Bill + manual pay tests (Phase 5): the bill in the cart view, freezing it on lock,
"I've paid" / "Received", the order check, the UPI format, and the squad deadline on
the home/restaurant badges. The split maths itself is tested in test_bill_split.py.

Every test runs at 7:00 PM app time, when Tawa Tales (07:00-23:30) is open.
"""
from types import SimpleNamespace

import pytest

from app.services import clock
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
WHERE = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
TAWA = "r-tawa-tales"


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock


# --- Helpers ----------------------------------------------------------------------


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def dishes(client) -> list[str]:
    sections = client.get(f"/api/restaurants/{TAWA}", params=NEAR).json()["sections"]
    return list(dict.fromkeys(item["id"] for section in sections for item in section["items"]))


def start(client, headers, hhmm="22:00") -> str:
    body = {"restaurant_id": TAWA, "mode": "solo", "need_by": "custom", "by": hhmm, **WHERE}
    response = client.post("/api/carts", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["code"]


def join(client, headers, code, hhmm="22:00"):
    response = client.post(f"/api/carts/{code}/join", json={"need_by": "custom", "by": hhmm}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def add(client, headers, code, dish) -> dict:
    response = client.post(f"/api/carts/{code}/items", json={"menu_item_id": dish, "quantity": 1}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def view(client, headers, code) -> dict:
    return client.get(f"/api/carts/{code}", headers=headers).json()


def share(bill: dict, name: str) -> dict:
    return next(s for s in bill["shares"] if s["name"] == name)


def user_id(client, headers) -> int:
    return client.get("/api/me", headers=headers).json()["id"]


def post(client, headers, path, **body):
    return client.post(path, json=body or None, headers=headers)


@pytest.fixture
def squad(client, login):
    """Riya hosts a Tawa Tales cart; Arjun and Kabir have joined. Nobody has added anything yet."""
    people = SimpleNamespace(riya=login("riya"), arjun=login("arjun"), kabir=login("kabir"))
    people.code = start(client, people.riya)
    join(client, people.arjun, people.code)
    join(client, people.kabir, people.code)
    people.dish = dishes(client)
    people.url = f"/api/carts/{people.code}"
    return people


def check_bill_adds_up(bill: dict) -> None:
    item_total = next(line["paise"] for line in bill["lines"] if line["label"] == "Item total")
    gst = next(line["paise"] for line in bill["lines"] if line["label"].startswith("GST"))
    assert sum(line["paise"] for line in bill["lines"]) == bill["total"] * 100  # the lines add up
    assert gst * 100 == item_total * 5  # GST is exactly 5% of the food, to the paisa
    assert sum(s["pays"] for s in bill["shares"]) == bill["total"]  # the shares add up
    for s in bill["shares"]:  # each person's row adds up too
        assert s["food_paise"] + s["extras_paise"] + s["rounding_paise"] == s["pays"] * 100


# --- The bill in the cart view ----------------------------------------------------


def test_the_bill_is_a_live_estimate_until_the_host_locks(client, squad):
    assert view(client, squad.riya, squad.code)["bill"] is None  # empty cart: no bill yet

    add(client, squad.riya, squad.code, squad.dish[0])
    bill = add(client, squad.arjun, squad.code, squad.dish[1])["bill"]
    assert bill["frozen"] is False and bill["version"] == 0
    assert [line["label"] for line in bill["lines"]][:4] == ["Item total", "Delivery fee", "Platform fee", "GST (5% on food)"]
    check_bill_adds_up(bill)

    locked = post(client, squad.riya, f"{squad.url}/lock").json()
    assert locked["bill"]["frozen"] is True and locked["bill"]["version"] == 1
    assert locked["bill"]["total"] == bill["total"]
    check_bill_adds_up(locked["bill"])


def test_a_member_who_added_nothing_pays_nothing(client, squad):
    add(client, squad.riya, squad.code, squad.dish[0])
    add(client, squad.arjun, squad.code, squad.dish[1])
    post(client, squad.riya, f"{squad.url}/lock")

    kabir_view = view(client, squad.kabir, squad.code)
    kabir = share(kabir_view["bill"], "Kabir")
    assert kabir["pays"] == 0 and kabir["settled"]
    assert not kabir_view["me"]["can_mark_paid"]
    assert error_code(post(client, squad.kabir, f"{squad.url}/paid")) == "nothing_to_pay"


def test_a_member_leaving_before_lock_is_split_out_of_the_bill(client, squad):
    arjun_id, kabir_id = user_id(client, squad.arjun), user_id(client, squad.kabir)
    item = add(client, squad.riya, squad.code, squad.dish[0])["items"][0]
    shared = client.patch(
        f"{squad.url}/items/{item['id']}", json={"is_shared": True, "shared_with": [arjun_id, kabir_id]}, headers=squad.riya
    ).json()
    three_way = shared["bill"]
    assert share(three_way, "Kabir")["food_paise"] == round(item["price"] * 100 / 3)

    assert post(client, squad.kabir, f"{squad.url}/leave").status_code == 200
    two_way = view(client, squad.riya, squad.code)["bill"]
    assert [s["name"] for s in two_way["shares"]] == ["Riya", "Arjun"]
    assert share(two_way, "Arjun")["food_paise"] == item["price"] * 50  # half the dish, in paise
    assert two_way["total"] == three_way["total"]  # same food, so the same bill, now split two ways
    check_bill_adds_up(two_way)


# --- "I've paid" and "Received" --------------------------------------------------


def test_ive_paid_needs_a_locked_cart_and_a_share(client, squad):
    add(client, squad.arjun, squad.code, squad.dish[0])
    assert error_code(post(client, squad.arjun, f"{squad.url}/paid")) == "bill_not_final"  # still open
    assert not view(client, squad.arjun, squad.code)["me"]["can_mark_paid"]

    post(client, squad.riya, f"{squad.url}/lock")
    assert view(client, squad.arjun, squad.code)["me"]["can_mark_paid"]
    assert error_code(post(client, squad.riya, f"{squad.url}/paid")) == "host_does_not_pay"

    paid = post(client, squad.arjun, f"{squad.url}/paid").json()
    arjun = share(paid["bill"], "Arjun")
    assert arjun["pay_status"] == "marked_paid" and arjun["marked_share"] == arjun["pays"]
    assert not arjun["settled"]  # still waiting for the host's "Received"
    assert not paid["me"]["can_mark_paid"]
    assert post(client, squad.arjun, f"{squad.url}/paid").status_code == 200  # tapping twice is harmless


def test_only_the_host_ticks_received_and_can_undo_it(client, squad):
    arjun_id, riya_id = user_id(client, squad.arjun), user_id(client, squad.riya)
    add(client, squad.arjun, squad.code, squad.dish[0])
    received = f"{squad.url}/members/{arjun_id}/received"
    assert error_code(post(client, squad.riya, received, received=True)) == "bill_not_final"  # still open

    post(client, squad.riya, f"{squad.url}/lock")
    assert error_code(post(client, squad.arjun, received, received=True)) == "not_host"
    assert error_code(post(client, squad.riya, f"{squad.url}/members/{riya_id}/received", received=True)) == "host_does_not_pay"
    assert error_code(post(client, squad.riya, f"{squad.url}/members/9999/received", received=True)) == "not_member"

    # The host can tick it even before Arjun taps "I've paid" (he paid in cash, say).
    arjun = share(post(client, squad.riya, received, received=True).json()["bill"], "Arjun")
    assert arjun["pay_status"] == "received" and arjun["settled"]

    arjun = share(post(client, squad.riya, received, received=False).json()["bill"], "Arjun")  # Undo
    assert arjun["pay_status"] == "pending" and arjun["marked_share"] is None and not arjun["settled"]


# --- Placing the order needs everyone's money (or "Place anyway") ------------------


def test_ordering_waits_for_everyones_money_unless_placed_anyway(client, squad):
    arjun_id = user_id(client, squad.arjun)
    add(client, squad.riya, squad.code, squad.dish[0])
    add(client, squad.arjun, squad.code, squad.dish[1])
    locked = post(client, squad.riya, f"{squad.url}/lock").json()
    arjun_pays = share(locked["bill"], "Arjun")["pays"]

    rights = locked["me"]
    assert not rights["can_order"] and rights["can_order_anyway"]
    assert f"Arjun (₹{arjun_pays})" in rights["order_blocked_reason"]
    assert "Kabir" not in rights["order_blocked_reason"]  # ₹0 share: nothing to collect
    assert error_code(post(client, squad.riya, f"{squad.url}/order")) == "not_everyone_paid"
    assert error_code(post(client, squad.arjun, f"{squad.url}/order", place_anyway=True)) == "not_host"
    # "Anyway" gets past the money check; the last step is the host's final confirm screen.
    assert error_code(post(client, squad.riya, f"{squad.url}/order", place_anyway=True)) == "not_confirmed"

    done = post(client, squad.riya, f"{squad.url}/members/{arjun_id}/received", received=True).json()
    assert done["bill"]["everyone_settled"] and done["me"]["can_order"] and not done["me"]["can_order_anyway"]
    placed = post(client, squad.riya, f"{squad.url}/order", host_confirmed=True)
    assert placed.status_code == 201 and placed.json()["total"] == locked["bill"]["total"]


# --- Freezing: unlock -> change -> lock again ---------------------------------------


def test_relocking_without_changes_keeps_the_bill_and_the_marks(client, squad):
    add(client, squad.arjun, squad.code, squad.dish[0])
    post(client, squad.riya, f"{squad.url}/lock")
    post(client, squad.arjun, f"{squad.url}/paid")

    post(client, squad.riya, f"{squad.url}/unlock")
    relocked = post(client, squad.riya, f"{squad.url}/lock").json()
    assert relocked["bill"]["version"] == 1
    assert share(relocked["bill"], "Arjun")["pay_status"] == "marked_paid"
    assert view(client, squad.arjun, squad.code)["pay_notice"] is None


def test_a_changed_share_resets_only_that_persons_mark_with_a_notice(client, squad):
    arjun_id, kabir_id = user_id(client, squad.arjun), user_id(client, squad.kabir)
    riya_item = add(client, squad.riya, squad.code, squad.dish[0])["items"][0]
    add(client, squad.arjun, squad.code, squad.dish[1])
    add(client, squad.kabir, squad.code, squad.dish[2])
    first = post(client, squad.riya, f"{squad.url}/lock").json()["bill"]
    post(client, squad.arjun, f"{squad.url}/paid")
    post(client, squad.riya, f"{squad.url}/members/{kabir_id}/received", received=True)

    post(client, squad.riya, f"{squad.url}/unlock")
    assert "unlocked the cart" in view(client, squad.arjun, squad.code)["pay_notice"]
    assert "already paid you" in view(client, squad.riya, squad.code)["pay_notice"]

    # Riya now shares her dish with Arjun. The item total is the same, so Kabir's share is
    # unchanged; Arjun's goes up.
    client.patch(f"{squad.url}/items/{riya_item['id']}", json={"is_shared": True, "shared_with": [arjun_id]}, headers=squad.riya)
    second = post(client, squad.riya, f"{squad.url}/lock").json()["bill"]
    assert second["version"] == 2 and second["total"] == first["total"]
    check_bill_adds_up(second)

    old_arjun, new_arjun = share(first, "Arjun")["pays"], share(second, "Arjun")["pays"]
    assert new_arjun > old_arjun
    assert share(second, "Arjun")["pay_status"] == "pending"  # share changed: mark reset...
    assert share(second, "Arjun")["marked_share"] == old_arjun  # ...but we remember what he paid
    assert share(second, "Kabir")["pays"] == share(first, "Kabir")["pays"]
    assert share(second, "Kabir")["pay_status"] == "received"  # unchanged share: mark kept

    arjun_view = view(client, squad.arjun, squad.code)
    assert f"pay ₹{new_arjun - old_arjun} more to Riya" in arjun_view["pay_notice"]
    assert arjun_view["me"]["can_mark_paid"]
    assert view(client, squad.kabir, squad.code)["pay_notice"] is None

    # Arjun pays the difference and taps "I've paid" again: the notice goes away.
    again = post(client, squad.arjun, f"{squad.url}/paid").json()
    assert share(again["bill"], "Arjun")["marked_share"] == new_arjun and again["pay_notice"] is None


def test_someone_who_paid_before_a_change_still_blocks_leaving_and_cancelling(client, squad):
    """Arjun's mark was reset by a bill change, but Riya still has his money."""
    arjun_id = user_id(client, squad.arjun)
    riya_item = add(client, squad.riya, squad.code, squad.dish[0])["items"][0]
    add(client, squad.arjun, squad.code, squad.dish[1])
    post(client, squad.riya, f"{squad.url}/lock")
    post(client, squad.arjun, f"{squad.url}/paid")
    post(client, squad.riya, f"{squad.url}/unlock")
    client.patch(f"{squad.url}/items/{riya_item['id']}", json={"is_shared": True, "shared_with": [arjun_id]}, headers=squad.riya)
    post(client, squad.riya, f"{squad.url}/lock")
    assert share(view(client, squad.riya, squad.code)["bill"], "Arjun")["pay_status"] == "pending"

    post(client, squad.riya, f"{squad.url}/unlock")
    assert error_code(post(client, squad.arjun, f"{squad.url}/leave")) == "already_paid"
    assert error_code(post(client, squad.riya, f"{squad.url}/cancel")) == "already_paid"
    assert not view(client, squad.riya, squad.code)["me"]["can_cancel"]


# --- The host's UPI ID ---------------------------------------------------------------


def test_upi_id_shape_is_checked_and_shown_to_the_squad(client, squad):
    assert error_code(client.patch("/api/me", json={"upi_id": "not-a-upi"}, headers=squad.riya)) == "bad_upi"
    assert error_code(client.patch("/api/me", json={"upi_id": "riya@"}, headers=squad.riya)) == "bad_upi"
    assert client.patch("/api/me", json={"upi_id": " riya@okaxis "}, headers=squad.riya).json()["upi_id"] == "riya@okaxis"
    assert view(client, squad.arjun, squad.code)["host_upi_id"] == "riya@okaxis"

    assert client.patch("/api/me", json={"upi_id": ""}, headers=squad.riya).json()["upi_id"] is None  # empty clears it
    assert view(client, squad.arjun, squad.code)["host_upi_id"] is None


# --- Squad deadline on the home and restaurant badges ---------------------------------


def test_badges_race_the_squads_earliest_deadline(client, login):
    riya, arjun, kabir = login("riya"), login("arjun"), login("kabir")
    code = start(client, riya, "22:00")
    params = {**NEAR, "need_by": "custom", "by": "22:00", "squad": code}

    # Alone in the cart: no squad yet, so my own deadline.
    assert client.get("/api/restaurants", params=params, headers=riya).json()["squad_deadline"] is None

    join(client, arjun, code, "21:00")  # Arjun needs it earlier
    for path in ("/api/restaurants", f"/api/restaurants/{TAWA}"):
        data = client.get(path, params=params, headers=riya).json()
        assert data["squad_deadline"] == {"name": "Arjun", "is_me": False}
        assert data["deadline"]["due_label"] == "9:00 PM"

    mine = client.get("/api/restaurants", params=params, headers=arjun).json()["squad_deadline"]
    assert mine == {"name": "Arjun", "is_me": True}

    # Not in the squad, not logged in, or no squad code: quietly my own deadline.
    for headers in (kabir, {}):
        data = client.get("/api/restaurants", params=params, headers=headers).json()
        assert data["squad_deadline"] is None and data["deadline"]["due_label"] == "10:00 PM"
    no_code = {key: value for key, value in params.items() if key != "squad"}
    assert client.get("/api/restaurants", params=no_code, headers=riya).json()["squad_deadline"] is None
