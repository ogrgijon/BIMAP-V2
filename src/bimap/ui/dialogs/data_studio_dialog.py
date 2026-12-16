"""Data Studio — look at a data source's rows, understand its columns, and put it on the map."""

from __future__ import annotations

import csv
import re
from html import escape as html_escape
from typing import Any

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QPainter, QPolygonF, QPen
from PyQt6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QPushButton,
    QScrollArea, QSpinBox, QSplitter, QTableView, QTableWidget, QTabWidget, QTextBrowser,
    QToolButton, QVBoxLayout, QWidget,
)

from bimap.engine.data_profile import (
    RAMPS, ColumnProfile, auto_categories, auto_color_rules, filter_rows, profile_rows, summarize_geometry,
    to_number, visible_columns,
)
from bimap.i18n import t
from bimap.models.data_layer import FILTER_OPS, MARKER_SHAPES, ColorRule, DataLayer, LayerFilter
from bimap.models.data_source import DataSource

_KIND_ICON = {"number": "#", "text": "Aa", "date": "📅", "bool": "◐", "empty": "∅"}
_KIND_COLOR = {"number": "#3b82f6", "text": "#a78bfa", "date": "#f59e0b",
               "bool": "#10b981", "empty": "#6b7280"}
_MAX_TABLE_ROWS = 50000
_MAX_CATEGORIES = 12


_STYLE = """
QDialog { background: #1e1e1e; }
QTabWidget::pane { border: 1px solid #333; border-radius: 8px; top: -1px; background: #1e1e1e; }
QTabBar::tab { padding: 8px 18px; margin-right: 2px; border: none; border-bottom: 2px solid transparent;
               background: transparent; color: #9ca3af; font-size: 12px; }
QTabBar::tab:selected { color: #ffffff; border-bottom: 2px solid #007ACC; background: transparent; }
QTabBar::tab:hover:!selected { color: #d4d4d4; }
QFrame#section { background: #252526; border: 1px solid #333; border-radius: 10px; }
QLabel#sectionTitle { font-size: 13px; font-weight: bold; color: #e5e7eb; background: transparent; }
QFrame#section QLabel { background: transparent; }
QTableView { background: #1e1e1e; alternate-background-color: #232326; border: none;
             gridline-color: #2d2d30; selection-background-color: #094771; }
QHeaderView::section { background: #2a2a2d; color: #cbd5e1; border: none; border-right: 1px solid #333;
                       padding: 6px 8px; font-weight: bold; }
QLineEdit { padding: 5px 8px; border-radius: 6px; }
QPushButton#primary { background: #007ACC; color: #ffffff; border: 1px solid #0a8fe8; font-weight: bold; }
QPushButton#primary:hover { background: #0a8fe8; }
QPushButton#primary:disabled { background: #2A2A2A; color: #6B6B6B; border: 1px dashed #444; }
QPushButton#ghost, QToolButton#ghost { background: transparent; border: 1px solid #3c3c3c;
    border-radius: 4px; padding: 4px 10px; color: #d4d4d4; }
QPushButton#ghost:hover, QToolButton#ghost:hover { background: #2a2a2d; border-color: #007ACC; }
QToolButton::menu-indicator { image: none; }
QPushButton#link { background: transparent; border: none; color: #8ab4f8; text-align: left; padding: 4px 0; }
QPushButton#link:hover { color: #ffffff; }
QTextBrowser { background: #252526; border: 1px solid #333; border-radius: 8px; padding: 6px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }
"""

# ── Small painted widgets ────────────────────────────────────────────────────

class _Histogram(QWidget):
    """Tiny bar chart of a numeric distribution."""

    def __init__(self, bins: list[int], color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bins, self._color = bins, QColor(color)
        self.setFixedHeight(34)
        self.setMinimumWidth(110)

    def paintEvent(self, _event) -> None:
        if not self._bins:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        peak = max(self._bins) or 1
        gap = 2
        bar_w = (self.width() - gap * (len(self._bins) - 1)) / len(self._bins)
        p.setPen(Qt.PenStyle.NoPen)
        for i, count in enumerate(self._bins):
            h = max(2.0, (self.height() - 2) * count / peak) if count else 1.0
            c = QColor(self._color)
            c.setAlphaF(0.35 + 0.65 * count / peak)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(i * (bar_w + gap), self.height() - h, bar_w, h), 2, 2)


class _FillBar(QWidget):
    """Thin completeness bar (filled cells / all rows)."""

    def __init__(self, ratio: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ratio = ratio
        self.setFixedHeight(5)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#37373d"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 2.5, 2.5)
        color = "#22c55e" if self._ratio > 0.95 else "#f59e0b" if self._ratio > 0.6 else "#ef4444"
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(0, 0, self.width() * self._ratio, self.height()), 2.5, 2.5)


