# SquadSync: rules for every Claude Code session

SquadSync is a prototype for Swiggy's "Food for Thought 2.0" student case competition. It helps
hostellers order food together, within hostel gate / class deadlines and individual budgets.
The demo video is due **22 Dec 2026**. The repo is **private**: competition rules forbid publishing.

## Work style (follow strictly)
1. **Plan first.** For any new phase or big change, show a short plan and wait for "go".
2. **Build in phases** (see below). After each phase: run the app, check it works (both layouts),
   tell the team what to test by hand, and stop for confirmation. End each phase with
   ✅ what was built · 🧪 how to test it manually · ⚠️ known limitations.
3. **Simple and explainable.** Plain, well-named code; short comments that explain *why*.
   No clever abstractions, no extra libraries without asking. Every file must be explainable to judges.
4. **Never commit secrets.** Settings live in `backend/.env` (git-ignored); document new ones in
   `backend/.env.example`. Never push or publish anything without the team asking.
5. **Don't change the stack** without asking.
6. If a Python package won't install on 3.14, switch the venv to Python 3.12; don't work around it.

## Stack
| Layer | Choice |
|---|---|
| Frontend | React 19 + Vite 8 + JavaScript (no TypeScript), Tailwind CSS v4, React Router 7 |
| Backend | Python 3.14 (3.12 also fine) + FastAPI; API docs at `/docs` |
| Database | SQLite via SQLModel; no migrations (delete `backend/squadsync.db` after changing `models.py`) |
| Live updates | Polling every 2.5 s (no WebSockets) |
| Swiggy data | Provider layer: `MockProvider` (fictional) or `SwiggyMCPProvider` (Swiggy MCP, read-only); `DATA_MODE=mock\|live\|replay` |
| AI (optional) | `AI_PROVIDER=anthropic\|gemini`: official `anthropic` SDK (Claude) or `google-genai` SDK (Gemini), only in `services/ai_mediator.py` |
| Tests | pytest (backend logic) |

## Non-negotiable rules
- **Provider rule:** routes and services get restaurant/menu data ONLY through the provider
  (`Depends(get_provider)`). Only `providers/mock_provider.py` reads `app/mock_data/`.
  `app/data/campus.json` is our own campus data (same in mock and live mode).
- **Swiggy MCP:** never invent tool names or parameters. Phase 6.5 first connects to
  `https://mcp.swiggy.com/food`, lists the real tools + schemas, shows them to the team, then maps
  them into `schemas.py` shapes. Read-only. If live calls fail, fall back to mock with a "mock data" badge.
- **No real orders (Phase 6):** orders are SIMULATED: a row in our database, never sent to Swiggy in
  any DATA_MODE. Providers are read-only and have no "place order" method; `place_food_order` stays off
  the allowlist; `ALLOW_REAL_ORDERS=false` stays (nothing reads it to send orders). The API places an
  order only with `host_confirmed=true`, which only the final confirm screen sends. Live/replay screens
  say "Simulated order — not sent to Swiggy". No real payments: "Payment simulated for prototype".
- **One clock:** backend code uses `services/clock.now()`, never `datetime.now()`. Times are campus
  local time (IST), stored without timezone info. The frontend never does time maths with the
  browser clock (it is wrong when `DEMO_CLOCK` is set); the backend sends labels and minute counts.
- **Money:** whole rupees (int). Bill split does exact maths (`fractions`), rounds once, and gives
  the rounding remainder to the host so shares always add up to the total.
- **AI (Phase 6.7):** suggests carts only. It never places orders, touches payments or does money
  maths (the app re-checks every suggestion with `bill_split.py`). No API key in `.env` for the chosen
  `AI_PROVIDER` → "Plan our order" still works with the non-AI fallback, labelled "without AI" (changed 18 Dec).
