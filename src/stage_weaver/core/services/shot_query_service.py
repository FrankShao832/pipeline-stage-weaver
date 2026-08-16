"""ShotQueryService — pull the assembly manifest for a shot.

Wraps an AssetCatalogReader and returns AssetRefs with the latest-version
comparison already applied (status: published | outdated). P3 swaps the
reader implementation (Postgres) without touching this service.

P2 decision point (default): the manifest for a shot is the shot's own
assets — the only real data today. A global asset-directory query slot is
left for a future catalog-wide browse (interface extension, not a break).
"""

from __future__ import annotations

from dataclasses import replace

from stage_weaver.core.domain.assembly import AssetRef


class ShotQueryService:
    """Query service: show/seq/shot -> list[AssetRef] with version status."""

    def __init__(self, reader) -> None:
        self.reader = reader

    def list_assets(self, show: str, seq: str, shot: str) -> list[AssetRef]:
        """Return the shot's assets, annotating outdated versions.

        Status rule: ref.version_num < reader latest -> "outdated",
        otherwise "published". The AssetRef dataclass is frozen, so a
        replace() copy carries the computed status.
        """
        refs = self.reader.list_assets_by_shot(show, seq, shot)
        result: list[AssetRef] = []
        for ref in refs:
            latest = self.reader.get_latest_version(ref.id)
            status = "outdated" if ref.version_num < latest else "published"
            result.append(replace(ref, status=status))
        return result
