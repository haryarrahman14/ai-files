import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.features.jobs.worker import STAGES


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    stage: str  # one of STAGES, or "done"
    outcome: str  # running | succeeded | retrying | failed
    error: str | None
    timings: dict[str, int]  # ms per stage reached, in pipeline order
    started_at: datetime
    finished_at: datetime | None

    @field_validator("timings")
    @classmethod
    def in_pipeline_order(cls, timings: dict[str, int]) -> dict[str, int]:
        return {stage: timings[stage] for stage in STAGES if stage in timings}  # JSONB does not keep key order


class JobOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    status: str
    error: str | None
    created_at: datetime
    running: bool  # a worker holds a fresh claim on it
    attempts: list[AttemptOut]  # newest first


class SummaryOut(BaseModel):
    waiting: int
    running: int
    failed: int
    done_24h: int
