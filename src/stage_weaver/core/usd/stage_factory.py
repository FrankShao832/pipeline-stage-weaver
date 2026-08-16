"""Stage creation/open helpers (usd-core core API only)."""

from __future__ import annotations

from pathlib import Path

from pxr import Usd


def create_stage(path: str | Path, root_prim: str = "") -> Usd.Stage:
    """Create a new stage on disk (parent dirs auto-created).

    root_prim: optional path for the stage's default prim (e.g. /Shot/x).
    The root prim is defined WITHOUT a type (Usd.DefinePrim) — consistent
    with assembly rule #1: never let a declared type override a referenced
    asset's resolved type.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = Usd.Stage.CreateNew(str(path))
    if root_prim:
        prim = stage.DefinePrim(root_prim)
        stage.SetDefaultPrim(prim)
    return stage


def open_stage(path: str | Path) -> Usd.Stage | None:
    """Open an existing stage; returns None if the file is missing."""
    path = Path(path)
    if not path.exists():
        return None
    return Usd.Stage.Open(str(path))
