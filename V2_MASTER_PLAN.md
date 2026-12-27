# Twiggy Genie V2 — Master Implementation Plan

- **Workspace**: `J:\TwiggyGenie-v2`
- **Branch**: `upgrade/production-v2`
- **Baseline Commit**: `447395c` (isolated from `J:\TwiggyGenie` `main`)

## Phase Roadmap & Dependencies

| Phase | Scope | Dependencies | Acceptance Criteria |
|---|---|---|---|
| **Phase 0 (Done)** | Isolated worktree + architecture audit + V2 docs | None | Worktree at `447395c`; 4 V2 docs created; original repo untouched |
| **Phase 1** | PostgreSQL + SQLAlchemy ORM + Alembic migrations + idempotent seeding | Phase 0 | Users, tokens, carts, confirmations, orders, notifications persist across restarts & replicas; 120 restaurants + 3,000 dishes seeded once |
| **Phase 2** | Configurable LLM provider (OpenAI-compatible / Gemini / Groq) with structured tool calling + deterministic fallback | Phase 1 | Multi-turn natural-language ordering works with real LLM; falls back cleanly on timeout/missing key; zero guardrail bypasses |
| **Phase 3** | Auth & security hardening (token expiration, revocation, rate limiting, audit logging, server-enforced checkout) | Phase 1 | Expired/revoked tokens rejected; rate limits active; full audit trail for orders & guardrails |
| **Phase 4** | Email & notification delivery (Resend webhook tracking: accepted/delivered/bounced/failed) | Phase 1 | Real test email verified end-to-end; zero duplicate sends |
| **Phase 5** | Docker Compose, GitHub Actions CI, structured JSON logging & observability | Phases 1–4 | `docker compose up` starts Postgres + API + Frontend cleanly; CI passes all tests |
| **Phase 6** | Frontend UX polish, accessibility, error boundaries, and E2E tests | Phases 2–4 | Zero console errors; full browse → auth → cart → confirm → track → cancel journey verified |

## Risks & Rollback Strategy
- **Data loss during SQLite → PostgreSQL migration**: Keep SQLite read/fallback path behind `DATABASE_URL`; test Alembic migrations on an isolated dev database first.
- **LLM hallucination / latency / cost**: Keep all commerce mutations & guardrails inside backend services; enforce strict timeouts and deterministic fallback.
- **Rollback**: Original submission stays frozen on `J:\TwiggyGenie` (`main` at `447395c`) and live on `https://twiggygenie-eta.vercel.app`.
