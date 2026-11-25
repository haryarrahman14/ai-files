"""Extraction keeps the document's structure in plain text: "# " headings, blank lines between blocks, and one
table row per line."""

import io

from docx import Document

from app.features.sources.ingest.extract import extract

from support import xlsx_bytes


def test_docx_headings_paragraphs_and_tables_keep_their_structure(tmp_path):
    doc = Document()
    doc.add_heading("Kebijakan Toko", level=0)
    doc.add_heading("Syarat Retur", level=1)
    doc.add_paragraph("Barang dapat diretur dalam 14 hari.")
    doc.add_paragraph("Kemasan harus lengkap.")
    doc.add_heading("Jam Buka", level=2)
    table = doc.add_table(rows=2, cols=2)
    for r, row in enumerate([["Kota", "Jam buka"], ["Bandung", "09.00"]]):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    buf = io.BytesIO()
    doc.save(buf)
    path = tmp_path / "kebijakan.docx"
    path.write_bytes(buf.getvalue())

    ((page, text),) = extract(path, "docx")
    assert page is None
    assert text.split("\n\n") == [
        "# Kebijakan Toko",
        "# Syarat Retur",
        "Barang dapat diretur dalam 14 hari.",
        "Kemasan harus lengkap.",
        "# Jam Buka",
        "Kota | Jam buka\nBandung | 09.00",
    ]


def test_xlsx_sheet_name_is_a_heading_above_its_rows(tmp_path):
    path = tmp_path / "harga.xlsx"
    path.write_bytes(xlsx_bytes([["Produk", "Harga"], ["Kabel USB", 15000], ["Charger 20W", 85000]], sheet="November"))
    ((page, text),) = extract(path, "xlsx")
    assert page is None
    assert text == "# November\n\nProduk | Harga\nKabel USB | 15000\nCharger 20W | 85000"
