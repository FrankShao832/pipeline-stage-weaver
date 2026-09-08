"""Unit tests for PathBar (W5.1) — breadcrumb rendering + click semantics."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402

from stage_weaver.ui.widgets.path_bar import EMPTY, PathBar  # noqa: E402


@pytest.fixture
def bar(qtbot):
    w = PathBar()
    qtbot.addWidget(w)
    w.show()
    return w


def _click(qtbot, button):
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def test_initial_empty(bar):
    """No context → every crumb shows the placeholder and is inert."""
    assert bar.context == ("", "", "")
    assert bar._btn_show.text() == EMPTY
    assert bar._btn_seq.text() == EMPTY
    assert bar._btn_shot.text() == EMPTY
    assert not bar._btn_show.isEnabled()
    assert not bar._btn_seq.isEnabled()
    assert not bar._btn_shot.isEnabled()


def test_set_context_full(bar):
    bar.set_context("CyberPunk", "seq001_city", "cy_city_0010")
    assert bar._btn_show.text() == "CyberPunk"
    assert bar._btn_seq.text() == "seq001_city"
    assert bar._btn_shot.text() == "cy_city_0010"
    assert bar._btn_show.isEnabled()
    assert bar._btn_seq.isEnabled()
    # Shot crumb is informational, never clickable.
    assert not bar._btn_shot.isEnabled()


def test_set_context_clears_deeper_on_empty_parent(bar):
    bar.set_context("CyberPunk", "", "")
    assert bar.context == ("CyberPunk", "", "")
    assert bar._btn_show.isEnabled()
    assert not bar._btn_seq.isEnabled()
    bar.set_context("", "", "")
    assert bar.context == ("", "", "")


def test_click_segments_emit_level(bar, qtbot):
    """Clicking a segment emits segment_clicked with its level."""
    bar.set_context("CyberPunk", "seq001_city", "cy_city_0010")
    emitted: list[str] = []
    bar.segment_clicked.connect(emitted.append)

    _click(qtbot, bar._btn_show)
    _click(qtbot, bar._btn_seq)
    assert emitted == ["show", "seq"]
