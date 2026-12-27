# TWIGGY GENIE — 5-Minute AI Walkthrough Script & Interview Prep

## Timed Demo Script
- **0:00–0:30 — Problem & Architecture**: Twiggy Genie exposes a FastAPI commerce backend (`120` restaurants, `3,000` dishes), an authenticated Streamable HTTP MCP server at `/mcp` (8 exact tools), and a Next.js Genie web app.
- **0:30–1:30 — Natural-Language Discovery**: Select `Aarav (Veg • No Peanut)` and send `"Order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian"`. Point to the live Tool-Call Activity Log (`search_restaurants → get_menu → add_to_cart → preview_order`).
- **1:30–2:30 — Multi-Turn Edits & Guardrails**: Send `"Make it two"` or `"Make it cheaper"`. Show `Discover & Menus` where non-veg or allergen dishes display **Blocked by Guardrail**.
- **2:30–3:30 — Cart Preview & Confirmation Security**: Show that no order is placed until you explicitly reply `"yes"` or click **Confirm & Place Order**. Mention that `preview_order` creates a single-use, user-bound, expiring `confirmation_id` and `place_order` rejects modified carts.
- **3:30–4:30 — MCP Tools & Order Tracking**: Show `/mcp` in `test_mcp.py` (or MCP Inspector with Bearer token). Switch to the **Orders** tab to show live progression (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
- **4:30–5:00 — Evaluation & Honest Trade-offs**: Show `backend/evaluation_results.json` (`40/40` intents, `0` violations, `5.22` avg tools, `26.05 ms` latency, `$0.00` local fallback mode).

## Key Walkthrough Q&A
- **Why does `confirmation_id` live in backend code instead of the prompt?** Prompts can be hallucinated or injected; storing a single-use, expiring, user-bound `confirmation_id` with a cart snapshot in SQLite guarantees no accidental, forged, or stale-cart orders can ever execute.
- **How are allergens and diets enforced?** Inside `commerce.py:add_to_cart()` — every dish is validated against the authenticated user's normalized diet (`veg`, `jain`, `eggetarian`, `nonveg`) and allergen list before insertion.
- **What happens if the LLM key is unavailable?** The agent cleanly falls back to a deterministic rule-based intent parser with full constraint extraction and multi-turn cart editing, using the exact same backend commerce functions.
- **How did real testing catch bugs?**
  1. `test_mcp.py` caught a Starlette `/mcp` mount 307/404 redirect and fixed it by mounting the authenticated MCP app at `/`.
  2. Code audit caught that `"eggetarian"` wasn't normalized in `is_diet_compatible()` (previously only checked `"egg"`).
  3. `test_chat_multi_turn_flow` caught that `"no peanuts"` triggered the allergen refusal check; fixed by scrubbing negated phrases before keyword matching.
