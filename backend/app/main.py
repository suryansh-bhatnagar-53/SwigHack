"""FastAPI entry point: creates the app, plugs in the route files, and has the health check.

Run (from backend/):   .venv\\Scripts\\python -m uvicorn app.main:app --reload --port 8000
API docs:              http://127.0.0.1:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse

from sqlmodel import Session

from . import config
from .db import create_db_and_tables, engine
from .providers import get_provider
from .providers.base import DataProvider
from .routes import assistant, auth, carts, discovery, geo, lobby, orders
from .services import clock, tomtom
from .services.campus import get_campus
from .services.demo_users import demo_logins_allowed, seed_demo_users


class HideQueryStrings(logging.Filter):
    """Uvicorn's access log prints every request URL. Query strings can hold typed addresses
    (/api/geo/search?q=…) and pin coordinates (?lat=&lng=), so the log shows the path only."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3 and isinstance(record.args[2], str):
            record.args = (*record.args[:2], record.args[2].split("?", 1)[0], *record.args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(HideQueryStrings())


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()  # runs once when the server starts
    if demo_logins_allowed():  # the 3 demo users for the login page's demo buttons
        with Session(engine) as session:
            seed_demo_users(session)
    yield


app = FastAPI(
    title="SquadSync API",
    version="0.1.0",
    description="Group food ordering for hostellers, within gate times and budgets. Prototype: mock data or read-only Swiggy data, no real orders or payments.",
    lifespan=lifespan,
)

# One router file per area. Each teammate owns different files, so this list rarely changes.
app.include_router(auth.router)
app.include_router(discovery.router)
app.include_router(geo.router)
app.include_router(lobby.router)  # before carts: "/carts/lobby" must never be read as a cart code
app.include_router(carts.router)
app.include_router(orders.router)
app.include_router(assistant.router)  # Apka AI (C3)


@app.exception_handler(NotImplementedError)
async def not_implemented_handler(request: Request, exc: NotImplementedError):
    """Unbuilt features (e.g. live mode before Phase 6.5) answer 501 with a clear message, not a crash."""
    return JSONResponse(status_code=501, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def root():
    """Opening the backend address in a browser shows the API docs instead of a 404."""
    return RedirectResponse("/docs")


@app.get("/api/health", tags=["health"])
def health(provider: DataProvider = Depends(get_provider)):
    """Is the backend up, which data mode is it in, and what time does the app think it is?"""
    centre = get_campus().centre
    # Only counted for mock data: in live mode this would cost 7 Swiggy searches per health check.
    restaurants_available = len(provider.list_restaurants(centre.lat, centre.lng)) if provider.name == "mock" else None

    current = clock.now()
    return {
        "status": "ok",
        "app": "SquadSync",
        "data_mode": provider.name,
        "allow_real_orders": config.ALLOW_REAL_ORDERS,
        "server_time": clock.format_time(current),
        "server_date": current.strftime("%a %d %b"),
        "demo_clock": clock.is_demo_clock(),
        "restaurants_available": restaurants_available,
        # TomTom (address search): on when a key is set; calls today per API, for the daily cap
        "tomtom": {"enabled": bool(config.TOMTOM_API_KEY), "calls_today": tomtom.calls_today()},
    }
