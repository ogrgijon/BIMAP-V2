"""Column profiling and automatic colour ramps for tabular data rows.

Pure logic (no Qt) so it can be unit-tested and reused by the Data Studio dialog.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from bimap.models.data_layer import ColorRule

# Named colour ramps (low → high), usable for the "colour by column" shortcut.
RAMPS: dict[str, list[str]] = {
    "Traffic": ["#22c55e", "#eab308", "#ef4444"],
    "Heat": ["#fde68a", "#f97316", "#b91c1c"],
    "Ocean": ["#bae6fd", "#3b82f6", "#1e3a8a"],
    "Viridis": ["#440154", "#21908d", "#fde725"],
    "Purple": ["#e9d5ff", "#a855f7", "#581c87"],
}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?.*)?$")
_BOOL_WORDS = {"true", "false", "yes", "no", "si", "sí", "0", "1"}
HIST_BINS = 12


@dataclass
class ColumnProfile:
    name: str
    kind: str = "empty"            # number | text | date | bool | empty
    total: int = 0
    filled: int = 0
    distinct: int = 0
    minimum: float | None = None
    maximum: float | None = None
    mean: float | None = None
    histogram: list[int] = field(default_factory=list)
    top_values: list[tuple[str, int]] = field(default_factory=list)
    sample: str = ""

    @property
    def nulls(self) -> int:
        return self.total - self.filled

    @property
    def fill_ratio(self) -> float:
        return self.filled / self.total if self.total else 0.0


def to_number(value: Any) -> float | None:
    """Parse a cell as a number (accepts decimal comma); None if it is not numeric."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(" ", "")
    if not text:
        return None
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return None


def _is_blank(value: Any) -> bool:
    return value is None or str(value).strip() == ""


def profile_column(name: str, values: list[Any]) -> ColumnProfile:
    prof = ColumnProfile(name=name, total=len(values))
    filled = [v for v in values if not _is_blank(v)]
    prof.filled = len(filled)
    if not filled:
        return prof
    texts = [str(v).strip() for v in filled]
    prof.sample = texts[0]
    counts = Counter(texts)
    prof.distinct = len(counts)
    prof.top_values = counts.most_common(5)

    numbers = [to_number(v) for v in filled]
    numeric = [n for n in numbers if n is not None]
    lowered = {x.lower() for x in counts}
    if len(numeric) >= 0.9 * len(filled) and not lowered <= _BOOL_WORDS:
        prof.kind = "number"
        prof.minimum, prof.maximum = min(numeric), max(numeric)
        prof.mean = sum(numeric) / len(numeric)
        prof.histogram = _histogram(numeric, prof.minimum, prof.maximum)
    elif lowered <= _BOOL_WORDS:
        prof.kind = "bool"
    elif sum(1 for x in texts if _DATE_RE.match(x)) >= 0.9 * len(texts):
        prof.kind = "date"
    else:
        prof.kind = "text"
    return prof


def _histogram(numbers: list[float], lo: float, hi: float) -> list[int]:
    bins = [0] * HIST_BINS
    span = hi - lo
    for n in numbers:
        idx = HIST_BINS - 1 if span == 0 else min(HIST_BINS - 1, int((n - lo) / span * HIST_BINS))
        bins[idx] += 1
    return bins


def visible_columns(rows: list[dict]) -> list[str]:
    """Column names in first-seen order, hiding internal ``_geometry`` helpers."""
    seen: dict[str, None] = {}
    for row in rows[:500]:
        for key in row:
            if not str(key).startswith("_"):
                seen.setdefault(str(key), None)
    return list(seen)


def profile_rows(rows: list[dict], limit: int = 20000) -> list[ColumnProfile]:
    """One :class:`ColumnProfile` per visible column (rows beyond *limit* are ignored)."""
    sample = rows[:limit]
    return [profile_column(c, [r.get(c) for r in sample]) for c in visible_columns(rows)]


