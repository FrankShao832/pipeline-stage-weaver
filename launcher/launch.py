#!/usr/bin/env python3
"""Cross-platform launcher for Stage Weaver.

Locates the project-scoped env and execs the `stage-weaver` entry point.
Pure stdlib (Python 3.8+) so the per-platform desktop shells can delegate
all logic here:

    macOS   Stage Weaver.app/Contents/MacOS/stage-weaver  -> launch.py
    Linux   Stage Weaver.desktop  Exec=/usr/bin/python3 launch.py
    Windows StageWeaver.bat -> pythonw launch.py

Layout expectation (relative to this file):

    <project root>/launcher/launch.py
    <project root>/env/bin/python            (macOS / Linux)
    <project root>/env/Scripts/pythonw.exe   (Windows)

Design rules:
- No hard-coded machine paths: the project root is derived from __file__,
  so the same tree works under /Volumes/Development/... (Mac) and
  /srv/share/dev/... (Linux mirror).
- Desktop launch must never fail silently: if the env or interpreter is
  missing, a GUI alert is raised (osascript / zenity / Win32 MessageBox).
- On Unix the launcher replaces itself with the entry point via os.execv
  so no intermediate python process lingers.
"""

import os
import subprocess
import sys
from pathlib import Path

APP_NAME = "Stage Weaver"


def project_root() -> Path:
    """Project root = parent of the launcher/ directory containing this file."""
    return Path(__file__).resolve().parents[1]


def env_python(root: Path):
    """Return the project env interpreter path, or None if missing."""
    if os.name == "nt":
        candidates = [
            root / "env" / "Scripts" / "pythonw.exe",
            root / "env" / "Scripts" / "python.exe",
        ]
    else:
        candidates = [root / "env" / "bin" / "python"]
    for c in candidates:
        if c.exists():
            return c
    return None


def entry_script(root: Path):
    """Return the installed console entry point, or None if not installed."""
    if os.name == "nt":
        candidates = [
            root / "env" / "Scripts" / "stage-weaver.exe",
            root / "env" / "Scripts" / "stage-weaver.py",
        ]
    else:
        candidates = [root / "env" / "bin" / "stage-weaver"]
    for c in candidates:
        if c.exists():
            return c
    return None


def alert(message: str) -> None:
    """Best-effort GUI alert when launched from a desktop shell."""
    try:
        if sys.platform == "darwin":
            msg = message.replace('"', "'").replace("\n", "\\n")
            subprocess.run(
                ["osascript", "-e",
                 'display dialog "' + msg + '" with title "'
                 + APP_NAME + '" buttons {"OK"} default button "OK"'],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        elif os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)
        else:
            subprocess.run(
                ["zenity", "--error", "--no-wrap", "--text", message],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass  # headless box: no GUI alert possible
    print("[%s] %s" % (APP_NAME, message), file=sys.stderr)


def build_command(root: Path):
    """Assemble the launch command line for this machine."""
    exe = env_python(root)
    if exe is None:
        return None
    entry = entry_script(root)
    if entry is not None:
        return [str(entry)]
    # Fallback: run the package entry script directly with the env python.
    return [str(exe), str(root / "src" / "stage_weaver" / "main.py")]


def main() -> int:
    root = project_root()

    if not (root / "env").is_dir():
        alert(
            "Stage Weaver project env not found.\n\n"
            "Is the project volume mounted?\nExpected: %s" % (root / "env")
        )
        return 1

    cmd = build_command(root)
    if cmd is None:
        alert(
            "Python interpreter missing inside the project env.\n\n"
            "Expected: %s" % (root / "env" / ("Scripts" if os.name == "nt" else "bin"))
        )
        return 1

    argv = cmd + sys.argv[1:]

    if os.name != "nt":
        # Replace this process with the real app (clean signal/Dock behaviour).
        try:
            os.execv(argv[0], argv)
        except OSError as exc:
            alert("Failed to launch Stage Weaver:\n%s" % exc)
            return 1

    # Windows (no usable os.execv for GUI apps): spawn and relay the exit code.
    try:
        return subprocess.call(argv)
    except OSError as exc:
        alert("Failed to launch Stage Weaver:\n%s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
