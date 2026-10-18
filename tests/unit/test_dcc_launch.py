"""Unit tests for DCC launch planning (W5.1) — hatch-config / fallback tiers."""

from __future__ import annotations

from pathlib import Path

import pytest

from stage_weaver.core.pipeline import dcc_launch
from stage_weaver.core.pipeline.dcc_launch import LaunchPlan, plan_launch


@pytest.fixture
def fake_dcc_executable(tmp_path: Path):
    """A fake 'installed' DCC executable + a hatch-style config tree."""
    exe = tmp_path / "bin" / "houdini"
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)

    cfg = tmp_path / "hatch-config"
    cfg.mkdir()
    (cfg / "local.yaml").write_text(
        f"dcc:\n  houdini:\n    executable: \"{exe}\"\n",
        encoding="utf-8",
    )
    (cfg / "dcc.yaml").write_text(
        "dcc:\n  maya:\n    executable: \"/bin/false\"\n",
        encoding="utf-8",
    )
    return tmp_path


def test_dev_root_uses_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("DEV", str(tmp_path))
    assert dcc_launch.dev_root() == tmp_path


def test_hatch_config_dir_env_override(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("PIPELINE_HATCH_CONFIG", str(tmp_path))
    assert dcc_launch.hatch_config_dir() == tmp_path


def test_resolve_executable_from_hatch_config(
    monkeypatch, fake_dcc_executable: Path
):
    """local.yaml executable that exists on disk → resolved."""
    monkeypatch.setenv("PIPELINE_HATCH_CONFIG", str(fake_dcc_executable / "hatch-config"))
    exe = dcc_launch.resolve_executable("houdini")
    assert exe == str(fake_dcc_executable / "bin" / "houdini")


def test_resolve_executable_missing_config_returns_none(monkeypatch, tmp_path: Path):
    """No hatch config anywhere → no executable."""
    monkeypatch.delenv("PIPELINE_HATCH_CONFIG", raising=False)
    monkeypatch.setattr(dcc_launch, "dev_root", lambda: None)
    assert dcc_launch.resolve_executable("houdini") is None


def test_resolve_executable_unknown_dcc(monkeypatch, fake_dcc_executable: Path):
    """dcc.yaml may define maya but not katana → None for katana."""
    monkeypatch.setenv("PIPELINE_HATCH_CONFIG", str(fake_dcc_executable / "hatch-config"))
    assert dcc_launch.resolve_executable("katana") is None


def test_plan_launch_no_file_is_clipboard_fallback():
    plan = plan_launch("houdini", None)
    assert plan.source == "clipboard"
    assert "assemble the shot first" in plan.message


def test_plan_launch_unsupported_dcc():
    plan = plan_launch("nuke", "/tmp/x.usda")
    assert plan.source == "clipboard"
    assert "not supported" in plan.message


def test_plan_launch_hatch_executable(
    monkeypatch, fake_dcc_executable: Path, tmp_path: Path
):
    """File exists + hatch executable → launch command with source hatch-config."""
    monkeypatch.setenv("PIPELINE_HATCH_CONFIG", str(fake_dcc_executable / "hatch-config"))
    shot = tmp_path / "cy_city_0010.usda"
    shot.write_text("#usda 1.0\n", encoding="utf-8")

    plan = plan_launch("houdini", shot)
    assert isinstance(plan, LaunchPlan)
    assert plan.source == "hatch-config"
    # New contract (2026-10-18): launch goes through the headless bootstrap
    # mediator — a .usda can never be a DCC CLI positional arg (Houdini loads
    # positional args as .hip → "invalid .hip file header").
    cmd = plan.command
    assert cmd[1].endswith("open_in_dcc.py")
    assert cmd[cmd.index("--dcc") + 1] == "houdini"
    assert cmd[cmd.index("--usd") + 1] == str(shot)
    assert cmd[cmd.index("--dcc-exe") + 1].endswith("houdini")


def test_plan_launch_fallback_copy(monkeypatch, tmp_path: Path):
    """File exists but NO hatch config / PATH binary → clipboard fallback."""
    monkeypatch.delenv("PIPELINE_HATCH_CONFIG", raising=False)
    monkeypatch.setattr(dcc_launch, "dev_root", lambda: None)
    monkeypatch.setattr(dcc_launch.shutil, "which", lambda _name: None)

    shot = tmp_path / "cy_city_0010.usda"
    shot.write_text("#usda 1.0\n", encoding="utf-8")

    plan = plan_launch("houdini", shot)
    assert plan.source == "clipboard"
    assert "Quick-check" in plan.clipboard_text
    assert str(shot) in plan.clipboard_text
