import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints

COLLECTION_CHARS = 40


def _label(value: object) -> object:
    """Whitespace runs become one space; a blank label means no collection."""
    return " ".join(value.split()) or None if isinstance(value, str) else value


# A source's optional collection label (e.g. "Garansi"), also used as a room's filter.
Collection = Annotated[Annotated[str, StringConstraints(max_length=COLLECTION_CHARS)] | None, BeforeValidator(_label)]


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    collection: str | None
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


class SourcePatch(BaseModel):
    collection: Collection  # null clears it
