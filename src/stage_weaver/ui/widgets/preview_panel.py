"""Preview panel — left pane.

Phase 1 (Route C): Sdf prim structure tree. The tree stays visible even
with no stage (an empty grid); the "No stage yet" hint lives at the far
left of the main-window status bar (driven by MainController).
Right-click a row to copy its prim path / the artifact's file path, to open
the artifact in usdview, or to reveal it in the file manager.
Phase 2: Hydra viewport (future).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QModelIndex, QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QMenu,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from stage_weaver.core.pipeline import platform_open
from stage_weaver.ui.models.sdf_tree_model import SdfTreeModel
from stage_weaver.ui.styles.theme import Color

PANEL_BG = Color.PANEL
#: Floor for the pane: 20-character prim names ("cy_city_0010_lighting")
#: stay readable here with the Type column at content width.
MIN_PANEL_WIDTH = 330


class PreviewPanel(QWidget):
    """Left pane: prim tree of the assembled stage (empty grid until assemble)."""

    #: Transient user feedback → main window status bar (Controller-free).
    message = Signal(str)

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
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        # Column policy: prim name stretches, Type sizes to its content.
        # NOTE (2026-10-24): a fixed-width Type column was tried and made
        # elision WORSE — the real constraint is the pane width, not the
        # column, so the pane gets a minimum instead (below) and Type keeps
        # sizing to content ("Cube [ref]" stays whole).
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        # Below this the prim names elide into uselessness; the main window
        # lays the three panes out with this floor in mind.
        self.setMinimumWidth(MIN_PANEL_WIDTH)
        # Copying lives on the context menu: QTreeView already owns
        # double-click for expand/collapse, so a double-click copy would
        # fight that gesture (and stay undiscoverable).
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._on_context_menu_requested)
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
            # Column widths are owned by the resize modes above; calling
            # resizeColumnToContents here would override the stretch and push
            # the pane back into a horizontal scrollbar (fixed 2026-10-24).

    # ── Context menu (copy path) ──────────────────────────────

    def _on_context_menu_requested(self, pos: QPoint) -> None:
        index = self.tree.indexAt(pos)
        if not index.isValid():  # empty grid — nothing to copy
            return
        menu = self.build_context_menu(index)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def build_context_menu(self, index: QModelIndex) -> QMenu:
        """Right-click menu for one row (public: the test seam for its actions).

        Copying is per row; opening/revealing acts on the artifact behind the
        tree, so those two are enabled purely by file availability.
        """
        menu = QMenu(self.tree)
        prim_act = menu.addAction("Copy Prim Path")
        prim_act.setEnabled(bool(self.model.path_for(index)))
        prim_act.triggered.connect(lambda: self.copy_prim_path(index))
        file_act = menu.addAction("Copy File Path")
        file_act.setEnabled(bool(self.model.file_path()))
        file_act.triggered.connect(self.copy_file_path)

        menu.addSeparator()
        artifact = self.model.file_path()
        on_disk = bool(artifact) and Path(artifact).exists()

        usd_act = menu.addAction("Open in usdview")
        usd_act.setEnabled(on_disk and platform_open.find_usdview() is not None)
        usd_act.triggered.connect(self.open_artifact_in_usdview)
        reveal_act = menu.addAction(platform_open.reveal_label())
        reveal_act.setEnabled(on_disk)
        reveal_act.triggered.connect(self.reveal_artifact)
        return menu

    def copy_prim_path(self, index: QModelIndex) -> str:
        """Copy a row's composed prim path; returns what was copied."""
        text = self.model.path_for(index)
        if text:
            self._copy(text)
        return text

    def copy_file_path(self) -> str:
        """Copy the artifact's absolute file path; returns what was copied."""
        text = self.model.file_path()
        if text:
            self._copy(text)
        return text

    def open_artifact_in_usdview(self) -> tuple[bool, str]:
        """Launch usdview on the artifact (result echoed to the status bar)."""
        ok, msg = platform_open.open_in_usdview(self.model.file_path())
        self.message.emit(msg)
        return ok, msg

    def reveal_artifact(self) -> tuple[bool, str]:
        """Reveal the artifact in the platform file manager."""
        ok, msg = platform_open.reveal(self.model.file_path())
        self.message.emit(msg)
        return ok, msg

    def _copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.message.emit(f"Copied: {text}")
