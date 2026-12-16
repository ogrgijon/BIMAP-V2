"""Map Book (libro maestro de mapa) generator.

Given one or more zones, a paper size and a map scale, split the area into a
grid of overlapping sheets ("sectors") and render a multi-page PDF:

    page 1      master index (overview of the zone with the sector grid)
    page 2..N   one page per sector, at the exact requested scale

The planning part (``plan_map_book``) is pure geometry and has no Qt
dependency, so it can be unit-tested and used for live previews in the
configurator dialog.  All geometry is done in Web-Mercator metres (EPSG:3857);
a ground distance ``g`` at latitude ``lat`` is ``g / cos(lat)`` mercator metres.
"""

from __future__ import annotations

import math
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from bimap.config import PDF_PAGE_SIZES_MM, TILE_PROVIDERS
from bimap.engine.pdf_renderer import _render_canvas_overlays, _render_map_frame
from bimap.engine.tile_math import meters_per_pixel
from bimap.i18n import t
from bimap.models.project import Project
from bimap.models.zone import Zone, ZoneType

_R = 6_378_137.0

#: Paper sizes (portrait, mm) offered by the map book — config sizes plus larger/smaller ISO.
PAPER_MM: dict[str, tuple[float, float]] = {
    "A5": (148.0, 210.0),
    **PDF_PAGE_SIZES_MM,
    "A2": (420.0, 594.0),
    "A1": (594.0, 841.0),
    "A0": (841.0, 1189.0),
}

SCALE_PRESETS: tuple[int, ...] = (
    500, 1000, 2000, 2500, 5000, 10000, 25000, 50000, 100000,
)

Point = tuple[float, float]

MAX_CELLS = 20_000      # grid cells enumerated while planning (keeps the live preview instant)


# ── Projection helpers ────────────────────────────────────────────────────────

def to_merc(lat: float, lon: float) -> Point:
    x = _R * math.radians(lon)
    y = _R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def from_merc(x: float, y: float) -> tuple[float, float]:
    """Return (lat, lon) for mercator metres."""
    lon = math.degrees(x / _R)
    lat = math.degrees(2 * math.atan(math.exp(y / _R)) - math.pi / 2)
    return lat, lon


# ── Zone → outline ────────────────────────────────────────────────────────────

@dataclass
class Outline:
    pts: list[Point]
    closed: bool = True


def zone_outline(zone: Zone) -> Outline | None:
    """Return the zone's real footprint in mercator metres (circles, metric rectangles
    and rotation resolved).  ``None`` when the zone has no usable geometry."""
    if not zone.coordinates:
        return None
    merc = [to_merc(c.lat, c.lon) for c in zone.coordinates]

    if zone.zone_type == ZoneType.CIRCLE:
        cx, cy = merc[0]
        lat0 = zone.coordinates[0].lat
        r = zone.radius_m / max(math.cos(math.radians(lat0)), 1e-6)
        return Outline([(cx + r * math.cos(a), cy + r * math.sin(a))
                        for a in (i * 2 * math.pi / 72 for i in range(72))])

    cx = sum(p[0] for p in merc) / len(merc)
    cy = sum(p[1] for p in merc) / len(merc)

    if zone.zone_type == ZoneType.RECTANGLE and zone.width_m > 0 and zone.height_m > 0:
        k = 1.0 / max(math.cos(math.radians(zone.coordinates[0].lat)), 1e-6)
        hw, hh = zone.width_m / 2 * k, zone.height_m / 2 * k
        merc = [(cx - hw, cy + hh), (cx + hw, cy + hh), (cx + hw, cy - hh), (cx - hw, cy - hh)]

    if zone.rotation_deg:
        # Screen rotation is clockwise; mercator y points up → rotate by -deg.
        a = math.radians(-zone.rotation_deg)
        ca, sa = math.cos(a), math.sin(a)
        merc = [(cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)
                for x, y in merc]

    if len(merc) < 2:
        return None
    return Outline(merc, closed=zone.zone_type != ZoneType.LINE)


def outline_from_lonlat(ring: list[list[float]] | None) -> Outline | None:
    """Outline from a GeoJSON-style ring ``[[lon, lat], ...]`` (e.g. a delimitation)."""
    if not ring or len(ring) < 3:
        return None
    return Outline([to_merc(p[1], p[0]) for p in ring])


def outlines_from_zones(zones: Iterable[Zone]) -> list[Outline]:
    return [o for o in (zone_outline(z) for z in zones) if o is not None]


# ── Geometry predicates ───────────────────────────────────────────────────────

def _point_in_poly(px: float, py: float, pts: list[Point]) -> bool:
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _seg_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    def orient(p: Point, q: Point, r: Point) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    o1, o2 = orient(a, b, c), orient(a, b, d)
    o3, o4 = orient(c, d, a), orient(c, d, b)
    return (o1 * o2 < 0) and (o3 * o4 < 0)


def _rect_hits_outline(x0: float, y0: float, x1: float, y1: float, o: Outline) -> bool:
    pts = o.pts
    if any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in pts):
        return True
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if o.closed and len(pts) >= 3 and any(_point_in_poly(cx, cy, pts) for cx, cy in corners):
        return True
    n = len(pts)
    edges = n if o.closed else n - 1
    for i in range(edges):
        a, b = pts[i], pts[(i + 1) % n]
        for k in range(4):
            if _seg_intersect(a, b, corners[k], corners[(k + 1) % 4]):
                return True
    return False


# ── Planning ──────────────────────────────────────────────────────────────────

@dataclass
class MapBookSettings:
    title: str = "Map Book"
    paper: str = "A4"
    orientation: str = "auto"        # "auto" | "landscape" | "portrait"
    scale: int = 5000                # 1:scale
    overlap_pct: float = 5.0         # overlap between neighbouring sheets
    margin_mm: float = 10.0
    strip_mm: float = 22.0           # info strip below each map frame
    dpi: int = 150
    detail: int = 0                  # extra tile zoom levels (0 auto, 1 high, 2 maximum)
    only_intersecting: bool = True   # drop grid cells that do not touch the zone
    include_index: bool = True
    index_title: str = ""            # name of the index page; empty → "Master index"
    output_path: str = ""
    # ── Legend ────────────────────────────────────────────────────────────────
    legend: bool = True              # draw the legend on every sheet
    legend_title: str = "Legend"
    legend_corner: str = "tr"        # tl | tr | bl | br — corner of the map frame
    legend_only_on_sheet: bool = True    # list only what appears on that sheet
    legend_page: bool = False        # extra full-legend page at the end of the book
    legend_hidden: list[str] = field(default_factory=list)       # entry keys
    legend_labels: dict[str, str] = field(default_factory=dict)  # key → label
    # ── North arrow (true north; Web Mercator sheets are north-up) ────────────
    north_arrow: bool = True
    north_corner: str = "tl"         # tl | tr | bl | br — corner of the map frame


