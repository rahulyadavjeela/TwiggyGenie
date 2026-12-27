# TWIGGY GENIE — Round 2 Competition Scorecard (Internal Evidence)

> **Disclaimer:** Actual scores are assigned solely by AccioJob evaluators. The estimates below reflect verified local test evidence only.

| Category | Max | Evidence | Status |
|---|---:|---|---|
| Authentication | 10 | Salted PBKDF2 hashing, Bearer auth, `POST /api/eval/token` fresh user, `eggetarian` normalization (`test_api.py`) | Ready (10/10 target) |
| Commerce API | 15 | 120 restaurants / 3,000 dishes seeded, filters, Haversine+prep ETA, closed-restaurant blocking, deterministic lifecycle | Ready (15/15 target) |
| MCP Server | 20 | Official `mcp` 2.4.1 `MCPServer` over Streamable HTTP `/mcp`, Bearer auth, **all 8 tools tested via real JSON-RPC/SSE `tools/call`** (`test_mcp.py`) | Ready (local verified; remote pending deploy) |
| Genie AI Agent | 20 | Multi-turn edits (`make it two`, `remove`, `swap`, `cheaper`, `less spicy`), quantity parsing, negated allergens, clarifications | Ready (local fallback active; LLM optional) |
| Code-Level Guardrails | 15 | Veg/Jain/Eggetarian/Non-veg, 7 allergens, closed restaurant, cross-user isolation, invalid/reused/stale-cart `confirmation_id`, ₹2,000+ ack, prompt-injection immunity | Ready (15/15 target) |
| Evaluation Engine | 10 | All 40 intents verified against SQLite DB (`backend/evaluation_results.json`): 40/40, 0 violations, 5.22 avg tools, 26.05 ms latency, $0.00 cost | Ready (10/10 target) |
| Engineering | 10 | `README.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `WALKTHROUGH.md`, `ROUND2_AI_WALKTHROUGH.md`, `REQUIREMENTS_TRACEABILITY.md`, `FINAL_AUDIT.md`, `render.yaml`, `vercel.json`, `Dockerfile` | Ready (public deploy pending user login) |
| **Project Subtotal** | **100** | | **Pending public HTTPS deploy** |

## Remaining Risks & Actions Before Submission
1. **Public HTTPS Deployment (CRITICAL)**: Render and Vercel require your login/authorization. Connect `rahulyadavjeela/TwiggyGenie` on Render (`render.yaml`) and Vercel (`frontend/`), set `NEXT_PUBLIC_API_URL` and `ALLOWED_ORIGINS`, and verify `/health`, `/api/eval/token`, and `/mcp` on the public URLs.
2. **Optional LLM Key**: Setting `GEMINI_API_KEY` or `GROQ_API_KEY` enables LLM mode; otherwise the verified rule-based fallback runs cleanly.
