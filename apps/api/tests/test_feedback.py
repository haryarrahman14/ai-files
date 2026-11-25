"""Thumbs up or down on an answer: stored with the message, and sent to Langfuse as a score when tracing is on.

Needs Postgres (`make db`).
"""

from app.features.chat import service
from app.platform import tracing

from support import ask, docx_bytes, new_room, upload

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
UNKNOWN = "00000000-0000-0000-0000-000000000000"


class FakeLangfuse:
    def __init__(self) -> None:
        self.scores: list[dict] = []

    def create_score(self, **score) -> None:
        self.scores.append(score)


async def answered(client) -> tuple[str, str]:
    await upload(client, "refund.docx", docx_bytes(REFUND))
    room = await new_room(client)
    reply = await ask(client, room, "Berapa lama proses refund?")
    return room, reply.done["id"]


async def test_feedback_is_stored_with_the_answer_and_can_change(client):
    room, answer = await answered(client)
    assert (await client.post(f"/messages/{answer}/feedback", json={"value": "up"})).status_code == 204
    messages = (await client.get(f"/rooms/{room}/messages")).json()
    assert [m["feedback"] for m in messages] == [None, "up"]

    await client.post(f"/messages/{answer}/feedback", json={"value": "down"})
    assert (await client.get(f"/rooms/{room}/messages")).json()[1]["feedback"] == "down"


async def test_feedback_is_only_up_or_down_and_only_on_answers(client):
    room, answer = await answered(client)
    question = (await client.get(f"/rooms/{room}/messages")).json()[0]["id"]
    assert (await client.post(f"/messages/{answer}/feedback", json={"value": "meh"})).status_code == 422
    assert (await client.post(f"/messages/{question}/feedback", json={"value": "up"})).status_code == 422
    assert (await client.post(f"/messages/{UNKNOWN}/feedback", json={"value": "up"})).status_code == 404


async def test_with_tracing_on_feedback_becomes_a_score_on_the_answers_trace(client, monkeypatch):
    fake = FakeLangfuse()
    trace_id = "b" * 32
    monkeypatch.setattr(service, "new_trace", lambda: (trace_id, []))
    monkeypatch.setattr(tracing, "langfuse", lambda: fake)
    _, answer = await answered(client)

    await client.post(f"/messages/{answer}/feedback", json={"value": "down"})
    await client.post(f"/messages/{answer}/feedback", json={"value": "up"})
    first, second = fake.scores
    assert first == {
        "trace_id": trace_id,
        "score_id": first["score_id"],
        "name": "user-feedback",
        "value": 0,
        "data_type": "BOOLEAN",
    }
    assert second["value"] == 1
    assert second["score_id"] == first["score_id"]  # the same score is updated, not a second one added


def test_tracing_is_off_unless_langfuse_keys_are_set():
    tracing.langfuse.cache_clear()
    assert tracing.langfuse() is None
    assert tracing.new_trace() == (None, [])
