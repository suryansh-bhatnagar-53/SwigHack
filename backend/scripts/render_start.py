"""How the Docker image starts SquadSync (Render): seed the demo squad if the database is empty,
then run the web server on Render's port. One process, so the app is imported only once.

Render's free tier has no lasting disk: every deploy, restart and wake-up from sleep starts with an
EMPTY database. So each start seeds the same scene as scripts/reset_demo.py (stage "lobby"), through
our own API: the 3 demo users, Arjun's squad lobby with Riya and Kabir in it, delivery spot Main Gate,
everyone's preferences filled in. Teammates log in with the demo buttons on /login.

The safety checks run when app.config is imported: on Render only DATA_MODE=mock and a SITE_PASSCODE.

Run it like the image does (from backend/, after `npm run build` in frontend/):
    $env:FRONTEND_DIST = "..\\frontend\\dist"; $env:PORT = "8001"; .venv\\Scripts\\python scripts/render_start.py
"""
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "app" imports from backend/
import uvicorn  # noqa: E402
from sqlmodel import Session, select  # noqa: E402

import reset_demo  # noqa: E402  (same folder: scripts/reset_demo.py)
from app.db import create_db_and_tables, engine  # noqa: E402
from app.models import User  # noqa: E402

DEFAULT_PORT = 10000  # Render's default when PORT isn't set


def database_is_empty() -> bool:
    create_db_and_tables()
    with Session(engine) as session:
        return session.exec(select(User)).first() is None


def seed_if_empty() -> None:
    if not database_is_empty():
        print("Database already has users: no demo seeding.")
        return
    try:
        view = reset_demo.seed("lobby")
    except SystemExit:  # reset_demo.stop() already printed why
        print("Demo squad NOT seeded. The app starts anyway; the demo logins still work.")
        return
    except Exception:  # never keep the site down for the demo scene: log it and start
        traceback.print_exc()
        print("Demo squad NOT seeded (error above). The app starts anyway; the demo logins still work.")
        return
    print(f"Demo squad seeded: code {view['code']}, host Arjun, Riya and Kabir joined, delivering to {view['delivery_label']}.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # labels may contain "₹" or "·"
    seed_if_empty()
    from app.main import app  # already imported by the seeding; this is the same object

    port = int(os.environ.get("PORT", DEFAULT_PORT))
    # Render ends HTTPS at its proxy and tells us with X-Forwarded-Proto: trusting it lets the
    # passcode cookie be marked Secure (only Render's proxy can reach the container).
    uvicorn.run(app, host="0.0.0.0", port=port, proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
