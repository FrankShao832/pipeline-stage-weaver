"""StageWeaver — entry point.

Run directly for verification:
    ./env/bin/python src/stage_weaver/main.py              # launch UI
    ./env/bin/python src/stage_weaver/main.py --smoke-test # auto-quit after window creation
    ./env/bin/python src/stage_weaver/main.py --version

After `pip install -e .`, use the entry point (ADR-004 dual personality):
    ./env/bin/stage-weaver
    stage-weaver assemble ...   # headless CLI (cli.py TBD)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow direct execution (python src/stage_weaver/main.py)
SRC = Path(__file__).resolve().parent.parent
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
# config package lives at the repo root (alongside src/); expose it for
# the installed entry point too (config.settings used by core services).
ROOT = SRC.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stage_weaver import __version__  # noqa: E402


def default_reader():
    """Catalog reader for a GUI launch: PostgreSQL when reachable, Mock otherwise.

    The factory already mirrors the Asset Manager pattern (DB ↔ Mock) and
    falls back to Mock on its own. Hard-wiring Mock here made a desktop launch
    show fake publish paths while the real catalog was available.
    """
    from stage_weaver.dal.asset_reader import create_asset_reader

    return create_asset_reader(prefer_db=True)


def run_gui(smoke_test: bool = False, reader=None) -> int:
    """Launch the StageWeaver GUI (standalone Qt process)."""
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from stage_weaver.ui.main_window import MainWindow

    if reader is None:
        reader = default_reader()

    app = QApplication(sys.argv)
    window = MainWindow(reader=reader)
    window.show()

    if smoke_test:
        # Smoke test: quit right after the window is created
        QTimer.singleShot(200, app.quit)

    return app.exec()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # ADR-004 dual personality: headless CLI subcommands first
    if argv and argv[0] in ("assemble", "history", "pin"):
        from stage_weaver.cli import main as cli_main

        return cli_main(argv)

    parser = argparse.ArgumentParser(
        prog="stage-weaver",
        description="StageWeaver — Shot assembler (compose shot.usda from asset manifest)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="create the window then quit immediately (for verification)",
    )
    args = parser.parse_args(argv)
    return run_gui(smoke_test=args.smoke_test)


if __name__ == "__main__":
    sys.exit(main())
