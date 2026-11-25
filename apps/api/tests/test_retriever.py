"""Our hybrid search as a LangChain retriever: same rows as `search`, as Documents a callback (Langfuse) can see.

Needs Postgres (`make db`).
"""

from langchain_core.callbacks import AsyncCallbackHandler

from app.features.chat.retrieval import ChunkRetriever, search
from app.platform.db import Session

from support import docx_bytes, upload

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
WARRANTY = "Garansi produk berlaku 12 bulan sejak tanggal pembelian."


class Recorder(AsyncCallbackHandler):
    def __init__(self) -> None:
        self.started: list[str] = []
        self.documents: list = []

    async def on_retriever_start(self, serialized, query, **kwargs) -> None:
        self.started.append(query)

    async def on_retriever_end(self, documents, **kwargs) -> None:
        self.documents = documents


async def test_retriever_returns_what_search_finds_as_documents(client, llm):
    await upload(client, "refund.docx", docx_bytes(REFUND))
    await upload(client, "garansi.docx", docx_bytes(WARRANTY))
    async with Session() as session:
        rows = await search(session, llm, "Berapa lama proses refund?")
        documents = await ChunkRetriever(session=session, llm=llm).ainvoke("Berapa lama proses refund?")

    assert [d.page_content for d in documents] == [r.text for r in rows]
    (first,) = documents
    assert first.metadata["name"] == "refund.docx"
    assert first.metadata["chunk_id"] == rows[0].id
    assert first.metadata["source_id"] == str(rows[0].source_id)
    assert "page" in first.metadata
    assert first.metadata["rrf"] > 0
    assert 0 < first.metadata["similarity"] <= 1


async def test_retriever_finds_nothing_for_an_off_topic_question(client, llm):
    await upload(client, "refund.docx", docx_bytes(REFUND))
    async with Session() as session:
        assert await ChunkRetriever(session=session, llm=llm).ainvoke("Siapa juara catur tahun lalu?") == []


async def test_retrieval_is_reported_to_callbacks_with_its_documents(client, llm):
    await upload(client, "refund.docx", docx_bytes(REFUND))
    recorder = Recorder()
    async with Session() as session:
        retriever = ChunkRetriever(session=session, llm=llm)
        await retriever.ainvoke("Berapa lama proses refund?", config={"callbacks": [recorder]})
    assert recorder.started == ["Berapa lama proses refund?"]
    assert [d.metadata["name"] for d in recorder.documents] == ["refund.docx"]
