from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from grounded_travel_planner.weather import WeatherService

CITY = {
    "name": "Hà Nội",
    "country": "Việt Nam",
    "feature_code": "PPLC",
    "latitude": 21.0245,
    "longitude": 105.8412,
    "timezone": "Asia/Ho_Chi_Minh",
}
NOW = datetime(2026, 12, 14, 18, tzinfo=timezone.utc)


def test_daily_weather_uses_destination_timezone_and_exact_dates():
    calls = []

    def fetch(url, params):
        calls.append((url, params))
        if "/search" in url:
            return {"results": [CITY]}
        return {
            "daily": {
                "time": ["2026-12-15", "2026-12-17"],
                "weather_code": [0, 63],
                "temperature_2m_min": [17.2, None],
                "temperature_2m_max": [24.5, 25],
                "precipitation_probability_max": [0, 72],
            }
        }

    service = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    report = service.for_itinerary("Hanoi, Vietnam", date(2026, 12, 14), 4)
    assert report["location"] == "Hà Nội, Việt Nam"
    assert report["days"] == {
        "2026-12-14": {"status": "past"},
        "2026-12-15": {
            "status": "forecast",
            "code": 0,
            "low_c": 17.2,
            "high_c": 24.5,
            "rain_max": 0,
        },
        "2026-12-16": {"status": "unavailable"},
        "2026-12-17": {
            "status": "forecast",
            "code": 63,
            "low_c": None,
            "high_c": 25,
            "rain_max": 72,
        },
    }
    assert calls[0][1]["name"] == "Hanoi, Vietnam"
    assert calls[1][1]["timezone"] == "Asia/Ho_Chi_Minh"
    assert calls[1][1]["forecast_days"] == 16
    assert "apikey" not in calls[1][1]
    late = service.for_itinerary("Hanoi, Vietnam", date(2026, 12, 28), 2)
    assert late["days"] == {
        "2026-12-28": {"status": "unavailable"},
        "2026-12-29": {"status": "unavailable"},
    }
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("zone", "now"),
    [
        ("Asia/Ho_Chi_Minh", datetime(2026, 12, 14, 23, 30, tzinfo=timezone.utc)),
        ("Pacific/Honolulu", datetime(2026, 12, 15, 0, 30, tzinfo=timezone.utc)),
    ],
)
def test_tomorrow_and_week_forecast_follow_destination_local_dates(zone, now):
    local_today = now.astimezone(ZoneInfo(zone)).date()
    first_trip_day = date.fromordinal(local_today.toordinal() + 1)
    provider_dates = [
        date.fromordinal(local_today.toordinal() + offset).isoformat()
        for offset in range(16)
    ]
    calls = []

    def fetch(url, params):
        calls.append(params)
        if "/search" in url:
            return {"results": [{**CITY, "timezone": zone}]}
        return {
            "daily": {
                "time": provider_dates,
                "weather_code": [0] * 16,
                "temperature_2m_min": [10] * 16,
                "temperature_2m_max": [20] * 16,
                "precipitation_probability_max": [0] * 16,
            }
        }

    service = WeatherService("noncommercial", fetch_json=fetch, now=lambda: now)
    tomorrow = service.for_itinerary("Hà Nội", first_trip_day, 1)
    week = service.for_itinerary("Hà Nội", first_trip_day, 7)

    assert tomorrow["days"][first_trip_day.isoformat()]["status"] == "forecast"
    assert all(day["status"] == "forecast" for day in week["days"].values())
    assert calls[1]["forecast_days"] == 16