@dataclass
class Sector:
    number: int                      # 1-based sector number
    page: int                        # PDF page number
    row: int
    col: int
    x0: float                        # mercator extents
    y0: float
    x1: float
    y1: float
    neighbors: dict[str, int | None] = field(default_factory=dict)   # n/e/s/w → sector number

    @property
    def center(self) -> Point:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2


@dataclass
class MapBookPlan:
    settings: MapBookSettings
    landscape: bool
    page_mm: tuple[float, float]
    frame_mm: tuple[float, float]
    merc_size: tuple[float, float]       # one sheet, mercator metres
    ground_size_m: tuple[float, float]   # one sheet, real ground metres
    cols: int
    rows: int
    sectors: list[Sector]
    outlines: list[Outline]
    bbox: tuple[float, float, float, float]
    too_large: bool = False          # grid exceeds MAX_CELLS: sectors not enumerated

    def core_rect(self, sec: "Sector") -> tuple[float, float, float, float]:
        """The part of a sheet not shared with its grid neighbours, as (x0, y0, x1, y1).

        Cores never overlap, so they draw as a clean partition of the area."""
        ov = min(max(self.settings.overlap_pct, 0.0), 40.0) / 100.0
        ox, oy = self.merc_size[0] * ov / 2, self.merc_size[1] * ov / 2
        return (sec.x0 + (ox if sec.col > 0 else 0.0),
                sec.y0 + (oy if sec.row < self.rows - 1 else 0.0),
                sec.x1 - (ox if sec.col < self.cols - 1 else 0.0),
                sec.y1 - (oy if sec.row > 0 else 0.0))

    @property
    def page_count(self) -> int:
        extra = 1 if (self.settings.legend and self.settings.legend_page) else 0
        return len(self.sectors) + (1 if self.settings.include_index else 0) + extra


def _bbox(outlines: list[Outline]) -> tuple[float, float, float, float]:
    xs = [p[0] for o in outlines for p in o.pts]
    ys = [p[1] for o in outlines for p in o.pts]
    return min(xs), min(ys), max(xs), max(ys)


def _plan_for(outlines: list[Outline], s: MapBookSettings, landscape: bool,
              search: bool = True, max_dim: int | None = None) -> MapBookPlan:
    pw, ph = PAPER_MM.get(s.paper, PAPER_MM["A4"])
    if landscape:
        pw, ph = ph, pw
    fw = max(pw - 2 * s.margin_mm, 10.0)
    fh = max(ph - 2 * s.margin_mm - s.strip_mm, 10.0)

    bx0, by0, bx1, by1 = _bbox(outlines)
    bcx, bcy = (bx0 + bx1) / 2, (by0 + by1) / 2
    lat0, _ = from_merc(bcx, bcy)
    k = 1.0 / max(math.cos(math.radians(lat0)), 1e-6)       # ground → mercator

    g_w, g_h = fw / 1000.0 * s.scale, fh / 1000.0 * s.scale
    mw, mh = g_w * k, g_h * k
    ov = min(max(s.overlap_pct, 0.0), 40.0) / 100.0
    sx, sy = mw * (1 - ov), mh * (1 - ov)

    def count(extent: float, size: float, step: float) -> int:
        return 1 if extent <= size else 1 + math.ceil((extent - size) / step - 1e-9)

    cols = count(bx1 - bx0, mw, sx)
    rows = count(by1 - by0, mh, sy)
    if cols * rows > MAX_CELLS or (max_dim is not None and max(cols, rows) > max_dim):
        return MapBookPlan(
            settings=s, landscape=landscape, page_mm=(pw, ph), frame_mm=(fw, fh),
            merc_size=(mw, mh), ground_size_m=(g_w, g_h), cols=cols, rows=rows,
            sectors=[], outlines=outlines, bbox=(bx0, by0, bx1, by1), too_large=True)
    total_w = mw + (cols - 1) * sx
    total_h = mh + (rows - 1) * sy
    slack_x = max(total_w - (bx1 - bx0), 0.0)          # how far the grid may slide and still cover
    slack_y = max(total_h - (by1 - by0), 0.0)
    ox, oy = mw * ov / 2, mh * ov / 2                  # half the overlap band

    obb = [(min(p[0] for p in o.pts), min(p[1] for p in o.pts),
            max(p[0] for p in o.pts), max(p[1] for p in o.pts)) for o in outlines]

    def hits(core: tuple[float, float, float, float]) -> bool:
        for o, (a0, b0, a1, b1) in zip(outlines, obb):
            if core[2] < a0 or core[0] > a1 or core[3] < b0 or core[1] > b1:
                continue                                  # cheap reject by bounding box
            if _rect_hits_outline(*core, o):
                return True
        return False

    def layout(gx0: float, gy_top: float) -> dict[tuple[int, int], tuple[float, float, float, float]]:
        """Sheets touching the zone.  The full printed rectangle counts (overlap band
        included) so nothing around the zone is left off the book."""
        out: dict[tuple[int, int], tuple[float, float, float, float]] = {}
        for r in range(rows):
            for c in range(cols):
                x0 = gx0 + c * sx
                y1 = gy_top - r * sy
                rect = (x0, y1 - mh, x0 + mw, y1)
                if not s.only_intersecting:
                    out[(r, c)] = rect
                    continue
                if hits(rect):                       # any contact: nothing near the zone is dropped
                    out[(r, c)] = rect
        return out

    # Centre the grid on the zone, then try a few slides and keep the layout that needs the
    # fewest sheets (ties keep the centred one).  Skipped for huge grids to stay instant.
    base_x, base_y = bcx - total_w / 2, bcy + total_h / 2
    cells = layout(base_x, base_y)
    work = cols * rows * sum(len(o.pts) for o in outlines)          # cost of one layout
    if (search and s.only_intersecting and work <= 20_000
            and (slack_x > 0 or slack_y > 0)):
        fx0, fy0 = bx0 - slack_x, by0 - slack_y        # grid origin range: [bx1-total, bx0]
        for fxr in (0.5, 0.0, 1.0, 0.25, 0.75):
            for fyr in (0.5, 0.0, 1.0, 0.25, 0.75):
                if fxr == 0.5 and fyr == 0.5:
                    continue
                gx0 = fx0 + slack_x * (1.0 - fxr) if slack_x else base_x
                gy_top = (by1 + slack_y * fyr) if slack_y else base_y
                cand = layout(gx0, gy_top)
                if cand and len(cand) < len(cells):
                    cells = cand
    if not cells:
        cells = layout(base_x, base_y)

    first_page = 2 if s.include_index else 1
    sectors: list[Sector] = []
    by_rc: dict[tuple[int, int], Sector] = {}
    for n, (r, c) in enumerate(sorted(cells), start=1):
        sec = Sector(n, first_page + n - 1, r, c, *cells[(r, c)])
        sectors.append(sec)
        by_rc[(r, c)] = sec
    for sec in sectors:
        def pg(dr: int, dc: int) -> int | None:
            other = by_rc.get((sec.row + dr, sec.col + dc))
            return other.number if other else None
        sec.neighbors = {"n": pg(-1, 0), "e": pg(0, 1), "s": pg(1, 0), "w": pg(0, -1)}

    return MapBookPlan(
        settings=s, landscape=landscape, page_mm=(pw, ph), frame_mm=(fw, fh),
        merc_size=(mw, mh), ground_size_m=(g_w, g_h), cols=cols, rows=rows,
        sectors=sectors, outlines=outlines, bbox=(bx0, by0, bx1, by1),
    )


