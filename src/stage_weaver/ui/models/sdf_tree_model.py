"""Sdf prim tree model — wraps a Usd.Stage as a QAbstractItemModel.

P1: model + empty state (no stage yet); P2: fed by the real assembled stage.
P4W2 fix: prim names/types are pre-cached into plain Python strings and the
internalPointer is an int, because calling pxr C-API during QTreeView paint
segfaults under PySide6 6.11 + usd-core 26.8 (verified 2026-08-17).

v2.1: the tree roots on a single file row (`<shot>.usda`) instead of showing
the `/Shot/<shot>` assembly scaffolding. The shot is already selected on the
right, so those two wrapper prims were pure noise; the file row answers the
one question the panel exists to answer — "which artifact am I looking at".
Prims are resolved through the root layer's `defaultPrim`; layers without one
fall back to the old pseudo-root behaviour.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt

try:
    from pxr import Sdf, Usd
except ImportError:  # pragma: no cover — usd-core required by project deps
    Usd = None
    Sdf = None


def _absolute_identifier(identifier: str) -> str:
    """Absolutise an on-disk layer identifier for display ("anon:"/"http://" pass)."""
    if not identifier or identifier.startswith("anon:") or "://" in identifier:
        return identifier
    return str(Path(identifier).absolute())


class _Node:
    """Tree node: cached name/type/path/tooltip + children.

    `path` is the composed Sdf path, captured once at build time. That matters
    twice: `prim_at()` never has to walk the tree, and collapsing wrapper prims
    out of the visible tree cannot corrupt path lookups (a reconstructed path
    would have come back as `/cy_city_0010_comp`, missing its `/Shot/<shot>`
    prefix). `parent` is a direct link, so no `_find_parent` scan exists.
    """

    __slots__ = ("name", "type_name", "is_ref", "path", "tooltip", "children", "parent")

    def __init__(
        self,
        name: str,
        type_name: str,
        is_ref: bool = False,
        path: str = "",
        parent: _Node | None = None,
    ) -> None:
        self.name = name
        self.type_name = type_name
        self.is_ref = is_ref
        self.path = path
        self.tooltip = path
        self.children: list[_Node] = []
        self.parent = parent


class SdfTreeModel(QAbstractItemModel):
    """Hierarchical model of a Usd stage's prim tree (cached, Qt-safe)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stage = None
        self._root: _Node | None = None
        self._nodes: list[_Node] = []
        self._file_path = ""

    # ── Public API ────────────────────────────────────────────

    def set_stage(self, stage) -> None:
        """Set (or clear, with None) the stage shown in the tree."""
        self.beginResetModel()
        self._stage = stage
        self._nodes = []
        self._file_path = ""
        self._root = None
        if stage is not None:
            try:
                self._file_path = _absolute_identifier(stage.GetRootLayer().identifier)
            except Exception:
                self._file_path = ""
            self._root = self._build(stage)
        self.endResetModel()

    def stage(self):
        return self._stage

    def has_stage(self) -> bool:
        return self._stage is not None

    def path_for(self, index: QModelIndex) -> str:
        """Composed prim path of a row ("" when the row carries none).

        Pure Python — safe to call from any UI callback, including ones that
        run while a view is repainting (segfault rule, 2026-08-17).
        """
        node = self._node_at(index)
        return "" if node is None else node.path

    def file_path(self) -> str:
        """Absolute path of the stage's root layer ("" when there is no stage)."""
        return self._file_path

    def prim_at(self, index: QModelIndex):
        """Return the Usd.Prim for an index, or None (defensive; lazy)."""
        node = self._node_at(index)
        if node is None or self._stage is None or not node.path:
            return None
        prim = self._stage.GetPrimAtPath(node.path)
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
        if node is None or node.parent is None or node.parent is self._root:
            return QModelIndex()
        grand = node.parent.parent
        if grand is None:
            return QModelIndex()
        row = grand.children.index(node.parent)
        return self.createIndex(row, 0, self._nodes.index(node.parent))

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
            # Compact marker (single space): the Type column is fixed-width so
            # every spare pixel goes to the prim name column instead.
            return f"{label} [ref]" if node.is_ref else label
        if role == Qt.ItemDataRole.ToolTipRole:
            return node.tooltip
        return None

    # ── Internals ─────────────────────────────────────────────

    def _build(self, stage) -> _Node:
        """Build the visible tree, collapsing assembly scaffolding.

        Root rule: anchor on the root layer's `defaultPrim`. Assembled
        artifacts author `defaultPrim = /Shot/<shot>`, so `Shot` and the shot
        prim are scaffolding, not content — they collapse into one file row
        (`<shot>.usda`) whose children are the actual geometry prims. Layers
        without a usable defaultPrim keep the full pseudo-root hierarchy, so
        opening an arbitrary .usd file still shows everything it contains.
        """
        root = _Node("", "")
        anchor = self._default_prim(stage)
        if anchor is None:
            for prim in stage.GetPseudoRoot().GetChildren():
                root.children.append(self._build_node(prim, root))
            return root
        file_name = Path(self._file_path).name if self._file_path else anchor.GetName()
        file_node = self._build_node(anchor, root, name=file_name)
        # Root tooltip: on-disk artifact first, then the prim it anchors on.
        file_node.tooltip = f"{self._file_path}\ndefaultPrim: {file_node.path}"
        root.children.append(file_node)
        return root

    def _default_prim(self, stage):
        """Resolve the root layer's defaultPrim to the content prim to show.

        Two forms are accepted, because both exist in the wild:
          * a bare root-level name (`Shot`) — the canonical USD form;
          * an absolute path (`/Shot/<shot>`) — what this project's assembly
            writer authors today (a spec deviation, on the roadmap).
        A chain of single-child *container* prims below the anchor is pure
        scaffolding and gets descended through, so either authoring form lands
        on the same content level. A single child that is a leaf (a geometry
        prim with nothing under it) is never skipped — that would hide real
        content.
        """
        try:
            name = stage.GetRootLayer().defaultPrim
        except Exception:
            return None
        if not name:
            return None
        path = Sdf.Path(name)
        if not path.IsAbsolutePath():  # canonical defaultPrim is an unrooted name
            path = Sdf.Path("/" + str(path))
        prim = stage.GetPrimAtPath(path)
        if not prim or prim.IsPseudoRoot():
            return None
        while True:
            children = prim.GetChildren()
            if len(children) != 1 or not children[0].GetChildren():
                break
            prim = children[0]
        return prim

    def _build_node(self, prim, parent: _Node, name: str | None = None) -> _Node:
        # Composed type (resolves typeless reference prims to their asset's
        # type); falls back to authored type for older usd-core layouts.
        try:
            type_name = prim.GetPrimTypeInfo().GetTypeName()
        except Exception:
            type_name = prim.GetTypeName()
        node = _Node(
            name if name is not None else prim.GetName(),
            type_name,
            bool(prim.HasAuthoredReferences()),
            str(prim.GetPath()),
            parent,
        )
        self._nodes.append(node)
        for child in prim.GetChildren():
            node.children.append(self._build_node(child, node))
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
