"""Pipeline path conventions — publish root, shot output, asset resolution.

Three-state asset resolution (P2):
    resolve_asset_path(ref, show, seq, shot) -> ResolvedPath
      state 1: DB path that exists on disk
      state 2: canonical fallback {PUBLISH_ROOT}/{Show}/assets/{name}/v{n:03d}/...
      state 3: FileMissing (recorded, assembly continues without it)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from config.settings import get_settings
from stage_weaver.core.domain.assembly import AssetRef


@dataclass(frozen=True)
class ResolvedPath:
    """Outcome of resolving an asset path."""

    path: Path
    source: str  # "db" | "canonical" | "missing"
    message: str = ""

    @property
    def exists(self) -> bool:
        return self.path.exists()


def resolve_publish_root() -> Path:
    """Publish root for output stages (overridable via SW_PUBLISH_ROOT)."""
    return get_settings().publish_root


def shot_output_path(show: str, seq: str, shot: str, publish_root: Path | None = None) -> Path:
    """Canonical output path for a shot stage.

    {PUBLISH_ROOT}/{Show}/{seq}/{shot}/{shot}.usda
    """
    root = publish_root or resolve_publish_root()
    return root / show / seq / shot / f"{shot}.usda"


def canonical_asset_path(
    show: str, name: str, version: int, publish_root: Path | None = None
) -> Path:
    """Canonical fallback asset location (for when DB paths are stale/seeded).

    {PUBLISH_ROOT}/{Show}/assets/{name}/v{n:03d}/{name}_v{n:03d}.usd
    """
    root = publish_root or resolve_publish_root()
    return root / show / "assets" / name / f"v{version:03d}" / f"{name}_v{version:03d}.usd"


def resolve_asset_path(
    ref: AssetRef,
    show: str,
    seq: str | None = None,
    shot: str | None = None,
    publish_root: Path | None = None,
) -> ResolvedPath:
    """Resolve an asset ref's file path in three states.

    1. DB path exists on disk           → source="db"
    2. canonical fallback exists        → source="canonical"
    3. neither exists                   → source="missing" (recorded, not fatal)
    """
    db_path = Path(ref.file_path)
    # ``Path("")`` is ``"."`` and *exists*, so an empty path (an asset with no
    # USD publish — see asset_reader.pick_reference) must not reach pxr as a
    # relative directory: that is how a shot ends up referencing itself.
    if ref.file_path and db_path.exists():
        return ResolvedPath(path=db_path, source="db")

    canon = canonical_asset_path(show, ref.name, ref.version_num, publish_root)
    if canon.exists():
        return ResolvedPath(path=canon, source="canonical")

    return ResolvedPath(
        path=db_path,
        source="missing",
        message=f"asset file not found: db={db_path} canon={canon}",
    )
