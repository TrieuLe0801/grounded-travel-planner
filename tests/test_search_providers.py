"""Offline checks for Brave adapter and cooperating search providers."""

from __future__ import annotations

from threading import Barrier
from urllib.parse import parse_qs, urlparse

import pytest

from grounded_travel_planner.adapters.search import (
    BravePlaceSearchProvider,
    SearchProviderGroup,
)
from grounded_travel_planner.contracts import SearchResult
from grounded_travel_planner.provider_budget import ProviderCallBudget
from grounded_travel_planner.providers import ProviderError


def _result(url: str, title: str) -> SearchResult:
    return SearchResult(source_id=title, title=title, url=url)


def test_brave_requires_key_without_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BRAVE_SEARCH_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="not configured"):
        BravePlaceSearchProvider().search_places(
            "Hue", max_results=2, thread_id="thread"
        )


def test_brave_uses_configured_endpoint_and_normalizes_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return (
                b'{"web":{"results":[{"title":"Hue Citadel","url":'
                b'"https://example.test/citadel/","description":"Hours 09:00"}]}}'
            )

    def fake_urlopen(request, timeout):
        observed["request"] = request
        observed["timeout"] = timeout
        return Response()

    monkeypatch.setenv("BRAVE_SEARCH_API_KEY", "offline-key")
    monkeypatch.setenv("BRAVE_SEARCH_ENDPOINT", "https://search.test/web")
    monkeypatch.setattr("grounded_travel_planner.adapters.search.urlopen", fake_urlopen)

    provider = BravePlaceSearchProvider()
    provider.set_provider_budget(ProviderCallBudget())
    results = provider.search_places(
        "Hue sightseeing", max_results=3, thread_id="thread"
    )

    request = observed["request"]
    assert request.get_header("X-subscription-token") == "offline-key"
    assert parse_qs(urlparse(request.full_url).query) == {
        "q": ["Hue sightseeing"],
        "count": ["3"],
    }
    assert observed["timeout"] == 15
    assert len(results) == 1
    assert str(results[0].url) == "https://example.test/citadel"
    assert results[0].supports_opening_hours is True


def test_search_group_runs_in_parallel_and_keeps_successful_results() -> None:
    barrier = Barrier(2, timeout=2)

    class Provider:
        def __init__(self, results=None, error=None):
            self.results = results or []
            self.error = error
            self.calls = 0

        def search_places(self, *_args, **_kwargs):
            self.calls += 1
            barrier.wait()
            if self.error:
                raise self.error
            return self.results

    tavily = Provider(error=ProviderError("Tavily offline"))
    brave = Provider(
        results=[
            _result("https://example.test/a", "A"),
            _result("https://example.test/b", "B"),
        ]
    )

    results = SearchProviderGroup(tavily, brave).search_places(
        "query", max_results=2, thread_id="thread"
    )

    assert [result.title for result in results] == ["A", "B"]
    assert tavily.calls == brave.calls == 1


def test_search_group_keeps_tavily_first_and_stops_at_result_limit() -> None:
    class Provider:
        def __init__(self, results):
            self.results = results
            self.calls = 0

        def search_places(self, *_args, **_kwargs):
            self.calls += 1
            return self.results

    tavily = Provider([_result("https://example.test/a/", "Tavily A")])
    brave = Provider(
        [
            _result("https://example.test/a", "Duplicate A"),
            _result("https://example.test/b", "Brave B"),
        ]
    )

    results = SearchProviderGroup(tavily, brave).search_places(
        "query", max_results=2, thread_id="thread"
    )

    assert [result.title for result in results] == ["Tavily A", "Brave B"]
    assert brave.calls == 1
