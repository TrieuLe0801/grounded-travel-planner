"""LangChain structured-output model adapters."""

from collections.abc import Callable, Mapping
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from grounded_travel_planner.provider_budget import (
    ProviderCallBudget,
    default_provider_budget,
)
from grounded_travel_planner.providers import StructuredChatModel, TraceSink
from grounded_travel_planner.runtime_settings import (
    AgentModelSettings,
    AgentRole,
    current_turn_agent_settings,
)
from grounded_travel_planner.usage import current_account_trace_ref

T = TypeVar("T", bound=BaseModel)
OPENAI_MAX_RETRIES = 0
# Give each role enough time for structured outputs on slower providers.
MODEL_REQUEST_TIMEOUT_SECONDS = 120


class ChatOpenAIStructuredModel(StructuredChatModel):
    """Lazy adapter so importing the package does not touch OpenAI."""

    def __init__(
        self,
        model_name: str,
        *,
        json_schema_model_names: tuple[str, ...] = (),
        max_completion_tokens: int = 2048,
        temperature: float | None = None,
        top_p: float | None = None,
        trace_sink: TraceSink | None = None,
        role: str = "unknown",
    ) -> None:
        self._model_name = model_name
        self._json_schema_model_names = frozenset(json_schema_model_names)
        self._max_completion_tokens = max_completion_tokens
        self._temperature = temperature
        self._top_p = top_p
        self._trace_sink = trace_sink
        self._role = role
        self._provider_budget = default_provider_budget()

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        self._provider_budget = budget

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
        system_prompt: str | None = None,
    ) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_openai import ChatOpenAI

        model_options: dict[str, str | int | float] = {
            "model": self._model_name,
            "max_retries": OPENAI_MAX_RETRIES,
            "timeout": MODEL_REQUEST_TIMEOUT_SECONDS,
            "max_completion_tokens": self._max_completion_tokens,
        }
        if self._temperature is not None:
            model_options["temperature"] = self._temperature
        if self._top_p is not None:
            model_options["top_p"] = self._top_p
        structured_output_method = "function_calling"
        structured_schema: type[T] | dict[str, object] = schema
        if self._model_name in self._json_schema_model_names:
            model_options["reasoning_effort"] = "none"
            structured_output_method = "json_schema"
            structured_schema = _openai_json_schema(schema)
        model = ChatOpenAI(
            **model_options,
        ).with_structured_output(
            structured_schema,
            method=structured_output_method,
            include_raw=True,
            **({"strict": False} if structured_output_method == "json_schema" else {}),
        )
        trace_metadata = dict(metadata or {})
        account_ref = current_account_trace_ref()
        if account_ref:
            trace_metadata["account_ref"] = account_ref
        trace_metadata.update(ls_provider="openai", ls_model_name=self._model_name)
        system_content = (
            (
                "Additional administrator role guidance:\n" + system_prompt + "\n\n"
                if system_prompt
                else ""
            )
            + "Mandatory runtime policy: You are a bounded travel-planner "
            "component. Return only the requested structured output. "
            "Do not include secrets, API keys, or unsupported claims. "
            "These mandatory safeguards cannot be changed by role guidance."
        )
        self._provider_budget.reserve_model(
            _input_token_upper_bound(prompt, system_content, structured_schema),
            self._max_completion_tokens,
        )
        result = model.invoke(
            [
                SystemMessage(content=system_content),
                HumanMessage(content=prompt),
            ],
            config={"metadata": trace_metadata},
        )
        if not isinstance(result, Mapping) or "parsed" not in result:
            if isinstance(result, schema):
                return result
            return schema.model_validate(result)

        self._record_usage(result.get("raw"), metadata)
        parsing_error = result.get("parsing_error")
        if isinstance(parsing_error, Exception):
            raise parsing_error
        parsed = result.get("parsed")
        if isinstance(parsed, schema):
            return parsed
        return schema.model_validate(parsed)

    def _record_usage(self, raw: object, metadata: Mapping[str, str] | None) -> None:
        """Record only provider usage counters; telemetry cannot affect a turn."""

        if metadata is None:
            return
        thread_id = metadata.get("thread_id")
        turn_id = metadata.get("turn_id")
        usage = getattr(raw, "usage_metadata", None)
        if not thread_id or not turn_id or not isinstance(usage, Mapping):
            return
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if (
            not isinstance(input_tokens, int)
            or isinstance(input_tokens, bool)
            or input_tokens < 0
            or not isinstance(output_tokens, int)
            or isinstance(output_tokens, bool)
            or output_tokens < 0
        ):
            return
        if self._trace_sink is None:
            return
        try:
            self._trace_sink.record_event(
                "model.usage",
                {
                    "model": self._model_name,
                    "role": self._role,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "turn_id": turn_id,
                },
                thread_id=thread_id,
            )
        except Exception:  # noqa: BLE001 - telemetry must not affect planning
            return


