"""AssetCatalogReader — formal DAL interface + PostgreSQL implementation (P3W1).

The Protocol was previewed in core/services/mock_data.py (P1); this module is
its formal home. PostgresAssetCatalogReader maps the asset_manager DB using
SQLAlchemy 2.0 Table + select() with explicit columns (NO import of the
asset_manager package — ADR-002 decoupling).

Schema compat check is defensive per ADR-002:
    - DB unreachable            → ok=False (connection failure)
    - no alembic_version table  → ok=True + warning (unmigrated but usable)
    - alembic_version present   → ok=True (migration managed)
"""

from __future__ import annotations

import os
from typing import Iterable, Optional, Protocol

from sqlalchemy import MetaData, Table, and_, func, select, text

from config.settings import get_settings
from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.dal.database import connect, engine, is_db_available


# ── Which publish is a *reference*? ─────────────────────
#
# Assembly references are USD only. The catalog records every publish of an
# asset, and the newest row in a stream is not necessarily USD: a Houdini scene
# (.hip) or a Maya scene (.ma) lands in the same stream as the caches. On
# 2026-11-28 re_test_001_fx's newest row *was* a .hip (script v004) while the
# USD cache sat one row below — the reader took max(version_num) and the
# assembler would have written a USD reference to a .hip, failing later in
# usdview instead of here. So the reader picks the newest row that is USD.
#
# When a stream holds no USD at all the asset is reported as missing
# (version_num 0, empty path) — the assembly status then says "missing", which
# is true and visible, rather than referencing a file the runtime cannot read.
USD_EXTENSIONS = frozenset({".usd", ".usda", ".usdc", ".usdz"})


def is_usd_path(path: Optional[str]) -> bool:
    """True when *path* names a USD file (case-insensitive extension)."""
    return os.path.splitext(path or "")[1].lower() in USD_EXTENSIONS


def pick_latest_usd(rows: Iterable) -> Optional[tuple[int, str]]:
    """Newest ``(version_num, file_path)`` pair whose file is USD.

    ``rows`` is anything exposing ``version_num`` / ``file_path`` (SQLAlchemy
    Row, namedtuple, dict-like). Ordering is enforced here, newest first, so the
    rule is testable without a database.
    """
    candidates: list[tuple[int, str]] = []
    for row in rows:
        if isinstance(row, dict):
            version_num, file_path = row["version_num"], row["file_path"]
        else:
            version_num, file_path = row.version_num, row.file_path
        if is_usd_path(file_path):
            candidates.append((version_num or 0, file_path))
    if not candidates:
        return None
    return max(candidates, key=lambda c: c[0])


def _pair(row) -> tuple[int, str]:
    if isinstance(row, dict):
        return (row["version_num"] or 0, row["file_path"] or "")
    return (row.version_num or 0, row.file_path or "")


def pick_reference(rows: Iterable) -> tuple[int, str]:
    """``(version_num, file_path)`` for one asset's reference.

    Newest USD publish wins. A stream with no USD at all (a comp department
    that only ever published .nk, say) keeps its newest version *number* — the
    canonical fallback resolves by version, and the artist still needs to see
    which version the stream is on — but the path comes back empty. Empty means
    "no readable reference": ``resolve_asset_path`` treats it as missing
    instead of handing pxr a scene file with a USD extension.
    """
    rows = list(rows)
    usd = pick_latest_usd(rows)
    if usd is not None:
        return usd
    if not rows:
        return (0, "")
    version_num = max(_pair(r)[0] for r in rows)
    return (version_num, "")


class AssetCatalogReader(Protocol):
    """Read-only view over the asset catalog (Asset Manager DB)."""

    def list_shows(self) -> list[dict]: ...
    def list_sequences(self, show: str) -> list[dict]: ...
    def list_shots(self, show: str, seq: str) -> list[dict]: ...
    def list_assets(self, shot_id: int) -> list[AssetRef]: ...
    def list_assets_by_shot(self, show: str, seq: str, shot_code: str) -> list[AssetRef]: ...
    def get_latest_version(self, asset_id: int) -> int: ...
    def get_shot_by_code(self, show: str, seq: str, shot_code: str) -> dict | None: ...
    def check_schema_compat(self) -> tuple[bool, str]: ...


def _metadata() -> MetaData:
    """Table metadata — reflect once, reuse across reads."""
    meta = MetaData()
    Table("shows", meta, autoload_with=engine())
    Table("sequences", meta, autoload_with=engine())
    Table("shots", meta, autoload_with=engine())
    Table("assets", meta, autoload_with=engine())
    Table("asset_versions", meta, autoload_with=engine())
    return meta


