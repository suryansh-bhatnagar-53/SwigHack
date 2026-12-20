"""scripts/reset_demo.py (Phase 7): refuses live mode without --allow-live, and seeds the demo squad
through our own API. The test calls seed() on the test database (conftest's empty temp DB), never
fresh_database(), so nothing real is deleted. Mock mode, no AI key, no network."""
import importlib.util
from pathlib import Path

import pytest

from app import config
from app.services import clock

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "reset_demo.py"
spec = importlib.util.spec_from_file_location("reset_demo", SCRIPT)
reset_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reset_demo)


@pytest.fixture(autouse=True)
def demo_evening(frozen_clock):
    clock.start_demo_clock(reset_demo.SUGGESTED_CLOCK)
    return frozen_clock


def test_live_mode_needs_allow_live(monkeypatch):
    monkeypatch.setattr(config, "DATA_MODE", "live")
    with pytest.raises(SystemExit):
        reset_demo.check_mode(allow_live=False)
    reset_demo.check_mode(allow_live=True)  # no exit
    monkeypatch.setattr(config, "DATA_MODE", "mock")
    reset_demo.check_mode(allow_live=False)


def test_lobby_stage_seeds_the_demo_squad(client):
    view = reset_demo.seed("lobby")
    assert view["status"] == "lobby" and view["delivery_label"] == "Main Gate"
    assert [m["name"] for m in view["members"]] == ["Arjun", "Riya", "Kabir"]
    assert view["lobby"]["ready_count"] == 3
    assert view["group_deadline"]["name"] == "Arjun" and view["group_deadline"]["deadline"]["due_label"] == "9:00 PM"
    assert view["delivery_hint"] is None  # already at Main Gate
    assert view["lobby"]["my_prefs"]["budget"] == 250  # Arjun's own view: only his budget


@pytest.mark.parametrize(
    "from_environment, source",
    [(False, "(from backend/.env)"), (True, "(from this run's environment, not backend/.env)")],
)
def test_report_says_where_demo_clock_came_from(monkeypatch, capsys, from_environment, source):
    monkeypatch.setattr(config, "DEMO_CLOCK", "20:20")
    monkeypatch.setattr(reset_demo, "CLOCK_FROM_ENVIRONMENT", from_environment)
    reset_demo.report({"code": "ABCDEF", "delivery_label": "Main Gate", "group_deadline": None}, "lobby")
    assert f"DEMO_CLOCK=20:20 {source}. Start the backend now with the same DEMO_CLOCK." in capsys.readouterr().out


def test_cart_stage_applies_a_plan_without_ai(client):
    view = reset_demo.seed("cart")
    assert view["status"] == "open" and view["restaurant"] is not None
    assert view["restaurant"]["badge"] in ("ok", "tight")
    assert {item["added_by_name"] for item in view["items"]} == {"Arjun", "Riya", "Kabir"}  # a dish each
