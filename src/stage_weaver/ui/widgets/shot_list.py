"""Shot list panel — right pane.

Show/Seq filters + search + shot list with status badges (assembled / outdated).
Data source: DB (PostgreSQL), not file system.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

PANEL_BG = "#232733"
TITLE_COLOR = "#9aa4b2"
PLACEHOLDER_COLOR = "#5f6b7a"


class ShotListPanel(QWidget):
    """Right pane: shot list placeholder (DB driven)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("shotListPanel")
        self.setStyleSheet(
            f"#shotListPanel {{ background: {PANEL_BG}; border-radius: 4px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        title = QLabel("Shot List")
        title.setStyleSheet(
            f"color: {TITLE_COLOR}; font-size: 12px; font-weight: 600;"
        )
        layout.addWidget(title)

        placeholder = QLabel("Shots of the current show / sequence")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet(f"color: {PLACEHOLDER_COLOR}; font-size: 12px;")
        layout.addWidget(placeholder, stretch=1)
