"""Sdf prim tree model — wraps a Usd.Stage as a QAbstractItemModel.

P1: model + empty state (no stage yet); P2: fed by the real assembled stage.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt

try:
    from pxr import Sdf, Usd
except ImportError:  # pragma: no cover — usd-core required by project deps
    Usd = None
    Sdf = None


class _PrimNode:
    """Lightweight tree node wrapping a Usd.Prim."""

    __slots__ = ("prim", "children")

    def __init__(self, prim) -> None:
        self.prim = prim
        self.children: list[_PrimNode] = []


class SdfTreeModel(QAbstractItemModel):
    """Hierarchical model of a Usd stage's prim tree."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stage = None
        self._root = None

    # ── Public API ────────────────────────────────────────────

    def set_stage(self, stage) -> None:
        """Set (or clear, with None) the stage shown in the tree."""
        self.beginResetModel()
        self._stage = stage
        self._root = self._build(stage) if stage is not None else None
        self.endResetModel()

    def stage(self):
        return self._stage

    def has_stage(self) -> bool:
        return self._stage is not None

    def prim_at(self, index: QModelIndex):
        if not index.isValid() or self._root is None:
            return None
        node = index.internalPointer()
        return node.prim if node else None

    # ── Qt model interface ─────────────────────────────────────

    def index(self, row: int, column: int, parent: QModelIndex = QModelIndex()) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        node = self._node_for_parent(parent)
        if node is None or row >= len(node.children):
            return QModelIndex()
        return self.createIndex(row, column, node.children[row])

    def parent(self, index: QModelIndex) -> QModelIndex:
        if not index.isValid():
            return QModelIndex()
        node = index.internalPointer()
        if node is None:
            return QModelIndex()
        prim = node.prim
        parent_prim = prim.GetParent()
        if parent_prim.IsValid() is False or parent_prim.GetPath() == Sdf.Path.absoluteRootPath():
            return QModelIndex()
        # Find the parent node within our tree
        parent_node = self._find_node(self._root, parent_prim)
        if parent_node is None:
            return QModelIndex()
        grand = parent_node.prim.GetParent()
        if grand.IsValid() is False:
            return QModelIndex()
        gp_node = self._find_node(self._root, grand)
        if gp_node is None:
            return QModelIndex()
        try:
            row = gp_node.children.index(parent_node)
        except ValueError:
            return QModelIndex()
        return self.createIndex(row, 0, parent_node)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        node = self._node_for_parent(parent)
        return 0 if node is None else len(node.children)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 1

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        node = index.internalPointer()
        if node is None:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return node.prim.GetName()
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(node.prim.GetTypeName()) if node.prim.IsValid() else ""
        return None

    # ── Internals ─────────────────────────────────────────────

    def _node_for_parent(self, parent: QModelIndex) -> _PrimNode | None:
        if not parent.isValid():
            return self._root
        node = parent.internalPointer()
        return node if isinstance(node, _PrimNode) else None

    def _build(self, stage) -> _PrimNode:
        root = _PrimNode(None)
        pseudo = stage.GetPseudoRoot()
        for prim in pseudo.GetChildren():
            root.children.append(self._build_node(prim))
        return root

    def _build_node(self, prim) -> _PrimNode:
        node = _PrimNode(prim)
        for child in prim.GetChildren():
            node.children.append(self._build_node(child))
        return node

    def _find_node(self, node: _PrimNode | None, prim) -> _PrimNode | None:
        if node is None:
            return None
        if node.prim is not None and node.prim.GetPath() == prim.GetPath():
            return node
        for child in node.children:
            found = self._find_node(child, prim)
            if found is not None:
                return found
        return None
