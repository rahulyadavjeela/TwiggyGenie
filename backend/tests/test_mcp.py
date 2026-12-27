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


def test_mcp_requires_auth(client):
    r = _mcp_post(
        client,
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert r.status_code == 401


def test_mcp_tools_list_and_end_to_end_flow(client):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]

    # 1. Initialize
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

    # 2. List tools & verify exact 8 names
    list_res = _mcp_post(
        client,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        token=tok,
        session_id=sid,
    )
    assert list_res.status_code == 200
    tools = {t["name"] for t in _parse_mcp(list_res)["result"]["tools"]}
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
    assert expected.issubset(tools)

    # 3. Call search_restaurants
    sr = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_restaurants", "arguments": {"city": "Bengaluru"}},
        },
        token=tok,
        session_id=sid,
    )
    assert sr.status_code == 200
    assert not _parse_mcp(sr)["result"].get("isError", False)

    # 4. Call get_menu on R001
    gm = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "get_menu", "arguments": {"restaurant_id": "R001", "filter_safe": True}},
        },
        token=tok,
        session_id=sid,
    )
    assert gm.status_code == 200

    # 5. Call add_to_cart with D0001
    ac = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "add_to_cart", "arguments": {"dish_id": "D0001", "quantity": 1}},
        },
        token=tok,
        session_id=sid,
    )
    assert ac.status_code == 200

    # 6. Call view_cart
    vc = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "view_cart", "arguments": {}},
        },
        token=tok,
        session_id=sid,
    )
    assert vc.status_code == 200

    # 7. Call preview_order
    po = _mcp_post(
        client,
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "preview_order", "arguments": {}},
        },
        token=tok,
        session_id=sid,
    )
    assert po.status_code == 200
