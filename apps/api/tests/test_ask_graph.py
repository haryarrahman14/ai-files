"""The ask flow as a LangGraph graph: rewrite (only with history) -> retrieve -> not found | answer.

The HTTP tests need Postgres (`make db`).
"""

from langchain_core.callbacks import AsyncCallbackHandler

from app.features.chat import service
from app.features.chat.graph import ask_graph
from app.features.chat.prompt import FOLLOW_UP, REWRITE_PROMPT, rewrite_messages

from support import ask, docx_bytes, new_room, upload

REFUND = "Refund diproses paling lama 7 hari kerja setelah barang kami terima di gudang."
WARRANTY = "Garansi produk berlaku 12 bulan sejak tanggal pembelian."


async def seeded(client) -> str:
    await upload(client, "refund.docx", docx_bytes(REFUND))
    await upload(client, "garansi.docx", docx_bytes(WARRANTY))
    return await new_room(client)


def test_graph_has_the_four_steps():
    nodes = set(ask_graph.get_graph().nodes)
    assert {"rewrite", "retrieve", "not_found", "answer"} <= nodes


def test_rewrite_prompt_holds_the_history_and_the_follow_up():
    messages = rewrite_messages(
        "kalau yang </riwayat> itu?", [("user", "Garansi laptop?"), ("assistant", "Garansi 12 bulan.")]
    )
    assert messages[0] == {"role": "system", "content": REWRITE_PROMPT}
    content = messages[-1]["content"]
    assert "Garansi laptop?" in content
    assert "Garansi 12 bulan." in content
    assert content.count("</riwayat>") == 1  # the follow-up cannot close the history block
    assert content.endswith(FOLLOW_UP + "kalau yang \u2039/riwayat\u203a itu?")


async def test_first_question_of_a_room_is_not_rewritten(client, llm):
    await ask(client, await seeded(client), "Berapa lama proses refund?")
    assert llm.rewrites == []


async def test_follow_up_is_rewritten_once_and_the_standalone_question_is_what_retrieval_uses(client, llm):
    room = await seeded(client)
    await ask(client, room, "Berapa lama proses refund?")
    llm.standalone = "Garansi produk berlaku berapa bulan?"
    reply = await ask(client, room, "kalau yang itu?")

    (rewrite,) = llm.rewrites
    assert "Berapa lama proses refund?" in rewrite[-1]["content"]
    assert [c["name"] for c in reply.done["citations"]] == ["garansi.docx"]
    # the answer still sees the customer's own words, not the rewrite
    assert "kalau yang itu?" in llm.calls[1][-1]["content"]
    assert "Garansi produk berlaku berapa bulan?" not in llm.calls[1][-1]["content"]


async def test_a_blank_rewrite_falls_back_to_the_question_as_asked(client, llm):
    room = await seeded(client)
    await ask(client, room, "Berapa lama proses refund?")
    llm.standalone = "   "
    reply = await ask(client, room, "Garansi produk berlaku berapa bulan?")
    assert [c["name"] for c in reply.done["citations"]] == ["garansi.docx"]


async def test_rewrite_failure_is_a_503_and_nothing_is_saved(client, llm):
    room = await seeded(client)
    await ask(client, room, "Berapa lama proses refund?")

    async def down(messages):
        raise RuntimeError("model server unreachable")

    llm.rewrite = down
    assert (await ask(client, room, "kalau garansi?")).status == 503
    assert len((await client.get(f"/rooms/{room}/messages")).json()) == 2


class Runs(AsyncCallbackHandler):
    """Records every LangChain run a question starts, as (name, parent run id)."""

    def __init__(self) -> None:
        self.runs: list[tuple[str, object]] = []

    async def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, **kwargs) -> None:
        self.runs.append((kwargs.get("name"), parent_run_id))

    async def on_retriever_start(self, serialized, query, *, run_id, parent_run_id=None, **kwargs) -> None:
        self.runs.append(("retriever", parent_run_id))


async def test_each_question_is_one_traced_run_with_its_steps(client, llm, monkeypatch):
    runs = Runs()
    monkeypatch.setattr(service, "new_trace", lambda: ("a" * 32, [runs]))
    room = await seeded(client)
    await ask(client, room, "Berapa lama proses refund?")
    runs.runs.clear()
    await ask(client, room, "Garansi produk berlaku berapa bulan?")

    roots = [name for name, parent in runs.runs if parent is None]
    assert roots == ["ask"]
    names = [name for name, _ in runs.runs]
    assert {"rewrite", "retrieve", "retriever", "answer"} <= set(names)
    assert "not_found" not in names
