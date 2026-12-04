"""Offline regression coverage for background planning turns."""

from __future__ import annotations

from dataclasses import fields
from datetime import date, time
from threading import Event

import pytest

from grounded_travel_planner.contracts import (
    AgentResponse,
    ConversationTurn,
    PlaceRecommendation,
    ResponseStatus,
    ScheduleEntry,
    SightseeingPlan,
    SourceReference,
    TripRequest,
)
from grounded_travel_planner.ui.turn_runner import TurnCapacityExceeded, TurnRunner


def _plan() -> SightseeingPlan:
    source = SourceReference(
        source_id="turn-runner-source",
        title="Imperial City information",
        url="https://travel.example/imperial-city",
        retrieval_query="Imperial City Hue",
    )
    place = PlaceRecommendation(
        place_id="turn-runner-place",
        name="Imperial City",
        description="Nguồn tham khảo ngoại tuyến.",
        source_references=[source],
    )
    return SightseeingPlan(
        plan_id="turn-runner-plan",
        destination="Hue",
        start_date=date(2026, 11, 1),
        day_count=1,
        entries=[
            ScheduleEntry(
                id="turn-runner-entry",
                day_index=1,
                start_time=time(9),
                end_time=time(10, 30),
                place=place,
            )
        ],
    )


class _GatedService:
    def __init__(self) -> None:
        self.entered = Event()
        self.release = Event()
        self.calls: list[dict[str, object]] = []

    def handle_turn(self, **kwargs: object) -> AgentResponse:
        self.calls.append(kwargs)
        callback = kwargs.get("progress_callback")
        if callable(callback):
            callback("coordinator_route")
            callback("planner_prepare")
        self.entered.set()
        assert self.release.wait(timeout=2)
        return AgentResponse(
            status=ResponseStatus.COMMITTED,
            message="Đã hoàn tất yêu cầu nền.",
            current_plan=kwargs["current_plan"],  # type: ignore[arg-type]
            committed=True,
        )


class _FailingService:
    def handle_turn(self, **kwargs: object) -> AgentResponse:
        raise RuntimeError("offline failure")


class _OverlongPlanService:
    def handle_turn(self, **kwargs: object) -> AgentResponse:
        candidate = _plan()
        candidate.day_count = 4
        return AgentResponse(
            status=ResponseStatus.COMMITTED,
            message="Offline candidate.",
            current_plan=candidate,
            committed=True,
        )


def test_turn_runner_captures_copies_and_completes_after_foreground_rerun() -> None:
    service = _GatedService()
    runner = TurnRunner(max_workers=1)
    plan = _plan()
    request = TripRequest(destination="Hue", start_date=date(2026, 11, 1), day_count=1)
    history = [
        ConversationTurn(role="user", content=f"turn-{index}-" + ("x" * 2500))
        for index in range(13)
    ]

    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-original",
        message="Tạo lịch trình",
        current_plan=plan,
        request=request,
        session_summary="summary-" + ("s" * 1300),
        conversation_history=history,
    )

    assert service.entered.wait(timeout=1)
    # Page navigation only reads session state while the worker runs.
    foreground_snapshot = {"thread": pending.thread_id, "message": pending.message}
    assert foreground_snapshot == {
        "thread": "thread-original",
        "message": "Tạo lịch trình",
    }
    assert TurnRunner.collect(pending) is None

    plan.destination = "Đà Nẵng"
    plan.entries[0].place.name = "Địa điểm đã bị sửa ngoài luồng"
    request.destination = "Đà Nẵng"
    history[-1].content = "mutated after submission"
    service.release.set()

    response = pending.future.result(timeout=2)
    captured = service.calls[0]
    captured_plan = captured["current_plan"]
    captured_request = captured["request"]
    captured_history = captured["conversation_history"]
    assert pending.thread_id == "thread-original"
    assert pending.message == "Tạo lịch trình"
    assert pending.current_plan is not plan
    assert pending.request is not request
    assert isinstance(captured_plan, SightseeingPlan)
    assert isinstance(captured_request, TripRequest)
    assert captured_plan.destination == "Hue"
    assert captured_plan.entries[0].place.name == "Imperial City"
    assert captured_request.destination == "Hue"
    assert captured["session_summary"] == "summary-" + ("s" * 1192)
    assert isinstance(captured_history, list)
    assert len(captured_history) == 12
    assert captured_history[-1].content == "turn-12-" + ("x" * 1992)
    assert {field.name for field in fields(pending)}.isdisjoint(
        {"session_summary", "conversation_history"}
    )
    assert response.status is ResponseStatus.COMMITTED
    assert TurnRunner.collect(pending) == response


