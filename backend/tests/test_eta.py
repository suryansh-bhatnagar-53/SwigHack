"""UI Step 4: the mock ETA as cooking + ride + handover, and the badge's number (eta_high)."""
from datetime import datetime

import pytest

from app.providers.mock_provider import MockProvider
from app.services import geo
from app.services.campus import get_campus
from app.services.cards import eta_breakdown, to_card

CENTRE = get_campus().centre
EVENING = datetime(2026, 12, 18, 19, 0)


@pytest.mark.parametrize("prep, road", [(15, 0.0), (15, 2.4), (20, 3.33), (30, 7.9)])
def test_the_parts_add_up_to_the_eta(prep, road):
    parts = eta_breakdown(prep, road, None)
    assert parts.cooking_min + parts.ride_min + parts.traffic_min + parts.handover_min == parts.total_min
    assert parts.total_min == geo.eta_minutes(prep, road)
    assert parts.total_min < parts.planned_min  # the slow end of the window is always a bit more


def test_wording():
    parts = eta_breakdown(15, 3.0, None)  # 3 km at 20 km/h = 9 min
    assert parts.label == "🍳 ~15 min cooking + 🛵 ~9 min ride + 5 min handover"
    assert parts.traffic_label == "Estimate (no live traffic)"
    assert parts.total_label == "≈ 29 min. Deadlines use 30 min, the slow end of 25–30 min."


def test_wording_with_live_traffic():
    parts = eta_breakdown(15, 3.0, 3)  # UI Step 5: TomTom says +3 min
    assert parts.label == "🍳 ~15 min cooking + 🛵 ~9 min ride (+3 min traffic) + 5 min handover"
    assert parts.traffic_label == "Live traffic (TomTom)"
    assert parts.total_min == 32 and parts.planned_min == 35


def test_every_mock_card_has_a_breakdown_that_matches_its_badge_numbers():
    provider = MockProvider()
    for restaurant in provider.list_restaurants(CENTRE.lat, CENTRE.lng):
        card = to_card(restaurant, CENTRE.lat, CENTRE.lng, EVENING, None)
        assert card.eta_breakdown.total_min == card.eta_minutes
        assert card.eta_breakdown.planned_min == card.eta_high
        assert card.eta_breakdown.cooking_min == restaurant.prep_minutes
