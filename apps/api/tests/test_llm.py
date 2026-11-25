"""Model routing: chat falls back to a second model, and the upload guard (and the question rewrite) can run on\nits own model. The chat models are LangChain models; these tests swap them for fakes."""

from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from openai import APIConnectionError

from app.platform.config import settings
from app.platform.llm import LLM


class FakeChat(BaseChatModel):
    """Stands in for one ChatOpenAI model: `plan` is the tokens it yields; None means it is down, and an exception
    inside the list is raised at that point of the stream."""

    model_name: str
    plan: list | None
    asked: Any  # the caller's list, shared (a `list` field would be copied on validation)

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise NotImplementedError  # the app only calls the async methods

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        self.asked.append(self.model_name)
        if self.plan is None:
            raise APIConnectionError(request=httpx.Request("POST", "http://model.test"))
        return ChatResult(generations=[ChatGeneration(message=AIMessage("".join(self.plan)))])

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        self.asked.append(self.model_name)
        if self.plan is None:
            raise APIConnectionError(request=httpx.Request("POST", "http://model.test"))
        for item in self.plan:
            if isinstance(item, Exception):
                raise item
            yield ChatGenerationChunk(message=AIMessageChunk(item))


def llm_with(plans) -> tuple[LLM, SimpleNamespace]:
    """An LLM whose chat models are fakes. `completions.asked` lists the models called, in order."""
    llm, completions = LLM(), SimpleNamespace(asked=[], options=[])

    def chat_model(model, **options):
        completions.options.append(options)
        return FakeChat(model_name=model, plan=plans[model], asked=completions.asked)

    llm.chat_model = chat_model
    return llm, completions


async def tokens(llm):
    return [t async for t in llm.stream([{"role": "user", "content": "Halo"}])]


@pytest.fixture(autouse=True)
def models(monkeypatch):
    monkeypatch.setattr(settings, "llm_model", "utama")
    monkeypatch.setattr(settings, "llm_fallback_model", "cadangan")
    monkeypatch.setattr(settings, "guard_model", "")


async def test_chat_uses_the_main_model_when_it_works():
    llm, completions = llm_with({"utama": ["Halo ", "juga"], "cadangan": ["x"]})
    assert await tokens(llm) == ["Halo ", "juga"]
    assert completions.asked == ["utama"]


async def test_chat_falls_back_when_the_main_model_is_down():
    llm, completions = llm_with({"utama": None, "cadangan": ["Halo ", "juga"]})
    assert await tokens(llm) == ["Halo ", "juga"]
    assert completions.asked == ["utama", "cadangan"]


async def test_error_is_raised_when_both_models_are_down():
    llm, completions = llm_with({"utama": None, "cadangan": None})
    with pytest.raises(APIConnectionError):
        await tokens(llm)
    assert completions.asked == ["utama", "cadangan"]


async def test_without_a_fallback_the_error_is_raised(monkeypatch):
    monkeypatch.setattr(settings, "llm_fallback_model", "")
    llm, completions = llm_with({"utama": None})
    with pytest.raises(APIConnectionError):
        await tokens(llm)
    assert completions.asked == ["utama"]


async def test_answer_that_already_started_is_never_restarted_on_another_model():
    broken = APIConnectionError(request=httpx.Request("POST", "http://model.test"))
    llm, completions = llm_with({"utama": ["Refund ", broken], "cadangan": ["x"]})
    seen = []
    with pytest.raises(APIConnectionError):
        async for token in llm.stream([{"role": "user", "content": "Halo"}]):
            seen.append(token)
    assert seen == ["Refund "]
    assert completions.asked == ["utama"]


async def test_guard_runs_on_its_own_model_when_one_is_set(monkeypatch):
    llm, completions = llm_with({"utama": ["TIDAK"], "penjaga": ["YA"]})
    assert await llm.complete([{"role": "user", "content": "x"}]) == "TIDAK"
    monkeypatch.setattr(settings, "guard_model", "penjaga")
    assert await llm.complete([{"role": "user", "content": "x"}]) == "YA"
    assert completions.asked == ["utama", "penjaga"]


async def test_guard_asks_at_temperature_zero_with_a_token_cap():
    llm, completions = llm_with({"utama": ["TIDAK"]})
    await llm.complete([{"role": "user", "content": "x"}])
    assert completions.options == [{"temperature": 0, "max_tokens": 1024}]


async def test_rewrite_runs_on_the_guard_model_at_temperature_zero(monkeypatch):
    monkeypatch.setattr(settings, "guard_model", "penjaga")
    llm, completions = llm_with({"penjaga": ["Berapa lama garansi laptop?"]})
    assert await llm.rewrite([{"role": "user", "content": "x"}]) == "Berapa lama garansi laptop?"
    assert completions.asked == ["penjaga"]
    assert completions.options == [{"temperature": 0, "max_tokens": 1024}]


def test_token_cap_is_sent_as_max_tokens_which_ollama_reads():
    """ChatOpenAI renames max_tokens to max_completion_tokens, which Ollama ignores."""
    payload = LLM().chat_model("utama", temperature=0, max_tokens=1024)._get_request_payload("Halo")
    assert payload["extra_body"] == {"max_tokens": 1024}
    assert "max_completion_tokens" not in payload


def test_embeddings_can_live_on_their_own_server(monkeypatch):
    monkeypatch.setattr(settings, "embed_base_url", "http://embed.test/v1")
    monkeypatch.setattr(settings, "embed_api_key", "kunci-embed")
    embeddings = LLM().embeddings
    assert embeddings.openai_api_base == "http://embed.test/v1"
    assert embeddings.openai_api_key.get_secret_value() == "kunci-embed"
    assert embeddings.check_embedding_ctx_length is False  # send text, not tiktoken ids a non-OpenAI server rejects
