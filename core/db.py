from __future__ import annotations

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from core.models import Base

DB_PATH = os.environ.get("TWIGGY_DB_PATH", "./twiggy.db")
ENGINE_URL = f"sqlite:///{DB_PATH}" if DB_PATH != ":memory:" else "sqlite:///:memory:"

# check_same_thread=False: FastAPI/MCP both run handlers in worker threads;
# StaticPool keeps a single shared connection alive for ":memory:" DBs (used
# by tests and the eval harness) so every session sees the same data instead
# of each new connection getting a fresh empty in-memory database.
from sqlalchemy.pool import StaticPool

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
