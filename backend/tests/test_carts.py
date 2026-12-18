"""Group cart tests (routes/carts.py + services/cart_logic.py).

The rules are checked on the SERVER here, by calling the API as different people. The UI only
hides buttons; these tests prove the API refuses even if someone sends the request by hand.

Every test runs at 7:00 PM app time (see `evening`), when Tawa Tales (07:00-23:30) is open.
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlmodel import Session, select

from app.db import engine
from app.models import CartMember
from app.services import clock
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
WHERE = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
TAWA = "r-tawa-tales"  # mock data: open 07:00-23:30
MOMO = "r-momo-lab"  # open 12:00-23:00
EARLY_BIRD = "r-early-bird"  # open 06:30-12:00 (closed in the evening)
# The hostel whose gate closes first (read from campus.json, so editing it is safe).
EARLIEST_GATE = min((s for s in get_campus().spots if s.gate_closes), key=lambda s: s.gate_closes)


@pytest.fixture(autouse=True)
def evening(frozen_clock):
    clock.start_demo_clock("19:00")
    return frozen_clock


# --- Helpers ----------------------------------------------------------------------


def by(hhmm: str) -> dict:
    """A custom "need it by" time."""
    return {"need_by": "custom", "by": hhmm}


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def dishes(client, restaurant=TAWA) -> list[str]:
    """Menu item ids of a restaurant (each once; "Recommended" repeats the bestsellers)."""
    sections = client.get(f"/api/restaurants/{restaurant}", params=NEAR).json()["sections"]
    ids = [item["id"] for section in sections for item in section["items"]]
    return list(dict.fromkeys(ids))


def start(client, headers, restaurant=TAWA, **extra) -> dict:
    response = client.post("/api/carts", json={"restaurant_id": restaurant, "mode": "solo", **WHERE, **extra}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def join(client, headers, code, **extra):
    return client.post(f"/api/carts/{code}/join", json=extra, headers=headers)


def add(client, headers, code, dish, quantity=1):
    return client.post(f"/api/carts/{code}/items", json={"menu_item_id": dish, "quantity": quantity}, headers=headers)


def my_item(view: dict, name: str) -> dict:
    """The item `name` (a person) added, from a cart view."""
    return next(item for item in view["items"] if item["added_by_name"] == name)


def user_id(client, headers) -> int:
    return client.get("/api/me", headers=headers).json()["id"]


def set_pay_status(client, headers, status: str) -> None:
    """Sets a pay status straight in the database (the paid/received routes are tested in test_pay.py)."""
    with Session(engine) as session:
        member = session.exec(select(CartMember).where(CartMember.user_id == user_id(client, headers))).first()
        member.pay_status = status
        session.add(member)
        session.commit()


@pytest.fixture
def squad(client, login):
    """Riya hosts a Tawa Tales cart and Arjun has joined it. Kabir is logged in but not in it."""
    people = SimpleNamespace(riya=login("riya"), arjun=login("arjun"), kabir=login("kabir"))
    people.code = start(client, people.riya, **by("22:00"))["code"]
    assert join(client, people.arjun, people.code, **by("22:00")).status_code == 200
    people.dish = dishes(client)
    return people


# --- Starting and joining ---------------------------------------------------------


def test_a_solo_cart_becomes_a_group_when_a_friend_joins(client, login):
    riya, arjun = login("riya"), login("arjun")
    cart = start(client, riya, **by("21:00"))
    assert cart["mode"] == "solo" and cart["me"]["is_host"]

    preview = client.get(f"/api/carts/{cart['code'].lower()}/preview", headers=arjun).json()  # codes ignore case
    assert preview["host_name"] == "Riya" and preview["joinable"]

    view = join(client, arjun, cart["code"].lower(), **by("22:00")).json()
    assert view["mode"] == "group"
    assert [m["name"] for m in view["members"]] == ["Riya", "Arjun"]
    assert client.get("/api/carts/mine", headers=arjun).json()["cart"]["code"] == cart["code"]


def test_unknown_code_and_outsiders_are_refused(client, squad):
    assert error_code(client.get("/api/carts/NOPE99/preview", headers=squad.kabir)) == "cart_not_found"
    assert error_code(client.get(f"/api/carts/{squad.code}", headers=squad.kabir)) == "not_member"
    assert error_code(add(client, squad.kabir, squad.code, squad.dish[0])) == "not_member"


def test_adding_the_same_dish_again_adds_one_more(client, squad):
    add(client, squad.arjun, squad.code, squad.dish[0])
    view = add(client, squad.arjun, squad.code, squad.dish[0], quantity=2).json()
    assert len(view["items"]) == 1
    assert view["items"][0]["quantity"] == 3


# --- Permissions: only the host locks, unlocks, cancels and orders ----------------


def test_only_the_host_can_lock_unlock_cancel_and_order(client, squad):
    assert error_code(client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya)) == "empty_cart"
    add(client, squad.arjun, squad.code, squad.dish[0])

    assert error_code(client.post(f"/api/carts/{squad.code}/lock", headers=squad.arjun)) == "not_host"
    assert client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya).json()["status"] == "locked"

    assert error_code(client.post(f"/api/carts/{squad.code}/unlock", headers=squad.arjun)) == "not_host"
    assert error_code(client.post(f"/api/carts/{squad.code}/order", headers=squad.arjun)) == "not_host"
    assert error_code(client.post(f"/api/carts/{squad.code}/cancel", headers=squad.arjun)) == "not_host"

    # The host may order (here "anyway": Arjun hasn't paid; test_pay.py covers that), but only
    # from the final confirm screen, which sends host_confirmed (placing: tests/test_orders.py).
    order = client.post(f"/api/carts/{squad.code}/order", json={"place_anyway": True}, headers=squad.riya)
    assert error_code(order) == "not_confirmed"

    assert client.post(f"/api/carts/{squad.code}/unlock", headers=squad.riya).json()["status"] == "open"
    assert client.post(f"/api/carts/{squad.code}/cancel", headers=squad.riya).status_code == 200
    assert client.get("/api/carts/mine", headers=squad.arjun).json()["cart"] is None


def test_ordering_needs_a_locked_cart(client, squad):
    add(client, squad.riya, squad.code, squad.dish[0])
    assert error_code(client.post(f"/api/carts/{squad.code}/order", headers=squad.riya)) == "cart_not_locked"


def test_the_view_tells_each_person_what_they_may_do(client, squad):
    host = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()["me"]
    member = client.get(f"/api/carts/{squad.code}", headers=squad.arjun).json()["me"]
    assert host["is_host"] and host["can_cancel"] and not host["can_leave"]
    assert not member["is_host"] and member["can_leave"] and not member["can_lock"]


# --- Permissions: everyone changes only their OWN items -------------------------


def test_everyone_host_included_changes_only_their_own_items(client, squad):
    add(client, squad.riya, squad.code, squad.dish[0])
    view = add(client, squad.arjun, squad.code, squad.dish[1]).json()
    riyas, arjuns = my_item(view, "Riya")["id"], my_item(view, "Arjun")["id"]

    for headers, item_id in [(squad.riya, arjuns), (squad.arjun, riyas)]:
        changed = client.patch(f"/api/carts/{squad.code}/items/{item_id}", json={"quantity": 5}, headers=headers)
        assert error_code(changed) == "not_your_item"
        deleted = client.delete(f"/api/carts/{squad.code}/items/{item_id}", headers=headers)
        assert error_code(deleted) == "not_your_item"

    changed = client.patch(f"/api/carts/{squad.code}/items/{arjuns}", json={"quantity": 3}, headers=squad.arjun)
    assert my_item(changed.json(), "Arjun")["quantity"] == 3
    after = client.delete(f"/api/carts/{squad.code}/items/{arjuns}", headers=squad.arjun).json()
    assert [item["added_by_name"] for item in after["items"]] == ["Riya"]


def test_nothing_changes_on_a_locked_cart(client, squad):
    view = add(client, squad.arjun, squad.code, squad.dish[0]).json()
    item_id = my_item(view, "Arjun")["id"]
    client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya)

    item_url = f"/api/carts/{squad.code}/items/{item_id}"
    attempts = [
        add(client, squad.arjun, squad.code, squad.dish[1]),
        client.patch(item_url, json={"quantity": 2}, headers=squad.arjun),
        client.patch(item_url, json={"is_shared": True}, headers=squad.arjun),
        client.delete(item_url, headers=squad.arjun),
        client.patch(f"/api/carts/{squad.code}/me", json=by("23:00"), headers=squad.arjun),
        client.post(f"/api/carts/{squad.code}/leave", headers=squad.arjun),
        join(client, squad.kabir, squad.code),
    ]
    for response in attempts:
        assert response.status_code == 409, response.text
        assert error_code(response) == "cart_locked"

    view = client.get(f"/api/carts/{squad.code}", headers=squad.arjun).json()
    assert not view["me"]["can_edit_items"] and not view["me"]["can_leave"]
    assert "locked" in view["me"]["leave_blocked_reason"]


# --- Leaving ----------------------------------------------------------------------


def test_leaving_removes_my_items_and_takes_me_out_of_every_split(client, squad):
    join(client, squad.kabir, squad.code)
    view = add(client, squad.riya, squad.code, squad.dish[0]).json()
    shared_id = my_item(view, "Riya")["id"]
    view = client.patch(f"/api/carts/{squad.code}/items/{shared_id}", json={"is_shared": True}, headers=squad.riya).json()
    assert my_item(view, "Riya")["shared_with_names"] == ["Riya", "Arjun", "Kabir"]  # no list = the whole squad
    add(client, squad.arjun, squad.code, squad.dish[1])

    assert client.post(f"/api/carts/{squad.code}/leave", headers=squad.arjun).status_code == 200

    view = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()
    assert [m["name"] for m in view["members"]] == ["Riya", "Kabir"]
    assert [item["added_by_name"] for item in view["items"]] == ["Riya"]  # Arjun's item went with him
    assert my_item(view, "Riya")["shared_with_names"] == ["Riya", "Kabir"]  # and he's out of the split
    assert client.get("/api/carts/mine", headers=squad.arjun).json()["cart"] is None


def test_leaving_is_blocked_once_i_have_marked_paid(client, squad):
    set_pay_status(client, squad.arjun, "marked_paid")
    response = client.post(f"/api/carts/{squad.code}/leave", headers=squad.arjun)
    assert response.status_code == 409
    assert error_code(response) == "already_paid"
    assert not client.get(f"/api/carts/{squad.code}", headers=squad.arjun).json()["me"]["can_leave"]


def test_the_host_cannot_leave_but_can_cancel(client, squad):
    assert error_code(client.post(f"/api/carts/{squad.code}/leave", headers=squad.riya)) == "host_cannot_leave"


# --- Shared items -----------------------------------------------------------------


def test_only_the_adder_shares_an_item_and_always_pays_a_part(client, squad):
    join(client, squad.kabir, squad.code)
    view = add(client, squad.riya, squad.code, squad.dish[0]).json()
    item_url = f"/api/carts/{squad.code}/items/{my_item(view, 'Riya')['id']}"
    kabir_id = user_id(client, squad.kabir)

    assert error_code(client.patch(item_url, json={"is_shared": True}, headers=squad.arjun)) == "not_your_item"

    # Riya splits it with Kabir only, without ticking herself: she's added anyway.
    view = client.patch(item_url, json={"is_shared": True, "shared_with": [kabir_id]}, headers=squad.riya).json()
    assert my_item(view, "Riya")["shared_with_names"] == ["Riya", "Kabir"]

    outsider = client.patch(item_url, json={"shared_with": [kabir_id, 99999]}, headers=squad.riya)
    assert outsider.status_code == 422
    assert error_code(outsider) == "not_a_member"

    view = client.patch(item_url, json={"is_shared": False}, headers=squad.riya).json()
    assert not my_item(view, "Riya")["is_shared"]
    assert my_item(view, "Riya")["shared_with"] == []


# --- Already in another cart ------------------------------------------------------


def test_joining_while_hosting_another_cart_asks_first_then_discards_it(client, squad):
    old = start(client, squad.kabir, restaurant=MOMO)["code"]
    add(client, squad.kabir, old, dishes(client, MOMO)[0])

    asked = join(client, squad.kabir, squad.code)
    assert asked.status_code == 409
    detail = asked.json()["detail"]
    assert detail["code"] == "already_in_cart"
    assert detail["message"] == "You already have a cart from The Momo Lab."
    assert detail["current"]["is_host"] and detail["current"]["can_switch"]

    assert join(client, squad.kabir, squad.code, replace_current=True).status_code == 200
    assert client.get(f"/api/carts/{old}", headers=squad.kabir).json()["status"] == "cancelled"
    assert client.get("/api/carts/mine", headers=squad.kabir).json()["cart"]["code"] == squad.code


def test_joining_while_a_member_elsewhere_leaves_that_squad(client, squad):
    other = start(client, squad.kabir, restaurant=MOMO)["code"]
    # Arjun is in Riya's squad; he switches to Kabir's.
    assert error_code(join(client, squad.arjun, other)) == "already_in_cart"
    assert join(client, squad.arjun, other, replace_current=True).status_code == 200
    names = [m["name"] for m in client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()["members"]]
    assert names == ["Riya"]


def test_switching_is_blocked_when_leaving_is(client, squad):
    other = start(client, squad.kabir, restaurant=MOMO)["code"]
    set_pay_status(client, squad.arjun, "marked_paid")

    asked = join(client, squad.arjun, other).json()["detail"]
    assert not asked["current"]["can_switch"]
    assert "paid" in asked["current"]["blocked_reason"]

    forced = join(client, squad.arjun, other, replace_current=True)
    assert forced.status_code == 409
    assert error_code(forced) == "cannot_switch"
    assert client.get("/api/carts/mine", headers=squad.arjun).json()["cart"]["code"] == squad.code


def test_starting_a_new_cart_asks_too(client, squad):
    response = client.post("/api/carts", json={"restaurant_id": MOMO, "mode": "solo", **WHERE}, headers=squad.riya)
    assert error_code(response) == "already_in_cart"
    assert response.json()["detail"]["current"]["other_members"] == 1  # the dialog can warn Arjun is in it


def test_a_bad_deadline_is_refused_before_anything_is_discarded(client, squad):
    other = start(client, squad.kabir, restaurant=MOMO)["code"]
    response = join(client, squad.arjun, other, need_by="custom", by="soon", replace_current=True)
    assert error_code(response) == "bad_deadline"
    assert client.get("/api/carts/mine", headers=squad.arjun).json()["cart"]["code"] == squad.code


# --- The group deadline -----------------------------------------------------------


def test_group_deadline_is_the_earliest_and_says_whose_it_is(client, squad):
    view = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()
    assert view["group_deadline"]["name"] == "Riya"  # both 10 PM: a tie goes to the host

    join(client, squad.kabir, squad.code, **by("21:00"))
    view = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()
    assert view["group_deadline"]["name"] == "Kabir"
    assert view["group_deadline"]["deadline"]["due_label"] == "9:00 PM"

    # Kabir changes his time: the group deadline moves for everyone at their next poll.
    client.patch(f"/api/carts/{squad.code}/me", json=by("23:00"), headers=squad.kabir)
    view = client.get(f"/api/carts/{squad.code}", headers=squad.arjun).json()
    assert view["group_deadline"]["name"] == "Riya"

    # Kabir picks 8 PM, then leaves: the deadline goes back to the next earliest.
    client.patch(f"/api/carts/{squad.code}/me", json=by("20:00"), headers=squad.kabir)
    assert client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()["group_deadline"]["name"] == "Kabir"
    client.post(f"/api/carts/{squad.code}/leave", headers=squad.kabir)
    assert client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()["group_deadline"]["name"] == "Riya"


def test_a_red_badge_warns_everyone_naming_whose_deadline_but_adding_still_works(client, squad):
    join(client, squad.kabir, squad.code, **by("19:05"))  # 5 minutes away: no restaurant can make it

    for headers, whose in [(squad.riya, "Kabir's deadline"), (squad.arjun, "Kabir's deadline"), (squad.kabir, "your deadline")]:
        view = client.get(f"/api/carts/{squad.code}", headers=headers).json()
        assert view["restaurant"]["badge"] == "late"
        assert whose in view["warning"]
        assert "(Own time, 7:05 PM)" in view["warning"]

    assert add(client, squad.arjun, squad.code, squad.dish[0]).status_code == 201  # warn, don't block
    assert client.post(f"/api/carts/{squad.code}/lock", headers=squad.riya).status_code == 200


def test_a_hostel_gate_that_has_closed_is_named_in_the_warning(client, squad):
    hour, minute = clock.parse_hhmm(EARLIEST_GATE.gate_closes)
    five_past = (datetime(2026, 1, 1, hour, minute) + timedelta(minutes=5)).strftime("%H:%M")
    clock.start_demo_clock(five_past)  # Kabir's hostel gate closed 5 minutes ago
    join(client, squad.kabir, squad.code, need_by="gate", gate_spot=EARLIEST_GATE.id)

    view = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()
    assert view["group_deadline"]["name"] == "Kabir"
    assert view["warning"].startswith(f"Kabir's deadline ({EARLIEST_GATE.name} gate,")
    assert "has passed" in view["warning"]


def test_no_deadline_means_not_counted(client, squad):
    join(client, squad.kabir, squad.code)  # no need_by at all
    view = client.get(f"/api/carts/{squad.code}", headers=squad.riya).json()
    assert view["group_deadline"]["name"] == "Riya"
    kabir = next(m for m in view["members"] if m["name"] == "Kabir")
    assert kabir["deadline"] is None


# --- A closed restaurant blocks locking and ordering ----------------------------


def test_a_closed_restaurant_still_takes_items_but_cannot_be_locked(client, login):
    riya = login("riya")
    code = start(client, riya, restaurant=EARLY_BIRD)["code"]  # 7 PM: Early Bird closed at noon
    view = add(client, riya, code, dishes(client, EARLY_BIRD)[0]).json()
    assert "closed now" in view["warning"]
    assert not view["me"]["can_lock"]

    response = client.post(f"/api/carts/{code}/lock", headers=riya)
    assert response.status_code == 409
    assert error_code(response) == "restaurant_closed"


def test_ordering_is_blocked_if_the_restaurant_closed_after_locking(client, login):
    riya = login("riya")
    clock.start_demo_clock("11:00")  # Early Bird is open
    code = start(client, riya, restaurant=EARLY_BIRD)["code"]
    add(client, riya, code, dishes(client, EARLY_BIRD)[0])
    assert client.post(f"/api/carts/{code}/lock", headers=riya).status_code == 200

    clock.start_demo_clock("12:30")  # ...and now it has closed
    response = client.post(f"/api/carts/{code}/order", headers=riya)
    assert error_code(response) == "restaurant_closed"
    view = client.get(f"/api/carts/{code}", headers=riya).json()
    assert not view["me"]["can_order"]
    assert "closed now" in view["me"]["order_blocked_reason"]
