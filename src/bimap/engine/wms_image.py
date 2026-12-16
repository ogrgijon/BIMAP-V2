"""WMS image layers: one picture per map frame instead of downloading geometry.

This is how SIGPAC / Catastro viewers stay fast — the server draws the layer and
sends a PNG, and only a click asks for the attributes of *one* parcel.  Vector
(WFS) downloads of the same data are orders of magnitude slower.

A WMS image layer is a ``DataSource`` of type ``wms`` whose connection has
``mode = "image"``.  Connection keys::

    url, layers, version (1.3.0), format (image/png), styles
    identify   "" | "catastro" | "wms_json"      what a click on the map asks for
    info_layer layer queried by ``wms_json`` (default: ``layers``)
    info_format    answer format asked to ``wms_json`` (default: application/json)
    identify_scale "view": the click tolerance follows the zoom (point / line layers)

Images are requested in EPSG:3857 so they line up pixel-for-pixel with the tiles.
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from bimap.data.safe_xml import safe_fromstring
from typing import Any

import requests

from bimap.config import HTTP_HEADERS
from bimap.models.data_source import DataSource, SourceType

_R = 6378137.0
BBox3857 = tuple[float, float, float, float]
MAX_IMAGE_SIDE = 4096
_CATASTRO_COORD_URL = (
    "http://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/OVCCoordenadas.asmx/Consulta_RCCOOR"
)


# ── geometry ─────────────────────────────────────────────────────────────────

def to_3857(lat: float, lon: float) -> tuple[float, float]:
    lat = max(min(lat, 85.05112878), -85.05112878)
    x = math.radians(lon) * _R
    y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * _R
    return x, y


def from_3857(x: float, y: float) -> tuple[float, float]:
    lon = math.degrees(x / _R)
    lat = math.degrees(2 * math.atan(math.exp(y / _R)) - math.pi / 2)
    return lat, lon


def bbox_3857(south: float, west: float, north: float, east: float) -> BBox3857:
    x0, y0 = to_3857(south, west)
    x1, y1 = to_3857(north, east)
    return (x0, y0, x1, y1)


def fit_size(w: float, h: float, max_side: int = MAX_IMAGE_SIDE) -> tuple[int, int]:
    """Pixel size for a frame, never above *max_side* on the long side."""
    k = min(1.0, max_side / max(w, h, 1.0))
    return max(1, round(w * k)), max(1, round(h * k))


# ── sources ──────────────────────────────────────────────────────────────────

def is_image_source(ds: DataSource) -> bool:
    return ds.source_type == SourceType.WMS and ds.connection.get("mode") == "image"


def _crs_key(version: str) -> str:
    return "CRS" if tuple(int(p) for p in version.split(".")[:2] if p.isdigit()) >= (1, 3) else "SRS"


def getmap_params(conn: dict[str, str], bbox: BBox3857, w: int, h: int) -> dict[str, Any]:
    version = conn.get("version") or "1.3.0"
    return {
        "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": version,
        "LAYERS": conn.get("layers", ""), "STYLES": conn.get("styles", ""),
        _crs_key(version): "EPSG:3857",
        "BBOX": ",".join(f"{v:.3f}" for v in bbox),
        "WIDTH": w, "HEIGHT": h,
        "FORMAT": conn.get("format") or "image/png", "TRANSPARENT": "TRUE",
    }


def _service_error(resp: requests.Response) -> str:
    text = resp.text[:600]
    try:
        root = safe_fromstring(resp.text)
        for el in root.iter():
            if el.tag.split("}")[-1] == "ServiceException" and (el.text or "").strip():
                return el.text.strip()[:200]
    except ET.ParseError:
        pass
    return text.strip()[:200] or f"HTTP {resp.status_code}"


def fetch_image_bytes(conn: dict[str, str], bbox: BBox3857, w: int, h: int, timeout: float = 25) -> bytes:
    """Download the picture for *bbox*; raises ``ValueError`` with the service's reason."""
    url = (conn.get("url") or "").split("?")[0]
    if not url or not conn.get("layers"):
        raise ValueError("WMS image layer needs a URL and at least one layer.")
    try:
        resp = requests.get(url, params=getmap_params(conn, bbox, w, h),
                            headers=HTTP_HEADERS, timeout=timeout)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ValueError(f"WMS request failed: {exc}") from exc
    if not resp.headers.get("Content-Type", "").startswith("image/"):
        raise ValueError(_service_error(resp))
    return resp.content


