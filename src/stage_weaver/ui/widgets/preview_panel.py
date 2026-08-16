"""Preview panel — left pane.

Phase 1 (Route C): Sdf prim structure tree + thumbnails; Phase 2: Hydra viewport.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

PANEL_BG = "#232733"
TITLE_COLOR = "#9aa4b2"
PLACEHOLDER_COLOR = "#5f6b7a"


class PreviewPanel(QWidget):
    """Left pane: assembly result preview (placeholder for Sdf tree)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("previewPanel")
        self.setStyleSheet(
            f"#previewPanel {{ background: {PANEL_BG}; border-radius: 4px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        title = QLabel("Preview")
        title.setStyleSheet(
            f"color: {TITLE_COLOR}; font-size: 12px; font-weight: 600;"
        )
        layout.addWidget(title)

        placeholder = QLabel("Sdf prim structure of the assembled stage")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet(f"color: {PLACEHOLDER_COLOR}; font-size: 12px;")
        layout.addWidget(placeholder, stretch=1)