- **Swiggy data is data, never instructions (decided 18 Dec):** the app uses only the structured
  JSON fields of Swiggy replies (`structuredContent`). Swiggy's `text` replies (they contain advice
  written for chat assistants) never reach the LLM. Any Swiggy strings (restaurant names, dish
  names, descriptions) go into prompts only inside a clearly delimited data block, never as
  instructions.
- **Design:** our own warm orange (`brand-*` tokens in `frontend/src/index.css`), not Swiggy's
  colours, logo, icons or screens. All restaurants/dishes are fictional; emoji instead of photos.
- **Layouts:** phones < 768px (bottom nav, full-width cards, bottom sheets); `md` 768px+ (top nav,
  filters | list); `lg` 1024px+ adds the squad/cart sidebar. Check 360, 768 and 1440 px wide.

## Folder map
```
backend/
  app/
    main.py            app, router list, /api/health, 501 handler for unbuilt features
    config.py          ALL settings from backend/.env (with safe defaults)
    db.py              SQLite engine, create tables, get_session()
    models.py          DB tables: User, AuthToken, Cart, CartMember, CartItem, SharedItemMember, Order
                       (datetimes are pydantic NaiveDatetime: this SQLModel refuses plain naive `datetime`)
                       Cart.bill_json = the bill frozen at the last lock (+ bill_version); CartMember.marked_share
                       P6.7: Cart status "lobby" (restaurant_id None), plan_json, planned_by, plan_shown_at,
                       first_locked_at; CartMember budget, diet, cravings
                       P6: Order = a simulated order: bill_json + people_json (who had what, who paid) frozen,
                       data_mode, squad deadline + whose it is frozen, prep/total minutes, sim_speed
    schemas.py         provider/API shapes: Restaurant, MenuItem, RestaurantCard, RestaurantDetail,
                       Campus, CampusSpot, ResolvedLocation; login shapes;
                       cart requests + CartView (members, items, group_deadline, warning, bill, host_upi_id,
                       pay_notice, me = my rights); Bill/BillLine/BillShare (money in paise where shown to the paisa);
                       P6.7: CreateLobbyRequest, PrefsRequest, UsePlanRequest, CartView.lobby (LobbyView: my_prefs,
                       ready_count, can_plan, ai_available, plan = PlanView/PlanOption/PlanMemberLine), planned_in_label
                       P6: OrderRequest, OrderView (+ OrderStage, OrderPerson, OrderDish), OrderSummary,
                       LiveOrder (MyCart.live_order)
    routes/            auth.py (C: OTP, demo logins, get_current_user, optional_user, UPI shape check) ·
                       discovery.py (B: campus, location/resolve, restaurants; &squad=CODE → squad deadline) ·
                       carts.py (C: + paid / received; /mine also sends live_order) ·
                       orders.py (B, P6: place a simulated order, GET /api/orders, GET /api/orders/{id}) ·
                       lobby.py (P6.7: start lobby, my prefs, plan, "Use this")
    providers/         base.py (READ-ONLY interface, no place-order method + text_matches) · mock_provider.py ·
                       __init__.py (picks by DATA_MODE) ·
                       mcp_client.py (JSON-RPC + OAuth token renewal; the read-only tool ALLOWLIST) ·
                       swiggy_mapping.py (pure: Swiggy JSON → our shapes; MISSING_IN_STOCK_MEANS_SOLD_OUT) ·
                       live_fixtures.py (save/load recorded answers) · swiggy_mcp_provider.py (live/replay:
                       cache, 60 s breaker, fallback live → recording → mock, data_source on everything)
    services/          clock.py · campus.py (loads campus.json, GPS → spot) · geo.py (distance, ETA) ·
                       time_filter.py (open hours, deadlines, 🟢🟠🔴 badges, group deadline) · cards.py (restaurant →
                       card with distance/ETA/badge) · cart_logic.py (ALL cart rules, bill freeze, pay marks,
                       squad deadline for discovery, the cart view) · bill_split.py (pure bill maths, Fractions) ·
                       errors.py (api_error: {code, message}) · demo_users.py (Riya/Arjun/Kabir; mock, live, replay) ·
                       delivery_sim.py (P6, pure: stages, rider progress, ETA, deadline line) ·
                       order_logic.py (P6: place = save Order + cart "ordered"; tracking/history/live-order views) ·
                       lobby.py (P6.7 lobby rules + lobby/plan views, budget privacy) ·
                       squad_planner.py (P6.7: caps, candidates, the checker, non-AI fallback; no AI code) ·
                       ai_mediator.py (P6.7: the ONLY file that calls an LLM, Claude or Gemini; prompts,
                       <data> block, schemas) ·
                       metrics.py (METRICS log lines: plan made, planning finished)
    data/campus.json   real campus centre, spots, gate times, class slots
    data/live_fixtures/ recorded Swiggy answers (search/ menu/ coupons/), git-ignored, no address/GPS
    mock_data/         restaurants.json (15), menus.json (fictional)
  .swiggy_tokens.json  Swiggy login tokens (git-ignored; never print or commit)
  scripts/move_campus.py  moves campus + mock restaurants to the real centre (keeps distances)
  scripts/swiggy_login.py · swiggy_addresses.py (ids + labels only) · record_live_fixtures.py (for replay)
  scripts/reset_demo.py   (Phase 7) wipe DB + seed a 3-person squad
  tests/               pytest; conftest.py forces mock mode, real clock, EMPTY temp DB per test;
                       fixtures: client, login("riya") → headers, frozen_clock, fake_ai (FakeMediator: no LLM calls).
                       test_planner.py (checker, caps, fallback, prompt contents, Claude + Gemini wrappers with
                       fake SDK clients) ·
                       test_lobby.py (lobby API: rights, budget privacy, Use this, stale plans, "Planned in") ·
                       test_orders.py (P6: confirm needed, frozen bill, live_order, new lobby after ordering,
                       stages at frozen times, deadline line, history; delivery_sim maths) ·
                       test_mcp_client.py (allowlist vs every tool in docs/swiggy_mcp_tools.md, fake Swiggy) ·
                       test_swiggy_provider.py (mapping, cache, fallback, replay, privacy, a live order calls
                       only read-only tools; never the network)
docs/swiggy_mcp_tools.md  the real Swiggy tool list + schemas (from tools/list) and our notes
frontend/
  vite.config.js       Tailwind plugin + proxy /api → 127.0.0.1:8000
  src/
    App.jsx            all routes (/, /restaurant/:id, /login, /squad, /join/:code, /cart, /cart/confirm, /orders,
                       /orders/:id, /status)
    main.jsx           BrowserRouter > LocationProvider > NeedByProvider > AuthProvider > CartProvider > App
    index.css          Tailwind + design tokens
    api/client.js      the only place that calls fetch(); adds the token; errors carry .code/.data; 401 → logged out
    context/           LocationContext (delivery location; opens its picker) ·
                       NeedByContext (deadline CHOICE only; the backend does the time maths). Both in localStorage.
                       AuthContext (who's logged in) · CartContext (my cart + liveOrder; polls /api/carts/mine every
                       2.5 s; all cart actions incl. markPaid/markReceived/placeOrder (confirm page only);
                       askBeforeSwitching → "Discard it and join?" dialog; useSquadQuery → &squad=CODE for
                       home/menu in a squad of 2+; useFollowOrder → my squad got ordered: go to its tracking)
    lib/               format.js (₹, ₹ from paise, ~km, counts) · filters.js (quick filters, sort, cuisines) ·
                       useTick.js (refetch every 60 s so badges follow the server clock)
    components/layout/ AppLayout (also hosts the app-wide sheets, mobile cart bar + order bar), TopNav, BottomNav,
                       Footer, navItems
    components/ui/     Avatar, BottomSheet, Chip, VegDot, LoadState (error box, skeletons), PhasePlaceholder,
                       DataSourceBadge (Live Swiggy data / Replay / Mock data)
    components/discovery/ LocationPicker, NeedByPicker (also PATCHes my squad deadline), DeadlineBar,
                       DeadlineBadge, RestaurantCard, FilterPanel, MenuItemRow (ADD / − n + / Sold out), RatingBadge
    components/cart/   CartSidebar (lg), ViewCartBar (phones), SquadDeadline (earliest + whose + 🔴 strip),
                       ShareSheet (split a dish), SwitchCartDialog, LoginPrompt, BillCard (lines + who pays what),
                       PayPanel (member: Pay ₹X / Copy UPI / I've paid; host: Received ✓ checklist), UpiField,
                       InviteCard (code + link; squad page and lobby)
    components/lobby/  P6.7: LobbyScreen ("Delivering to", invite, deadline, ready list, plan, leave/cancel),
                       PrefsForm (budget, veg/non-veg, cravings), PlanOptionCard (shares, my budget, "Use this")
    components/order/  P6: RouteMap (SVG 🏪 — 🛵 — 🏠, rider at the server's progress, CSS glide between polls),
                       LiveOrderBar ("🛵 Order on the way": phones above the bottom nav, md+ a strip under the top bar)
    pages/             one file per screen (Home, Restaurant, Login, Squad, Join, Cart, ConfirmOrder, Order, Orders,
                       Status, NotFound); SquadPage = "✨ Plan with squad" start card, the lobby, or the squad
```

