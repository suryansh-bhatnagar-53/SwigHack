# 🍱 SquadSync

**Order food together, before the hostel gate closes.**
SquadSync helps college hostellers order as a group: everyone adds their own dishes to one cart,
the app only suggests restaurants that can deliver before the earliest deadline (hostel gate
closing or next class), and the bill is split fairly, with shared dishes divided among the
people who share them.

Student prototype for Swiggy's *Food for Thought 2.0* case competition.
**Private repo: do not publish.** Fictional mock data by default; real Swiggy data only
read-only (Phase 6.5). No real orders, no real payments.

---

## 1. Setup (one time)

You need **Python 3.14 or 3.12**, **Node.js 20.19+ / 22.12+**, and **Git**.

### Windows setup (read this first)
Clone the repo into a **short path: under ~60 characters, and not inside OneDrive**.
```powershell
git clone <repo-url> D:\SwigHack
cd D:\SwigHack
(Get-Location).Path.Length     # should print less than 60
```
**Why:** most Windows programs can't use file paths longer than 260 characters. Files inside
`backend\.venv` and `frontend\node_modules` already add ~80-100 characters of their own, so a
long repo path breaks the install with errors like
`DLL load failed ... The filename or extension is too long`.
**Why not OneDrive:** OneDrive folders have long paths (`C:\Users\<you>\OneDrive - <College>\Documents\...`),
and OneDrive tries to sync and lock the thousands of small files in `.venv` and `node_modules`.

### Backend
```powershell
cd backend
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```
- `py -3.14` says "No suitable Python runtime found"? Run `py -0` to see the installed versions,
  then use the tag shown, e.g. `py -V:Astral/CPython3.14.3 -m venv .venv`.
- macOS/Linux: `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements.txt`, `cp .env.example .env`.
- We call `.venv\Scripts\python` directly instead of "activating" the venv, because
  PowerShell often blocks `Activate.ps1`.

### Frontend
```powershell
cd frontend
npm install
```

## 2. Run (two terminals)

| Terminal 1: backend (in `backend/`) | Terminal 2: frontend (in `frontend/`) |
|---|---|
| `.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000` | `npm run dev` |

Open **http://localhost:5173**. The API docs are at **http://127.0.0.1:8000/docs**.

To reset all data: stop the backend, delete `backend/squadsync.db`, start it again.
(Or use `scripts/reset_demo.py`, which also seeds the demo squad: see "Recording the demo".)

### After pulling Phase 5 (do this once)
Phase 5 added database columns (`Cart.bill_json`, `Cart.bill_version`, `CartMember.marked_share`),
and we have no migrations. **Stop the backend, delete `backend/squadsync.db`, then start the
backend again**; it creates the new tables and the three demo users by itself.
```powershell
Remove-Item backend\squadsync.db    # from the repo folder, with the backend stopped
```
Do the same whenever someone changes `backend/app/models.py` (Phase 4 needed it too).
Without it, cart requests fail with an error like `no such column: cart.bill_json`.

### Trying a squad on one laptop
Each browser address keeps its own login, so you can be three people at once:
open **http://localhost:5173**, **http://arjun.localhost:5173** and **http://kabir.localhost:5173**
(Chrome and Edge send any `*.localhost` address to your own computer), and on each one tap a
different **Log in as …** demo button. For the recorded demo, use three windows instead
(e.g. Chrome, Chrome Incognito, Edge) so all three are on screen.