def test_turn_runner_exception_returns_vietnamese_provider_error_and_prior_plan() -> (
    None
):
    runner = TurnRunner(max_workers=1)
    prior_plan = _plan()
    pending = runner.submit(
        _FailingService(),  # type: ignore[arg-type]
        thread_id="thread-failure",
        message="Hãy thay đổi lịch",
        current_plan=prior_plan,
    )

    response = pending.future.result(timeout=2)

    assert response.status is ResponseStatus.PROVIDER_ERROR
    assert response.message == (
        "Chưa thể hoàn tất yêu cầu; lịch trình trước đó vẫn được giữ nguyên."
    )
    assert response.current_plan == prior_plan
    assert response.current_plan is not prior_plan
    assert response.validation_issues[0].code == "background_turn_failure"


def test_guest_turn_runner_rejects_candidate_over_guest_day_limit() -> None:
    runner = TurnRunner(max_workers=1)
    prior_plan = _plan()
    pending = runner.submit(
        _OverlongPlanService(),  # type: ignore[arg-type]
        thread_id="guest-preview",
        message="Extend itinerary",
        current_plan=prior_plan,
        max_days=3,
    )

    response = pending.future.result(timeout=2)

    assert response.status is ResponseStatus.REJECTED
    assert response.current_plan == prior_plan
    assert response.validation_issues[0].code == "guest_preview_day_limit"


def test_new_trip_progress_tracks_completed_stages_only() -> None:
    service = _GatedService()
    runner = TurnRunner(max_workers=1)
    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-progress",
        message="Create Hue trip",
        current_plan=None,
        request=TripRequest(
            destination="Hue", start_date=date(2026, 11, 1), day_count=1
        ),
        track_progress=True,
    )
    assert service.entered.wait(timeout=1)
    assert pending.progress is not None
    assert pending.progress.snapshot() == {
        "percent": 25,
        "stage": "planner_prepare",
    }
    pending.progress.update("coordinator_route")
    assert pending.progress.snapshot()["percent"] == 25
    service.release.set()
    assert pending.future.result(timeout=2).committed is True


def test_itinerary_revision_progress_tracks_completed_stages() -> None:
    service = _GatedService()
    runner = TurnRunner(max_workers=1)
    prior_plan = _plan()
    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-revision-progress",
        message="Change the start date",
        current_plan=prior_plan,
        request=TripRequest(
            destination="Hue", start_date=date(2026, 11, 2), day_count=1
        ),
        track_progress=True,
    )
    assert service.entered.wait(timeout=1)
    assert pending.progress is not None
    assert pending.progress.snapshot() == {
        "percent": 25,
        "stage": "planner_prepare",
    }
    assert service.calls[0]["current_plan"] == prior_plan
    assert "progress_callback" in service.calls[0]
    service.release.set()
    assert pending.future.result(timeout=2).committed is True


def test_ordinary_chat_does_not_get_itinerary_progress() -> None:
    service = _GatedService()
    runner = TurnRunner(max_workers=1)
    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-chat-progress",
        message="Tell me about Hue",
        current_plan=_plan(),
        track_progress=True,
    )
    assert service.entered.wait(timeout=1)
    assert pending.progress is None
    assert "progress_callback" not in service.calls[0]
    service.release.set()
    assert pending.future.result(timeout=2).committed is True


def test_new_trip_without_progress_opt_in_keeps_plain_service_call() -> None:
    service = _GatedService()
    runner = TurnRunner(max_workers=1)
    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-default",
        message="Create Hue trip",
        current_plan=None,
        request=TripRequest(
            destination="Hue", start_date=date(2026, 11, 1), day_count=1
        ),
    )
    assert service.entered.wait(timeout=1)
    assert pending.progress is None
    assert "progress_callback" not in service.calls[0]
    service.release.set()
    assert pending.future.result(timeout=2).committed is True


def test_turn_runner_releases_global_capacity_after_completion_without_collecting() -> (
    None
):
    service = _GatedService()
    runner = TurnRunner(max_workers=1, max_pending_turns=1)
    completed = Event()
    pending = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-capacity",
        message="first",
        current_plan=None,
    )
    pending.future.add_done_callback(lambda _: completed.set())

    assert service.entered.wait(timeout=1)
    with pytest.raises(TurnCapacityExceeded):
        runner.submit(
            service,  # type: ignore[arg-type]
            thread_id="thread-capacity-other-session",
            message="rejected while queued",
            current_plan=None,
        )

    service.release.set()
    assert completed.wait(timeout=1)
    retry = runner.submit(
        service,  # type: ignore[arg-type]
        thread_id="thread-capacity-other-session",
        message="accepted after completion",
        current_plan=None,
    )
    assert retry.message == "accepted after completion"
