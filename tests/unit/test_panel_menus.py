"""Context menus on all three panes (P8).

The preview pane learned copy/open/reveal first; the manifest and shot list
now share the same affordance instead of being the only panes without one.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")
pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from stage_weaver.core.domain.assembly import AssetRef  # noqa: E402
from stage_weaver.core.pipeline import platform_open as po  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402
from stage_weaver.ui.widgets.manifest_panel import ManifestPanel  # noqa: E402
from stage_weaver.ui.widgets.preview_panel import PreviewPanel  # noqa: E402
from stage_weaver.ui.widgets.shot_list import ShotListPanel  # noqa: E402


def _texts(menu) -> list[str]:
    return [a.text() for a in menu.actions() if not a.isSeparator()]


def _copied(panel) -> list[str]:
    copied: list[str] = []
    panel._copy = copied.append
    return copied


# ── Preview: copy + open + reveal ────────────────────────────


@pytest.fixture
def artifact(tmp_path: Path) -> Path:
    usda = tmp_path / "shot_0010.usda"
    stage = Usd.Stage.CreateNew(str(usda))
    stage.DefinePrim("/Shot/shot_0010")
    UsdGeom.Cube.Define(stage, "/Shot/shot_0010/shot_0010_comp")
    stage.GetRootLayer().defaultPrim = "Shot"
    stage.GetRootLayer().Save()
    return usda


@pytest.fixture
def preview(qtbot, artifact: Path) -> PreviewPanel:
    panel = PreviewPanel()
    qtbot.addWidget(panel)
    panel.set_stage(Usd.Stage.Open(str(artifact)))
    return panel


def test_preview_menu_offers_copy_open_reveal(preview: PreviewPanel, monkeypatch):
    monkeypatch.setattr(po, "find_usdview", lambda: Path("/houdini/usdview"))
    menu = preview.build_context_menu(preview.model.index(0, 0))
    assert _texts(menu) == [
        "Copy Prim Path",
        "Copy File Path",
        "Open in usdview",
        po.reveal_label(),
    ]
    # Artifact exists on disk → everything is actionable.
    assert all(a.isEnabled() for a in menu.actions() if not a.isSeparator())


def test_preview_usdview_disabled_when_not_installed(preview: PreviewPanel, monkeypatch):
    monkeypatch.setattr(po, "find_usdview", lambda: None)
    menu = preview.build_context_menu(preview.model.index(0, 0))
    actions = {a.text(): a for a in menu.actions() if not a.isSeparator()}
    assert actions["Open in usdview"].isEnabled() is False
    assert actions[po.reveal_label()].isEnabled() is True


def test_preview_open_and_reveal_report_via_message(
    qtbot, preview: PreviewPanel, artifact: Path, monkeypatch
):
    monkeypatch.setattr(po, "find_usdview", lambda: Path("/houdini/usdview"))
    monkeypatch.setattr(po, "spawn", lambda cmd: True)

    messages: list[str] = []
    preview.message.connect(messages.append)
    monkeypatch.setattr(preview, "_copy", lambda text: None)

    menu = preview.build_context_menu(preview.model.index(0, 0))
    actions = {a.text(): a for a in menu.actions() if not a.isSeparator()}
    actions["Open in usdview"].trigger()
    actions[po.reveal_label()].trigger()

    assert len(messages) == 2
    assert artifact.name in messages[0] and "usdview" in messages[0]
    assert artifact.name in messages[1]


def test_preview_copy_emits_status_message(preview: PreviewPanel):
    messages: list[str] = []
    preview.message.connect(messages.append)
    preview.copy_prim_path(preview.model.index(0, 0))
    assert messages == ["Copied: /Shot/shot_0010"]


# ── Manifest ─────────────────────────────────────────────────


def _ref(name: str, file_path: str) -> AssetRef:
    return AssetRef(
        id=hash(name) % 100000,
        name=name,
        asset_type="comp",
        file_path=file_path,
        version_num=3,
    )


@pytest.fixture
def manifest(qtbot) -> ManifestPanel:
    panel = ManifestPanel(reader=MockAssetCatalogReader())
    qtbot.addWidget(panel)
    panel.set_shot_assets(
        [
            _ref("cy_city_0010_comp", "/pub/CyberPunk/cy_city_0010_comp_v003.usd"),
            _ref("cy_city_0010_fx", ""),
        ]
    )
    return panel


def test_manifest_menu_actions(manifest: ManifestPanel):
    menu = manifest.build_context_menu(manifest.model.index(0, 0))
    assert _texts(menu) == ["Copy Asset Name", "Copy File Path"]
    assert all(a.isEnabled() for a in menu.actions())


def test_manifest_path_copy_disabled_without_file(manifest: ManifestPanel):
    menu = manifest.build_context_menu(manifest.model.index(1, 5))
    actions = {a.text(): a for a in menu.actions()}
    assert actions["Copy Asset Name"].isEnabled() is True
    assert actions["Copy File Path"].isEnabled() is False


def test_manifest_copies_name_and_path(manifest: ManifestPanel):
    copied = _copied(manifest)
    assert manifest.copy_asset_name(0) == "cy_city_0010_comp"
    assert manifest.copy_file_path(0).endswith("cy_city_0010_comp_v003.usd")
    assert manifest.copy_file_path(1) == ""  # nothing to copy, no emission
    assert copied == [
        "cy_city_0010_comp",
        "/pub/CyberPunk/cy_city_0010_comp_v003.usd",
    ]


# ── Shot list ────────────────────────────────────────────────


@pytest.fixture
def shots(qtbot) -> ShotListPanel:
    panel = ShotListPanel(reader=MockAssetCatalogReader())
    qtbot.addWidget(panel)
    panel.navigate_to("CyberPunk", "seq001_city", "cy_city_0010")
    return panel


def test_shot_list_menu_actions(shots: ShotListPanel):
    menu = shots.build_context_menu(shots.model.index(0, 0))
    assert _texts(menu) == ["Copy Shot Name", "Copy Show / Seq / Shot"]
    assert all(a.isEnabled() for a in menu.actions())


def test_shot_list_menu_disabled_on_empty_area(shots: ShotListPanel):
    from PySide6.QtCore import QModelIndex

    menu = shots.build_context_menu(QModelIndex())
    assert not any(a.isEnabled() for a in menu.actions())


def test_shot_list_copies_name_and_reference(shots: ShotListPanel):
    copied = _copied(shots)
    assert shots.copy_shot_name() == "cy_city_0010"
    assert shots.copy_shot_reference() == "CyberPunk/seq001_city/cy_city_0010"
    assert copied == ["cy_city_0010", "CyberPunk/seq001_city/cy_city_0010"]


def test_shot_list_message_reaches_status_bar(qtbot, tmp_path):
    """End-to-end: panel message → MainWindow status bar (wiring, not vitals)."""
    from stage_weaver.core.services.assembly_service import AssemblyService
    from stage_weaver.ui.main_window import MainWindow

    reader = MockAssetCatalogReader()
    win = MainWindow(
        reader=reader, assembler=AssemblyService(reader=reader, publish_root=tmp_path)
    )
    qtbot.addWidget(win)
    win.shot_list_panel.navigate_to("CyberPunk", "seq001_city", "cy_city_0010")
    win.shot_list_panel.copy_shot_name()
    assert "cy_city_0010" in win.statusBar().currentMessage()
