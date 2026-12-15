from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from grounded_travel_planner.contracts import SightseeingPlan
from grounded_travel_planner.weather import WeatherService, route_weather_destinations
from grounded_travel_planner.web.api import COOKIE_NAME, SessionStore, create_app


def test_five_day_route_keeps_city_forecasts_and_dates_separate():
    def stop(day, name, description, start="09:00"):
        return {
            "id": f"{day}-{name}",
            "day_index": day,
            "start_time": start,
            "end_time": "10:00",
            "place": {
                "place_id": f"place-{name}",
                "name": name,
                "description": description,
                "source_references": [
                    {"source_id": "demo", "title": name, "url": "https://example.test"}
                ],
            },
        }

    plan = SightseeingPlan(
        plan_id="route-fixture",
        destination="Hà Nội, Ninh Bình, Đà Nẵng, Hội An",
        start_date=date(2026, 12, 14),
        day_count=5,
        entries=[
            stop(1, "Văn Miếu", "Điểm tham quan tại Hà Nội."),
            stop(2, "Tràng An", "Danh thắng ở Ninh Bình."),
            stop(3, "Cầu Rồng", "Cầu bắc qua sông Hàn ở Đà Nẵng."),
            stop(4, "Chợ Hàn, Đà Nẵng", "Chợ trung tâm."),
            stop(4, "Chùa Cầu, Hội An", "Điểm tham quan trong phố cổ.", "13:00"),
            stop(5, "Phố cổ Hội An", "Không gian di sản."),
        ],
    )
    calls = []
    cities = {
        "Hà Nội": (21, 8_000_000, "PPLC"),
        "Hoa Lư": (20, 319_125, "PPLA"),
        "Đà Nẵng": (16, 1_276_000, "PPLA"),
        "Hội An": (15, 32_757, "PPL"),
    }

    def fetch(url, params):
        calls.append(params)
        if "/search" in url:
            name = params["name"]
            lat, pop, code = cities[name]
            if name == "Hoa Lư":
                assert params["countryCode"] == "VN"
            result = {
                "id": 1571968 if name == "Hoa Lư" else None,
                "name": name.split(",")[0],
                "latitude": lat,
                "longitude": 108,
                "feature_code": code,
                "timezone": "Asia/Ho_Chi_Minh",
                "country": "Việt Nam",
                "country_code": "VN",
                "population": pop,
            }
            return {
                "results": (
                    [
                        {
                            **result,
                            "feature_code": "PPL",
                            "population": None,
                            "latitude": lat - 1.5,
                        },
                        result,
                    ]
                    if name in {"Hà Nội", "Hội An"}
                    else [result]
                )
            }
        return {
            "daily": {
                "time": [f"2026-12-{day}" for day in range(14, 19)],
                "temperature_2m_max": [params["latitude"] + day for day in range(5)],
            }
        }

    days = route_weather_destinations(plan)
    assert days == {
        1: ("Hà Nội",),
        2: ("Ninh Bình",),
        3: ("Đà Nẵng",),
        4: ("Đà Nẵng", "Hội An"),
        5: ("Hội An",),
    }
    weather = WeatherService(
        "noncommercial",
        fetch_json=fetch,
        now=lambda: datetime(2026, 12, 14, tzinfo=timezone.utc),
    )
    sessions = SessionStore()
    app = create_app(
        service=SimpleNamespace(create_session=lambda: "route-fixture-thread"),
        visual_service=object(),
        session_store=sessions,
        weather_service=weather,
        require_auth=False,
    )
    client = TestClient(app, base_url="https://localhost")
    assert client.post("/api/session").status_code == 201
    sessions.get(client.cookies.get(COOKIE_NAME)).current_plan = plan
    response = client.get(
        "/api/weather", params={"plan_id": plan.plan_id, "revision": 1}
    )
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "ok"
    assert [
        [item["forecast"]["high_c"] for item in places]
        for places in report["places_by_date"].values()
    ] == [[21], [21], [18], [19, 18], [19]]
    assert (
        report["places_by_date"]["2026-12-15"][0]["location"]
        == "Hoa Lư (Ninh Bình), Việt Nam"
    )
    assert len(calls) == 8

    assert (
        route_weather_destinations(
            plan.model_copy(update={"destination": "Hà Nội, Việt Nam"})
        )
        is None
    )
    unknown = plan.model_copy(update={"entries": plan.entries[:-1]})
    fallback = weather.for_route(
        plan.start_date, plan.day_count, route_weather_destinations(unknown)
    )
    assert fallback["days"]["2026-12-18"]["status"] == "unresolved"
    assert "2026-12-18" not in fallback["places_by_date"]


