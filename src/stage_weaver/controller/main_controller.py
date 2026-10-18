"""Main controller — dependency injection + signal routing hub.

Follows the Asset Manager pattern: widgets emit signals, the controller
decides what to do (no widget-to-widget direct coupling).

P2 (W2.3): the default assembler is the REAL engine (AssemblyService), not
MockAssemblyService. Output lands in sim_root (scripts/sim_output) until P5
when the user opts into writing the real publish root.
"""

from __future__ import annotations

from pathlib import Path

from config.settings import get_settings
from stage_weaver.core.domain.assembly import AssemblySpec
from stage_weaver.core.services.assembly_service import AssemblyService
from stage_weaver.core.services.mock_data import (
    MockAssetCatalogReader,
)

NO_ASSETS_HINT = "No published assets for this shot"
NO_STAGE_HINT = "No stage yet — run Assemble on a shot"


def is_db_available() -> bool:
    """Probe whether the real asset_manager PostgreSQL DB is reachable.

    P3 will route through this; until then the UI always uses Mock.
    """
    try:
        import psycopg2

        conn = psycopg2.connect(
            host="localhost",
            port=5432,
            dbname="asset_manager",
            user="frank",
            password="",
            connect_timeout=2,
        )
        conn.close()
        return True
    except Exception:
        return False


