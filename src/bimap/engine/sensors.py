"""Sensor wizard logic: turn a SQL / REST source into live marker readings + history.

No Qt here. A "sensor source" is an ordinary :class:`DataSource` flagged with
``connection["sensor"] == "1"``; each marker is tied to one sensor through the
existing ``metadata_bindings`` (so refresh, undo and file format are unchanged).

History comes from one of three places (``connection["history_mode"]``):

* ``none``  - only the latest value is shown;
* ``local`` - every refresh appends a point to a small SQLite file in ``~/.bimap``
  (only grows while the app runs);
* ``query`` - the source itself keeps the history; it is read on demand with a
  parameterised SQL query (``:sensor``) or a REST URL containing ``{sensor}``.
"""

from __future__ import annotations

import sqlite3
import time
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from bimap.config import APP_DATA_DIR
from bimap.models.data_source import DataSource, RefreshMode, SourceType
from bimap.models.keypoint import Keypoint
from bimap.models.zone import MetadataKeyBinding

SENSOR_FLAG = "sensor"
HISTORY_MODES = ("none", "local", "query")
MAX_LOCAL_POINTS = 5000          # per sensor; oldest points are pruned
AGGREGATES = ("last", "first", "avg", "sum", "count")
TS_SUFFIX = " (time)"


# ── Specification produced by the wizard ──────────────────────────────────────

@dataclass
class SensorSpec:
    kind: str = "sql"                      # "sql" | "rest"
    name: str = "Sensors"
    # connection
    connection_string: str = ""            # sql
    query: str = ""                        # sql: latest reading(s)
    url: str = ""                          # rest
    data_path: str = ""                    # rest: dotted path to the list
    auth_token: str = ""                   # rest
    refresh_interval_sec: int = 60
    # columns of the "latest" rows
    id_col: str = ""
    value_col: str = ""
    ts_col: str = ""
    label: str = "Value"                   # metadata key shown on the marker
    unit: str = ""
    aggregate: str = "last"
    # history
    history_mode: str = "none"
    history_query: str = ""                # sql, uses :sensor (and optional :limit)
    history_url: str = ""                  # rest, uses {sensor}
    history_data_path: str = ""
    history_ts_col: str = ""
    history_value_col: str = ""

    def validate(self) -> str:
        """Return an error message, or "" when the spec is usable."""
        if self.kind not in ("sql", "rest"):
            return "Unknown source kind."
        if self.kind == "sql":
            if not self.connection_string.strip():
                return "A connection string is required."
            if not self.query.strip().upper().startswith("SELECT"):
                return "Only SELECT queries are allowed."
        elif not self.url.strip().startswith(("http://", "https://")):
            return "URL must start with http:// or https://"
        if not self.id_col or not self.value_col:
            return "Choose the sensor-id column and the value column."
        if self.aggregate not in AGGREGATES:
            return "Unknown aggregate."
        if self.history_mode not in HISTORY_MODES:
            return "Unknown history mode."
        if self.history_mode == "query":
            if not (self.history_value_col and self.history_ts_col):
                return "Choose the time and value columns of the history query."
            if self.kind == "sql":
                hq = self.history_query.strip()
                if not hq.upper().startswith("SELECT") or ":sensor" not in hq:
                    return "The history query must be a SELECT that uses :sensor."
            elif "{sensor}" not in self.history_url:
                return "The history URL must contain {sensor}."
        return ""


def build_data_source(spec: SensorSpec) -> DataSource:
    """The refreshing DataSource behind the sensors (latest readings)."""
    err = spec.validate()
    if err:
        raise ValueError(err)
    c: dict[str, str] = {
        SENSOR_FLAG: "1",
        "id_col": spec.id_col, "value_col": spec.value_col, "ts_col": spec.ts_col,
        "label": spec.label, "unit": spec.unit,
        "history_mode": spec.history_mode,
        "history_ts_col": spec.history_ts_col,
        "history_value_col": spec.history_value_col,
    }
    if spec.kind == "sql":
        c["connection_string"] = spec.connection_string   # moved to the keychain by the caller
        c["query"] = spec.query
        c["history_query"] = spec.history_query
        stype = SourceType.SQL
    else:
        c["url"] = spec.url
        c["data_path"] = spec.data_path
        c["history_url"] = spec.history_url
        c["history_data_path"] = spec.history_data_path
        if spec.auth_token:
            c["auth_token"] = spec.auth_token
        stype = SourceType.REST_API
    return DataSource(
        name=spec.name or "Sensors", source_type=stype, connection=c,
        refresh_mode=RefreshMode.INTERVAL,
        refresh_interval_sec=max(5, int(spec.refresh_interval_sec)),
    )


