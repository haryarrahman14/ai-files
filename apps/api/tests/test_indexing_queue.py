"""Indexing is a queue kept in Postgres: a source row in status "indexing" is work to do, so nothing is lost when
the process restarts, a model outage is retried, and two workers never index the same source twice.

Needs Postgres (`make db`).
"""

import asyncio
import hashlib
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import httpx
from openai import APIConnectionError
from sqlalchemy import func, inspect, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.features.jobs.worker import MAX_ATTEMPTS, run_pending
from app.features.sources.ingest.validation import sniff
from app.features.sources.models import Chunk, Source
from app.features.sources.service import store
from app.platform.config import settings
from app.platform.db import Base, Session

from support import ask, docx_bytes, new_room, upload, zip_bytes

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."


async def queued(name: str, data: bytes, **columns) -> Source:
    """A source row as an upload leaves it, with nothing having indexed it yet."""
    kind = sniff(data, name)
    source = Source(
        name=name,
        kind=kind,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        stored_as=store(data, kind),
        **columns,
    )
    async with Session() as session:
        session.add(source)
        await session.commit()
    return source


async def reload(source: Source) -> Source:
    async with Session() as session:
        return await session.get(Source, source.id)


async def stored_chunks(source: Source) -> int:
    async with Session() as session:
        return await session.scalar(select(func.count()).select_from(Chunk).where(Chunk.source_id == source.id))


def model_is_down(llm):
    async def embed(texts):
        raise APIConnectionError(request=httpx.Request("POST", "http://model.test"))

    llm.embed = embed


async def test_source_left_behind_by_a_restart_is_indexed(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND))
    await run_pending(llm)
    source = await reload(source)
    assert source.status == "indexed"
    assert source.chunks >= 1
    assert source.attempts == 1


async def test_model_outage_keeps_the_source_queued_and_a_later_run_finishes_it(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND))
    working = llm.embed
    model_is_down(llm)
    await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts, source.error) == ("indexing", 1, None)
    assert await stored_chunks(source) == 0

    llm.embed = working
    await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts) == ("indexed", 2)
    assert source.chunks >= 1


async def test_source_is_marked_failed_after_the_last_attempt(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND))
    model_is_down(llm)
    for _ in range(MAX_ATTEMPTS + 2):  # extra runs must not touch it again
        await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts) == ("failed", MAX_ATTEMPTS)
    assert source.error


async def test_file_that_cannot_be_read_fails_at_once_and_is_not_retried(client, llm):
    broken = zip_bytes({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"this is not xml"})
    source = await queued("rusak.docx", broken)
    await run_pending(llm)
    await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts) == ("failed", 1)


async def test_source_another_worker_just_claimed_is_left_alone(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND), attempts=1, claimed_at=datetime.now(UTC))
    await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts) == ("indexing", 1)
    assert await stored_chunks(source) == 0


async def test_claim_abandoned_by_a_dead_worker_is_taken_over(client, llm):
    long_ago = datetime.now(UTC) - timedelta(hours=1)
    source = await queued("refund.docx", docx_bytes(REFUND), attempts=1, claimed_at=long_ago)
    await run_pending(llm)
    source = await reload(source)
    assert (source.status, source.attempts) == ("indexed", 2)


async def test_two_workers_index_a_source_only_once(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND))
    calls, embed = [], llm.embed

    async def counting(texts):
        calls.append(texts)
        return await embed(texts)

    llm.embed = counting
    await asyncio.gather(run_pending(llm), run_pending(llm))
    source = await reload(source)
    assert source.status == "indexed"
    assert len(calls) == 1
    assert await stored_chunks(source) == source.chunks


async def test_upload_is_indexed_through_the_same_queue(client):
    r = await upload(client, "refund.docx", docx_bytes(REFUND))
    assert r.json()["status"] == "indexing"
    (source,) = (await client.get("/sources")).json()
    assert source["status"] == "indexed"


async def test_chunks_from_another_embedding_model_are_ignored_until_reindexed(client, llm, monkeypatch):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    async with Session() as session:
        assert set(await session.scalars(select(Chunk.embed_model))) == {settings.embed_model}

    monkeypatch.setattr(settings, "embed_model", "model-baru")
    room = await new_room(client)
    assert (await ask(client, room, "Berapa lama proses refund?")).done["grounded"] is False

    assert (await client.post(f"/sources/{source_id}/reindex")).status_code == 202
    (source,) = (await client.get("/sources")).json()
    assert source["status"] == "indexed"
    assert (await ask(client, room, "Berapa lama proses refund?")).done["grounded"] is True
    async with Session() as session:
        assert set(await session.scalars(select(Chunk.embed_model))) == {"model-baru"}
    assert (await client.post("/sources/00000000-0000-0000-0000-000000000000/reindex")).status_code == 404


async def test_migrations_build_the_same_tables_columns_and_indexes_as_the_models(schema):
    scratch = "aifiles_migrations_check"
    admin = create_async_engine(settings.database_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {scratch}"))
        await conn.execute(text(f"CREATE DATABASE {scratch}"))
    await admin.dispose()
    url = settings.database_url.rsplit("/", 1)[0] + "/" + scratch

    done = await asyncio.to_thread(
        subprocess.run,
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr

    def shape(conn):
        db = inspect(conn)
        return {
            table: (
                {column["name"] for column in db.get_columns(table)},
                {index["name"] for index in db.get_indexes(table)},
            )
            for table in Base.metadata.tables
        }

    migrated = create_async_engine(url)
    async with migrated.connect() as conn:
        from_migrations = await conn.run_sync(shape)
    await migrated.dispose()
    expected = {
        name: ({c.name for c in table.columns}, {i.name for i in table.indexes})
        for name, table in Base.metadata.tables.items()
    }
    for table, (columns, indexes) in expected.items():
        assert from_migrations[table][0] == columns, table
        assert indexes <= from_migrations[table][1], table  # the database also lists unique-constraint indexes
