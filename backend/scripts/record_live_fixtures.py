"""Record real Swiggy answers for DATA_MODE=replay, before recording the demo. Read-only.

Run from backend/ (after scripts/swiggy_login.py, with SWIGGY_ADDRESS_ID in .env):
    .venv\\Scripts\\python scripts/record_live_fixtures.py              # campus centre, 15 menus
    .venv\\Scripts\\python scripts/record_live_fixtures.py sai-hostel-boys --menus 25

It runs the home page's searches (LIVE_SEARCH_QUERIES) from a campus spot, then saves the menu
and coupons of the first N open restaurants. Live mode also records everything it shows, so
browsing the app in live mode before the demo works too. Files go to app/data/live_fixtures/
(git-ignored). Then set DATA_MODE=replay to demo without the network.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "app" imports from backend/
from app.providers.swiggy_mcp_provider import SwiggyMCPProvider  # noqa: E402
from app.services.campus import find_spot, get_campus  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Record Swiggy answers for DATA_MODE=replay (read-only).")
    parser.add_argument("spot", nargs="?", help="campus spot id to search from (default: campus centre)")
    parser.add_argument("--menus", type=int, default=15, help="how many open restaurants' menus to save")
    parser.add_argument("--pause", type=float, default=4.0, help="seconds between restaurants (Swiggy rate-limits)")
    args = parser.parse_args()

    where = find_spot(args.spot) if args.spot else get_campus().centre
    if where is None:
        sys.exit(f"No campus spot '{args.spot}'. Spot ids are in app/data/campus.json.")

    provider = SwiggyMCPProvider(mode="live")
    restaurants = provider.list_restaurants(where.lat, where.lng)
    sources = {r.data_source for r in restaurants}
    if sources != {"live"}:
        sys.exit(f"Swiggy didn't answer live (got {sources}). Run scripts/swiggy_login.py and try again.")
    print(f"Searches saved: {len(restaurants)} restaurants.")

    open_ones = [r for r in restaurants if r.swiggy.is_open][: args.menus]
    for number, restaurant in enumerate(open_ones, start=1):
        time.sleep(args.pause)  # Swiggy answers HTTP 429 (too many requests) if we go too fast
        dishes = provider.get_menu(restaurant.id)
        provider.get_menu_extras(restaurant.id)  # coupons
        live = bool(dishes) and all(d.data_source == "live" for d in dishes)
        note = "" if live else "  (NOT recorded live: Swiggy didn't answer; run again later)"
        print(f"{number:>2}/{len(open_ones)}  {restaurant.name}: {len(dishes)} dishes{note}")
    print("Done. Set DATA_MODE=replay in backend/.env to use these without the network.")


if __name__ == "__main__":
    main()
