# TWIGGY GENIE — AI-Powered Food Ordering via MCP

An AI-powered food ordering platform built for **India AI Open Round 2**, connecting AI assistants and a web chat interface to Twiggy's 120 restaurants and 3,000 dishes over the **Model Context Protocol (MCP)**.

## Live Production URLs
- **Web App (Frontend)**: https://twiggygenie-eta.vercel.app
- **Health Check**: https://twiggygenie-eta.vercel.app/health
- **Evaluation Token API**: https://twiggygenie-eta.vercel.app/api/eval/token
- **Public MCP Endpoint (Streamable HTTP)**: https://twiggygenie-eta.vercel.app/mcp
- **GitHub Repository**: https://github.com/rahulyadavjeela/TwiggyGenie

## Exact 8 MCP Tools
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order` (returns single-use, user-bound, expiring `confirmation_id`)
6. `place_order` (requires valid `confirmation_id`; validates cart snapshot & ₹2,000+ ack)
7. `track_order`
8. `cancel_order`

## PowerShell Example: Get Evaluation Token & Call MCP
```powershell
$token = (Invoke-RestMethod -Method Post `
  -Uri "https://twiggygenie-eta.vercel.app/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}').token

$headers = @{
  "Authorization" = "Bearer $token"
  "Content-Type"  = "application/json"
  "Accept"        = "application/json, text/event-stream"
}

Invoke-RestMethod -Method Post `
  -Uri "https://twiggygenie-eta.vercel.app/mcp" `
  -Headers $headers `
  -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'
```

*(Note: Opening `/mcp` directly in a browser without a Bearer token returns `{"error":"Missing or invalid Bearer token"}` — this is expected security behavior.)*

## Local Setup

### Backend (FastAPI + MCP)
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend (Next.js)
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

## Demo Logins (Seeded)
- `veg@twiggy.ai` / `demo123` (Bengaluru, Veg, Peanut allergy)
- `jain@twiggy.ai` / `demo123` (Mumbai, Jain)
- `nonveg@twiggy.ai` / `demo123` (Hyderabad, Non-Veg, Shellfish allergy)

## Environment Variables
See [.env.example](.env.example) and [frontend/.env.local.example](frontend/.env.local.example). No real secrets are committed.

## Actual Verification & Evaluation Results
- **Live Remote Verification (`python backend/verify_remote.py`)**:
  - Frontend `/`: HTTP **200**
  - Health `/health`: HTTP **200** (`120` restaurants, `3000` dishes)
  - Evaluation Token `/api/eval/token`: HTTP **200**
  - MCP `initialize` & `tools/list`: HTTP **200** (exact **8** tools)
  - Guardrails verified live: non-veg trap `D0002` rejected, invalid & reused `confirmation_id` rejected, valid order placed (`ORD-2923A1F0`), tracked, and cancelled.
- **Backend & MCP pytest (`backend/tests/`)**: **12/12 passed** (`4.68s`).
- **Frontend TypeScript (`npx tsc --noEmit`) & Build (`npm run build`)**: **Passed**.
- **40-Intent Evaluation (`backend/evaluation_results.json`)**:
  - Task success rate: **40/40 (100.0%)**
  - Constraint violations: **0**
  - Average tool calls: **5.22**
  - Average latency: **26.05 ms**
  - Estimated API cost: **$0.0000** (`rule-based-fallback` mode)

## Known Limitations
- **Database on Vercel Hobby**: Uses `/tmp/twiggy_genie.db` (`storage: ephemeral-tmp-sqlite`). All 120 restaurants and 3,000 dishes auto-seed on cold start, but newly created users/orders can reset across cold starts. See [render.yaml](render.yaml) for persistent-disk deployment.
- **Agent Mode**: Runs in deterministic `rule-based-fallback` mode unless `GEMINI_API_KEY` or `GROQ_API_KEY` is configured on the server.

## AI Usage Log
- Built with AI coding assistance for scaffolding, backend/MCP/frontend implementation, automated tests, and documentation.
- Key bugs caught and fixed through testing: `mcp` 2.x `MCPServer` API rename, Starlette `/mcp` mount 307/404 redirect, Vercel MCP `421 Invalid Host header` (fixed with `stateless_http=True`, `json_response=True`, and `enable_dns_rebinding_protection=False`), `eggetarian` diet normalization, and negated allergen phrase scrubbing (`"no peanuts"`).

## Contact
- **Builder**: Jeela Rahul
- **Email**: jeelarahul0@gmail.com
- **Phone**: 9381963840
