from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, time
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel, ValidationError

from grounded_travel_planner.adapters.model import (
    ChatOpenAIStructuredModel,
    OllamaStructuredChatModel,
)
from grounded_travel_planner.adapters.search import TavilyPlaceSearchProvider
from grounded_travel_planner.agents import ChatAgent, CoordinatorAgent, PlannerAgent
from grounded_travel_planner.config import RuntimeConfig
from grounded_travel_planner.contracts import (
    SEARCH_SNIPPET_MAX_LENGTH,
    SOURCE_REFERENCE_SNIPPET_MAX_LENGTH,
    ChatResponse,
    ChatSearchDecision,
    CoordinatorDecision,
    IntentAction,
    PlaceRecommendation,
    PlanCandidate,
    PlanChangeIntent,
    PlannerPlacePatch,
    PlannerProposal,
    ResponseStatus,
    ScheduleEntry,
    SearchResult,
    SightseeingPlan,
    SourceReference,
    TripRequest,
    ValidationIssue,
)
from grounded_travel_planner.policies.change_validation import (
    validate_requested_change,
)
from grounded_travel_planner.policies.plan_commit import validate_candidate
from grounded_travel_planner.providers import ProviderError
from grounded_travel_planner.service import TravelPlannerService

T = TypeVar("T", bound=BaseModel)
COORDINATOR_TEST_MODEL = "coordinator-test-model"
PLANNER_TEST_MODEL = "planner-test-model"
CHAT_TEST_MODEL = "chat-test-model"
FALLBACK_TEST_MODEL = "ollama-fallback-test-model"


def set_required_model_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GTP_COORDINATOR_MODEL", COORDINATOR_TEST_MODEL)
    monkeypatch.setenv("GTP_PLANNER_MODEL", PLANNER_TEST_MODEL)
    monkeypatch.setenv("GTP_CHAT_MODEL", CHAT_TEST_MODEL)
    monkeypatch.setenv("GTP_OLLAMA_FALLBACK_MODEL", FALLBACK_TEST_MODEL)


class ScriptedModel:
    def __init__(
        self,
        handler: Callable[[str, type[BaseModel]], BaseModel],
        model_name: str = COORDINATOR_TEST_MODEL,
    ) -> None:
        self.handler = handler
        self.model_name = model_name
        self.calls: list[str] = []
        self.prompts: list[str] = []

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
    ) -> T:
        self.calls.append(schema.__name__)
        self.prompts.append(prompt)
        return schema.model_validate(self.handler(prompt, schema))


class FakeSearch:
    def __init__(self, results: list[SearchResult]) -> None:
        self.results = results
        self.calls: list[tuple[str, int, str]] = []

    def search_places(
        self,
        query: str,
        *,
        max_results: int,
        thread_id: str,
    ) -> list[SearchResult]:
        self.calls.append((query, max_results, thread_id))
        return self.results


class RecordingTrace:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any], str]] = []

    def record_event(
        self,
        name: str,
        payload: Mapping[str, Any],
        *,
        thread_id: str,
    ) -> None:
        self.events.append((name, dict(payload), thread_id))


def source(
    *,
    title: str = "Imperial City Hue visitor guide",
    url: str = "https://travel.example/hue/imperial-city",
    supports_hours: bool = False,
    snippet: str = "Imperial City Hue sightseeing information and visitor details",
) -> SourceReference:
    return SourceReference(
        source_id="source_1",
        title=title,
        url=url,
        snippet=snippet,
        retrieval_query="Imperial City Hue sightseeing",
        supports_opening_hours=supports_hours,
    )


def search_result() -> SearchResult:
    item = source()
    return SearchResult(
        source_id=item.source_id,
        title=item.title,
        url=item.url,
        snippet=item.snippet,
        score=0.95,
    )


def plan(
    *,
    source_reference: SourceReference | None = None,
    overlapping: bool = False,
    opening_hours: str | None = "unverified",
    opening_hours_verified: bool = False,
) -> SightseeingPlan:
    evidence = source_reference or source()
    place = PlaceRecommendation(
        place_id="place_1",
        name="Imperial City",
        description="Historic Hue citadel; description grounded by the source.",
        source_references=[evidence],
        visit_minutes_estimate=90,
        travel_minutes_estimate=20,
        opening_hours=opening_hours,
        opening_hours_verified=opening_hours_verified,
    )
    entries = [
        ScheduleEntry(
            id="entry_1",
            day_index=1,
            start_time=time(9, 0),
            end_time=time(10, 30),
            place=place,
        )
    ]
    if overlapping:
        entries.append(
            ScheduleEntry(
                id="entry_2",
                day_index=1,
                start_time=time(10, 0),
                end_time=time(11, 0),
                place=place.model_copy(update={"place_id": "place_2"}),
            )
        )
    return SightseeingPlan(
        plan_id="plan_existing",
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=2,
        entries=entries,
        summary="Estimated city sightseeing plan.",
        revision=1,
    )


def two_place_plan() -> SightseeingPlan:
    first = plan()
    museum_source = source(
        title="Hue Museum visitor information",
        url="https://travel.example/hue/museum",
        snippet="Hue Museum visitor information and exhibits.",
    )
    museum = PlaceRecommendation(
        place_id="place_museum",
        name="Hue Museum",
        description="A sourced museum recommendation.",
        source_references=[museum_source],
        visit_minutes_estimate=60,
        travel_minutes_estimate=15,
        opening_hours="unverified",
    )
    second = ScheduleEntry(
        id="entry_museum",
        day_index=1,
        start_time=time(11, 0),
        end_time=time(12, 0),
        place=museum,
    )
    return first.model_copy(update={"entries": [first.entries[0], second]})


def test_sightseeing_plan_rejects_more_than_total_entry_limit() -> None:
    existing = plan()

    with pytest.raises(ValidationError, match="at most 56 items"):
        SightseeingPlan(
            plan_id=existing.plan_id,
            destination=existing.destination,
            start_date=existing.start_date,
            day_count=14,
            entries=[existing.entries[0]] * 57,
            summary=existing.summary,
        )


def coordinator_model(action: IntentAction) -> ScriptedModel:
    def handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is CoordinatorDecision:
            return CoordinatorDecision(
                intent=PlanChangeIntent(action=action, user_message="test"),
                requires_planner=action is not IntentAction.ORDINARY_CHAT,
                response_hint="Ready to help.",
            )
        raise AssertionError(schema)

    return ScriptedModel(handler)


def chat_model() -> ScriptedModel:
    def handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is ChatSearchDecision:
            return ChatSearchDecision(should_search=False, message="Phản hồi Chat.")
        assert schema is ChatResponse
        return ChatResponse(message="Phản hồi Chat.")

    return ScriptedModel(handler)


def planner_model(candidate_plan: SightseeingPlan) -> ScriptedModel:
    def handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is PlannerPlacePatch:
            entry = candidate_plan.entries[-1]
            return PlannerPlacePatch(
                place=entry.place,
                day_index=entry.day_index,
                start_time=entry.start_time,
                end_time=entry.end_time,
                summary="candidate",
            )
        assert schema is PlannerProposal
        return PlannerProposal(plan=candidate_plan, summary="candidate")

    return ScriptedModel(handler)


def service_for(
    action: IntentAction,
    candidate_plan: SightseeingPlan,
    *,
    search: FakeSearch | None = None,
    trace: RecordingTrace | None = None,
) -> tuple[TravelPlannerService, ScriptedModel, ScriptedModel, FakeSearch]:
    coordinator_llm = coordinator_model(action)
    planner_llm = planner_model(candidate_plan)
    planner_llm.model_name = PLANNER_TEST_MODEL
    chat_llm = chat_model()
    chat_llm.model_name = CHAT_TEST_MODEL
    fake_search = search or FakeSearch([search_result()])
    config = RuntimeConfig()
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_llm),
        PlannerAgent(planner_llm),
        ChatAgent(chat_llm),
        search=fake_search,
        trace_sink=trace,
        config=config,
    )
    return service, coordinator_llm, planner_llm, fake_search


def test_runtime_roles_use_configured_models() -> None:
    service, _, _, _ = service_for(IntentAction.CREATE_TRIP, plan())

    assert service.coordinator.role == "coordinator"
    assert service.planner.role == "planner"
    assert service.coordinator.model_name == COORDINATOR_TEST_MODEL
    assert service.planner.model_name == PLANNER_TEST_MODEL
    assert service.chat.role == "chat"
    assert service.chat.model_name == CHAT_TEST_MODEL
    assert not hasattr(service.coordinator, "propose")
    assert not hasattr(service.planner, "commit")
    assert ChatOpenAIStructuredModel(COORDINATOR_TEST_MODEL).model_name == (
        COORDINATOR_TEST_MODEL
    )


def test_environment_service_assigns_models_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    config = RuntimeConfig.from_environment()

    service = TravelPlannerService.from_environment(config)

    assert config.model_name == COORDINATOR_TEST_MODEL
    assert config.planner_model_name == PLANNER_TEST_MODEL
    assert config.chat_model_name == CHAT_TEST_MODEL
    assert config.coordinator_max_output_tokens == 2048
    assert config.planner_max_output_tokens == 8192
    assert config.chat_max_output_tokens == 2048
    assert service.coordinator.model_name == COORDINATOR_TEST_MODEL
    assert service.planner.model_name == PLANNER_TEST_MODEL
    assert service.chat.model_name == CHAT_TEST_MODEL


def test_runtime_config_reads_role_output_token_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_COORDINATOR_MAX_OUTPUT_TOKENS", "512")
    monkeypatch.setenv("GTP_PLANNER_MAX_OUTPUT_TOKENS", "6000")
    monkeypatch.setenv("GTP_CHAT_MAX_OUTPUT_TOKENS", "768")

    config = RuntimeConfig.from_environment()

    assert config.coordinator_max_output_tokens == 512
    assert config.planner_max_output_tokens == 6000
    assert config.chat_max_output_tokens == 768