def test_seven_day_route_maps_each_stop_date_to_city_forecast_or_unavailable():
    def stop(day, name, description):
        return {
            "id": f"day-{day}-{name}",
            "day_index": day,
            "start_time": "09:00",
            "end_time": "10:00",
            "place": {
                "place_id": f"place-{name}",
                "name": name,
                "description": description,
                "source_references": [
                    {
                        "source_id": "fixture",
                        "title": name,
                        "url": "https://example.test/source",
                    }
                ],
            },
        }

    plan = SightseeingPlan(
        plan_id="seven-day-weather-route",
        destination="Hà Nội → Ninh Bình → Đà Nẵng",
        start_date=date(2026, 12, 16),
        day_count=7,
        entries=[
            stop(1, "Hồ Hoàn Kiếm", "Hồ nằm tại trung tâm Hà Nội."),
            stop(2, "Văn Miếu", "Di tích lịch sử ở Hà Nội."),
            stop(3, "Tràng An", "Quần thể danh thắng ở Ninh Bình."),
            stop(4, "Tam Cốc", "Khu du lịch ở Ninh Bình."),
            stop(5, "Cầu Rồng", "Cây cầu nổi tiếng ở Đà Nẵng."),
            stop(6, "Bảo tàng Chăm", "Bảo tàng tại Đà Nẵng."),
            stop(7, "Bãi biển Mỹ Khê", "Bãi biển ở Đà Nẵng."),
        ],
    )
    route_by_day = route_weather_destinations(plan)
    assert route_by_day == {
        1: ("Hà Nội",),
        2: ("Hà Nội",),
        3: ("Ninh Bình",),
        4: ("Ninh Bình",),
        5: ("Đà Nẵng",),
        6: ("Đà Nẵng",),
        7: ("Đà Nẵng",),
    }

    now = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
    cities = {
        "Hà Nội": {
            "name": "Hà Nội",
            "latitude": 21.0245,
            "longitude": 105.8412,
            "feature_code": "PPLC",
            "population": 8_000_000,
        },
        "Hoa Lư": {
            "id": 1571968,
            "name": "Hoa Lư",
            "latitude": 20.25,
            "longitude": 105.97,
            "feature_code": "PPLA",
            "population": 319_125,
            "country_code": "VN",
        },
        "Đà Nẵng": {
            "name": "Đà Nẵng",
            "latitude": 16.06778,
            "longitude": 108.22083,
            "feature_code": "PPLA",
            "population": 1_276_000,
        },
    }
    forecast_by_latitude = {
        21.02: (["2026-12-16", "2026-12-17"], [25, 26]),
        20.25: (["2026-12-18"], [27]),
        16.07: (["2026-12-20"], [30]),
    }
    calls = []

    def fetch(url, params):
        calls.append((url, params))
        if "/search" in url:
            city = cities[params["name"]]
            return {
                "results": [
                    {
                        **city,
                        "timezone": "Asia/Ho_Chi_Minh",
                        "country": "Việt Nam",
                        "country_code": "VN",
                    }
                ]
            }
        dates, highs = forecast_by_latitude[round(params["latitude"], 2)]
        return {
            "daily": {
                "time": dates,
                "weather_code": [0] * len(dates),
                "temperature_2m_min": [high - 8 for high in highs],
                "temperature_2m_max": highs,
                "precipitation_probability_max": [0] * len(dates),
            }
        }

    weather = WeatherService("noncommercial", fetch_json=fetch, now=lambda: now)
    sessions = SessionStore()
    app = create_app(
        service=SimpleNamespace(create_session=lambda: "seven-day-weather-thread"),
        visual_service=object(),
        session_store=sessions,
        weather_service=weather,
        require_auth=False,
    )
    client = TestClient(app, base_url="https://localhost")
    assert client.post("/api/session").status_code == 201
    sessions.get(client.cookies.get(COOKIE_NAME)).current_plan = plan
    response = client.get(
        "/api/weather", params={"plan_id": plan.plan_id, "revision": 1}
    )
    assert response.status_code == 200
    report = response.json()
    expected = {
        "2026-12-16": ("Hà Nội, Việt Nam", "forecast", 25),
        "2026-12-17": ("Hà Nội, Việt Nam", "forecast", 26),
        "2026-12-18": ("Hoa Lư (Ninh Bình), Việt Nam", "forecast", 27),
        "2026-12-19": ("Hoa Lư (Ninh Bình), Việt Nam", "unavailable", None),
        "2026-12-20": ("Đà Nẵng, Việt Nam", "forecast", 30),
        "2026-12-21": ("Đà Nẵng, Việt Nam", "unavailable", None),
        "2026-12-22": ("Đà Nẵng, Việt Nam", "unavailable", None),
    }
    actual = {
        day: (
            places[0]["location"],
            places[0]["forecast"]["status"],
            places[0]["forecast"].get("high_c"),
        )
        for day, places in report["places_by_date"].items()
    }
    assert actual == expected
    assert report["days"] == {}
    assert len(calls) == 6
    assert all(
        params["forecast_days"] == 16 for url, params in calls if "/forecast" in url
    )


