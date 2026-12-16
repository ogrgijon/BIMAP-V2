"""
PDF renderer — generates a PDF from a Project using Qt's QPdfWriter (no ReportLab).

The render pipeline:
1.  Create a QPdfWriter targeted at the output file.
2.  Set page size and resolution.
3.  Open a QPainter on the writer.
4.  Draw tiles to the map frame region.
5.  Draw zones / keypoints / annotations as vector graphics.
6.  Add title block, legend, keynote table.
7.  End the painter (saves the PDF automatically).
"""

from __future__ import annotations

import math
import os
from datetime import date
from pathlib import Path
from typing import Any

from bimap.config import TILE_PROVIDERS, TILE_SIZE
from bimap.engine.tile_math import lat_lon_to_pixel, meters_per_pixel, visible_tiles
from bimap.models.pdf_layout import LayoutItemType, PageOrientation, PDFLayout
from bimap.models.project import Project
from bimap.i18n import t


from bimap.config import PDF_PAGE_SIZES_MM as _PAGE_SIZE_MM


def render_pdf(project: Project, output_path: str, extras: dict | None = None) -> None:
    """Main entry: render project to output_path (.pdf) using QPdfWriter."""
    if os.name != "nt" and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PyQt6.QtCore import QMarginsF, QSizeF
    from PyQt6.QtGui import QPainter, QPageLayout, QPageSize, QPdfWriter

    layout = project.pdf_layout
    w_mm, h_mm = _PAGE_SIZE_MM.get(layout.page_size, _PAGE_SIZE_MM["A4"])
    if layout.orientation == PageOrientation.LANDSCAPE:
        w_mm, h_mm = h_mm, w_mm

    dpi = layout.dpi
    writer = QPdfWriter(output_path)
    writer.setTitle(project.name)
    writer.setResolution(dpi)
    writer.setPageLayout(QPageLayout(
        QPageSize(QSizeF(w_mm, h_mm), QPageSize.Unit.Millimeter),
        QPageLayout.Orientation.Portrait,
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    ))

    pw = int(w_mm / 25.4 * dpi)
    ph = int(h_mm / 25.4 * dpi)

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    _render_page(painter, project, pw, ph, dpi, extras)
    painter.end()


def _render_page(
    painter: Any, project: Project, pw: int, ph: int, dpi: int,
    extras: dict | None = None,
) -> None:
    """Render all page content onto an already-open QPainter (PDF writer or printer)."""
    layout = project.pdf_layout
    margin = int(layout.margin / 72.0 * dpi)
    tb_h = _tb_height_px(pw, margin, dpi, layout.tb_enabled)

    frame = _find_item(layout, LayoutItemType.MAP_FRAME)
    if frame:
        pt_to_px = dpi / 72.0
        fx = int(frame.rect.x * pt_to_px)
        fy = int(frame.rect.y * pt_to_px)
        fw = int(frame.rect.width * pt_to_px)
        fh = int(frame.rect.height * pt_to_px)
        center_lat = frame.map_center_lat or project.map_state.center_lat
        center_lon = frame.map_center_lon or project.map_state.center_lon
        zoom = frame.map_zoom or project.map_state.zoom
    else:
        fx, fy = margin, margin
        fw = pw - 2 * margin
        fh = ph - 2 * margin - tb_h
        center_lat = project.map_state.center_lat
        center_lon = project.map_state.center_lon
        zoom = project.map_state.zoom

    if layout.capture_zoom is not None:
        zoom = layout.capture_zoom

    _render_map_frame(painter, project, fx, fy, fw, fh, center_lat, center_lon, zoom)
    # Same painter as the on-screen map and the map book: every *visible* layer
    # (zones, markers, annotations, live layers, data layers) is exported.
    _render_canvas_overlays(painter, project, fx, fy, fw, fh, center_lat, center_lon,
                            zoom, 1.0, dpi, extras)
    _render_title_block(painter, project, pw, ph, margin, dpi)
    if not layout.tb_enabled and layout.show_legend:
        _render_floating_legend(painter, project, pw, ph, margin, dpi)
    _render_info_box(painter, project, pw, ph, margin, dpi)
    _render_keynote_table(painter, project, pw, ph, margin, dpi)