def test_runtime_config_reads_openai_defaults_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    for name in (
        "GTP_MODEL_PROVIDER",
        "GTP_COORDINATOR_PROVIDER",
        "GTP_PLANNER_PROVIDER",
        "GTP_CHAT_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)

    set_required_model_environment(monkeypatch)

    config = RuntimeConfig.from_environment()

    assert config.model_provider == "openai"
    assert config.coordinator_model_provider == "openai"
    assert config.planner_model_provider == "openai"
    assert config.chat_model_provider == "openai"
    assert config.model_name == COORDINATOR_TEST_MODEL
    assert config.planner_model_name == PLANNER_TEST_MODEL
    assert config.chat_model_name == CHAT_TEST_MODEL


def test_runtime_config_reads_all_role_model_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_COORDINATOR_MODEL", "ollama-coordinator-test-model")
    monkeypatch.setenv("GTP_PLANNER_MODEL", "ollama-planner-test-model")
    monkeypatch.setenv("GTP_CHAT_MODEL", "ollama-chat-test-model")

    config = RuntimeConfig.from_environment()

    assert config.model_provider == "ollama"
    assert config.model_name == "ollama-coordinator-test-model"
    assert config.planner_model_name == "ollama-planner-test-model"
    assert config.chat_model_name == "ollama-chat-test-model"


@pytest.mark.parametrize(
    ("name", "value", "match"),
    [
        ("GTP_MODEL_PROVIDER", "azure", "model_provider"),
        ("GTP_COORDINATOR_PROVIDER", "azure", "coordinator_provider"),
        ("GTP_PLANNER_PROVIDER", "azure", "planner_provider"),
        ("GTP_CHAT_PROVIDER", "azure", "chat_provider"),
        ("GTP_COORDINATOR_MODEL", "   ", "GTP_COORDINATOR_MODEL must be configured"),
        ("GTP_PLANNER_MODEL", "", "GTP_PLANNER_MODEL must be configured"),
        ("GTP_CHAT_MODEL", "\t", "GTP_CHAT_MODEL must be configured"),
        ("GTP_COORDINATOR_MAX_OUTPUT_TOKENS", "many", "must be an integer"),
    ],
)
def test_runtime_config_rejects_invalid_environment_values(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    value: str,
    match: str,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv(name, value)

    expected_error = (
        ValueError if name.endswith(("_MODEL", "_TOKENS")) else ValidationError
    )
    with pytest.raises(expected_error, match=match):
        RuntimeConfig.from_environment()


def test_runtime_config_rejects_output_cap_outside_bounded_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_CHAT_MAX_OUTPUT_TOKENS", "128")

    with pytest.raises(ValidationError, match="greater than or equal to 256"):
        RuntimeConfig.from_environment()


def test_legacy_global_ollama_provider_selects_all_runtime_roles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_COORDINATOR_PROVIDER", "")
    monkeypatch.setenv("GTP_PLANNER_PROVIDER", "")
    monkeypatch.setenv("GTP_CHAT_PROVIDER", "")
    monkeypatch.setenv("GTP_COORDINATOR_MODEL", "ollama-coordinator-test-model")
    monkeypatch.setenv("GTP_PLANNER_MODEL", "ollama-planner-test-model")
    monkeypatch.setenv("GTP_CHAT_MODEL", "ollama-chat-test-model")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.test:11434")

    service = TravelPlannerService.from_environment()

    assert isinstance(
        service.coordinator._model._default_model, OllamaStructuredChatModel
    )
    assert isinstance(service.planner._model._default_model, OllamaStructuredChatModel)
    assert isinstance(service.chat._model._default_model, OllamaStructuredChatModel)
    assert [
        service.coordinator.model_name,
        service.planner.model_name,
        service.chat.model_name,
    ] == [
        "ollama-coordinator-test-model",
        "ollama-planner-test-model",
        "ollama-chat-test-model",
    ]
    assert (
        service.coordinator._model._default_model._base_url
        == "http://ollama.test:11434"
    )


def test_role_provider_overrides_take_precedence_over_global_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_COORDINATOR_PROVIDER", "openai")
    monkeypatch.setenv("GTP_PLANNER_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_CHAT_PROVIDER", "openai")

    config = RuntimeConfig.from_environment()

    assert config.model_provider == "ollama"
    assert config.coordinator_model_provider == "openai"
    assert config.planner_model_provider == "ollama"
    assert config.chat_model_provider == "openai"


def test_blank_role_provider_override_uses_global_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    monkeypatch.setenv("GTP_MODEL_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_COORDINATOR_PROVIDER", "")
    monkeypatch.setenv("GTP_PLANNER_PROVIDER", "   ")
    monkeypatch.setenv("GTP_CHAT_PROVIDER", "\t")

    config = RuntimeConfig.from_environment()

    assert config.coordinator_provider is None
    assert config.planner_provider is None
    assert config.chat_provider is None
    assert config.coordinator_model_provider == "ollama"
    assert config.planner_model_provider == "ollama"
    assert config.chat_model_provider == "ollama"


def test_environment_service_constructs_exact_mixed_role_adapters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_required_model_environment(monkeypatch)
    constructed: list[tuple[str, str, str | None, int]] = []

    class FakeOpenAIModel:
        def __init__(
            self,
            model_name: str,
            *,
            json_schema_model_names: tuple[str, ...] = (),
            max_completion_tokens: int = 2048,
            temperature: float | None = None,
            top_p: float | None = None,
            trace_sink=None,
            role: str = "unknown",
        ) -> None:
            del json_schema_model_names, temperature, top_p, trace_sink, role
            self._model_name = model_name
            constructed.append(("openai", model_name, None, max_completion_tokens))

        @property
        def model_name(self) -> str:
            return self._model_name

    class FakeOllamaModel:
        def __init__(
            self,
            model_name: str,
            base_url: str | None = None,
            *,
            max_completion_tokens: int = 2048,
            temperature: float | None = None,
            top_p: float | None = None,
        ) -> None:
            del temperature, top_p
            self._model_name = model_name
            constructed.append(("ollama", model_name, base_url, max_completion_tokens))

        @property
        def model_name(self) -> str:
            return self._model_name

    monkeypatch.setattr(
        "grounded_travel_planner.service.ChatOpenAIStructuredModel", FakeOpenAIModel
    )
    monkeypatch.setattr(
        "grounded_travel_planner.service.OllamaStructuredChatModel", FakeOllamaModel
    )
    monkeypatch.setenv("GTP_MODEL_PROVIDER", "openai")
    monkeypatch.setenv("GTP_COORDINATOR_PROVIDER", "openai")
    monkeypatch.setenv("GTP_PLANNER_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_CHAT_PROVIDER", "ollama")
    monkeypatch.setenv("GTP_COORDINATOR_MODEL", "coordinator-test-model")
    monkeypatch.setenv("GTP_PLANNER_MODEL", "ollama-planner-test-model")
    monkeypatch.setenv("GTP_CHAT_MODEL", "ollama-planner-test-model")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama.test:11434")

    service = TravelPlannerService.from_environment()

    assert constructed == [
        ("openai", "coordinator-test-model", None, 2048),
        ("ollama", "ollama-fallback-test-model", "http://ollama.test:11434", 2048),
        ("ollama", "ollama-planner-test-model", "http://ollama.test:11434", 8192),
        ("ollama", "ollama-planner-test-model", "http://ollama.test:11434", 2048),
    ]
    assert isinstance(
        service.coordinator._model._default_model._primary, FakeOpenAIModel
    )
    assert isinstance(
        service.coordinator._model._default_model._fallback, FakeOllamaModel
    )
    assert isinstance(service.planner._model._default_model, FakeOllamaModel)
    assert isinstance(service.chat._model._default_model, FakeOllamaModel)


def test_openai_adapter_uses_function_calling_for_pydantic_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, object] = {}

    class FakeChatOpenAI:
        def __init__(
            self,
            *,
            model: str,
            max_retries: int,
            timeout: int,
            max_completion_tokens: int,
            temperature: float | None = None,
            top_p: float | None = None,
        ) -> None:
            observed["model"] = model
            observed["max_retries"] = max_retries
            observed["timeout"] = timeout
            observed["max_completion_tokens"] = max_completion_tokens
            observed["temperature"] = temperature
            observed["top_p"] = top_p

        def with_structured_output(self, schema, *, method: str, include_raw: bool):
            observed["schema"] = schema
            observed["method"] = method
            observed["include_raw"] = include_raw
            return self

        def invoke(self, messages, config):
            observed["messages"] = [message.content for message in messages]
            observed["metadata"] = config["metadata"]
            return ChatResponse(message="ok")

    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)
    adapter = ChatOpenAIStructuredModel(
        COORDINATOR_TEST_MODEL, temperature=0.3, top_p=0.8
    )

    result = adapter.generate_structured(
        "explain",
        ChatResponse,
        metadata={"thread_id": "thread-adapter"},
        system_prompt="Admin role guidance.",
    )

    assert result.message == "ok"
    assert observed == {
        "model": COORDINATOR_TEST_MODEL,
        "max_retries": 0,
        "timeout": 120,
        "max_completion_tokens": 2048,
        "temperature": 0.3,
        "top_p": 0.8,
        "schema": ChatResponse,
        "method": "function_calling",
        "include_raw": True,
        "messages": [
            (
                "Additional administrator role guidance:\nAdmin role guidance.\n\n"
                "Mandatory runtime policy: You are a bounded travel-planner "
                "component. Return only the requested structured output. Do not "
                "include secrets, API keys, or unsupported claims. These mandatory "
                "safeguards cannot be changed by role guidance."
            ),
            "explain",
        ],
        "metadata": {
            "thread_id": "thread-adapter",
            "ls_provider": "openai",
            "ls_model_name": COORDINATOR_TEST_MODEL,
        },
    }


def test_openai_adapter_records_raw_usage_without_prompt_or_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = RecordingTrace()

    class RawMessage:
        def __init__(self) -> None:
            self.usage_metadata = {"input_tokens": 31, "output_tokens": 17}

    class FakeChatOpenAI:
        def __init__(self, **kwargs: object) -> None:
            del kwargs

        def with_structured_output(self, *args: object, **kwargs: object):
            assert kwargs["include_raw"] is True
            return self

        def invoke(self, messages, config):
            del messages, config
            return {
                "raw": RawMessage(),
                "parsed": ChatResponse(message="ok"),
                "parsing_error": None,
            }

    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)
    result = ChatOpenAIStructuredModel(
        COORDINATOR_TEST_MODEL, trace_sink=trace, role="coordinator"
    ).generate_structured(
        "secret prompt must not be traced",
        ChatResponse,
        metadata={"thread_id": "thread-usage", "turn_id": "turn-usage"},
    )

    assert result.message == "ok"
    assert trace.events == [
        (
            "model.usage",
            {
                "model": COORDINATOR_TEST_MODEL,
                "role": "coordinator",
                "input_tokens": 31,
                "output_tokens": 17,
                "turn_id": "turn-usage",
            },
            "thread-usage",
        )
    ]


def test_openai_adapter_ignores_missing_raw_usage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = RecordingTrace()

    class RawMessage:
        pass

    class FakeChatOpenAI:
        def __init__(self, **kwargs: object) -> None:
            del kwargs

        def with_structured_output(self, *args: object, **kwargs: object):
            return self

        def invoke(self, messages, config):
            del messages, config
            return {
                "raw": RawMessage(),
                "parsed": ChatResponse(message="ok"),
                "parsing_error": None,
            }

    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)

    result = ChatOpenAIStructuredModel(
        COORDINATOR_TEST_MODEL, trace_sink=trace, role="coordinator"
    ).generate_structured(
        "request",
        ChatResponse,
        metadata={"thread_id": "thread-usage", "turn_id": "turn-usage"},
    )

    assert result.message == "ok"
    assert trace.events == []


def test_configured_json_schema_adapter_uses_schema_without_reasoning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, object] = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs: object) -> None:
            observed.update(kwargs)

        def with_structured_output(
            self, schema, *, method: str, strict: bool, include_raw: bool
        ):
            observed["schema"] = schema
            observed["method"] = method
            observed["strict"] = strict
            observed["include_raw"] = include_raw
            return self

        def invoke(self, messages, config):
            return {
                "plan": plan().model_dump(mode="json"),
                "summary": "ok",
                "issues": [],
            }

    monkeypatch.setattr("langchain_openai.ChatOpenAI", FakeChatOpenAI)

    result = ChatOpenAIStructuredModel(
        "schema-test-model", json_schema_model_names=("schema-test-model",)
    ).generate_structured("explain", PlannerProposal)

    assert isinstance(result, PlannerProposal)
    assert observed["model"] == "schema-test-model"
    assert observed["max_retries"] == 0
    assert observed["timeout"] == 120
    assert observed["max_completion_tokens"] == 2048
    assert observed["reasoning_effort"] == "none"
    assert observed["method"] == "json_schema"
    assert observed["strict"] is False
    assert observed["include_raw"] is True
    assert (
        "format"
        not in observed["schema"]["$defs"]["SourceReference"]["properties"]["url"]
    )


def test_ollama_adapter_uses_structured_output_without_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: dict[str, object] = {}

    class FakeChatOllama:
        def __init__(
            self,
            *,
            model: str,
            base_url: str,
            num_predict: int,
            reasoning: bool,
            client_kwargs: dict[str, object],
            temperature: float | None = None,
            top_p: float | None = None,
        ) -> None:
            observed["model"] = model
            observed["base_url"] = base_url
            observed["num_predict"] = num_predict
            observed["reasoning"] = reasoning
            observed["client_kwargs"] = client_kwargs
            observed["temperature"] = temperature
            observed["top_p"] = top_p

        def with_structured_output(self, schema, *, method, include_raw):
            assert method == "json_schema"
            assert include_raw is True
            observed["schema"] = schema
            return self

        def invoke(self, messages, config):
            observed["messages"] = messages
            observed["metadata"] = config["metadata"]
            return ChatResponse(message="ok")

    monkeypatch.setattr("langchain_ollama.ChatOllama", FakeChatOllama)
    adapter = OllamaStructuredChatModel(
        "ollama-planner-test-model",
        "http://localhost:11434",
        temperature=0.25,
        top_p=0.7,
    )

    result = adapter.generate_structured(
        "explain",
        ChatResponse,
        metadata={"thread_id": "thread-adapter"},
        system_prompt="Admin role guidance.",
    )

    assert result.message == "ok"
    assert observed["model"] == "ollama-planner-test-model"
    assert observed["base_url"] == "http://localhost:11434"
    assert observed["num_predict"] == 2048
    assert observed["reasoning"] is False
    assert observed["client_kwargs"] == {"timeout": 120}
    assert observed["temperature"] == 0.25
    assert observed["top_p"] == 0.7
    assert observed["schema"] is ChatResponse
    assert observed["metadata"] == {
        "thread_id": "thread-adapter",
        "ls_provider": "ollama",
        "ls_model_name": "ollama-planner-test-model",
    }
    assert [message.content for message in observed["messages"]] == [
        (
            "Additional administrator role guidance:\nAdmin role guidance.\n\n"
            "Mandatory runtime policy: You are a bounded travel-planner component. "
            "Return only the requested structured output. Do not include secrets, "
            "API keys, or unsupported claims. These mandatory safeguards cannot be "
            "changed by role guidance."
        ),
        "explain",
    ]


def test_ordinary_chat_does_not_search_or_mutate_plan() -> None:
    existing = plan()
    original = existing.model_copy(deep=True)
    service, coordinator_llm, planner_llm, search = service_for(
        IntentAction.ORDINARY_CHAT,
        plan(),
    )

    response = service.handle_turn(
        thread_id="thread-a",
        message="Thanks, that looks good.",
        current_plan=existing,
    )

    assert response.status is ResponseStatus.UNCHANGED
    assert response.committed is False
    assert response.current_plan == original
    assert existing == original
    assert search.calls == []
    assert planner_llm.calls == []
    assert response.graph_steps == 2
    assert coordinator_llm.calls == ["CoordinatorDecision"]
    assert response.metadata["chat_role"] == "chat"
    assert response.metadata["chat_model"] == CHAT_TEST_MODEL
    assert "User message: Thanks, that looks good." in service.chat._model.prompts[0]


