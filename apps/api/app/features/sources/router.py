"""Sources: upload, list, detail, chunks, the original file, its preview, reindex, delete."""

import asyncio
import hashlib
import html
import re
import uuid
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.sources.models import Chunk, QuarantinedChunk, Source
from app.features.sources.service import ExtractFailed, preview_isolated, run_pending, store
from app.features.sources.validation import IMAGE_FORMATS, RejectedFile, sniff
from app.platform.config import settings
from app.platform.db import get_session
from app.platform.llm import get_llm

router = APIRouter(prefix="/sources", tags=["sources"])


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


OFFICE_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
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


def display_name(raw: str | None) -> str:
    """The last path segment, without control characters: a label, never a path."""
    return re.sub(r"[\x00-\x1f\x7f]", "", (raw or "").replace("\\", "/").rsplit("/", 1)[-1])[-200:]


@router.post("", status_code=201, response_model=SourceOut)
async def upload(
    file: UploadFile,
    tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    llm=Depends(get_llm),
) -> Source:
    # ponytail: the whole body is spooled before this limit applies; cap the body size at the reverse proxy
    data = await file.read(settings.max_upload_bytes + 1)
    name = display_name(file.filename)
    try:
        kind = sniff(data, name)
    except RejectedFile as e:
        raise HTTPException(422, str(e)) from None
    stored_as = await asyncio.to_thread(store, data, kind)
    source = Source(name=name, kind=kind, size=len(data), sha256=hashlib.sha256(data).hexdigest(), stored_as=stored_as)
    session.add(source)
    try:
        await session.commit()
    except IntegrityError:  # sha256 is unique: the same file is already here
        (settings.upload_dir / stored_as).unlink()
        raise HTTPException(409, "This file has already been uploaded.") from None
    await session.refresh(source)
    tasks.add_task(run_pending, llm)  # the row is the job; the sweep in app.main also picks it up
    return source


@router.get("", response_model=list[SourceOut])
async def list_sources(session: AsyncSession = Depends(get_session)):
    return (await session.scalars(select(Source).order_by(Source.created_at.desc()))).all()


async def get_source(source_id: uuid.UUID, session: AsyncSession) -> Source:
    source = await session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found.")
    return source


@router.get("/{source_id}", response_model=SourceOut)
async def source_detail(source_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> Source:
    return await get_source(source_id, session)


@router.get("/{source_id}/chunks", response_model=list[ChunkOut])
async def list_chunks(source_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    """Stored and quarantined chunks in document order. Stored chunk ids follow the document (inserted in order), so
    each quarantined chunk drops into its own position and the stored ones fill the rest."""
    await get_source(source_id, session)
    stored = (await session.scalars(select(Chunk).where(Chunk.source_id == source_id).order_by(Chunk.id))).all()
    held = await session.scalars(select(QuarantinedChunk).where(QuarantinedChunk.source_id == source_id))
    by_position = {q.position: ChunkOut(id=q.id, page=q.page, text=q.text, quarantined=True) for q in held}
    kept = (ChunkOut(id=c.id, page=c.page, text=c.text, quarantined=False) for c in stored)
    return [by_position.get(i) or next(kept) for i in range(len(stored) + len(by_position))]


def stored_file(source: Source):
    path = settings.upload_dir / source.stored_as
    if not path.is_file():
        raise HTTPException(404, "The stored file is missing.")
    return path


@router.get("/{source_id}/file")
async def source_file(
    request: Request, source_id: uuid.UUID, download: bool = False, session: AsyncSession = Depends(get_session)
):
    """The stored original, never a path from the request. Word and Excel always download."""
    return await shown(request, lambda: _file(source_id, download, session))


async def _file(source_id: uuid.UUID, download: bool, session: AsyncSession):
    source = await get_source(source_id, session)
    path = stored_file(source)
    ext = source.name[source.name.rfind(".") :].lower()  # the upload gate checked it against KINDS
    if source.kind == "image":  # stored re-encoded in the format its extension names
        media_type = f"image/{IMAGE_FORMATS[ext].lower()}"
    else:
        media_type = OFFICE_TYPES.get(source.kind, "application/pdf")
    # RFC 6266: a plain-ASCII name as is, anything else only in filename*, which cannot break out of the header
    fallback = source.name if re.fullmatch(r"[\w .()-]+", source.name, re.ASCII) else f"file{ext}"
    kind = "inline" if source.kind in ("pdf", "image") and not download else "attachment"
    disposition = f"{kind}; filename=\"{fallback}\"; filename*=UTF-8''{quote(source.name, safe='')}"
    return FileResponse(path, media_type=media_type, headers={**FILE_HEADERS, "Content-Disposition": disposition})


@router.get("/{source_id}/preview", response_class=HTMLResponse)
async def source_preview(request: Request, source_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    """Word and Excel as a plain, escaped HTML page, built in a child process; nothing from the file runs."""
    return await shown(request, lambda: _preview(source_id, session))


async def _preview(source_id: uuid.UUID, session: AsyncSession):
    source = await get_source(source_id, session)
    if source.kind not in OFFICE_TYPES:
        raise HTTPException(404, "There is no preview for this kind of file.")
    try:
        html = await preview_isolated(stored_file(source), source.kind)
    except (ExtractFailed, TimeoutError):
        raise HTTPException(422, "This file could not be shown.") from None
    return HTMLResponse(html, headers=PREVIEW_HEADERS)


@router.post("/{source_id}/reindex", status_code=202, response_model=SourceOut)
async def reindex(
    source_id: uuid.UUID,
    tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    llm=Depends(get_llm),
) -> Source:
    """Index the stored file again from scratch, e.g. after the embedding model changed."""
    reset = dict(status="indexing", attempts=0, claimed_at=None, error=None, chunks=0, quarantined=0)
    source = await session.scalar(update(Source).where(Source.id == source_id).values(**reset).returning(Source))
    if source is None:
        raise HTTPException(404, "Source not found.")
    await session.execute(delete(Chunk).where(Chunk.source_id == source_id))
    await session.execute(delete(QuarantinedChunk).where(QuarantinedChunk.source_id == source_id))
    await session.commit()
    tasks.add_task(run_pending, llm)
    return source


@router.delete("/{source_id}", status_code=204, response_class=Response)
async def delete_source(source_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> None:
    stored_as = await session.scalar(delete(Source).where(Source.id == source_id).returning(Source.stored_as))
    if stored_as is None:
        raise HTTPException(404, "Source not found.")
    await session.commit()  # its chunks, quarantined too, go with it (ON DELETE CASCADE)
    (settings.upload_dir / stored_as).unlink(missing_ok=True)
