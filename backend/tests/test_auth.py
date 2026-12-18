"""Login tests (routes/auth.py): mock OTP, tokens, and the demo logins (mock, live and replay modes)."""
import pytest

from app import config


def error_code(response) -> str:
    return response.json()["detail"]["code"]


def otp_login(client, phone="9876543210", name="Meera", otp=None):
    return client.post("/api/auth/verify-otp", json={"name": name, "phone": phone, "otp": otp or config.MOCK_OTP})


def test_otp_login_creates_the_user_and_the_token_works(client):
    sent = client.post("/api/auth/request-otp", json={"name": "Meera", "phone": "9876543210"})
    assert sent.status_code == 200
    assert config.MOCK_OTP in sent.json()["hint"]  # the prototype tells you the OTP: no SMS is sent

    response = otp_login(client)
    assert response.status_code == 200, response.text
    token = response.json()["token"]
    me = client.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["name"] == "Meera"


def test_logging_in_again_with_the_same_phone_is_the_same_user(client):
    first = otp_login(client).json()["user"]["id"]
    second = otp_login(client, name="Someone else").json()["user"]["id"]
    assert first == second


def test_wrong_otp_and_bad_phone_are_refused(client):
    assert error_code(otp_login(client, otp="0000")) == "wrong_otp"
    assert error_code(otp_login(client, phone="12345")) == "bad_phone"
    # Demo users' numbers start with 0000, so nobody can OTP-log in as them.
    assert error_code(otp_login(client, phone="0000000001")) == "bad_phone"


def test_routes_that_need_a_user_answer_401_without_a_valid_token(client):
    assert error_code(client.get("/api/me")) == "not_logged_in"
    assert client.get("/api/me", headers={"Authorization": "Bearer made-up"}).status_code == 401
    assert client.get("/api/carts/mine").status_code == 401


def test_logout_forgets_the_token(client):
    headers = {"Authorization": f"Bearer {otp_login(client).json()['token']}"}
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/me", headers=headers).status_code == 401


def test_profile_update_sets_the_upi_id(client, login):
    headers = login("arjun")
    response = client.patch("/api/me", json={"upi_id": "arjun@okmock"}, headers=headers)
    assert response.json()["upi_id"] == "arjun@okmock"


def test_demo_logins_work_in_mock_mode(client, login):
    users = client.get("/api/auth/demo-users").json()
    assert [u["key"] for u in users] == ["riya", "arjun", "kabir"]
    me = client.get("/api/me", headers=login("kabir")).json()
    assert me["name"] == "Kabir"


@pytest.mark.parametrize("mode", ["live", "replay"])
def test_demo_logins_also_work_with_swiggy_data(client, monkeypatch, mode):
    # Demo users are OUR fictional users, not Swiggy accounts, so live/replay data keeps them.
    monkeypatch.setattr(config, "DATA_MODE", mode)
    assert [u["key"] for u in client.get("/api/auth/demo-users").json()] == ["riya", "arjun", "kabir"]
    assert client.post("/api/auth/demo-login", json={"key": "arjun"}).status_code == 200


def test_demo_logins_are_off_in_any_other_mode(client, monkeypatch):
    monkeypatch.setattr(config, "DATA_MODE", "something-else")
    assert client.get("/api/auth/demo-users").json() == []  # so the login page shows no demo buttons
    response = client.post("/api/auth/demo-login", json={"key": "riya"})
    assert response.status_code == 403
    assert error_code(response) == "demo_login_off"
