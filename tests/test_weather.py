from datetime import date, datetime, timezone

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
    assert calls[1][1]["forecast_days"] == 14
    assert "apikey" not in calls[1][1]
    late = service.for_itinerary("Hanoi, Vietnam", date(2026, 12, 28), 2)
    assert late["days"] == {
        "2026-12-28": {"status": "unavailable"},
        "2026-12-29": {"status": "too_far"},
    }
    assert len(calls) == 2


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
