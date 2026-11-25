"""The job monitor over the indexing queue: jobs by state with their attempt history, counts, retry all, cancel."""

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks

from app.features.jobs import service
from app.features.jobs.schemas import JobOut, SummaryOut
from app.features.jobs.worker import requeue, run_pending
from app.features.sources.models import Source
from app.features.sources.schemas import SourceOut
from app.platform.db import Db
from app.platform.llm import LLMDep

router = APIRouter(tags=["jobs"])


@router.get("/jobs", response_model=list[JobOut])
async def list_jobs(state: Literal["active", "failed", "done"], session: Db):
    return await service.list_jobs(session, state)


@router.get("/jobs/summary", response_model=SummaryOut)
async def summary(session: Db):
    return await service.summary(session)


@router.get("/jobs/activity")
async def activity(session: Db) -> dict[str, list[int]]:
    """Finished attempts per hour over the last 24 hours, oldest hour first: the sparklines on the summary cards."""
    return await service.activity(session)


@router.post("/jobs/retry-failed", status_code=202)
async def retry_failed(tasks: BackgroundTasks, session: Db, llm: LLMDep) -> dict[str, int]:
    """Every failed source back in the queue, from scratch, like a reindex of each."""
    sources = await requeue(session, Source.status == "failed")
    if sources:
        tasks.add_task(run_pending, llm, [s.id for s in sources])
    return {"count": len(sources)}


@router.post("/sources/{source_id}/cancel", response_model=SourceOut)
async def cancel(source_id: uuid.UUID, session: Db) -> Source:
    """Take a waiting job out of the queue; it ends as failed and no worker claims it again. A running one is left
    alone (409): stopping it halfway would need the worker to check in."""
    return await service.cancel(session, source_id)
