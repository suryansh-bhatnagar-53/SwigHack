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
  `app/data/campus.json` and `app/data/categories.json` are our own data (same in mock and live mode).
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
- **Design (changed 18 Dec, UI port):** the team's reference design: our own warm orange (`brand-*` tokens
  in `frontend/src/index.css`), our own logo (`components/ui/Logo.jsx`, `public/favicon.svg`), not Swiggy's
  colours, logo, icons or screens. All mock restaurants/dishes are fictional. **Photos: only OUR files**
  from Wikimedia Commons, every file credited in `IMAGE_CREDITS.md` (+ `public/images/credits.json`), shown
  with the line "Illustrative photos". Mock restaurants/dishes (ids `r-…` / `m-…`): the hand-matched files in
  `lib/mockPhotos.json` (place photos are mock only). Every other dish (changed 18 Dec: no emoji by default):
  the photo of its food TYPE read from its name, then its section (`photoPick.js` FOOD_WORDS: "… Biryani" → our
  biryani photo), else the restaurant's category photo. Swiggy restaurants: their food category's photo
  (`category_id`). The menu says "Dish photos are illustrative … not this restaurant's dishes". Never download
  or show Swiggy's images, logo, icons or colours.
  **Veg rule (19 Dec):** veg food never shows meat. Every photo in `credits.json` has `shows_meat` (checked by
  eye; unclear = meat); each category in `categories.json` lists `photos: [{src, veg}]`, each place photo in
  `mockPhotos.json` has `veg`. A veg dish, a pure-veg place or a veg-only cuisine (`categories.VEG_ONLY_CUISINES`:
  Jain, Satvik…; `RestaurantCard.veg_photos_only`) gets only veg photos. **Fallback order (19 Dec, team's
  request):** the food's own allowed photo (hand-matched, its type; a dish whose name has a type never gets
  another food's photo) → the restaurant's place photo with no meat in it → `NEUTRAL_PHOTO` (a veg thali) → the
  emoji only if a file fails to load. Tiles with VEG on (changed 19 Dec): meat-only categories (`meat_only` in
  `categories.json`: Seafood) are HIDDEN (`categoryTiles`; their category page shows a note, no photo); every other
  category has a veg photo (tested), so no tile needs `NEUTRAL_PHOTO`.
  Neighbouring restaurant cards avoid repeating a photo (`photosInOrder`, last 4 cards); dishes always get their
  type's first allowed photo. The rules live in `lib/photoPick.js` (no imports) so `tests/test_photos.py` runs
  them with Node, on every mock card, dish and tile.
