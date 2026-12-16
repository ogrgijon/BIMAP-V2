"""Sensor history viewer: line chart + min / max / average for one marker's sensor."""

from __future__ import annotations

import time
from datetime import datetime

from PyQt6.QtCore import QPointF, QRectF, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bimap.engine.sensors import SensorRef, fetch_history, summarize
from bimap.i18n import t
from bimap.ui._utils import add_top_right_help_button, show_help_dialog

_RANGES = [("1 h", 3600), ("24 h", 86400), ("7 d", 7 * 86400),
           ("30 d", 30 * 86400), (None, 0)]


class _FetchThread(QThread):
    done = pyqtSignal(list, str)            # series, error

    def __init__(self, ref: SensorRef, since: float) -> None:
        super().__init__()
        self._ref, self._since = ref, since

    def run(self) -> None:
        try:
            self.done.emit(fetch_history(self._ref.source, self._ref.sensor_id, self._since), "")
        except Exception as exc:  # noqa: BLE001 - reported in the dialog
            self.done.emit([], str(exc))


class SeriesChart(QWidget):
    """Minimal line chart for ``[(epoch_seconds, value)]``."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.series: list[tuple[float, float]] = []
        self.unit = ""
        self.setMinimumSize(520, 260)

    def set_series(self, series: list[tuple[float, float]], unit: str = "") -> None:
        self.series, self.unit = list(series), unit
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        fg = pal.windowText().color()
        grid = QColor(fg)
        grid.setAlpha(50)
        plot = QRectF(52, 10, self.width() - 66, self.height() - 34)
        p.setPen(QPen(grid, 1))
        for i in range(5):
            y = plot.top() + plot.height() * i / 4
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
        if len(self.series) < 2:
            p.setPen(fg)
            msg = t("No data in this range") if not self.series else t("Only one reading so far")
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter, msg)
            return
        t0, t1 = self.series[0][0], self.series[-1][0]
        lo = min(v for _, v in self.series)
        hi = max(v for _, v in self.series)
        if hi == lo:
            hi, lo = hi + 1, lo - 1
        pad = (hi - lo) * 0.08
        lo, hi = lo - pad, hi + pad

        def xy(ts: float, v: float) -> QPointF:
            fx = (ts - t0) / (t1 - t0) if t1 > t0 else 0
            return QPointF(plot.left() + fx * plot.width(),
                           plot.bottom() - (v - lo) / (hi - lo) * plot.height())

        path = QPainterPath(xy(*self.series[0]))
        for ts, v in self.series[1:]:
            path.lineTo(xy(ts, v))
        line = QColor("#2E86DE")
        p.setPen(QPen(line, 2))
        p.drawPath(path)
        p.setPen(fg)
        for i in range(5):
            val = hi - (hi - lo) * i / 4
            y = plot.top() + plot.height() * i / 4
            p.drawText(QRectF(0, y - 8, 48, 16),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{val:.4g}")
        fmt = "%H:%M" if t1 - t0 <= 2 * 86400 else "%d/%m"
        p.drawText(QRectF(plot.left() - 20, plot.bottom() + 4, 80, 18),
                   Qt.AlignmentFlag.AlignLeft, datetime.fromtimestamp(t0).strftime(fmt))
        p.drawText(QRectF(plot.right() - 60, plot.bottom() + 4, 80, 18),
                   Qt.AlignmentFlag.AlignRight, datetime.fromtimestamp(t1).strftime(fmt))


class SensorHistoryDialog(QDialog):
    def __init__(self, marker_name: str, refs: list[SensorRef], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Sensor history") + f" — {marker_name}")
        self._refs = refs
        self._thread: _FetchThread | None = None
        lay = QVBoxLayout(self)

        top = QHBoxLayout()
        self.sensor = QComboBox()
        for r in refs:
            self.sensor.addItem(f"{r.key}  ·  {r.sensor_id}", r)
        self.range = QComboBox()
        for label, secs in _RANGES:
            self.range.addItem(label or t("All"), secs)
        self.range.setCurrentIndex(1)
        self.reload = QPushButton(t("Reload"))
        top.addWidget(self.sensor, 1)
        top.addWidget(self.range)
        top.addWidget(self.reload)
        lay.addLayout(top)

        self.chart = SeriesChart()
        lay.addWidget(self.chart, 1)
        self.stats = QLabel("")
        lay.addWidget(self.stats)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)

        add_top_right_help_button(
            self, lambda: show_help_dialog(self, t("Application Help"),
                                           t("Sensor history window help")))
        self.sensor.currentIndexChanged.connect(self._load)
        self.range.currentIndexChanged.connect(self._load)
        self.reload.clicked.connect(self._load)
        self._load()

    def _load(self) -> None:
        ref: SensorRef = self.sensor.currentData()
        if ref is None:
            return
        mode = ref.source.connection.get("history_mode", "none")
        if mode == "none":
            self.chart.set_series([])
            self.stats.setText("")
            self.note.setText(t("This sensor was added without history. "
                                "Run Add sensors… again to enable it."))
            return
        secs = self.range.currentData()
        since = time.time() - secs if secs else 0.0
        self.note.setText(t("Loading…"))
        self.reload.setEnabled(False)
        self._thread = _FetchThread(ref, since)
        self._thread.done.connect(lambda s, e, r=ref: self._loaded(r, s, e))
        self._thread.start()

    def _loaded(self, ref: SensorRef, series: list, error: str) -> None:
        self.reload.setEnabled(True)
        if error:
            self.chart.set_series([])
            self.stats.setText("")
            self.note.setText("✗ " + error)
            return
        unit = ref.source.connection.get("unit", "")
        self.chart.set_series(series, unit)
        s = summarize(series)
        if s:
            u = f" {unit}" if unit else ""
            self.stats.setText(
                t("Last {last:.4g}{u}   Min {min:.4g}   Max {max:.4g}   Avg {avg:.4g}   ({n:.0f} points)")
                .format(u=u, **s))
        else:
            self.stats.setText("")
        if ref.source.connection.get("history_mode") == "local":
            self.note.setText(t("Recorded locally while BIMAP is open; gaps are expected while it is closed."))
        else:
            self.note.setText("")
