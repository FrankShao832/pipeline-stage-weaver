#!/usr/bin/env python3
"""Headless bootstrap for the Open DCC action (W5.1 fix, 2026-10-18).

Why this exists — the bug it fixes:
    plan_launch() used to hand the assembled .usda straight to the DCC
    executable as a CLI positional argument. Houdini loads positional args
    as HIP scenes (proprietary header) → `invalid .hip file header` on a
    perfectly valid .usda. Maya has the same disease (.ma expected).

Correct pattern implemented here:
    Use the DCC's own headless interpreter to build a NATIVE session
    artifact that references the USD, then open that artifact in the GUI.

      houdini:  hython  → /stage sublayer(shot.usda) → tmp .hip → houdinifx tmp.hip
      maya:     mayapy → USD Import (asset_manager-verified path) → tmp .ma → Maya tmp.ma

Runs under the StageWeaver env python via plan_launch(); stdlib-only.
Hython/mayapy are located from the resolved DCC executable at run time
(Linux sibling layout / macOS bundle layout / PATH fallback).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


# ── DCC headless interpreter discovery ──────────────────────────

def find_hython(houdini_exe: Path) -> Path | None:
    """Locate hython for a resolved houdini executable."""
    # 1) Linux layout: <install>/bin/{houdini,hython} side by side.
    c = houdini_exe.with_name("hython")
    if c.exists():
        return c
    # 2) macOS bundle: <root>/Houdini FX 20.5.613.app/Contents/MacOS/houdinifx
    #    real bins:      <root>/Frameworks/Houdini.framework/Versions/*/Resources/bin/hython
    root = houdini_exe.parent.parent.parent  # MacOS → Contents → <app>.app
    fw = root.parent / "Frameworks" / "Houdini.framework" / "Versions"
    if fw.is_dir():
        for v in sorted((p for p in fw.iterdir() if p.is_dir()), reverse=True):
            c = v / "Resources" / "bin" / "hython"
            if c.exists():
                return c
    # 3) PATH fallback.
    w = shutil.which("hython")
    return Path(w) if w else None


def find_mayapy(maya_exe: Path) -> Path | None:
    """Locate mayapy for a resolved Maya executable."""
    c = maya_exe.with_name("mayapy")  # macOS Contents/MacOS/mayapy
    if c.exists():
        return c
    c = maya_exe.parent.parent / "bin" / "mayapy"  # Contents/bin/mayapy
    if c.exists():
        return c
    w = shutil.which("mayapy")
    return Path(w) if w else None


# ── Bootstrap builders ──────────────────────────────────────────

HOUDINI_BOOT = '''\
import hou

usd = r"{usd}"
out = r"{out}"

stage = hou.node("/stage")
if stage is None:
    stage = hou.node("/").createNode("subnet", "stage")

sub = stage.createNode("sublayer")
sub.setName("shot", unique_name=True)
# Houdini 20.5 sublayer LOP: file parm is the parmTuple "filepath1"
# (enumerated live via hython; SOP-style "file1" does not exist here).
target = None
try:
    pt = sub.parmTuple("filepath1")
    if pt is not None:
        target = pt[0]
except Exception:
    target = None
if target is None:
    target = sub.parm("file1") or sub.parm("file")
target.set(usd)
sub.setDisplayFlag(True)

hou.hipFile.save(out)
print("stageweaver: hip saved -> " + out)
'''

MAYA_BOOT = '''\
import maya.cmds as cmds
import maya.standalone

maya.standalone.initialize(name="python")
try:
    cmds.file(new=True, force=True)
    cmds.loadPlugin("mayaUsdPlugin", quiet=True)
    cmds.file(r"{usd}", i=True, type="USD Import")
    cmds.file(rename=r"{out}")
    cmds.file(save=True, force=True, type="mayaAscii")
    print("stageweaver: ma saved -> " + r"{out}")
finally:
    maya.standalone.uninitialize()
'''


def bootstrap(dcc: str, exe: Path, usd: Path, out: Path) -> None:
    """Build the native session artifact via the DCC headless interpreter."""
    if dcc == "houdini":
        headless = find_hython(exe)
        script_src = HOUDINI_BOOT
        interp_name = "hython"
    elif dcc == "maya":
        headless = find_mayapy(exe)
        script_src = MAYA_BOOT
        interp_name = "mayapy"
    else:
        raise ValueError(f"unsupported dcc: {dcc}")

    if headless is None:
        raise FileNotFoundError(
            f"{interp_name} not found next to {exe} nor on PATH"
        )

    tmp = Path(tempfile.mkdtemp(prefix="stageweaver_boot_"))
    script = tmp / "bootstrap.py"
    script.write_text(
        script_src.format(usd=str(usd), out=str(out)), encoding="utf-8"
    )

    proc = subprocess.run(
        [str(headless), str(script)],
        capture_output=True, text=True, timeout=300,
    )
    if proc.returncode != 0 or not out.exists():
        detail = (proc.stderr or proc.stdout or "").strip()[-800:]
        raise RuntimeError(
            f"{interp_name} bootstrap failed (rc={proc.returncode}):\n{detail}"
        )
    shutil.rmtree(tmp, ignore_errors=True)


# ── GUI alert (bootstrap failure surfaces to the artist) ────────

def alert(message: str) -> None:
    try:
        if sys.platform == "darwin":
            subprocess.run(
                ["osascript", "-e",
                 'display dialog "' + message.replace('"', "'").replace("\n", "\\n")
                 + '" with title "Stage Weaver" buttons {"OK"} default button "OK"'],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        elif sys.platform.startswith("win"):
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "Stage Weaver", 0x10)
    except Exception:
        pass
    print(message, file=sys.stderr)


# ── Entry ───────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description="Stage Weaver Open-DCC bootstrap")
    ap.add_argument("--dcc", required=True, choices=("houdini", "maya"))
    ap.add_argument("--usd", required=True)
    ap.add_argument("--dcc-exe", required=True)
    args = ap.parse_args()

    usd = Path(args.usd)
    exe = Path(args.dcc_exe)
    ext = ".hip" if args.dcc == "houdini" else ".ma"

    tmp_dir = Path(tempfile.gettempdir()) / "stageweaver_open"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out = tmp_dir / (usd.stem + ext)

    try:
        bootstrap(args.dcc, exe, usd, out)
    except Exception as exc:
        alert(f"Stage Weaver: failed to prepare the {args.dcc} session.\n\n{exc}")
        return 2

    subprocess.Popen([str(exe), str(out)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
