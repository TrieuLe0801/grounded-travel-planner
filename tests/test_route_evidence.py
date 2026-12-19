from datetime import date, time

import pytest

from grounded_travel_planner.contracts import (
    PlanCandidate,
    ScheduleEntry,
    SightseeingPlan,
    SourceReference,
    TripRequest,
)
from grounded_travel_planner.policies.plan_commit import (
    _source_supports_stop,
    prune_route_sources,
)


def source(title, slug="#none", snippet=None):
    return SourceReference(
        source_id=slug,
        url=f"https://example.test/{slug}",
        title=title,
        snippet=snippet,
    )


@pytest.mark.parametrize(
    ("name", "city", "title", "snippet"),
    [
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Hue | Visitor guide",
            "Thien Mu Pagoda is a landmark.",
        ),
        ("Bãi biển Mỹ Khê", "Đà Nẵng", "My Khe Beach, Danang", None),
        (
            "Cầu Trần Thị Lý",
            "Đà Nẵng",
            "Travel highlights",
            "Tran Thi Ly Bridge crosses the river in Da Nang.",
        ),
        ("Cua Dai Beach", "Hội An", "Bãi biển Cửa Đại, Hội An", None),
    ],
)
def test_route_evidence_matches_qualified_names_without_a_place_dictionary(
    name, city, title, snippet
):
    assert _source_supports_stop(source(title, snippet=snippet), city, name)


@pytest.mark.parametrize(
    ("name", "city", "title", "snippet"),
    [
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Da Nang | Visitor guide",
            "Thien Mu Pagoda is a landmark.",
        ),
        ("Chùa Thiên Mụ", "Huế", "Hue | Visitor guide", "Thien Mu District is nearby."),
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Vietnam guide",
            "Hue has a river. Thien Mu Pagoda is elsewhere.",
        ),
        ("Chùa Thiên Mụ", "Huế", "Hue | Visitor guide", "Thien Mu Pagoda is in Hanoi."),
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Hue | Visitor guide",
            "Thien Mu Pagoda is located in Da Nang.",
        ),
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Hue | Visitor guide",
            "Thien Mu Pagoda is not in Hue.",
        ),
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Hue | Visitor guide",
            "Take a day trip to Da Nang to visit Thien Mu Pagoda.",
        ),
        (
            "Chùa Thiên Mụ",
            "Huế",
            "Hue | Visitor guide",
            "Thien Mu Pagoda may refer to several places.",
        ),
        ("Chùa Một", "Huế", "Mot Pagoda, Hue", None),
        ("Chùa Thiên Mụ", "Huế", "Thien Mu History Museum, Hue", None),
    ],
)
def test_route_evidence_does_not_accept_ambiguous_names_or_cities(
    name, city, title, snippet
):
    assert not _source_supports_stop(source(title, snippet=snippet), city, name)


@pytest.mark.parametrize("invented", [False, True])
def test_rebinds_verified_returned_reference_and_clears_hours(invented):
    wrong = source("Tourism information in Hue", "wrong")
    good = source("Thien Mu Pagoda, Hue", "good")
    bad_ref = source("Model supplied", "invented") if invented else wrong
    request = TripRequest(
        destination="Hà Nội → Huế", day_count=2, start_date=date(2026, 12, 19)
    )
    stop = ScheduleEntry(
        id="day-2-stop",
        day_index=2,
        city="Huế",
        start_time=time(9),
        end_time=time(10),
        place={
            "place_id": "thien-mu",
            "name": "Chùa Thiên Mụ",
            "description": "Điểm tham quan.",
            "opening_hours": "08:00-17:00",
            "opening_hours_verified": True,
            "source_references": [bad_ref],
        },
    )
    draft = PlanCandidate(
        plan=SightseeingPlan(
            plan_id="plan",
            destination=request.destination,
            day_count=2,
            start_date=request.start_date,
            entries=[stop],
        ),
        returned_sources=[wrong, good],
        returned_source_urls={str(s.url) for s in (wrong, good)},
    )
    fixed = prune_route_sources(draft, request, rebind_missing=True)
    if invented:
        assert fixed == draft
    else:
        actual = fixed.plan.entries[0]
        assert actual.place.source_references == [good]
        assert (actual.id, actual.city, actual.day_index, actual.start_time) == (
            stop.id,
            stop.city,
            stop.day_index,
            stop.start_time,
        )
        assert actual.place.opening_hours == "unverified"
        assert not actual.place.opening_hours_verified

    weak = source("Hue | Visitor guide", "a-guide", "Thien Mu Pagoda is a landmark.")
    mutually_valid = draft.model_copy(
        update={
            "returned_sources": [weak, wrong, good],
            "returned_source_urls": {str(s.url) for s in (wrong, good, weak)},
        }
    )
    ranked = prune_route_sources(mutually_valid, request, rebind_missing=True)
    assert ranked.plan.entries[0].place.source_references == (
        [bad_ref] if invented else [good]
    )
    assert prune_route_sources(draft, request, draft.plan, rebind_missing=True) == draft


