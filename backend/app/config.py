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
DATA_MODE = _text("DATA_MODE", "mock").lower()  # "mock" = JSON files, "live" = Swiggy MCP
if DATA_MODE not in ("mock", "live"):
    raise ValueError(f"DATA_MODE must be 'mock' or 'live', got '{DATA_MODE}'. Check backend/.env")

# --- Safety switch for real orders (see providers/swiggy_mcp_provider.py) ---
# Default false. Even when true, the host must also confirm on the final screen.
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

# --- Demo helpers --------------------------------------------------------------
DEMO_CLOCK = _text("DEMO_CLOCK", "")        # e.g. "21:05" = pretend the server started at 9:05 PM
DEMO_SPEED = int(_text("DEMO_SPEED", "60"))  # delivery simulation speed (60 = 1 minute per second)
