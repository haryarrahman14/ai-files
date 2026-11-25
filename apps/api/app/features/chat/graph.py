"""The ask flow as a LangGraph graph: a small, explicit state machine for answering one question.

    START ─┬─ (room has history) ─> rewrite ─┐
           └─ (first question) ──────────────┴─> retrieve ─┬─ (nothing relevant) ─> not_found ─> END
                                                           └─ (chunks found) ─────> answer ────> END

- `rewrite` turns a follow-up ("kalau yang itu berapa lama?") into a standalone question, for retrieval only.
  With no history it is skipped, so the first question of a room costs no extra model call.
- `retrieve` runs our hybrid search through the LangChain retriever (`ChunkRetriever`).
- `not_found` sends the fixed reply and never calls the chat model.
- `answer` streams the chat model's tokens.

Both last steps hand their text out token by token through LangGraph's stream writer (`stream_mode="custom"`), so
the HTTP layer forwards them as server-sent events while the model is still writing. Neither step decides what
is stored or what the citations are: the service does that from the final state.

What a step needs that is not state (the model and the retriever) comes in as the run's `context`, so the graph
is compiled once and every request brings its own retriever (it holds that request's database session).
"""

from dataclasses import dataclass
from typing import Any, NotRequired, TypedDict

from langchain_core.documents import Document
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.features.chat.prompt import build_messages, rewrite_messages
from app.features.chat.retrieval import ChunkRetriever
from app.platform.config import settings

NOT_FOUND = (
    "Sorry, I couldn't find the answer in our documents. Try asking in other words, or contact our team for more help."
)


class AskState(TypedDict):
    question: str  # as the customer typed it; the answer always sees this
    history: list[tuple[str, str]]  # (role, content), oldest first
    standalone: NotRequired[str]  # what retrieval searches for: the rewrite, or the question itself
    documents: NotRequired[list[Document]]  # retrieved chunks, best first; empty means not grounded
    answer: NotRequired[str]  # the full reply, once a last step has run


@dataclass
class AskContext:
    llm: Any  # app.platform.llm.LLM, or the tests' fake
    retriever: ChunkRetriever


def needs_rewrite(state: AskState) -> str:
    return "rewrite" if state["history"] else "retrieve"


async def rewrite(state: AskState, runtime: Runtime[AskContext]) -> dict:
    """One short model call. A blank reply keeps the question as asked; a long one is cut to a question's size."""
    reply = await runtime.context.llm.rewrite(rewrite_messages(state["question"], state["history"]))
    standalone = " ".join(reply.split())[: settings.max_message_chars]
    return {"standalone": standalone or state["question"]}


async def retrieve(state: AskState, runtime: Runtime[AskContext]) -> dict:
    query = state.get("standalone", state["question"])
    return {"documents": await runtime.context.retriever.ainvoke(query)}


def found_anything(state: AskState) -> str:
    return "answer" if state["documents"] else "not_found"


async def not_found(state: AskState, runtime: Runtime[AskContext]) -> dict:
    runtime.stream_writer(NOT_FOUND)
    return {"answer": NOT_FOUND}


async def answer(state: AskState, runtime: Runtime[AskContext]) -> dict:
    chunks = [(doc.metadata["name"], doc.page_content) for doc in state["documents"]]
    parts = []
    async for token in runtime.context.llm.stream(build_messages(state["question"], chunks, state["history"])):
        parts.append(token)
        runtime.stream_writer(token)
    return {"answer": "".join(parts)}


def build_ask_graph():
    graph = StateGraph(AskState, context_schema=AskContext)
    graph.add_node("rewrite", rewrite)
    graph.add_node("retrieve", retrieve)
    graph.add_node("not_found", not_found)
    graph.add_node("answer", answer)
    graph.add_conditional_edges(START, needs_rewrite, ["rewrite", "retrieve"])
    graph.add_edge("rewrite", "retrieve")
    graph.add_conditional_edges("retrieve", found_anything, ["answer", "not_found"])
    graph.add_edge("not_found", END)
    graph.add_edge("answer", END)
    return graph.compile(name="ask")


ask_graph = build_ask_graph()
