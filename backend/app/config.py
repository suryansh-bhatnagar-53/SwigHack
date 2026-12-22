"""App settings, read once from backend/.env (see .env.example for what each one means).

Every setting has a safe default, so the app also runs with no .env file at all.
Other files import values from here instead of calling os.getenv() themselves,
so there is exactly one place that decides what a setting means.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent  # .../squadsync/backend

# Real environment variables win over .env (load_dotenv does not override them).
# Tests rely on this to point the app at a separate test database.
load_dotenv(BACKEND_DIR / ".env")


def _text(name: str, default: str) -> str:
    return os.getenv(name, default).strip()


def _flag(name: str, default: str = "false") -> bool:
    """Read a true/false setting. Only an explicit 'true'/'1'/'yes' turns it on."""
    return _text(name, default).lower() in ("true", "1", "yes")


def _number(name: str, default: str, low: float, high: float) -> float:
    """Read a decimal setting. A typo or a silly value stops the server with a clear message."""
    text = _text(name, default)
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{name} must be a number, got '{text}'. Check backend/.env") from None
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}, got {value}. Check backend/.env")
    return value


# --- Where Swiggy-type data comes from --------------------------------------
# "mock"   = our fictional JSON files
# "live"   = Swiggy MCP, read-only (falls back to replay, then mock, if Swiggy can't answer)
# "replay" = Swiggy answers recorded earlier in live mode (app/data/live_fixtures/), no network
DATA_MODE = _text("DATA_MODE", "mock").lower()
if DATA_MODE not in ("mock", "live", "replay"):
    raise ValueError(f"DATA_MODE must be 'mock', 'live' or 'replay', got '{DATA_MODE}'. Check backend/.env")

# --- Live Swiggy data (Phase 6.5; login tokens live in backend/.swiggy_tokens.json) ---
# Swiggy needs one of YOUR saved addresses for menus and coupons. Find its id with
# scripts/swiggy_addresses.py (it shows only ids + labels). Empty = live menus can't load.
SWIGGY_ADDRESS_ID = _text("SWIGGY_ADDRESS_ID", "")
# Swiggy's search needs a word to search for, so the home page runs these and merges the results.
LIVE_SEARCH_QUERIES = [word.strip() for word in _text(
    "LIVE_SEARCH_QUERIES", "biryani,thali,pizza,rolls,chinese,maggi,momos").split(",") if word.strip()]

# --- AI Mediator (Phase 6.7, services/ai_mediator.py) -------------------------
# "anthropic" (Claude) or "gemini" (Google). With no key for the chosen provider, "Plan our order"
# still works: it uses the non-AI fallback and says so. Keys are read ONLY from here (backend/.env,
# git-ignored). AI_MODEL is optional: empty = the provider's default below (fast and cheap).
AI_PROVIDER = _text("AI_PROVIDER", "anthropic").lower()
DEFAULT_AI_MODELS = {
    "anthropic": "claude-haiku-5-5",
    "gemini": "gemini-3.5-flash-lite",  # stable, has a free tier, supports JSON-schema output
}
if AI_PROVIDER not in DEFAULT_AI_MODELS:
    raise ValueError(f"AI_PROVIDER must be 'anthropic' or 'gemini', got '{AI_PROVIDER}'. Check backend/.env")
AI_MODEL = _text("AI_MODEL", "") or DEFAULT_AI_MODELS[AI_PROVIDER]
ANTHROPIC_API_KEY = _text("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = _text("GEMINI_API_KEY", "")
AI_TIMEOUT_SECONDS = 20.0  # per call; after that (and the retries) the plan is made without AI
# Retries per AI call (the SDKs wait a little between them). 2 since 18 Dec: Gemini's free tier
# often answers 503 "busy" for a moment, and one retry wasn't always enough.
AI_RETRIES = 2


def ai_key() -> str:
    """The key of the chosen provider ("" = none set)."""
    return GEMINI_API_KEY if AI_PROVIDER == "gemini" else ANTHROPIC_API_KEY


def ai_available() -> bool:
    return bool(ai_key())


# --- Safety switch for real orders ---
# Keep false. Since Phase 6 nothing can send an order anywhere, whatever this says: providers are
# read-only (no "place order" method) and orders are simulated in our own database. The flag stays
# so /api/health shows it, and so any future real-order code would have to pass it.
ALLOW_REAL_ORDERS = _flag("ALLOW_REAL_ORDERS", "false")

# --- Database ----------------------------------------------------------------
# A relative path is relative to backend/, so it doesn't matter where you start the server from.
_db_file = Path(_text("DB_FILE", "squadsync.db"))
DB_PATH = _db_file if _db_file.is_absolute() else BACKEND_DIR / _db_file
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

# --- Mock login ----------------------------------------------------------------
MOCK_OTP = _text("MOCK_OTP", "1234")

# --- Mock fees (whole rupees) --------------------------------------------------
DELIVERY_FEE = int(_text("DELIVERY_FEE", "30"))
PLATFORM_FEE = int(_text("PLATFORM_FEE", "6"))
GST_PERCENT = int(_text("GST_PERCENT", "5"))  # GST on the food total only

# --- Distance ------------------------------------------------------------------
# Roads wind, so a rider covers more than the straight line between two points.
# 1.35 = roads are about 35% longer. Used for the distance we show AND for the ETA.
ROAD_FACTOR = _number("ROAD_FACTOR", "1.35", 1.0, 3.0)

# Mock data only (UI Step 3): when the delivery pin is far from campus, move the fictional mock
# restaurants (in memory) so they sit around the pin, each at the same distance and direction as
# from the campus centre. false = far pins get no mock restaurants ("use live mode").
MOCK_FOLLOWS_LOCATION = _flag("MOCK_FOLLOWS_LOCATION", "true")

# --- TomTom (address search + reverse geocoding, later live traffic) -----------
# Empty key = feature off: the map, the pin and GPS still work, labels fall back to
# "Pinned location (lat, lng)". The key stays on the server: the browser only talks to our API.
TOMTOM_API_KEY = _text("TOMTOM_API_KEY", "")
# Most TomTom calls per day, all APIs together. Each API also stops at its free MONTHLY amount / 30
# per day (services/tomtom.py), because TomTom's free tier is counted per API per month.
TOMTOM_DAILY_CAP = int(_number("TOMTOM_DAILY_CAP", "2000", 0, 100000))

# --- Demo helpers --------------------------------------------------------------
DEMO_CLOCK = _text("DEMO_CLOCK", "")        # e.g. "21:05" = pretend the server started at 9:05 PM
DEMO_SPEED = int(_text("DEMO_SPEED", "60"))  # delivery simulation speed (60 = 1 minute per second)

# --- Hosting: Docker image / Render (README "Deploy to Render") ------------------
# The built React app (frontend/dist) for FastAPI to serve at the same address as the API.
# Empty = don't serve it (local development uses Vite on :5173). The Dockerfile sets it.
# Like DB_FILE, a relative path is relative to backend/ (e.g. ..\frontend\dist).
_frontend_dist = _text("FRONTEND_DIST", "")
FRONTEND_DIST = str(BACKEND_DIR / _frontend_dist) if _frontend_dist and not Path(_frontend_dist).is_absolute() else _frontend_dist
# Passcode for the WHOLE site: every page and every /api call except /api/health (Render's health
# check). Empty = no passcode (local development). Competition rules forbid showing the prototype
# publicly, so on Render it is required (see check_render_safety below).
SITE_PASSCODE = _text("SITE_PASSCODE", "")
# Signs the "passcode entered" cookie. Empty = a new random secret on each start, so everyone types
# the passcode again after a restart. render.yaml lets Render generate a lasting one.
SITE_SECRET = _text("SITE_SECRET", "")
# Render sets RENDER=true in every service it runs.
ON_RENDER = "RENDER" in os.environ


def check_render_safety(on_render: bool, data_mode: str, site_passcode: str) -> None:
    """On Render: fictional mock data only (the image has no Swiggy login or recordings, and nothing
    from Swiggy may be shown publicly), and never without a passcode. Stops the server otherwise."""
    if not on_render:
        return
    if data_mode not in ("mock", "replay"):
        raise ValueError(f"DATA_MODE={data_mode} is not allowed on Render: only DATA_MODE=mock. Check the service's environment.")
    if not site_passcode:
        raise ValueError("SITE_PASSCODE is empty: on Render the site must have a passcode. Set it in the service's environment.")


check_render_safety(ON_RENDER, DATA_MODE, SITE_PASSCODE)
