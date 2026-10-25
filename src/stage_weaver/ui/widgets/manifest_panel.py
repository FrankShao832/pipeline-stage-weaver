"""Manifest panel — center pane.

Shows the current shot's asset manifest (asset table + status badges);
the ActionBar (operation buttons) is pinned to the bottom of this panel.

Column policy (shared by all three panes): one column stretches, the rest
size to their content, long text elides instead of wrapping, and every cell
has a full-text tooltip. Files paths elide in the MIDDLE here so both the
publish root and the leaf name stay readable.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QMenu,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from stage_weaver.ui.models.manifest_model import ManifestModel
from stage_weaver.ui.styles.theme import Color
from stage_weaver.ui.widgets.action_bar import ActionBar
from stage_weaver.ui.widgets.status_badge import StatusBadge

PANEL_BG = Color.PANEL
TITLE_COLOR = Color.TEXT_DIM
PLACEHOLDER_COLOR = Color.TEXT_FAINT
HINT_NO_SHOT = "Select a shot to load its asset manifest"


class ManifestPanel(QWidget):
    """Center pane: manifest table + ActionBar at bottom."""

    #: Transient user feedback → main window status bar.
    message = Signal(str)

    def __init__(self, reader=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._reader = reader
        self.setObjectName("panel")
        self.setStyleSheet(f"#panel {{ background: {PANEL_BG}; border-radius: 6px; }}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        title = QLabel("Manifest")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        self.model = ManifestModel(reader)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        # Never wrap: a wrapped path doubles the row height and still scrolls.
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        # Type | Version | Latest | Status → size to content;
        # Name + Path → SHARE the slack. Two stretch columns keep the table
        # fully fluid: at the widest they both grow, at the narrowest they
        # elide instead of pushing a horizontal scrollbar (2026-10-24).
        for col in (1, 2, 3, 4):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)

        # Delegate for Status column → colored badge; Path → middle elide.
        self._badge_delegate = _BadgeDelegate(self.table)
        self.table.setItemDelegateForColumn(4, self._badge_delegate)
        self.table.setItemDelegateForColumn(5, _PathDelegate(self.table))

        # Same right-click affordance as the preview tree (copy what's shown).
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu_requested)
        layout.addWidget(self.table, stretch=1)

        self.placeholder = QLabel(HINT_NO_SHOT)
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet(f"color: {PLACEHOLDER_COLOR}; font-size: 12px;")
        layout.addWidget(self.placeholder)

        self.action_bar = ActionBar()
        layout.addWidget(self.action_bar)

        self._shot_loaded = False
        self._update_empty_state()

    # ── Public ────────────────────────────────────────────────

    def set_shot_assets(self, refs) -> None:
        """Populate the manifest for a shot (list of AssetRef)."""
        self._shot_loaded = True
        self.model.set_assets(refs)
        self._update_empty_state()

    def clear(self) -> None:
        self._shot_loaded = False
        self.model.set_assets([])
        self._update_empty_state()

    def _update_empty_state(self) -> None:
        """The table is never hidden — an empty shot shows an empty grid.
        The in-panel hint only covers 'no shot selected'; 'no published
        assets' is a persistent centered hint in the status bar instead."""
        self.placeholder.setVisible(
            self.model.rowCount() == 0 and not self._shot_loaded
        )

    # ── Context menu (copy) ───────────────────────────────────

    def _on_context_menu_requested(self, pos: QPoint) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        self.build_context_menu(index).exec(
            self.table.viewport().mapToGlobal(pos)
        )

    def build_context_menu(self, index: QModelIndex) -> QMenu:
        """Right-click menu for one manifest row (test seam for its actions)."""
        menu = QMenu(self.table)
        row = index.row()
        ref = self.model.ref_at(row)

        name_act = menu.addAction("Copy Asset Name")
        name_act.setEnabled(ref is not None)
        name_act.triggered.connect(lambda: self.copy_asset_name(row))

        path_act = menu.addAction("Copy File Path")
        # Seeded rows can carry no file at all — don't offer a dead copy.
        path_act.setEnabled(bool(ref and ref.file_path))
        path_act.triggered.connect(lambda: self.copy_file_path(row))
        return menu

    def copy_asset_name(self, row: int) -> str:
        ref = self.model.ref_at(row)
        text = ref.name if ref else ""
        if text:
            self._copy(text)
        return text

    def copy_file_path(self, row: int) -> str:
        ref = self.model.ref_at(row)
        text = ref.file_path if ref else ""
        if text:
            self._copy(text)
        return text

    def _copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.message.emit(f"Copied: {text}")


class _PathDelegate(QStyledItemDelegate):
    """Path column: elide in the MIDDLE (both the root and the leaf matter)."""

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)
        option.textElideMode = Qt.TextElideMode.ElideMiddle


class _BadgeDelegate(QStyledItemDelegate):
    """Render the Status column as a colored badge chip."""

    _COLORS = {
        "ok": (Color.OK, "#10241b"),
        "outdated": (Color.WARNING, "#2a2110"),
        "missing": (Color.ERROR, "#2a1512"),
    }

    def paint(self, painter, option, index) -> None:
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor

        text = str(index.data(Qt.ItemDataRole.DisplayRole))
        fg, bg = self._COLORS.get(text, (Color.TEXT_FAINT, Color.PANEL_ALT))
        painter.save()
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        rect = option.rect.adjusted(4, 3, -4, -3)
        radius = rect.height() / 2
        painter.setBrush(QColor(bg))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(rect), radius, radius)
        painter.setPen(QColor(fg))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def sizeHint(self, option, index):
        return super().sizeHint(option, index)
