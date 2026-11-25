"""The queue's 24-hour activity: finished attempts per hour, for the sparklines on the summary cards. Needs Postgres."""

from test_indexing_queue import queued

from app.features.sources.service import run_pending

from support import docx_bytes, upload, zip_bytes

BROKEN = zip_bytes({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"this is not xml"})


async def test_activity_is_24_hourly_buckets_of_zero_when_nothing_ran(client):
    r = await client.get("/jobs/activity")
    assert r.status_code == 200
    assert r.json() == {"done": [0] * 24, "failed": [0] * 24}


async def test_finished_attempts_land_in_the_current_hour(client, llm):
    await upload(client, "refund.docx", docx_bytes("Refund diproses paling lama 7 hari kerja."))
    await queued("rusak.docx", BROKEN)
    await run_pending(llm)

    activity = (await client.get("/jobs/activity")).json()
    assert [len(activity["done"]), len(activity["failed"])] == [24, 24]
    assert activity["done"][-1] == 1 and sum(activity["done"]) == 1  # oldest hour first, this hour last
    assert activity["failed"][-1] == 1 and sum(activity["failed"]) == 1
