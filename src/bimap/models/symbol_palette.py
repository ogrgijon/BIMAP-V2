"""Project symbol palette: the ready-to-use markers a project owns."""

from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field


class PaletteSymbol(BaseModel):
    """One placeable marker preset (icon + colour + layer + form + defaults)."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    icon: str = "sym:ge_pin"        # Keypoint.icon value, e.g. "sym:el_pole"
    label: str = ""                 # display name; also the title of placed points
    color: str = "#E74C3C"
    icon_size: int = Field(default=14, ge=8, le=40)
    layer: str = "Default"
    group: str = "Default"          # section shown in the palette
    form_design_id: str = ""        # UUID str of a FormDesign, or ""
    extension_html: str = ""        # viewer given to placed markers, or ""
    extension_name: str = ""
    metadata: dict[str, str] = Field(default_factory=dict)  # default attributes