def plan_map_book(outlines: list[Outline], settings: MapBookSettings,
                  search: bool = True, max_dim: int | None = None) -> MapBookPlan:
    """Compute the sector grid.  Orientation "auto" picks whichever needs fewer sheets.

    ``search=False`` skips the grid-sliding optimisation (used when many plans are tried
    in a row, e.g. suggesting a scale).  ``max_dim`` gives up early (``too_large``) when the
    grid is wider/taller than that many sheets, without enumerating its cells."""
    if not outlines:
        raise ValueError("No zone geometry to build a map book from.")
    if settings.scale < 1:
        raise ValueError("Scale must be positive.")
    if settings.orientation == "landscape":
        return _plan_for(outlines, settings, True, search, max_dim)
    if settings.orientation == "portrait":
        return _plan_for(outlines, settings, False, search, max_dim)
    land = _plan_for(outlines, settings, True, search, max_dim)
    port = _plan_for(outlines, settings, False, search, max_dim)
    if len(port.sectors) != len(land.sectors):
        return port if len(port.sectors) < len(land.sectors) else land
    x0, y0, x1, y1 = land.bbox
    return land if (x1 - x0) >= (y1 - y0) else port


# ── Limits & estimates (guard rails for the UI) ──────────────────────────────

MAX_PAGES = 300          # hard limit: generation is refused above this
WARN_PAGES = 60          # soft limit: ask for confirmation
MAX_TILES = 25_000       # hard limit on estimated tile requests (tile-server fair use)
WARN_TILES = 2_500


def choose_zoom(lat: float, ground_w_m: float, frame_px: float, max_zoom: int) -> int:
    """Lowest tile zoom whose native resolution is at least the output resolution."""
    for z in range(1, max_zoom + 1):
        if ground_w_m / meters_per_pixel(lat, z) >= frame_px:
            return z
    return max_zoom


def book_zoom(lat: float, ground_w_m: float, frame_px: float, max_zoom: int,
              detail: int = 0) -> int:
    """Tile zoom for a sheet: the lowest one that is not upscaled, plus ``detail`` extra
    levels (sharper text and house outlines, 4× the tiles per level), never above the
    provider's maximum."""
    z = choose_zoom(lat, ground_w_m, frame_px, max_zoom)
    return min(max_zoom, z + max(0, min(int(detail), 3)))


@dataclass
class BookEstimate:
    zoom: int
    tiles: int               # upper-bound tile requests (cached tiles are free)
    upscaled: bool           # requested detail exceeds the provider's max zoom → blurry
    error: str = ""          # hard-limit violation (empty = OK)
    warnings: list[str] = field(default_factory=list)


def estimate_book(plan: MapBookPlan, max_zoom: int) -> BookEstimate:
    """Estimate load and flag problems *before* generating anything."""
    s = plan.settings
    bx0, by0, bx1, by1 = plan.bbox
    lat, _ = from_merc((bx0 + bx1) / 2, (by0 + by1) / 2)
    ground_w = plan.ground_size_m[0]
    frame_px = plan.frame_mm[0] / 25.4 * s.dpi
    z = book_zoom(lat, ground_w, frame_px, max_zoom, s.detail)
    fw_z = ground_w / meters_per_pixel(lat, z)
    fh_z = fw_z * plan.frame_mm[1] / plan.frame_mm[0]
    per_sheet = (math.ceil(fw_z / 256) + 1) * (math.ceil(fh_z / 256) + 1)
    tiles = per_sheet * len(plan.sectors) + (per_sheet if s.include_index else 0)
    upscaled = fw_z < frame_px * 0.999 and z >= max_zoom

    est = BookEstimate(z, tiles, upscaled)
    if plan.too_large:
        est.error = t("The zone is far too large for this scale and paper "
                      "({cols} × {rows} sheets). Use a smaller scale (larger number), "
                      "a bigger paper size or a smaller zone.").format(cols=plan.cols, rows=plan.rows)
        return est
    if plan.page_count > MAX_PAGES:
        est.error = t("{n} pages exceeds the limit of {max}. Use a smaller scale (larger number), "
                      "a bigger paper size or a smaller zone.").format(n=plan.page_count, max=MAX_PAGES)
    elif tiles > MAX_TILES:
        est.error = t("About {n} map tiles would be downloaded (limit {max}). "
                      "Use a smaller scale or lower quality.").format(n=f"{tiles:,}", max=f"{MAX_TILES:,}")
    if plan.page_count > WARN_PAGES and not est.error:
        est.warnings.append(t("{n} pages: generation will take several minutes.").format(n=plan.page_count))
    if tiles > WARN_TILES and not est.error:
        est.warnings.append(t("Up to ~{n} map tiles will be downloaded.").format(n=f"{tiles:,}"))
    if upscaled and not est.error:
        est.warnings.append(t("This scale is more detailed than the map provider offers: "
                              "the map will look pixelated."))
    return est