def is_sensor_source(ds: DataSource) -> bool:
    return ds.connection.get(SENSOR_FLAG) == "1"


def apply_sensors(spec: SensorSpec, source_id: str,
                  assignments: dict[str, str],
                  keypoints: list[Keypoint]) -> list[tuple[Keypoint, Keypoint]]:
    """Bind markers to sensors. ``assignments`` maps keypoint id → sensor id.

    Returns ``(old, new)`` pairs for the markers that changed so the caller can
    push one undo command each.
    """
    changes: list[tuple[Keypoint, Keypoint]] = []
    for kp in keypoints:
        sensor = assignments.get(str(kp.id), "").strip()
        if not sensor:
            continue
        new = deepcopy(kp)
        key = value_key(spec.label, spec.unit)
        new.metadata[key] = ""
        new.metadata_bindings[key] = MetadataKeyBinding(
            source_id=source_id, column=spec.value_col, match_field=spec.id_col,
            match_value=sensor, aggregate=spec.aggregate)
        if spec.ts_col:
            tkey = key + TS_SUFFIX
            new.metadata[tkey] = ""
            new.metadata_bindings[tkey] = MetadataKeyBinding(
                source_id=source_id, column=spec.ts_col, match_field=spec.id_col,
                match_value=sensor, aggregate="last")
        changes.append((kp, new))
    return changes


def value_key(label: str, unit: str) -> str:
    label = (label or "Value").strip()
    return f"{label} ({unit.strip()})" if unit.strip() else label


# ── Which sensors does a marker have? ─────────────────────────────────────────

@dataclass
class SensorRef:
    source: DataSource
    key: str            # metadata key holding the value
    sensor_id: str


def sensors_of(kp: Keypoint, sources: list[DataSource]) -> list[SensorRef]:
    by_id = {str(s.id): s for s in sources if is_sensor_source(s)}
    refs: list[SensorRef] = []
    for key, b in kp.metadata_bindings.items():
        ds = by_id.get(b.source_id)
        if ds is None or key.endswith(TS_SUFFIX):
            continue
        refs.append(SensorRef(ds, key, b.match_value))
    return refs


# ── Local history store ───────────────────────────────────────────────────────

def parse_timestamp(value: Any) -> float:
    """Best-effort epoch seconds from ISO text / epoch number / datetime; now if unknown."""
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    if isinstance(value, (int, float)):
        v = float(value)
        return v / 1000.0 if v > 1e11 else v          # milliseconds → seconds
    if isinstance(value, str) and value.strip():
        s = value.strip()
        try:
            return parse_timestamp(float(s))
        except ValueError:
            pass
        try:
            return parse_timestamp(datetime.fromisoformat(s.replace("Z", "+00:00")))
        except ValueError:
            pass
    return time.time()


def _to_float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if f == f and f not in (float("inf"), float("-inf")) else None


class SensorHistoryStore:
    """Tiny SQLite log of readings gathered while the app is open."""

    def __init__(self, path: Path | str | None = None) -> None:
        self._path = Path(path) if path else APP_DATA_DIR / "sensor_history.sqlite"

    def _connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self._path)
        con.execute("CREATE TABLE IF NOT EXISTS reading ("
                    "source TEXT, sensor TEXT, ts REAL, value REAL, "
                    "PRIMARY KEY (source, sensor, ts))")
        return con

    def add(self, source_id: str, sensor_id: str, ts: float, value: float) -> None:
        con = self._connect()
        try:
            with con:
                con.execute("INSERT OR REPLACE INTO reading VALUES (?,?,?,?)",
                            (source_id, sensor_id, ts, value))
                con.execute(
                    "DELETE FROM reading WHERE source=? AND sensor=? AND ts <= ("
                    "SELECT ts FROM reading WHERE source=? AND sensor=? "
                    "ORDER BY ts DESC LIMIT 1 OFFSET ?)",
                    (source_id, sensor_id, source_id, sensor_id, MAX_LOCAL_POINTS))
        finally:
            con.close()

    def series(self, source_id: str, sensor_id: str,
               since: float = 0.0) -> list[tuple[float, float]]:
        con = self._connect()
        try:
            cur = con.execute(
                "SELECT ts, value FROM reading WHERE source=? AND sensor=? AND ts>=? "
                "ORDER BY ts", (source_id, sensor_id, since))
            return [(float(t), float(v)) for t, v in cur.fetchall()]
        finally:
            con.close()

    def clear(self, source_id: str) -> None:
        con = self._connect()
        try:
            with con:
                con.execute("DELETE FROM reading WHERE source=?", (source_id,))
        finally:
            con.close()


