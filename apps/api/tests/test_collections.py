"""Collections: an optional label per source, and an optional filter on a room's questions. Needs Postgres."""

from support import ask, docx_bytes, new_room

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
WARRANTY = "Garansi produk berlaku 12 bulan sejak tanggal pembelian."
UNKNOWN = "00000000-0000-0000-0000-000000000000"


async def upload_to(client, name: str, data: bytes, collection: str | None = None):
    form = {"collection": collection} if collection is not None else {}
    return await client.post("/sources", files={"file": (name, data, "application/octet-stream")}, data=form)


async def test_upload_can_set_a_collection(client):
    labelled = await upload_to(client, "refund.docx", docx_bytes(REFUND), "  Retur  ")
    assert labelled.status_code == 201
    assert labelled.json()["collection"] == "Retur"
    plain = await upload_to(client, "garansi.docx", docx_bytes(WARRANTY))
    assert plain.json()["collection"] is None
    blank = await upload_to(client, "lain.docx", docx_bytes("Toko buka setiap hari."), "   ")
    assert blank.json()["collection"] is None


async def test_upload_refuses_a_collection_label_that_is_too_long(client):
    r = await upload_to(client, "refund.docx", docx_bytes(REFUND), "x" * 41)
    assert r.status_code == 422
    assert (await client.get("/sources")).json() == []


async def test_collection_of_a_source_can_be_changed_and_cleared(client):
    source = (await upload_to(client, "refund.docx", docx_bytes(REFUND))).json()
    r = await client.patch(f"/sources/{source['id']}", json={"collection": "Retur"})
    assert r.status_code == 200
    assert r.json()["collection"] == "Retur"
    assert (await client.get(f"/sources/{source['id']}")).json()["collection"] == "Retur"
    assert (await client.patch(f"/sources/{source['id']}", json={"collection": None})).json()["collection"] is None
    assert (await client.patch(f"/sources/{source['id']}", json={"collection": " "})).json()["collection"] is None
    assert (await client.patch(f"/sources/{source['id']}", json={"collection": "x" * 41})).status_code == 422
    assert (await client.patch(f"/sources/{UNKNOWN}", json={"collection": "Retur"})).status_code == 404


async def test_room_filter_limits_its_questions_to_one_collection(client, llm):
    await upload_to(client, "refund.docx", docx_bytes(REFUND), "Retur")
    await upload_to(client, "garansi.docx", docx_bytes(WARRANTY), "Garansi")
    room = await new_room(client)
    r = await client.patch(f"/rooms/{room}", json={"collection": "Garansi"})
    assert r.status_code == 200
    assert r.json()["collection"] == "Garansi"
    assert r.json()["title"] is None  # changing the filter leaves the title alone

    outside = await ask(client, room, "Berapa lama proses refund?")
    assert outside.done["grounded"] is False
    assert llm.calls == []
    inside = await ask(client, room, "Garansi produk berlaku berapa bulan?")
    assert [c["name"] for c in inside.done["citations"]] == ["garansi.docx"]


async def test_room_filter_can_be_cleared_and_is_listed(client, llm):
    await upload_to(client, "refund.docx", docx_bytes(REFUND), "Retur")
    room = await new_room(client)
    await client.patch(f"/rooms/{room}", json={"collection": "Garansi"})
    assert (await client.get("/rooms")).json()[0]["collection"] == "Garansi"
    r = await client.patch(f"/rooms/{room}", json={"collection": None})
    assert r.json()["collection"] is None
    assert (await ask(client, room, "Berapa lama proses refund?")).done["grounded"] is True


async def test_renaming_a_room_keeps_its_filter(client):
    room = await new_room(client)
    await client.patch(f"/rooms/{room}", json={"collection": "Garansi"})
    r = await client.patch(f"/rooms/{room}", json={"title": "Garansi laptop"})
    assert r.json() | {"id": None, "updated_at": None} == {
        "id": None,
        "title": "Garansi laptop",
        "preview": None,
        "collection": "Garansi",
        "updated_at": None,
    }
