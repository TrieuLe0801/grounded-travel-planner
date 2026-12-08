"""Search provider adapters and bounded provider group."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from grounded_travel_planner.contracts import (
    SEARCH_SNIPPET_MAX_LENGTH,
    SearchResult,
)
from grounded_travel_planner.provider_budget import (
    ProviderCallBudget,
    default_provider_budget,
)
from grounded_travel_planner.providers import PlaceSearchProvider, ProviderError
from utils.ids import new_id
from utils.redaction import sanitize_error

_HOURS_MARKER = re.compile(
    r"\b(?:open(?:ing)? hours?|hours?|closed)\b",
    re.IGNORECASE,
)
_TIME_MARKER = re.compile(
    r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b|\b\d{1,2}\s?(?:am|pm)\b",
    re.IGNORECASE,
)


class TavilyPlaceSearchProvider(PlaceSearchProvider):
    """Normalize Tavily results and keep only actual http(s) source URLs."""

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key
        self._provider_budget = default_provider_budget()

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        self._provider_budget = budget

    def search_places(
        self,
        query: str,
        *,
        max_results: int,
        thread_id: str,
    ) -> list[SearchResult]:
        api_key = self._api_key or os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise ProviderError("Tavily is not configured")
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=api_key)
            self._provider_budget.reserve_tavily()
            response = client.search(
                query=query[:400],
                max_results=max_results,
                search_depth="advanced",
                include_answer=False,
                include_raw_content=False,
            )
        except Exception as error:  # noqa: BLE001 - sanitize provider boundary
            raise ProviderError(
                f"Tavily search failed: {sanitize_error(error)}"
            ) from None
        raw_results = response.get("results", []) if isinstance(response, dict) else []
        results: list[SearchResult] = []
        seen_urls: set[str] = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            parsed = urlparse(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                continue
            canonical_url = url.rstrip("/")
            if canonical_url in seen_urls:
                continue
            seen_urls.add(canonical_url)
            content = str(item.get("content") or item.get("snippet") or "").strip()
            supports_hours = bool(
                _HOURS_MARKER.search(content) and _TIME_MARKER.search(content)
            )
            try:
                results.append(
                    SearchResult(
                        source_id=new_id("source"),
                        title=str(item.get("title") or parsed.netloc)[:240],
                        url=canonical_url,
                        snippet=content[:SEARCH_SNIPPET_MAX_LENGTH] or None,
                        score=item.get("score"),
                        supports_opening_hours=supports_hours,
                    )
                )
            except (TypeError, ValueError):
                continue
        return results


class BravePlaceSearchProvider(PlaceSearchProvider):
    """Call Brave Search API and normalize returned web results."""

    def __init__(self, api_key: str | None = None, endpoint: str | None = None) -> None:
        self._api_key = api_key
        self._endpoint = endpoint
        self._provider_budget = default_provider_budget()

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        self._provider_budget = budget

    def search_places(
        self,
        query: str,
        *,
        max_results: int,
        thread_id: str,
    ) -> list[SearchResult]:
        del thread_id  # Brave API has no request metadata requirement.
        api_key = self._api_key or os.getenv("BRAVE_SEARCH_API_KEY")
        endpoint = (
            self._endpoint
            or os.getenv("BRAVE_SEARCH_ENDPOINT", "").strip()
            or "https://api.search.brave.com/res/v1/web/search"
        )
        if not api_key:
            raise ProviderError("Brave Search is not configured")
        parsed_endpoint = urlparse(endpoint)
        if parsed_endpoint.scheme != "https" or not parsed_endpoint.netloc:
            raise ProviderError("Brave Search endpoint must use HTTPS")
        url = f"{endpoint}?{urlencode({'q': query[:400], 'count': max_results})}"
        request = Request(
            url,
            headers={"Accept": "application/json", "X-Subscription-Token": api_key},
        )
        try:
            self._provider_budget.reserve_brave()
            with urlopen(request, timeout=15) as response:
                payload = json.loads(response.read())
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as error:
            raise ProviderError(
                f"Brave Search failed: {sanitize_error(error)}"
            ) from None
        web = payload.get("web", {}) if isinstance(payload, dict) else {}
        raw_results = web.get("results", []) if isinstance(web, dict) else []
        return _normalize_results(raw_results)


class SearchProviderGroup(PlaceSearchProvider):
    """Use Tavily first; consult Brave only for missing unique results."""

    def __init__(
        self, tavily: PlaceSearchProvider, brave: PlaceSearchProvider | None = None
    ) -> None:
        self.providers = (tavily,) if brave is None else (tavily, brave)

    @classmethod
    def from_environment(cls) -> "SearchProviderGroup":
        # The planner may save citations. A key alone does not permit that.
        allow_persistence = (
            os.getenv("GTP_BRAVE_SEARCH_ALLOW_PERSISTENCE", "").strip().lower()
            == "true"
        )
        api_key = os.getenv("BRAVE_SEARCH_API_KEY", "").strip()
        brave = (
            BravePlaceSearchProvider(api_key=api_key)
            if allow_persistence and api_key
            else None
        )
        return cls(TavilyPlaceSearchProvider(), brave)

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        for provider in self.providers:
            setter = getattr(provider, "set_provider_budget", None)
            if callable(setter):
                setter(budget)

    def search_places(
        self,
        query: str,
        *,
        max_results: int,
        thread_id: str,
    ) -> list[SearchResult]:
        if max_results <= 0:
            return []
        results: list[SearchResult] = []
        errors: list[str] = []
        succeeded = False
        seen: set[str] = set()
        # Keep reservations on the caller thread so account usage stays attached.
        for provider in self.providers:
            try:
                found = provider.search_places(
                    query, max_results=max_results, thread_id=thread_id
                )
                succeeded = True
            except Exception as error:  # noqa: BLE001 - isolate provider failures
                errors.append(f"{type(provider).__name__}: {sanitize_error(error)}")
                continue
            for item in found:
                canonical_url = str(item.url).rstrip("/")
                if canonical_url in seen:
                    continue
                seen.add(canonical_url)
                results.append(item)
                if len(results) >= max_results:
                    return results
        if not succeeded and errors:
            raise ProviderError("Search providers failed: " + "; ".join(errors))
        return results


def _normalize_results(raw_results: object) -> list[SearchResult]:
    results: list[SearchResult] = []
    seen_urls: set[str] = set()
    if not isinstance(raw_results, list):
        return results
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            continue
        canonical_url = url.rstrip("/")
        if canonical_url in seen_urls:
            continue
        seen_urls.add(canonical_url)
        content = str(
            item.get("content") or item.get("description") or item.get("snippet") or ""
        ).strip()
        supports_hours = bool(
            _HOURS_MARKER.search(content) and _TIME_MARKER.search(content)
        )
        try:
            results.append(
                SearchResult(
                    source_id=new_id("source"),
                    title=str(item.get("title") or parsed.netloc)[:240],
                    url=canonical_url,
                    snippet=content[:SEARCH_SNIPPET_MAX_LENGTH] or None,
                    score=item.get("score"),
                    supports_opening_hours=supports_hours,
                    provider="brave",
                )
            )
        except (TypeError, ValueError):
            continue
    return results
