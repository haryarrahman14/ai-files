"""Managing sources and rooms from the web app: detail, extracted chunks, the original file, rename and delete.

Needs Postgres (`make db`).
"""

from sqlalchemy import func, select

from app.features.chat.models import Message
from app.platform.config import settings
from app.platform.db import Session

from support import ask, docx_bytes, new_room, pdf_bytes, png_bytes, upload, xlsx_bytes

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
UNKNOWN = "00000000-0000-0000-0000-000000000000"


async def test_source_detail_includes_attempts(client):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    r = await client.get(f"/sources/{source_id}")
    assert r.status_code == 200
    source = r.json()
    assert source["id"] == source_id
    assert source["status"] == "indexed"
    assert source["attempts"] == 1
    assert (await client.get("/sources")).json()[0]["attempts"] == 1
    assert (await client.get(f"/sources/{UNKNOWN}")).status_code == 404


async def test_chunks_show_what_the_assistant_reads(client):
    paragraphs = [f"Ketentuan nomor {i}: barang dikembalikan dalam kemasan asli. " * 6 for i in range(1, 6)]
    source_id = (await upload(client, "ketentuan.docx", docx_bytes(*paragraphs))).json()["id"]
    chunks = (await client.get(f"/sources/{source_id}/chunks")).json()
    assert len(chunks) == (await client.get(f"/sources/{source_id}")).json()["chunks"] > 1
    assert [set(c) for c in chunks] == [{"id", "page", "text", "quarantined"}] * len(chunks)
    assert [c["id"] for c in chunks] == sorted(c["id"] for c in chunks)
    assert chunks[0]["text"].startswith("Ketentuan nomor 1")
    assert (await client.get(f"/sources/{UNKNOWN}/chunks")).status_code == 404


async def test_pdf_and_images_open_inline_in_a_sandbox(client):
    for name, data, mime in [
        ("kebijakan.pdf", pdf_bytes("Refund 7 hari"), "application/pdf"),
        ("brosur.png", png_bytes(), "image/png"),
    ]:
        source_id = (await upload(client, name, data)).json()["id"]
        r = await client.get(f"/sources/{source_id}/file")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith(mime)
        assert r.headers["content-disposition"].startswith("inline")
        assert r.headers["x-content-type-options"] == "nosniff"
        assert "sandbox" in r.headers["content-security-policy"]
        assert r.content[:4] in (b"%PDF", b"\x89PNG")


async def test_word_and_excel_are_always_downloaded(client):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    r = await client.get(f"/sources/{source_id}/file")
    assert r.status_code == 200
    assert r.headers["content-disposition"].startswith("attachment")
    assert r.headers["x-content-type-options"] == "nosniff"


async def test_download_flag_forces_an_attachment(client):
    source_id = (await upload(client, "kebijakan.pdf", pdf_bytes("Refund 7 hari"))).json()["id"]
    r = await client.get(f"/sources/{source_id}/file", params={"download": "1"})
    assert r.headers["content-disposition"].startswith("attachment")


async def test_hostile_file_name_cannot_break_the_header(client):
    name = 'a"; filename=evil.html\r\nX-Evil: 1 é.pdf'
    source_id = (await upload(client, name, pdf_bytes("Refund 7 hari"))).json()["id"]
    r = await client.get(f"/sources/{source_id}/file")
    assert "x-evil" not in r.headers
    disposition = r.headers["content-disposition"]
    assert "evil.html" not in disposition.split("filename*=")[0]
    assert "filename*=UTF-8''" in disposition


async def test_file_of_an_unknown_or_deleted_source_is_404(client, uploads):
    assert (await client.get(f"/sources/{UNKNOWN}/file")).status_code == 404
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    for path in uploads.iterdir():
        path.unlink()  # the row is there, the file is gone
    assert (await client.get(f"/sources/{source_id}/file")).status_code == 404


async def test_room_can_be_renamed(client):
    room = await new_room(client)
    r = await client.patch(f"/rooms/{room}", json={"title": "  Refund pesanan #2291  "})
    assert r.status_code == 200
    assert r.json()["title"] == "Refund pesanan #2291"
    assert (await client.get("/rooms")).json()[0]["title"] == "Refund pesanan #2291"
    await ask(client, room, "Halo")  # the first question no longer renames it
    assert (await client.get("/rooms")).json()[0]["title"] == "Refund pesanan #2291"


