"""Last-session persistence — reopen Stage Weaver where you left off.

Stores the last assembled shot (show/seq/shot + output path) so a fresh
GUI launch can restore the working context instead of the empty state.
Pure stdlib; UI-independent so it stays unit-testable headless.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def session_path() -> Path:
    """Platform-standard per-user location for session.json.

    Honors ``STAGE_WEAVER_SESSION_DIR`` as a relocated directory
    (test isolation, portable installs); the file stays session.json
    inside it.
    """
    override = os.environ.get("STAGE_WEAVER_SESSION_DIR")
    if override:
        return Path(override) / "session.json"
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform.startswith("win"):
        base = Path.home() / "AppData" / "Roaming"
    else:
        base = Path.home() / ".config"
    return base / "StageWeaver" / "session.json"


def save_session(data: dict) -> bool:
    """Write the session file. Best-effort: False on any IO failure."""
    try:
        p = session_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def load_session() -> dict | None:
    """Read the session file. None on missing/corrupt data."""
    try:
        data = json.loads(session_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None
