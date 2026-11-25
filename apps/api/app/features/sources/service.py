"""Storing an upload and indexing it, queued in the sources table: extract (own process) -> chunk -> guard -> embed."""

import asyncio
import json
import logging
import sys
import uuid
from datetime import timedelta
from pathlib import Path

from openai import APIError
from sqlalchemy import Row, func, or_, select, update

from app.features.sources.chunking import chunk
from app.features.sources.guard import is_instruction
from app.features.sources.models import Chunk, QuarantinedChunk, Source
from app.features.sources.validation import clean_image
from app.platform.config import settings
from app.platform.db import Session

log = logging.getLogger("app.sources")

API_ROOT = Path(__file__).resolve().parents[3]  # where `python -m app...` resolves
EXTRACT_TIMEOUT = 120  # seconds; the OCR models alone take ~9 s to load
EMBED_BATCH = 64
PARSERS = asyncio.Semaphore(2)  # each parser is its own process (OCR loads its models); never more than two
GUARDS = asyncio.Semaphore(4)  # guard questions in flight at once, across all uploads
MAX_ATTEMPTS = 3  # model-server failures are retried this many times in all; unreadable files are not retried
# A claim older than this belongs to a dead worker. Must outlast one attempt: the parser timeout plus the guard and
# embedding calls.
# ponytail: fixed window, so an attempt that runs longer is taken over and retried; add a heartbeat that refreshes
# claimed_at if large files ever take that long
CLAIM_STALE = timedelta(minutes=10)


class ExtractFailed(Exception):
    """The parser process exited with an error; its stderr tail is the message (logged, never shown)."""


class NoText(Exception):
    """The file parsed, but holds no text to index."""


def store(data: bytes, kind: str) -> str:
    """Write the upload under a random name and return that name. Images are stored re-encoded."""
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex
    (settings.upload_dir / name).write_bytes(clean_image(data) if kind == "image" else data)
    return name


async def extract_isolated(path: Path, kind: str) -> list[tuple[int | None, str]]:
    """A hostile file can hang or crash only this child process, which is killed at the timeout."""
    # ponytail: no memory cap on the parser process; add setrlimit if hostile uploads become a real risk
    async with PARSERS:
        return [(page, text) for page, text in json.loads(await _run_parser("extract", path, kind))]


async def preview_isolated(path: Path, kind: str) -> str:
    """The HTML preview of a Word or Excel file, built in its own killable process like extraction."""
    async with PARSERS:
        return (await _run_parser("preview", path, kind)).decode()


async def _run_parser(module: str, path: Path, kind: str) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        f"app.features.sources.{module}",
        str(path),
        kind,
        cwd=API_ROOT,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(EXTRACT_TIMEOUT):
            out, err = await proc.communicate()
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    if proc.returncode:
        raise ExtractFailed(err.decode(errors="replace")[-1000:])
    return out


async def run_pending(llm) -> None:
    """Give every claimable source one indexing attempt. The sources table is the queue: status "indexing" is a job."""
    seen: list[uuid.UUID] = []  # a released claim is claimable again at once; one attempt per call
    while job := await _claim(seen):
        seen.append(job.id)
        await _attempt(job, llm)


async def _claim(seen: list[uuid.UUID]) -> Row | None:
    """One short transaction: SKIP LOCKED and the fresh claimed_at keep every other worker off this row."""
    claimable = (
        select(Source.id)
        .where(
            Source.status == "indexing",
            or_(Source.claimed_at.is_(None), Source.claimed_at < func.now() - CLAIM_STALE),
            Source.id.not_in(seen),
        )
        .order_by(Source.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    claim = (
        update(Source)
        .where(Source.id == claimable)
        .values(attempts=Source.attempts + 1, claimed_at=func.now())
        .returning(Source.id, Source.name, Source.kind, Source.stored_as, Source.attempts, Source.claimed_at)
    )
    async with Session() as session:
        job = (await session.execute(claim)).first()
        await session.commit()
    return job


async def _attempt(job: Row, llm) -> None:
    """Chunks (stored and quarantined) and the outcome commit together, and only while the claim is still ours: a
    failed, retried, deleted, reindexed or taken-over attempt leaves no chunks behind."""
    async with Session() as session:  # no connection is held while the file is parsed
        try:
            if job.attempts > MAX_ATTEMPTS:  # the earlier attempts died with their process
                raise RuntimeError("out of attempts")
            pieces = chunk(await extract_isolated(settings.upload_dir / job.stored_as, job.kind))
            if not pieces:
                raise NoText
            flagged = await asyncio.gather(*(_judge(llm, text) for _, text in pieces))
            kept = [piece for piece, bad in zip(pieces, flagged, strict=True) if not bad]
            texts = [f"{job.name}\n\n{text}" for _, text in kept]  # the file name often says what a chunk is about
            vectors = [
                v for i in range(0, len(texts), EMBED_BATCH) for v in await llm.embed(texts[i : i + EMBED_BATCH])
            ]
            session.add_all(
                Chunk(source_id=job.id, page=page, text=text, embedding=vector, embed_model=settings.embed_model)
                for (page, text), vector in zip(kept, vectors, strict=True)
            )
            session.add_all(
                QuarantinedChunk(source_id=job.id, position=i, page=page, text=text)
                for i, ((page, text), bad) in enumerate(zip(pieces, flagged, strict=True))
                if bad
            )
            await session.flush()
            values = {"status": "indexed", "chunks": len(kept), "quarantined": len(pieces) - len(kept)}
        except Exception as e:
            log.warning("indexing failed", extra={"source_id": str(job.id), "attempt": job.attempts}, exc_info=True)
            await session.rollback()
            if isinstance(e, ExtractFailed | NoText | TimeoutError) or job.attempts >= MAX_ATTEMPTS:
                values = {"status": "failed", "error": _reason(e)}
            else:  # model server down or anything unexpected: release the claim, a later run retries
                values = {"claimed_at": None}
        mine = update(Source).where(Source.id == job.id, Source.claimed_at == job.claimed_at).values(**values)
        if (await session.execute(mine)).rowcount:
            await session.commit()


async def _judge(llm, text: str) -> bool:
    async with GUARDS:
        return await is_instruction(llm, text)


def _reason(e: Exception) -> str:
    if isinstance(e, NoText):
        return "No readable text was found in this file."
    if isinstance(e, TimeoutError):
        return "Reading this file took too long."
    if isinstance(e, ExtractFailed):
        return "This file could not be read; it may be damaged."
    if isinstance(e, APIError):
        return "The model server did not respond after several tries."
    return "Indexing failed; try uploading the file again."
