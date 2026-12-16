"""Keynotes panel — numbered keynote list editor."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QLineEdit,
    QMenu,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bimap.i18n import t
from bimap.ui._utils import compact_row, create_empty_state, show_help_dialog


def _badge(kp: Any) -> QIcon:
    """Dot in the marker colour, carrying the keynote number when there is one."""
    pix = QPixmap(20, 20)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(kp.icon_color))
    if kp.keynote_number is None:
        painter.drawEllipse(6, 6, 8, 8)
    else:
        painter.drawEllipse(1, 1, 18, 18)
        font = painter.font()
        font.setPixelSize(10)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, str(kp.keynote_number))
    painter.end()
    return QIcon(pix)


class KeynotesPanel(QWidget):
    """
    Lists every marker on the map, numbered ones first, and lets the user
    number, renumber, edit and delete them.

    Signals
    -------
    keynote_selected(keypoint_id_str)       row became current (user action)
    assign_keynote_requested(keypoint_id_str)
    clear_keynote_requested(keypoint_id_str)
    edit_requested(keypoint_id_str)         double-click
    delete_requested(keypoint_id_str)
    renumber_requested()                    close gaps / fix duplicates
    place_requested()                       empty-state button
    """

    keynote_selected = pyqtSignal(str)
    assign_keynote_requested = pyqtSignal(str)
    clear_keynote_requested = pyqtSignal(str)
    edit_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)
    renumber_requested = pyqtSignal()
    place_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)

        self._search = QLineEdit()
        self._search.setPlaceholderText(t("Search markers..."))
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._on_filter_changed)

        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_current_changed)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._list.itemSelectionChanged.connect(self._update_buttons)
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_menu)

        self._pages = QStackedWidget()
        self._pages.addWidget(create_empty_state(
            "📍", t("No markers yet"),
            t("Mark the places that matter; then number them for legends and prints."),
            [(t("📍  Place a marker"), self.place_requested.emit)],
        ))
        filled = QWidget()
        body = QVBoxLayout(filled)
        body.setContentsMargins(0, 0, 0, 0)
        body.addWidget(self._search)
        body.addWidget(self._list)

        self._btn_assign = QPushButton(t("Assign #"))
        self._btn_assign.setToolTip(t("Assign the next number to the selected marker"))
        self._btn_assign.clicked.connect(self._on_assign)
        self._btn_clear = QPushButton(t("Clear #"))
        self._btn_clear.setToolTip(t("Clear the number from the selected marker"))
        self._btn_clear.clicked.connect(self._on_clear)
        self._btn_renumber = QPushButton(t("Renumber"))
        self._btn_renumber.setToolTip(
            t("Renumber the numbered markers 1, 2, 3… keeping their order"))
        self._btn_renumber.clicked.connect(self.renumber_requested.emit)
        self._btn_delete = QPushButton(t("Delete"))
        self._btn_delete.setToolTip(t("Delete the selected marker"))
        self._btn_delete.clicked.connect(self._on_delete)
        body.addLayout(compact_row(self._btn_assign, self._btn_clear))
        body.addLayout(compact_row(self._btn_renumber, self._btn_delete))
        self._pages.addWidget(filled)
        layout.addWidget(self._pages)
        self._update_buttons()

    # ── Selection helpers ─────────────────────────────────────────────────── #
    def _current_id(self) -> str | None:
        item = self._list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _selected_keypoint(self) -> Any:
        kp_id = self._current_id()
        if not kp_id or self._project is None:
            return None
        return next((k for k in self._project.keypoints if str(k.id) == kp_id), None)

    def select_keypoint(self, kp_id: str | None) -> None:
        """Highlight *kp_id* (e.g. picked on the map) without emitting signals."""
        self._list.blockSignals(True)
        try:
            self._list.clearSelection()
            self._list.setCurrentItem(None)
            for row in range(self._list.count()):
                item = self._list.item(row)
                if kp_id and item.data(Qt.ItemDataRole.UserRole) == kp_id:
                    self._list.setCurrentItem(item)
                    self._list.scrollToItem(item)
                    break
        finally:
            self._list.blockSignals(False)
        self._update_buttons()

    def _update_buttons(self) -> None:
        kp = self._selected_keypoint()
        numbered = self._project is not None and any(
            k.keynote_number is not None for k in self._project.keypoints)
        self._btn_assign.setEnabled(kp is not None and kp.keynote_number is None)
        self._btn_clear.setEnabled(kp is not None and kp.keynote_number is not None)
        self._btn_delete.setEnabled(kp is not None)
        self._btn_renumber.setEnabled(numbered)

    # ── Events ────────────────────────────────────────────────────────────── #
    def _on_current_changed(self, current: QListWidgetItem | None, _prev) -> None:
        # Fires for mouse *and* keyboard navigation.
        if current is not None:
            kp_id = current.data(Qt.ItemDataRole.UserRole)
            if kp_id:
                self.keynote_selected.emit(kp_id)
        self._update_buttons()

    def _on_item_double_clicked(self, item: QListWidgetItem) -> None:
        self.edit_requested.emit(item.data(Qt.ItemDataRole.UserRole))

    def _on_filter_changed(self, _text: str) -> None:
        if self._project is not None:
            self.refresh(self._project)

    def _show_menu(self, pos) -> None:
        item = self._list.itemAt(pos)
        if item is None:
            return
        kp_id = item.data(Qt.ItemDataRole.UserRole)
        kp = next((k for k in self._project.keypoints if str(k.id) == kp_id), None) \
            if self._project else None
        if kp is None:
            return
        menu = QMenu(self)
        menu.addAction(t("Go to marker"), lambda: self.keynote_selected.emit(kp_id))
        menu.addAction(t("Edit…"), lambda: self.edit_requested.emit(kp_id))
        if kp.keynote_number is None:
            menu.addAction(t("Assign #"), lambda: self.assign_keynote_requested.emit(kp_id))
        else:
            menu.addAction(t("Clear #"), lambda: self.clear_keynote_requested.emit(kp_id))
        menu.addAction(t("Delete"), lambda: self.delete_requested.emit(kp_id))
        menu.exec(self._list.viewport().mapToGlobal(pos))

    def _show_help(self) -> None:
        show_help_dialog(self, t("Panel Help"), t("Markers panel help"))

    # ── Rendering ─────────────────────────────────────────────────────────── #
    @staticmethod
    def _label(kp: Any) -> str:
        label = kp.info_card.title or f"{t('Marker')} ({kp.lat:.4f}, {kp.lon:.4f})"
        extra = [v for v in (kp.layer, kp.group) if v and v != "Default"]
        return label + ("  ·  " + " / ".join(dict.fromkeys(extra)) if extra else "")

    def refresh(self, project: Any) -> None:
        current = self._current_id()
        scroll = self._list.verticalScrollBar().value()
        self._project = project
        needle = self._search.text().strip().lower()
        self._list.blockSignals(True)
        try:
            self._list.clear()
            # Numbered markers first (by number), then the rest in map order.
            ordered = sorted(
                enumerate(project.keypoints),
                key=lambda p: (p[1].keynote_number is None,
                               p[1].keynote_number or 0, p[0]))
            for _i, kp in ordered:
                label = self._label(kp)
                if needle and needle not in label.lower():
                    continue
                it = QListWidgetItem(_badge(kp), label)
                it.setData(Qt.ItemDataRole.UserRole, str(kp.id))
                tip = f"{kp.lat:.5f}, {kp.lon:.5f}"
                if not project.is_shown(kp):
                    it.setForeground(QColor("#888888"))
                    tip += "\n" + t("Hidden on the map")
                it.setToolTip(tip)
                self._list.addItem(it)
                if current and str(kp.id) == current:
                    self._list.setCurrentItem(it)
        finally:
            self._list.blockSignals(False)
        self._list.verticalScrollBar().setValue(scroll)
        self._pages.setCurrentIndex(1 if project.keypoints else 0)
        self._update_buttons()

    def _on_assign(self) -> None:
        kp_id = self._current_id()
        if kp_id:
            self.assign_keynote_requested.emit(kp_id)

    def _on_clear(self) -> None:
        kp_id = self._current_id()
        if kp_id:
            self.clear_keynote_requested.emit(kp_id)

    def _on_delete(self) -> None:
        kp_id = self._current_id()
        if kp_id:
            self.delete_requested.emit(kp_id)
