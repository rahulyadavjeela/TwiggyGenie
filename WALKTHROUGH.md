# TWIGGY GENIE — 5-Minute Walkthrough

1. **Open Genie**: Launch `http://localhost:3000` (or your deployed Vercel URL) and select the `Aarav (Veg • No Peanut)` demo profile.
2. **Natural-Language Request**: Send: `"Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian"`.
3. **Restaurant & Menu Search**: Inspect the **Tool-Call Activity Log** showing `search_restaurants()`, `get_menu(filter_safe=True)`, `add_to_cart()`, and `preview_order()`.
4. **Multi-Turn Cart Edits**: Send `"Make it two"` or `"Make it cheaper"` and watch the **Live Cart** update.
5. **Order Preview & Explicit Confirmation**: Note that Genie refuses to place the order until you explicitly reply `"yes"` or click **Confirm & Place Order**.
6. **Place & Track Order**: Reply `"yes"` and switch to the **Orders** tab to watch live progression (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
7. **Guardrails**: Switch to `Discover & Menus` and verify that non-veg or allergen-containing dishes show **Blocked by Guardrail**.
