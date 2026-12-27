from app.llm_provider import ALLOWED_MCP_TOOLS, get_llm_status, validate_tool_call
from app.security import SlidingWindowRateLimiter, emit_audit_event


def test_allowed_mcp_tools_exact_eight():
    assert ALLOWED_MCP_TOOLS == {
        "search_restaurants",
        "get_menu",
        "add_to_cart",
        "view_cart",
        "preview_order",
        "place_order",
        "track_order",
        "cancel_order",
    }


def test_validate_tool_call_rejects_unknown_and_malformed():
    ok, _ = validate_tool_call("drop_database", {})
    assert not ok
    ok, _ = validate_tool_call("add_to_cart", {})
    assert not ok
    ok, _ = validate_tool_call("add_to_cart", {"dish_id": "D0001", "quantity": 99})
    assert not ok
    ok, _ = validate_tool_call("place_order", {"confirmation_id": ""})
    assert not ok
    ok, _ = validate_tool_call("add_to_cart", {"dish_id": "D0001", "quantity": 2})
    assert ok


def test_llm_status_fallback_when_unconfigured(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    status = get_llm_status()
    assert status.provider == "rule-based-fallback"
    assert status.configured is False


def test_rate_limiter_sliding_window():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=10)
    assert limiter.allow("u1", now=0.0) is True
    assert limiter.allow("u1", now=1.0) is True
    assert limiter.allow("u1", now=2.0) is False
    assert limiter.allow("u1", now=11.0) is True


def test_audit_event_strips_sensitive_keys():
    rec = emit_audit_event(
        "auth_login",
        user_id="u1",
        outcome="ok",
        meta={"token": "secret", "password": "pw", "city": "Bengaluru"},
    )
    assert "token" not in rec["meta"]
    assert "password" not in rec["meta"]
    assert rec["meta"]["city"] == "Bengaluru"
