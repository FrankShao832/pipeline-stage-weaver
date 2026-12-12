"""Action-bar button states — hover/pressed feedback must come from the theme.

Regression guard (2026-12-12): each button used to carry its own inline
`setStyleSheet(...)`. An inline widget stylesheet shadows the application
stylesheet, and since those one-liners only declared the base state, the
buttons lost their :hover / :pressed feedback entirely.
"""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from stage_weaver.ui.styles.theme import master_stylesheet  # noqa: E402
from stage_weaver.ui.widgets.action_bar import ActionBar  # noqa: E402


@pytest.fixture
def bar(qtbot):
    widget = ActionBar()
    qtbot.addWidget(widget)
    return widget


def test_primary_button_is_themed_by_object_name(bar):
    assert bar.btn_assemble.objectName() == "primary"
    # Secondary buttons intentionally rely on the base QPushButton rules.
    for btn in (
        bar.btn_update,
        bar.btn_open_dcc,
        bar.btn_references,
        bar.btn_history,
    ):
        assert btn.objectName() == ""


def test_no_button_shadows_the_app_stylesheet(bar):
    for btn in (
        bar.btn_assemble,
        bar.btn_update,
        bar.btn_open_dcc,
        bar.btn_references,
        bar.btn_history,
    ):
        assert btn.styleSheet() == "", "inline QSS would drop :hover/:pressed"


def test_theme_declares_hover_and_pressed_for_both_button_kinds():
    qss = master_stylesheet()
    assert "QPushButton:hover" in qss
    assert "QPushButton:pressed" in qss
    assert "QPushButton#primary:hover" in qss
    assert "QPushButton#primary:pressed" in qss
