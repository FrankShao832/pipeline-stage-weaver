"""Column policy + tooltip coverage across the three panes.

Rule (2026-10-24 review, items 1-4): exactly one stretchable column per pane,
the rest size to their content, nothing wraps, and long values stay readable
through a tooltip instead of pushing a horizontal scrollbar.
"""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")
pxr = pytest.importorskip("pxr")
from pathlib import Path  # noqa: E402

from pxr import Usd, UsdGeom  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QHeaderView  # noqa: E402

from stage_weaver.core.domain.assembly import AssetRef  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402
from stage_weaver.ui.models.manifest_model import ManifestModel  # noqa: E402
from stage_weaver.ui.models.shot_list_model import ShotListModel  # noqa: E402
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel  # noqa: E402
from stage_weaver.ui.widgets.preview_panel import PreviewPanel  # noqa: E402
from stage_weaver.ui.widgets.shot_list import ShotListPanel  # noqa: E402

STRETCH = QHeaderView.ResizeMode.Stretch
CONTENT = QHeaderView.ResizeMode.ResizeToContents


# ── Preview (Sdf tree) ───────────────────────────────────────


@pytest.fixture
def preview(qtbot, tmp_path: Path) -> PreviewPanel:
    usda = tmp_path / "shot_0010.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    stage.DefinePrim("/Shot/shot_0010")
    UsdGeom.Cube.Define(stage, "/Shot/shot_0010/shot_0010_comp")
    stage.GetRootLayer().defaultPrim = "Shot"
    stage.GetRootLayer().Save()

    panel = PreviewPanel()
    qtbot.addWidget(panel)
    panel.set_stage(Usd.Stage.Open(str(usda)))
    return panel


def test_preview_header_policy(preview: PreviewPanel):
    header = preview.tree.header()
    assert header.sectionResizeMode(0) == STRETCH
    assert header.sectionResizeMode(1) == CONTENT
    assert preview.tree.textElideMode() == Qt.TextElideMode.ElideRight


def test_preview_fits_without_horizontal_scroll(preview: PreviewPanel):
    """A stretch column means the tree never needs a horizontal scrollbar."""
    preview.resize(320, 240)
    preview.show()
    assert preview.tree.horizontalScrollBar().maximum() == 0


# ── Manifest ─────────────────────────────────────────────────


def _ref(name: str, version: int, file_path: str) -> AssetRef:
    return AssetRef(
        id=hash(name) % 100000,
        name=name,
        asset_type="comp",
        file_path=file_path,
        version_num=version,
    )


@pytest.fixture
def manifest(qtbot) -> ManifestPanel:
    panel = ManifestPanel(reader=MockAssetCatalogReader())
    qtbot.addWidget(panel)
    panel.set_shot_assets(
        [
            _ref(
                "cy_city_0010_comp",
                3,
                "/Volumes/Development/projects/y_pipeline_publish/CyberPunk/"
                "assets/cy_city_0010_comp/v003/cy_city_0010_comp_v003.usd",
            )
        ]
    )
    return panel


def test_manifest_no_wrap_and_one_stretch_column(manifest: ManifestPanel):
    table, header = manifest.table, manifest.table.horizontalHeader()
    assert table.wordWrap() is False
    assert table.textElideMode() == Qt.TextElideMode.ElideRight
    assert header.stretchSectionCount() == 1
    assert header.sectionResizeMode(5) == STRETCH  # Path absorbs the slack
    for col in (1, 2, 3, 4):
        assert header.sectionResizeMode(col) == CONTENT


def test_manifest_path_tooltip_carries_the_full_path(manifest: ManifestPanel):
    model = manifest.model
    tip = model.data(model.index(0, 5), Qt.ItemDataRole.ToolTipRole)
    assert tip.endswith("cy_city_0010_comp_v003.usd")
    assert tip.startswith("/Volumes/")


def test_manifest_missing_path_tooltip_is_explicit():
    model = ManifestModel(MockAssetCatalogReader())
    model.set_assets([_ref("a", 1, "")])
    assert model.data(model.index(0, 5), Qt.ItemDataRole.ToolTipRole)


# ── Shot list ────────────────────────────────────────────────


def test_shot_list_header_policy(qtbot):
    panel = ShotListPanel(reader=MockAssetCatalogReader())
    qtbot.addWidget(panel)
    table, header = panel.table, panel.table.horizontalHeader()
    assert table.wordWrap() is False
    assert header.stretchSectionCount() == 1
    assert header.sectionResizeMode(0) == STRETCH
    for col in (1, 2):
        assert header.sectionResizeMode(col) == CONTENT


def test_shot_list_tooltip_shows_full_name():
    model = ShotListModel(MockAssetCatalogReader())
    model.set_show_seq("CyberPunk", "seq001_city")
    tip = model.data(model.index(0, 0), Qt.ItemDataRole.ToolTipRole)
    assert tip.splitlines()[0] == "cy_city_0010"
    assert "Frames 1001–1100" in tip
