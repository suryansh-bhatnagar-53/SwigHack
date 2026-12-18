"""SwiggyMCPProvider: real restaurants and menus from Swiggy's MCP server, READ-ONLY (Phase 6.5).

    DATA_MODE=live    Ask Swiggy (mcp_client.py: only read-only tools are allowed). Every answer
                      is recorded to app/data/live_fixtures/. If Swiggy can't answer, use the
                      recording; if there is none, use mock data.
    DATA_MODE=replay  Only the recordings: no network at all (e.g. the login expired mid-demo).

Every restaurant and dish says where it came from (data_source), so the page badge can say
"Live Swiggy data", "Replay" or "Mock data".

Which Swiggy tool answers what (names and inputs from docs/swiggy_mcp_tools.md):
    list_restaurants   search_restaurants, once per word in LIVE_SEARCH_QUERIES (Swiggy's search
                       needs a word), at the delivery spot's coordinates; results merged
    search_restaurants search_restaurants for one word ("Plan our order", Phase 6.7); a word that
                       was never recorded is looked up in all recorded searches (replay offline)
    get_menu           get_restaurant_menu, all pages, with SWIGGY_ADDRESS_ID (Swiggy needs it)
    get_restaurant     the menu's restaurant{} block, plus the distance from the latest search
    get_menu_extras    "+N more on Swiggy" per section, and fetch_food_coupons
    (no place_order)   orders are simulated in our own database; nothing is ever sent to Swiggy

Caching (real time, not the demo clock): every answer is kept 5 minutes. The cart screen polls
every 2.5 s and asks for its restaurant each time; the cache means Swiggy hears from us at
most once per 5 minutes per search word, menu and coupon list.
"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Optional

from .. import config
from ..schemas import MenuExtras, MenuItem, Restaurant
from . import swiggy_mapping as mapping
from .base import DataProvider, text_matches
from .live_fixtures import Fixtures
from .mcp_client import McpClient, McpError, ToolError
from .mock_provider import MockProvider

log = logging.getLogger("squadsync.swiggy")

CACHE_SECONDS = 5 * 60
# After a network or login failure, use recordings for a minute instead of making every page
# wait for Swiggy to time out again.
SWIGGY_DOWN_SECONDS = 60
# If Swiggy refuses again right after a rest (e.g. HTTP 429 "too many requests"), retrying every
# minute keeps its limit from ever resetting: each failure in a row doubles the rest, up to 10 min.
# One live answer resets it to a minute.
SWIGGY_DOWN_MAX_SECONDS = 10 * 60
MENU_PAGE_SIZE = 8  # categories per page: the most get_restaurant_menu allows
MAX_MENU_PAGES = 4  # 32 categories is plenty for one restaurant

Answer = Optional[tuple[object, str]]  # (Swiggy's data, "live" | "replay"), or None = nothing


class SwiggyMCPProvider(DataProvider):
    def __init__(self, mode: str = "live", client: Optional[McpClient] = None, fixtures: Optional[Fixtures] = None):
        self.name = mode  # "live" or "replay": shown in /api/health
        self.mode = mode
        self._client = client or McpClient()
        self._fixtures = fixtures or Fixtures()
        self._mock = MockProvider()  # the last fallback, and carts left over from mock mode
        self._cache: dict[tuple, tuple[float, Answer]] = {}
        self._seen: dict[str, Restaurant] = {}  # id -> restaurant from the latest search (it has the distance)
        self._swiggy_down_until = 0.0
        self._failures_in_a_row = 0

    def _rest_seconds(self) -> int:
        """How long the CURRENT rest is: 60 s, 120 s, 240 s, ... up to SWIGGY_DOWN_MAX_SECONDS."""
        if self._failures_in_a_row == 0:
            return SWIGGY_DOWN_SECONDS
        return min(SWIGGY_DOWN_SECONDS * 2 ** (self._failures_in_a_row - 1), SWIGGY_DOWN_MAX_SECONDS)

    # --- DataProvider -------------------------------------------------------------------
    def list_restaurants(self, lat: float, lng: float) -> list[Restaurant]:
        words = config.LIVE_SEARCH_QUERIES
        # The searches run at the same time, so the home page waits for the slowest, not the sum.
        with ThreadPoolExecutor(max_workers=max(1, len(words))) as pool:
            answers = list(pool.map(lambda word: self._search(word, lat, lng), words))

        found: dict[str, Restaurant] = {}
        for answer in answers:
            if answer is None:
                continue
            data, source = answer
            for raw in data.get("restaurants", []):
                restaurant = mapping.restaurant_from_search(raw, source)
                if restaurant and restaurant.id not in found:  # the same place turns up for several words
                    found[restaurant.id] = restaurant
        if not found:
            log.warning("No Swiggy data or recordings for the home searches: showing mock restaurants.")
            return self._mock.list_restaurants(lat, lng)
        self._seen.update(found)
        return list(found.values())

    def search_restaurants(self, query: str, lat: float, lng: float) -> list[Restaurant]:
        """One Swiggy search (cached, and recorded in live mode). A word nobody searched for while
        recording (e.g. replay offline) is looked up in everything recorded earlier instead."""
        answer = self._search(query, lat, lng)
        if answer is not None:
            data, source = answer
            found = [r for r in (mapping.restaurant_from_search(raw, source) for raw in data.get("restaurants", [])) if r]
        else:
            recorded = self._recorded_restaurants()
            if not recorded:
                log.warning("No Swiggy data or recordings for '%s': searching mock restaurants.", query)
                return self._mock.search_restaurants(query, lat, lng)
            found = [r for r in recorded if text_matches(query, r.name, *r.cuisines)]
        self._seen.update({r.id: r for r in found})  # so the cart can show its distance later
        return found

    def get_restaurant(
        self, restaurant_id: str, lat: Optional[float] = None, lng: Optional[float] = None
    ) -> Optional[Restaurant]:
        """lat/lng only matter for a mock fallback restaurant; Swiggy gives its own distance."""
        if self._is_mock_id(restaurant_id):
            return self._mock.get_restaurant(restaurant_id, lat, lng)
        seen = self._seen.get(restaurant_id)
        menu = self._menu(restaurant_id)
        if menu is None:
            return seen
        data, source = menu
        from_menu = mapping.restaurant_from_menu(data["pages"][0].get("restaurant") or {}, source)
        if from_menu is None:
            return seen
        if seen is None:
            return from_menu
        # The search knows the distance from the user's spot; the menu has the fresher open/closed.
        return seen.model_copy(update={"swiggy": seen.swiggy.model_copy(update={"is_open": from_menu.swiggy.is_open})})

    def get_menu(self, restaurant_id: str) -> list[MenuItem]:
        if self._is_mock_id(restaurant_id):
            return self._mock.get_menu(restaurant_id)
        menu = self._menu(restaurant_id)
        if menu is None:
            return []
        data, source = menu
        items, _ = mapping.menu_items(_categories(data), restaurant_id, source)
        return items

    def get_menu_extras(self, restaurant_id: str) -> MenuExtras:
        if self._is_mock_id(restaurant_id):
            return MenuExtras()
        menu = self._menu(restaurant_id)
        more = mapping.menu_items(_categories(menu[0]), restaurant_id, menu[1])[1] if menu else {}
        coupons = self._coupons(restaurant_id)
        return MenuExtras(more_per_section=more, coupons=mapping.coupons_from(coupons[0]) if coupons else None)

    # --- One Swiggy call each -------------------------------------------------------------
    def _search(self, word: str, lat: float, lng: float) -> Answer:
        # Swiggy rate-limits us (HTTP 429), so we search from a ~1 km grid point: every spot on
        # campus near it shares one cached search. Distances may be off by up to ~0.7 km, about
        # Swiggy's own rounding (it often says "3 km" or "5 km").
        lat, lng = round(lat, 2), round(lng, 2)
        arguments = {"query": word, "latitude": lat, "longitude": lng}
        # Cached per word AND grid point, but recorded per word only: never a location.
        return self._answer("search", word, lambda: self._client.call_tool("search_restaurants", arguments), (lat, lng))

    def _menu(self, restaurant_id: str) -> Answer:
        def all_pages():
            pages = []
            for page in range(1, MAX_MENU_PAGES + 1):
                data = self._client.call_tool(
                    "get_restaurant_menu",
                    {"restaurantId": restaurant_id, "addressId": _address_id(), "page": page, "pageSize": MENU_PAGE_SIZE},
                )
                pages.append(data)
                if not data.get("hasMore"):
                    break
            return {"pages": pages}

        return self._answer("menu", restaurant_id, all_pages)

    def _coupons(self, restaurant_id: str) -> Answer:
        def ask():  # _address_id() inside, so a missing id counts as a failed call (falls back)
            return self._client.call_tool("fetch_food_coupons", {"restaurantId": restaurant_id, "addressId": _address_id()})

        return self._answer("coupons", restaurant_id, ask)

    # --- Cache -> Swiggy (and record) -> recording ----------------------------------------
    def _answer(self, kind: str, key: str, ask_swiggy: Callable[[], object], place: tuple = ()) -> Answer:
        cache_key = (kind, key, *place)
        hit = self._cache.get(cache_key)
        if hit and time.monotonic() < hit[0]:
            return hit[1]
        answer, keep_seconds = self._fetch(kind, key, ask_swiggy)
        self._cache[cache_key] = (time.monotonic() + keep_seconds, answer)
        return answer

    def _fetch(self, kind: str, key: str, ask_swiggy: Callable[[], object]) -> tuple[Answer, float]:
        if self.mode == "live" and time.monotonic() >= self._swiggy_down_until:
            try:
                data = ask_swiggy()
                self._failures_in_a_row = 0
                self._fixtures.save(kind, key, data)
                return (data, "live"), CACHE_SECONDS
            except ToolError as error:  # Swiggy answered, but not this request: others may still work
                log.warning("Swiggy %s '%s': %s. Trying the recording.", kind, key, error)
            except McpError as error:  # network/login trouble or 429: rest Swiggy (longer each time in a row)
                now = time.monotonic()
                if now >= self._swiggy_down_until:  # parallel searches failing together count once
                    self._failures_in_a_row += 1
                    self._swiggy_down_until = now + self._rest_seconds()
                    log.warning("Swiggy unavailable (%s). Using recordings for %d s.", error, self._rest_seconds())
        recorded = self._fixtures.load(kind, key)
        answer = (recorded, "replay") if recorded is not None else None
        # A fallback is kept only a minute in live mode, so live data comes back soon.
        return answer, (CACHE_SECONDS if self.mode == "replay" else SWIGGY_DOWN_SECONDS)

    def _recorded_restaurants(self) -> list[Restaurant]:
        """Every restaurant in every recorded search (no network), each once."""
        found: dict[str, Restaurant] = {}
        for data in self._fixtures.load_all("search"):
            for raw in data.get("restaurants", []):
                restaurant = mapping.restaurant_from_search(raw, "replay")
                if restaurant and restaurant.id not in found:
                    found[restaurant.id] = restaurant
        return list(found.values())

    def _is_mock_id(self, restaurant_id: str) -> bool:
        """Mock ids look like "r-momo-lab"; Swiggy's are numbers. A mock id here is a cart left over
        from mock mode, or a mock restaurant shown because Swiggy and the recordings had nothing."""
        return self._mock.get_restaurant(restaurant_id) is not None


def _categories(menu_data: dict) -> list[dict]:
    return [category for page in menu_data["pages"] for category in page.get("categories") or []]


def _address_id() -> str:
    if not config.SWIGGY_ADDRESS_ID:
        raise ToolError("SWIGGY_ADDRESS_ID is empty in backend/.env (find it with scripts/swiggy_addresses.py)")
    return config.SWIGGY_ADDRESS_ID
