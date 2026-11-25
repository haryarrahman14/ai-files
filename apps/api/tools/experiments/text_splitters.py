"""Experiment 1: does LangChain's RecursiveCharacterTextSplitter retrieve as well as our own chunker?

The question. Our chunker (app/features/sources/ingest/chunking.py) knows the structure of what the parser
produces: it keeps a "# " heading with every chunk of its section, splits a table between rows and repeats the
header row, and never lets a chunk span two pages. LangChain's RecursiveCharacterTextSplitter only knows
characters: it tries to split on blank lines, then lines, then spaces, until the pieces fit. Same size limits
(1,000 characters, 200 of overlap), same search, same questions: is the structure worth its 60 lines?

How to run (Postgres from `make db`; embeddings from apps/api/.env, nothing else is called):

    cd apps/api && set -a && source .env && set +a
    uv run --group experiments python tools/experiments/text_splitters.py

It wipes and refills the TEST database (aifiles_test) twice, once per chunker, and runs our real hybrid search
(app/features/chat/retrieval.py) on the 41 questions and 10 off-topic ones from tools/eval_data.py.

How to read the result. "found in top 5" is the number that matters: the chat model sees five chunks, so an
answer is only possible when the right one is among them. "at rank 1" and MRR say how high it ranks. "off-topic
kept out" counts the questions that rightly get the fixed "not found" reply. More chunks also cost more
embedding calls at upload and more tokens per answer.
"""

import asyncio

from corpus import index_corpus
from eval_data import OFF_TOPIC, QUESTIONS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from metrics import RETRIEVAL_HEADER, measure, table

from app.features.chat.retrieval import search
from app.features.sources.ingest.chunking import chunk
from app.platform.db import Session, engine
from app.platform.llm import LLM

SPLITTER = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)


def recursive(pages: list[tuple[int | None, str]]) -> list[tuple[int | None, str]]:
    """The same shape as our chunker: (page, text) pieces that stay within their page."""
    return [(page, piece) for page, text in pages for piece in SPLITTER.split_text(text)]


async def run(llm, name: str, chunker) -> tuple[list[str], list[str]]:
    chunks = await index_corpus(llm, chunker)
    async with Session() as session:

        async def texts(question: str) -> list[str]:
            return [hit.text for hit in await search(session, llm, question)]

        result = await measure(texts, QUESTIONS, OFF_TOPIC)
    return [name, str(chunks), *result.row()], [f"{name}: {q}" for q in result.missed] or [f"{name}: (none)"]


async def main() -> None:
    llm = LLM()
    results = [
        await run(llm, "ours (structure-aware)", chunk),
        await run(llm, "RecursiveCharacterTextSplitter", recursive),
    ]
    await engine.dispose()
    print(table(["chunker", "chunks", *RETRIEVAL_HEADER], [row for row, _ in results]))
    print("\nnot in the top 5:\n" + "\n".join(miss for _, misses in results for miss in misses))


if __name__ == "__main__":
    asyncio.run(main())
