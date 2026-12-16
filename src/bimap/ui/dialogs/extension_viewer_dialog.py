"""Native viewer window: draws an element's data as a card, table or chart.

Everything is painted with ``QPainter`` from a declarative
:class:`~bimap.engine.panel_spec.PanelSpec`; no HTML, JavaScript or web engine
is involved, so a project can never run code when a viewer is opened.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.panel_spec import (
    PanelSpec,
    build_data_payload,
    is_unsupported,
    numeric_series,
    parse_panel,
    table_rows,
)
from bimap.i18n import t
from bimap.ui._utils import add_top_right_help_button, show_help_dialog

BG = QColor("#1e1e2e")
TEXT = QColor("#cdd6f4")
MUTED = QColor("#9399b2")
TITLE = QColor("#89dceb")
TRACK = QColor("#313244")
GRID = QColor("#45475a")
ACCENT = QColor("#89b4fa")
PALETTE = [QColor(c) for c in (
    "#89b4fa", "#a6e3a1", "#fab387", "#f38ba8", "#cba6f7", "#94e2d5", "#f9e2af", "#89dceb")]
_MARGIN = 16
_ROW = 28


def _fmt(value: float) -> str:
    return f"{value:g}"


class PanelView(QWidget):
    """Paints one panel (a look + the element's data)."""

    def __init__(self, payload: dict, spec: PanelSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._payload: dict = {}
        self._spec = spec
        self.set_data(payload, spec)

    def set_data(self, payload: dict, spec: PanelSpec) -> None:
        self._payload, self._spec = payload, spec
        rows = len(self._rows())
        # Lists grow with their content; charts just fill the window.
        self.setMinimumHeight(
            80 + rows * _ROW if spec.look in ("card", "table") else 260)
        self.update()

    # ── Data ────────────────────────────────────────────────────────────── #

    def _rows(self) -> list[tuple[str, str]]:
        if self._spec.look == "card":
            card = self._payload.get("info_card") or {}
            rows = [(f["label"], f["value"]) for f in card.get("fields", [])]
            return rows or table_rows(self._payload, self._spec.keys)
        if self._spec.look == "table":
            return table_rows(self._payload, self._spec.keys)
        return []

    def _title(self) -> str:
        if self._spec.title:
            return self._spec.title
        name = self._payload.get("name", "")
        return f"{name} — {self._payload.get('type', '')}" if self._spec.look == "table" else name

    # ── Painting ────────────────────────────────────────────────────────── #

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), BG)
        font = QFont(self.font())
        font.setPointSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(TITLE)
        title_rect = QRectF(_MARGIN, _MARGIN, self.width() - 2 * _MARGIN, 26)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         QFontMetrics(font).elidedText(
                             self._title(), Qt.TextElideMode.ElideRight, int(title_rect.width())))
        painter.setFont(self.font())
        body = QRectF(_MARGIN, title_rect.bottom() + 10,
                      self.width() - 2 * _MARGIN, self.height() - title_rect.bottom() - 10 - _MARGIN)
        look = self._spec.look
        if look in ("card", "table"):
            self._paint_rows(painter, body, header=look == "table")
            return
        series = numeric_series(self._payload, self._spec.keys)
        if not series:
            painter.setPen(MUTED)
            painter.drawText(body, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                             t("No numeric data to draw."))
            return
        {"bars": self._paint_bars, "gauge": self._paint_gauge, "line": self._paint_line,
         "donut": self._paint_donut, "radar": self._paint_radar}[look](painter, body, series)

    def _text(self, painter: QPainter, rect: QRectF, text: str, color: QColor = TEXT,
              align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft) -> None:
        painter.setPen(color)
        painter.drawText(rect, align | Qt.AlignmentFlag.AlignVCenter,
                         QFontMetrics(painter.font()).elidedText(
                             text, Qt.TextElideMode.ElideRight, max(int(rect.width()), 1)))

    def _paint_rows(self, painter: QPainter, body: QRectF, header: bool) -> None:
        rows = self._rows()
        if not rows:
            self._text(painter, body, t("No data yet."), MUTED, Qt.AlignmentFlag.AlignHCenter)
            return
        split = body.width() * 0.4
        y = body.top()
        if header:
            painter.fillRect(QRectF(body.left(), y, body.width(), _ROW), TRACK)
            bold = QFont(painter.font())
            bold.setBold(True)
            painter.setFont(bold)
            self._text(painter, QRectF(body.left() + 8, y, split - 8, _ROW), t("Key"), QColor("#cba6f7"))
            self._text(painter, QRectF(body.left() + split, y, body.width() - split, _ROW),
                       t("Value"), QColor("#cba6f7"))
            painter.setFont(self.font())
            y += _ROW
        for key, value in rows:
            painter.setPen(QPen(GRID, 1))
            painter.drawLine(QPointF(body.left(), y + _ROW), QPointF(body.right(), y + _ROW))
            self._text(painter, QRectF(body.left() + 8, y, split - 12, _ROW), key, MUTED)
            self._text(painter, QRectF(body.left() + split, y, body.width() - split - 8, _ROW), value)
            y += _ROW

    def _paint_bars(self, painter: QPainter, body: QRectF, series: list[tuple[str, float]]) -> None:
        peak = max(max(v for _, v in series), 1.0)
        row_h = min(34.0, body.height() / len(series))
        label_w = min(150.0, body.width() * 0.35)
        for i, (name, value) in enumerate(series):
            y = body.top() + i * row_h
            self._text(painter, QRectF(body.left(), y, label_w - 8, row_h), name, TEXT,
                       Qt.AlignmentFlag.AlignRight)
            track = QRectF(body.left() + label_w, y + 4, body.width() - label_w, row_h - 8)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(TRACK)
            painter.drawRoundedRect(track, 4, 4)
            width = max(track.width() * max(value, 0) / peak, 0)
            painter.setBrush(ACCENT)
            painter.drawRoundedRect(QRectF(track.left(), track.top(), width, track.height()), 4, 4)
            self._text(painter, track.adjusted(8, 0, -8, 0), _fmt(value), BG)

    def _paint_gauge(self, painter: QPainter, body: QRectF, series: list[tuple[str, float]]) -> None:
        name, value = series[0]
        lo, hi = self._spec.min_value, self._spec.max_value
        fraction = 0.0 if hi <= lo else min(max((value - lo) / (hi - lo), 0.0), 1.0)
        radius = max(min(body.width() / 2 - 20, body.height() - 70), 30)
        centre = QPointF(body.center().x(), body.top() + radius + 24)
        rect = QRectF(centre.x() - radius, centre.y() - radius, 2 * radius, 2 * radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(TRACK, 18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        painter.drawArc(rect, 180 * 16, -180 * 16)
        painter.setPen(QPen(ACCENT, 18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        painter.drawArc(rect, 180 * 16, int(-180 * 16 * fraction))
        big = QFont(self.font())
        big.setPointSize(24)
        big.setBold(True)
        painter.setFont(big)
        self._text(painter, QRectF(body.left(), centre.y() + 6, body.width(), 40), _fmt(value),
                   QColor("#a6e3a1"), Qt.AlignmentFlag.AlignHCenter)
        painter.setFont(self.font())
        self._text(painter, QRectF(body.left(), centre.y() + 46, body.width(), 22), name, MUTED,
                   Qt.AlignmentFlag.AlignHCenter)
        small = QRectF(centre.x() - radius - 10, centre.y() + 4, 60, 18)
        self._text(painter, small, _fmt(lo), MUTED)
        self._text(painter, QRectF(centre.x() + radius - 50, centre.y() + 4, 60, 18), _fmt(hi), MUTED,
                   Qt.AlignmentFlag.AlignRight)

    def _paint_line(self, painter: QPainter, body: QRectF, series: list[tuple[str, float]]) -> None:
        plot = body.adjusted(44, 6, -8, -28)
        values = [v for _, v in series]
        lo, hi = min(values), max(values)
        if hi == lo:
            lo, hi = lo - 1, hi + 1
        painter.setFont(self.font())
        for step in range(5):
            y = plot.bottom() - plot.height() * step / 4
            painter.setPen(QPen(TRACK, 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            self._text(painter, QRectF(body.left(), y - 9, 38, 18), _fmt(lo + (hi - lo) * step / 4),
                       MUTED, Qt.AlignmentFlag.AlignRight)
        count = len(series)
        points = [QPointF(plot.left() + (plot.width() * i / (count - 1) if count > 1 else plot.width() / 2),
                          plot.bottom() - plot.height() * (v - lo) / (hi - lo))
                  for i, v in enumerate(values)]
        area = QPainterPath(QPointF(points[0].x(), plot.bottom()))
        for p in points:
            area.lineTo(p)
        area.lineTo(QPointF(points[-1].x(), plot.bottom()))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.fillPath(area, QColor(137, 180, 250, 40))
        painter.setPen(QPen(ACCENT, 2.5))
        painter.drawPolyline(QPolygonF(points))
        painter.setBrush(QColor("#cba6f7"))
        slot = plot.width() / max(count - 1, 1)
        for p, (name, _v) in zip(points, series):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(p, 4, 4)
            self._text(painter, QRectF(p.x() - slot / 2, plot.bottom() + 6, max(slot, 40), 18),
                       name, MUTED, Qt.AlignmentFlag.AlignHCenter)

    def _paint_donut(self, painter: QPainter, body: QRectF, series: list[tuple[str, float]]) -> None:
        legend_w = min(170.0, body.width() * 0.4)
        size = max(min(body.width() - legend_w - 10, body.height()), 40)
        rect = QRectF(body.left() + 6, body.center().y() - size / 2, size, size)
        total = sum(abs(v) for _, v in series) or 1.0
        thickness = size * 0.22
        arc = rect.adjusted(thickness / 2, thickness / 2, -thickness / 2, -thickness / 2)
        angle = 90 * 16
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i, (_n, v) in enumerate(series):
            span = -int(round(abs(v) / total * 360 * 16))
            painter.setPen(QPen(PALETTE[i % len(PALETTE)], thickness, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.FlatCap))
            painter.drawArc(arc, angle, span)
            angle += span
        top = body.center().y() - min(len(series), 10) * 11
        for i, (name, v) in enumerate(series[:10]):
            y = top + i * 22
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(PALETTE[i % len(PALETTE)])
            painter.drawRoundedRect(QRectF(body.right() - legend_w, y + 4, 12, 12), 3, 3)
            self._text(painter, QRectF(body.right() - legend_w + 18, y, legend_w - 18, 20),
                       f"{name}  {_fmt(v)}")

    def _paint_radar(self, painter: QPainter, body: QRectF, series: list[tuple[str, float]]) -> None:
        if len(series) < 3:
            self._text(painter, body, t("A radar needs at least 3 numeric values."), MUTED,
                       Qt.AlignmentFlag.AlignHCenter)
            return
        centre = body.center()
        radius = max(min(body.width(), body.height()) / 2 - 34, 20)
        peak = max(max(v for _, v in series), 1.0)
        count = len(series)

        def at(i: int, scale: float) -> QPointF:
            a = -math.pi / 2 + 2 * math.pi * i / count
            return QPointF(centre.x() + radius * scale * math.cos(a),
                           centre.y() + radius * scale * math.sin(a))

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(TRACK, 1))
        for ring in (0.25, 0.5, 0.75, 1.0):
            painter.drawPolygon(QPolygonF([at(i, ring) for i in range(count)]))
        for i, (name, _v) in enumerate(series):
            painter.setPen(QPen(TRACK, 1))
            painter.drawLine(centre, at(i, 1.0))
            tip = at(i, 1.18)
            self._text(painter, QRectF(tip.x() - 50, tip.y() - 9, 100, 18), name, TEXT,
                       Qt.AlignmentFlag.AlignHCenter)
        shape = QPolygonF([at(i, max(v, 0) / peak) for i, (_n, v) in enumerate(series)])
        painter.setPen(QPen(QColor("#a6e3a1"), 2))
        painter.setBrush(QColor(166, 227, 161, 50))
        painter.drawPolygon(shape)


class ExtensionViewerDialog(QDialog):
    """Floating window that draws an element's viewer with its current data."""

    def __init__(
        self,
        element: Any,
        etype: str,
        parent: QWidget | None = None,
        resolver: Callable[[], Any | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        # Returns the element's *current* object: undo/redo replaces the
        # objects in the project, so the one given at open time goes stale.
        self._resolver = resolver
        name = getattr(element, "name", str(getattr(element, "id", "")))
        self.setWindowTitle(f"{t('Viewer')} — {name}")
        self.resize(760, 560)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)
        self._element = element
        self._etype = etype
        self._view: PanelView | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        add_top_right_help_button(self, self._show_help)

        stored = getattr(self._element, "extension_html", "")
        spec = parse_panel(stored)
        if spec is None:
            if is_unsupported(stored):
                text = t("This viewer was made with custom HTML/JavaScript, which is no longer "
                         "supported. Pick a ready-made look for it to see the data.")
            else:
                text = t("No viewer configured for this element.")
            label = QLabel(text)
            label.setWordWrap(True)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("color: #888888; font-style: italic; padding: 24px;")
            layout.addWidget(label)
            return

        self._view = PanelView(build_data_payload(self._element, self._etype), spec)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self._view)
        layout.addWidget(scroll, 1)

        bar = QWidget()
        bar.setStyleSheet("background: #252526;")
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        reload_button = QPushButton("↺ " + t("Reload"))
        reload_button.clicked.connect(self._reload)
        row.addWidget(reload_button)
        row.addStretch()
        layout.addWidget(bar)

    def _show_help(self) -> None:
        show_help_dialog(self, t("Application Help"), t("Viewer window help"))

    def refresh(self) -> bool:
        """Redraw from the element's current data. False if it no longer exists."""
        if self._resolver is not None:
            element = self._resolver()
            if element is None:
                return False
            self._element = element
        self._reload()
        return True

    def _reload(self) -> None:
        spec = parse_panel(getattr(self._element, "extension_html", ""))
        if self._view is not None and spec is not None:
            self._view.set_data(build_data_payload(self._element, self._etype), spec)
