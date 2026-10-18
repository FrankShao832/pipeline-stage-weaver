"""Manifest panel — center pane.

Shows the current shot's asset manifest (asset table + status badges);
the ActionBar (operation buttons) is pinned to the bottom of this panel.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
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
HINT_NO_ASSETS = "No published assets for this shot"


class ManifestPanel(QWidget):
    """Center pane: manifest table + ActionBar at bottom."""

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
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setShowGrid(False)
        self.table.setColumnWidth(0, 180)
        self.table.setColumnWidth(1, 80)
        self.table.setColumnWidth(2, 64)
        self.table.setColumnWidth(3, 64)
        self.table.setColumnWidth(4, 80)
        # Delegate for Status column → colored badge
        from PySide6.QtWidgets import QStyledItemDelegate

        self._badge_delegate = _BadgeDelegate(self.table)
        self.table.setItemDelegateForColumn(4, self._badge_delegate)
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
        Only the hint below adapts: no shot selected vs. shot without assets."""
        empty = self.model.rowCount() == 0
        self.placeholder.setText(HINT_NO_ASSETS if self._shot_loaded else HINT_NO_SHOT)
        self.placeholder.setVisible(empty)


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
