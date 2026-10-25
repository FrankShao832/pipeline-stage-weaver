"""Shot list panel — right pane.

Show/Seq filters + search + shot list table (DB driven via catalog reader).
Right-click a shot to copy its name or its show/seq/shot path.
"""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from stage_weaver.ui.models.shot_list_model import ShotListModel
from stage_weaver.ui.styles.theme import Color

PANEL_BG = Color.PANEL
TITLE_COLOR = Color.TEXT_DIM


class ShotListPanel(QWidget):
    """Right pane: show/seq filters + search + shot table.

    Emits `shot_selected(show, seq, shot_name)` for the controller.
    """

    shot_selected = Signal(str, str, str)
    filters_changed = Signal(str, str)
    #: Transient user feedback → main window status bar.
    message = Signal(str)

    def __init__(self, reader, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._reader = reader
        self.setObjectName("panel")
        self.setStyleSheet(
            f"#panel {{ background: {PANEL_BG}; border-radius: 6px; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Header
        title = QLabel("Shot List")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # Filters row: Show | Seq
        filters = QHBoxLayout()
        filters.setSpacing(6)
        self.show_combo = QComboBox()
        self.seq_combo = QComboBox()
        self.show_combo.setMinimumWidth(110)
        self.seq_combo.setMinimumWidth(150)
        filters.addWidget(self.show_combo, 1)
        filters.addWidget(self.seq_combo, 1)
        layout.addLayout(filters)

        # Search
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search shots…")
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)

        # Table
        self.model = ShotListModel(reader)
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        # Column policy: the shot name stretches, the rest size to content so
        # nothing (Status especially) gets squeezed out of the narrow pane.
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        # Same right-click affordance as the other two panes.
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_context_menu_requested)
        layout.addWidget(self.table, stretch=1)

        # Wire up
        self.show_combo.currentTextChanged.connect(self._on_show_changed)
        self.seq_combo.currentTextChanged.connect(self._on_seq_changed)
        self.search.textChanged.connect(self._apply_search)
        self.table.selectionModel().currentRowChanged.connect(self._on_row_changed)

        self._reload_shows()

    # ── Public ────────────────────────────────────────────────

    def reload(self) -> None:
        """Reload shows/sequences from the reader."""
        self._reload_shows()

    def current_selection(self) -> tuple[str, str, str]:
        show = self.show_combo.currentText()
        seq = self.seq_combo.currentText()
        index = self.table.currentIndex()
        shot = self.model.shot_at(index.row()) or {}
        return show, seq, shot.get("name", "")

    # ── Context menu (copy) ───────────────────────────────────

    def _on_context_menu_requested(self, pos: QPoint) -> None:
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        self.build_context_menu(index).exec(
            self.table.viewport().mapToGlobal(pos)
        )

    def build_context_menu(self, index: QModelIndex) -> QMenu:
        """Right-click menu for one shot row (test seam for its actions)."""
        menu = QMenu(self.table)
        shot = self.model.shot_at(index.row())
        enabled = shot is not None

        name_act = menu.addAction("Copy Shot Name")
        name_act.setEnabled(enabled)
        name_act.triggered.connect(self.copy_shot_name)

        ref_act = menu.addAction("Copy Show / Seq / Shot")
        ref_act.setEnabled(enabled)
        ref_act.triggered.connect(self.copy_shot_reference)
        return menu

    def copy_shot_name(self) -> str:
        _show, _seq, shot = self.current_selection()
        if shot:
            self._copy(shot)
        return shot

    def copy_shot_reference(self) -> str:
        show, seq, shot = self.current_selection()
        text = "/".join(part for part in (show, seq, shot) if part)
        if shot and text:
            self._copy(text)
        return text

    def _copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.message.emit(f"Copied: {text}")

    def navigate_to(self, show: str, seq: str, shot: str) -> bool:
        """Programmatic navigation (session restore / deep links).

        Drives the same signal chain a user click would (filter change →
        table reload → row selection → shot_selected). Returns True when
        the shot row was found and selected.
        """
        if not (show and seq and shot):
            return False
        if self.show_combo.findText(show) < 0:
            return False
        self.show_combo.setCurrentText(show)   # → _load_sequences
        if self.seq_combo.findText(seq) < 0:
            return False
        self.seq_combo.setCurrentText(seq)     # → _load_shots
        for row in range(self.model.rowCount()):
            s = self.model.shot_at(row) or {}
            if s.get("name") == shot:
                self.table.setCurrentIndex(self.model.index(row, 0))
                return True                    # → _on_row_changed → shot_selected
        return False

    def retreat_to(self, level: str) -> None:
        """PathBar up-navigation: move focus back to a shallower level.

        level == "show": keep the current show, snap the sequence filter
            back to its first item (no shot selected).
        level == "seq":  keep show+seq, clear the shot selection.
        level == "shot": no-op (leaf level).

        Clears the shot selection and re-emits shot_selected(show, seq, "")
        so the controller can reset the manifest / path bar.
        """
        if level == "show":
            show = self.show_combo.currentText()
            if show:
                self._load_sequences(show)  # resets seq to first, reloads shots
        elif level not in ("seq", "shot"):
            return

        self.table.clearSelection()
        self.table.setCurrentIndex(QModelIndex())  # no current row
        show = self.show_combo.currentText()
        seq = self.seq_combo.currentText()
        if show and seq:
            self.shot_selected.emit(show, seq, "")

    # ── Internals ─────────────────────────────────────────────

    def _reload_shows(self) -> None:
        self.show_combo.blockSignals(True)
        self.show_combo.clear()
        shows = self._reader.list_shows()
        for s in shows:
            self.show_combo.addItem(s["name"])
        self.show_combo.blockSignals(False)
        if shows:
            self._load_sequences(shows[0]["name"])

    def _load_sequences(self, show: str) -> None:
        self.seq_combo.blockSignals(True)
        self.seq_combo.clear()
        for seq in self._reader.list_sequences(show):
            self.seq_combo.addItem(seq["name"])
        self.seq_combo.blockSignals(False)
        if self.seq_combo.count():
            self._load_shots(show, self.seq_combo.currentText())

    def _load_shots(self, show: str, seq: str) -> None:
        self.model.set_show_seq(show, seq)
        self._apply_search()
        self.filters_changed.emit(show, seq)

    def _on_show_changed(self, show: str) -> None:
        if show:
            self._load_sequences(show)

    def _on_seq_changed(self, seq: str) -> None:
        show = self.show_combo.currentText()
        if show and seq:
            self._load_shots(show, seq)

    def _apply_search(self) -> None:
        text = self.search.text().strip().lower()
        for row in range(self.model.rowCount()):
            shot = self.model.shot_at(row)
            match = not text or (shot and text in shot.get("name", "").lower())
            self.table.setRowHidden(row, not match)

    def _on_row_changed(self, current, _previous) -> None:
        if current.isValid():
            shot = self.model.shot_at(current.row())
            if shot:
                show = self.show_combo.currentText()
                seq = self.seq_combo.currentText()
                self.shot_selected.emit(show, seq, shot["name"])
