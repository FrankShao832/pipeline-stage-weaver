"""Main controller — dependency injection + signal routing hub.

Follows the Asset Manager pattern: widgets emit signals, the controller
decides what to do (no widget-to-widget direct coupling).
"""

from __future__ import annotations

from pathlib import Path

from stage_weaver.core.domain.assembly import AssemblySpec
from stage_weaver.core.services.mock_data import (
    MockAssetCatalogReader,
    MockAssemblyService,
)


def is_db_available() -> bool:
    """Probe whether the real asset_manager PostgreSQL DB is reachable.

    P3 will route through this; until then the UI always uses Mock.
    """
    try:
        import psycopg2

        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            dbname="asset_manager",
            user="frank",
            password="",
            connect_timeout=2,
        )
        conn.close()
        return True
    except Exception:
        return False


class MainController:
    """Wires the three panels + action bar together."""

    def __init__(self, window, reader=None, assembler=None) -> None:
        self.window = window
        self.reader = reader if reader is not None else MockAssetCatalogReader()
        self.assembler = assembler if assembler is not None else MockAssemblyService()
        self._current_shot: tuple[str, str, str] | None = None

    # ── Wiring ────────────────────────────────────────────────

    def connect(self) -> None:
        """Connect all UI signals to controller slots."""
        w = self.window
        w.shot_list_panel.shot_selected.connect(self.on_shot_selected)
        bar = w.manifest_panel.action_bar
        bar.btn_assemble.clicked.connect(self.on_assemble)
        bar.btn_update.clicked.connect(self.on_update_version)
        bar.btn_history.clicked.connect(self.on_history)
        bar.btn_open_dcc.clicked.connect(self.on_open_dcc)
        bar.btn_references.clicked.connect(self.on_view_references)

    # ── Slots ─────────────────────────────────────────────────

    def on_shot_selected(self, show: str, seq: str, shot: str) -> None:
        self._current_shot = (show, seq, shot)
        try:
            refs = self.reader.list_assets_by_shot(show, seq, shot)
        except Exception as exc:
            self.window.manifest_panel.clear()
            self._status(f"Manifest load failed: {exc}", 4000)
            return
        self.window.manifest_panel.set_shot_assets(refs)
        self._status(f"Loaded {len(refs)} assets for {shot}")

    def on_assemble(self) -> None:
        spec = self._current_spec()
        if spec is None:
            self._status("Select a shot first", 4000)
            return
        result = self.assembler.assemble(spec)
        self._status(result.summary(), 5000)
        # Refresh manifest pins after assemble (mock: no-op)
        if self._current_shot:
            self.on_shot_selected(*self._current_shot)

    def on_update_version(self) -> None:
        if self._current_shot is None:
            self._status("Select a shot first", 4000)
            return
        # P2: bump pinned versions via PinService. For now refresh manifest.
        self.on_shot_selected(*self._current_shot)
        self._status("Update Version — mock refresh (real logic in P2)")

    def on_history(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(
            self.window,
            "History",
            "Assembly history will appear here (memory-backed in P2, DB in P3).",
        )

    def on_open_dcc(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(
            self.window,
            "Open DCC",
            "DCC launching is not configured yet (P5 will integrate the launcher).",
        )

    def on_view_references(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(
            self.window,
            "View References",
            "TD feature — reference inspection is not implemented yet.",
        )

    # ── Helpers ───────────────────────────────────────────────

    def _current_spec(self) -> AssemblySpec | None:
        if self._current_shot is None:
            return None
        show, seq, shot = self._current_shot
        return AssemblySpec(show=show, seq=seq, shot=shot)

    def _status(self, message: str, timeout: int = 0) -> None:
        self.window.statusBar().showMessage(message, timeout)
