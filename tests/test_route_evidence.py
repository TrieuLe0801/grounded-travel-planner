from datetime import date, time

from grounded_travel_planner.contracts import (
    PlanCandidate,
    ScheduleEntry,
    SightseeingPlan,
    SourceReference,
    TripRequest,
)
from grounded_travel_planner.policies.plan_commit import (
    _lexical_source_score,
    _stop_labels,
    rank_route_sources,
    validate_candidate,
)


def source(title, slug, snippet=None):
    return SourceReference(
        source_id=slug,
        url=f"https://example.test/{slug}",
        title=title,
        snippet=snippet,
    )


def candidate_with_sources(attached, returned):
    request = TripRequest(
        destination="Đà Nẵng → Huế", day_count=2, start_date=date(2026, 12, 19)
    )
    stop = ScheduleEntry(
        id="day-1-stop",
        day_index=1,
        city="Đà Nẵng",
        start_time=time(9),
        end_time=time(10),
        place={
            "place_id": "my-khe",
            "name": "Biển Mỹ Khê (Đà Nẵng)",
            "description": "Điểm tham quan.",
            "source_references": attached,
        },
    )
    second = ScheduleEntry(
        id="day-2-stop",
        day_index=2,
        city="Huế",
        start_time=time(9),
        end_time=time(10),
        place={
            "place_id": "imperial-city",
            "name": "Đại Nội",
            "description": "Điểm tham quan.",
            "source_references": [source("Đại Nội, Huế", "citadel")],
        },
    )
    returned = [*returned, second.place.source_references[0]]
    candidate = PlanCandidate(
        plan=SightseeingPlan(
            plan_id="plan",
            destination=request.destination,
            day_count=2,
            start_date=request.start_date,
            entries=[stop, second],
        ),
        returned_sources=returned,
        returned_source_urls={str(ref.url) for ref in returned},
    )
    return request, candidate


def test_lexical_order_only_keeps_unrelated_attached_source_and_display_name():
    weak = source("Guide to Vietnam", "weak")
    strong = source("MY KHE Beach, Danang", "strong")
    unused = source("Biển Mỹ Khê tại Đà Nẵng", "unused")
    request, draft = candidate_with_sources([weak, strong], [weak, strong, unused])
    ranked = rank_route_sources(draft, request)
    stop = ranked.plan.entries[0]
    assert stop.place.source_references == [strong, weak]
    assert stop.place.name == "Biển Mỹ Khê (Đà Nẵng)"
    assert validate_candidate(ranked, request) == []


def test_single_low_match_commits_without_searching_for_a_replacement():
    weak = source("Guide to Vietnam", "weak")
    strong = source("MY KHE Beach, Danang", "strong")
    request, draft = candidate_with_sources([weak], [weak, strong])
    assert rank_route_sources(draft, request) == draft
    assert validate_candidate(draft, request) == []


def test_ranking_preserves_ties_and_does_not_hide_unreturned_url():
    weak = source("Guide to Vietnam", "weak")
    another = source("Another guide to Vietnam", "another")
    request, draft = candidate_with_sources([another, weak], [weak, another])
    assert rank_route_sources(draft, request) == draft
    request, broken = candidate_with_sources([another, weak], [weak])
    assert rank_route_sources(broken, request) == broken
    assert {issue.code for issue in validate_candidate(broken, request)} == {
        "source_not_returned"
    }


def test_lexical_uses_returned_text_instead_of_model_citation_title():
    weak = source("Guide to Vietnam", "weak")
    spoofed = weak.model_copy(update={"title": "Bãi biển Mỹ Khê Đà Nẵng"})
    strong = source("My Khe Beach in Da Nang", "strong")
    request, draft = candidate_with_sources([spoofed, strong], [weak, strong])
    ranked = rank_route_sources(draft, request)
    assert ranked.plan.entries[0].place.source_references == [strong, spoofed]
    assert rank_route_sources(draft, request, draft.plan) == draft


def test_lexical_whole_name_aliases_and_no_url_or_query_bonus():
    cities = ("da nang", "danang")
    assert "my khe beach" in _stop_labels("Biển Mỹ Khê, Đà Nẵng", cities)
    assert "bien my khe" in _stop_labels("My Khe Beach", cities)
    assert "dragon bridge" in _stop_labels("Cầu Rồng", cities)
    assert "dragon bridge" not in _stop_labels("Cầu Rồng", ("hue",))
    slug = source("Travel advice", "da-nang-my-khe-beach").model_copy(
        update={"retrieval_query": "My Khe Beach Da Nang"}
    )
    assert _lexical_source_score(slug, cities, _stop_labels("Biển Mỹ Khê", cities)) == (
        False,
        False,
        False,
        False,
        0,
    )