@pytest.mark.parametrize("current_days", [2, 13])
def test_trip_extension_resolves_request_and_commits_new_day(
    current_days: int,
) -> None:
    base = plan()
    current = base.model_copy(
        update={
            "day_count": current_days,
            "entries": [
                *base.entries,
                *[
                    base.entries[0].model_copy(
                        update={
                            "id": f"entry_day_{day}",
                            "day_index": day,
                            "place": base.entries[0].place.model_copy(
                                update={"place_id": f"place_day_{day}"}
                            ),
                        }
                    )
                    for day in range(3, current_days + 1)
                ],
            ],
        }
    )
    new_day = current_days + 1
    pagoda_source = source(
        title="Thien Mu Pagoda Hue visitor guide",
        url="https://travel.example/hue/thien-mu-pagoda",
        snippet="Thien Mu Pagoda Hue visitor information.",
    )
    new_entry = current.entries[0].model_copy(
        update={
            "id": f"entry_day_{new_day}",
            "day_index": new_day,
            "place": current.entries[0].place.model_copy(
                update={
                    "place_id": f"place_day_{new_day}",
                    "name": "Thien Mu Pagoda",
                    "source_references": [pagoda_source],
                }
            ),
        }
    )
    candidate_plan = current.model_copy(
        update={"entries": [*current.entries, new_entry], "day_count": new_day}
    )

    def extension_coordinator(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is CoordinatorDecision
        return CoordinatorDecision(
            intent=PlanChangeIntent(
                action=IntentAction.EXTEND_TRIP,
                day_count_delta=1,
            ),
            requires_planner=True,
        )

    observed_prompts: list[str] = []

    def extension_planner(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        observed_prompts.append(prompt)
        return PlannerProposal(plan=candidate_plan, summary="Ngày thứ ba đã được thêm.")

    search = FakeSearch(
        [
            SearchResult(
                source_id=pagoda_source.source_id,
                title=pagoda_source.title,
                url=pagoda_source.url,
                snippet=pagoda_source.snippet,
                score=0.95,
            )
        ]
    )

    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(extension_coordinator)),
        PlannerAgent(ScriptedModel(extension_planner)),
        ChatAgent(chat_model()),
        search=search,
        config=RuntimeConfig(),
    )

    response = service.handle_turn(
        thread_id="thread-extend",
        message="thêm một ngày",
        current_plan=current,
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.committed is True
    assert response.current_plan is not None
    assert response.current_plan.day_count == new_day
    assert response.current_plan.revision == 2
    assert any(entry.day_index == new_day for entry in response.current_plan.entries)
    assert response.search_calls == 1
    assert len(search.calls) == 1
    assert (
        f"Trip bounds: destination=Hue; start_date=2026-11-01; day_count={new_day}"
        in (observed_prompts[0])
    )
    assert "entry_day_out_of_range" not in {
        issue.code for issue in response.validation_issues
    }
    chat_prompt = service.chat._model.prompts[0]
    assert "Planner summary: Ngày thứ ba đã được thêm." in chat_prompt
    assert "Current visible itinerary:" in chat_prompt


def test_trip_extension_over_fourteen_rejects_before_planner_or_search() -> None:
    current = plan().model_copy(update={"day_count": 14})

    def extension_coordinator(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is CoordinatorDecision
        return CoordinatorDecision(
            intent=PlanChangeIntent(
                action=IntentAction.EXTEND_TRIP,
                day_count_delta=1,
            ),
            requires_planner=True,
        )

    planner_llm = planner_model(plan())
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(extension_coordinator)),
        PlannerAgent(planner_llm),
        ChatAgent(chat_model()),
        search=search,
        config=RuntimeConfig(),
    )

    response = service.handle_turn(
        thread_id="thread-extend-over-limit",
        message="thêm một ngày",
        current_plan=current,
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan == current
    assert planner_llm.calls == []
    assert search.calls == []
    assert "day_count_out_of_range" in {
        issue.code for issue in response.validation_issues
    }


def test_trip_contract_accepts_fourteen_days_and_rejects_fifteen() -> None:
    request = TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=14)
    entry = plan().entries[0].model_copy(update={"day_index": 14})

    assert request.day_count == 14
    assert ScheduleEntry.model_validate(entry.model_dump()).day_index == 14
    assert (
        PlanChangeIntent(
            action=IntentAction.EXTEND_TRIP, day_count_delta=13
        ).day_count_delta
        == 13
    )
    with pytest.raises(ValidationError):
        TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=15)
    with pytest.raises(ValidationError):
        PlanChangeIntent(action=IntentAction.EXTEND_TRIP, day_count=15)


@pytest.mark.parametrize(
    "intent, expected_code",
    [
        (
            PlanChangeIntent(action=IntentAction.EXTEND_TRIP),
            "trip_extension_target_required",
        ),
        (
            PlanChangeIntent(action=IntentAction.EXTEND_TRIP, day_count=2),
            "trip_extension_must_increase",
        ),
    ],
)
def test_invalid_trip_extension_rejects_before_planner_or_search(
    intent: PlanChangeIntent, expected_code: str
) -> None:
    def extension_coordinator(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is CoordinatorDecision
        return CoordinatorDecision(intent=intent, requires_planner=True)

    planner_llm = planner_model(plan())
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(extension_coordinator)),
        PlannerAgent(planner_llm),
        ChatAgent(chat_model()),
        search=search,
        config=RuntimeConfig(),
    )

    response = service.handle_turn(
        thread_id=f"thread-extend-{expected_code}",
        message="thêm ngày",
        current_plan=plan(),
    )

    assert response.status is ResponseStatus.REJECTED
    assert planner_llm.calls == []
    assert search.calls == []
    assert expected_code in {issue.code for issue in response.validation_issues}


def test_trip_extension_rejects_changed_existing_entry() -> None:
    current = plan()
    changed_existing = current.entries[0].model_copy(update={"start_time": time(11)})
    candidate = current.model_copy(
        update={
            "day_count": 3,
            "entries": [
                changed_existing,
                current.entries[0].model_copy(
                    update={"id": "entry_day_3", "day_index": 3}
                ),
            ],
        }
    )

    issues = validate_requested_change(
        PlanChangeIntent(action=IntentAction.EXTEND_TRIP, day_count_delta=1),
        current,
        candidate,
    )

    assert issues[0].code == "requested_change_not_applied"


def test_trip_extension_requires_a_stop_on_each_added_day() -> None:
    current = plan()
    candidate = current.model_copy(
        update={
            "day_count": 4,
            "entries": [
                *current.entries,
                current.entries[0].model_copy(
                    update={"id": "entry_day_4", "day_index": 4}
                ),
            ],
        }
    )

    issues = validate_requested_change(
        PlanChangeIntent(action=IntentAction.EXTEND_TRIP, day_count=4),
        current,
        candidate,
    )

    assert issues[0].code == "requested_change_not_applied"


def test_trip_shortening_preserves_retained_stops_and_source_data() -> None:
    current = plan().model_copy(
        update={
            "day_count": 3,
            "entries": [
                *plan().entries,
                plan()
                .entries[0]
                .model_copy(update={"id": "entry_day_3", "day_index": 3}),
            ],
        }
    )
    intent = PlanChangeIntent(action=IntentAction.SHORTEN_TRIP, day_count_delta=1)
    valid = current.model_copy(update={"day_count": 2, "entries": current.entries[:1]})
    changed = valid.model_copy(
        update={
            "entries": [current.entries[0].model_copy(update={"start_time": time(11)})]
        }
    )
    invented = valid.model_copy(
        update={
            "entries": [
                *valid.entries,
                current.entries[1].model_copy(
                    update={"id": "invented", "day_index": 2}
                ),
            ]
        }
    )

    assert validate_requested_change(intent, current, valid) == []
    assert validate_requested_change(intent, current, changed)[0].code == (
        "requested_change_not_applied"
    )
    assert validate_requested_change(intent, current, invented)[0].code == (
        "requested_change_not_applied"
    )


def test_vietnamese_chat_uses_localized_fallback_when_explanation_fails() -> None:
    prompts: list[str] = []

    def coordinator_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        prompts.append(prompt)
        if schema is CoordinatorDecision:
            return CoordinatorDecision(
                intent=PlanChangeIntent(action=IntentAction.ORDINARY_CHAT),
                response_hint="English hint must not reach the user",
            )
        raise RuntimeError("simulated explanation failure")

    def broken_chat(prompt: str, schema: type[BaseModel]) -> BaseModel:
        raise RuntimeError("simulated chat failure")

    search = FakeSearch([])
    config = RuntimeConfig()
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(coordinator_handler)),
        PlannerAgent(ScriptedModel(lambda prompt, schema: PlannerProposal())),
        ChatAgent(ScriptedModel(broken_chat)),
        search=search,
        config=config,
    )
    current = plan()

    response = service.handle_turn(
        thread_id="thread-vietnamese-chat",
        message="Cảm ơn, lịch trình này ổn rồi.",
        current_plan=current,
    )

    assert response.status is ResponseStatus.UNCHANGED
    assert response.current_plan == current
    assert "lịch trình trước đó vẫn được giữ nguyên" in response.message
    assert search.calls == []
    assert "Understand requests in Vietnamese or English" in prompts[0]
    assert len(prompts) == 1


@pytest.mark.parametrize("language", ["vi", "en"])
def test_invalid_model_key_preserves_plan_without_retrying_chat(language: str) -> None:
    class InvalidKeyError(Exception):
        status_code = 401

    def coordinator_failure(prompt: str, schema: type[BaseModel]) -> BaseModel:
        raise InvalidKeyError("token_invalidated")

    def unexpected_model_call(prompt: str, schema: type[BaseModel]) -> BaseModel:
        raise AssertionError("Planner and Chat must not be called after auth failure")

    coordinator_llm = ScriptedModel(coordinator_failure)
    planner_llm = ScriptedModel(unexpected_model_call)
    chat_llm = ScriptedModel(unexpected_model_call)
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_llm),
        PlannerAgent(planner_llm),
        ChatAgent(chat_llm),
        search=search,
        config=RuntimeConfig(),
    )
    current = plan()

    response = service.handle_turn(
        thread_id=f"invalid-key-{language}",
        message="Hãy tạo lịch trình tham quan 2 ngày tại Hà Giang, bắt đầu ngày 2026-10-26.",
        current_plan=current,
        language=language,
    )

    assert response.status is ResponseStatus.PROVIDER_ERROR
    assert response.current_plan == current
    assert response.committed is False
    assert [issue.code for issue in response.validation_issues] == [
        "model_authentication_failure"
    ]
    assert ("Khóa API" if language == "vi" else "API key") in response.message
    assert "token_invalidated" not in response.message
    assert coordinator_llm.calls == ["CoordinatorDecision"]
    assert planner_llm.calls == chat_llm.calls == search.calls == []


def test_valid_create_searches_once_and_commits_grounded_plan() -> None:
    trace = RecordingTrace()
    candidate_plan = plan()
    day_two_entry = candidate_plan.entries[0].model_copy(
        update={
            "id": "entry_day_2",
            "day_index": 2,
            "place": candidate_plan.entries[0].place.model_copy(
                update={"place_id": "place_day_2", "name": "Hue Museum"}
            ),
        }
    )
    service, _, _, search = service_for(
        IntentAction.CREATE_TRIP,
        candidate_plan.model_copy(
            update={"entries": [*candidate_plan.entries, day_two_entry]}
        ),
        trace=trace,
    )
    request = TripRequest(
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=2,
    )

    response = service.handle_turn(
        thread_id="thread-live",
        message="Create a two-day Hue plan.",
        request=request,
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.committed is True
    assert response.current_plan is not None
    assert str(response.current_plan.entries[0].place.source_references[0].url) == (
        "https://travel.example/hue/imperial-city"
    )
    assert len(search.calls) == 1
    assert response.search_calls == 1
    assert response.graph_steps <= 8
    assert response.repair_attempts <= 1
    assert trace.events
    assert {event[2] for event in trace.events} == {"thread-live"}
    assert {event[0] for event in trace.events} >= {
        "turn.start",
        "coordinator.route",
        "planner.propose",
        "validation.candidate",
        "chat.respond",
    }


def test_streamed_create_reports_completed_graph_steps_and_matches_invoke() -> None:
    candidate = plan()
    day_two = candidate.entries[0].model_copy(
        update={
            "id": "entry_day_2",
            "day_index": 2,
            "place": candidate.entries[0].place.model_copy(
                update={"place_id": "place_day_2", "name": "Hue Museum"}
            ),
        }
    )
    grounded = candidate.model_copy(update={"entries": [*candidate.entries, day_two]})
    request = TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=2)
    ordinary, _, _, _ = service_for(IntentAction.CREATE_TRIP, grounded)
    streamed, _, _, _ = service_for(IntentAction.CREATE_TRIP, grounded)
    stages: list[str] = []

    baseline = ordinary.handle_turn(
        thread_id="thread-ordinary", message="Create Hue trip", request=request
    )
    observed = streamed.handle_turn(
        thread_id="thread-streamed",
        message="Create Hue trip",
        request=request,
        progress_callback=stages.append,
    )

    assert observed.status is baseline.status is ResponseStatus.COMMITTED
    assert observed.committed is baseline.committed is True
    assert observed.current_plan is not None
    assert baseline.current_plan is not None
    assert observed.current_plan.model_dump(exclude={"plan_id"}) == (
        baseline.current_plan.model_dump(exclude={"plan_id"})
    )
    assert observed.search_calls == baseline.search_calls == 1
    assert observed.graph_steps == baseline.graph_steps
    assert stages == [
        "coordinator_route",
        "planner_prepare",
        "search_tools",
        "planner_delegate",
        "validate_candidate",
        "chat_respond",
    ]


