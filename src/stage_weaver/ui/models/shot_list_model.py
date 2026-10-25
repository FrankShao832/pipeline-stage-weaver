"""Shot list table model (QAbstractTableModel) over a catalog reader."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

COLUMNS = ["Shot", "Frame Range", "Status"]


class ShotListModel(QAbstractTableModel):
    """Shots of the selected show/sequence.

    Data comes from an `AssetCatalogReader` (Mock in P1, PostgreSQL from P3).
    """

    def __init__(self, reader, parent=None) -> None:
        super().__init__(parent)
        self._reader = reader
        self._shots: list[dict] = []

    # ── Public API ────────────────────────────────────────────

    def set_show_seq(self, show: str | None, seq: str | None) -> None:
        """Reload shots for a show/seq; clear when either is missing."""
        self.beginResetModel()
        self._shots = []
        if show and seq:
            self._shots = self._reader.list_shots(show, seq)
        self.endResetModel()

    def shot_at(self, row: int) -> dict | None:
        if 0 <= row < len(self._shots):
            return self._shots[row]
        return None

    # ── Qt model interface ─────────────────────────────────────

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._shots)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return COLUMNS[section]
        return section + 1

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        shot = self._shots[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return shot.get("name", "")
            if col == 1:
                return f"{shot.get('frame_start', '')}–{shot.get('frame_end', '')}"
            if col == 2:
                # Placeholder until PinService exists (P2); real status in W1.4
                return ""
        if role == Qt.ItemDataRole.ToolTipRole:
            # Shot names elide in a narrow pane; keep the full name reachable.
            name = shot.get("name", "")
            span = f"{shot.get('frame_start', '')}–{shot.get('frame_end', '')}"
            return f"{name}\nFrames {span}"
        if role == Qt.ItemDataRole.ForegroundRole and col == 0:
            return Qt.GlobalColor.white
        return None
