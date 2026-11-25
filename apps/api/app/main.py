"""The FastAPI app: the indexing sweep, CORS for the web app only, then the feature routers. Tables: `make migrate`."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.features.chat.router import router as chat_router
from app.features.health.router import router as health_router
from app.features.sources.jobs import router as jobs_router
from app.features.sources.router import router as sources_router
from app.features.sources.service import run_pending
from app.platform.config import settings
from app.platform.db import engine
from app.platform.llm import get_llm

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


def same_site_writes(request: Request) -> None:
    """A page on any other site can send a form POST here without a CORS preflight (an upload is one), which would
    let it plant documents in the knowledge base. Browsers always send Origin on such requests, so refuse a
    write whose Origin is not the web app. Requests without Origin (curl, tests) are not from a browser page."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin != settings.web_origin:
        raise HTTPException(403, "Cross-site request refused.")


app = FastAPI(title="AI Files", lifespan=lifespan, dependencies=[Depends(same_site_writes)])
for router in (health_router, sources_router, jobs_router, chat_router):
    app.include_router(router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