@dataclass
class GeometrySummary:
    points: int = 0
    lines: int = 0
    polygons: int = 0
    no_geometry: int = 0

    @property
    def mappable(self) -> int:
        return self.points + self.lines + self.polygons

    def describe(self) -> str:
        parts = []
        for count, label in ((self.points, "points"), (self.lines, "lines"),
                             (self.polygons, "polygons")):
            if count:
                parts.append(f"{count} {label}")
        return ", ".join(parts)


def summarize_geometry(rows: list[dict]) -> GeometrySummary:
    out = GeometrySummary()
    for row in rows:
        gtype = str(row.get("_geom_type", "")).lower()
        if "polygon" in gtype and row.get("_coordinates"):
            out.polygons += 1
        elif "line" in gtype and row.get("_coordinates"):
            out.lines += 1
        elif row.get("_lat") not in (None, "") and row.get("_lon") not in (None, ""):
            out.points += 1
        elif row.get("_coordinates"):
            out.points += 1
        else:
            out.no_geometry += 1
    return out


def _lerp_hex(a: str, b: str, t: float) -> str:
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def ramp_colors(ramp: list[str], steps: int) -> list[str]:
    """*steps* colours evenly sampled along *ramp*."""
    if steps <= 1:
        return [ramp[-1]] if ramp else ["#3b82f6"]
    out = []
    for i in range(steps):
        pos = i / (steps - 1) * (len(ramp) - 1)
        lo = min(int(pos), len(ramp) - 2)
        out.append(_lerp_hex(ramp[lo], ramp[lo + 1], pos - lo))
    return out


def auto_color_rules(values: list[Any], ramp: list[str], classes: int = 5,
                     method: str = "quantile") -> list[ColorRule]:
    """Colour rules that split *values* into *classes* bands.

    ``quantile`` puts about the same number of rows in each band; ``equal`` splits the
    value range evenly. The lowest rule starts at the minimum so every row is coloured.
    """
    nums = sorted(n for n in (to_number(v) for v in values) if n is not None)
    if not nums:
        return []
    classes = max(2, min(classes, 12))
    lo, hi = nums[0], nums[-1]
    if lo == hi:
        return [ColorRule(threshold=lo, color=ramp_colors(ramp, 2)[-1])]
    if method == "equal":
        edges = [lo + (hi - lo) * i / classes for i in range(classes)]
    else:
        edges = [nums[min(len(nums) - 1, int(len(nums) * i / classes))] for i in range(classes)]
    colors = ramp_colors(ramp, classes)
    rules: list[ColorRule] = []
    for edge, color in zip(edges, colors):
        edge = round(edge, 4)
        if rules and edge <= rules[-1].threshold:
            continue     # collapsed quantile band (many equal values)
        rules.append(ColorRule(threshold=edge, color=color))
    return rules


CATEGORY_COLORS = ["#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#a855f7", "#14b8a6",
                   "#ec4899", "#84cc16", "#f97316", "#06b6d4", "#8b5cf6", "#eab308"]
MAX_CATEGORIES = len(CATEGORY_COLORS)


def auto_categories(values: list[Any], previous: dict[str, str] | None = None) -> dict[str, str]:
    """Colour per distinct text value (most frequent first, at most 12); keeps colours in *previous*."""
    counts = Counter(str(v).strip() for v in values if not _is_blank(v))
    out: dict[str, str] = {}
    free = [c for c in CATEGORY_COLORS if c not in (previous or {}).values()] or CATEGORY_COLORS
    for i, (value, _n) in enumerate(counts.most_common(MAX_CATEGORIES)):
        out[value] = (previous or {}).get(value) or free[i % len(free)]
    return out


def filter_rows(rows: list[dict], columns: list[str], text: str) -> list[int]:
    """Indices of rows whose visible cells contain *text* (case-insensitive)."""
    needle = text.strip().lower()
    if not needle:
        return list(range(len(rows)))
    return [i for i, row in enumerate(rows)
            if any(needle in str(row.get(c, "")).lower() for c in columns)]
