from fastapi import APIRouter, Depends, HTTPException, Query
from app import commerce, notifications
from app.auth import get_current_user
from app.models import AddToCartRequest, PlaceOrderRequest, UpdateCartRequest

router = APIRouter(tags=["commerce"])


@router.get("/api/restaurants")
def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    max_price_band: int | None = None,
    min_rating: float | None = None,
    only_open: bool = True,
    limit: int = Query(default=20, ge=1, le=100),
    user: dict = Depends(get_current_user),
):
    return {
        "restaurants": commerce.search_restaurants(
            user=user,
            city=city,
            cuisine=cuisine,
            query=query,
            max_price_band=max_price_band,
            min_rating=min_rating,
            only_open=only_open,
            limit=limit,
        )
    }


@router.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    filter_safe: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    user: dict = Depends(get_current_user),
):
    try:
        return commerce.get_menu(
            user=user,
            restaurant_id=restaurant_id,
            filter_safe=filter_safe,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/api/cart/items")
def add_cart_item(req: AddToCartRequest, user: dict = Depends(get_current_user)):
    try:
        return commerce.add_to_cart(user, req.dish_id, req.quantity)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/api/cart/items")
def update_cart_item(req: UpdateCartRequest, user: dict = Depends(get_current_user)):
    try:
        return commerce.update_cart_item(user, req.dish_id, req.quantity)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/api/cart")
def get_cart(user: dict = Depends(get_current_user)):
    return commerce.view_cart(user)


@router.post("/api/orders/preview")
def preview(user: dict = Depends(get_current_user)):
    try:
        return commerce.preview_order(user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/api/orders")
def place(req: PlaceOrderRequest, user: dict = Depends(get_current_user)):
    try:
        order = commerce.place_order(user, req.confirmation_id, req.high_value_confirmed)
        notif = notifications.send_order_notification(
            user,
            order,
            "PLACED",
            f"Your order from {order['restaurant_name']} has been placed (Cash on Delivery).",
        )
        return {**order, "email_status": notif["email_status"]}
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/api/notifications")
def get_notifications(user: dict = Depends(get_current_user)):
    items = notifications.list_notifications(user)
    unread = sum(1 for n in items if not n["is_read"])
    return {"notifications": items, "unread_count": unread}


@router.post("/api/notifications/read-all")
def read_all_notifications(user: dict = Depends(get_current_user)):
    return notifications.mark_all_read(user)


@router.post("/api/webhooks/resend")
async def resend_webhook(payload: dict):
    """Update notification email_status from Resend delivery webhooks."""
    event_type = str(payload.get("type", "")).strip()
    status_map = {
        "email.delivered": "delivered",
        "email.bounced": "bounced",
        "email.delivery_delayed": "delayed",
        "email.failed": "failed",
    }
    new_status = status_map.get(event_type)
    subject = str((payload.get("data") or {}).get("subject", ""))
    if not new_status or "ORD-" not in subject:
        return {"received": True, "updated": False}
    import re
    m = re.search(r"(ORD-[A-Z0-9]+)", subject)
    if not m:
        return {"received": True, "updated": False}
    order_id = m.group(1)
    from app.db import get_conn
    notifications._ensure_notifications_table()
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE notifications SET email_status = ? WHERE order_id = ?",
            (new_status, order_id),
        )
        conn.commit()
        return {"received": True, "updated": cur.rowcount > 0, "order_id": order_id, "email_status": new_status}
    finally:
        conn.close()


@router.get("/api/orders")
def list_orders(user: dict = Depends(get_current_user)):
    return {"orders": commerce.track_order(user)}


@router.get("/api/orders/{order_id}")
def get_order(order_id: str, user: dict = Depends(get_current_user)):
    try:
        return commerce.track_order(user, order_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/api/orders/{order_id}/cancel")
def cancel(order_id: str, user: dict = Depends(get_current_user)):
    try:
        return commerce.cancel_order(user, order_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=400, detail=str(e))
