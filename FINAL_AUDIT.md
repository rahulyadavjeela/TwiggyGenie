# TWIGGY GENIE — Final Competition Audit

## 1. Initial Audit Findings
1. **Cart modification after preview**: `place_order` previously accepted a `confirmation_id` even if the user's cart was modified after `preview_order`.
2. **MCP Streamable HTTP routing**: Mounting `create_authenticated_mcp_app()` at `/mcp` caused Starlette's mount prefix stripping + 307 redirect, returning 404 on `POST /mcp`.
3. **Multi-turn agent commands**: `"Swap paneer for something less spicy"` and `"Make it cheaper"` needed explicit handlers in `agent.py`.
4. **Evaluation coverage**: `eval_intents.py` previously ran 30 intents without saving `backend/evaluation_results.json`.
5. **Automated MCP client tests**: `tests/test_mcp.py` was missing.

## 2. Changes Made
- `backend/app/commerce.py`: Added cart-snapshot equality check in `place_order` so any cart modification after `preview_order` is rejected.
- `backend/app/main.py`: Mounted `create_authenticated_mcp_app()` at `/` so `POST /mcp` routes directly to `MCPServer.streamable_http_app()` without 307 redirects.
- `backend/app/agent.py`: Added multi-turn `"swap"`, `"less spicy"`, and `"cheaper"` handlers.
- `backend/tests/conftest.py` & `backend/tests/test_mcp.py`: Added session-scoped `TestClient` fixture and real Streamable HTTP MCP client tests (`initialize`, `tools/list`, `tools/call`).
- `backend/tests/test_api.py`: Added `test_modified_cart_after_preview_rejected` and `test_high_value_order_requires_explicit_ack`.
- `backend/eval_intents.py`: Updated to run all 40 intents and write `backend/evaluation_results.json`.
- `start_twiggy.ps1` & `stop_twiggy.ps1`: Added Windows local deployment scripts.

## 3. Verification Status
- **Backend & MCP pytest (`tests/`)**: **10/10 passed**.
- **Frontend TypeScript & Build**: `npx tsc --noEmit` and `npm run build` passed.
- **40-Intent Evaluation**: Executed all 40 intents and saved to `backend/evaluation_results.json`.

## 4. Remaining Limitations
- Public HTTPS deployment requires hosting on a cloud provider (e.g., Render/Railway/Fly.io for backend + Vercel for frontend).
- Rule-based agent mode is active by default; Gemini/Groq LLM mode activates only when `GEMINI_API_KEY` or `GROQ_API_KEY` is configured.
