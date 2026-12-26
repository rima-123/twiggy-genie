from __future__ import annotations

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.models import Base

# DATABASE_URL (Postgres etc.) takes priority -- required on serverless hosts
# like Vercel, where the filesystem is ephemeral per invocation and a SQLite
# file would not persist between requests. Falls back to a local SQLite file
# (or :memory: for tests/eval) for ordinary local development.
DATABASE_URL = os.environ.get("DATABASE_URL")
DB_PATH = os.environ.get("TWIGGY_DB_PATH", "./twiggy.db")

from sqlalchemy.pool import StaticPool

if DATABASE_URL:
    # Pin the scheme to "postgresql+psycopg://" (psycopg v3) no matter what
    # scheme the connection string itself uses -- Neon/Supabase/Vercel
    # Postgres dashboards hand out a few different spellings ("postgres://",
    # "postgresql://", occasionally "postgresql+psycopg2://"), and
    # SQLAlchemy's bare "postgresql://" defaults to the psycopg2 driver,
    # which this project does not install (see requirements.txt for why:
    # psycopg2-binary has a history of failing to import on serverless
    # Lambda-based runtimes like Vercel's). Forcing the dialect+driver here
    # means the actual package installed (psycopg) is always the one used,
    # regardless of what the pasted connection string says.
    import re
    url = re.sub(r"^postgres(ql)?(\+\w+)?://", "postgresql+psycopg://", DATABASE_URL, count=1)
    engine = create_engine(url, pool_pre_ping=True)
else:
    ENGINE_URL = f"sqlite:///{DB_PATH}" if DB_PATH != ":memory:" else "sqlite:///:memory:"
    # check_same_thread=False: FastAPI/MCP both run handlers in worker threads;
    # StaticPool keeps a single shared connection alive for ":memory:" DBs (used
    # by tests and the eval harness) so every session sees the same data instead
    # of each new connection getting a fresh empty in-memory database.
    _engine_kwargs = {"connect_args": {"check_same_thread": False}}
    if DB_PATH == ":memory:":
        _engine_kwargs["poolclass"] = StaticPool
    engine = create_engine(ENGINE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db():
    Base.metadata.create_all(engine)


@contextmanager
def get_session():
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
