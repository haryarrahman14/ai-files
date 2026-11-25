"""Shared by the experiments in this folder: the eval corpus (tools/eval_data.py) indexed into the TEST database
with a chunker of your choice. Not imported by the app; the metrics are in metrics.py.

Indexing here mirrors the worker (app.features.jobs.worker) minus the upload guard, which none of the experiments
measure: extract, chunk, embed "file name + chunk text", store. The parser runs in this process, not in a child.
"""

import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

API = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(API), str(API / "tools")]
os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5434/aifiles_test"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="aifiles-experiment-")

from eval_data import documents  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.features.sources.ingest.chunking import chunk  # noqa: E402
from app.features.sources.ingest.extract import extract  # noqa: E402
from app.features.sources.ingest.validation import sniff  # noqa: E402
from app.features.sources.models import Chunk, Source  # noqa: E402
from app.features.sources.service import store  # noqa: E402
from app.platform.config import settings  # noqa: E402
from app.platform.db import Base, Session, engine  # noqa: E402

Chunker = Callable[[list[tuple[int | None, str]]], list[tuple[int | None, str]]]


async def index_corpus(llm, chunker: Chunker = chunk) -> int:
    """Wipe the test database and index every eval document with `chunker`. Returns the number of chunks."""
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    total = 0
    async with Session() as session:
        for name, data in documents().items():
            kind = sniff(data, name)
            stored_as = store(data, kind)
            source = Source(name=name, kind=kind, size=len(data), sha256=name, stored_as=stored_as, status="indexed")
            session.add(source)
            await session.flush()
            pieces = chunker(extract(settings.upload_dir / stored_as, kind))
            vectors = await llm.embed([f"{name}\n\n{piece}" for _, piece in pieces])
            session.add_all(
                Chunk(source_id=source.id, page=page, text=piece, embedding=vector, embed_model=settings.embed_model)
                for (page, piece), vector in zip(pieces, vectors, strict=True)
            )
            source.chunks = len(pieces)
            total += len(pieces)
        await session.commit()
    return total
