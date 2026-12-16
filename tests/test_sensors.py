"""Sensor wizard engine: spec validation, bindings, local log, parameterised history."""

from __future__ import annotations

import sqlite3
import time

import pytest

from bimap.engine import sensors as S
from bimap.models.data_source import SourceType
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project


def _spec(**kw) -> S.SensorSpec:
    base = dict(kind="sql", name="Plant", connection_string="sqlite://",
                query="SELECT sensor_id, value, ts FROM latest",
                id_col="sensor_id", value_col="value", ts_col="ts",
                label="Temperature", unit="°C")
    base.update(kw)
    return S.SensorSpec(**base)


def _kp(name: str) -> Keypoint:
    k = Keypoint(lat=1.0, lon=2.0)
    k.info_card.title = name
    return k


# ── spec / data source ────────────────────────────────────────────────────────

def test_validate_ok_and_errors():
    assert _spec().validate() == ""
    assert _spec(query="DELETE FROM x").validate()
    assert _spec(connection_string="").validate()
    assert _spec(value_col="").validate()
    assert _spec(kind="rest", url="ftp://x").validate()
    assert _spec(history_mode="query", history_ts_col="ts", history_value_col="value",
                 history_query="SELECT ts, value FROM h").validate()      # no :sensor
    assert _spec(history_mode="query", history_ts_col="ts", history_value_col="value",
                 history_query="SELECT ts, value FROM h WHERE s=:sensor").validate() == ""
    assert _spec(kind="rest", url="https://a/x", history_mode="query",
                 history_ts_col="t", history_value_col="v",
                 history_url="https://a/h").validate()                    # no {sensor}


def test_build_data_source_sql_and_rest():
    ds = S.build_data_source(_spec(refresh_interval_sec=1))
    assert ds.source_type == SourceType.SQL and S.is_sensor_source(ds)
    assert ds.refresh_interval_sec == 5                  # clamped
    assert ds.connection["value_col"] == "value"
    rest = S.build_data_source(_spec(kind="rest", url="https://a/x", data_path="d"))
    assert rest.source_type == SourceType.REST_API
    assert "connection_string" not in rest.connection
    with pytest.raises(ValueError):
        S.build_data_source(_spec(id_col=""))


# ── bindings ──────────────────────────────────────────────────────────────────

def test_apply_sensors_binds_only_assigned_markers():
    spec = _spec()
    ds = S.build_data_source(spec)
    a, b = _kp("S-1"), _kp("other")
    changes = S.apply_sensors(spec, str(ds.id), {str(a.id): "S-1"}, [a, b])
    assert len(changes) == 1
    old, new = changes[0]
    assert old is a and not old.metadata_bindings            # original untouched
    key = "Temperature (°C)"
    bind = new.metadata_bindings[key]
    assert (bind.match_field, bind.match_value, bind.column) == ("sensor_id", "S-1", "value")
    assert bind.source_id == str(ds.id)
    assert new.metadata_bindings[key + S.TS_SUFFIX].column == "ts"


def test_sensors_of_ignores_time_key_and_other_sources():
    spec = _spec()
    ds = S.build_data_source(spec)
    kp = _kp("S-1")
    _, new = S.apply_sensors(spec, str(ds.id), {str(kp.id): "S-1"}, [kp])[0]
    refs = S.sensors_of(new, [ds])
    assert [(r.key, r.sensor_id) for r in refs] == [("Temperature (°C)", "S-1")]
    assert S.sensors_of(new, []) == []


# ── local history ─────────────────────────────────────────────────────────────

def test_parse_timestamp_variants():
    assert S.parse_timestamp(1_700_000_000) == 1_700_000_000
    assert S.parse_timestamp(1_700_000_000_000) == 1_700_000_000        # ms
    assert S.parse_timestamp("2024-01-01T00:00:00Z") == 1_704_067_200
    assert abs(S.parse_timestamp("garbage") - time.time()) < 5


def test_local_history_records_and_prunes(tmp_path, monkeypatch):
    store = S.SensorHistoryStore(tmp_path / "h.sqlite")
    ds = S.build_data_source(_spec(history_mode="local"))
    rows = [{"sensor_id": "S-1", "value": "21.5", "ts": 1000},
            {"sensor_id": "S-2", "value": "x", "ts": 1000}]          # non-numeric skipped
    assert S.record_local_history(ds, rows, store, ["S-1", "S-1", "S-2"]) == 1
    S.record_local_history(ds, [{"sensor_id": "S-1", "value": 22, "ts": 2000}], store, ["S-1"])
    assert store.series(str(ds.id), "S-1") == [(1000.0, 21.5), (2000.0, 22.0)]
    assert store.series(str(ds.id), "S-1", since=1500) == [(2000.0, 22.0)]
    monkeypatch.setattr(S, "MAX_LOCAL_POINTS", 3)
    for i in range(10):
        store.add(str(ds.id), "S-9", float(i), float(i))
    kept = store.series(str(ds.id), "S-9")
    assert len(kept) <= 4 and kept[-1] == (9.0, 9.0)
    store.clear(str(ds.id))
    assert store.series(str(ds.id), "S-1") == []


def test_local_history_off_unless_mode_local(tmp_path):
    store = S.SensorHistoryStore(tmp_path / "h.sqlite")
    ds = S.build_data_source(_spec(history_mode="none"))
    assert S.record_local_history(ds, [{"sensor_id": "a", "value": 1}], store, ["a"]) == 0


