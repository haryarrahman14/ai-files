"""Model routing: chat falls back to a second model, and the upload guard can run on its own model."""

from types import SimpleNamespace

import httpx
import pytest
from openai import APIConnectionError

from app.platform.config import settings
from app.platform.llm import LLM


def chunk(text):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


class FakeCompletions:
    """Stands in for client.chat.completions: `plans` maps a model to the tokens it yields; None means it is down,
    and an exception inside the list is raised at that point of the stream."""

    def __init__(self, plans):
        self.plans = plans
        self.asked = []

    async def create(self, *, model, stream=False, **_):
        self.asked.append(model)
        plan = self.plans[model]
        if plan is None:
            raise APIConnectionError(request=httpx.Request("POST", "http://model.test"))
        if not stream:
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="".join(plan)))])

        async def parts():
            for item in plan:
                if isinstance(item, Exception):
                    raise item
                yield chunk(item)

        return parts()


def llm_with(plans) -> tuple[LLM, FakeCompletions]:
    llm, completions = LLM(), FakeCompletions(plans)
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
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
