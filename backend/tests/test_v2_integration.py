from app.main import _rate_limiter


def test_v2_health_reports_llm_and_rate_limiter(client):
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["service"] == "twiggy-genie-v2"
    assert "agent_mode" in data
    assert "llm_model" in data
    assert "llm_configured" in data
    assert data["rate_limiter"] == "active"


def test_v2_resend_webhook_updates_notification_status(client):
    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    order_id = client.post("/api/orders", json={"confirmation_id": cid}, headers=h).json()["order_id"]

    # Webhook updates email_status cleanly
    wh = client.post(
        "/api/webhooks/resend",
        json={
            "type": "email.delivered",
            "data": {"subject": f"Twiggy Genie — Your order is confirmed ({order_id})"},
        },
    )
    assert wh.status_code == 200
    assert wh.json()["updated"] is True
    assert wh.json()["email_status"] == "delivered"

    notifs = client.get("/api/notifications", headers=h).json()["notifications"]
    assert notifs[0]["email_status"] == "delivered"


def test_v2_rate_limiter_middleware_returns_429(client):
    orig = _rate_limiter.max_requests
    _rate_limiter.max_requests = 2
    _rate_limiter._hits.clear()
    try:
        client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"})
        client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"})
        r3 = client.post("/api/auth/login", json={"email": "x@y.com", "password": "bad"})
        assert r3.status_code == 429
    finally:
        _rate_limiter.max_requests = orig
        _rate_limiter._hits.clear()
