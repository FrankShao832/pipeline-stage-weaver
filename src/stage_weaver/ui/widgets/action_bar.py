"""Action bar — operation buttons pinned to the bottom of the manifest panel.

Buttons: Assemble (primary) | Update Version | Open DCC | View References | History.
View References is a TD feature, kept visually separated (pushed right).

Styling lives in the theme (`QPushButton#primary` / plain `QPushButton`), not
in per-widget stylesheets: an inline `setStyleSheet` on the button would
shadow the app stylesheet *and* drop its :hover / :pressed rules — which is
exactly how these buttons once lost their hover/press feedback.
"""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget


class ActionBar(QWidget):
    """Operation buttons row."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        # Primary action — themed via QPushButton#primary (hover/pressed).
        self.btn_assemble = QPushButton("Assemble")
        self.btn_assemble.setObjectName("primary")

        # Secondary actions — themed via the base QPushButton rules.
        self.btn_update = QPushButton("Update Version")
        self.btn_open_dcc = QPushButton("Open DCC")

        # TD features, pushed to the right
        self.btn_references = QPushButton("View References")
        self.btn_history = QPushButton("History")

        layout.addWidget(self.btn_assemble)
        layout.addWidget(self.btn_update)
        layout.addWidget(self.btn_open_dcc)
        layout.addStretch()
        layout.addWidget(self.btn_references)
        layout.addWidget(self.btn_history)