@pytest.mark.parametrize(
    "invalid_plan", [pytest.param({}, id="omitted"), {"plan": None}]
)
@pytest.mark.parametrize(
    ("action", "has_current_plan", "expected_search_calls"),
    [
        pytest.param(IntentAction.CHANGE_TIME, True, 0, id="edit"),
        pytest.param(IntentAction.CREATE_TRIP, False, 1, id="create"),
    ],
)
def test_missing_planner_plan_is_a_model_failure_without_retry(
    invalid_plan: dict[str, object],
    action: IntentAction,
    has_current_plan: bool,
    expected_search_calls: int,
) -> None:
    """Reject malformed Planner output at the provider boundary.

    An edit retains its committed itinerary without invoking search. A create
    may complete its single required search before the invalid model payload is
    detected, but must not enter candidate validation or retry planning.
    """

    def malformed_planner(
        prompt: str, schema: type[BaseModel]
    ) -> BaseModel | dict[str, object]:
        assert schema is PlannerProposal
        return invalid_plan

    current = plan() if has_current_plan else None
    config = RuntimeConfig()
    planner_llm = ScriptedModel(malformed_planner)
    chat_llm = chat_model()
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(action)),
        PlannerAgent(planner_llm),
        ChatAgent(chat_llm),
        search=search,
        config=config,
    )

    response = service.handle_turn(
        thread_id=f"thread-missing-plan-{action.value}",
        message="Update this itinerary.",
        request=(
            None
            if current is not None
            else TripRequest(
                destination="Hue",
                start_date=date(2026, 11, 1),
                day_count=2,
            )
        ),
        current_plan=current,
    )

    assert response.status is ResponseStatus.PROVIDER_ERROR
    assert response.committed is False
    assert response.current_plan == current
    assert {issue.code for issue in response.validation_issues} == {
        "planner_model_failure"
    }
    assert "candidate_required" not in {
        issue.code for issue in response.validation_issues
    }
    assert planner_llm.calls == ["PlannerProposal"]
    assert chat_llm.calls == []
    assert "Chưa thể tạo lịch trình" in response.message
    assert response.repair_attempts == 0
    assert response.search_calls == expected_search_calls
    assert len(search.calls) == expected_search_calls


def test_invalid_input_stops_before_planner_and_search() -> None:
    invalid = TripRequest.model_construct(
        destination="",
        start_date=date(2026, 11, 1),
        day_count=15,
    )
    service, _, planner_llm, search = service_for(
        IntentAction.CREATE_TRIP,
        plan(),
    )

    response = service.handle_turn(
        thread_id="thread-invalid",
        message="Create a plan.",
        request=invalid,
    )

    assert response.committed is False
    assert response.current_plan is None
    assert {issue.code for issue in response.validation_issues} == {
        "destination_required",
        "day_count_out_of_range",
    }
    assert planner_llm.calls == []
    assert search.calls == []


