"""The FastAPI app: the indexing sweep, CORS for the web app only, the same-site write check, then the feature
routers. Tables: `make migrate`.

Layout: app/platform holds what every feature shares (config, db, llm, tracing, security, rate limit);
app/features/<feature> holds router.py (HTTP), schemas.py (request/response models), models.py (tables) and
service.py (the work). sources/ingest is the per-file pipeline; jobs owns the indexing queue and its worker.
"""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.features.chat.router import messages_router
from app.features.chat.router import router as chat_router
from app.features.health.router import router as health_router
from app.features.jobs.router import router as jobs_router
from app.features.jobs.worker import run_pending
from app.features.sources.router import router as sources_router
from app.platform.config import settings
from app.platform.db import engine
from app.platform.llm import get_llm
from app.platform.security import same_site_writes
from app.platform.tracing import flush as flush_traces

log = logging.getLogger("app")
SWEEP_EVERY = 30  # seconds


async def sweep() -> None:
    """Picks up sources stranded by a crash or retried after a model outage; the first pass runs at startup."""
    # ponytail: in-process sweep, one worker per API process; move to a separate worker process when indexing
    # load needs it
    while True:
        try:
            await run_pending(get_llm())
        except Exception:
            log.warning("indexing sweep failed", exc_info=True)
        await asyncio.sleep(SWEEP_EVERY)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(sweep())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    await engine.dispose()
    flush_traces()


app = FastAPI(title="AI Files", lifespan=lifespan, dependencies=[Depends(same_site_writes)])
for router in (health_router, sources_router, jobs_router, chat_router, messages_router):
    app.include_router(router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
