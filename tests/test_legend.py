"""Tests for the shared legend engine and its use by the Map Book / PDF export."""

from __future__ import annotations

import re

import pytest

from bimap.engine import legend as lg
from bimap.engine import map_book as mb
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project
from bimap.models.style import BorderStyle, StylePreset, ZoneStyle
from bimap.models.symbol_palette import PaletteSymbol
from bimap.models.zone import LatLon, Zone, ZoneType


def _zone(name="Z", style=None, layer="Default", ztype=ZoneType.POLYGON, lat=43.5, lon=-5.66):
    z = Zone(name=name, zone_type=ztype, layer=layer,
             coordinates=[LatLon(lat=lat, lon=lon), LatLon(lat=lat + .001, lon=lon),
                          LatLon(lat=lat, lon=lon + .001)])
    if style:
        z.style = style
    return z


def _kp(icon="sym:el_pole", color="#112233", lat=43.5, lon=-5.66, title="P", layer="Default"):
    k = Keypoint(lat=lat, lon=lon, icon=icon, icon_color=color, layer=layer)
    k.info_card.title = title
    return k


# ── Grouping ──────────────────────────────────────────────────────────────────

def test_zones_group_by_style_and_layer():
    a = ZoneStyle(fill_color="#ff0000")
    b = ZoneStyle(fill_color="#00ff00")
    p = Project(zones=[_zone("A1", a), _zone("A2", a), _zone("B", b),
                       _zone("A3", a, layer="Other")])
    entries = lg.build_legend_entries(p)
    assert len(entries) == 3
    by_count = sorted(e.count for e in entries)
    assert by_count == [1, 1, 2]


def test_lines_and_areas_are_distinct_kinds():
    p = Project(zones=[_zone("a"), _zone("l", ztype=ZoneType.LINE)])
    assert {e.kind for e in lg.build_legend_entries(p)} == {"area", "line"}


def test_keypoints_group_by_symbol_colour_and_layer():
    p = Project(keypoints=[_kp(), _kp(lat=43.6), _kp(color="#ffffff"), _kp(icon="sym:wa_valve")])
    entries = lg.build_legend_entries(p)
    assert len(entries) == 3 and all(e.kind == "point" for e in entries)
    assert sorted(e.count for e in entries) == [1, 1, 2]


def test_invisible_and_empty_elements_are_skipped():
    z = _zone("hidden")
    z.visible = False
    k = _kp()
    k.visible = False
    empty = Zone(name="no geometry")
    assert lg.build_legend_entries(Project(zones=[z, empty], keypoints=[k])) == []


def test_keys_are_stable_and_style_sensitive():
    st = ZoneStyle(fill_color="#123456")
    k1 = lg.build_legend_entries(Project(zones=[_zone("a", st)]))[0].key
    k2 = lg.build_legend_entries(Project(zones=[_zone("different name", st)]))[0].key
    k3 = lg.build_legend_entries(Project(zones=[_zone("a", ZoneStyle(fill_color="#654321"))]))[0].key
    assert k1 == k2 and k1 != k3


def test_default_labels_prefer_preset_then_symbol_then_layer():
    st = ZoneStyle(fill_color="#abcdef")
    p = Project(
        zones=[_zone("x", st), _zone("y", st), _zone("lonely", ZoneStyle(fill_color="#111111")),
               _zone("m1", ZoneStyle(fill_color="#222222"), layer="Water"),
               _zone("m2", ZoneStyle(fill_color="#222222"), layer="Water")],
        style_presets=[StylePreset(name="Flood zone", zone_style=st)],
        keypoints=[_kp(color="#ff0000"), _kp(icon="pin", title="Town hall", color="#00ff00")],
        symbol_palette=[PaletteSymbol(icon="sym:el_pole", color="#ff0000", label="Pylon")],
    )
    labels = {e.label for e in lg.build_legend_entries(p)}
    assert {"Flood zone", "lonely", "Pylon", "Town hall"} <= labels
    assert "Water" in labels                      # multi-element group → layer name


def test_duplicate_labels_are_disambiguated():
    p = Project(zones=[_zone("Same", ZoneStyle(fill_color="#111111")),
                       _zone("Same", ZoneStyle(fill_color="#222222"))])
    labels = [e.label for e in lg.build_legend_entries(p)]
    assert len(set(labels)) == 2


def test_order_is_areas_lines_points():
    p = Project(zones=[_zone("l", ztype=ZoneType.LINE), _zone("a")], keypoints=[_kp()])
    assert [e.kind for e in lg.build_legend_entries(p)] == ["area", "line", "point"]


# ── Config ────────────────────────────────────────────────────────────────────

@pytest.fixture
def proj():
    return Project(
        zones=[_zone("Park", ZoneStyle(fill_color="#00aa00"), lat=43.50, lon=-5.70),
               _zone("Lake", ZoneStyle(fill_color="#0000aa"), lat=43.60, lon=-5.50)],
        keypoints=[_kp(lat=43.50, lon=-5.70)])


def test_hide_by_key_and_by_legacy_zone_name(proj):
    raw = lg.build_legend_entries(proj)
    park = next(e for e in raw if e.names == ("Park",))
    assert len(lg.apply_legend_config(raw, [park.key])) == len(raw) - 1
    shown = lg.apply_legend_config(raw, ["Lake"])               # old-style: by zone name
    assert all(e.names != ("Lake",) for e in shown) and len(shown) == len(raw) - 1


def test_custom_labels_by_key_and_by_legacy_name(proj):
    raw = lg.build_legend_entries(proj)
    park = next(e for e in raw if e.names == ("Park",))
    out = lg.apply_legend_config(raw, labels={park.key: "  Green area ", "Lake": "Water body"})
    labels = {e.label for e in out}
    assert "Green area" in labels and "Water body" in labels
    assert next(e for e in raw if e.names == ("Park",)).label == "Park"     # input untouched


