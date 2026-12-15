"""Candidate validation before canonical plan mutation."""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import pairwise
from unicodedata import combining, normalize
from urllib.parse import unquote, urlparse

from grounded_travel_planner.contracts import (
    IntentAction,
    PlanCandidate,
    PlanChangeIntent,
    SightseeingPlan,
    SourceReference,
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


def _requested_route_parts(destination: str) -> list[str]:
    """Parse ordered city/place labels from an explicitly separated route."""

    return [
        part.strip() for part in _ROUTE_SEPARATOR.split(destination) if part.strip()
    ]


def _location_key(value: str) -> str:
    folded = normalize("NFKD", normalize("NFC", value).casefold())
    folded = "".join(
        character for character in folded if not combining(character)
    ).replace("đ", "d")
    return " ".join(re.findall(r"[^\W_]+", folded))


def _source_supports_location(source, location: str) -> bool:
    """Require returned page content or path to identify a location phrase."""

    location_key = _location_key(location)
    if not location_key:
        return False
    url_path = unquote(urlparse(str(source.url)).path)
    evidence = " ".join(
        value for value in (source.title, source.snippet or "", url_path) if value
    )
    evidence_key = _location_key(evidence)
    return f" {location_key} " in f" {evidence_key} "


def missing_route_evidence(
    destination: str, sources: Sequence[SourceReference]
) -> list[str]:
    """Pick labels for supplemental research without changing route validation."""

    parts = _requested_route_parts(destination)
    if len(parts) < 2:
        # Long comma lists are useful search hints, not a validated route.
        parts = [part.strip() for part in destination.split(",") if part.strip()]
        if len(parts) < 4:
            return []
    return [
        part
        for part in dict.fromkeys(parts)
        if not any(_source_supports_location(source, part) for source in sources)
    ]


def _validate_route_city_coverage(
    request: TripRequest | None,
    plan: SightseeingPlan,
    *,
    intent: PlanChangeIntent | None,
    candidate: PlanCandidate,
) -> list[ValidationIssue]:
    if request is None:
        return []
    route_parts = _requested_route_parts(request.destination)
    normalized_parts = [_location_key(part) for part in route_parts]
    if len(route_parts) < 2:
        return []

    issues: list[ValidationIssue] = []
    returned_sources = {
        str(source.url).rstrip("/"): source for source in candidate.returned_sources
    }
    ordered_entries = sorted(
        plan.entries,
        key=lambda item: (item.day_index, item.start_time, item.end_time, item.id),
    )
    route_positions: list[list[int]] = [[] for _ in route_parts]
    city_route_positions: list[list[int]] = [[] for _ in route_parts]
    assigned_city_sequence: list[tuple[int, str]] = []
    current_city_key: str | None = None
    current_city_route_index: int | None = None
    for position, entry in enumerate(ordered_entries):
        city = (entry.city or "").strip()
        city_key = _location_key(city)
        place_key = _location_key(entry.place.name)
        matching_city_indexes = [
            index for index, key in enumerate(normalized_parts) if key == city_key
        ]
        city_route_index = None
        if matching_city_indexes:
            if city_key == current_city_key and current_city_route_index is not None:
                city_route_index = current_city_route_index
            else:
                city_route_index = next(
                    (
                        index
                        for index in matching_city_indexes
                        if current_city_route_index is None
                        or index > current_city_route_index
                    ),
                    # Keep assigning a route occurrence after an out-of-order
                    # transition so the existing order issue remains visible.
                    matching_city_indexes[0],
                )
            current_city_key = city_key
            current_city_route_index = city_route_index
        place_route_index = next(
            (index for index, key in enumerate(normalized_parts) if key == place_key),
            None,
        )
        if city_route_index is None and place_route_index is None:
            issues.append(
                ValidationIssue(
                    code="itinerary_city_missing",
                    message=(
                        f"{entry.place.name} must map to a requested route city "
                        "or exact requested place."
                    ),
                    entry_id=entry.id,
                )
            )
        if city_route_index is not None:
            assigned_city_sequence.append((city_route_index, city))
            route_positions[city_route_index].append(position)
            city_route_positions[city_route_index].append(position)
        if place_route_index is not None:
            route_positions[place_route_index].append(position)
        for reference in entry.place.source_references:
            actual = returned_sources.get(str(reference.url).rstrip("/"))
            if actual is None or not (
                _source_supports_location(actual, city)
                and _source_supports_location(actual, entry.place.name)
            ):
                issues.append(
                    ValidationIssue(
                        code="route_source_mismatch",
                        message=(
                            f"Returned source for {entry.place.name} does not support "
                            f"that place in {city}."
                        ),
                        entry_id=entry.id,
                    )
                )

    for index, route_part in enumerate(route_parts):
        if not route_positions[index]:
            issues.append(
                ValidationIssue(
                    code="itinerary_city_missing",
                    message=(
                        f"The itinerary does not represent requested "
                        f"destination/place {route_part}."
                    ),
                )
            )
    first_route_positions = [
        min(positions) for positions in route_positions if positions
    ]
    if any(
        next_position < position
        for position, next_position in pairwise(first_route_positions)
    ):
        issues.append(
            ValidationIssue(
                code="itinerary_city_order_mismatch",
                message="Stops must follow the requested city/place route order.",
            )
        )
    if any(
        next_index < index
        for (index, _), (next_index, _) in pairwise(assigned_city_sequence)
    ):
        issues.append(
            ValidationIssue(
                code="itinerary_city_order_mismatch",
                message="Stops must follow the requested city route order.",
            )
        )

    populated_route_indexes = [
        index for index, positions in enumerate(city_route_positions) if positions
    ]
    if (
        intent is not None
        and intent.action is IntentAction.CREATE_TRIP
        and populated_route_indexes
        and len(populated_route_indexes) <= plan.day_count
    ):
        days_per_city, extra_days = divmod(plan.day_count, len(populated_route_indexes))
        expected_days: list[set[int]] = []
        next_day = 1
        for index in range(len(populated_route_indexes)):
            span = days_per_city + (index < extra_days)
            expected_days.append(set(range(next_day, next_day + span)))
            next_day += span
        actual_days = [
            {
                ordered_entries[position].day_index
                for position in city_route_positions[index]
            }
            for index in populated_route_indexes
        ]
        if actual_days != expected_days:
            issues.append(
                ValidationIssue(
                    code="itinerary_city_day_distribution_mismatch",
                    message=(
                        "Distribute route cities across trip days in ordered, "
                        "contiguous blocks with day counts as even as possible."
                    ),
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
    issues.extend(
        _validate_route_city_coverage(request, plan, intent=intent, candidate=candidate)
    )
    issues.extend(validate_requested_change(intent, current_plan, plan))
    return issues