# ── identify (what is under the click?) ──────────────────────────────────────

def identify(conn: dict[str, str], lat: float, lon: float, timeout: float = 20) -> list[tuple[str, str]]:
    """Attributes of the feature at (lat, lon) as ``(label, value)`` pairs."""
    kind = conn.get("identify", "")
    if kind == "catastro":
        return _identify_catastro(lat, lon, timeout)
    if kind == "wms_json":
        return _identify_wms_json(conn, lat, lon, timeout)
    return []


def _identify_catastro(lat: float, lon: float, timeout: float) -> list[tuple[str, str]]:
    try:
        resp = requests.get(_CATASTRO_COORD_URL, headers=HTTP_HEADERS, timeout=timeout,
                            params={"SRS": "EPSG:4326", "Coordenada_X": f"{lon:.7f}",
                                    "Coordenada_Y": f"{lat:.7f}"})
        resp.raise_for_status()
        root = safe_fromstring(resp.content)
    except (requests.RequestException, ET.ParseError) as exc:
        raise ValueError(f"Catastro query failed: {exc}") from exc

    def text(tag: str) -> str:
        for el in root.iter():
            if el.tag.split("}")[-1] == tag and el.text:
                return el.text.strip()
        return ""

    if text("cuerr") not in ("", "0"):
        raise ValueError(text("des") or "No parcel at this point.")
    pc1, pc2 = text("pc1"), text("pc2")
    if not (pc1 and pc2):
        raise ValueError("No parcel at this point.")
    rows = [("Cadastral reference", pc1 + pc2), ("Address", text("ldt"))]
    rows.append(("Sede Electrónica del Catastro",
                 "https://www1.sedecatastro.gob.es/CYCBienInmueble/OVCListaBienes.aspx"
                 f"?rc1={pc1}&rc2={pc2}"))
    return [r for r in rows if r[1]]


def _identify_wms_json(conn: dict[str, str], lat: float, lon: float, timeout: float) -> list[tuple[str, str]]:
    x, y = to_3857(lat, lon)
    # Default: ± 25 m window, 101 × 101 px → click at 50,50.  With ``identify_half``
    # (set from the map scale) a 21 px window makes small symbols easy to hit.
    scaled = bool(conn.get("identify_half"))
    half = float(conn.get("identify_half") or 25.0)
    size = 21 if scaled else 101
    layer = conn.get("info_layer") or conn.get("layers", "")
    version = conn.get("version") or "1.3.0"
    params = {
        "SERVICE": "WMS", "REQUEST": "GetFeatureInfo", "VERSION": version,
        "LAYERS": layer, "QUERY_LAYERS": layer, "STYLES": "",
        _crs_key(version): "EPSG:3857",
        "BBOX": f"{x - half:.3f},{y - half:.3f},{x + half:.3f},{y + half:.3f}",
        "WIDTH": size, "HEIGHT": size,
        "INFO_FORMAT": conn.get("info_format") or "application/json",
        "FORMAT": "image/png", "FEATURE_COUNT": 1,
        ("I" if _crs_key(version) == "CRS" else "X"): size // 2,
        ("J" if _crs_key(version) == "CRS" else "Y"): size // 2,
    }
    try:
        resp = requests.get((conn.get("url") or "").split("?")[0], params=params,
                            headers=HTTP_HEADERS, timeout=timeout)
        resp.raise_for_status()
        data = json.loads(resp.text)
    except (requests.RequestException, ValueError) as exc:
        raise ValueError(f"Query failed: {exc}") from exc
    feats = data.get("features") or []
    if not feats:
        raise ValueError("No feature at this point.")
    rows: list[tuple[str, str]] = []
    for key, val in (feats[0].get("properties") or {}).items():
        if isinstance(val, list):
            val = ", ".join(str(v) for v in val if str(v).strip())
        if val is None or str(val).strip() in ("", "Null"):
            continue
        if str(key).lower().startswith(("objectid", "shape", "st_area", "st_length")):
            continue                               # server bookkeeping, not information
        rows.append((str(key), str(val)))
    return rows
