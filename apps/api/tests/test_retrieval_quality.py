"""Retrieval: a looser keyword search, the file name in what gets embedded, and the rule for what counts as
relevant. Needs Postgres (`make db`)."""

import pytest
from sqlalchemy import select

from app.features.chat.retrieval import by_keyword
from app.features.sources.models import Chunk
from app.platform.config import settings
from app.platform.db import Session

from support import ask, docx_bytes, new_room, upload

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
WARRANTY = "Garansi produk berlaku 12 bulan sejak tanggal pembelian."
VOUCHER = "Gunakan kode voucher ZETA99 untuk potongan ongkir."
PAYMENT = "Pembayaran dapat dilakukan dengan transfer bank atau dompet digital."


async def keyword_hits(question: str) -> list[str]:
    async with Session() as session:
        return [row.name for row in await by_keyword(session, question, 20)]


@pytest.fixture
async def shop(client):
    for name, text in [("refund", REFUND), ("garansi", WARRANTY), ("voucher", VOUCHER), ("bayar", PAYMENT)]:
        assert (await upload(client, f"{name}.docx", docx_bytes(text))).status_code == 201
    return client


async def test_keyword_search_matches_when_only_some_words_are_in_the_document(shop):
    assert await keyword_hits("kode ZETA99 masih berlaku sampai kapan?") == ["voucher.docx", "garansi.docx"]
    assert await keyword_hits("zeta99") == ["voucher.docx"]


async def test_keyword_search_matches_other_forms_of_an_indonesian_word(shop):
    assert await keyword_hits("bisa dibayar pakai apa") == ["bayar.docx"]
    assert await keyword_hits("membeli") == ["garansi.docx"]


async def test_keyword_search_finds_nothing_when_no_word_is_shared(shop):
    assert await keyword_hits("turnamen catur") == []
    assert await keyword_hits("") == []


async def test_keyword_search_survives_punctuation_and_query_operators(shop):
    assert await keyword_hits("refund?? & | ! ( ) : * ' \\ <->") == ["refund.docx"]


async def test_file_name_is_embedded_with_the_chunk_but_not_stored_in_it(client, llm):
    embedded, embed = [], llm.embed

    async def recording(texts):
        embedded.extend(texts)
        return await embed(texts)

    llm.embed = recording
    await upload(client, "Kebijakan-Refund.docx", docx_bytes(REFUND))
    assert embedded == [f"Kebijakan-Refund.docx\n\n{REFUND}"]
    async with Session() as session:
        assert list(await session.scalars(select(Chunk.text))) == [REFUND]


async def test_question_far_from_every_chunk_gets_the_fallback_when_only_some_words_match(shop, llm, monkeypatch):
    monkeypatch.setattr(settings, "relevance_min", 0.95)
    assert await keyword_hits("refund catur") == ["refund.docx"]
    reply = await ask(shop, await new_room(shop), "refund catur")
    assert reply.done["grounded"] is False
    assert llm.calls == []


async def test_bare_code_is_answerable_because_one_chunk_has_every_word(shop, llm, monkeypatch):
    monkeypatch.setattr(settings, "relevance_min", 0.95)
    reply = await ask(shop, await new_room(shop), "voucher ZETA99")
    assert reply.done["grounded"] is True
    assert [c["name"] for c in reply.done["citations"]] == ["voucher.docx"]


async def test_chunk_far_from_the_question_is_kept_when_it_is_a_top_keyword_match(client, llm, monkeypatch):
    long_text = (
        "Syarat dan ketentuan promo berlaku untuk semua pelanggan toko kami. " * 6 + "Kode ZETA99 khusus member."
    )
    for name, text in [("refund", REFUND), ("promo", long_text), ("garansi", WARRANTY)]:
        await upload(client, f"{name}.docx", docx_bytes(text))
    monkeypatch.setattr(settings, "relevance_min", 0.3)
    reply = await ask(client, await new_room(client), "refund ZETA99")
    assert reply.done["grounded"] is True
    assert [c["name"] for c in reply.done["citations"]] == ["refund.docx", "promo.docx"]


async def test_model_sees_at_most_five_chunks(client, llm):
    paragraphs = [f"BAGIAN-{n:02d} " + "ketentuan layanan pelanggan toko kami " * 15 for n in range(30)]
    await upload(client, "ketentuan.docx", docx_bytes(*paragraphs))
    async with Session() as session:
        assert len(list(await session.scalars(select(Chunk.id)))) == 30
    reply = await ask(client, await new_room(client), "ketentuan layanan pelanggan")
    assert reply.done["grounded"] is True
    assert sum(f"BAGIAN-{n:02d}" in llm.calls[0][-1]["content"] for n in range(30)) == 5


async def test_search_failure_is_a_503_and_nothing_is_saved(shop, llm):
    async def embed(texts):
        raise RuntimeError("embedding server unreachable")

    llm.embed = embed
    room = await new_room(shop)
    assert (await ask(shop, room, "Berapa lama proses refund?")).status == 503
    assert (await shop.get(f"/rooms/{room}/messages")).json() == []