class PostgresAssetCatalogReader:
    """PostgreSQL-backed AssetCatalogReader (asset_manager DB)."""

    def __init__(self) -> None:
        self.meta = _metadata()
        self._shows = self.meta.tables["shows"]
        self._sequences = self.meta.tables["sequences"]
        self._shots = self.meta.tables["shots"]
        self._assets = self.meta.tables["assets"]
        self._versions = self.meta.tables["asset_versions"]

    # ── Catalog lookups ─────────────────────────────────────

    def list_shows(self) -> list[dict]:
        with connect() as conn:
            rows = conn.execute(select(self._shows.c.name, self._shows.c.code))
            return [dict(r._mapping) for r in rows]

    def list_sequences(self, show: str) -> list[dict]:
        stmt = (
            select(self._sequences.c.name)
            .join(self._shows, self._shows.c.id == self._sequences.c.show_id)
            .where(self._shows.c.name == show)
        )
        with connect() as conn:
            return [{"name": r.name} for r in conn.execute(stmt)]

    def list_shots(self, show: str, seq: str) -> list[dict]:
        stmt = (
            select(
                self._shots.c.name,
                self._shots.c.code,
                self._shots.c.frame_start,
                self._shots.c.frame_end,
            )
            .join(self._sequences, self._sequences.c.id == self._shots.c.sequence_id)
            .join(self._shows, self._shows.c.id == self._sequences.c.show_id)
            .where(
                and_(
                    self._shows.c.name == show,
                    self._sequences.c.name == seq,
                )
            )
            .order_by(self._shots.c.name)
        )
        with connect() as conn:
            return [dict(r._mapping) for r in conn.execute(stmt)]

    def list_assets(self, shot_id: int) -> list[AssetRef]:
        """Assets of a shot, each at its newest USD publish (see pick_latest_usd)."""
        with connect() as conn:
            stmt = (
                select(
                    self._assets.c.id,
                    self._assets.c.shot_id,
                    self._assets.c.name,
                    self._assets.c.department,
                    self._assets.c.created_by,
                )
                .where(self._assets.c.shot_id == shot_id)
                .order_by(self._assets.c.name)
            )
            assets = [dict(r._mapping) for r in conn.execute(stmt)]
            return [self._ref_with_latest(conn, a) for a in assets]

    def list_assets_by_shot(
        self, show: str, seq: str, shot_code: str
    ) -> list[AssetRef]:
        """Assets for a shot identified by show/seq/shot code."""
        shot = self.get_shot_by_code(show, seq, shot_code)
        if shot is None:
            return []
        return self.list_assets(shot["id"])

    def get_shot_by_code(self, show: str, seq: str, shot_code: str) -> dict | None:
        stmt = (
            select(
                self._shots.c.id,
                self._shots.c.name,
                self._shots.c.code,
                self._shots.c.frame_start,
                self._shots.c.frame_end,
            )
            .join(self._sequences, self._sequences.c.id == self._shots.c.sequence_id)
            .join(self._shows, self._shows.c.id == self._sequences.c.show_id)
            .where(
                and_(
                    self._shows.c.name == show,
                    self._sequences.c.name == seq,
                    self._shots.c.name == shot_code,
                )
            )
        )
        with connect() as conn:
            row = conn.execute(stmt).first()
            if row is None:
                return None
            return dict(row._mapping)

    def get_latest_version(self, asset_id: int) -> int:
        stmt = select(func.max(self._versions.c.version_num)).where(
            self._versions.c.asset_id == asset_id
        )
        with connect() as conn:
            return conn.execute(stmt).scalar() or 0

    def check_schema_compat(self) -> tuple[bool, str]:
        """ok, message — defensive compat check (see module docstring)."""
        if not is_db_available():
            return False, "asset_manager DB unreachable"
        try:
            with connect() as conn:
                has = conn.execute(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' "
                        "AND table_name = 'alembic_version'"
                    )
                ).scalar()
        except Exception as exc:
            return False, f"alembic check failed: {exc}"

        if not has:
            return True, "ok (no alembic_version — unmigrated, warning)"
        return True, "ok (alembic managed)"

    # ── Internals ───────────────────────────────────────────

    def _ref_with_latest(self, conn, asset: dict) -> AssetRef:
        """Build AssetRef from an asset row + its newest *USD* version row."""
        stmt = (
            select(
                self._versions.c.version_num,
                self._versions.c.file_path,
            )
            .where(self._versions.c.asset_id == asset["id"])
            .order_by(self._versions.c.version_num.desc())
        )
        version_num, file_path = pick_reference(conn.execute(stmt))
        if not file_path:
            # No USD publish: fall back to a USD path on the asset row itself
            # (legacy catalogs), which then resolves db → canonical → missing.
            legacy = asset.get("file_path", "")
            if is_usd_path(legacy):
                file_path = legacy
        return AssetRef(
            id=asset["id"],
            name=asset["name"],
            department=asset["department"],
            file_path=file_path or "",
            version_num=version_num,
            shot_id=asset["shot_id"],
            created_by=asset.get("created_by", "") or "",
        )


def create_asset_reader(prefer_db: bool = True):
    """Factory: PostgreSQL reader when DB is reachable, else Mock.

    Mirrors the Asset Manager factory pattern (DatabaseAssetService ↔
    MockAssetService) so the UI never knows which backend it talks to.
    """
    if prefer_db and is_db_available():
        try:
            return PostgresAssetCatalogReader()
        except Exception:
            pass
    from stage_weaver.core.services.mock_data import MockAssetCatalogReader

    return MockAssetCatalogReader()
