"""Composition API helpers — reference/variant/payload/sublayer.

Assembly rule #1 (verified 2026-08-10): reference prims MUST be created with
`Usd.DefinePrim(path)` — NO type declaration. A declared type (e.g. Xform)
overrides the referenced asset's resolved prim type, and geometry silently
disappears (Houdini flatten showed `def Xform`, Maya imported empty shapes).
"""

from __future__ import annotations

from pathlib import Path

from pxr import Sdf, Usd


def add_reference(
    stage: Usd.Stage,
    prim_path: str | Sdf.Path,
    asset_path: str | Path,
    asset_prim: str = "",
    layer_offset: "Usd.EditTarget | None" = None,
) -> Usd.Prim:
    """Add a reference to an asset at prim_path.

    Rule #1: the prim is defined WITHOUT a type so the referenced asset's
    prim type wins. Optionally pin the referenced sub-prim via asset_prim.

    Returns the defined prim (typed by the referenced asset after load).
    """
    path = Sdf.Path(prim_path)
    prim = stage.DefinePrim(path)  # rule #1: no type declared
    refs = prim.GetReferences()
    ref = Sdf.Reference(str(asset_path)) if not asset_prim else Sdf.Reference(str(asset_path), asset_prim)
    refs.AddReference(ref)
    return prim


def set_variant(
    stage: Usd.Stage,
    prim_path: str | Sdf.Path,
    variant_set: str,
    variant_name: str,
) -> bool:
    """Select a variant on a prim's variant set.

    Use SetVariantSelection before any edits inside the variant.
    Returns True on success.
    """
    prim = stage.GetPrimAtPath(Sdf.Path(prim_path))
    if not prim:
        return False
    if not prim.HasVariantSets():
        return False
    vsets = prim.GetVariantSets()
    if not vsets.HasVariantSet(variant_set):
        return False
    vset = vsets.GetVariantSet(variant_set)
    if variant_name not in vset.GetVariantNames():
        return False
    vset.SetVariantSelection(variant_name)
    return True


def add_payload(
    stage: Usd.Stage,
    prim_path: str | Sdf.Path,
    asset_path: str | Path,
    asset_prim: str = "",
) -> Usd.Prim:
    """Add a payload (lazy reference) — reserved for heavy assets."""
    path = Sdf.Path(prim_path)
    prim = stage.DefinePrim(path)  # rule #1: no type declared
    payload = Sdf.Payload(str(asset_path)) if not asset_prim else Sdf.Payload(str(asset_path), asset_prim)
    prim.GetPayloads().AddPayload(payload)
    return prim


def add_sublayer(
    stage: Usd.Stage,
    layer_path: str | Path,
    sublayer_offset: float = 0.0,
) -> None:
    """Add a sublayer to the stage's root layer (e.g. shot-level shared data)."""
    stage.GetRootLayer().subLayerPaths.append(str(layer_path))
