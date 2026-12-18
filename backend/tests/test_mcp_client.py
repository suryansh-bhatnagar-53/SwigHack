"""The Swiggy MCP client must stay read-only.

It refuses every tool that is not on its allowlist BEFORE it reads the login token or sends
anything. The tool list comes from docs/swiggy_mcp_tools.md (generated from the real server),
so if Swiggy adds a tool and we regenerate the doc, these tests check the new one too.
No test here touches the network: a fake Swiggy stands in for HTTP.
"""
import json
import re
import time
from pathlib import Path

import pytest

from app.providers import mcp_client
from app.providers.mcp_client import APP_TOOLS, SETUP_TOOLS, McpClient, McpError, ToolNotAllowed

DOC = Path(__file__).resolve().parents[2] / "docs" / "swiggy_mcp_tools.md"


def tools_in_doc() -> dict:
    """{tool name: (readOnlyHint, our rule)} from the overview table of docs/swiggy_mcp_tools.md."""
    rows = re.findall(
        r"^\| `(\w+)` \| [^|]+ \| (True|False) \| (?:True|False) \| ([^|]+) \|$",
        DOC.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    return {name: (read_only == "True", rule.strip()) for name, read_only, rule in rows}


DOC_TOOLS = tools_in_doc()
WRITE_TOOLS = sorted(name for name, (read_only, _) in DOC_TOOLS.items() if not read_only)
NOT_FOR_THE_APP = sorted(set(DOC_TOOLS) - APP_TOOLS)
NOT_FOR_SETUP = sorted(set(DOC_TOOLS) - SETUP_TOOLS)


@pytest.fixture
def no_network(monkeypatch):
    """Any attempt to talk to Swiggy fails the test."""
    def refuse(*args, **kwargs):
        pytest.fail("the client tried to contact Swiggy")
    monkeypatch.setattr(mcp_client, "_post", refuse)


def test_the_doc_lists_all_20_tools_and_the_known_write_tools():
    assert len(DOC_TOOLS) == 20
    # Spelled out, so a reader sees exactly which tools can change things on Swiggy.
    assert WRITE_TOOLS == sorted([
        "create_address", "delete_address", "update_food_cart", "flush_food_cart", "place_food_order",
        "apply_food_coupon", "report_error", "check_payment_status", "confirm_order",
    ])


def test_allowlists_hold_only_read_only_tools_and_match_the_doc():
    for name in SETUP_TOOLS:
        assert DOC_TOOLS[name][0] is True, f"{name} is not read-only"
    may_call = {name for name, (_, rule) in DOC_TOOLS.items() if rule == "may call (read-only)"}
    assert SETUP_TOOLS == may_call
    assert APP_TOOLS == SETUP_TOOLS - {"get_addresses"}
    assert not (SETUP_TOOLS & set(WRITE_TOOLS))
    assert "apply_food_coupon" not in SETUP_TOOLS and "fetch_food_coupons" in APP_TOOLS


@pytest.mark.parametrize("name", NOT_FOR_THE_APP)
def test_app_client_refuses_every_other_tool_without_sending_anything(name, no_network, tmp_path):
    # The tokens file doesn't even exist: the refusal must come before the login is read.
    client = McpClient(tokens_file=tmp_path / "missing.json")
    with pytest.raises(ToolNotAllowed):
        client.call_tool(name, {})


@pytest.mark.parametrize("name", NOT_FOR_SETUP)
def test_setup_scripts_cannot_call_write_or_order_tools_either(name, no_network, tmp_path):
    client = McpClient(allowed_tools=SETUP_TOOLS, tokens_file=tmp_path / "missing.json")
    with pytest.raises(ToolNotAllowed):
        client.call_tool(name, {})


@pytest.mark.parametrize("name", ["Search_Restaurants", "search_restaurants ", "place_food_order;search_menu", ""])
def test_near_miss_names_are_refused(name, no_network, tmp_path):
    with pytest.raises(ToolNotAllowed):
        McpClient(tokens_file=tmp_path / "missing.json").call_tool(name, {})


def test_only_three_json_rpc_methods_can_ever_be_sent(no_network, tmp_path):
    client = McpClient(tokens_file=tmp_path / "missing.json")
    with pytest.raises(ToolNotAllowed):
        client._rpc("resources/read", {"uri": "ui://widget/anything.html"})


# --- the happy path and errors, against a fake Swiggy ---------------------------------------
class FakeSwiggy:
    """Answers like the real server: JSON for initialize, an SSE stream for tools/call."""

    def __init__(self, tool_result: dict):
        self.tool_result = tool_result
        self.sent = []  # (url, body, headers)

    def __call__(self, url, body, headers, form=False):
        self.sent.append((url, body, headers))
        if url == mcp_client.OAUTH_TOKEN_URL:
            return 200, {}, json.dumps({"access_token": "new-token", "expires_in": 432000})
        if body["method"] == "initialize":
            reply = {"jsonrpc": "2.0", "id": body["id"], "result": {"protocolVersion": "2025-06-18"}}
            return 200, {"Mcp-Session-Id": "session-1", "Content-Type": "application/json"}, json.dumps(reply)
        if body["method"] == "notifications/initialized":
            return 202, {}, ""
        reply = {"jsonrpc": "2.0", "id": body["id"], "result": self.tool_result}
        return 200, {"Content-Type": "text/event-stream"}, f"event: message\ndata: {json.dumps(reply)}\n\n"

    def methods(self):
        return [body.get("method", body.get("grant_type")) for _, body, _ in self.sent]


def write_tokens(tmp_path, obtained_at=None) -> Path:
    path = tmp_path / "tokens.json"
    path.write_text(json.dumps({
        "access_token": "test-token", "refresh_token": "test-refresh", "client_id": "test-client",
        "expires_in": 432000, "obtained_at": obtained_at or int(time.time()),
    }))
    return path


def test_allowed_tool_opens_a_session_then_calls_it(monkeypatch, tmp_path):
    fake = FakeSwiggy({"content": [{"type": "text", "text": '{"restaurants": [{"id": "1"}]}'}]})
    monkeypatch.setattr(mcp_client, "_post", fake)

    data = McpClient(tokens_file=write_tokens(tmp_path)).call_tool(
        "search_restaurants", {"query": "biryani", "latitude": 30.27, "longitude": 77.99})

    assert data == {"restaurants": [{"id": "1"}]}
    assert fake.methods() == ["initialize", "notifications/initialized", "tools/call"]
    _, call, headers = fake.sent[-1]
    assert call["params"] == {"name": "search_restaurants",
                              "arguments": {"query": "biryani", "latitude": 30.27, "longitude": 77.99}}
    assert headers["Authorization"] == "Bearer test-token"
    assert headers["Mcp-Session-Id"] == "session-1"


def test_a_tool_error_becomes_an_mcp_error(monkeypatch, tmp_path):
    monkeypatch.setattr(mcp_client, "_post", FakeSwiggy({"isError": True, "content": [{"type": "text", "text": "bad"}]}))
    with pytest.raises(McpError):
        McpClient(tokens_file=write_tokens(tmp_path)).call_tool("get_restaurant_menu", {})


def test_not_logged_in_is_a_clear_error_and_sends_nothing(no_network, tmp_path):
    with pytest.raises(McpError, match="swiggy_login.py"):
        McpClient(tokens_file=tmp_path / "missing.json").call_tool("search_restaurants", {"query": "x"})


def test_an_expired_token_is_renewed_and_saved(monkeypatch, tmp_path):
    fake = FakeSwiggy({"content": [{"type": "text", "text": "{}"}]})
    monkeypatch.setattr(mcp_client, "_post", fake)
    tokens_file = write_tokens(tmp_path, obtained_at=int(time.time()) - 6 * 24 * 3600)  # 6 days old

    McpClient(tokens_file=tokens_file).call_tool("search_menu", {"query": "maggi"})

    assert fake.methods()[0] == "refresh_token"
    saved = json.loads(tokens_file.read_text())
    assert saved["access_token"] == "new-token"
    assert saved["refresh_token"] == "test-refresh" and saved["client_id"] == "test-client"
    assert fake.sent[-1][2]["Authorization"] == "Bearer new-token"