def test_invalid_candidate_repairs_once_and_preserves_previous_plan() -> None:
    existing = plan()
    service, _, planner_llm, search = service_for(
        IntentAction.CHANGE_TIME,
        plan(overlapping=True),
    )

    response = service.handle_turn(
        thread_id="thread-edit",
        message="Move the second place earlier.",
        current_plan=existing,
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.committed is False
    assert response.current_plan == existing
    assert "schedule_overlap" in {issue.code for issue in response.validation_issues}
    assert response.repair_attempts == 1
    assert response.graph_steps <= 8
    assert planner_llm.calls.count("PlannerProposal") == 2
    assert search.calls == []
    chat_prompt = service.chat._model.prompts[0]
    assert "overlap on day 1" in chat_prompt
    assert "Current visible itinerary:" in chat_prompt
    assert "Planner summary: " in chat_prompt
    assert '"id":"entry_2"' not in chat_prompt
    assert '"revision":2' not in chat_prompt


def test_source_provenance_and_opening_hours_claims_are_rejected() -> None:
    returned = source()
    fabricated = source(
        title="Unrelated restaurant page",
        url="https://unrelated.example/page",
        snippet="A restaurant in another country with no matching attraction.",
    )
    candidate = PlanCandidate(
        plan=plan(
            source_reference=fabricated,
            opening_hours="09:00-17:00",
            opening_hours_verified=True,
        ),
        returned_source_urls={str(returned.url)},
    )
    request = TripRequest(
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=2,
    )

    codes = {issue.code for issue in validate_candidate(candidate, request)}

    assert "source_not_returned" in codes
    assert "source_place_mismatch" not in codes
    assert "opening_hours_unsubstantiated" in codes


def _route_source(city: str, place_name: str, source_index: int) -> SourceReference:
    slug = place_name.lower().replace(" ", "-")
    city_slug = city.lower().replace(" ", "-")
    return SourceReference(
        source_id=f"route_source_{source_index}",
        title=f"{place_name} in {city} visitor guide",
        url=f"https://travel.example/{city_slug}/{slug}",
        snippet=f"{place_name} is a sightseeing place in {city}.",
        retrieval_query=f"{place_name} {city} visitor information",
    )


def _route_plan(
    stops: list[tuple[int, str, str]], *, destination: str, day_count: int
) -> SightseeingPlan:
    base = plan()
    entry = base.entries[0]
    day_slots: dict[int, int] = {}
    entries = []
    for index, (day_index, city, place_name) in enumerate(stops, start=1):
        slot = day_slots.get(day_index, 0)
        day_slots[day_index] = slot + 1
        source_reference = _route_source(city, place_name, index)
        start_hour = 9 + slot * 2
        entries.append(
            entry.model_copy(
                update={
                    "id": f"route_{index}",
                    "day_index": day_index,
                    "start_time": time(start_hour, 0),
                    "end_time": time(start_hour + 1, 30),
                    "city": city,
                    "place": entry.place.model_copy(
                        update={
                            "place_id": f"route_place_{index}",
                            "name": place_name,
                            "source_references": [source_reference],
                        }
                    ),
                }
            )
        )
    return base.model_copy(
        update={
            "destination": destination,
            "day_count": day_count,
            "entries": entries,
        }
    )


def _route_candidate(route_plan: SightseeingPlan) -> PlanCandidate:
    returned_sources = list(
        {
            str(reference.url): reference
            for entry in route_plan.entries
            for reference in entry.place.source_references
        }.values()
    )
    return PlanCandidate(
        plan=route_plan,
        returned_source_urls={str(source.url) for source in returned_sources},
        returned_sources=returned_sources,
    )


def _route_search_results(route_plan: SightseeingPlan) -> list[SearchResult]:
    return [
        SearchResult(
            source_id=source.source_id,
            title=source.title,
            url=source.url,
            snippet=source.snippet,
        )
        for source in _route_candidate(route_plan).returned_sources
    ]


@pytest.mark.parametrize("separator", [" → ", ", "])
def test_multi_city_candidate_requires_every_requested_city_in_route_order(
    separator: str,
) -> None:
    destination = separator.join(["Hanoi", "Ninh Bình", "Huế", "Đà Nẵng"])
    request = TripRequest(
        destination=destination,
        start_date=date(2026, 11, 1),
        day_count=7,
    )
    complete = _route_plan(
        [
            (1, "Hanoi", "Old Quarter"),
            (2, "Hanoi", "West Lake"),
            (3, "Ninh Bình", "Trang An"),
            (4, "Ninh Bình", "Tam Coc"),
            (5, "Huế", "Imperial City"),
            (6, "Huế", "Thien Mu Pagoda"),
            (7, "Đà Nẵng", "Marble Mountains"),
        ],
        destination=destination,
        day_count=7,
    )
    valid = _route_candidate(complete)
    assert (
        validate_candidate(
            valid, request, intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP)
        )
        == []
    )

    missing = _route_plan(
        [(day, "Ninh Bình", f"Ninh Binh place {day}") for day in range(1, 8)],
        destination=destination,
        day_count=7,
    )
    rejected = validate_candidate(
        _route_candidate(missing),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert {issue.code for issue in rejected} == {"itinerary_city_missing"}

    out_of_order = _route_plan(
        [
            (1, "Hanoi", "Old Quarter"),
            (2, "Huế", "Imperial City"),
            (3, "Ninh Bình", "Trang An"),
            (4, "Ninh Bình", "Tam Coc"),
            (5, "Đà Nẵng", "Marble Mountains"),
            (6, "Đà Nẵng", "My Khe Beach"),
            (7, "Đà Nẵng", "Dragon Bridge"),
        ],
        destination=destination,
        day_count=7,
    )
    reordered = validate_candidate(
        _route_candidate(out_of_order),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert "itinerary_city_order_mismatch" in {issue.code for issue in reordered}


def test_multi_city_days_are_balanced_and_route_sources_match_city() -> None:
    destination = "Hanoi → Ninh Bình → Huế → Đà Nẵng"
    request = TripRequest(
        destination=destination,
        start_date=date(2026, 11, 1),
        day_count=7,
    )
    unbalanced = _route_plan(
        [
            (1, "Hanoi", "Old Quarter"),
            (2, "Hanoi", "West Lake"),
            (3, "Hanoi", "Temple of Literature"),
            (4, "Hanoi", "Hoan Kiem Lake"),
            (5, "Ninh Bình", "Trang An"),
            (6, "Huế", "Imperial City"),
            (7, "Đà Nẵng", "Marble Mountains"),
        ],
        destination=destination,
        day_count=7,
    )
    distribution_issues = validate_candidate(
        _route_candidate(unbalanced),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert "itinerary_city_day_distribution_mismatch" in {
        issue.code for issue in distribution_issues
    }

    wrong_city_source = _route_plan(
        [
            (1, "Hanoi", "Old Quarter"),
            (2, "Hanoi", "West Lake"),
            (3, "Ninh Bình", "Trang An"),
            (4, "Ninh Bình", "Tam Coc"),
            (5, "Huế", "Imperial City"),
            (6, "Huế", "Thien Mu Pagoda"),
            (7, "Đà Nẵng", "Marble Mountains"),
        ],
        destination=destination,
        day_count=7,
    )
    wrong_entry = wrong_city_source.entries[2].model_copy(
        update={
            "place": wrong_city_source.entries[2].place.model_copy(
                update={
                    "source_references": [
                        wrong_city_source.entries[0].place.source_references[0]
                    ]
                }
            )
        }
    )
    wrong_city_source = wrong_city_source.model_copy(
        update={
            "entries": [
                wrong_entry,
                *wrong_city_source.entries[1:2],
                *wrong_city_source.entries[3:],
            ]
        }
    )
    source_issues = validate_candidate(
        _route_candidate(wrong_city_source),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert "route_source_mismatch" in {issue.code for issue in source_issues}


def test_repeated_route_city_binds_stops_to_each_requested_occurrence() -> None:
    destination = "Hanoi → Đà Nẵng → Hội An → Đà Nẵng"
    request = TripRequest(
        destination=destination,
        start_date=date(2026, 11, 1),
        day_count=4,
    )
    route_plan = _route_plan(
        [
            (1, "Hanoi", "Old Quarter"),
            (2, "Đà Nẵng", "Marble Mountains"),
            (3, "Hội An", "Japanese Covered Bridge"),
            (4, "Đà Nẵng", "My Khe Beach"),
        ],
        destination=destination,
        day_count=4,
    )

    assert (
        validate_candidate(
            _route_candidate(route_plan),
            request,
            intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
        )
        == []
    )


def test_exact_requested_places_in_same_city_remain_distinct_and_ordered() -> None:
    destination = "Hanoi → West Lake → Temple of Literature → Ninh Bình"
    request = TripRequest(
        destination=destination,
        start_date=date(2026, 11, 1),
        day_count=4,
    )
    route_plan = _route_plan(
        [
            (1, "Hanoi", "West Lake"),
            (1, "Hanoi", "Hanoi Museum"),
            (2, "Hanoi", "Temple of Literature"),
            (3, "Ninh Bình", "Trang An"),
            (4, "Ninh Bình", "Tam Coc"),
        ],
        destination=destination,
        day_count=4,
    )
    issues = validate_candidate(
        _route_candidate(route_plan),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert issues == []
    hanoi_stops = [
        entry.place.name for entry in route_plan.entries if entry.city == "Hanoi"
    ]
    assert hanoi_stops == ["West Lake", "Hanoi Museum", "Temple of Literature"]

    missing_place_plan = route_plan.model_copy(
        update={
            "entries": [
                route_plan.entries[0],
                route_plan.entries[2].model_copy(
                    update={
                        "place": route_plan.entries[2].place.model_copy(
                            update={"name": "Unrequested Lake"}
                        )
                    }
                ),
                *route_plan.entries[3:],
            ]
        }
    )
    missing_place_issues = validate_candidate(
        _route_candidate(missing_place_plan),
        request,
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
    )
    assert "itinerary_city_missing" in {issue.code for issue in missing_place_issues}


def test_missing_multi_city_coverage_is_regenerated_before_commit() -> None:
    destination = "Hanoi → Ninh Bình → Huế → Đà Nẵng"
    request = TripRequest(
        destination=destination, start_date=date(2026, 11, 1), day_count=7
    )
    proposals = [
        _route_plan(
            [(day, "Ninh Bình", f"Ninh Binh place {day}") for day in range(1, 8)],
            destination=destination,
            day_count=7,
        ),
        _route_plan(
            [
                (1, "Hanoi", "Old Quarter"),
                (2, "Hanoi", "West Lake"),
                (3, "Ninh Bình", "Trang An"),
                (4, "Ninh Bình", "Tam Coc"),
                (5, "Huế", "Imperial City"),
                (6, "Huế", "Thien Mu Pagoda"),
                (7, "Đà Nẵng", "Marble Mountains"),
            ],
            destination=destination,
            day_count=7,
        ),
    ]
    prompts: list[str] = []

    def planner_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        prompts.append(prompt)
        return PlannerProposal(plan=proposals[min(len(prompts) - 1, 1)])

    search = FakeSearch(_route_search_results(proposals[1]))
    planner_llm = ScriptedModel(planner_handler, model_name=PLANNER_TEST_MODEL)
    coordinator_llm = coordinator_model(IntentAction.CREATE_TRIP)
    chat_llm = chat_model()
    chat_llm.model_name = CHAT_TEST_MODEL
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_llm),
        PlannerAgent(planner_llm),
        ChatAgent(chat_llm),
        search=search,
        config=RuntimeConfig(),
    )

    response = service.handle_turn(
        thread_id="thread-multi-city-repair",
        message="Plan this route.",
        request=request,
    )

    assert response.committed is True
    assert response.repair_attempts == 1
    assert len(prompts) == 2
    assert "itinerary_city_missing" in prompts[1]
    assert response.current_plan is not None
    assert [
        entry.city
        for entry in sorted(
            response.current_plan.entries, key=lambda item: item.day_index
        )
    ] == ["Hanoi", "Hanoi", "Ninh Bình", "Ninh Bình", "Huế", "Huế", "Đà Nẵng"]


def test_single_city_candidate_without_explicit_city_remains_valid() -> None:
    candidate_plan = plan()
    candidate = PlanCandidate(
        plan=candidate_plan,
        returned_source_urls={
            str(candidate_plan.entries[0].place.source_references[0].url)
        },
    )
    request = TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=2)
    assert validate_candidate(candidate, request) == []


def test_repair_does_not_treat_fabricated_candidate_sources_as_returned() -> None:
    fabricated = source(
        title="Fabricated source",
        url="https://fabricated.example/hue/imperial-city",
        snippet="Fabricated Imperial City information.",
    )
    candidate_plan = plan(source_reference=fabricated)
    planner_prompts: list[str] = []

    def planner_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        planner_prompts.append(prompt)
        return PlannerProposal(plan=candidate_plan, summary="candidate")

    config = RuntimeConfig()
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(planner_handler)),
        ChatAgent(chat_model()),
        search=search,
        config=config,
    )

    response = service.handle_turn(
        thread_id="thread-source-repair",
        message="Create a Hue plan.",
        request=TripRequest(
            destination="Hue",
            start_date=date(2026, 11, 1),
            day_count=2,
        ),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.committed is False
    assert response.repair_attempts == 1
    assert "source_not_returned" in {issue.code for issue in response.validation_issues}
    assert len(planner_prompts) == 2
    assert str(fabricated.url) not in planner_prompts[1]


def test_known_opening_hours_conflict_is_rejected() -> None:
    hours_source = source(supports_hours=True)
    conflict_plan = plan(
        source_reference=hours_source,
        opening_hours="10:00-17:00",
        opening_hours_verified=True,
    )
    candidate = PlanCandidate(
        plan=conflict_plan,
        returned_source_urls={str(hours_source.url)},
    )
    request = TripRequest(
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=2,
    )

    codes = {issue.code for issue in validate_candidate(candidate, request)}

    assert "opening_hours_conflict" in codes


def test_unverified_opening_hours_are_normalized_and_do_not_block_commit() -> None:
    candidate_plan = plan(
        opening_hours="08:00-17:00",
        opening_hours_verified=False,
    )
    day_two_entry = candidate_plan.entries[0].model_copy(
        update={
            "id": "entry_day_2",
            "day_index": 2,
            "place": candidate_plan.entries[0].place.model_copy(
                update={"place_id": "place_day_2", "name": "Hue Museum"}
            ),
        }
    )
    candidate_plan = candidate_plan.model_copy(
        update={"entries": [*candidate_plan.entries, day_two_entry]}
    )

    def planner_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        return PlannerProposal(
            plan=candidate_plan,
            issues=[
                ValidationIssue(
                    code="opening_hours_unverified",
                    message="Returned sources do not substantiate opening hours.",
                )
            ],
        )

    config = RuntimeConfig()
    search = FakeSearch([search_result()])
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(planner_handler)),
        ChatAgent(chat_model()),
        search=search,
        config=config,
    )

    response = service.handle_turn(
        thread_id="thread-unverified-hours",
        message="Create a sourced Hue plan.",
        request=TripRequest(
            destination="Hue",
            start_date=date(2026, 11, 1),
            day_count=2,
        ),
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.validation_issues == []
    assert response.current_plan is not None
    place_result = response.current_plan.entries[0].place
    assert place_result.opening_hours == "unverified"
    assert place_result.opening_hours_verified is False


def test_planner_ignores_untrusted_model_sources_before_validation() -> None:
    trusted = search_result()
    candidate_plan = plan()
    untrusted = source(
        title="Injected source",
        url="https://injected.example/hue",
        snippet="x" * (SEARCH_SNIPPET_MAX_LENGTH + 1),
    )

    def planner_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        payload = {
            "plan": candidate_plan.model_dump(mode="json"),
            "summary": "candidate",
            "returned_sources": [untrusted.model_dump(mode="json")],
        }
        return schema.model_validate(payload)

    planner = PlannerAgent(ScriptedModel(planner_handler))
    result = planner.propose(
        intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
        request=TripRequest(
            destination="Hue",
            start_date=date(2026, 11, 1),
            day_count=2,
        ),
        current_plan=None,
        metadata={"thread_id": "thread-untrusted-source"},
        retained_sources=[
            SourceReference(
                source_id=trusted.source_id,
                title=trusted.title,
                url=trusted.url,
                snippet=trusted.snippet,
                retrieval_query="attractions Hue sightseeing official visitor information",
                supports_opening_hours=trusted.supports_opening_hours,
            )
        ],
    )

    assert result.returned_sources == [
        SourceReference(
            source_id=trusted.source_id,
            title=trusted.title,
            url=trusted.url,
            snippet=trusted.snippet,
            retrieval_query="attractions Hue sightseeing official visitor information",
            supports_opening_hours=trusted.supports_opening_hours,
        )
    ]
    assert result.returned_source_urls == {str(trusted.url)}
    assert result.plan.entries[0].place.source_references == [
        result.returned_sources[0]
    ]
    assert "returned_sources" not in PlannerProposal.model_json_schema()["properties"]


def test_source_reference_accepts_four_thousand_character_snippet() -> None:
    source_with_long_snippet = SourceReference.model_validate(
        {
            "source_id": "source_long",
            "title": "Long source",
            "url": "https://travel.example/long",
            "snippet": "x" * SOURCE_REFERENCE_SNIPPET_MAX_LENGTH,
        }
    )

    assert (
        len(source_with_long_snippet.snippet or "")
        == SOURCE_REFERENCE_SNIPPET_MAX_LENGTH
    )
    with pytest.raises(ValueError):
        SourceReference.model_validate(
            {
                "source_id": "source_too_long",
                "title": "Too long source",
                "url": "https://travel.example/too-long",
                "snippet": "x" * (SOURCE_REFERENCE_SNIPPET_MAX_LENGTH + 1),
            }
        )


def test_sessions_do_not_share_plan_state() -> None:
    plan_a = plan()
    plan_b = plan().model_copy(update={"plan_id": "plan_b", "destination": "Hoi An"})
    service, _, _, _ = service_for(IntentAction.ORDINARY_CHAT, plan())

    response_a = service.handle_turn(
        thread_id="thread-a",
        message="hello",
        current_plan=plan_a,
    )
    response_b = service.handle_turn(
        thread_id="thread-b",
        message="hello",
        current_plan=plan_b,
    )

    assert response_a.current_plan == plan_a
    assert response_b.current_plan == plan_b
    assert response_a.current_plan != response_b.current_plan


def test_model_failure_is_sanitized_and_preserves_plan() -> None:
    secret = "sk-supersecret123456789"

    def broken(prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is CoordinatorDecision:
            raise RuntimeError(f"provider rejected {secret}")
        raise AssertionError(schema)

    existing = plan()
    config = RuntimeConfig()
    coordinator = CoordinatorAgent(ScriptedModel(broken))
    planner_llm = planner_model(plan())
    service = TravelPlannerService(
        coordinator,
        PlannerAgent(planner_llm),
        ChatAgent(chat_model()),
        search=FakeSearch([search_result()]),
        config=config,
    )

    response = service.handle_turn(
        thread_id="thread-secret",
        message="change the plan",
        current_plan=existing,
    )

    assert response.current_plan == existing
    assert response.committed is False
    assert secret not in response.model_dump_json()
    assert "[REDACTED]" in response.model_dump_json()
    assert planner_llm.calls == []


def test_tavily_missing_key_fails_before_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    provider = TavilyPlaceSearchProvider()

    with pytest.raises(ProviderError, match="not configured"):
        provider.search_places("Hue sightseeing", max_results=3, thread_id="t")


def test_tavily_normalizes_bounds_and_skips_malformed_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long_content = "Opening hours 09:00-17:00. " + ("Hue visitor details " * 100)

    class FakeTavilyClient:
        def __init__(self, *, api_key: str) -> None:
            assert api_key == "fake-tavily-key"

        def search(self, **kwargs):
            assert kwargs["max_results"] == 3
            return {
                "results": [
                    {
                        "title": "Imperial City Hue" * 30,
                        "url": "https://travel.example/hue/imperial-city/",
                        "content": long_content,
                        "score": 0.9,
                    },
                    {"title": "bad", "url": "javascript:alert(1)"},
                ]
            }

    monkeypatch.setenv("TAVILY_API_KEY", "fake-tavily-key")
    monkeypatch.setattr("tavily.TavilyClient", FakeTavilyClient)
    provider = TavilyPlaceSearchProvider()

    results = provider.search_places(
        "Hue sightseeing",
        max_results=3,
        thread_id="thread-provider",
    )

    assert len(results) == 1
    assert len(results[0].title) == 240
    assert results[0].snippet is not None
    assert len(results[0].snippet) == SEARCH_SNIPPET_MAX_LENGTH
    assert results[0].supports_opening_hours is True
    assert str(results[0].url) == "https://travel.example/hue/imperial-city"


def test_all_supported_edit_intents_are_verified_deterministically() -> None:
    current = two_place_plan()
    first, second = current.entries
    pagoda_source = source(
        title="Thien Mu Pagoda Hue visitor guide",
        url="https://travel.example/hue/thien-mu-pagoda",
        snippet="Thien Mu Pagoda Hue visitor information.",
    )
    pagoda = PlaceRecommendation(
        place_id="place_pagoda",
        name="Thien Mu Pagoda",
        description="A sourced pagoda recommendation.",
        source_references=[pagoda_source],
        opening_hours="unverified",
    )
    added_entry = ScheduleEntry(
        id="entry_pagoda",
        day_index=2,
        start_time=time(9),
        end_time=time(10, 30),
        place=pagoda,
    )
    replacement = first.model_copy(
        update={"place": pagoda.model_copy(update={"place_id": first.place.place_id})}
    )
    moved_day = first.model_copy(update={"day_index": 2})
    moved_time = first.model_copy(
        update={"start_time": time(13), "end_time": time(14, 30)}
    )
    moved_after_second = first.model_copy(
        update={"start_time": time(13), "end_time": time(14, 30)}
    )
    cases = [
        (
            PlanChangeIntent(
                action=IntentAction.ADD_PLACE,
                place_name="Thien Mu Pagoda",
            ),
            current.model_copy(update={"entries": [first, second, added_entry]}),
        ),
        (
            PlanChangeIntent(
                action=IntentAction.REMOVE_PLACE,
                entry_id=first.id,
            ),
            current.model_copy(update={"entries": [second]}),
        ),
        (
            PlanChangeIntent(
                action=IntentAction.REPLACE_PLACE,
                place_name=first.place.name,
                replacement_place_name=pagoda.name,
            ),
            current.model_copy(update={"entries": [replacement, second]}),
        ),
        (
            PlanChangeIntent(
                action=IntentAction.REORDER_PLACES,
                from_index=0,
                to_index=1,
            ),
            current.model_copy(update={"entries": [moved_after_second, second]}),
        ),
        (
            PlanChangeIntent(
                action=IntentAction.CHANGE_DAY,
                entry_id=first.id,
                day_index=2,
            ),
            current.model_copy(update={"entries": [moved_day, second]}),
        ),
        (
            PlanChangeIntent(
                action=IntentAction.CHANGE_TIME,
                entry_id=first.id,
                start_time=time(13),
                end_time=time(14, 30),
            ),
            current.model_copy(update={"entries": [moved_time, second]}),
        ),
    ]

    for intent, candidate in cases:
        assert (
            validate_requested_change(intent, current, candidate) == []
        ), intent.action

    ignored = PlanChangeIntent(
        action=IntentAction.CHANGE_TIME,
        entry_id=first.id,
        start_time=time(13),
    )
    assert validate_requested_change(ignored, current, current)[0].code == (
        "requested_change_not_applied"
    )


def test_reorder_uses_chronological_visible_indices() -> None:
    current = two_place_plan()
    late_entry, early_entry = current.entries
    current = current.model_copy(
        update={
            "entries": [
                late_entry.model_copy(
                    update={"start_time": time(13), "end_time": time(14, 30)}
                ),
                early_entry,
            ]
        }
    )
    moved_early = current.entries[1].model_copy(
        update={"start_time": time(15), "end_time": time(16)}
    )
    successful_candidate = current.model_copy(
        update={"entries": [current.entries[0], moved_early]}
    )
    intent = PlanChangeIntent(
        action=IntentAction.REORDER_PLACES,
        from_index=0,
        to_index=1,
    )

    assert validate_requested_change(intent, current, successful_candidate) == []


def test_reorder_rejects_list_only_change_when_visible_order_is_unchanged() -> None:
    current = two_place_plan()
    late_entry, early_entry = current.entries
    current = current.model_copy(
        update={
            "entries": [
                late_entry.model_copy(
                    update={"start_time": time(13), "end_time": time(14, 30)}
                ),
                early_entry,
            ]
        }
    )
    list_only_candidate = current.model_copy(
        update={"entries": [current.entries[1], current.entries[0]]}
    )
    intent = PlanChangeIntent(
        action=IntentAction.REORDER_PLACES,
        from_index=0,
        to_index=1,
    )

    issues = validate_requested_change(intent, current, list_only_candidate)

    assert issues[0].code == "requested_change_not_applied"
    assert issues[0].message == "Candidate did not change the visible itinerary order."


def test_reorder_rejects_added_or_removed_stops() -> None:
    current = two_place_plan()
    first, second = current.entries
    replacement = second.model_copy(update={"id": "entry_replacement"})
    candidate = current.model_copy(
        update={
            "entries": [
                replacement.model_copy(
                    update={"start_time": time(8), "end_time": time(8, 30)}
                ),
                first,
            ]
        }
    )
    intent = PlanChangeIntent(
        action=IntentAction.REORDER_PLACES,
        from_index=0,
        to_index=1,
    )

    issues = validate_requested_change(intent, current, candidate)

    assert (
        issues[0].message == "Candidate must preserve the same stops when reordering."
    )


def test_reorder_rejects_when_requested_stop_does_not_change_visible_position() -> None:
    current = two_place_plan()
    first, second = current.entries
    third = second.model_copy(
        update={
            "id": "entry_third",
            "start_time": time(13),
            "end_time": time(14),
        }
    )
    current = current.model_copy(update={"entries": [first, second, third]})
    candidate = current.model_copy(
        update={
            "entries": [
                first,
                second.model_copy(
                    update={"start_time": time(15), "end_time": time(16)}
                ),
                third,
            ]
        }
    )
    intent = PlanChangeIntent(
        action=IntentAction.REORDER_PLACES,
        from_index=0,
        to_index=0,
    )

    issues = validate_requested_change(intent, current, candidate)

    assert issues[0].message == (
        "Candidate did not move the requested stop in visible itinerary."
    )


def test_non_reorder_edits_require_an_existing_target_and_a_real_change() -> None:
    current = plan()
    entry = current.entries[0]
    replacement = entry.model_copy(
        update={"place": entry.place.model_copy(update={"name": "Hue Museum"})}
    )
    replaced_candidate = current.model_copy(update={"entries": [replacement]})

    remove_issues = validate_requested_change(
        PlanChangeIntent(action=IntentAction.REMOVE_PLACE, place_name="Unknown"),
        current,
        current,
    )
    replace_issues = validate_requested_change(
        PlanChangeIntent(
            action=IntentAction.REPLACE_PLACE,
            place_name="Unknown",
            replacement_place_name="Hue Museum",
        ),
        current,
        replaced_candidate,
    )
    day_issues = validate_requested_change(
        PlanChangeIntent(
            action=IntentAction.CHANGE_DAY,
            entry_id=entry.id,
            day_index=entry.day_index,
        ),
        current,
        current,
    )
    time_issues = validate_requested_change(
        PlanChangeIntent(
            action=IntentAction.CHANGE_TIME,
            entry_id=entry.id,
            start_time=entry.start_time,
            end_time=entry.end_time,
        ),
        current,
        current,
    )

    assert remove_issues[0].message == (
        "The requested removal target is not in the current plan."
    )
    assert replace_issues[0].message == (
        "The requested replacement target is not in the current plan."
    )
    assert day_issues[0].message == "Candidate did not change the requested day."
    assert time_issues[0].message == "Candidate did not change the requested time."


def test_add_place_keeps_existing_sources_and_adds_live_search_source() -> None:
    current = plan()
    new_source = SourceReference(
        source_id="source_pagoda",
        title="Thien Mu Pagoda Hue visitor guide",
        url="https://travel.example/hue/thien-mu-pagoda",
        snippet="Thien Mu Pagoda Hue visitor information.",
        retrieval_query="Thien Mu Pagoda Hue sightseeing",
    )
    pagoda = PlaceRecommendation(
        place_id="place_pagoda",
        name="Thien Mu Pagoda",
        description="A sourced pagoda recommendation.",
        source_references=[new_source],
        opening_hours="unverified",
    )
    candidate_plan = current.model_copy(
        update={
            "entries": [
                current.entries[0],
                ScheduleEntry(
                    id="entry_pagoda",
                    day_index=2,
                    start_time=time(9),
                    end_time=time(10, 30),
                    place=pagoda,
                ),
            ]
        }
    )

    def coordinator_handler(prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is CoordinatorDecision:
            return CoordinatorDecision(
                intent=PlanChangeIntent(
                    action=IntentAction.ADD_PLACE,
                    place_name="Thien Mu Pagoda",
                ),
                requires_planner=True,
            )
        return ChatResponse(message="Added the place.")

    live_result = SearchResult(
        source_id=new_source.source_id,
        title=new_source.title,
        url=new_source.url,
        snippet=new_source.snippet,
        score=0.9,
    )
    config = RuntimeConfig()
    search = FakeSearch([live_result])
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(coordinator_handler)),
        PlannerAgent(planner_model(candidate_plan)),
        ChatAgent(chat_model()),
        search=search,
        config=config,
    )

    response = service.handle_turn(
        thread_id="thread-add",
        message="Add Thien Mu Pagoda.",
        current_plan=current,
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.search_calls == 1
    assert response.current_plan is not None
    urls = {
        str(reference.url)
        for entry in response.current_plan.entries
        for reference in entry.place.source_references
    }
    assert urls == {
        "https://travel.example/hue/imperial-city",
        "https://travel.example/hue/thien-mu-pagoda",
    }


def test_add_place_rejects_plan_at_maximum_stop_count_before_model_call() -> None:
    base = plan()
    entry = base.entries[0]
    entries = [
        entry.model_copy(
            update={
                "id": f"entry-{index}",
                "day_index": index // 4 + 1,
                "start_time": time(6 + (index % 4) * 2),
                "end_time": time(7 + (index % 4) * 2),
            }
        )
        for index in range(56)
    ]
    current = base.model_copy(update={"day_count": 14, "entries": entries})
    model = ScriptedModel(lambda _prompt, _schema: pytest.fail("model must not run"))
    planner = PlannerAgent(model)

    with pytest.raises(ValueError, match="maximum 56 stops"):
        planner.propose(
            intent=PlanChangeIntent(
                action=IntentAction.ADD_PLACE,
                place_name="Thien Mu Pagoda",
            ),
            request=TripRequest(
                destination=current.destination,
                start_date=current.start_date,
                day_count=current.day_count,
            ),
            current_plan=current,
            metadata={},
        )


def test_add_place_accepts_vietnamese_name_variant_but_not_another_place() -> None:
    current = plan()
    original = current.entries[0]
    new_entry = original.model_copy(
        update={
            "id": "entry_lo_lo_chai",
            "day_index": 2,
            "place": original.place.model_copy(
                update={"place_id": "place_lo_lo_chai", "name": "Lo Lo Chai Village"}
            ),
        }
    )
    intent = PlanChangeIntent(
        action=IntentAction.ADD_PLACE,
        place_name="L\u00f4 L\u00f4 Ch\u1ea3i",
    )
    candidate = current.model_copy(update={"entries": [original, new_entry]})

    assert validate_requested_change(intent, current, candidate) == []

    regenerated_id = original.model_copy(update={"id": "regenerated_old_stop"})
    same_places_with_new_id = current.model_copy(
        update={"entries": [regenerated_id, new_entry]}
    )
    assert validate_requested_change(intent, current, same_places_with_new_id) == []

    wrong_place = new_entry.model_copy(
        update={
            "place": new_entry.place.model_copy(update={"name": "Lo Lo Chai Market"})
        }
    )
    wrong_candidate = current.model_copy(update={"entries": [original, wrong_place]})
    assert validate_requested_change(intent, current, wrong_candidate)[0].code == (
        "requested_change_not_applied"
    )

    lost_existing_stop = current.model_copy(
        update={"entries": [new_entry, wrong_place]}
    )
    assert validate_requested_change(intent, current, lost_existing_stop)[0].code == (
        "requested_change_not_applied"
    )


def test_add_place_requires_requested_day() -> None:
    current = plan()
    original = current.entries[0]
    added = original.model_copy(
        update={
            "id": "entry_pagoda",
            "day_index": 3,
            "place": original.place.model_copy(
                update={"place_id": "pagoda", "name": "Thien Mu Pagoda"}
            ),
        }
    )
    intent = PlanChangeIntent(
        action=IntentAction.ADD_PLACE,
        place_name="Thien Mu Pagoda",
        day_index=2,
    )

    wrong_day = current.model_copy(update={"entries": [original, added]})
    assert validate_requested_change(intent, current, wrong_day)[0].code == (
        "requested_change_not_applied"
    )

    right_day = current.model_copy(
        update={"entries": [original, added.model_copy(update={"day_index": 2})]}
    )
    assert validate_requested_change(intent, current, right_day) == []


def test_add_landscape_category_accepts_sourced_named_location() -> None:
    current = plan().model_copy(update={"destination": "Hà Giang", "day_count": 5})
    original = current.entries[0]
    source = SourceReference(
        source_id="terrace_guide",
        title="Hoàng Su Phì terrace visitor guide",
        url="https://travel.example/ha-giang/hoang-su-phi",
        snippet="Ruộng bậc thang Hoàng Su Phì visitor information.",
    )
    new_entry = original.model_copy(
        update={
            "id": "terrace_stop",
            "day_index": 2,
            "place": original.place.model_copy(
                update={
                    "place_id": "terrace",
                    "name": "Ruộng bậc thang Hoàng Su Phì",
                    "source_references": [source],
                }
            ),
        }
    )
    intent = PlanChangeIntent(
        action=IntentAction.ADD_PLACE, place_name="ruộng bậc thang"
    )
    candidate = PlanCandidate(
        plan=current.model_copy(
            update={"entries": [original, new_entry], "revision": 2}
        ),
        summary="Thêm ruộng bậc thang.",
        returned_source_urls={
            str(source.url),
            str(original.place.source_references[0].url),
        },
        returned_sources=[source, original.place.source_references[0]],
    )
    request = TripRequest(
        destination="Hà Giang", start_date=current.start_date, day_count=5
    )
    assert (
        validate_candidate(candidate, request, intent=intent, current_plan=current)
        == []
    )

    wrong_entry = new_entry.model_copy(
        update={
            "place": new_entry.place.model_copy(update={"name": "Chợ Hoàng Su Phì"})
        }
    )
    wrong_plan = candidate.plan.model_copy(update={"entries": [original, wrong_entry]})
    assert validate_requested_change(intent, current, wrong_plan)[0].code == (
        "requested_change_not_applied"
    )


@pytest.mark.parametrize(
    ("place_name", "city", "title", "snippet"),
    [
        (
            "Phố đường tàu Hà Nội",
            "Hà Nội",
            "Things to do in Hanoi",
            "A visitor guide to Hanoi’s Train Street.",
        ),
        (
            "Cố đô Hoa Lư",
            "Ninh Bình",
            "Visitor attractions in Ninh Binh",
            "Hoa Lu: The Ancient Capital is a historic site.",
        ),
        (
            "Hang Múa",
            "Ninh Bình",
            "Visitor attractions in Ninh Binh",
            "Mua Cave is near Khe Dau Ha village.",
        ),
        (
            "Hanoi Train Street",
            "Hanoi",
            "Điểm đến tại Hà Nội",
            "Phố đường tàu Hà Nội là một địa điểm tham quan.",
        ),
        (
            "Chùa Long Sơn",
            "Nha Trang",
            "Nha Trang | Vietnam Tourism",
            "Long Sơn Pagoda is a sight to see.",
        ),
        (
            "Chùa Long Sơn",
            "Nha Trang",
            "Long Son Pagoda, Nha Trang",
            "",
        ),
    ],
)
def test_route_source_matches_scoped_vietnamese_and_english_place_aliases(
    place_name, city, title, snippet
):
    from grounded_travel_planner.policies.plan_commit import _source_supports_stop

    actual = SourceReference(
        source_id="fixture-alias",
        title=title,
        url="https://travel.example/attraction",
        snippet=snippet,
        retrieval_query="sightseeing",
    )
    assert _source_supports_stop(actual, city, place_name)


@pytest.mark.parametrize(
    ("place_name", "city", "title", "snippet"),
    [
        ("Hang Múa", "Ninh Bình", "Travel in Hue", "Mua Cave visitor information."),
        (
            "Hang Múa",
            "Ninh Bình",
            "Vietnam highlights",
            "Ninh Binh is known for scenic valleys. Mua Cave is listed in a different province.",
        ),
        (
            "Cố đô Hoa Lư",
            "Ninh Bình",
            "Ninh Binh district guide",
            "Hoa Lu District bus and lodging information.",
        ),
        (
            "Phố đường tàu Hà Nội",
            "Hà Nội",
            "Guide to Hanoi",
            "Includes Chinatown and live music.",
        ),
        (
            "Hang Múa",
            "Huế",
            "Guide to Hue",
            "Mua Cave is an attraction.",
        ),
        ("Chùa Long Sơn", "Nha Trang", "Other city guide", "Long Son Pagoda."),
        ("Chùa Long Sơn", "Nha Trang", "Nha Trang guide", "Long Son is a district."),
        ("Chùa Long Sơn", "Huế", "Guide to Hue", "Long Son Pagoda."),
    ],
)
def test_route_source_alias_does_not_accept_a_different_place_or_city(
    place_name, city, title, snippet
):
    from grounded_travel_planner.policies.plan_commit import _source_supports_stop

    actual = SourceReference(
        source_id="wrong-alias",
        title=title,
        url="https://travel.example/attraction",
        snippet=snippet,
        retrieval_query="sightseeing",
    )
    assert not _source_supports_stop(actual, city, place_name)


def test_trace_shaped_seven_day_candidate_keeps_trusted_translated_sources():
    destination = "Hà Nội, Ninh Bình, Huế, Đà Nẵng"
    rows = [
        (1, "Hà Nội", "Phố đường tàu Hà Nội"),
        (2, "Hà Nội", "Phố đường tàu Hà Nội"),
        (3, "Ninh Bình", "Cố đô Hoa Lư"),
        (4, "Ninh Bình", "Hang Múa"),
        (5, "Huế", "Đại Nội Huế"),
        (6, "Huế", "Chùa Thiên Mụ"),
        (7, "Đà Nẵng", "Ngũ Hành Sơn"),
    ]
    plan = _route_plan(rows, destination=destination, day_count=7).model_copy(
        update={"start_date": date(2026, 12, 16)}
    )
    returned_text = {
        "Phố đường tàu Hà Nội": (
            "Things to do in Hanoi",
            "Hanoi’s Train Street visitor guide.",
        ),
        "Cố đô Hoa Lư": ("Attractions in Ninh Binh", "Hoa Lu: The Ancient Capital."),
        "Hang Múa": ("Attractions in Ninh Binh", "Mua Cave visitor guide."),
    }
    canonical = []
    entries = []
    for index, entry in enumerate(plan.entries):
        data = entry.place.source_references[0].model_dump()
        source = SourceReference.model_validate(
            {
                **data,
                "url": f"https://travel.example/guide/{0 if index == 1 else index}",
            }
        )
        entries.append(
            entry.model_copy(
                update={
                    "place": entry.place.model_copy(
                        update={"source_references": [source]}
                    )
                }
            )
        )
        if entry.place.name in returned_text:
            title, snippet = returned_text[entry.place.name]
            source = source.model_copy(update={"title": title, "snippet": snippet})
        canonical.append(source)
    plan = plan.model_copy(update={"entries": entries})
    candidate = PlanCandidate(
        plan=plan,
        returned_source_urls={str(source.url) for source in canonical},
        returned_sources=canonical,
    )
    request = TripRequest(
        destination=destination, start_date=plan.start_date, day_count=7
    )
    intent = PlanChangeIntent(action=IntentAction.CREATE_TRIP)
    # Use canonical retrieval text, not the more convenient model-written references.
    assert validate_candidate(candidate, request, intent=intent) == []
    candidate.returned_sources[3] = canonical[3].model_copy(
        update={"title": "Visitor guide to Hue", "snippet": "Mua Cave is in Hue."}
    )
    rejected = validate_candidate(candidate, request, intent=intent)
    assert [issue.code for issue in rejected] == ["route_source_mismatch"]


@pytest.mark.parametrize(
    ("hours_on_good_source", "invented_url"),
    [(False, False), (True, False), (False, True)],
)
def test_route_prunes_only_returned_mismatches_and_rechecks_hours(
    hours_on_good_source, invented_url
):
    destination = "Hà Nội → Ninh Bình"
    trip = _route_plan(
        [(1, "Hà Nội", "Văn Miếu"), (2, "Ninh Bình", "Tràng An")],
        destination=destination,
        day_count=2,
    )
    first = trip.entries[0]
    mismatched = _route_source("Ninh Bình", "Hang Múa", 99).model_copy(
        update={"supports_opening_hours": True}
    )
    good = first.place.source_references[0].model_copy(
        update={"supports_opening_hours": hours_on_good_source}
    )
    changed = first.model_copy(
        update={
            "place": first.place.model_copy(
                update={
                    "source_references": [mismatched, good],
                    "opening_hours": "08:00-17:00",
                    "opening_hours_verified": True,
                }
            )
        }
    )
    trip = trip.model_copy(update={"entries": [changed, trip.entries[1]]})
    trusted = [
        good,
        trip.entries[1].place.source_references[0],
        *([] if invented_url else [mismatched]),
    ]
    results = [
        SearchResult(**s.model_dump(exclude={"retrieval_query"})) for s in trusted
    ]
    llm = ScriptedModel(
        lambda _p, _s: PlannerProposal(plan=trip), model_name=PLANNER_TEST_MODEL
    )
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(llm),
        ChatAgent(chat_model()),
        search=FakeSearch(results),
        config=RuntimeConfig(repair_attempt_limit=0),
    )
    response = service.handle_turn(
        thread_id="retain-grounded-source",
        message="Tạo lịch Hà Nội → Ninh Bình trong hai ngày.",
        request=TripRequest(
            destination=destination, start_date=trip.start_date, day_count=2
        ),
    )
    if invented_url:
        assert response.status is ResponseStatus.REJECTED
        assert "source_not_returned" in {i.code for i in response.validation_issues}
        return
    assert response.status is ResponseStatus.COMMITTED
    assert response.repair_attempts == 0
    place = response.current_plan.entries[0].place
    assert [str(s.url) for s in place.source_references] == [str(good.url)]
    assert place.opening_hours_verified is hours_on_good_source
    assert place.opening_hours == (
        "08:00-17:00" if hours_on_good_source else "unverified"
    )


@pytest.mark.parametrize("provides_fix", [True, False])
def test_source_only_repair_keeps_valid_stops_and_never_publishes_an_unverified_draft(
    provides_fix,
):
    destination = "Hà Nội → Ninh Bình"
    route = _route_plan(
        [(1, "Hà Nội", "Văn Miếu"), (2, "Ninh Bình", "Tràng An")],
        destination=destination,
        day_count=2,
    )
    good, target = route.entries
    bad_ref = _route_source("Huế", "Đại Nội", 99)
    broken = target.model_copy(
        update={
            "place": target.place.model_copy(update={"source_references": [bad_ref]})
        }
    )
    draft = route.model_copy(update={"entries": [good, broken]})
    attempted_other_change = good.model_copy(update={"start_time": time(13, 0)})
    patch = route.model_copy(
        update={"entries": [attempted_other_change, target if provides_fix else broken]}
    )
    prompts = []

    def propose(prompt, schema):
        assert schema is PlannerProposal
        prompts.append(prompt)
        return PlannerProposal(plan=draft if len(prompts) == 1 else patch)

    # Two eligible alternatives exercise the existing model repair path,
    # not the new deterministic single-alternative citation repair.
    another = SourceReference.model_validate(
        {
            **_route_source("Ninh Bình", "Tràng An", 100).model_dump(),
            "url": "https://another.example/ninh-binh/trang-an",
        }
    )
    results = _route_search_results(route) + [
        SearchResult(**source.model_dump(exclude={"retrieval_query"}))
        for source in (bad_ref, another)
    ]
    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(propose, model_name=PLANNER_TEST_MODEL)),
        ChatAgent(chat_model()),
        search=FakeSearch(results),
    )
    response = service.handle_turn(
        thread_id="only-repair-missing-evidence",
        message="Tạo lịch Hà Nội → Ninh Bình trong hai ngày.",
        request=TripRequest(
            destination=destination, start_date=route.start_date, day_count=2
        ),
    )
    assert response.repair_attempts == 1
    assert response.search_calls == 1
    assert "Repair only the listed source-mismatch entries" in prompts[1]
    if not provides_fix:
        assert response.status is ResponseStatus.REJECTED
        assert response.current_plan is None
        assert "Chưa xác minh được nguồn" in response.message
        assert any(
            "Day 2: Tràng An" in issue.message for issue in response.validation_issues
        )
        return
    assert response.status is ResponseStatus.COMMITTED
    assert response.current_plan.entries[0].id == good.id
    assert response.current_plan.entries[0].start_time == good.start_time
    assert response.current_plan.entries[0].place.name == good.place.name
    assert response.current_plan.entries[1].place.name == target.place.name


