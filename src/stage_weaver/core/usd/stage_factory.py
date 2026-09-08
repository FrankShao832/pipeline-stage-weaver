"""Stage creation/open helpers (usd-core core API only)."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from pxr import Usd


def create_stage(path: str | Path, root_prim: str = "") -> Usd.Stage:
    """Create a new stage on disk (parent dirs auto-created).

    root_prim: optional path for the stage's default prim (e.g. /Shot/x).
    The root prim is defined WITHOUT a type (Usd.DefinePrim) — consistent
    with assembly rule #1: never let a declared type override a referenced
    asset's resolved type.

    NOTE: Usd.Stage.CreateNew fails with "A layer already exists with
    identifier" when the same path was already opened/created in THIS
    process (pxr layer registry keeps it cached). For overwriting a
    fixed output path, use create_stage_atomic() instead.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateNew(str(path))
    if root_prim:
        prim = stage.DefinePrim(root_prim)
        stage.SetDefaultPrim(prim)
    return stage


def create_stage_atomic(
    path: str | Path, root_prim: str = ""
) -> tuple[Usd.Stage, Path]:
    """Create a stage at a unique temp sibling of `path`, for atomic publish.

    Returns (stage, tmp_path). The caller authors content, saves the stage,
    then calls publish_atomic(stage, tmp_path, path) to overwrite the final
    path with os.replace — never half-written, never colliding with the pxr
    layer registry (each run uses a fresh temp identifier).

    Decision 2026-09-08 (derived-artifact semantics): shot.usda is a
    reproducible artifact at a FIXED path; consumers point at the stable
    path and are unaware of version bumps, so re-assembly overwrites it.
    """
    final = Path(path)
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = final.parent / f".{final.stem}.{uuid.uuid4().hex[:8]}.usda"
    stage = Usd.Stage.CreateNew(str(tmp))
    if root_prim:
        prim = stage.DefinePrim(root_prim)
        stage.SetDefaultPrim(prim)
    return stage, tmp


def publish_atomic(stage: Usd.Stage, tmp_path: Path, final_path: Path) -> Path:
    """Save the temp stage and atomically replace final_path with it.

    Cleans up the temp file on failure. Returns final_path.
    """
    from stage_weaver.core.usd.layer_ops import save

    try:
        save(stage)
        os.replace(str(tmp_path), str(final_path))
    finally:
        # After a successful replace tmp no longer exists; on failure make
        # sure no temp residue is left behind.
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return Path(final_path)


def open_stage(path: str | Path) -> Usd.Stage | None:
    """Open an existing stage; returns None if the file is missing."""
    path = Path(path)
    if not path.exists():
        return None
    return Usd.Stage.Open(str(path))


def open_stage_latest(path: str | Path) -> Usd.Stage | None:
    """Open a stage, refreshing the pxr registry cache first.

    pxr caches layers by identifier for the life of the process: after the
    file on disk was replaced (atomic publish), a plain Usd.Stage.Open would
    return the STALE cached layer. Reload() the cached layer so callers see
    the latest published content (e.g. the GUI preview after re-assembly).
    """
    from pxr import Sdf

    path = Path(path)
    if not path.exists():
        return None
    layer = Sdf.Layer.FindOrOpen(str(path))
    if layer is not None:
        layer.Reload()
    return Usd.Stage.Open(str(path))
