"""DAL database plumbing — lazy engine, read-only semantics (P3W1).

Reads go through engine.connect(); write-side sessions are created
separately (W3.2, stage_weaver schema tables) and never share this path.

Column names verified against information_schema on 2026-08-16:
    shows:          id, name, code, description, status, created_at, updated_at
    sequences:      id, show_id, name, code, description, created_at
    shots:          id, sequence_id, name, code, frame_start, frame_end,
                    description, created_at
    assets:         id, shot_id, name, department, dcc_type, status,
                    file_path, metadata_json, created_by, created_at, updated_at
    asset_versions: id, asset_id, version_num, file_path, publish_note,
                    status, created_by, created_at
    feedback:       id, asset_id, author, message, resolution, created_at
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from sqlalchemy import create_engine as _sa_create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config.settings import get_settings


@lru_cache(maxsize=1)
def engine() -> Engine:
    """Lazy singleton SQLAlchemy engine (pool_pre_ping for stale conns)."""
    settings = get_settings()
    return _sa_create_engine(
        settings.db.url,
        pool_pre_ping=True,
        future=True,
    )


@lru_cache(maxsize=1)
def session_factory() -> sessionmaker:
    """Lazy sessionmaker for write-side operations (repos)."""
    return sessionmaker(bind=engine(), expire_on_commit=False)


def new_session() -> Session:
    """Open a write-side session (repos)."""
    return session_factory()()


def init_schema() -> None:
    """Idempotently create the stage_weaver schema + tables (P3W2).

    Uses CREATE SCHEMA IF NOT EXISTS + metadata.create_all — no alembic
    (P3 decision: minimal viable; asset_manager schema stays untouched).
    """
    from stage_weaver.dal.models import Base

    with engine().begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS stage_weaver"))
    Base.metadata.create_all(engine())


def is_db_available(timeout: float = 2.0) -> bool:
    """Probe the asset_manager DB with a lightweight SELECT 1."""
    try:
        import psycopg2

        settings = get_settings()
        conn = psycopg2.connect(
            host=settings.db.host,
            port=settings.db.port,
            dbname=settings.db.name,
            user=settings.db.user,
            password=settings.db.password,
            connect_timeout=int(timeout),
        )
        conn.close()
        return True
    except Exception:
        return False


def connect():
    """Open a read-only-style connection (engine.connect)."""
    return engine().connect()