@pytest.mark.parametrize(
    ("search_limit", "correct_city", "missing_days"),
    [(2, True, False), (2, False, False), (1, True, False), (2, True, True)],
)
def test_confirmed_route_can_research_only_unverified_stops(
    search_limit, correct_city, missing_days
):
    destination = "Hà Nội → Ninh Bình → Đà Nẵng → Nha Trang"
    route = _route_plan(
        [
            (1, "Hà Nội", "Hồ Hoàn Kiếm"),
            (2, "Ninh Bình", "Khu du lịch Tràng An"),
            (3, "Ninh Bình", "Hang Múa"),
            (4, "Đà Nẵng", "Cầu Rồng"),
            (5, "Đà Nẵng", "Ngũ Hành Sơn"),
            (6, "Đà Nẵng", "Bảo tàng Chăm"),
            (7, "Nha Trang", "Hòn Chồng"),
            (8, "Nha Trang", "Tháp Bà Po Nagar"),
        ],
        destination=destination,
        day_count=8,
    )
    if missing_days:
        # The production-shaped draft leaves days 1 and 4–6 empty. Vietnam
        # Tourism identifies the Nha Trang stop by its English name.
        pois = {
            1: "Hoan Kiem Lake",
            2: "Trang An Landscape Complex",
            4: "Dragon Bridge",
            8: "Po Nagar Cham Towers",
        }
        entries = []
        for entry in route.entries:
            alias = pois.get(entry.day_index)
            if alias:
                evidence = _route_source(entry.city, alias, entry.day_index)
                evidence = evidence.model_copy(
                    update={
                        "title": {1: "Hanoi", 4: "Da Nang"}.get(
                            entry.day_index, entry.city
                        )
                    }
                )
                entry = entry.model_copy(
                    update={
                        "place": entry.place.model_copy(
                            update={"source_references": [evidence]}
                        )
                    }
                )
            entries.append(entry)
        route = route.model_copy(update={"entries": entries})
    target_days = {1, 2, 4, 8} if not missing_days else {2}
    empty_days = {1, 4, 5, 6} if missing_days else set()
    bad = {
        entry.day_index: _route_source(
            entry.city if entry.day_index != 8 else "Huế",
            "Trung tâm thông tin du lịch",
            entry.day_index + 100,
        )
        for entry in route.entries
        if entry.day_index in target_days
    }
    draft = route.model_copy(
        update={
            "entries": [
                (
                    entry.model_copy(
                        update={
                            "place": entry.place.model_copy(
                                update={"source_references": [bad[entry.day_index]]}
                            )
                        }
                    )
                    if entry.day_index in bad
                    else entry
                )
                for entry in route.entries
                if entry.day_index not in empty_days
            ]
        }
    )
    patch = route
    if not correct_city:
        entry = route.entries[-1]
        wrong = _route_source("Huế", entry.place.name, 200)
        patch = route.model_copy(
            update={
                "entries": route.entries[:-1]
                + [
                    entry.model_copy(
                        update={
                            "place": entry.place.model_copy(
                                update={"source_references": [wrong]}
                            )
                        }
                    )
                ]
            }
        )

    class TwoSearches(FakeSearch):
        def search_places(self, query, *, max_results, thread_id):
            self.calls.append((query, max_results, thread_id))
            return (
                _route_search_results(draft)
                if len(self.calls) == 1
                else [
                    result
                    for entry, result in zip(
                        patch.entries, _route_search_results(patch)
                    )
                    if entry.day_index in target_days | empty_days
                ]
            )

    search = TwoSearches([])
    prompts = []

    def propose(prompt, schema):
        assert schema is PlannerProposal
        prompts.append(prompt)
        return PlannerProposal(plan=draft if len(prompts) == 1 else patch)

    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(propose, model_name=PLANNER_TEST_MODEL)),
        ChatAgent(chat_model()),
        search=search,
        config=RuntimeConfig(search_call_limit=search_limit),
    )
    response = service.handle_turn(
        thread_id="confirmed-route-targeted-source-research",
        message="Tạo lịch trình tham quan theo phân bổ đã xác nhận.",
        request=TripRequest(
            destination=destination,
            start_date=date(2026, 12, 19),
            day_count=8,
            route_stops=[
                {"location": "Hà Nội", "days": 1},
                {"location": "Ninh Bình", "days": 2},
                {"location": "Đà Nẵng", "days": 3},
                {"location": "Nha Trang", "days": 2},
            ],
        ),
    )
    assert response.search_calls == len(search.calls) == search_limit
    assert response.repair_attempts == 1
    if search_limit == 2:
        repair_query = search.calls[1][0]
        if missing_days:
            assert "Hà Nội" in repair_query and "Đà Nẵng" in repair_query
        for entry in route.entries:
            assert (entry.place.name in repair_query) == (
                entry.day_index in target_days and not missing_days
            )
            if entry.day_index in target_days and not missing_days:
                assert f"{entry.place.name} ({entry.city})" in repair_query
    if search_limit == 1 or not correct_city:
        assert response.status is ResponseStatus.REJECTED
        assert response.current_plan is None
        return
    assert response.status is ResponseStatus.COMMITTED
    for actual, original in zip(response.current_plan.entries, route.entries):
        assert (actual.id, actual.city, actual.day_index, actual.start_time) == (
            original.id,
            original.city,
            original.day_index,
            original.start_time,
        )
        assert actual.place.name == original.place.name
        assert (
            actual.place.source_references[0].url
            == original.place.source_references[0].url
        )