- **Layouts:** phones < 768px (top bar, bottom nav, full-width photo cards, bottom sheets; below `sm` 640px the top
  bar has two lines, logo + buttons, then the delivery spot's FULL name (wraps if long), changed 19 Dec; TopNav
  measures the bar into the CSS variable `--topbar-h`, which sticky things under it use: `top-(--topbar-h)`); `md` 768px+
  (left sidebar with « Collapse, remembered in localStorage `squadsync_nav_collapsed`; top bar with
  "Delivering to" + the deadline picker); in a squad (lobby or group cart) "Delivering to" shows the SQUAD's
  spot with a squad chip and opens the squad page (`useDeliveryTarget`, 19 Dec; home/category/menu lists use the
  same spot); `lg` 1024px+ adds the squad/cart sidebar on home and menu pages, ONLY while I'm logged in with a
  cart/squad that has a restaurant (`useShowCartPanel`; not for a lobby); otherwise the content takes the full width
  (changed 18 Dec). Squad/order news: the bell in the top bar + a red count on "Squad" (`NotificationsContext`:
  built from the polled cart, read ids in localStorage `squadsync_seen_notes`). Squad chat (21 Dec): `xl` 1280px+
  a chat panel beside the lobby/squad/cart page; narrower (and always on tracking) a "Squad chat" row + sheet. No deadline set → no prompt on
  the page; the top bar's "Need it by…" button sets it.
  Small print back on (19 Dec, for the submission): the footer (CC BY-SA credits + "Not an official Swiggy
  product") and the "Illustrative photos" lines show via `lib/smallPrint.js` `SHOW_SMALL_PRINT = true`. The card grid counts columns from its own width (Tailwind container queries `@lg/@3xl/@6xl`).
  Check 360, 768 and 1440 px wide.

## Folder map
```
backend/
  app/
    main.py            app, router list, /api/health, 501 handler for unbuilt features
                       (+ deploy/render: passcode middleware, built React app for "/" and unmatched GETs)
    site_gate.py       deploy/render: SITE_PASSCODE gate (signed HttpOnly cookie, /site-login page, /api → 403 site_locked)
    frontend.py        deploy/render: serves frontend/dist when FRONTEND_DIST is set (file, else index.html)
    config.py          ALL settings from backend/.env (with safe defaults)
    db.py              SQLite engine, create tables, get_session()
    models.py          DB tables: User, AuthToken, Cart, CartMember, CartItem, SharedItemMember, Order
                       (datetimes are pydantic NaiveDatetime: this SQLModel refuses plain naive `datetime`)
                       Cart.bill_json = the bill frozen at the last lock (+ bill_version); CartMember.marked_share
                       P6.7: Cart status "lobby" (restaurant_id None), plan_json, planned_by, plan_shown_at,
                       first_locked_at; CartMember budget, diet, cravings
                       P6: Order = a simulated order: bill_json + people_json (who had what, who paid) frozen,
                       data_mode, squad deadline + whose it is frozen, prep/total minutes, sim_speed,
                       eta_breakdown_json (UI Step 4: the ETA split as it was when placed; None for Swiggy),
                       Tracking map: restaurant_lat/lng (mock only), delivery_lat/lng, route_json (≤ 300 [lat,lng]),
                       route_source "tomtom"|"straight" (frozen when placed; None for Swiggy). Changed: delete squadsync.db
                       Squad chat (21 Dec): SquadMessage (cart_id, kind text|quick|event, body, user_id, about_user_id,
                       detail, once_key unique); a NEW table, so create_all adds it (no need to delete squadsync.db)
    schemas.py         provider/API shapes: Restaurant, MenuItem, RestaurantCard, RestaurantDetail,
                       Campus, CampusSpot, ResolvedLocation; login shapes;
                       cart requests + CartView (members, items, group_deadline, warning, bill, host_upi_id,
                       pay_notice, me = my rights); Bill/BillLine/BillShare (money in paise where shown to the paisa);
                       P6.7: CreateLobbyRequest, PrefsRequest, UsePlanRequest, CartView.lobby (LobbyView: my_prefs,
                       ready_count, can_plan, ai_available, plan = PlanView/PlanOption/PlanMemberLine), planned_in_label
                       P6: OrderRequest, OrderView (+ OrderStage, OrderPerson, OrderDish; + restaurant_point, delivery_point,
                       route, route_source, rider_progress 0–1 for the map), OrderSummary,
                       LiveOrder (MyCart.live_order)
                       Squad chat: PostMessageRequest, ChatMessageView, QuickReply, SquadChatView (MyCart.chat)
    routes/            geo.py (UI Step 2: address search + pin labels via TomTom; no key → fallbacks) ·
                       auth.py (C: OTP, demo logins, get_current_user, optional_user, UPI shape check) ·
                       discovery.py (B: campus, location/resolve, categories, restaurants; &squad=CODE → squad
                       deadline; &category=ID → only that category) ·
                       carts.py (C: + paid / received; /mine also sends live_order, and chat with ?chat=CODE&after=ID) ·
                       squad_chat.py (21 Dec: POST /api/carts/{code}/messages, members only) ·
                       orders.py (B, P6: place a simulated order, GET /api/orders, GET /api/orders/{id}) ·
                       assistant.py (C3, Apka AI: /api/assistant/chat, /carts, /use) ·
                       lobby.py (P6.7: start lobby, my prefs, plan, "Use this")
    providers/         base.py (READ-ONLY interface, no place-order method + text_matches) · mock_provider.py ·
                       __init__.py (picks by DATA_MODE) ·
                       mcp_client.py (JSON-RPC + OAuth token renewal; the read-only tool ALLOWLIST) ·
                       swiggy_mapping.py (pure: Swiggy JSON → our shapes; MISSING_IN_STOCK_MEANS_SOLD_OUT) ·
                       live_fixtures.py (save/load recorded answers) · swiggy_mcp_provider.py (live/replay:
                       cache, 60 s breaker, fallback live → recording → mock, data_source on everything)
    services/          clock.py · campus.py (loads campus.json, GPS → spot, is_near_campus) · geo.py (distance, ETA, shift_point) ·
                       time_filter.py (open hours, deadlines, 🟢🟠🔴 badges, group deadline) · cards.py (restaurant →
                       card with distance/ETA/badge/category_id + eta_breakdown for mock; make_cards/make_card add live traffic) · categories.py (loads categories.json, which
                       restaurant is in which category) · cart_logic.py (ALL cart rules, bill freeze, pay marks,
                       squad deadline for discovery, the cart view) · bill_split.py (pure bill maths, Fractions) ·
                       errors.py (api_error: {code, message}) · demo_users.py (Riya/Arjun/Kabir; mock, live, replay) ·
                       delivery_sim.py (P6, pure: stages, rider progress, ETA, deadline line) ·
                       order_logic.py (P6: place = save Order + cart "ordered"; tracking/history/live-order views) ·
                       lobby.py (P6.7 lobby rules + lobby/plan views, budget privacy) ·
                       squad_planner.py (P6.7: caps, candidates, the checker, non-AI fallback; no AI code) ·
                       ai_mediator.py (P6.7: the ONLY file that calls an LLM, Claude or Gemini; prompts,
                       <data> block, schemas; + chat() for Apka AI) ·
                       apka_ai.py (C3: the chat brief, cleaning, rules without AI, per-person AI limit) ·
                       metrics.py (METRICS log lines: plan made, planning finished) ·
                       squad_chat.py (21 Dec: event lines, worded per viewer at read time, who sees pay lines,
                       when posting is open, rate limits, which chat the poll carries; imports no cart/order logic) ·
                       tomtom.py (UI Step 2: the ONLY file that calls TomTom; key, cache, daily caps, 60 s rest) ·
                       traffic.py (UI Step 5: TomTom Routing traffic delay for mock rides, via tomtom.call; ≤ 20 per
                       page, ≤ 3 s per page, in parallel) ·
                       road_route.py (tracking map: TomTom road route ONCE per mock order via tomtom.call, ≤ 300
                       points, ≤ 3 s, believable check; else a straight line)
    data/campus.json   real campus centre, spots, gate times, class slots
    data/categories.json  "What's on your mind?" food categories (cuisines + name keywords + one mock dish photo)
    data/live_fixtures/ recorded Swiggy answers (search/ menu/ coupons/), git-ignored, no address/GPS
    mock_data/         restaurants.json (15), menus.json (fictional)
  .swiggy_tokens.json  Swiggy login tokens (git-ignored; never print or commit)
  scripts/move_campus.py  moves campus + mock restaurants to the real centre (keeps distances)
  scripts/swiggy_login.py · swiggy_addresses.py (ids + labels only) · record_live_fixtures.py (for replay)
  scripts/reset_demo.py   (Phase 7) back up + wipe DB, seed the demo squad through our API (TestClient);
                          --stage lobby|cart, --allow-live; refuses live by default
  scripts/render_start.py (deploy/render) the Docker image's start: seed the lobby-stage demo squad if the DB is
                          empty (reset_demo.seed), then uvicorn on 0.0.0.0:$PORT
  tests/               pytest; conftest.py forces mock mode, real clock, EMPTY temp DB per test;
                       fixtures: client, login("riya") → headers, frozen_clock, fake_ai (FakeMediator: no LLM calls).
                       test_any_city.py (no snapping, mock follows a far pin, area notes, campus deadlines
                       ignored far away) · test_geo_api.py (TomTom faked: search, reverse, spot pins, no key, errors + rest, caps,
                       cache, no addresses/coords in logs) · test_categories.py (categories API, matching, every category photo exists + credited) ·
                       test_photos.py (veg rule: shows_meat flags on category + place photos, veg dishes/places/Jain
                       never get meat, runs lib/photoPick.js with Node (skipped without node): fallback order, every
                       mock card/dish/tile has a photo, neighbouring cards differ, VEG on hides meat-only tiles) ·
                       test_planner.py (checker, caps, fallback, prompt contents, Claude + Gemini wrappers with
                       fake SDK clients) ·
                       test_lobby.py (lobby API: rights, budget privacy, Use this, stale plans, "Planned in") ·
                       test_orders.py (P6: confirm needed, frozen bill, live_order, new lobby after ordering,
                       stages at frozen times, deadline line, history, frozen ETA breakdown; delivery_sim maths;
                       who paid shown only to the host and that person) ·
                       test_eta.py (UI Step 4: parts add up, wording, every mock card's breakdown = its badge numbers) ·
                       test_traffic.py (UI Step 5, TomTom faked: request params, cache, errors + rest, 400 no rest,
                       cap, 20 per page, 3 s page limit, order freezes traffic, no coordinates in logs) ·
                       test_mcp_client.py (allowlist vs every tool in docs/swiggy_mcp_tools.md, fake Swiggy) ·
                       test_swiggy_provider.py (mapping, cache, fallback, replay, privacy, a live order calls
                       only read-only tools; never the network) ·
                       test_road_route.py (TomTom faked: route frozen once, params, 300-point limit, detour/no key/
                       error/slow → straight, Swiggy no route, no coordinates in logs, rider_progress per stage) ·
                       test_squad_chat.py (members only, leavers, 300 chars, rate limits, every event's wording, solo =
                       no chat, delivered once, order lines = tracking's times, pay lines only to host + that member, unread ignores them (Node),
                       no budgets/money in lines, ?after=, open 2 h after delivery, cancelled = closed, the AI never reads it)
docs/swiggy_mcp_tools.md  the real Swiggy tool list + schemas (from tools/list) and our notes
frontend/
  vite.config.js       Tailwind plugin + proxy /api → 127.0.0.1:8000
  src/
    App.jsx            all routes (/, /restaurant/:id, /category/:id, /login, /squad, /join/:code, /cart, /cart/confirm,
                       /orders, /orders/:id, /ai (Apka AI), /status)
    main.jsx           BrowserRouter > LocationProvider > NeedByProvider > AuthProvider > CartProvider > App
    index.css          Tailwind + design tokens
    api/client.js      the only place that calls fetch(); adds the token; errors carry .code/.data; 401 → logged out
    context/           LocationContext (delivery location; opens its picker) ·
                       NeedByContext (deadline CHOICE only; the backend does the time maths). Both in localStorage.
                       AuthContext (who's logged in) · CartContext (my cart + liveOrder; polls /api/carts/mine every
                       2.5 s; all cart actions incl. markPaid/markReceived/placeOrder (confirm page only);
                       askBeforeSwitching → "Discard it and join?" dialog; useSquadQuery → &squad=CODE for
                       home/menu in a squad of 2+; useFollowOrder → my squad got ordered: go to its tracking;
                       useDeliveryTarget → the squad's spot while in a squad, else my own location; 21 Dec: also
                       carries the squad chat (?chat=CODE&after=ID, merged by lib/chatFeed.js) + sendChat) ·
                       NotificationsContext (the bell; 21 Dec: "New message from X" note + chatUnreadCount, read ids
                       in localStorage `squadsync_chat_read`)
    lib/               geo.js (straight-line km + isNearCampus, display decisions only) · format.js (₹, ₹ from paise, ~km, counts) · filters.js (quick filters, sort, cuisines) ·
                       useTick.js (refetch every 60 s so badges follow the server clock) · photos.js (which photo
                       for a restaurant/dish: mock hand-matched, else our photo of the food type, emoji last) · mockPhotos.json ·
                       photoPick.js (pure, no imports: FOOD_WORDS, the choice + fallback order for cards, dishes and tiles,
                       veg-only photos, NEUTRAL_PHOTO, no repeats on neighbouring cards) ·
                       route.js (route maths for the map: metres along, point + heading at a progress) ·
                       useCategories.js (GET /api/categories once, shared) · useVegOnly.js (one veg choice: the "Pure Veg"
                       filter = menus open with "Veg only" on; localStorage `squadsync_veg_only`) ·
                       whileStarting.js (askWhileStarting: the calls made on page load (demo users, campus, saved
                       login) ask again every 2 s for up to 30 s while the backend starts; 4xx answers never retried) ·
                       apkaTexts.js (pure, no imports: Apka AI quick replies + squad invite message in en/hinglish/hi) ·
                       chatFeed.js (pure, no imports: merge chat polls without duplicates, unread = others' messages,
                       never event lines; run with Node by tests/test_squad_chat.py)
    components/chat/   21 Dec: SquadChat (the lines, quick replies, 300-char box), ChatDock (ChatSide: a panel beside
                       the page from 1280px; ChatButton: "Squad chat · 2 new" row + sheet below that, always on tracking;
                       the sheet goes into <body> with a portal; ?chat=open opens it)
    components/assistant/ SquadInvite (Apka AI, after "Make the squad": code, link, ready-to-send message, Copy
                       message, Share… (if the browser has it), Open the Squad page; no wa.me links)
    components/layout/ AppLayout (also hosts the app-wide sheets, mobile cart bar + order bar), Sidebar (md+, « Collapse),
                       TopNav (Delivering to: mine, or the squad's spot + squad chip, on its own line below 640px; VEG switch,
                       deadline picker, demo time; sets --topbar-h), VegToggle (useVegOnly), BottomNav (phones), CartCount, Footer, navItems
    components/ui/     Avatar, BottomSheet (footer, wide), Chip, VegDot (FSSAI marks), LoadState (error box, skeletons),
                       Logo, Icons (our own line icons: nav, clock, gate, cap, alert, pin, chef, scooter, filter…; no emoji in status UI), FoodImage (photo or emoji tile), PhasePlaceholder,
                       DataSourceBadge (Live Swiggy data / Replay / Mock data)
    components/discovery/ LocationPicker (map + search + GPS + campus chips), MapPicker (Leaflet, lazy), NeedByPicker (my saved times first, add a time (save or once), campus presets folded + near campus only;
                       also PATCHes my squad deadline), AreaNote (far-from-campus banner), EtaBreakdown (🍳 + 🛵 (+ traffic) + handover + live/estimate, or "Swiggy's estimate"), DeadlineBar (+ 🟢🟠🔴 counts),
                       DeadlineBadge, RestaurantCard (photo card), FilterPanel, MenuItemRow (photo + ADD / − n + / Sold out),
                       RatingBadge (+ StarIcon), Explorer (filter pills, sort dropdown, card grid, Carousel)
    components/cart/   CartSidebar (lg), ViewCartBar (phones), SquadDeadline (earliest + whose + 🔴 strip),
                       ShareSheet (split a dish), SwitchCartDialog, LoginPrompt, BillCard (lines + who pays what),
                       PayPanel (member: Pay ₹X / Copy UPI / I've paid; host: Received ✓ checklist), UpiField,
                       InviteCard (code + link; squad page and lobby)
    components/lobby/  P6.7: LobbyScreen ("Delivering to", invite, deadline, prefs, "How do we pick the food?" card
                       (✨ AI picks for each of us | Browse & pick ourselves; anyone asks the AI, the host picks; browsing: the host picks the restaurant), ready list, plan, leave/cancel),
                       PrefsForm (budget, veg/non-veg, cravings), PlanOptionCard (shares, my budget, "Use this")
    components/order/  TrackingMap (Leaflet, lazy: route line done grey / rest orange, 🏪 + 📍 spot label, our scooter
                       rider glides with rAF + turns to its heading, fit once, Follow rider, reduced motion = jump),
                       LiveOrderBar ("🛵 Order on the way": phones above the bottom nav, md+ a strip under the top bar)
    pages/             one file per screen (Home, Category, Restaurant, Login, Squad, Join, Cart, ConfirmOrder, Order,
                       Orders, Status, NotFound); HomePage also exports useRestaurantList (Category reuses it); SquadPage = "✨ Plan with squad" start card, the lobby, or the squad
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
6. 🔨 Order + tracking (built 18 Dec, waiting for the team's manual check): confirm screen, simulated
   order (never sent to Swiggy), delivery sim at DEMO_SPEED, SVG rider, deadline line, every member
   tracks it, "on the way" bar, history with my share + "Planned in", new cart/lobby while tracking, tests
7. Responsive polish + demo seed/reset script. Phase 7 list (agreed 18 Dec; don't build before Phase 7):
   - prompt tweak to reduce budget overshoots (give each member's food cap explicitly, prefer cheaper items)
   - ✅ frontend retries the demo-users call while the backend is starting (it takes ~10 s): built 19 Dec,
     every 2 s for up to 30 s, also for the campus data and the saved-login check (`lib/whileStarting.js`)
   - replace the browser's native confirm boxes with our own dialog
   - ✅ one-command reset script + a seeded demo scenario (`scripts/reset_demo.py`, built 18 Dec, waiting
     for the team's check) + squad delivery spot (host changes it; "Use Main Gate" hint)
   - UI redesign (the design comes from the team): being done now as "UI port + real location" below
UI port + real location (asked 18 Dec, 5 steps, one at a time, each waits for the team's OK):
   1. ✅ UI port from the team's reference design (approved 18 Dec): sidebar + top bar,
      photo cards, "What's on your mind?" categories + /category/:id, Top restaurants row, filter pills,
      place photos + dish photos on the menu (mock only), new brand shades, logo, credits
   2. ✅ Real delivery location (approved 18 Dec): Leaflet map + pin, TomTom address search
      + reverse geocoding (backend only), GPS, campus chips near campus
   3. ✅ Any city (approved 18 Dec): no campus snapping; campus deadlines only near campus;
      live search by the pin's lat/lng (menus still need SWIGGY_ADDRESS_ID: get_restaurant_menu has no
      lat/lng); MOCK_FOLLOWS_LOCATION; area_note banners
   4. ✅ ETA breakdown (approved 18 Dec): cooking + ride (+ traffic) + handover on the
      menu page and tracking (mock); "Swiggy's estimate" (live/replay); frozen on the order
   5. ✅ Live traffic (approved 18 Dec): TomTom Routing's traffic delay added to the ride
      (mock restaurants only), cached + daily cap, "Estimate (no live traffic)" fallback

Timeline: Fri 18 → 1-3 · Sat 19 → 4-5 · Sun 20 → 6.5 + 6.7 · Mon 21 → 6 + 7 · Tue 22 AM → record + submit.
(Phases 4-5 were finished on Fri 18, a day early.)
If we slip, cut in this order: typed-address fallback → unlock/remove-member → extra sort options.
(The mid-delivery speed toggle was dropped in Phase 6: DEMO_SPEED only.) Never cut: time badges, group
cart, bill split, Phase 6.5.

## Decisions so far
- Campus: our real campus, centre 30.2688452, 77.9931416 (set 18 Dec with `scripts/move_campus.py LAT LNG`,
  which moves spots + mock restaurants together). Spot names: "Sai Hostel (Boys)" (`sai-hostel-boys`,
  gate 21:00) is real; the others are realistic placeholders the team corrects later (rename = change
  `name` only, keep the `id`). Far from campus (UI Step 3): no snapping back to campus; the location is used as it is.
- Distance (mock data only): straight line × `ROAD_FACTOR` (config/.env, default 1.35) = road estimate,
  used for ETA and shown as "~X km". The provider's delivery radius stays straight-line.
  Swiggy data uses Swiggy's own `distanceKm` and delivery time as they are (no ROAD_FACTOR).
- Status look (18 Dec, "make it professional"): badge labels carry no emoji ("Arrives by 8:45 PM · 15 min spare",
  "Tight · arrives by …", "Late · arrives ~… · 1 min over"); `DeadlineBadge` adds a coloured dot from `badge`
  (`StatusDot` for counts). Status lines use SVG icons from `components/ui/Icons.jsx`, not emoji. The VEG switch
  in the top bar is the same `useVegOnly` choice; the deadline bar's counts follow it.
- Deadlines (Phase 3): badges use the HIGH end of the ETA window; 🟢 ≥ 10 min spare, 🟠 0–9, 🔴 late /
  closed / closes before it can cook. "Min left" rounds down, arrival times round up, so labels add up.
  A gate deadline has passed from closing until `gates_reopen_at` (campus.json, optional, default 06:00).
  A custom time means its next occurrence. Saved times (18 Dec): the user names and keeps them like saved
  addresses (`lib/useSavedTimes.js`, localStorage `squadsync_saved_times`, max 8); sent as
  `need_by=custom&by=21:00&label=Hostel curfew` (cart APIs: `label`, ≤ 30 chars, spaces tidied). The name is
  the deadline's label ("Hostel curfew · 3 h left"), squad-mates see it, tracking says "… before Arjun's Hostel
  curfew"; an unnamed time stays "Your time" / "Own time". No class deadline after the last class (weekends ignored).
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
- Live traffic (UI Step 5, decided 18 Dec; `services/traffic.py`; tests in `tests/test_traffic.py`):
  - TomTom Routing v1 (docs.tomtom.com, checked Dec 2026): `GET /routing/1/calculateRoute/{lat,lon}:{lat,lon}/json`
    `?key&traffic=true&departAt=now&travelMode=car&routeRepresentation=summaryOnly`; we read ONLY
    `routes[0].summary.trafficDelayInSeconds` (delay vs free flow, live), rounded UP to minutes, and add it to
    OUR ride estimate (TomTom's travel time is for a car; `motorcycle` is BETA in the docs, so we ask for `car`).
  - Mock restaurants only (Swiggy's ETA is Swiggy's own). Same key, cache (5 min, both ends rounded to ~100 m =
    one call per restaurant + pin per 5 min), daily caps (Routing ≤ 666/day) and 60 s rest as Step 2; an
    HTTP 400 (e.g. no route) doesn't rest TomTom. Per page: the 20 nearest restaurants at most, in parallel,
    and the page waits ≤ 3 s in total; whatever isn't back (or failed) → "Estimate (no live traffic)". Paced by
    `tomtom.py` (4 at once, then 2/s), so a fresh page gets ~8–10 live; the rest finish in the background and
    come from the cache on the next refresh (real-key check, 19 Dec: 8 of 15 live, then 15 of 15).
  - Every card that races a deadline comes from `cards.make_cards`/`make_card` (pages, cart view, planner,
    "Use this", ordering), so the badge, the deadline and the delivery sim use the same traffic-aware eta_high;
    the order freezes it. `to_card` stays pure (traffic passed in).
  - Breakdown: "🛵 ~9 min ride (+3 min traffic)", `traffic_label` "Live traffic (TomTom)" / "Estimate (no live traffic)".
- ETA breakdown (UI Step 4, decided 18 Dec; `cards.eta_breakdown`; tests in `tests/test_eta.py` + `test_orders.py`):
  - Mock: ETA = cooking (`prep_minutes`) + ride (`geo.ride_minutes`: road km at 20 km/h, rounded UP) + traffic
    (0 until Step 5) + handover (5). Whole minutes each, so the parts add up exactly to `eta_minutes` (the
    old formula gave the same number). `RestaurantCard.eta_breakdown` = parts + `label` ("🍳 ~15 min cooking +
    🛵 ~12 min ride + 5 min handover") + `total_label` ("≈ 32 min. Deadlines use 35 min, the slow end of 30–35 min.").
  - One number for deadlines: badges, "Plan our order", "Use this" and the delivery sim all use `eta_high`
    (= `planned_min`), the slow end of the 5-minute window; it is always a little more than the sum.
  - Swiggy (live/replay): `eta_breakdown` is None (Swiggy's ETA is one number) → "Swiggy's estimate".
  - Frozen on the order (`Order.eta_breakdown_json`, `planned_min == total_minutes`) and shown on tracking.
    The sim's cooking stage = the breakdown's cooking minutes. `models.py` changed: delete `squadsync.db`.
- Any city (UI Step 3, decided 18 Dec; tests in `tests/test_any_city.py`):
  - "Near campus" = within `outside_campus_km` (campus.json, 3 km) of the centre: `campus.is_near_campus` (backend)
    and `isNearCampus` (lib/geo.js, display only). `resolve_gps` never snaps to campus any more
    (`ResolvedLocation.near_campus`); a point within `nearby_spot_m` of a spot is still that spot.
  - Off campus: hostel gate and class deadlines don't apply. The frontend treats a saved gate/class choice as
    "no deadline" (kept in localStorage, so it comes back on campus) and the picker offers only a custom time,
    with a line saying why. The backend ignores `need_by=gate|class` far from campus too (discovery routes).
    Deadlines already pinned in a squad stay as they are.
  - Mock (`MOCK_FOLLOWS_LOCATION`, default true): far from campus the mock provider moves COPIES of the
    restaurants (memory only) around the pin with `geo.shift_point` (the same maths as `scripts/move_campus.py`):
    same distance and direction as from the campus centre. Near campus nothing moves. `get_restaurant(id, lat,
    lng)` takes the delivery location (carts pass `delivery_lat/lng`) so the cart's distance stays right.
    false → far pins get no mock restaurants.
  - `area_note` on the restaurant list and detail (backend words, `AreaNote` banner), only off campus:
    mock moved → "Demo restaurants (fictional) near your pin."; mock off + nothing shown → "No demo restaurants
    here: use live mode."; replay → recorded near campus, so distances/times are for campus; live → menus load
    for the saved Swiggy address (near campus), so a few may not open.
  - Live: the pin's lat/lng already goes to `search_restaurants` (~1 km grid cache). Menus and coupons keep
    `SWIGGY_ADDRESS_ID` (Swiggy's `get_restaurant_menu` requires `addressId`, no lat/lng). Allowlist unchanged.
- Location picker rules (UI port Step 2, decided 18 Dec; `routes/geo.py` + `services/tomtom.py`; tests in
  `tests/test_geo_api.py`):
  - Map: Leaflet + OpenStreetMap tiles (`components/discovery/MapPicker.jsx`, loaded lazily when the picker
    opens), draggable 📍 pin, tap to move. Address search as you type (3+ characters, 300 ms pause).
    "Use my current location" = browser GPS (same friendly errors + https/localhost note). Campus spots are
    orange dots + chips only while the pin is within `outside_campus_km` of the centre; a pin within
    `nearby_spot_m` of a spot IS that spot (`campus.spot_near`), so gate deadlines work.
    Saved: `{label, lat, lng, spotId|null, source: "map"|"search"|"gps"|"spot", note}`. Old "typed"
    locations (no coordinates) fall back to the default spot.
  - TomTom only on the server: `GET /api/geo/search?q=&lat=&lng=` (Fuzzy Search, `typeahead=true`,
    `countrySet=IN`, `lat`/`lon` without `radius` = bias to the pin) and `GET /api/geo/reverse?lat=&lng=`
    (Reverse Geocode; a campus spot answers without calling TomTom). Endpoints/params checked in TomTom's
    docs (docs.tomtom.com, Dec 2026). No nominatim.openstreetmap.org (its policy forbids autocomplete).
  - Guards: `TOMTOM_API_KEY` empty = off; 5-min cache (query/coords rounded to 3 decimals ≈ 100 m);
    daily caps = `TOMTOM_DAILY_CAP` (all APIs) AND per API its free MONTHLY amount / 30 (TomTom's free tier is
    monthly per API: Search 2,500 → ~83/day; Reverse + Routing 20,000 → 666/day), counted in
    `backend/.tomtom_usage.json` (git-ignored); any error (timeout 3 s, network, HTTP 403 = bad key/over quota,
    429 = too fast or free quota used up) → 60 s rest, or TomTom's `Retry-After` when it sends one (1 s for
    "too fast"). Fallbacks: "Address search unavailable: …" and "Pinned location (lat, lng)".
    Real time for cache/day, like the Swiggy token code.
  - Pacing (19 Dec, `tomtom.wait_for_slot`, inside the real `fetch_json`, all APIs together): 4 requests at once
    (`BURST`), then 2 per second (`PER_SECOND`). TomTom's docs say 5 per second per API, but measured with our
    key: 4 at once pass, a steady 4/s gets 429 "TooManyRequests" + `Retry-After: 1`, 2/s passes. Before this, a
    page's 8 parallel traffic lookups got 429s and the 60 s rest turned live traffic and road routes off for a
    minute. Tests replace `fetch_json`, so only the pacing tests in `tests/test_traffic.py` wait.
  - Privacy: addresses and coordinates are never logged (`HideQueryStrings` strips query strings from the
    uvicorn access log; TomTom log lines name only the API and the error) and never go into live fixtures.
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
    address id or GPS in the files). A network/login/HTTP 429 error rests Swiggy for 60 s (breaker), doubling for each failure in a row
    (60 → 120 → 240 → 480 → 600 s max; one live answer resets it, 18 Dec: retrying every minute kept the 429 going); a
    request-specific error (`ToolError`) doesn't. Fallback order: live → recording → mock (mock ids start "r-").
    Replay never touches the network. Every Restaurant/MenuItem carries `data_source`; the page badge shows
    the least live one on the page.
  - Rate limit: Swiggy answers HTTP 429 after ~50 quick calls; the recording script pauses between restaurants.
  - Switching DATA_MODE between mock and live/replay: delete `squadsync.db` (restaurant ids differ).
- Phase 6.7 rules (decided 18 Dec; tests in `tests/test_planner.py` + `tests/test_lobby.py`):
  - Lobby = a Cart with status "lobby" and no restaurant (`ACTIVE` = lobby/open/locked). Joining, leaving,
    deadlines, cancelling and "one active cart" work as for any squad. Items, lock and order answer
    409 `no_restaurant_yet`. Delivery goes to ONE spot for everyone: the host's location at first.
  - Preferences: budget ₹50–5000 (my share, fees + GST included), veg/non-veg, cravings ≤ 100 chars. Budget
    privacy: others see only "✓ ready"; my budget shows only on my own line (lobby and plan cards).
  - "Plan our order": ANY member (changed 18 Dec; the plan only suggests), 2+ members with preferences; the plan
    stores who asked (`PlanView.asked_by`: a member's name or "you"; None when the host asked). "Use this" stays host only. Members without preferences get no dishes
    (still in the bill split). Hard caps per run: 3 searches, 3 usable menus (≤ 8 menu reads per pass: an empty menu → try the next
    restaurant; nothing for the search words → the home list; none at all → "menus couldn't be loaded"), 3 LLM calls (words, options, ONE retry).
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
    - Both: 20 s timeout + 2 retries (`AI_TIMEOUT_SECONDS`, `AI_RETRIES`; 2 since 18 Dec: Gemini 503s), then the labelled fallback.
    - Prompts: structured fields only (ids, names, cuisines, rating, minutes, price, veg, section, bestseller),
      JSON inside `<data>` with `<`/`>` escaped; no descriptions, no Swiggy text, no people's names (m1, m2…).
  - Votes (18 Dec, chosen over mixing restaurants: a Swiggy order has ONE restaurant): any member taps "I want this"
    on one option (`POST /api/carts/{code}/plan/vote {option|null}`; one vote each, tap again = take back). Stored in
    plan_json `votes` {user_id: restaurant_id} (survives C1 updates; a new plan or a dropped option clears them; leavers'
    votes go). `PlanOption.votes` (names, "you"), `my_vote`, `most_wanted` (a clear winner only). The bell shows
    others' votes. Voting never picks: the host still taps "Use this" on one option.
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
- Squad delivery spot (Phase 7 Step A, decided 18 Dec; `cart_logic.delivery_problem/set_delivery/delivery_hint`,
  `PATCH /api/carts/{code}/delivery`; tests in `tests/test_delivery_spot.py`):
  - One spot per squad (the food arrives once). Default = the host's location at start. Host only (403
    `not_host`), lobby or open cart only (409 `cart_locked` / `cart_closed`). A `delivery_spot_id` must exist
    (422 `bad_spot`) and wins: the server uses the spot's own name and coordinates.
  - Everyone keeps their own deadline; the squad deadline stays the earliest. Badges, the planner, "Use this"
    (re-checked: `deadline_changed` / `plan_stale`) and the order all read the cart's spot. The delivery fee is
    the flat `DELIVERY_FEE`, so moving the spot changes distance/ETA, not the fee. A shown plan is kept; "Use
    this" re-checks it.
  - `CartMember.home_spot_id` = the hostel of the member's gate deadline (else a demo user's hostel); a later
    custom/class deadline keeps it. `delivery_hint` (never forced): 2+ members, the spot isn't `main-gate`, and
    the known homes differ from each other or from the spot → "Your squad lives in different hostels. Deliver
    to Main Gate so everyone can collect?" + "Use Main Gate". `models.py` changed: delete `squadsync.db`.
  - Frontend: `components/cart/SquadDeliverySpot.jsx` (lobby + squad cart page); the location picker has a
    squad mode (`openSquadPicker({title, start, onSave})`) that saves the squad's spot, not my own location.
- Demo reset (Phase 7 Step B, 18 Dec; `scripts/reset_demo.py`; tests in `tests/test_reset_demo.py`): mock/replay
  only unless `--allow-live`; backs up to `squadsync.db.bak`; seeds via TestClient (all rules apply): Arjun hosts,
  Riya + Kabir join with their gates, spot = Main Gate, preferences (Arjun ₹250 non-veg, Riya ₹180 veg, Kabir
  ₹150 non-veg). `--stage cart` plans with the AI forced off (fallback) and "Use this". Suggested
  `DEMO_CLOCK=20:20` (at 20:35 no mock restaurant reaches Main Gate by 9:00 PM). `DATA_MODE`/`DEMO_CLOCK` may be set as
  environment variables for one run (they win over `.env`); the report says where DEMO_CLOCK came from (`clock_source`). Status page: "Reset this
  browser's demo settings" clears our `squadsync*` localStorage/sessionStorage keys in that window.
- Plans update themselves (C1, decided 18 Dec; `squad_planner.refresh_options`, `cart_logic.refresh_lobby_plan`;
  tests in `tests/test_lobby.py`): a stored plan keeps the squad `signature` (members, budget/diet/cravings, spot,
  squad deadline) and each diner's `prefs_key`. When the cart view sees a different signature (any route, or the
  next poll), every option keeps its restaurant and the dishes of people who didn't change; changed/new people get
  dishes by `pick_dish` (the fallback rule); leavers drop out; `check_option` re-checks; if that fails, everyone is
  re-picked once; else the option is dropped (`dropped` reasons, `message` "The plan doesn't work any more (…). Plan
  again."). Never calls the AI. "Use this" refreshes first, then re-checks as before. `updated_note` on the card.
- Pick food ourselves (C2, 18 Dec): `POST /api/carts/{code}/restaurant` (host, lobby, restaurant open) → an open squad
  cart with no dishes; everyone adds their own. `CartView.my_budget` + `budget_note` (only to me): my share (bill
  maths) over my lobby budget → "Your share is ₹X, ₹Y over your ₹Z budget." A warning, never a block
  (`BudgetNote`, `PickOwnBanner` on home + menu). Budgets are set in the lobby (or by Apka AI) only.
- Apka AI (C3, 18 Dec; asked as FREE CHAT; `services/apka_ai.py`, `routes/assistant.py`, `pages/ApkaAiPage.jsx`, nav
  item below Orders; tests in `tests/test_apka_ai.py` + `tests/test_apka_ai_natural.py`):
  - Chat: the page keeps the conversation (sessionStorage `squadsync_apka_ai`) and sends it + the "brief" (who me|squad,
    food, mood, veg, budget ₹50–5000 incl. fees + GST, by "HH:MM" | no_deadline). One AI call per message
    (`ai_mediator.chat`, `ChatTurn` schema, `<known>` + `<chat>` data blocks, ≤ 12 messages × 300 chars); the AI
    sees NO restaurant/dish data and never promises prices or orders. `apka_ai.clean_brief` validates every field.
    Complete brief → our own fixed reply. No key / AI error / > 40 AI messages per person per hour → simple rules
    (`rules_turn`), labelled "without AI".
  - Carts (me): `plan_order` for one diner (brief → budget/veg/cravings) at my location against my time,
    `exclude_ids` for "Show other carts" (≤ 3 per brief). "Use this cart" re-checks (open, makes the time, menu,
    stock, veg, total ≤ budget) → a normal solo cart (409 already_in_cart as usual) with the budget kept on the
    member (C2 warning). Squad brief → the page starts a normal lobby (time = "Apka AI time") + my prefs, then
    shows the invite in the chat (link to /squad).
  - Nothing orders or pays: lock + confirm screen as always.
  - Natural chat (19 Dec, branch feat/apka-ai-natural, P0): the AI's `reply` is only a short acknowledgement;
    the APP asks the ONE next question (`missing()` → `apka_ai.TEXTS[lang]`, English texts = the old QUESTIONS) or
    says "ready", in the user's language: `detect_lang` (Devanagari → hi; Hinglish words → hinglish; English words →
    en; else the chat keeps its language; `ChatRequest.lang` / `ChatReply.lang`). Greeting only in the opening;
    unclear → "Sorry, I didn't get that." + the question. `clean_ack` drops sentences with "?", with a number the
    user didn't type, or claiming an action (order/pay/check/ready/on the way…), and the whole ack if it's in
    another language. `keep_typed_numbers`: an AI budget/time made of numbers the user never typed is undone
    (seen: "4 log, 200-200" → 800). Prompt: "200 each"/"200-200"/"per head" = 200, never add or multiply. Rules
    understand Hinglish/Hindi (me/squad, veg, "9 baje"/"बजे", "200-200", "kuch bhi"); bare "me" = just me only in
    English; "veg + non-veg" leaves MY diet to ask. Squad: "Make the squad" stays in the chat and shows
    `SquadInvite` (lobby + prefs through the existing calls; the chat itself never writes).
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
    Who has paid (21 Dec): `OrderPerson.settled` ("paid ✓ / owes the host") goes only to the host and to that
    person; everyone else gets None and sees no label (same rule as the squad chat's pay lines).
- Tracking map (decided 18 Dec; `services/road_route.py`, `components/order/TrackingMap.jsx`, `pages/OrderPage.jsx`;
  tests in `tests/test_road_route.py`):
  - Placing a MOCK order asks TomTom Routing once (`tomtom.call`, same key/cache/caps/rest): `calculateRoute/{from}:{to}/json`
    with `routeRepresentation=polyline`, `travelMode=car`, `traffic=true`, `departAt=now` (docs.tomtom.com, checked Dec 2026);
    points from `routes[0].legs[].points[]`. Simplified to ≤ 300 points (both ends kept) and frozen on the order.
  - Straight line instead (`route_source` "straight", UI chip "Approximate route"): no key, cap, error, no answer within
    3 s, or an unbelievable route (> 2.5 × straight + 1 km: our fictional mock places can sit off the road network).
  - Swiggy orders: no route and no restaurant point (Swiggy gives no coordinates); the map shows only the pin + a note.
  - The server sends `rider_progress` (0 until pickup, then steady, 1 delivered); the browser only places the rider by
    distance along the route (no time maths). Route and coordinates are never logged.
  - Layout: phones = map on top + a sheet (collapsed / half / full; drag or tap the handle); md = map | details (half
    each), lg 380 px / xl 440 px details. Chips "Simulated rider" (+ "Approximate route"); rider card "Demo rider ·
    Simulated", call button disabled ("Simulated for prototype"). OSM attribution stays on the map.
  - History: newest first, my share, status, "⏱️ Planned in" (lobby squads). Tracking polls every 2.5 s until delivered.
  - Switching DATA_MODE or changing `models.py`: delete `squadsync.db` (the Order table changed in Phase 6).
- Hosting for private team testing (branch deploy/render, 19 Dec; README "Deploy to Render"; tests in
  `tests/test_render_deploy.py`): ONE free Render web service from `render.yaml` (Docker: root `Dockerfile`, Node
  builds the app, Python serves it + the API; `.dockerignore` keeps out .env, tokens, live_fixtures, *.db,
  node_modules). On Render (`RENDER` env var present) `config.check_render_safety` refuses DATA_MODE live/replay and
  an empty SITE_PASSCODE, and `mcp_client._post` refuses every Swiggy connection. Every page and /api call needs the
  passcode except `/api/health` (Render's health check). The free tier has no lasting disk, so every start seeds the
  demo squad again (`render_start.py`); DEMO_CLOCK=20:20 there.
- Squad chat (21 Dec, branch feat/squad-chat, waiting for the team's check; `services/squad_chat.py`,
  `routes/squad_chat.py`, `components/chat/`; tests in `tests/test_squad_chat.py`):
  - One feed per squad (group carts only; a solo cart has no chat and writes no lines): people's messages + event
    lines (started, joined, left, preferences ready/changed, plan asked (option count, with/without AI), plan used,
    restaurant picked, locked, unlocked, marked paid, received, received undone, ordered, delivered). An event is
    stored as a key + ids and worded per viewer when read ("You" / "Arjun", "your" / "their", "Riya's").
    Lines never carry budgets, diets, cravings or money.
  - Pay lines (marked paid, received, received undone) reach ONLY the host and the member they're about; other
    members never get them, and unread counts never include event lines at all. The tracking page follows the
    same rule for "paid ✓ / owes the host" (`OrderPerson.settled`, tested in `test_orders.py`).
  - Members only (403 `not_member`; someone who left can neither read nor post). Posting: text ≤ 300 characters,
    one line (422 `empty_message` / `message_too_long`), or a quick reply ("I'm in", "Make it cheaper?",
    "Order now!"; after ordering "Where's the rider?"; 422 `bad_quick`). 1 message a second and 60 an hour per
    person (429 `too_fast` / `too_many_messages`). Open while lobby/open/locked and until 2 h after delivery;
    cancelled or later → read-only (409 `chat_closed`).
  - "Delivered" is written once, by the first poll after the simulated arrival (`once_key` unique). The order
    lines show the TRACKING page's times for every viewer (`squad_chat.order_times`, same functions as
    `order_view`): "placed the order" = placed time, "delivered" = the story arrival ("Delivered at 8:53 PM"),
    not the app-clock moment the sped-up trip ended. So a message typed after delivery can show an earlier
    time than the delivered line (people's lines use the app clock).
  - Transport: the existing 2.5 s poll. `/api/carts/mine?chat=CODE&after=ID` sends only newer lines (first load:
    the last 50; `fresh` = replace the list). The poll carries my active squad's chat, else my newest group order
    whose chat is still open. No squad → no query, `chat: null` (pages as before).
  - Layout: 1280px+ a chat panel beside the lobby / squad / cart page (lg 1024–1279 unchanged); narrower, a
    "Squad chat" row that opens a sheet (a centred dialog from 768px); the tracking page always uses the row.
    The bell shows "New message(s) from …" (opens the page with `?chat=open`).
  - Read = seen: lines count as read only while the panel/sheet is on screen AND its browser tab is visible
    (a panel in a background tab doesn't clear "N new"). The box empties as soon as a message is sent (words
    typed meanwhile stay); a refused message comes back with the server's reason ("One message a second, please.").
  - The AI never reads the chat (ai_mediator, squad_planner and apka_ai don't import it; tested).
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
