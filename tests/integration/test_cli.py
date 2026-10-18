"""Integration tests for the CLI dual personality (P3W3).

Runs the installed entry point (`stage-weaver`) via subprocess.
DB-dependent tests skip when the DB is down; --version / bad-usage paths
always run.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from stage_weaver import __version__ as EXPECTED_VERSION
from stage_weaver.dal.database import is_db_available

REPO = Path(__file__).resolve().parent.parent.parent
BIN = REPO / "env" / "bin" / "stage-weaver"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(BIN), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_version():
    proc = _run("--version")
    assert proc.returncode == 0
    # 锚定包内 __version__，升版本号时测试无需改动
    assert EXPECTED_VERSION in proc.stdout


def test_bad_subcommand_exits_2():
    proc = _run("assemble")  # missing required args
    assert proc.returncode == 2


def test_assemble_dry_run():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    proc = _run(
        "assemble",
        "--show", "CyberPunk",
        "--seq", "seq001_city",
        "--shot", "cy_city_0010",
        "--dry-run",
    )
    assert proc.returncode == 0
    assert "3 refs" in proc.stdout
    assert "would write" in proc.stdout


def test_history_empty_ok():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    proc = _run("history", "--show", "CyberPunk")
    # Either "No assembly history." or real rows — both are exit 0
    assert proc.returncode == 0


def test_pin_list_ok():
    if not is_db_available():
        pytest.skip("asset_manager DB not reachable")
    proc = _run("pin", "--list", "--show", "CyberPunk")
    assert proc.returncode == 0
