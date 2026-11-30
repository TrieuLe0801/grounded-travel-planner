"""Deterministic, versioned acceptance cases for chat itinerary edits."""

from __future__ import annotations

import json
from collections.abc import Mapping
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel

from grounded_travel_planner.agents import ChatAgent, CoordinatorAgent, PlannerAgent
from grounded_travel_planner.config import RuntimeConfig
from grounded_travel_planner.contracts import (
    ChatResponse,
    ChatSearchDecision,
    CoordinatorDecision,
    PlannerPlacePatch,
    PlannerProposal,
    SearchResult,
    SightseeingPlan,
    TripRequest,
    visible_schedule_entries,
)
from grounded_travel_planner.service import TravelPlannerService

T = TypeVar("T", bound=BaseModel)
_EVAL_PATH = Path(__file__).parents[1] / "data" / "eval" / "chat-edit-v1.jsonl"


def _cases() -> list[dict[str, Any]]:
    return [json.loads(line) for line in _EVAL_PATH.read_text().splitlines() if line]


class _ScriptedModel:
    model_name = "coordinator-test-model"

    def __init__(self, case: dict[str, Any]) -> None:
        self.case = case
        self.calls: list[str] = []

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
    ) -> T:
        del prompt, metadata
        self.calls.append(schema.__name__)
        if schema is CoordinatorDecision:
            return schema.model_validate(
                {
                    "intent": self.case["intent"],
                    "requires_planner": self.case["intent"]["action"]
                    != "ordinary_chat",
                    "response_hint": "fixture",
                }
            )
        if schema is ChatResponse:
            return schema.model_validate({"message": "fixture explanation"})
        if schema is ChatSearchDecision:
            return schema.model_validate(
                {"should_search": False, "message": "fixture explanation"}
            )
        if schema is PlannerProposal:
            return schema.model_validate(
                {
                    "plan": self.case["candidate_plan"],
                    "summary": "fixture candidate",
                }
            )
        if schema is PlannerPlacePatch:
            current_ids = {
                entry["id"] for entry in self.case["current_plan"]["entries"]
            }
            changed = next(
                entry
                for entry in self.case["candidate_plan"]["entries"]
                if entry["id"] not in current_ids
                or next(
                    (
                        old["place"] != entry["place"]
                        for old in self.case["current_plan"]["entries"]
                        if old["id"] == entry["id"]
                    ),
                    False,
                )
            )
            return schema.model_validate(
                {
                    "place": changed["place"],
                    "day_index": changed["day_index"],
                    "start_time": changed["start_time"],
                    "end_time": changed["end_time"],
                    "summary": "fixture candidate",
                }
            )
        raise AssertionError(f"Unexpected schema: {schema}")


class _FixtureSearch:
    def __init__(self, case: dict[str, Any]) -> None:
        self.results = [
            SearchResult.model_validate(result) for result in case["search_results"]
        ]
        self.calls: list[tuple[str, int, str]] = []

    def search_places(
        self, query: str, *, max_results: int, thread_id: str
    ) -> list[SearchResult]:
        self.calls.append((query, max_results, thread_id))
        return self.results


