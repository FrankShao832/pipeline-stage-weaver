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

from typing import Optional, Protocol

from sqlalchemy import MetaData, Table, and_, func, select, text

from config.settings import get_settings
from stage_weaver.core.domain.assembly import AssetRef
from stage_weaver.dal.database import connect, engine, is_db_available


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
        """Assets of a shot, each at its latest approved/any version."""
        with connect() as conn:
            stmt = (
                select(
                    self._assets.c.id,
                    self._assets.c.shot_id,
                    self._assets.c.name,
                    self._assets.c.asset_type,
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
        """Build AssetRef from an asset row + its latest version row."""
        stmt = (
            select(
                self._versions.c.version_num,
                self._versions.c.file_path,
            )
            .where(self._versions.c.asset_id == asset["id"])
            .order_by(self._versions.c.version_num.desc())
            .limit(1)
        )
        latest = conn.execute(stmt).first()
        version_num = latest.version_num if latest else 0
        file_path = latest.file_path if latest else asset.get("file_path", "")
        return AssetRef(
            id=asset["id"],
            name=asset["name"],
            asset_type=asset["asset_type"],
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
