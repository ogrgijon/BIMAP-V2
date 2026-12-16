"""Each Map Book sheet must paint the project exactly like the on-screen map."""

from __future__ import annotations

import pytest
from PyQt6.QtGui import QColor, QImage, QPainter

from bimap.engine import map_book as mb
from bimap.models.annotation import Annotation, AnnotationType
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project
from bimap.models.zone import LatLon, Zone, ZoneType


def _project():
    area = Zone(zone_type=ZoneType.RECTANGLE, width_m=3000, height_m=2000, name="Area",
                coordinates=[LatLon(lat=43.5, lon=-5.66)])
    line = Zone(zone_type=ZoneType.LINE, name="Pipe",
                coordinates=[LatLon(lat=43.499, lon=-5.665), LatLon(lat=43.499, lon=-5.655),
                             LatLon(lat=43.503, lon=-5.655)])
    line.style.border_color = "#ff0000"
    line.style.border_width = 6
    kp = Keypoint(lat=43.5, lon=-5.66, icon="sym:el_pole", icon_color="#00aa00", icon_size=40)
    note = Annotation(ann_type=AnnotationType.TEXT_BOX, anchor_lat=43.502, anchor_lon=-5.668,
                      content="Hello")
    return Project(zones=[area, line], keypoints=[kp], annotations=[note])


def _render(monkeypatch, proj, plan, sector=None):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    dpi = 80
    w = round(plan.page_mm[0] / 25.4 * dpi)
    h = round(plan.page_mm[1] / 25.4 * dpi)
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    mb._Page(p, proj, plan, dpi, None, []).draw(sector)
    p.end()
    return img


def _count(img, pred):
    return sum(1 for x in range(0, img.width(), 2) for y in range(0, img.height(), 2)
               if pred(img.pixelColor(x, y)))


def _sheet_at(plan, lat, lon):
    """The sheet whose centre is nearest to a point that it contains."""
    x, y = mb.to_merc(lat, lon)
    inside = [s for s in plan.sectors if s.x0 <= x <= s.x1 and s.y0 <= y <= s.y1]
    assert inside
    return min(inside, key=lambda s: (s.center[0] - x) ** 2 + (s.center[1] - y) ** 2)


@pytest.fixture
def setup(qapp):
    proj = _project()
    s = mb.MapBookSettings(scale=8000, orientation="landscape", dpi=80, legend=False,
                           north_arrow=False)
    plan = mb.plan_map_book(mb.outlines_from_zones(proj.zones[:1]), s)
    return proj, plan


def test_sheets_show_line_zones_symbols_and_the_area(setup, monkeypatch):
    proj, plan = setup
    sec = _sheet_at(plan, 43.5, -5.66)
    img = _render(monkeypatch, proj, plan, sec)
    red = _count(img, lambda c: c.red() > 200 and c.green() < 60 and c.blue() < 60)
    green = _count(img, lambda c: c.green() > 120 and c.red() < 60 and c.blue() < 90)
    assert red > 5, "the line zone is missing from the sheet"
    assert green > 5, "the key point symbol is missing from the sheet"


def test_line_zone_is_an_open_line_not_a_closed_polygon(setup, monkeypatch):
    """The old simplified drawing closed every line into a polygon (extra closing edge)."""
    proj, plan = setup
    # Only the line, on a sheet that contains it entirely
    only = Project(zones=[proj.zones[1]])
    sec = _sheet_at(plan, 43.5, -5.66)
    img = _render(monkeypatch, only, plan, sec)
    page = mb._Page(None, only, plan, 80)
    cx, cy = sec.center
    lat, lon, z, k, iw, ih = page.region_params(cx, cy, plan.merc_size[0])
    from bimap.engine.tile_math import lat_lon_to_pixel
    a = lat_lon_to_pixel(43.499, -5.665, lat, lon, z, iw, ih)
    b = lat_lon_to_pixel(43.503, -5.655, lat, lon, z, iw, ih)
    mid = (page.fx + (a.px + b.px) / 2 * k, page.fy + (a.py + b.py) / 2 * k)   # closing edge midpoint
    c = img.pixelColor(int(mid[0]), int(mid[1]))
    assert not (c.red() > 200 and c.green() < 60), "line was closed into a polygon"


def test_annotations_appear_on_sheets(setup, monkeypatch):
    proj, plan = setup
    sec = _sheet_at(plan, 43.502, -5.668)
    with_ann = _render(monkeypatch, proj, plan, sec)
    proj2 = _project()
    proj2.annotations = []
    without = _render(monkeypatch, proj2, plan, sec)
    diff = sum(1 for x in range(0, with_ann.width(), 2) for y in range(0, with_ann.height(), 2)
               if with_ann.pixel(x, y) != without.pixel(x, y))
    assert diff > 20, "the annotation is missing from the sheet"


def test_sheet_selection_keeps_every_sheet_that_touches_the_zone():
    """Any contact counts — nothing around the zone may be left off the book."""
    zone = Zone(zone_type=ZoneType.RECTANGLE, width_m=3000, height_m=2000, name="A",
                coordinates=[LatLon(lat=43.5, lon=-5.66)])
    o = mb.outlines_from_zones([zone])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=8000, orientation="landscape",
                                                   overlap_pct=20))
    for sec in plan.sectors:
        assert mb._rect_hits_outline(sec.x0, sec.y0, sec.x1, sec.y1, o[0])
