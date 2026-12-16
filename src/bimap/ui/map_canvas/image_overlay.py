"""WMS image layers on the canvas: one request per view, drawn under the vectors.

While the user pans / zooms the previous picture stays on screen (re-projected),
and a new one is fetched in the background once the view settles.  The request
covers the view plus a margin, so small pans need no new download.
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QRectF, QRunnable, QThreadPool, pyqtSignal
from PyQt6.QtGui import QImage, QPainter

from bimap.engine.tile_math import lat_lon_to_pixel, pixel_to_lat_lon
from bimap.engine.wms_image import (
    BBox3857, bbox_3857, fetch_image_bytes, fit_size, from_3857, is_image_source,
)

_MARGIN = 0.2          # extra picture around the view, per side
_MAX_SIDE = 2400       # px — screen pictures never need more
View = tuple[float, float, int, int, int]   # centre lat, centre lon, zoom, width, height


class _Signals(QObject):
    done = pyqtSignal(str, int, object, object, object)   # source_id, gen, QImage, bbox, key
    failed = pyqtSignal(str, int, str, object)             # source_id, gen, message, key


class _Fetch(QRunnable):
    def __init__(self, sid: str, gen: int, conn: dict, bbox: BBox3857, size: tuple[int, int],
                 key: object, sig: _Signals) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._a = (sid, gen, conn, bbox, size, key)
        self._sig = sig

    def run(self) -> None:
        sid, gen, conn, bbox, size, key = self._a
        try:
            img = QImage.fromData(fetch_image_bytes(conn, bbox, *size))
            if img.isNull():
                raise ValueError("The service did not return a valid picture.")
            self._sig.done.emit(sid, gen, img, bbox, key)
        except Exception as exc:  # noqa: BLE001
            self._sig.failed.emit(sid, gen, str(exc), key)


def view_bbox(view: View) -> BBox3857:
    lat, lon, zoom, w, h = view
    lat_a, lon_a = pixel_to_lat_lon(0, 0, lat, lon, zoom, w, h)
    lat_b, lon_b = pixel_to_lat_lon(w, h, lat, lon, zoom, w, h)
    return bbox_3857(min(lat_a, lat_b), min(lon_a, lon_b), max(lat_a, lat_b), max(lon_a, lon_b))


class ImageOverlay(QObject):
    updated = pyqtSignal()
    error = pyqtSignal(str, str)           # source_id, message

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._entries: dict[str, tuple[QImage, BBox3857, int]] = {}
        self._gen: dict[str, int] = {}
        self._wanted: dict[str, object] = {}     # source_id → key of the latest request
        self._failed: dict[str, object] = {}
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(3)
        self._sig = _Signals(self)
        self._sig.done.connect(self._on_done)
        self._sig.failed.connect(self._on_failed)

    def clear(self) -> None:
        self._entries.clear()
        self._wanted.clear()
        self._failed.clear()
        for sid in self._gen:
            self._gen[sid] += 1            # drop anything still downloading
        self.updated.emit()

    # ── requesting ───────────────────────────────────────────────────────────

    def refresh(self, project, view: View) -> None:
        lat, lon, zoom, w, h = view
        if w <= 0 or h <= 0:
            return
        sources = {str(s.id): s for s in getattr(project, "data_sources", []) if is_image_source(s)}
        if not sources:
            return
        need = view_bbox(view)
        for layer in getattr(project, "data_layers", []):
            ds = sources.get(layer.source_id)
            if ds is None or not layer.visible or not ds.enabled:
                continue
            sid = layer.source_id
            entry = self._entries.get(sid)
            if entry and entry[2] == zoom and _covers(entry[1], need):
                continue
            mw, mh = (need[2] - need[0]) * _MARGIN, (need[3] - need[1]) * _MARGIN
            bbox = (need[0] - mw, need[1] - mh, need[2] + mw, need[3] + mh)
            key = (zoom, tuple(round(v, 1) for v in bbox), w, h)
            if self._wanted.get(sid) == key or self._failed.get(sid) == key:
                continue                    # already on its way / known to fail for this view
            self._wanted[sid] = key
            gen = self._gen.get(sid, 0) + 1
            self._gen[sid] = gen
            size = fit_size(w * (1 + 2 * _MARGIN), h * (1 + 2 * _MARGIN), _MAX_SIDE)
            self._pool.start(_Fetch(sid, gen, dict(ds.connection), bbox, size, key, self._sig))

    def _on_done(self, sid: str, gen: int, img: QImage, bbox: BBox3857, key: object) -> None:
        if self._gen.get(sid) != gen:
            return                          # superseded by a newer request
        self._failed.pop(sid, None)
        self._entries[sid] = (img, bbox, key[0])          # type: ignore[index]
        self.updated.emit()

    def _on_failed(self, sid: str, gen: int, msg: str, key: object) -> None:
        if self._gen.get(sid) != gen:
            return
        self._failed[sid] = key
        self._wanted.pop(sid, None)
        self.error.emit(sid, msg)

    # ── painting ─────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, project, view: View) -> None:
        if not self._entries:
            return
        lat, lon, zoom, w, h = view
        sources = {str(s.id) for s in getattr(project, "data_sources", []) if is_image_source(s)}
        for layer in getattr(project, "data_layers", []):
            entry = self._entries.get(layer.source_id)
            if entry is None or not layer.visible or layer.source_id not in sources:
                continue
            img, (x0, y0, x1, y1), _ = entry
            tl = lat_lon_to_pixel(*from_3857(x0, y1), lat, lon, zoom, w, h)
            br = lat_lon_to_pixel(*from_3857(x1, y0), lat, lon, zoom, w, h)
            painter.save()
            painter.setOpacity(getattr(layer, "opacity", 1.0))
            painter.drawImage(QRectF(tl.px, tl.py, br.px - tl.px, br.py - tl.py), img)
            painter.restore()


def _covers(have: BBox3857, need: BBox3857) -> bool:
    return have[0] <= need[0] and have[1] <= need[1] and have[2] >= need[2] and have[3] >= need[3]
