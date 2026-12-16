"""Logic behind the Extensions window: ready-made forms, usage and progress.

A *form* collects data, the element stores it as metadata, and an *extension*
displays it.  Everything here is derived from project content; nothing extra is
persisted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from bimap.i18n import t
from bimap.engine.panel_spec import canonical
from bimap.models.extension_template import ExtensionTemplate
from bimap.models.form_design import FieldType, FormDesign, FormField

# (type, icon, English name), in the order the builder offers them
FIELD_KINDS: tuple[tuple[FieldType, str, str], ...] = (
    (FieldType.TEXT, "🔤", "Short text"),
    (FieldType.NUMBER, "🔢", "Number"),
    (FieldType.DROPDOWN, "📋", "Choice list"),
    (FieldType.CHECKBOX, "✅", "Yes / No"),
    (FieldType.DATE, "📅", "Date"),
    (FieldType.TEXTAREA, "📝", "Long text"),
)

_SAMPLE_VALUES = {
    FieldType.TEXT: "Sample text",
    FieldType.NUMBER: "42",
    FieldType.CHECKBOX: "true",
    FieldType.DATE: "2026-01-15",
    FieldType.TEXTAREA: "Sample notes",
}


def field_kind(field_type: FieldType) -> tuple[str, str]:
    """Return ``(icon, English name)`` for *field_type*."""
    return next((icon, name) for kind, icon, name in FIELD_KINDS if kind == field_type)


def _field(label: str, kind: FieldType = FieldType.TEXT, *,
           options: Sequence[str] = (), default: str = "",
           required: bool = False) -> FormField:
    return FormField(label=t(label), field_type=kind, required=required,
                     options=[t(o) for o in options],
                     default_value=t(default) if default else "")


# key → (icon, English name, English description, field factory)
FORM_PRESETS: dict[str, tuple] = {
    "general": ("📇", "General Information",
                "Standard general-purpose information form for zones and keypoints.",
                lambda: [
                    _field("Name", required=True),
                    _field("Description", FieldType.TEXTAREA),
                    _field("Status", FieldType.DROPDOWN, default="Active",
                           options=("Active", "Inactive", "Pending", "Under Review")),
                    _field("Priority", FieldType.DROPDOWN, default="Medium",
                           options=("Low", "Medium", "High", "Critical")),
                    _field("Notes", FieldType.TEXTAREA),
                    _field("Tags"),
                    _field("Date", FieldType.DATE),
                ]),
    "inspection": ("🔍", "Inspection",
                   "Record a site visit: condition, date and who checked it.",
                   lambda: [
                       _field("Inspector", required=True),
                       _field("Date", FieldType.DATE),
                       _field("Condition", FieldType.DROPDOWN, default="Good",
                              options=("Good", "Fair", "Poor")),
                       _field("Score", FieldType.NUMBER),
                       _field("Needs repair", FieldType.CHECKBOX),
                       _field("Notes", FieldType.TEXTAREA),
                   ]),
    "incident": ("🚨", "Incident",
                 "Report a problem found on the map and how urgent it is.",
                 lambda: [
                     _field("What happened", FieldType.TEXTAREA, required=True),
                     _field("Date", FieldType.DATE),
                     _field("Priority", FieldType.DROPDOWN, default="Medium",
                            options=("Low", "Medium", "High", "Critical")),
                     _field("Resolved", FieldType.CHECKBOX),
                 ]),
}


def make_form(preset: str | None = None) -> FormDesign:
    """A blank form, or one built from ``FORM_PRESETS``."""
    if preset is None:
        return FormDesign(name=t("New Form"))
    _icon, name, description, fields = FORM_PRESETS[preset]
    return FormDesign(name=t(name), description=t(description), fields=fields())


def sample_metadata(form: FormDesign | None) -> dict[str, str]:
    """Example answers used to preview an extension."""
    if form is None:
        return {"Population": "1250", "Height": "18", "Status": t("Active")}
    values: dict[str, str] = {}
    for field in form.fields:
        if field.field_type == FieldType.DROPDOWN:
            value = field.default_value or (field.options[0] if field.options else "")
        else:
            value = field.default_value or t(_SAMPLE_VALUES[field.field_type])
        values[field.label] = value
    return values


def form_usage(form: FormDesign, elements: Sequence[Any]) -> int:
    form_id = str(form.id)
    return sum(1 for e in elements if getattr(e, "form_design_id", "") == form_id)


def extension_usage(template: ExtensionTemplate, elements: Sequence[Any]) -> int:
    """Elements holding a copy of *template* (matched by HTML, then by name)."""
    html = canonical(template.html)
    count = 0
    for element in elements:
        current = canonical(getattr(element, "extension_html", ""))
        if current and (current == html
                        or getattr(element, "extension_name", "") == template.name):
            count += 1
    return count


@dataclass(frozen=True)
class StudioProgress:
    """The four steps from an empty project to data shown on the map."""

    form_created: bool
    form_used: bool
    extension_created: bool
    extension_used: bool

    @property
    def steps(self) -> tuple[bool, ...]:
        return (self.form_created, self.form_used,
                self.extension_created, self.extension_used)

    @property
    def done(self) -> int:
        return sum(self.steps)


def studio_progress(forms: Sequence[FormDesign],
                    library: Sequence[ExtensionTemplate],
                    elements: Sequence[Any],
                    pending_form: bool = False,
                    pending_extension: bool = False) -> StudioProgress:
    """*pending_*: an assignment chosen in the window but not saved yet."""
    ids = {str(f.id) for f in forms}
    used_form = pending_form or any(
        getattr(e, "form_design_id", "") in ids for e in elements)
    used_ext = pending_extension or any(
        getattr(e, "extension_html", "") for e in elements)
    return StudioProgress(
        form_created=bool(forms),
        form_used=used_form,
        extension_created=bool(library) or used_ext,
        extension_used=used_ext,
    )
