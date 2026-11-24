"""Hybrid search in Postgres: pgvector cosine top-k plus full-text top-k, fused with reciprocal rank fusion."""

from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.sources.models import Chunk, Source
from app.platform.config import settings

TOP_K = 5


def rrf(rankings: list[list], k: int = 60) -> list:
    """Items ordered by the sum of 1 / (k + rank) over every list they appear in."""
    scores: dict = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)


async def search(session: AsyncSession, llm, question: str) -> list[Row]:
    """Relevant chunks, best first, as rows of (id, source_id, name, page, text). Empty means not grounded."""
    (vector,) = await llm.embed([question])
    columns = (Chunk.id, Chunk.source_id, Source.name, Chunk.page, Chunk.text)
    base = select(*columns).join(Source, Source.id == Chunk.source_id)

    distance = Chunk.embedding.cosine_distance(vector)
    by_vector = (
        await session.execute(base.where(distance <= 1 - settings.relevance_min).order_by(distance).limit(TOP_K))
    ).all()
    query = func.plainto_tsquery("simple", question)  # every word must match; vectors cover the looser cases
    by_keyword = (
        await session.execute(
            base.where(Chunk.tsv.op("@@")(query)).order_by(func.ts_rank(Chunk.tsv, query).desc()).limit(TOP_K)
        )
    ).all()

    rows = {row.id: row for row in by_vector + by_keyword}
    return [rows[i] for i in rrf([[r.id for r in by_vector], [r.id for r in by_keyword]])][:TOP_K]
