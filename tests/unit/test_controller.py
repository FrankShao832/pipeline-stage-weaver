"""GUI-level tests for MainController wiring (P1W4).

Requires Qt (pytest-qt). Offscreen-safe.
"""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from stage_weaver.core.pipeline.paths import shot_output_path  # noqa: E402
from stage_weaver.core.services.assembly_service import AssemblyService  # noqa: E402
from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402
from stage_weaver.core.usd.stage_factory import create_stage  # noqa: E402
from stage_weaver.ui.main_window import MainWindow  # noqa: E402


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    """MainWindow with an ISOLATED tmp publish root + session dir.

    The controller's default assembler writes to the shared sim_root —
    unit tests must never touch that (P5: assembly of cy_city_0010 there
    collided with layers cached by earlier integration tests in the same
    process). Inject an assembler rooted at a per-test tmp dir instead.
    Session restore reads the REAL per-user session.json on the first
    event-loop pass — once a real assembly exists there it would pollute
    every test, so redirect STAGE_WEAVER_SESSION_DIR to tmp.
    """
    monkeypatch.setenv("STAGE_WEAVER_SESSION_DIR", str(tmp_path / "session"))
    reader = MockAssetCatalogReader()
    assembler = AssemblyService(reader=reader, publish_root=tmp_path / "publish")
    win = MainWindow(reader=reader, assembler=assembler)
    qtbot.addWidget(win)
    win.show()
    return win


def test_initial_state(window):
    # Shot list populated from Mock (3 shows loaded, first show selected)
    assert window.shot_list_panel.show_combo.count() == 3
    assert window.manifest_panel.model.rowCount() == 0
    # Empty manifest → empty grid stays visible, hint prompts shot selection
    assert window.manifest_panel.table.isVisible()
    assert window.manifest_panel.placeholder.isVisible()
    assert "Select a shot" in window.manifest_panel.placeholder.text()
    assert window.status_hint.text() == ""


def test_select_shot_fills_manifest(window, qtbot):
    panel = window.shot_list_panel
    # Simulate selecting cy_city_0010 (assets: comp v3, lighting v2, fx v2)
    panel.seq_combo.setCurrentText("seq001_city")
    panel.shot_selected.emit("CyberPunk", "seq001_city", "cy_city_0010")
    assert window.manifest_panel.model.rowCount() == 3
    assert window.status_hint.text() == ""


def test_select_shot_without_assets_keeps_table(window, qtbot):
    """Empty shot → empty grid stays; 'no assets' hint lives in the
    status bar (centered), not in the manifest panel."""
    panel = window.shot_list_panel
    panel.shot_selected.emit("CyberPunk", "seq003_chase", "cy_chase_0010")
    assert window.manifest_panel.model.rowCount() == 0
    assert window.manifest_panel.table.isVisible()
    assert not window.manifest_panel.placeholder.isVisible()
    assert window.status_hint.text() == "No published assets for this shot"
    # showMessage("Ready") hides normal status widgets; clearMessage reveals it
    assert window.status_hint.isVisible()


def test_assemble_updates_status(window, qtbot):
    window.shot_list_panel.shot_selected.emit(
        "CyberPunk", "seq001_city", "cy_city_0010"
    )
    window.manifest_panel.action_bar.btn_assemble.click()
    msg = window.statusBar().currentMessage()
    assert "cy_city_0010" in msg


def test_assemble_without_selection_hints(window, qtbot):
    window.manifest_panel.action_bar.btn_assemble.click()
    msg = window.statusBar().currentMessage()
    assert "Select a shot first" in msg


def test_controller_uses_mock_reader_by_default(window):
    from stage_weaver.core.services.mock_data import MockAssetCatalogReader

    assert isinstance(window.controller.reader, MockAssetCatalogReader)


# ── Preview follows shot selection ────────────────────────────


def _lay_artifact(window, show: str, seq: str, shot: str) -> None:
    """Lay down a minimal valid assembled artifact at the canonical path."""
    out = shot_output_path(
        show, seq, shot, publish_root=window.controller.assembler.publish_root
    )
    create_stage(out, root_prim="/Shot")


def test_shot_click_shows_assembled_preview(window, qtbot):
    """Artifact on disk → the left Sdf tree shows that shot's stage."""
    _lay_artifact(window, "CyberPunk", "seq001_city", "cy_city_0010")
    window.shot_list_panel.shot_selected.emit(
        "CyberPunk", "seq001_city", "cy_city_0010"
    )
    assert window.preview_panel.model.has_stage()
    assert window.preview_panel.tree.isVisible()
    # Stage present → far-left status-bar hint is empty.
    assert window.preview_hint.text() == ""


def test_shot_click_without_artifact_clears_preview(window, qtbot):
    """No artifact → empty grid stays visible (tree never hides) + hint."""
    _lay_artifact(window, "CyberPunk", "seq001_city", "cy_city_0010")
    window.shot_list_panel.shot_selected.emit(
        "CyberPunk", "seq001_city", "cy_city_0010"
    )
    assert window.preview_panel.model.has_stage()
    # Switch to a shot with nothing assembled on disk → the tree shows an
    # empty grid (never vanishes); "No stage yet" moves to the status bar.
    window.shot_list_panel.shot_selected.emit(
        "CyberPunk", "seq003_chase", "cy_chase_0010"
    )
    assert not window.preview_panel.model.has_stage()
    assert window.preview_panel.tree.isVisible()
    assert window.preview_hint.text() == "No stage yet — run Assemble on a shot"
