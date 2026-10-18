"""Preview panel — left pane.

Phase 1 (Route C): Sdf prim structure tree + empty state.
Phase 2: Hydra viewport (future).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QTreeView, QVBoxLayout, QWidget

from stage_weaver.ui.models.sdf_tree_model import SdfTreeModel
from stage_weaver.ui.styles.theme import Color

PANEL_BG = Color.PANEL
TITLE_COLOR = Color.TEXT_DIM
PLACEHOLDER_COLOR = Color.TEXT_FAINT


class PreviewPanel(QWidget):
    """Left pane: prim tree of the assembled stage (empty state until assemble)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(f"#panel {{ background: {PANEL_BG}; border-radius: 6px; }}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        title = QLabel("Preview")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        self.tree = QTreeView()
        self.tree.setObjectName("sdfTree")
        self.model = SdfTreeModel(self)
        self.tree.setModel(self.model)
        # Two columns (Prim | Type): keep the header visible so the composed
        # type + [ref] marker is legible at a glance.
        self.tree.setHeaderHidden(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        layout.addWidget(self.tree, stretch=1)

        self.placeholder = QLabel("No stage yet — run Assemble on a shot")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet(f"color: {PLACEHOLDER_COLOR}; font-size: 12px;")
        layout.addWidget(self.placeholder)

        self._update_empty_state()

    # ── Public ────────────────────────────────────────────────

    def set_stage(self, stage) -> None:
        """Feed an assembled stage into the tree (None clears)."""
        self.model.set_stage(stage)
        self._update_empty_state()
        if stage is not None:
            self.tree.expandAll()
            self.tree.resizeColumnToContents(0)
            self.tree.resizeColumnToContents(1)

    def _update_empty_state(self) -> None:
        has = self.model.has_stage()
        self.tree.setVisible(has)
        self.placeholder.setVisible(not has)
