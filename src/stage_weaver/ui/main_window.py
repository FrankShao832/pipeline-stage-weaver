"""StageWeaver — main window (three-pane skeleton + status bar).

Layout (per user decision 2026-08-10):
    Left:   Preview
    Center: Manifest  (ActionBar buttons pinned at its bottom)
    Right:  Shot List
    Bottom: Status bar (QMainWindow statusBar)
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStatusBar, QWidget

from stage_weaver import __version__
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel
from stage_weaver.ui.widgets.preview_panel import PreviewPanel
from stage_weaver.ui.widgets.shot_list import ShotListPanel

WINDOW_BG = "#1b1e24"
STATUS_BG = "#232733"
STATUS_FG = "#9aa4b2"


class MainWindow(QMainWindow):
    """StageWeaver main window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"StageWeaver v{__version__}")
        self.resize(1200, 700)
        self.setMinimumSize(900, 560)

        central = QWidget()
        central.setObjectName("central")
        central.setStyleSheet(f"#central {{ background: {WINDOW_BG}; }}")

        layout = QHBoxLayout(central)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        self.preview_panel = PreviewPanel()
        self.manifest_panel = ManifestPanel()
        self.shot_list_panel = ShotListPanel()

        layout.addWidget(self.preview_panel, 3)
        layout.addWidget(self.manifest_panel, 4)
        layout.addWidget(self.shot_list_panel, 3)

        self.setCentralWidget(central)

        # Status bar (bottom)
        status = QStatusBar()
        status.setStyleSheet(
            f"QStatusBar {{ background: {STATUS_BG}; color: {STATUS_FG}; }}"
        )
        self.setStatusBar(status)
        status.showMessage("Ready")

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
