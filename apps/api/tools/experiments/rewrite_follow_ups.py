"""Experiment 3: does the rewrite step help follow-up questions?

The question. A follow-up such as "kalau charger?" names almost nothing to search for: the subject ("garansi")
is in the earlier turn. The ask graph (app/features/chat/graph.py) adds one small model call, `rewrite`, that
turns it into "berapa lama garansi charger?" before retrieval. This runs the eight follow-ups in
tools/eval_data.py (FOLLOW_UPS) through the real graph twice: with the rewrite, and with the rewrite switched off
(the follow-up is searched as typed, which is how the app worked before the graph).

How to run (Postgres from `make db`; the chat, guard and embedding models from apps/api/.env; ~40 model calls):

    cd apps/api && set -a && source .env && set +a
    uv run --group experiments python tools/experiments/rewrite_follow_ups.py

It wipes and refills the TEST database (aifiles_test). For each pair it first asks the earlier question, so the
follow-up has a real answer in its history, exactly as in a room.

How to read the result. "found" is the retrieval result: one of the five chunks holds the expected text, and "at
rank 1" says it came first. "grounded" counts follow-ups that got an answer instead of the fixed "not found" reply.
"mentions the fact" is a rough check on the answer itself: it contains the expected value (a number, a phone
number). The rewrite costs one model call per follow-up; the last column shows what that adds in time.

Read it with the corpus in mind: 24 chunks in all, and the whole branch table is one chunk, so even a bare
"nomor teleponnya berapa?" lands on the table that holds Surabaya. The rewrite matters more as the corpus grows.
"""

import asyncio
import statistics
import time

from corpus import index_corpus
from eval_data import FOLLOW_UPS
from metrics import table

from app.features.chat.graph import AskContext, ask_graph
from app.features.chat.retrieval import ChunkRetriever
from app.platform.db import Session, engine
from app.platform.llm import LLM


class WithoutRewrite(LLM):
    """The real models, with the rewrite switched off: the follow-up is searched as typed."""

    async def rewrite(self, messages: list[dict]) -> str:
        return ""  # the graph keeps the question as asked when the rewrite is blank


async def ask(llm, question: str, history: list[tuple[str, str]]) -> tuple[dict, float]:
    async with Session() as session:
        start = time.perf_counter()
        state = await ask_graph.ainvoke(
            {"question": question, "history": history},
            context=AskContext(llm=llm, retriever=ChunkRetriever(session=session, llm=llm)),
        )
        return state, time.perf_counter() - start


async def run(llm) -> tuple[list[str], list[str]]:
    found = first_rank = grounded = mentions = 0
    seconds, rewrites = [], []
    for first, follow_up, expect in FOLLOW_UPS:
        earlier, _ = await ask(llm, first, [])
        state, took = await ask(llm, follow_up, [("user", first), ("assistant", earlier["answer"])])
        seconds.append(took)
        documents = [d.page_content for d in state["documents"]]
        hits = [all(e in text for e in expect) for text in documents]
        found += any(hits)
        first_rank += bool(hits) and hits[0]
        grounded += bool(documents)
        mentions += expect[-1].casefold() in state["answer"].casefold()
        rewrites.append(f"{follow_up}  ->  {state.get('standalone', follow_up)}")
    n = len(FOLLOW_UPS)
    row = [
        f"{found}/{n}",
        f"{first_rank}/{n}",
        f"{grounded}/{n}",
        f"{mentions}/{n}",
        f"{statistics.median(seconds):.1f} s",
    ]
    return row, rewrites


async def main() -> None:
    await index_corpus(LLM())
    with_rewrite, rewrites = await run(LLM())
    without, _ = await run(WithoutRewrite())
    await engine.dispose()
    header = ["", "found in top 5", "at rank 1", "grounded", "mentions the fact", "median time per follow-up"]
    print(table(header, [["with rewrite", *with_rewrite], ["without rewrite", *without]]))
    print("\nwhat the rewrite searched for:\n" + "\n".join(rewrites))


if __name__ == "__main__":
    asyncio.run(main())
