"""GUI launches must default to the real catalog reader (recording gate G-V4-1).

Before this fix ``run_gui`` hard-wired ``MockAssetCatalogReader``, so a
desktop double-click showed fake publish paths while PostgreSQL was reachable.
"""
from __future__ import annotations

from stage_weaver import main


class TestDefaultReader:
    def test_prefers_the_db_backed_factory(self, monkeypatch):
        sentinel = object()
        calls: list[bool] = []

        def fake_create_asset_reader(prefer_db: bool = True):
            calls.append(prefer_db)
            return sentinel

        monkeypatch.setattr(
            "stage_weaver.dal.asset_reader.create_asset_reader", fake_create_asset_reader
        )

        assert main.default_reader() is sentinel
        # prefer_db=True is the whole point: Mock is only a fallback inside
        # the factory, never the default here.
        assert calls == [True]
