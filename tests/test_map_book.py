"""Tests for the map book planner and PDF renderer."""

from __future__ import annotations

import math

import pytest

from bimap.engine import map_book as mb
from bimap.models.project import Project
from bimap.models.zone import LatLon, Zone, ZoneType


def _rect_zone(w_m: float, h_m: float) -> Zone:
    return Zone(zone_type=ZoneType.RECTANGLE, width_m=w_m, height_m=h_m,
                coordinates=[LatLon(lat=43.5, lon=-5.66)])


def test_merc_roundtrip():
    lat, lon = mb.from_merc(*mb.to_merc(43.5, -5.66))
    assert lat == pytest.approx(43.5) and lon == pytest.approx(-5.66)


def test_single_sheet_when_zone_fits():
    o = mb.outlines_from_zones([_rect_zone(500, 400)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=5000, orientation="landscape"))
    assert len(plan.sectors) == 1 and plan.sectors[0].page == 2


def test_grid_covers_zone_and_numbers_are_sequential():
    o = mb.outlines_from_zones([_rect_zone(6000, 4000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=5000, orientation="landscape"))
    assert plan.cols > 1 and plan.rows >= 1
    assert [s.number for s in plan.sectors] == list(range(1, len(plan.sectors) + 1))
    x0, y0, x1, y1 = plan.bbox
    assert min(s.x0 for s in plan.sectors) <= x0 and max(s.x1 for s in plan.sectors) >= x1
    assert min(s.y0 for s in plan.sectors) <= y0 and max(s.y1 for s in plan.sectors) >= y1
    first = plan.sectors[0]
    assert first.neighbors["e"] == plan.sectors[1].number and first.neighbors["w"] is None


def test_sheet_size_matches_scale():
    o = mb.outlines_from_zones([_rect_zone(500, 400)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=2000, orientation="landscape",
                                                 margin_mm=10, strip_mm=22))
    assert plan.ground_size_m[0] == pytest.approx((297 - 20) / 1000 * 2000)


def test_circle_corners_are_skipped():
    z = Zone(zone_type=ZoneType.CIRCLE, radius_m=5000, coordinates=[LatLon(lat=43.5, lon=-5.66)])
    o = mb.outlines_from_zones([z])
    s = mb.MapBookSettings(scale=5000, orientation="landscape", overlap_pct=0)
    kept = len(mb.plan_map_book(o, s).sectors)
    s.only_intersecting = False
    assert kept < len(mb.plan_map_book(o, s).sectors)


def test_auto_orientation_prefers_fewer_sheets():
    o = mb.outlines_from_zones([_rect_zone(500, 6000)])   # tall zone
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=5000))
    assert not plan.landscape


def test_render_creates_pdf(tmp_path, qapp, monkeypatch):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    o = mb.outlines_from_zones([_rect_zone(3000, 2000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=5000, dpi=72))
    out = tmp_path / "book.pdf"
    calls = []
    mb.render_map_book(Project(), plan, str(out), lambda d, t_, l: calls.append(d) or True)
    assert out.stat().st_size > 1000 and calls[-1] == plan.page_count


def test_render_can_be_cancelled(tmp_path, qapp, monkeypatch):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    plan = mb.plan_map_book(mb.outlines_from_zones([_rect_zone(500, 500)]),
                            mb.MapBookSettings(dpi=72))
    with pytest.raises(mb.MapBookCancelled):
        mb.render_map_book(Project(), plan, str(tmp_path / "x.pdf"), lambda *a: False)


def test_estimate_blocks_too_many_pages():
    o = mb.outlines_from_zones([_rect_zone(60000, 60000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=2000, orientation="landscape"))
    est = mb.estimate_book(plan, 19)
    assert est.error


def test_estimate_ok_and_upscale_warning():
    o = mb.outlines_from_zones([_rect_zone(500, 400)])
    ok = mb.estimate_book(mb.plan_map_book(o, mb.MapBookSettings(scale=5000)), 19)
    assert not ok.error and not ok.upscaled
    hi = mb.estimate_book(mb.plan_map_book(o, mb.MapBookSettings(scale=200, dpi=300)), 19)
    assert hi.upscaled and hi.warnings


def test_cancel_removes_partial_pdf(tmp_path, qapp, monkeypatch):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    plan = mb.plan_map_book(mb.outlines_from_zones([_rect_zone(3000, 2000)]),
                            mb.MapBookSettings(dpi=72))
    out = tmp_path / "x.pdf"
    n = []
    with pytest.raises(mb.MapBookCancelled):
        mb.render_map_book(Project(), plan, str(out), lambda *a: (n.append(1) or len(n) < 3))
    assert not out.exists()


def test_too_many_pages_but_enumerable():
    o = mb.outlines_from_zones([_rect_zone(20000, 20000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=2000, orientation="landscape"))
    assert not plan.too_large and plan.page_count > mb.MAX_PAGES
    assert mb.estimate_book(plan, 19).error


def test_huge_grid_is_not_enumerated():
    o = mb.outlines_from_zones([_rect_zone(400000, 400000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=500, orientation="landscape"))
    assert plan.too_large and not plan.sectors and mb.estimate_book(plan, 19).error


def test_sector_numbers_start_at_1_while_pdf_pages_start_at_2_with_index():
    """The index is PDF page 1, so sector 1 is on page 2 — but every visible label
    (index cells, neighbour arrows, wizard preview) must use the sector number."""
    o = mb.outlines_from_zones([_rect_zone(6000, 4000)])
    plan = mb.plan_map_book(o, mb.MapBookSettings(scale=5000, orientation="landscape",
                                                  include_index=True))
    first, second = plan.sectors[0], plan.sectors[1]
    assert (first.number, first.page) == (1, 2)
    assert first.neighbors["e"] == second.number == 2      # not second.page (== 3)
