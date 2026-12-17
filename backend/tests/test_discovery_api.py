"""API tests for routes/discovery.py (uses the `client` fixture from conftest.py)."""
from app.services.campus import get_campus

CENTRE = get_campus().centre
NEAR = {"lat": CENTRE.lat, "lng": CENTRE.lng}


def test_campus_endpoint_lists_spots_and_class_slots(client):
    body = client.get("/api/campus").json()
    assert len(body["spots"]) >= 4
    assert "09:00" in body["class_slots"]


def test_restaurant_list_has_distance_eta_and_open_status(client):
    response = client.get("/api/restaurants", params=NEAR)
    assert response.status_code == 200
    cards = response.json()
    assert len(cards) == 15
    for card in cards:
        assert card["eta_low"] <= card["eta_minutes"] <= card["eta_high"]
        assert card["eta_label"] == f"{card['eta_low']}–{card['eta_high']} min"
        assert isinstance(card["is_open"], bool)


def test_far_away_location_gets_no_restaurants(client):
    cards = client.get("/api/restaurants", params={"lat": CENTRE.lat + 1, "lng": CENTRE.lng}).json()
    assert cards == []  # ~111 km away: outside the mock delivery radius


def test_bad_coordinates_are_rejected(client):
    assert client.get("/api/restaurants", params={"lat": 200, "lng": 0}).status_code == 422


def test_menu_sections_come_in_order_and_are_never_empty(client):
    body = client.get("/api/restaurants/r-dosa-dynamics", params=NEAR).json()
    names = [section["name"] for section in body["sections"]]
    assert names[0] == "Recommended"
    assert names == ["Recommended"] + [n for n in ["Starters", "Mains", "Combos", "Desserts", "Drinks"] if n in names]
    assert all(section["items"] for section in body["sections"])
    assert body["restaurant"]["name"] == "Dosa Dynamics"


def test_unknown_restaurant_is_a_friendly_404(client):
    response = client.get("/api/restaurants/r-does-not-exist", params=NEAR)
    assert response.status_code == 404
    assert "couldn't find" in response.json()["detail"]


def test_location_resolve_falls_back_when_far_away(client):
    body = client.get("/api/location/resolve", params={"lat": CENTRE.lat + 5, "lng": CENTRE.lng}).json()
    assert body["source"] == "campus_default"
