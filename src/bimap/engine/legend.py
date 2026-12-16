"""Shared legend engine used by the PDF export, the composer preview and the Map Book.

Entries are *derived from the project*: zones/lines are grouped by (layer, style),
markers by (symbol, colour, layer).  That keeps the legend short and means it
always matches what is actually drawn on the map — including symbols from the
palette, which the old per-zone legend never showed.

Pipeline::

    raw = build_legend_entries(project)                 # everything, stable keys
    shown = apply_legend_config(raw, hidden, labels,    # user choices
                                bounds=sheet_bounds)    # optional: only this sheet
    draw_legend_box(painter, shown, title, dpi, frame_rect, "tr")
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any

from bimap.data.symbol_library import symbol_entry
from bimap.i18n import t
from bimap.models.project import Project
from bimap.models.style import BorderStyle, HatchPattern, ZoneStyle
from bimap.models.zone import ZoneType

KIND_AREA, KIND_LINE, KIND_POINT = "area", "line", "point"
_KIND_ORDER = {KIND_AREA: 0, KIND_LINE: 1, KIND_POINT: 2}

Bounds = tuple[float, float, float, float]      # lat_min, lon_min, lat_max, lon_max
CORNERS = ("tl", "tr", "bl", "br")


@dataclass
class LegendEntry:
    key: str                                    # stable id used for hide / rename
    kind: str                                   # area | line | point
    label: str                                  # default label (config may override)
    layer: str = "Default"
    style: ZoneStyle | None = None              # area / line
    icon: str = ""                              # point
    color: str = "#E74C3C"                      # point
    count: int = 1
    names: tuple[str, ...] = ()                 # member element names (legacy matching)
    boxes: list[Bounds] = field(default_factory=list)


# ── Building ──────────────────────────────────────────────────────────────────

def _hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:10]


def _style_sig(kind: str, st: ZoneStyle, layer: str) -> str:
    return "|".join(str(x) for x in (
        kind, st.fill_color.lower(), st.fill_alpha if kind == KIND_AREA else 0,
        st.border_color.lower(), st.border_width, st.border_style.value,
        st.hatch.value if kind == KIND_AREA else "none", layer))


def _zone_box(zone) -> Bounds | None:
    pts = zone.coordinates
    if not pts:
        return None
    lats = [p.lat for p in pts]
    lons = [p.lon for p in pts]
    if zone.zone_type == ZoneType.CIRCLE:
        dlat = zone.radius_m / 111_320.0
        dlon = dlat / max(math.cos(math.radians(lats[0])), 1e-6)
        return (lats[0] - dlat, lons[0] - dlon, lats[0] + dlat, lons[0] + dlon)
    return (min(lats), min(lons), max(lats), max(lons))


def build_legend_entries(project: Project) -> list[LegendEntry]:
    """All entries for the *visible* content of *project* (no user config applied)."""
    groups: dict[str, LegendEntry] = {}
    layer_order = {lyr.name: i for i, lyr in enumerate(project.layers)}

    for z in project.zones:
        box = _zone_box(z) if project.is_shown(z) else None
        if box is None:
            continue
        kind = KIND_LINE if z.zone_type == ZoneType.LINE else KIND_AREA
        key = "z:" + _hash(_style_sig(kind, z.style, z.layer))
        e = groups.get(key)
        if e is None:
            e = groups[key] = LegendEntry(key, kind, "", z.layer,
                                          style=z.style.model_copy(deep=True), count=0)
        e.count += 1
        e.names += (z.name,)
        e.boxes.append(box)

    for k in project.keypoints:
        if not project.is_shown(k):
            continue
        key = "k:" + _hash(f"{k.icon}|{k.icon_color.lower()}|{k.layer}")
        e = groups.get(key)
        if e is None:
            e = groups[key] = LegendEntry(key, KIND_POINT, "", k.layer,
                                          icon=k.icon, color=k.icon_color, count=0)
        e.count += 1
        e.names += (k.info_card.title,) if k.info_card.title else ()
        e.boxes.append((k.lat, k.lon, k.lat, k.lon))

    entries = list(groups.values())
    for e in entries:
        e.label = _default_label(project, e)
    _make_labels_unique(entries)
    entries.sort(key=lambda e: (_KIND_ORDER[e.kind], layer_order.get(e.layer, 999),
                                e.label.lower()))
    return entries


def _default_label(project: Project, e: LegendEntry) -> str:
    named_layer = e.layer if e.layer and e.layer != "Default" else ""
    if e.kind == KIND_POINT:
        for p in project.symbol_palette:
            if p.icon == e.icon and p.color.lower() == e.color.lower() and p.label:
                return p.label
        sym = symbol_entry(e.icon)
        if sym:
            return sym.label
        if len(set(e.names)) == 1:
            return e.names[0]
        return named_layer or t("Marker")
    for p in project.style_presets:
        if p.zone_style == e.style:
            return p.name
    if len(set(e.names)) == 1 and e.names[0]:
        return e.names[0]
    return named_layer or (t("Lines") if e.kind == KIND_LINE else t("Zones"))


def _make_labels_unique(entries: list[LegendEntry]) -> None:
    seen: dict[str, int] = {}
    for e in entries:
        n = seen.get(e.label, 0) + 1
        seen[e.label] = n
        if n > 1:
            e.label = f"{e.label} ({n})"


# ── User configuration ────────────────────────────────────────────────────────

def is_hidden(e: LegendEntry, hidden: set[str] | list[str]) -> bool:
    """Hidden by key — or by a legacy zone name from older ``.bimap`` files."""
    return e.key in hidden or (e.kind != KIND_POINT and bool(e.names)
                               and all(n in hidden for n in set(e.names)))


def entry_label(e: LegendEntry, labels: dict[str, str]) -> str:
    if e.key in labels and labels[e.key].strip():
        return labels[e.key].strip()
    if e.kind != KIND_POINT and len(set(e.names)) == 1:        # legacy: keyed by zone name
        legacy = labels.get(e.names[0], "").strip()
        if legacy:
            return legacy
    return e.label


def in_bounds(e: LegendEntry, b: Bounds) -> bool:
    lat0, lon0, lat1, lon1 = b
    return any(not (bx1 < lat0 or bx0 > lat1 or by1 < lon0 or by0 > lon1)
               for bx0, by0, bx1, by1 in e.boxes)


def apply_legend_config(entries: list[LegendEntry], hidden=(), labels=None,
                        bounds: Bounds | None = None) -> list[LegendEntry]:
    """Drop hidden entries (and, with *bounds*, those not on the sheet); apply labels."""
    labels = labels or {}
    hid = set(hidden)
    out = []
    for e in entries:
        if is_hidden(e, hid):
            continue
        if bounds is not None and not in_bounds(e, bounds):
            continue
        copy = LegendEntry(e.key, e.kind, entry_label(e, labels), e.layer, e.style,
                           e.icon, e.color, e.count, e.names, e.boxes)
        out.append(copy)
    return out


def legend_for_layout(project: Project, layout=None, bounds: Bounds | None = None) -> list[LegendEntry]:
    """Entries for the single-page PDF, honouring ``project.pdf_layout`` options."""
    layout = layout or project.pdf_layout
    return apply_legend_config(build_legend_entries(project), layout.legend_hidden_layers,
                               layout.legend_custom_labels, bounds)


# ── Drawing ───────────────────────────────────────────────────────────────────

_HATCH = {"horizontal": "HorPattern", "vertical": "VerPattern",
          "diagonal": "BDiagPattern", "crosshatch": "DiagCrossPattern"}


@dataclass
class _Metrics:
    row_h: float
    sw_w: float
    gap: float
    pad: float
    title_h: float
    col_w: float
    cols: int
    rows: int
    shown: int
    width: float
    height: float
    font_px: int
    label_w: float


def _mm(dpi: float) -> float:
    return dpi / 25.4


def _fonts(dpi: float, font_mm: float):
    from PyQt6.QtGui import QFont
    px = max(6, int(round(font_mm * _mm(dpi))))
    body = QFont("Arial")
    body.setPixelSize(px)
    head = QFont("Arial")
    head.setPixelSize(max(6, int(px * 1.1)))
    head.setBold(True)
    return body, head, px


def _measure(entries: list[LegendEntry], title: str, dpi: float, font_mm: float,
             max_w_mm: float, max_h_mm: float) -> _Metrics:
    from PyQt6.QtGui import QFontMetricsF
    mm = _mm(dpi)
    body, head, px = _fonts(dpi, font_mm)
    fm = QFontMetricsF(body)
    row_h = px * 1.55
    sw_w = row_h * 1.7
    gap = px * 0.6
    pad = 1.8 * mm
    title_h = (QFontMetricsF(head).height() + pad * 0.6) if title else 0.0
    max_label = 48 * mm
    label_w = min(max((fm.horizontalAdvance(e.label) for e in entries), default=0.0), max_label)
    label_w = max(label_w, 8 * mm)
    col_w = sw_w + gap + label_w
    colgap = 2.5 * mm
    inner_w = max_w_mm * mm - 2 * pad
    inner_h = max_h_mm * mm - 2 * pad - title_h
    rows_max = max(1, int(inner_h // row_h))
    cols_max = max(1, int((inner_w + colgap) // (col_w + colgap)))
    n = max(len(entries), 1)
    cols = min(cols_max, math.ceil(n / rows_max))
    rows = min(rows_max, math.ceil(n / cols))
    shown = min(len(entries), rows * cols)
    width = 2 * pad + cols * col_w + (cols - 1) * colgap
    if title:
        width = max(width, 2 * pad + QFontMetricsF(head).horizontalAdvance(title.upper()))
    height = 2 * pad + title_h + rows * row_h
    return _Metrics(row_h, sw_w, gap, pad, title_h, col_w + colgap, cols, rows, shown,
                    width, height, px, label_w)


def _draw_swatch(painter: Any, e: LegendEntry, x: float, y: float, w: float, h: float,
                 dpi: float) -> None:
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QBrush, QColor, QPen
    painter.save()
    if e.kind == KIND_POINT:
        from bimap.data.symbol_library import render_symbol
        side = h * 1.25
        rect = QRectF(x + (w - side) / 2, y + (h - side) / 2, side, side)
        if not render_symbol(painter, e.icon, e.color, rect):
            painter.setBrush(QBrush(QColor(e.color)))
            painter.setPen(QPen(QColor("#ffffff"), max(1.0, dpi / 300)))
            painter.drawEllipse(rect.adjusted(side * .12, side * .12, -side * .12, -side * .12))
    else:
        st = e.style or ZoneStyle()
        pen = QPen(QColor(st.border_color))
        pen.setWidthF(max(1.0, min(st.border_width, 6) * dpi / 96 * 0.55))
        pen.setStyle({BorderStyle.SOLID: Qt.PenStyle.SolidLine,
                      BorderStyle.DASHED: Qt.PenStyle.DashLine,
                      BorderStyle.DOTTED: Qt.PenStyle.DotLine}[st.border_style])
        painter.setPen(pen)
        if e.kind == KIND_LINE:
            painter.drawLine(QPointF(x, y + h / 2), QPointF(x + w, y + h / 2))
        else:
            fill = QColor(st.fill_color)
            fill.setAlpha(max(st.fill_alpha, 60))
            style = getattr(Qt.BrushStyle, _HATCH.get(st.hatch.value, "SolidPattern"))
            painter.setBrush(QBrush(fill, style))
            painter.drawRect(QRectF(x, y, w, h))
    painter.restore()


def draw_entries(painter: Any, entries: list[LegendEntry], rect: Any, dpi: float,
                 font_mm: float = 2.2, *, rows: int | None = None,
                 cols: int | None = None) -> int:
    """Flow *entries* into *rect* (columns, top to bottom).

    When they do not all fit, the last slot shows ``+N`` instead.  Returns the
    number of entries actually drawn.
    """
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QColor, QFontMetricsF, QPen
    if not entries or rect.width() <= 0 or rect.height() <= 0:
        return 0
    mm = _mm(dpi)
    body, _, px = _fonts(dpi, font_mm)
    fm = QFontMetricsF(body)
    row_h = px * 1.55
    sw_w, gap, colgap = row_h * 1.7, px * 0.6, 2.5 * mm
    label_w_all = min(max(fm.horizontalAdvance(e.label) for e in entries), 48 * mm)
    col_w = sw_w + gap + max(label_w_all, 8 * mm)
    if rows is None:
        rows = max(1, int(rect.height() // row_h))
    if cols is None:
        cols = max(1, int((rect.width() + colgap) // (col_w + colgap)))
        cols = min(cols, math.ceil(len(entries) / rows))
    # spread the columns over the rect instead of squeezing them to the left
    step = max(col_w + colgap, rect.width() / cols) if cols > 1 else col_w
    label_w = max(step - sw_w - gap - colgap, 6 * mm) if cols > 1 else max(label_w_all, 8 * mm)
    capacity = rows * cols
    overflow = len(entries) - capacity + 1 if len(entries) > capacity else 0
    visible = entries[:capacity - 1] if overflow else entries

    painter.save()
    painter.setFont(body)
    for i, e in enumerate(visible):
        c, r = divmod(i, rows)
        x, y = rect.x() + c * step, rect.y() + r * row_h
        _draw_swatch(painter, e, x, y + row_h * 0.12, sw_w, row_h * 0.76, dpi)
        painter.setPen(QPen(QColor("#222222")))
        painter.drawText(QRectF(x + sw_w + gap, y, label_w, row_h),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         fm.elidedText(e.label, Qt.TextElideMode.ElideRight, label_w))
    if overflow:
        c, r = divmod(capacity - 1, rows)
        painter.setPen(QPen(QColor("#666666")))
        painter.drawText(QRectF(rect.x() + c * step + sw_w + gap, rect.y() + r * row_h,
                                label_w, row_h),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         t("+{n} more").format(n=overflow))
    painter.restore()
    return len(visible)


def draw_legend_box(painter: Any, entries: list[LegendEntry], title: str, dpi: float,
                    frame: Any, corner: str = "tr", *, font_mm: float = 2.2,
                    max_w_mm: float = 75.0, max_h_mm: float | None = None,
                    margin_mm: float = 3.0) -> Any:
    """Draw a framed legend inside *frame* (QRectF) anchored to *corner*.

    Returns the box rect (QRectF) or ``None`` when there is nothing to draw.
    """
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QBrush, QColor, QPen
    if not entries:
        return None
    mm = _mm(dpi)
    max_w_mm = max(10.0, min(max_w_mm, frame.width() / mm - 2 * margin_mm))
    cap_h = max(10.0, frame.height() / mm - 2 * margin_mm)
    max_h_mm = min(max_h_mm, cap_h) if max_h_mm else cap_h * 0.6
    m = _measure(entries, title, dpi, font_mm, max_w_mm, max_h_mm)
    off = margin_mm * mm
    x = frame.left() + off if corner in ("tl", "bl") else frame.right() - off - m.width
    y = frame.top() + off if corner in ("tl", "tr") else frame.bottom() - off - m.height
    box = QRectF(x, y, m.width, m.height)

    painter.save()
    painter.setPen(QPen(QColor("#555555"), max(1.0, 0.25 * mm)))
    painter.setBrush(QBrush(QColor(255, 255, 255, 238)))
    painter.drawRect(box)
    if title:
        _, head, _px = _fonts(dpi, font_mm)
        painter.setFont(head)
        painter.setPen(QPen(QColor("#111111")))
        painter.drawText(QRectF(x + m.pad, y + m.pad * 0.5, m.width - 2 * m.pad, m.title_h),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         title.upper())
    inner = QRectF(x + m.pad, y + m.pad + m.title_h, m.width - 2 * m.pad, m.rows * m.row_h)
    draw_entries(painter, entries, inner, dpi, font_mm, rows=m.rows, cols=m.cols)
    painter.restore()
    return box


def legend_swatch_pixmap(e: LegendEntry, w: int = 34, h: int = 20):
    """Small transparent pixmap of an entry's swatch, for editor tables / previews."""
    from PyQt6.QtGui import QColor, QPainter, QPixmap
    pix = QPixmap(w, h)
    pix.fill(QColor(0, 0, 0, 0))
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    _draw_swatch(p, e, 2, 2, w - 4, h - 4, 96)
    p.end()
    return pix
