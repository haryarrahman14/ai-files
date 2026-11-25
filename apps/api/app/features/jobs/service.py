"""The job monitor's reads and actions over the indexing queue: jobs by state, counts, hourly activity, cancel."""

import uuid
from datetime import timedelta
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.features.jobs.models import IndexAttempt
from app.features.jobs.schemas import AttemptOut, JobOut, SummaryOut
from app.features.jobs.worker import CLAIM_STALE, UNCLAIMED
from app.features.sources.models import Source

DONE_WINDOW = timedelta(hours=24)
LIST_LIMIT = 100  # ponytail: no paging; the newest 100 per state is what a person looks at

finished_ok = (
    select(func.max(IndexAttempt.finished_at))
    .where(IndexAttempt.source_id == Source.id, IndexAttempt.outcome == "succeeded")
    .scalar_subquery()
)
STATES = {  # state -> (filter, order)
    "active": (Source.status == "indexing", Source.created_at),
    "failed": (Source.status == "failed", Source.created_at.desc()),
    "done": ((Source.status == "indexed") & (finished_ok > func.now() - DONE_WINDOW), finished_ok.desc()),
}


async def list_jobs(session: AsyncSession, state: Literal["active", "failed", "done"]) -> list[JobOut]:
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


async def summary(session: AsyncSession) -> SummaryOut:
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


async def activity(session: AsyncSession) -> dict[str, list[int]]:
    """Finished attempts per hour over the last 24 hours, oldest hour first."""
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


async def cancel(session: AsyncSession, source_id: uuid.UUID) -> Source:
    """Only a waiting (unclaimed) job can be cancelled; a running one raises 409."""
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
