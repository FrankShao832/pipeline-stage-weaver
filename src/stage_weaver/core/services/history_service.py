"""HistoryService — assembly run log.

P2: in-memory records. P3: persistence swaps to the stage_weaver DB schema
(AssemblyHistory table); the public API stays identical.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AssemblyHistoryRecord:
    """One assembly run outcome (memory/DB row shape)."""

    show: str
    seq: str
    shot: str
    status: str  # success | partial | failed
    refs_total: int = 0
    refs_missing: int = 0
    refs_outdated: int = 0
    output_path: str = ""
    created_at: datetime = field(default_factory=_utcnow)


class HistoryService:
    """In-memory assembly history (P3 swaps storage)."""

    def __init__(self) -> None:
        self._records: list[AssemblyHistoryRecord] = []

    def add(self, record: AssemblyHistoryRecord) -> None:
        """Append a history record."""
        self._records.append(record)

    def list(self, shot: str | None = None) -> list[AssemblyHistoryRecord]:
        """All records, optionally filtered by shot code."""
        if shot is None:
            return list(self._records)
        return [r for r in self._records if r.shot == shot]

    def clear(self) -> None:
        """Drop all records (test/session reset)."""
        self._records.clear()
