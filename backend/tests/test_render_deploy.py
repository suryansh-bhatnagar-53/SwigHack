"""Hosting on Render (deploy/render): the site passcode gate (app/site_gate.py), the built React
app served by FastAPI (app/frontend.py), the Render safety checks (config.check_render_safety, no
Swiggy connection) and the start script that seeds the demo squad (scripts/render_start.py).
No network, no real Render: settings are switched per test with monkeypatch."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

import pytest
from sqlmodel import Session, SQLModel, select

from app import config, frontend, site_gate
from app.providers import mcp_client
from app.services import clock

BACKEND = Path(__file__).resolve().parent.parent
PASSCODE = "team-only-passcode-42"


@pytest.fixture
def gate(monkeypatch):
    """Passcode on, like on Render; a wrong passcode answers at once (no 1 s wait in tests)."""
    monkeypatch.setattr(config, "SITE_PASSCODE", PASSCODE)
    monkeypatch.setattr(config, "SITE_SECRET", "test-secret")
    monkeypatch.setattr(site_gate, "WRONG_PASSCODE_DELAY_SECONDS", 0)


@pytest.fixture
def built_app(monkeypatch, tmp_path):
    """A tiny stand-in for frontend/dist (what `npm run build` makes)."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root>SquadSync app</div>", encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("console.log('app')", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg></svg>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("outside dist", encoding="utf-8")
    monkeypatch.setattr(config, "FRONTEND_DIST", str(dist))
    return dist


def enter_passcode(client, passcode=PASSCODE, next_page="/"):
    return client.post(
        "/site-login",
        content=urlencode({"passcode": passcode, "next": next_page}),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        follow_redirects=False,
    )


# --- passcode gate ------------------------------------------------------------------------------
def test_no_passcode_set_means_no_gate(client):
    assert client.get("/api/auth/demo-users").status_code == 200
    assert client.get("/site-login", follow_redirects=False).status_code == 303  # nothing to enter


def test_gate_blocks_api_and_pages_but_not_health(client, gate):
    assert client.get("/api/health").status_code == 200  # Render's health check
    assert client.get("/favicon.svg").status_code != 303  # the passcode page's own icon isn't gated

    locked = client.get("/api/auth/demo-users")
    assert locked.status_code == 403 and locked.json()["detail"]["code"] == "site_locked"
    assert client.post("/api/auth/demo-login", json={"key": "riya"}).status_code == 403

    for page in ("/", "/squad", "/docs", "/openapi.json"):
        answer = client.get(page, follow_redirects=False)
        assert answer.status_code == 303, page
        assert answer.headers["location"] == f"/site-login?next={page}"


def test_passcode_page_and_wrong_passcode(client, gate):
    page = client.get("/site-login?next=/squad")
    assert page.status_code == 200 and 'name="passcode"' in page.text and 'value="/squad"' in page.text

    wrong = enter_passcode(client, "guess")
    assert wrong.status_code == 401 and "isn&#x27;t right" in wrong.text
    assert site_gate.COOKIE_NAME not in wrong.cookies
    assert client.get("/api/auth/demo-users").status_code == 403


def test_right_passcode_sets_a_signed_cookie_and_opens_everything(client, gate):
    answer = enter_passcode(client, next_page="/squad")
    assert answer.status_code == 303 and answer.headers["location"] == "/squad"
    set_cookie = answer.headers["set-cookie"]
    assert "HttpOnly" in set_cookie and "SameSite=lax" in set_cookie
    assert PASSCODE not in set_cookie  # a signature, never the passcode itself

    assert client.get("/api/auth/demo-users").status_code == 200
    assert client.post("/api/auth/demo-login", json={"key": "riya"}).status_code == 200
    assert client.get("/docs").status_code == 200


def test_changing_the_passcode_or_secret_locks_old_cookies(client, gate, monkeypatch):
    enter_passcode(client)
    assert client.get("/api/auth/demo-users").status_code == 200
    monkeypatch.setattr(config, "SITE_PASSCODE", "a-new-passcode-99")
    assert client.get("/api/auth/demo-users").status_code == 403
    monkeypatch.setattr(config, "SITE_PASSCODE", PASSCODE)
    monkeypatch.setattr(config, "SITE_SECRET", "another-secret")
    assert client.get("/api/auth/demo-users").status_code == 403


def test_a_forged_cookie_does_not_pass(client, gate):
    client.cookies.set(site_gate.COOKIE_NAME, "0" * 64)
    assert client.get("/api/auth/demo-users").status_code == 403


def test_after_the_passcode_only_our_own_pages(client, gate):
    for evil in ("https://evil.example", "//evil.example", "/\\evil.example"):
        assert site_gate.safe_next(evil) == "/"
        assert enter_passcode(client, next_page=evil).headers["location"] == "/"
    assert site_gate.safe_next("/orders/12") == "/orders/12"


def test_https_marks_the_cookie_secure(client, gate):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, base_url="https://testserver") as secure_client:
        answer = enter_passcode(secure_client)
    assert "Secure" in answer.headers["set-cookie"]
    assert "Secure" not in enter_passcode(client).headers["set-cookie"]  # plain http (local Docker)


