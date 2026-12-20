"""Test setup. Runs before any test file imports the app.

Real environment variables win over backend/.env, so setting them here makes every
test run the same way on every laptop: mock data, real clock, a throwaway database.
"""
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

os.environ["DATA_MODE"] = "mock"
os.environ["MOCK_FOLLOWS_LOCATION"] = "true"  # the default; tests that need "false" monkeypatch config
os.environ["DEMO_CLOCK"] = ""  # tests that need a fixed time pass it in explicitly
os.environ["DEMO_SPEED"] = "60"  # delivery sim: one simulated minute per real second
os.environ["ALLOW_REAL_ORDERS"] = "false"
os.environ["ROAD_FACTOR"] = "1.35"  # tests expect the default, whatever your .env says
os.environ["DB_FILE"] = str(Path(tempfile.gettempdir()) / "squadsync_test.db")
# Tests never call a real LLM: no keys here (whatever your .env says), and tests that need
# "AI" plug in a fake mediator or a fake SDK client.
os.environ["AI_PROVIDER"] = "anthropic"
os.environ["AI_MODEL"] = ""  # = the provider's default
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
# Tests never call TomTom either: no key; tests that need it fake the HTTP call (tests/test_geo_api.py).
os.environ["TOMTOM_API_KEY"] = ""
os.environ["TOMTOM_DAILY_CAP"] = "2000"
# Hosting (Render): no passcode gate, no built React app, not "on Render", whatever the machine
# says. tests/test_render_deploy.py switches these on per test.
os.environ["SITE_PASSCODE"] = ""
os.environ["SITE_SECRET"] = ""
os.environ["FRONTEND_DIST"] = ""
os.environ.pop("RENDER", None)


@pytest.fixture
def client():
    """A test browser for the API, on an EMPTY database (so tests can't affect each other).

    Imported here (not at the top) so the settings above apply first.
    """
    from fastapi.testclient import TestClient
    from sqlmodel import SQLModel

    from app import models  # noqa: F401  (registers the tables)
    from app.db import engine
    from app.main import app

    SQLModel.metadata.drop_all(engine)
    with TestClient(app) as test_client:  # "with" runs startup: creates tables, seeds the demo users
        yield test_client


@pytest.fixture
def login(client):
    """login("riya") -> the headers that make requests as that demo user."""

    def log_in(key: str) -> dict:
        response = client.post("/api/auth/demo-login", json={"key": key})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return log_in


class FakeMediator:
    """Stands in for services/ai_mediator's mediators, so no test calls a real LLM.

    words:   what search_words() answers
    answers: one per propose() call: a list of Ideas, or a function(candidates, diners) -> Ideas
    fail:    "words" or "propose" -> that call raises MediatorError (like a network error)
    """

    def __init__(self, words=("maggi", "momos"), answers=(), fail=None):
        self.words, self.answers, self.fail = list(words), list(answers), fail
        self.model = "fake-llm"
        self.calls = self.input_tokens = self.output_tokens = 0
        self.problems_seen = []  # what each propose() call was told was wrong last time
        self.chats = []  # Apka AI: the ChatTurns chat() answers, in order

    def search_words(self, diners):
        from app.services.squad_planner import MediatorError

        self.calls += 1
        if self.fail == "words":
            raise MediatorError("couldn't reach the AI")
        return self.words

    def propose(self, candidates, diners, problems):
        from app.services.squad_planner import MediatorError

        self.calls += 1
        self.problems_seen.append(list(problems))
        if self.fail == "propose":
            raise MediatorError("the AI declined")
        answer = self.answers.pop(0) if self.answers else []
        return answer(candidates, diners) if callable(answer) else answer

    def chat(self, messages, known):
        """Apka AI (C3): answers with the next ChatTurn from `chats` (set by a test)."""
        from app.services.squad_planner import MediatorError

        self.calls += 1
        self.chats_seen = getattr(self, "chats_seen", []) + [(messages, known)]
        if self.fail == "chat":
            raise MediatorError("couldn't reach the AI")
        return self.chats.pop(0)

    def cost_usd(self):
        return 0.0


@pytest.fixture
def fake_ai():
    """fake_ai(words=..., answers=..., fail=...) -> a FakeMediator."""
    return FakeMediator


@pytest.fixture
def frozen_clock(monkeypatch):
    """Freeze REAL time at 3:00 PM so a test decides exactly how many minutes pass.

    Then clock.start_demo_clock("20:30") works like DEMO_CLOCK=20:30 in .env:
    the app clock shows 8:30 PM and moves when the test moves real time forward.
    """
    from app.services import clock

    real = {"now": datetime(2026, 12, 18, 15, 0)}  # a Friday
    monkeypatch.setattr(clock, "real_now", lambda: real["now"])
    yield real
    clock.start_demo_clock("")  # back to real time for the other tests
