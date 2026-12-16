from __future__ import annotations

from bimap.engine.data_profile import (
    RAMPS, auto_color_rules, filter_rows, profile_rows, ramp_colors, summarize_geometry,
    visible_columns,
)

ROWS = [
    {"name": "A", "temp": "10,5", "when": "2024-01-01", "ok": "true", "_lat": "1", "_lon": "2"},
    {"name": "B", "temp": "20", "when": "2024-01-02", "ok": "false", "_lat": "1", "_lon": "3"},
    {"name": "C", "temp": "", "when": "2024-01-03", "ok": "true", "_geom_type": "Polygon",
     "_coordinates": "[[0,0]]"},
    {"name": "D", "temp": "40", "when": "2024-01-04", "ok": "true"},
]


def test_profile_kinds_and_stats():
    prof = {p.name: p for p in profile_rows(ROWS)}
    assert list(prof) == ["name", "temp", "when", "ok"]
    assert prof["temp"].kind == "number"
    assert prof["temp"].nulls == 1
    assert prof["temp"].minimum == 10.5 and prof["temp"].maximum == 40
    assert sum(prof["temp"].histogram) == 3
    assert prof["when"].kind == "date"
    assert prof["ok"].kind == "bool"
    assert prof["name"].kind == "text" and prof["name"].distinct == 4


def test_visible_columns_hides_internal():
    assert "_lat" not in visible_columns(ROWS)


def test_geometry_summary():
    geo = summarize_geometry(ROWS)
    assert (geo.points, geo.polygons, geo.no_geometry) == (2, 1, 1)
    assert geo.mappable == 3


def test_auto_color_rules_cover_range():
    rules = auto_color_rules(range(100), RAMPS["Heat"], 4, "equal")
    assert [r.threshold for r in rules] == sorted(r.threshold for r in rules)
    assert rules[0].threshold == 0 and len(rules) == 4
    assert rules[0].color != rules[-1].color


def test_auto_color_rules_collapses_equal_values():
    rules = auto_color_rules([5] * 20, RAMPS["Ocean"], 5)
    assert len(rules) == 1
    assert auto_color_rules(["x", ""], RAMPS["Ocean"]) == []


def test_ramp_colors_endpoints():
    cols = ramp_colors(["#000000", "#ffffff"], 3)
    assert cols == ["#000000", "#808080", "#ffffff"]


def test_filter_rows():
    assert filter_rows(ROWS, ["name"], "b") == [1]
    assert filter_rows(ROWS, ["name"], "") == [0, 1, 2, 3]


def test_layer_filters_and_categories():
    from bimap.engine.data_profile import auto_categories
    from bimap.models.data_layer import DataLayer, LayerFilter

    layer = DataLayer(filters=[LayerFilter(column="temp", op=">", value="15"),
                               LayerFilter(column="name", op="contains", value="a")])
    assert layer.accepts({"temp": "20,5", "name": "Alba"})
    assert not layer.accepts({"temp": "10", "name": "Alba"})
    assert not layer.accepts({"temp": "", "name": "Alba"})
    assert DataLayer().accepts({})
    assert LayerFilter(column="x", op="empty").matches({"x": " "})
    assert LayerFilter(column="x", op="≠", value="a").matches({"x": "b"})

    cats = auto_categories(["a", "b", "a", "", "c"])
    assert list(cats)[0] == "a" and len(set(cats.values())) == 3
    layer = DataLayer(icon_color="#000000", color_column="k", color_categories={"a": "#ff0000"})
    assert layer.color_for({"k": "a"}) == "#ff0000"
    assert layer.color_for({"k": "zz"}) == "#000000"
