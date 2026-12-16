"""Marker catalogue: choose the type before placing a point.

Lists the types of the open project and every type shipped in the preset packs.
The dialog never touches the project; ``choice()`` tells the caller what to do.
"""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bimap.data.symbol_library import SYMBOLS, symbol_pixmap, symbol_value
from bimap.engine.project_templates import TEMPLATES, template_name
from bimap.i18n import t
from bimap.models.project import Project
from bimap.ui.dialogs.preset_dialogs import MarkerPresetDialog, preset_pixmap

_PROJECT = "__project__"
_ROLE = Qt.ItemDataRole.UserRole

# choice() values: ("generic",) | ("project", preset_id)
#                  | ("pack", template_id, icon) | ("new", PaletteSymbol)
#                  | ("configure", "project" | "pack", ...)


class TypePickerDialog(QDialog):
    def __init__(self, project: Project, current: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Marker Catalogue"))
        self.resize(940, 620)
        self._project = project
        self._choice: tuple | None = None

        self._search = QLineEdit()
        self._search.setPlaceholderText(t("Search all types..."))
        self._search.textChanged.connect(self._rebuild)

        self._sections = QListWidget()
        self._sections.setFixedWidth(230)
        if project.symbol_palette:
            self._add_section(t("In this project"), _PROJECT)
        for tpl in TEMPLATES:
            if tpl.symbols:
                # The "blank" pack holds the general-purpose types.
                name = t("General") if tpl.id == "blank" else template_name(tpl)
                self._add_section(name, tpl.id)

        self._types = QListWidget()
        self._types.setViewMode(QListView.ViewMode.IconMode)
        self._types.setResizeMode(QListView.ResizeMode.Adjust)
        self._types.setMovement(QListView.Movement.Static)
        self._types.setIconSize(QSize(40, 40))
        self._types.setGridSize(QSize(112, 88))
        self._types.setWordWrap(True)
        self._types.itemDoubleClicked.connect(lambda _item: self._accept_selected())
        self._types.itemSelectionChanged.connect(self._update_buttons)

        columns = QHBoxLayout()
        columns.addWidget(self._sections)
        columns.addWidget(self._types, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._btn_place = buttons.addButton(
            t("Place on map"), QDialogButtonBox.ButtonRole.AcceptRole)
        self._btn_place.setDefault(True)
        self._btn_configure = QPushButton(t("Configure…"))
        self._btn_configure.setToolTip(t("Choose the form and viewer of the selected marker"))
        self._btn_configure.setAutoDefault(False)
        self._btn_configure.clicked.connect(self._configure)
        buttons.addButton(self._btn_configure, QDialogButtonBox.ButtonRole.ActionRole)
        for text, slot in ((t("Plain marker"), self._generic), (t("New marker…"), self._new)):
            button = QPushButton(text)
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            buttons.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.accepted.connect(self._accept_selected)
        buttons.rejected.connect(self.reject)

        root = QVBoxLayout(self)
        root.addWidget(self._search)
        root.addLayout(columns, 1)
        root.addWidget(buttons)

        self._sections.currentRowChanged.connect(self._rebuild)
        self._sections.setCurrentRow(0)
        self._select(current)
        self._types.setFocus()

    def choice(self) -> tuple | None:
        return self._choice

    # ── Contents ────────────────────────────────────────────────────────────── #
    def _add_section(self, text: str, key: str) -> None:
        item = QListWidgetItem(text)
        item.setData(_ROLE, key)
        self._sections.addItem(item)

    def _entries(self, key: str) -> list[tuple[str, QIcon, tuple]]:
        if key == _PROJECT:
            return [(p.label, QIcon(preset_pixmap(p, 40)), ("project", p.id))
                    for p in self._project.symbol_palette]
        tpl = next(tpl for tpl in TEMPLATES if tpl.id == key)
        colors = {layer.key: layer.color for layer in tpl.layers}
        return [
            (SYMBOLS[s.symbol].label,
             QIcon(symbol_pixmap(s.symbol, colors.get(s.layer, "#546E7A"), 40)),
             ("pack", tpl.id, symbol_value(s.symbol)))
            for s in tpl.symbols
        ]

    def _rebuild(self, *_args) -> None:
        self._types.clear()
        needle = self._search.text().strip().lower()
        self._sections.setEnabled(not needle)
        if needle:
            keys = [self._sections.item(i).data(_ROLE) for i in range(self._sections.count())]
        else:
            item = self._sections.currentItem()
            keys = [item.data(_ROLE)] if item else []
        seen: set[str] = set()
        for key in keys:
            for label, icon, value in self._entries(key):
                if needle and (needle not in label.lower() or label.lower() in seen):
                    continue
                seen.add(label.lower())
                entry = QListWidgetItem(icon, label)
                entry.setData(_ROLE, value)
                entry.setToolTip(label)
                self._types.addItem(entry)
        if self._types.count():
            self._types.setCurrentRow(0)
        self._update_buttons()

    def _select(self, preset_id: str) -> None:
        for row in range(self._types.count()):
            if self._types.item(row).data(_ROLE) == ("project", preset_id):
                self._types.setCurrentRow(row)

    def _update_buttons(self) -> None:
        if hasattr(self, "_btn_place"):
            selected = bool(self._types.selectedItems())
            self._btn_place.setEnabled(selected)
            self._btn_configure.setEnabled(selected)

    # ── Results ─────────────────────────────────────────────────────────────── #
    def _accept_selected(self) -> None:
        items = self._types.selectedItems()
        if items:
            self._choice = tuple(items[0].data(_ROLE))
            self.accept()

    def _configure(self) -> None:
        items = self._types.selectedItems()
        if items:
            self._choice = ("configure", *items[0].data(_ROLE))
            self.accept()

    def _generic(self) -> None:
        self._choice = ("generic",)
        self.accept()

    def _new(self) -> None:
        dlg = MarkerPresetDialog(self._project, None, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._choice = ("new", dlg.preset())
            self.accept()
