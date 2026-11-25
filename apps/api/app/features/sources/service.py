"""Sources: storing an upload, reading it back (detail, chunks, the original file, its preview), deleting it.
Indexing is the job queue's (app.features.jobs.worker)."""

import asyncio
import hashlib
import re
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.sources.ingest.isolation import ExtractFailed, preview_isolated
from app.features.sources.ingest.validation import IMAGE_FORMATS, RejectedFile, clean_image, sniff
from app.features.sources.models import Chunk, QuarantinedChunk, Source
from app.features.sources.schemas import ChunkOut
from app.platform.config import settings

OFFICE_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def display_name(raw: str | None) -> str:
    """The last path segment, without control characters: a label, never a path."""
    return re.sub(r"[\x00-\x1f\x7f]", "", (raw or "").replace("\\", "/").rsplit("/", 1)[-1])[-200:]


def store(data: bytes, kind: str) -> str:
    """Write the upload under a random name and return that name. Images are stored re-encoded."""
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex
    (settings.upload_dir / name).write_bytes(clean_image(data) if kind == "image" else data)
    return name


async def add_source(session: AsyncSession, data: bytes, filename: str | None, collection: str | None = None) -> Source:
    """Check the bytes, store them and insert the source, which is also its indexing job (status "indexing")."""
    name = display_name(filename)
    try:
        kind = sniff(data, name)
    except RejectedFile as e:
        raise HTTPException(422, str(e)) from None
    stored_as = await asyncio.to_thread(store, data, kind)
    source = Source(
        name=name,
        kind=kind,
        collection=collection,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        stored_as=stored_as,
    )
    session.add(source)
    try:
        await session.commit()
    except IntegrityError:  # sha256 is unique: the same file is already here
        (settings.upload_dir / stored_as).unlink()
        raise HTTPException(409, "This file has already been uploaded.") from None
    await session.refresh(source)
    return source


async def list_sources(session: AsyncSession) -> list[Source]:
    return list((await session.scalars(select(Source).order_by(Source.created_at.desc()))).all())


async def get_source(session: AsyncSession, source_id: uuid.UUID) -> Source:
    source = await session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found.")
    return source


async def set_collection(session: AsyncSession, source_id: uuid.UUID, collection: str | None) -> Source:
    source = await get_source(session, source_id)
    source.collection = collection
    await session.commit()
    return source


async def list_chunks(session: AsyncSession, source_id: uuid.UUID) -> list[ChunkOut]:
    """Stored chunk ids follow the document (inserted in order), so each quarantined chunk drops into its own
    position and the stored ones fill the rest."""
    await get_source(session, source_id)
    stored = (await session.scalars(select(Chunk).where(Chunk.source_id == source_id).order_by(Chunk.id))).all()
    held = await session.scalars(select(QuarantinedChunk).where(QuarantinedChunk.source_id == source_id))
    by_position = {q.position: ChunkOut(id=q.id, page=q.page, text=q.text, quarantined=True) for q in held}
    kept = (ChunkOut(id=c.id, page=c.page, text=c.text, quarantined=False) for c in stored)
    return [by_position.get(i) or next(kept) for i in range(len(stored) + len(by_position))]


def stored_file(source: Source) -> Path:
    """The stored original, never a path from the request."""
    path = settings.upload_dir / source.stored_as
    if not path.is_file():
        raise HTTPException(404, "The stored file is missing.")
    return path


def file_type(source: Source, download: bool) -> tuple[str, str]:
    """The media type and Content-Disposition to serve the original with. Word and Excel always download."""
    ext = source.name[source.name.rfind(".") :].lower()  # the upload gate checked it against KINDS
    if source.kind == "image":  # stored re-encoded in the format its extension names
        media_type = f"image/{IMAGE_FORMATS[ext].lower()}"
    else:
        media_type = OFFICE_TYPES.get(source.kind, "application/pdf")
    # RFC 6266: a plain-ASCII name as is, anything else only in filename*, which cannot break out of the header
    fallback = source.name if re.fullmatch(r"[\w .()-]+", source.name, re.ASCII) else f"file{ext}"
    kind = "inline" if source.kind in ("pdf", "image") and not download else "attachment"
    return media_type, f"{kind}; filename=\"{fallback}\"; filename*=UTF-8''{quote(source.name, safe='')}"


async def preview_html(session: AsyncSession, source_id: uuid.UUID) -> str:
    """Word and Excel as a plain, escaped HTML page, built in a child process; nothing from the file runs."""
    source = await get_source(session, source_id)
    if source.kind not in OFFICE_TYPES:
        raise HTTPException(404, "There is no preview for this kind of file.")
    try:
        return await preview_isolated(stored_file(source), source.kind)
    except (ExtractFailed, TimeoutError):
        raise HTTPException(422, "This file could not be shown.") from None


async def delete_source(session: AsyncSession, source_id: uuid.UUID) -> None:
    stored_as = await session.scalar(delete(Source).where(Source.id == source_id).returning(Source.stored_as))
    if stored_as is None:
        raise HTTPException(404, "Source not found.")
    await session.commit()  # its chunks, quarantined too, go with it (ON DELETE CASCADE)
    (settings.upload_dir / stored_as).unlink(missing_ok=True)