def test_committed_route_uses_structured_city_even_when_description_omits_it():
    by_day = [
        (1, "Hà Nội", "Văn Miếu Quốc Tử Giám", "Tham quan di tích."),
        (2, "Hà Nội", "Hồ Hoàn Kiếm", "Dạo quanh hồ."),
        (3, "Ninh Bình", "Tràng An", "Khám phá núi đá vôi."),
        (4, "Ninh Bình", "Cố đô Hoa Lư", "Thăm các đền thờ."),
        (4, "Ninh Bình", "Tam Cốc", "Đi thuyền ngắm hang."),
        (5, "Huế", "Lăng Khải Định", "Tham quan lăng."),
        (
            6,
            "Huế",
            "Điểm dừng tiếp theo",
            "Tiếp tục tham quan trước chuyến đi Đà Nẵng.",
        ),
        (7, "Đà Nẵng", "Bán đảo Sơn Trà", "Ngắm cảnh biển."),
    ]
    start = date(2026, 12, 16)
    plan = SightseeingPlan(
        plan_id="committed-weather-route",
        destination="Hà Nội, Ninh Bình, Huế, Đà Nẵng",
        start_date=start,
        day_count=7,
        entries=[
            {
                "id": f"visit-{i}",
                "day_index": day,
                "city": city,
                "start_time": "09:00" if i != 4 else "11:00",
                "end_time": "10:00" if i != 4 else "12:00",
                "place": {
                    "place_id": f"place-{i}",
                    "name": name,
                    "description": desc,
                    "source_references": [
                        {
                            "source_id": "fixture",
                            "title": name,
                            "url": "https://example.test",
                        }
                    ],
                },
            }
            for i, (day, city, name, desc) in enumerate(by_day)
        ],
    )
    city_lats = {"Hà Nội": 21, "Hoa Lư": 20, "Huế": 16.5, "Đà Nẵng": 16}
    geocoded = []

    def fetch(url, params):
        if "/search" in url:
            name = params["name"]
            geocoded.append(name)
            return {
                "results": [
                    {
                        "id": 1571968 if name == "Hoa Lư" else 1,
                        "name": name,
                        "feature_code": "PPLA",
                        "country_code": "VN",
                        "country": "Việt Nam",
                        "latitude": city_lats[name],
                        "longitude": 106,
                        "timezone": "Asia/Ho_Chi_Minh",
                    }
                ]
            }
        return {
            "daily": {
                "time": [f"2026-12-{day}" for day in range(16, 23)],
                "temperature_2m_max": [
                    30 - params["latitude"] + day for day in range(7)
                ],
            }
        }

    service = WeatherService(
        "noncommercial",
        fetch_json=fetch,
        now=lambda: datetime(2026, 12, 15, 12, tzinfo=timezone.utc),
    )
    sessions = SessionStore()
    client = TestClient(
        create_app(
            service=SimpleNamespace(create_session=lambda: "committed-weather"),
            visual_service=object(),
            session_store=sessions,
            weather_service=service,
            require_auth=False,
        ),
        base_url="https://localhost",
    )
    assert client.post("/api/session").status_code == 201
    sessions.get(client.cookies.get(COOKIE_NAME)).current_plan = plan
    response = client.get(
        "/api/weather", params={"plan_id": plan.plan_id, "revision": 1}
    )
    assert response.status_code == 200
    report = response.json()
    assert report["days"] == {}
    assert set(geocoded) == set(city_lats)
    assert len(geocoded) == 4
    dated = report["places_by_date"]
    assert list(dated) == [f"2026-12-{day}" for day in range(16, 23)]
    assert [places[0]["forecast"]["high_c"] for places in dated.values()] == [
        9,
        10,
        12,
        13,
        17.5,
        18.5,
        20,
    ]
    assert all(
        len(places) == 1 and places[0]["forecast"]["status"] == "forecast"
        for places in dated.values()
    )