def suggest_scale(outlines: list[Outline], settings: MapBookSettings,
                  target_pages: int, max_zoom: int = 19) -> int | None:
    """Most detailed preset scale that fits in about *target_pages* pages (and the limits)."""
    from dataclasses import replace
    for sc in SCALE_PRESETS:
        plan = plan_map_book(outlines, replace(settings, scale=sc), search=False,
                             max_dim=target_pages)
        if plan.too_large or not plan.sectors:
            continue
        if plan.page_count <= target_pages and not estimate_book(plan, max_zoom).error:
            return sc
    return None


# ── Rendering ─────────────────────────────────────────────────────────────────

ProgressFn = Callable[[int, int, str], bool]   # (done, total, label) → False to cancel


LEGEND_PAGE = "__legend_page__"

#: Family used for every text in the book.  "Helvetica" is not a real font on Windows:
#: Qt substituted it with a face whose PDF encoding turned "á" into a wrong glyph.
PDF_FONT = "Arial"


class MapBookCancelled(Exception):
    pass


@dataclass
class TileProgress:
    """Live numbers for the tile-download phase (fed to the progress dialog)."""
    total: int = 0            # distinct tiles the book needs
    done: int = 0             # cached + downloaded + failed
    cached: int = 0           # already on disk before we started
    downloaded: int = 0
    failed: int = 0
    failed_keys: list = field(default_factory=list)   # cache keys that could not be fetched
    nbytes: int = 0           # bytes downloaded
    t0: float = field(default_factory=time.monotonic)

    @property
    def fraction(self) -> float:
        return self.done / self.total if self.total else 1.0

    @property
    def elapsed(self) -> float:
        return max(time.monotonic() - self.t0, 1e-6)

    @property
    def rate(self) -> float:
        """Tiles per second actually downloaded."""
        return self.downloaded / self.elapsed

    @property
    def eta(self) -> float | None:
        """Seconds left, or None while there is nothing to estimate from."""
        if self.downloaded < 3 or self.rate <= 0:
            return None
        return max(self.total - self.done, 0) / self.rate


def tile_progress_text(st: TileProgress) -> str:
    """One-line human summary: ``120/800 · 14 tiles/s · 3.2 MB · ~45 s left``."""
    parts = [f"{st.done:,}/{st.total:,}"]
    if st.downloaded:
        parts.append(f"{st.rate:.1f} {t('tiles/s')}")
        parts.append(f"{st.nbytes / 1_048_576:.1f} MB")
    eta = st.eta
    if eta is not None:
        parts.append("~" + (f"{int(eta)} s" if eta < 90 else f"{int(eta // 60)} min {int(eta % 60)} s")
                     + f" {t('left')}")
    return " · ".join(parts)


TileProgressFn = Callable[[TileProgress], bool]   # → False to cancel
PREFETCH_WORKERS = 4


def book_tile_keys(project: Project, plan: MapBookPlan) -> list[tuple[str, str]]:
    """Distinct ``(cache_key, url)`` of every map tile the book will draw."""
    from bimap.engine.tile_math import visible_tiles
    tpl = TILE_PROVIDERS.get(project.map_state.tile_provider,
                             TILE_PROVIDERS["osm_standard"])["url"]
    page = _Page(None, project, plan, plan.settings.dpi)
    regions = []
    if plan.settings.include_index:
        regions.append(page.index_region())
    mw = plan.merc_size[0]
    regions += [(*sec.center, mw) for sec in plan.sectors]
    seen: dict[str, str] = {}
    for cx, cy, w in regions:
        lat, lon, z, _k, iw, ih = page.region_params(cx, cy, w)
        for tc, _px, _py in visible_tiles(lat, lon, z, iw, ih):
            key = f"{tpl}_{tc.z}_{tc.x}_{tc.y}"
            if key not in seen:
                seen[key] = (tpl.replace("{z}", str(tc.z)).replace("{x}", str(tc.x))
                             .replace("{y}", str(tc.y)))
    return list(seen.items())


def count_cached_tiles(project: Project, plan: MapBookPlan) -> tuple[int, int]:
    """``(already stored, total)`` tiles of the book — what a previous export left on disk."""
    from bimap.ui.map_canvas.tile_fetcher import get_tile_cache
    cache = get_tile_cache()
    items = book_tile_keys(project, plan)
    return sum(1 for key, _ in items if cache.get(key)), len(items)


def _tile_workers(url_template: str) -> int:
    """Parallel connections allowed for a tile host (OSM's usage policy allows only 2)."""
    return 2 if "openstreetmap.org" in url_template else PREFETCH_WORKERS


def _valid_image(data: bytes) -> bool:
    from PyQt6.QtGui import QImage
    img = QImage()
    return bool(data) and img.loadFromData(data) and not img.isNull()


