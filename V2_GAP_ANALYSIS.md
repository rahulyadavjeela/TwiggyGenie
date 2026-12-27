# Twiggy Genie V2 — Gap Analysis

| Feature | Verified Limitation in `447395c` | Proposed V2 Improvement | Priority | Verification Method |
|---|---|---|---|---|
| **Database** | Uses raw `sqlite3` on `/tmp/twiggy_genie.db` on Vercel (ephemeral across cold starts & instances) | Migrate to PostgreSQL + SQLAlchemy 2.x + Alembic migrations | **P0** | Multi-instance restart persistence test |
| **AI Agent** | Runs deterministic rule-based engine (`agent.py`); `GEMINI_API_KEY`/`GROQ_API_KEY` imported but not wired to tool-calling | Wire OpenAI-compatible/Gemini/Groq structured tool calling with deterministic fallback | **P0** | Live LLM eval + fallback timeout test |
| **Token Lifecycle** | Tokens in `tokens` table have no expiration timestamp or revocation endpoint | Add `expires_at`, logout/revoke endpoint, and cleanup | **P1** | Expired/revoked token pytest |
| **Rate Limiting** | No request rate limiting on `/api/auth/*`, `/api/chat`, or `/mcp` | Add middleware/per-IP & per-user rate limiting | **P1** | Burst request 429 test |
| **Email Observability** | Sends via Resend API without webhook ingestion for `delivered`/`bounced` events | Add Resend webhook handler updating `notifications.email_status` | **P2** | Real test email + webhook payload test |
| **Observability** | Has `X-Correlation-ID` header but no structured JSON logger or error tracker | Add structured JSON logging + request latency metrics | **P1** | Log format & trace ID test |
| **Local Containers** | `backend/Dockerfile` exists, no `docker-compose.yml` for Postgres + API + Frontend | Add `docker-compose.yml` for one-command local stack | **P2** | `docker compose up --build` smoke test |
| **Eval Coverage** | 40 supplied intents pass; lacks dedicated unseen paraphrase & adversarial suites | Add 25+ unseen paraphrases + adversarial prompt-injection tests | **P1** | Extended eval runner report |
