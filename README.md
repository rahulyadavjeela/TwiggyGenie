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
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

## Environment Variables
See `.env.example` and `frontend/.env.local.example`.

## Evaluation Token Endpoint
```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'
```

## Connecting to MCP Inspector
- Transport: **Streamable HTTP**
- URL: `http://localhost:8000/mcp` (or `https://<your-deployed-domain>/mcp`)
- Header: `Authorization: Bearer <token>`
- Tools exposed: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## Demo Logins
- `veg@twiggy.ai` / `demo123` (Token: `demo-token-veg`)
- `jain@twiggy.ai` / `demo123` (Token: `demo-token-jain`)
- `nonveg@twiggy.ai` / `demo123` (Token: `demo-token-nonveg`)

## Actual Test & Evaluation Results
- **Backend pytest (`tests/test_api.py`)**: 6/6 passed.
- **30-Intent Evaluation (`eval_intents.py`)**:
  - Task Success Rate: **30/30 (100.0%)**
  - Constraint Violations: **0**
  - Average Tool Calls: **5.93**
  - Average Latency: **66.81 ms**
  - Estimated API Cost: **$0.0000** (rule-based agent mode)
