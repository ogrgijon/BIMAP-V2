"""Marker dock: placed points, marker types and zone styles.

A "type" is a preset of a marker: whatever is dropped from here onto the
map *is* a marker, and shows up in the "On map" tab.

The panel never mutates the project.  Every edit is sent out as
``change_requested(lists, description)`` so the main window can push one
undoable :class:`~bimap.engine.commands.SetProjectListsCommand`.
"""

from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

from PyQt6.QtCore import QMimeData, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.presets import (
    KIND_MARKER,
    KIND_STYLE,
    PRESET_MIME,
    encode_preset,
    merge_template_into,
    preset_from_keypoint,
    snapshot_lists,
)
from bimap.i18n import get_language, t
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project
from bimap.ui._utils import button_grid, compact_row, create_empty_state
from bimap.ui.dialogs.preset_dialogs import (
    MarkerPresetDialog,
    PresetPackDialog,
    StylePresetDialog,
    preset_pixmap,
    style_pixmap,
)

_ALL = "__all__"


class _DragList(QListWidget):
    """List whose items start a preset drag (``kind`` + item key as payload)."""

    def __init__(self, kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.kind = kind
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

    def mimeTypes(self) -> list[str]:  # noqa: N802
        return [PRESET_MIME]

    def mimeData(self, items) -> QMimeData:  # noqa: N802
        mime = QMimeData()
        if items:
            key = str(items[0].data(Qt.ItemDataRole.UserRole))
            payload = encode_preset(self.kind, key)
            mime.setData(PRESET_MIME, payload.encode("utf-8"))
            mime.setText(items[0].text())
        return mime

    def supportedDragActions(self) -> Qt.DropAction:  # noqa: N802
        return Qt.DropAction.CopyAction


class PalettePanel(QWidget):
    change_requested = pyqtSignal(dict, str)   # {attr: new list}, undo text
    marker_activated = pyqtSignal(str)         # preset id  (double-click)
    style_activated = pyqtSignal(str)          # style name (double-click)

    def __init__(self, parent: QWidget | None = None,
                 points_list: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project: Project | None = None
        self._selected_kp: Keypoint | None = None

        self._search = QLineEdit()
        self._search.setPlaceholderText(t("Search presets..."))
        self._search.textChanged.connect(self._rebuild)

        # Types tab
        self._group = QComboBox()
        self._group.currentIndexChanged.connect(self._rebuild)
        self._markers = _DragList(KIND_MARKER)
        self._markers.setViewMode(QListView.ViewMode.IconMode)
        self._markers.setResizeMode(QListView.ResizeMode.Adjust)
        self._markers.setMovement(QListView.Movement.Static)
        self._markers.setIconSize(QSize(32, 32))
        self._markers.setGridSize(QSize(80, 64))
        self._markers.setWordWrap(True)
        self._markers.itemDoubleClicked.connect(
            lambda it: self.marker_activated.emit(str(it.data(Qt.ItemDataRole.UserRole))))
        self._markers.itemSelectionChanged.connect(self._update_buttons)
        self._markers.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._markers.customContextMenuRequested.connect(self._marker_menu)

        self._btn_new = QPushButton(t("New…"))
        self._btn_new.clicked.connect(self._new_marker)
        self._btn_from_sel = QPushButton(t("From selection"))
        self._btn_from_sel.setToolTip(t("Save the selected marker as a type"))
        self._btn_from_sel.clicked.connect(self._marker_from_selection)
        self._btn_edit = QPushButton(t("Edit…"))
        self._btn_edit.clicked.connect(self._edit_marker)
        self._btn_del = QPushButton(t("Delete"))
        self._btn_del.clicked.connect(self._delete_marker)
        row = button_grid(
            self._btn_new, self._btn_from_sel, self._btn_edit, self._btn_del)

        mk = QWidget()
        mk_l = QVBoxLayout(mk)
        mk_l.setContentsMargins(0, 4, 0, 0)
        mk_l.addWidget(self._group)
        self._empty = create_empty_state(
            "📍", t("No marker types yet"),
            t("Get a ready-made pack or create your first type."),
            [],  # "New…" and the preset packs button are right below
        )
        self._empty.setVisible(False)
        mk_l.addWidget(self._empty, 1)
        mk_l.addWidget(self._markers, 1)
        mk_l.addLayout(row)

        # Styles tab
        self._styles = _DragList(KIND_STYLE)
        self._styles.setIconSize(QSize(56, 28))
        self._styles.itemDoubleClicked.connect(
            lambda it: self.style_activated.emit(str(it.data(Qt.ItemDataRole.UserRole))))
        self._styles.itemSelectionChanged.connect(self._update_buttons)
        self._styles.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._styles.customContextMenuRequested.connect(self._style_menu)
        self._s_new = QPushButton(t("New…"))
        self._s_new.clicked.connect(self._new_style)
        self._s_edit = QPushButton(t("Edit…"))
        self._s_edit.clicked.connect(self._edit_style)
        self._s_del = QPushButton(t("Delete"))
        self._s_del.clicked.connect(self._delete_style)
        s_row = compact_row(self._s_new, self._s_edit, self._s_del)
        st = QWidget()
        st_l = QVBoxLayout(st)
        st_l.setContentsMargins(0, 4, 0, 0)
        st_l.addWidget(self._styles, 1)
        st_l.addLayout(s_row)

        self._tabs = QTabWidget()
        self._points_list = points_list
        self._catalog = mk
        if points_list is not None:
            self._tabs.addTab(points_list, t("On map"))
        self._tabs.addTab(mk, t("Types"))
        self._tabs.addTab(st, t("Zone styles"))
        self._tabs.setCurrentWidget(mk)

        self._btn_packs = QPushButton(t("Get preset packs…"))
        self._btn_packs.clicked.connect(self._get_packs)
        usage = t("Drag onto the map. Double-click to place several in a row (Esc to stop). Drop a style on a zone or line to apply it.")
        self._markers.setToolTip(usage)
        self._styles.setToolTip(usage)

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.addWidget(self._search)
        root.addWidget(self._tabs, 1)
        root.addWidget(self._btn_packs)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self._update_buttons()

    # ── Public API ────────────────────────────────────────────────────────── #
    def refresh(self, project: Project) -> None:
        self._project = project
        current = self._group.currentData()
        self._group.blockSignals(True)
        self._group.clear()
        self._group.addItem(t("All sections"), _ALL)
        for g in dict.fromkeys(p.group or p.layer for p in project.symbol_palette):
            self._group.addItem(g, g)
        idx = self._group.findData(current)
        self._group.setCurrentIndex(max(idx, 0))
        self._group.blockSignals(False)
        self._rebuild()

    def show_placed(self) -> None:
        """Bring up the list of markers already on the map."""
        if self._points_list is not None:
            self._tabs.setCurrentWidget(self._points_list)

    def show_catalog(self) -> None:
        """Bring up the marker types that can be dragged onto the map."""
        self._tabs.setCurrentWidget(self._catalog)

    def _on_tab_changed(self, _index: int) -> None:
        # Search, packs and the drag hint only apply to types and styles.
        on_map = self._tabs.currentWidget() is self._points_list
        for widget in (self._search, self._btn_packs):
            widget.setVisible(not on_map)

    def set_selected_keypoint(self, kp: Keypoint | None) -> None:
        self._selected_kp = kp
        self._update_buttons()

    # ── Rendering ─────────────────────────────────────────────────────────── #
    def _rebuild(self, *_a) -> None:
        self._markers.clear()
        self._styles.clear()
        if self._project is None:
            return
        needle = self._search.text().strip().lower()
        group = self._group.currentData()
        for p in self._project.symbol_palette:
            if group not in (_ALL, None) and (p.group or p.layer) != group:
                continue
            if needle and needle not in p.label.lower():
                continue
            item = QListWidgetItem(QIcon(preset_pixmap(p, 40)), p.label)
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            item.setToolTip(f"{p.label} — {p.layer}")
            self._markers.addItem(item)
        for s in self._project.style_presets:
            if needle and needle not in s.name.lower():
                continue
            item = QListWidgetItem(QIcon(style_pixmap(s.zone_style)), s.name)
            item.setData(Qt.ItemDataRole.UserRole, s.name)
            self._styles.addItem(item)
        empty = not self._project.symbol_palette
        self._empty.setVisible(empty)
        self._markers.setVisible(not empty)
        self._update_buttons()

    def _update_buttons(self) -> None:
        has_project = self._project is not None
        m_sel = bool(self._markers.selectedItems())
        s_sel = bool(self._styles.selectedItems())
        self._btn_new.setEnabled(has_project)
        self._btn_packs.setEnabled(has_project)
        self._btn_edit.setEnabled(m_sel)
        self._btn_del.setEnabled(m_sel)
        self._btn_from_sel.setEnabled(has_project and self._selected_kp is not None)
        self._s_new.setEnabled(has_project)
        self._s_edit.setEnabled(s_sel)
        self._s_del.setEnabled(s_sel)

    # ── Marker types ────────────────────────────────────────────────────── #
    def _selected_marker_id(self) -> str | None:
        items = self._markers.selectedItems()
        return str(items[0].data(Qt.ItemDataRole.UserRole)) if items else None

    def _emit_palette(self, palette: list, text: str) -> None:
        self.change_requested.emit({"symbol_palette": palette}, text)

    def _new_marker(self) -> None:
        if self._project is None:
            return
        dlg = MarkerPresetDialog(self._project, None, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            palette = deepcopy(self._project.symbol_palette)
            palette.append(dlg.preset())
            self._emit_palette(palette, t("Add marker type"))

    def _marker_from_selection(self) -> None:
        if self._project is None or self._selected_kp is None:
            return
        dlg = MarkerPresetDialog(self._project, preset_from_keypoint(self._selected_kp), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            palette = deepcopy(self._project.symbol_palette)
            palette.append(dlg.preset())
            self._emit_palette(palette, t("Add marker type"))

    def _edit_marker(self) -> None:
        pid = self._selected_marker_id()
        if self._project is None or pid is None:
            return
        cur = next((p for p in self._project.symbol_palette if p.id == pid), None)
        if cur is None:
            return
        dlg = MarkerPresetDialog(self._project, cur, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            palette = [dlg.preset() if p.id == pid else deepcopy(p)
                       for p in self._project.symbol_palette]
            self._emit_palette(palette, t("Edit marker type"))

    def _delete_marker(self) -> None:
        pid = self._selected_marker_id()
        if self._project is None or pid is None:
            return
        palette = [deepcopy(p) for p in self._project.symbol_palette if p.id != pid]
        self._emit_palette(palette, t("Delete marker type"))

    def _duplicate_marker(self) -> None:
        pid = self._selected_marker_id()
        if self._project is None or pid is None:
            return
        palette = [deepcopy(p) for p in self._project.symbol_palette]
        src = next((p for p in palette if p.id == pid), None)
        if src is None:
            return
        copy = src.model_copy(deep=True, update={"id": uuid4().hex})
        suffix = " (copy)" if get_language() != "es" else " (copia)"
        copy.label = f"{src.label}{suffix}"
        palette.append(copy)
        self._emit_palette(palette, t("Duplicate marker type"))

    def _marker_menu(self, pos) -> None:
        if self._selected_marker_id() is None:
            return
        menu = QMenu(self)
        menu.addAction(t("Place on map"), lambda: self.marker_activated.emit(
            self._selected_marker_id() or ""))
        menu.addAction(t("Edit…"), self._edit_marker)
        menu.addAction(t("Duplicate"), self._duplicate_marker)
        menu.addAction(t("Delete"), self._delete_marker)
        menu.exec(self._markers.mapToGlobal(pos))

    def _style_menu(self, pos) -> None:
        if self._selected_style_name() is None:
            return
        menu = QMenu(self)
        menu.addAction(t("Apply to selection"), lambda: self.style_activated.emit(
            self._selected_style_name() or ""))
        menu.addAction(t("Edit…"), self._edit_style)
        menu.addAction(t("Delete"), self._delete_style)
        menu.exec(self._styles.viewport().mapToGlobal(pos))

    # ── Style presets ─────────────────────────────────────────────────────── #
    def _selected_style_name(self) -> str | None:
        items = self._styles.selectedItems()
        return str(items[0].data(Qt.ItemDataRole.UserRole)) if items else None

    def _new_style(self) -> None:
        if self._project is None:
            return
        names = {s.name for s in self._project.style_presets}
        dlg = StylePresetDialog(None, names, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            styles = deepcopy(self._project.style_presets)
            styles.append(dlg.preset())
            self.change_requested.emit({"style_presets": styles}, t("Add style preset"))

    def _edit_style(self) -> None:
        name = self._selected_style_name()
        if self._project is None or name is None:
            return
        cur = next((s for s in self._project.style_presets if s.name == name), None)
        if cur is None:
            return
        names = {s.name for s in self._project.style_presets}
        dlg = StylePresetDialog(cur, names, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            styles = [dlg.preset() if s.name == name else deepcopy(s)
                      for s in self._project.style_presets]
            self.change_requested.emit({"style_presets": styles}, t("Edit style preset"))

    def _delete_style(self) -> None:
        name = self._selected_style_name()
        if self._project is None or name is None:
            return
        styles = [deepcopy(s) for s in self._project.style_presets if s.name != name]
        self.change_requested.emit({"style_presets": styles}, t("Delete style preset"))

    # ── Packs ─────────────────────────────────────────────────────────────── #
    def _get_packs(self) -> None:
        if self._project is None:
            return
        dlg = PresetPackDialog(self._project, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.selected_ids():
            return
        lists = snapshot_lists(self._project)
        added = 0
        for tid in dlg.selected_ids():
            added += merge_template_into(lists, tid).total
        if not added:
            QMessageBox.information(self, t("Get Preset Packs"),
                                    t("Everything in the selected packs is already in this project."))
            return
        self.change_requested.emit(lists, t("Add preset packs"))
