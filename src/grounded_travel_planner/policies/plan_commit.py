"""Candidate validation before canonical plan mutation."""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import pairwise
from urllib.parse import unquote, urlparse

from grounded_travel_planner.contracts import (
    IntentAction,
    PlanCandidate,
    PlanChangeIntent,
    ScheduleEntry,
    SightseeingPlan,
    SourceReference,
    TripRequest,
    ValidationIssue,
    location_key,
)
from grounded_travel_planner.policies.change_validation import (
    validate_requested_change,
)
from grounded_travel_planner.policies.input_validation import validate_trip_request
from grounded_travel_planner.policies.schedule_validation import validate_schedule
from grounded_travel_planner.policies.source_validation import validate_sources

# Explicit separators let a stop itself contain a geographic qualifier.
_ROUTE_SEPARATOR = re.compile(r"[;/→]|->|\s+[-–—]\s+")


def requested_route_parts(destination: str) -> list[str]:
    """Parse explicit routes and comma lists of at least three destinations."""

    parts = [
        part.strip() for part in _ROUTE_SEPARATOR.split(destination) if part.strip()
    ]
    if len(parts) > 1:
        return parts
    comma_parts = [part.strip() for part in destination.split(",") if part.strip()]
    # A single comma is ambiguous: "Paris, France" is not a two-stop tour.
    return comma_parts if len(comma_parts) >= 3 else parts


def route_request_parts(request: TripRequest) -> list[str]:
    if request.route_stops:
        return [stop.location for stop in request.route_stops]
    return requested_route_parts(request.destination)


def confirmed_day_locations(request: TripRequest) -> dict[int, str]:
    labels = [
        stop.location for stop in (request.route_stops or []) for _ in range(stop.days)
    ]
    return dict(enumerate(labels, 1))


def request_day_locations(request: TripRequest) -> dict[int, str]:
    return confirmed_day_locations(request) or route_day_locations(
        request.destination, request.day_count
    )


def missing_itinerary_days(issues: Sequence[ValidationIssue]) -> list[int]:
    return sorted(
        {
            int(match[1])
            for issue in issues
            if issue.code == "itinerary_day_missing"
            if (
                match := re.fullmatch(
                    r"Day (\d+) has no grounded itinerary stop\.", issue.message
                )
            )
        }
    )


def route_day_locations(destination: str, day_count: int) -> dict[int, str]:
    """Expand route stops into the same contiguous day blocks used by validation."""

    parts = requested_route_parts(destination)
    if not 2 <= len(parts) <= day_count:
        return {}
    per_city, extra_days = divmod(day_count, len(parts))
    labels = [
        part
        for index, part in enumerate(parts)
        for _ in range(per_city + (index < extra_days))
    ]
    return dict(enumerate(labels, 1))


def _source_supports_location(source, location: str) -> bool:
    """Require returned page content or path to identify a location phrase."""

    expected_key = location_key(location)
    if not expected_key:
        return False
    url_path = unquote(urlparse(str(source.url)).path)
    evidence = " ".join(
        value for value in (source.title, source.snippet or "", url_path) if value
    )
    evidence_key = location_key(evidence)
    return f" {expected_key} " in f" {evidence_key} "


# Explicit translation groups, scoped to a city. Never infer aliases from
# model-authored names, descriptions, or references. Bare "Hoa Lu" can denote
# a district and is not equivalent to the ancient capital.
_CITY_NAME_KEYS = {
    "ha noi": ("ha noi", "hanoi"),
    "hanoi": ("ha noi", "hanoi"),
    "da nang": ("da nang", "danang"),
    "danang": ("da nang", "danang"),
}
_STOP_ALIASES = {
    "ha noi": (
        frozenset({"ho hoan kiem", "hoan kiem lake"}),
        frozenset(
            {
                "pho duong tau ha noi",
                "pho duong tau",
                "hanoi train street",
                "ha noi train street",
                "train street",
            }
        ),
    ),
    "ninh binh": (
        frozenset(
            {
                "co do hoa lu",
                "hoa lu ancient capital",
                "hoa lu the ancient capital",
                "ancient capital of hoa lu",
            }
        ),
        frozenset({"hang mua", "mua cave", "mua caves"}),
        frozenset(
            {
                "khu du lich trang an",
                "trang an landscape complex",
                "trang an scenic landscape complex",
                "trang an complex",
            }
        ),
    ),
    "da nang": (frozenset({"cau rong", "dragon bridge"}),),
    "nha trang": (
        frozenset(
            {
                "thap ba po nagar",
                "thap po nagar",
                "po nagar cham towers",
                "po nagar towers",
                "po nagar cham temple",
                "ponagar tower",
            }
        ),
    ),
}


