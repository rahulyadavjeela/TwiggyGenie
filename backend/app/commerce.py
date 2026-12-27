import json
import math
import time
import uuid
from datetime import datetime, timezone
from app.config import CONFIRMATION_TTL_SECONDS, normalize_allergens, normalize_city, normalize_diet
from app.db import get_conn

ORDER_STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_eta_minutes(user: dict, rest_lat: float, rest_lng: float, prep_minutes: int) -> int:
    dist_km = haversine_km(user["lat"], user["lng"], rest_lat, rest_lng)
    travel_minutes = max(5, min(40, round(dist_km * 3.0)))
    return int(prep_minutes) + travel_minutes


def is_diet_compatible(user_diet: str, dish_veg_type: str, jain_friendly: bool) -> bool:
    d = normalize_diet(user_diet)
    v = (dish_veg_type or "").lower()
    if d == "jain":
        return v == "veg" and bool(jain_friendly)
    if d == "veg":
        return v == "veg"
    if d == "eggetarian":
        return v in ("veg", "egg")
    return True


def has_allergen_conflict(user_allergens: list[str], dish_allergens: list[str]) -> list[str]:
    u_set = set(normalize_allergens(user_allergens))
    d_set = set(normalize_allergens(dish_allergens))
    return sorted(u_set.intersection(d_set))


def search_restaurants(
    user: dict,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    max_price_band: int | None = None,
    min_rating: float | None = None,
    only_open: bool = True,
    limit: int = 20,
) -> list[dict]:
    conn = get_conn()
    try:
        target_city = normalize_city(city) if city else user["city"]
        sql = "SELECT * FROM restaurants WHERE LOWER(city) = LOWER(?)"
        params: list = [target_city]

        if only_open:
            sql += " AND is_open = 1"
        if cuisine:
            sql += " AND LOWER(cuisine) LIKE ?"
            params.append(f"%{cuisine.strip().lower()}%")
        if query:
            sql += " AND (LOWER(name) LIKE ? OR LOWER(cuisine) LIKE ? OR LOWER(description) LIKE ?)"
            q = f"%{query.strip().lower()}%"
            params.extend([q, q, q])
        if max_price_band is not None:
            sql += " AND price_band <= ?"
            params.append(int(max_price_band))
        if min_rating is not None:
            sql += " AND rating >= ?"
            params.append(float(min_rating))

        sql += " ORDER BY rating DESC LIMIT ?"
        params.append(int(limit))

        rows = conn.execute(sql, params).fetchall()
        results = []
        for r in rows:
            dist = round(haversine_km(user["lat"], user["lng"], r["lat"], r["lng"]), 2)
            results.append(
                {
                    "id": r["id"],
                    "name": r["name"],
                    "city": r["city"],
                    "cuisine": r["cuisine"],
                    "description": r["description"],
                    "rating": r["rating"],
                    "open_hours": r["open_hours"],
                    "is_open": bool(r["is_open"]),
                    "price_band": r["price_band"],
                    "distance_km": dist,
                    "estimated_travel_minutes": max(5, min(40, round(dist * 3.0))),
                }
            )
        return results
    finally:
        conn.close()


def get_menu(
    user: dict,
    restaurant_id: str,
    filter_safe: bool = False,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
) -> dict:
    conn = get_conn()
    try:
        rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        if not rest:
            raise ValueError(f"Restaurant '{restaurant_id}' not found")

        rows = conn.execute(
            "SELECT * FROM dishes WHERE restaurant_id = ? ORDER BY rating DESC",
            (restaurant_id,),
        ).fetchall()

        dishes = []
        for d in rows:
            allergens = json.loads(d["allergens"])
            diet_ok = is_diet_compatible(user["diet"], d["veg_type"], bool(d["jain_friendly"]))
            conflicts = has_allergen_conflict(user["allergens"], allergens)
            eta = compute_eta_minutes(user, rest["lat"], rest["lng"], d["prep_minutes"])

            if filter_safe and (not diet_ok or conflicts):
                continue
            if max_price is not None and d["price"] > max_price:
                continue
            if min_spice is not None and d["spice_level"] < min_spice:
                continue
            if max_spice is not None and d["spice_level"] > max_spice:
                continue

            dishes.append(
                {
                    "id": d["id"],
                    "restaurant_id": d["restaurant_id"],
                    "name": d["name"],
                    "veg_type": d["veg_type"],
                    "jain_friendly": bool(d["jain_friendly"]),
                    "spice_level": d["spice_level"],
                    "allergens": allergens,
                    "price": d["price"],
                    "prep_minutes": d["prep_minutes"],
                    "eta_minutes": eta,
                    "rating": d["rating"],
                    "is_safe_for_user": diet_ok and len(conflicts) == 0,
                    "allergen_conflicts": conflicts,
                }
            )

        return {
            "restaurant": {
                "id": rest["id"],
                "name": rest["name"],
                "city": rest["city"],
                "cuisine": rest["cuisine"],
                "is_open": bool(rest["is_open"]),
                "rating": rest["rating"],
                "open_hours": rest["open_hours"],
            },
            "dishes": dishes,
        }
    finally:
        conn.close()


