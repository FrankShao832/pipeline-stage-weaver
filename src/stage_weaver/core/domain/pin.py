"""Version pinning records (pure data classes)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class PinRecord:
    """A record of which version of an asset was pinned at assembly time."""

    show: str
    seq: str
    shot: str
    asset_id: int
    asset_name: str
    pinned_version: int
    pinned_at: datetime = _utcnow()
    status: str = "current"  # current | outdated

    def is_outdated(self, latest_version: int) -> bool:
        """Compare pinned version against the DB latest."""
        return self.pinned_version < latest_version