def prefetch_tiles(project: Project, plan: MapBookPlan, progress: TileProgressFn | None = None,
                   workers: int | None = None, force: bool = False) -> TileProgress:
    """Download every missing tile of the book in parallel into the tile cache.

    The PDF is rendered afterwards straight from the cache, so the slow network part
    is concurrent and reports real progress.  Tiles that cannot be fetched are listed in
    ``TileProgress.failed_keys`` (the renderer would leave them blank).  Rate-limit and
    server errors (HTTP 429/5xx) are retried with a back-off, and only valid images are
    stored.  With ``force`` every tile is downloaded again even if a previous export
    already stored it (the stored copy is replaced).  Raises :class:`MapBookCancelled`
    if ``progress`` says stop.
    """
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    import requests
    from bimap.config import HTTP_HEADERS
    from bimap.ui.map_canvas.tile_fetcher import get_tile_cache

    cache = get_tile_cache()
    items = book_tile_keys(project, plan)
    st = TileProgress(total=len(items))
    todo: list[tuple[str, str]] = []
    for key, url in items:
        if not force and cache.get(key):
            st.cached += 1
            st.done += 1
        else:
            todo.append((key, url))
    if progress and not progress(st):
        raise MapBookCancelled()
    if not todo:
        return st
    st.t0 = time.monotonic()
    if workers is None:
        tpl = TILE_PROVIDERS.get(project.map_state.tile_provider,
                                 TILE_PROVIDERS["osm_standard"])["url"]
        workers = _tile_workers(tpl)

    session = requests.Session()
    session.headers.update(HTTP_HEADERS)

    def fetch(item: tuple[str, str]) -> tuple[str, bool, int]:
        key, url = item
        for attempt in range(4):
            try:
                resp = session.get(url, timeout=12)
                if resp.status_code in (429, 500, 502, 503, 504):
                    try:
                        wait_s = float(resp.headers.get("Retry-After", ""))
                    except ValueError:
                        wait_s = 1.5 * (attempt + 1)
                    time.sleep(min(wait_s, 8.0))
                    continue
                if resp.ok and _valid_image(resp.content):
                    cache.put(key, resp.content)
                    return key, True, len(resp.content)
                break                                       # 403/404/garbage: retrying is useless
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        return key, False, 0

    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        it = iter(todo)
        pending = set()
        for _ in range(workers * 2):                         # bounded queue → fast cancel
            nxt = next(it, None)
            if nxt is None:
                break
            pending.add(pool.submit(fetch, nxt))
        while pending:
            finished, pending = wait(pending, timeout=0.2, return_when=FIRST_COMPLETED)
            for fut in finished:
                key, ok, n = fut.result()
                st.done += 1
                if ok:
                    st.downloaded += 1
                    st.nbytes += n
                else:
                    st.failed += 1
                    st.failed_keys.append(key)
                nxt = next(it, None)
                if nxt is not None:
                    pending.add(pool.submit(fetch, nxt))
            if progress and not progress(st):
                raise MapBookCancelled()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        session.close()
    return st


def _render_vector_overlays(painter: Any, project: Project, fx: float, fy: float, fw: float,
                            fh: float, lat: float, lon: float, zoom: int, k: float, dpi: int,
                            extras: dict | None = None) -> None:
    """Project content on a sheet — identical to what the map shows on screen."""
    _render_canvas_overlays(painter, project, fx, fy, fw, fh, lat, lon, zoom, k, dpi, extras)


def normalize_output_path(path: str) -> str:
    """Absolute ``.pdf`` path: expands ``~`` / env vars, drops quotes, adds the extension."""
    p = os.path.expandvars(os.path.expanduser(path.strip().strip('"').strip()))
    if not p:
        return ""
    p = os.path.abspath(p)
    return p if p.lower().endswith(".pdf") else p + ".pdf"


def unique_output_path(path: str) -> str:
    """``path`` if free, else ``name (2).pdf``, ``name (3).pdf``… — never clobbers a file."""
    base, ext = os.path.splitext(path)
    n, cand = 2, path
    while os.path.exists(cand):
        cand = f"{base} ({n}){ext}"
        n += 1
    return cand


def default_output_path(folder: str, name: str) -> str:
    """A free ``<folder>/<name>.pdf``, with characters illegal in file names removed."""
    safe = "".join(c for c in (name or "").strip() if c not in '<>:"/\\|?*').strip() or "map_book"
    return unique_output_path(os.path.join(folder, safe + ".pdf"))


def render_map_book(
    project: Project,
    plan: MapBookPlan,
    output_path: str,
    progress: ProgressFn | None = None,
    tile_progress: TileProgressFn | None = None,
    refresh_tiles: bool = False,
    overlay_extras: dict | None = None,
    on_tile_failures: Callable[[TileProgress], str] | None = None,
) -> str:
    """Render *plan* into a multi-page PDF; returns the path actually written.

    With ``tile_progress`` the map tiles are first downloaded in parallel (reporting
    live progress); without it, tiles are fetched one by one while pages are drawn.
    """
    from PyQt6.QtCore import QMarginsF, QSizeF
    from PyQt6.QtGui import QPageLayout, QPageSize, QPainter, QPdfWriter

    output_path = normalize_output_path(output_path)
    if not output_path:
        raise OSError("No output file was given.")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    if tile_progress is not None:
        st = prefetch_tiles(project, plan, tile_progress, force=refresh_tiles)
        while st.failed and on_tile_failures is not None:
            choice = on_tile_failures(st)               # "retry" | "continue" | "cancel"
            if choice == "cancel":
                raise MapBookCancelled()
            if choice != "retry":
                break
            st = prefetch_tiles(project, plan, tile_progress)   # only what is still missing
    s = plan.settings
    dpi = s.dpi
    w_mm, h_mm = plan.page_mm
    final_path = output_path
    output_path = final_path + ".part"            # written aside, swapped in only when complete
    writer = QPdfWriter(output_path)
    writer.setTitle(s.title)
    writer.setResolution(dpi)
    writer.setPageLayout(QPageLayout(
        QPageSize(QSizeF(w_mm, h_mm), QPageSize.Unit.Millimeter),
        QPageLayout.Orientation.Portrait,
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    ))

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    try:
        total = plan.page_count
        done = 0
        first = True
        from bimap.engine.legend import build_legend_entries
        legend_all = build_legend_entries(project) if s.legend else []
        pages: list[tuple[str, Sector | str | None]] = []
        if s.include_index:
            pages.append((s.index_title.strip() or t("Master index"), None))
        pages += [(f"{t('Sector')} {sec.number}", sec) for sec in plan.sectors]
        if s.legend and s.legend_page:
            pages.append((s.legend_title or s.title or t("Legend"), LEGEND_PAGE))
        for label, sec in pages:
            if progress and not progress(done, total, label):
                raise MapBookCancelled()
            if not first:
                writer.newPage()
            first = False
            def pump(d=done, lab=label) -> None:
                if progress and not progress(d, total, lab):
                    raise MapBookCancelled()
            _Page(painter, project, plan, dpi, pump, legend_all, overlay_extras).draw(sec)
            done += 1
        if progress:
            progress(total, total, "")
    except BaseException:
        painter.end()
        painter = None
        try:                      # never leave a truncated PDF behind
            os.remove(output_path)
        except OSError:
            pass
        raise
    finally:
        if painter is not None:
            painter.end()
    try:
        if not os.path.isfile(output_path) or os.path.getsize(output_path) == 0:
            raise OSError(f"The PDF could not be written to:\n{final_path}")
        try:
            os.replace(output_path, final_path)
        except OSError as exc:
            raise OSError(f"Could not save {final_path}\n"
                          f"(is it open in another program?)\n{exc}") from exc
    except OSError:
        try:
            os.remove(output_path)
        except OSError:
            pass
        raise
    return final_path


