# Twiggy Genie V2 — Deployment Log

- **Branch**: `upgrade/production-v2` (isolated from `main` at `447395c`)
- **Original Competition Deployment**: `https://twiggygenie-eta.vercel.app` (**UNTOUCHED**)
- **V2 Vercel Project**: Not yet created (requires separate Vercel CLI login & project creation; never deploys to original project).
- **Neon PostgreSQL**: Not yet connected (no `DATABASE_URL` configured in `J:\TwiggyGenie-v2\backend\.env`).
- **Docker Compose**: `docker-compose.yml` added for reproducible local Postgres 16 + FastAPI + Next.js stack.
