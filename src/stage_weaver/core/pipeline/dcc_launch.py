"""DCC launch helpers for the Open DCC action (W5.1).

Strategy (two-tier, per user decision 2026-09-08):
  1. HATCH path: locate the pipeline_hatch config dir, read the machine
     DCC executable (config/local.yaml) + shared dcc.yaml, and build a
     subprocess launch command — WITHOUT importing pipeline_hatch code
     (织景 stays a standalone app; hatch config is treated as a data
     source only).
  2. FALLBACK path: when no hatch config / executable is resolvable,
     produce clipboard text so the artist can still act on the artifact
     (pxr quick-check) and is told the DCC is not configured.

Zero Qt / zero pxr imports in this module → unit-testable headless.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

#: DCCs 织景 can open the assembled shot.usda in. Primary consumer of the
#: assembly artifact is Houdini (LOPs / Solaris); Maya is secondary.
SUPPORTED_DCC = ("houdini", "maya")

HATCH_REPO_NAME = "pipeline_hatch"


def dev_root() -> Path | None:
    """Pipeline dev data root: $DEV → platform default. None if unusable."""
    env = os.getenv("DEV")
    if env:
        p = Path(env)
        if p.is_dir():
            return p
    if sys.platform == "darwin":
        p = Path("/Volumes/Development")
        return p if p.is_dir() else None
    p = Path("/srv/share/dev")
    return p if p.is_dir() else None


def hatch_config_dir() -> Path | None:
    """Locate the pipeline_hatch config dir (env override → dev layout)."""
    env = os.getenv("PIPELINE_HATCH_CONFIG")
    if env and Path(env).is_dir():
        return Path(env)
    root = dev_root()
    if root is None:
        return None
    cand = root / "tools" / "pipeline" / HATCH_REPO_NAME / "config"
    return cand if cand.is_dir() else None


def _load_yaml(path: Path) -> dict | None:
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _dig(data: dict | None, dcc: str, key: str) -> str | None:
    if data is None:
        return None
    entry = data.get("dcc", {}).get(dcc)
    if isinstance(entry, dict):
        val = entry.get(key)
        if isinstance(val, str) and val:
            return val
    return None


def resolve_executable(dcc: str) -> str | None:
    """Resolve the machine DCC executable via hatch config files.

    Reads config/dcc.yaml (shared structure) + config/local.yaml
    (machine-local executable, git-ignored). Returns absolute executable
    path string, or None when hatch config is missing / DCC unknown /
    executable not present on disk.
    """
    cfg_dir = hatch_config_dir()
    if cfg_dir is None:
        return None

    local = _load_yaml(cfg_dir / "local.yaml")
    shared = _load_yaml(cfg_dir / "dcc.yaml")

    # local.yaml wins (machine-specific); falls back to shared dcc.yaml.
    exe = _dig(local, dcc, "executable") or _dig(shared, dcc, "executable")
    if exe and os.path.exists(exe):
        return exe
    return None


def _which(dcc: str) -> str | None:
    """Last-resort lookup on PATH (dev machines may have DCCs on PATH)."""
    candidates = {
        "houdini": ("houdini", "houdinifx", "hython"),
        "maya": ("maya", "mayapy"),
    }.get(dcc, ())
    for name in candidates:
        found = shutil.which(name)
        if found:
            return found
    return None


@dataclass(frozen=True)
class LaunchPlan:
    """What the Open DCC action should do for the current shot artifact."""

    dcc: str
    executable: str | None
    file_path: str | None
    source: str  # "hatch-config" | "path" | "clipboard"
    command: list[str] | None = None
    clipboard_text: str = ""
    message: str = ""


def plan_launch(
    dcc: str,
    file_path: str | Path | None,
    show: str = "",
    seq: str = "",
    shot: str = "",
) -> LaunchPlan:
    """Decide how to open `file_path` in `dcc`.

    Returns a LaunchPlan the controller can execute: Popen command when a
    real executable is resolvable, otherwise clipboard fallback text.
    """
    path = Path(file_path) if file_path else None

    if dcc not in SUPPORTED_DCC:
        return LaunchPlan(
            dcc=dcc,
            executable=None,
            file_path=None,
            source="clipboard",
            message=f"DCC '{dcc}' is not supported by StageWeaver yet.",
        )

    if path is None or not path.exists():
        return LaunchPlan(
            dcc=dcc,
            executable=None,
            file_path=str(path) if path else None,
            source="clipboard",
            message="Nothing to open — assemble the shot first (no output file).",
        )

    exe = resolve_executable(dcc) or _which(dcc)

    if exe:
        # Launch via the headless bootstrap mediator (open_in_dcc.py, run by
        # this process's python — stdlib only). Rationale: DCC executables
        # load CLI positional args as their NATIVE scene format (houdini →
        # .hip, maya → .ma); passing a .usda produced "invalid .hip file
        # header". The mediator builds a native session artifact (tmp .hip
        # with a /stage sublayer, or tmp .ma via USD Import) referencing the
        # assembled USD, then opens it in the GUI DCC. controller Popen()
        # semantics unchanged.
        mediator = Path(__file__).with_name("open_in_dcc.py")
        cmd = [
            sys.executable or "python3", str(mediator),
            "--dcc", dcc, "--usd", str(path), "--dcc-exe", exe,
        ]
        hatch_based = resolve_executable(dcc) is not None
        return LaunchPlan(
            dcc=dcc,
            executable=exe,
            file_path=str(path),
            source="hatch-config" if hatch_based else "path",
            command=cmd,
            message=f"Preparing {dcc} session (bootstrap)…",
        )

    # ── Clipboard fallback ────────────────────────────────────
    # No hatch config / no DCC on PATH. Give the artist something usable:
    # a pxr quick-check one-liner (inspect the assembled stage structure).
    env_python = shutil.which("python") or "python"
    clip = (
        f"# Open DCC not configured (no hatch config / {dcc} not on PATH).\n"
        f"# Quick-check the assembled stage with pxr:\n"
        f'{env_python} -c "from pxr import Usd; '
        f"s=Usd.Stage.Open(r'{path}'); "
        f'print([p.GetPath() for p in s.Traverse()])"'
    )
    return LaunchPlan(
        dcc=dcc,
        executable=None,
        file_path=str(path),
        source="clipboard",
        clipboard_text=clip,
        message=(
            f"{dcc} not configured on this machine — copied a pxr quick-check "
            "command to the clipboard."
        ),
    )
