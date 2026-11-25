"""Sources: upload, list, detail, collection label, chunks, the original file, its preview, reindex, delete."""

import html
import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from app.features.jobs.worker import requeue, run_pending
from app.features.sources import service
from app.features.sources.models import Source
from app.features.sources.schemas import ChunkOut, Collection, SourceOut, SourcePatch
from app.platform.config import settings
from app.platform.db import Db
from app.platform.llm import LLMDep

router = APIRouter(prefix="/sources", tags=["sources"])

# the file opens in a sandbox: no scripts, no requests, so a crafted PDF or image cannot act as the app
FILE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; "
    "plugin-types application/pdf",
}
PREVIEW_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
}
NO_PREVIEW = """<!doctype html><meta charset="utf-8"><style>
:root{color-scheme:light dark;font:15px/1.5 -apple-system,system-ui,sans-serif;color:#6b6d76}
body{margin:0;min-height:100vh;display:grid;place-items:center;text-align:center;padding:24px;box-sizing:border-box}
b{display:block;color:CanvasText;font-weight:600;margin-bottom:4px}</style>
<div><b>No preview</b>{reason}</div>"""


async def shown(request: Request, make):
    """The file and preview endpoints open inside a frame: there an error is a calm page, not raw JSON."""
    try:
        return await make()
    except HTTPException as e:
        if "text/html" not in request.headers.get("accept", ""):
            raise
        page = NO_PREVIEW.replace("{reason}", html.escape(str(e.detail)))
        return HTMLResponse(page, status_code=e.status_code, headers=PREVIEW_HEADERS)


@router.post("", status_code=201, response_model=SourceOut)
async def upload(
    file: UploadFile,
    tasks: BackgroundTasks,
    session: Db,
    llm: LLMDep,
    collection: Annotated[Collection, Form()] = None,
) -> Source:
    # ponytail: the whole body is spooled before this limit applies; cap the body size at the reverse proxy
    data = await file.read(settings.max_upload_bytes + 1)
    source = await service.add_source(session, data, file.filename, collection)
    tasks.add_task(run_pending, llm, [source.id])  # the row is the job; the sweep in app.main also picks it up
    return source


@router.get("", response_model=list[SourceOut])
async def list_sources(session: Db):
    return await service.list_sources(session)


@router.get("/{source_id}", response_model=SourceOut)
async def source_detail(source_id: uuid.UUID, session: Db) -> Source:
    return await service.get_source(session, source_id)


@router.patch("/{source_id}", response_model=SourceOut)
async def update_source(source_id: uuid.UUID, body: SourcePatch, session: Db) -> Source:
    """Set or clear the collection label. Its chunks are not touched: the filter joins on the source."""
    return await service.set_collection(session, source_id, body.collection)


@router.get("/{source_id}/chunks", response_model=list[ChunkOut])
async def list_chunks(source_id: uuid.UUID, session: Db):
    """Stored and quarantined chunks in document order. Stored chunk ids follow the document (inserted in order), so
    each quarantined chunk drops into its own position and the stored ones fill the rest."""
    return await service.list_chunks(session, source_id)


@router.get("/{source_id}/file")
async def source_file(request: Request, source_id: uuid.UUID, session: Db, download: bool = False):
    """The stored original, never a path from the request. Word and Excel always download."""

    async def make():
        source = await service.get_source(session, source_id)
        path = service.stored_file(source)
        media_type, disposition = service.file_type(source, download)
        return FileResponse(path, media_type=media_type, headers={**FILE_HEADERS, "Content-Disposition": disposition})

    return await shown(request, make)


@router.get("/{source_id}/preview", response_class=HTMLResponse)
async def source_preview(request: Request, source_id: uuid.UUID, session: Db):
    """Word and Excel as a plain, escaped HTML page, built in a child process; nothing from the file runs."""

    async def make():
        return HTMLResponse(await service.preview_html(session, source_id), headers=PREVIEW_HEADERS)

    return await shown(request, make)


@router.post("/{source_id}/reindex", status_code=202, response_model=SourceOut)
async def reindex(source_id: uuid.UUID, tasks: BackgroundTasks, session: Db, llm: LLMDep) -> Source:
    """Index the stored file again from scratch, e.g. after the embedding model changed."""
    sources = await requeue(session, Source.id == source_id)
    if not sources:
        raise HTTPException(404, "Source not found.")
    tasks.add_task(run_pending, llm, [source_id])
    return sources[0]


@router.delete("/{source_id}", status_code=204, response_class=Response)
async def delete_source(source_id: uuid.UUID, session: Db) -> None:
    await service.delete_source(session, source_id)
