import re
import time
from typing import Any
from app import commerce
from app.config import GEMINI_API_KEY, GROQ_API_KEY

# Per-user pending confirmation store for multi-turn chat
_PENDING_CONFIRMATIONS: dict[str, dict] = {}


def _extract_constraints(text: str, user: dict) -> dict:
    t = text.lower()
    constraints: dict[str, Any] = {
        "max_price": None,
        "max_eta": None,
        "min_spice": None,
        "max_spice": None,
        "cuisine": None,
        "keywords": [],
    }

    # Price extraction: "under 300", "below ₹400", "within 250"
    m_price = re.search(r"(?:under|below|within|less than|max)\s*₹?\s*(\d+)", t)
    if m_price:
        constraints["max_price"] = float(m_price.group(1))

    # ETA extraction: "in 30 minutes", "under 25 mins"
    m_eta = re.search(r"(?:in|within|under)\s*(\d+)\s*(?:min|mins|minutes)", t)
    if m_eta:
        constraints["max_eta"] = int(m_eta.group(1))

    # Spice level
    if any(w in t for w in ["very spicy", "extra spicy", "hot"]):
        constraints["min_spice"] = 4
    elif "spicy" in t and "less spicy" not in t and "not spicy" not in t:
        constraints["min_spice"] = 3
    elif any(w in t for w in ["mild", "light", "less spicy", "not spicy", "low spice"]):
        constraints["max_spice"] = 2

    # Cuisine detection
    cuisines = [
        "south indian",
        "north indian",
        "chinese",
        "biryani",
        "italian",
        "fast food",
        "desserts",
        "healthy",
        "street food",
        "mughlai",
        "coastal",
        "pan-asian",
    ]
    for c in cuisines:
        if c in t:
            constraints["cuisine"] = c
            break

    # Dish keywords
    stop = {
        "order", "something", "me", "a", "an", "the", "get", "want", "i", "am",
        "under", "below", "in", "minutes", "mins", "no", "with", "for", "please",
        "vegetarian", "veg", "jain", "nonveg", "spicy", "mild", "light", "that",
        "arrives", "within", "food", "lunch", "dinner", "breakfast",
    }
    words = [w for w in re.findall(r"[a-z]+", t) if w not in stop and len(w) > 2]
    constraints["keywords"] = words
    return constraints


