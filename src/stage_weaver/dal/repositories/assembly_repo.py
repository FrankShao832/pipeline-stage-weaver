"""AssemblyRepo — persist/query assembly_history (stage_weaver schema, P3W2).

Used by the CLI (W3.3) to list runs; AssemblyService keeps its in-memory
HistoryService for UI sessions, and CLI/repo read the durable rows.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stage_weaver.dal.models import AssemblyHistory


class AssemblyRepo:
    """Insert + query AssemblyHistory rows."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(
        self,
        show: str,
        seq: str,
        shot: str,
        status: str = "success",
        refs_total: int = 0,
        refs_missing: int = 0,
        refs_outdated: int = 0,
        output_path: str = "",
    ) -> AssemblyHistory:
        row = AssemblyHistory(
            show=show,
            seq=seq,
            shot=shot,
            status=status,
            refs_total=refs_total,
            refs_missing=refs_missing,
            refs_outdated=refs_outdated,
            output_path=output_path,
        )
        self.session.add(row)
        self.session.commit()
        return row

    def list(
        self,
        show: str | None = None,
        seq: str | None = None,
        shot: str | None = None,
        limit: int = 50,
    ) -> list[AssemblyHistory]:
        stmt = select(AssemblyHistory).order_by(AssemblyHistory.created_at.desc())
        if show:
            stmt = stmt.where(AssemblyHistory.show == show)
        if seq:
            stmt = stmt.where(AssemblyHistory.seq == seq)
        if shot:
            stmt = stmt.where(AssemblyHistory.shot == shot)
        return list(self.session.scalars(stmt.limit(limit)))
