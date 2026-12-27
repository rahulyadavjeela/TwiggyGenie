# TWIGGY GENIE — Deployment Guide

## Architecture
- **Frontend**: Next.js on **Vercel** (`frontend/` root directory).
- **Backend + MCP**: FastAPI + Streamable HTTP `/mcp` on **Render** (Docker via `render.yaml`) with a **1 GB persistent disk** mounted at `/var/data` so SQLite (`TWIGGY_DB_PATH=/var/data/twiggy_genie.db`) persists users, carts, orders, and the seeded 120 restaurants + 3,000 dishes.

## Environment Variables (Names Only)

### Backend (Render)
- `TWIGGY_DB_PATH` (`/var/data/twiggy_genie.db`)
- `TWIGGY_DATA_DIR` (`/app/data/raw/twiggy_genie_v1`)
- `CONFIRMATION_TTL_SECONDS` (`300`)
- `ALLOWED_ORIGINS` (`https://<your-vercel-domain>.vercel.app`)
- `GEMINI_API_KEY` (optional)
- `GROQ_API_KEY` (optional)

### Frontend (Vercel)
- `NEXT_PUBLIC_API_URL` (`https://<your-render-backend>.onrender.com`)

## Verification Commands
```bash
# 1. Health check
curl https://<backend-url>/health

# 2. Evaluation token
curl -X POST https://<backend-url>/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bangalore","budget":500}'

# 3. MCP Inspector
# Transport: Streamable HTTP
# URL: https://<backend-url>/mcp
# Header: Authorization: Bearer <token>
```
