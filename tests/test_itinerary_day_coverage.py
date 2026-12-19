"""Regression coverage for complete multi-day itinerary creation."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from datetime import date, time
from typing import TypeVar

import pytest
from pydantic import BaseModel

from grounded_travel_planner.agents import ChatAgent, CoordinatorAgent, PlannerAgent
from grounded_travel_planner.config import RuntimeConfig
from grounded_travel_planner.contracts import (
    ChatResponse,
    ChatSearchDecision,
    CoordinatorDecision,
    IntentAction,
    PlaceRecommendation,
    PlanChangeIntent,
    PlannerProposal,
    ResponseStatus,
    ScheduleEntry,
    SearchResult,
    SightseeingPlan,
    SourceReference,
    TripRequest,
)
from grounded_travel_planner.service import TravelPlannerService

T = TypeVar("T", bound=BaseModel)


class ScriptedModel:
    def __init__(self, handler: Callable[[str, type[BaseModel]], BaseModel]) -> None:
        self.handler = handler
        self.model_name = "test-model"
        self.prompts: list[str] = []

    def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        *,
        metadata: Mapping[str, str] | None = None,
    ) -> T:
        del metadata
        self.prompts.append(prompt)
        return schema.model_validate(self.handler(prompt, schema))


class FakeSearch:
    def __init__(self, result: SearchResult | list[SearchResult]) -> None:
        self.results = result if isinstance(result, list) else [result]

    def search_places(
        self, query: str, *, max_results: int, thread_id: str
    ) -> list[SearchResult]:
        del query, max_results, thread_id
        return self.results


def _source() -> SourceReference:
    return SourceReference(
        source_id="source_1",
        title="Hue visitor guide",
        url="https://travel.example/hue/guide",
        snippet="Visitor information for Hue sightseeing.",
        retrieval_query="Hue sightseeing",
    )


def _search_result() -> SearchResult:
    source = _source()
    return SearchResult(
        source_id=source.source_id,
        title=source.title,
        url=source.url,
        snippet=source.snippet,
    )


def _plan(
    days: list[int], *, plan_id: str = "candidate", day_count: int = 7
) -> SightseeingPlan:
    source = _source()
    entries = [
        ScheduleEntry(
            id=f"entry_{day_index}",
            day_index=day_index,
            start_time=time(9, 0),
            end_time=time(10, 0),
            place=PlaceRecommendation(
                place_id=f"place_{day_index}",
                name=f"Hue stop {day_index}",
                description="Grounded sightseeing stop.",
                source_references=[source],
            ),
        )
        for day_index in days
    ]
    return SightseeingPlan(
        plan_id=plan_id,
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=day_count,
        entries=entries,
        summary=f"{day_count}-day Hue itinerary.",
    )


def _service(candidate: SightseeingPlan) -> tuple[TravelPlannerService, ScriptedModel]:
    def coordinate(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is CoordinatorDecision
        return CoordinatorDecision(
            intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
            requires_planner=True,
        )

    def propose(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is PlannerProposal
        return PlannerProposal(plan=candidate, summary=candidate.summary)

    def answer(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is ChatSearchDecision:
            return ChatSearchDecision(
                should_search=False,
                message="Đã xử lý yêu cầu.",
            )
        assert schema is ChatResponse
        return ChatResponse(message="Đã xử lý yêu cầu.")

    planner = ScriptedModel(propose)
    return (
        TravelPlannerService(
            CoordinatorAgent(ScriptedModel(coordinate)),
            PlannerAgent(planner),
            ChatAgent(ScriptedModel(answer)),
            search=FakeSearch(_search_result()),
        ),
        planner,
    )


def _request() -> TripRequest:
    return TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=7)


def _narrative_route_plan(days: list[int]) -> SightseeingPlan:
    destination = "Hà Nội → Ninh Bình → Huế → Đà Nẵng → Hội An"
    route = [
        ("Hà Nội", "Văn Miếu"),
        ("Hà Nội", "Hồ Hoàn Kiếm"),
        ("Ninh Bình", "Tràng An"),
        ("Ninh Bình", "Tam Cốc"),
        ("Huế", "Đại Nội Huế"),
        ("Đà Nẵng", "Ngũ Hành Sơn"),
        ("Hội An", "Chùa Cầu"),
    ]
    source_by_day = {
        day: SourceReference(
            source_id=f"route-source-{day}",
            title=f"{place} in {city} visitor guide",
            url=f"https://travel.example/{day}",
            snippet=f"{place} is a sightseeing attraction in {city}.",
            retrieval_query=f"{place} {city} sightseeing",
        )
        for day, (city, place) in enumerate(route, start=1)
    }
    return SightseeingPlan(
        plan_id="narrative-route",
        destination=destination,
        start_date=date(2026, 11, 1),
        day_count=7,
        entries=[
            ScheduleEntry(
                id=f"route-entry-{day}",
                day_index=day,
                start_time=time(9, 0),
                end_time=time(10, 0),
                city=route[day - 1][0],
                place=PlaceRecommendation(
                    place_id=f"route-place-{day}",
                    name=route[day - 1][1],
                    description="A source-supported attraction.",
                    source_references=[source_by_day[day]],
                ),
            )
            for day in days
        ],
        summary="A source-supported route itinerary.",
    )


def _narrative_route_service(
    proposals: list[SightseeingPlan], *, search_results: list[SearchResult]
) -> tuple[TravelPlannerService, ScriptedModel]:
    def coordinate(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        assert schema is CoordinatorDecision
        return CoordinatorDecision(
            intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
            requires_planner=True,
            session_summary=(
                "Requested day-place mapping: day 1 Văn Miếu (Hà Nội); day 2 Hồ Hoàn Kiếm "
                "(Hà Nội); day 3 Tràng An and day 4 Tam Cốc (Ninh Bình); day 5 Đại Nội "
                "Huế; day 6 Ngũ Hành Sơn (Đà Nẵng); day 7 Chùa Cầu (Hội An)."
            ),
        )

    proposal_index = 0

    def propose(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        nonlocal proposal_index
        assert schema is PlannerProposal
        plan = proposals[min(proposal_index, len(proposals) - 1)]
        proposal_index += 1
        return PlannerProposal(plan=plan, summary=plan.summary)

    def answer(_prompt: str, schema: type[BaseModel]) -> BaseModel:
        if schema is ChatSearchDecision:
            return ChatSearchDecision(should_search=False, message="Đã xử lý yêu cầu.")
        assert schema is ChatResponse
        return ChatResponse(message="Đã xử lý yêu cầu.")

    planner = ScriptedModel(propose)
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(coordinate)),
        PlannerAgent(planner),
        ChatAgent(ScriptedModel(answer)),
        search=FakeSearch(search_results),
    )
    return service, planner


def _narrative_route_sources() -> list[SearchResult]:
    route_plan = _narrative_route_plan(list(range(1, 8)))
    return [
        SearchResult(
            source_id=source.source_id,
            title=source.title,
            url=source.url,
            snippet=source.snippet,
        )
        for entry in route_plan.entries
        for source in entry.place.source_references
    ]


def test_create_trip_rejects_missing_middle_days_and_keeps_previous_plan() -> None:
    service, planner = _service(_plan([1, 4, 5, 6, 7]))
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="previous").model_copy(
        update={"destination": "Hanoi"}
    )

    response = service.handle_turn(
        thread_id="day-coverage-reject",
        message="Tạo lịch Huế 7 ngày",
        current_plan=previous,
        request=_request(),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan == previous
    assert response.repair_attempts == 1
    assert {issue.code for issue in response.validation_issues} == {
        "itinerary_day_missing"
    }
    assert [issue.message for issue in response.validation_issues] == [
        "Day 2 has no grounded itinerary stop.",
        "Day 3 has no grounded itinerary stop.",
    ]
    assert "include at least one grounded stop on every trip day" in planner.prompts[0]
    assert "itinerary_day_missing" in planner.prompts[1]


def test_create_trip_rejects_candidate_with_no_structured_stops() -> None:
    service, planner = _service(_plan([]))

    response = service.handle_turn(
        thread_id="empty-itinerary-reject",
        message="Tạo lịch Huế 7 ngày",
        request=_request(),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan is None
    assert response.repair_attempts == 1
    assert {issue.code for issue in response.validation_issues} == {
        "itinerary_day_missing"
    }
    assert [issue.message for issue in response.validation_issues] == [
        f"Day {day_index} has no grounded itinerary stop." for day_index in range(1, 8)
    ]
    assert "itinerary_day_missing" in planner.prompts[1]


def test_narrative_mentions_do_not_replace_missing_structured_day_stops() -> None:
    route = _narrative_route_plan(list(range(1, 8)))
    message = (
        "Ngày 1 tham quan Văn Miếu, ngày 2 Hồ Hoàn Kiếm, ngày 3 Tràng An, "
        "ngày 4 Tam Cốc, ngày 5 Đại Nội Huế, ngày 6 Ngũ Hành Sơn, "
        "ngày 7 Chùa Cầu."
    )
    service, planner = _narrative_route_service(
        [_narrative_route_plan([]), _narrative_route_plan([])],
        search_results=_narrative_route_sources(),
    )

    response = service.handle_turn(
        thread_id="narrative-without-structured-stops",
        message=message,
        request=TripRequest(
            destination=route.destination,
            start_date=date(2026, 11, 1),
            day_count=7,
        ),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan is None
    assert [
        issue.message
        for issue in response.validation_issues
        if issue.code == "itinerary_day_missing"
    ] == [f"Day {day} has no grounded itinerary stop." for day in range(1, 8)]
    assert response.repair_attempts == 1
    repair_prompt = planner.prompts[1]
    assert "Coordinator handoff summary:" in repair_prompt
    assert "day 3 Tràng An and day 4 Tam Cốc (Ninh Bình)" in repair_prompt
    assert '"day_index":1,"requested_route_location":"Hà Nội"' in repair_prompt
    assert '"day_index":7,"requested_route_location":"Hội An"' in repair_prompt


def test_missing_route_days_repair_from_returned_sources_only() -> None:
    route = _narrative_route_plan(list(range(1, 8)))
    message = (
        "Ngày 1 Văn Miếu, ngày 2 Hồ Hoàn Kiếm, ngày 3 Tràng An, ngày 4 Tam Cốc, "
        "ngày 5 Đại Nội Huế, ngày 6 Ngũ Hành Sơn, ngày 7 Chùa Cầu."
    )
    service, planner = _narrative_route_service(
        [_narrative_route_plan([1, 2]), route],
        search_results=_narrative_route_sources(),
    )

    response = service.handle_turn(
        thread_id="targeted-route-day-repair",
        message=message,
        request=TripRequest(
            destination=route.destination,
            start_date=date(2026, 11, 1),
            day_count=7,
        ),
    )

    assert response.status is ResponseStatus.COMMITTED, response.validation_issues
    assert response.repair_attempts == 1
    assert response.current_plan is not None
    assert {entry.day_index for entry in response.current_plan.entries} == set(
        range(1, 8)
    )
    expected_targets = [
        {"day_index": day, "requested_route_location": city}
        for day, city in [
            (3, "Ninh Bình"),
            (4, "Ninh Bình"),
            (5, "Huế"),
            (6, "Đà Nẵng"),
            (7, "Hội An"),
        ]
    ]
    prompt = planner.prompts[1]
    targets = prompt.split("Missing-day repair targets", 1)[1].split("\n", 1)[0]
    assert json.loads(targets.split(": ", 1)[1]) == expected_targets
    returned_urls = {str(result.url) for result in _narrative_route_sources()}
    for entry in response.current_plan.entries:
        assert entry.place.source_references
        assert all(
            str(source.url) in returned_urls for source in entry.place.source_references
        )


def test_missing_days_stay_rejected_when_search_returns_no_sources() -> None:
    route = _narrative_route_plan(list(range(1, 8)))
    service, _planner = _narrative_route_service(
        [_narrative_route_plan([]), _narrative_route_plan([])], search_results=[]
    )

    response = service.handle_turn(
        thread_id="route-repair-without-sources",
        message="Tạo lịch bảy ngày theo tuyến, có điểm tham quan mỗi ngày.",
        request=TripRequest(
            destination=route.destination,
            start_date=date(2026, 11, 1),
            day_count=7,
        ),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan is None
    assert response.repair_attempts == 1
    assert [
        issue.message
        for issue in response.validation_issues
        if issue.code == "itinerary_day_missing"
    ] == [f"Day {day} has no grounded itinerary stop." for day in range(1, 8)]


def test_create_trip_commits_when_every_day_has_a_grounded_stop() -> None:
    candidate = _plan([1, 2, 3, 4, 5, 6, 7])
    service, _planner = _service(candidate)

    response = service.handle_turn(
        thread_id="day-coverage-commit",
        message="Tạo lịch Huế 7 ngày",
        request=_request(),
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.current_plan is not None
    assert {entry.day_index for entry in response.current_plan.entries} == set(
        range(1, 8)
    )


def test_same_destination_date_revision_keeps_identity_stops_and_sources() -> None:
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="existing")
    service, planner = _service(_plan([]))
    request = TripRequest(
        destination="  hue  ", start_date=date(2026, 11, 2), day_count=7
    )

    response = service.handle_turn(
        thread_id="date-revision",
        message="Đổi ngày bắt đầu",
        current_plan=previous,
        request=request,
    )

    assert response.status is ResponseStatus.COMMITTED, response.validation_issues
    revised = response.current_plan
    assert revised is not None
    assert (revised.plan_id, revised.revision, revised.start_date) == (
        previous.plan_id,
        previous.revision + 1,
        request.start_date,
    )
    assert revised.entries == previous.entries
    assert planner.prompts == []


def test_same_destination_shorter_revision_keeps_retained_stops() -> None:
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="existing")
    service, planner = _service(_plan([]))

    response = service.handle_turn(
        thread_id="shorter-revision",
        message="Rút còn 5 ngày",
        current_plan=previous,
        request=TripRequest(
            destination="Hue", start_date=previous.start_date, day_count=5
        ),
    )

    assert response.status is ResponseStatus.COMMITTED
    revised = response.current_plan
    assert revised is not None
    assert (revised.plan_id, revised.revision, revised.day_count) == (
        previous.plan_id,
        previous.revision + 1,
        5,
    )
    assert revised.entries == previous.entries[:5]
    assert planner.prompts == []


def test_same_destination_extension_requires_grounded_new_day_and_keeps_previous_on_failure() -> (
    None
):
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="existing")
    service, planner = _service(_plan([1, 2, 3, 4, 5, 6, 7], day_count=8))
    request = TripRequest(
        destination="Hue", start_date=previous.start_date, day_count=8
    )

    response = service.handle_turn(
        thread_id="extension-reject",
        message="Thêm ngày thứ tám",
        current_plan=previous,
        request=request,
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan == previous
    assert response.repair_attempts == 1
    assert any(
        issue.code == "requested_change_not_applied"
        for issue in response.validation_issues
    )
    assert len(planner.prompts) == 2


def test_same_destination_extension_commits_new_grounded_day_as_revision() -> None:
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="existing")
    service, _planner = _service(_plan([1, 2, 3, 4, 5, 6, 7, 8], day_count=8))

    response = service.handle_turn(
        thread_id="extension-commit",
        message="Thêm ngày thứ tám",
        current_plan=previous,
        request=TripRequest(
            destination="Hue", start_date=previous.start_date, day_count=8
        ),
    )

    assert response.status is ResponseStatus.COMMITTED, response.validation_issues
    revised = response.current_plan
    assert revised is not None
    assert (revised.plan_id, revised.revision, revised.day_count) == (
        previous.plan_id,
        previous.revision + 1,
        8,
    )
    assert revised.entries[:7] == previous.entries
    assert revised.entries[7].place.source_references == [_source()]


def test_changed_destination_creates_new_trip_identity() -> None:
    previous = _plan([1, 2, 3, 4, 5, 6, 7], plan_id="old-trip").model_copy(
        update={"destination": "Hanoi", "revision": 4}
    )
    service, _planner = _service(_plan([1, 2, 3, 4, 5, 6, 7]))

    response = service.handle_turn(
        thread_id="changed-destination",
        message="Đổi sang Huế",
        current_plan=previous,
        request=_request(),
    )

    assert response.status is ResponseStatus.COMMITTED, response.validation_issues
    new_trip = response.current_plan
    assert new_trip is not None
    assert new_trip.destination == "Hue"
    assert new_trip.plan_id != previous.plan_id
    assert new_trip.revision == 1


def test_fourteen_day_trip_commits_with_one_grounded_stop_per_day() -> None:
    candidate = _plan(list(range(1, 15)), day_count=14)
    service, _planner = _service(candidate)

    response = service.handle_turn(
        thread_id="fourteen-day-create",
        message="Tạo lịch Huế 14 ngày",
        request=TripRequest(
            destination="Hue", start_date=date(2026, 11, 1), day_count=14
        ),
    )

    assert response.status is ResponseStatus.COMMITTED
    assert response.current_plan is not None
    assert {entry.day_index for entry in response.current_plan.entries} == set(
        range(1, 15)
    )


def test_fourteen_day_trip_rejects_missing_last_day() -> None:
    candidate = _plan(list(range(1, 14)), day_count=14)
    service, _planner = _service(candidate)

    response = service.handle_turn(
        thread_id="fourteen-day-missing",
        message="Tạo lịch Huế 14 ngày",
        request=TripRequest(
            destination="Hue", start_date=date(2026, 11, 1), day_count=14
        ),
    )

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan is None
    assert {issue.code for issue in response.validation_issues} == {
        "itinerary_day_missing"
    }
    assert response.validation_issues[0].message == (
        "Day 14 has no grounded itinerary stop."
    )


def test_incomplete_seven_day_trip_explains_failure_with_actual_day_numbers() -> None:
    from grounded_travel_planner.i18n import localized_issue_message

    service, _ = _service(_plan([1, 2]))
    response = service.handle_turn(
        thread_id="seven-day-explanation",
        message="Tạo lịch Huế 7 ngày",
        request=_request(),
    )
    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan is None
    assert "Chưa tạo được lịch trình đủ nguồn" in response.message
    assert not response.source_references
    assert not service.chat._model.prompts
    assert [
        localized_issue_message(issue.code, issue.message, "vi")
        for issue in response.validation_issues
    ] == [f"Ngày {day}: chưa có điểm tham quan có nguồn." for day in range(3, 8)]


@pytest.mark.parametrize("separator", [" → ", ", "])
@pytest.mark.parametrize("search_limit", [1, 2])
def test_seven_day_multi_city_repair_can_research_missing_cities_once(
    separator: str, search_limit: int
) -> None:
    cities = ["Hà Nội", "Ninh Bình", "Huế", "Đà Nẵng", "Hội An"]
    route = separator.join(cities)
    result_labels = ["Ha Noi", "Ninh Binh", "Hue", "Da Nang", "Hoi An"]
    assigned = [0, 0, 1, 1, 2, 3, 4]
    queries = []
    sources = [
        SearchResult(
            source_id=f"local_{i}",
            title=f"Museum {i} in {label}",
            url=f"https://travel.example/visitor/{i}",
            snippet=f"Visitor guide for Museum {i}, {label}.",
        )
        for i, label in enumerate(result_labels)
    ]

    class RouteSearch:
        def search_places(self, query, *, max_results, thread_id):
            queries.append(query)
            assert max_results <= 8
            return sources[:1] if len(queries) == 1 else sources[1:]

    def candidate(days):
        plan = _plan(days)
        entries = []
        for entry in plan.entries:
            index = assigned[entry.day_index - 1]
            source = sources[index]
            reference = SourceReference(
                **source.model_dump(), retrieval_query="fixture"
            )
            place = entry.place.model_copy(
                update={
                    "name": f"Museum {index}",
                    "source_references": [reference],
                }
            )
            entries.append(
                entry.model_copy(update={"city": cities[index], "place": place})
            )
        return plan.model_copy(update={"destination": route, "entries": entries})

    first, repaired = candidate([1, 2]), candidate(list(range(1, 8)))

    def propose(prompt, schema):
        assert schema is PlannerProposal
        if "itinerary_day_missing" not in prompt:
            return PlannerProposal(plan=first)
        if search_limit == 1:
            return PlannerProposal(plan=first)
        # Additional evidence must come from the search tool, not from candidate URLs.
        assert all(str(source.url) in prompt for source in sources)
        return PlannerProposal(plan=repaired)

    service, _ = _service(first)
    service = TravelPlannerService(
        service.coordinator,
        PlannerAgent(ScriptedModel(propose)),
        service.chat,
        search=RouteSearch(),
        config=RuntimeConfig(search_call_limit=search_limit),
    )
    response = service.handle_turn(
        thread_id="seven-day-search-repair",
        message="Tạo lịch 7 ngày",
        request=_request().model_copy(update={"destination": route}),
        current_plan=_plan([1, 2], plan_id="previous"),
    )
    if search_limit == 1:
        assert response.status is ResponseStatus.REJECTED
        assert response.current_plan is not None
        assert response.current_plan.plan_id == "previous"
        assert response.search_calls == len(queries) == 1
        return
    assert response.status is ResponseStatus.COMMITTED
    assert response.current_plan is not None
    assert response.repair_attempts == 1
    assert response.search_calls == len(queries) == 2
    assert "Hà Nội" not in queries[1]
    assert all(city in queries[1] for city in cities[1:])
    assert {entry.day_index for entry in response.current_plan.entries} == set(
        range(1, 8)
    )


def test_comma_route_researches_missing_days_even_when_a_generic_source_mentions_cities():
    cities = ["Hà Nội", "Ninh Bình", "Huế", "Đà Nẵng"]
    trip = ", ".join(cities)
    start = date(2026, 12, 16)
    route = _narrative_route_plan(list(range(1, 8)))
    places = [
        ("Hà Nội", "Văn Miếu"),
        ("Hà Nội", "Hồ Hoàn Kiếm"),
        ("Ninh Bình", "Tràng An"),
        ("Ninh Bình", "Tam Cốc"),
        ("Huế", "Đại Nội"),
        ("Huế", "Chùa Thiên Mụ"),
        ("Đà Nẵng", "Ngũ Hành Sơn"),
    ]
    entries = []
    results = []
    for entry, (city, name) in zip(route.entries, places):
        result = SearchResult(
            source_id=f"exact-{entry.day_index}",
            title=f"{name} — {city}",
            url=f"https://travel.example/guide/{entry.day_index}",
            snippet=f"Visitor guide for {name} in {city}.",
        )
        results.append(result)
        source = SourceReference(**result.model_dump(), retrieval_query=city)
        entries.append(
            entry.model_copy(
                update={
                    "city": city,
                    "place": entry.place.model_copy(
                        update={"name": name, "source_references": [source]}
                    ),
                }
            )
        )
    full = route.model_copy(
        update={"destination": trip, "start_date": start, "entries": entries}
    )
    partial = full.model_copy(update={"entries": entries[:4]})
    generic = SearchResult(
        source_id="generic",
        title="Vietnam itinerary overview",
        url="https://travel.example/overview",
        snippet="Tours may include Hà Nội, Ninh Bình, Huế and Đà Nẵng.",
    )
    calls = []

    class SkewedSearch:
        def search_places(self, query, *, max_results, thread_id):
            calls.append(query)
            if len(calls) == 1:
                return [*results[:4], generic]
            # The remaining search must target these cities before the planner retry.
            assert "Huế" in query and "Đà Nẵng" in query
            assert "Ninh Bình" not in query and "Hà Nội" not in query
            return results[4:]

    def coordinate(_prompt, schema):
        assert schema is CoordinatorDecision
        return CoordinatorDecision(
            intent=PlanChangeIntent(action=IntentAction.CREATE_TRIP),
            requires_planner=True,
            session_summary=f"Lập lịch 7 ngày tại {trip} từ 16/12/2026.",
        )

    service0, model = _narrative_route_service([partial, full], search_results=[])
    service = TravelPlannerService(
        CoordinatorAgent(ScriptedModel(coordinate)),
        service0.planner,
        service0.chat,
        search=SkewedSearch(),
    )
    out = service.handle_turn(
        thread_id="live-route-fixture",
        message=f"Lập lịch 7 ngày tại {trip} từ 16/12/2026.",
        request=TripRequest(destination=trip, start_date=start, day_count=7),
    )
    assert out.status is ResponseStatus.COMMITTED, out.validation_issues
    assert out.search_calls == len(calls) == 2
    assert out.repair_attempts == 1
    assert out.current_plan is not None and out.current_plan.start_date == start
    assert [e.city for e in out.current_plan.entries] == [city for city, _ in places]
    assert out.current_plan.destination == trip
    assert '"day_index":5,"requested_route_location":"Huế"' in model.prompts[1]
    assert '"day_index":7,"requested_route_location":"Đà Nẵng"' in model.prompts[1]


def test_route_parser_preserves_a_single_city_country_and_supports_explicit_two_stops():
    from grounded_travel_planner.policies.plan_commit import requested_route_parts

    assert requested_route_parts("Paris, France") == ["Paris, France"]
    assert requested_route_parts("Paris, France → Rome, Italy") == [
        "Paris, France",
        "Rome, Italy",
    ]
    assert requested_route_parts("Hà Nội; Huế") == ["Hà Nội", "Huế"]
    assert requested_route_parts("Paris, Rome, Madrid") == ["Paris", "Rome", "Madrid"]


@pytest.mark.parametrize(
    ("allocation", "status"),
    [([2, 1, 3, 1], ResponseStatus.COMMITTED), ([2, 2, 2, 1], ResponseStatus.REJECTED)],
)
def test_confirmed_route_overrides_even_split(allocation, status):
    cities = ["Hà Nội", "Ninh Bình", "Huế", "Đà Nẵng"]
    entries = []
    sources = []
    for city, count in zip(cities, allocation):
        for _ in range(count):
            day = len(entries) + 1
            name = f"Điểm {day} {city}"
            source = SourceReference(
                source_id=f"city-{day}",
                title=name,
                url=f"https://travel.example/confirmed/{day}",
                snippet=f"{name} is a sightseeing attraction in {city}.",
                retrieval_query=city,
            )
            original = _plan([day]).entries[0]
            entry = original.model_copy(
                update={
                    "city": city,
                    "place": original.place.model_copy(
                        update={
                            "name": name,
                            "source_references": [source],
                        }
                    ),
                }
            )
            entries.append(entry)
            sources.append(
                SearchResult(
                    source_id=source.source_id,
                    title=source.title,
                    url=source.url,
                    snippet=source.snippet,
                )
            )
    destination = " → ".join(cities)
    request = TripRequest(
        destination=destination,
        start_date=date(2026, 12, 16),
        day_count=7,
        route_stops=[
            {"location": city, "days": days} for city, days in zip(cities, [2, 1, 3, 1])
        ],
    )
    proposal = _plan(list(range(1, 8))).model_copy(
        update={
            "entries": entries,
            "destination": destination,
        }
    )
    service, planner = _narrative_route_service([proposal], search_results=sources)
    previous = _plan([1], plan_id="previous-plan")
    result = service.handle_turn(
        thread_id="confirmed-route",
        message="Create this route",
        request=request,
        current_plan=previous,
    )
    assert result.status == status
    assert "Confirmed city for each day" in planner.prompts[0]
    if status == ResponseStatus.COMMITTED:
        assert result.current_plan is not None
        assert result.current_plan.plan_id != previous.plan_id
        assert result.current_plan.route_stops == request.route_stops
        assert [entry.city for entry in result.current_plan.entries] == [
            "Hà Nội",
            "Hà Nội",
            "Ninh Bình",
            "Huế",
            "Huế",
            "Huế",
            "Đà Nẵng",
        ]
        revised = service.handle_turn(
            thread_id="confirmed-route",
            message="Change start date",
            request=TripRequest(
                destination=destination, start_date=date(2026, 12, 17), day_count=7
            ),
            current_plan=result.current_plan,
        )
        assert revised.committed and revised.current_plan is not None
        assert revised.current_plan.entries == result.current_plan.entries
        assert revised.current_plan.route_stops == request.route_stops
        assert revised.current_plan.start_date == date(2026, 12, 17)
    else:
        assert result.current_plan == previous
        assert any(
            issue.code == "confirmed_route_day_mismatch"
            for issue in result.validation_issues
        )
