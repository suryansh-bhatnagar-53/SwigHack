# 🍱 SquadSync

**Order food together, before the hostel gate closes.**
SquadSync helps college hostellers order as a group: everyone adds their own dishes to one cart,
the app only suggests restaurants that can deliver before the earliest deadline (hostel gate
closing or next class), and the bill is split fairly, with shared dishes divided among the
people who share them.

Student prototype for Swiggy's *Food for Thought 2.0* case competition.
**Private repo: do not publish.** Mock data only: no real orders, no real payments.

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
(Phase 7 adds `scripts/reset_demo.py`, which also seeds a demo squad.)

### After pulling Phase 4 (do this once)
Phase 4 added a column to the database (`CartMember.need_by_kind`), and we have no migrations.
**Stop the backend, delete `backend/squadsync.db`, then start the backend again**; it creates the
new tables and the three demo users by itself.
```powershell
Remove-Item backend\squadsync.db    # from the repo folder, with the backend stopped
```
Do the same whenever someone changes `backend/app/models.py`.

### Trying a squad on one laptop
Each browser address keeps its own login, so you can be three people at once:
open **http://localhost:5173**, **http://arjun.localhost:5173** and **http://kabir.localhost:5173**
(Chrome and Edge send any `*.localhost` address to your own computer), and on each one tap a
different **Log in as …** demo button. For the recorded demo, use three windows instead
(e.g. Chrome, Chrome Incognito, Edge) so all three are on screen.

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
  │ routes/   auth · discovery · carts · orders                      │
  │    │            │                                                 │
  │    │            ├──► services/  clock · geo · time_filter ·       │
  │    │            │               bill_split · delivery_sim ·       │
  │    │            │               ai_mediator (Phase 6.7)           │
  │    │            │                                                 │
  │    │            └──► providers/  DataProvider (one interface)     │
  │    │                    ├── MockProvider ──► mock_data/*.json     │
  │    │                    └── SwiggyMCPProvider ──► Swiggy MCP      │
  │    │                         (Phase 6.5, read-only)               │
  │    ▼                                                              │
  │ models.py ──► SQLite file (users, carts, items, orders)           │
  └──────────────────────────────────────────────────────────────────┘
         DATA_MODE=mock|live in backend/.env picks the provider
```

**Why a provider layer?** The rest of the app asks one interface for restaurants and menus,
and doesn't know or care where the data comes from. Today it's our fictional JSON. In Phase 6.5
the same calls go to Swiggy's MCP server, and nothing else in the app changes.

## 5. How each feature works

| Feature | Status | How it works (simple version) |
|---|---|---|
| Health check | ✅ Phase 1 | The home page calls `GET /api/health`. The backend answers with its data mode, the app's time, and how many restaurants the provider loaded. |
| Demo clock | ✅ Phase 1 | `DEMO_CLOCK=21:05` in `.env` makes the app act as if the server started at 9:05 PM; the clock keeps ticking. All time logic asks `services/clock.py`, so the whole app agrees on the time. |
| Responsive layout | ✅ Phase 1 (frame) | Phones: bottom tab bar. 768px+: top nav and side columns. 1024px+: squad/cart sidebar too. Tailwind breakpoints `md` and `lg`. |
| Location (GPS + campus spots) | ✅ Phase 2 | Tap the location button. **Use my current location** sends GPS to `GET /api/location/resolve`: within 250 m of a campus spot it snaps to that spot ("Looks like you're at Boys Hostel A"); more than 3 km from campus it uses the Main Gate and says so. Or pick a hostel/campus spot from the list (with gate times), or type an address. The choice is saved in the browser (localStorage). |
| Nearby restaurants, distance, ETA | ✅ Phase 2 | `services/geo.py`: straight-line (haversine) distance × `ROAD_FACTOR` (1.35, because roads wind) = estimated road distance, shown as "~2.4 km". ETA = prep time + that road distance at 20 km/h + 5 min handover, shown as a 5-minute range like "25–30 min". Restaurants outside their opening hours are greyed out with "Closed now · opens 11:00 AM" (hours past midnight work too). |
| Filters, sorting, ratings, menu | ✅ Phase 2 | Filters: Pure Veg, Non-Veg, Rating 4.0+, Under ₹300 (for two), Under 30 min, cuisines. Sort: Relevance (rating vs speed), Rating, Delivery time, Cost. Open places always come first. Menu: Recommended (bestsellers) then Starters, Mains, Combos, Desserts, Drinks; green/red veg dots; a Veg only switch. Phones get a Sort & filter bottom sheet; 768px+ gets a filter column. |
| Time-bound ordering ⭐ | ✅ Phase 3 | Tap **"Need it by a certain time?"** and pick a hostel gate, "before my next class" (class start − 10 min), or your own time. `services/time_filter.py` works out the deadline with the server clock and gives each restaurant a badge, using the *slow* end of its ETA window: 🟢 arrives with 10+ min spare · 🟠 tight (0–9 min spare) · 🔴 too late, closed, or closing before it can cook. 🔴 ones are hidden behind "Show". After a gate closes (until 6 AM) its deadline has *passed*; after the last class there's no class deadline. Pages refetch every 60 s, so a page left open counts down and badges change on their own. Group deadline = the earliest member's, with their name (`group_deadline()`, shown on the squad and cart screens). |
| Login (mock OTP) | ✅ Phase 4 | Name + 10-digit mobile → "Send OTP". No SMS is sent: the prototype shows the OTP (`MOCK_OTP`, default 1234). The first login creates the account. The backend gives a random token, which the browser keeps in localStorage and sends with every request. **Mock mode only:** three one-tap demo logins (Riya, Arjun, Kabir), each living in a different hostel with a different gate time; logging in as one also sets their hostel and its gate as the deadline. Outside mock mode the buttons disappear and the API refuses demo logins. |
| Solo + group cart ⭐ | ✅ Phase 4 | **ADD** on any dish starts a solo cart (one restaurant per cart). **Start Group Order** makes a squad with a 6-character code and an invite link (`/join/CODE`). Every item is tagged with who added it, and the cart is grouped by person. Each member joins with their *own* "need it by" deadline; the **squad deadline is the earliest one, and the screen says whose it is** ("Squad deadline: 9:00 PM · Riya's (Girls Hostel B gate)"). If that makes the restaurant 🔴, every member sees a red strip naming the person ("Food would arrive after Riya's deadline…"); adding items still works. Everyone's screen updates within 2.5 s (polling `GET /api/carts/mine`). |
| Squad rules (server-side) | ✅ Phase 4 | Checked by the backend (`services/cart_logic.py`), not just hidden in the UI, and covered by tests: only the **host** can lock, unlock, cancel and (Phase 6) place the order; everyone, host included, can change or remove **only their own items**; nothing changes once the cart is **locked**; locking and ordering are refused while the **restaurant is closed**. **Shared dishes:** only the person who added a dish can mark it shared and choose who splits it; they are always included. **Leaving:** removes your items and takes you out of every split; not allowed once the cart is locked or after you've marked your share paid; the host cancels instead. **Already in another cart?** Starting or joining asks "You already have a cart from X. Discard it and join Riya's squad?" (a member *leaves* their squad instead of discarding it). |
| Bill split + manual pay | Phase 5 | |
| Order + delivery animation, history | Phase 6 | |
| Live Swiggy data (read-only) | Phase 6.5 | |
| AI Squad Mediator v1 | Phase 6.7 | |

(Each phase fills in its row.)

## 6. API (planned; live list at `/docs`)

| Area | Endpoints |
|---|---|
| Health | `GET /api/health` ✅ |
| Campus | `GET /api/campus` ✅ · `GET /api/location/resolve?lat=&lng=` ✅ |
| Auth | `POST /api/auth/request-otp` · `POST /api/auth/verify-otp` · `GET /api/me` · `PATCH /api/me` · `POST /api/auth/logout` · mock only: `GET /api/auth/demo-users` · `POST /api/auth/demo-login` ✅ |
| Discovery | `GET /api/restaurants?lat=&lng=` ✅ · `GET /api/restaurants/{id}?lat=&lng=` ✅ · both take an optional deadline: `&need_by=gate&gate_spot=girls-hostel-b` · `&need_by=class` · `&need_by=custom&by=21:30` ✅ |
| Carts | `POST /api/carts` · `GET /api/carts/mine` · `GET /api/carts/{code}` · `GET …/preview` · `POST …/join` · `POST …/leave` · `POST …/items` · `PATCH …/items/{id}` · `DELETE …/items/{id}` · `PATCH …/me` · `POST …/lock` · `POST …/unlock` · `POST …/cancel` ✅ |
| Errors | Our errors look like `{"detail": {"code": "already_in_cart", "message": "You already have a cart from …"}}`: 401 not logged in · 403 not allowed (`not_host`, `not_your_item`) · 404 not found · 409 wrong state (`cart_locked`, `already_paid`, `restaurant_closed`, `already_in_cart`) · 422 bad input. The UI shows `message`. |
| Bill & pay | `GET …/bill` · `POST …/paid` · `POST …/members/{user_id}/received` |
| Orders | `POST /api/carts/{code}/order` (rules checked ✅; answers 501 until Phase 6) · `GET /api/orders` · `GET /api/orders/{id}` · `PATCH /api/orders/{id}/speed` |

## 7. Settings (`backend/.env`)
See `backend/.env.example`. Each setting is explained there. Defaults are safe:
mock data, real orders off, real clock.

**Recording the demo at a set time:** put e.g. `DEMO_CLOCK=20:29` in `backend/.env` and restart
the backend. The app clock starts at 8:29 PM and keeps ticking, so badges change live on screen
as the hostel gate time gets closer. Empty `DEMO_CLOCK` = real time.

### Setting the real campus location
`backend/app/data/campus.json` uses a **placeholder** centre for now (the app shows a small
warning). Once we have the real centre, run this once (from `backend/`):
```powershell
.venv\Scripts\python scripts/move_campus.py LAT LNG
```
(replace `LAT LNG` with the real latitude and longitude in decimal degrees, e.g. from Google
Maps → right-click → copy coordinates). It moves the campus
spots **and** the mock restaurants together, so every distance stays the same, and it turns
the warning off. Then check the spot names in `campus.json` and fix any that are wrong.

## 8. Team
| Person | Owns |
|---|---|
| A: Frontend UI | layout, home, menu, pickers, tracking animation, responsive polish |
| B: Backend + data | mock data, providers, campus, geo, time filter, delivery sim, orders API |
| C: Group cart + bill | login, carts, polling, bill split, pay flow |

Rules for working together are in [CLAUDE.md](CLAUDE.md).
