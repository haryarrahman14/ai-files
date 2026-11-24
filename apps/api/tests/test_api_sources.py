"""Sources over HTTP: upload, indexing, listing, deleting. Needs Postgres (`make db`)."""

from app.platform.config import settings

from support import ask, docx_bytes, new_room, pdf_bytes, upload, zip_bytes

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."


async def test_upload_is_indexed_and_listed(client):
    r = await upload(client, "Kebijakan-Refund.docx", docx_bytes(REFUND))
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["name"] == "Kebijakan-Refund.docx"
    assert created["kind"] == "docx"

    # indexing runs as a background task, which the test transport finishes before returning
    sources = (await client.get("/sources")).json()
    assert len(sources) == 1
    assert sources[0]["id"] == created["id"]
    assert sources[0]["status"] == "indexed"
    assert sources[0]["chunks"] >= 1
    assert sources[0]["size"] > 0
    assert sources[0]["error"] is None


async def test_rejected_upload_leaves_nothing_behind(client, uploads):
    r = await upload(client, "invoice.pdf", b"MZ\x90\x00" + b"\x00" * 200)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)
    assert (await client.get("/sources")).json() == []
    assert list(uploads.iterdir()) == []


async def test_file_over_the_size_limit_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 100)
    assert (await upload(client, "kebijakan.pdf", pdf_bytes("Refund 7 hari"))).status_code == 422


async def test_original_filename_never_reaches_the_disk(client, uploads):
    r = await upload(client, "../../evil.docx", docx_bytes(REFUND))
    assert r.status_code == 201
    assert r.json()["name"] == "evil.docx"
    stored = list(uploads.iterdir())
    assert len(stored) == 1
    assert "evil" not in stored[0].name
    assert not (uploads.parent / "evil.docx").exists()
    assert not (uploads.parent.parent / "evil.docx").exists()


async def test_same_content_twice_is_a_conflict(client):
    data = docx_bytes(REFUND)
    assert (await upload(client, "a.docx", data)).status_code == 201
    assert (await upload(client, "b.docx", data)).status_code == 409
    assert len((await client.get("/sources")).json()) == 1


async def test_file_that_cannot_be_parsed_is_marked_failed(client):
    broken = zip_bytes({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"this is not xml"})
    assert (await upload(client, "rusak.docx", broken)).status_code == 201
    source = (await client.get("/sources")).json()[0]
    assert source["status"] == "failed"
    assert source["chunks"] == 0
    assert source["error"]


async def test_deleted_source_is_gone_from_disk_and_from_answers(client, uploads, llm):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    assert (await client.delete(f"/sources/{source_id}")).status_code == 204
    assert (await client.get("/sources")).json() == []
    assert list(uploads.iterdir()) == []
    assert (await client.delete(f"/sources/{source_id}")).status_code == 404

    reply = await ask(client, await new_room(client), "Berapa lama proses refund?")
    assert reply.done["grounded"] is False
    assert llm.calls == []


async def test_browser_requests_are_allowed_only_from_the_web_app(client):
    def preflight(origin):
        return client.options("/sources", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})

    assert (await preflight(settings.web_origin)).headers["access-control-allow-origin"] == settings.web_origin
    assert "access-control-allow-origin" not in (await preflight("http://evil.test")).headers


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
