"""Extension template model for the MerekaiBIMAP extension library."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ExtensionTemplate(BaseModel):
    """A named, reusable native viewer (a panel spec) stored in the project library."""

    id: UUID = Field(default_factory=uuid4)
    name: str = "My Viewer"
    description: str = ""
    html: str = ""         # panel spec JSON (see engine/panel_spec.py); old files hold HTML, never run
