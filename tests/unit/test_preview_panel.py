"""Preview panel context menu — copy prim / file path (v2.1).

Copying lives on the right-click menu rather than on double-click because
QTreeView already owns double-click for expand/collapse.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402

from stage_weaver.ui.widgets.preview_panel import PreviewPanel  # noqa: E402


@pytest.fixture
def assembled_usda(tmp_path: Path) -> Path:
    """A shot artifact shaped like the real thing: /Shot/<shot>/{2 assets}."""
    usda = tmp_path / "shot_0010.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    stage.DefinePrim("/Shot/shot_0010")
    UsdGeom.Cube.Define(stage, "/Shot/shot_0010/shot_0010_comp")
    UsdGeom.Sphere.Define(stage, "/Shot/shot_0010/shot_0010_lighting")
    stage.GetRootLayer().defaultPrim = "Shot"
    stage.GetRootLayer().Save()
    return usda


@pytest.fixture
def panel(qtbot, assembled_usda: Path) -> PreviewPanel:
    widget = PreviewPanel()
    qtbot.addWidget(widget)
    widget.set_stage(Usd.Stage.Open(str(assembled_usda)))
    return widget


def test_tree_root_is_the_file_row(panel: PreviewPanel):
    root = panel.model.index(0, 0)
    assert panel.model.data(root) == "shot_0010.usda"
    assert panel.model.rowCount(root) == 2


def _actions(menu):
    """Real actions only — QMenu separators always report enabled."""
    return [action for action in menu.actions() if not action.isSeparator()]


def test_context_menu_has_both_copy_actions(panel: PreviewPanel):
    # The full menu shape (incl. open/reveal) lives in test_panel_menus.py.
    menu = panel.build_context_menu(panel.model.index(0, 0))
    texts = [action.text() for action in _actions(menu)]
    assert texts[:2] == ["Copy Prim Path", "Copy File Path"]
    assert all(action.isEnabled() for action in _actions(menu)[:2])


def test_empty_grid_menu_is_disabled(qtbot):
    widget = PreviewPanel()
    qtbot.addWidget(widget)
    menu = widget.build_context_menu(widget.model.index(0, 0))
    assert not any(action.isEnabled() for action in _actions(menu))


def test_actions_copy_prim_path_and_file_path(
    panel: PreviewPanel, assembled_usda: Path, monkeypatch
):
    copied: list[str] = []
    monkeypatch.setattr(panel, "_copy", copied.append)

    file_row = panel.model.index(0, 0)
    comp = panel.model.index(0, 0, file_row)
    menu = panel.build_context_menu(comp)
    menu.actions()[0].trigger()
    menu.actions()[1].trigger()

    assert copied == [
        "/Shot/shot_0010/shot_0010_comp",  # full path, wrapper prims intact
        str(assembled_usda),  # absolute artifact path
    ]


def test_file_path_is_absolute(panel: PreviewPanel):
    assert Path(panel.model.file_path()).is_absolute()
