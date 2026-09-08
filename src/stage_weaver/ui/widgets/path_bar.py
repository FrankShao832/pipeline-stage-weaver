"""PathBar — Show / Seq / Shot breadcrumb path bar (W5.1).

Borrows the USD Manager address-bar mental model: the current selection is
shown as a navigable breadcrumb (Show ▸ Seq ▸ Shot). Clicking a segment
steps BACK to that level (clears deeper selection), like clicking a folder
in an address bar.

Segments are plain text buttons styled as breadcrumb crumbs:
    ┌────────────┬───────┬─────────┐
    │  CyberPunk  ▸  seq001_city  ▸  cy_city_0010  │
    └────────────┴───────┴─────────┘
Only segments with a real value are enabled; the deepest selected segment
acts as a label (clicking it is a no-op). Clicking Show/Seq retreats.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from stage_weaver.ui.styles.theme import Color

_SEP = "▸"
_DIM = "#5f6b7a"  # separator color (matches TEXT_FAINT)
EMPTY = "—"


class PathBar(QWidget):
    """Breadcrumb path bar reflecting the current show/seq/shot selection.

    Emits `segment_clicked(level)` where level is "show" | "seq" | "shot".
    """

    segment_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._show = ""
        self._seq = ""
        self._shot = ""
        self.setObjectName("panel")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self._icon = QLabel("⤴ ")
        self._icon.setStyleSheet(
            f"color: {Color.TEXT_FAINT}; font-size: 12px; background: transparent;"
        )
        layout.addWidget(self._icon)

        self._btn_show = self._make_crumb()
        self._sep_show = self._make_separator()
        self._btn_seq = self._make_crumb()
        self._sep_seq = self._make_separator()
        self._btn_shot = self._make_crumb()

        for btn in (self._btn_show, self._btn_seq, self._btn_shot):
            layout.addWidget(btn)
        layout.addWidget(self._sep_show)
        layout.addWidget(self._sep_seq)
        layout.addStretch(1)

        self._btn_show.clicked.connect(lambda: self.segment_clicked.emit("show"))
        self._btn_seq.clicked.connect(lambda: self.segment_clicked.emit("seq"))
        self._btn_shot.clicked.connect(lambda: self.segment_clicked.emit("shot"))

        self.set_context("", "", "")

    # ── Public ────────────────────────────────────────────────

    def set_context(self, show: str, seq: str, shot: str) -> None:
        """Update the breadcrumb from the current selection.

        Empty string hides/empties that segment; deeper segments clear when
        their parent has no value (e.g. no show → whole bar is empty).
        """
        self._show = show or ""
        self._seq = seq if self._show else ""
        self._shot = shot if self._seq else ""

        self._btn_show.setText(self._show or EMPTY)
        self._btn_show.setEnabled(bool(self._show))
        self._btn_show.setToolTip("Back to Show level" if self._show else "")

        self._sep_show.setVisible(bool(self._show))

        self._btn_seq.setText(self._seq or EMPTY)
        self._btn_seq.setEnabled(bool(self._seq))
        self._btn_seq.setToolTip("Back to Sequence level" if self._seq else "")

        self._sep_seq.setVisible(bool(self._seq))

        # Shot segment is informational (never a click target).
        self._btn_shot.setText(self._shot or EMPTY)
        self._btn_shot.setEnabled(False)
        self._btn_shot.setToolTip("Current shot")

    @property
    def context(self) -> tuple[str, str, str]:
        """Current (show, seq, shot) — may contain empty strings."""
        return self._show, self._seq, self._shot

    # ── Internals ─────────────────────────────────────────────

    def _make_crumb(self) -> QPushButton:
        btn = QPushButton(EMPTY)
        btn.setFlat(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {Color.TEXT};"
            f" border: none; padding: 2px 6px; font-size: 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ color: {Color.ACCENT}; text-decoration: underline; }}"
            f"QPushButton:disabled {{ color: {Color.TEXT_FAINT}; font-weight: 400; }}"
        )
        return btn

    def _make_separator(self) -> QLabel:
        lbl = QLabel(_SEP)
        lbl.setStyleSheet(f"color: {_DIM}; background: transparent; font-size: 12px;")
        return lbl