def record_local_history(ds: DataSource, rows: list[dict], store: SensorHistoryStore,
                         sensor_ids: list[str]) -> int:
    """Append the newest reading of each sensor to the local log. Returns points stored."""
    c = ds.connection
    if c.get("history_mode") != "local":
        return 0
    id_col, val_col, ts_col = c.get("id_col", ""), c.get("value_col", ""), c.get("ts_col", "")
    stored = 0
    now = time.time()
    for sid in dict.fromkeys(sensor_ids):
        match = [r for r in rows if str(r.get(id_col, "")) == sid]
        if not match:
            continue
        row = match[-1]
        value = _to_float(row.get(val_col))
        if value is None:
            continue
        ts = parse_timestamp(row.get(ts_col)) if ts_col and row.get(ts_col) not in (None, "") else now
        store.add(str(ds.id), sid, ts, value)
        stored += 1
    return stored


# ── Reading history on demand ─────────────────────────────────────────────────

def fetch_history(ds: DataSource, sensor_id: str, since: float = 0.0,
                  store: SensorHistoryStore | None = None) -> list[tuple[float, float]]:
    """Time series ``[(epoch_seconds, value)]`` for one sensor, oldest first."""
    c = ds.connection
    mode = c.get("history_mode", "none")
    if mode == "local":
        return (store or SensorHistoryStore()).series(str(ds.id), sensor_id, since)
    if mode != "query":
        return []
    ts_col, val_col = c.get("history_ts_col", ""), c.get("history_value_col", "")
    if ds.source_type == SourceType.SQL:
        from bimap.data.sql_source import SqlSource
        from bimap.secrets import connection_secret
        conn_str = connection_secret(ds, "connection_string")
        query = c.get("history_query", "")
        if ":sensor" not in query:
            raise ValueError("The history query must use :sensor.")
        params: dict[str, Any] = {"sensor": sensor_id}
        if ":since" in query:
            params["since"] = datetime.fromtimestamp(since, timezone.utc).replace(tzinfo=None)
        src = SqlSource(conn_str, query, params)
        try:
            rows = src.fetch()
        finally:
            src.disconnect()
    else:
        from bimap.data.api_source import ApiSource
        from bimap.secrets import connection_secret
        url = c.get("history_url", "").replace("{sensor}", quote(sensor_id, safe=""))
        src = ApiSource(url, data_path=c.get("history_data_path", ""),
                        auth_token=connection_secret(ds, "auth_token"))
        src.connect()
        rows = src.fetch()
    return rows_to_series(rows, ts_col, val_col, since)


def rows_to_series(rows: list[dict], ts_col: str, value_col: str,
                   since: float = 0.0) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for r in rows:
        v = _to_float(r.get(value_col))
        if v is None or r.get(ts_col) in (None, ""):
            continue
        ts = parse_timestamp(r.get(ts_col))
        if ts >= since:
            points.append((ts, v))
    points.sort()
    return points


def summarize(series: list[tuple[float, float]]) -> dict[str, float]:
    """min / max / avg / last of a series (empty dict when there are no points)."""
    if not series:
        return {}
    vals = [v for _, v in series]
    return {"min": min(vals), "max": max(vals),
            "avg": sum(vals) / len(vals), "last": vals[-1], "n": float(len(vals))}


def probe_source(spec: SensorSpec, limit: int = 50) -> tuple[list[str], list[dict]]:
    """Fetch a few rows of the 'latest' query for the wizard (columns, rows)."""
    if spec.kind == "sql":
        from bimap.data.sql_source import SqlSource
        if not spec.query.strip().upper().startswith("SELECT"):
            raise ValueError("Only SELECT queries are allowed.")
        src = SqlSource(spec.connection_string, spec.query)
        try:
            src.connect()
            rows = src.fetch()
        finally:
            src.disconnect()
    else:
        from bimap.data.api_source import ApiSource
        src = ApiSource(spec.url, data_path=spec.data_path, auth_token=spec.auth_token)
        src.connect()
        rows = src.fetch()
    cols = list(rows[0].keys()) if rows else []
    return cols, rows[:limit]
