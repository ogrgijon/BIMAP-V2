"""Root Project model."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, model_validator

from bimap.models.annotation import Annotation
from bimap.models.data_layer import DataLayer
from bimap.models.data_source import DataSource
from bimap.models.extension_template import ExtensionTemplate
from bimap.models.form_design import FormDesign
from bimap.models.keypoint import Keypoint
from bimap.models.layer import Layer
from bimap.models.live_layer import LiveLayer
from bimap.models.map_state import MapState
from bimap.models.pdf_layout import PDFLayout
from bimap.models.style import StylePreset
from bimap.models.symbol_palette import PaletteSymbol
from bimap.models.zone import Zone

DEFAULT_LAYER = "Default"


# Version of the .bimap layout. Files written before it existed have no tag
# and load as 0; every save stamps the current value.
#   2 — marker ``group`` normalised ("" → "Default"); version tag introduced.
CURRENT_SCHEMA_VERSION = 2


class Project(BaseModel):
    schema_version: int = 0    # 0 = file predates the version tag
    id: UUID = Field(default_factory=uuid4)
    name: str = "Untitled Project"
    file_path: str = ""        # serialized as string; empty = unsaved
    map_state: MapState = Field(default_factory=MapState)
    zones: list[Zone] = Field(default_factory=list)
    keypoints: list[Keypoint] = Field(default_factory=list)
    annotations: list[Annotation] = Field(default_factory=list)
    layers: list[Layer] = Field(default_factory=lambda: [Layer(name=DEFAULT_LAYER)])
    active_layer: str = DEFAULT_LAYER  # where new elements are drawn
    data_sources: list[DataSource] = Field(default_factory=list)
    data_layers: list[DataLayer] = Field(default_factory=list)
    pdf_layout: PDFLayout = Field(default_factory=PDFLayout)
    style_presets: list[StylePreset] = Field(default_factory=list)
    extension_library: list[ExtensionTemplate] = Field(default_factory=list)
    form_designs: list[FormDesign] = Field(default_factory=list)
    live_layers: list[LiveLayer] = Field(default_factory=list)
    template_id: str = ""      # project type the wizard started from ("" = blank)
    symbol_palette: list[PaletteSymbol] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    modified_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _complete_layers(self) -> "Project":
        self.ensure_layers()
        return self

    def ensure_layers(self) -> None:
        """Give every layer named by an element (and the default one) a Layer."""
        known = {layer.name for layer in self.layers}
        if DEFAULT_LAYER not in known:
            self.layers.insert(0, Layer(name=DEFAULT_LAYER))
            known.add(DEFAULT_LAYER)
        for element in (*self.zones, *self.keypoints, *self.annotations):
            if element.layer not in known:
                self.layers.append(Layer(name=element.layer))
                known.add(element.layer)

    @property
    def current_layer(self) -> str:
        """The active layer, or the default one if it no longer exists."""
        if any(layer.name == self.active_layer for layer in self.layers):
            return self.active_layer
        return DEFAULT_LAYER

    def layer_visible(self, name: str) -> bool:
        return next((layer.visible for layer in self.layers if layer.name == name), True)

    def is_shown(self, element: Zone | Keypoint | Annotation) -> bool:
        """An element is drawn only if both it and its layer are visible."""
        return element.visible and self.layer_visible(element.layer)

    def mark_modified(self) -> None:
        self.modified_at = datetime.now(timezone.utc)

    @property
    def path(self) -> Path | None:
        return Path(self.file_path) if self.file_path else None
