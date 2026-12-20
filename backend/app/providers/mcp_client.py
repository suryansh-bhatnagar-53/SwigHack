"""A tiny Swiggy MCP client (Phase 6.5): Python standard library only, read-only by design.

MCP is JSON-RPC 2.0 over HTTPS. One session goes:
    initialize  ->  notifications/initialized  ->  tools/call, tools/call, ...
Swiggy's server is https://mcp.swiggy.com/food. Every tool it offers is listed, with its inputs,
in docs/swiggy_mcp_tools.md. We only use names and inputs from that list: we never invent any.

SAFETY: the same server also has tools that change a real Swiggy cart, apply coupons and place
real orders. This client refuses every tool that is not on an allowlist, BEFORE it reads the
login token or opens a connection. The app's allowlist holds read-only tools only, and
tests/test_mcp_client.py proves that every other tool is refused.

LOGIN: scripts/swiggy_login.py saves the tokens to backend/.swiggy_tokens.json (git-ignored).
The access token lasts about 5 days; this client renews it with the refresh token when needed.
"""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from .. import config
from ..config import BACKEND_DIR

MCP_URL = "https://mcp.swiggy.com/food"
# OAuth endpoints, as published at https://mcp.swiggy.com/.well-known/oauth-protected-resource
# and by the auth server it points to.
OAUTH_RESOURCE = "https://mcp.swiggy.com"
OAUTH_AUTHORIZE_URL = "https://mcp.swiggy.com/auth/authorize"
OAUTH_TOKEN_URL = "https://mcp.swiggy.com/auth/token"
OAUTH_REGISTER_URL = "https://mcp.swiggy.com/auth/register"
OAUTH_SCOPE = "mcp:tools mcp:resources mcp:prompts"
# Git-ignored: these tokens can act on a real Swiggy account. Never print or commit them.
TOKENS_FILE = BACKEND_DIR / ".swiggy_tokens.json"

PROTOCOL_VERSION = "2025-06-18"
USER_AGENT = "squadsync-prototype/0.1"
TIMEOUT_SECONDS = 20
RENEW_EARLY_SECONDS = 300  # renew the token 5 minutes before it runs out, not after

# The ONLY tools the app may call. All are marked readOnlyHint=true by Swiggy.
APP_TOOLS = frozenset({"search_restaurants", "get_restaurant_menu", "search_menu", "fetch_food_coupons"})
# Setup scripts may also list saved addresses, to pick SWIGGY_ADDRESS_ID. The app never may:
# addresses are personal, and the app only needs the one id from .env.
SETUP_TOOLS = APP_TOOLS | {"get_addresses"}

# The only JSON-RPC methods we ever send. tools/call is limited further by the allowlists above.
_METHODS = frozenset({"initialize", "notifications/initialized", "tools/call"})


class ToolNotAllowed(Exception):
    """A tool outside the allowlist was asked for. Nothing was sent to Swiggy."""


class McpError(Exception):
    """Swiggy could not answer (not logged in, network down, server error).
    The provider catches this and falls back to recorded or mock data."""


class ToolError(McpError):
    """Swiggy answered, but not for THIS request (e.g. an unknown restaurant id or bad input).
    Other requests may still work, so the provider keeps asking Swiggy for them."""


