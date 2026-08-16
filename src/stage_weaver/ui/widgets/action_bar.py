"""Action bar — operation buttons pinned to the bottom of the manifest panel.

Buttons: Assemble (primary) | Update Version | Open DCC | View References | History.
View References is a TD feature, kept visually separated (pushed right).
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

ASSEMBLE_BG = "#7ad0ac"
ASSEMBLE_FG = "#10241c"
BTN_FG = "#c6cfd8"
BTN_BORDER = "#3a4450"


class ActionBar(QWidget):
    """Operation buttons row."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        # Primary action
        self.btn_assemble = QPushButton("Assemble")
        self.btn_assemble.setStyleSheet(
            f"QPushButton {{ background: {ASSEMBLE_BG}; color: {ASSEMBLE_FG};"
            f" border: none; padding: 6px 16px; font-weight: 600; }}"
        )

        # Secondary actions
        self.btn_update = QPushButton("Update Version")
        self.btn_open_dcc = QPushButton("Open DCC")

        # TD features, pushed to the right
        self.btn_references = QPushButton("View References")
        self.btn_history = QPushButton("History")

        for btn in (
            self.btn_update,
            self.btn_open_dcc,
            self.btn_references,
            self.btn_history,
        ):
            btn.setStyleSheet(
                f"QPushButton {{ background: #232733; color: {BTN_FG};"
                f" border: 1px solid {BTN_BORDER}; padding: 6px 12px; }}"
            )

        layout.addWidget(self.btn_assemble)
        layout.addWidget(self.btn_update)
        layout.addWidget(self.btn_open_dcc)
        layout.addStretch()
        layout.addWidget(self.btn_references)
        layout.addWidget(self.btn_history)
