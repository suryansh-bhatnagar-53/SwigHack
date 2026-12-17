"""Smoke test: the app starts, creates its tables, and the health check answers."""
from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_ok_in_mock_mode():
    with TestClient(app) as client:  # "with" runs startup, which creates the tables
        response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["data_mode"] == "mock"
    assert body["allow_real_orders"] is False
    assert body["restaurants_available"] >= 1  # the mock provider loaded its JSON files
