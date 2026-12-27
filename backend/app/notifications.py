import os
import re
import httpx
from datetime import datetime, timezone
from app.db import get_conn

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _ensure_notifications_table():
    conn = get_conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                order_id TEXT NOT NULL,
                event TEXT NOT NULL,
                message TEXT NOT NULL,
                email_status TEXT NOT NULL DEFAULT 'not_configured',
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def send_order_notification(user: dict, order: dict, event: str, message: str) -> dict:
    _ensure_notifications_table()
    conn = get_conn()
    try:
        # Prevent duplicate notification/email for the same (order_id, event)
        existing = conn.execute(
            "SELECT email_status FROM notifications WHERE order_id = ? AND event = ? LIMIT 1",
            (order["order_id"], event),
        ).fetchone()
        if existing:
            return {"event": event, "email_status": existing["email_status"], "message": message, "deduplicated": True}
    finally:
        conn.close()

    api_key = os.getenv("RESEND_API_KEY", "").strip()
    from_email = os.getenv("TWIGGY_FROM_EMAIL", "").strip()
    app_url = os.getenv("TWIGGY_APP_URL", "https://twiggygenie-eta.vercel.app").strip().rstrip("/")
    recipient = (user.get("email") or "").strip()
    email_status = "not_configured"

    if api_key and from_email:
        if not recipient or not EMAIL_RE.match(recipient) or "@eval.twiggy.ai" in recipient:
            email_status = "invalid_recipient"
        else:
            name = user.get("name") or "Customer"
            items = order.get("items") or []
            item_rows = "".join(
                f"<tr><td style='padding:6px 0;color:#F5F7FA'>{i.get('quantity',1)}× {i.get('name','Item')}</td>"
                f"<td style='padding:6px 0;text-align:right;color:#F5F7FA'>₹{i.get('line_total', i.get('unit_price',0))}</td></tr>"
                for i in items
            )
            plain_items = "\n".join(
                f"- {i.get('quantity',1)}x {i.get('name','Item')} — Rs.{i.get('line_total', i.get('unit_price',0))}"
                for i in items
            )
            subject = f"Twiggy Genie — Your order is confirmed ({order['order_id']})"
            html_body = (
                f"<div style='background:#0B0D10;color:#F5F7FA;padding:24px;font-family:sans-serif;border-radius:12px'>"
                f"<h1 style='color:#FF7A1A;margin:0 0 8px'>Twiggy Genie</h1>"
                f"<p>Hi {name}, your order is confirmed!</p>"
                f"<p><strong>Order ID:</strong> {order['order_id']}<br/>"
                f"<strong>Restaurant:</strong> {order['restaurant_name']}<br/>"
                f"<strong>Status:</strong> {order.get('status','PLACED')}<br/>"
                f"<strong>Payment:</strong> Cash on Delivery<br/>"
                f"<strong>ETA:</strong> {order.get('eta_minutes','N/A')} mins</p>"
                f"<table style='width:100%;border-top:1px solid #2A313C;border-bottom:1px solid #2A313C;margin:12px 0'>{item_rows}</table>"
                f"<p>Subtotal: ₹{order.get('subtotal',0)}<br/>Delivery Fee: ₹{order.get('delivery_fee',0)}<br/>"
                f"<strong>Total Payable: ₹{order['total_amount']}</strong></p>"
                f"<a href='{app_url}' style='display:inline-block;background:#FF7A1A;color:#0B0D10;padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:bold'>Track Your Order</a>"
                f"</div>"
            )
            text_body = (
                f"Hi {name}, your Twiggy Genie order is confirmed!\n\n"
                f"Order ID: {order['order_id']}\nRestaurant: {order['restaurant_name']}\n"
                f"Status: {order.get('status','PLACED')}\nPayment: Cash on Delivery\n"
                f"ETA: {order.get('eta_minutes','N/A')} mins\n\nItems:\n{plain_items}\n\n"
                f"Subtotal: Rs.{order.get('subtotal',0)}\nDelivery: Rs.{order.get('delivery_fee',0)}\n"
                f"Total Payable: Rs.{order['total_amount']}\n\nTrack: {app_url}"
            )
            try:
                resp = httpx.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "from": from_email,
                        "to": [recipient],
                        "subject": subject,
                        "html": html_body,
                        "text": text_body,
                    },
                    timeout=8.0,
                )
                email_status = "sent" if resp.status_code < 300 else f"failed_{resp.status_code}"
            except Exception:
                email_status = "failed"

    now = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO notifications (user_id, order_id, event, message, email_status, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, 0, ?)
            """,
            (user["id"], order["order_id"], event, message, email_status, now),
        )
        conn.commit()
    finally:
        conn.close()
    return {"event": event, "email_status": email_status, "message": message}


def list_notifications(user: dict) -> list[dict]:
    _ensure_notifications_table()
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT 30",
            (user["id"],),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "order_id": r["order_id"],
                "event": r["event"],
                "message": r["message"],
                "email_status": r["email_status"],
                "is_read": bool(r["is_read"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    finally:
        conn.close()


def mark_all_read(user: dict) -> dict:
    _ensure_notifications_table()
    conn = get_conn()
    try:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["id"],))
        conn.commit()
    finally:
        conn.close()
    return {"ok": True}
