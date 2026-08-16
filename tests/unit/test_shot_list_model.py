"""Unit tests for ShotListModel (P1W2)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from stage_weaver.core.services.mock_data import MockAssetCatalogReader  # noqa: E402
from stage_weaver.ui.models.shot_list_model import COLUMNS, ShotListModel  # noqa: E402


def _model() -> ShotListModel:
    return ShotListModel(MockAssetCatalogReader())


def test_initial_empty():
    model = _model()
    assert model.rowCount() == 0
    assert model.columnCount() == len(COLUMNS) == 3


def test_set_show_seq_populates():
    model = _model()
    model.set_show_seq("CyberPunk", "seq001_city")
    assert model.rowCount() == 9


def test_clear_when_missing():
    model = _model()
    model.set_show_seq("CyberPunk", "seq001_city")
    model.set_show_seq(None, None)
    assert model.rowCount() == 0


def test_shot_at():
    model = _model()
    model.set_show_seq("CyberPunk", "seq001_city")
    shot = model.shot_at(0)
    assert shot is not None
    assert shot["name"] == "cy_city_0010"
    assert shot["frame_start"] == 1001
    assert model.shot_at(999) is None


def test_display_data():
    from PySide6.QtCore import Qt

    model = _model()
    model.set_show_seq("CyberPunk", "seq001_city")
    idx0 = model.index(0, 0)
    assert model.data(idx0, Qt.ItemDataRole.DisplayRole) == "cy_city_0010"
    idx1 = model.index(0, 1)
    assert "1001" in model.data(idx1, Qt.ItemDataRole.DisplayRole)


def test_header():
    from PySide6.QtCore import Qt

    model = _model()
    assert model.headerData(0, Qt.Orientation.Horizontal) == "Shot"
    assert model.headerData(1, Qt.Orientation.Horizontal) == "Frame Range"