def test_url_and_retrieval_query_cannot_supply_translated_evidence():
    only_slug = SourceReference(
        source_id="url-only",
        url="https://example.test/hue/thien-mu-pagoda",
        title="Tourism information",
        retrieval_query="Thien Mu Pagoda in Hue",
    )
    assert not _source_supports_stop(only_slug, "Huế", "Chùa Thiên Mụ")


@pytest.mark.parametrize(
    ("name", "title", "snippet", "expected"),
    [
        (
            "Biển Mỹ Khê (Đà Nẵng)",
            "Top Da Nang tourist attractions",
            "My Khe Beach is one of Da Nang’s best-known coastal attractions.",
            True,
        ),
        ("My Khe Beach", "Biển Mỹ Khê, Đà Nẵng", None, True),
        ("Biển Mỹ Khê", "Khách sạn Biển Mỹ Khê, Đà Nẵng", None, False),
        ("My Khe Beach", "My Khe Beach Resort, Da Nang", None, False),
        (
            "Biển Mỹ Khê",
            "Trip notes",
            "Đà Nẵng có nhiều cây cầu. Biển Mỹ Khê nằm ở Quảng Ngãi.",
            False,
        ),
        (
            "Biển Mỹ Khê",
            "Da Nang | Visitor guide",
            "My Khe Beach in Quang Ngai is popular with Da Nang visitors.",
            False,
        ),
    ],
)
def test_lexical_place_names_verify_place_type_and_city(name, title, snippet, expected):
    assert (
        _source_supports_stop(source(title, snippet=snippet), "Đà Nẵng", name)
        is expected
    )


def test_lexical_source_order_prefers_explicit_title_over_city_guide():
    guide = source("Hue | Visitor guide", "guide", "Thien Mu Pagoda is a landmark.")
    direct = source("Thien Mu Pagoda, Hue", "direct")
    wrong = source("Thien Mu Pagoda Hotel, Hue", "hotel")
    request = TripRequest(
        destination="Hà Nội → Huế", day_count=2, start_date=date(2026, 12, 19)
    )
    stop = ScheduleEntry(
        id="day-2-stop",
        day_index=2,
        city="Huế",
        start_time=time(9),
        end_time=time(10),
        place={
            "place_id": "thien-mu",
            "name": "Chùa Thiên Mụ",
            "description": "Điểm tham quan.",
            "source_references": [guide, direct, wrong],
        },
    )
    plan = SightseeingPlan(
        plan_id="plan",
        destination=request.destination,
        day_count=2,
        start_date=request.start_date,
        entries=[stop],
    )
    draft = PlanCandidate(
        plan=plan,
        returned_sources=[guide, wrong, direct],
        returned_source_urls={str(ref.url) for ref in (guide, wrong, direct)},
    )
    result = prune_route_sources(draft, request, rebind_missing=True)
    assert result.plan.entries[0].place.source_references == [direct, guide]
    assert result.plan.entries[0].place.name == stop.place.name
