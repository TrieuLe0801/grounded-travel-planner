from datetime import date, datetime, timezone
from types import SimpleNamespace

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