def draw_north_arrow(painter: Any, frame: Any, corner: str, dpi: float,
                     size_mm: float = 16.0, margin_mm: float = 3.0,
                     avoid: Any = None) -> Any:
    """Draw a true-north symbol in one corner of ``frame``; returns its QRectF.

    Sheets are Web-Mercator, so true north is always straight up the page.
    If ``avoid`` (a QRectF, e.g. the legend box) overlaps the symbol, the symbol
    slides sideways along the same edge so the two never collide.
    """
    from PyQt6.QtCore import QPointF, QRectF, Qt
    from PyQt6.QtGui import QColor, QFont, QPen, QPolygonF

    mm = dpi / 25.4
    w, h = size_mm * 0.75 * mm, size_mm * mm
    m = margin_mm * mm
    corner = corner if corner in ("tl", "tr", "bl", "br") else "tl"
    x = frame.left() + m if corner.endswith("l") else frame.right() - m - w
    y = frame.top() + m if corner.startswith("t") else frame.bottom() - m - h
    rect = QRectF(x, y, w, h)
    if avoid is not None and rect.intersects(avoid):
        gap = m
        x = (avoid.right() + gap) if corner.endswith("l") else (avoid.left() - gap - w)
        rect = QRectF(x, y, w, h)

    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor("#000000"), max(1.0, 0.25 * mm)))
    painter.setBrush(QColor(255, 255, 255, 225))
    painter.drawRect(rect)
    # "N" letter on top, arrow below it
    f = QFont(PDF_FONT)
    f.setBold(True)
    f.setPixelSize(max(6, int(h * 0.26)))
    painter.setFont(f)
    painter.setPen(QColor("#000000"))
    letter = QRectF(rect.left(), rect.top() + h * 0.03, w, h * 0.27)
    painter.drawText(letter, int(Qt.AlignmentFlag.AlignCenter), "N")
    cx = rect.center().x()
    top, bot = rect.top() + h * 0.32, rect.bottom() - h * 0.07
    mid = bot - (bot - top) * 0.32
    half = w * 0.30
    pen = QPen(QColor("#000000"), max(1.0, 0.2 * mm))
    painter.setPen(pen)
    painter.setBrush(QColor("#000000"))                  # north half (dark)
    painter.drawPolygon(QPolygonF([QPointF(cx, top), QPointF(cx, mid),
                                   QPointF(cx - half, bot)]))
    painter.setBrush(QColor("#ffffff"))                  # south half (light)
    painter.drawPolygon(QPolygonF([QPointF(cx, top), QPointF(cx, mid),
                                   QPointF(cx + half, bot)]))
    painter.restore()
    return rect


