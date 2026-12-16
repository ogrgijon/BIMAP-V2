"""Tests for the Map Book wizard logic (headless)."""

from __future__ import annotations

import pytest
from PyQt6.QtCore import QSettings, Qt

from bimap.config import APP_NAME
from bimap.engine import map_book as mb
from bimap.models.zone import LatLon, Zone, ZoneType
from bimap.ui.dialogs.map_book_wizard import MapBookWizard, _PAGE_AREA, _PAGE_FORMAT


@pytest.fixture(autouse=True)
def _fresh_settings():
    s = QSettings(APP_NAME, APP_NAME)
    s.remove("map_book/skip_intro")
    yield
    s.remove("map_book/skip_intro")


def _zone(name="Z") -> Zone:
    return Zone(name=name, zone_type=ZoneType.RECTANGLE, width_m=3000, height_m=2000,
                coordinates=[LatLon(lat=43.5, lon=-5.66)])


def test_selected_zone_is_preselected(qapp):
    z = _zone()
    w = MapBookWizard([z], {str(z.id)}, None, "P")
    assert w.area_page.rb_zones.isChecked() and w.area_page.isComplete()


def test_no_zone_no_delimitation_defaults_to_place_search(qapp):
    w = MapBookWizard([], set(), None, "P")
    assert w.area_page.rb_place.isChecked() and not w.area_page.isComplete()
    assert not w.area_page.rb_zones.isEnabled() and not w.area_page.rb_deli.isEnabled()


def test_delimitation_used_when_no_selection(qapp):
    ring = [[-5.7, 43.5], [-5.6, 43.5], [-5.6, 43.6], [-5.7, 43.6], [-5.7, 43.5]]
    w = MapBookWizard([], set(), ("Gijón", ring), "P")
    assert w.area_page.rb_deli.isChecked() and w.area_page.isComplete()


def test_draw_request_rejects_wizard(qapp):
    w = MapBookWizard([], set(), None, "P")
    w.area_page._draw("rectangle")
    assert w.draw_request == "rectangle" and w.result() == 0


def test_unticking_all_zones_blocks_next(qapp):
    z = _zone()
    w = MapBookWizard([z], {str(z.id)}, None, "P")
    w.area_page.zone_list.item(0).setCheckState(Qt.CheckState.Unchecked)
    assert not w.area_page.isComplete()


def test_format_page_flow_and_suggest_scale(qapp):
    z = _zone()
    w = MapBookWizard([z], {str(z.id)}, None, "P")
    w.area_page.validatePage()
    w.format_page.initializePage()
    assert w.format_page.isComplete()
    w.format_page.scale.setEditText("1:xyz")
    assert not w.format_page.isComplete()
    w.format_page.scale.setEditText("1:500")      # many sheets
    w.format_page.target.setValue(2)
    w.format_page._suggest()
    assert w.format_page.scale_value() in mb.SCALE_PRESETS and w.format_page.scale_value() > 500
    w.review_page.initializePage()
    assert w.plan() is not None and w.plan().page_count <= 2 + 1


def test_intro_skipped_after_opt_out(qapp):
    w = MapBookWizard([], set(), None, "P")
    assert w.startId() == 0
    w.intro.skip.setChecked(True)
    w.done(0)
    assert MapBookWizard([], set(), None, "P").startId() == _PAGE_AREA
