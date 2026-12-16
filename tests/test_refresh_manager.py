"""DataRefreshManager must survive overlapping refreshes of a slow source."""
from __future__ import annotations

import time

from PyQt6.QtCore import QCoreApplication, QEventLoop, QTimer

from bimap.data.base import DataSourceBase
from bimap.data.refresh import DataRefreshManager
from bimap.models.data_source import DataSource


class _Slow(DataSourceBase):
    def __init__(self, tag: str, delay: float) -> None:
        self._tag, self._delay = tag, delay

    def connect(self) -> None: ...
    def fetch(self):
        time.sleep(self._delay)
        return [{"tag": self._tag}]
    def get_columns(self): return ["tag"]
    def disconnect(self) -> None: ...


def _pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def test_overlapping_refresh_keeps_only_latest(qapp):
    mgr = DataRefreshManager()
    ds = DataSource()
    sid = str(ds.id)
    got: list[str] = []
    mgr.data_refreshed.connect(lambda _s, rows: got.append(rows[0]["tag"]))
    mgr.register(ds, _Slow("old", 0.6))
    mgr.refresh_now(sid)
    _pump(50)
    mgr.update_connector(sid, _Slow("new", 0.1))
    mgr.refresh_now(sid)            # used to destroy the still-running thread
    _pump(1200)
    assert got == ["new"]           # stale result discarded
    mgr.shutdown()
    assert not mgr._retired and not mgr._threads
