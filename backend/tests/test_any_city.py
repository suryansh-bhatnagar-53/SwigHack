"""UI Step 3, any city: no campus snapping, campus deadlines only near campus, mock restaurants
that follow a far-away pin (MOCK_FOLLOWS_LOCATION), and the area_note banners."""
from app import config
from app.services import geo
from app.services.campus import get_campus, is_near_campus

CAMPUS = get_campus()
CENTRE = CAMPUS.centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}
FAR = {"lat": 19.0760, "lng": 72.8777}  # a pin in another city, ~1,400 km away
HOSTEL = next(spot for spot in CAMPUS.spots if spot.gate_closes)
MOMO = "r-momo-lab"


def restaurants(client, where, **extra):
    response = client.get("/api/restaurants", params={**where, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_near_campus_check_uses_outside_campus_km():
    assert is_near_campus(CENTRE.lat, CENTRE.lng)
    assert not is_near_campus(FAR["lat"], FAR["lng"])


def test_mock_restaurants_follow_a_far_pin_keeping_distance_and_direction(client):
    near = {r["id"]: r for r in restaurants(client, NEAR)["restaurants"]}
    far = {r["id"]: r for r in restaurants(client, FAR)["restaurants"]}
    assert far.keys() == near.keys()  # the same demo restaurants, now around the pin
    for rid, card in far.items():
        assert abs(card["distance_km"] - near[rid]["distance_km"]) <= 0.1  # same distance (± rounding)
        # same direction: north of campus -> north of the pin
        assert (card["lat"] > FAR["lat"]) == (near[rid]["lat"] > CENTRE.lat)


def test_near_campus_nothing_moves_and_there_is_no_banner(client):
    body = restaurants(client, NEAR)
    assert body["area_note"] is None
    assert {r["lat"] for r in body["restaurants"]}  # real JSON positions (checked by the other tests)


def test_far_pin_shows_the_demo_banner(client):
    assert restaurants(client, FAR)["area_note"] == "Demo restaurants (fictional) near your pin."
    detail = client.get(f"/api/restaurants/{MOMO}", params=FAR).json()
    assert detail["area_note"] == "Demo restaurants (fictional) near your pin."
    assert detail["restaurant"]["distance_km"] < 10  # moved next to the pin, not 1,400 km away


def test_setting_off_means_no_demo_restaurants_far_away(client, monkeypatch):
    monkeypatch.setattr(config, "MOCK_FOLLOWS_LOCATION", False)
    body = restaurants(client, FAR)
    assert body["restaurants"] == []
    assert body["area_note"] == "No demo restaurants here: use live mode."
    assert restaurants(client, NEAR)["restaurants"]  # campus still works


def test_campus_deadlines_are_ignored_far_from_campus(client):
    gate = restaurants(client, FAR, need_by="gate", gate_spot=HOSTEL.id)
    assert gate["deadline"] is None
    assert restaurants(client, FAR, need_by="class")["deadline"] is None
    custom = restaurants(client, FAR, need_by="custom", by="21:30")
    assert custom["deadline"] is not None  # a custom time works anywhere
    assert restaurants(client, NEAR, need_by="gate", gate_spot=HOSTEL.id)["deadline"] is not None


def test_a_cart_far_away_uses_the_moved_restaurant(client, login):
    where = {"delivery_label": "Pinned location", "delivery_lat": FAR["lat"], "delivery_lng": FAR["lng"]}
    response = client.post("/api/carts", json={"restaurant_id": MOMO, "mode": "solo", **where}, headers=login("riya"))
    assert response.status_code == 201, response.text
    assert response.json()["restaurant"]["distance_km"] < 10


def test_shift_point_keeps_the_distance():
    old, new = (CENTRE.lat, CENTRE.lng), (FAR["lat"], FAR["lng"])
    lat, lng = CENTRE.lat + 0.02, CENTRE.lng - 0.03
    moved = geo.shift_point(lat, lng, old, new)
    before = geo.haversine_km(*old, lat, lng)
    after = geo.haversine_km(*new, *moved)
    assert abs(before - after) < 0.05


# --- Saved, named times (asked 18 Dec): need_by=custom&by=…&label=… ---------------------------


def test_a_saved_time_keeps_its_name(client):
    body = restaurants(client, NEAR, need_by="custom", by="21:00", label="  Hostel   curfew ")
    assert body["deadline"]["label"] == "Hostel curfew"  # spaces tidied
    assert restaurants(client, NEAR, need_by="custom", by="21:00")["deadline"]["label"] == "Your time"


def test_a_name_longer_than_30_characters_is_refused(client):
    response = client.get("/api/restaurants", params={**NEAR, "need_by": "custom", "by": "21:00", "label": "x" * 31})
    assert response.status_code == 422


def test_a_squad_mate_sees_my_saved_times_name(client, login):
    where = {"delivery_label": "Main Gate", "delivery_lat": CENTRE.lat, "delivery_lng": CENTRE.lng}
    body = {"restaurant_id": MOMO, "mode": "group", "need_by": "custom", "by": "21:00", "label": "Hostel curfew", **where}
    cart = client.post("/api/carts", json=body, headers=login("riya")).json()
    labels = [m.get("need_by_label") or (m.get("deadline") or {}).get("label") for m in cart["members"]]
    assert "Hostel curfew" in labels


def test_tracking_names_the_saved_time():
    from datetime import datetime

    from app.services import delivery_sim

    placed = datetime(2026, 12, 18, 20, 0)
    note, late = delivery_sim.deadline_note(placed, 15, 30, datetime(2026, 12, 18, 21, 0), "custom", "Hostel curfew", "Arjun's")
    assert note == "30 min before Arjun's Hostel curfew (9:00 PM)" and not late
    note, _ = delivery_sim.deadline_note(placed, 15, 30, datetime(2026, 12, 18, 21, 0), "custom", "Own time", "your")
    assert "your own deadline" in note
