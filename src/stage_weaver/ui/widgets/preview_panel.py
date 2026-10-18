"""Preview panel — left pane.

Phase 1 (Route C): Sdf prim structure tree. The tree stays visible even
with no stage (an empty grid); the "No stage yet" hint lives at the far
left of the main-window status bar (driven by MainController).
Phase 2: Hydra viewport (future).
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QTreeView, QVBoxLayout, QWidget

from stage_weaver.ui.models.sdf_tree_model import SdfTreeModel
from stage_weaver.ui.styles.theme import Color

PANEL_BG = Color.PANEL


class PreviewPanel(QWidget):
    """Left pane: prim tree of the assembled stage (empty grid until assemble)."""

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
        layout.addWidget(self.tree, stretch=1)

    # ── Public ────────────────────────────────────────────────

    def set_stage(self, stage) -> None:
        """Feed an assembled stage into the tree (None clears → empty grid).

        The tree itself never hides — an unassembled shot shows an empty
        table; the "No stage yet" hint lives in the status bar (far left).
        """
        self.model.set_stage(stage)
        if stage is not None:
            self.tree.expandAll()
            self.tree.resizeColumnToContents(0)
            self.tree.resizeColumnToContents(1)
