"""Tests for project-type templates, the symbol library and the New Project wizard."""

from __future__ import annotations

import pytest

from bimap.data import symbol_library as sl
from bimap.engine.project_io import load_project, save_project
from bimap.engine import project_templates as pt
from bimap.models.keypoint import Keypoint


# ── Symbol library ────────────────────────────────────────────────────────────

def test_every_symbol_has_a_glyph_and_valid_category():
    for sym in sl.SYMBOLS.values():
        assert sym.glyph in sl._GLYPHS, sym.id
        assert sym.category in sl.CATEGORIES, sym.id
        assert sym.label_en and sym.label_es


def test_every_symbol_svg_is_valid(qapp):
    from PyQt6.QtCore import QByteArray
    from PyQt6.QtSvg import QSvgRenderer
    for sid in sl.SYMBOLS:
        assert QSvgRenderer(QByteArray(sl.symbol_svg(sid, "#336699"))).isValid(), sid


def test_symbol_value_roundtrip_and_pixmap(qapp):
    value = sl.symbol_value("el_pole")
    assert value == "sym:el_pole"
    assert sl.symbol_entry(value).id == "el_pole"
    assert sl.symbol_entry("pin") is None and sl.symbol_entry("sym:nope") is None
    pix = sl.symbol_pixmap("el_pole", "#FF0000", 32)
    assert not pix.isNull() and pix.toImage().pixelColor(16, 16).alpha() > 0


def test_unused_glyphs_do_not_pile_up():
    used = {s.glyph for s in sl.SYMBOLS.values()}
    assert used <= set(sl._GLYPHS)


# ── Templates ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("tpl", pt.TEMPLATES, ids=lambda t: t.id)
def test_template_is_internally_consistent(tpl):
    layer_keys = {l.key for l in tpl.layers}
    form_keys = {f.key for f in tpl.forms}
    for s in tpl.symbols:
        assert s.symbol in sl.SYMBOLS, s.symbol
        assert s.layer == "" or s.layer in layer_keys, (tpl.id, s.layer)
        assert s.form == "" or s.form in form_keys, (tpl.id, s.form)
    assert tpl.icon in sl.SYMBOLS
    assert len({l.key for l in tpl.layers}) == len(tpl.layers)


def test_ids_unique_and_requested_types_present():
    ids = [t.id for t in pt.TEMPLATES]
    assert len(ids) == len(set(ids))
    for needed in ("electric", "water", "sewer", "telecom", "lighting",
                   "maintenance", "mobility", "traffic"):
        assert needed in ids


@pytest.mark.parametrize("tpl", pt.TEMPLATES, ids=lambda t: t.id)
@pytest.mark.parametrize("lang", ["en", "es"])
def test_build_project_every_template(tpl, lang):
    p = pt.build_project(tpl.id, pt.TemplateOptions(language=lang))
    assert p.template_id == tpl.id
    assert len(p.symbol_palette) == len(tpl.symbols)
    layer_names = {l.name for l in p.layers}
    form_ids = {str(f.id) for f in p.form_designs}
    for entry in p.symbol_palette:
        assert entry.layer == "Default" or entry.layer in layer_names
        assert not entry.form_design_id or entry.form_design_id in form_ids
        assert sl.symbol_entry(entry.icon)
    assert len(p.style_presets) == len(tpl.styles)
    assert len(layer_names) == len(p.layers)  # no duplicate layer names


def test_language_selects_text():
    en = pt.build_project("electric", pt.TemplateOptions(language="en"))
    es = pt.build_project("electric", pt.TemplateOptions(language="es"))
    assert en.name == "Electric supply" and es.name == "Suministro eléctrico"
    assert "Transformer centres" in {l.name for l in en.layers}
    assert "Centros de transformación" in {l.name for l in es.layers}


def test_options_toggle_what_is_installed():
    p = pt.build_project("water", pt.TemplateOptions(
        name="  Red Norte ", lat=40.0, lon=-3.7, zoom=15,
        include_layers=False, include_symbols=False,
        include_styles=False, include_forms=False))
    assert p.name == "Red Norte"
    assert (p.map_state.center_lat, p.map_state.center_lon, p.map_state.zoom) == (40.0, -3.7, 15)
    assert [l.name for l in p.layers] == ["Default"]
    assert not p.symbol_palette and not p.style_presets and not p.form_designs