@pytest.mark.parametrize("days_ahead", [7, 14])
def test_forecast_horizon_keeps_available_later_trip_days(days_ahead):
    local_today = NOW.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    first_trip_day = date.fromordinal(local_today.toordinal() + days_ahead)
    provider_dates = [
        date.fromordinal(local_today.toordinal() + offset).isoformat()
        for offset in range(16)
    ]

    def fetch(url, _params):
        if "/search" in url:
            return {"results": [CITY]}
        return {
            "daily": {
                "time": provider_dates,
                "weather_code": [0] * 16,
                "temperature_2m_min": [10] * 16,
                "temperature_2m_max": [20] * 16,
                "precipitation_probability_max": [0] * 16,
            }
        }

    service = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    report = service.for_itinerary("Hà Nội", first_trip_day, 7)
    forecast_days = [
        day for day in report["days"].values() if day["status"] == "forecast"
    ]
    expected = min(7, 16 - days_ahead)
    assert len(forecast_days) == expected
    assert all(
        day["status"] == "too_far" for day in list(report["days"].values())[expected:]
    )


def test_disabled_or_clearly_outside_window_never_calls_provider():
    def fetch(*args):
        raise AssertionError("Forecast provider must not be called")

    no_key = WeatherService("commercial", fetch_json=fetch, now=lambda: NOW)
    assert no_key.for_itinerary("Hà Nội", date(2026, 12, 15), 1)["status"] == "disabled"

    weather = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    past = weather.for_itinerary("Hà Nội", date(2026, 12, 1), 2)
    far = weather.for_itinerary("Hà Nội", date(2027, 1, 1), 2)
    assert [day["status"] for day in past["days"].values()] == ["past", "past"]
    assert [day["status"] for day in far["days"].values()] == ["too_far", "too_far"]
    assert (
        weather.for_itinerary("https://example.test", date(2026, 12, 15), 1)["status"]
        == "unresolved"
    )


def test_ambiguous_names_are_not_guessed():
    def fetch(url, params):
        assert "/search" in url
        return {"results": [CITY, {**CITY, "latitude": 20}]}

    weather = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    assert weather.for_itinerary("Hà Nội", date(2026, 12, 15), 1) == {
        "status": "unresolved",
        "days": {},
    }


def test_paid_mode_has_no_free_fallback_and_caches_provider_failure():
    urls = []

    def fetch(url, params):
        urls.append(url)
        assert params["apikey"] == "fixture-key"
        if "/search" in url:
            return {"results": [CITY]}
        raise TimeoutError

    weather = WeatherService(
        "commercial", "fixture-key", fetch_json=fetch, now=lambda: NOW
    )
    for _ in range(2):
        assert weather.for_itinerary("Hà Nội", date(2026, 12, 15), 1)["status"] == (
            "unavailable"
        )
    assert urls == [
        "https://customer-geocoding-api.open-meteo.com/v1/search",
        "https://customer-api.open-meteo.com/v1/forecast",
    ]


@pytest.mark.parametrize(
    ("value", "key", "enabled"),
    [
        (None, None, True),
        ("", None, False),
        ("off", None, False),
        (" NONCOMMERCIAL ", None, True),
        ("commercial", None, False),
        ("commercial", "fixture-key", True),
    ],
)
def test_environment_weather_mode_defaults_only_when_unset(
    monkeypatch, value, key, enabled
):
    monkeypatch.delenv("GTP_WEATHER_MODE", raising=False)
    monkeypatch.delenv("GTP_OPEN_METEO_API_KEY", raising=False)
    if value is not None:
        monkeypatch.setenv("GTP_WEATHER_MODE", value)
    if key is not None:
        monkeypatch.setenv("GTP_OPEN_METEO_API_KEY", key)
    assert WeatherService.from_environment().enabled is enabled


