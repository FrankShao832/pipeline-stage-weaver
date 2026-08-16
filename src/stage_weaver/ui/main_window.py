"""StageWeaver — main window (three-pane + status bar).

Layout (per user decision 2026-08-10):
    Left:   Preview (Sdf tree)
    Center: Manifest (ActionBar buttons pinned at its bottom)
    Right:  Shot List
    Bottom: Status bar (QMainWindow statusBar)

Signal routing is centralized in MainController (no widget-to-widget calls).
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QMainWindow, QStatusBar, QWidget

from stage_weaver import __version__
from stage_weaver.controller.main_controller import MainController
from stage_weaver.ui.styles.theme import master_stylesheet
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel
from stage_weaver.ui.widgets.preview_panel import PreviewPanel
from stage_weaver.ui.widgets.shot_list import ShotListPanel


class MainWindow(QMainWindow):
    """StageWeaver main window."""

    def __init__(
        self,
        reader=None,
        assembler=None,
        parent: QWidget | None = None,
    ) -> None:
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

        # Central controller: dependency injection + signal routing
        self.controller = MainController(self, reader=reader, assembler=assembler)
        self.controller.connect()
