"""Structure-aware chunking: split between paragraphs and table rows, and carry the heading and the table header
into every chunk, so a chunk still says what it is about."""

from app.features.sources.ingest.chunking import chunk

PARAGRAPHS = [
    " ".join(f"Paragraf {n} kalimat {i} menjelaskan kebijakan toko kami." for i in range(1, 8)) for n in range(1, 5)
]
SENTENCES = [f"Kalimat nomor {i} menjelaskan kebijakan layanan pelanggan kami." for i in range(1, 121)]
HEADER = "Produk | SKU | Harga"
ROWS = [f"Produk nomor {i} | SKU-{i:04d} | {i * 1000}" for i in range(1, 61)]


def test_paragraphs_are_never_split_when_they_fit():
    assert all(len(p) < 500 for p in PARAGRAPHS)
    chunks = chunk([(1, "\n\n".join(PARAGRAPHS))], max_chars=900, overlap=150)
    assert len(chunks) > 1
    for _, text in chunks:
        assert len(text) <= 900
        assert set(text.split("\n\n")) <= set(PARAGRAPHS)  # whole paragraphs only, and no overlap between them
    assert [p for _, text in chunks for p in text.split("\n\n")] == PARAGRAPHS


def test_heading_is_carried_into_every_chunk_of_its_section():
    text = "\n\n".join(
        ["# Syarat Retur", PARAGRAPHS[0], PARAGRAPHS[1], "# Proses Refund", PARAGRAPHS[2], PARAGRAPHS[3]]
    )
    chunks = [t for _, t in chunk([(None, text)], max_chars=520, overlap=100)]
    assert len(chunks) == 4
    assert all(len(t) <= 520 for t in chunks)
    for paragraph, heading in zip(PARAGRAPHS, ["# Syarat Retur"] * 2 + ["# Proses Refund"] * 2, strict=True):
        (holder,) = [t for t in chunks if paragraph in t]
        assert holder == f"{heading}\n\n{paragraph}"


def test_heading_is_carried_when_one_long_paragraph_has_to_be_split():
    chunks = [t for _, t in chunk([(2, "# Layanan Pelanggan\n\n" + " ".join(SENTENCES))], max_chars=600, overlap=120)]
    assert len(chunks) > 5
    assert all(t.startswith("# Layanan Pelanggan\n\n") and len(t) <= 600 for t in chunks)
    for sentence in SENTENCES:
        assert any(sentence in t for t in chunks), sentence


def test_heading_alone_is_never_a_chunk():
    text = "\n\n".join(["# Judul Dokumen", "# Bagian Satu", PARAGRAPHS[0]])
    chunks = [t for _, t in chunk([(None, text)], max_chars=900)]
    assert chunks == [f"# Bagian Satu\n\n{PARAGRAPHS[0]}"]


def test_table_is_split_between_rows_and_every_chunk_repeats_its_header():
    text = "# Katalog\n\n" + "\n".join([HEADER, *ROWS])
    chunks = [t for _, t in chunk([(None, text)], max_chars=400, overlap=120)]
    assert len(chunks) > 5
    seen = []
    for t in chunks:
        assert len(t) <= 400
        heading, table = t.split("\n\n")
        lines = table.split("\n")
        assert heading == "# Katalog"
        assert lines[0] == HEADER
        assert HEADER not in lines[1:]
        seen += lines[1:]
    assert seen == ROWS  # every row once, whole, in order: tables get no overlap


def test_small_table_stays_with_the_text_around_it():
    text = "\n\n".join(["# Masa Garansi", "Garansi mengikuti kategori produk.", "Kategori | Masa\nLaptop | 24 bulan"])
    assert chunk([(None, text)], max_chars=900) == [(None, text)]
