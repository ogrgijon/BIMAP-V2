"""Keypoint (map pin / marker) domain model."""

from __future__ import annotations

from uuid import UUID, uuid4

import re

from pydantic import BaseModel, Field, field_validator

from bimap.models.zone import DataBinding, MetadataKeyBinding


DEFAULT_ICON_COLOR = "#E74C3C"
MIN_ICON_SIZE, MAX_ICON_SIZE = 4, 128
# "#rgb", "#rrggbb", "#aarrggbb" or a plain colour name such as "red".
_HEX_COLOR = re.compile(r"^(?:#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|[A-Za-z]{3,20})$")


class InfoCardField(BaseModel):
    label: str
    value: str


class InfoCard(BaseModel):
    title: str = ""
    subtitle: str = ""
    fields: list[InfoCardField] = Field(default_factory=list)
    image_path: str = ""        # local file path or URL
    link_url: str = ""
    notes: str = ""


class Keypoint(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    lat: float = 0.0
    lon: float = 0.0
    icon: str = "pin"           # built-in icon name or path to custom SVG/PNG
    icon_color: str = DEFAULT_ICON_COLOR
    icon_size: int = 14
    info_card: InfoCard = Field(default_factory=InfoCard)
    visible: bool = True
    data_binding: DataBinding | None = None
    group: str = "Default"
    layer: str = "Default"
    keynote_number: int | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
    metadata_hidden: list[str] = Field(default_factory=list)           # keys hidden from MerekaiBIMAP_DATA
    metadata_bindings: dict[str, MetadataKeyBinding] = Field(default_factory=dict)  # key → source binding
    extension_html: str = ""         # optional HTML5/CSS/JS viewer extension
    extension_name: str = ""         # display name of the assigned extension
    form_design_id: str = ""         # UUID str of the FormDesign linked to this keypoint

    # Lenient on purpose: odd values in old files are repaired, never rejected,
    # so every existing .bimap keeps loading.
    @field_validator("icon_color", mode="before")
    @classmethod
    def _repair_color(cls, value):
        if isinstance(value, str) and _HEX_COLOR.match(value.strip()):
            return value.strip()
        return DEFAULT_ICON_COLOR

    @field_validator("icon_size", mode="before")
    @classmethod
    def _clamp_size(cls, value):
        try:
            size = int(round(float(value)))
        except (TypeError, ValueError):
            return 14
        return max(MIN_ICON_SIZE, min(MAX_ICON_SIZE, size))

    @property
    def section(self) -> str:
        """Where the marker is filed: its explicit group, else its layer.

        ``group`` is a free-form sub-division that defaults to "Default"
        (or may be empty on older files); in that case the layer is the
        section. Not serialised, so existing files are unaffected.
        """
        return self.group if self.group and self.group != "Default" else self.layer

    @property
    def name(self) -> str:
        """Convenience alias for info_card.title."""
        return self.info_card.title

    @name.setter
    def name(self, value: str) -> None:
        self.info_card.title = value