# ── Map frame ─────────────────────────────────────────────────────────────────

def _render_map_frame(
    painter: Any,
    project: Project,
    fx: int, fy: int, fw: int, fh: int,
    center_lat: float, center_lon: float, zoom: int,
    on_tile: Any = None,
) -> None:
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QColor, QPixmap
    import requests
    from bimap.config import HTTP_HEADERS
    from bimap.ui.map_canvas.tile_fetcher import get_tile_cache

    url_template = TILE_PROVIDERS.get(project.map_state.tile_provider, TILE_PROVIDERS["osm_standard"])["url"]
    cache = get_tile_cache()

    tiles = visible_tiles(center_lat, center_lon, zoom, fw, fh)
    for tile_coord, px, py in tiles:
        if on_tile:
            on_tile()   # lets callers keep the UI alive / cancel (may raise)
        key = f"{url_template}_{tile_coord.z}_{tile_coord.x}_{tile_coord.y}"
        data = cache.get(key)
        if not data:
            url = (url_template
                   .replace("{z}", str(tile_coord.z))
                   .replace("{x}", str(tile_coord.x))
                   .replace("{y}", str(tile_coord.y)))
            try:
                resp = requests.get(url, headers=HTTP_HEADERS, timeout=8)
                if resp.ok:
                    data = resp.content
                    cache.put(key, data)
            except Exception:
                continue
        pm = QPixmap()
        if data:
            pm.loadFromData(data)
        if pm.isNull():
            pm = _parent_tile_pixmap(cache, url_template, tile_coord)   # blurry beats blank
        if not pm.isNull():
            painter.drawPixmap(fx + px, fy + py, pm)


