"""Offline checks for atomic provider admission before network calls."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import BaseModel

from grounded_travel_planner.adapters.model import (
    ChatOpenAIStructuredModel,
    OllamaStructuredChatModel,
)
from grounded_travel_planner.adapters.search import TavilyPlaceSearchProvider
from grounded_travel_planner.provider_budget import (
    ProviderBudgetExceeded,
    ProviderCallBudget,
)
from grounded_travel_planner.providers import ProviderError


class _Reply(BaseModel):
    message: str


def test_budget_reserves_input_and_output_atomically_across_workers(tmp_path) -> None:
    options = {
        "daily_token_limit": 6,
        "monthly_token_limit": 6,
        "daily_tavily_limit": 1,
        "monthly_tavily_limit": 1,
        "database_path": tmp_path / "budget.sqlite",
    }
    budgets = [ProviderCallBudget(**options), ProviderCallBudget(**options)]

    def reserve(index: int) -> bool:
        try:
            budgets[index % len(budgets)].reserve_model(1, 1)
        except ProviderBudgetExceeded:
            return False
        return True

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(reserve, range(20)))

    assert sum(results) == 3
    reopened = ProviderCallBudget(**options)
    with pytest.raises(ProviderBudgetExceeded):
        reopened.reserve_model(1, 1)
    budgets[0].reserve_tavily()
    with pytest.raises(ProviderBudgetExceeded):
        budgets[1].reserve_tavily()


def test_over_budget_model_never_invokes_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class FakeChatOpenAI:
        def __init__(self, **kwargs) -> None:
            pass

        def with_structured_output(self, *args, **kwargs):
            return self

        def invoke(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            return {"parsed": _Reply(message="unexpected"), "raw": None}

    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)
    budget = ProviderCallBudget(
        daily_token_limit=1,
        monthly_token_limit=1,
        daily_tavily_limit=1,
        monthly_tavily_limit=1,
    )
    model = ChatOpenAIStructuredModel("offline-test")
    model.set_provider_budget(budget)

    with pytest.raises(ProviderBudgetExceeded):
        model.generate_structured("input", _Reply)
    assert calls == 0


def test_over_budget_tavily_never_calls_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class FakeTavilyClient:
        def __init__(self, *, api_key: str) -> None:
            assert api_key == "offline-key"

        def search(self, **kwargs):
            nonlocal calls
            calls += 1
            return {"results": []}

    monkeypatch.setenv("TAVILY_API_KEY", "offline-key")
    monkeypatch.setattr("tavily.TavilyClient", FakeTavilyClient)
    budget = ProviderCallBudget(
        daily_token_limit=100,
        monthly_token_limit=100,
        daily_tavily_limit=1,
        monthly_tavily_limit=1,
    )
    provider = TavilyPlaceSearchProvider()
    provider.set_provider_budget(budget)

    provider.search_places("first", max_results=1, thread_id="test")
    with pytest.raises(ProviderError, match="tavily_request_budget_exhausted"):
        provider.search_places("second", max_results=1, thread_id="test")
    assert calls == 1


def test_over_budget_ollama_never_invokes_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class FakeChatOllama:
        def __init__(self, **kwargs) -> None:
            pass

        def with_structured_output(self, *args, **kwargs):
            return self

        def invoke(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            return {"parsed": _Reply(message="unexpected"), "raw": None}

    monkeypatch.setattr("langchain_ollama.ChatOllama", FakeChatOllama)
    budget = ProviderCallBudget(
        daily_token_limit=1,
        monthly_token_limit=1,
        daily_tavily_limit=1,
        monthly_tavily_limit=1,
    )
    model = OllamaStructuredChatModel("offline-test")
    model.set_provider_budget(budget)

    with pytest.raises(ProviderBudgetExceeded):
        model.generate_structured("input", _Reply)
    assert calls == 0