@pytest.mark.parametrize("hanoi_source", ["correct", "missing", "wrong-city"])
def test_nine_day_confirmed_route_prioritizes_the_empty_day_and_keeps_verified_stops(
    hanoi_source,
):
    from grounded_travel_planner.web.api import _response_payload

    destination = "Hà Nội → Ninh Bình → Đà Nẵng → Nha Trang"
    route = _route_plan(
        [
            (1, "Hà Nội", "Hồ Hoàn Kiếm"),
            (2, "Ninh Bình", "Tràng An"),
            (3, "Ninh Bình", "Hang Múa"),
            (4, "Đà Nẵng", "Cầu Rồng"),
            (5, "Đà Nẵng", "Ngũ Hành Sơn"),
            (6, "Đà Nẵng", "Bảo tàng Chăm"),
            (7, "Nha Trang", "Hòn Chồng"),
            (8, "Nha Trang", "Viện Hải dương học"),
            (9, "Nha Trang", "Chùa Long Sơn"),
        ],
        destination=destination,
        day_count=9,
    )
    # Replay the real source returned for day 9. The source uses the English
    # attraction name and identifies the city in the title, not the excerpt.
    last = route.entries[-1]
    long_son = SourceReference.model_validate(
        {
            **last.place.source_references[0].model_dump(),
            "provider": "brave",
            "title": "Nha Trang | Vietnam Tourism",
            "snippet": "Long Sơn Pagoda is a sight to see.",
            "url": "https://vietnam.travel/places-to-go/central-vietnam/nha-trang",
        }
    )
    last = last.model_copy(
        update={
            "place": last.place.model_copy(update={"source_references": [long_son]})
        }
    )
    route = route.model_copy(update={"entries": [*route.entries[:-1], last]})
    hanoi, *verified = route.entries
    if hanoi_source == "wrong-city":
        wrong = _route_source("Huế", hanoi.place.name, 100)
        hanoi = hanoi.model_copy(
            update={
                "place": hanoi.place.model_copy(update={"source_references": [wrong]})
            }
        )
    unsupported = []
    for day_index, place in [(3, "Chùa Bái Đính"), (8, "Tháp Bà Ponagar")]:
        original = route.entries[day_index - 1]
        unsupported.append(
            original.model_copy(
                update={
                    "id": f"unverified-{day_index}",
                    "start_time": time(14),
                    "end_time": time(15, 30),
                    "place": original.place.model_copy(
                        update={"name": place, "place_id": f"unverified-{day_index}"}
                    ),
                }
            )
        )
    draft = route.model_copy(update={"entries": verified + unsupported})
    moved = verified[0].model_copy(update={"start_time": time(8)})
    repaired = route.model_copy(
        update={
            "entries": ([hanoi] if hanoi_source != "missing" else [])
            + [moved]
            + verified[1:]
            + unsupported
        }
    )

    class SkewedSearch(FakeSearch):
        def search_places(self, query, *, max_results, thread_id):
            self.calls.append((query, max_results, thread_id))
            if len(self.calls) == 1:
                return _route_search_results(route)[1:]
            if hanoi_source != "missing" and query.endswith(": Hà Nội"):
                return _route_search_results(
                    route.model_copy(update={"entries": [hanoi]})
                )
            return _route_search_results(route)[4:5] + _route_search_results(route)[7:8]

    search = SkewedSearch([])
    prompts = []

    def propose(prompt, schema):
        assert schema is PlannerProposal
        prompts.append(prompt)
        repaired_plan = repaired
        if len(prompts) == 1:
            return PlannerProposal(plan=draft)
        if not search.calls[1][0].endswith(": Hà Nội"):
            repaired_plan = repaired.model_copy(
                update={"entries": [e for e in repaired.entries if e.day_index != 1]}
            )
        return PlannerProposal(plan=repaired_plan)

    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(propose, model_name=PLANNER_TEST_MODEL)),
        ChatAgent(chat_model()),
        search=search,
    )
    response = service.handle_turn(
        thread_id="confirmed-nine-day-route",
        message="Tạo lịch trình 9 ngày theo phân bổ đã xác nhận.",
        language="vi",
        request=TripRequest(
            destination=destination,
            start_date=date(2026, 12, 19),
            day_count=9,
            route_stops=[
                {"location": "Hà Nội", "days": 1},
                {"location": "Ninh Bình", "days": 2},
                {"location": "Đà Nẵng", "days": 3},
                {"location": "Nha Trang", "days": 3},
            ],
        ),
    )
    assert response.search_calls == 2
    assert response.repair_attempts == 1
    assert search.calls[1][0].endswith(": Hà Nội")
    if hanoi_source == "correct":
        assert response.status is ResponseStatus.COMMITTED
        assert response.current_plan is not None
        assert [
            (e.day_index, e.id, e.city, e.start_time, e.place.name)
            for e in response.current_plan.entries
        ] == [
            (e.day_index, e.id, e.city, e.start_time, e.place.name)
            for e in route.entries
        ]
        day_nine = response.current_plan.entries[-1]
        assert day_nine.day_index == 9
        assert str(day_nine.place.source_references[0].url) == str(long_son.url)
    else:
        assert response.status is ResponseStatus.REJECTED
        assert response.current_plan is None
        payload = _response_payload(response, "vi")
        messages = [i["message"] for i in payload["validation_issues"]]
        assert messages == [
            (
                "Ngày 1: cần điểm tham quan có nguồn tại Hà Nội."
                if hanoi_source == "missing"
                else "Ngày 1: nguồn chưa xác nhận Hồ Hoàn Kiếm (Hà Nội)."
            )
        ]


