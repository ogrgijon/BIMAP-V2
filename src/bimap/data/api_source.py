"""REST API data source connector."""

from __future__ import annotations

import json
import re
from typing import Any

import requests

from bimap.config import HTTP_FETCH_TIMEOUT, HTTP_HEADERS
from bimap.data.base import DataSourceBase
from bimap.engine._utils import get_nested
from bimap.engine.utm import epsg_to_latlon


# "Lon: -5.68, Lat: 43.49" (Gijón open data) in either order
_LONLAT = re.compile(r"lon[a-z]*\s*[:=]\s*(-?\d+(?:\.\d+)?)\D+?lat[a-z]*\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.I)
_LATLON = re.compile(r"lat[a-z]*\s*[:=]\s*(-?\d+(?:\.\d+)?)\D+?lon[a-z]*\s*[:=]\s*(-?\d+(?:\.\d+)?)", re.I)


class _Blank(dict):
    """format_map helper: a missing or empty field prints as nothing."""

    def __missing__(self, key: str) -> str:
        return ""


def _point_of(row: dict[str, Any], lat_field: str, lon_field: str, location_field: str,
              utm_x_field: str = "", utm_y_field: str = "", utm_epsg: str = "25830") -> tuple[float, float] | None:
    """(lat, lon) of *row* from lat/lon fields, one text field or UTM fields, else None."""
    try:
        if utm_x_field and utm_y_field and row.get(utm_x_field) not in (None, "") and row.get(utm_y_field) not in (None, ""):
            return epsg_to_latlon(float(str(row[utm_x_field]).replace(",", ".")),
                                  float(str(row[utm_y_field]).replace(",", ".")), utm_epsg or 25830)
        if lat_field and lon_field and row.get(lat_field) not in (None, "") and row.get(lon_field) not in (None, ""):
            return float(str(row[lat_field]).replace(",", ".")), float(str(row[lon_field]).replace(",", "."))
        text = str(row.get(location_field) or "") if location_field else ""
        if m := _LONLAT.search(text):
            return float(m.group(2)), float(m.group(1))
        if m := _LATLON.search(text):
            return float(m.group(1)), float(m.group(2))
    except ValueError:
        pass
    return None


class ApiSource(DataSourceBase):
    """Fetches JSON from a REST endpoint and flattens a list of records."""

    def __init__(
        self,
        url: str,
        data_path: str = "",        # dot-path to the list within the JSON
        headers: dict[str, str] | None = None,
        auth_token: str = "",
        params: dict[str, str] | None = None,
        lat_field: str = "",         # optional: draw each record as a point on the map
        lon_field: str = "",
        location_field: str = "",    # optional: one text field such as "Lon: -5.6, Lat: 43.5"
        latest_by: str = "",         # optional: keep only the newest record per value of this field
        latest_order: str = "",      # comma list of fields that say which record is newest
        latest_require: str = "",    # ...among records where this field is not empty
        label_template: str = "",    # optional: text for the map label, e.g. "{tmp} °C"
        utm_x_field: str = "",       # optional: UTM easting / northing fields, converted to lat/lon
        utm_y_field: str = "",
        utm_epsg: str = "25830",     # UTM system of those fields (25830 = ETRS89 / UTM 30N)
        unique_by: str = "",         # optional: keep only the first record per value of this field
    ) -> None:
        self._utm_x_field = utm_x_field.strip()
        self._utm_y_field = utm_y_field.strip()
        self._utm_epsg = str(utm_epsg or "25830").strip()
        self._unique_by = unique_by.strip()
        self._latest_by = latest_by.strip()
        self._latest_order = [f.strip() for f in latest_order.split(",") if f.strip()]
        self._latest_require = latest_require.strip()
        self._label_template = label_template
        self._lat_field = lat_field.strip()
        self._lon_field = lon_field.strip()
        self._location_field = location_field.strip()
        self._extent: list[float] = []
        self._url = url
        self._data_path = data_path
        self._headers = {**HTTP_HEADERS, **(headers or {})}
        if auth_token:
            self._headers["Authorization"] = f"Bearer {auth_token}"
        self._params = params or {}
        self._columns: list[str] = []

    def connect(self) -> None:
        if not self._url.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")

    def fetch(self) -> list[dict[str, Any]]:
        try:
            resp = requests.get(self._url, headers=self._headers,
                                params=self._params, timeout=HTTP_FETCH_TIMEOUT)
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            raise ValueError(f"API request failed: {exc}") from exc

        if self._data_path:
            payload = get_nested(payload, self._data_path)

        if isinstance(payload, dict):
            payload = [payload]
        if not isinstance(payload, list):
            return []

        rows: list[dict[str, Any]] = []
        for item in payload:
            if isinstance(item, dict):
                rows.append(item)
        rows = self._latest_only(rows)
        rows = self._unique_only(rows)
        if rows:
            self._columns = list(rows[0].keys())
        self._add_geometry(rows)
        self._add_label(rows)
        return rows

    def _latest_only(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """One record per ``latest_by`` value: the newest one that has data (e.g. last reading per station)."""
        if not self._latest_by:
            return rows
        best: dict[Any, dict[str, Any]] = {}
        for row in rows:
            if self._latest_require and row.get(self._latest_require) in (None, ""):
                continue
            key = row.get(self._latest_by)
            order = tuple(str(row.get(f, "")).zfill(8) for f in self._latest_order)
            if key not in best or order > tuple(str(best[key].get(f, "")).zfill(8) for f in self._latest_order):
                best[key] = row
        return list(best.values())

    def _unique_only(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """First record of each ``unique_by`` value (e.g. a stop listed once per bus line)."""
        if not self._unique_by:
            return rows
        seen: set[Any] = set()
        out = []
        for row in rows:
            key = row.get(self._unique_by)
            if key not in seen:
                seen.add(key)
                out.append(row)
        return out

    def _add_label(self, rows: list[dict[str, Any]]) -> None:
        if not self._label_template:
            return
        for row in rows:
            try:
                row["_label"] = self._label_template.format_map(_Blank(row)).strip()
            except (ValueError, IndexError):
                row["_label"] = ""
        if rows and "_label" not in self._columns:
            self._columns.append("_label")

    def _add_geometry(self, rows: list[dict[str, Any]]) -> None:
        """Give records with coordinates the same keys GeoJSON rows have, so the map draws them."""
        if not (self._lat_field or self._location_field or self._utm_x_field):
            return
        lats: list[float] = []
        lons: list[float] = []
        for row in rows:
            pt = _point_of(row, self._lat_field, self._lon_field, self._location_field,
                           self._utm_x_field, self._utm_y_field, self._utm_epsg)
            if pt is None or not (-90 <= pt[0] <= 90 and -180 <= pt[1] <= 180):
                continue
            lat, lon = pt
            row["_geom_type"] = "Point"
            row["_coordinates"] = json.dumps([lon, lat])
            row["_lat"], row["_lon"] = str(round(lat, 7)), str(round(lon, 7))
            lats.append(lat)
            lons.append(lon)
        if lats:
            self._extent = [min(lats), min(lons), max(lats), max(lons)]
            for extra in ("_geom_type", "_coordinates", "_lat", "_lon"):
                if extra not in self._columns:
                    self._columns.append(extra)

    def get_extent(self) -> list[float] | None:
        return self._extent or None

    def get_columns(self) -> list[str]:
        return self._columns

    def disconnect(self) -> None:
        pass
