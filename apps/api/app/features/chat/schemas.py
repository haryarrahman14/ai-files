import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.platform.config import settings

TITLE_CHARS = 60


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    preview: str | None
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations: list[dict]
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


class Rename(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_CHARS)]
