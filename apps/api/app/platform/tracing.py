"""Langfuse tracing, off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set.

How a question becomes one trace: `new_trace` picks the trace id up front and returns Langfuse's LangChain callback
handler bound to it. The ask graph runs with that handler in its config, so every LangChain run inside it (the
graph, its nodes, the retriever, each model call) becomes an observation of that one trace, with inputs, outputs,
token counts and timings. The id is stored with the answer, which is how a later thumbs up or down finds its trace.
"""

from functools import cache

from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from app.platform.config import settings

FEEDBACK_SCORE = "user-feedback"


@cache
def langfuse() -> Langfuse | None:
    """The one Langfuse client, or None when tracing is off. It sends in the background, in batches."""
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
    )


def new_trace() -> tuple[str | None, list[BaseCallbackHandler]]:
    """A fresh trace id and the callbacks that report to it; (None, []) when tracing is off."""
    client = langfuse()
    if client is None:
        return None, []
    trace_id = client.create_trace_id()
    handler = CallbackHandler(public_key=settings.langfuse_public_key, trace_context={"trace_id": trace_id})
    return trace_id, [handler]


def score_feedback(trace_id: str | None, score_id: str, up: bool) -> None:
    """A reader's thumbs up (1) or down (0) as a boolean score on the answer's trace. The same score_id each time,
    so changing the vote updates the score instead of adding a second one."""
    client = langfuse()
    if client is None or trace_id is None:
        return
    client.create_score(trace_id=trace_id, score_id=score_id, name=FEEDBACK_SCORE, value=int(up), data_type="BOOLEAN")


def flush() -> None:
    """Send what is still queued; called when the API stops."""
    client = langfuse()
    if client is not None:
        client.shutdown()
