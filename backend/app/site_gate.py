"""Site passcode (Render hosting): the whole prototype sits behind one shared team passcode.

Competition rules forbid showing SquadSync publicly. So when SITE_PASSCODE is set (it must be on
Render), every page and every /api call needs it. /api/health stays open: Render checks it to know
the app is up, and it shows no squads, users or restaurants.

How it works:
- No valid cookie: pages redirect to /site-login; /api calls answer 403 {"code": "site_locked"}
  (403, not 401: the frontend treats 401 as "your demo login is gone" and would log you out).
- /site-login is one small HTML form. The right passcode sets an HttpOnly cookie that holds an
  HMAC of the passcode, signed with SITE_SECRET: never the passcode itself. Changing the passcode
  or the secret makes every old cookie invalid.
- A wrong passcode waits 1 second before answering, so guessing is slow.
Empty SITE_PASSCODE (local development) = no gate at all.
"""
import asyncio
import hashlib
import hmac
import secrets
from html import escape
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from . import config

COOKIE_NAME = "squadsync_site"
COOKIE_DAYS = 30
# Open without the passcode: Render's health check, the passcode page, and our logo for its tab.
OPEN_PATHS = frozenset({"/api/health", "/site-login", "/favicon.svg"})
WRONG_PASSCODE_DELAY_SECONDS = 1.0
# Used when SITE_SECRET is empty: a new one on every start, so cookies last until the next restart.
_RANDOM_SECRET = secrets.token_bytes(32)

router = APIRouter(include_in_schema=False)


def gate_on() -> bool:
    return bool(config.SITE_PASSCODE)


def cookie_value() -> str:
    """What the cookie must hold for the current passcode (a signature, not the passcode)."""
    secret = config.SITE_SECRET.encode() if config.SITE_SECRET else _RANDOM_SECRET
    message = ("squadsync-site:" + config.SITE_PASSCODE).encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def has_pass(request: Request) -> bool:
    return hmac.compare_digest(request.cookies.get(COOKIE_NAME, ""), cookie_value())


def safe_next(target: str) -> str:
    """Where to go after the passcode: only a page of OUR site ("/squad"), never "//elsewhere"."""
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return "/"


async def gate(request: Request, call_next):
    """Middleware (main.py): let the request through, or ask for the passcode first."""
    path = request.url.path
    if not gate_on() or path in OPEN_PATHS or has_pass(request):
        return await call_next(request)
    if path == "/api" or path.startswith("/api/"):
        return JSONResponse(
            status_code=403,
            content={"detail": {"code": "site_locked", "message": "This test site needs the team passcode. Reload the page."}},
        )
    if request.method in ("GET", "HEAD"):
        return RedirectResponse(f"/site-login?next={quote(path)}", status_code=303)
    return JSONResponse(status_code=403, content={"detail": "This test site needs the team passcode."})


@router.get("/site-login")
def passcode_page(request: Request, next: str = "/"):
    target = safe_next(next)
    if not gate_on() or has_pass(request):
        return RedirectResponse(target, status_code=303)
    return HTMLResponse(_page(target, error=""))


@router.post("/site-login")
async def check_passcode(request: Request):
    # A plain HTML form sends "passcode=...&next=..." (we parse it ourselves: no extra library).
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    passcode = form.get("passcode", [""])[0]
    target = safe_next(form.get("next", ["/"])[0])
    if not gate_on():
        return RedirectResponse(target, status_code=303)
    if not hmac.compare_digest(passcode.encode(), config.SITE_PASSCODE.encode()):
        await asyncio.sleep(WRONG_PASSCODE_DELAY_SECONDS)
        return HTMLResponse(_page(target, error="That passcode isn't right."), status_code=401)
    response = RedirectResponse(target, status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        cookie_value(),
        max_age=COOKIE_DAYS * 24 * 60 * 60,
        httponly=True,  # page scripts can't read it
        samesite="lax",
        secure=request.url.scheme == "https",  # Render: https (uvicorn trusts its X-Forwarded-Proto)
        path="/",
    )
    return response


def _page(target: str, error: str) -> str:
    """The passcode screen: plain HTML + inline CSS in our brand orange (the React app is gated too)."""
    error_line = f'<p class="error" role="alert">{escape(error)}</p>' if error else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="robots" content="noindex, nofollow" />
  <meta name="theme-color" content="#e8590c" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <title>SquadSync · team passcode</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 16px;
           font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
           background: #fff4ed; color: #1f2937; }}
    main {{ width: 100%; max-width: 360px; background: #fff; border-radius: 16px; padding: 28px 24px;
           box-shadow: 0 1px 3px rgba(0,0,0,.08), 0 8px 24px rgba(232,89,12,.10); }}
    .brand {{ display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 20px; }}
    .brand img {{ width: 36px; height: 36px; }}
    h1 {{ font-size: 18px; margin: 20px 0 4px; }}
    p {{ margin: 0 0 16px; color: #4b5563; font-size: 14px; line-height: 1.45; }}
    label {{ display: block; font-size: 14px; font-weight: 600; margin-bottom: 6px; }}
    input, button {{ font-family: inherit; }}
    input {{ width: 100%; font-size: 16px; padding: 10px 12px; border: 1px solid #d1d5db; border-radius: 10px; }}
    input:focus {{ outline: 2px solid #e8590c; outline-offset: 1px; border-color: #e8590c; }}
    button {{ width: 100%; margin-top: 14px; padding: 11px; font-size: 16px; font-weight: 700; color: #fff;
             background: #e8590c; border: 0; border-radius: 10px; cursor: pointer; }}
    button:hover {{ background: #cc4a06; }}
    .error {{ color: #b91c1c; font-weight: 600; margin: 12px 0 0; }}
    .small {{ margin: 18px 0 0; font-size: 12px; color: #6b7280; }}
  </style>
</head>
<body>
  <main>
    <div class="brand"><img src="/favicon.svg" alt="" />SquadSync</div>
    <h1>Private test build</h1>
    <p>Enter the team passcode to open the prototype.</p>
    <form method="post" action="/site-login">
      <label for="passcode">Team passcode</label>
      <input id="passcode" name="passcode" type="password" autocomplete="current-password" required autofocus />
      <input type="hidden" name="next" value="{escape(target)}" />
      <button type="submit">Open SquadSync</button>
      {error_line}
    </form>
    <p class="small">Student prototype for a case competition. Not an official Swiggy product.
      Orders and payments are simulated.</p>
  </main>
</body>
</html>"""
