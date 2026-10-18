"""Sdf prim tree model — wraps a Usd.Stage as a QAbstractItemModel.

P1: model + empty state (no stage yet); P2: fed by the real assembled stage.
P4W2 fix: prim names/types are pre-cached into plain Python strings and the
internalPointer is an int, because calling pxr C-API during QTreeView paint
segfaults under PySide6 6.11 + usd-core 26.8 (verified 2026-08-17).
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt

try:
    from pxr import Sdf, Usd
except ImportError:  # pragma: no cover — usd-core required by project deps
    Usd = None
    Sdf = None


class _Node:
    """Immutable tree node: cached prim name/type + children (int ids)."""

    __slots__ = ("name", "type_name", "is_ref", "children")

    def __init__(self, name: str, type_name: str, is_ref: bool = False) -> None:
        self.name = name
        self.type_name = type_name
        self.is_ref = is_ref
        self.children: list[_Node] = []


class SdfTreeModel(QAbstractItemModel):
    """Hierarchical model of a Usd stage's prim tree (cached, Qt-safe)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stage = None
        self._root: _Node | None = None
        self._nodes: list[_Node] = []

    # ── Public API ────────────────────────────────────────────

    def set_stage(self, stage) -> None:
        """Set (or clear, with None) the stage shown in the tree."""
        self.beginResetModel()
        self._stage = stage
        self._nodes = []
        self._root = self._build(stage) if stage is not None else None
        self.endResetModel()

    def stage(self):
        return self._stage

    def has_stage(self) -> bool:
        return self._stage is not None

    def prim_at(self, index: QModelIndex):
        """Return the Usd.Prim for an index, or None (defensive; lazy)."""
        node = self._node_at(index)
        if node is None or self._stage is None:
            return None
        path = self._path_of(node)
        if path is None:
            return None
        prim = self._stage.GetPrimAtPath(path)
        return prim if prim.IsValid() else None

    # ── Qt model interface ─────────────────────────────────────

    def index(self, row: int, column: int, parent: QModelIndex = QModelIndex()) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        node = self._node_for_parent(parent)
        if node is None or row >= len(node.children):
            return QModelIndex()
        child = node.children[row]
        return self.createIndex(row, column, self._nodes.index(child))

    def parent(self, index: QModelIndex) -> QModelIndex:
        if not index.isValid():
            return QModelIndex()
        node = self._node_at(index)
        if node is None or node is self._root:
            return QModelIndex()
        parent_node = self._find_parent(self._root, node)
        if parent_node is None or parent_node is self._root:
            return QModelIndex()
        grand = self._find_parent(self._root, parent_node)
        if grand is None:
            return QModelIndex()
        row = grand.children.index(parent_node)
        return self.createIndex(row, 0, self._nodes.index(parent_node))

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        node = self._node_for_parent(parent)
        return 0 if node is None else len(node.children)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 2

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return ("Prim", "Type")[section]
        return None

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        node = self._node_at(index)
        if node is None:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            if index.column() == 0:
                return node.name
            # Column 1: composed type. For a typeless prim carrying authored
            # references this resolves the referenced asset's type (Cube,
            # Sphere, Cylinder …) — same source usdview's Type column uses.
            # PrimTypeInfo is read at build time into _Node; paint never
            # touches pxr (segfault rule, 2026-08-17).
            label = node.type_name or "-"
            return f"{label}  [ref]" if node.is_ref else label
        if role == Qt.ItemDataRole.ToolTipRole:
            return node.type_name or ""
        return None

    # ── Internals ─────────────────────────────────────────────

    def _build(self, stage) -> _Node:
        root = _Node("", "")
        pseudo = stage.GetPseudoRoot()
        for prim in pseudo.GetChildren():
            root.children.append(self._build_node(prim))
        return root

    def _build_node(self, prim) -> _Node:
        # Composed type (resolves typeless reference prims to their asset's
        # type); falls back to authored type for older usd-core layouts.
        try:
            type_name = prim.GetPrimTypeInfo().GetTypeName()
        except Exception:
            type_name = prim.GetTypeName()
        is_ref = bool(prim.HasAuthoredReferences())
        node = _Node(prim.GetName(), type_name, is_ref)
        self._nodes.append(node)
        for child in prim.GetChildren():
            node.children.append(self._build_node(child))
        return node

    def _node_for_parent(self, parent: QModelIndex) -> _Node | None:
        if not parent.isValid():
            return self._root
        return self._node_at(parent)

    def _node_at(self, index: QModelIndex) -> _Node | None:
        if not index.isValid():
            return None
        # PySide6: createIndex(row, col, int) selects the internalId
        # overload (internalPointer() would return None), so read it here.
        ptr = index.internalId()
        if 0 <= ptr < len(self._nodes):
            return self._nodes[ptr]
        return None

    def _find_parent(self, node: _Node, target: _Node) -> _Node | None:
        for child in node.children:
            if child is target:
                return node
            found = self._find_parent(child, target)
            if found is not None:
                return found
        return None

    def _path_of(self, node: _Node) -> Sdf.Path | None:
        """Reconstruct the prim path by walking the tree (defensive)."""
        parts = [node.name]
        cur = node
        while True:
            parent = self._find_parent(self._root, cur)
            if parent is None or parent is self._root:
                break
            parts.append(parent.name)
            cur = parent
        if not parts:
            return None
        path = Sdf.Path.absoluteRootPath  # class attribute in usd-core 26.8
        for part in reversed(parts):
            path = path.AppendChild(part)
        return path