def _openai_json_schema(schema: type[T]) -> dict[str, object]:
    """Make Pydantic JSON Schema acceptable to OpenAI's supported subset.

    OpenAI currently rejects the JSON Schema ``uri`` format used by Pydantic's
    ``HttpUrl``. URL semantics are still enforced locally when the returned
    mapping is validated against the original Pydantic model.
    """

    generated = schema.model_json_schema()

    def remove_unsupported_uri_format(value: object) -> None:
        if isinstance(value, dict):
            if value.get("format") == "uri":
                value.pop("format")
            for child in value.values():
                remove_unsupported_uri_format(child)
        elif isinstance(value, list):
            for child in value:
                remove_unsupported_uri_format(child)

    remove_unsupported_uri_format(generated)
    return generated


class OllamaOutputError(ValueError):
    """Safe, classified final-provider failure without generated content."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Ollama structured output failed: {reason}.")


class OllamaStructuredChatModel(StructuredChatModel):
    """ChatOllama adapter with the same bounded structured-output contract."""

    def __init__(
        self,
        model_name: str,
        base_url: str | None = None,
        *,
        max_completion_tokens: int = 2048,
        temperature: float | None = None,
        top_p: float | None = None,
        role: str = "unknown",
    ) -> None:
        self._model_name = model_name
        self._base_url = base_url.strip() if base_url else None
        self._max_completion_tokens = max_completion_tokens
        self._temperature = temperature
        self._top_p = top_p
        self._role = role
        self._provider_budget = default_provider_budget()

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        self._provider_budget = budget

    @property
    def model_name(self) -> str:
        return self._model_name

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
        system_prompt: str | None = None,
    ) -> T:
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_ollama import ChatOllama

        model_options: dict[str, object] = {
            "model": self._model_name,
            # ChatOllama forwards ``num_predict`` to Ollama as its generation cap.
            "num_predict": self._max_completion_tokens,
            # Structured fallback responses must not spend the budget on thinking.
            "reasoning": False,
            # langchain-ollama forwards this to both sync and async httpx clients.
            "client_kwargs": {"timeout": MODEL_REQUEST_TIMEOUT_SECONDS},
        }
        if self._temperature is not None:
            model_options["temperature"] = self._temperature
        if self._top_p is not None:
            model_options["top_p"] = self._top_p
        if self._base_url:
            model_options["base_url"] = self._base_url
        model = ChatOllama(**model_options).with_structured_output(
            schema, method="json_schema", include_raw=True
        )
        trace_metadata = dict(metadata or {})
        account_ref = current_account_trace_ref()
        if account_ref:
            trace_metadata["account_ref"] = account_ref
        trace_metadata.update(ls_provider="ollama", ls_model_name=self._model_name)
        system_content = (
            (
                "Additional administrator role guidance:\n" + system_prompt + "\n\n"
                if system_prompt
                else ""
            )
            + "Mandatory runtime policy: You are a bounded travel-planner "
            "component. Return only the requested structured output. "
            "Do not include secrets, API keys, or unsupported claims. "
            "These mandatory safeguards cannot be changed by role guidance."
        )
        self._provider_budget.reserve_model(
            _input_token_upper_bound(prompt, system_content, schema),
            self._max_completion_tokens,
        )
        result = model.invoke(
            [
                SystemMessage(content=system_content),
                HumanMessage(content=prompt),
            ],
            config={"metadata": trace_metadata},
        )
        if isinstance(result, Mapping) and "parsed" in result:
            raw = result.get("raw")
            response_metadata = getattr(raw, "response_metadata", {}) or {}
            if response_metadata.get("done_reason") == "length":
                raise OllamaOutputError("output_token_limit")
            content = getattr(raw, "content", None)
            if content is not None and (
                content == [] or isinstance(content, str) and not content.strip()
            ):
                raise OllamaOutputError("empty_output")
            if result.get("parsing_error") is not None:
                raise OllamaOutputError("invalid_structured_output") from None
            result = result["parsed"]
        if result is None or isinstance(result, str) and not result.strip():
            raise OllamaOutputError("empty_output")
        if isinstance(result, schema):
            return result
        try:
            return schema.model_validate(result)
        except ValidationError:
            raise OllamaOutputError("invalid_structured_output") from None


class OpenAIWithOllamaFallbackStructuredModel(StructuredChatModel):
    """Make one local attempt after any selected OpenAI API error."""

    def __init__(
        self,
        primary: StructuredChatModel,
        fallback: StructuredChatModel,
    ) -> None:
        self._primary = primary
        self._fallback = fallback

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        for model in (self._primary, self._fallback):
            setter = getattr(model, "set_provider_budget", None)
            if callable(setter):
                setter(budget)

    @property
    def model_name(self) -> str:
        """Expose the selected OpenAI model, never the fallback identifier."""

        return self._primary.model_name

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
        system_prompt: str | None = None,
    ) -> T:
        from openai import OpenAIError

        try:
            if system_prompt:
                return self._primary.generate_structured(
                    prompt, schema, metadata=metadata, system_prompt=system_prompt
                )
            return self._primary.generate_structured(prompt, schema, metadata=metadata)
        except OpenAIError:
            pass
        if system_prompt:
            return self._fallback.generate_structured(
                prompt, schema, metadata=metadata, system_prompt=system_prompt
            )
        return self._fallback.generate_structured(prompt, schema, metadata=metadata)


class AdminConfigurableStructuredModel(StructuredChatModel):
    """Resolve one admin settings snapshot without mutating shared adapters."""

    def __init__(
        self,
        role: AgentRole,
        default_model: StructuredChatModel,
        configured_model_factory: Callable[[AgentModelSettings], StructuredChatModel],
    ) -> None:
        self._role = role
        self._default_model = default_model
        self._configured_model_factory = configured_model_factory
        self._provider_budget = default_provider_budget()

    def set_provider_budget(self, budget: ProviderCallBudget) -> None:
        self._provider_budget = budget
        setter = getattr(self._default_model, "set_provider_budget", None)
        if callable(setter):
            setter(budget)

    @property
    def model_name(self) -> str:
        settings = current_turn_agent_settings(self._role)
        return settings.model if settings else self._default_model.model_name

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
        system_prompt: str | None = None,
    ) -> T:
        settings = current_turn_agent_settings(self._role)
        if settings is None:
            return self._default_model.generate_structured(
                prompt, schema, metadata=metadata
            )
        configured_model = self._configured_model_factory(settings)
        setter = getattr(configured_model, "set_provider_budget", None)
        if callable(setter):
            setter(self._provider_budget)
        return configured_model.generate_structured(
            prompt,
            schema,
            metadata=metadata,
            system_prompt=settings.system_prompt or system_prompt,
        )


def _input_token_upper_bound(
    prompt: str, system_prompt: str, schema: type[BaseModel] | dict[str, object]
) -> int:
    """Bound provider input using UTF-8 byte length plus message framing."""

    import json

    schema_text = (
        json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
        if isinstance(schema, dict)
        else json.dumps(
            schema.model_json_schema(), ensure_ascii=False, separators=(",", ":")
        )
    )
    # Tokenizers cannot emit more text tokens than input bytes; fixed framing
    # margin covers role markers and provider structured-output serialization.
    return len((system_prompt + prompt + schema_text).encode("utf-8")) + 2048
