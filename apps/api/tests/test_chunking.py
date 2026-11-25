"""Chunking: pages become overlapping pieces that fit the size limit and never lose text."""

from itertools import pairwise

from app.features.sources.ingest.chunking import chunk

SENTENCES = [f"Kalimat nomor {i} menjelaskan kebijakan layanan pelanggan kami." for i in range(1, 121)]
LONG = " ".join(SENTENCES)


def test_empty_or_blank_input_gives_no_chunks():
    assert chunk([]) == []
    assert chunk([(1, "   \n\t ")]) == []


def test_short_page_is_one_chunk():
    assert chunk([(3, "  Refund diproses 7 hari kerja.  ")]) == [(3, "Refund diproses 7 hari kerja.")]


def test_long_page_is_split_within_the_size_limit():
    chunks = chunk([(1, LONG)], max_chars=600, overlap=120)
    assert len(chunks) > 5
    assert all(len(text) <= 600 for _, text in chunks)


def test_no_sentence_is_lost():
    chunks = chunk([(1, LONG)], max_chars=600, overlap=120)
    for sentence in SENTENCES:
        assert any(sentence in text for _, text in chunks), sentence


def test_neighbouring_chunks_overlap():
    chunks = chunk([(1, LONG)], max_chars=600, overlap=120)
    for (_, before), (_, after) in pairwise(chunks):
        assert after[:30] in before


def test_words_are_never_cut_in_half():
    words = set(LONG.split())
    for _, text in chunk([(1, LONG)], max_chars=600, overlap=120):
        parts = text.split()
        assert parts[0] in words
        assert parts[-1] in words


def test_chunks_keep_their_page_and_never_mix_pages():
    chunks = chunk(
        [(1, "Halaman satu membahas refund."), (2, LONG), (None, "Lembar tanpa nomor halaman.")], max_chars=600
    )
    assert chunks[0] == (1, "Halaman satu membahas refund.")
    assert chunks[-1] == (None, "Lembar tanpa nomor halaman.")
    assert {page for page, _ in chunks[1:-1]} == {2}
    assert all("refund" not in text for page, text in chunks if page == 2)
