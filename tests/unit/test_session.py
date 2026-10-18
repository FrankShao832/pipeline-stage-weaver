"""Unit tests for last-session persistence (core.session)."""

from __future__ import annotations

from pathlib import Path

import pytest

from stage_weaver.core import session


@pytest.fixture
def session_file(tmp_path: Path, monkeypatch) -> Path:
    """Redirect the session file into a temp dir for isolation."""
    p = tmp_path / "StageWeaver" / "session.json"
    monkeypatch.setattr(session, "session_path", lambda: p)
    return p


def test_save_then_load_roundtrip(session_file: Path):
    data = {"show": "CyberPunk", "seq": "seq001_city", "shot": "cy_city_0010",
            "output": "/tmp/x/cy_city_0010.usda"}
    assert session.save_session(data) is True
    assert session_file.exists()
    assert session.load_session() == data


def test_load_missing_returns_none(session_file: Path):
    assert session.load_session() is None


def test_load_corrupt_json_returns_none(session_file: Path):
    session_file.parent.mkdir(parents=True, exist_ok=True)
    session_file.write_text("{not valid json", encoding="utf-8")
    assert session.load_session() is None


def test_load_non_dict_returns_none(session_file: Path):
    session_file.parent.mkdir(parents=True, exist_ok=True)
    session_file.write_text("[1, 2, 3]", encoding="utf-8")
    assert session.load_session() is None


def test_save_creates_parent_dirs(session_file: Path):
    assert not session_file.parent.exists()
    assert session.save_session({"show": "X"}) is True
    assert session_file.parent.exists()


def test_overwrite_last_write_wins(session_file: Path):
    session.save_session({"shot": "a"})
    session.save_session({"shot": "b"})
    assert session.load_session() == {"shot": "b"}


def test_session_dir_env_override(tmp_path: Path, monkeypatch):
    """STAGE_WEAVER_SESSION_DIR relocates the session file (test isolation)."""
    monkeypatch.setenv("STAGE_WEAVER_SESSION_DIR", str(tmp_path))
    assert session.session_path() == tmp_path / "session.json"
    assert session.save_session({"shot": "cy"}) is True
    assert (tmp_path / "session.json").read_text(encoding="utf-8").find("cy") > 0
