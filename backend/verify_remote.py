import json
import sys
import httpx


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "https://twiggygenie-eta.vercel.app"
    c = httpx.Client(timeout=30, follow_redirects=True)

    r_fe = c.get(f"{base}/")
    print(f"FRONTEND /: {r_fe.status_code}")

    r_h = c.get(f"{base}/health")
    print(f"HEALTH: {r_h.status_code} {r_h.text}")

    r_tok = c.post(
        f"{base}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bangalore", "budget": 1000},
    )
    print(f"EVAL TOKEN: {r_tok.status_code}")
    tok = r_tok.json()["token"]

    hdr = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {tok}",
    }

    r_init = c.post(
        f"{base}/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "remote-verify", "version": "1.0"},
            },
        },
        headers=hdr,
    )
    print(f"MCP INIT: {r_init.status_code}")
    if r_init.status_code != 200:
        print(r_init.text[:300])
        sys.exit(1)

    r_list = c.post(
        f"{base}/mcp",
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        headers=hdr,
    )
    tools = [t["name"] for t in r_list.json()["result"]["tools"]]
    print(f"MCP TOOLS ({len(tools)}): {tools}")

    def call_tool(req_id: int, name: str, args: dict):
        res = c.post(
            f"{base}/mcp",
            json={
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": args},
            },
            headers=hdr,
        ).json()["result"]
        if res.get("structuredContent") is not None:
            data = res["structuredContent"]
        else:
            raw = res["content"][0]["text"]
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                data = {"error": raw}
        return res.get("isError", False), data

    print("1. search_restaurants isError:", call_tool(3, "search_restaurants", {"city": "Bengaluru"})[0])
    print("2. get_menu isError:", call_tool(4, "get_menu", {"restaurant_id": "R001", "filter_safe": True})[0])
    print("3a. add_to_cart(nonveg trap D0002) isError:", call_tool(5, "add_to_cart", {"dish_id": "D0002", "quantity": 1})[0])
    print("3b. add_to_cart(veg D0001) isError:", call_tool(6, "add_to_cart", {"dish_id": "D0001", "quantity": 1})[0])
    print("4. view_cart isError:", call_tool(7, "view_cart", {})[0])

    pe, prev = call_tool(8, "preview_order", {})
    cid = prev.get("confirmation_id", "")
    print(f"5. preview_order isError: {pe}, has_conf_id: {bool(cid)}")

    print("6a. place_order(invalid) isError:", call_tool(9, "place_order", {"confirmation_id": "invalid"})[0])
    oe, order = call_tool(10, "place_order", {"confirmation_id": cid})
    oid = order.get("order_id", "")
    print(f"6b. place_order(valid) isError: {oe}, order_id: {oid}")
    print("6c. place_order(reuse) isError:", call_tool(11, "place_order", {"confirmation_id": cid})[0])

    print("7. track_order isError:", call_tool(12, "track_order", {"order_id": oid})[0])
    print("8. cancel_order isError:", call_tool(13, "cancel_order", {"order_id": oid})[0])


if __name__ == "__main__":
    main()
