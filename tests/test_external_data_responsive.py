"""External data must never block the UI or the refresh path (all offline)."""
from __future__ import annotations

import threading
import time

import pytest
import requests

from bimap.data.refresh import DataRefreshManager, RefreshWorker
from bimap.data.wfs_source import WfsSource
from bimap.models.data_source import DataSource, SourceType


class _Probe:
    """Connector double that records which calls ran and on which thread."""
    needs_connect = True

    def __init__(self, delay=0.0, fail=""):
        self.delay, self.fail = delay, fail
        self.connect_threads, self.fetched = [], 0

    def connect(self):
        self.connect_threads.append(threading.current_thread())
        time.sleep(self.delay)
        if self.fail:
            raise ValueError(self.fail)

    def fetch(self):
        self.fetched += 1
        return [{"a": 1}]

    def get_extent(self):
        return [1.0, 2.0, 3.0, 4.0]

    def disconnect(self): ...


def _wait(qapp, cond, timeout=3.0):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        qapp.processEvents()
        time.sleep(0.005)
    return cond()


def test_wfs_with_known_type_skips_getcapabilities(monkeypatch):
    calls = []
    def fake(self, *a, **k):
        calls.append(k["params"]["REQUEST"])
        raise requests.Timeout("x")
    monkeypatch.setattr(requests.Session, "request", fake)
    known, unknown = WfsSource("https://x.test/wfs", "a:b"), WfsSource("https://x.test/wfs")
    assert known.needs_connect is False and unknown.needs_connect is True
    w = RefreshWorker("s", known)
    errors = []
    w.error.connect(lambda sid, msg: errors.append(msg))
    w.run()
    assert calls == ["GetFeature"]                # no GetCapabilities round-trip first
    assert errors and "in time" in errors[0]


def test_worker_connects_only_when_needed():
    p = _Probe()
    RefreshWorker("s", p).run()
    assert len(p.connect_threads) == 1 and p.fetched == 1
    p2 = _Probe(); p2.needs_connect = False
    RefreshWorker("s", p2).run()
    assert p2.connect_threads == [] and p2.fetched == 1


def test_connect_async_runs_off_the_ui_thread(qapp):
    mgr = DataRefreshManager()
    p, got = _Probe(delay=0.3), []
    t0 = time.monotonic()
    mgr.connect_async(p, lambda ext, err: got.append((ext, err, threading.current_thread())))
    assert time.monotonic() - t0 < 0.15           # returned at once, did not wait for connect
    assert _wait(qapp, lambda: got)
    ext, err, cb_thread = got[0]
    assert ext == [1.0, 2.0, 3.0, 4.0] and err == ""
    assert p.connect_threads[0] is not threading.main_thread()
    assert cb_thread is threading.main_thread()   # result delivered on the UI thread
    mgr.shutdown()


def test_connect_async_reports_errors_without_raising(qapp):
    mgr = DataRefreshManager()
    got = []
    mgr.connect_async(_Probe(fail="service down"), lambda ext, err: got.append((ext, err)))
    assert _wait(qapp, lambda: got) and got[0] == (None, "service down")
    mgr.shutdown()


def test_adding_a_dead_wfs_source_does_not_block_the_window(qapp, monkeypatch):
    from bimap.ui.main_window import MainWindow
    gate = threading.Event()

    def stuck(self, *a, **k):          # a server that never answers until released
        gate.wait(5)
        raise requests.ConnectionError("down")

    w = MainWindow()
    try:
        monkeypatch.setattr(requests.Session, "request", stuck)
        ds = DataSource(name="dead", source_type=SourceType.WFS,
                        connection={"url": "https://dead.test/wfs"})
        t0 = time.monotonic()
        w._add_data_source_from_model(ds)
        assert time.monotonic() - t0 < 1.0          # UI call returned while connect hangs
        assert len(w._project.data_sources) == 1
        gate.set()
        assert _wait(qapp, lambda: w._project.data_sources[0].last_error)
        assert "WFS connect failed" in w._project.data_sources[0].last_error
    finally:
        gate.set()
        w.shutdown()