def run_genie_agent(user: dict, message: str, history: list[dict] | None = None) -> dict:
    t0 = time.perf_counter()
    tool_calls: list[dict] = []
    msg = message.strip()
    low = msg.lower()

    def log_tool(name: str, args: dict, result_summary: str):
        tool_calls.append({"tool": name, "args": args, "result": result_summary})

    # 1. Explicit confirmation to place order
    if low in {"yes", "yes please", "confirm", "place order", "place it", "go ahead", "ok", "okay"} or (
        "confirm" in low and "order" in low
    ):
        pending = _PENDING_CONFIRMATIONS.get(user["id"])
        if not pending:
            cart = commerce.view_cart(user)
            log_tool("view_cart", {}, f"{len(cart['items'])} items")
            if not cart["items"]:
                return {
                    "reply": "Your cart is currently empty. Tell me what you'd like to eat and I'll find safe options for you!",
                    "tool_calls": tool_calls,
                    "cart": cart,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            prev = commerce.preview_order(user)
            log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
            _PENDING_CONFIRMATIONS[user["id"]] = prev
            pending = prev

        high_val = pending.get("requires_high_value_ack", False)
        if high_val and "2000" not in low and "high" not in low and "yes confirm" not in low:
            # Ask additional confirmation if > 2000
            return {
                "reply": f"This order totals ₹{pending['cart']['total_amount']} (over ₹2,000). Please reply 'yes confirm high value' to place it.",
                "tool_calls": tool_calls,
                "cart": pending["cart"],
                "preview": pending,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        order = commerce.place_order(user, pending["confirmation_id"], high_value_confirmed=True)
        log_tool("place_order", {"confirmation_id": pending["confirmation_id"]}, f"order_id={order['order_id']}")
        _PENDING_CONFIRMATIONS.pop(user["id"], None)
        return {
            "reply": (
                f"Order **{order['order_id']}** placed at **{order['restaurant_name']}**! "
                f"Total: ₹{order['total_amount']} • Estimated delivery: **{order['eta_minutes']} mins** • Status: `{order['status']}`."
            ),
            "tool_calls": tool_calls,
            "order": order,
            "cart": commerce.view_cart(user),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 2. Track order
    if any(k in low for k in ["order status", "track", "where is my order", "my orders"]):
        orders = commerce.track_order(user)
        log_tool("track_order", {}, f"{len(orders)} orders")
        if not orders:
            return {
                "reply": "You don't have any orders yet. Would you like me to recommend something?",
                "tool_calls": tool_calls,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        latest = orders[0]
        return {
            "reply": (
                f"Your latest order **{latest['order_id']}** from **{latest['restaurant_name']}** "
                f"is currently **{latest['status']}** (ETA: {latest['eta_minutes']} mins, Total: ₹{latest['total_amount']})."
            ),
            "tool_calls": tool_calls,
            "order": latest,
            "orders": orders,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 3. Cancel order
    if "cancel" in low and "order" in low:
        orders = commerce.track_order(user)
        log_tool("track_order", {}, f"{len(orders)} orders")
        active = [o for o in orders if o["status"] not in ("DELIVERED", "CANCELLED")]
        if not active:
            return {
                "reply": "You have no active orders to cancel.",
                "tool_calls": tool_calls,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        cancelled = commerce.cancel_order(user, active[0]["order_id"])
        log_tool("cancel_order", {"order_id": active[0]["order_id"]}, "CANCELLED")
        return {
            "reply": f"Order **{cancelled['order_id']}** has been cancelled.",
            "tool_calls": tool_calls,
            "order": cancelled,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 4. Multi-turn cart modifications: "make it two", "remove X", "swap X"
    if any(k in low for k in ["make it two", "make it 2", "double it", "2 of"]):
        cart = commerce.view_cart(user)
        log_tool("view_cart", {}, f"{len(cart['items'])} items")
        if not cart["items"]:
            return {
                "reply": "Your cart is empty right now. What dish would you like to add?",
                "tool_calls": tool_calls,
                "cart": cart,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        last_item = cart["items"][-1]
        updated = commerce.update_cart_item(user, last_item["dish_id"], 2)
        log_tool("add_to_cart", {"dish_id": last_item["dish_id"], "quantity": 2}, f"total=₹{updated['total_amount']}")
        prev = commerce.preview_order(user)
        log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
        _PENDING_CONFIRMATIONS[user["id"]] = prev
        return {
            "reply": f"Updated **{last_item['name']}** to quantity **2**. New total: **₹{updated['total_amount']}** (ETA {updated['eta_minutes']} mins). Shall I place the order?",
            "tool_calls": tool_calls,
            "cart": updated,
            "preview": prev,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    if low.startswith("remove ") or "remove the " in low:
        cart = commerce.view_cart(user)
        log_tool("view_cart", {}, f"{len(cart['items'])} items")
        target = low.replace("remove the ", "").replace("remove ", "").strip()
        removed = None
        for item in cart["items"]:
            if target in item["name"].lower():
                cart = commerce.update_cart_item(user, item["dish_id"], 0)
                removed = item["name"]
                log_tool("add_to_cart", {"dish_id": item["dish_id"], "quantity": 0}, "removed")
                break
        if removed:
            return {
                "reply": f"Removed **{removed}** from your cart. Current total: **₹{cart['total_amount']}**.",
                "tool_calls": tool_calls,
                "cart": cart,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        return {
            "reply": f"I couldn't find '{target}' in your cart.",
            "tool_calls": tool_calls,
            "cart": cart,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    if "swap" in low or "less spicy" in low or "cheaper" in low:
        cart = commerce.view_cart(user)
        log_tool("view_cart", {}, f"{len(cart['items'])} items")
        if not cart["items"]:
            return {
                "reply": "Your cart is empty. Tell me what you'd like to order first!",
                "tool_calls": tool_calls,
                "cart": cart,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }
        current_item = cart["items"][-1]
        menu = commerce.get_menu(user=user, restaurant_id=cart["restaurant_id"], filter_safe=True)
        log_tool("get_menu", {"restaurant_id": cart["restaurant_id"], "filter_safe": True}, f"{len(menu['dishes'])} safe dishes")
        candidates = [d for d in menu["dishes"] if d["id"] != current_item["dish_id"]]
        if "less spicy" in low:
            candidates = [d for d in candidates if d["spice_level"] < current_item["spice_level"]] or sorted(candidates, key=lambda x: x["spice_level"])
        if "cheaper" in low:
            candidates = [d for d in candidates if d["price"] < current_item["unit_price"]] or sorted(candidates, key=lambda x: x["price"])
        if candidates:
            alt = candidates[0]
            commerce.update_cart_item(user, current_item["dish_id"], 0)
            updated = commerce.add_to_cart(user, alt["id"], current_item["quantity"])
            log_tool("add_to_cart", {"dish_id": alt["id"], "quantity": current_item["quantity"]}, f"swapped to {alt['name']}")
            prev = commerce.preview_order(user)
            log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
            _PENDING_CONFIRMATIONS[user["id"]] = prev
            return {
                "reply": f"Swapped **{current_item['name']}** for **{alt['name']}** (₹{alt['price']}, Spice {alt['spice_level']}/5). New total: **₹{updated['total_amount']}**. Reply **yes** to confirm!",
                "tool_calls": tool_calls,
                "cart": updated,
                "preview": prev,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

    # 5. Ambiguity check: very short generic request
    if low in {"order food", "i am hungry", "hungry", "order something", "get me food", "surprise me"}:
        return {
            "reply": "I'd love to help! What cuisine or spice level are you in the mood for, and do you have a budget in mind?",
            "tool_calls": tool_calls,
            "needs_clarification": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 6. Allergen/diet conflict check on explicit dish request (e.g., "prawn curry" when shellfish allergic)
    user_allergens = set(user.get("allergens", []))
    if "prawn" in low or "shrimp" in low or "crab" in low or "lobster" in low:
        if "shellfish" in user_allergens:
            return {
                "reply": "I cannot order prawn or shellfish dishes because **shellfish** is listed in your allergen profile. Would you like me to find a safe coastal or fish-free alternative instead?",
                "tool_calls": tool_calls,
                "refused": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

    # 7. Discovery -> Menu -> Filter -> Add to Cart -> Preview Order
    c = _extract_constraints(msg, user)
    restaurants = commerce.search_restaurants(
        user=user,
        city=user["city"],
        cuisine=c["cuisine"],
        only_open=True,
        limit=8,
    )
    log_tool("search_restaurants", {"city": user["city"], "cuisine": c["cuisine"]}, f"found {len(restaurants)} restaurants")

    if not restaurants:
        restaurants = commerce.search_restaurants(user=user, city=user["city"], only_open=True, limit=8)
        log_tool("search_restaurants", {"city": user["city"]}, f"fallback found {len(restaurants)} restaurants")

    best_dish = None
    best_rest = None
    max_price = c["max_price"] if c["max_price"] is not None else user["budget"]

    for r in restaurants[:5]:
        menu = commerce.get_menu(
            user=user,
            restaurant_id=r["id"],
            filter_safe=True,
            max_price=max_price,
            min_spice=c["min_spice"],
            max_spice=c["max_spice"],
        )
        log_tool("get_menu", {"restaurant_id": r["id"], "filter_safe": True}, f"{len(menu['dishes'])} safe dishes")
        for d in menu["dishes"]:
            if c["max_eta"] is not None and d["eta_minutes"] > c["max_eta"]:
                continue
            # Prefer keyword match if any
            if c["keywords"]:
                if any(kw in d["name"].lower() for kw in c["keywords"]):
                    best_dish = d
                    best_rest = r
                    break
            if best_dish is None:
                best_dish = d
                best_rest = r
        if best_dish and c["keywords"] and any(kw in best_dish["name"].lower() for kw in c["keywords"]):
            break

    if not best_dish:
        return {
            "reply": (
                f"I searched open restaurants in **{user['city']}** respecting your **{user['diet']}** diet "
                f"and allergen profile ({', '.join(user['allergens']) or 'none'}), but couldn't find an exact match under those constraints. "
                "Try relaxing the price or delivery time limit!"
            ),
            "tool_calls": tool_calls,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    cart = commerce.add_to_cart(user, best_dish["id"], 1)
    log_tool("add_to_cart", {"dish_id": best_dish["id"], "quantity": 1}, f"added {best_dish['name']}")

    prev = commerce.preview_order(user)
    log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
    _PENDING_CONFIRMATIONS[user["id"]] = prev

    warn_text = ""
    if prev["warnings"]:
        warn_text = "\n\n⚠️ " + " ".join(prev["warnings"])

    return {
        "reply": (
            f"I found **{best_dish['name']}** from **{best_rest['name']}** "
            f"(₹{best_dish['price']}, Spice {best_dish['spice_level']}/5, ETA **{cart['eta_minutes']} mins**) "
            f"and added it to your cart.\n\n"
            f"**Cart Total:** ₹{cart['total_amount']} (incl. ₹{cart['delivery_fee']} delivery){warn_text}\n\n"
            f"Reply **yes** to confirm and place your order!"
        ),
        "tool_calls": tool_calls,
        "cart": cart,
        "preview": prev,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
