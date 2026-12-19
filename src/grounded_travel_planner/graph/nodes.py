"""Bounded LangGraph nodes; only ``search_tools`` invokes search providers."""

from __future__ import annotations

from grounded_travel_planner.agents.chat import ChatAgent
from grounded_travel_planner.agents.coordinator import CoordinatorAgent
from grounded_travel_planner.agents.planner import PlannerAgent
from grounded_travel_planner.config import RuntimeConfig
from grounded_travel_planner.contracts import (
    AgentResponse,
    ChatSearchDecision,
    IntentAction,
    ResponseStatus,
    SearchResult,
    SourceReference,
    TavilyToolRequest,
    TripRequest,
    ValidationIssue,
)
from grounded_travel_planner.graph.state import PlannerState
from grounded_travel_planner.i18n import localized
from grounded_travel_planner.policies.input_validation import validate_trip_request
from grounded_travel_planner.policies.plan_commit import (
    prune_route_sources,
    supplemental_route_locations,
    supplemental_route_source_query,
    validate_candidate,
)
from grounded_travel_planner.providers import (
    PlaceSearchProvider,
    TraceSink,
)
from grounded_travel_planner.usage import current_account_trace_ref
from utils.redaction import sanitize_error


def _metadata(state: PlannerState, role: str) -> dict[str, str]:
    metadata = {
        "thread_id": state["thread_id"],
        "turn_id": state["turn_id"],
        "agent_role": role,
    }
    account_ref = current_account_trace_ref()
    if account_ref:
        metadata["account_ref"] = account_ref
    return metadata


def _step(state: PlannerState) -> int:
    return state.get("graph_steps", 0) + 1


def _candidate_sources(state: PlannerState) -> list[SourceReference]:
    candidate = state.get("candidate")
    if candidate is None:
        return []
    return list(
        {
            str(item.url).rstrip("/"): item for item in candidate.returned_sources
        }.values()
    )


def _as_sources(
    request: TavilyToolRequest, results: list[SearchResult]
) -> list[SourceReference]:
    """Normalize provider output before either agent receives it."""

    return [
        SourceReference(
            source_id=item.source_id,
            title=item.title,
            url=item.url,
            snippet=item.snippet,
            provider=item.provider,
            retrieval_query=request.query,
            supports_opening_hours=item.supports_opening_hours,
        )
        for item in results[: request.max_results]
    ]


