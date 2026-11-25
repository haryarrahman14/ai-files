"""Text extraction: every supported file type becomes a list of (page, text)."""

from app.features.sources.ingest.extract import extract

from support import docx_bytes, pdf_bytes, png_bytes, xlsx_bytes


def text_of(pages) -> str:
    return "\n".join(text for _, text in pages)


def test_docx_paragraphs_and_tables(tmp_path):
    path = tmp_path / "faq.docx"
    path.write_bytes(docx_bytes("Refund diproses 7 hari kerja.", table=[["Kota", "Jam buka"], ["Bandung", "09.00"]]))
    text = text_of(extract(path, "docx"))
    assert "Refund diproses 7 hari kerja." in text
    assert "Bandung" in text
    assert "09.00" in text


def test_xlsx_keeps_sheet_name_and_cell_values(tmp_path):
    path = tmp_path / "harga.xlsx"
    path.write_bytes(xlsx_bytes([["Produk", "Harga"], ["Kabel USB", 15000]], sheet="November"))
    text = text_of(extract(path, "xlsx"))
    assert "November" in text
    assert "Kabel USB" in text
    assert "15000" in text


def test_pdf_text_comes_with_its_page_number(tmp_path):
    path = tmp_path / "kebijakan.pdf"
    path.write_bytes(pdf_bytes("Garansi berlaku 12 bulan"))
    pages = extract(path, "pdf")
    assert [page for page, _ in pages] == [1]
    assert "Garansi berlaku 12 bulan" in pages[0][1]


def test_image_text_is_read_with_ocr(tmp_path):
    path = tmp_path / "brosur.png"
    path.write_bytes(png_bytes("GARANSI 12 BULAN"))
    assert "GARANSI" in text_of(extract(path, "image")).upper()
