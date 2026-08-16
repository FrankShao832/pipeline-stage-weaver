"""Status badge — small colored chip for ok / outdated / missing."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from stage_weaver.ui.styles.theme import Color

_STATUS_STYLE = {
    "ok": (Color.OK, "#10241b"),
    "outdated": (Color.WARNING, "#2a2110"),
    "missing": (Color.ERROR, "#2a1512"),
}


class StatusBadge(QLabel):
    """Chip label: colored dot + status text.

    set_status('ok' | 'outdated' | 'missing') paints the badge;
    empty/None clears it.
    """

    def __init__(self, status: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(status)

    def set_status(self, status: str) -> None:
        fg, bg = _STATUS_STYLE.get(status, (Color.TEXT_FAINT, Color.PANEL_ALT))
        text = status if status else "—"
        self.setText(text)
        self.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: 8px;"
            f"padding: 1px 8px; font-size: 11px; font-weight: 600;"
        )