async def test_room_title_must_be_sensible(client):
    room = await new_room(client)
    for title in ["", "   ", "a" * 61]:
        assert (await client.patch(f"/rooms/{room}", json={"title": title})).status_code == 422
    assert (await client.patch(f"/rooms/{UNKNOWN}", json={"title": "x"})).status_code == 404


async def test_deleting_a_room_removes_its_messages(client):
    room, other = await new_room(client), await new_room(client)
    await ask(client, room, "Halo")
    await ask(client, other, "Halo juga")
    assert (await client.delete(f"/rooms/{room}")).status_code == 204
    assert [r["id"] for r in (await client.get("/rooms")).json()] == [other]
    async with Session() as session:
        assert await session.scalar(select(func.count()).select_from(Message)) == 2
    assert (await client.delete(f"/rooms/{room}")).status_code == 404


async def test_rename_is_allowed_from_the_web_app_only(client):
    def preflight(origin):
        return client.options("/rooms/x", headers={"Origin": origin, "Access-Control-Request-Method": "PATCH"})

    assert (await preflight(settings.web_origin)).headers["access-control-allow-origin"] == settings.web_origin
    room = await new_room(client)
    r = await client.patch(f"/rooms/{room}", json={"title": "x"}, headers={"Origin": "http://evil.test"})
    assert r.status_code == 403


async def test_word_preview_is_a_sandboxed_html_page_with_the_document_text(client):
    data = docx_bytes(
        "Kebijakan Retur", REFUND, "<script>alert(1)</script>", table=[["Kota", "Jam buka"], ["Bandung", "09.00"]]
    )
    source_id = (await upload(client, "refund.docx", data)).json()["id"]
    r = await client.get(f"/sources/{source_id}/preview")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in r.headers["content-security-policy"]
    assert "script-src" not in r.headers["content-security-policy"] or "'none'" in r.headers["content-security-policy"]
    assert REFUND in r.text
    assert "<table" in r.text and "Bandung" in r.text
    assert "<script>" not in r.text  # document text is escaped, never markup


async def test_excel_preview_shows_every_sheet_as_a_table(client):
    data = xlsx_bytes([["Produk", "Harga"], ["Kabel USB", 15000], ["<b>Charger</b>", 85000]], sheet="November")
    source_id = (await upload(client, "harga.xlsx", data)).json()["id"]
    r = await client.get(f"/sources/{source_id}/preview")
    assert r.status_code == 200
    assert "November" in r.text
    assert "Kabel USB" in r.text and "15000" in r.text
    assert "<b>Charger</b>" not in r.text
    assert "&lt;b&gt;Charger&lt;/b&gt;" in r.text


async def test_preview_is_only_for_word_and_excel(client):
    source_id = (await upload(client, "kebijakan.pdf", pdf_bytes("Refund 7 hari"))).json()["id"]
    assert (await client.get(f"/sources/{source_id}/preview")).status_code == 404
    assert (await client.get(f"/sources/{UNKNOWN}/preview")).status_code == 404


async def test_a_missing_file_opened_in_a_frame_shows_a_calm_page_not_json(client, uploads):
    source_id = (await upload(client, "harga.xlsx", xlsx_bytes([["Produk", "Harga"]]))).json()["id"]
    for path in uploads.iterdir():
        path.unlink()
    for endpoint in ("file", "preview"):
        r = await client.get(f"/sources/{source_id}/{endpoint}", headers={"Accept": "text/html,*/*;q=0.8"})
        assert r.status_code == 404
        assert r.headers["content-type"].startswith("text/html")
        assert "sandbox" in r.headers["content-security-policy"]
        assert "The stored file is missing." in r.text
        assert '{"detail"' not in r.text
        # an API client that asks for JSON still gets JSON
        assert (await client.get(f"/sources/{source_id}/{endpoint}")).json() == {
            "detail": "The stored file is missing."
        }