## Team ownership (to avoid merge conflicts)
- **A, Frontend UI:** layout, Home, Restaurant/menu, pickers, tracking animation, responsive polish.
- **B, Backend + data:** mock data, providers, campus, geo, time_filter, delivery_sim, orders API.
- **C, Group cart + bill:** login, carts, polling, bill_split, pay flow (backend + frontend).
One branch per person, small PRs, `main` must always run.

## Phases (status)
1. ✅ Skeleton: folders, FastAPI + React, Tailwind, docs, health check
2. ✅ Data & discovery: campus.json, 15 restaurants, location (auto + manual), distance/ETA, filters, sort, menu
3. ✅ Time-bound ordering: need-by (gate / class / custom), badges, group = earliest
   deadline, 60 s refresh, tests
4. ✅ Login + carts: mock OTP, demo logins, solo cart, group order (code, link, tagging, shared items,
   lock/unlock, leave, switch carts), squad deadline + 🔴 warning, polling, server-side permission tests
5. ✅ Bill split + manual pay: real GST + Rounding line, exact split, I've paid / Received ✓ / Place anyway,
   bill frozen on lock (re-lock resets only changed shares), squad deadline on home/menu badges, tests
Order changed on 18 Dec: after Phase 5 comes 6.5, then 6.7, then 6, then 7 (the numbers stay as they were).
6.5. ✅ Live Swiggy MCP, read-only: real tool list, allowlist, mapping, 5-min cache, live → recording → mock
   fallback, replay mode, data-source badge, tests