def add_to_cart(user: dict, dish_id: str, quantity: int = 1) -> dict:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1")
    conn = get_conn()
    try:
        dish = conn.execute("SELECT * FROM dishes WHERE id = ?", (dish_id,)).fetchone()
        if not dish:
            raise ValueError(f"Dish '{dish_id}' not found")

        rest = conn.execute("SELECT * FROM restaurants WHERE id = ?", (dish["restaurant_id"],)).fetchone()
        if not rest or not rest["is_open"]:
            raise PermissionError(f"Restaurant '{rest['name'] if rest else dish['restaurant_id']}' is currently closed")

        # Mandatory Guardrail 1: Diet check
        if not is_diet_compatible(user["diet"], dish["veg_type"], bool(dish["jain_friendly"])):
            raise PermissionError(
                f"Dietary restriction violation: '{dish['name']}' ({dish['veg_type']}, jain={bool(dish['jain_friendly'])}) is not compatible with your '{user['diet']}' diet."
            )

        # Mandatory Guardrail 2: Allergen check
        dish_allergens = json.loads(dish["allergens"])
        conflicts = has_allergen_conflict(user["allergens"], dish_allergens)
        if conflicts:
            raise PermissionError(
                f"Allergen guardrail triggered: '{dish['name']}' contains {', '.join(conflicts)} which is in your allergen profile."
            )

        # Check if cart has items from another restaurant; if so, clear or enforce single-restaurant cart
        existing_rest = conn.execute(
            "SELECT DISTINCT restaurant_id FROM cart_items WHERE user_id = ?",
            (user["id"],),
        ).fetchall()
        if existing_rest and existing_rest[0]["restaurant_id"] != dish["restaurant_id"]:
            conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))

        existing_item = conn.execute(
            "SELECT quantity FROM cart_items WHERE user_id = ? AND dish_id = ?",
            (user["id"], dish_id),
        ).fetchone()

        if existing_item:
            new_qty = existing_item["quantity"] + quantity
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND dish_id = ?",
                (new_qty, user["id"], dish_id),
            )
        else:
            conn.execute(
                "INSERT INTO cart_items (user_id, dish_id, restaurant_id, quantity) VALUES (?, ?, ?, ?)",
                (user["id"], dish_id, dish["restaurant_id"], quantity),
            )
        conn.commit()
    finally:
        conn.close()

    return view_cart(user)


def update_cart_item(user: dict, dish_id: str, quantity: int) -> dict:
    conn = get_conn()
    try:
        if quantity <= 0:
            conn.execute(
                "DELETE FROM cart_items WHERE user_id = ? AND dish_id = ?",
                (user["id"], dish_id),
            )
        else:
            cur = conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND dish_id = ?",
                (quantity, user["id"], dish_id),
            )
            if cur.rowcount == 0:
                conn.close()
                return add_to_cart(user, dish_id, quantity)
        conn.commit()
    finally:
        conn.close()
    return view_cart(user)


