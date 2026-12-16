"""Native data panels ("viewers"): a small declarative spec, no HTML or JS.

A panel is a JSON document stored as text in the element's ``extension_html``
field (the name is kept so older ``.bimap`` files keep loading). It only picks
*how* the element's data is drawn (a look, an optional title, which keys to
show); nothing in it is ever executed.

Projects made before panels became native hold the HTML of one of the built-in
viewers. Those are recognised by fingerprint and shown with the matching native
look. Any other legacy HTML is never run: :func:`parse_panel` returns ``None``
and the UI offers to replace it.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

Look = Literal["card", "table", "bars", "gauge", "line", "donut", "radar"]
LOOK_NAMES: tuple[str, ...] = ("card", "table", "bars", "gauge", "line", "donut", "radar")

# First 16 hex chars of SHA-256 of each stripped built-in HTML viewer (v2.1 and
# earlier) -> the native look that replaces it.
_LEGACY_HTML: dict[str, str] = {
    "7cad012faeda3696": "bars",
    "0bace68ae2ba4678": "card",
    "71aaf7a40f623cc6": "donut",
    "33ea9592f70adaab": "donut",
    "5e15bab3b88205af": "gauge",
    "43f9865e61e9ceb8": "line",
    "ec3c8368ff8b82d1": "line",
    "e56fdca7e4edcec9": "radar",
    "43452e148e0c14bd": "radar",
    "6956e54a39de4071": "table",
}

_MARKER = "bimap-panel"


class PanelSpec(BaseModel):
    """How one viewer draws the data of the element it is attached to."""

    panel: str = _MARKER
    version: int = 1
    look: Look = "card"
    title: str = ""                  # "" = the element's name
    keys: list[str] = Field(default_factory=list)   # [] = every numeric value
    min_value: float = 0.0           # gauge scale
    max_value: float = 100.0


def new_panel(look: str = "card") -> str:
    """Stored text of a fresh panel with *look* (unknown looks become a card)."""
    return dump_panel(PanelSpec(look=look if look in LOOK_NAMES else "card"))


def dump_panel(spec: PanelSpec) -> str:
    return json.dumps(spec.model_dump(), ensure_ascii=False, separators=(",", ":"))


def parse_panel(stored: str) -> PanelSpec | None:
    """The panel held by *stored*, or ``None`` if it is empty or unsupported."""
    text = (stored or "").strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict) and data.get("panel") == _MARKER:
                return PanelSpec.model_validate(data)
        except (ValueError, ValidationError):
            return None
        return None
    look = _LEGACY_HTML.get(hashlib.sha256(text.encode()).hexdigest()[:16])
    return PanelSpec(look=look) if look else None


def canonical(stored: str) -> str:
    """Stored text normalised so equal panels compare equal (legacy built-ins too)."""
    spec = parse_panel(stored)
    return dump_panel(spec) if spec else (stored or "").strip()


def is_unsupported(stored: str) -> bool:
    """True for old custom HTML/JS, which is kept in the file but never run."""
    return bool((stored or "").strip()) and parse_panel(stored) is None


def look_of(stored: str) -> str:
    spec = parse_panel(stored)
    return spec.look if spec else ""


def build_data_payload(element: Any, etype: str) -> dict:
    """Plain-data snapshot of an element: name, metadata, attributes, geometry."""
    all_metadata = dict(getattr(element, "metadata", {}) or {})
    hidden = set(getattr(element, "metadata_hidden", []) or [])

    attributes: dict[str, Any] = dict(all_metadata)
    for field in (
        "zone_type", "radius_m", "width_m", "height_m", "rotation_deg",
        "lat", "lon", "icon", "icon_color", "icon_size", "keynote_number",
    ):
        if hasattr(element, field):
            value = getattr(element, field)
            attributes[field] = value.value if hasattr(value, "value") else value

    payload: dict[str, Any] = {
        "type": etype,
        "id": str(getattr(element, "id", "")),
        "name": getattr(element, "name", "") or "",
        "group": getattr(element, "group", "") or "",
        "layer": getattr(element, "layer", "") or "",
        "metadata": {k: v for k, v in all_metadata.items() if k not in hidden},
        "attributes": attributes,
    }
    if etype == "keypoint":
        card = getattr(element, "info_card", None)
        if card is not None:
            payload["info_card"] = {
                "title": getattr(card, "title", "") or "",
                "subtitle": getattr(card, "subtitle", "") or "",
                "notes": getattr(card, "notes", "") or "",
                "link_url": getattr(card, "link_url", "") or "",
                "fields": [{"label": f.label, "value": f.value}
                           for f in getattr(card, "fields", [])],
            }
    return payload


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None


def numeric_series(payload: dict, keys: list[str] | None = None) -> list[tuple[str, float]]:
    """(label, number) for each numeric attribute, limited to *keys* if given."""
    attributes = payload.get("attributes") or payload.get("metadata") or {}
    wanted = [k for k in (keys or []) if k in attributes]
    names = wanted if keys else list(attributes)
    series = []
    for name in names:
        number = _to_float(attributes[name])
        if number is not None:
            series.append((str(name), number))
    return series


def table_rows(payload: dict, keys: list[str] | None = None) -> list[tuple[str, str]]:
    attributes = payload.get("attributes") or payload.get("metadata") or {}
    names = [k for k in keys if k in attributes] if keys else list(attributes)
    return [(str(k), str(attributes[k])) for k in names]
