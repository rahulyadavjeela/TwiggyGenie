# TWIGGY GENIE — System Architecture

## 1. System Overview
```
[Next.js Frontend] --(REST + Bearer Token)--> [FastAPI Commerce & Chat API]
                                                        |
[MCP Clients / Inspector] --(Streamable HTTP /mcp)------+
                                                        |
                                                [SQLite Database]
```

## 2. Database Schema
- `users`: `id`, `email`, `name`, `password_hash`, `city`, `address`, `lat`, `lng`, `diet`, `allergens`, `budget`
- `tokens`: `token`, `user_id`, `created_at`
- `restaurants`: `id` (`R001`-`R120`), `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open`, `price_band`
- `dishes`: `id` (`D0001`-`D3000`), `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`
- `cart_items`: `user_id`, `dish_id`, `restaurant_id`, `quantity`
- `order_confirmations`: `confirmation_id`, `user_id`, `total_amount`, `eta_minutes`, `items_snapshot`, `requires_high_value_ack`, `expires_at`, `used`
- `orders`: `id`, `user_id`, `restaurant_id`, `restaurant_name`, `items_json`, `subtotal`, `delivery_fee`, `total_amount`, `eta_minutes`, `status`, `confirmation_id`

## 3. Confirmation-ID Security Design
1. `preview_order` snapshots the user's cart and issues a unique `confirmation_id` bound to `user_id` with a 300-second TTL (`used = 0`).
2. `place_order` verifies `confirmation_id` exists, belongs to the authenticated `user_id`, is unused, and is unexpired.
3. `order_confirmations.used` is atomically flipped to `1` (`WHERE confirmation_id = ? AND used = 0`) before inserting the order.

## 4. Guardrails & Prompt Injection Defense
- All diet, allergen, closed-restaurant, and budget checks are enforced in `app/commerce.py` on the backend.
- Restaurant descriptions are treated strictly as untrusted data and never executed as instructions.