class _LegendStrip(QWidget):
    """Preview of the colour bands that will be applied on the map."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rules: list[ColorRule] = []
        self._cats: dict[str, str] = {}
        self._base = QColor("#3b82f6")
        self.setFixedHeight(46)

    def set_categories(self, cats: dict[str, str], base: str) -> None:
        self._cats, self._rules, self._base = dict(cats), [], QColor(base)
        self.update()

    def set_rules(self, rules: list[ColorRule], base: str) -> None:
        self._rules, self._cats, self._base = sorted(rules, key=lambda r: r.threshold), {}, QColor(base)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, bar_h = self.width(), 16
        if self._cats:
            x, y = 0.0, 0.0
            fm = p.fontMetrics()
            p.setPen(Qt.PenStyle.NoPen)
            for name, color in self._cats.items():
                width = fm.horizontalAdvance(name) + 24
                if x + width > w and x > 0:
                    x, y = 0.0, y + 20
                p.setBrush(QColor(color))
                p.drawEllipse(QRectF(x, y + 4, 10, 10))
                p.setPen(QColor("#9ca3af"))
                p.drawText(QRectF(x + 14, y, width, 18), Qt.AlignmentFlag.AlignVCenter, name)
                p.setPen(Qt.PenStyle.NoPen)
                x += width
            self.setFixedHeight(int(y) + 22)
            return
        self.setFixedHeight(46)
        if not self._rules:
            p.setBrush(self._base)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(0, 0, w, bar_h), 4, 4)
            p.setPen(QColor("#9ca3af"))
            p.drawText(QRectF(0, bar_h + 2, w, 20), Qt.AlignmentFlag.AlignLeft, t("One colour for all"))
            return
        n = len(self._rules)
        seg = w / n
        p.setPen(Qt.PenStyle.NoPen)
        for i, rule in enumerate(self._rules):
            p.setBrush(QBrush(QColor(rule.color)))
            p.drawRect(QRectF(i * seg, 0, seg - 1, bar_h))
        p.setPen(QPen(QColor("#9ca3af")))
        font = p.font()
        font.setPointSizeF(max(7.0, font.pointSizeF() - 1))
        p.setFont(font)
        for i, rule in enumerate(self._rules):
            label = f"≥ {rule.threshold:g}"
            p.drawText(QRectF(i * seg, bar_h + 3, seg, 18), Qt.AlignmentFlag.AlignLeft, label)


class _MarkerPreview(QWidget):
    """How one marker and its label will look on the map (first row of the data)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._shape, self._size, self._color, self._label = "circle", 10, QColor("#3b82f6"), ""
        self.setFixedHeight(64)

    def set_state(self, shape: str, size: int, color: str, label: str) -> None:
        self._shape, self._size, self._color, self._label = shape, size, QColor(color), label
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#d9e2d0"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 8, 8)
        p.setBrush(QColor("#c5d4e8"))
        p.drawRect(QRectF(self.width() * 0.55, 0, self.width() * 0.45, self.height() * 0.42))
        r = max(4.0, self._size / 2.0)
        c = QPointF(36, self.height() / 2)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1))
        p.setBrush(self._color)
        if self._shape == "square":
            p.drawRect(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r))
        elif self._shape == "diamond":
            p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - r * 1.2), QPointF(c.x() + r * 1.2, c.y()),
                                     QPointF(c.x(), c.y() + r * 1.2), QPointF(c.x() - r * 1.2, c.y())]))
        elif self._shape == "triangle":
            p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - r * 1.2), QPointF(c.x() + r, c.y() + r),
                                     QPointF(c.x() - r, c.y() + r)]))
        else:
            p.drawEllipse(c, r, r)
            if self._shape not in ("circle", ""):
                p.setPen(QColor("#ffffff"))
                p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter,
                           self._shape[:2])
        if self._label:
            fm = p.fontMetrics()
            w = fm.horizontalAdvance(self._label) + 10
            box = QRectF(c.x() + r + 5, c.y() - 9, min(w, self.width() - c.x() - r - 12), 18)
            p.setPen(QPen(self._color, 1))
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawRoundedRect(box, 4, 4)
            p.setPen(QColor("#1f2937"))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, self._label)


class _ColorButton(QPushButton):
    changed = pyqtSignal()

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(56, 24)
        self._color = "#3b82f6"
        self.set_color(color)
        self.clicked.connect(self._pick)

    def set_color(self, color: str) -> None:
        self._color = QColor(color).name() if QColor(color).isValid() else "#3b82f6"
        self.setStyleSheet(f"background:{self._color}; border:1px solid #555; border-radius:4px;")

    def color(self) -> str:
        return self._color

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, t("Choose a colour"))
        if chosen.isValid():
            self.set_color(chosen.name())
            self.changed.emit()


# ── Table model ──────────────────────────────────────────────────────────────

