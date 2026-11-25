import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    size: int
    status: str
    chunks: int
    quarantined: int
    error: str | None
    attempts: int
    created_at: datetime


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int  # unique per kind: a stored and a quarantined chunk may share an id
    page: int | None
    text: str
    quarantined: bool