def _service_for(case: dict[str, Any]) -> tuple[TravelPlannerService, _FixtureSearch]:
    coordinator_model = _ScriptedModel(case)
    planner_model = _ScriptedModel(case)
    search = _FixtureSearch(case)
    config = RuntimeConfig()
    return (
        TravelPlannerService(
            CoordinatorAgent(coordinator_model),
            PlannerAgent(planner_model),
            ChatAgent(planner_model),
            search=search,
            config=config,
        ),
        search,
    )


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["id"])
def test_chat_edit_evaluation_case(case: dict[str, Any]) -> None:
    """Exercise observable commit, preservation and citation invariants offline."""
    assert case["version"] == "chat-edit-v1"
    current = SightseeingPlan.model_validate(case["current_plan"])
    original = current.model_copy(deep=True)
    service, search = _service_for(case)

    response = service.handle_turn(
        thread_id=f"eval-{case['id']}",
        message=case["message"],
        current_plan=current,
        request=TripRequest(
            destination=current.destination,
            start_date=current.start_date,
            day_count=current.day_count,
        ),
    )

    expected = case["expected"]
    assert response.status.value == expected["status"]
    assert response.committed is expected["committed"]
    assert response.search_calls == expected["search_calls"]
    assert response.repair_attempts == expected["repair_attempts"]
    assert len(search.calls) == expected["search_calls"]
    assert current == original
    assert response.current_plan is not None
    if response.committed and case["intent"]["action"] in {
        "add_place",
        "replace_place",
    }:
        assert [entry.place.name for entry in response.current_plan.entries] == [
            entry["place"]["name"] for entry in case["candidate_plan"]["entries"]
        ]
        current_ids = [entry.id for entry in current.entries]
        actual_ids = [entry.id for entry in response.current_plan.entries]
        if case["intent"]["action"] == "add_place":
            assert len(actual_ids) == len(current_ids) + 1
            assert set(current_ids) < set(actual_ids)
        else:
            assert actual_ids == current_ids
    else:
        assert [entry.id for entry in response.current_plan.entries] == expected[
            "entry_ids"
        ]
    if "visible_entry_ids" in expected:
        assert [
            entry.id for entry in visible_schedule_entries(response.current_plan)
        ] == (expected["visible_entry_ids"])
    for field, value in expected.get("plan_values", {}).items():
        assert getattr(response.current_plan, field) == value

    if not response.committed:
        assert response.current_plan == original

    for entry_id, expected_values in expected.get("entry_values", {}).items():
        entry = next(
            entry for entry in response.current_plan.entries if entry.id == entry_id
        )
        for field, value in expected_values.items():
            assert getattr(entry, field) == value

    issue_codes = {issue.code for issue in response.validation_issues}
    assert set(expected.get("issue_codes", [])) <= issue_codes

    returned_urls = {str(result.url) for result in search.results}
    for assertion in expected.get("source_assertions", []):
        entry = next(
            entry
            for entry in response.current_plan.entries
            if entry.id == assertion["entry_id"]
            or (
                case["intent"]["action"] in {"add_place", "replace_place"}
                and assertion["url"]
                in {str(source.url) for source in entry.place.source_references}
            )
        )
        source_urls = {str(source.url) for source in entry.place.source_references}
        assert assertion["url"] in source_urls
        source = next(
            source
            for source in entry.place.source_references
            if str(source.url) == assertion["url"]
        )
        assert assertion["title_includes"].casefold() in source.title.casefold()
        if assertion.get("returned_by_search"):
            assert assertion["url"] in returned_urls
        if "opening_hours" in assertion:
            assert entry.place.opening_hours == assertion["opening_hours"]


def test_chat_start_date_revision_uses_intent_date() -> None:
    case = deepcopy(_cases()[0])
    case["intent"] = {
        "action": "revise_trip",
        "user_message": "Đổi ngày khởi hành sang 2026-11-03",
        "start_date": "2026-11-03",
    }
    current = SightseeingPlan.model_validate(case["current_plan"])
    service, search = _service_for(case)
    response = service.handle_turn(
        thread_id="chat-date-revision",
        message=case["intent"]["user_message"],
        current_plan=current,
    )
    assert response.committed
    assert response.current_plan is not None
    assert response.current_plan.start_date == date(2026, 11, 3)
    assert response.current_plan.entries == current.entries
    assert search.calls == []


def test_chat_replace_place_keeps_entry_id() -> None:
    case = deepcopy(
        next(case for case in _cases() if case["id"].startswith("replace-commits"))
    )
    case["candidate_plan"]["entries"][0]["id"] = "imperial-city"
    current = SightseeingPlan.model_validate(case["current_plan"])
    service, search = _service_for(case)
    response = service.handle_turn(
        thread_id="chat-replace-same-id",
        message=case["message"],
        current_plan=current,
    )
    assert response.committed
    assert response.current_plan is not None
    assert response.current_plan.entries[0].id == "imperial-city"
    assert response.current_plan.entries[0].place.name == "Thien Mu Pagoda"
    assert len(search.calls) == 1
