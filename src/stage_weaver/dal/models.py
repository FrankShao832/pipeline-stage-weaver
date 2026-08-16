"""StageWeaver write-side ORM models (stage_weaver schema, P3W2).

These tables live in their OWN schema (`stage_weaver`) — they never touch
the asset_manager public schema (which stays read-only for StageWeaver).
Schema creation is idempotent: CREATE SCHEMA IF NOT EXISTS + create_all
(P3 decision: no alembic, minimal viable).
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class AssemblyHistory(Base):
    """One assembly run record (P3 persistence of HistoryService)."""

    __tablename__ = "assembly_history"
    __table_args__ = {"schema": "stage_weaver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    show: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    seq: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    shot: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    refs_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    refs_missing: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    refs_outdated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class PinRecordDB(Base):
    """Pinned asset version per shot (P3 persistence of PinService)."""

    __tablename__ = "pin_record"
    __table_args__ = {"schema": "stage_weaver"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    show: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    seq: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    shot: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    asset_id: Mapped[int] = mapped_column(Integer, nullable=False)
    asset_name: Mapped[str] = mapped_column(String(128), nullable=False)
    pinned_version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="current")
    pinned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