def _parent_tile_pixmap(cache: Any, url_template: str, tile: Any):
    """A missing tile synthesised from a stored lower-zoom parent (up to 4 levels up)."""
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QPixmap
    from bimap.config import TILE_SIZE
    for diff in range(1, 5):
        pz = tile.z - diff
        if pz < 0:
            break
        data = cache.get(f"{url_template}_{pz}_{tile.x >> diff}_{tile.y >> diff}")
        if not data:
            continue
        parent = QPixmap()
        if not parent.loadFromData(data) or parent.isNull():
            continue
        scale = 2 ** diff
        src = max(TILE_SIZE // scale, 1)
        crop = parent.copy((tile.x & (scale - 1)) * src, (tile.y & (scale - 1)) * src, src, src)
        return crop.scaled(TILE_SIZE, TILE_SIZE, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    return QPixmap()


# ── Vector overlays ───────────────────────────────────────────────────────────

def _render_vector_overlays(
    painter: Any,
    project: Project,
    fx: int, fy: int, fw: int, fh: int,
    center_lat: float, center_lon: float, zoom: int,
    dpi: int,
) -> None:
    from PyQt6.QtCore import QPointF, QRectF
    from PyQt6.QtGui import QBrush, QColor, QFont, QPainterPath, QPen

    def ll_to_pt(lat: float, lon: float) -> tuple[float, float]:
        p = lat_lon_to_pixel(lat, lon, center_lat, center_lon, zoom, fw, fh)
        return float(fx + p.px), float(fy + p.py)

    painter.save()

    for zone in project.zones:
        if not project.is_shown(zone) or not zone.coordinates:
            continue
        s = zone.style
        fill = QColor(s.fill_color)
        fill.setAlpha(s.fill_alpha)
        border = QColor(s.border_color)
        pen_width = max(1, int(s.border_width * dpi / 96))

        painter.setPen(QPen(border, pen_width))
        painter.setBrush(QBrush(fill))

        if zone.zone_type.value == "circle" and zone.coordinates:
            c = zone.coordinates[0]
            cx, cy = ll_to_pt(c.lat, c.lon)
            mpp = meters_per_pixel(c.lat, zoom)
            radius_px = (zone.radius_m / mpp) if mpp > 0 else 10
            painter.drawEllipse(QPointF(cx, cy), radius_px, radius_px)
        else:
            pts = [ll_to_pt(c.lat, c.lon) for c in zone.coordinates]
            if len(pts) >= 2:
                path = QPainterPath()
                path.moveTo(*pts[0])
                for pt in pts[1:]:
                    path.lineTo(*pt)
                path.closeSubpath()
                painter.drawPath(path)

        # Zone label
        if zone.label and zone.label.text:
            lats = [c.lat for c in zone.coordinates]
            lons = [c.lon for c in zone.coordinates]
            clat = sum(lats) / len(lats)
            clon = sum(lons) / len(lons)
            lx, ly = ll_to_pt(clat, clon)
            ls = zone.label.style
            font = QFont("Arial", ls.font_size)
            font.setBold(ls.bold)
            font.setItalic(ls.italic)
            painter.setFont(font)
            painter.setPen(QPen(QColor(ls.color)))
            painter.drawText(QPointF(lx, ly), zone.label.text)

    for kp in project.keypoints:
        if not project.is_shown(kp):
            continue
        kx, ky = ll_to_pt(kp.lat, kp.lon)
        r = kp.icon_size * 0.4 * dpi / 96
        color = QColor(kp.icon_color)
        painter.setPen(QPen(color))
        painter.setBrush(QBrush(color))
        from PyQt6.QtCore import QPointF, QRectF
        from bimap.data.symbol_library import render_symbol
        if not render_symbol(painter, kp.icon, kp.icon_color,
                             QRectF(kx - r * 1.4, ky - r * 1.4, r * 2.8, r * 2.8)):
            painter.drawEllipse(QPointF(kx, ky), r, r)
        if kp.keynote_number is not None:
            # Same look as on the map: white-ringed disc so the number reads
            # on any symbol.
            painter.setPen(QPen(QColor("#FFFFFF"), max(0.5, r * 0.1)))
            painter.setBrush(QBrush(color.darker(130)))
            painter.drawEllipse(QPointF(kx, ky), r, r)
            painter.setPen(QPen(QColor("#FFFFFF")))
            f = QFont("Arial", max(6, int(r * 1.2)))
            f.setBold(True)
            painter.setFont(f)
            painter.drawText(
                QRectF(kx - r, ky - r, 2 * r, 2 * r),
                0x84,   # AlignCenter
                str(kp.keynote_number),
            )
        if kp.info_card.title:
            painter.setPen(QPen(QColor("#222222")))
            painter.setFont(QFont("Arial", 8))
            painter.drawText(QPointF(kx, ky + r + 10), kp.info_card.title)

    painter.restore()


def _render_canvas_overlays(
    painter: Any,
    project: Project,
    fx: float, fy: float, fw: float, fh: float,
    center_lat: float, center_lon: float, zoom: int,
    k: float = 1.0,
    dpi: int = 96,
    extras: dict | None = None,
) -> None:
    """Paint the project exactly as the on-screen map does (same ``OverlayRenderer``).

    The frame (``fx, fy, fw, fh``) is in page pixels.  ``zoom`` is the tile zoom the
    background was drawn at and ``k`` the page-pixels-per-tile-pixel factor, so the
    geometry lines up with the tiles.  Symbols, line widths and labels keep the size
    they have on screen at ``dpi``/96 (as on a 96-dpi monitor), nothing is simplified:
    zone styles and patterns, line zones, markers and symbols, annotations
    (dimensions, callouts, text boxes), data layers and live layers all appear.

    ``extras`` may carry ``data_layer_rows`` and ``live_positions`` (runtime data that
    is not stored in the project file).
    """
    import math
    from PyQt6.QtCore import QRectF
    from bimap.ui.map_canvas.overlay_renderer import OverlayRenderer

    extras = extras or {}
    s = max(dpi, 1) / 96.0                       # screen pixel → page pixel
    zoom_eff = zoom + math.log2(max(k, 1e-9) / s)    # virtual zoom whose pixels are page px / s
    rows = extras.get("data_layer_rows") or {}
    provider = extras.get("data_provider")
    images: list = []
    if provider is not None:
        # download only what this frame covers: parcel rows for area-limited sources and
        # ONE picture per WMS image layer (the efficient way to get Catastro / SIGPAC)
        from bimap.engine.tile_math import pixel_to_lat_lon
        w_s, h_s = int(fw / s), int(fh / s)
        lat_a, lon_a = pixel_to_lat_lon(0, 0, center_lat, center_lon, zoom_eff, w_s, h_s)
        lat_b, lon_b = pixel_to_lat_lon(w_s, h_s, center_lat, center_lon, zoom_eff, w_s, h_s)
        frame = (min(lat_a, lat_b), min(lon_a, lon_b), max(lat_a, lat_b), max(lon_a, lon_b))
        rows = provider.rows_for(frame)
        images = provider.images_for(frame, fw, fh)
    painter.save()
    painter.setClipRect(QRectF(fx, fy, fw, fh))
    painter.translate(fx, fy)
    painter.scale(s, s)
    for opacity, img in images:                        # image layers: above the map, below vectors
        painter.setOpacity(opacity)
        painter.drawImage(QRectF(0, 0, fw / s, fh / s), img)
    painter.setOpacity(1.0)
    OverlayRenderer().render(
        painter, project, center_lat, center_lon, zoom_eff, fw / s, fh / s,
        show_scale_bar=False, show_north_arrow=False,
        live_layers=getattr(project, "live_layers", []),
        live_positions=extras.get("live_positions") or {},
        data_layers=getattr(project, "data_layers", []),
        data_layer_rows=rows,
    )
    painter.restore()


# ── Architectural title block (combines project title + legend + metadata) ───
#
# Layout (landscape A4 example, full page width between margins):
#
#  ┌────────────────────────────────────────────────────────────────────────┐
#  │ ║ PROJECT NAME (large)        │ DESCRIPTION       │ Legend swatches   │
#  │ ║                             │                   │ ● Zone A          │
#  │ ╠═════════════════════════════╪═══════════════════╪═══════════════════╡
#  │ ║ Scale: 1:NTS  Sheet: 1/1   │ Drawn: …  Rev: A  │ ● Zone B          │
#  └────────────────────────────────────────────────────────────────────────┘
#
# Column widths (relative):  title 35% | meta 30% | legend 35%

def _tb_height_px(pw: int, margin: int, dpi: int, enabled: bool) -> int:
    """Title block height in device pixels, scaled to the printable page width.

    Height = 7.5 % of printable width in points, clamped to [50, 80] pt.
    A4-landscape at 300 dpi → ~58 pt (≈ 20 mm).
    A3-landscape at 300 dpi → 80 pt (≈ 28 mm, upper clamp).
    Portrait pages → 50 pt minimum (≈ 17.5 mm).
    Returns 0 when *enabled* is False (no title block drawn).
    """
    if not enabled:
        return 0
    strip_w_pt = (pw - 2 * margin) * 72.0 / dpi
    tb_pt = max(50.0, min(80.0, strip_w_pt * 0.075))
    return int(tb_pt / 72.0 * dpi)


def _render_title_block(
    painter: Any, project: Project, pw: int, ph: int, margin: int, dpi: int
) -> None:
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QBrush, QColor, QFont, QPen

    layout = project.pdf_layout
    if not layout.tb_enabled:
        return
    tb_h = _tb_height_px(pw, margin, dpi, True)
    strip_w = pw - 2 * margin
    x0 = margin
    y0 = ph - margin - tb_h

    # Column widths
    col_title  = int(strip_w * 0.32)
    col_legend = int(strip_w * 0.36)
    col_meta   = strip_w - col_title - col_legend

    x_title  = x0
    x_meta   = x0 + col_title
    x_legend = x0 + col_title + col_meta

    row2_h = int(tb_h * 0.38)    # bottom row height
    row1_h = tb_h - row2_h       # top row height

    p1 = int(4 / 72.0 * dpi)     # inner cell padding
    lw = max(1, int(0.6 / 72.0 * dpi))   # line weight

    # ── Background ────────────────────────────────────────────────────────── #
    painter.save()
    painter.setPen(QPen(Qt.PenStyle.NoPen))
    painter.setBrush(QBrush(QColor("#FFFFFF")))
    painter.drawRect(QRectF(x0, y0, strip_w, tb_h))

    # ── Outer border (heavy) ─────────────────────────────────────────────── #
    heavy = QPen(QColor("#111111"), lw * 2)
    painter.setPen(heavy)
    painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
    painter.drawRect(QRectF(x0, y0, strip_w, tb_h))

    # ── Internal vertical dividers ───────────────────────────────────────── #
    thin = QPen(QColor("#333333"), lw)
    painter.setPen(thin)
    # title | meta
    painter.drawLine(QRectF(x_meta, y0, 0, tb_h).topLeft(),
                     QRectF(x_meta, y0, 0, tb_h).bottomLeft())
    # meta | legend
    painter.drawLine(QRectF(x_legend, y0, 0, tb_h).topLeft(),
                     QRectF(x_legend, y0, 0, tb_h).bottomLeft())

    # ── Horizontal divider (top row / bottom row) ────────────────────────── #
    # Only in title and meta columns; legend uses all its height for swatches
    y_mid = y0 + row1_h
    # title col
    painter.drawLine(
        QRectF(x_title, y_mid, col_title, 0).topLeft(),
        QRectF(x_title, y_mid, col_title, 0).topRight(),
    )
    # meta col
    painter.drawLine(
        QRectF(x_meta, y_mid, col_meta, 0).topLeft(),
        QRectF(x_meta, y_mid, col_meta, 0).topRight(),
    )

    painter.restore()

    # ── Top-left cell: project name (large) ──────────────────────────────── #
    painter.save()
    # Dark accent band on the far left edge
    painter.setPen(QPen(Qt.PenStyle.NoPen))
    painter.setBrush(QBrush(QColor("#1E3A5F")))
    accent_w = max(6, int(8 / 72.0 * dpi))
    painter.drawRect(QRectF(x_title, y0, accent_w, tb_h))
    painter.restore()

    painter.save()
    name_font = QFont("Arial", 11)
    name_font.setBold(True)
    name_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
    painter.setFont(name_font)
    painter.setPen(QPen(QColor("#111111")))
    painter.drawText(
        QRectF(x_title + accent_w + p1, y0 + p1,
               col_title - accent_w - p1 * 2, row1_h - p1 * 2),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        layout.tb_project_name or project.name,
    )
    painter.restore()

    # ── Bottom-left cell: scale + sheet ──────────────────────────────────── #
    painter.save()
    small_font = QFont("Arial", 7)
    painter.setFont(small_font)
    painter.setPen(QPen(QColor("#444444")))
    painter.drawText(
        QRectF(x_title + accent_w + p1, y_mid + p1,
               col_title - accent_w - p1 * 2, row2_h - p1 * 2),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        f"Scale: {layout.tb_scale}    Sheet: {layout.tb_sheet}",
    )
    painter.restore()

    # ── Top-middle cell: description ─────────────────────────────────────── #
    painter.save()
    _label_cell(painter, x_meta + p1, y0 + p1, col_meta - p1 * 2, row1_h - p1 * 2,
                "DESCRIPTION", layout.tb_description or project.name, dpi)
    painter.restore()

    # ── Bottom-middle cell: drawn / checked / date / revision ────────────── #
    painter.save()
    meta_w4 = (col_meta - lw * 3) // 4
    _mini_cell(painter, x_meta,              y_mid, meta_w4, row2_h, "Drawn",   layout.tb_drawn_by,   dpi)
    _mini_cell(painter, x_meta + meta_w4,    y_mid, meta_w4, row2_h, "Checked", layout.tb_checked_by, dpi)
    _mini_cell(painter, x_meta + meta_w4*2,  y_mid, meta_w4, row2_h, "Date",    layout.info_box_date or date.today().isoformat(), dpi)
    _mini_cell(painter, x_meta + meta_w4*3,  y_mid, meta_w4, row2_h, "Rev",     layout.tb_revision,   dpi)
    painter.restore()

    # ── Right column: legend header + grouped entries (shared legend engine) ── #
    if layout.show_legend:
        from bimap.engine.legend import draw_entries, legend_for_layout
        entries = legend_for_layout(project)
        painter.save()
        # legend column header (dark band)
        painter.setPen(QPen(Qt.PenStyle.NoPen))
        painter.setBrush(QBrush(QColor("#1E3A5F")))
        hdr_h = max(int(10 / 72.0 * dpi), int(tb_h * 0.22))
        painter.drawRect(QRectF(x_legend, y0, col_legend, hdr_h))
        painter.restore()

        painter.save()
        hdr_font = QFont("Arial", 7)
        hdr_font.setBold(True)
        hdr_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.0)
        painter.setFont(hdr_font)
        painter.setPen(QPen(QColor("#FFFFFF")))
        painter.drawText(
            QRectF(x_legend + p1, y0 + 1, col_legend - p1 * 2, hdr_h - 2),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            (layout.legend_title or "LEGEND").upper(),
        )
        painter.restore()
        body = QRectF(x_legend + p1, y0 + hdr_h + p1,
                      col_legend - p1 * 2, tb_h - hdr_h - p1 * 2)
        draw_entries(painter, entries, body, dpi, font_mm=2.0)


def _label_cell(
    painter: Any, x: float, y: float, w: float, h: float,
    caption: str, value: str, dpi: int
) -> None:
    """Draw a labelled cell: small grey caption on top, larger value below."""
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QColor, QFont, QPen

    cap_h = max(int(8 / 72.0 * dpi), int(h * 0.32))
    cap_font = QFont("Arial", 6)
    val_font = QFont("Arial", 8)

    painter.setFont(cap_font)
    painter.setPen(QPen(QColor("#888888")))
    painter.drawText(
        QRectF(x, y, w, cap_h),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        caption.upper(),
    )
    painter.setFont(val_font)
    painter.setPen(QPen(QColor("#111111")))
    painter.drawText(
        QRectF(x, y + cap_h, w, h - cap_h),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        value,
    )


def _mini_cell(
    painter: Any, x: float, y: float, w: float, h: float,
    caption: str, value: str, dpi: int
) -> None:
    """A compact cell with a hairline left border, caption label, and value."""
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QColor, QFont, QPen

    lw = max(1, int(0.5 / 72.0 * dpi))
    painter.setPen(QPen(QColor("#AAAAAA"), lw))
    painter.drawLine(QRectF(x, y, 0, h).topLeft(), QRectF(x, y, 0, h).bottomLeft())

    p = max(int(2 / 72.0 * dpi), 2)
    cap_h = max(int(7 / 72.0 * dpi), int(h * 0.35))
    cap_font = QFont("Arial", 5)
    val_font = QFont("Arial", 7)

    painter.setFont(cap_font)
    painter.setPen(QPen(QColor("#888888")))
    painter.drawText(
        QRectF(x + p, y + p, w - p * 2, cap_h),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        caption.upper(),
    )
    painter.setFont(val_font)
    painter.setPen(QPen(QColor("#111111")))
    painter.drawText(
        QRectF(x + p, y + p + cap_h, w - p * 2, h - p * 2 - cap_h),
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
        value,
    )


# ── Info box ──────────────────────────────────────────────────────────────────

def _render_info_box(
    painter: Any, project: Project, pw: int, ph: int, margin: int, dpi: int
) -> None:
    layout = project.pdf_layout
    if not layout.show_info_box:
        return
    lines: list[str] = []
    if layout.info_box_text:
        lines.extend(layout.info_box_text.splitlines())
    if layout.info_box_author:
        lines.append(f"Author: {layout.info_box_author}")
    if layout.info_box_date:
        lines.append(f"Date: {layout.info_box_date}")
    if not lines:
        return
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QBrush, QColor, QFont, QPen

    row_h = int(11 / 72.0 * dpi)
    padding = int(6 / 72.0 * dpi)
    box_w = int(160 / 72.0 * dpi)
    box_h = row_h * len(lines) + padding * 2
    x = margin
    tb_h = _tb_height_px(pw, margin, dpi, layout.tb_enabled)
    y = ph - margin - tb_h - box_h - int(4 / 72.0 * dpi)

    painter.save()
    painter.setPen(QPen(QColor("#AAAAAA")))
    painter.setBrush(QBrush(QColor(255, 255, 255, 220)))
    painter.drawRect(QRectF(x, y, box_w, box_h))
    painter.setPen(QPen(QColor("#333333")))
    painter.setFont(QFont("Arial", 7))
    for i, line in enumerate(lines):
        painter.drawText(
            QRectF(x + padding, y + padding + row_h * i, box_w - padding * 2, row_h),
            0x81, line
        )
    painter.restore()


# ── Keynote table ─────────────────────────────────────────────────────────────

def _render_keynote_table(
    painter: Any, project: Project, pw: int, ph: int, margin: int, dpi: int
) -> None:
    keynoted = sorted(
        [k for k in project.keypoints if k.keynote_number is not None],
        key=lambda k: k.keynote_number,
    )
    if not keynoted:
        return
    from PyQt6.QtCore import QRectF
    from PyQt6.QtGui import QColor, QFont, QPen

    row_h = int(11 / 72.0 * dpi)
    x = margin
    tb_h = _tb_height_px(pw, margin, dpi, project.pdf_layout.tb_enabled)
    y = ph - margin - tb_h - row_h * len(keynoted) - int(4 / 72.0 * dpi)

    painter.save()
    font_bold = QFont("Arial", 8)
    font_bold.setBold(True)
    painter.setFont(font_bold)
    painter.setPen(QPen(QColor("#333333")))
    half_page = (pw - 2 * margin) // 2
    painter.drawText(QRectF(x, y - row_h, half_page, row_h), 0x81, t("Markers"))

    painter.setFont(QFont("Arial", 7))
    for kp in keynoted:
        label = f"  {kp.keynote_number}.  {kp.info_card.title}  —  {kp.info_card.subtitle}"
        painter.drawText(QRectF(x, y, half_page, row_h), 0x81, label[:80])
        y += row_h

    painter.restore()


# ── Floating legend (standalone, when title block is disabled) ───────────────

def _render_floating_legend(
    painter: Any, project: Project, pw: int, ph: int, margin: int, dpi: int
) -> None:
    """Draw a compact framed legend at top-right when tb_enabled is False."""
    from PyQt6.QtCore import QRectF
    from bimap.engine.legend import draw_legend_box, legend_for_layout
    layout = project.pdf_layout
    entries = legend_for_layout(project)
    frame = QRectF(margin, margin, pw - 2 * margin, ph - 2 * margin)
    draw_legend_box(painter, entries, layout.legend_title or t("Legend"), dpi,
                    frame, "tr", margin_mm=0.0)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find_item(layout: "PDFLayout", item_type: LayoutItemType):
    for item in layout.items:
        if item.item_type == item_type:
            return item
    return None