class _RowsModel(QAbstractTableModel):
    def __init__(self, rows: list[dict], columns: list[str], profiles: dict[str, ColumnProfile]) -> None:
        super().__init__()
        self._rows, self._cols, self._profiles = rows, columns, profiles
        self._order = list(range(min(len(rows), _MAX_TABLE_ROWS)))

    def set_order(self, order: list[int]) -> None:
        self.beginResetModel()
        self._order = order[:_MAX_TABLE_ROWS]
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._order)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._cols)

    def row_index(self, view_row: int) -> int:
        return self._order[view_row]

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        col = self._cols[index.column()]
        value = self._rows[self._order[index.row()]].get(col, "")
        prof = self._profiles.get(col)
        if role == Qt.ItemDataRole.DisplayRole:
            text = "" if value is None else str(value)
            return text if len(text) <= 160 else text[:157] + "…"
        if role == Qt.ItemDataRole.ToolTipRole:
            return str(value)
        if role == Qt.ItemDataRole.TextAlignmentRole and prof and prof.kind == "number":
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ForegroundRole and (value is None or str(value).strip() == ""):
            return QBrush(QColor("#6b7280"))
        return None

    def headerData(self, section: int, orientation: Qt.Orientation,
                   role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            prof = self._profiles.get(self._cols[section])
            icon = _KIND_ICON.get(prof.kind, "") if prof else ""
            return f"{icon}  {self._cols[section]}"
        return str(self._order[section] + 1)

    def sort(self, column: int, order: Qt.SortOrder = Qt.SortOrder.AscendingOrder) -> None:
        col = self._cols[column]
        numeric = self._profiles.get(col) is not None and self._profiles[col].kind == "number"

        def key(i: int):
            v = self._rows[i].get(col, "")
            if numeric:
                n = to_number(v)
                return (n is None, n if n is not None else 0.0)
            s = str(v or "").lower()
            return (s == "", s)

        self.beginResetModel()
        self._order.sort(key=key, reverse=order == Qt.SortOrder.DescendingOrder)
        self.endResetModel()


# ── Dialog ───────────────────────────────────────────────────────────────────

_CUSTOM = "__custom__"


class DataStudioDialog(QDialog):
    """Two simple views of one source: **Data** (rows + column summary) and **Appearance** (map look).

    Anything uncommon sits under *Advanced options*. ``values()`` returns the :class:`DataLayer`
    attributes to apply (empty dict if there is no layer or no rows).
    """

    edit_requested = pyqtSignal()       # open the connection editor for this source
    refresh_requested = pyqtSignal()    # reload the source (the owner calls reload() on arrival)

    def __init__(self, ds: DataSource, layer: DataLayer | None, rows: list[dict],
                 parent: QWidget | None = None, open_style: bool = False) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Data Studio") + f" — {ds.name}")
        self.resize(860, 620)
        self.setStyleSheet(_STYLE)
        self._ds, self._layer, self._rows = ds, layer, rows
        self._busy = False
        self._syncing = False
        self.requested_action = ""      # "" | "fly": what the owner should do after closing
        self._tabs: QTabWidget | None = None
        self._content: QWidget | None = None

        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(16, 14, 16, 12)
        self._root.setSpacing(10)
        self._box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
            if layer is not None else QDialogButtonBox.StandardButton.Close)
        if layer is not None:
            ok = self._box.button(QDialogButtonBox.StandardButton.Ok)
            ok.setText(t("Apply"))
            ok.setObjectName("primary")
        self._box.accepted.connect(self.accept)
        self._box.rejected.connect(self.reject)
        self._root.addWidget(self._box)
        self._populate(1 if open_style and layer is not None and rows else None)

    # ── Structure ────────────────────────────────────────────────────────────

    def _populate(self, tab: int | None = None) -> None:
        """(Re)build the header and tabs from the current source, layer and rows."""
        self._columns = visible_columns(self._rows)
        self._profiles = profile_rows(self._rows)
        self._by_name = {p.name: p for p in self._profiles}
        self._tabs = None
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addLayout(self._build_header())
        if not self._rows:
            lay.addWidget(self._empty_notice(), 1)
        else:
            tabs = QTabWidget()
            self._tabs = tabs
            tabs.addTab(self._build_data_tab(), t("🗒 Data"))
            if self._layer is not None:
                tabs.addTab(self._build_look_tab(), t("🎨 Appearance"))
            tabs.tabBar().setVisible(tabs.count() > 1)
            lay.addWidget(tabs, 1)
            if tab is not None and 0 <= tab < tabs.count():
                tabs.setCurrentIndex(tab)
        if self._content is not None:
            self._root.removeWidget(self._content)
            self._content.deleteLater()
        self._content = container
        self._root.insertWidget(0, container, 1)

    def reload(self, ds: DataSource, rows: list[dict]) -> None:
        """Show fresh *rows* (after a refresh or an edit) keeping unsaved style edits and the open tab."""
        tab = self._tabs.currentIndex() if self._tabs is not None else None
        if self._layer is not None and self._rows:
            self._layer = self._layer.model_copy(update=self.values())
        self._ds, self._rows, self._busy = ds, rows, False
        self.setWindowTitle(t("Data Studio") + f" — {ds.name}")
        self._populate(tab)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if getattr(self, "_btn_refresh", None) is not None:
            self._btn_refresh.setEnabled(not busy)
            self._btn_refresh.setText(t("⟳ Refreshing…") if busy else t("⟳ Refresh"))

    # ── Header ───────────────────────────────────────────────────────────────

    def _build_header(self) -> QHBoxLayout:
        top = QHBoxLayout()
        top.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(self._ds.name)
        title.setStyleSheet("font-size: 18px; font-weight: bold;")
        titles.addWidget(title)
        geo = summarize_geometry(self._rows)
        bits = [str(self._ds.source_type).upper(), t("{n} rows").format(n=len(self._rows))]
        if geo.mappable:
            bits.append("📍 " + t("{n} on the map").format(n=geo.mappable))
        if self._ds.last_refresh:
            bits.append(t("updated {when}").format(when=self._ds.last_refresh[:16].replace("T", " ")))
        sub = QLabel("  ·  ".join(bits))
        sub.setStyleSheet("color: #9ca3af; font-size: 11px;")
        titles.addWidget(sub)
        top.addLayout(titles)
        top.addStretch(1)

        self._btn_refresh = QPushButton(t("⟳ Refresh"))
        self._btn_refresh.setObjectName("primary")
        self._btn_refresh.setToolTip(t("Reload the data from the source"))
        self._btn_refresh.clicked.connect(self.refresh_requested)
        self._btn_refresh.setEnabled(not self._busy)
        if self._busy:
            self._btn_refresh.setText(t("⟳ Refreshing…"))
        top.addWidget(self._btn_refresh)

        more = QToolButton()
        more.setObjectName("ghost")
        more.setText("⋯")
        more.setToolTip(t("More actions"))
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(more)
        menu.addAction(t("✏ Edit connection…"), self.edit_requested.emit)
        if self._ds.extent or any(r.get("_lat") for r in self._rows[:50]):
            menu.addAction(t("🎯 Fly to"), self._on_fly)
        if self._rows:
            menu.addAction(t("⭳ Export CSV"), self._on_export)
        more.setMenu(menu)
        self._more_menu = menu
        top.addWidget(more)
        return top

    def _on_fly(self) -> None:
        self.requested_action = "fly"
        self.accept()

    def _empty_notice(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addStretch(1)
        for text, style in (("🗂", "font-size: 44px;"),
                            (t("No rows loaded yet"), "font-size: 15px; font-weight: bold;"),
                            (t("Refresh the source to see its data here."), "color: #9ca3af;")):
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet(style)
            lay.addWidget(lbl)
        lay.addStretch(1)
        return page

    # ── Data tab ─────────────────────────────────────────────────────────────

    def _build_data_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        self._search = QLineEdit()
        self._search.setPlaceholderText(t("🔍 Search…"))
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filter)
        self._count = QLabel()
        self._count.setStyleSheet("color: #9ca3af;")
        top = QHBoxLayout()
        top.addWidget(self._search, 1)
        top.addWidget(self._count)
        lay.addLayout(top)

        self._model = _RowsModel(self._rows, self._columns, self._by_name)
        self._view = QTableView()
        self._view.setModel(self._model)
        self._view.setAlternatingRowColors(True)
        self._view.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # natural order
        self._view.setSortingEnabled(True)
        self._view.setWordWrap(False)
        self._view.verticalHeader().setDefaultSectionSize(24)
        self._view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._view.horizontalHeader().setDefaultSectionSize(130)

        side = QWidget()
        side_lay = QVBoxLayout(side)
        side_lay.setContentsMargins(0, 0, 0, 0)
        side_lay.setSpacing(8)
        self._col_host = QVBoxLayout()
        side_lay.addLayout(self._col_host)
        self._detail = QTextBrowser()
        side_lay.addWidget(self._detail, 1)
        self._col_panel: QWidget | None = None
        self._col_shown = ""

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._view)
        split.addWidget(side)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([560, 280])
        lay.addWidget(split, 1)

        self._view.selectionModel().currentChanged.connect(self._on_cell_changed)
        self._update_count(len(self._model._order))
        if self._columns:
            self._view.setCurrentIndex(self._model.index(0, 0))
        return page

    def _on_cell_changed(self, current: QModelIndex, _previous: QModelIndex) -> None:
        if not current.isValid():
            return
        self._show_column(self._columns[current.column()])
        self._show_detail(current)

    def _show_detail(self, current: QModelIndex, *_unused) -> None:
        if not current.isValid():
            return
        index = self._model.row_index(current.row())
        row = self._rows[index]
        parts = [f"<h4 style='margin:0 0 6px 0'>{t('Row')} {index + 1}</h4>", "<table cellspacing='4'>"]
        for col in self._columns:
            value = str(row.get(col, "") or "")
            shown = html_escape(value) if value else "<i style='color:#6b7280'>—</i>"
            parts.append(f"<tr><td style='color:#9ca3af' valign='top'>{html_escape(col)}</td>"
                         f"<td>{shown}</td></tr>")
        parts.append("</table>")
        self._detail.setHtml("".join(parts))

    def _show_column(self, name: str) -> None:
        if name == self._col_shown:
            return
        self._col_shown = name
        if self._col_panel is not None:
            self._col_host.removeWidget(self._col_panel)
            self._col_panel.deleteLater()
        self._col_panel = self._column_panel(self._by_name[name])
        self._col_host.addWidget(self._col_panel)

    def _column_panel(self, p: ColumnProfile) -> QFrame:
        """Compact summary of one column with one-click ways to use it on the map."""
        card = QFrame()
        card.setObjectName("section")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(5)
        color = _KIND_COLOR[p.kind]
        head = QHBoxLayout()
        badge = QLabel(_KIND_ICON[p.kind])
        badge.setFixedSize(26, 26)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(f"background:{color}22; color:{color}; border-radius:13px; font-weight:bold;")
        head.addWidget(badge)
        head.addWidget(QLabel(f"<b>{html_escape(p.name)}</b>"), 1)
        lay.addLayout(head)
        if p.kind == "number" and p.minimum is not None:
            detail = t("min {lo} · avg {mean} · max {hi}").format(
                lo=f"{p.minimum:g}", mean=f"{p.mean:.4g}", hi=f"{p.maximum:g}")
        elif p.kind == "empty":
            detail = t("Empty column")
        else:
            tops = ", ".join(f"{v} ({c})" for v, c in p.top_values[:3])
            detail = t("{n} distinct").format(n=p.distinct) + (f" · {tops}" if tops else "")
        det = QLabel(detail)
        det.setWordWrap(True)
        det.setStyleSheet("color: #9ca3af; font-size: 11px;")
        lay.addWidget(det)
        if p.histogram:
            lay.addWidget(_Histogram(p.histogram, color))
        fill = QHBoxLayout()
        fill.addWidget(_FillBar(p.fill_ratio), 1)
        pct = QLabel(f"{p.fill_ratio:.0%} " + t("filled"))
        pct.setStyleSheet("color: #6b7280; font-size: 10px;")
        fill.addWidget(pct)
        lay.addLayout(fill)
        if self._layer is not None and p.kind != "empty":
            btns = QHBoxLayout()
            btns.setSpacing(4)
            b_label = QPushButton(t("🏷 Label"))
            b_label.setObjectName("ghost")
            b_label.setToolTip(t("Show this column as the label of each map marker"))
            b_label.clicked.connect(lambda _=False, c=p.name: self._use_as_label(c))
            btns.addWidget(b_label)
            if p.kind == "number" or (p.kind in ("text", "bool") and 1 < p.distinct <= _MAX_CATEGORIES):
                b_color = QPushButton(t("🎨 Colour"))
                b_color.setObjectName("ghost")
                b_color.setToolTip(t("Colour the markers by the values of this column"))
                b_color.clicked.connect(lambda _=False, c=p.name: self._use_as_color(c))
                btns.addWidget(b_color)
            lay.addLayout(btns)
        return card

    def _apply_filter(self, text: str) -> None:
        order = filter_rows(self._rows, self._columns, text)
        self._model.set_order(order)
        self._update_count(len(order))

    def _update_count(self, shown: int) -> None:
        capped = shown >= _MAX_TABLE_ROWS
        self._count.setText(t("{shown} of {total} rows").format(shown=shown, total=len(self._rows))
                            + (" ⚠" if capped else ""))

    def _on_export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, t("Export CSV"), f"{self._ds.name}.csv", "CSV (*.csv)")
        if path:
            self.export_csv(path)

    def export_csv(self, path: str) -> int:
        """Write the rows in the table view (visible columns only) to *path*; returns the row count."""
        order = self._model._order if hasattr(self, "_model") else list(range(len(self._rows)))
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.writer(fh)
            writer.writerow(self._columns)
            for i in order:
                writer.writerow([self._rows[i].get(c, "") for c in self._columns])
        return len(order)

    # ── Appearance tab ───────────────────────────────────────────────────────

    def _build_look_tab(self) -> QWidget:
        layer = self._layer
        assert layer is not None
        self._syncing = True

        # Basic controls
        self._marker_preview = _MarkerPreview()
        self._label_combo = QComboBox()
        self._label_combo.addItem(t("— no label —"), "")
        for col in self._columns:
            self._label_combo.addItem(col, col)
        self._label_combo.addItem(t("Custom text…"), _CUSTOM)

        self._tip_btn = QToolButton()
        self._tip_btn.setObjectName("ghost")
        self._tip_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._tip_btn.setMinimumWidth(180)
        self._tip_menu = QMenu(self._tip_btn)
        self._tip_menu.addAction(t("Automatic"), self._tip_automatic)
        self._tip_menu.addSeparator()
        self._tip_actions: dict[str, Any] = {}
        for col in self._columns:
            act = self._tip_menu.addAction(col)
            act.setCheckable(True)
            act.toggled.connect(self._on_tip_columns)
            self._tip_actions[col] = act
        self._tip_btn.setMenu(self._tip_menu)

        usable = [p.name for p in self._profiles
                  if p.kind == "number" or (p.kind in ("text", "bool") and 1 < p.distinct <= _MAX_CATEGORIES)
                  or p.name == layer.color_column]
        self._color_col = QComboBox()
        self._color_col.addItem(t("— one colour —"), "")
        for name in usable:
            kind = self._by_name[name].kind if name in self._by_name else "text"
            self._color_col.addItem(("# " if kind == "number" else "● ") + name, name)
        self._color_col.setCurrentIndex(max(self._color_col.findData(layer.color_column), 0))
        self._ramp = QComboBox()
        for name, colors in RAMPS.items():
            self._ramp.addItem(name, colors)
        color_row = QHBoxLayout()
        color_row.addWidget(self._color_col, 2)
        color_row.addWidget(self._ramp, 1)

        self._rules: list[ColorRule] = sorted(layer.color_rules, key=lambda r: r.threshold)
        self._cats: dict[str, str] = dict(layer.color_categories)
        self._legend = _LegendStrip()

        # Advanced widgets
        self._label = QLineEdit(layer.label_template or
                                (f"{{{layer.label_column}}}" if layer.label_column else ""))
        self._label.setPlaceholderText(t("e.g. {name} · {value} °C"))
        self._show_labels = QCheckBox(t("Show labels on the map"))
        self._show_labels.setChecked(layer.show_labels)
        self._tooltip = QLineEdit(layer.tooltip_template)
        self._tooltip.setPlaceholderText(t("Hover text · use \\n for a new line · blank = automatic"))
        self._label_preview = QLabel()
        self._tip_preview = QLabel()
        for lbl in (self._label_preview, self._tip_preview):
            lbl.setStyleSheet("color: #9ca3af; font-style: italic;")
        self._icon = QComboBox()
        self._icon.setEditable(True)
        self._icon.addItems(list(MARKER_SHAPES))
        self._icon.setCurrentText(layer.icon)
        self._icon.setToolTip(t("A shape, or type any letter/emoji to draw it on a disc"))
        self._size = QSpinBox()
        self._size.setRange(4, 60)
        self._size.setValue(layer.icon_size)
        self._base = _ColorButton(layer.icon_color)
        marker = QHBoxLayout()
        marker.addWidget(self._icon, 1)
        marker.addWidget(QLabel(t("Size")))
        marker.addWidget(self._size)
        marker.addWidget(QLabel(t("Colour")))
        marker.addWidget(self._base)
        self._classes = QSpinBox()
        self._classes.setRange(2, 12)
        self._classes.setValue(max(2, min(12, len(layer.color_rules) or 5)))
        self._method = QComboBox()
        self._method.addItem(t("Equal count"), "quantile")
        self._method.addItem(t("Equal range"), "equal")
        bands = QHBoxLayout()
        bands.addWidget(self._classes)
        bands.addWidget(QLabel(t("bands")))
        bands.addWidget(self._method, 1)

        self._table_syncing = False
        self._rules_table = QTableWidget(0, 2)
        header = self._rules_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self._rules_table.setColumnWidth(1, 90)
        self._rules_table.verticalHeader().setVisible(False)
        self._rules_table.verticalHeader().setDefaultSectionSize(32)
        self._rules_table.setMinimumHeight(120)
        self._rules_table.setMaximumHeight(200)
        self._btn_add_rule = QPushButton(t("Add threshold"))
        self._btn_add_rule.clicked.connect(self._add_rule)
        self._btn_del_rule = QPushButton(t("Remove selected"))
        self._btn_del_rule.clicked.connect(self._remove_rule)
        rule_btns = QHBoxLayout()
        rule_btns.addWidget(self._btn_add_rule)
        rule_btns.addWidget(self._btn_del_rule)
        rule_btns.addStretch(1)

        # Layout: the simple part
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)
        lay.addWidget(self._marker_preview)
        basic = QFormLayout()
        basic.setVerticalSpacing(10)
        basic.addRow(t("Label"), self._label_combo)
        basic.addRow(t("On hover"), self._tip_btn)
        basic.addRow(t("Colour by"), self._wrap(color_row))
        lay.addLayout(basic)
        lay.addWidget(self._legend)

        # Layout: the advanced part (hidden until asked for)
        self._adv_btn = QPushButton()
        self._adv_btn.setObjectName("link")
        self._adv_btn.setCheckable(True)
        self._adv_btn.toggled.connect(self._toggle_advanced)
        lay.addWidget(self._adv_btn)
        self._adv = QWidget()
        adv = QVBoxLayout(self._adv)
        adv.setContentsMargins(0, 0, 0, 0)
        adv.setSpacing(10)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        form.addRow(t("Label text"), self._label)
        form.addRow("", self._show_labels)
        form.addRow(t("Hover text"), self._tooltip)
        form.addRow("", self._label_preview)
        form.addRow("", self._tip_preview)
        form.addRow(t("Marker"), self._wrap(marker))
        form.addRow(t("Colour bands"), self._wrap(bands))
        adv.addLayout(form)
        adv.addWidget(self._rules_table)
        adv.addWidget(self._wrap(rule_btns))
        adv.addWidget(self._build_filter_section())
        lay.addWidget(self._adv)
        lay.addStretch(1)
        self._toggle_advanced(False)

        # Wiring (after everything exists)
        self._label.textChanged.connect(self._on_template_changed)
        self._show_labels.toggled.connect(self._on_template_changed)
        self._tooltip.textChanged.connect(self._on_tooltip_text_changed)
        self._label_combo.activated.connect(self._on_label_combo)
        self._base.changed.connect(self._refresh_preview)
        self._icon.currentTextChanged.connect(self._refresh_preview)
        self._size.valueChanged.connect(self._refresh_preview)
        self._color_col.currentIndexChanged.connect(lambda *_: self._regenerate_rules())
        self._ramp.currentIndexChanged.connect(lambda *_: self._regenerate_rules())
        self._classes.valueChanged.connect(lambda *_: self._regenerate_rules())
        self._method.currentIndexChanged.connect(lambda *_: self._regenerate_rules())

        self._syncing = False
        self._sync_label_combo()
        self._sync_tip_button()
        self._fill_table()
        self._update_color_controls()
        self._refresh_preview()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def _toggle_advanced(self, shown: bool) -> None:
        self._adv.setVisible(shown)
        self._adv_btn.setText(t("▾ Advanced options") if shown else t("▸ Advanced options"))

    # -- label combo / hover menu stay in step with the advanced text fields

    def _on_label_combo(self, _index: int) -> None:
        value = self._label_combo.currentData()
        if value == _CUSTOM:
            self._adv_btn.setChecked(True)
            self._label.setFocus()
            return
        self._syncing = True
        self._show_labels.setChecked(bool(value))
        self._label.setText("{" + value + "}" if value else "")
        self._syncing = False
        self._refresh_preview()

    def _sync_label_combo(self) -> None:
        text = self._label.text().strip()
        match = re.fullmatch(r"\{([^{}]+)\}", text)
        if not self._show_labels.isChecked() or not text:
            data = ""
        elif match and match.group(1) in self._columns:
            data = match.group(1)
        else:
            data = _CUSTOM
        self._label_combo.setCurrentIndex(max(self._label_combo.findData(data), 0))

    def _on_template_changed(self, *_args) -> None:
        if not self._syncing:
            self._sync_label_combo()
        self._refresh_preview()

    def _tip_automatic(self) -> None:
        self._tooltip.setText("")

    def _on_tip_columns(self, *_args) -> None:
        if self._syncing:
            return
        cols = [c for c, a in self._tip_actions.items() if a.isChecked()]
        self._syncing = True
        self._tooltip.setText("\\n".join(f"{c}: {{{c}}}" for c in cols))
        self._syncing = False
        self._sync_tip_button()
        self._refresh_preview()

    def _on_tooltip_text_changed(self, *_args) -> None:
        if not self._syncing:
            self._sync_tip_button()
        self._refresh_preview()

    def _sync_tip_button(self) -> None:
        text = self._tooltip.text().strip()
        used = re.findall(r"\{([^{}]+)\}", text)
        simple = (bool(used) and text == "\\n".join(f"{c}: {{{c}}}" for c in used)
                  and all(c in self._tip_actions for c in used))
        self._syncing = True
        for col, act in self._tip_actions.items():
            act.setChecked(simple and col in used)
        self._syncing = False
        if not text:
            label = t("Automatic")
        elif simple:
            label = t("{n} columns").format(n=len(used))
        else:
            label = t("Custom text")
        self._tip_btn.setText(label + "  ▾")

    # -- actions coming from the column panel

    def _use_as_label(self, column: str) -> None:
        self._show_labels.setChecked(True)
        self._label.setText("{" + column + "}")
        self._tabs.setCurrentIndex(1)
        self._refresh_preview()

    def _use_as_color(self, column: str) -> None:
        self._color_col.setCurrentIndex(max(self._color_col.findData(column), 0))
        self._tabs.setCurrentIndex(1)
        self._regenerate_rules()

    def _filter_on(self, column: str) -> None:
        self._add_filter_row(LayerFilter(column=column, op="not empty"))
        self._adv_btn.setChecked(True)
        self._tabs.setCurrentIndex(1)

    # -- colour bands

    def _is_categorical(self) -> bool:
        column = self._color_col.currentData() or ""
        prof = self._by_name.get(column)
        return bool(column) and (prof is None or prof.kind != "number")

    def _update_color_controls(self) -> None:
        numeric = bool(self._color_col.currentData()) and not self._is_categorical()
        self._ramp.setVisible(numeric)

    def _fill_table(self) -> None:
        self._table_syncing = True
        cat = self._is_categorical()
        self._rules_table.setRowCount(0)
        self._rules_table.setHorizontalHeaderLabels(
            [t("Value"), t("Colour")] if cat else [t("From value ≥"), t("Colour")])
        if cat:
            for value, color in self._cats.items():
                self._append_cat_row(value, color)
        else:
            for rule in self._rules:
                self._append_row(rule.threshold, rule.color)
        for w in (self._classes, self._method, self._btn_add_rule, self._btn_del_rule):
            w.setEnabled(not cat)
        self._table_syncing = False

    def _append_cat_row(self, value: str, color: str) -> None:
        row = self._rules_table.rowCount()
        self._rules_table.insertRow(row)
        self._rules_table.setCellWidget(row, 0, QLabel("  " + value))
        btn = _ColorButton(color)
        btn.changed.connect(self._read_table)
        self._rules_table.setCellWidget(row, 1, btn)

    def _append_row(self, threshold: float, color: str) -> None:
        row = self._rules_table.rowCount()
        self._rules_table.insertRow(row)
        spin = QDoubleSpinBox()
        spin.setRange(-1e9, 1e9)
        spin.setDecimals(2)
        spin.setValue(threshold)
        spin.valueChanged.connect(self._read_table)
        btn = _ColorButton(color)
        btn.changed.connect(self._read_table)
        self._rules_table.setCellWidget(row, 0, spin)
        self._rules_table.setCellWidget(row, 1, btn)

    def _read_table(self, *_args) -> None:
        if self._table_syncing:
            return
        if self._is_categorical():
            for r, value in enumerate(list(self._cats)):
                self._cats[value] = self._rules_table.cellWidget(r, 1).color()
            self._refresh_preview()
            return
        self._rules = sorted(
            (ColorRule(threshold=self._rules_table.cellWidget(r, 0).value(),
                       color=self._rules_table.cellWidget(r, 1).color())
             for r in range(self._rules_table.rowCount())),
            key=lambda r: r.threshold)
        self._refresh_preview()

    def _add_rule(self) -> None:
        top = max((r.threshold for r in self._rules), default=0.0)
        self._append_row(top + 10 if self._rules else 0.0, "#f59e0b")
        self._read_table()

    def _remove_rule(self) -> None:
        for index in sorted({i.row() for i in self._rules_table.selectedIndexes()}, reverse=True):
            self._rules_table.removeRow(index)
        self._read_table()

    def _regenerate_rules(self) -> None:
        column = self._color_col.currentData() or ""
        values = [r.get(column) for r in self._rows] if column else []
        if self._is_categorical():
            self._rules = []
            self._cats = auto_categories(values, self._cats)
        elif column:
            self._cats = {}
            self._rules = auto_color_rules(
                values, self._ramp.currentData(), self._classes.value(), self._method.currentData())
        else:
            self._rules, self._cats = [], {}
        self._fill_table()
        self._update_color_controls()
        self._refresh_preview()

    # -- filters (inside Advanced options)

    def _build_filter_section(self) -> QWidget:
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        title = QLabel(t("Draw only rows that meet ALL these conditions"))
        title.setStyleSheet("font-weight: bold;")
        lay.addWidget(title)
        self._filter_box = QVBoxLayout()
        self._filter_box.setSpacing(6)
        lay.addLayout(self._filter_box)
        add = QPushButton(t("＋ Add condition"))
        add.setObjectName("ghost")
        add.clicked.connect(lambda: self._add_filter_row())
        self._filter_info = QLabel()
        self._filter_info.setStyleSheet("color: #9ca3af;")
        bottom = QHBoxLayout()
        bottom.addWidget(add)
        bottom.addStretch(1)
        bottom.addWidget(self._filter_info)
        lay.addLayout(bottom)
        self._filter_rows: list[tuple[QWidget, QComboBox, QComboBox, QLineEdit]] = []
        for f in self._layer.filters:
            self._add_filter_row(f)
        self._update_filter_info()
        return box

    def _add_filter_row(self, flt: LayerFilter | None = None) -> None:
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        col = QComboBox()
        col.addItems(self._columns)
        op = QComboBox()
        op.addItems(list(FILTER_OPS))
        value = QLineEdit()
        value.setPlaceholderText(t("value"))
        if flt is not None:
            col.setCurrentText(flt.column)
            op.setCurrentText(flt.op)
            value.setText(flt.value)
        remove = QPushButton("✕")
        remove.setFixedWidth(30)
        remove.setToolTip(t("Remove condition"))
        entry = (box, col, op, value)
        remove.clicked.connect(lambda: self._remove_filter_row(entry))
        for w in (col, op):
            w.currentIndexChanged.connect(self._on_filter_changed)
        value.textChanged.connect(self._on_filter_changed)
        row.addWidget(col, 2)
        row.addWidget(op, 1)
        row.addWidget(value, 2)
        row.addWidget(remove)
        self._filter_box.addWidget(box)
        self._filter_rows.append(entry)
        self._on_filter_changed()

    def _remove_filter_row(self, entry) -> None:
        self._filter_rows.remove(entry)
        entry[0].setParent(None)
        entry[0].deleteLater()
        self._on_filter_changed()

    def _on_filter_changed(self, *_args) -> None:
        for _box, _col, op, value in self._filter_rows:
            value.setEnabled(op.currentText() not in ("empty", "not empty"))
        self._update_filter_info()

    def current_filters(self) -> list[LayerFilter]:
        if self._layer is None or not hasattr(self, "_filter_rows"):
            return list(self._layer.filters) if self._layer else []
        return [LayerFilter(column=c.currentText(), op=o.currentText(), value=v.text())
                for _b, c, o, v in self._filter_rows if c.currentText()]

    def _update_filter_info(self) -> None:
        probe = DataLayer(filters=self.current_filters())
        shown = sum(1 for r in self._rows if probe.accepts(r))
        self._filter_info.setText(t("<b>{shown}</b> of {total} rows shown on the map").format(
            shown=shown, total=len(self._rows)))

    # -- preview and result

    @staticmethod
    def _wrap(layout: QHBoxLayout) -> QWidget:
        w = QWidget()
        layout.setContentsMargins(0, 0, 0, 0)
        w.setLayout(layout)
        return w

    def _refresh_preview(self, *_args) -> None:
        if not hasattr(self, "_marker_preview"):
            return
        if self._is_categorical():
            self._legend.set_categories(self._cats, self._base.color())
        else:
            self._legend.set_rules(self._rules if self._color_col.currentData() else [],
                                   self._base.color())
        sample = self._rows[0] if self._rows else {}
        column = self._color_col.currentData() or ""
        look = DataLayer(
            icon_color=self._base.color(), color_column=column,
            color_rules=self._rules if column and not self._is_categorical() else [],
            color_categories=self._cats if column and self._is_categorical() else {})
        text = DataLayer(label_template=self._label.text().strip()).label_for(sample)
        self._marker_preview.set_state(
            self._icon.currentText().strip() or "circle", self._size.value(), look.color_for(sample),
            text if self._show_labels.isChecked() else "")
        self._label_preview.setText(
            (t("Label, first row → ") + text) if text else t("No label on the map"))
        tip = DataLayer(tooltip_template=self._tooltip.text().strip()).tooltip_for(sample)
        self._tip_preview.setText(
            (t("Hover, first row → ") + tip.replace("\n", " | ")) if tip
            else t("Hover: automatic (first attributes)"))

    def values(self) -> dict[str, object]:
        """The new DataLayer attributes (empty when there is no layer to style)."""
        if self._layer is None or not self._rows:
            return {}
        column = self._color_col.currentData() or ""
        return {
            "label_template": self._label.text().strip(),
            "label_column": "",
            "tooltip_template": self._tooltip.text().strip(),
            "show_labels": self._show_labels.isChecked(),
            "icon": self._icon.currentText().strip() or "circle",
            "icon_size": self._size.value(),
            "icon_color": self._base.color(),
            "color_column": column,
            "color_rules": list(self._rules) if column and not self._is_categorical() else [],
            "color_categories": dict(self._cats) if column and self._is_categorical() else {},
            "filters": self.current_filters(),
        }
