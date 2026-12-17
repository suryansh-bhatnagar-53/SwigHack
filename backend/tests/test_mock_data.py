"""Data-quality checks for the mock JSON. A typo in a data file should fail here, not in the demo."""
from app.providers.mock_provider import MockProvider
from app.routes.discovery import MENU_SECTION_ORDER
from app.services.campus import get_campus
from app.services.geo import haversine_km
from app.services.time_filter import minutes_of_day

provider = MockProvider()  # loads and validates both JSON files
restaurants = provider._restaurants
menu_items = provider._menu_items


def test_about_fifteen_restaurants_with_unique_ids():
    assert len(restaurants) == 15
    assert len({r.id for r in restaurants}) == len(restaurants)


def test_restaurants_are_half_to_eight_km_from_campus():
    centre = get_campus().centre
    for r in restaurants:
        km = haversine_km(centre.lat, centre.lng, r.lat, r.lng)
        assert 0.5 <= km <= 8, f"{r.name} is {km:.1f} km away"


def test_ratings_and_hours_are_sensible():
    for r in restaurants:
        assert 3.2 <= r.rating <= 4.8, r.name
        assert r.rating_count > 0 and r.cost_for_two > 0 and r.prep_minutes > 0, r.name
        minutes_of_day(r.opens_at)  # raises if the time is badly written
        minutes_of_day(r.closes_at)


def test_every_menu_item_belongs_to_a_known_restaurant_and_section():
    restaurant_ids = {r.id for r in restaurants}
    assert len({m.id for m in menu_items}) == len(menu_items), "menu item ids must be unique"
    for item in menu_items:
        assert item.restaurant_id in restaurant_ids, item.id
        assert item.section in MENU_SECTION_ORDER, f"{item.id} has unknown section {item.section}"
        assert item.price > 0, item.id


def test_pure_veg_restaurants_serve_only_veg():
    for r in restaurants:
        if r.pure_veg:
            non_veg = [m.name for m in provider.get_menu(r.id) if not m.is_veg]
            assert not non_veg, f"{r.name} is pure veg but lists {non_veg}"


def test_every_restaurant_has_a_real_menu_with_a_bestseller():
    for r in restaurants:
        menu = provider.get_menu(r.id)
        assert len(menu) >= 6, f"{r.name} has only {len(menu)} items"
        assert any(m.bestseller for m in menu), f"{r.name} has no bestseller for 'Recommended'"