def test_explicit_route_weather_keeps_city_qualifiers():
    plan = SightseeingPlan(
        plan_id="qualified-route",
        destination="Paris, France → London, United Kingdom",
        start_date=date(2026, 12, 16),
        day_count=2,
        entries=[
            {
                "id": "first",
                "day_index": 1,
                "city": "Paris, France",
                "start_time": "09:00",
                "end_time": "10:00",
                "place": {
                    "place_id": "louvre",
                    "name": "Louvre",
                    "description": "Louvre museum",
                    "source_references": [
                        {
                            "source_id": "fixture",
                            "title": "Louvre",
                            "url": "https://example.test/louvre",
                        }
                    ],
                },
            },
            {
                "id": "second",
                "day_index": 2,
                "city": "London, United Kingdom",
                "start_time": "09:00",
                "end_time": "10:00",
                "place": {
                    "place_id": "tate",
                    "name": "Tate Modern",
                    "description": "Tate Modern museum",
                    "source_references": [
                        {
                            "source_id": "fixture",
                            "title": "Tate Modern",
                            "url": "https://example.test/tate",
                        }
                    ],
                },
            },
        ],
    )
    assert route_weather_destinations(plan) == {
        1: ("Paris, France",),
        2: ("London, United Kingdom",),
    }
    other_city = plan.entries[0].model_copy(update={"city": "Paris, Texas"})
    plan.entries[0] = other_city
    assert route_weather_destinations(plan) == {2: ("London, United Kingdom",)}


