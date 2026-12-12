"""StageWeaver theme — dark palette + font scale + status colors.

Design system (mirrors Asset Manager conventions):
    Color (palette) → FontSize (6 levels) → Styles (QSS factory) → master_stylesheet()
"""

from __future__ import annotations

# ── Palette ─────────────────────────────────────────────────────────
class Color:
    """Dark-theme palette."""

    # Window / surfaces
    WINDOW = "#1b1e24"
    PANEL = "#232733"
    PANEL_ALT = "#2a2f3a"
    CARD = "#2e3440"

    # Borders / dividers
    BORDER = "#3a4150"
    DIVIDER = "#333a46"

    # Text
    TEXT = "#d8dee9"
    TEXT_DIM = "#9aa4b2"
    TEXT_FAINT = "#5f6b7a"

    # Accent (用神·木 — 墨绿)
    ACCENT = "#7ad0ac"
    ACCENT_HOVER = "#8fe0bd"
    ACCENT_DARK = "#4c9e7e"

    # Status
    OK = "#4caf7d"          # green
    WARNING = "#d9a13b"     # amber
    ERROR = "#d96b5f"       # red

    # Inputs
    INPUT_BG = "#1f232b"
    INPUT_BORDER = "#3a4150"
    SELECT_BG = "#2f3b4a"
    SELECT_TEXT = "#e8eef7"


# ── Font sizes (6 levels) ───────────────────────────────────────────
class FontSize:
    """Six-level type scale (px)."""

    TINY = 10
    SMALL = 11
    BASE = 12
    TITLE = 13
    SUBHEAD = 15
    HEADLINE = 18


# ── QSS factory ─────────────────────────────────────────────────────
def _base_qss() -> str:
    return f"""
    QWidget {{
        background-color: {Color.WINDOW};
        color: {Color.TEXT};
        font-size: {FontSize.BASE}px;
    }}
    QLabel {{
        background: transparent;
        color: {Color.TEXT};
    }}
    """


def _panel_qss() -> str:
    return f"""
    QWidget#central {{
        background: {Color.WINDOW};
    }}
    QWidget#panel {{
        background: {Color.PANEL};
        border: 1px solid {Color.BORDER};
        border-radius: 6px;
    }}
    QWidget#panelHeader {{
        background: transparent;
        border: none;
    }}
    QLabel#panelTitle {{
        color: {Color.TEXT_DIM};
        font-size: {FontSize.TITLE}px;
        font-weight: 600;
        background: transparent;
    }}
    """


def _input_qss() -> str:
    return f"""
    QLineEdit, QComboBox, QTableView, QTreeView {{
        background: {Color.INPUT_BG};
        color: {Color.TEXT};
        border: 1px solid {Color.INPUT_BORDER};
        border-radius: 4px;
        selection-background-color: {Color.SELECT_BG};
        selection-color: {Color.SELECT_TEXT};
    }}
    QLineEdit {{
        padding: 4px 8px;
    }}
    QComboBox {{
        padding: 3px 8px;
    }}
    QComboBox::drop-down {{
        border: none;
        width: 18px;
    }}
    QComboBox QAbstractItemView {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT};
        selection-background-color: {Color.SELECT_BG};
        selection-color: {Color.SELECT_TEXT};
    }}
    QHeaderView::section {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT_DIM};
        border: none;
        border-bottom: 1px solid {Color.BORDER};
        padding: 4px 6px;
        font-weight: 600;
    }}
    """


def _button_qss() -> str:
    return f"""
    QPushButton {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT};
        border: 1px solid {Color.BORDER};
        border-radius: 4px;
        padding: 5px 12px;
        font-size: {FontSize.BASE}px;
    }}
    QPushButton:hover {{
        background: {Color.CARD};
        border-color: {Color.ACCENT_DARK};
    }}
    QPushButton:pressed {{
        background: {Color.SELECT_BG};
        border-color: {Color.ACCENT};
    }}
    QPushButton:disabled {{
        color: {Color.TEXT_FAINT};
        background: {Color.PANEL};
        border-color: {Color.DIVIDER};
    }}
    QPushButton#primary {{
        background: {Color.ACCENT};
        color: #10241c;
        border: none;
        padding: 6px 16px;
        font-weight: 600;
    }}
    QPushButton#primary:hover {{
        background: {Color.ACCENT_HOVER};
    }}
    QPushButton#primary:pressed {{
        background: {Color.ACCENT_DARK};
    }}
    QPushButton#primary:disabled {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT_FAINT};
    }}
    """


def _status_qss() -> str:
    return f"""
    QStatusBar {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT_DIM};
    }}
    QStatusBar::item {{
        border: none;
    }}
    """


def _menu_qss() -> str:
    """Context menus (right-click on the preview tree, future row menus)."""
    return f"""
    QMenu {{
        background: {Color.PANEL_ALT};
        color: {Color.TEXT};
        border: 1px solid {Color.BORDER};
        border-radius: 4px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 5px 18px 5px 12px;
        border-radius: 3px;
    }}
    QMenu::item:selected {{
        background: {Color.SELECT_BG};
        color: {Color.SELECT_TEXT};
    }}
    QMenu::item:disabled {{
        color: {Color.TEXT_FAINT};
    }}
    QMenu::separator {{
        height: 1px;
        background: {Color.BORDER};
        margin: 4px 6px;
    }}
    """


def master_stylesheet() -> str:
    """Assemble the full application stylesheet."""
    return "\n".join(
        [
            _base_qss(),
            _panel_qss(),
            _input_qss(),
            _button_qss(),
            _status_qss(),
            _menu_qss(),
        ]
    )
