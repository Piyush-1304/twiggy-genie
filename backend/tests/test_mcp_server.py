import json

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _mcp_headers(token: str, session_id: str | None = None) -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    return headers


def _parse_mcp_body(resp) -> dict:
    ct = resp.headers.get("content-type", "")
    if "text/event-stream" in ct:
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
    return resp.json()


def test_mcp_rejects_unauthenticated_requests(client):
    resp = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={"Accept": "application/json, text/event-stream"},
    )
    assert resp.status_code == 401


def test_mcp_streamable_http_full_workflow_and_exact_8_tools(client, make_eval_user):
    u1 = make_eval_user(diet="veg", allergens=["peanut"], city="Bengaluru", budget=800)
    u2 = make_eval_user(diet="nonveg", city="Bengaluru", budget=800)

    # 1. Initialize MCP session
    init_resp = client.post(
        "/mcp",
        headers=_mcp_headers(u1["token"]),
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp-client", "version": "1.0.0"},
            },
        },
    )
    assert init_resp.status_code == 200, init_resp.text
    sid = init_resp.headers.get("mcp-session-id")
    init_body = _parse_mcp_body(init_resp)
    assert "result" in init_body

    # Send initialized notification
    client.post(
        "/mcp",
        headers=_mcp_headers(u1["token"], sid),
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )

    # 2. List tools -> must be EXACTLY the 8 required tools
    list_resp = client.post(
        "/mcp",
        headers=_mcp_headers(u1["token"], sid),
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert list_resp.status_code == 200, list_resp.text
    tools = _parse_mcp_body(list_resp)["result"]["tools"]
    tool_names = {t["name"] for t in tools}
    assert tool_names == EXPECTED_TOOLS, f"Expected exact 8 tools, got {tool_names}"

    def call_tool(req_id: int, token: str, session_id: str | None, name: str, arguments: dict) -> dict:
        r = client.post(
            "/mcp",
            headers=_mcp_headers(token, session_id),
            json={
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        )
        assert r.status_code == 200, r.text
        body = _parse_mcp_body(r)
        assert "result" in body, body
        content = body["result"]["content"]
        return json.loads(content[0]["text"])

    # 3. search_restaurants
    sr = call_tool(3, u1["token"], sid, "search_restaurants", {"city": "Bengaluru", "budget": 400})
    assert sr["ok"] is True
    assert sr["total"] > 0

    # 4. get_menu on R001 (dataset benchmark ID)
    menu = call_tool(4, u1["token"], sid, "get_menu", {"restaurant_id": "R001"})
    assert menu["ok"] is True
    assert menu["id"] == "R001"
    assert len(menu["dishes"]) == 25

    # 5. add_to_cart with D0001 (dataset benchmark ID)
    cart_add = call_tool(5, u1["token"], sid, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
    assert cart_add["ok"] is True
    assert cart_add["item_count"] == 1

    # 6. view_cart
    vc = call_tool(6, u1["token"], sid, "view_cart", {})
    assert vc["ok"] is True
    assert vc["items"][0]["dish_id"] == "D0001"

    # 7. preview_order
    prev = call_tool(7, u1["token"], sid, "preview_order", {})
    assert prev["ok"] is True
    conf_id = prev["confirmation_id"]

    # 8. place_order
    placed = call_tool(8, u1["token"], sid, "place_order", {"confirmation_id": conf_id})
    assert placed["ok"] is True
    order_id = placed["id"]
    assert placed["status"] == "PLACED"

    # 9. track_order
    tracked = call_tool(9, u1["token"], sid, "track_order", {"order_id": order_id})
    assert tracked["ok"] is True
    assert tracked["id"] == order_id

    # 10. User 2 tries to cancel User 1's order (and tries spoofing user_id) -> must FAIL
    spoof = call_tool(
        10,
        u2["token"],
        sid,
        "cancel_order",
        {"order_id": order_id, "user_id": u1["user_id"]},
    )
    assert spoof["ok"] is False

    # 11. User 1 cancels own order -> SUCCEEDS
    cancelled = call_tool(11, u1["token"], sid, "cancel_order", {"order_id": order_id})
    assert cancelled["ok"] is True
    assert cancelled["status"] == "CANCELLED"

    # 12. Normalized excluded_allergens & spice filter in MCP search_restaurants
    sr2 = call_tool(
        12,
        u1["token"],
        sid,
        "search_restaurants",
        {"city": "Bengaluru", "allergens": ["Peanuts", "Tree Nuts"], "min_spice": 4},
    )
    assert sr2["ok"] is True
    assert sorted(sr2["excluded_allergens"]) == ["peanut", "tree_nut"]
    for rest in sr2["restaurants"]:
        for dish in rest["matching_dishes"]:
            assert dish["spice_level"] >= 4

    # 13. Invalid boolean/string quantity returns VALIDATION_ERROR (not INTERNAL_ERROR)
    from app.mcp_server.tools import dispatch_mcp_tool
    bad_qty = dispatch_mcp_tool("add_to_cart", user_id=u1["user_id"], arguments={"dish_id": "D0001", "quantity": "abc"})
    assert bad_qty["ok"] is False
    assert bad_qty["error"]["code"] == "VALIDATION_ERROR"

    # 14. Clean MCP session termination via DELETE /mcp
    if sid:
        del_resp = client.delete("/mcp", headers=_mcp_headers(u1["token"], sid))
        assert del_resp.status_code in (200, 202, 204)