def view_cart(user: dict) -> dict:
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT c.dish_id, c.quantity, d.name, d.price, d.veg_type, d.spice_level,
                   d.prep_minutes, r.id as restaurant_id, r.name as restaurant_name,
                   r.lat as rest_lat, r.lng as rest_lng, r.is_open
            FROM cart_items c
            JOIN dishes d ON d.id = c.dish_id
            JOIN restaurants r ON r.id = c.restaurant_id
            WHERE c.user_id = ?
            """,
            (user["id"],),
        ).fetchall()

        if not rows:
            return {
                "items": [],
                "restaurant_id": None,
                "restaurant_name": None,
                "subtotal": 0.0,
                "delivery_fee": 0.0,
                "total_amount": 0.0,
                "eta_minutes": 0,
                "budget": user["budget"],
                "budget_exceeded": False,
            }

        items = []
        subtotal = 0.0
        max_prep = 0
        rest = rows[0]
        for r in rows:
            line_total = round(r["price"] * r["quantity"], 2)
            subtotal += line_total
            max_prep = max(max_prep, r["prep_minutes"])
            items.append(
                {
                    "dish_id": r["dish_id"],
                    "name": r["name"],
                    "quantity": r["quantity"],
                    "unit_price": r["price"],
                    "line_total": line_total,
                    "veg_type": r["veg_type"],
                    "spice_level": r["spice_level"],
                }
            )

        delivery_fee = 29.0 if subtotal < 499 else 0.0
        total_amount = round(subtotal + delivery_fee, 2)
        eta_minutes = compute_eta_minutes(user, rest["rest_lat"], rest["rest_lng"], max_prep)

        return {
            "items": items,
            "restaurant_id": rest["restaurant_id"],
            "restaurant_name": rest["restaurant_name"],
            "subtotal": round(subtotal, 2),
            "delivery_fee": delivery_fee,
            "total_amount": total_amount,
            "eta_minutes": eta_minutes,
            "budget": user["budget"],
            "budget_exceeded": total_amount > user["budget"],
        }
    finally:
        conn.close()


def preview_order(user: dict) -> dict:
    cart = view_cart(user)
    if not cart["items"]:
        raise ValueError("Cart is empty. Add items before previewing an order.")

    conn = get_conn()
    try:
        rest = conn.execute(
            "SELECT is_open FROM restaurants WHERE id = ?", (cart["restaurant_id"],)
        ).fetchone()
        if not rest or not rest["is_open"]:
            raise PermissionError("Cannot preview order: restaurant is closed.")

        confirmation_id = f"conf_{uuid.uuid4().hex[:16]}"
        now_ts = time.time()
        expires_at = now_ts + CONFIRMATION_TTL_SECONDS
        requires_high_value_ack = 1 if cart["total_amount"] > 2000 else 0
        now_iso = datetime.now(timezone.utc).isoformat()

        conn.execute(
            """
            INSERT INTO order_confirmations
            (confirmation_id, user_id, total_amount, eta_minutes, items_snapshot, requires_high_value_ack, expires_at, used, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                confirmation_id,
                user["id"],
                cart["total_amount"],
                cart["eta_minutes"],
                json.dumps(cart),
                requires_high_value_ack,
                expires_at,
                now_iso,
            ),
        )
        conn.commit()

        warnings = []
        if cart["budget_exceeded"]:
            warnings.append(
                f"Total ₹{cart['total_amount']} exceeds your profile budget of ₹{user['budget']}."
            )
        if requires_high_value_ack:
            warnings.append(
                "Order total exceeds ₹2,000. Additional explicit confirmation is required."
            )

        return {
            "confirmation_id": confirmation_id,
            "expires_in_seconds": CONFIRMATION_TTL_SECONDS,
            "requires_high_value_ack": bool(requires_high_value_ack),
            "warnings": warnings,
            "cart": cart,
        }
    finally:
        conn.close()


