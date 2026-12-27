import json
from fastapi.testclient import TestClient


def _mcp_post(
    client: TestClient,
    payload: dict,
    token: str | None = None,
    session_id: str | None = None,
):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Host": "127.0.0.1:8000",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["mcp-session-id"] = session_id
    return client.post("/mcp", json=payload, headers=headers)


def _parse_mcp(res) -> dict:
    text = res.text.strip()
    if text.startswith("{"):
        return json.loads(text)
    for line in text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    raise ValueError(f"Unexpected MCP response: {text[:200]}")


def _call_tool(client: TestClient, token: str, sid: str | None, req_id: int, name: str, args: dict) -> dict:
    res = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        },
        token=token,
        session_id=sid,
    )
    assert res.status_code == 200, f"{name} returned HTTP {res.status_code}"
    return _parse_mcp(res)["result"]


def _tool_json(result: dict) -> dict:
    if result.get("structuredContent") is not None:
        return result["structuredContent"]
    text = result["content"][0]["text"]
    return json.loads(text)


def test_mcp_requires_auth(client):
    r = _mcp_post(
        client,
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert r.status_code == 401


def test_mcp_all_8_tools_and_security(client):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    tok_other = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]

    # Initialize session 1
    init_res = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp", "version": "1.0"},
            },
        },
        token=tok,
    )
    assert init_res.status_code == 200
    sid = init_res.headers.get("mcp-session-id")

    # tools/list verifies exact 8 names and input schemas
    list_res = _mcp_post(
        client,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        token=tok,
        session_id=sid,
    )
    assert list_res.status_code == 200
    tool_defs = _parse_mcp(list_res)["result"]["tools"]
    tool_names = {t["name"] for t in tool_defs}
    expected = {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }
    assert expected == tool_names
    for td in tool_defs:
        assert "inputSchema" in td

    # 1. search_restaurants
    sr = _call_tool(client, tok, sid, 3, "search_restaurants", {"city": "Bengaluru"})
    assert not sr.get("isError", False)
    assert _tool_json(sr)["count"] >= 1

    # 2. get_menu
    gm = _call_tool(client, tok, sid, 4, "get_menu", {"restaurant_id": "R001", "filter_safe": True})
    assert not gm.get("isError", False)
    assert len(_tool_json(gm)["dishes"]) >= 1

    # 3. add_to_cart guardrail: D0002 is nonveg -> must error for veg user
    ac_bad = _call_tool(client, tok, sid, 5, "add_to_cart", {"dish_id": "D0002", "quantity": 1})
    assert ac_bad.get("isError", False) is True

    # 3b. add_to_cart valid: D0001 (veg, no allergens)
    ac_ok = _call_tool(client, tok, sid, 6, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
    assert not ac_ok.get("isError", False)

    # 4. view_cart
    vc = _call_tool(client, tok, sid, 7, "view_cart", {})
    assert not vc.get("isError", False)
    assert len(_tool_json(vc)["items"]) == 1

    # 5. preview_order
    prev = _call_tool(client, tok, sid, 8, "preview_order", {})
    assert not prev.get("isError", False)
    conf_id = _tool_json(prev)["confirmation_id"]
    assert conf_id.startswith("conf_")

    # 6a. place_order with invalid confirmation_id -> must fail
    po_bad = _call_tool(client, tok, sid, 9, "place_order", {"confirmation_id": "bad_conf_id"})
    assert po_bad.get("isError", False) is True

    # 6b. place_order with another user's token -> must fail
    init_other = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 100,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp-other", "version": "1.0"},
            },
        },
        token=tok_other,
    )
    sid_other = init_other.headers.get("mcp-session-id")
    po_cross = _call_tool(client, tok_other, sid_other, 101, "place_order", {"confirmation_id": conf_id})
    assert po_cross.get("isError", False) is True

    # 6c. place_order with valid confirmation_id -> succeeds
    po_ok = _call_tool(client, tok, sid, 10, "place_order", {"confirmation_id": conf_id})
    assert not po_ok.get("isError", False)
    order_id = _tool_json(po_ok)["order_id"]
    assert _tool_json(po_ok)["status"] == "PLACED"

    # 6d. place_order reusing confirmation_id -> must fail
    po_reuse = _call_tool(client, tok, sid, 11, "place_order", {"confirmation_id": conf_id})
    assert po_reuse.get("isError", False) is True

    # 7. track_order
    tr = _call_tool(client, tok, sid, 12, "track_order", {"order_id": order_id})
    assert not tr.get("isError", False)
    assert _tool_json(tr)["order_id"] == order_id

    # 7b. track_order cross-user -> must fail
    tr_cross = _call_tool(client, tok_other, sid_other, 102, "track_order", {"order_id": order_id})
    assert tr_cross.get("isError", False) is True

    # 8. cancel_order cross-user -> must fail
    cn_cross = _call_tool(client, tok_other, sid_other, 103, "cancel_order", {"order_id": order_id})
    assert cn_cross.get("isError", False) is True

    # 8b. cancel_order by owner -> succeeds
    cn = _call_tool(client, tok, sid, 13, "cancel_order", {"order_id": order_id})
    assert not cn.get("isError", False)
    assert _tool_json(cn)["status"] == "CANCELLED"