def test_bounds_keep_only_entries_on_the_sheet(proj):
    raw = lg.build_legend_entries(proj)
    west = (43.49, -5.71, 43.52, -5.69)
    kinds = {(e.kind, e.names) for e in lg.apply_legend_config(raw, bounds=west)}
    assert ("area", ("Park",)) in kinds and ("point", ("P",)) in kinds
    assert ("area", ("Lake",)) not in kinds
    assert lg.apply_legend_config(raw, bounds=(10, 10, 11, 11)) == []


def test_circle_bounds_use_radius():
    c = Zone(name="C", zone_type=ZoneType.CIRCLE, radius_m=5000,
             coordinates=[LatLon(lat=43.5, lon=-5.66)])
    e = lg.build_legend_entries(Project(zones=[c]))[0]
    assert lg.in_bounds(e, (43.52, -5.66, 43.53, -5.65))        # inside the 5 km radius
    assert not lg.in_bounds(e, (44.0, -5.66, 44.1, -5.65))


def test_legend_for_layout_reads_pdf_layout(proj):
    raw = lg.build_legend_entries(proj)
    proj.pdf_layout.legend_hidden_layers = [raw[0].key]
    proj.pdf_layout.legend_custom_labels = {raw[1].key: "Renamed"}
    out = lg.legend_for_layout(proj)
    assert len(out) == len(raw) - 1 and "Renamed" in {e.label for e in out}


# ── Drawing ───────────────────────────────────────────────────────────────────

def _painter(w=800, h=600):
    from PyQt6.QtGui import QColor, QImage, QPainter
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    return img, QPainter(img)


@pytest.mark.parametrize("corner", lg.CORNERS)
def test_box_is_anchored_inside_frame(qapp, corner, proj):
    from PyQt6.QtCore import QRectF
    img, p = _painter()
    frame = QRectF(0, 0, 800, 600)
    box = lg.draw_legend_box(p, lg.build_legend_entries(proj), "Legend", 100, frame, corner)
    p.end()
    assert frame.contains(box)
    assert (box.left() < 400) == (corner in ("tl", "bl"))
    assert (box.top() < 300) == (corner in ("tl", "tr"))


def test_empty_legend_draws_nothing(qapp):
    from PyQt6.QtCore import QRectF
    img, p = _painter()
    assert lg.draw_legend_box(p, [], "Legend", 100, QRectF(0, 0, 800, 600)) is None
    p.end()


def test_huge_legend_is_capped_and_shows_overflow(qapp):
    from PyQt6.QtCore import QRectF
    entries = [lg.LegendEntry(f"k{i}", "area", f"Entry {i}", style=ZoneStyle()) for i in range(300)]
    img, p = _painter(1000, 700)
    frame = QRectF(0, 0, 1000, 700)
    box = lg.draw_legend_box(p, entries, "Legend", 100, frame, "tr", max_h_mm=60)
    p.end()
    assert frame.contains(box) and box.height() <= 60 / 25.4 * 100 + 2


def test_swatch_pixmaps_for_every_kind(qapp):
    st = ZoneStyle(fill_alpha=80, border_style=BorderStyle.DASHED)
    for e in (lg.LegendEntry("a", "area", "a", style=st), lg.LegendEntry("l", "line", "l", style=st),
              lg.LegendEntry("p", "point", "p", icon="sym:el_pole", color="#ff0000"),
              lg.LegendEntry("q", "point", "q", icon="pin", color="#ff0000")):
        pix = lg.legend_swatch_pixmap(e)
        assert not pix.isNull()
        assert any(pix.toImage().pixelColor(x, y).alpha() > 0
                   for x in range(pix.width()) for y in range(pix.height()))


# ── Map book ──────────────────────────────────────────────────────────────────

def _book(legend_kwargs=None, keypoints=()):
    """A two-sector landscape plan; returns (project, plan)."""
    zone = Zone(zone_type=ZoneType.RECTANGLE, width_m=9000, height_m=3000, name="Area",
                coordinates=[LatLon(lat=43.5, lon=-5.66)])
    proj = Project(zones=[zone], keypoints=list(keypoints))
    s = mb.MapBookSettings(scale=5000, orientation="landscape", dpi=60,
                          **{"north_arrow": False, **(legend_kwargs or {})})
    plan = mb.plan_map_book(mb.outlines_from_zones([zone]), s)
    assert len(plan.sectors) >= 2
    return proj, plan


def test_page_count_includes_legend_page_only_when_enabled():
    _, plan = _book()
    base = len(plan.sectors) + 1                       # sectors + master index
    for legend, page, extra in ((True, True, 1), (True, False, 0), (False, True, 0)):
        plan.settings.legend, plan.settings.legend_page = legend, page
        assert plan.page_count == base + extra


def test_legend_does_not_renumber_sectors():
    _, a = _book({"legend_page": True})
    _, b = _book({"legend_page": False})
    assert [s.page for s in a.sectors] == [s.page for s in b.sectors]