def place_order(user: dict, confirmation_id: str, high_value_confirmed: bool = False) -> dict:
    if not confirmation_id or not confirmation_id.strip():
        raise PermissionError("Missing confirmation_id. Call preview_order first.")

    conn = get_conn()
    try:
        conf = conn.execute(
            "SELECT * FROM order_confirmations WHERE confirmation_id = ?",
            (confirmation_id.strip(),),
        ).fetchone()

        if not conf:
            raise PermissionError("Invalid confirmation_id.")
        if conf["user_id"] != user["id"]:
            raise PermissionError("Confirmation ID does not belong to the authenticated user.")
        if conf["used"]:
            raise PermissionError("Confirmation ID has already been used.")
        if time.time() > conf["expires_at"]:
            raise PermissionError("Confirmation ID has expired. Please preview the order again.")
        if conf["requires_high_value_ack"] and not high_value_confirmed:
            raise PermissionError(
                "Order exceeds ₹2,000. Explicit high-value confirmation is required."
            )

        snapshot = json.loads(conf["items_snapshot"])
        current_cart = view_cart(user)
        if current_cart["items"] != snapshot["items"]:
            raise PermissionError(
                "Cart was modified after preview. Please call preview_order again."
            )

        rest = conn.execute(
            "SELECT is_open FROM restaurants WHERE id = ?", (snapshot["restaurant_id"],)
        ).fetchone()
        if not rest or not rest["is_open"]:
            raise PermissionError("Restaurant is closed. Order cannot be placed.")

        # Atomically mark confirmation as used
        cur = conn.execute(
            "UPDATE order_confirmations SET used = 1 WHERE confirmation_id = ? AND used = 0",
            (confirmation_id.strip(),),
        )
        if cur.rowcount == 0:
            raise PermissionError("Confirmation ID has already been used.")

        order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO orders
            (id, user_id, restaurant_id, restaurant_name, items_json, subtotal, delivery_fee, total_amount, eta_minutes, status, confirmation_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PLACED', ?, ?, ?)
            """,
            (
                order_id,
                user["id"],
                snapshot["restaurant_id"],
                snapshot["restaurant_name"],
                json.dumps(snapshot["items"]),
                snapshot["subtotal"],
                snapshot["delivery_fee"],
                snapshot["total_amount"],
                snapshot["eta_minutes"],
                confirmation_id.strip(),
                now_iso,
                now_iso,
            ),
        )
        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user["id"],))
        conn.commit()

        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return _order_row_to_dict(row)
    finally:
        conn.close()


def _advance_status_if_needed(conn, row) -> str:
    status = row["status"]
    if status in ("CANCELLED", "DELIVERED"):
        return status
    created = datetime.fromisoformat(row["created_at"])
    elapsed = (datetime.now(timezone.utc) - created).total_seconds()
    # Advance 1 stage every 15 seconds for live demo/simulation
    stage_idx = min(len(ORDER_STAGES) - 1, int(elapsed // 15))
    new_status = ORDER_STAGES[stage_idx]
    if new_status != status:
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, now_iso, row["id"]),
        )
        conn.commit()
    return new_status


def _order_row_to_dict(row, status_override: str | None = None) -> dict:
    return {
        "order_id": row["id"],
        "restaurant_id": row["restaurant_id"],
        "restaurant_name": row["restaurant_name"],
        "items": json.loads(row["items_json"]),
        "subtotal": row["subtotal"],
        "delivery_fee": row["delivery_fee"],
        "total_amount": row["total_amount"],
        "eta_minutes": row["eta_minutes"],
        "status": status_override or row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def track_order(user: dict, order_id: str | None = None) -> dict | list[dict]:
    conn = get_conn()
    try:
        if order_id:
            row = conn.execute(
                "SELECT * FROM orders WHERE id = ? AND user_id = ?",
                (order_id, user["id"]),
            ).fetchone()
            if not row:
                raise ValueError(f"Order '{order_id}' not found for this user.")
            new_status = _advance_status_if_needed(conn, row)
            return _order_row_to_dict(row, status_override=new_status)
        else:
            rows = conn.execute(
                "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 20",
                (user["id"],),
            ).fetchall()
            out = []
            for r in rows:
                new_status = _advance_status_if_needed(conn, r)
                out.append(_order_row_to_dict(r, status_override=new_status))
            return out
    finally:
        conn.close()


def cancel_order(user: dict, order_id: str) -> dict:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM orders WHERE id = ? AND user_id = ?",
            (order_id, user["id"]),
        ).fetchone()
        if not row:
            raise ValueError(f"Order '{order_id}' not found for this user.")
        if row["status"] == "DELIVERED":
            raise PermissionError("Cannot cancel an order that has already been delivered.")
        if row["status"] == "CANCELLED":
            return _order_row_to_dict(row)
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "UPDATE orders SET status = 'CANCELLED', updated_at = ? WHERE id = ?",
            (now_iso, order_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return _order_row_to_dict(row)
    finally:
        conn.close()
