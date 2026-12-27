# Twiggy Genie V2 — Phase 1 Database Foundation

## Architecture
- **ORM**: SQLAlchemy 2.x (`backend/app/database.py`, `backend/app/db_models.py`)
- **Driver**: `psycopg[binary]>=3.2.0` (psycopg 3)
- **Migrations**: Alembic (`backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_initial_schema.py`)
- **URL Normalization**: `normalize_database_url()` converts `postgres://` and `postgresql://` → `postgresql+psycopg://` safely without logging credentials.
- **Connection Pooling**: `NullPool` when `VERCEL` or `DB_NULL_POOL` is set (serverless/Neon pooler safe); `pool_size=5, max_overflow=5, pool_recycle=300, pool_pre_ping=True` otherwise.

## ORM Entities (`backend/app/db_models.py`)
- `User`, `Token`, `Restaurant`, `Dish`, `CartItem` (`uq_cart_user_dish`), `OrderConfirmation`, `Order` (unique `confirmation_id`), `Notification` (`uq_notif_order_event`).

## Neon PostgreSQL Setup
1. Set `DATABASE_URL` in your environment (never commit it):
   ```powershell
   $env:DATABASE_URL="postgresql://USER:PASSWORD@HOST/DB?sslmode=require"
   ```
2. Run migrations from `J:\TwiggyGenie-v2\backend`:
   ```powershell
   python -m alembic upgrade head
   ```

## Rollback Strategy
- `python -m alembic downgrade base` cleanly drops the V2 schema.
- Existing `backend/app/db.py` remains intact for 100% backwards compatibility until Phase 1 route cutover is verified against a live Neon PostgreSQL instance.
