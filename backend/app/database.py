"""Centralized SQLAlchemy 2.x database configuration for Twiggy Genie V2.

Supports Neon/PostgreSQL via `DATABASE_URL` (psycopg 3 driver) with a safe
SQLite fallback for local development and automated tests. Never logs
connection strings or credentials.
"""

import os
from collections.abc import Generator
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import NullPool

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")


class Base(DeclarativeBase):
    """Declarative base for all V2 SQLAlchemy ORM models."""


def normalize_database_url(raw_url: str | None = None) -> str:
    """Normalize PostgreSQL URLs to use the psycopg 3 SQLAlchemy driver."""
    url = (raw_url if raw_url is not None else os.getenv("DATABASE_URL", "")).strip()
    if not url:
        default_sqlite = (
            "/tmp/twiggy_genie.db"
            if os.getenv("VERCEL")
            else str(BASE_DIR / "data" / "twiggy_genie.db")
        )
        return f"sqlite:///{default_sqlite}"
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def is_postgres_url(url: str) -> bool:
    return url.startswith("postgresql+") or url.startswith("postgresql://")


def create_db_engine(url: str | None = None) -> Engine:
    resolved = normalize_database_url(url)
    if is_postgres_url(resolved):
        # NullPool is safest in serverless environments (Neon pooler / Vercel)
        use_null_pool = bool(os.getenv("VERCEL") or os.getenv("DB_NULL_POOL"))
        kwargs: dict = {"pool_pre_ping": True, "future": True}
        if use_null_pool:
            kwargs["poolclass"] = NullPool
        else:
            kwargs.update({"pool_size": 5, "max_overflow": 5, "pool_recycle": 300})
        return create_engine(resolved, **kwargs)

    if resolved.startswith("sqlite:///") and ":memory:" not in resolved:
        Path(resolved.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        resolved,
        connect_args={"check_same_thread": False},
        future=True,
    )


engine: Engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency providing a scoped SQLAlchemy session with rollback on error."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
