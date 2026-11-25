"""The job monitor over the indexing queue: jobs by state with their attempt history, counts, retry all, cancel."""

import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.sources.models import IndexAttempt, Source
from app.features.sources.router import SourceOut
from app.features.sources.service import CLAIM_STALE, STAGES, UNCLAIMED, requeue, run_pending
from app.platform.db import get_session
from app.platform.llm import get_llm

router = APIRouter(tags=["jobs"])
DONE_WINDOW = timedelta(hours=24)
LIST_LIMIT = 100  # ponytail: no paging; the newest 100 per state is what a person looks at

finished_ok = (
    select(func.max(IndexAttempt.finished_at))
    .where(IndexAttempt.source_id == Source.id, IndexAttempt.outcome == "succeeded")
    .scalar_subquery()
)
STATES = {
    "active": (Source.status == "indexing", Source.created_at),
    "failed": (Source.status == "failed", Source.created_at.desc()),
    "done": ((Source.status == "indexed") & (finished_ok > func.now() - DONE_WINDOW), finished_ok.desc()),
}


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


@router.get("/jobs", response_model=list[JobOut])
async def list_jobs(state: Literal["active", "failed", "done"], session: AsyncSession = Depends(get_session)):
    where, order = STATES[state]
    query = select(Source).where(where).order_by(order).limit(LIST_LIMIT).options(selectinload(Source.history))
    sources = (await session.scalars(query)).all()
    now = await session.scalar(select(func.now()))
    return [
        JobOut(
            id=s.id,
            name=s.name,
            kind=s.kind,
            status=s.status,
            error=s.error,
            created_at=s.created_at,
            running=s.status == "indexing" and s.claimed_at is not None and s.claimed_at >= now - CLAIM_STALE,
            attempts=[AttemptOut.model_validate(a) for a in s.history],
        )
        for s in sources
    ]


@router.get("/jobs/summary", response_model=SummaryOut)
async def summary(session: AsyncSession = Depends(get_session)):
    indexing = Source.status == "indexing"
    done = (Source.status == "indexed") & exists().where(
        IndexAttempt.source_id == Source.id,
        IndexAttempt.outcome == "succeeded",
        IndexAttempt.finished_at > func.now() - DONE_WINDOW,
    )
    counts = select(
        func.count().filter(indexing & UNCLAIMED),
        func.count().filter(indexing & ~UNCLAIMED),
        func.count().filter(Source.status == "failed"),
        func.count().filter(done),
    ).select_from(Source)
    waiting, running, failed, done_24h = (await session.execute(counts)).one()
    return SummaryOut(waiting=waiting, running=running, failed=failed, done_24h=done_24h)


@router.get("/jobs/activity")
async def activity(session: AsyncSession = Depends(get_session)) -> dict[str, list[int]]:
    """Finished attempts per hour over the last 24 hours, oldest hour first: the sparklines on the summary cards."""
    this_hour = func.date_trunc("hour", func.now())
    back = func.floor(func.extract("epoch", this_hour - func.date_trunc("hour", IndexAttempt.finished_at)) / 3600)
    rows = await session.execute(
        select(IndexAttempt.outcome, back, func.count())
        .where(
            IndexAttempt.outcome.in_(("succeeded", "failed")),
            IndexAttempt.finished_at >= this_hour - timedelta(hours=23),
        )
        .group_by(IndexAttempt.outcome, back)
    )
    out = {"done": [0] * 24, "failed": [0] * 24}
    for outcome, hours_ago, n in rows:
        out["done" if outcome == "succeeded" else "failed"][23 - int(hours_ago)] += n
    return out


@router.post("/jobs/retry-failed", status_code=202)
async def retry_failed(
    tasks: BackgroundTasks, session: AsyncSession = Depends(get_session), llm=Depends(get_llm)
) -> dict[str, int]:
    """Every failed source back in the queue, from scratch, like a reindex of each."""
    sources = await requeue(session, Source.status == "failed")
    if sources:
        tasks.add_task(run_pending, llm, [s.id for s in sources])
    return {"count": len(sources)}


@router.post("/sources/{source_id}/cancel", response_model=SourceOut)
async def cancel(source_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> Source:
    """Take a waiting job out of the queue; it ends as failed and no worker claims it again. A running one is left
    alone (409): stopping it halfway would need the worker to check in."""
    stop = (
        update(Source)
        .where(Source.id == source_id, Source.status == "indexing", UNCLAIMED)
        .values(status="failed", error="Cancelled.", claimed_at=None)
        .returning(Source)
    )
    source = await session.scalar(stop)
    if source is None:
        if await session.get(Source, source_id) is None:
            raise HTTPException(404, "Source not found.")
        raise HTTPException(409, "Only a job that is waiting can be cancelled.")
    await session.commit()
    return source