def test_symbols_without_layers_fall_back_to_default():
    p = pt.build_project("water", pt.TemplateOptions(include_layers=False, language="en"))
    assert p.symbol_palette and all(e.layer == "Default" for e in p.symbol_palette)


def test_layer_key_library_gets_form_field_labels():
    p = pt.build_project("lighting", pt.TemplateOptions(language="en"))
    pts = next(l for l in p.layers if l.name == "Light points")
    assert "Lamp type" in pts.key_library


def test_line_and_area_styles():
    p = pt.build_project("electric", pt.TemplateOptions(language="en"))
    hv = next(s for s in p.style_presets if s.name.startswith("HV line"))
    assert hv.zone_style.fill_alpha == 0 and hv.zone_style.border_width == 5
    area = next(s for s in p.style_presets if s.name == "Supply area")
    assert area.zone_style.fill_alpha > 0


def test_unknown_template_raises():
    with pytest.raises(KeyError):
        pt.build_project("nope")


def test_project_roundtrips_through_bimap_file(tmp_path):
    p = pt.build_project("traffic", pt.TemplateOptions(language="en"))
    p.keypoints.append(Keypoint(icon=sl.symbol_value("tf_light")))
    path = tmp_path / "t.bimap"
    save_project(p, path)
    q = load_project(path)
    assert q.template_id == "traffic"
    assert q.symbol_palette == p.symbol_palette
    assert q.keypoints[0].icon == "sym:tf_light"


def test_old_projects_without_new_fields_still_load():
    from bimap.models.project import Project
    q = Project.model_validate({"name": "old"})
    assert q.template_id == "" and q.symbol_palette == []


# ── Rendering & UI ────────────────────────────────────────────────────────────

def test_symbol_renders_into_painter(qapp):
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QColor, QImage, QPainter
    img = QImage(40, 40, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    assert sl.render_symbol(p, "sym:wa_valve", "#1976D2", QRectF(0, 0, 40, 40))
    assert not sl.render_symbol(p, "pin", "#1976D2", QRectF(0, 0, 40, 40))
    p.end()
    assert img.pixelColor(20, 20).alpha() > 0


def test_wizard_builds_selected_template(qapp):
    from PyQt6.QtCore import Qt
    from bimap.ui.dialogs.new_project_wizard import NewProjectWizard
    w = NewProjectWizard((40.4, -3.7, 12))
    lst = w._type_page._list
    row = next(i for i in range(lst.count())
               if lst.item(i).data(Qt.ItemDataRole.UserRole) == "traffic")
    lst.setCurrentRow(row)
    assert w.template_id == "traffic"
    w._details.initializePage()
    assert w._details.name_edit.text()
    assert w._details.zoom.value() == pt.get_template("traffic").zoom
    opts = w.options()
    assert (opts.lat, opts.lon) == (40.4, -3.7)
    p = pt.build_project(w.template_id, opts)
    assert p.template_id == "traffic" and p.symbol_palette
    w._review.initializePage()
    assert w._review._text.text()


def test_wizard_keeps_user_edited_name(qapp):
    from bimap.ui.dialogs.new_project_wizard import NewProjectWizard
    w = NewProjectWizard()
    w._details.name_edit.setText("Mi red")
    w._details.name_edit.textEdited.emit("Mi red")
    w._details.initializePage()
    assert w.options().name == "Mi red"


def test_symbol_picker_lists_palette_and_library(qapp):
    from bimap.ui.dialogs.symbol_picker_dialog import SymbolPickerDialog
    proj = pt.build_project("electric", pt.TemplateOptions(language="en"))
    d = SymbolPickerDialog(proj, "sym:el_pole")
    assert d._list.count() == len(proj.symbol_palette)
    assert d._list.currentItem() is not None
    d._filter.setCurrentIndex(d._filter.findData("__all__"))
    assert d._list.count() == len(sl.SYMBOLS)
    d._search.setText("pole")
    assert 0 < d._list.count() < len(sl.SYMBOLS)
