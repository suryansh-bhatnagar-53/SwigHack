# SquadSync: handoff report (18 Dec 2026)

What has been built since the team's last merge (`fec2339`, PR #7 "phase 6"). It is for the teammates taking over the code.
The full rules and decisions are in `CLAUDE.md` (the "Decisions so far" section) and `README.md` §5.

## 1. Where the code stands

| | |
|---|---|
| Last team merge | `fec2339` (Phase 6: order + tracking) |
| Committed on `main` (local, **not pushed**) | `897a3d2` "Updated the UI and integrated the system with Apka AI": UI port Steps 1–5, Phase 7 Steps A + B, C1–C3, notifications, votes |
| **Not committed yet** | The tracking map (section 2.9) + `.env.example` TomTom/MOCK lines + `.gitignore` `*.db.bak` |
| Backend tests | **387 passed** (`.venv\Scripts\python -m pytest -q`) |
| Frontend build | `npm run build` passes |
| Pushed to GitHub | **No.** Suggested: push to a branch and open a PR. Don't push straight to `main`. |

## 2. What was built

### 2.1 UI port (Steps 1–5, all approved by the team on 18 Dec)
1. **New look:** left sidebar (« Collapse) + top bar, photo cards, "What's on your mind?" categories (`/category/:id`),
   Top restaurants row, filter pills, our own logo + orange, place and dish photos (Wikimedia, credited in `IMAGE_CREDITS.md`).
2. **Real delivery location:** Leaflet map + draggable pin, TomTom address search + pin names (**backend only**, key never
   reaches the browser), GPS, campus chips near campus. Files: `routes/geo.py`, `services/tomtom.py`, `LocationPicker.jsx`, `MapPicker.jsx`.
3. **Any city:** no snapping to campus. Gate/class deadlines apply only near campus. Mock restaurants follow a far pin
   (`MOCK_FOLLOWS_LOCATION`). `AreaNote` banners.
4. **ETA breakdown:** cooking + ride (+ traffic) + handover on the menu and on tracking (mock). Live/replay show "Swiggy's estimate".
5. **Live traffic:** TomTom Routing traffic delay is added to mock rides (`services/traffic.py`). It is cached and has a daily cap. Without it the app shows "Estimate (no live traffic)".

### 2.2 Phase 7 Step A: squad delivery spot
One delivery spot per squad. Only the host changes it, and only in a lobby or an open cart. A "Use Main Gate" hint appears when members live in different hostels.
`PATCH /api/carts/{code}/delivery`, `components/cart/SquadDeliverySpot.jsx`.

### 2.3 Phase 7 Step B: demo reset script
`scripts/reset_demo.py` backs up the DB to `squadsync.db.bak` and seeds Arjun (host) + Riya + Kabir, each with a gate deadline and preferences.
`--stage lobby|cart`. It refuses live mode unless `--allow-live`. Suggested `DEMO_CLOCK=20:20`.

### 2.4 C1: plans update themselves
When someone joins, leaves, or changes their budget/diet/cravings, the spot or the deadline, the stored AI plan is
re-fitted **without calling the AI**. Unchanged people keep their dishes. Changed people get new dishes by the fallback rule, and
everything is re-checked. If an option no longer works, it is dropped with a reason ("Plan again").

### 2.5 C2: pick the food ourselves
In the lobby, the host picks a restaurant (`POST /api/carts/{code}/restaurant`) and everyone adds their own dishes.
If my share goes over my lobby budget, only I see a warning (`BudgetNote`, `PickOwnBanner`). It never blocks.

### 2.6 C3: Apka AI (free chat), nav item below Orders
`/ai`, `pages/ApkaAiPage.jsx`, `services/apka_ai.py`, `routes/assistant.py`.
- You chat, and the AI fills a "brief": for me or for the squad, food, mood, veg, budget, time.
- **For me:** it gives ready carts that fit the budget and the time. "Show other carts" shows more, and "Use this cart" creates a normal solo cart.
- **For the squad:** it starts a normal lobby with my preferences.
- The AI never sees restaurant data and never orders or pays.
- With no key, an AI error, or more than 40 AI messages per person per hour, it falls back to simple rules, labelled "without AI".

### 2.7 Lobby / squad AI improvements
- **"How do we pick the food?"** card in the lobby: ✨ AI picks for each of us | Browse & pick ourselves.
- **Any member** can ask for the AI plan. **"Use this" stays host only.** The plan says who asked.
- The planner reads up to 8 menus per pass and widens to the home list if the search finds nothing.
  It shows a clear message if no menus load.
- If the AI suggests an over-budget or wrong-diet dish, the app swaps that person's dishes (labelled
  "Adjusted by the app") instead of dropping the whole option.
- `AI_RETRIES=2` (Gemini sometimes answers 503).
- **Votes:** each member can tap "I want this" on one plan option, and the most-wanted one is marked. Voting never
  orders: the host still taps "Use this". (`POST /api/carts/{code}/plan/vote`)

### 2.8 Notifications + layout clean-up
- Bell in the top bar + red count on "Squad" for squad/order news (`NotificationsContext`, read ids in localStorage).
- The lobby/plan card was removed from the cart sidebar, so the page content is full width.
- The "Need it by…" banner was removed from pages. Use the top-bar button.
- Footer + "Illustrative photos" lines are **hidden** (`lib/smallPrint.js` `SHOW_SMALL_PRINT = false`). Flip to `true`
  if the submission needs them.
- Swiggy rate limit: after repeated HTTP 429s the app waits longer each time before calling Swiggy again (60 → 120 → … → 600 s max).

