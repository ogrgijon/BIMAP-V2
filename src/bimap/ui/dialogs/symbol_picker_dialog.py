"""Picker for the built-in technical symbols and the project's symbol palette."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from bimap.data.symbol_library import (
    CATEGORIES,
    SYMBOLS,
    category_label,
    symbol_entry,
    symbol_pixmap,
)
from bimap.i18n import t
from bimap.models.project import Project

_PALETTE, _ALL = "__palette__", "__all__"


class SymbolPickerDialog(QDialog):
    """After ``exec()`` accepted, ``selected`` holds the chosen preset dict:
    ``{"icon": str, "color": str | None, "layer": str, "group": str, "form_design_id": str}``.
    Library-only symbols carry ``color=None`` (keep the keypoint's own colour)."""

    def __init__(self, project: Project | None, current_icon: str = "",
                 default_color: str = "#2C3E50", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Choose Symbol"))
        self.setMinimumSize(660, 520)
        self.selected: dict[str, Any] | None = None
        self._project = project
        self._default_color = default_color

        layout = QVBoxLayout(self)
        self._filter = QComboBox()
        has_palette = bool(project and project.symbol_palette)
        if has_palette:
            self._filter.addItem(t("Project palette"), _PALETTE)
        self._filter.addItem(t("All symbols"), _ALL)
        for cat in CATEGORIES:
            self._filter.addItem(category_label(cat), cat)
        self._filter.currentIndexChanged.connect(self._populate)
        layout.addWidget(self._filter)

        self._search = QLineEdit()
        self._search.setPlaceholderText(t("Search symbols..."))
        self._search.textChanged.connect(self._populate)
        layout.addWidget(self._search)

        self._list = QListWidget()
        self._list.setViewMode(QListView.ViewMode.IconMode)
        self._list.setResizeMode(QListView.ResizeMode.Adjust)
        self._list.setMovement(QListView.Movement.Static)
        self._list.setIconSize(QSize(44, 44))
        self._list.setGridSize(QSize(110, 88))
        self._list.setWordWrap(True)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.itemDoubleClicked.connect(lambda _i: self._accept())
        layout.addWidget(self._list, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._populate()
        for i in range(self._list.count()):
            data = self._list.item(i).data(Qt.ItemDataRole.UserRole)
            if data and data["icon"] == current_icon:
                self._list.setCurrentRow(i)
                break

    def _entries(self) -> list[dict[str, Any]]:
        mode = self._filter.currentData()
        if mode == _PALETTE and self._project:
            return [
                {"icon": p.icon, "label": p.label or (symbol_entry(p.icon).label if symbol_entry(p.icon) else p.icon),
                 "color": p.color, "layer": p.layer, "group": p.group,
                 "form_design_id": p.form_design_id}
                for p in self._project.symbol_palette
            ]
        out = []
        for sym in SYMBOLS.values():
            if mode in (_ALL, None) or sym.category == mode:
                out.append({"icon": sym.value, "label": sym.label, "color": None,
                            "layer": "", "group": "", "form_design_id": ""})
        return out

    def _populate(self, *_args) -> None:
        needle = self._search.text().strip().lower()
        self._list.clear()
        for entry in self._entries():
            if needle and needle not in entry["label"].lower():
                continue
            sym = symbol_entry(entry["icon"])
            if sym is None:
                continue
            color = entry["color"] or self._default_color
            item = QListWidgetItem(QIcon(symbol_pixmap(sym.id, color, 44)), entry["label"])
            item.setToolTip(entry["label"])
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self._list.addItem(item)

    def _accept(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        self.selected = dict(item.data(Qt.ItemDataRole.UserRole))
        self.accept()