@pytest.mark.parametrize(
    "destination",
    ["Đà Nẵng", "Da Nang", "Thành phố Đà Nẵng", "TP. Đà Nẵng", "Da Nang, Vietnam"],
)
def test_da_nang_city_not_confused_with_da_nang_villages(destination):
    coastal_city = {
        **CITY,
        "name": "Đà Nẵng",
        "feature_code": "PPLA",
        "population": 1_276_000,
        "latitude": 16.06778,
        "longitude": 108.22083,
    }
    village = {
        **coastal_city,
        "name": "Đa Năng",
        "feature_code": "PPL",
        "population": None,
        "latitude": 21.7,
    }

    def fetch(url, params):
        if "/search" in url:
            assert params["name"] in {"Đà Nẵng", "Da Nang", "Da Nang, Vietnam"}
            return {
                "results": [
                    village,
                    {**village, "latitude": 16.9},
                    {**coastal_city, "feature_code": "ADM1", "latitude": 16.1},
                    coastal_city,
                ]
            }
        assert params["latitude"] == coastal_city["latitude"]
        assert params["longitude"] == coastal_city["longitude"]
        return {"daily": {"time": ["2026-12-15"], "temperature_2m_max": [26]}}

    weather = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    result = weather.for_itinerary(destination, date(2026, 12, 15), 1)
    assert result["location"] == "Đà Nẵng, Việt Nam"
    assert result["days"]["2026-12-15"]["high_c"] == 26


@pytest.mark.parametrize("other_code", ["PPLA", "PPL"])
def test_unaccented_search_does_not_guess_between_comparable_places(other_code):
    city = {**CITY, "feature_code": "PPLA", "population": 300_000}
    second = {**city, "latitude": 20, "feature_code": other_code, "population": 70_000}

    def fetch(url, params):
        assert "/search" in url
        return {"results": [city, second]}

    weather = WeatherService("noncommercial", fetch_json=fetch, now=lambda: NOW)
    assert weather.for_itinerary("Ha Noi", date(2026, 12, 15), 1)["status"] == (
        "unresolved"
    )


@pytest.mark.parametrize(
    "destination,country,query,latitude",
    [
        ("Sài Gòn", "VN", "Ho Chi Minh City", 10.82302),
        ("Sai Gon", "VN", "Ho Chi Minh City", 10.82302),
        ("Sài Gòn, Việt Nam", "VN", "Ho Chi Minh City", 10.82302),
        ("TP. Hồ Chí Minh", "VN", "Ho Chi Minh City", 10.82302),
        ("Ho Chi Minh City", "VN", "Ho Chi Minh City", 10.82302),
        ("Sài Gòn, Hong Kong", "HK", "Sài Gòn, Hong Kong", 22.38333),
    ],
)
def test_saigon_weather_uses_the_intended_country(
    destination, country, query, latitude
):
    vietnam = {
        "id": 1566083,
        "name": "Thành phố Hồ Chí Minh",
        "country": "Việt Nam",
        "country_code": "VN",
        "feature_code": "PPL",
        "latitude": 10.82302,
        "longitude": 106.62965,
        "timezone": "Asia/Ho_Chi_Minh",
    }
    hong_kong = {
        "id": 1819050,
        "name": "Sài Gòn",
        "country": "Hong Kong",
        "country_code": "HK",
        "feature_code": "PPLA",
        "latitude": 22.38333,
        "longitude": 114.26667,
        "timezone": "Asia/Hong_Kong",
    }

    def fetch(url, params):
        if "/search" in url:
            assert params["name"] == query
            if country == "HK":
                assert "countryCode" not in params
                return {"results": [hong_kong]}
            assert params["countryCode"] == "VN"
            # Discard the exact-looking result even if the provider ignores the filter.
            return {"results": [hong_kong, vietnam]}
        assert params["latitude"] == latitude
        return {
            "daily": {
                "time": ["2026-12-16"],
                "temperature_2m_min": [25.6 if country == "VN" else 13.4],
                "temperature_2m_max": [35.3 if country == "VN" else 20.2],
            }
        }

    service = WeatherService(
        "noncommercial",
        fetch_json=fetch,
        now=lambda: datetime(2026, 12, 15, 14, tzinfo=timezone.utc),
    )
    day = date(2026, 12, 16)
    report = service.for_itinerary(destination, day, 1)
    assert report["location"].endswith(
        vietnam["country"] if country == "VN" else hong_kong["country"]
    )
    assert report["days"][day.isoformat()]["low_c"] == (
        25.6 if country == "VN" else 13.4
    )
