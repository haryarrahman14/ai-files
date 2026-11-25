import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.features.sources.schemas import Collection
from app.platform.config import settings

TITLE_CHARS = 60


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    preview: str | None
    collection: str | None
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations: list[dict]
    feedback: str | None
    created_at: datetime


class Ask(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def _sensible(cls, v: str) -> str:
        v = v.replace("\x00", "").strip()
        if not v:
            raise ValueError("must not be empty")
        if len(v) > settings.max_message_chars:
            raise ValueError(f"must be at most {settings.max_message_chars} characters")
        return v


class RoomPatch(BaseModel):
    """Either field may be left out, and only the fields sent change (null clears the filter)."""

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_CHARS)] | None = None
    collection: Collection = None


class Feedback(BaseModel):
    value: Literal["up", "down"]
