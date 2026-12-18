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
os.environ["DEMO_CLOCK"] = ""  # tests that need a fixed time pass it in explicitly
os.environ["ALLOW_REAL_ORDERS"] = "false"
os.environ["ROAD_FACTOR"] = "1.35"  # tests expect the default, whatever your .env says
os.environ["DB_FILE"] = str(Path(tempfile.gettempdir()) / "squadsync_test.db")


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