class McpClient:
    def __init__(self, allowed_tools=APP_TOOLS, tokens_file: Path = TOKENS_FILE):
        self.allowed_tools = frozenset(allowed_tools)
        self.tokens_file = Path(tokens_file)
        self._tokens: Optional[dict] = None
        self._session_id: Optional[str] = None
        self._ready = False  # True once initialize + notifications/initialized went through
        self._next_id = 0
        # FastAPI serves requests on several threads: only one of them may log in / start the session.
        self._lock = threading.RLock()

    # --- public -----------------------------------------------------------------------
    def call_tool(self, name: str, arguments: dict):
        """Call one allowlisted tool and return its data (parsed JSON when the server sends JSON)."""
        return tool_result_data(name, self.call_tool_raw(name, arguments))

    def call_tool_raw(self, name: str, arguments: dict) -> dict:
        """Same, but return the MCP result envelope as-is ({"content": [...], ...})."""
        # The safety check comes first: before the token is read and before any connection.
        if name not in self.allowed_tools:
            raise ToolNotAllowed(f"'{name}' is not on the read-only allowlist; nothing was sent to Swiggy.")
        for attempt in (1, 2):
            self._start_session()
            status, message = self._rpc("tools/call", {"name": name, "arguments": arguments})
            if attempt == 1 and status == 401:  # token revoked or expired early: renew once, retry
                self._renew_tokens()
                self._forget_session()
                continue
            if attempt == 1 and status == 404:  # MCP answers 404 to a session the server has dropped
                self._forget_session()
                continue
            _raise_unless_ok(name, status, message)
            return message["result"]

    # --- session --------------------------------------------------------------------------
    def _start_session(self) -> None:
        with self._lock:
            if self._ready:
                return
            hello = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "squadsync", "version": "0.1"},
            }
            status, message = self._rpc("initialize", hello)
            if status == 401:
                self._renew_tokens()
                status, message = self._rpc("initialize", hello)
            _raise_unless_ok("initialize", status, message)
            self._rpc("notifications/initialized", notification=True)
            self._ready = True

    def _forget_session(self) -> None:
        with self._lock:
            self._session_id = None
            self._ready = False

    def _rpc(self, method: str, params: Optional[dict] = None, notification: bool = False):
        """Send one JSON-RPC message. Returns (HTTP status, the reply message or None)."""
        if method not in _METHODS:
            raise ToolNotAllowed(f"refusing to send JSON-RPC method '{method}'")
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        request_id = None
        if not notification:
            with self._lock:
                self._next_id += 1
                request_id = self._next_id
            body["id"] = request_id

        headers = {
            "Authorization": f"Bearer {self._access_token()}",
            "Accept": "application/json, text/event-stream",  # the server may answer either way
        }
        if method != "initialize":
            headers["MCP-Protocol-Version"] = PROTOCOL_VERSION
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id

        status, reply_headers, text = _post(MCP_URL, body, headers)
        if method == "initialize" and reply_headers.get("Mcp-Session-Id"):
            self._session_id = reply_headers.get("Mcp-Session-Id")
        if notification or status != 200:
            return status, None
        return status, _find_reply(text, reply_headers.get("Content-Type") or "", request_id)

    # --- login tokens ---------------------------------------------------------------------
    def _access_token(self) -> str:
        with self._lock:
            if self._tokens is None:
                if not self.tokens_file.exists():
                    raise McpError("Not logged in to Swiggy: run  .venv\\Scripts\\python scripts/swiggy_login.py")
                self._tokens = json.loads(self.tokens_file.read_text(encoding="utf-8"))
            # Real wall-clock time on purpose (not services/clock): token expiry is about the real
            # world, and DEMO_CLOCK must never make a valid token look expired.
            expires_at = self._tokens.get("obtained_at", 0) + self._tokens.get("expires_in", 0)
            if time.time() > expires_at - RENEW_EARLY_SECONDS:
                self._renew_tokens()
            return self._tokens["access_token"]

    def _renew_tokens(self) -> None:
        """Swap the refresh token for a new access token, and save both."""
        with self._lock:
            old = self._tokens or {}
            if not old.get("refresh_token") or not old.get("client_id"):
                raise McpError("Swiggy login expired: run  .venv\\Scripts\\python scripts/swiggy_login.py")
            status, _, text = _post(
                OAUTH_TOKEN_URL,
                {
                    "grant_type": "refresh_token",
                    "refresh_token": old["refresh_token"],
                    "client_id": old["client_id"],
                    "resource": OAUTH_RESOURCE,
                },
                {},
                form=True,
            )
            if status != 200:
                raise McpError(f"Swiggy login expired (renewal: HTTP {status}): run scripts/swiggy_login.py")
            fresh = json.loads(text)
            fresh["obtained_at"] = int(time.time())
            fresh["client_id"] = old["client_id"]
            fresh.setdefault("refresh_token", old["refresh_token"])  # some servers only send a new one sometimes
            save_tokens(self.tokens_file, fresh)
            self._tokens = fresh


# --- helpers (module level so the tests can replace _post with a fake Swiggy) ---------------
def _post(url: str, body: dict, headers: dict, form: bool = False):
    """POST and return (status, response headers, body text). Network trouble -> McpError."""
    # Every Swiggy connection (tools, token renewal, scripts/swiggy_login.py) goes through here.
    # Render runs fictional mock data only, so there nothing may ever reach Swiggy.
    if config.ON_RENDER:
        raise McpError("Swiggy is switched off on Render (mock data only): nothing was sent.")
    data = urllib.parse.urlencode(body).encode() if form else json.dumps(body).encode()
    all_headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/x-www-form-urlencoded" if form else "application/json",
        **headers,
    }
    request = urllib.request.Request(url, data=data, method="POST", headers=all_headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.headers, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:  # 4xx/5xx still carry a body worth reading
        return error.code, error.headers, error.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise McpError(f"Could not reach Swiggy: {error}") from None


def _find_reply(text: str, content_type: str, request_id) -> Optional[dict]:
    """The reply is plain JSON, or a server-sent-events stream with JSON on its 'data:' lines."""
    if "text/event-stream" not in content_type:
        return json.loads(text)
    for line in text.splitlines():
        if line.startswith("data:"):
            message = json.loads(line[5:].strip())
            if message.get("id") == request_id:
                return message
    return None


def _raise_unless_ok(step: str, status: int, message: Optional[dict]) -> None:
    if status == 401:
        raise McpError("Swiggy login expired: run  .venv\\Scripts\\python scripts/swiggy_login.py")
    if status == 429:
        raise McpError(f"Swiggy says too many requests (HTTP 429) to {step}: wait a minute")
    if status != 200 or message is None:
        raise McpError(f"Swiggy answered HTTP {status} to {step}")
    if "error" in message:
        raise ToolError(f"Swiggy refused {step}: {message['error'].get('message', message['error'])}")


def tool_result_data(name: str, result: dict):
    """A tool result is {"content": [{"type": "text", "text": ...}], "isError": ...} and maybe
    "structuredContent". Return the data: structured content if any, else the text parsed as JSON,
    else {"text": the text}."""
    texts = [part.get("text", "") for part in result.get("content", []) if part.get("type") == "text"]
    text = "\n".join(texts)
    if result.get("isError"):
        raise ToolError(f"{name} failed: {text[:300]}")
    if isinstance(result.get("structuredContent"), dict):
        return result["structuredContent"]
    try:
        return json.loads(text)
    except ValueError:
        return {"text": text}


def save_tokens(path: Path, tokens: dict) -> None:
    path.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