def test_confirmed_nine_day_route_ranks_returned_my_khe_sources_after_bounded_repair():
    destination = "Hà Nội → Ninh Bình → Đà Nẵng → Nha Trang"
    route = _route_plan(
        [
            (1, "Hà Nội", "Hồ Hoàn Kiếm"),
            (2, "Ninh Bình", "Tràng An"),
            (3, "Ninh Bình", "Hang Múa"),
            (4, "Đà Nẵng", "Biển Mỹ Khê"),
            (5, "Đà Nẵng", "Ngũ Hành Sơn"),
            (6, "Đà Nẵng", "Cầu Rồng"),
            (7, "Nha Trang", "Hòn Chồng"),
            (8, "Nha Trang", "Viện Hải dương học"),
            (9, "Nha Trang", "Chùa Long Sơn"),
        ],
        destination=destination,
        day_count=9,
    )
    route = route.model_copy(update={"start_date": date(2026, 12, 19)})
    beach = route.entries[3]
    wrong = _route_source("Quảng Ngãi", "Biển Mỹ Khê", 50)
    hotel = _route_source("Đà Nẵng", "Khách sạn Biển Mỹ Khê", 51)
    weak = _route_source("Đà Nẵng", "My Khe Beach", 52).model_copy(
        update={
            "title": "Đà Nẵng | Visitor guide",
            "url": _route_source("Đà Nẵng", "Guide", 52).url,
            "snippet": "My Khe Beach is a popular coastal attraction.",
        }
    )
    strong = _route_source("Đà Nẵng", "My Khe Beach", 53).model_copy(
        update={
            "title": "Top Da Nang Tourist Attractions & Must-See Places",
            "snippet": "My Khe Beach is one of Da Nang’s best-known coastal attractions.",
        }
    )
    bad = beach.model_copy(
        update={"place": beach.place.model_copy(update={"source_references": [wrong]})}
    )
    draft = route.model_copy(
        update={"entries": [*route.entries[:3], bad, *route.entries[4:]]}
    )
    other_stops = route.model_copy(
        update={"entries": [*route.entries[:3], *route.entries[4:]]}
    )
    supplemental = [
        SearchResult(**ref.model_dump(exclude={"retrieval_query"}))
        for ref in (wrong, weak, hotel, strong)
    ]

    class StagedSearch(FakeSearch):
        def search_places(self, query, *, max_results, thread_id):
            self.calls.append((query, max_results, thread_id))
            return (
                _route_search_results(other_stops)
                if len(self.calls) == 1
                else supplemental
            )

    search = StagedSearch([])
    proposals = iter((other_stops, draft))

    def propose(prompt, schema):
        return PlannerProposal(plan=next(proposals))

    service = TravelPlannerService(
        CoordinatorAgent(coordinator_model(IntentAction.CREATE_TRIP)),
        PlannerAgent(ScriptedModel(propose, model_name=PLANNER_TEST_MODEL)),
        ChatAgent(chat_model()),
        search=search,
    )
    response = service.handle_turn(
        thread_id="nine-day-route-ranked-lexical-source",
        message="Tạo lịch trình 9 ngày như đã chia.",
        language="vi",
        request=TripRequest(
            destination=destination,
            start_date=date(2026, 12, 19),
            day_count=9,
            route_stops=[
                {"location": "Hà Nội", "days": 1},
                {"location": "Ninh Bình", "days": 2},
                {"location": "Đà Nẵng", "days": 3},
                {"location": "Nha Trang", "days": 3},
            ],
        ),
    )
    assert response.status is ResponseStatus.COMMITTED, response.validation_issues
    assert response.search_calls == 2
    assert response.repair_attempts == 1
    assert search.calls[1][0].endswith(": Đà Nẵng")
    assert response.current_plan is not None
    assert [entry.day_index for entry in response.current_plan.entries] == list(
        range(1, 10)
    )
    applied = response.current_plan.entries[3]
    assert applied.place.name == "Biển Mỹ Khê"
    assert [source.url for source in applied.place.source_references] == [strong.url]
    assert not applied.place.opening_hours_verified
