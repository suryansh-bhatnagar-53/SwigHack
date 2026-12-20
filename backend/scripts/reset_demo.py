"""Reset the database and seed the demo squad, so we record the video the same way every time.

Usage (from backend/, with the backend STOPPED: Windows can't delete a database that is open):
    .venv\\Scripts\\python scripts/reset_demo.py                 # stage "lobby" (default)
    .venv\\Scripts\\python scripts/reset_demo.py --stage cart    # also applies a plan (no AI)
    .venv\\Scripts\\python scripts/reset_demo.py --allow-live    # only if DATA_MODE=live on purpose

What it does:
 1. Refuses to run unless DATA_MODE is mock or replay (live needs --allow-live: it calls Swiggy).
 2. Copies squadsync.db to squadsync.db.bak (overwrites the old backup), deletes it, and lets the
    app create fresh tables.
 3. Seeds through OUR OWN API (FastAPI's in-process TestClient: no server, no raw SQL), so every
    rule applies exactly as in the app:
      - the 3 demo users log in (services/demo_users.py);
      - Arjun starts a squad lobby, Riya and Kabir join; everyone's need-by is their own hostel gate
        (Arjun 9:00 PM, Riya 9:30 PM, Kabir 10:30 PM), so the squad deadline is Arjun's;
      - Arjun moves the squad's delivery spot to Main Gate (mixed hostels);
      - everyone's preferences are filled in (budgets stay private, as always).
    --stage cart: Arjun also taps "Plan our order" with the AI switched OFF (the non-AI fallback:
    no API key, no LLM call) and "Use this", so the cart, bill and pay flow are ready.
 4. Prints the squad code, the demo logins, the browser windows to open and the DEMO_CLOCK tip.

Deadlines are pinned to real times when people join, using the app clock (DEMO_CLOCK from
backend/.env, or from an environment variable set for one run: a real environment variable wins).
So set DEMO_CLOCK first, run this, then start the backend with the same DEMO_CLOCK.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

# Checked BEFORE app.config loads backend/.env (it fills in missing variables, never overrides),
# so the report can say where DEMO_CLOCK really came from.
CLOCK_FROM_ENVIRONMENT = "DEMO_CLOCK" in os.environ

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "app" imports from backend/
from app import config  # noqa: E402  (reads backend/.env; does not open the database)

SUGGESTED_CLOCK = "20:20"  # 40 min before Arjun's 9:00 PM gate (mock, Main Gate): 3 on time, 5 tight, 6 too late
GATES = {"arjun": "sai-hostel-boys", "riya": "girls-hostel-a", "kabir": "boys-hostel-b"}
PREFS = {
    "arjun": {"budget": 250, "diet": "nonveg", "cravings": "biryani or rolls"},
    "riya": {"budget": 180, "diet": "veg", "cravings": "paneer, not too spicy"},
    "kabir": {"budget": 150, "diet": "nonveg", "cravings": "anything filling"},
}
WINDOWS = {"riya": "http://localhost:5173", "arjun": "http://arjun.localhost:5173", "kabir": "http://kabir.localhost:5173"}


def clock_source() -> str:
    """Where config.DEMO_CLOCK came from, in words for the report."""
    return "this run's environment, not backend/.env" if CLOCK_FROM_ENVIRONMENT else "backend/.env"


def stop(message: str) -> None:
    print(f"\nStopped: {message}")
    sys.exit(1)


def check_mode(allow_live: bool) -> None:
    if config.DATA_MODE in ("mock", "replay"):
        return
    if config.DATA_MODE == "live" and allow_live:
        print("DATA_MODE=live with --allow-live: planning will call Swiggy (read-only).")
        return
    stop(
        f"DATA_MODE is '{config.DATA_MODE}'. The demo reset runs in mock or replay mode "
        "(set DATA_MODE in backend/.env), or in live mode with --allow-live."
    )


def fresh_database() -> None:
    """Back up the old database and delete it; the app creates empty tables on first use."""
    db = config.DB_PATH
    if not db.exists():
        print(f"No database yet at {db.name}: starting fresh.")
        return
    backup = db.with_name(db.name + ".bak")
    shutil.copyfile(db, backup)
    try:
        db.unlink()
    except PermissionError:
        stop(f"{db.name} is in use. Stop the backend (Ctrl+C in its terminal), then run this again.")
    print(f"Backed up {db.name} -> {backup.name}, then deleted it.")


def expect(response, what: str) -> dict:
    if response.status_code >= 400:
        stop(f"{what} failed: HTTP {response.status_code} {response.text}")
    return response.json()


def seed(stage: str) -> dict:
    # Imported only now, AFTER the old database file is gone: importing the app opens it.
    from fastapi.testclient import TestClient

    from app import site_gate
    from app.main import app
    from app.services.ai_mediator import get_mediator
    from app.services.campus import find_spot

    main_gate = find_spot("main-gate")
    host_hostel = find_spot(GATES["arjun"])
    if main_gate is None or host_hostel is None:
        stop("campus.json has no 'main-gate' or 'sai-hostel-boys' spot.")

    with TestClient(app) as client:  # "with" runs the app's startup: tables + demo users
        if site_gate.gate_on():  # SITE_PASSCODE set (Render): our own calls carry the passcode cookie
            client.cookies.set(site_gate.COOKIE_NAME, site_gate.cookie_value())
        headers = {}
        for key in ("arjun", "riya", "kabir"):
            token = expect(client.post("/api/auth/demo-login", json={"key": key}), f"Demo login for {key}")["token"]
            headers[key] = {"Authorization": f"Bearer {token}"}

        def gate(key: str) -> dict:
            return {"need_by": "gate", "gate_spot": GATES[key]}

        # Arjun starts the lobby from his own hostel (the default), then moves it to Main Gate,
        # exactly as the host would in the app.
        lobby = expect(
            client.post(
                "/api/carts/lobby",
                json={
                    "delivery_label": host_hostel.name,
                    "delivery_spot_id": host_hostel.id,
                    "delivery_lat": host_hostel.lat,
                    "delivery_lng": host_hostel.lng,
                    **gate("arjun"),
                },
                headers=headers["arjun"],
            ),
            "Starting the lobby",
        )
        code = lobby["code"]
        for key in ("riya", "kabir"):
            expect(client.post(f"/api/carts/{code}/join", json=gate(key), headers=headers[key]), f"{key} joining")
        expect(
            client.patch(
                f"/api/carts/{code}/delivery",
                json={
                    "delivery_label": main_gate.name,
                    "delivery_spot_id": main_gate.id,
                    "delivery_lat": main_gate.lat,
                    "delivery_lng": main_gate.lng,
                },
                headers=headers["arjun"],
            ),
            "Moving the delivery spot to Main Gate",
        )
        for key, prefs in PREFS.items():
            expect(client.patch(f"/api/carts/{code}/prefs", json=prefs, headers=headers[key]), f"{key}'s preferences")

        view = expect(client.get(f"/api/carts/{code}", headers=headers["arjun"]), "Reading the squad")
        if stage == "cart":
            app.dependency_overrides[get_mediator] = lambda: None  # AI off: the labelled non-AI fallback
            try:
                planned = expect(client.post(f"/api/carts/{code}/plan", headers=headers["arjun"]), "Plan our order")
                options = planned["lobby"]["plan"]["options"]
                if not options:
                    note = planned["lobby"]["plan"].get("note") or "no restaurant fits right now"
                    stop(f"The plan found no option ({note}). Check DEMO_CLOCK, or use --stage lobby.")
                view = expect(
                    client.post(f"/api/carts/{code}/plan/use", json={"option": 0}, headers=headers["arjun"]), "Use this"
                )
            finally:
                app.dependency_overrides.pop(get_mediator, None)
        return view


def report(view: dict, stage: str) -> None:
    owner = view.get("group_deadline")
    print("\nDemo squad ready.")
    print(f"  Squad code:      {view['code']}   (host: Arjun; Riya and Kabir have joined)")
    print(f"  Delivering to:   {view['delivery_label']}")
    if owner:
        print(f"  Squad deadline:  {owner['deadline']['due_label']}, {owner['name']}'s ({owner['deadline']['label']})")
    if stage == "cart" and view.get("restaurant"):
        print(f"  Cart:            {view['restaurant']['name']}, {view['item_count']} items (planned without AI)")
    else:
        print("  Stage:           lobby, preferences filled in. Arjun taps \"Plan our order\" on camera.")
    print("\nOpen 3 browser windows (each keeps its own login) and use the demo login buttons:")
    for key, url in WINDOWS.items():
        print(f"  {url:<32} -> log in as {key.capitalize()}")
    print("  (Old logins in those windows stopped working with the reset: just tap the demo button again.)")
    print("\nBrowser settings (delivery location, need-by, VEG) are saved PER WINDOW. If a window looks")
    print("different, open Status (/status) there and tap \"Reset this browser's demo settings\".")
    if config.DEMO_CLOCK:
        print(f"\nDEMO_CLOCK={config.DEMO_CLOCK} (from {clock_source()}). Start the backend now with the same DEMO_CLOCK.")
    else:
        print(f"\nTip: DEMO_CLOCK is empty, so deadlines were pinned at the real time. For the video set")
        print(f"DEMO_CLOCK={SUGGESTED_CLOCK} in backend/.env (Arjun's 9:00 PM gate: some places tight, some too late),")
        print("run this script again, then start the backend.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles: labels may contain "₹" or "·"
    parser = argparse.ArgumentParser(description="Reset the database and seed the SquadSync demo squad.")
    parser.add_argument("--stage", choices=["lobby", "cart"], default="lobby", help="lobby (default) or cart (plan applied, no AI)")
    parser.add_argument("--allow-live", action="store_true", help="allow DATA_MODE=live (planning calls Swiggy, read-only)")
    args = parser.parse_args()

    check_mode(args.allow_live)
    if not config.DEMO_CLOCK:
        print(f"Note: DEMO_CLOCK is empty (from {clock_source()}; suggested for the video: {SUGGESTED_CLOCK}).")
    fresh_database()
    view = seed(args.stage)
    report(view, args.stage)


if __name__ == "__main__":
    main()
