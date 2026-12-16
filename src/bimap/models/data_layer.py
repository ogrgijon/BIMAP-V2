"""DataLayer model — a visual overlay driven by a DataSource."""

from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field


class ColorRule(BaseModel):
    """From ``threshold`` upwards the marker takes ``color`` (until a higher threshold applies)."""

    threshold: float = 0.0
    color: str = "#22c55e"


MARKER_SHAPES = ("circle", "square", "diamond", "triangle")

FILTER_OPS = ("=", "≠", "contains", ">", "≥", "<", "≤", "empty", "not empty")


def _num(value: object) -> float | None:
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        return None


class LayerFilter(BaseModel):
    """One condition a row must meet to be drawn (all conditions of a layer must hold)."""

    column: str = ""
    op: str = "="
    value: str = ""

    def matches(self, row: dict) -> bool:
        cell = row.get(self.column)
        text = "" if cell is None else str(cell).strip()
        if self.op == "empty":
            return text == ""
        if self.op == "not empty":
            return text != ""
        if self.op == "contains":
            return self.value.lower() in text.lower()
        a, b = _num(text), _num(self.value)
        if self.op in (">", "≥", "<", "≤"):
            if a is None or b is None:
                return False
            return {">": a > b, "≥": a >= b, "<": a < b, "≤": a <= b}[self.op]
        same = (a == b) if a is not None and b is not None else text.lower() == self.value.strip().lower()
        return same if self.op == "=" else not same


class DataLayer(BaseModel):
    """Visual overlay that renders rows fetched by a registered DataSource.

    Created automatically when a DataSource is added.  Any row that contains
    ``_lat``/``_lon`` is drawn as a dot; rows with ``_coordinates`` +
    ``_geom_type`` are drawn as points, lines, or polygons.  Rows with no
    geographic fields are silently skipped.

    Attributes
    ----------
    id:
        Stable UUID string for this data layer.
    name:
        Display name shown in the Layers panel.
    source_id:
        UUID string of the linked :class:`~bimap.models.data_source.DataSource`.
    visible:
        Whether the layer is currently shown on the canvas.
    opacity:
        Layer transparency (0.0 = fully transparent, 1.0 = fully opaque).
    icon_color:
        Hex colour used for dots, lines and polygon strokes.
    icon_size:
        Radius (px) of point markers; line/stroke width scales with it.
    label_column:
        Optional column name whose value is drawn next to each point marker.
        Leave blank to draw no labels.
    """

    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = "Data Layer"
    source_id: str = ""            # UUID str of the linked DataSource
    visible: bool = True
    opacity: float = 1.0           # layer opacity (0.0 = transparent, 1.0 = opaque)
    icon_color: str = "#3b82f6"    # blue
    icon_size: int = 10
    label_column: str = ""         # column to use as map label (optional)
    label_template: str = ""       # e.g. "{tmp} °C · {título}"; overrides label_column when set
    tooltip_template: str = ""     # hover text, e.g. "{estacion}\nNO₂: {no2}"; blank = automatic
    show_labels: bool = True       # draw the label next to each marker
    icon: str = "circle"           # one of MARKER_SHAPES, or a short text/emoji drawn on a disc
    color_column: str = ""         # numeric column that drives the colour (blank = fixed colour)
    color_rules: list[ColorRule] = Field(default_factory=list)   # thresholds, any order
    color_categories: dict[str, str] = Field(default_factory=dict)   # text value → colour (wins over rules)
    filters: list[LayerFilter] = Field(default_factory=list)     # only rows meeting all are drawn

    def accepts(self, row: dict) -> bool:
        """True when *row* passes every filter (always True without filters)."""
        return all(f.matches(row) for f in self.filters if f.column)

    def color_for(self, row: dict) -> str:
        """Colour of *row*: the rule with the highest threshold not above its value, else icon_color."""
        if self.color_column and self.color_categories:
            return self.color_categories.get(str(row.get(self.color_column, "")).strip(), self.icon_color)
        if not self.color_column or not self.color_rules:
            return self.icon_color
        try:
            value = float(str(row.get(self.color_column, "")).replace(",", "."))
        except ValueError:
            return self.icon_color
        chosen = None
        for rule in self.color_rules:
            if rule.threshold <= value and (chosen is None or rule.threshold >= chosen.threshold):
                chosen = rule
        return chosen.color if chosen else self.icon_color

    @staticmethod
    def _fill(template: str, row: dict) -> str:
        class _Blank(dict):
            def __missing__(self, key: str) -> str:
                return ""
        try:
            return template.replace("\\n", "\n").format_map(_Blank(row)).strip()
        except (ValueError, IndexError, AttributeError):
            return ""

    def label_for(self, row: dict) -> str:
        """Text drawn next to the marker of *row*."""
        if self.label_template:
            return self._fill(self.label_template, row)
        return str(row.get(self.label_column, "")) if self.label_column else ""

    def tooltip_for(self, row: dict) -> str:
        """Hover text of *row* ("" when no template is set: the caller picks a default)."""
        return self._fill(self.tooltip_template, row) if self.tooltip_template else ""
