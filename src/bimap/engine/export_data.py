"""On-demand data for exports (PDF page, map-book sheets).

Viewport-tracked WFS sources (``viewport_bbox=true``) only hold the rows of the
area last seen on screen.  When exporting, the area being drawn is usually a
different one, so :class:`ExportDataProvider` downloads exactly the rectangle
that each frame covers — and nothing more — and caches it, so a page that is
drawn twice (or neighbouring sheets that overlap) does not hit the service again.

Other sources keep using the rows already loaded in the canvas.
"""

from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from bimap.data.wfs_source import WfsSource
from bimap.engine.wms_image import bbox_3857, fetch_image_bytes, fit_size, is_image_source
from bimap.i18n import t
from bimap.models.data_source import DataSource, SourceType

_URN_4326 = "urn:ogc:def:crs:EPSG::4326"
# Larger than this (degrees) a frame is an overview, not a place to download parcels for.
MAX_FETCH_SPAN_DEG = 0.25
# Services answer small requests quickly and choke on big ones (Catastro), so a frame is
# fetched as cells of a fixed global grid: cheap requests, cache shared by neighbouring sheets.
CELL_DEG = 0.002           # ≈ 200 m
MAX_CELLS_PER_AXIS = 8     # coarser cells for big frames
# At export time the user wants the whole frame, not a screen's worth.
MIN_EXPORT_FEATURES = 2000

BBox = tuple[float, float, float, float]  # south, west, north, east


def is_viewport_source(ds: DataSource) -> bool:
    return (
        ds.enabled
        and ds.source_type == SourceType.WFS
        and ds.connection.get("viewport_bbox") == "true"
    )


def bbox_param(ds: DataSource, bbox: BBox) -> str:
    """Format *bbox* the way this service expects it."""
    s, w, n, e = bbox
    if ds.connection.get("bbox_axis") == "latlon":
        return f"{s:.6f},{w:.6f},{n:.6f},{e:.6f},{_URN_4326}"
    return f"{w:.6f},{s:.6f},{e:.6f},{n:.6f}"


def make_viewport_connector(ds: DataSource, bbox: BBox, max_features: int | None = None) -> WfsSource:
    c = ds.connection
    return WfsSource(
        url=c.get("url", ""),
        type_name=c.get("type_name", ""),
        max_features=max_features or int(c.get("max_features", 500) or 500),
        bbox=bbox_param(ds, bbox),
        cql_filter=c.get("cql_filter", ""),
        srsname=c.get("srsname", ""),
    )


def _grid_cells(bbox: BBox) -> list[BBox]:
    """Cells of the global grid that cover *bbox* (coarser grid for big frames)."""
    s, w, n, e = bbox
    span = max(n - s, e - w)
    step = CELL_DEG
    if span / step > MAX_CELLS_PER_AXIS:
        step = CELL_DEG * 2 ** math.ceil(math.log2(span / MAX_CELLS_PER_AXIS / CELL_DEG))
    i0, i1 = math.floor(s / step), math.floor(n / step)
    j0, j1 = math.floor(w / step), math.floor(e / step)
    return [
        (round(i * step, 6), round(j * step, 6), round((i + 1) * step, 6), round((j + 1) * step, 6))
        for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)
    ]


class ExportDataProvider:
    """Supplies ``data_layer_rows`` for any map rectangle being exported."""

    def __init__(
        self,
        sources: list[DataSource],
        base_rows: dict[str, list[dict]],
        pump: Callable[[], None] | None = None,
        data_layers: list | None = None,
    ) -> None:
        self._image_sources = {str(ds.id): ds for ds in sources if is_image_source(ds) and ds.enabled}
        self._data_layers = data_layers or []
        self._images: dict[tuple, Any] = {}
        self._sources = [ds for ds in sources if is_viewport_source(ds)]
        self._base = base_rows
        self._pump = pump
        self._cache: dict[tuple[str, BBox], list[dict]] = {}
        self._warned: set[str] = set()
        self.warnings: list[str] = []
        self.downloads = 0

    @property
    def has_area_sources(self) -> bool:
        return bool(self._sources)

    def rows_for(self, bbox: BBox) -> dict[str, list[dict]]:
        rows = dict(self._base)
        for ds in self._sources:
            rows[str(ds.id)] = self._rows_for_source(ds, bbox)
        return rows

    def images_for(self, bbox: BBox, px_w: float, px_h: float) -> list[tuple[float, Any]]:
        """``(opacity, QImage)`` for each active WMS image layer, drawn in layer order.

        One request per layer for the whole frame, at the output resolution (capped).
        """
        from PyQt6.QtGui import QImage

        out: list[tuple[float, Any]] = []
        size = fit_size(px_w, px_h)
        merc = bbox_3857(*bbox)
        for layer in self._data_layers:
            ds = self._image_sources.get(layer.source_id)
            if ds is None or not layer.visible:
                continue
            key = (layer.source_id, tuple(round(v, 1) for v in merc), size)
            if key not in self._images:
                try:
                    data = self._run(lambda ds=ds: fetch_image_bytes(dict(ds.connection), merc, *size, timeout=60))
                    img = QImage.fromData(data)
                    if img.isNull():
                        raise ValueError(t("The service did not return a valid picture."))
                    self.downloads += 1
                    self._images[key] = img
                except Exception as exc:  # noqa: BLE001 — export goes on without this layer
                    self._warn(f"{ds.name}: {exc}")
                    self._images[key] = None
            if self._images[key] is not None:
                out.append((getattr(layer, "opacity", 1.0), self._images[key]))
        return out

    # ── internals ────────────────────────────────────────────────────────────

    def _warn(self, msg: str) -> None:
        if msg not in self._warned:
            self._warned.add(msg)
            self.warnings.append(msg)

    def _rows_for_source(self, ds: DataSource, bbox: BBox) -> list[dict]:
        s, w, n, e = bbox
        if (n - s) > MAX_FETCH_SPAN_DEG or (e - w) > MAX_FETCH_SPAN_DEG:
            self._warn(
                f"{ds.name}: " + t("area too large to download — only zoomed-in sheets include this layer.")
            )
            return []
        cap = max(int(ds.connection.get("max_features", 500) or 500), MIN_EXPORT_FEATURES)
        rows: list[dict] = []
        seen: set[str] = set()
        for cell in _grid_cells(bbox):
            for row in self._cell_rows(ds, cell, cap):
                key = json.dumps(row, sort_keys=True, default=str)
                if key not in seen:        # a feature crossing cells is returned by each
                    seen.add(key)
                    rows.append(row)
        return rows

    def _cell_rows(self, ds: DataSource, cell: BBox, cap: int) -> list[dict]:
        key = (str(ds.id), cell)
        if key in self._cache:
            return self._cache[key]
        try:
            rows = self._download(make_viewport_connector(ds, cell, cap))
            if len(rows) >= cap:
                self._warn(f"{ds.name}: " + t("result limited to {n} features in some areas.").format(n=cap))
        except Exception as exc:  # noqa: BLE001 — keep exporting without this layer
            self._warn(f"{ds.name}: {exc}")
            rows = []
        self._cache[key] = rows
        return rows

    def _download(self, connector: WfsSource) -> list[dict[str, Any]]:
        self.downloads += 1
        return self._run(connector.fetch)

    def _run(self, fn: Callable[[], Any]) -> Any:
        """Run a blocking fetch off the UI thread, keeping the window responsive."""
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(fn)
            while not fut.done():
                if self._pump:
                    self._pump()
                time.sleep(0.02)
            return fut.result()
