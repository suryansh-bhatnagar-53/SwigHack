"""Log in to Swiggy's MCP server with YOUR OWN Swiggy account (Phase 6.5). Standard library only.

Run from backend/:
    .venv\\Scripts\\python scripts/swiggy_login.py

1. Registers this app with Swiggy's login server (OAuth "dynamic client registration").
2. Opens Swiggy's sign-in page in your browser. YOU type your phone number and OTP there:
   this script never sees them.
3. Swiggy sends the browser back to http://localhost:8765/callback. The script swaps the code
   for tokens (PKCE: the code is useless without a secret only this script knows) and saves them
   to backend/.swiggy_tokens.json, which is git-ignored. Never share or commit that file.

The app renews the token by itself. Run this again only if the app says the login expired.
"""
import base64
import hashlib
import json
import secrets
import sys
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "app" imports from backend/
from app.providers import mcp_client  # noqa: E402

PORT = 8765
REDIRECT_URI = f"http://localhost:{PORT}/callback"
WAIT_MINUTES = 10


def register_app() -> str:
    status, _, text = mcp_client._post(
        mcp_client.OAUTH_REGISTER_URL,
        {
            "client_name": "SquadSync student prototype (local, read-only)",
            "redirect_uris": [REDIRECT_URI],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",  # a public app: no client secret to leak
            "scope": mcp_client.OAUTH_SCOPE,
        },
        {},
    )
    if status not in (200, 201):
        sys.exit(f"Registering with Swiggy failed (HTTP {status}): {text[:300]}")
    return json.loads(text)["client_id"]


def wait_for_redirect(expected_state: str) -> str:
    """Run a one-page web server on localhost until Swiggy redirects the browser back to it."""
    received = {}

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            if url.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            query = urllib.parse.parse_qs(url.query)
            for key in ("code", "state", "error"):
                received[key] = query.get(key, [None])[0]
            done = received.get("code") and received.get("state") == expected_state
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            message = "Logged in. You can close this tab." if done else "Login did not finish. Check the terminal."
            self.wfile.write(f"<h1>SquadSync</h1><p>{message}</p>".encode())

        def log_message(self, *args):
            pass  # keep the one-time code out of the console

    server = HTTPServer(("127.0.0.1", PORT), Callback)
    server.timeout = 1
    give_up = time.time() + WAIT_MINUTES * 60
    while not received and time.time() < give_up:
        server.handle_request()
    server.server_close()

    if not received:
        sys.exit(f"Nobody logged in within {WAIT_MINUTES} minutes. Run the script again.")
    if received.get("error") or not received.get("code"):
        sys.exit(f"Swiggy login failed: {received.get('error')}")
    if received.get("state") != expected_state:
        sys.exit("The redirect did not come from this login attempt; ignored it. Run the script again.")
    return received["code"]


def main() -> None:
    client_id = register_app()
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(24)
    sign_in_url = mcp_client.OAUTH_AUTHORIZE_URL + "?" + urllib.parse.urlencode({
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "scope": mcp_client.OAUTH_SCOPE,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "resource": mcp_client.OAUTH_RESOURCE,
    })
    print("Opening Swiggy's sign-in page. If no browser opens, paste this link into one:\n")
    print(sign_in_url, "\n", flush=True)
    webbrowser.open(sign_in_url)

    code = wait_for_redirect(state)
    status, _, text = mcp_client._post(
        mcp_client.OAUTH_TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "client_id": client_id,
            "code_verifier": verifier,
            "resource": mcp_client.OAUTH_RESOURCE,
        },
        {},
        form=True,
    )
    if status != 200:
        sys.exit(f"Swiggy refused the login code (HTTP {status}). Run the script again.")
    tokens = json.loads(text)
    tokens["obtained_at"] = int(time.time())
    tokens["client_id"] = client_id  # needed later to renew the token
    mcp_client.save_tokens(mcp_client.TOKENS_FILE, tokens)
    valid_until = time.strftime("%a %d %b %H:%M", time.localtime(tokens["obtained_at"] + tokens.get("expires_in", 0)))
    print(f"Logged in. Token saved to {mcp_client.TOKENS_FILE.name} (git-ignored), valid until {valid_until};"
          " the app renews it after that.")


if __name__ == "__main__":
    main()