### Recording the demo
The same starting point every time: Arjun (host), Riya and Kabir in a squad lobby, delivering to
Main Gate, each with their own hostel gate as the deadline (Arjun 9:00 PM, Riya 9:30 PM, Kabir
10:30 PM, so the squad deadline is Arjun's), preferences already filled in.

1. In `backend/.env`: `DATA_MODE=mock` (or `replay`) and `DEMO_CLOCK=20:20`. At 8:20 PM, with
   mock data and Main Gate, a few places make Arjun's 9:00 PM gate, some are tight, some too late.
   (At 20:35 none of the fictional restaurants make it.)
2. **Stop the backend** (Windows can't delete a database that is open).
3. From `backend/`:
   ```powershell
   .venv\Scripts\python scripts/reset_demo.py                # lobby: plan the order live on camera
   .venv\Scripts\python scripts/reset_demo.py --stage cart   # or: plan already applied (without AI)
   ```
   It refuses to run in live mode unless you add `--allow-live`. It backs up the old database to
   `squadsync.db.bak`, seeds through our own API (every rule applies) and prints the squad code.
4. Start the backend and the frontend.
5. Open three windows: **http://localhost:5173** (Riya), **http://arjun.localhost:5173** (Arjun),
   **http://kabir.localhost:5173** (Kabir), and tap each one's **Log in as …** demo button.
   A window opened before the backend was ready waits for it: the demo buttons, the campus spots and
   a saved login appear by themselves (it asks again every 2 s, for up to 30 s).
6. Each window keeps its own settings (location, need-by, VEG, filters). If one looks off, open
   **Status** in that window and tap **Reset this browser's demo settings**.

### Apka AI, self-updating plans, picking food yourselves
- **Apka AI** (left nav, below Orders; bottom bar on phones): chat about what you want ("just me, something
  spicy with chicken, under ₹250, by 10 pm"). It fills in a brief (who, food, mood, veg, budget, time), asks
  for what's missing, then shows 1–3 carts the app has checked against your budget and time. **Show other
  carts** looks again without the places already shown (3 times). **Use this cart** makes a normal cart;
  you still lock and confirm it yourself. Say you're with friends and **Make the squad** starts a squad with
  your preferences, then shows the code, the link and a message to copy or share with your friends.
  Write in English, Hinglish ("bhai 4 log, 200-200, 9 baje tak") or Hindi: it answers in the same language.
  Without an AI key it answers with simple rules (labelled "without AI").
- **Plans update themselves:** in a squad lobby, if someone changes their preferences, joins or leaves after
  "Plan our order", each option is updated at once (only that person's dishes change; no AI call). An option
  that can't work any more is removed, with the reason.
- **Pick food ourselves:** in the lobby, the host can choose a restaurant from the normal menu pages instead
  of planning. Everyone adds their own dishes; anyone whose share goes over their budget sees a private
  warning.

## 3. Test
```powershell
cd backend
.venv\Scripts\python -m pytest -q
```

## 4. Architecture

```
  Browser (React + Tailwind)                      Phones / laptops of the squad
  ┌──────────────────────────────┐                 each polls the shared cart every 2.5 s
  │ pages/ ─► api/client.js      │
  └──────────────┬───────────────┘
                 │  fetch("/api/...")   (Vite dev server forwards /api to port 8000)
                 ▼
  FastAPI  backend/app/main.py
  ┌──────────────────────────────────────────────────────────────────┐
  │ routes/   auth · discovery · carts · lobby · orders · chat       │
  │    │            │                                                 │
  │    │            ├──► services/  clock · geo · time_filter ·       │
  │    │            │               cart_logic · bill_split ·         │
  │    │            │               order_logic · delivery_sim ·      │
  │    │            │               lobby · squad_planner ·           │
  │    │            │               ai_mediator ──► Claude or Gemini  │
  │    │            │                               (optional)        │
  │    │            │                                                 │
  │    │            └──► providers/  DataProvider (one interface)     │
  │    │                    ├── MockProvider ──► mock_data/*.json     │
  │    │                    └── SwiggyMCPProvider (read-only)         │
  │    │                         live:   Swiggy MCP, saves a copy ──┐ │
  │    │                         replay: only the saved copies ◄────┘ │
  │    │                         (app/data/live_fixtures/)            │
  │    ▼                                                              │
  │ models.py ──► SQLite file (users, carts, items, orders)           │
  └──────────────────────────────────────────────────────────────────┘
         DATA_MODE=mock|live|replay in backend/.env picks the provider
```

**Why a provider layer?** The rest of the app asks one interface for restaurants and menus,
and doesn't know or care where the data comes from: our fictional JSON (mock), Swiggy's MCP
server (live), or answers recorded from it earlier (replay). Switching changes nothing else.
**If Swiggy can't answer** (network down, login expired, too many requests), live mode uses the
recorded copy, then mock data, and the page badge says which one you are looking at.

## 5. How each feature works

| Feature | Status | How it works (simple version) |
|---|---|---|
| Health check | ✅ Phase 1 | The home page calls `GET /api/health`. The backend answers with its data mode, the app's time, and (mock mode) how many restaurants the provider loaded. |
| Demo clock | ✅ Phase 1 | `DEMO_CLOCK=21:05` in `.env` makes the app act as if the server started at 9:05 PM; the clock keeps ticking. All time logic asks `services/clock.py`, so the whole app agrees on the time. |
| Responsive layout | ✅ Phase 1 (frame) · ✅ new look (UI port) | Phones: top bar + bottom tab bar; below 640px the top bar has a second line with the full delivery spot name. 768px+: a left sidebar (Home, Squad, Cart, Orders) that folds to icons with **« Collapse** (remembered in the browser), and a top bar with **Delivering to** and the **⏰ deadline** picker. While you're in a squad (lobby or squad cart), **Delivering to** shows the squad's spot with a 👥 squad chip and opens the squad page, and the home, category and menu pages use that spot too (the host changes it there). 1024px+: the squad/cart panel on the right of the home, category and menu pages. The restaurant grid picks its number of columns from the space it has. |
| Look: photos, categories, cards | ✅ UI port | Ported from the team's reference design: our own logo and orange, photo cards (outlet photo, signature dish bubble, rating star), **What's on your mind?** round category photos (each opens `/category/ID`: the restaurants near you that serve it), **Top restaurants** row, filter pills + sort dropdown, and on the menu "Inside the outlet" / "Kitchen" photos and a photo per dish. **Photos are for our fictional mock restaurants only** (Wikimedia Commons, every file credited in [IMAGE_CREDITS.md](IMAGE_CREDITS.md), labelled "Illustrative photos"). Live/replayed Swiggy restaurants get no photos of their own: their food category's photo. Categories are our own data (`backend/app/data/categories.json`). **Veg food never shows meat:** every photo is marked by eye as showing meat or not; a veg dish, a pure-veg restaurant or a veg-only cuisine (Jain, Satvik, …) gets only veg photos. When there's no allowed photo of that food, it shows the restaurant's own place photo (one without meat in it), else a neutral veg thali photo; the emoji only if a photo fails to load. With **VEG** on, meat-only categories (Seafood) are hidden from the category row. Neighbouring restaurant cards avoid repeating the same photo where another fits. Tested in `backend/tests/test_photos.py`. |
| Location (map, search, GPS, campus spots) | ✅ Phase 2 · ✅ map picker (UI Step 2) · ✅ any city (UI Step 3) | Tap **Delivering to ▾**. A map (OpenStreetMap) with a 📍 pin: tap the map or drag the pin. **Search** an area, street or building (suggestions as you type, India first, places near the pin first). **Use my current location** moves the pin to your GPS position. Under the map you see what the pin is called (its address). Near campus, the campus spots are orange dots and quick-pick chips with their gate times; a pin within 250 m of a spot counts as that spot, so hostel gate deadlines work. **Deliver here** saves it in the browser (localStorage). Address search and pin addresses come from TomTom, through our backend (the key never reaches the browser). Without a TomTom key (or when TomTom fails or today's limit is reached) everything still works except search: the pin is called "Pinned location (lat, lng)". **Any city:** a pin far from campus (more than 3 km from its centre) stays where it is. There, hostel gate and class deadlines don't apply, so the "Need it by" picker offers only a time you pick (your campus choice comes back when you deliver to campus again). Mock data: with `MOCK_FOLLOWS_LOCATION=true` (default) the fictional restaurants move around your pin, each at the same distance and direction as from campus, with the banner "Demo restaurants (fictional) near your pin."; with `false` you see "No demo restaurants here: use live mode." Live data searches Swiggy at your pin (menus still load for the saved Swiggy address, `SWIGGY_ADDRESS_ID`); replay says its answers were recorded near campus. |
| Nearby restaurants, distance, ETA | ✅ Phase 2 | `services/geo.py`: straight-line (haversine) distance × `ROAD_FACTOR` (1.35, because roads wind) = estimated road distance, shown as "~2.4 km". ETA = prep time + that road distance at 20 km/h + 5 min handover, shown as a 5-minute range like "25–30 min". The menu page and order tracking show it split up (UI Step 4), e.g. "🍳 ~15 min cooking + 🛵 ~12 min ride + 5 min handover · ≈ 32 min. Deadlines use 35 min, the slow end of 30–35 min." Badges, deadlines and the delivery simulation all use that slow end. Swiggy restaurants say "Swiggy's estimate" (Swiggy gives one number). After this change, delete `backend/squadsync.db` once (the orders table has a new column). Restaurants outside their opening hours are greyed out with "Closed now · opens 11:00 AM" (hours past midnight work too). This is for mock data; with Swiggy data the app shows Swiggy's own distance and delivery time (see Phase 6.5). |
| Filters, sorting, ratings, menu | ✅ Phase 2 | Filters: Pure Veg, Non-Veg, Rating 4.0+, Under ₹300 (for two), Under 30 min, cuisines. Sort: Relevance (rating vs speed), Rating, Delivery time, Cost. Open places always come first. Menu: Recommended (bestsellers) then Starters, Mains, Combos, Desserts, Drinks (a Swiggy menu keeps Swiggy's own sections, in Swiggy's order); green/red veg dots; a Veg only switch. Phones get a Sort & filter bottom sheet; 768px+ gets a filter column. |
| Time-bound ordering ⭐ | ✅ Phase 3 | Tap **"Need it by a certain time?"** and pick a hostel gate, "before my next class" (class start − 10 min), or your own time. `services/time_filter.py` works out the deadline with the server clock and gives each restaurant a badge, using the *slow* end of its ETA window: 🟢 arrives with 10+ min spare · 🟠 tight (0–9 min spare) · 🔴 too late, closed, or closing before it can cook. 🔴 ones are hidden behind "Show". After a gate closes (until 6 AM) its deadline has *passed*; after the last class there's no class deadline. Pages refetch every 60 s, so a page left open counts down and badges change on their own. Group deadline = the earliest member's, with their name (`group_deadline()`, shown on the squad and cart screens). |
| Login (mock OTP) | ✅ Phase 4 | Name + 10-digit mobile → "Send OTP". No SMS is sent: the prototype shows the OTP (`MOCK_OTP`, default 1234). The first login creates the account. The backend gives a random token, which the browser keeps in localStorage and sends with every request. Three one-tap **demo logins** (fictional people: Riya, Girls Hostel A, gate 9:30 PM · Arjun, Sai Hostel (Boys), 9:00 PM · Kabir, Boys Hostel B, 10:30 PM); logging in as one also sets their hostel and its gate as the deadline. They are our own users, not Swiggy accounts, so they work with mock, live and replay data; any other `DATA_MODE` hides the buttons and the API refuses them. |
| Solo + group cart ⭐ | ✅ Phase 4 | **ADD** on any dish starts a solo cart (one restaurant per cart). **Start Group Order** makes a squad with a 6-character code and an invite link (`/join/CODE`). Every item is tagged with who added it, and the cart is grouped by person. Each member joins with their *own* "need it by" deadline; the **squad deadline is the earliest one, and the screen says whose it is** ("Squad deadline: 9:00 PM · Arjun's (Sai Hostel (Boys) gate)"). If that makes the restaurant 🔴, every member sees a red strip naming the person ("Food would arrive after Arjun's deadline…"); adding items still works. Everyone's screen updates within 2.5 s (polling `GET /api/carts/mine`). |
| Squad rules (server-side) | ✅ Phase 4 | Checked by the backend (`services/cart_logic.py`), not just hidden in the UI, and covered by tests: only the **host** can lock, unlock, cancel and (Phase 6) place the order; everyone, host included, can change or remove **only their own items**; nothing changes once the cart is **locked**; locking and ordering are refused while the **restaurant is closed**. **Shared dishes:** only the person who added a dish can mark it shared and choose who splits it; they are always included. **Leaving:** removes your items and takes you out of every split; not allowed once the cart is locked or after you've paid the host; the host cancels instead (not allowed once anyone has paid). **Already in another cart?** Starting or joining asks "You already have a cart from X. Discard it and join Riya's squad?" (a member *leaves* their squad instead of discarding it). |
| Squad deadline on home & menu | ✅ Phase 5 | While you're in a squad of 2+, the home list and the menu race the **squad's** earliest deadline, labelled "👥 Squad deadline · Arjun's" (or "yours"). The page sends `&squad=CODE` with your login; the backend checks you're really in that squad, otherwise it quietly uses your own deadline. |
| Bill split ⭐ | ✅ Phase 5 | The cart shows the bill: **Item total**, **Delivery fee** (₹30), **Platform fee** (₹6), **GST** = 5% of the food, *to the paisa* (5% of ₹198 = ₹9.90), and a **Rounding** line (−₹0.49 to +₹0.50) so the lines add up to a whole-rupee **Total**. Who pays what (`services/bill_split.py`): your own dishes are yours; a shared dish is split equally among the people sharing it; fees + GST are shared in proportion to each person's food. All exact fractions (`fractions.Fraction`), rounded **once**: members round *down* to whole rupees and the host pays the rest, so the shares always add up to the total. Example: Riya (host) shares Chole Kulche ₹109 three ways and Arjun has Aloo Paratha ₹89 → Item total ₹198 + ₹30 + ₹6 + GST ₹9.90 + Rounding ₹0.10 = **₹244**; Arjun pays ₹154, Kabir ₹44, Riya ₹46. Someone who added nothing pays ₹0. While the cart is open it's an *Estimate*; **locking freezes it** (🔒 Final). Fees come from `.env` (`DELIVERY_FEE`, `PLATFORM_FEE`, `GST_PERCENT`). |
| Manual pay | ✅ Phase 5 | Squads only (a solo cart has no one to pay). The host adds a **UPI ID** (on the account page or in the cart; only its shape, `name@bank`, is checked). After the host locks, each member sees **"Pay ₹X to Riya"**, the UPI ID with **Copy UPI ID**, and **I've paid**; they pay from their own UPI app. No UPI links or QR codes: SquadSync never starts a real payment ("Payment simulated for prototype"). The host gets a checklist with **Received ✓** (and **Undo**), and can tick someone who paid in cash without waiting for their "I've paid". **Place order** is enabled once everyone is received; otherwise the confirm screen lists who hasn't paid and offers **Place anyway**. **If the host unlocks and changes the cart**, the next lock makes a new bill (v2): anyone whose share changed goes back to "not paid" with a notice ("Your share is now ₹170 (you'd paid ₹134): pay ₹36 more to Riya"); people whose share didn't change keep their tick. |
| Order + delivery tracking, history ⭐ | 🔨 Phase 6 (built, waiting for the team's check) | **Orders are simulated: saved in our own database and never sent to Swiggy, in any data mode** (the data providers are read-only and have no "place order" code at all; `place_food_order` stays off the allowlist). After locking, the host taps **Review and place order →**, which opens the **confirm screen** (`/cart/confirm`): restaurant, delivery spot, the live 🟢🟠🔴 badge for the squad deadline, each person's dishes and share, the bill, and anyone whose money isn't received yet. Only this screen places the order (`host_confirmed: true`); with live or replay data it says **"Simulated order — not sent to Swiggy"**, and always "Payment simulated for prototype". Then **everyone in the squad** lands on the **tracking screen** (`/orders/ID`; members on the cart or squad page move there by themselves): Order placed → Preparing your food → Rider picked it up → On the way → Delivered, a 🏪 —— 🛵 —— 🏠 route where the rider glides along, "ETA 12 min · arrives 8:47 PM", and the deadline line, e.g. **"🟢 Arrives 13 min before Arjun's gate closes (9:00 PM)"** or "🔴 … 5 min late for …". `services/delivery_sim.py` tells the story `DEMO_SPEED` times faster (60 = one minute per second): the delivery takes the slow end of the ETA (the number the badge used); cooking is the restaurant's prep time (mock) or half of Swiggy's delivery time. Arrival is compared with the squad deadline as it was when ordering, with the same sum as the badge. Each person's dishes and share are listed; **"paid ✓ / owes the host"** shows only to the host and to that person (squad-mates don't see who has paid). While it's on its way, a **🛵 Order on the way · 12 min** bar shows on every page. An ordered cart no longer counts as "your cart", so the squad can start or join the next cart or lobby straight away. **Orders** tab: history, newest first, with the total, **your share**, the status and "⏱️ Planned in …" for squads planned in a lobby. |
| Live tracking map | 🔨 (built 18 Dec, waiting for the team's check) | The order page shows a map (OpenStreetMap) with the restaurant, your delivery spot and the road between them. For demo restaurants the backend asks TomTom for the road route **once** when the order is placed and saves it with the order; if TomTom has no key, is slow (> 3 s) or gives an odd route, a straight line is used and the map says **Approximate route**. A **simulated rider** (our scooter icon) moves along the route as the server's delivery simulation goes on; it is not a real delivery partner. **Follow rider** keeps the map on it. Phones: drag the sheet up/down for details. Swiggy orders: Swiggy doesn't share restaurant locations, so only your pin is shown. |
| Live Swiggy data (read-only) | ✅ Phase 6.5 | `DATA_MODE=live`: the backend talks to Swiggy's MCP server (`providers/mcp_client.py`) with the team's own Swiggy login and may call only **4 read-only tools**: `search_restaurants`, `get_restaurant_menu`, `search_menu`, `fetch_food_coupons`. Any other tool (carts, orders, `apply_food_coupon`, …) is refused before any network call, and a test proves it for every tool Swiggy lists. Swiggy's search needs a word, so the home page searches `LIVE_SEARCH_QUERIES` (biryani, thali, pizza, …) at the same time and merges them (~50 restaurants). `providers/swiggy_mapping.py` turns Swiggy's JSON into our shapes, using **structured fields only** (Swiggy's text replies are never used): Swiggy's own distance and delivery time (no `ROAD_FACTOR`), prices rounded half up to whole ₹, a dish without an in-stock flag shows **Sold out** and can't be added, a place without ratings shows "New", emoji instead of Swiggy's photos. The menu keeps Swiggy's sections, says "+N more on Swiggy" where Swiggy shares only 10 dishes of a section, and shows a 🎟️ coupons count only when Swiggy has coupons (coupons are out of scope: Swiggy's cash-on-delivery list is always empty). Answers are cached for 5 min (searches on a ~1 km grid) and saved to `app/data/live_fixtures/` (git-ignored; no address or GPS in them). **If Swiggy fails**, the app leaves it alone for 60 s and shows the saved copy, then mock data. `DATA_MODE=replay` shows only the saved copies, with no network: the backup for recording the demo. A badge on the home and menu pages says **Live Swiggy data**, **Replay · recorded Swiggy data** or **Mock data**. |
| Squad lobby + AI Squad Mediator ⭐ | ✅ Phase 6.7 | **Not sure where to order?** On the Squad tab, **✨ Plan with squad** starts a squad with no restaurant yet. The food goes to one spot for everyone, the host's location at first, and the lobby says so ("Delivering to Girls Hostel A"). The host can **Change** it (lobby or open cart, until it is locked) with the usual map picker. If the squad lives in different hostels the app suggests, never forces: "Your squad lives in different hostels. Deliver to Main Gate so everyone can collect?" with a one-tap **Use Main Gate**. Everyone keeps their own deadline; restaurants, badges, the plan, "Use this" and the order use the squad's spot. Friends join with the code or link as usual. Each person fills in a **max budget** (their share, fees + GST included), **veg / non-veg** and a **craving** ("momos, something spicy"). Nobody sees anyone else's budget: the squad just sees "✓ ready". Once 2+ people are ready, the host taps **✨ Plan our order** (the button shows the stages: "Reading cravings… Finding restaurants… Checking budgets…"). (1) The AI (Claude or Gemini, `AI_PROVIDER`) turns the cravings into up to 3 search words. (2) The app searches (at most 3 searches), keeps open places that make the squad deadline (🟢/🟠), ranks them like the home page and reads at most 3 menus. (3) The AI proposes 2–3 carts as menu ids. (4) **The app checks every suggestion itself**: the dishes exist and are in stock, veg members get only veg, and each person's exact share (the real bill maths, fees, GST and rounding) fits their budget. Bad suggestions are dropped, with one retry. Each card shows the restaurant, its deadline badge, each person's dishes and exact share, your budget (on your line only), and why it fits. The host taps **Use this**: the app checks the option again (if the restaurant is now 🔴 for the squad deadline: "Deadline changed — plan again"; if a dish sold out or a budget changed: "plan again"), then the cart fills with everyone's dishes, tagged to them, and the normal edit → lock → bill → pay flow follows. **Without an AI key** (or if the AI fails) a simple rule-based plan is made and labelled "without AI". The cart shows **"⏱️ Planned in 2m 13s"** (lobby started → cart locked), and the backend logs a `METRICS` line per plan (model, calls, tokens, options proposed vs valid, AI or fallback). The AI never sees names (members are m1, m2…), dish descriptions or Swiggy's text, never does money maths, and never orders or pays. |
| Squad chat + activity feed | 🔨 (built 21 Dec, waiting for the team's check) | Every squad (lobby, squad cart, and its order until 2 h after delivery) has one feed: what people type (one line, up to 300 characters), quick replies (**I'm in**, **Make it cheaper?**, **Order now!**; after ordering **Where's the rider?**), and grey lines the app writes when something happens: someone started, joined or left the squad, filled in or changed their preferences, asked for a plan (how many options, with or without AI), picked an option or a restaurant, locked or unlocked the cart, placed the order (simulated), and when it was delivered (those two show the same times as the tracking page, e.g. "Delivered at 8:53 PM" in demo time). Each line is worded for whoever reads it ("You locked the cart" / "Arjun locked the cart"). **Who paid is private:** "marked their share as paid", "ticked … as received" and "took back the received tick" reach only the host and that member. Lines never show budgets, diets, cravings or amounts. Messages arrive with the normal 2.5 s refresh (only new lines are sent). 1280px+: the chat sits beside the lobby, squad and cart pages; narrower, a **Squad chat · 2 new** row opens it in a sheet; the tracking page always has the row. New messages from others show in the bell. At most one message a second and 60 an hour per person. Solo carts have no chat. The AI never reads the chat. |

(Each phase fills in its row.)

**Screenshot of the tracking map (for the submission):** `DATA_MODE=mock`, `DEMO_CLOCK=20:20`, `DEMO_SPEED=20` in
`backend/.env`, run `scripts/reset_demo.py --stage cart`, log in as Arjun, lock and place the order, then open the
order page. Take one while the rider is **On the way** (about 1 real minute after placing) at 1440 px and one at 360 px
with the sheet at half height.

## 6. API (planned; live list at `/docs`)

| Area | Endpoints |
|---|---|
| Health | `GET /api/health` ✅ |
| Campus | `GET /api/campus` ✅ · `GET /api/location/resolve?lat=&lng=` ✅ |
| Geo (TomTom, via our backend) | `GET /api/geo/search?q=&lat=&lng=` (3-100 characters; `{available, message, results: [{label, detail, lat, lng}]}`) ✅ · `GET /api/geo/reverse?lat=&lng=` (`{label, spot_id, source: spot\|tomtom\|fallback, message}`) ✅ · `/api/health` also says `tomtom: {enabled, calls_today}` ✅ |
| Categories | `GET /api/categories` (id, name, tagline, image, cuisines, keywords) ✅ · `GET /api/restaurants?…&category=ID` (only that category; 404 if unknown) ✅ · every restaurant card has `category_id` ✅ |
| Auth | `POST /api/auth/request-otp` · `POST /api/auth/verify-otp` · `GET /api/me` · `PATCH /api/me {name?, upi_id?}` (UPI shape checked; `""` clears it) · `POST /api/auth/logout` · demo logins (mock, live and replay modes): `GET /api/auth/demo-users` · `POST /api/auth/demo-login` ✅ |
| Discovery | `GET /api/restaurants?lat=&lng=` ✅ · `GET /api/restaurants/{id}?lat=&lng=` ✅ · both take an optional deadline: `&need_by=gate&gate_spot=girls-hostel-b` · `&need_by=class` · `&need_by=custom&by=21:30` ✅ · and `&squad=CODE` (with login): race the squad's earliest deadline, answer says whose in `squad_deadline` ✅ · both answers say where the data came from in `data_source` (`live`, `replay` or `mock`: the least live one on the page); the menu answer also has `coupons` (`null` unless Swiggy has some) and, per section, `more_on_swiggy` ✅ |
| Carts | `POST /api/carts` · `GET /api/carts/mine` (my lobby/open/locked cart + `live_order`: my squad's order on its way) · `GET /api/carts/{code}` · `GET …/preview` · `POST …/join` · `POST …/leave` · `POST …/items` · `PATCH …/items/{id}` · `DELETE …/items/{id}` · `PATCH …/me` · `POST …/lock` · `POST …/unlock` · `POST …/cancel` ✅ |
| Squad lobby | `POST /api/carts/lobby` (start; the host's spot is everyone's) · `PATCH /api/carts/{code}/delivery {delivery_label, delivery_spot_id, delivery_lat, delivery_lng}` (host; lobby or open cart: the squad's spot; the cart view has `delivery_hint`) · `PATCH /api/carts/{code}/prefs {budget, diet, cravings}` · `POST …/plan` (host) · `POST …/plan/use {option}` (host) ✅ · the lobby is in the cart view as `lobby` (`my_prefs`, `ready_count`, `can_plan`, `ai_available`, `plan`); a locked cart that started as a lobby has `planned_in_label` |
| Errors | Our errors look like `{"detail": {"code": "already_in_cart", "message": "You already have a cart from …"}}`: 401 not logged in · 403 not allowed (`not_host`, `not_your_item`, `host_does_not_pay`) · 404 not found (`no_such_option`) · 409 wrong state (`cart_locked`, `already_paid`, `restaurant_closed`, `sold_out`, `already_in_cart`, `bill_not_final`, `nothing_to_pay`, `not_everyone_paid`, `no_restaurant_yet`, `not_lobby`, `not_enough_prefs`, `plan_stale`, `deadline_changed`, `not_confirmed`, `cart_not_locked`) · 404 `order_not_found` (also for someone else's order) · 422 bad input (`bad_upi`, `bad_deadline`). The UI shows `message`. |
| Bill & pay | The bill is **inside the cart view** (`bill`: lines, total, shares, frozen, version; plus `host_upi_id` and `pay_notice`) ✅ · `POST …/paid` (member: "I've paid") ✅ · `POST …/members/{user_id}/received {received: true\|false}` (host; false = Undo) ✅ |
| Squad chat | `GET /api/carts/mine?chat=CODE&after=ID` adds `chat` (`code`, `status`, `order_id`, `title`, `fresh`, `messages: [{id, kind: text\|quick\|event, text, author_name, is_mine, time_label}]`, `can_post`, `post_blocked_reason`, `quick_replies`): only lines newer than `after` (first load: the last 50; `fresh: true` = replace the list); without a squad `chat` is `null` · `POST /api/carts/{code}/messages {kind: "text", text}` or `{kind: "quick", quick}` (members; 201 + the line; 403 `not_member` · 409 `chat_closed` · 422 `empty_message`, `message_too_long`, `bad_quick` · 429 `too_fast`, `too_many_messages`) |
| Orders | `POST /api/carts/{code}/order {host_confirmed, place_anyway}` (host; locked cart, restaurant open, everyone's money received unless `place_anyway`, and `host_confirmed: true`; saves a **simulated** order and answers its tracking view) ✅ · `GET /api/orders` (my orders, newest first, with `my_share`) ✅ · `GET /api/orders/{id}` (tracking; squad members only) ✅ |

## 7. Settings (`backend/.env`)
See `backend/.env.example`. Each setting is explained there. Defaults are safe:
mock data, real orders off, real clock. `DATA_MODE` picks the data: `mock` (our fictional
restaurants), `live` (Swiggy, read-only) or `replay` (Swiggy answers recorded earlier, no network).

**Recording the demo at a set time:** put e.g. `DEMO_CLOCK=20:29` in `backend/.env` and restart
the backend. The app clock starts at 8:29 PM and keeps ticking, so badges change live on screen
as the hostel gate time gets closer. Empty `DEMO_CLOCK` = real time.

### Live Swiggy data (read-only, Phase 6.5)
Uses **your own** Swiggy account; only read-only tools are ever called. From `backend/`:
1. Log in once (opens Swiggy's sign-in page; *you* type your phone number and OTP there, the
   script never sees them). The tokens go to `backend/.swiggy_tokens.json` (git-ignored; never
   share or commit it). The app renews them by itself.
   ```powershell
   .venv\Scripts\python scripts/swiggy_login.py
   ```
2. List your saved Swiggy addresses (prints only ids and labels), and put the hostel's id in
   `.env` as `SWIGGY_ADDRESS_ID=`. Swiggy needs it for menus and coupons.
   ```powershell
   .venv\Scripts\python scripts/swiggy_addresses.py
   ```
3. Set `DATA_MODE=live` in `.env`, **delete `squadsync.db`** (Swiggy's restaurant ids differ from
   ours, so old carts would break), and restart the backend.
4. **Before recording the demo**, save Swiggy's answers so the demo also works without the
   network or if the login expires, then switch to `DATA_MODE=replay`:
   ```powershell
   .venv\Scripts\python scripts/record_live_fixtures.py sai-hostel-boys --menus 25
   ```
   Browsing the app in live mode saves what you see too. Swiggy refuses requests for a minute
   after ~50 quick ones (HTTP 429), so the script waits between restaurants (`--pause`, 4 s).

### AI planning (Phase 6.7, optional)
"Plan our order" works without any key (a rule-based plan, labelled "without AI"). To use an AI,
set `AI_PROVIDER` in `backend/.env` and paste that provider's key there (never into `.env.example`,
a chat or a commit), then restart the backend. Leave `AI_MODEL` empty for the default.

| `AI_PROVIDER` | Key | Default `AI_MODEL` | Cost |
|---|---|---|---|
| `anthropic` (Claude) | `ANTHROPIC_API_KEY`, from console.anthropic.com | `claude-haiku-5-5` | about US$0.002 per plan (US$0.004 with the one retry) |
| `gemini` (Google) | `GEMINI_API_KEY`, from aistudio.google.com | `gemini-3.5-flash-lite` | US$0 on Google's free tier (`cost_usd=0.0000` in the logs) |

Each AI call has a 20 s timeout and 1 retry; after that the plan is made without AI, and says so.

**Gemini free tier and privacy:** Google may use free-tier prompts and answers to improve its
products. That's why SquadSync only ever sends anonymised members (m1, m2…, with their budget,
veg/non-veg and cravings) and structured menu fields (ids, dish and restaurant names, cuisines,
rating, delivery minutes, price, veg, section, bestseller): never people's names, phone numbers,
hostels, addresses, dish descriptions or Swiggy's text replies. Don't type anything personal into
"cravings". For anything sensitive, use a paid key (Google doesn't use paid-tier data that way).

**After pulling Phase 6.7 or Phase 6, delete `backend/squadsync.db`** (new columns; there are no migrations).

### Address search (TomTom, optional)
Address search and traffic use TomTom; typed addresses and pin locations are sent to TomTom.
Without a key the app still works: map, pin and GPS, with the pin called "Pinned location (lat, lng)".
1. Sign up (free, no card) at **developer.tomtom.com**, open your dashboard, and copy the API key of
   the app it creates for you (or create one).
2. Paste it **only** into `backend/.env` as `TOMTOM_API_KEY=…` (never into `.env.example`, a chat or a
   commit), then restart the backend.
3. TomTom's free tier is **per API, per month**: Search 2,500, Reverse Geocoding 20,000, Routing 20,000.
   So the app stops calling an API for the day at its monthly amount ÷ 30 (Search ≈ 83 a day), and
   everything at `TOMTOM_DAILY_CAP` (2,000). Answers are cached for 5 minutes. `/api/health` shows
   today's counts. We don't use OpenStreetMap's Nominatim for search: its rules forbid search-as-you-type.
4. **Live traffic** (UI Step 5) uses the same key: for mock restaurants, TomTom's Routing API says how
   many minutes of traffic delay there are right now between the restaurant and your pin, and the menu
   page shows "🛵 ~9 min ride (+3 min traffic)". At most 20 restaurants per page (the nearest), cached
   5 minutes, and a page never waits more than ~3 s; otherwise it says "Estimate (no live traffic)".
   Badges, deadlines and tracking all use the time with traffic in it.

### Campus location
`backend/app/data/campus.json` uses our real campus centre (30.2688452, 77.9931416). To move it,
run this once (from `backend/`):
```powershell
.venv\Scripts\python scripts/move_campus.py LAT LNG
```
(replace `LAT LNG` with the latitude and longitude in decimal degrees, e.g. from Google
Maps → right-click → copy coordinates). It moves the campus
spots **and** the mock restaurants together, so every distance stays the same.
Then check the spot names in `campus.json` and fix any that are wrong.

## 8. Team
| Person | Owns |
|---|---|
| A: Frontend UI | layout, home, menu, pickers, tracking animation, responsive polish |
| B: Backend + data | mock data, providers, campus, geo, time filter, delivery sim, orders API |
| C: Group cart + bill | login, carts, polling, bill split, pay flow |

Rules for working together are in [CLAUDE.md](CLAUDE.md).

## 9. Deploy to Render (private team testing)
One **free** Render web service, one address, for the team to try SquadSync from their own phones and
laptops. The container serves the API **and** the built React app (no CORS, no second service), with
**fictional mock data only**, behind **one team passcode**. Competition rules forbid showing the
prototype publicly: never share the address or the passcode outside the team.

Files: `Dockerfile` (Node builds the app, Python runs it), `.dockerignore` (keeps `.env`, Swiggy tokens,
recordings, databases and `node_modules` out of the image), `render.yaml` (the Blueprint),
`backend/scripts/render_start.py` (seeds the demo squad, starts the server),
`backend/app/site_gate.py` (the passcode) and `backend/app/frontend.py` (serves the built app).

### Dashboard steps (one time)
Before you start: the branch **`deploy/render`** must be on GitHub (the teammate who pushes does it), and
pick a passcode: long and random, e.g. four unrelated words. Never put it in the repo or a chat.
1. Sign in at **dashboard.render.com** (signing in with GitHub is easiest).
2. **Connect GitHub:** when Render asks for repository access, choose **Only select repositories**
   and pick our private repo.
3. **New → Blueprint**, then **Connect** next to our repo. Set the branch to **`deploy/render`**
   and leave the Blueprint path empty (`render.yaml` at the repo root).
4. Render lists one service, **squadsync** (free, Docker, Singapore), and asks for the secret values:
   - `SITE_PASSCODE`: the team passcode. **Required**: without it the app refuses to start on Render.
   - `GEMINI_API_KEY`: optional. Empty = "Plan our order" and Apka AI work "without AI".
     With a key, the free tier's privacy note under "AI planning" applies.
   Render asks for these **only now**. To change them later: the service → **Environment** → edit → **Save**
   (it redeploys). `SITE_SECRET` is generated by Render; everything else is set in `render.yaml`.
5. Click **Deploy Blueprint**. The first build takes several minutes. In the service's **Logs**, a good
   start shows `Demo squad seeded: code …` and `Uvicorn running on http://0.0.0.0:10000`.
6. Open the service's address (`https://squadsync-….onrender.com`), enter the passcode, and share both
   with the team only. Every push to `deploy/render` redeploys by itself.

### What the free tier does
- **Sleeps** after 15 minutes without visits. The next visit waits about a minute while it wakes up.
- **Forgets everything** on every deploy, restart and wake-up (no lasting disk on the free tier): the
  database starts empty and the demo squad is seeded again, with a **new squad code**. Logins, carts and
  orders from before are gone: tap a demo button again. The passcode cookie survives (30 days).
- **The demo clock restarts too:** `DEMO_CLOCK=20:20`, so every start is 8:20 PM, 40 minutes before
  Arjun's 9:00 PM gate. Change it (or empty it for real IST time) under **Environment**.
- Small machine (0.1 CPU, 512 MB): the first pages after waking up are slow.
- 750 free instance hours per workspace per month; a sleeping service uses none.

### Logging in as different demo users
The demo squad is ready on every start: **Arjun** hosts a squad lobby, **Riya** and **Kabir** have joined,
delivering to Main Gate, preferences filled in.
- Open **/login** and tap **Log in as Riya**, **Arjun** or **Kabir**. To switch in the same window:
  **/login → Log out**, then tap another demo user.
- A browser keeps **one** login for the whole site (the `arjun.localhost` trick only works on your own
  laptop). To be two or three people at once, use different browsers, e.g. Chrome, Chrome Incognito and
  Edge. Each one asks for the passcode once. Two Incognito windows of the same browser share one login.
- Each teammate on their own phone or laptop just picks a different demo user.

### Different from running it locally
- `DATA_MODE=mock` only. On Render the app refuses to start with `live` or `replay`, and its Swiggy
  client refuses to connect at all. The image has no Swiggy tokens or recordings.
- No TomTom: `render.yaml` sets no `TOMTOM_API_KEY`, so no address search ("Pinned location (lat, lng)"),
  "Estimate (no live traffic)", and a straight-line route on the tracking map.
- Orders and payments are simulated, as always.
- `/api/health` is open without the passcode (Render checks it). Everything else, `/docs` included,
  needs it.

### Trying the image on your laptop
With Docker installed, from the repo root:
```powershell
docker build -t squadsync .
```
```powershell
docker run --rm -p 10000:10000 -e SITE_PASSCODE=pick-a-test-passcode -e DEMO_CLOCK=20:20 squadsync
```
Then open **http://localhost:10000**. Without Docker, run it the way the image does. First run
`npm run build` in `frontend/`, then from `backend/` in a **new** terminal (these settings stay in it):
```powershell
$env:FRONTEND_DIST = "..\frontend\dist"; $env:SITE_PASSCODE = "pick-a-test-passcode"; $env:PORT = "8001"; $env:DB_FILE = "render_try.db"; .venv\Scripts\python scripts/render_start.py
```
and open **http://localhost:8001**. Delete `backend/render_try.db` afterwards. Settings: `FRONTEND_DIST`,
`SITE_PASSCODE` and `SITE_SECRET` in `backend/.env.example`; Render sets `RENDER=true` by itself.
