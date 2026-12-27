# Twiggy Genie V2 — Phase Tracker

| Phase | Status | Required Tests | Completion Criteria | Blockers |
|---|---|---|---|---|
| **Phase 0: Safe Worktree & Audit** | **DONE** | Worktree branch & SHA check; original `git status` check | `J:\TwiggyGenie-v2` on `upgrade/production-v2` at `447395c`; 4 docs created | None |
| **Phase 1: PostgreSQL + Alembic Foundation** | **PARTIAL** | 15/15 pytest passed; Alembic roundtrip verified on SQLite | SQLAlchemy 2.x models, psycopg 3, Alembic migration & docs created | Live Neon `DATABASE_URL` test & route cutover pending |
| **Phase 2: Live LLM Agent** | **PENDING** | Tool-calling unit tests, fallback test, 40-intent + paraphrase eval | Real LLM orders safely with 0 guardrail violations | Approved review of Phase 1 |
| **Phase 3: Auth & Security Hardening** | **PENDING** | Expired/revoked token, rate limit, cross-user isolation | All security tests pass | Phase 1 |
| **Phase 4: Email Webhooks** | **PENDING** | Mocked + real Resend delivery & dedup tests | Verified inbox delivery + webhook status | Verified Resend domain & key |
| **Phase 5: Docker & CI/CD** | **PENDING** | `docker compose` smoke test, GitHub Actions green | Reproducible full-stack container startup | Phases 1–4 |
| **Phase 6: Frontend UX & E2E** | **PENDING** | `tsc`, `next build`, Playwright E2E journey | Complete customer journey passing end-to-end | Phases 2–4 |
