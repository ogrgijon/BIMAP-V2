"""Small non-modal window showing what is under the click (Identify tool)."""

from __future__ import annotations

import html

from PyQt6.QtCore import QObject, QRunnable, QThreadPool, pyqtSignal
from PyQt6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QWidget

from bimap.engine.wms_image import identify
from bimap.i18n import t
from bimap.ui._utils import add_top_right_help_button, show_help_dialog


class _Signals(QObject):
    done = pyqtSignal(int, int, object, str)      # request id, item index, rows | None, error


class _Query(QRunnable):
    def __init__(self, rid: int, idx: int, conn: dict, lat: float, lon: float, sig: _Signals) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._a = (rid, idx, conn, lat, lon)
        self._sig = sig

    def run(self) -> None:
        rid, idx, conn, lat, lon = self._a
        try:
            self._sig.done.emit(rid, idx, identify(conn, lat, lon), "")
        except Exception as exc:  # noqa: BLE001
            self._sig.done.emit(rid, idx, None, str(exc))


class IdentifyDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("Identify"))
        self.setMinimumSize(380, 260)
        self._view = QTextBrowser()
        self._view.setOpenExternalLinks(True)
        lay = QVBoxLayout(self)
        lay.addWidget(self._view)
        add_top_right_help_button(
            self, lambda: show_help_dialog(self, t("Application Help"), t("Identify window help")))
        self._pool = QThreadPool(self)
        self._sig = _Signals(self)
        self._sig.done.connect(self._on_done)
        self._rid = 0
        self._names: list[str] = []
        self._results: dict[int, tuple[list[tuple[str, str]] | None, str]] = {}
        self._where = ""

    def start(self, lat: float, lon: float, items: list[tuple[str, dict]]) -> None:
        """Query every ``(layer name, connection)`` at the clicked point."""
        self._rid += 1
        self._names = [n for n, _ in items]
        self._results = {}
        self._where = f"{lat:.6f}, {lon:.6f}"
        self._render()
        for i, (_, conn) in enumerate(items):
            self._pool.start(_Query(self._rid, i, dict(conn), lat, lon, self._sig))
        self.show()
        self.raise_()

    def show_record(self, title: str, where: str, pairs: list[tuple[str, str]]) -> None:
        """Show the attributes of one already-loaded map point (no query)."""
        self._rid += 1                      # drop answers of an earlier click still running
        self._names = [title]
        self._results = {0: (pairs, "")}
        self._where = where
        self._render()
        self.show()
        self.raise_()

    def _on_done(self, rid: int, idx: int, rows, err: str) -> None:
        if rid != self._rid:
            return
        self._results[idx] = (rows, err)
        self._render()

    def _render(self) -> None:
        parts = [f"<p style='color:gray'>{html.escape(self._where)}</p>"]
        for i, name in enumerate(self._names):
            parts.append(f"<h3>{html.escape(name)}</h3>")
            if i not in self._results:
                parts.append(f"<p><i>{html.escape(t('Querying…'))}</i></p>")
                continue
            rows, err = self._results[i]
            if rows is None:
                parts.append(f"<p>{html.escape(err)}</p>")
                continue
            parts.append("<table cellpadding='3'>")
            for k, v in rows:
                cell = (f"<a href='{html.escape(v, quote=True)}'>{html.escape(v)}</a>"
                        if v.startswith("https://") else html.escape(v))
                parts.append(f"<tr><td><b>{html.escape(t(k))}</b></td><td>{cell}</td></tr>")
            parts.append("</table>")
        self._view.setHtml("".join(parts))