# Translate only recognized place types. The distinctive name stays intact.
_FEATURE_TYPES = (
    (("bai bien", "bien"), "beach"),
    (("bao tang",), "museum"),
    (("chua",), "pagoda"),
    (("cau",), "bridge"),
    (("ho",), "lake"),
    (("thac",), "waterfall"),
)
_CITY_CLAIM = re.compile(
    r" (?:is (?:located |situated )?in|stands in|nam o|toa lac tai) "
)
_DIRECT_CITY = re.compile(r"^(?:in|o|tai) (.+)$")
_AMBIGUOUS_EVIDENCE = re.compile(
    r" (?:not in|may refer to|can refer to|co the chi|khong (?:nam |toa lac )?(?:o|tai)) "
)
_BUSINESS_TYPES = (
    "khach san",
    "nha hang",
    "hotel",
    "resort",
    "restaurant",
    "cafe",
    "spa",
    "gift shop",
    "homestay",
)


def _stop_labels(stop: str, city_names: tuple[str, ...]) -> tuple[str, ...]:
    """Normalize before matching, without changing the display name."""
    label = location_key(stop)
    if not label:
        return ()
    # The route already supplies the city; strip an explicit, matching
    # qualifier only, not an arbitrary parenthetical or trailing place name.
    normalized_city = set(city_names)
    qualifier = re.fullmatch(r"(.+?)\s*\(([^()]*)\)\s*", stop)
    if qualifier and location_key(qualifier[2]) in normalized_city:
        label = location_key(qualifier[1])
    elif "," in stop:
        name, suffix = stop.rsplit(",", 1)
        if location_key(suffix) in normalized_city:
            label = location_key(name)
    if not label:
        return ()

    labels = {label}
    for group in _STOP_ALIASES.get(city_names[0], ()):
        if label in group:
            labels.update(group)
    for vi_names, en in _FEATURE_TYPES:
        core = next(
            (
                label.removeprefix(f"{vi} ")
                for vi in vi_names
                if label.startswith(f"{vi} ")
            ),
            "",
        )
        if not core and label.endswith(f" {en}"):
            core = label.removesuffix(f" {en}")
        words = core.split()
        if 2 <= len(words) <= 6 and all(
            word.isalpha() and len(word) >= 2 for word in words
        ):
            labels.update((f"{core} {en}", *(f"{vi} {core}" for vi in vi_names)))
    # Try whole, longest phrases first. The user's normalized label wins a
    # tie within the same kind of evidence.
    return (label, *sorted(labels - {label}, key=lambda item: (-len(item), item)))


def _route_source_rank(
    source: SourceReference, city: str, stop: str
) -> tuple[int, bool]:
    """Rank evidence already returned by search; zero means unverified."""
    city_key = location_key(city)
    if not city_key:
        return (0, False)
    city_names = _CITY_NAME_KEYS.get(city_key, (city_key,))
    labels = _stop_labels(stop, city_names)
    if not labels:
        return (0, False)

    def leads_with(value: str, phrase: str) -> bool:
        return value == phrase or value.startswith(f"{phrase} ")

    def mentions_city(value: str) -> bool:
        return any(f" {name} " in f" {value} " for name in city_names)

    def check_claim(value: str) -> bool:
        return any(leads_with(value, name) for name in city_names)

    def excerpt_rank(value: str, strength: int, *, city_guide: bool = False):
        if _AMBIGUOUS_EVIDENCE.search(f" {value} "):
            return (0, False)
        best = (0, False)
        for label in labels:
            for occurrence in re.finditer(rf"(?<!\w){re.escape(label)}(?!\w)", value):
                before = value[: occurrence.start()].strip()
                after = value[occurrence.end() :].strip()
                if any(
                    before == kind
                    or before.endswith(f" {kind}")
                    or leads_with(after, kind)
                    for kind in _BUSINESS_TYPES
                ):
                    continue
                direct = _DIRECT_CITY.match(after)
                claims = _CITY_CLAIM.split(f" {after} ")[1:]
                if direct:
                    claims.append(direct[1])
                if any(not check_claim(claim.strip()) for claim in claims):
                    continue
                if mentions_city(value):
                    best = max(best, (strength, label == labels[0]))
                elif before in ("", "the") and (
                    city_guide
                    or (
                        scoped_guide
                        and any(
                            label in group
                            for group in _STOP_ALIASES.get(city_names[0], ())
                        )
                    )
                ):
                    best = max(best, (1, label == labels[0]))
        return best

    def normalize_excerpt(value: str) -> str:
        return location_key(re.sub(r"[’']s\b", "", value, flags=re.IGNORECASE))

    title = normalize_excerpt(source.title)
    heading = location_key(re.split(r"[|:–—]", source.title, maxsplit=1)[0])
    city_guide = heading in city_names
    scoped_guide = any(
        any(
            heading == f"{prefix} {name}"
            for prefix in (
                "guide to",
                "travel in",
                "attractions in",
                "visitor attractions in",
                "things to do in",
                "diem den tai",
            )
        )
        for name in city_names
    )
    best = excerpt_rank(title, 3)
    for part in re.split(r"[\r\n]+|(?<=[.!?])\s+", source.snippet or ""):
        best = max(
            best, excerpt_rank(normalize_excerpt(part), 2, city_guide=city_guide)
        )
    return best


