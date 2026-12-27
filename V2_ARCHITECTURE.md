# Twiggy Genie V2 — Architecture

## Existing Baseline Architecture (`447395c`)
```
User → Next.js Frontend (frontend/app/page.tsx)
     → FastAPI (backend/app/main.py)
        ├── /api/auth/*, /api/eval/token, /api/profile (auth.py)
        ├── /api/restaurants*, /api/cart*, /api/orders*, /api/notifications* (routes_commerce.py)
        ├── /api/chat (routes_chat.py → agent.py rule-based engine)
        └── /mcp (mcp_server.py → MCPServer Streamable HTTP, 8 tools, ContextVar auth)
     → SQLite (db.py — /tmp/twiggy_genie.db on Vercel, ephemeral)
```

## Proposed V2 Target Architecture
```
User / MCP Client
  → Next.js (TypeScript, Tailwind) / Streamable HTTP /mcp
  → FastAPI Gateway (CORS, X-Correlation-ID, Rate Limiting, Structured JSON Logs)
  → Auth Service (PBKDF2-HMAC-SHA256, expiring/revocable bearer tokens, RBAC/ownership)
  → Agent Orchestrator (Configurable LLM tool-calling + deterministic rule-based fallback)
  → Commerce & Guardrail Services (diet, 7 allergens, closed-restaurant, budget, ₹2k ack, atomic confirmation_id)
  → Notification Service (Resend HTML+text + webhook status tracking + in-app notifications)
  → PostgreSQL (SQLAlchemy 2.x + Alembic migrations, connection pooling)
```

## Key Security Boundaries
- **Frontend is untrusted**: All pricing, dietary, allergen, budget, and confirmation checks happen server-side.
- **LLM is untrusted**: LLM outputs can only invoke the 8 typed tools; restaurant/menu descriptions are untrusted data.
- **Confirmation boundary**: `place_order` requires an unexpired, unused, user-bound `confirmation_id` whose cart snapshot matches the live cart, consumed via an atomic conditional update.
- **Secrets**: Loaded exclusively from environment variables; never logged or committed.
