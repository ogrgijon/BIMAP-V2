"""Background data-refresh scheduler using QThread."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from PyQt6.QtCore import QObject, QRunnable, QThread, QThreadPool, QTimer, pyqtSignal

from bimap.data.base import DataSourceBase
from bimap.models.data_source import DataSource, RefreshMode


class RefreshWorker(QObject):
    """Runs in a QThread — fetches data without blocking the UI."""

    finished = pyqtSignal(str, list)    # source_id, rows
    error = pyqtSignal(str, str)        # source_id, error_message
    stats = pyqtSignal(str, int, int)   # source_id, row_count, duration_ms

    def __init__(self, source_id: str, connector: DataSourceBase) -> None:
        super().__init__()
        self._source_id = source_id
        self._connector = connector

    def run(self) -> None:
        t0 = time.monotonic()
        try:
            if self._connector.needs_connect:
                self._connector.connect()
            rows = self._connector.fetch()
            ms = int((time.monotonic() - t0) * 1000)
            self.finished.emit(self._source_id, rows)
            self.stats.emit(self._source_id, len(rows), ms)
        except Exception as exc:  # noqa: BLE001
            self.error.emit(self._source_id, str(exc))
        finally:
            try:
                self._connector.disconnect()
            except Exception:  # noqa: BLE001
                pass


class _ConnectSignals(QObject):
    done = pyqtSignal(object, str)      # extent (list | None), error message ("" = ok)


class _ConnectTask(QRunnable):
    def __init__(self, connector: DataSourceBase) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._connector = connector
        self.signals = _ConnectSignals()

    def run(self) -> None:
        try:
            self._connector.connect()
            self.signals.done.emit(self._connector.get_extent(), "")
        except Exception as exc:  # noqa: BLE001 - any failure is reported, never raised
            self.signals.done.emit(None, str(exc))


class DataRefreshManager(QObject):
    """
    Manages refresh timers and worker threads for all DataSource models.
    Emit *data_refreshed(source_id, rows)* when new data arrives.
    Emit *refresh_error(source_id, message)* on failure.
    """

    data_refreshed = pyqtSignal(str, list)   # source_id (str UUID), rows
    refresh_error = pyqtSignal(str, str)     # source_id, message
    refresh_started = pyqtSignal(str)        # source_id
    refresh_stats = pyqtSignal(str, int, int)  # source_id, row_count, duration_ms

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._timers: dict[str, QTimer] = {}
        self._threads: dict[str, QThread] = {}
        # Superseded threads that are still blocked in a network call. Qt aborts
        # the whole process if a running QThread is destroyed, so we keep a
        # reference until each one finishes on its own.
        self._retired: dict[QThread, "RefreshWorker"] = {}
        self._workers: dict[QThread, "RefreshWorker"] = {}
        self._generation: dict[str, int] = {}
        self._connectors: dict[str, DataSourceBase] = {}
        self._pool = QThreadPool(self)
        self._connecting: set[_ConnectTask] = set()

    def connect_async(self, connector: DataSourceBase, callback) -> None:
        """Run ``connector.connect()`` off the UI thread.

        *callback(extent, error)* is invoked on the UI thread; *error* is "" on success.
        """
        task = _ConnectTask(connector)
        self._connecting.add(task)

        def _done(extent, error, t=task) -> None:
            self._connecting.discard(t)
            callback(extent, error)

        task.signals.done.connect(_done)
        self._pool.start(task)

    def register(self, ds: DataSource, connector: DataSourceBase) -> None:
        """Register a data source and start its timer if needed."""
        sid = str(ds.id)
        self._connectors[sid] = connector
        if ds.refresh_mode == RefreshMode.INTERVAL and ds.enabled:
            self._start_timer(sid, ds.refresh_interval_sec)

    def unregister(self, source_id: str) -> None:
        self._stop_timer(source_id)
        self._connectors.pop(source_id, None)
        # Drop the result of any fetch still in flight for this source
        self._generation[source_id] = self._generation.get(source_id, 0) + 1
        self._retire_thread(source_id)

    def update_connector(self, source_id: str, connector: DataSourceBase) -> None:
        """Replace the connector for an already-registered source (e.g. new viewport bbox)."""
        self._connectors[source_id] = connector

    def refresh_now(self, source_id: str) -> None:
        """Trigger an immediate refresh for *source_id* in a background thread."""
        connector = self._connectors.get(source_id)
        if not connector:
            return
        # Supersede any running fetch for this source without blocking the UI
        self._retire_thread(source_id)
        self.refresh_started.emit(source_id)

        gen = self._generation.get(source_id, 0) + 1
        self._generation[source_id] = gen
        thread = QThread()
        worker = RefreshWorker(source_id, connector)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        # Results of superseded fetches (older generation) are dropped
        worker.finished.connect(lambda sid, rows, g=gen: self._on_finished(sid, rows, g))
        worker.error.connect(lambda sid, msg, g=gen: self._on_error(sid, msg, g))
        worker.stats.connect(lambda sid, n, ms, g=gen: self._on_stats(sid, n, ms, g))
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(lambda t=thread: self._thread_done(t))
        self._threads[source_id] = thread
        self._workers[thread] = worker
        thread.start()

    # ── Private ────────────────────────────────────────────────────────────────

    def _start_timer(self, source_id: str, interval_sec: int) -> None:
        timer = QTimer(self)
        timer.setInterval(interval_sec * 1000)
        timer.timeout.connect(lambda: self.refresh_now(source_id))
        timer.start()
        self._timers[source_id] = timer

    def _stop_timer(self, source_id: str) -> None:
        timer = self._timers.pop(source_id, None)
        if timer:
            timer.stop()

    def _retire_thread(self, source_id: str) -> None:
        """Detach the current thread of *source_id*; it is released once it ends."""
        thread = self._threads.pop(source_id, None)
        if thread is None:
            return
        if thread.isRunning():
            self._retired[thread] = self._workers[thread]
            thread.quit()          # takes effect as soon as run() returns
        else:
            self._release(thread)

    def _release(self, thread: QThread) -> None:
        self._workers.pop(thread, None)
        self._retired.pop(thread, None)
        thread.deleteLater()

    def _thread_done(self, thread: QThread) -> None:
        for sid, th in list(self._threads.items()):
            if th is thread:
                del self._threads[sid]
        self._release(thread)

    def shutdown(self) -> None:
        """Stop refresh timers and wait for all active workers before Qt exits."""
        for source_id in list(self._timers):
            self._stop_timer(source_id)
        for thread in list(self._threads.values()) + list(self._retired):
            thread.quit()
            thread.wait(5000)
        self._pool.waitForDone(5000)

    def _is_current(self, source_id: str, gen: int) -> bool:
        return self._generation.get(source_id) == gen

    def _on_finished(self, source_id: str, rows: list, gen: int) -> None:
        if self._is_current(source_id, gen):
            self.data_refreshed.emit(source_id, rows)

    def _on_stats(self, source_id: str, row_count: int, ms: int, gen: int) -> None:
        if self._is_current(source_id, gen):
            self.refresh_stats.emit(source_id, row_count, ms)

    def _on_error(self, source_id: str, message: str, gen: int) -> None:
        if self._is_current(source_id, gen):
            self.refresh_error.emit(source_id, message)
