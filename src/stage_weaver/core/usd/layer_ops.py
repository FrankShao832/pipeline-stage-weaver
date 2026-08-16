"""Layer operations — edit target, save, flatten-for-check."""

from __future__ import annotations

from pathlib import Path

from pxr import Usd


def set_edit_target(stage: Usd.Stage, layer=None) -> None:
    """Set the edit target (default: root layer)."""
    layer = layer or stage.GetRootLayer()
    stage.SetEditTarget(stage.GetEditTargetForLayer(layer))


def save(stage: Usd.Stage) -> bool:
    """Save all authored layers. Returns True on success."""
    for layer in stage.GetLayerStack():
        if layer.dirty:
            layer.Save()
    return stage.GetRootLayer().dirty is False or stage.GetRootLayer().Save()


def flatten_for_check(stage: Usd.Stage, out_path: str | Path) -> Path:
    """Flatten the stage to a single layer for verification.

    Returns the output path. Used by tests and cross-DCC smoke checks;
    the flattened file is a debug artifact, not the publishable shot.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # usd-core 26.8: Usd.Stage.Flatten() returns an Sdf.Layer
    flattened = stage.Flatten()
    flattened.Export(str(out_path))
    return out_path
