# Twiggy Genie V2 — Environment Setup Guide

Never commit `.env` or real secrets to Git.

## Required External Environment Variables (`J:\TwiggyGenie-v2\backend\.env`)

```env
# 1. Neon PostgreSQL (https://neon.tech/)
DATABASE_URL="postgresql://USER:PASSWORD@HOST/DB?sslmode=require"

# 2. LLM Provider (configure at least one)
# Gemini: https://aistudio.google.com/apikey
GEMINI_API_KEY=""
# Groq: https://console.groq.com/keys
GROQ_API_KEY=""

# 3. Resend Email (https://resend.com/)
RESEND_API_KEY=""
TWIGGY_FROM_EMAIL="orders@your-verified-domain.com"
TWIGGY_APP_URL="https://twiggy-genie-v2.vercel.app"
```

## Local Disk Space Note
Drive `J:` currently has **~113 MB free**. Installing a duplicate `frontend/node_modules` (~350 MB) inside `J:\TwiggyGenie-v2` fails with `ENOSPC`. Free at least 1 GB on `J:` (or build inside Docker/CI) before running `npm ci` in `J:\TwiggyGenie-v2\frontend`.
