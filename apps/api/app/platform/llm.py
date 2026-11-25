"""The models, through LangChain's OpenAI integration: any OpenAI-compatible server works (Ollama locally).

Three jobs, three methods, so the rest of the app never touches a model client:

- `embed`: vectors for chunks and questions (`OpenAIEmbeddings`, optionally on its own server).
- `stream`: the grounded answer, token by token, with a fallback model (`ChatOpenAI.astream`).
- `complete` and `rewrite`: one short, deterministic reply (the upload guard's verdict, the standalone question).

Messages are plain `{"role", "content"}` dicts; LangChain chat models accept them as they are. The chat model gets
no tools. Inside a LangGraph node these calls inherit the run's callbacks, which is how Langfuse sees them.
"""

from collections.abc import AsyncIterator
from functools import cache
from typing import Annotated

from fastapi import Depends
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from openai import APIError

from app.platform.config import settings

# Models that reason before answering spend output tokens on it: with a one-word cap they return nothing, and an
# empty guard verdict quarantines the chunk. Measured on gpt-6-luna and deepseek-v4.1-flash.
SHORT_REPLY_TOKENS = 1024


class LLM:
    def __init__(self) -> None:
        self.embeddings = OpenAIEmbeddings(
            model=settings.embed_model,
            base_url=settings.embed_base_url or settings.llm_base_url,
            api_key=settings.embed_api_key or settings.llm_api_key,
            # By default the text is cut into tiktoken ids first, which only OpenAI's own server accepts.
            check_embedding_ctx_length=False,
        )

    def chat_model(self, model: str, *, temperature: float, max_tokens: int | None = None) -> BaseChatModel:
        """One chat model on the chat server. Built per call, so a changed setting applies at once (tests swap it)."""
        return ChatOpenAI(
            model=model,
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            temperature=temperature,
            # ChatOpenAI sends max_tokens as max_completion_tokens, which Ollama ignores; extra_body sends it as is.
            extra_body={"max_tokens": max_tokens} if max_tokens else None,
            stream_usage=True,  # token counts on streamed answers too, for tracing
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return await self.embeddings.aembed_documents(texts)

    async def _short_reply(self, model: str, messages: list[dict], name: str) -> str:
        """`name` labels the call in a trace (run_name), so a guard verdict and a rewrite are told apart."""
        chat = self.chat_model(model, temperature=0, max_tokens=SHORT_REPLY_TOKENS)
        return (await chat.ainvoke(messages, config={"run_name": name})).text

    async def complete(self, messages: list[dict]) -> str:
        """The upload guard's verdict, on its own model when GUARD_MODEL is set."""
        return await self._short_reply(settings.guard_model or settings.llm_model, messages, "guard")

    async def rewrite(self, messages: list[dict]) -> str:
        """A follow-up turned into a standalone question. A small task, so it runs on the guard's (small) model."""
        return await self._short_reply(settings.guard_model or settings.llm_model, messages, "rewrite")

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        """Answer tokens from the main model, or from the fallback model when the main one fails before its
        first token. An answer that has started is never restarted: the reader would see it twice.

        Not `Runnable.with_fallbacks`: it commits to a model after the first streamed chunk, and the first chunk
        from an OpenAI-compatible server is often an empty one that only carries the role."""
        models = [m for m in (settings.llm_model, settings.llm_fallback_model) if m]
        for model in models:
            started = False
            try:
                chat = self.chat_model(model, temperature=0.2)
                async for chunk in chat.astream(messages, config={"run_name": "chat"}):
                    if chunk.text:
                        started = True
                        yield chunk.text
                return
            except APIError:
                if started or model == models[-1]:
                    raise


@cache
def get_llm() -> LLM:
    return LLM()


LLMDep = Annotated[LLM, Depends(get_llm)]  # tests override get_llm with a fake
