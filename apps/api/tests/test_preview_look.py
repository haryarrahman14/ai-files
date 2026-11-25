"""Previews look like the file they come from: a spreadsheet grid for Excel, a page for Word. Needs Postgres."""

import io
import re

from docx import Document
from openpyxl import Workbook

from support import upload


def two_sheets() -> bytes:
    book = Workbook()
    prices = book.active
    prices.title = "Harga"
    for row in [["Produk", "Harga", "Stok"], ["Kabel USB", 15000, 310], ["Charger 20W", 85000, 190]]:
        prices.append(row)
    branches = book.create_sheet("Cabang")
    branches.append(["Kota", "Jam"])
    branches.append(["Bandung", "09.00"])
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def styled_doc() -> bytes:
    doc = Document()
    doc.add_heading("Kebijakan Toko", level=0)
    doc.add_heading("Syarat Retur", level=1)
    p = doc.add_paragraph("Barang harus ")
    p.add_run("belum dipakai").bold = True
    p.add_run(" dan ")
    p.add_run("lengkap").italic = True
    p.add_run(".")
    doc.add_paragraph("Kemasan asli", style="List Bullet")
    doc.add_paragraph("Bukti pembelian", style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


async def preview(client, name, data) -> str:
    source_id = (await upload(client, name, data)).json()["id"]
    r = await client.get(f"/sources/{source_id}/preview")
    assert r.status_code == 200
    return r.text


async def test_excel_preview_has_column_letters_row_numbers_and_a_tab_per_sheet(client):
    html = await preview(client, "harga.xlsx", two_sheets())
    for letter in ("A", "B", "C"):
        assert re.search(rf"<th[^>]*>{letter}</th>", html), letter
    for number in ("1", "2", "3"):
        assert re.search(rf"<th[^>]*>{number}</th>", html), number
    tabs = re.findall(r'<a[^>]*href="#([^"]+)"[^>]*>([^<]+)</a>', html)
    assert [name for _, name in tabs] == ["Harga", "Cabang"]
    for anchor, _ in tabs:
        assert f'id="{anchor}"' in html  # each tab opens its own sheet, without any script


async def test_excel_numbers_are_aligned_like_numbers(client):
    html = await preview(client, "harga.xlsx", two_sheets())
    assert re.search(r'<td[^>]*class="[^"]*num[^"]*"[^>]*>15000</td>', html)
    assert not re.search(r'<td[^>]*class="[^"]*num[^"]*"[^>]*>Kabel USB</td>', html)


async def test_word_preview_is_a_page_and_keeps_bold_italic_and_bullets(client):
    html = await preview(client, "kebijakan.docx", styled_doc())
    assert 'class="page"' in html
    assert "<strong>belum dipakai</strong>" in html
    assert "<em>lengkap</em>" in html
    assert re.search(r"<ul>\s*<li>Kemasan asli</li>\s*<li>Bukti pembelian</li>\s*</ul>", html)
    assert re.search(r"<h1[^>]*>Kebijakan Toko</h1>", html)
    assert re.search(r"<h2[^>]*>Syarat Retur</h2>", html)


async def test_preview_still_has_no_script(client):
    for name, data in [("harga.xlsx", two_sheets()), ("kebijakan.docx", styled_doc())]:
        assert "<script" not in (await preview(client, name, data)).lower()
