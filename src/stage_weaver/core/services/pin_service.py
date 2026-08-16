"""PinService — track which asset versions were pinned at assembly time.

P2: in-memory records (the domain PinRecord from core/domain/pin.py).
P3: persistence swaps to the stage_weaver DB schema; the public API stays.

Pin evaluation rule (matches the domain PinRecord.is_outdated):
    pinned_version < latest_version  ->  "outdated"
    otherwise                        ->  "current"
"""

from __future__ import annotations

from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.core.domain.pin import PinRecord


class PinService:
    """In-memory pin registry keyed by (show, seq, shot, asset_id)."""

    def __init__(self) -> None:
        self._pins: dict[tuple[str, str, str, int], PinRecord] = {}

    def pin(self, show: str, seq: str, shot: str, ref: AssetRef) -> PinRecord:
        """Record a pin for one asset at its current (pinned) version."""
        record = PinRecord(
            show=show,
            seq=seq,
            shot=shot,
            asset_id=ref.id,
            asset_name=ref.name,
            pinned_version=ref.version_num,
            status="current",
        )
        self._pins[(show, seq, shot, ref.id)] = record
        return record

    def get(self, show: str, seq: str, shot: str, asset_id: int) -> PinRecord | None:
        """Return the pin record for an asset, or None if never pinned."""
        return self._pins.get((show, seq, shot, asset_id))

    def list_for_shot(self, show: str, seq: str, shot: str) -> list[PinRecord]:
        """All pins for a shot (insertion order)."""
        return [
            rec
            for (s, q, sh, _aid), rec in self._pins.items()
            if (s, q, sh) == (show, seq, shot)
        ]

    def evaluate(self, record: PinRecord, latest_version: int) -> str:
        """current | outdated — compare a pin against the latest version."""
        if record.is_outdated(latest_version):
            return "outdated"
        return "current"
