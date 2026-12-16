"""
pytest configuration and shared fixtures.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Ensure src/ is on the path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# Force offscreen rendering so Qt widgets can be instantiated in CI / headless
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# Keep tests away from the user's real settings (language, last folders, ...).  On
# Windows QSettings(org, app) always targets the registry, so the class itself is
# replaced by a throw-away INI-backed one before any bimap module imports it.
import tempfile  # noqa: E402

import PyQt6.QtCore as _qtcore  # noqa: E402

_SETTINGS_FILE = os.path.join(tempfile.mkdtemp(prefix="bimap-test-settings-"), "test.ini")


class _IsolatedSettings(_qtcore.QSettings):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(_SETTINGS_FILE, _qtcore.QSettings.Format.IniFormat)


_qtcore.QSettings = _IsolatedSettings


@pytest.fixture(scope="session")
def qapp():
    """Single QApplication instance for the whole test session."""
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app
    # Drain thread pool so no QPixmap is created after QApplication is gone
    from PyQt6.QtCore import QThreadPool
    QThreadPool.globalInstance().waitForDone(3000)


@pytest.fixture(scope="session", autouse=True)
def _no_discard_prompt():
    """A window left with unsaved changes must not stop the run on a modal question.

    Session scope: module fixtures close leftover windows during their teardown.
    """
    from bimap.ui.main_window import MainWindow
    original = MainWindow._confirm_discard
    MainWindow._confirm_discard = lambda _self: True
    yield
    MainWindow._confirm_discard = original


@pytest.fixture(autouse=True)
def _no_real_network(monkeypatch, request):
    """Tests never reach a real server: a forgotten mock fails at once instead of hanging.

    Opt out with ``@pytest.mark.network`` (none exist today).
    """
    if request.node.get_closest_marker("network"):
        return
    import requests

    def _blocked(self, *a, **k):
        target = k.get("url") or (a[1] if len(a) > 1 else "?")
        raise AssertionError(f"real network request in a test: {target}")

    monkeypatch.setattr(requests.Session, "request", _blocked)


@pytest.fixture(autouse=True)
def _no_tile_fetching(monkeypatch, request):
    """Map widgets must not start tile downloads in worker threads.

    A worker hitting the blocked network raises outside the test, so the
    failure would land on whichever test happens to be running (flaky).
    """
    if request.node.get_closest_marker("network"):
        return
    from bimap.ui.map_canvas.tile_widget import TileWidget

    monkeypatch.setattr(TileWidget, "_refresh_tiles", lambda self: None)


@pytest.fixture
def sample_project():
    """A minimal Project with one Zone and one Keypoint."""
    from bimap.models.project import Project
    from bimap.models.zone import Zone, ZoneType, LatLon
    from bimap.models.keypoint import Keypoint

    p = Project(name="Test Project")
    z = Zone(name="Zone A", zone_type=ZoneType.POLYGON,
             coordinates=[LatLon(lat=40.4, lon=-3.7),
                          LatLon(lat=40.5, lon=-3.6),
                          LatLon(lat=40.45, lon=-3.65)])
    p.zones.append(z)

    kp = Keypoint(lat=40.41, lon=-3.70)
    kp.info_card.title = "KP 1"
    kp.keynote_number = 1
    p.keypoints.append(kp)
    return p
