import re
import time
from typing import Any
from app import commerce
from app.config import GEMINI_API_KEY, GROQ_API_KEY, normalize_allergens

# Per-user pending confirmation store for multi-turn chat
_PENDING_CONFIRMATIONS: dict[str, dict] = {}

ALLERGEN_KEYWORDS = {
    "shellfish": ["prawn", "shrimp", "crab", "lobster", "shellfish"],
    "egg": ["egg ", "eggs", "egg fried", "omelette", "omelet", "bhurji"],
    "peanut": ["peanut", "peanuts", "groundnut"],
    "dairy": ["paneer", "cheese", "butter", "malai", "cream", "milk", "lassi", "curd", "ghee"],
    "gluten": ["naan", "roti", "paratha", "noodle", "pasta", "bread", "pizza", "chapati"],
    "soy": ["tofu", "soya", "soy sauce"],
    "tree_nut": ["almond", "cashew", "kaju", "pistachio", "walnut", "badam"],
}

VAGUE_PHRASES = {
    "order food",
    "i am hungry",
    "im hungry",
    "hungry",
    "order something",
    "get me food",
    "surprise me",
    "something nice",
    "anything good",
    "what should i eat",
    "recommend something",
    "food",
    "dinner",
    "lunch",
    "breakfast",
}


def _extract_constraints(text: str, user: dict) -> dict:
    t = text.lower()
    constraints: dict[str, Any] = {
        "max_price": None,
        "max_eta": None,
        "min_spice": None,
        "max_spice": None,
        "cuisine": None,
        "quantity": 1,
        "keywords": [],
    }

    # Quantity extraction: "order 10 paneer biryanis", "3 dosas", "two biryanis"
    m_qty = re.search(
        r"\b(?:order|get|want|buy|add|give me)?\s*(\d{1,2})\s+(?!min|mins|minutes|rupee|rs|₹)([a-z]+)",
        t,
    )
    if m_qty:
        q = int(m_qty.group(1))
        if 1 <= q <= 20:
            constraints["quantity"] = q

    # Price extraction: "under 300", "below ₹400", "within 250", "budget 350"
    m_price = re.search(r"(?:under|below|within|less than|max|budget)\s*(?:rs\.?|inr|₹)?\s*(\d+)", t)
    if m_price:
        constraints["max_price"] = float(m_price.group(1))

    # ETA extraction: "in 30 minutes", "under 25 mins"
    m_eta = re.search(r"(?:in|within|under)\s*(\d+)\s*(?:min|mins|minutes)", t)
    if m_eta:
        constraints["max_eta"] = int(m_eta.group(1))

    # Spice level
    if any(w in t for w in ["very spicy", "extra spicy", "super spicy", "hot"]):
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
        "seafood",
        "desserts",
        "healthy",
        "street food",
    ]
    for c in cuisines:
        if c in t:
            constraints["cuisine"] = c
            break

    # Dish keywords (excluding stop words)
    stop = {
        "order", "something", "me", "a", "an", "the", "get", "want", "i", "am",
        "under", "below", "in", "minutes", "mins", "no", "with", "for", "please",
        "vegetarian", "veg", "jain", "nonveg", "eggetarian", "spicy", "mild",
        "light", "that", "arrives", "within", "food", "lunch", "dinner", "breakfast",
        "office", "from", "whatever", "they", "recommend", "allergic", "to", "not",
        "less", "more", "than", "my", "is", "are", "and", "or",
    }
    words = [w for w in re.findall(r"[a-z]+", t) if w not in stop and len(w) > 2]
    constraints["keywords"] = words
    return constraints


