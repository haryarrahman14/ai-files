"""Measure retrieval on a fixed corpus and question set, through the app's real upload and search code.

    make db && cd apps/api && uv run python tools/eval_retrieval.py [--misses]

It uses the test database (wiped first) and the embedding model from .env. The upload guard is switched off here,
so a run costs embedding calls only. Compare two approaches by running this before and after the change.
"""

import asyncio
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@127.0.0.1:5434/aifiles_test"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="aifiles-eval-")

from eval_data import OFF_TOPIC, QUESTIONS, documents
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.features.chat.retrieval import search
from app.main import app
from app.platform.db import Base, Session, engine
from app.platform.llm import LLM, get_llm


async def passes_guard(self, messages):
    return "TIDAK"


LLM.complete = passes_guard  # the guard is not what this measures


async def main() -> None:
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://e") as c,
    ):
        for name, data in documents().items():
            r = await c.post("/sources", files={"file": (name, data, "application/octet-stream")})
            assert r.status_code == 201, (name, r.text)
        for _ in range(600):  # indexing may run after the response; wait for it
            sources = (await c.get("/sources")).json()
            if all(s["status"] != "indexing" for s in sources):
                break
            await asyncio.sleep(0.5)
        failed = [(s["name"], s["error"]) for s in sources if s["status"] != "indexed"]
        assert not failed, failed
        chunks = sum(s["chunks"] for s in sources)

        llm, ranks, misses, times = get_llm(), [], [], []
        async with Session() as session:
            for question, expect in QUESTIONS:
                start = time.perf_counter()
                rows = await search(session, llm, question)
                times.append(time.perf_counter() - start)
                rank = next((i for i, row in enumerate(rows, 1) if all(e in row.text for e in expect)), 0)
                ranks.append(rank)
                if not rank:
                    misses.append(f"MISS  {question}  (wanted {expect}; got {[r.name for r in rows]})")
            false_hits = []
            for question in OFF_TOPIC:
                rows = await search(session, llm, question)
                if rows:
                    false_hits.append(f"FALSE {question}  (got {[r.name for r in rows]})")

    found = [r for r in ranks if r]
    print(f"chunks indexed        {chunks}")
    print(f"found in top 5        {len(found)}/{len(ranks)}  ({len(found) / len(ranks):.0%})")
    print(f"found at rank 1       {ranks.count(1)}/{len(ranks)}  ({ranks.count(1) / len(ranks):.0%})")
    print(f"mean reciprocal rank  {sum(1 / r for r in found) / len(ranks):.3f}")
    print(f"off-topic kept out    {len(OFF_TOPIC) - len(false_hits)}/{len(OFF_TOPIC)}")
    print(f"median search time    {statistics.median(times) * 1000:.0f} ms")
    if "--misses" in sys.argv:
        print("\n" + "\n".join(misses + false_hits or ["no misses"]))


asyncio.run(main())
