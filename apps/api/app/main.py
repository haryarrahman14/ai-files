"""The FastAPI app: tables on startup, CORS for the web app only, then the feature routers."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.features.chat.router import router as chat_router
from app.features.health.router import router as health_router
from app.features.sources.router import router as sources_router
from app.platform.config import settings
from app.platform.db import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ponytail: create_all makes missing tables but never alters existing ones; add Alembic before the first
    # schema change that must keep data
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


def same_site_writes(request: Request) -> None:
    """A page on any other site can send a form POST here without a CORS preflight (an upload is one), which would
    let it plant documents in the knowledge base. Browsers always send Origin on such requests, so refuse a
    write whose Origin is not the web app. Requests without Origin (curl, tests) are not from a browser page."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin != settings.web_origin:
        raise HTTPException(403, "Cross-site request refused.")


app = FastAPI(title="AI Files", lifespan=lifespan, dependencies=[Depends(same_site_writes)])
for router in (health_router, sources_router, chat_router):
    app.include_router(router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.web_origin],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)
