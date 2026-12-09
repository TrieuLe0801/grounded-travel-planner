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
from grounded_travel_planner.usage import account_usage_context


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
    totals = reopened.snapshot()
    assert totals["guest_model_day_used"] == 6
    assert totals["model_day_denied"] == 18
    assert totals["guest_tavily_day_used"] == 1


def test_budget_tracks_only_guest_or_authenticated_aggregate(tmp_path) -> None:
    budget = ProviderCallBudget(
        daily_token_limit=20,
        monthly_token_limit=20,
        daily_tavily_limit=20,
        monthly_tavily_limit=20,
        database_path=tmp_path / "scopes.sqlite",
    )
    budget.reserve_model(1, 1)
    with account_usage_context("internal-account-id"):
        budget.reserve_model(2, 1)
        budget.reserve_tavily()
    totals = budget.snapshot()
    assert totals["guest_model_day_used"] == 2
    assert totals["authenticated_model_day_used"] == 3
    assert totals["authenticated_tavily_day_used"] == 1
    assert "internal-account-id" not in str(totals)


def test_budget_attributes_brave_requests_separately(tmp_path) -> None:
    budget = ProviderCallBudget(
        daily_brave_limit=1,
        monthly_brave_limit=1,
        database_path=tmp_path / "brave.sqlite",
    )

    budget.reserve_brave()
    with pytest.raises(ProviderBudgetExceeded, match="brave_request_budget_exhausted"):
        budget.reserve_brave()

    totals = budget.snapshot()
    assert totals["guest_brave_day_used"] == 1
    assert totals["brave_day_used"] == 1
    assert totals["brave_day_denied"] == 1
    assert totals["guest_tavily_day_used"] == 0


def test_reduced_admin_limit_blocks_next_reservation(tmp_path) -> None:
    budget = ProviderCallBudget(
        daily_token_limit=20,
        monthly_token_limit=20,
        daily_tavily_limit=20,
        monthly_tavily_limit=20,
        database_path=tmp_path / "reduced.sqlite",
    )
    budget.reserve_model(3, 1)
    budget.set_limits(
        daily_token_limit=4,
        monthly_token_limit=4,
        daily_tavily_limit=1,
        monthly_tavily_limit=1,
    )
    with pytest.raises(ProviderBudgetExceeded, match="model_token_budget_exhausted"):
        budget.reserve_model(1, 1)


def test_admin_limit_reader_failure_denies_provider_admission() -> None:
    budget = ProviderCallBudget()
    budget.set_limits_reader(lambda: (_ for _ in ()).throw(OSError("unavailable")))
    with pytest.raises(ProviderBudgetExceeded, match="provider_budget_unavailable"):
        budget.reserve_tavily()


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


def test_blank_brave_limits_use_defaults_without_a_key(monkeypatch, tmp_path):
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    monkeypatch.setenv("GTP_BRAVE_REQUEST_LIMIT_DAILY", "")
    monkeypatch.setenv("GTP_BRAVE_REQUEST_LIMIT_MONTHLY", " ")
    monkeypatch.setenv("GTP_PROVIDER_BUDGET_DB_PATH", str(tmp_path / "budget.sqlite"))

    totals = ProviderCallBudget.from_environment().snapshot()
    assert totals["brave_day_remaining"] == 10_000
    assert totals["brave_month_remaining"] == 100_000


@pytest.mark.parametrize("invalid", ["invalid", "0", "-1"])
def test_invalid_explicit_brave_limits_are_still_rejected(monkeypatch, invalid):
    monkeypatch.setenv("GTP_BRAVE_REQUEST_LIMIT_DAILY", invalid)
    with pytest.raises(ValueError, match="GTP_BRAVE_REQUEST_LIMIT_DAILY"):
        ProviderCallBudget.from_environment()
