"""Data sources manager panel."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bimap.i18n import t
from bimap.models.data_source import DataSource
from bimap.ui._utils import (
    button_grid,
    compact_row,
    create_empty_state,
    show_help_dialog,
)

# ── Colour palette for states ─────────────────────────────────────────────────
_DOT_OK = "color: #22c55e; font-size: 11px;"          # green
_DOT_ERROR = "color: #ef4444; font-size: 11px;"       # red
_DOT_CONNECTING = "color: #f97316; font-size: 11px;"  # orange
_DOT_IDLE = "color: #9ca3af; font-size: 11px;"        # grey

_TYPE_COLORS: dict[str, str] = {
    "wfs":        "#3b82f6",  # blue
    "geojson":    "#10b981",  # teal
    "csv":        "#f59e0b",  # amber
    "excel":      "#f59e0b",
    "rest_api":   "#ec4899",  # pink
    "sql":        "#6366f1",  # indigo
    "gsheets":    "#22c55e",  # green
}


def _fmt_time(iso: str) -> str:
    """Return a short human-readable time string from an ISO 8601 datetime."""
    try:
        dt = datetime.fromisoformat(iso)
        now = datetime.now()
        delta = now - dt
        if delta.total_seconds() < 60:
            return t("just now")
        if delta.total_seconds() < 3600:
            return t("{m}m ago").format(m=int(delta.total_seconds() // 60))
        if delta.days == 0:
            return dt.strftime("%H:%M:%S")
        return dt.strftime("%d/%m %H:%M")
    except (ValueError, OSError):
        return iso[:19] if iso else ""


# ── Source card widget ────────────────────────────────────────────────────────

class _SourceCard(QFrame):
    """Compact info card for one DataSource row."""

    _NORMAL_BG = "_SourceCard { background: #252526; border: 1px solid #333; border-radius: 8px; }" \
                 "_SourceCard:hover { border-color: #555; background: #2a2a2d; }"
    _SELECTED_BG = "_SourceCard { background: #0b3a5c; border: 1px solid #007ACC; border-radius: 8px; }"

    def set_selected(self, selected: bool) -> None:
        self.setStyleSheet(self._SELECTED_BG if selected else self._NORMAL_BG)

    def __init__(self, ds: DataSource, layer_color: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._layer_color = layer_color
        self.setStyleSheet(self._NORMAL_BG)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(1)

        # ── Row 1: dot · name · type badge ───────────────────────────────────
        top = QHBoxLayout()
        top.setSpacing(4)

        self._dot = QLabel("●")
        self._dot.setFixedWidth(14)
        top.addWidget(self._dot)

        self._swatch = QLabel()
        self._swatch.setFixedSize(10, 10)
        top.addWidget(self._swatch)

        self._name_lbl = QLabel()
        self._name_lbl.setStyleSheet("font-weight: bold; font-size: 12px;")
        top.addWidget(self._name_lbl, 1)

        self._auto_lbl = QLabel("⏱")
        top.addWidget(self._auto_lbl)

        self._type_lbl = QLabel()
        self._type_lbl.setStyleSheet("font-size: 9px; padding: 1px 4px; border-radius: 3px;")
        top.addWidget(self._type_lbl)

        root.addLayout(top)

        # ── Row 2: status line ────────────────────────────────────────────────
        self._status_lbl = QLabel()
        self._status_lbl.setStyleSheet("color: #6b7280; font-size: 10px; padding-left: 18px;")
        root.addWidget(self._status_lbl)

        # ── Row 3: error line (hidden when no error) ─────────────────────────
        self._error_lbl = QLabel()
        self._error_lbl.setStyleSheet("color: #ef4444; font-size: 10px; padding-left: 18px;")
        self._error_lbl.setWordWrap(True)
        self._error_lbl.setVisible(False)
        root.addWidget(self._error_lbl)

        self.update_ds(ds)

    def update_ds(self, ds: DataSource) -> None:
        """Re-render the card with fresh data from *ds*."""
        self._name_lbl.setText(ds.name)
        self._swatch.setVisible(bool(self._layer_color))
        if self._layer_color:
            self._swatch.setStyleSheet(
                f"background: {QColor(self._layer_color).name()}; border-radius: 5px;")
            self._swatch.setToolTip(t("Colour of its map layer"))
        auto = str(getattr(ds.refresh_mode, "value", ds.refresh_mode)) == "interval"
        self._auto_lbl.setVisible(auto)
        self._auto_lbl.setToolTip(
            t("Refreshes every {s} s").format(s=ds.refresh_interval_sec) if auto else "")
        self._name_lbl.setStyleSheet(
            "font-weight: bold; font-size: 12px;" + ("" if ds.enabled else " color: #6b7280;"))
        self.setToolTip("" if ds.enabled else t("Disabled source"))

        # Type badge
        color = _TYPE_COLORS.get(str(ds.source_type), "#6b7280")
        self._type_lbl.setText(str(ds.source_type).upper())
        self._type_lbl.setStyleSheet(
            f"font-size: 9px; padding: 1px 4px; border-radius: 3px;"
            f" background: {color}22; color: {color}; border: 1px solid {color}55;"
        )

        # Status dot + line
        state = getattr(ds, "connection_state", "")
        if state == "connecting":
            self._dot.setStyleSheet(_DOT_CONNECTING)
            self._dot.setToolTip(t("Connecting…"))
            status = t("Connecting…")
        elif ds.last_error or state == "error":
            self._dot.setStyleSheet(_DOT_ERROR)
            self._dot.setToolTip(t("Error"))
            status = t("Error")
        elif ds.last_refresh:
            self._dot.setStyleSheet(_DOT_OK)
            self._dot.setToolTip(t("Connected"))
            row_part = (
                t("{n} rows").format(n=getattr(ds, "row_count", 0))
                if getattr(ds, "row_count", 0) else ""
            )
            ms = getattr(ds, "last_refresh_ms", 0)
            ms_part = f"{ms}\u202fms" if ms else ""
            time_part = _fmt_time(ds.last_refresh)
            parts = [p for p in (time_part, row_part, ms_part) if p]
            status = "  ·  ".join(parts)
        else:
            self._dot.setStyleSheet(_DOT_IDLE)
            self._dot.setToolTip(t("Not refreshed"))
            status = t("Not refreshed")

        self._status_lbl.setText(status)

        if ds.last_error:
            truncated = ds.last_error if len(ds.last_error) <= 120 else ds.last_error[:117] + "…"
            self._error_lbl.setText(truncated)
            self._error_lbl.setVisible(True)
        else:
            self._error_lbl.setVisible(False)


# ── Panel ─────────────────────────────────────────────────────────────────────

class DataPanel(QWidget):
    """
    Lists configured data sources and lets the user add/edit/remove/refresh them.

    Signals
    -------
    add_requested()
    add_own_requested()
    edit_requested(source_id_str)
    remove_requested(source_id_str)
    refresh_requested(source_id_str)
    """

    add_requested = pyqtSignal()        # open the data explorer
    add_own_requested = pyqtSignal()    # connect a file / database / service
    edit_requested = pyqtSignal(str)
    remove_requested = pyqtSignal(str)
    refresh_requested = pyqtSignal(str)
    fit_requested = pyqtSignal(str)      # fly-to data extent
    inspect_requested = pyqtSignal(str)  # open Data Studio for a source
    refresh_all_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._project = None
        self._cards: dict[str, _SourceCard] = {}   # source_id → card widget
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(4)

        self._summary = QLabel()
        self._summary.setTextFormat(Qt.TextFormat.RichText)
        self._summary.setStyleSheet("font-size: 11px; padding: 2px 4px;")
        self._btn_all = QPushButton("⟳")
        self._btn_all.setFixedWidth(30)
        self._btn_all.setToolTip(t("Refresh all data sources"))
        self._btn_all.clicked.connect(self.refresh_all_requested)
        self._search = QLineEdit()
        self._search.setPlaceholderText(t("🔍 Filter sources…"))
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filter)

        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.setSpacing(2)
        self._list.setStyleSheet(
            "QListWidget { outline: 0; }"
            "QListWidget::item { border-radius: 4px; padding: 1px; }"
            "QListWidget::item:selected { background: transparent; }"
        )
        self._list.currentItemChanged.connect(self._on_selection_highlight)
        self._list.itemDoubleClicked.connect(lambda _item: self._on_inspect())
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._on_context_menu)

        self._pages = QStackedWidget()
        self._pages.addWidget(create_empty_state(
            "📊", t("No data yet"),
            t("Add ready-made open data, or bring your own file or service."),
            [(t("🧭  Explore open data"), self.add_requested.emit),
             (t("📂 Use my own data…"), self.add_own_requested.emit)],
        ))
        filled_page = QWidget()
        filled = QVBoxLayout(filled_page)
        filled.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        head.addWidget(self._summary, 1)
        head.addWidget(self._btn_all)
        filled.addLayout(head)
        filled.addWidget(self._search)
        filled.addWidget(self._list, 1)

        btn_add = QPushButton(t("🧭 Explore"))
        btn_add.setToolTip(t("Browse ready-made free geodata (Catastro, Eurostat, USGS…) and add it with one click"))
        btn_add.clicked.connect(self.add_requested)
        btn_own = QPushButton(t("📂 My data…"))
        btn_own.setToolTip(t("Connect a file, database, API or OGC service (WFS) as a data source"))
        btn_own.clicked.connect(self.add_own_requested)
        filled.addLayout(compact_row(btn_add, btn_own))

        self._btn_inspect = QPushButton(t("🔬 Inspect"))
        self._btn_inspect.setToolTip(
            t("Open Data Studio: browse the rows, understand the columns and style the map layer"))
        self._btn_inspect.setDefault(True)
        self._btn_inspect.clicked.connect(self._on_inspect)
        self._btn_fly = QPushButton(t("🎯 Fly to"))
        self._btn_fly.setToolTip(t("Zoom map to the extent of this data source"))
        self._btn_fly.clicked.connect(self._on_fly)
        self._btn_refresh = QPushButton(t("⟳ Refresh"))
        self._btn_refresh.setToolTip(t("Reload data from the selected source"))
        self._btn_refresh.clicked.connect(self._on_refresh)
        self._btn_edit = QPushButton(t("✏ Edit"))
        self._btn_edit.setToolTip(t("Edit the selected data source configuration"))
        self._btn_edit.clicked.connect(self._on_edit)
        self._btn_remove = QPushButton(t("🗑 Remove"))
        self._btn_remove.setToolTip(t("Remove the selected data source from the project"))
        self._btn_remove.clicked.connect(self._on_remove)
        filled.addLayout(button_grid(
            self._btn_inspect, self._btn_fly, self._btn_refresh, self._btn_edit, self._btn_remove))

        self._pages.addWidget(filled_page)
        layout.addWidget(self._pages)
        self._update_buttons()

    def _update_buttons(self) -> None:
        has = self._selected_id() is not None
        for button in (self._btn_inspect, self._btn_fly, self._btn_refresh, self._btn_edit, self._btn_remove):
            button.setEnabled(has)

    def _on_context_menu(self, pos) -> None:
        item = self._list.itemAt(pos)
        if item is None:
            return
        self._list.setCurrentItem(item)
        menu = QMenu(self)
        menu.addAction(t("🔬 Inspect"), self._on_inspect)
        menu.addAction(t("🎯 Fly to"), self._on_fly)
        menu.addAction(t("⟳ Refresh"), self._on_refresh)
        menu.addAction(t("✏ Edit"), self._on_edit)
        menu.addSeparator()
        menu.addAction(t("🗑 Remove"), self._on_remove)
        menu.exec(self._list.viewport().mapToGlobal(pos))

    def _show_help(self) -> None:
        show_help_dialog(self, t("Panel Help"), t("Data Sources panel help"))

    # ── Public API ────────────────────────────────────────────────────────────

    def refresh(self, project: Any) -> None:
        """Rebuild the list from *project*."""
        self._project = project
        selected = self._selected_id()
        previous_count = self._list.count()
        self._list.clear()
        self._cards.clear()
        for ds in project.data_sources:
            self._add_item(ds)
            if str(ds.id) == selected:
                self._list.setCurrentRow(self._list.count() - 1)
        # Always keep a source selected so the action buttons are usable:
        # a newly added source is selected, otherwise the first one.
        if self._list.count() and self._list.currentRow() < 0:
            grew = self._list.count() > previous_count > 0
            self._list.setCurrentRow(self._list.count() - 1 if grew else 0)
        self._pages.setCurrentIndex(1 if project.data_sources else 0)
        self._apply_filter(self._search.text())
        self._update_summary()
        self._update_buttons()

    def set_connecting(self, source_id: str) -> None:
        """Mark a source as 'connecting' while a refresh is in progress."""
        ds = self._find_ds(source_id)
        if ds:
            ds.connection_state = "connecting"
            ds.last_error = ""
            self._refresh_card(source_id, ds)
        self._btn_refresh.setEnabled(False)
        self._btn_refresh.setText(t("⟳ Connecting…"))

    def update_source_status(self, source_id: str, error: str = "") -> None:
        """Called after a refresh succeeds or fails."""
        ds = self._find_ds(source_id)
        if ds:
            ds.last_error = error
            ds.connection_state = "error" if error else "ok"
            self._refresh_card(source_id, ds)
        self._update_buttons()
        self._update_summary()
        self._btn_refresh.setText(t("⟳ Refresh"))

    def set_refreshed(self, source_id: str, row_count: int, ms: int) -> None:
        """Store performance statistics after a successful fetch."""
        ds = self._find_ds(source_id)
        if ds:
            ds.row_count = row_count
            ds.last_refresh_ms = ms
            self._refresh_card(source_id, ds)
            self._update_summary()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _layer_color(self, ds: DataSource) -> str:
        for layer in getattr(self._project, "data_layers", []):
            if layer.source_id == str(ds.id):
                return layer.icon_color
        return ""

    def _apply_filter(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self._list.count()):
            item = self._list.item(i)
            ds = self._find_ds(item.data(Qt.ItemDataRole.UserRole))
            hay = f"{ds.name} {ds.source_type}".lower() if ds else ""
            item.setHidden(bool(needle) and needle not in hay)

    def _update_summary(self) -> None:
        sources = list(getattr(self._project, "data_sources", []) or [])
        errors = sum(1 for d in sources if d.last_error or d.connection_state == "error")
        busy = sum(1 for d in sources if d.connection_state == "connecting")
        rows = sum(getattr(d, "row_count", 0) for d in sources)
        ok = len(sources) - errors - busy
        parts = [t("<b>{n}</b> sources").format(n=len(sources)),
                 t("<b>{n}</b> rows").format(n=f"{rows:,}")]
        if ok:
            parts.append(f"<span style='color:#22c55e'>● {ok}</span>")
        if busy:
            parts.append(f"<span style='color:#f97316'>● {busy}</span>")
        if errors:
            parts.append(f"<span style='color:#ef4444'>● {errors}</span>")
        self._summary.setText("  ·  ".join(parts))
        self._btn_all.setEnabled(bool(sources) and not busy)

    def _add_item(self, ds: DataSource) -> None:
        card = _SourceCard(ds, self._layer_color(ds))
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, str(ds.id))
        item.setSizeHint(card.sizeHint())
        self._list.addItem(item)
        self._list.setItemWidget(item, card)
        self._cards[str(ds.id)] = card

    def _refresh_card(self, source_id: str, ds: DataSource) -> None:
        card = self._cards.get(source_id)
        if card:
            card.update_ds(ds)
            # Resize the item to match potentially changed card height
            for i in range(self._list.count()):
                it = self._list.item(i)
                if it and it.data(Qt.ItemDataRole.UserRole) == source_id:
                    it.setSizeHint(card.sizeHint())
                    break

    def _find_ds(self, source_id: str) -> DataSource | None:
        if self._project:
            for ds in self._project.data_sources:
                if str(ds.id) == source_id:
                    return ds
        return None

    def _selected_id(self) -> str | None:
        selected = self._list.selectedItems()
        if selected:
            return selected[0].data(Qt.ItemDataRole.UserRole)
        return None

    def _on_inspect(self) -> None:
        sid = self._selected_id()
        if sid:
            self.inspect_requested.emit(sid)

    def _on_edit(self) -> None:
        sid = self._selected_id()
        if sid:
            self.edit_requested.emit(sid)

    def _on_remove(self) -> None:
        sid = self._selected_id()
        if sid:
            self.remove_requested.emit(sid)

    def _on_refresh(self) -> None:
        sid = self._selected_id()
        if sid:
            self.refresh_requested.emit(sid)

    def _on_fly(self) -> None:
        sid = self._selected_id()
        if sid:
            self.fit_requested.emit(sid)

    def _on_selection_highlight(self, current: QListWidgetItem | None, previous: QListWidgetItem | None) -> None:
        """Update card background colours to reflect the current selection."""
        self._update_buttons()
        if previous:
            prev_id = previous.data(Qt.ItemDataRole.UserRole)
            card = self._cards.get(prev_id)
            if card:
                card.set_selected(False)
        if current:
            curr_id = current.data(Qt.ItemDataRole.UserRole)
            card = self._cards.get(curr_id)
            if card:
                card.set_selected(True)