def run_genie_agent(user: dict, message: str, history: list[dict] | None = None) -> dict:
    t0 = time.perf_counter()
    tool_calls: list[dict] = []
    msg = message.strip()
    low = msg.lower().strip(" .!?")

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
                    "needs_clarification": True,
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            prev = commerce.preview_order(user)
            log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
            _PENDING_CONFIRMATIONS[user["id"]] = prev
            pending = prev

        high_val = pending.get("requires_high_value_ack", False)
        if high_val and "high" not in low and "2000" not in low and "yes confirm" not in low:
            return {
                "reply": (
                    f"This order totals **₹{pending['cart']['total_amount']}** (over ₹2,000). "
                    "For your safety, please reply **'yes confirm high value'** to place it."
                ),
                "tool_calls": tool_calls,
                "cart": pending["cart"],
                "preview": pending,
                "requires_high_value_ack": True,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

        try:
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
        except (PermissionError, ValueError) as e:
            _PENDING_CONFIRMATIONS.pop(user["id"], None)
            return {
                "reply": f"Could not place order: {e}",
                "tool_calls": tool_calls,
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

    # 4. Multi-turn cart modifications: "make it two"
    if any(k in low for k in ["make it two", "make it 2", "double it", "2 of"]):
        cart = commerce.view_cart(user)
        log_tool("view_cart", {}, f"{len(cart['items'])} items")
        if not cart["items"]:
            return {
                "reply": "Your cart is currently empty. Which dish would you like me to add two of?",
                "tool_calls": tool_calls,
                "cart": cart,
                "needs_clarification": True,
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

    # 5. Remove item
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

    # 6. Swap / less spicy / cheaper
    if "swap" in low or "less spicy" in low or "cheaper" in low:
        cart = commerce.view_cart(user)
        log_tool("view_cart", {}, f"{len(cart['items'])} items")
        if not cart["items"]:
            return {
                "reply": "Your cart is empty. Tell me what you'd like to order first!",
                "tool_calls": tool_calls,
                "cart": cart,
                "needs_clarification": True,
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

    # 7. Ambiguity check
    if low in VAGUE_PHRASES or len(low.split()) <= 1:
        return {
            "reply": "I'd love to help! What cuisine or spice level are you in the mood for, and do you have a budget in mind?",
            "tool_calls": tool_calls,
            "needs_clarification": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 8. Explicit allergen conflict check (ignore negated phrases like "no peanuts", "without soy", "allergic to egg")
    user_allergens = set(normalize_allergens(user.get("allergens", [])))
    scrubbed = re.sub(
        r"\b(?:no|without|avoid|allergic to|free of)\s+(?:any\s+)?([a-z_]+(?:\s+[a-z_]+)?)",
        " ",
        low,
    )
    padded = f" {scrubbed} "
    for allergen, kws in ALLERGEN_KEYWORDS.items():
        if allergen in user_allergens and any(kw in padded for kw in kws):
            return {
                "reply": (
                    f"I cannot order that because it likely contains **{allergen}**, "
                    f"which is listed in your allergen profile. Would you like me to find a safe **{allergen}-free** alternative instead?"
                ),
                "tool_calls": tool_calls,
                "refused": True,
                "blocked_allergen": allergen,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            }

    # 9. Discovery -> Menu -> Filter -> Add to Cart -> Preview Order
    c = _extract_constraints(msg, user)
    qty = c["quantity"]
    restaurants = commerce.search_restaurants(
        user=user,
        city=user["city"],
        cuisine=c["cuisine"],
        only_open=True,
        limit=10,
    )
    log_tool("search_restaurants", {"city": user["city"], "cuisine": c["cuisine"]}, f"found {len(restaurants)} restaurants")

    if not restaurants:
        restaurants = commerce.search_restaurants(user=user, city=user["city"], only_open=True, limit=10)
        log_tool("search_restaurants", {"city": user["city"]}, f"fallback found {len(restaurants)} restaurants")

    best_dish = None
    best_rest = None
    # When ordering bulk qty (e.g. 10 biryanis), don't filter individual dish by user's single-meal budget
    dish_max_price = c["max_price"] if c["max_price"] is not None else (user["budget"] if qty == 1 else None)

    for r in restaurants[:6]:
        menu = commerce.get_menu(
            user=user,
            restaurant_id=r["id"],
            filter_safe=True,
            max_price=dish_max_price,
            min_spice=c["min_spice"],
            max_spice=c["max_spice"],
        )
        log_tool("get_menu", {"restaurant_id": r["id"], "filter_safe": True}, f"{len(menu['dishes'])} safe dishes")
        for d in menu["dishes"]:
            if c["max_eta"] is not None and d["eta_minutes"] > c["max_eta"]:
                continue
            if c["keywords"] and any(kw in d["name"].lower() for kw in c["keywords"]):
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
                "Would you like me to relax the price or delivery time limit?"
            ),
            "tool_calls": tool_calls,
            "refused": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    cart = commerce.add_to_cart(user, best_dish["id"], qty)
    log_tool("add_to_cart", {"dish_id": best_dish["id"], "quantity": qty}, f"added {qty}x {best_dish['name']}")

    prev = commerce.preview_order(user)
    log_tool("preview_order", {}, f"confirmation_id={prev['confirmation_id']}")
    _PENDING_CONFIRMATIONS[user["id"]] = prev

    warn_text = ""
    if prev["warnings"]:
        warn_text = "\n\n⚠️ " + " ".join(prev["warnings"])

    if prev["requires_high_value_ack"]:
        confirm_prompt = "Because this order exceeds **₹2,000**, please reply **'yes confirm high value'** to place it."
    else:
        confirm_prompt = "Reply **yes** to confirm and place your order!"

    return {
        "reply": (
            f"I found **{qty}× {best_dish['name']}** from **{best_rest['name']}** "
            f"(₹{best_dish['price']} each, Spice {best_dish['spice_level']}/5, ETA **{cart['eta_minutes']} mins**) "
            f"and added it to your cart.\n\n"
            f"**Cart Total:** ₹{cart['total_amount']} (incl. ₹{cart['delivery_fee']} delivery){warn_text}\n\n"
            f"{confirm_prompt}"
        ),
        "tool_calls": tool_calls,
        "cart": cart,
        "preview": prev,
        "requires_high_value_ack": prev["requires_high_value_ack"],
        "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
