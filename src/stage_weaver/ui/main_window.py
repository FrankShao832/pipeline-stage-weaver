"""StageWeaver — main window (three-pane + status bar).

Layout (per user decision 2026-08-10):
    Left:   Preview (Sdf tree)
    Center: Manifest (ActionBar buttons pinned at its bottom)
    Right:  Shot List
    Bottom: Status bar (QMainWindow statusBar)
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStatusBar, QWidget

from stage_weaver import __version__
from stage_weaver.ui.styles.theme import master_stylesheet
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel
from stage_weaver.ui.widgets.preview_panel import PreviewPanel
from stage_weaver.ui.widgets.shot_list import ShotListPanel


class MainWindow(QMainWindow):
    """StageWeaver main window."""

    def __init__(self, reader=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"StageWeaver v{__version__}")
        self.resize(1200, 700)
        self.setMinimumSize(900, 560)
        self.setStyleSheet(master_stylesheet())

        central = QWidget()
        central.setObjectName("central")

        layout = QHBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        self.reader = reader
        self.preview_panel = PreviewPanel()
        self.manifest_panel = ManifestPanel(reader=reader)
        self.shot_list_panel = ShotListPanel(reader)

        layout.addWidget(self.preview_panel, 3)
        layout.addWidget(self.manifest_panel, 4)
        layout.addWidget(self.shot_list_panel, 3)

        self.setCentralWidget(central)

        # Status bar (bottom)
        status = QStatusBar()
        self.setStatusBar(status)
        status.showMessage("Ready")

        # Wire shot selection → manifest (full controller wiring in W1.4)
        self.shot_list_panel.shot_selected.connect(self._on_shot_selected)

        # Minimal wiring so buttons give feedback (real logic comes later)
        bar = self.manifest_panel.action_bar
        bar.btn_assemble.clicked.connect(
            lambda: status.showMessage("Assemble — not implemented yet", 3000)
        )
        bar.btn_update.clicked.connect(
            lambda: status.showMessage("Update Version — not implemented yet", 3000)
        )
        bar.btn_open_dcc.clicked.connect(
            lambda: status.showMessage("Open DCC — not implemented yet", 3000)
        )
        bar.btn_references.clicked.connect(
            lambda: status.showMessage("View References — TD feature, not implemented yet", 3000)
        )
        bar.btn_history.clicked.connect(
            lambda: status.showMessage("History — not implemented yet", 3000)
        )

    # ── Slots ────────────────────────────────────────────────

    def _on_shot_selected(self, show: str, seq: str, shot: str) -> None:
        """Load the selected shot's assets into the manifest."""
        if self.reader is None or not (show and seq and shot):
            self.manifest_panel.clear()
            return
        try:
            refs = self.reader.list_assets_by_shot(show, seq, shot)
        except Exception as exc:  # reader may lack the method (older mocks)
            self.manifest_panel.clear()
            self.statusBar().showMessage(f"Manifest load failed: {exc}", 4000)
            return
        self.manifest_panel.set_shot_assets(refs)
