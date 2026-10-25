"""Asset manifest table model (QAbstractTableModel).

Columns: Name | Type | Version | Latest | Status | Path
Status derived: version < latest → outdated; file missing → missing (P2+).
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from stage_weaver.core.domain.assembly import AssetRef

COLUMNS = ["Name", "Type", "Version", "Latest", "Status", "Path"]


class ManifestModel(QAbstractTableModel):
    """Manifest rows for the current shot."""

    def __init__(self, reader=None, parent=None) -> None:
        super().__init__(parent)
        self._reader = reader
        self._refs: list[AssetRef] = []
        self._latest: dict[int, int] = {}

    # ── Public API ────────────────────────────────────────────

    def set_assets(self, refs: list[AssetRef]) -> None:
        """Replace manifest rows with the given asset refs."""
        self.beginResetModel()
        self._refs = list(refs)
        self._latest = {}
        if self._reader is not None:
            for ref in refs:
                self._latest[ref.id] = self._reader.get_latest_version(ref.id)
        self.endResetModel()

    def status_of(self, ref: AssetRef) -> str:
        """ok / outdated / missing for a ref.

        P1: version comparison only (file check arrives with P2 path specs,
        which introduces FileMissing as a real status).
        """
        latest = self._latest.get(ref.id, ref.version_num)
        if ref.version_num < latest:
            return "outdated"
        return "ok"

    def refs(self) -> list[AssetRef]:
        return list(self._refs)

    def ref_at(self, row: int) -> AssetRef | None:
        if 0 <= row < len(self._refs):
            return self._refs[row]
        return None

    # ── Qt model interface ─────────────────────────────────────

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._refs)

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
        ref = self._refs[index.row()]
        col = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return ref.name
            if col == 1:
                return ref.asset_type
            if col == 2:
                return f"v{ref.version_num:03d}"
            if col == 3:
                latest = self._latest.get(ref.id, ref.version_num)
                return f"v{latest:03d}"
            if col == 4:
                return self.status_of(ref)
            if col == 5:
                return ref.file_path
        if role == Qt.ItemDataRole.ToolTipRole:
            # Paths and names elide in a narrow pane — the tooltip is where the
            # full value stays reachable (column policy, 2026-10-24).
            if col == 5:
                return ref.file_path or "no published file on record"
            if col == 0:
                return ref.name
            return self.data(index, Qt.ItemDataRole.DisplayRole)
        if role == Qt.ItemDataRole.TextAlignmentRole and col in (2, 3, 4):
            return int(Qt.AlignmentFlag.AlignCenter)
        return None
