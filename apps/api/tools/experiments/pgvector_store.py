# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "langchain-postgres==0.0.19",
#     "langchain-openai>=1.8",
#     "python-docx>=1.2",
#     "openpyxl>=3.1",
#     "pillow>=12",
# ]
# ///
"""Experiment 2: LangChain's PGVectorStore with hybrid search, against our own retriever, on the same chunks.

The question. langchain-postgres ships a ready-made store: PGVectorStore keeps text, vector and metadata in one
table, and with a HybridSearchConfig it also runs a full-text search and fuses the two lists. Our retriever
(app/features/chat/retrieval.py) does the same idea by hand, plus three things: keyword search in two languages
(`simple` and `indonesian`) matching ANY word, a chunk that holds EVERY word of the question always counts, and
an "answerable?" rule that returns nothing for off-topic questions. Does the ready-made store match it?

Why this script looks different. langchain-postgres 0.0.19 needs pgvector < 0.4, the app needs 0.5, so they cannot
share one environment. This file declares its own dependencies (the block at the top), and `uv run` builds a
separate environment for it. It does not import the app: it copies the app's chunks, with their vectors, so both
sides search exactly the same text and embeddings.

How to run (Postgres from `make db`, the embedding model from apps/api/.env):

    cd apps/api && set -a && source .env && set +a
    uv run python tools/eval_retrieval.py                     # indexes the corpus into aifiles_test, our numbers
    uv run tools/experiments/pgvector_store.py                # the store's numbers on the same chunks

Safe for the app: it only reads `chunks` and `sources` in the TEST database (aifiles_test) and writes its own table
in a schema of its own, `experiments.chunks_pgvectorstore`, which it recreates on every run.

A gotcha this found: a HybridSearchConfig alone changes nothing. The full-text half only runs when each search
passes `fts_query=...`; without it the "hybrid" store is a vector store. Its keyword query is `plainto_tsquery`,
which needs EVERY word of the question in a chunk; ours matches ANY word (see `by_keyword`).

How to read the result. Compare "found in top 5" and "off-topic kept out" with tools/eval_retrieval.py. The store
always returns k chunks, so an off-topic question still reaches the model unless you add a threshold yourself.
"""

import asyncio
import json
import os
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]  # metrics.py here, eval_data.py one level up

from eval_data import OFF_TOPIC, QUESTIONS  # noqa: E402
from langchain_openai import OpenAIEmbeddings  # noqa: E402
from langchain_postgres import PGEngine, PGVectorStore  # noqa: E402
from langchain_postgres.v2.hybrid_search_config import HybridSearchConfig, reciprocal_rank_fusion  # noqa: E402
from metrics import RETRIEVAL_HEADER, measure, table  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

DATABASE = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5434/aifiles_test"
SCHEMA, TABLE = "experiments", "chunks_pgvectorstore"
DIM = 1024  # bge-m3

CONFIGS = {
    # what you get when you only name the tsv column: English stemming, weighted-sum fusion, top 4 of each list
    "hybrid, library defaults": HybridSearchConfig(tsv_column="tsv"),
    # as close to ours as the config goes: no stemming (`simple`), RRF with k=60, 20 candidates from each search
    "hybrid, simple + RRF (like ours)": HybridSearchConfig(
        tsv_column="tsv",
        tsv_lang="pg_catalog.simple",
        fusion_function=reciprocal_rank_fusion,
        fusion_function_parameters={"rrf_k": 60, "fetch_top_k": 5},
        primary_top_k=20,
        secondary_top_k=20,
    ),
    "vector only": None,
}


def embeddings() -> OpenAIEmbeddings:
    """The app's embedding settings (EMBED_* falling back to LLM_*), read from the environment."""
    return OpenAIEmbeddings(
        model=os.environ.get("EMBED_MODEL", "bge-m3"),
        base_url=os.environ.get("EMBED_BASE_URL") or os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
        api_key=os.environ.get("EMBED_API_KEY") or os.environ.get("LLM_API_KEY", "ollama"),
        check_embedding_ctx_length=False,
    )


async def app_chunks() -> list[tuple[str, str, list[float]]]:
    """(file name, chunk text, the app's own vector) for every chunk the app indexed, and the experiment's schema.
    Our own connection: PGEngine runs its queries on an event loop of its own and has no public query method."""
    own = create_async_engine(DATABASE)
    async with own.begin() as conn:
        query = text("SELECT s.name, c.text, c.embedding::text FROM chunks c JOIN sources s ON s.id = c.source_id")
        rows = (await conn.execute(query)).all()
        await conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
    await own.dispose()
    return [(name, body, json.loads(vector)) for name, body, vector in rows]


async def store_for(engine: PGEngine, config: HybridSearchConfig | None, chunks) -> PGVectorStore:
    await engine.ainit_vectorstore_table(
        TABLE, DIM, schema_name=SCHEMA, overwrite_existing=True, hybrid_search_config=config
    )
    store = await PGVectorStore.create(
        engine, table_name=TABLE, schema_name=SCHEMA, embedding_service=embeddings(), hybrid_search_config=config
    )
    # the app embeds "file name + chunk text" and stores the text alone; so does this copy
    await store.aadd_embeddings(
        texts=[body for _, body, _ in chunks],
        embeddings=[vector for _, _, vector in chunks],
        metadatas=[{"name": name} for name, _, _ in chunks],
        ids=[str(uuid.uuid4()) for _ in chunks],
    )
    return store


async def main() -> None:
    chunks = await app_chunks()
    engine = PGEngine.from_connection_string(DATABASE)
    if not chunks:
        sys.exit("aifiles_test has no chunks: run tools/eval_retrieval.py first")
    rows, misses = [], []
    for name, config in CONFIGS.items():
        store = await store_for(engine, config, chunks)

        async def texts(question: str, store=store, hybrid=config is not None) -> list[str]:
            # The keyword half only runs when the search is given `fts_query`; naming the tsv column is not enough.
            extra = {"fts_query": question} if hybrid else {}
            return [doc.page_content for doc in await store.asimilarity_search(question, k=5, **extra)]

        result = await measure(texts, QUESTIONS, OFF_TOPIC)
        rows.append([name, *result.row()])
        misses += [f"{name}: {q}" for q in result.missed]
    await engine.close()
    print(f"{len(chunks)} chunks copied from aifiles_test\n")
    print(table(["PGVectorStore", *RETRIEVAL_HEADER], rows))
    print("\nnot in the top 5:\n" + ("\n".join(misses) or "(none)"))


if __name__ == "__main__":
    asyncio.run(main())
