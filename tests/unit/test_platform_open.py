"""Open / reveal helpers for assembled artifacts (P8).

The OS calls are monkeypatched — these tests pin the decision logic, never
spawn a real usdview or Finder window.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from stage_weaver.core.pipeline import platform_open as po


@pytest.fixture
def artifact(tmp_path: Path) -> Path:
    path = tmp_path / "shot_0010.usda"
    path.write_text("#usda 1.0\n")
    return path


# ── Discovery ────────────────────────────────────────────────


def test_find_usdview_is_path_or_houdini_bundle():
    """Whatever it returns must be an existing executable, or None."""
    found = po.find_usdview()
    assert found is None or found.exists()


def test_find_usdview_prefers_path(monkeypatch, tmp_path: Path):
    fake = tmp_path / "usdview"
    fake.write_text("")
    monkeypatch.setattr(po.shutil, "which", lambda name: str(fake))
    assert po.find_usdview() == fake


def test_find_usdview_uses_houdini_sibling(monkeypatch, tmp_path: Path):
    """Houdini ships usdview next to hython — discovery must follow that."""
    bin_dir = tmp_path / "Resources" / "bin"
    bin_dir.mkdir(parents=True)
    hython = bin_dir / "hython"
    hython.write_text("")
    (bin_dir / "usdview").write_text("")

    monkeypatch.setattr(po.shutil, "which", lambda name: None)
    monkeypatch.setattr(po, "resolve_executable", lambda dcc: "/fake/houdinifx")
    monkeypatch.setattr(po, "find_hython", lambda exe: hython)
    assert po.find_usdview() == bin_dir / "usdview"


def test_find_usdview_none_without_houdini(monkeypatch):
    monkeypatch.setattr(po.shutil, "which", lambda name: None)
    monkeypatch.setattr(po, "resolve_executable", lambda dcc: None)
    assert po.find_usdview() is None


# ── Reveal ───────────────────────────────────────────────────


def test_reveal_command_per_platform(monkeypatch, artifact: Path):
    monkeypatch.setattr(po.sys, "platform", "darwin")
    assert po.reveal_command(artifact) == ["open", "-R", str(artifact)]
    monkeypatch.setattr(po.sys, "platform", "win32")
    assert po.reveal_command(artifact) == ["explorer", f"/select,{artifact}"]
    monkeypatch.setattr(po.sys, "platform", "linux")
    assert po.reveal_command(artifact) == ["xdg-open", str(artifact.parent)]


def test_reveal_label_per_platform(monkeypatch):
    for platform, label in (
        ("darwin", "Reveal in Finder"),
        ("win32", "Show in Explorer"),
        ("linux", "Reveal in File Manager"),
    ):
        monkeypatch.setattr(po.sys, "platform", platform)
        assert po.reveal_label() == label


def test_reveal_spawns_and_reports(monkeypatch, artifact: Path):
    calls: list[list[str]] = []
    monkeypatch.setattr(po, "spawn", lambda cmd: calls.append(cmd) or True)
    ok, msg = po.reveal(artifact)
    assert ok is True and artifact.name in msg
    assert calls and calls[0][-1] == str(artifact)


def test_reveal_missing_file_is_reported(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(po, "spawn", lambda cmd: pytest.fail("must not spawn"))
    ok, msg = po.reveal(tmp_path / "nope.usda")
    assert ok is False and "not found" in msg


# ── usdview ──────────────────────────────────────────────────


def test_open_in_usdview_without_usdview(monkeypatch, artifact: Path):
    monkeypatch.setattr(po, "find_usdview", lambda: None)
    monkeypatch.setattr(po, "spawn", lambda cmd: pytest.fail("must not spawn"))
    ok, msg = po.open_in_usdview(artifact)
    assert ok is False and "usdview not found" in msg


def test_open_in_usdview_passes_file(monkeypatch, artifact: Path):
    calls: list[list[str]] = []
    monkeypatch.setattr(po, "find_usdview", lambda: Path("/houdini/usdview"))
    monkeypatch.setattr(po, "spawn", lambda cmd: calls.append(cmd) or True)
    ok, msg = po.open_in_usdview(artifact)
    assert ok is True and "usdview" in msg
    assert calls == [["/houdini/usdview", str(artifact)]]


def test_open_in_usdview_reports_launch_failure(monkeypatch, artifact: Path):
    monkeypatch.setattr(po, "find_usdview", lambda: Path("/houdini/usdview"))
    monkeypatch.setattr(po, "spawn", lambda cmd: False)
    ok, msg = po.open_in_usdview(artifact)
    assert ok is False and "Could not launch" in msg


def test_spawn_never_raises(monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("nope")

    monkeypatch.setattr(po.subprocess, "Popen", boom)
    assert po.spawn(["definitely-not-a-program"]) is False
