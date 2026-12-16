"""Preset helpers: drag-and-drop payloads, placing presets, importing packs.

Pure logic (no widgets) so it can be unit-tested headlessly.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass, field

from bimap.engine.project_templates import TemplateOptions, build_project
from bimap.models.form_design import FormDesign
from bimap.models.keypoint import Keypoint
from bimap.models.project import Project
from bimap.models.symbol_palette import PaletteSymbol

PRESET_MIME = "application/x-bimap-preset"
KIND_MARKER = "marker"
KIND_STYLE = "style"

# Metadata keys the app maintains itself; never copied into a preset.
_AUTO_META = {"lat", "lon"}


# ── Drag-and-drop payload ─────────────────────────────────────────────────────

def encode_preset(kind: str, key: str) -> str:
    return json.dumps({"kind": kind, "key": key})


def decode_preset(text: str) -> tuple[str, str] | None:
    try:
        data = json.loads(text)
        kind, key = str(data["kind"]), str(data["key"])
    except (ValueError, KeyError, TypeError):
        return None
    return (kind, key) if kind in (KIND_MARKER, KIND_STYLE) and key else None


# ── Marker presets ────────────────────────────────────────────────────────────

def apply_preset_to_keypoint(kp: Keypoint, preset: PaletteSymbol) -> Keypoint:
    """Copy a preset's look and defaults onto *kp* (position is untouched)."""
    kp.icon = preset.icon
    kp.icon_color = preset.color
    kp.icon_size = preset.icon_size
    kp.layer = preset.layer
    kp.group = preset.group
    kp.form_design_id = preset.form_design_id
    kp.extension_html = preset.extension_html
    kp.extension_name = preset.extension_name
    if preset.label:
        kp.info_card.title = preset.label
    for key, value in preset.metadata.items():
        kp.metadata[key] = value
    return kp


def apply_form_defaults(kp: Keypoint, forms: list[FormDesign]) -> None:
    """Give *kp* every field of its form, so its viewer has data from the start."""
    form = next((f for f in forms if str(f.id) == kp.form_design_id), None)
    for item in form.fields if form else ():
        kp.metadata.setdefault(item.label, item.default_value)


def keypoint_from_preset(preset: PaletteSymbol, lat: float, lon: float) -> Keypoint:
    return apply_preset_to_keypoint(Keypoint(lat=lat, lon=lon), preset)


def preset_from_keypoint(kp: Keypoint, label: str = "") -> PaletteSymbol:
    """Capture a placed keypoint as a new preset."""
    return PaletteSymbol(
        icon=kp.icon if kp.icon != "pin" else "sym:ge_pin",
        label=label or kp.info_card.title,
        color=kp.icon_color,
        icon_size=kp.icon_size,
        layer=kp.layer,
        group=kp.section,
        form_design_id=kp.form_design_id,
        extension_html=kp.extension_html,
        extension_name=kp.extension_name,
        metadata={k: v for k, v in kp.metadata.items() if k not in _AUTO_META},
    )


# ── Preset packs (project-type templates merged into an existing project) ─────

@dataclass
class MergeResult:
    added: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.added.values())


LIST_ATTRS = ("layers", "form_designs", "symbol_palette", "style_presets")


def snapshot_lists(project: Project) -> dict[str, list]:
    """Deep copies of the lists a pack can extend."""
    return {attr: deepcopy(getattr(project, attr)) for attr in LIST_ATTRS}


def merge_template_into(lists: dict[str, list], template_id: str,
                        language: str | None = None,
                        only_icon: str | None = None) -> MergeResult:
    """Add a template's layers, forms, markers and styles to *lists* in place.

    Existing items win: layers and forms match by name, markers by
    (icon, label) and styles by name, so importing a pack twice is a no-op.
    With *only_icon*, just that marker is added, plus the layer and form it uses.
    """
    src = build_project(template_id, TemplateOptions(language=language))
    result = MergeResult({a: 0 for a in LIST_ATTRS})
    if only_icon is not None:
        src.symbol_palette = [p for p in src.symbol_palette if p.icon == only_icon]
        used_layers = {p.layer for p in src.symbol_palette}
        used_forms = {p.form_design_id for p in src.symbol_palette}
        src.layers = [lyr for lyr in src.layers if lyr.name in used_layers]
        src.form_designs = [f for f in src.form_designs if str(f.id) in used_forms]
        src.style_presets = []

    layer_names = {lyr.name for lyr in lists["layers"]}
    for lyr in src.layers:
        if lyr.name not in layer_names:
            lists["layers"].append(deepcopy(lyr))
            layer_names.add(lyr.name)
            result.added["layers"] += 1

    form_ids: dict[str, str] = {}
    by_name = {f.name: f for f in lists["form_designs"]}
    for form in src.form_designs:
        existing = by_name.get(form.name)
        if existing:
            form_ids[str(form.id)] = str(existing.id)
        else:
            lists["form_designs"].append(deepcopy(form))
            by_name[form.name] = form
            form_ids[str(form.id)] = str(form.id)
            result.added["form_designs"] += 1

    have = {(p.icon, p.label) for p in lists["symbol_palette"]}
    for preset in src.symbol_palette:
        if (preset.icon, preset.label) in have:
            continue
        new = deepcopy(preset)
        new.form_design_id = form_ids.get(new.form_design_id, "")
        lists["symbol_palette"].append(new)
        have.add((new.icon, new.label))
        result.added["symbol_palette"] += 1

    style_names = {s.name for s in lists["style_presets"]}
    for style in src.style_presets:
        if style.name not in style_names:
            lists["style_presets"].append(deepcopy(style))
            style_names.add(style.name)
            result.added["style_presets"] += 1
    return result
