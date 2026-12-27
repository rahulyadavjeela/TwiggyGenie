# TWIGGY GENIE — Your AI Food Ordering Assistant

An AI-powered food ordering MVP built for **India AI Open Round 2**, integrating:
1. **Twiggy Commerce API** (FastAPI + SQLite, 120 restaurants & 3,000 dishes).
2. **Twiggy MCP Server** (`/mcp` over Streamable HTTP using the official Python MCP SDK).
3. **Genie AI Web Application** (Next.js + TypeScript + Tailwind CSS).

## Features
- Natural-language food ordering with multi-turn cart edits (`Make it two`, `Remove ...`, `Show my order status`).
- Strict backend guardrails: dietary restrictions (`veg`, `jain`, `egg`, `nonveg`), allergen blocking, closed-restaurant rejection, budget warnings, and ₹2,000+ high-value confirmation.
- Short-lived, single-use, user-owned `confirmation_id` enforcement before `place_order`.
- Live order lifecycle progression: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`.

## Installation & Running Locally

### 1. Backend (FastAPI + MCP)

Open a terminal:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Backend runs at: `http://localhost:8000`

### 2. Frontend (Next.js)

Open a second terminal:

```bash
cd frontend
npm install
```

Copy `.env.local.example` to `.env.local` and configure the backend API URL.

Then run:

```bash
npm run dev
```

Frontend runs at: `http://localhost:3000`

## Environment Variables

See `.env.example` and `frontend/.env.local.example` for configuration.

## Evaluation Token Endpoint

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'
```

## Connecting to MCP Inspector

- Transport: **Streamable HTTP**
- URL: `http://localhost:8000/mcp` (or your deployed HTTPS backend URL followed by `/mcp`)
- Header: `Authorization: Bearer <token>`

Available tools:
- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `preview_order`
- `place_order`
- `track_order`
- `cancel_order`

## Demo Logins

- `veg@twiggy.ai` / `demo123`
- `jain@twiggy.ai` / `demo123`
- `nonveg@twiggy.ai` / `demo123`

Use the evaluation token endpoint to generate a fresh authenticated MCP token. The demo tokens listed here must only be used if they are actually configured and verified in the application.

## Actual Test & Evaluation Results

- Backend & MCP pytest (`tests/`): **12/12 passed** in `1.71s`.
- Frontend TypeScript (`npx tsc --noEmit`) & Production Build (`npm run build`): **Passed**.
- 40-intent evaluation (`eval_intents.py`, saved in `backend/evaluation_results.json`):
  - Task success rate: **40/40 (100.0%)**
  - Constraint violations: **0**
  - Average tool calls: **5.22**
  - Average latency: **26.05 ms**
  - Estimated API cost: **$0.0000** (rule-based local fallback mode)

## AI Usage Log
- Built autonomously with AI coding assistance (architecture design, FastAPI/MCP server, Next.js UI, automated tests, and documentation).
- Every bug caught by automated testing (`mcp` 2.x `MCPServer` rename, `/mcp` mount 307/404 routing, `eggetarian` diet normalization, negated allergen parsing `"no peanuts"`, cart-modified-after-preview enforcement) was fixed in source code and verified with real test runs.

*Results reflect local testing and do not guarantee hidden evaluation performance.*