def _source_supports_stop(source: SourceReference, city: str, stop: str) -> bool:
    return _route_source_rank(source, city, stop)[0] > 0


def prune_route_sources(
    candidate: PlanCandidate | None,
    request: TripRequest | None,
    current_plan: SightseeingPlan | None = None,
    *,
    rebind_missing: bool = False,
) -> PlanCandidate | None:
    """Repair returned citations without weakening the route commit gate."""

    if candidate is None or request is None or len(route_request_parts(request)) < 2:
        return candidate

    returned = {
        str(source.url).rstrip("/"): source for source in candidate.returned_sources
    }
    allowed = {url.rstrip("/") for url in candidate.returned_source_urls}
    previous = (
        {entry.id: entry for entry in current_plan.entries} if current_plan else {}
    )
    entries = []
    for entry in candidate.plan.entries:
        place = entry.place
        refs = place.source_references
        urls = [str(ref.url).rstrip("/") for ref in refs]
        # Preserve unchanged committed entries, and never mask invented URLs.
        if previous.get(entry.id) == entry or any(
            url not in allowed or url not in returned for url in urls
        ):
            entries.append(entry)
            continue

        city = entry.city or ""
        scores = {
            url: _route_source_rank(returned[url], city, place.name) for url in urls
        }
        # Stable sort retains the caller's order for equally supported refs.
        kept_urls = sorted(
            (url for url in urls if scores[url][0]),
            key=scores.__getitem__,
            reverse=True,
        )
        rebound = False
        if not kept_urls and rebind_missing and urls:
            candidates = [
                (_route_source_rank(source, city, place.name), url)
                for url, source in returned.items()
                if url in allowed
            ]
            eligible = [(score, url) for score, url in candidates if score[0]]
            if eligible:
                # Use the strongest verified alternative; leave tied evidence
                # to the existing bounded repair rather than guessing.
                best_score = max(score for score, _ in eligible)
                best = [url for score, url in eligible if score == best_score]
                if len(best) == 1:
                    kept_urls = best
                    rebound = True
        if not kept_urls or (not rebound and kept_urls == urls):
            entries.append(entry)
            continue

        if not rebound and len(kept_urls) == len(urls):
            # Reordering should not rewrite citation metadata or opening hours.
            ordered_refs = sorted(
                refs, key=lambda ref: scores[str(ref.url).rstrip("/")], reverse=True
            )
            place = place.model_copy(update={"source_references": ordered_refs})
            entries.append(entry.model_copy(update={"place": place}))
            continue

        matched = [returned[url] for url in kept_urls]
        updates = {"source_references": matched}
        if rebound or not any(source.supports_opening_hours for source in matched):
            updates.update(opening_hours="unverified", opening_hours_verified=False)
        entries.append(
            entry.model_copy(update={"place": place.model_copy(update=updates)})
        )

    if entries == candidate.plan.entries:
        return candidate
    return candidate.model_copy(
        update={"plan": candidate.plan.model_copy(update={"entries": entries})}
    )


def supplemental_route_locations(
    request: TripRequest,
    issues: Sequence[ValidationIssue],
    sources: Sequence[SourceReference],
) -> list[str]:
    """Pick missing-day destinations even if a generic source mentions them."""

    parts = route_request_parts(request)
    if len(parts) < 2:
        return []
    day_locations = request_day_locations(request)
    missing_locations = {
        day_locations.get(day) for day in missing_itinerary_days(issues)
    }
    return [
        part
        for part in dict.fromkeys(parts)
        if part in missing_locations
        or not any(_source_supports_location(source, part) for source in sources)
    ]


def missing_confirmed_route_locations(
    request: TripRequest, issues: Sequence[ValidationIssue]
) -> list[str]:
    """Search the confirmed cities for empty days before optional stops."""

    by_day = confirmed_day_locations(request)
    return list(
        dict.fromkeys(
            by_day[day] for day in missing_itinerary_days(issues) if day in by_day
        )
    )


