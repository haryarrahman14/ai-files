"""The job monitor: every indexing attempt is recorded with its stage, timings, outcome and error, and the queue
can be summarised, filtered, retried and cancelled. Needs Postgres (`make db`)."""

from datetime import UTC, datetime

from test_indexing_queue import model_is_down, queued

from app.features.sources.service import MAX_ATTEMPTS, run_pending

from support import docx_bytes, upload, zip_bytes

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
BROKEN = zip_bytes({"[Content_Types].xml": b"<Types/>", "word/document.xml": b"this is not xml"})
STAGES = ["extract", "chunk", "guard", "embed", "save"]


async def jobs(client, state):
    r = await client.get("/jobs", params={"state": state})
    assert r.status_code == 200
    return r.json()


def parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


async def test_a_finished_upload_shows_one_attempt_through_every_stage(client):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    (job,) = await jobs(client, "done")
    assert job["id"] == source_id
    assert job["name"] == "refund.docx"
    assert job["status"] == "indexed"
    (attempt,) = job["attempts"]
    assert attempt["number"] == 1
    assert attempt["outcome"] == "succeeded"
    assert attempt["stage"] == "done"
    assert attempt["error"] is None
    assert list(attempt["timings"]) == STAGES
    assert all(isinstance(ms, int) and ms >= 0 for ms in attempt["timings"].values())
    assert parse(attempt["started_at"]) <= parse(attempt["finished_at"])
    assert await jobs(client, "active") == []
    assert await jobs(client, "failed") == []


async def test_a_model_outage_is_recorded_per_attempt_until_it_fails_for_good(client, llm):
    source = await queued("refund.docx", docx_bytes(REFUND))
    model_is_down(llm)
    await run_pending(llm)

    (job,) = await jobs(client, "active")
    (attempt,) = job["attempts"]
    assert (attempt["outcome"], attempt["stage"]) == ("retrying", "embed")
    assert attempt["error"]
    assert attempt["finished_at"] is not None

    for _ in range(MAX_ATTEMPTS):
        await run_pending(llm)
    (job,) = await jobs(client, "failed")
    assert job["id"] == str(source.id)
    assert [a["number"] for a in job["attempts"]] == [3, 2, 1]  # newest first
    assert [a["outcome"] for a in job["attempts"]] == ["failed", "retrying", "retrying"]


async def test_a_broken_file_fails_at_the_extract_stage(client, llm):
    await queued("rusak.docx", BROKEN)
    await run_pending(llm)
    (job,) = await jobs(client, "failed")
    (attempt,) = job["attempts"]
    assert (attempt["outcome"], attempt["stage"]) == ("failed", "extract")
    assert "timings" in attempt and "embed" not in attempt["timings"]


async def test_summary_counts_each_state(client, llm):
    await upload(client, "refund.docx", docx_bytes(REFUND))  # done
    await queued("rusak.docx", BROKEN)
    await run_pending(llm)  # failed
    await queued("antre.docx", docx_bytes("Menunggu giliran."))  # waiting: never claimed
    await queued("jalan.docx", docx_bytes("Sedang diproses."), attempts=1, claimed_at=datetime.now(UTC))  # running

    r = await client.get("/jobs/summary")
    assert r.status_code == 200
    assert r.json() == {"waiting": 1, "running": 1, "failed": 1, "done_24h": 1}

    names = lambda items: sorted(j["name"] for j in items)  # noqa: E731
    assert names(await jobs(client, "active")) == ["antre.docx", "jalan.docx"]
    running = next(j for j in await jobs(client, "active") if j["name"] == "jalan.docx")
    assert running["running"] is True
    waiting = next(j for j in await jobs(client, "active") if j["name"] == "antre.docx")
    assert waiting["running"] is False


async def test_retry_all_failed_puts_every_failed_job_back_in_the_queue(client, llm):
    working = llm.embed
    for name in ("a.docx", "b.docx"):
        await queued(name, docx_bytes(f"{REFUND} {name}"))
    model_is_down(llm)
    for _ in range(MAX_ATTEMPTS):
        await run_pending(llm)
    assert len(await jobs(client, "failed")) == 2

    llm.embed = working
    r = await client.post("/jobs/retry-failed")
    assert r.status_code == 202
    assert r.json() == {"count": 2}
    assert await jobs(client, "failed") == []
    assert {j["status"] for j in await jobs(client, "done")} == {"indexed"}
    assert (await client.post("/jobs/retry-failed")).json() == {"count": 0}


async def test_only_a_waiting_job_can_be_cancelled(client, llm):
    waiting = await queued("antre.docx", docx_bytes("Menunggu giliran."))
    running = await queued("jalan.docx", docx_bytes("Sedang diproses."), attempts=1, claimed_at=datetime.now(UTC))
    done = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]

    r = await client.post(f"/sources/{waiting.id}/cancel")
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["error"]) == ("failed", "Cancelled.")
    assert (await client.post(f"/sources/{running.id}/cancel")).status_code == 409
    assert (await client.post(f"/sources/{done}/cancel")).status_code == 409
    assert (await client.post("/sources/00000000-0000-0000-0000-000000000000/cancel")).status_code == 404

    await run_pending(llm)  # a cancelled job is not picked up again
    cancelled = next(j for j in await jobs(client, "failed") if j["name"] == "antre.docx")
    assert cancelled["status"] == "failed"


async def test_reindex_starts_a_fresh_history(client):
    source_id = (await upload(client, "refund.docx", docx_bytes(REFUND))).json()["id"]
    assert (await client.post(f"/sources/{source_id}/reindex")).status_code == 202
    (job,) = await jobs(client, "done")
    assert [a["number"] for a in job["attempts"]] == [1]


async def test_bad_state_is_rejected(client):
    assert (await client.get("/jobs", params={"state": "everything"})).status_code == 422