class _Page:
    """Draws one page (index or sector) of a map book."""

    def __init__(self, painter: Any, project: Project, plan: MapBookPlan, dpi: int,
                 on_tile: Callable[[], None] | None = None,
                 legend_entries: list | None = None,
                 extras: dict | None = None) -> None:
        self.extras = extras or {}
        self.on_tile = on_tile
        self.legend_entries = legend_entries or []
        self.p = painter
        self.project = project
        self.plan = plan
        self.s = plan.settings
        self.dpi = dpi
        self.pw = self.mm(plan.page_mm[0])
        self.ph = self.mm(plan.page_mm[1])
        self.margin = self.mm(self.s.margin_mm)
        self.fx, self.fy = self.margin, self.margin
        self.fw = self.mm(plan.frame_mm[0])
        self.fh = self.mm(plan.frame_mm[1])
        self.strip_y = self.fy + self.fh
        self.strip_h = self.mm(self.s.strip_mm)

    def mm(self, v: float) -> int:
        return int(round(v / 25.4 * self.dpi))

    # -- entry -----------------------------------------------------------------
    def draw(self, sector: "Sector | str | None") -> None:
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QColor, QPen
        p = self.p
        if sector == LEGEND_PAGE:
            self._draw_legend_page()
            return
        if sector is None:
            cx, cy, mw = self.index_region()
            self._draw_region(cx, cy, mw)
            self._draw_index_overlay(cx, cy, mw)
        else:
            cx, cy = sector.center
            self._draw_region(cx, cy, self.plan.merc_size[0])
            self._draw_neighbor_marks(sector)
        legend_rect = self._draw_legend(sector)
        self._draw_north(legend_rect)
        p.setPen(QPen(QColor("#000000"), max(2, self.mm(0.5))))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(self.fx, self.fy, self.fw, self.fh))
        self._draw_strip(sector)

    # -- map region (tiles + project overlays at an exact mercator width) -------
    def region_params(self, cx: float, cy: float, merc_w: float):
        """(lat, lon, zoom, scale k, image w, image h) for a map region."""
        lat, lon = from_merc(cx, cy)
        ground_w = merc_w * math.cos(math.radians(lat))
        provider = TILE_PROVIDERS.get(self.project.map_state.tile_provider,
                                      TILE_PROVIDERS["osm_standard"])
        z = book_zoom(lat, ground_w, self.fw, int(provider.get("max_zoom", 19)),
                      self.s.detail)
        fw_z = ground_w / meters_per_pixel(lat, z)
        k = self.fw / fw_z
        fh_z = self.fh / k
        return lat, lon, z, k, int(math.ceil(fw_z)), int(math.ceil(fh_z))

    def index_region(self) -> tuple[float, float, float]:
        bx0, by0, bx1, by1 = self.plan.bbox
        for sec in self.plan.sectors:               # frame the zone AND every sheet drawn on it
            bx0, by0 = min(bx0, sec.x0), min(by0, sec.y0)
            bx1, by1 = max(bx1, sec.x1), max(by1, sec.y1)
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        mw = max((bx1 - bx0) * 1.12, (by1 - by0) * 1.12 * self.fw / self.fh, 1.0)
        return cx, cy, mw

    def _draw_region(self, cx: float, cy: float, merc_w: float) -> None:
        from PyQt6.QtCore import QRectF
        lat, lon, z, k, iw, ih = self.region_params(cx, cy, merc_w)
        p = self.p
        p.save()
        p.setClipRect(QRectF(self.fx, self.fy, self.fw, self.fh))
        p.translate(self.fx, self.fy)
        p.scale(k, k)
        _render_map_frame(p, self.project, 0, 0, iw, ih, lat, lon, z, self.on_tile)
        p.restore()
        # project content is painted in page space by the same code as the on-screen map
        _render_vector_overlays(p, self.project, self.fx, self.fy, self.fw, self.fh,
                                lat, lon, z, k, self.dpi, self.extras)

    def _to_page(self, x: float, y: float, cx: float, cy: float, mw: float) -> Point:
        mh = mw * self.fh / self.fw
        return (self.fx + (x - (cx - mw / 2)) / mw * self.fw,
                self.fy + ((cy + mh / 2) - y) / mh * self.fh)

    # -- index page ---------------------------------------------------------------
    def _draw_index_overlay(self, cx: float, cy: float, mw: float) -> None:
        from PyQt6.QtCore import QPointF, QRectF, Qt
        from PyQt6.QtGui import QBrush, QColor, QFont, QPen, QPolygonF
        p = self.p
        p.save()
        p.setClipRect(QRectF(self.fx, self.fy, self.fw, self.fh))
        for sec in self.plan.sectors:
            a = self._to_page(sec.x0, sec.y1, cx, cy, mw)       # the sheet exactly as printed
            b = self._to_page(sec.x1, sec.y0, cx, cy, mw)
            rect = QRectF(a[0], a[1], b[0] - a[0], b[1] - a[1])
            even = (sec.row + sec.col) % 2 == 0
            fill = QColor("#E53935" if even else "#1E88E5")
            fill.setAlpha(46)
            p.setBrush(QBrush(fill))
            p.setPen(QPen(QColor("#B71C1C"), max(2, self.mm(0.35))))
            p.drawRect(rect)
            f = QFont(PDF_FONT)
            f.setBold(True)
            f.setPixelSize(max(8, int(min(rect.width(), rect.height()) * 0.26)))
            p.setFont(f)
            p.setPen(QPen(QColor("#7F0000")))
            p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), str(sec.number))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#0D47A1"), max(3, self.mm(0.6))))
        for o in self.plan.outlines:
            poly = QPolygonF([QPointF(*self._to_page(x, y, cx, cy, mw)) for x, y in o.pts])
            p.drawPolygon(poly) if o.closed else p.drawPolyline(poly)
        p.restore()

    # -- sector page -------------------------------------------------------------
    def _draw_neighbor_marks(self, sector: Sector) -> None:
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QColor, QFont, QPen
        p = self.p
        bw, bh = self.mm(16), self.mm(6)
        f = QFont(PDF_FONT)
        f.setBold(True)
        f.setPixelSize(int(bh * 0.55))
        p.setFont(f)
        spots = {
            "n": (self.fx + self.fw / 2 - bw / 2, self.fy, "↑"),
            "s": (self.fx + self.fw / 2 - bw / 2, self.fy + self.fh - bh, "↓"),
            "w": (self.fx, self.fy + self.fh / 2 - bh / 2, "←"),
            "e": (self.fx + self.fw - bw, self.fy + self.fh / 2 - bh / 2, "→"),
        }
        for key, (x, y, arrow) in spots.items():
            number = sector.neighbors.get(key)
            if number is None:
                continue
            r = QRectF(x, y, bw, bh)
            p.setPen(QPen(QColor("#000000"), max(1, self.mm(0.25))))
            p.setBrush(QColor(255, 255, 255, 225))
            p.drawRect(r)
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), f"{arrow} {number}")

    # -- legend ------------------------------------------------------------------
    def _sheet_entries(self, sector: Sector | None) -> list:
        """Legend entries for one page, honouring the user's hide / rename choices."""
        from bimap.engine.legend import apply_legend_config
        s = self.s
        bounds = None
        if sector is not None and s.legend_only_on_sheet:
            lat0, lon0 = from_merc(sector.x0, sector.y0)
            lat1, lon1 = from_merc(sector.x1, sector.y1)
            bounds = (min(lat0, lat1), min(lon0, lon1), max(lat0, lat1), max(lon0, lon1))
        return apply_legend_config(self.legend_entries, s.legend_hidden, s.legend_labels, bounds)

    def _draw_north(self, avoid: Any = None) -> None:
        from PyQt6.QtCore import QRectF
        if not self.s.north_arrow:
            return
        draw_north_arrow(self.p, QRectF(self.fx, self.fy, self.fw, self.fh),
                         self.s.north_corner, self.dpi, avoid=avoid)

    def _draw_legend(self, sector: Sector | None) -> Any:
        from PyQt6.QtCore import QRectF
        from bimap.engine.legend import draw_legend_box
        s = self.s
        if not s.legend or not self.legend_entries:
            return None
        entries = self._sheet_entries(sector)
        if not entries:
            return None
        frame = QRectF(self.fx, self.fy, self.fw, self.fh)
        return draw_legend_box(self.p, entries, s.legend_title or s.title or t("Legend"), self.dpi, frame,
                        s.legend_corner if s.legend_corner in ("tl", "tr", "bl", "br") else "tr",
                        font_mm=1.9, max_w_mm=62.0,
                        max_h_mm=self.plan.frame_mm[1] * 0.45)

    def _draw_legend_page(self) -> None:
        """Full page listing every legend entry (nothing filtered by sheet)."""
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QColor, QFont, QPen
        from bimap.engine.legend import apply_legend_config, draw_legend_box
        p, s = self.p, self.s
        entries = apply_legend_config(self.legend_entries, s.legend_hidden, s.legend_labels)
        head_h = self.mm(16)
        page = QRectF(self.margin, self.margin, self.pw - 2 * self.margin,
                      self.ph - 2 * self.margin)
        f = QFont(PDF_FONT)
        f.setBold(True)
        f.setPixelSize(int(head_h * 0.38))
        p.setFont(f)
        p.setPen(QColor("#000000"))
        p.drawText(QRectF(page.x(), page.y(), page.width(), head_h),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   s.title if s.legend_title in ("", s.title) else f"{s.title} — {s.legend_title}")
        body = QRectF(page.x(), page.y() + head_h, page.width(), page.height() - head_h)
        if entries:
            draw_legend_box(p, entries, "", self.dpi, body, "tl", font_mm=2.6,
                            max_w_mm=body.width() / self.mm(1) - 6,
                            max_h_mm=body.height() / self.mm(1) - 6, margin_mm=0.0)
        else:
            f2 = QFont(PDF_FONT)
            f2.setPixelSize(int(head_h * 0.24))
            p.setFont(f2)
            p.drawText(body, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop),
                       t("The legend is empty: every entry is hidden or there is nothing on the map."))
        p.setPen(QPen(QColor("#000000"), max(2, self.mm(0.5))))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(page)

    # -- bottom strip ------------------------------------------------------------
    def _draw_strip(self, sector: Sector | None) -> None:
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QColor, QFont, QPen
        p = self.p
        s, plan = self.s, self.plan
        x, y, w, h = self.fx, self.strip_y, self.fw, self.strip_h
        gap = self.mm(2)
        p.setPen(QPen(QColor("#000000"), max(1, self.mm(0.25))))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(QRectF(x, y, w, h))

        loc_w = int(h * 1.5)
        loc = QRectF(x + w - loc_w, y, loc_w, h)
        p.drawRect(loc)
        self._draw_locator(loc.adjusted(gap / 2, gap / 2, -gap / 2, -gap / 2), sector)

        text_w = w - loc_w
        title_font = QFont(PDF_FONT)
        title_font.setBold(True)
        title_font.setPixelSize(int(h * 0.23))
        small = QFont(PDF_FONT)
        small.setPixelSize(int(h * 0.15))

        p.setFont(title_font)
        p.setPen(QColor("#000000"))
        p.drawText(QRectF(x + gap, y + gap / 2, text_w * 0.55, h * 0.45),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), s.title)
        p.setFont(small)
        if sector is None:
            line2 = f"{s.index_title.strip() or t('Master index')} · {len(plan.sectors)} {t('sectors')}"
        else:
            line2 = (f"{t('Sector')} {sector.number}/{len(plan.sectors)} · "
                     f"{t('Page')} {sector.page}/{plan.page_count}")
        p.drawText(QRectF(x + gap, y + h * 0.48, text_w * 0.55, h * 0.45),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop), line2)

        # right-hand block (opposite side to the title): scale, format and scale bar,
        # in a smaller font and right-aligned against the locator thumbnail
        right = x + text_w - gap
        block_w = text_w * 0.42
        side = QFont(PDF_FONT)
        side.setPixelSize(int(h * 0.125))
        p.setFont(side)
        al = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        paper = f"{s.paper} {t('landscape') if plan.landscape else t('portrait')}"
        if sector is None:
            icx, icy, mw = self.index_region()
            lat, _ = from_merc(icx, icy)
            ground_w = mw * math.cos(math.radians(lat))
            denom = ground_w / (plan.frame_mm[0] / 1000.0)
            scale_txt = f"~1:{int(round(denom, -1)):,}".replace(",", ".")
            sheets = f"{t('Sheets')} 1:{s.scale:,}".replace(",", ".")
            l1, l2 = f"{t('Scale')} {scale_txt}", f"{sheets} · {paper}"
        else:
            ground_w = plan.ground_size_m[0]
            l1 = f"{t('Scale')} 1:{s.scale:,}".replace(",", ".")
            l2 = paper
        p.drawText(QRectF(right - block_w, y + gap / 2, block_w, h * 0.25), al, l1)
        p.drawText(QRectF(right - block_w, y + h * 0.27, block_w, h * 0.25), al, l2)
        self._draw_scale_bar(right, y + h * 0.78, ground_w, text_w * 0.26)

    def _draw_scale_bar(self, right: float, y: float, ground_w_m: float, max_px: float) -> None:
        from PyQt6.QtCore import QRectF, Qt
        from PyQt6.QtGui import QColor, QFont, QPen
        p = self.p
        m_per_px = ground_w_m / self.fw
        target = m_per_px * max_px
        mag = 10 ** math.floor(math.log10(target))
        length = next((m * mag for m in (5, 2, 1) if m * mag <= target), mag)
        px = length / m_per_px
        x = right - self.mm(14) - px                   # label sits to the right of the bar
        p.setPen(QPen(QColor("#000000"), max(2, self.mm(0.4))))
        tick = self.mm(1.2)
        p.drawLine(int(x), int(y), int(x + px), int(y))
        for xx in (x, x + px / 2, x + px):
            p.drawLine(int(xx), int(y - tick), int(xx), int(y + tick))
        f = QFont(PDF_FONT)
        f.setPixelSize(int(self.strip_h * 0.12))
        p.setFont(f)
        lab = f"{int(length)} m" if length < 1000 else f"{length / 1000:g} km"
        p.drawText(QRectF(x + px + self.mm(1.5), y - tick * 2, self.mm(13), tick * 4),
                   int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), lab)

    def _draw_locator(self, box: Any, current: Sector | None) -> None:
        """Thumbnail of the whole grid; *current* sector highlighted."""
        from PyQt6.QtCore import QPointF, QRectF, Qt
        from PyQt6.QtGui import QColor, QPen, QPolygonF
        p = self.p
        plan = self.plan
        xs = [sec.x0 for sec in plan.sectors] + [sec.x1 for sec in plan.sectors]
        ys = [sec.y0 for sec in plan.sectors] + [sec.y1 for sec in plan.sectors]
        bx0, by0, bx1, by1 = plan.bbox
        x0, x1 = min(xs + [bx0]), max(xs + [bx1])
        y0, y1 = min(ys + [by0]), max(ys + [by1])
        sc = min(box.width() / (x1 - x0), box.height() / (y1 - y0))
        ox = box.x() + (box.width() - (x1 - x0) * sc) / 2
        oy = box.y() + (box.height() - (y1 - y0) * sc) / 2

        def pt(x: float, y: float) -> QPointF:
            return QPointF(ox + (x - x0) * sc, oy + (y1 - y) * sc)

        p.save()
        p.setClipRect(box)
        for sec in plan.sectors:
            hot = current is not None and sec.number == current.number
            p.setPen(QPen(QColor("#555555"), max(1, self.mm(0.15))))
            p.setBrush(QColor(229, 57, 53, 170) if hot else QColor(200, 200, 200, 90))
            a, b = pt(sec.x0, sec.y1), pt(sec.x1, sec.y0)
            p.drawRect(QRectF(a.x(), a.y(), b.x() - a.x(), b.y() - a.y()))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#0D47A1"), max(1, self.mm(0.3))))
        for o in plan.outlines:
            poly = QPolygonF([pt(x, y) for x, y in o.pts])
            p.drawPolygon(poly) if o.closed else p.drawPolyline(poly)
        p.restore()
