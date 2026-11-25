"""The model server, through its OpenAI-compatible API (Ollama locally). The chat model gets no tools."""

from collections.abc import AsyncIterator
from functools import cache
from typing import Annotated

from fastapi import Depends
from openai import APIError, AsyncOpenAI

from app.platform.config import settings


class LLM:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key)
        self.embedder = AsyncOpenAI(
            base_url=settings.embed_base_url or settings.llm_base_url,
            api_key=settings.embed_api_key or settings.llm_api_key,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        response = await self.embedder.embeddings.create(model=settings.embed_model, input=texts)
        return [item.embedding for item in response.data]

    async def complete(self, messages: list[dict]) -> str:
        """One short, deterministic answer (the upload guard's verdict)."""
        # Models that reason before answering spend output tokens on it: with a one-word cap they return nothing,
        # and an empty verdict quarantines the chunk. Measured on gpt-6-luna and deepseek-v4.1-flash.
        # max_tokens, not the SDK's newer max_completion_tokens: Ollama's OpenAI-compatible API reads only max_tokens.
        response = await self.client.chat.completions.create(
            model=settings.guard_model or settings.llm_model, messages=messages, temperature=0, max_tokens=1024
        )
        return response.choices[0].message.content or ""

    async def stream(self, messages: list[dict]) -> AsyncIterator[str]:
        """Answer tokens from the main model, or from the fallback model when the main one fails before its
        first token. An answer that has started is never restarted: the reader would see it twice."""
        models = [m for m in (settings.llm_model, settings.llm_fallback_model) if m]
        for model in models:
            started = False
            try:
                response = await self.client.chat.completions.create(
                    model=model, messages=messages, stream=True, temperature=0.2
                )
                async for part in response:
                    if part.choices and part.choices[0].delta.content:
                        started = True
                        yield part.choices[0].delta.content
                return
            except APIError:
                if started or model == models[-1]:
                    raise


@cache
def get_llm() -> LLM:
    return LLM()


LLMDep = Annotated[LLM, Depends(get_llm)]  # tests override get_llm with a fake
