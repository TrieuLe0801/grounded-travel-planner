"""Candidate validation before canonical plan mutation."""

from __future__ import annotations

import re
from itertools import pairwise

from grounded_travel_planner.contracts import (
    IntentAction,
    PlanCandidate,
    PlanChangeIntent,
    SightseeingPlan,
    TripRequest,
    ValidationIssue,
)
from grounded_travel_planner.policies.change_validation import (
    validate_requested_change,
)
from grounded_travel_planner.policies.input_validation import validate_trip_request
from grounded_travel_planner.policies.schedule_validation import validate_schedule
from grounded_travel_planner.policies.source_validation import validate_sources

# Arrows and route-like delimiters are explicit multi-city intent. A comma by
# itself can be a city plus country/region (for example, "Hue, Vietnam").
_ROUTE_SEPARATOR = re.compile(r"[;/→]|->|\s+[-–—]\s+")


def _requested_route_cities(destination: str) -> list[str]:
    """Parse conventional ordered city labels from a route destination."""

    return [
        part.strip() for part in _ROUTE_SEPARATOR.split(destination) if part.strip()
    ]


def _validate_route_city_coverage(
    request: TripRequest | None, plan: SightseeingPlan
) -> list[ValidationIssue]:
    if request is None:
        return []
    cities = _requested_route_cities(request.destination)
    normalized = [city.casefold() for city in cities]
    if len(set(normalized)) < 2:
        return []

    issues: list[ValidationIssue] = []
    assigned: list[tuple[int, str]] = []
    for entry in sorted(
        plan.entries,
        key=lambda item: (item.day_index, item.start_time, item.end_time, item.id),
    ):
        city = (entry.city or "").strip()
        key = city.casefold()
        if key not in normalized:
            issues.append(
                ValidationIssue(
                    code="itinerary_city_missing",
                    message=f"{entry.place.name} must be associated with a requested route city.",
                    entry_id=entry.id,
                )
            )
            continue
        assigned.append((normalized.index(key), city))

    present = {index for index, _ in assigned}
    for index, city in enumerate(cities):
        if index not in present:
            issues.append(
                ValidationIssue(
                    code="itinerary_city_missing",
                    message=f"The itinerary has no grounded stop in {city}.",
                )
            )
    if any(next_index < index for (index, _), (next_index, _) in pairwise(assigned)):
        issues.append(
            ValidationIssue(
                code="itinerary_city_order_mismatch",
                message="Stops must follow the requested city route order.",
            )
        )
    return issues


def _validate_create_trip_day_coverage(
    intent: PlanChangeIntent | None,
    plan: SightseeingPlan,
) -> list[ValidationIssue]:
    """Require a grounded itinerary stop for every day of a newly created trip."""

    if intent is None or intent.action is not IntentAction.CREATE_TRIP:
        return []
    populated_days = {entry.day_index for entry in plan.entries}
    missing_days = set(range(1, plan.day_count + 1)) - populated_days
    return [
        ValidationIssue(
            code="itinerary_day_missing",
            message=f"Day {day_index} has no grounded itinerary stop.",
        )
        for day_index in sorted(missing_days)
    ]


def validate_candidate(
    candidate: PlanCandidate | None,
    request: TripRequest | None,
    *,
    intent: PlanChangeIntent | None = None,
    current_plan: SightseeingPlan | None = None,
) -> list[ValidationIssue]:
    issues = validate_trip_request(request)
    if candidate is None or candidate.plan is None:
        issues.append(
            ValidationIssue(
                code="candidate_required",
                message="Planner did not produce a candidate plan.",
            )
        )
        return issues
    plan = candidate.plan
    if request is not None and (
        plan.destination.casefold() != request.destination.casefold()
        or plan.start_date != request.start_date
        or plan.day_count != request.day_count
    ):
        issues.append(
            ValidationIssue(
                code="candidate_request_mismatch",
                message="Candidate does not preserve destination, start date and days.",
            )
        )
    # Model-authored notes are advisory. Only deterministic policies below may
    # block commit; otherwise an informational "unverified" note can reject an
    # otherwise grounded plan.
    issues.extend(validate_schedule(plan))
    issues.extend(validate_sources(plan, candidate.returned_source_urls))
    issues.extend(_validate_create_trip_day_coverage(intent, plan))
    issues.extend(_validate_route_city_coverage(request, plan))
    issues.extend(validate_requested_change(intent, current_plan, plan))
    return issues
