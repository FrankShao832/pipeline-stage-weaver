"""Open / reveal actions for an assembled artifact (P8, 2026-10-24).

The preview pane offers two OS-level actions on the artifact behind the tree:

  * reveal it in the platform file manager,
  * open it in usdview — only when a usdview is actually discoverable.

Discovery reuses what the pipeline already knows: Houdini ships `usdview`
as a sibling of `hython` in `Resources/bin`, and `dcc_launch` already knows
where Houdini lives on this machine (pipeline_hatch config). Zero Qt / zero
pxr imports → unit-testable headless.

Everything returns `(ok, message)` so widgets can surface the outcome in the
status bar instead of failing silently.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from stage_weaver.core.pipeline.dcc_launch import resolve_executable
from stage_weaver.core.pipeline.open_in_dcc import find_hython


def find_usdview() -> Path | None:
    """Locate a usdview executable: PATH → project env → Houdini bundle."""
    direct = shutil.which("usdview")
    if direct:
        return Path(direct)
    houdini = resolve_executable("houdini")
    if houdini:
        hython = find_hython(Path(houdini))
        if hython is not None:
            # Resources/bin/{hython,usdview} — Houdini always ships both.
            candidate = hython.with_name("usdview")
            if candidate.exists():
                return candidate
        # Also cover installs where usdview sits next to the DCC binary.
        beside = Path(houdini).with_name("usdview")
        if beside.exists():
            return beside
    return None


def reveal_label() -> str:
    """Menu label for 'show this file in the OS file manager'."""
    if sys.platform == "darwin":
        return "Reveal in Finder"
    if sys.platform.startswith("win"):
        return "Show in Explorer"
    return "Reveal in File Manager"


def reveal_command(path: Path) -> list[str]:
    """Platform command that reveals `path` (selects the file where supported)."""
    if sys.platform == "darwin":
        return ["open", "-R", str(path)]
    if sys.platform.startswith("win"):
        return ["explorer", f"/select,{path}"]
    # xdg-open can only open the containing folder; there is no "select".
    return ["xdg-open", str(path.parent)]


def spawn(cmd: list[str]) -> bool:
    """Start a detached GUI process. Never raises, never blocks the UI."""
    kwargs = {} if sys.platform.startswith("win") else {"start_new_session": True}
    try:
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **kwargs,
        )
        return True
    except Exception:
        return False


def reveal(path: str | Path) -> tuple[bool, str]:
    """Reveal a file in the platform file manager."""
    target = Path(path)
    if not target.exists():
        return False, f"Artifact not found: {target}"
    if spawn(reveal_command(target)):
        return True, f"Revealed {target.name}"
    return False, f"Could not open the file manager for {target}"


def open_in_usdview(path: str | Path) -> tuple[bool, str]:
    """Open a USD file in usdview (when one can be found)."""
    target = Path(path)
    if not target.exists():
        return False, f"Artifact not found: {target}"
    exe = find_usdview()
    if exe is None:
        return False, "usdview not found (install a Houdini that ships one, or put usdview on PATH)"
    if spawn([str(exe), str(target)]):
        return True, f"Opening {target.name} in usdview…"
    return False, f"Could not launch usdview ({exe})"
