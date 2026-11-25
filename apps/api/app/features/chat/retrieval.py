"""Hybrid search in Postgres: pgvector cosine top-k plus full-text top-k, fused with reciprocal rank fusion.

`search` is our own SQL. `ChunkRetriever` wraps it as a LangChain retriever, which is what the ask graph calls:
LangChain then reports each retrieval (query, chunks, scores) to the run's callbacks, so it shows up in a trace.
We keep our search instead of LangChain's PGVectorStore because of the two-language keyword search and the
"answerable?" rule below; tools/experiments/pgvector_store.py measures the two side by side.
"""

import uuid
from dataclasses import dataclass
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForRetrieverRun, CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict
from sqlalchemy import Row, Text, func, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.sources.models import Chunk, Source
from app.platform.config import settings

CANDIDATES = 20  # taken from each search before fusing
TOP_K = 5  # chunks the chat model sees


@dataclass(frozen=True)
class Hit:
    """One retrieved chunk. `rrf` is its fused score; `similarity` its cosine similarity to the question, or None
    when only the keyword search found it."""

    id: int
    source_id: uuid.UUID
    name: str
    page: int | None
    text: str
    rrf: float
    similarity: float | None


def rrf_scores(rankings: list[list], k: int = 60) -> dict:
    """Each item's sum of 1 / (k + rank) over every list it appears in."""
    scores: dict = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return scores


def rrf(rankings: list[list], k: int = 60) -> list:
    """Items ordered by their reciprocal rank fusion score, best first."""
    scores = rrf_scores(rankings, k)
    return sorted(scores, key=scores.__getitem__, reverse=True)


def with_nearest(ranked: list, nearest, top_k: int) -> list:
    """The first `top_k` of a ranking, with `nearest` guaranteed a place. Fusion favours chunks found by both
    searches, so a table row that is the closest match as a vector can fuse below prose that merely shares
    words with the question; the model must still see it."""
    top = ranked[:top_k]
    return top if nearest is None or nearest in top else [*top[: top_k - 1], nearest]


def _chunks(collection: str | None = None):
    query = (
        select(Chunk.id, Chunk.source_id, Source.name, Chunk.page, Chunk.text)
        .join(Source, Source.id == Chunk.source_id)
        .where(Chunk.embed_model == settings.embed_model)  # a vector is only comparable with its own model's
    )
    return query if collection is None else query.where(Source.collection == collection)


def _any_word(config: str, question: str):
    """plainto_tsquery parses like the index and never raises, but ANDs the words: turn every & into an OR."""
    return func.replace(func.plainto_tsquery(config, question).cast(Text), " & ", " | ").cast(TSQUERY)


async def _matching(session: AsyncSession, question: str, limit: int, query, collection: str | None) -> list[Row]:
    if not question.strip():
        return []
    found = (
        _chunks(collection)
        .where(Chunk.tsv.op("@@")(query))
        .order_by(func.ts_rank_cd(Chunk.tsv, query).desc(), Chunk.id)
    )
    return list((await session.execute(found.limit(limit))).all())


async def by_keyword(session: AsyncSession, question: str, limit: int, collection: str | None = None) -> list[Row]:
    """Chunks sharing at least one word (exact, or another form of an Indonesian word), most shared first."""
    query = _any_word("simple", question).op("||")(_any_word("indonesian", question))
    return await _matching(session, question, limit, query, collection)


async def with_every_word(session: AsyncSession, question: str, limit: int, collection: str | None = None) -> list[Row]:
    """Chunks that contain every word of the question: how a bare code or product name is found."""
    query = func.plainto_tsquery("simple", question).op("||")(func.plainto_tsquery("indonesian", question))
    return await _matching(session, question, limit, query, collection)


async def search(session: AsyncSession, llm, question: str, collection: str | None = None) -> list[Hit]:
    """Relevant chunks, best first. Empty means not grounded. With a collection, only its sources are searched.

    A question is answerable when some chunk is at least `relevance_min` similar to it, or some chunk contains
    every word of it. In the first case the fused order is kept and a chunk stays when it is that similar itself
    or is one of the best keyword matches (a table row is often far from the question as a vector; its exact
    words are what find it). In the second case only the chunks with every word are used."""
    (vector,) = await llm.embed([question])
    similarity = (1 - Chunk.embedding.cosine_distance(vector)).label("similarity")
    nearest = _chunks(collection).add_columns(similarity).order_by(similarity.desc()).limit(CANDIDATES)
    by_vector = (await session.execute(nearest)).all()
    exact = await with_every_word(session, question, TOP_K, collection)
    close = {row.id for row in by_vector if row.similarity >= settings.relevance_min}
    if not close and not exact:
        return []
    keyword = await by_keyword(session, question, CANDIDATES, collection)

    rows = {row.id: row for row in [*keyword, *by_vector, *exact]}
    similarities = {row.id: row.similarity for row in by_vector}
    keep = {row.id for row in exact} | (close | {row.id for row in keyword[:TOP_K]} if close else set())
    rankings = [[r.id for r in by_vector], [r.id for r in keyword], [r.id for r in exact]]
    scores = rrf_scores(rankings)
    nearest = by_vector[0].id if close else None  # the chunk that made the question answerable
    best = [rows[i] for i in with_nearest([i for i in rrf(rankings) if i in keep], nearest, TOP_K)]
    return [Hit(r.id, r.source_id, r.name, r.page, r.text, scores[r.id], similarities.get(r.id)) for r in best]


class ChunkRetriever(BaseRetriever):
    """`search` as a LangChain retriever: a question in, Documents out (the chunk text, with where it came from
    and its scores in `metadata`). Built per request, since it holds that request's database session."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    session: AsyncSession
    llm: Any  # app.platform.llm.LLM, or the tests' fake: anything with `embed`
    collection: str | None = None  # the room's filter; None searches every source

    async def _aget_relevant_documents(
        self, query: str, *, run_manager: AsyncCallbackManagerForRetrieverRun
    ) -> list[Document]:
        hits = await search(self.session, self.llm, query, self.collection)
        return [
            Document(
                page_content=hit.text,
                metadata={
                    "chunk_id": hit.id,
                    "source_id": str(hit.source_id),
                    "name": hit.name,
                    "page": hit.page,
                    "rrf": round(hit.rrf, 5),
                    "similarity": None if hit.similarity is None else round(hit.similarity, 4),
                },
            )
            for hit in hits
        ]

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        raise NotImplementedError("the database session is async: use ainvoke")