class GraphNodes:
    def __init__(
        self,
        coordinator: CoordinatorAgent,
        planner: PlannerAgent,
        chat: ChatAgent,
        search: PlaceSearchProvider,
        trace_sink: TraceSink,
        config: RuntimeConfig,
    ) -> None:
        self.coordinator = coordinator
        self.planner = planner
        self.chat = chat
        self.search = search
        self.trace_sink = trace_sink
        self.config = config

    def coordinator_route(self, state: PlannerState) -> dict:
        """Classify, summarize and validate input in one bounded graph step."""

        step = _step(state)
        try:
            decision = self.coordinator.classify(
                state["message"],
                request=state.get("request"),
                current_plan=state.get("current_plan"),
                session_summary=state.get("session_summary", ""),
                conversation_history=state.get("conversation_history", []),
                metadata=_metadata(state, self.coordinator.role),
                language=state.get("language", "vi"),
            )
            if decision.requires_planner:
                request, issues = self._validated_request(state, decision.intent)
            else:
                request, issues = state.get("request"), []
            self.trace_sink.record_event(
                "coordinator.route",
                {"intent": decision.intent.action.value},
                thread_id=state["thread_id"],
            )
            return {
                "decision": decision,
                "request": request,
                "response_hint": decision.response_hint,
                "session_summary": (
                    decision.session_summary or state.get("session_summary", "")
                )[:1200],
                "validation_issues": issues,
                "graph_steps": step,
            }
        except Exception as error:  # noqa: BLE001
            authentication_failed = getattr(error, "status_code", None) == 401
            return {
                "graph_steps": step,
                "validation_issues": [
                    ValidationIssue(
                        code=(
                            "model_authentication_failure"
                            if authentication_failed
                            else "coordinator_model_failure"
                        ),
                        message=(
                            "The model provider rejected authentication."
                            if authentication_failed
                            else f"Coordinator failed safely: {sanitize_error(error)}"
                        ),
                    )
                ],
                "response_hint": "",
            }

    def _validated_request(
        self, state: PlannerState, intent: object
    ) -> tuple[TripRequest | None, list[ValidationIssue]]:
        request = state.get("request")
        current_plan = state.get("current_plan")
        action = getattr(intent, "action", None)
        resizing_trip = action in {
            IntentAction.EXTEND_TRIP,
            IntentAction.SHORTEN_TRIP,
        }
        if (
            current_plan is not None
            and current_plan.route_stops
            and (
                resizing_trip
                or (
                    action is IntentAction.REVISE_TRIP
                    and (
                        getattr(intent, "day_count", None)
                        or (request.day_count if request else current_plan.day_count)
                    )
                    != current_plan.day_count
                )
            )
        ):
            return request, [
                ValidationIssue(
                    code="confirmed_route_resize_requires_new_plan",
                    message="Start a new itinerary to change the confirmed day allocation.",
                )
            ]
        if resizing_trip and current_plan is None:
            return request, [
                ValidationIssue(
                    code="trip_resize_requires_current_plan",
                    message="A current itinerary is required to change trip length.",
                )
            ]
        if resizing_trip and current_plan is not None:
            target = getattr(intent, "day_count", None)
            delta = getattr(intent, "day_count_delta", None)
            if target is None and isinstance(delta, int):
                if action is IntentAction.EXTEND_TRIP:
                    target = current_plan.day_count + delta
                else:
                    target = current_plan.day_count - delta
            if target is None:
                return None, [
                    ValidationIssue(
                        code=(
                            "trip_extension_target_required"
                            if action is IntentAction.EXTEND_TRIP
                            else "trip_shortening_target_required"
                        ),
                        message=(
                            "Trip length change needs a target day count or "
                            "increment."
                        ),
                    )
                ]
            if not 1 <= target <= 14:
                return None, [
                    ValidationIssue(
                        code="day_count_out_of_range",
                        message="Day count must be between 1 and 14.",
                    )
                ]
            if action is IntentAction.EXTEND_TRIP and target <= current_plan.day_count:
                return None, [
                    ValidationIssue(
                        code="trip_extension_must_increase",
                        message="Trip extension must increase the current day count.",
                    )
                ]
            if action is IntentAction.SHORTEN_TRIP and target >= current_plan.day_count:
                return None, [
                    ValidationIssue(
                        code="trip_shortening_must_decrease",
                        message="Trip shortening must decrease the current day count.",
                    )
                ]
            request = TripRequest(
                destination=current_plan.destination,
                start_date=current_plan.start_date,
                day_count=target,
            )
        elif action is IntentAction.REVISE_TRIP and current_plan is not None:
            request = TripRequest(
                destination=current_plan.destination,
                start_date=getattr(intent, "start_date", None)
                or (request.start_date if request is not None else None)
                or current_plan.start_date,
                day_count=getattr(intent, "day_count", None)
                or (request.day_count if request is not None else None)
                or current_plan.day_count,
                route_stops=current_plan.route_stops,
            )
        elif current_plan is not None and (
            request is None
            or (current_plan.route_stops and action is not IntentAction.CREATE_TRIP)
        ):
            request = TripRequest(
                destination=current_plan.destination,
                start_date=current_plan.start_date,
                day_count=current_plan.day_count,
                route_stops=current_plan.route_stops,
            )
        requested_day = getattr(intent, "day_index", None)
        if (
            getattr(intent, "action", None) is IntentAction.CHANGE_DAY
            and request is not None
            and isinstance(requested_day, int)
            and requested_day > request.day_count
        ):
            return request, [
                ValidationIssue(
                    code="requested_day_out_of_range",
                    message="The requested day is outside the selected trip days.",
                )
            ]
        return request, validate_trip_request(request)

    def planner_prepare(self, state: PlannerState) -> dict:
        step = _step(state)
        decision = state["decision"]
        request = state.get("request")
        if request is None:
            return {
                "graph_steps": step,
                "validation_issues": [
                    ValidationIssue(
                        code="trip_request_required",
                        message="A valid trip request is required before planning.",
                    )
                ],
            }
        return {
            "graph_steps": step,
            "search_request": self.planner.tool_request(decision.intent, request),
        }

    def search_tools(self, state: PlannerState) -> dict:
        """The sole provider boundary for bounded Planner and Chat searches."""

        step = _step(state)
        request = state.get("search_request")
        if request is None:
            return {"graph_steps": step}
        if (
            request.owner not in {"planner", "chat"}
            or not request.query.strip()
            or not 1 <= request.max_results <= 8
        ):
            return {
                "graph_steps": step,
                "search_request": None,
                "validation_issues": [
                    ValidationIssue(
                        code="invalid_search_request",
                        message="The bounded search request was invalid.",
                    )
                ],
            }
        calls = state.get("search_calls", 0)
        if calls >= self.config.search_call_limit:
            return {
                "graph_steps": step,
                "search_request": None,
                "validation_issues": [
                    ValidationIssue(
                        code="search_call_limit",
                        message="The bounded search-call limit was reached.",
                    )
                ],
            }
        calls += 1
        self.trace_sink.record_event(
            "tool.search.start",
            {
                "owner": request.owner,
                "max_results": request.max_results,
                "search_call": calls,
            },
            thread_id=state["thread_id"],
        )
        try:
            sources = _as_sources(
                request,
                self.search.search_places(
                    request.query,
                    max_results=request.max_results,
                    thread_id=state["thread_id"],
                ),
            )
            self.trace_sink.record_event(
                "tool.search.success",
                {
                    "owner": request.owner,
                    "result_count": len(sources),
                    "search_call": calls,
                },
                thread_id=state["thread_id"],
            )
            update: dict[str, object] = {
                "graph_steps": step,
                "search_calls": calls,
                "search_request": None,
                "last_search_owner": request.owner,
            }
            update[f"{request.owner}_search_sources"] = sources
            return update
        except Exception as error:  # noqa: BLE001
            self.trace_sink.record_event(
                "tool.search.failure",
                {"owner": request.owner, "search_call": calls},
                thread_id=state["thread_id"],
            )
            update = {
                "graph_steps": step,
                "search_calls": calls,
                "search_request": None,
                "last_search_owner": request.owner,
            }
            if request.owner == "planner":
                update["validation_issues"] = [
                    ValidationIssue(
                        code="search_provider_failure",
                        message=f"Planner research failed safely: {sanitize_error(error)}",
                    )
                ]
            else:
                update["chat_search_failed"] = True
            return update

    def planner_delegate(self, state: PlannerState) -> dict:
        step = _step(state)
        try:
            candidate = self.planner.propose(
                intent=state["decision"].intent,
                request=state["request"],
                current_plan=state.get("current_plan"),
                metadata=_metadata(state, self.planner.role),
                session_summary=state.get("session_summary", ""),
                retained_sources=state.get("planner_search_sources"),
                language=state.get("language", "vi"),
            )
            self.trace_sink.record_event(
                "planner.propose",
                {"intent": state["decision"].intent.action.value, "repair": False},
                thread_id=state["thread_id"],
            )
            return {
                "candidate": candidate,
                "validation_issues": [],
                "graph_steps": step,
            }
        except Exception as error:  # noqa: BLE001
            return {
                "graph_steps": step,
                "validation_issues": [
                    ValidationIssue(
                        code="planner_model_failure",
                        message=f"Planner failed safely: {sanitize_error(error)}",
                    )
                ],
                "response_hint": "Lịch trình trước đó đã được giữ nguyên.",
            }

    def validate_candidate(self, state: PlannerState) -> dict:
        """Validate once, then perform at most one repair through Planner in-node."""

        step = _step(state)
        decision = state.get("decision")
        intent = decision.intent if decision else None
        request = state.get("request")
        current_plan = state.get("current_plan")
        candidate = prune_route_sources(state.get("candidate"), request, current_plan)
        issues = validate_candidate(
            candidate, request, intent=intent, current_plan=current_plan
        )
        repair_attempts = state.get("repair_attempts", 0)
        search_calls = state.get("search_calls", 0)
        if (
            issues
            and repair_attempts < self.config.repair_attempt_limit
            and candidate is not None
        ):
            repair_attempts += 1
            sources = _candidate_sources(state)
            request = state["request"]
            intent = state["decision"].intent
            if (
                request is not None
                and intent.action is IntentAction.CREATE_TRIP
                and any(issue.code == "itinerary_day_missing" for issue in issues)
                and search_calls < self.config.search_call_limit
                and step + 2 <= self.config.graph_step_limit
            ):
                missing = supplemental_route_locations(request, issues, sources)
                if missing:
                    research = self.search_tools(
                        {
                            **state,
                            "graph_steps": step,
                            "search_request": TavilyToolRequest(
                                owner="planner",
                                query="Official visitor guides and named sightseeing attractions for: "
                                + "; ".join(missing),
                                max_results=8,
                            ),
                        }
                    )
                    step = research["graph_steps"]
                    search_calls = research.get("search_calls", search_calls)
                    sources.extend(research.get("planner_search_sources", []))
            try:
                if request is not None and all(
                    issue.code == "route_source_mismatch" and issue.entry_id
                    for issue in issues
                ):
                    if (
                        intent.action is IntentAction.CREATE_TRIP
                        and search_calls < self.config.search_call_limit
                        and step + 2 <= self.config.graph_step_limit
                        and (
                            query := supplemental_route_source_query(candidate, issues)
                        )
                    ):
                        research = self.search_tools(
                            {
                                **state,
                                "graph_steps": step,
                                "search_request": TavilyToolRequest(
                                    owner="planner", query=query, max_results=8
                                ),
                            }
                        )
                        step = research["graph_steps"]
                        search_calls = research.get("search_calls", search_calls)
                        returned = {
                            str(source.url).rstrip("/"): source for source in sources
                        }
                        for source in research.get("planner_search_sources", []):
                            # Keep original provenance for previously returned URLs.
                            returned.setdefault(str(source.url).rstrip("/"), source)
                        candidate = candidate.model_copy(
                            update={
                                "returned_sources": list(returned.values()),
                                "returned_source_urls": set(returned),
                            }
                        )
                    candidate = self.planner.repair_route_sources(
                        candidate,
                        request,
                        intent=intent,
                        issues=issues,
                        metadata=_metadata(state, self.planner.role),
                        language=state.get("language", "vi"),
                    )
                else:
                    candidate = self.planner.propose(
                        intent=intent,
                        request=request,
                        current_plan=current_plan,
                        metadata=_metadata(state, self.planner.role),
                        session_summary=state.get("session_summary", ""),
                        repair_issues=issues,
                        retained_sources=sources,
                        language=state.get("language", "vi"),
                    )
                candidate = prune_route_sources(candidate, request, current_plan)
                issues = validate_candidate(
                    candidate, request, intent=intent, current_plan=current_plan
                )
            except Exception as error:  # noqa: BLE001
                issues = [
                    ValidationIssue(
                        code="planner_model_failure",
                        message=f"Planner repair failed safely: {sanitize_error(error)}",
                    )
                ]
        self.trace_sink.record_event(
            "validation.candidate",
            {
                "issue_codes": [issue.code for issue in issues],
                "repair_attempts": repair_attempts,
            },
            thread_id=state["thread_id"],
        )
        return {
            "candidate": candidate,
            "validation_issues": issues,
            "repair_attempts": repair_attempts,
            "search_calls": search_calls,
            "graph_steps": step,
        }

    def chat_respond(self, state: PlannerState) -> dict:
        """Decide, optionally route through the tool, then finalize on re-entry."""

        step = _step(state)
        decision = state.get("decision")
        issues = list(state.get("validation_issues", []))
        candidate = state.get("candidate")
        mutates = bool(decision and decision.intent.mutates_plan)
        committed = bool(mutates and not issues and candidate and candidate.plan)
        current_plan = (
            candidate.plan if committed and candidate else state.get("current_plan")
        )
        chat_decision = state.get("chat_decision")
        planner_failed = any(issue.code == "planner_model_failure" for issue in issues)
        if any(issue.code == "model_authentication_failure" for issue in issues):
            chat_decision = ChatSearchDecision(
                should_search=False,
                message=localized(
                    "model_authentication_failure", state.get("language", "vi")
                ),
            )
        incomplete_trip = any(issue.code == "itinerary_day_missing" for issue in issues)
        unverified_stops = bool(issues) and all(
            issue.code == "route_source_mismatch" for issue in issues
        )
        if chat_decision is None and not (
            planner_failed or incomplete_trip or unverified_stops
        ):
            try:
                chat_decision = self.chat.decide_search(
                    message=state["message"],
                    intent=decision.intent if decision else None,
                    candidate=candidate if committed else None,
                    committed=committed,
                    current_plan=current_plan,
                    issues=issues,
                    response_hint=state.get("response_hint", ""),
                    session_summary=state.get("session_summary", ""),
                    metadata=_metadata(state, self.chat.role),
                    language=state.get("language", "vi"),
                )
                request = self.chat.tool_request(chat_decision)
                if (
                    request is not None
                    and state.get("search_calls", 0) < self.config.search_call_limit
                    and step + 2 <= self.config.graph_step_limit
                ):
                    return {
                        "chat_decision": chat_decision,
                        "search_request": request,
                        "graph_steps": step,
                    }
                if request is not None:
                    chat_decision = chat_decision.model_copy(
                        update={"should_search": False, "query": ""}
                    )
            except Exception:  # noqa: BLE001 - stable user-safe fallback
                chat_decision = None
        if incomplete_trip:
            message = localized(
                "incomplete_trip_preserved" if current_plan else "incomplete_new_trip",
                state.get("language", "vi"),
            )
            sources: list[SourceReference] = []
        elif unverified_stops:
            message = localized("unverified_route_stops", state.get("language", "vi"))
            sources = []
        elif chat_decision is None:
            failure_key = (
                "planner_model_failure" if planner_failed else "background_failure"
            )
            message = localized(failure_key, state.get("language", "vi"))
            sources = []
        else:
            try:
                response_message = self.chat.respond(
                    decision=chat_decision,
                    message=state["message"],
                    intent=decision.intent if decision else None,
                    candidate=candidate if committed else None,
                    committed=committed,
                    current_plan=current_plan,
                    issues=issues,
                    response_hint=state.get("response_hint", ""),
                    session_summary=state.get("session_summary", ""),
                    sources=state.get("chat_search_sources", []),
                    search_failed=state.get("chat_search_failed", False),
                    metadata=_metadata(state, self.chat.role),
                    language=state.get("language", "vi"),
                )
                message = response_message.message
                sources = list(state.get("chat_search_sources", []))
            except Exception:  # noqa: BLE001 - stable user-safe fallback
                message, sources = (
                    localized("background_failure", state.get("language", "vi")),
                    [],
                )
        status = (
            ResponseStatus.COMMITTED
            if committed
            else (
                ResponseStatus.PROVIDER_ERROR
                if any("failure" in issue.code for issue in issues)
                else ResponseStatus.REJECTED if issues else ResponseStatus.UNCHANGED
            )
        )
        response = AgentResponse(
            status=status,
            message=message,
            current_plan=current_plan,
            committed=committed,
            intent=decision.intent if decision else None,
            validation_issues=issues,
            graph_steps=step,
            search_calls=state.get("search_calls", 0),
            repair_attempts=state.get("repair_attempts", 0),
            source_references=sources,
            metadata={
                "thread_id": state["thread_id"],
                "turn_id": state["turn_id"],
                "session_summary": state.get("session_summary", "")[:1200],
                "coordinator_model": self.coordinator.model_name,
                "planner_model": self.planner.model_name,
                "chat_role": self.chat.role,
                "chat_model": self.chat.model_name,
            },
        )
        self.trace_sink.record_event(
            "chat.respond",
            {"status": status.value, "committed": committed},
            thread_id=state["thread_id"],
        )
        return {
            "current_plan": current_plan,
            "committed": committed,
            "graph_steps": step,
            "response": response,
        }