@pytest.mark.parametrize("city_count", [7, 14])
def test_long_route_forecasts_every_scheduled_city_and_date(city_count):
    cities = (
        "Hà Nội",
        "Ninh Bình",
        "Huế",
        "Đà Nẵng",
        "Hội An",
        "Cần Thơ",
        "Đà Lạt",
        "Nha Trang",
        "Quy Nhơn",
        "Hạ Long",
        "Hải Phòng",
        "Cao Bằng",
        "Hà Giang",
        "Cà Mau",
    )[:city_count]
    start = date(2026, 12, 16)
    per_city = 14 // city_count
    visits = [
        (day, city, "09:00")
        for index, city in enumerate(cities)
        for day in range(per_city * index + 1, per_city * (index + 1) + 1)
    ]
    # Include two cities on the transfer day, with the last city newly visited.
    visits.append(((city_count - 1) * per_city + 1, cities[-2], "07:00"))
    plan = SightseeingPlan(
        plan_id="long-route",
        destination=" → ".join(cities),
        start_date=start,
        day_count=14,
        entries=[
            {
                "id": str(index),
                "day_index": day,
                "city": city,
                "start_time": slot,
                "end_time": "08:00" if slot == "07:00" else "10:00",
                "place": {
                    "place_id": f"visit-{index}",
                    "name": "Điểm tham quan",
                    "description": "Tham quan.",
                    "source_references": [
                        {
                            "source_id": "fixture",
                            "title": "Fixture",
                            "url": "https://example.test",
                        }
                    ],
                },
            }
            for index, (day, city, slot) in enumerate(reversed(visits))
        ],
    )
    labels = [city if city != "Ninh Bình" else "Hoa Lư" for city in cities]
    latitudes = {city: index + 10 for index, city in enumerate(labels)}
    queries = []

    def fetch(url, params):
        if "/search" in url:
            city = params["name"]
            queries.append(("geo", city))
            return {
                "results": [
                    {
                        "id": 1571968 if city == "Hoa Lư" else 1,
                        "name": "Ðà Lạt" if city == "Đà Lạt" else city,
                        "feature_code": "PPLA",
                        "country_code": "VN",
                        "latitude": latitudes[city],
                        "longitude": 106,
                        "timezone": "Asia/Ho_Chi_Minh",
                    }
                ]
            }
        queries.append(("forecast", params["latitude"]))
        return {
            "daily": {
                "time": [f"2026-12-{day}" for day in range(16, 30)],
                "temperature_2m_max": [params["latitude"] + i for i in range(14)],
            }
        }

    service = WeatherService(
        "noncommercial",
        fetch_json=fetch,
        now=lambda: datetime(2026, 12, 15, 13, tzinfo=timezone.utc),
    )
    sessions = SessionStore()
    client = TestClient(
        create_app(
            service=SimpleNamespace(create_session=lambda: "long-route-session"),
            visual_service=object(),
            session_store=sessions,
            weather_service=service,
            require_auth=False,
        ),
        base_url="https://localhost",
    )
    assert client.post("/api/session").status_code == 201
    sessions.get(client.cookies.get(COOKIE_NAME)).current_plan = plan
    response = client.get(
        "/api/weather", params={"plan_id": plan.plan_id, "revision": 1}
    )
    assert response.status_code == 200
    report = response.json()
    assert report["days"] == {}
    by_date = report["places_by_date"]
    assert list(by_date) == [f"2026-12-{day}" for day in range(16, 30)]
    expected = {}
    for day, city, _ in sorted(visits, key=lambda stop: (stop[0], stop[2])):
        label = "Hoa Lư" if city == "Ninh Bình" else city
        expected.setdefault(f"2026-12-{15 + day}", []).append(
            (label, latitudes[label] + day - 1)
        )
    actual = {
        day: [(p["location"], p["forecast"]["high_c"]) for p in stops]
        for day, stops in by_date.items()
    }
    assert all(
        p["forecast"]["status"] == "forecast"
        for stops in by_date.values()
        for p in stops
    )
    assert actual == {
        day: [
            (location if location != "Hoa Lư" else "Hoa Lư (Ninh Bình)", high)
            for location, high in stops
        ]
        for day, stops in expected.items()
    }
    assert sorted(city for kind, city in queries if kind == "geo") == sorted(labels)
    assert sorted(lat for kind, lat in queries if kind == "forecast") == list(
        range(10, 10 + city_count)
    )
