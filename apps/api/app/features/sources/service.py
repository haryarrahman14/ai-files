"""Storing an upload and indexing it: extract (in its own process) -> chunk -> guard -> embed -> store."""

import asyncio
import json
import logging
import sys
import uuid
from pathlib import Path

from sqlalchemy import update

from app.features.sources.chunking import chunk
from app.features.sources.guard import is_instruction
from app.features.sources.models import Chunk, Source
from app.features.sources.validation import clean_image
from app.platform.config import settings
from app.platform.db import Session

log = logging.getLogger("app.sources")

API_ROOT = Path(__file__).resolve().parents[3]  # where `python -m app...` resolves
EXTRACT_TIMEOUT = 120  # seconds; the OCR models alone take ~9 s to load
EMBED_BATCH = 64
PARSERS = asyncio.Semaphore(2)  # each parser is its own process (OCR loads its models); never more than two
GUARDS = asyncio.Semaphore(4)  # guard questions in flight at once, across all uploads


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
        return await _run_parser(path, kind)


async def _run_parser(path: Path, kind: str) -> list[tuple[int | None, str]]:
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.features.sources.extract",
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
    return [(page, text) for page, text in json.loads(out)]


async def index_source(source_id: uuid.UUID, llm) -> None:
    """Background task after the 201. Any failure marks the source failed with a short reason."""
    async with Session() as session:
        source = await session.get(Source, source_id)
    if source is None:  # deleted before indexing started
        return
    async with Session() as session:  # no connection is held while the file is parsed
        try:
            pieces = chunk(await extract_isolated(settings.upload_dir / source.stored_as, source.kind))
            if not pieces:
                raise NoText
            flagged = await asyncio.gather(*(_judge(llm, text) for _, text in pieces))
            kept = [piece for piece, bad in zip(pieces, flagged, strict=True) if not bad]
            texts = [text for _, text in kept]
            vectors = [
                v for i in range(0, len(texts), EMBED_BATCH) for v in await llm.embed(texts[i : i + EMBED_BATCH])
            ]
            session.add_all(
                Chunk(source_id=source_id, page=page, text=text, embedding=vector)
                for (page, text), vector in zip(kept, vectors, strict=True)
            )
            await session.flush()
            values = {"status": "indexed", "chunks": len(kept), "quarantined": len(pieces) - len(kept)}
        except Exception as e:
            log.warning("indexing failed", extra={"source_id": str(source_id)}, exc_info=True)
            await session.rollback()
            values = {"status": "failed", "error": _reason(e)}
        # an update statement, not the ORM object: a source deleted meanwhile is simply 0 rows
        await session.execute(update(Source).where(Source.id == source_id).values(**values))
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
    return "Indexing failed; try uploading the file again."