class MainController:
    """Wires the three panels + action bar together."""

    def __init__(self, window, reader=None, assembler=None) -> None:
        self.window = window
        self.reader = reader if reader is not None else MockAssetCatalogReader()
        if assembler is None:
            # P2 real engine; sim_root so we never touch the real publish
            # root before P5 (user opt-in).
            assembler = AssemblyService(
                reader=self.reader,
                publish_root=get_settings().sim_root,
            )
        self.assembler = assembler
        self._current_shot: tuple[str, str, str] | None = None

    # ── Wiring ────────────────────────────────────────────────

    def connect(self) -> None:
        """Connect all UI signals to controller slots."""
        w = self.window
        w.shot_list_panel.shot_selected.connect(self.on_shot_selected)
        w.path_bar.segment_clicked.connect(self.on_path_segment)
        bar = w.manifest_panel.action_bar
        bar.btn_assemble.clicked.connect(self.on_assemble)
        bar.btn_update.clicked.connect(self.on_update_version)
        bar.btn_history.clicked.connect(self.on_history)
        bar.btn_open_dcc.clicked.connect(self.on_open_dcc)
        bar.btn_references.clicked.connect(self.on_view_references)

        # Session restore runs on the first event-loop pass (after show()),
        # so it never blocks construction and the window is visible first.
        from PySide6.QtCore import QTimer

        QTimer.singleShot(0, self.restore_session)

    def restore_session(self) -> None:
        """Reopen where the user left off: last shot + assembled stage.

        Reads the persisted session (core.session) and navigates the shot
        list through the same signal chain as a user click — the preview
        refresh rides that chain and reopens the assembled artifact.
        Missing shot (catalog changed) / missing artifact degrade quietly.
        """
        from stage_weaver.core.session import load_session

        data = load_session() or {}
        show, seq, shot = data.get("show", ""), data.get("seq", ""), data.get("shot", "")
        if not (show and seq and shot):
            return
        if not self.window.shot_list_panel.navigate_to(show, seq, shot):
            self._status(f"Session not restored: {show}/{seq}/{shot} not in catalog", 5000)
            return
        out = data.get("output", "")
        state = "assembled" if out and Path(out).exists() else "not assembled yet"
        self._status(f"Restored session: {shot} ({state})", 5000)

    # ── Slots ─────────────────────────────────────────────────

    def on_path_segment(self, level: str) -> None:
        """PathBar breadcrumb click: navigate back to a shallower level.

        The ShotList panel handles the actual retreat (emitting an empty
        shot name); we just clear any assembled preview state.
        """
        if level not in ("show", "seq", "shot"):
            return
        if level == "shot":
            self._status("You are at the shot level.", 3000)
            return
        self.window.preview_panel.set_stage(None)
        self.window.set_preview_hint(NO_STAGE_HINT)
        self.window.shot_list_panel.retreat_to(level)

    def on_shot_selected(self, show: str, seq: str, shot: str) -> None:
        if not shot:
            # Retreat / deselection: no shot in context.
            self._current_shot = None
            self.window.manifest_panel.clear()
            self.window.set_status_hint("")
            self.window.preview_panel.set_stage(None)
            self.window.set_preview_hint(NO_STAGE_HINT)
            self.window.path_bar.set_context(show, seq, "")
            self._status(f"Show / Seq: {show} / {seq}", 3000)
            return
        self._current_shot = (show, seq, shot)
        try:
            refs = self.reader.list_assets_by_shot(show, seq, shot)
        except Exception as exc:
            self.window.manifest_panel.clear()
            self.window.set_status_hint("")
            self.window.preview_panel.set_stage(None)
            self.window.set_preview_hint(NO_STAGE_HINT)
            self._status(f"Manifest load failed: {exc}", 4000)
            return
        self.window.manifest_panel.set_shot_assets(refs)
        self.window.path_bar.set_context(show, seq, shot)
        if not refs:
            # Empty manifest → persistent centered hint in the status bar.
            self.window.set_status_hint(NO_ASSETS_HINT)
            self.window.statusBar().clearMessage()
        else:
            self.window.set_status_hint("")
            # Timed (not persistent): once it expires the far-left preview
            # hint becomes visible again if this shot has no artifact.
            self._status(f"Loaded {len(refs)} assets for {shot}", 5000)
        # Preview follows selection: assembled artifact → stage tree,
        # otherwise the empty placeholder. Last so a preview failure
        # message is not immediately overwritten by the manifest status.
        self._refresh_preview(show, seq, shot)

    def on_assemble(self) -> None:
        spec = self._current_spec()
        if spec is None:
            self._status("Select a shot first", 4000)
            return
        result = self.assembler.assemble(spec)
        if result.output_path and Path(result.output_path).exists():
            # Persist the working context for the next launch.
            from stage_weaver.core.session import save_session

            save_session({
                "show": spec.show, "seq": spec.seq, "shot": spec.shot,
                "output": result.output_path,
            })
        # Manifest pins + preview refresh ride on_shot_selected (preview
        # reads the canonical artifact path — single source of truth), then
        # the result summary is surfaced last so it is not overwritten.
        if self._current_shot:
            self.on_shot_selected(*self._current_shot)
        self._status(result.summary(), 5000)

    def on_update_version(self) -> None:
        if self._current_shot is None:
            self._status("Select a shot first", 4000)
            return
        from PySide6.QtWidgets import QMessageBox

        show, seq, shot = self._current_shot
        pins = self.assembler.pins.list_for_shot(show, seq, shot)
        if not pins:
            self._status("No pins yet — assemble this shot first", 4000)
            return
        lines = []
        for rec in pins:
            latest = self.reader.get_latest_version(rec.asset_id)
            state = self.assembler.pins.evaluate(rec, latest)
            mark = "✓" if state == "current" else "⚠"
            lines.append(f"{mark} {rec.asset_name} v{rec.pinned_version} (latest v{latest})")
        QMessageBox.information(
            self.window,
            f"Pins — {shot}",
            "\n".join(lines) or "No pins recorded.",
        )

    def on_history(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        records = self.assembler.history.list()
        if not records:
            QMessageBox.information(
                self.window,
                "History",
                "No assembly runs yet (in-memory history; DB-backed in P3).",
            )
            return
        lines = []
        for r in records[-10:]:  # most recent 10
            lines.append(
                f"{r.created_at:%H:%M:%S} {r.shot} — {r.status} "
                f"({r.refs_total} refs, {r.refs_missing} missing, "
                f"{r.refs_outdated} outdated)"
            )
        QMessageBox.information(
            self.window,
            "Assembly History (memory)",
            "\n".join(lines),
        )

    def on_open_dcc(self) -> None:
        """Open the current shot's assembled artifact in a DCC.

        Two-tier strategy (user decision 2026-09-08):
          1. Resolve a DCC executable via pipeline_hatch config and launch
             it (subprocess). Missing file / unconfigured DCC degrades to…
          2. …a clipboard fallback: a pxr quick-check one-liner the artist
             can paste, plus a status message telling them why.
        """
        if self._current_shot is None:
            self._status("Select a shot first", 4000)
            return

        show, seq, shot = self._current_shot
        from stage_weaver.core.pipeline.dcc_launch import plan_launch
        from stage_weaver.core.pipeline.paths import shot_output_path

        out_path = shot_output_path(
            show, seq, shot, publish_root=self.assembler.publish_root
        )
        # Houdini is the primary consumer of the assembly artifact (LOPs).
        plan = plan_launch("houdini", out_path, show=show, seq=seq, shot=shot)

        if plan.source == "clipboard" and plan.clipboard_text:
            from PySide6.QtWidgets import QApplication

            QApplication.clipboard().setText(plan.clipboard_text)
            self._status(plan.message, 7000)
            return

        if plan.command:
            try:
                import subprocess

                subprocess.Popen(plan.command)
            except Exception as exc:
                self._status(f"Launch failed: {exc}", 6000)
                return
            self._status(plan.message, 6000)
            return

        # Degenerate plan (nothing to launch / unsupported) — surface reason.
        self._status(plan.message or "Nothing to open.", 6000)

    def on_view_references(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.information(
            self.window,
            "View References",
            "TD feature — reference inspection is not implemented yet.",
        )

    # ── Helpers ───────────────────────────────────────────────

    def _refresh_preview(self, show: str, seq: str, shot: str) -> None:
        """Preview mirrors the disk: assembled artifact → stage tree, else empty.

        Reads the canonical output path — the same convention the assembler
        writes to — so re-selecting a shot always shows the latest published
        artifact. open_stage_latest reloads the pxr layer registry entry,
        avoiding stale content after an atomic re-publish (P5 lesson).
        """
        from stage_weaver.core.pipeline.paths import shot_output_path
        from stage_weaver.core.usd.stage_factory import open_stage_latest

        out_path = shot_output_path(
            show, seq, shot, publish_root=self.assembler.publish_root
        )
        try:
            stage = open_stage_latest(out_path)  # None when not assembled yet
        except Exception as exc:
            stage = None
            self._status(f"Preview failed: {exc}", 4000)
        self.window.preview_panel.set_stage(stage)
        # Far-left status-bar hint mirrors the empty grid (no artifact).
        self.window.set_preview_hint("" if stage is not None else NO_STAGE_HINT)

    def _current_spec(self) -> AssemblySpec | None:
        if self._current_shot is None:
            return None
        show, seq, shot = self._current_shot
        return AssemblySpec(show=show, seq=seq, shot=shot)

    def _status(self, message: str, timeout: int = 0) -> None:
        self.window.statusBar().showMessage(message, timeout)
