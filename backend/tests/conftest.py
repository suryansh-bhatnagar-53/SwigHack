"""Test setup. Runs before any test file imports the app.

Real environment variables win over backend/.env, so setting them here makes every
test run the same way on every laptop: mock data, real clock, a throwaway database.
"""
import os
import tempfile
from pathlib import Path

import pytest

os.environ["DATA_MODE"] = "mock"
os.environ["DEMO_CLOCK"] = ""  # tests that need a fixed time pass it in explicitly
os.environ["ALLOW_REAL_ORDERS"] = "false"
os.environ["ROAD_FACTOR"] = "1.35"  # tests expect the default, whatever your .env says
os.environ["DB_FILE"] = str(Path(tempfile.gettempdir()) / "squadsync_test.db")


@pytest.fixture
def client():
    """A test browser for the API. Imported here (not at the top) so the settings above apply first."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:  # "with" runs startup (creates tables)
        yield test_client