### 2.9 NEW, not committed yet: real-app style tracking map
- **Backend** (`services/road_route.py`): when a **mock** order is placed, the backend asks TomTom for the road route **once**
  (≤ 3 s, ≤ 300 points) and freezes it on the order. It uses a straight line instead if there is no key, the cap is reached, there is an error, the answer is slow, or the route
  is unbelievable (> 2.5 × straight + 1 km: our fictional mock places can be off the roads). In that case the UI chip says
  "Approximate route". Swiggy orders get no route and no restaurant point, because Swiggy gives no coordinates. The order view
  now sends `restaurant_point`, `delivery_point`, `route`, `route_source`, `rider_progress`. The route and coordinates are never logged.
- **Frontend** (`components/order/TrackingMap.jsx`, `lib/route.js`, `pages/OrderPage.jsx`):
  - **Map:** Leaflet with OSM attribution, a restaurant marker and a delivery pin with the spot name. The part of the route already covered is grey and the rest is orange.
  - **Rider:** our scooter icon glides along the route and turns to its heading. "Follow rider" keeps the map on it. With reduced motion turned on, the rider jumps instead of gliding.
  - **Phones:** a draggable sheet (collapsed / half / full).
  - **Wider screens:** md has the map and the details side by side, half each. lg makes the details 380 px wide, and xl 440 px.
  - **Labels:** a "Demo rider · Simulated" card whose call button is disabled ("Simulated for prototype"). Chips "Simulated rider" (+ "Approximate route").
  - **Swiggy orders:** only the pin + a note.
  - The old `RouteMap.jsx` is deleted.
- **Model changed** (`Order` has new columns). **Everyone must delete** `backend/squadsync.db` after pulling.

## 3. Setup after pulling
1. `backend/.env`: compare it with `backend/.env.example`. The new settings are `TOMTOM_API_KEY` (optional, free key from
   developer.tomtom.com), `TOMTOM_DAILY_CAP=2000`, `MOCK_FOLLOWS_LOCATION=true`, and `AI_PROVIDER` + `GEMINI_API_KEY` or `ANTHROPIC_API_KEY`
   (optional). **Never commit keys.**
2. Delete `backend/squadsync.db` (or run `scripts/reset_demo.py`). The DB tables changed.
3. `pip install -r requirements.txt` and `npm install`. No new libraries came with the tracking map. Leaflet and react-leaflet were
   already in from UI Step 2.
4. Backend: `.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000`. Frontend: `npm run dev`.

## 4. What to test by hand (mock mode is easiest)
`.env`: `DATA_MODE=mock`, `DEMO_CLOCK=20:20`, `DEMO_SPEED=20`, then `.venv\Scripts\python scripts\reset_demo.py --stage cart`.
Use three windows: `localhost:5173` (Riya), `arjun.localhost:5173`, `kabir.localhost:5173`.
1. **Lobby:** start "Plan with squad", set preferences, ask for the AI plan as a member, vote on options, and have the host tap "Use this".
2. **Plans update themselves:** change one member's budget after a plan is shown. Their dishes change and the others' stay.
3. **Browse & pick ourselves:** the host picks a restaurant. Go over your budget and check that only you see the warning.
4. **Apka AI:** chat "veg food under ₹150 by 9 pm", then "Use this cart". Also try the squad brief.
5. **Bell + red count:** the other windows get notified about votes, plans and orders.
6. **Tracking map:** Arjun locks and places the order.
   - The rider waits at the restaurant while the food cooks, then moves along the route, and the line turns grey behind it.
   - When the order is delivered, the rider sits on the Main Gate pin.
   - Try the sheet on a phone width and the "Follow rider" toggle.
   - Riya and Kabir see the same map.
7. Check widths 360, 768 and 1440 px.

## 5. Known limitations
- Fictional mock restaurants are often off the road network, so many get "Approximate route" (straight line).
- The rider glide is slowed down in hidden/background browser tabs (browser behaviour).
- The route (≤ 300 points) is sent again on every 2.5 s poll.
- Live/replay orders: no rider on the map (Swiggy gives no restaurant location).
- The AI sometimes overshoots budgets. The app now repairs or drops such options, but a prompt tweak is still on the Phase 7 list.
- Live menus need `SWIGGY_ADDRESS_ID` (Swiggy's menu tool has no lat/lng), so far-away pins in live mode may not open menus.
- Swiggy rate-limits after ~50 quick calls. The app then waits up to 10 minutes and falls back to recording → mock.
- `backend/squadsync.db.bak` holds demo login tokens. It is now git-ignored (`*.db.bak`). Keep it that way.

## 6. Still to do (Phase 7 list in CLAUDE.md)
- Prompt tweak to reduce AI budget overshoots.
- Frontend retries the demo-users call while the backend is starting.
- Replace the browser's native confirm boxes with our own dialog.
- Team's manual check of Phase 6, the tracking map and Steps A/B, then responsive polish and recording the demo (due 22 Dec).

## 7. Rules to keep (short version; full list in CLAUDE.md)
- Orders are **simulated**: never sent to Swiggy. Swiggy access is read-only (4 allowlisted tools).
- TomTom and the LLM are called only from the backend (`services/tomtom.py`, `services/ai_mediator.py`).
- No Swiggy images, logo or colours. Swiggy text never goes into AI prompts.
- The backend owns all time maths (`clock.now()`). Money is whole rupees, and the bill split is in `bill_split.py`.
- The repo is private (competition rules). Never commit `.env`, `.swiggy_tokens.json`, `*.db`, `*.db.bak`.
