import os
import json
import httpx
from datetime import datetime, timezone
from app.db import get_conn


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
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    from_email = os.getenv("TWIGGY_FROM_EMAIL", "orders@twiggygenie.app").strip()
    email_status = "not_configured"

    if api_key and user.get("email") and "@eval.twiggy.ai" not in user["email"]:
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "from": from_email,
                    "to": [user["email"]],
                    "subject": f"Twiggy Genie — Order {order['order_id']} ({event})",
                    "html": (
                        f"<h2>{event}</h2>"
                        f"<p>{message}</p>"
                        f"<p><strong>Order ID:</strong> {order['order_id']}<br/>"
                        f"<strong>Restaurant:</strong> {order['restaurant_name']}<br/>"
                        f"<strong>Total:</strong> ₹{order['total_amount']} (Cash on Delivery)</p>"
                    ),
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
