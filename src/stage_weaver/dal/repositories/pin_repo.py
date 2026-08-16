"""PinRepo — persist/query pin_record (stage_weaver schema, P3W2).

One row per (show, seq, shot, asset_id); re-pinning updates the existing row
(upsert) so the table reflects the latest pin state.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from stage_weaver.dal.models import PinRecordDB


class PinRepo:
    """Insert/update + query pin records."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def upsert(
        self,
        show: str,
        seq: str,
        shot: str,
        asset_id: int,
        asset_name: str,
        pinned_version: int,
        status: str = "current",
    ) -> PinRecordDB:
        existing = self.get(show, seq, shot, asset_id)
        if existing is not None:
            existing.asset_name = asset_name
            existing.pinned_version = pinned_version
            existing.status = status
            self.session.commit()
            return existing
        row = PinRecordDB(
            show=show,
            seq=seq,
            shot=shot,
            asset_id=asset_id,
            asset_name=asset_name,
            pinned_version=pinned_version,
            status=status,
        )
        self.session.add(row)
        self.session.commit()
        return row

    def get(
        self, show: str, seq: str, shot: str, asset_id: int
    ) -> PinRecordDB | None:
        stmt = select(PinRecordDB).where(
            PinRecordDB.show == show,
            PinRecordDB.seq == seq,
            PinRecordDB.shot == shot,
            PinRecordDB.asset_id == asset_id,
        )
        return self.session.scalars(stmt).first()

    def list_for_shot(self, show: str, seq: str, shot: str) -> list[PinRecordDB]:
        stmt = (
            select(PinRecordDB)
            .where(
                PinRecordDB.show == show,
                PinRecordDB.seq == seq,
                PinRecordDB.shot == shot,
            )
            .order_by(PinRecordDB.asset_name)
        )
        return list(self.session.scalars(stmt))
