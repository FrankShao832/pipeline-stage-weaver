"""StageWeaver — main window (three-pane + status bar).

Layout (per user decision 2026-08-10, + W5.1 PathBar):
    Top:    PathBar (Show ▸ Seq ▸ Shot breadcrumb — click to navigate)
    Below:  Left: Preview (Sdf tree) | Center: Manifest | Right: Shot List
    Bottom: Status bar (QMainWindow statusBar)

Signal routing is centralized in MainController (no widget-to-widget calls).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from stage_weaver import __version__
from stage_weaver.controller.main_controller import MainController
from stage_weaver.ui.styles.theme import master_stylesheet
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel
from stage_weaver.ui.widgets.path_bar import PathBar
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

        outer = QVBoxLayout(central)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        # W5.1: breadcrumb path bar across the top (USD Manager address-bar model).
        self.path_bar = PathBar()

        panes = QWidget()
        layout = QHBoxLayout(panes)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.reader = reader
        self.preview_panel = PreviewPanel()
        self.manifest_panel = ManifestPanel(reader=reader)
        self.shot_list_panel = ShotListPanel(reader)

        layout.addWidget(self.preview_panel, 3)
        layout.addWidget(self.manifest_panel, 4)
        layout.addWidget(self.shot_list_panel, 3)

        outer.addWidget(self.path_bar)
        outer.addWidget(panes, 1)

        self.setCentralWidget(central)

        # Status bar (bottom)
        status = QStatusBar()
        self.setStatusBar(status)
        # Leftmost: preview empty-state hint ("No stage yet"). Normal
        # widgets are hidden while a timed showMessage() is on screen and
        # reappear on expiry, so transient feedback always wins.
        self.preview_hint = QLabel("")
        status.addWidget(self.preview_hint)
        # Persistent centered hint (e.g. empty manifest).
        self.status_hint = QLabel("")
        self.status_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status.addWidget(self.status_hint, 1)
        status.showMessage("Ready")

        # Panel feedback (copy / open / reveal) → status bar. Panels stay
        # controller-free: they emit `message`, the window decides where it goes.
        for panel in (self.preview_panel, self.manifest_panel, self.shot_list_panel):
            panel.message.connect(
                lambda text: self.statusBar().showMessage(text, 4000)
            )

        # Central controller: dependency injection + signal routing
        self.controller = MainController(self, reader=reader, assembler=assembler)
        self.controller.connect()

    def set_status_hint(self, text: str) -> None:
        """Set the persistent centered status-bar hint ('' hides it)."""
        self.status_hint.setText(text)

    def set_preview_hint(self, text: str) -> None:
        """Set the far-left preview empty-state hint ('' hides it)."""
        self.preview_hint.setText(text)