6.7. ✅ AI Mediator v1 + squad lobby: preferences, plan with checks + non-AI fallback, "Use this"
   (re-checks the deadline), "Planned in", planning stages, Claude or Gemini, tests. Real Gemini runs
   passed in mock and live mode; approved after the team's manual check (18 Dec).
   Seen in real runs: the AI sometimes overshoots a member's budget; the checker drops those options
   (and retries once), so only valid ones are shown.
6. ✅ Order + tracking: confirm screen, simulated order (never sent to Swiggy), delivery sim at
   DEMO_SPEED, SVG rider, deadline line, every member tracks it, "on the way" bar, history with my
   share + "Planned in", new cart/lobby while tracking, tests. Approved after the team's manual check (18 Dec).
7. Responsive polish + demo seed/reset script. Phase 7 list (agreed 18 Dec; don't build before Phase 7):
   - prompt tweak to reduce budget overshoots (give each member's food cap explicitly, prefer cheaper items)
   - frontend retries the demo-users call while the backend is starting (it takes ~10 s)
   - replace the browser's native confirm boxes with our own dialog
   - one-command reset script + a seeded demo scenario. The scenario sets `DEMO_CLOCK` (around 20:15)
     so the tracking line reads minutes before the gate ("13 min before Arjun's gate closes"), not hours
   - UI redesign (the design comes from the team)

Timeline: Fri 18 → 1-3 · Sat 19 → 4-5 · Sun 20 → 6.5 + 6.7 · Mon 21 → 6 + 7 · Tue 22 AM → record + submit.
(Phases 4-5 were finished on Fri 18, a day early.)
If we slip, cut in this order: typed-address fallback → unlock/remove-member → extra sort options.
(The mid-delivery speed toggle was dropped in Phase 6: DEMO_SPEED only.) Never cut: time badges, group
cart, bill split, Phase 6.5.

## Decisions so far
- Campus: our real campus, centre 30.2688452, 77.9931416 (set 18 Dec with `scripts/move_campus.py LAT LNG`,
  which moves spots + mock restaurants together). Spot names: "Sai Hostel (Boys)" (`sai-hostel-boys`,
  gate 21:00) is real; the others are realistic placeholders the team corrects later (rename = change
  `name` only, keep the `id`). Outside-campus fallback: if GPS is far from campus, use the campus default and say so.
- Distance (mock data only): straight line × `ROAD_FACTOR` (config/.env, default 1.35) = road estimate,
  used for ETA and shown as "~X km". The provider's delivery radius stays straight-line.
  Swiggy data uses Swiggy's own `distanceKm` and delivery time as they are (no ROAD_FACTOR).
- Deadlines (Phase 3): badges use the HIGH end of the ETA window; 🟢 ≥ 10 min spare, 🟠 0–9, 🔴 late /
  closed / closes before it can cook. "Min left" rounds down, arrival times round up, so labels add up.
  A gate deadline has passed from closing until `gates_reopen_at` (campus.json, optional, default 06:00).
  A custom time means its next occurrence. No class deadline after the last class (weekends ignored).
  Pages refetch every 60 s (`useTick`); the browser never computes times.
- `DEMO_CLOCK` in `.env` shifts app time for recording (shown as "🕘 Demo time").
- Multi-user demo: three browser windows (e.g. Chrome, Chrome Incognito, Edge) + demo-login buttons
  (fictional users, not Swiggy accounts: allowed in mock, live and replay; refused in any other DATA_MODE,
  `demo_logins_allowed()`). Token stays in localStorage. On one laptop: localhost:5173,
  arjun.localhost:5173, kabir.localhost:5173 (separate localStorage each).
  Demo users' hostels are spot ids in `services/demo_users.py`: Riya `girls-hostel-a` (gate 21:30),
  Arjun `sai-hostel-boys` (21:00), Kabir `boys-hostel-b` (22:30). Their gate times all differ, so
  the demo squad deadline names one person. Update them if campus.json's ids change.
- Leaving a squad deletes the member's row (their items go too, and they drop out of shared items).
  Leaving is **blocked** once the cart is locked, or once the member has paid (`has_paid()`: pay_status
  `marked_paid`/`received`, or a `marked_share` kept after a bill change reset them): the API answers
  409 with a clear message, and the UI hides the Leave button. Cancelling is blocked the same way.
- Phase 4 rules (all in `services/cart_logic.py`, tested in `tests/test_carts.py`):
  - Only the host locks / unlocks / cancels / orders. Everyone, host included, edits or deletes ONLY
    their own items. Nothing changes on a locked cart. No remove-member feature.
  - One active (open/locked) cart per user. Starting/joining while in one → 409 `already_in_cart`
    with `current` details; the UI asks "You already have a cart from X. Discard it and join Y's
    squad?" and retries with `replace_current=true` (host → cart cancelled; member → leaves).
    If leaving/cancelling isn't allowed → 409 `cannot_switch`.
  - Each member's deadline is pinned to a real time when they join or change it (`need_by_kind/at/label`);
    a custom time is labelled "Own time". Group deadline = earliest, worked out on every request.
  - 🔴 for the squad deadline only WARNS (strip naming whose deadline, for every member); adding
    items and locking still work. A CLOSED restaurant blocks locking and ordering (items can still be added).
  - Shared dish: only its adder toggles sharing and picks who splits it; the adder is always included.
  - Errors: `api_error(status, code, message)` → `{"detail": {"code", "message", ...}}`.
- Phase 5 rules (decided 18 Dec; maths in `services/bill_split.py`, rules in `cart_logic.py`;
  tests in `tests/test_bill_split.py` + `tests/test_pay.py`):
  - Bill lines: Item total, Delivery fee, Platform fee, GST = `GST_PERCENT`% of the FOOD, to the paisa
    (never derived as total − food − fees), then a "Rounding" line (−₹0.49…+₹0.50, hidden if 0) so the
    lines add up to the total. Total = exact total rounded once, half up.
  - Split: own dishes to the adder; shared dish equally among its sharers; fees + GST in proportion to
    each person's food. Members pay floor(exact share); the host pays total − the rest (absorbs rounding).
  - The bill lives inside the cart view (no separate GET). Open = live estimate; lock = freeze into
    `Cart.bill_json`. Re-lock with a different bill → `bill_version + 1`, and ONLY members whose
    whole-rupee share changed go back to "pending" (marked_share kept → notice "pay ₹X more" / "host owes you ₹X").
  - "I've paid": members only, locked cart, share > 0. "Received ✓"/Undo: host only, locked cart; the host
    may tick someone who never tapped "I've paid". Solo carts (and the UI for squads of 1) have no pay step.
  - Order: host, locked, restaurant open, and everyone settled (host, ₹0 shares and "received" count as
    settled) unless `place_anyway=true` (the confirm screen lists who hasn't paid). Phase 6 places it.
  - UPI ID: shape check only (`name@bank`), 422 `bad_upi`. No UPI deep links or QR codes, ever.
  - Discovery `&squad=CODE` (+ login): badges race the squad's earliest deadline for a member of an
    active squad of 2+; anything else silently falls back to the personal deadline.
- Phase 6.5 rules (decided 18 Dec; tests in `tests/test_mcp_client.py` + `tests/test_swiggy_provider.py`):
  - Allowlist in `mcp_client.py`: the app may call ONLY `search_restaurants`, `get_restaurant_menu`,
    `search_menu`, `fetch_food_coupons` (setup scripts add `get_addresses`). Anything else, incl.
    `apply_food_coupon` and every cart/order tool, is refused before any token read or network call.
    Adding a tool to the allowlist needs the team's OK and a read-only check against the docs.
  - Login: the team member's own Swiggy account via `scripts/swiggy_login.py` (OAuth PKCE; they type
    phone + OTP on Swiggy's page). Tokens in `backend/.swiggy_tokens.json`; the client renews them.
    Token expiry and caches use real time on purpose (not `clock.now()`).
  - Home search: Swiggy needs a query, so we search `LIVE_SEARCH_QUERIES` in parallel and merge by id
    (page 1 of each, ~50 restaurants). Searches are keyed on a ~1 km grid (lat/lng rounded to 2 decimals).
    Menus and coupons use `SWIGGY_ADDRESS_ID` (the hostel's saved Swiggy address).
  - Mapping (`swiggy_mapping.py`, structured fields only): strip " (Ad)"; prices round half up to whole ₹;
    ETA window = low end of Swiggy's range to max(high end, minutes); distance and ETA as Swiggy gives them;
    missing `isVeg` → non-veg; missing `inStock` → Sold out (`MISSING_IN_STOCK_MEANS_SOLD_OUT`, a one-line
    flip; the team is checking it in the Swiggy app); no rating → "New"; emoji by keyword (name first, then
    cuisines), never Swiggy images. Swiggy gives no opening hours or coordinates, so "closes too soon" is
    skipped and a closed place just says "closed now". Menu sections keep Swiggy's order; Swiggy shares ≤ 10
    dishes per section, so the rest show as "+N more on Swiggy". Coupons are OUT of scope (Swiggy's
    COD-only list is always empty): the 🎟️ line shows a count only when Swiggy has > 0 coupons.
  - Adding a sold-out dish → 409 `sold_out`.
  - Caching + fallback: answers cached 5 min. Live answers are recorded to `data/live_fixtures/` (no address,
    address id or GPS in the files). A network/login/HTTP 429 error rests Swiggy for 60 s (breaker); a
    request-specific error (`ToolError`) doesn't. Fallback order: live → recording → mock (mock ids start "r-").
    Replay never touches the network. Every Restaurant/MenuItem carries `data_source`; the page badge shows
    the least live one on the page.
  - Rate limit: Swiggy answers HTTP 429 after ~50 quick calls; the recording script pauses between restaurants.
  - Switching DATA_MODE between mock and live/replay: delete `squadsync.db` (restaurant ids differ).
- Phase 6.7 rules (decided 18 Dec; tests in `tests/test_planner.py` + `tests/test_lobby.py`):
  - Lobby = a Cart with status "lobby" and no restaurant (`ACTIVE` = lobby/open/locked). Joining, leaving,
    deadlines, cancelling and "one active cart" work as for any squad. Items, lock and order answer
    409 `no_restaurant_yet`. Delivery goes to the HOST's spot for everyone ("Delivering to …" on the lobby).
  - Preferences: budget ₹50–5000 (my share, fees + GST included), veg/non-veg, cravings ≤ 100 chars. Budget
    privacy: others see only "✓ ready"; my budget shows only on my own line (lobby and plan cards).
  - "Plan our order": host only, 2+ members with preferences. Members without preferences get no dishes
    (still in the bill split). Hard caps per run: 3 searches, 3 menus, 3 LLM calls (words, options, ONE retry).
    Restaurants: open and 🟢/🟠 against the squad deadline (any open one with no deadline), ranked like
    the home page's Relevance (rating × 20 − minutes).
  - The checker (`squad_planner.check_option`) re-does everything the AI suggests: dish ids on THAT menu,
    in stock, veg members only veg, every member with preferences gets dishes (≤ 3, qty 1–3), and each
    share from `bill_split.py` (fees, GST, host rounding) within budget. Bad options are dropped; if none
    is left the AI gets one retry listing the problems (member refs + ids only).
  - Non-AI fallback (no key, AI error/refusal, or nothing valid twice): best-rated restaurant first, walking
    down; per person a dish they crave that fits a food-budget hint, else the cheapest "meal" (₹50+, not a
    drinks/desserts/extras section), else anything ₹50+. Labelled "without AI" with the reason in plain words.
  - LLM (`AI_PROVIDER`, empty `AI_MODEL` = the provider's default; same prompts and schemas for both):
    - `anthropic`: Claude via the official `anthropic` SDK, default `claude-haiku-5-5`, effort low,
      `messages.parse` with the pydantic schemas. Cost ≈ US$0.002 per plan.
    - `gemini` (added 18 Dec): Google's official `google-genai` SDK (3.11.1, API checked in the installed
      package), default `gemini-3.5-flash-lite` (stable, free tier, JSON-schema output; chosen from Google's
      model list on 18 Dec), thinking level low, `response_json_schema` + we validate the JSON ourselves
      (Gemini silently drops schema rules it doesn't support). cost_usd = 0 (free tier). Google may use
      free-tier prompts to improve its products: README says so; we only send m1, m2… and structured fields.
    - Both: 20 s timeout + 1 retry (`AI_TIMEOUT_SECONDS`, `AI_RETRIES`), then the labelled fallback.
    - Prompts: structured fields only (ids, names, cuisines, rating, minutes, price, veg, section, bestseller),
      JSON inside `<data>` with `<`/`>` escaped; no descriptions, no Swiggy text, no people's names (m1, m2…).
  - "Use this": host only; the option is checked again NOW: the restaurant must still be open and 🟢/🟠 for
    the squad deadline (`squad_planner.makes_deadline`, same rule as planning; else 409 `deadline_changed`
    "Deadline changed — plan again"), then the menu and preferences (409 `plan_stale`); then the lobby
    becomes an open squad cart with each person's dishes tagged to them.
  - Planning UI: one request, so the stages ("Reading cravings… Finding restaurants… Checking budgets…")
    move on a 2.5 s timer and wait on the last; earlier stages are dimmed, never ticked.
  - Measurement: `created_at` → `plan_shown_at` (first plan with options) → `first_locked_at`; METRICS log lines
    (`plan CODE by=ai|fallback … proposed= valid= retry= model= llm_calls= tokens_in= tokens_out= cost_usd=`);
    the cart shows "⏱️ Planned in Xm Ys" (only for squads that started as a lobby).
  - Not in 6.7: shared dishes in plans; recording LLM answers for replay (replay still calls the LLM if a key is set).
- Phase 6 rules (decided 18 Dec; logic in `services/order_logic.py` + `services/delivery_sim.py`; tests in
  `tests/test_orders.py` + `tests/test_swiggy_provider.py`):
  - Placing: `POST /api/carts/{code}/order` runs the Phase 5 checks (host, locked, open, money received unless
    `place_anyway`), then needs `host_confirmed=true` (409 `not_confirmed`). Only `/cart/confirm` sends it; the
    cart page's button just opens that page. The order is saved with the frozen bill, who had what, and the
    squad deadline + whose it is; the cart becomes "ordered". Placing reads the restaurant (cached, read-only)
    only to check it is still open. No provider write call exists.
  - "ordered" is not ACTIVE, so everyone in that squad can start or join a new cart/lobby straight away
    while the order is still tracking.
  - Delivery sim (no speed toggle): simulated minutes = real minutes since placing × `DEMO_SPEED` (frozen on the
    order). Total = the slow end of the ETA (`eta_high`, what the badge raced). Cooking = the mock restaurant's
    `prep_minutes`; Swiggy data gives none, so half cooking / half ride. Stages: placed 0-1 min → preparing →
    picked up (2 min) → on the way → delivered; each at least 1 min. The rider waits at the restaurant until pickup.
  - Arrival is story time: placed + total (rounded up). Deadline line = minutes left at ordering (rounded down)
    − total, the same sum as the badge: "13 min before Arjun's gate closes (9:00 PM)" / "5 min late for …"
    ("your" for its owner). No deadline → no line.
  - Who sees it: members of that squad only (404 `order_not_found` for others). `/api/carts/mine` also sends
    `live_order` (newest undelivered order of my squads) for the "🛵 Order on the way" bar; members on the cart or
    squad page move to tracking when their squad's cart turns up as `live_order` (`useFollowOrder`).
  - History: newest first, my share, status, "⏱️ Planned in" (lobby squads). Tracking polls every 2.5 s until delivered.
  - Switching DATA_MODE or changing `models.py`: delete `squadsync.db` (the Order table changed in Phase 6).
- Git: the private GitHub repo is the `origin` remote. Never push unless the team asks.

## Commands (Windows PowerShell; macOS/Linux in README)
```powershell
# Backend (from backend/)
py -3.14 -m venv .venv            # or: py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.venv\Scripts\python -m pytest -q

# Frontend (from frontend/)
npm install
npm run dev                        # http://localhost:5173
```
Windows note: keep the repo at a short path (under ~60 characters, e.g. `D:\SwigHack`) and not
inside OneDrive. Longer paths hit Windows' 260-character limit inside `.venv` / `node_modules`
("DLL load failed ... The filename or extension is too long").