# ── history from the source (bound SQL parameter) ─────────────────────────────

def test_fetch_history_sql_query_uses_bound_parameter(tmp_path):
    db = tmp_path / "iot.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE readings (sensor_id TEXT, ts REAL, value REAL)")
    con.executemany("INSERT INTO readings VALUES (?,?,?)",
                    [("S-1", 100, 1.0), ("S-1", 200, 2.0), ("S-2", 150, 9.0)])
    con.commit()
    con.close()
    spec = _spec(connection_string=f"sqlite:///{db.as_posix()}",
                 history_mode="query", history_ts_col="ts", history_value_col="value",
                 history_query="SELECT ts, value FROM readings WHERE sensor_id = :sensor")
    ds = S.build_data_source(spec)
    assert S.fetch_history(ds, "S-1") == [(100.0, 1.0), (200.0, 2.0)]
    assert S.fetch_history(ds, "S-1", since=150) == [(200.0, 2.0)]
    # an injection attempt is just an unknown id, never executed
    assert S.fetch_history(ds, "S-1'; DROP TABLE readings;--") == []
    assert S.fetch_history(ds, "S-2") == [(150.0, 9.0)]


def test_probe_source_returns_columns_and_rows(tmp_path):
    db = tmp_path / "p.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE latest (sensor_id TEXT, value REAL, ts TEXT)")
    con.execute("INSERT INTO latest VALUES ('S-1', 3.5, '2024-01-01T00:00:00Z')")
    con.commit()
    con.close()
    cols, rows = S.probe_source(_spec(connection_string=f"sqlite:///{db.as_posix()}"))
    assert cols == ["sensor_id", "value", "ts"] and rows[0]["value"] == 3.5
    with pytest.raises(ValueError):
        S.probe_source(_spec(query="DROP TABLE latest"))


def test_rows_to_series_and_summary():
    rows = [{"t": 3, "v": "5"}, {"t": 1, "v": 1}, {"t": 2, "v": None}, {"t": "", "v": 4}]
    series = S.rows_to_series(rows, "t", "v")
    assert series == [(1.0, 1.0), (3.0, 5.0)]
    s = S.summarize(series)
    assert (s["min"], s["max"], s["avg"], s["last"]) == (1.0, 5.0, 3.0, 5.0)
    assert S.summarize([]) == {}


# ── UI smoke ──────────────────────────────────────────────────────────────────

def test_wizard_pages_and_assignments(qapp):
    from bimap.ui.dialogs.sensor_wizard import SensorWizard
    kps = [_kp("S-1"), _kp("nope")]
    w = SensorWizard(kps)
    w.columns = ["sensor_id", "value", "ts"]
    w.rows = [{"sensor_id": "S-1", "value": 1, "ts": "2024-01-01"},
              {"sensor_id": "S-2", "value": 2, "ts": "2024-01-01"}]
    w.page_columns.initializePage()
    assert w.page_columns.id_col.currentText() == "sensor_id"
    assert w.page_columns.val_col.currentText() == "value"
    assert w.page_columns.ts_col.currentText() == "ts"
    w.page_markers.initializePage()
    assert w.assignments() == {str(kps[0].id): "S-1"}        # auto-matched by name
    w.page_source.conn.setText("sqlite://")
    w.page_source.query.setPlainText("SELECT 1")
    w.page_history.r_none.setChecked(True)
    spec = w.spec()
    assert spec.validate() == "" and spec.history_mode == "none"


def test_help_texts_exist_in_both_languages(qapp):
    from bimap import i18n
    from bimap.ui.dialogs.sensor_wizard import HELP_KEYS, SensorWizard
    keys = [*HELP_KEYS, "Sensor history window help"]
    for lang in ("en", "es"):
        i18n.set_language(lang)
        try:
            for k in keys:
                text = i18n.t(k)
                assert text != k and text.startswith("<h2>"), (lang, k)
        finally:
            i18n.set_language("en")
    w = SensorWizard([])
    assert w.testOption(w.WizardOption.HaveHelpButton)
    for step in range(4):                 # the help for every step resolves
        w.restart()
        assert i18n.t(HELP_KEYS[step]) != HELP_KEYS[step]


def test_history_dialog_builds(qapp):
    from bimap.ui.dialogs.sensor_history_dialog import SensorHistoryDialog
    spec = _spec(history_mode="none")
    ds = S.build_data_source(spec)
    kp = _kp("S-1")
    _, new = S.apply_sensors(spec, str(ds.id), {str(kp.id): "S-1"}, [kp])[0]
    dlg = SensorHistoryDialog("S-1", S.sensors_of(new, [ds]))
    assert dlg.chart.series == []
    dlg.chart.set_series([(1.0, 1.0), (2.0, 3.0)], "°C")
    dlg.chart.grab()                       # paint without error


def test_sensor_binding_roundtrip_in_project(tmp_path):
    from bimap.engine.project_io import load_project, save_project
    spec = _spec()
    ds = S.build_data_source(spec)
    p = Project(name="p")
    kp = _kp("S-1")
    p.keypoints.append(kp)
    p.data_sources.append(ds)
    _, new = S.apply_sensors(spec, str(ds.id), {str(kp.id): "S-1"}, [kp])[0]
    p.keypoints[0] = new
    path = tmp_path / "p.bimap"
    save_project(p, path)
    q = load_project(path)
    assert S.sensors_of(q.keypoints[0], q.data_sources)[0].sensor_id == "S-1"