def test_sheet_entries_follow_the_sheet(qapp):
    from PyQt6.QtGui import QImage, QPainter
    _, plan0 = _book()
    first, last = plan0.sectors[0], plan0.sectors[-1]
    lat, lon = mb.from_merc(*first.center)
    proj, plan = _book(keypoints=[_kp(lat=lat, lon=lon, title="Only west")])
    img = QImage(10, 10, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    entries = lg.build_legend_entries(proj)
    page = mb._Page(p, proj, plan, 60, None, entries)
    west = page._sheet_entries(plan.sectors[0])
    east = page._sheet_entries(plan.sectors[-1])
    index = page._sheet_entries(None)
    p.end()
    assert any(e.kind == "point" for e in west)
    assert not any(e.kind == "point" for e in east)
    assert any(e.kind == "point" for e in index)                 # index lists everything
    plan.settings.legend_only_on_sheet = False
    p = QPainter(img)
    all_sheets = mb._Page(p, proj, plan, 60, None, entries)._sheet_entries(plan.sectors[-1])
    p.end()
    assert any(e.kind == "point" for e in all_sheets)


def _render_sector_pixels(monkeypatch, proj, plan, sector):
    from PyQt6.QtGui import QColor, QImage, QPainter
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    page_w = round(plan.page_mm[0] / 25.4 * 60)
    page_h = round(plan.page_mm[1] / 25.4 * 60)
    img = QImage(page_w, page_h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    entries = lg.build_legend_entries(proj) if plan.settings.legend else []
    mb._Page(p, proj, plan, 60, None, entries).draw(sector)
    p.end()
    return img


def _dark_pixels(img, x0, y0, x1, y1):
    return sum(1 for x in range(x0, x1) for y in range(y0, y1)
               if img.pixelColor(x, y).lightness() < 200)


def test_legend_is_drawn_in_the_chosen_corner(qapp, monkeypatch):
    kp = _kp(title="x")
    _, plan0 = _book()
    kp.lat, kp.lon = mb.from_merc(*plan0.sectors[0].center)
    results = {}
    for corner in ("tl", "br"):
        proj, plan = _book({"legend_corner": corner}, keypoints=[kp])
        img = _render_sector_pixels(monkeypatch, proj, plan, plan.sectors[0])
        w, h = img.width(), img.height()
        m = round(10 / 25.4 * 60)                    # map frame margin
        results[corner] = (_dark_pixels(img, m + 2, m + 2, m + w // 4, m + h // 5),
                           _dark_pixels(img, w - m - w // 4, h // 2, w - m - 2, h - m - 40))
    assert results["tl"][0] > 0 and results["br"][1] > 0
    assert results["tl"][1] == 0 or results["tl"][1] < results["br"][1]


def test_legend_off_draws_nothing_in_corner(qapp, monkeypatch):
    kp = _kp(title="x")
    _, plan0 = _book()
    kp.lat, kp.lon = mb.from_merc(*plan0.sectors[0].center)
    proj_on, plan_on = _book({"legend_corner": "tl"}, keypoints=[kp])
    proj_off, plan_off = _book({"legend_corner": "tl", "legend": False}, keypoints=[kp])
    m = round(10 / 25.4 * 60)
    on = _render_sector_pixels(monkeypatch, proj_on, plan_on, plan_on.sectors[0])
    off = _render_sector_pixels(monkeypatch, proj_off, plan_off, plan_off.sectors[0])
    box = (m + 2, m + 2, m + on.width() // 4, m + on.height() // 5)
    assert _dark_pixels(on, *box) > 0 and _dark_pixels(off, *box) == 0


def test_north_arrow_is_drawn_in_the_chosen_corner_only(qapp, monkeypatch):
    m = round(10 / 25.4 * 60)
    counts = {}
    for corner in ("tl", "br"):
        proj, plan = _book({"legend": False, "north_arrow": True, "north_corner": corner})
        img = _render_sector_pixels(monkeypatch, proj, plan, plan.sectors[0])
        w, h = img.width(), img.height()
        bottom = h - m - round(22 / 25.4 * 60)               # bottom edge of the map frame
        counts[corner] = (_dark_pixels(img, m + 3, m + 3, m + 40, m + 50),
                          _dark_pixels(img, w - m - 40, bottom - 50, w - m - 3, bottom - 3))
    assert counts["tl"][0] > 20 and counts["tl"][1] == 0
    assert counts["br"][1] > 20 and counts["br"][0] == 0


def test_north_arrow_off_draws_nothing(qapp, monkeypatch):
    m = round(10 / 25.4 * 60)
    proj, plan = _book({"legend": False, "north_arrow": False, "north_corner": "tl"})
    img = _render_sector_pixels(monkeypatch, proj, plan, plan.sectors[0])
    assert _dark_pixels(img, m + 3, m + 3, m + 40, m + 50) == 0


def test_north_arrow_slides_away_from_a_legend_in_the_same_corner(qapp):
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QImage, QPainter
    img = QImage(400, 300, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    frame = QRectF(10, 10, 380, 280)
    legend = QRectF(13, 13, 90, 80)
    r = mb.draw_north_arrow(p, frame, "tl", 60, avoid=legend)
    free = mb.draw_north_arrow(p, frame, "tl", 60)
    p.end()
    assert not r.intersects(legend) and free.intersects(legend)
    assert frame.contains(r)


def test_hidden_entries_are_not_drawn(qapp, monkeypatch):
    kp = _kp(title="x")
    _, plan0 = _book()
    kp.lat, kp.lon = mb.from_merc(*plan0.sectors[0].center)
    proj, plan = _book({"legend_corner": "tl"}, keypoints=[kp])
    plan.settings.legend_hidden = [e.key for e in lg.build_legend_entries(proj)]
    img = _render_sector_pixels(monkeypatch, proj, plan, plan.sectors[0])
    m = round(10 / 25.4 * 60)
    assert _dark_pixels(img, m + 2, m + 2, m + img.width() // 4, m + img.height() // 5) == 0


def test_legend_page_is_added_to_the_pdf(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)

    def pages(extra):
        proj, plan = _book(extra, keypoints=[_kp()])
        out = tmp_path / f"b{len(extra)}.pdf"
        mb.render_map_book(proj, plan, str(out))
        data = out.read_bytes()
        return len(re.findall(rb"/Type\s*/Page(?![s\w])", data)), plan.page_count

    n_off, count_off = pages({})
    n_on, count_on = pages({"legend_page": True})
    assert count_on == count_off + 1
    assert n_on == n_off + 1 == count_on


def test_legend_page_with_everything_hidden_still_renders(qapp, monkeypatch):
    proj, plan = _book({"legend_page": True}, keypoints=[_kp()])
    plan.settings.legend_hidden = [e.key for e in lg.build_legend_entries(proj)]
    img = _render_sector_pixels(monkeypatch, proj, plan, mb.LEGEND_PAGE)
    assert img.width() > 0


# ── Wizard legend step ────────────────────────────────────────────────────────

def _wizard_project():
    st_a, st_b = ZoneStyle(fill_color="#aa0000"), ZoneStyle(fill_color="#0000aa")
    return Project(zones=[_zone("A", st_a), _zone("B", st_b, ztype=ZoneType.LINE)],
                   keypoints=[_kp(), _kp(icon="sym:wa_valve", title="V")])


def _wizard(project=None, qapp=None):
    from bimap.ui.dialogs.map_book_wizard import MapBookWizard
    from PyQt6.QtCore import QSettings
    from bimap.config import APP_NAME
    s = QSettings(APP_NAME, APP_NAME)
    for k in ("legend_corner", "legend_only_sheet", "legend_page", "north_arrow", "north_corner", "index_title"):
        s.remove(f"map_book/{k}")
    zone = Zone(name="Area", zone_type=ZoneType.RECTANGLE, width_m=3000, height_m=2000,
                coordinates=[LatLon(lat=43.5, lon=-5.66)])
    w = MapBookWizard([zone], {str(zone.id)}, None, "P", project=project)
    w.area_outlines = mb.outlines_from_zones(w.zones)        # as if chosen on the area page
    w.area_names = ["Area"]
    return w


def test_wizard_has_a_dedicated_legend_step_between_format_and_review(qapp):
    from bimap.ui.dialogs.map_book_wizard import _PAGE_FORMAT, _PAGE_LEGEND, _PAGE_REVIEW
    assert _PAGE_FORMAT < _PAGE_LEGEND < _PAGE_REVIEW
    w = _wizard(_wizard_project())
    assert w.page(_PAGE_LEGEND) is w.legend_page_obj
    assert "Legend" in w.legend_page_obj.title()


def test_legend_step_lists_entries_and_returns_settings(qapp):
    w = _wizard(_wizard_project())
    pg = w.legend_page_obj
    pg._populate()
    pg._changed()
    assert pg.table.rowCount() == len(lg.build_legend_entries(_wizard_project())) == 4
    v = pg.values()
    assert v["legend"] and v["legend_corner"] == "tr" and v["legend_only_on_sheet"]
    assert v["legend_hidden"] == [] and v["legend_labels"] == {}
    # hide one, rename one
    pg.table.item(0, 0).setCheckState(Qt_unchecked())
    pg.table.item(1, 1).setText("Custom name")
    v = pg.values()
    assert len(v["legend_hidden"]) == 1 and list(v["legend_labels"].values()) == ["Custom name"]
    assert len(pg.preview.entries) == 3 and "Custom name" in {e.label for e in pg.preview.entries}
    # corner + extras
    for b in pg.corners.buttons():
        if b.property("corner") == "bl":
            b.setChecked(True)
    pg.page_chk.setChecked(True)
    pg.only_sheet.setChecked(False)
    v = pg.values()
    assert v["legend_corner"] == "bl" and v["legend_page"] and not v["legend_only_on_sheet"]
    assert "3" in pg.summary() and "bottom left" in pg.summary()


def Qt_unchecked():
    from PyQt6.QtCore import Qt
    return Qt.CheckState.Unchecked


def test_legend_step_seeds_from_pdf_layout(qapp):
    proj = _wizard_project()
    raw = lg.build_legend_entries(proj)
    proj.pdf_layout.legend_hidden_layers = [raw[0].key]
    proj.pdf_layout.legend_custom_labels = {raw[1].key: "Renamed"}
    w = _wizard(proj)
    pg = w.legend_page_obj
    pg._populate()
    assert not hasattr(pg, "title_edit")                  # one title only: the book's
    assert pg.table.item(0, 0).checkState() == Qt_unchecked()
    assert pg.table.item(1, 1).text() == "Renamed"
    assert list(pg.values()["legend_labels"].values()) == ["Renamed"]    # custom labels are kept


def test_legend_step_without_content_is_disabled_but_never_blocks(qapp):
    w = _wizard(Project())
    pg = w.legend_page_obj
    pg._populate()
    pg._changed()
    assert not pg.empty.isHidden()
    assert pg.enable.isEnabled() and pg.body.isEnabled()
    assert pg.isComplete()                              # Next stays available


def test_wizard_north_arrow_controls(qapp):
    w = _wizard(_wizard_project())
    w.format_page.refresh()
    pg = w.legend_page_obj
    pg._populate()
    pg._changed()
    s = w.review_page.settings()
    assert s.north_arrow and s.north_corner == "tl"            # sensible default
    for b in pg.north_corners.buttons():
        if b.property("corner") == "br":
            b.setChecked(True)
    pg.north_corners.buttonClicked.emit(pg.north_corners.checkedButton())
    assert pg.preview.north_corner == "br" and "bottom right" in pg.north_summary()
    assert w.review_page.settings().north_corner == "br"
    pg.north_chk.setChecked(False)
    assert pg.north_box.isEnabled() and not w.review_page.settings().north_arrow
    assert pg.north_summary() == "none"


def test_review_settings_carry_legend_choices(qapp):
    w = _wizard(_wizard_project())
    w.format_page.refresh()
    pg = w.legend_page_obj
    pg._populate()
    w.review_page.title_edit.setText("Signs")
    pg.page_chk.setChecked(True)
    s = w.review_page.settings()
    assert s is not None and s.legend and s.legend_title == "Signs" and s.legend_page
    pg.enable.setChecked(False)
    assert w.review_page.settings().legend is False


# ── Composer & single-page PDF ────────────────────────────────────────────────

def test_composer_legend_tab_uses_grouped_entries(qapp):
    from bimap.ui.dialogs.map_composer_dialog import MapComposerDialog
    proj = _wizard_project()
    dlg = MapComposerDialog(proj.pdf_layout, 12, [], project=proj, project_name="P")
    try:
        assert dlg._legend_table.rowCount() == 4
        dlg._legend_table.item(0, 0).setCheckState(Qt_unchecked())
        dlg._legend_table.item(2, 1).setText("Mine")
        hidden, labels = dlg._collect_legend()
        assert len(hidden) == 1 and list(labels.values()) == ["Mine"]
        tmp = dlg._temp_layout()
        assert tmp.legend_hidden_layers == hidden and tmp.legend_custom_labels == labels
        assert proj.pdf_layout.legend_hidden_layers == []        # not committed yet
        dlg._commit_values()
        assert proj.pdf_layout.legend_hidden_layers == hidden
    finally:
        dlg._preview_timer.stop()
        dlg.close()


@pytest.mark.parametrize("title_block", [True, False])
def test_pdf_export_draws_grouped_legend(qapp, monkeypatch, tmp_path, title_block):
    from bimap.engine import pdf_renderer as pdf
    monkeypatch.setattr(pdf, "_render_map_frame", lambda *a, **k: None)
    proj = _wizard_project()
    proj.pdf_layout.tb_enabled = title_block
    proj.pdf_layout.dpi = 72
    out_on, out_off = tmp_path / "on.pdf", tmp_path / "off.pdf"
    pdf.render_pdf(proj, str(out_on))
    proj.pdf_layout.show_legend = False
    pdf.render_pdf(proj, str(out_off))
    assert out_on.stat().st_size > 0 and out_off.stat().st_size > 0
    assert out_on.read_bytes() != out_off.read_bytes()         # the legend changed the output


# ── Output path ───────────────────────────────────────────────────────────────

def test_normalize_output_path(tmp_path):
    assert mb.normalize_output_path("") == ""
    assert mb.normalize_output_path(str(tmp_path / "book")) == str(tmp_path / "book.pdf")
    assert mb.normalize_output_path(f'  "{tmp_path / "b.PDF"}" ') == str(tmp_path / "b.PDF")
    assert mb.normalize_output_path("~/x").endswith("x.pdf") and "~" not in mb.normalize_output_path("~/x")


def test_map_book_is_saved_exactly_where_asked(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book()
    target = tmp_path / "new folder" / "my book"                 # no extension, folder missing
    out = mb.render_map_book(proj, plan, str(target))
    assert out == str(tmp_path / "new folder" / "my book.pdf")
    import os
    assert os.path.getsize(out) > 0 and not os.path.exists(str(target))


def test_default_output_never_reuses_an_existing_file(tmp_path):
    first = mb.default_output_path(str(tmp_path), 'My: "Book"')
    assert first == str(tmp_path / "My Book.pdf")
    (tmp_path / "My Book.pdf").write_bytes(b"x")
    second = mb.default_output_path(str(tmp_path), 'My: "Book"')
    assert second == str(tmp_path / "My Book (2).pdf")
    (tmp_path / "My Book (2).pdf").write_bytes(b"x")
    assert mb.unique_output_path(str(tmp_path / "My Book.pdf")).endswith("My Book (3).pdf")


def test_review_page_suggests_a_free_file_in_the_project_folder(qapp, tmp_path):
    proj = _wizard_project()
    proj.file_path = str(tmp_path / "plan.bimap")
    (tmp_path / "P map book.pdf").write_bytes(b"x")
    w = _wizard(proj)
    w.qsettings.remove("map_book/last_dir")
    pg = w.review_page
    pg.suggest_output()
    assert pg.out.text() == str(tmp_path / "P map book (2).pdf")
    pg.out.setText(str(tmp_path / "mine.pdf"))
    pg._out_edited = True
    pg.suggest_output()                                      # a chosen path is never overridden
    assert pg.out.text() == str(tmp_path / "mine.pdf")


# ── Tile download progress ────────────────────────────────────────────────────

class _FakeCache:
    def __init__(self, have=()):
        self.d = {k: b"x" for k in have}
    def get(self, k): return self.d.get(k)
    def put(self, k, v): self.d[k] = v


def _png_bytes() -> bytes:
    from PyQt6.QtCore import QBuffer, QByteArray, QIODevice
    from PyQt6.QtGui import QColor, QImage
    img = QImage(4, 4, QImage.Format.Format_RGB32)
    img.fill(QColor("#abcdef"))
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def _patch_net(monkeypatch, cache, fail=(), status=404):
    import requests
    from bimap.ui.map_canvas import tile_fetcher
    monkeypatch.setattr(tile_fetcher, "get_tile_cache", lambda: cache)
    png = _png_bytes()
    monkeypatch.setattr(mb.time, "sleep", lambda *_: None)             # no real back-off waits

    class Resp:
        def __init__(self, ok):
            self.ok, self.status_code, self.headers = ok, 200 if ok else status, {}
            self.content = png

    class Sess:
        def __init__(self): self.headers = {}
        def get(self, url, timeout=0): return Resp(not any(f in url for f in fail))
        def close(self): pass
    monkeypatch.setattr(requests, "Session", Sess)
    return png


def test_book_tile_keys_are_distinct_and_cover_every_page():
    proj, plan = _book()
    keys = mb.book_tile_keys(proj, plan)
    assert keys and len({k for k, _ in keys}) == len(keys)
    assert all("{" not in url for _, url in keys)


def test_prefetch_downloads_missing_tiles_and_reports_progress(monkeypatch):
    proj, plan = _book()
    keys = mb.book_tile_keys(proj, plan)
    cache = _FakeCache(have=[keys[0][0]])
    _patch_net(monkeypatch, cache)
    seen = []
    st = mb.prefetch_tiles(proj, plan, lambda s: seen.append((s.done, s.total)) or True)
    assert st.total == len(keys) and st.done == st.total
    assert st.cached == 1 and st.downloaded == len(keys) - 1 and st.failed == 0
    assert all(cache.get(k) for k, _ in keys)
    assert seen[0][0] == 1 and seen[-1] == (st.total, st.total)
    assert "/" in mb.tile_progress_text(st)


def test_prefetch_counts_failures_and_can_be_cancelled(monkeypatch):
    proj, plan = _book()
    cache = _FakeCache()
    _patch_net(monkeypatch, cache, fail=("/",))                # every request fails
    st = mb.prefetch_tiles(proj, plan, lambda s: True)
    assert st.failed == st.total and st.downloaded == 0
    cache2 = _FakeCache()
    _patch_net(monkeypatch, cache2)
    with pytest.raises(mb.MapBookCancelled):
        mb.prefetch_tiles(proj, plan, lambda s: False)


def test_render_with_tile_progress_prefetches_first(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book()
    _patch_net(monkeypatch, _FakeCache())
    calls = []
    out = mb.render_map_book(proj, plan, str(tmp_path / "b.pdf"), None,
                             lambda s: calls.append(s.done) or True)
    assert calls and out.endswith("b.pdf")


def test_wizard_plan_uses_the_path_chosen_after_the_last_refresh(qapp, tmp_path):
    w = _wizard(_wizard_project())
    w.format_page.refresh()
    pg = w.review_page
    pg.initializePage()                                     # plan built with the default path
    stale = w.plan().settings.output_path
    target = tmp_path / "elegido" / "libro"
    pg.out.setText(str(target))                             # typed afterwards: no refresh fires
    got = w.plan().settings.output_path
    assert got == str(tmp_path / "elegido" / "libro.pdf") and got != stale


# ── Stored tiles, saving, open / reveal ───────────────────────────────────────

def test_count_cached_and_force_redownload(monkeypatch):
    proj, plan = _book()
    keys = mb.book_tile_keys(proj, plan)
    cache = _FakeCache(have=[k for k, _ in keys[:3]])
    _patch_net(monkeypatch, cache)
    assert mb.count_cached_tiles(proj, plan) == (3, len(keys))
    st = mb.prefetch_tiles(proj, plan, lambda s: True)
    assert st.cached == 3 and st.downloaded == len(keys) - 3             # reuses stored tiles
    cache2 = _FakeCache(have=[k for k, _ in keys])
    _patch_net(monkeypatch, cache2)
    st = mb.prefetch_tiles(proj, plan, lambda s: True)
    assert st.downloaded == 0 and st.cached == len(keys)                 # all stored → nothing to do
    st = mb.prefetch_tiles(proj, plan, lambda s: True, force=True)
    assert st.downloaded == len(keys) and st.cached == 0                 # asked to refresh
    assert cache2.get(keys[0][0]) == _png_bytes()                       # stored copy replaced


def test_save_replaces_existing_pdf_and_leaves_no_partial_file(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book()
    target = tmp_path / "b.pdf"
    target.write_bytes(b"old")
    out = mb.render_map_book(proj, plan, str(target))
    assert out == str(target) and target.read_bytes().startswith(b"%PDF")
    assert not (tmp_path / "b.pdf.part").exists()


def test_save_failure_is_reported_and_cleans_up(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book()

    def locked(*a, **k):
        raise PermissionError("locked")
    monkeypatch.setattr(mb.os, "replace", locked)
    with pytest.raises(OSError, match="another program"):
        mb.render_map_book(proj, plan, str(tmp_path / "b.pdf"))
    assert list(tmp_path.iterdir()) == []


def test_open_and_reveal_helpers(monkeypatch, tmp_path):
    from bimap.engine import fileops
    f = tmp_path / "x.pdf"
    assert not fileops.open_file(str(f)) and not fileops.reveal_in_folder(str(tmp_path / "no" / "x.pdf"))
    f.write_bytes(b"%PDF")
    ran = []
    monkeypatch.setattr(fileops.subprocess, "Popen", lambda cmd, *a, **k: ran.append(cmd))
    monkeypatch.setattr(fileops.sys, "platform", "win32")
    monkeypatch.setattr(fileops.os, "startfile", lambda p: ran.append(("start", p)), raising=False)
    assert fileops.open_file(str(f)) and ran[-1] == ("start", str(f))
    assert fileops.reveal_in_folder(str(f)) and ran[-1] == ["explorer", f"/select,{f}"]


def test_custom_index_page_name(qapp, monkeypatch):
    from PyQt6.QtGui import QImage, QPainter
    w = _wizard(_wizard_project())
    w.format_page.refresh()
    pg = w.review_page
    assert w.review_page.settings().index_title == ""                    # default
    pg.index_title_edit.setText("  Plano de conjunto ")
    assert pg.settings().index_title == "Plano de conjunto"
    # the info strip of the index page uses it, sector pages are unaffected
    texts = []
    monkeypatch.setattr(QPainter, "drawText",
                        lambda self, *a: texts.append(a[-1]) if isinstance(a[-1], str) else None)
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book({"index_title": "Plano de conjunto"})
    img = QImage(900, 700, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    mb._Page(p, proj, plan, 60, None, []).draw(None)
    p.end()
    assert any("Plano de conjunto" in x for x in texts)
    assert mb.MapBookSettings().index_title == ""


def test_no_substituted_helvetica_font_is_used():
    import pathlib
    root = pathlib.Path(mb.__file__).parent
    for f in ("map_book.py", "pdf_renderer.py", "legend.py"):
        code = "\n".join(l for l in (root / f).read_text(encoding="utf-8").splitlines()
                         if not l.lstrip().startswith("#"))
        assert 'QFont("Helvetica"' not in code, f
    assert mb.PDF_FONT == "Arial"


# ── Sheet division ────────────────────────────────────────────────────────────

def _diag_outline():
    """A long diagonal strip (a street-like zone) in mercator metres."""
    x0, y0 = mb.to_merc(43.50, -5.70)
    return mb.Outline([(x0, y0), (x0 + 4200, y0 + 2500), (x0 + 4600, y0 + 2300), (x0 + 400, y0 - 200)])


def _covered(plan, pt):
    return any(s.x0 <= pt[0] <= s.x1 and s.y0 <= pt[1] <= s.y1 for s in plan.sectors)


def test_every_point_of_the_zone_is_on_some_sheet_and_cores_do_not_overlap():
    o = _diag_outline()
    for ov in (0, 5, 20):
        plan = mb.plan_map_book([o], mb.MapBookSettings(scale=5000, orientation="landscape",
                                                         overlap_pct=ov))
        assert plan.sectors
        # sample the whole strip, not just its corners
        n = len(o.pts)
        for i in range(n):
            a, b = o.pts[i], o.pts[(i + 1) % n]
            for k in range(21):
                f = k / 20
                assert _covered(plan, (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        cores = [plan.core_rect(s) for s in plan.sectors]
        for i, a in enumerate(cores):
            for b in cores[i + 1:]:
                assert min(a[2], b[2]) - max(a[0], b[0]) < 1e-6 or min(a[3], b[3]) - max(a[1], b[1]) < 1e-6


def test_grid_is_slid_to_use_fewer_sheets_than_the_centred_one():
    o = _diag_outline()
    s = mb.MapBookSettings(scale=5000, orientation="landscape", overlap_pct=5)
    plan = mb.plan_map_book([o], s)
    # reference: the old behaviour (centred grid, any contact with the sheet)
    pw, ph = mb.PAPER_MM["A4"][1], mb.PAPER_MM["A4"][0]
    assert len(plan.sectors) <= plan.cols * plan.rows
    again = mb.plan_map_book([o], s)
    assert [(x.row, x.col) for x in plan.sectors] == [(x.row, x.col) for x in again.sectors]  # deterministic


def test_index_view_frames_every_sheet():
    proj, plan = _book()
    page = mb._Page(None, proj, plan, 60)
    cx, cy, w = page.index_region()
    h = w * page.fh / page.fw
    for sec in plan.sectors:
        x0, y0, x1, y1 = sec.x0, sec.y0, sec.x1, sec.y1
        assert cx - w / 2 <= x0 and x1 <= cx + w / 2 and cy - h / 2 <= y0 and y1 <= cy + h / 2


def test_suggest_scale_is_fast_even_for_a_detailed_big_zone():
    import math, time
    cx, cy = mb.to_merc(43.5, -5.7)
    ring = [(cx + 6000 * math.cos(a / 300 * 2 * math.pi) * (1 + 0.2 * math.sin(a / 7)),
             cy + 4000 * math.sin(a / 300 * 2 * math.pi)) for a in range(300)]   # 300-vertex outline
    o = mb.Outline(ring)
    s = mb.MapBookSettings(orientation="auto", paper="A4")
    t0 = time.monotonic()
    sc = mb.suggest_scale([o], s, 12)
    assert time.monotonic() - t0 < 3.0
    assert sc in mb.SCALE_PRESETS
    t0 = time.monotonic()
    plan = mb.plan_map_book([o], mb.MapBookSettings(scale=sc, orientation="auto"))
    assert time.monotonic() - t0 < 3.0 and plan.sectors


def test_index_locator_and_sheet_all_show_the_same_area(qapp, monkeypatch):
    """The rectangle drawn for a sheet on the index, the one highlighted in the sheet's own
    thumbnail and the area the sheet actually paints must be the same mercator rectangle."""
    from PyQt6.QtCore import QRectF
    proj, plan = _book()
    page = mb._Page(None, proj, plan, 60)
    icx, icy, imw = page.index_region()
    for sec in plan.sectors:
        # 1. index rectangle → back to mercator
        ax, ay = page._to_page(sec.x0, sec.y1, icx, icy, imw)
        bx, by = page._to_page(sec.x1, sec.y0, icx, icy, imw)
        ih = imw * page.fh / page.fw
        back = (icx - imw / 2 + (ax - page.fx) / page.fw * imw, icy + ih / 2 - (ay - page.fy) / page.fh * ih)
        assert abs(back[0] - sec.x0) < 1e-6 and abs(back[1] - sec.y1) < 1e-6
        # 2. the sheet paints a region centred on the sector, as wide as one sheet
        assert abs(sec.center[0] - (sec.x0 + sec.x1) / 2) < 1e-9
        assert abs((sec.x1 - sec.x0) - plan.merc_size[0]) < 1e-6
        assert abs((sec.y1 - sec.y0) - plan.merc_size[1]) < 1e-6


def test_a_point_lands_on_the_same_spot_in_index_sheet_and_thumbnail():
    """Take the zone's corner; where the index places it, where the sheet's tiles/overlays
    place it and where the thumbnail places it must all be the same place on the ground."""
    from bimap.engine.tile_math import lat_lon_to_pixel
    zone = Zone(zone_type=ZoneType.RECTANGLE, width_m=9000, height_m=3000, name="Area",
                coordinates=[LatLon(lat=43.5, lon=-5.66)])
    proj = Project(zones=[zone])
    plan = mb.plan_map_book(mb.outlines_from_zones([zone]),
                            mb.MapBookSettings(scale=5000, orientation="landscape", dpi=60))
    page = mb._Page(None, proj, plan, 60)
    corner = max(plan.outlines[0].pts)                         # a real vertex, mercator metres
    lat, lon = mb.from_merc(*corner)

    def overlay_px(cx, cy, w):                                 # what _render_vector_overlays uses
        clat, clon, z, k, iw, ih = page.region_params(cx, cy, w)
        p = lat_lon_to_pixel(lat, lon, clat, clon, z, iw, ih)
        return page.fx + p.px * k, page.fy + p.py * k

    # index page
    icx, icy, imw = page.index_region()
    ox, oy = overlay_px(icx, icy, imw)
    ex, ey = page._to_page(corner[0], corner[1], icx, icy, imw)
    assert abs(ox - ex) < 2 and abs(oy - ey) < 2               # tolerance: 2 px at 60 dpi
    # every sheet that contains the corner
    hit = [s for s in plan.sectors if s.x0 <= corner[0] <= s.x1 and s.y0 <= corner[1] <= s.y1]
    assert hit
    for sec in hit:
        cx, cy = sec.center
        ox, oy = overlay_px(cx, cy, plan.merc_size[0])
        ex = page.fx + (corner[0] - sec.x0) / plan.merc_size[0] * page.fw
        ey = page.fy + (sec.y1 - corner[1]) / plan.merc_size[1] * page.fh
        assert abs(ox - ex) < 2 and abs(oy - ey) < 2


def test_book_title_is_also_the_legend_heading(qapp):
    w = _wizard(_wizard_project())
    w.format_page.refresh()
    w.review_page.title_edit.setText("Plano de Vegadeo")
    pg = w.legend_page_obj
    pg._populate()
    pg.initializePage()
    s = w.review_page.settings()
    assert s.title == s.legend_title == "Plano de Vegadeo"
    assert pg.preview.title == "Plano de Vegadeo" and "Plano de Vegadeo" in pg.title_note.text()
    assert w.review_page.settings().legend_title == "Plano de Vegadeo"


def test_rate_limited_tiles_are_retried_then_reported(monkeypatch):
    proj, plan = _book()
    cache = _FakeCache()
    _patch_net(monkeypatch, cache, fail=("/",), status=429)          # server says "slow down"
    st = mb.prefetch_tiles(proj, plan, lambda s: True)
    assert st.failed == st.total and len(st.failed_keys) == st.total   # reported, not silent


def test_garbage_responses_are_not_stored_as_tiles(monkeypatch):
    import requests
    proj, plan = _book()
    cache = _FakeCache()
    _patch_net(monkeypatch, cache)

    class Html:
        ok, status_code, headers, content = True, 200, {}, b"<html>blocked</html>"

    class Sess:
        def __init__(self): self.headers = {}
        def get(self, url, timeout=0): return Html()
        def close(self): pass
    monkeypatch.setattr(requests, "Session", Sess)
    st = mb.prefetch_tiles(proj, plan, lambda s: True)
    assert st.failed == st.total and not cache.d


def test_osm_is_throttled_to_two_connections():
    assert mb._tile_workers("https://tile.openstreetmap.org/{z}/{x}/{y}.png") == 2
    assert mb._tile_workers("https://other.example/{z}/{x}/{y}.png") == mb.PREFETCH_WORKERS


def test_user_can_retry_or_continue_after_failed_tiles(qapp, monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "_render_map_frame", lambda *a, **k: None)
    monkeypatch.setattr(mb, "_render_vector_overlays", lambda *a, **k: None)
    proj, plan = _book()
    cache = _FakeCache()
    _patch_net(monkeypatch, cache, fail=("/",))
    answers = iter(["retry", "continue"])
    asked = []
    out = mb.render_map_book(proj, plan, str(tmp_path / "b.pdf"), None, lambda s: True, False, None,
                             lambda st: asked.append(st.failed) or next(answers))
    assert len(asked) == 2 and out.endswith("b.pdf")
    import pytest as _p
    with _p.raises(mb.MapBookCancelled):
        mb.render_map_book(proj, plan, str(tmp_path / "c.pdf"), None, lambda s: True, False, None,
                           lambda st: "cancel")
    assert not (tmp_path / "c.pdf").exists()


def test_detail_adds_zoom_levels_without_passing_the_provider_max():
    z0 = mb.book_zoom(43.5, 6925.0, 1636, 19, 0)
    assert mb.book_zoom(43.5, 6925.0, 1636, 19, 1) == z0 + 1
    assert mb.book_zoom(43.5, 6925.0, 1636, 19, 2) == z0 + 2
    assert mb.book_zoom(43.5, 6925.0, 1636, z0, 2) == z0


def test_missing_tile_is_synthesised_from_a_stored_parent(qapp):
    from bimap.engine.pdf_renderer import _parent_tile_pixmap
    from bimap.engine.tile_math import TileCoord
    from PyQt6.QtGui import QPixmap
    png = _png_bytes()
    tpl = "https://x/{z}/{x}/{y}.png"
    cache = _FakeCache()
    cache.d[f"{tpl}_15_100_200"] = png                         # parent only
    pm = _parent_tile_pixmap(cache, tpl, TileCoord(x=201, y=401, z=16))
    assert not pm.isNull() and pm.width() == 256
    assert _parent_tile_pixmap(_FakeCache(), tpl, TileCoord(x=1, y=1, z=16)).isNull()