def preserve_grounded_days(
    draft: PlanCandidate,
    repaired: PlanCandidate,
    issues: Sequence[ValidationIssue],
    request: TripRequest,
    intent: PlanChangeIntent,
) -> PlanCandidate:
    """Keep grounded draft stops; let the repair fill gaps, not rewrite them."""

    if any(
        issue.code
        not in {
            "itinerary_day_missing",
            "itinerary_city_missing",
            "confirmed_route_day_mismatch",
            "route_source_mismatch",
        }
        or (issue.code == "itinerary_city_missing" and issue.entry_id is not None)
        for issue in issues
    ):
        return repaired

    invalid = {
        issue.entry_id for issue in issues if issue.code == "route_source_mismatch"
    }
    by_day = confirmed_day_locations(request)
    kept = [
        entry
        for entry in draft.plan.entries
        if entry.id not in invalid
        and location_key(entry.city or "")
        == location_key(by_day.get(entry.day_index, ""))
        and entry.day_index in by_day
    ]
    covered = {entry.day_index for entry in kept}
    patches = {entry.id: entry for entry in repaired.plan.entries}

    def explicitly_requested(entry: ScheduleEntry) -> bool:
        label = location_key(entry.place.name)
        return bool(label) and (
            f" {label} " in f" {location_key(intent.user_message)} "
            or label in {location_key(part) for part in route_request_parts(request)}
        )

    for original in draft.plan.entries:
        if original.id not in invalid or not explicitly_requested(original):
            continue
        # Never silently remove or rename a named requirement to make a day pass.
        patch = patches.get(original.id)
        if (
            patch is not None
            and patch.day_index == original.day_index
            and patch.city == original.city
            and location_key(patch.place.name) == location_key(original.place.name)
        ):
            kept.append(original.model_copy(update={"place": patch.place}))
        else:
            kept.append(original)

    required_ids = {entry.id for entry in kept}
    additions = [
        entry
        for entry in repaired.plan.entries
        if entry.day_index not in covered and entry.id not in required_ids
    ]
    plan = SightseeingPlan.model_validate(
        {
            **repaired.plan.model_dump(),
            "entries": sorted(
                [*kept, *additions],
                key=lambda entry: (entry.day_index, entry.start_time, entry.id),
            ),
        }
    )
    return repaired.model_copy(update={"plan": plan})


def supplemental_route_source_query(
    candidate: PlanCandidate,
    issues: Sequence[ValidationIssue],
    missing_locations: Sequence[str] = (),
    *,
    coverage_only: bool = False,
) -> str | None:
    """Build one bounded query, without mixing stops into a coverage search."""

    target_ids = {
        issue.entry_id for issue in issues if issue.code == "route_source_mismatch"
    }
    places = dict.fromkeys(
        (entry.place.name, entry.city)
        for entry in candidate.plan.entries
        if entry.id in target_ids
        and entry.city
        and not any(
            _source_supports_stop(source, entry.city, entry.place.name)
            for source in candidate.returned_sources
        )
    )
    prefix = (
        "Official visitor guides and named sightseeing attractions: "
        if coverage_only
        else "Official visitor information: "
    )
    query = prefix
    targets = list(missing_locations)
    if not coverage_only:
        targets.extend(f"{name} ({city})" for name, city in places)
    for item in targets:
        addition = ("; " if query != prefix else "") + item
        if len(query) + len(addition) <= 400:
            query += addition
    return query if query != prefix else None


def _validate_route_city_coverage(
    request: TripRequest | None,
    plan: SightseeingPlan,
    *,
    intent: PlanChangeIntent | None,
    candidate: PlanCandidate,
) -> list[ValidationIssue]:
    if request is None:
        return []
    route_parts = route_request_parts(request)
    normalized_parts = [location_key(part) for part in route_parts]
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
        city_key = location_key(city)
        place_key = location_key(entry.place.name)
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
        if any(
            (actual := returned_sources.get(str(reference.url).rstrip("/"))) is None
            or not _source_supports_stop(actual, city, entry.place.name)
            for reference in entry.place.source_references
        ):
            issues.append(
                ValidationIssue(
                    code="route_source_mismatch",
                    message=(
                        f"Day {entry.day_index}: {entry.place.name} has an unsupported "
                        f"citation for this stop in {city}."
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

    if request.route_stops:
        observed: dict[int, set[str]] = {}
        for entry in ordered_entries:
            observed.setdefault(entry.day_index, set()).add(
                location_key(entry.city or "")
            )
        for day, expected in confirmed_day_locations(request).items():
            if observed.get(day) != {location_key(expected)}:
                issues.append(
                    ValidationIssue(
                        code="confirmed_route_day_mismatch",
                        message=f"Day {day} must contain sourced stops in {expected}.",
                    )
                )
        return issues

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
