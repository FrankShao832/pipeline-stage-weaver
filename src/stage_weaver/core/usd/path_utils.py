"""SdfPath helpers for StageWeaver prim naming/escaping."""

from __future__ import annotations

import re

from pxr import Sdf

# Tokens allowed in USD prim names: letters, digits, '_' and leading [A-Za-z_].
# Shot/asset names like "cy_city_0010" are already safe; sanitize others.
_SAFE_TOKEN = re.compile(r"[^A-Za-z0-9_]")


def sanitize_token(name: str) -> str:
    """Replace characters invalid in a USD prim name with '_'."""
    return _SAFE_TOKEN.sub("_", name)


# Container prim every shot stage lives under. Kept as a root-level prim on
# purpose: the root layer's defaultPrim must be a ROOT-LEVEL NAME per the USD
# spec, and `stage.SetDefaultPrim(<non-root prim>)` silently authors a full
# path ("/Shot/<shot>") instead — which breaks `@file@<defaultPrim>` references
# and usdz packaging. Defaulting the container keeps defaultPrim == "Shot".
SHOT_ROOT_PRIM = "/Shot"


def shot_prim_path(shot: str) -> Sdf.Path:
    """Prim path for a shot stage root: /Shot/{sanitized}."""
    return Sdf.Path(f"{SHOT_ROOT_PRIM}/{sanitize_token(shot)}")


def asset_prim_path(shot: str, asset_name: str) -> Sdf.Path:
    """Prim path for an asset under the shot root.

    /Shot/{shot}/{sanitized asset name} — asset names are unique per shot
    in the current catalog, so no extra dedup is needed.
    """
    return Sdf.Path(
        f"{SHOT_ROOT_PRIM}/{sanitize_token(shot)}/{sanitize_token(asset_name)}"
    )
