"""Manifest panel — center pane.

Shows the current shot's asset manifest (asset list + versions); the ActionBar
(operation buttons) is pinned to the bottom of this panel.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from stage_weaver.ui.widgets.action_bar import ActionBar

PANEL_BG = "#232733"
TITLE_COLOR = "#9aa4b2"
PLACEHOLDER_COLOR = "#5f6b7a"


class ManifestPanel(QWidget):
    """Center pane: manifest placeholder + ActionBar at bottom."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("manifestPanel")
        self.setStyleSheet(
            f"#manifestPanel {{ background: {PANEL_BG}; border-radius: 4px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        title = QLabel("Manifest")
        title.setStyleSheet(
            f"color: {TITLE_COLOR}; font-size: 12px; font-weight: 600;"
        )
        layout.addWidget(title)

        placeholder = QLabel("Asset list & versions of the current shot")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet(f"color: {PLACEHOLDER_COLOR}; font-size: 12px;")
        layout.addWidget(placeholder, stretch=1)

        self.action_bar = ActionBar()
        layout.addWidget(self.action_bar)
