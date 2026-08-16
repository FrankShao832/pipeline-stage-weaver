"""Integration tests for stage_weaver schema + repos + real-DB flow (P3W2).

Requires the real asset_manager DB; skipped when unavailable.
Covers:
    - init_schema() idempotent creation of stage_weaver schema/tables
    - AssemblyRepo / PinRepo insert + query roundtrips
    - full assembly flow driven by PostgresAssetCatalogReader (real catalog)
"""

from __future__ import annotations

from pathlib import Path

import pytest

pxr = pytest.importorskip("pxr")
from pxr import Usd, UsdGeom  # noqa: E402

from stage_weaver.core.domain.assembly import AssemblySpec  # noqa: E402
from stage_weaver.core.pipeline.paths import canonical_asset_path  # noqa: E402
from stage_weaver.core.services.assembly_service import AssemblyService  # noqa: E402
from stage_weaver.dal.asset_reader import PostgresAssetCatalogReader  # noqa: E402
from stage_weaver.dal.database import (  # noqa: E402
    init_schema,
    is_db_available,
    new_session,
)
from stage_weaver.dal.models import AssemblyHistory, PinRecordDB  # noqa: E402
from stage_weaver.dal.repositories.assembly_repo import AssemblyRepo  # noqa: E402
from stage_weaver.dal.repositories.pin_repo import PinRepo  # noqa: E402


@pytest.fixture
def db():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    init_schema()  # idempotent
    return True


def test_init_schema_creates_tables(db):
    from sqlalchemy import inspect

    insp = inspect(new_session().bind)
    assert "stage_weaver" in insp.get_schema_names()
    assert "assembly_history" in insp.get_table_names(schema="stage_weaver")
    assert "pin_record" in insp.get_table_names(schema="stage_weaver")


def test_init_schema_is_idempotent(db):
    init_schema()
    init_schema()  # second call must not raise
    from sqlalchemy import inspect

    insp = inspect(new_session().bind)
    assert "stage_weaver" in insp.get_schema_names()


def test_assembly_repo_roundtrip(db):
    session = new_session()
    try:
        repo = AssemblyRepo(session)
        row = repo.add(
            show="CyberPunk",
            seq="seq001_city",
            shot="cy_city_0010",
            status="success",
            refs_total=3,
            refs_missing=0,
            refs_outdated=0,
            output_path="/tmp/shot.usda",
        )
        assert row.id is not None
        rows = repo.list(show="CyberPunk", shot="cy_city_0010")
        assert len(rows) >= 1
        assert rows[0].shot == "cy_city_0010"
        assert rows[0].refs_total == 3
    finally:
        session.close()


def test_pin_repo_upsert_and_list(db):
    session = new_session()
    try:
        repo = PinRepo(session)
        repo.upsert(
            show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
            asset_id=1, asset_name="cy_city_0010_comp", pinned_version=3,
        )
        repo.upsert(
            show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
            asset_id=2, asset_name="cy_city_0010_lighting", pinned_version=2,
        )
        # upsert same asset → version bumped, single row
        repo.upsert(
            show="CyberPunk", seq="seq001_city", shot="cy_city_0010",
            asset_id=1, asset_name="cy_city_0010_comp", pinned_version=4,
        )
        rows = repo.list_for_shot("CyberPunk", "seq001_city", "cy_city_0010")
        names = {r.asset_name: r.pinned_version for r in rows}
        assert names["cy_city_0010_comp"] == 4
        assert names["cy_city_0010_lighting"] == 2
    finally:
        session.close()


def _write_canonical_asset(root: Path, show: str, name: str, version: int) -> None:
    path = canonical_asset_path(show, name, version, publish_root=root)
    stage = Usd.Stage.CreateNew(str(path))
    cube = UsdGeom.Cube.Define(stage, f"/{name}")
    stage.SetDefaultPrim(cube.GetPrim())
    stage.GetRootLayer().Save()


def test_real_db_full_assembly_flow(db, tmp_publish_root):
    """PostgresAssetCatalogReader drives AssemblyService end-to-end.

    cy_city_0010 has 3 assets in the real DB; canonical files are placed in
    tmp_publish_root so resolve_asset_path picks the canonical branch and the
    stage actually carries references.
    """
    for name, ver in [
        ("cy_city_0010_comp", 3),
        ("cy_city_0010_lighting", 2),
        ("cy_city_0010_fx", 2),
    ]:
        _write_canonical_asset(tmp_publish_root, "CyberPunk", name, ver)

    reader = PostgresAssetCatalogReader()
    service = AssemblyService(reader=reader, publish_root=tmp_publish_root)
    spec = AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    result = service.assemble(spec)

    assert result.success is True
    assert len(result.refs) == 3
    assert len(result.missing) == 0
    assert result.output_path is not None and result.output_path.exists()

    stage = Usd.Stage.Open(str(result.output_path))
    root = stage.GetPrimAtPath("/Shot/cy_city_0010")
    children = sorted(p.GetName() for p in root.GetChildren())
    assert children == [
        "cy_city_0010_comp",
        "cy_city_0010_fx",
        "cy_city_0010_lighting",
    ]
    for name in children:
        assert stage.GetPrimAtPath(
            f"/Shot/cy_city_0010/{name}"
        ).GetTypeName() == "Cube"


def test_real_db_flow_records_history_and_pins(db, tmp_publish_root):
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_comp", version=3)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_lighting", version=2)
    _write_canonical_asset(root=tmp_publish_root, show="CyberPunk",
                           name="cy_city_0010_fx", version=2)
    reader = PostgresAssetCatalogReader()
    service = AssemblyService(reader=reader, publish_root=tmp_publish_root)
    service.assemble(
        AssemblySpec(show="CyberPunk", seq="seq001_city", shot="cy_city_0010")
    )
    # in-memory services carry the run
    assert len(service.history.list()) == 1
    assert len(service.pins.list_for_shot("CyberPunk", "seq001_city",
                                          "cy_city_0010")) == 3