# --- the built React app --------------------------------------------------------------------------
def test_without_a_build_the_root_still_opens_the_api_docs(client):
    assert client.get("/", follow_redirects=False).headers["location"] == "/docs"
    assert client.get("/squad").status_code == 404


def test_built_app_pages_files_and_api_errors(client, built_app):
    home = client.get("/")
    assert home.status_code == 200 and "SquadSync app" in home.text
    deep = client.get("/orders/12")  # React Router's screen, so the app's index.html
    assert deep.status_code == 200 and "SquadSync app" in deep.text
    assert deep.headers["cache-control"] == "no-cache"
    asset = client.get("/assets/index-abc123.js")
    assert asset.status_code == 200 and "console.log" in asset.text
    assert client.get("/assets/old-999.js").status_code == 404  # never index.html pretending to be JS

    api = client.get("/api/no-such-thing")
    assert api.status_code == 404 and api.json() == {"detail": "Not Found"}
    assert client.get("/api/auth/demo-login").status_code == 405  # API errors unchanged (POST-only route)
    assert client.get("/api/health").json()["status"] == "ok"


def test_built_app_never_serves_files_outside_dist(built_app):
    assert frontend.page("/../secret.txt").status_code == 404  # a file outside dist: not found
    (built_app.parent / "secretfile").write_text("outside dist", encoding="utf-8")
    answer = frontend.page("/../secretfile")  # no dot: treated as a page, so index.html
    assert Path(answer.path).resolve() == (built_app / "index.html").resolve()


def test_built_app_is_behind_the_passcode(client, built_app, gate):
    assert client.get("/assets/index-abc123.js", follow_redirects=False).status_code == 303
    enter_passcode(client)
    assert client.get("/assets/index-abc123.js").status_code == 200


def test_missing_build_stops_the_start(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "FRONTEND_DIST", str(tmp_path))
    with pytest.raises(RuntimeError, match="npm run build"):
        frontend.check_build()


# --- Render safety ----------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["live", "replay"])
def test_render_refuses_swiggy_modes(mode):
    with pytest.raises(ValueError, match="only DATA_MODE=mock"):
        config.check_render_safety(True, mode, PASSCODE)


def test_render_needs_a_passcode():
    with pytest.raises(ValueError, match="SITE_PASSCODE"):
        config.check_render_safety(True, "mock", "")
    config.check_render_safety(True, "mock", PASSCODE)  # fine
    config.check_render_safety(False, "live", "")  # not on Render: local rules, no passcode needed


def test_render_server_wont_start_in_live_mode():
    """The check runs when app.config is imported, i.e. before the server can start."""
    env = {**os.environ, "RENDER": "true", "DATA_MODE": "live", "SITE_PASSCODE": PASSCODE}
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=60
    )
    assert result.returncode != 0 and "not allowed on Render" in result.stderr


def test_render_never_connects_to_swiggy(monkeypatch, tmp_path):
    def no_network(*args, **kwargs):
        raise AssertionError("tried to open a connection")

    monkeypatch.setattr(config, "ON_RENDER", True)
    monkeypatch.setattr(mcp_client.urllib.request, "urlopen", no_network)
    with pytest.raises(mcp_client.McpError, match="switched off on Render"):
        mcp_client._post(mcp_client.MCP_URL, {"jsonrpc": "2.0"}, {})

    # Even with (fake) login tokens present, an allowlisted tool call stops at the same place.
    tokens = tmp_path / "tokens.json"
    tokens.write_text(json.dumps({"access_token": "fake", "obtained_at": int(time.time()), "expires_in": 3600}))
    with pytest.raises(mcp_client.McpError, match="switched off on Render"):
        mcp_client.McpClient(tokens_file=tokens).call_tool("search_restaurants", {})


# --- start script: seed the demo squad on an empty database -----------------------------------------
@pytest.fixture
def render_start(monkeypatch, frozen_clock):
    monkeypatch.syspath_prepend(str(BACKEND / "scripts"))
    import render_start as script

    clock.start_demo_clock("20:20")  # like DEMO_CLOCK in render.yaml
    return script


def squads():
    from app.db import engine
    from app.models import Cart

    with Session(engine) as session:
        return session.exec(select(Cart)).all()


@pytest.mark.parametrize("passcode", ["", PASSCODE])
def test_start_seeds_the_demo_squad_once(client, render_start, monkeypatch, passcode):
    from app.db import engine

    monkeypatch.setattr(config, "SITE_PASSCODE", passcode)  # the seed gets past the gate too
    SQLModel.metadata.drop_all(engine)  # Render's free tier: every start is an empty database
    assert render_start.database_is_empty()

    render_start.seed_if_empty()
    seeded = squads()
    assert len(seeded) == 1 and seeded[0].status == "lobby"
    assert render_start.database_is_empty() is False

    render_start.seed_if_empty()  # a second start on the same database adds nothing
    assert len(squads()) == 1
