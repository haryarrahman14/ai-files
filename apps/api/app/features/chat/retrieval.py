"""Hybrid search in Postgres: pgvector cosine top-k plus full-text top-k, fused with reciprocal rank fusion."""

from sqlalchemy import Row, Text, func, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.sources.models import Chunk, Source
from app.platform.config import settings

CANDIDATES = 20  # taken from each search before fusing
TOP_K = 5  # chunks the chat model sees


def rrf(rankings: list[list], k: int = 60) -> list:
    """Items ordered by the sum of 1 / (k + rank) over every list they appear in."""
    scores: dict = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)


def _chunks():
    return (
        select(Chunk.id, Chunk.source_id, Source.name, Chunk.page, Chunk.text)
        .join(Source, Source.id == Chunk.source_id)
        .where(Chunk.embed_model == settings.embed_model)  # a vector is only comparable with its own model's
    )


def _any_word(config: str, question: str):
    """plainto_tsquery parses like the index and never raises, but ANDs the words: turn every & into an OR."""
    return func.replace(func.plainto_tsquery(config, question).cast(Text), " & ", " | ").cast(TSQUERY)


async def _matching(session: AsyncSession, question: str, limit: int, query) -> list[Row]:
    if not question.strip():
        return []
    found = _chunks().where(Chunk.tsv.op("@@")(query)).order_by(func.ts_rank_cd(Chunk.tsv, query).desc(), Chunk.id)
    return list((await session.execute(found.limit(limit))).all())


async def by_keyword(session: AsyncSession, question: str, limit: int) -> list[Row]:
    """Chunks sharing at least one word (exact, or another form of an Indonesian word), most shared first."""
    query = _any_word("simple", question).op("||")(_any_word("indonesian", question))
    return await _matching(session, question, limit, query)


async def with_every_word(session: AsyncSession, question: str, limit: int) -> list[Row]:
    """Chunks that contain every word of the question: how a bare code or product name is found."""
    query = func.plainto_tsquery("simple", question).op("||")(func.plainto_tsquery("indonesian", question))
    return await _matching(session, question, limit, query)


async def search(session: AsyncSession, llm, question: str) -> list[Row]:
    """Relevant chunks, best first, as rows of (id, source_id, name, page, text). Empty means not grounded.

    A question is answerable when some chunk is at least `relevance_min` similar to it, or some chunk contains
    every word of it. In the first case the fused order is kept and a chunk stays when it is that similar itself
    or is one of the best keyword matches (a table row is often far from the question as a vector; its exact
    words are what find it). In the second case only the chunks with every word are used."""
    (vector,) = await llm.embed([question])
    similarity = (1 - Chunk.embedding.cosine_distance(vector)).label("similarity")
    nearest = _chunks().add_columns(similarity).order_by(similarity.desc()).limit(CANDIDATES)
    by_vector = (await session.execute(nearest)).all()
    exact = await with_every_word(session, question, TOP_K)
    close = {row.id for row in by_vector if row.similarity >= settings.relevance_min}
    if not close and not exact:
        return []
    keyword = await by_keyword(session, question, CANDIDATES)

    rows = {row.id: row for row in [*keyword, *by_vector, *exact]}
    keep = {row.id for row in exact} | (close | {row.id for row in keyword[:TOP_K]} if close else set())
    fused = rrf([[r.id for r in by_vector], [r.id for r in keyword], [r.id for r in exact]])
    return [rows[i] for i in fused if i in keep][:TOP_K]
