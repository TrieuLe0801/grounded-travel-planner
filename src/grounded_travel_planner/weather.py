"""Optional daily forecast for a committed city itinerary, outside the agent graph."""

from __future__ import annotations

import json
import os
import re
from collections import OrderedDict, deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Any
from unicodedata import combining, normalize
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from grounded_travel_planner.contracts import SightseeingPlan

# Open-Meteo Forecast API supports up to 16 daily forecast dates, including
# the provider's current local date.
_HORIZON = 16
_ROUTE_SEPARATOR = re.compile(r"[;/→]|->|\s+[-–—]\s+")
_VIETNAM = {"vietnam", "vn"}
_DAILY_FIELDS = (
    "weather_code",
    "temperature_2m_min",
    "temperature_2m_max",
    "precipitation_probability_max",
)
_CITY_FEATURE = re.compile(r"PPL(?:C|A[2-5]?)?")
_VI_CITY_PREFIX = re.compile(r"^(?:thành phố|thanh pho|tp\.?) ", re.IGNORECASE)
_ALIASES = {
    "hcm": "ho chi minh city",
    "hochiminh": "ho chi minh city",
    "tphcm": "ho chi minh city",
    "saigon": "ho chi minh city",
    "thanhphohochiminh": "ho chi minh city",
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch_json(url: str, params: dict[str, Any]) -> dict:
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={
            "Accept": "application/json",
            "User-Agent": "CitedTrip (+https://citedtrip.app)",
        },
    )
    with build_opener(_NoRedirect()).open(request, timeout=3) as response:
        result = json.loads(response.read(256_001))
    if not isinstance(result, dict):
        raise TypeError("Unexpected weather response")
    return result


def _place_key(name: str) -> str:
    folded = normalize("NFKD", name.casefold().replace("đ", "d"))
    key = "".join(char for char in folded if char.isalnum())
    return "".join(_ALIASES.get(key, key).split())


def _city_query(destination: str) -> str | None:
    # Only a conventional place label, never the full trip prompt or itinerary.
    parts = [
        " ".join(part.split()) for part in normalize("NFC", destination).split(",")
    ]
    if not 1 <= len(parts) <= 2:
        return None
    if any(
        not 2 <= len(part) <= 70
        or not all(char.isalpha() or char in " .-'’" for char in part)
        for part in parts
    ):
        return None
    parts[0] = _VI_CITY_PREFIX.sub("", parts[0], count=1)
    return ", ".join(parts) if len(parts[0]) >= 2 else None


def _mention_words(value: str, *, fold: bool = False) -> str:
    value = normalize("NFC", value.casefold())
    if fold:
        value = normalize("NFKD", value.replace("đ", "d"))
        value = "".join(ch for ch in value if not combining(ch))
    return " " + " ".join(re.findall(r"[^\W_]+", value)) + " "


def route_weather_destinations(
    plan: SightseeingPlan,
) -> dict[int, tuple[str, ...]] | None:
    """Use committed city labels, falling back to mentions for older plans."""
    parts = _ROUTE_SEPARATOR.split(plan.destination)
    if len(parts) == 1:
        parts = plan.destination.split(",")
    labels = [_city_query(part.strip()) for part in parts]
    cities: dict[str, str] = {}
    for label in labels:
        if label and _place_key(label) not in _VIETNAM:
            cities.setdefault(_place_key(label), label)
    if len(cities) < 2:
        return None

    def match(value: str) -> list[str]:
        exact = _mention_words(value)
        found = [city for city in cities.values() if _mention_words(city) in exact]
        if found:
            return found
        folded = _mention_words(value, fold=True)
        return [
            city
            for city in cities.values()
            if _mention_words(city, fold=True) in folded
        ]

    per_day: dict[int, list[str]] = {}
    for entry in sorted(
        plan.entries, key=lambda stop: (stop.day_index, stop.start_time, stop.id)
    ):
        if entry.city is not None:
            # The planner has already assigned the city for this stop. Only
            # accept an exact normalized route label, not arbitrary model text.
            city = cities.get(_place_key(_city_query(entry.city) or ""))
            matches = [city] if city is not None else []
        else:
            matches = match(entry.place.name) or match(entry.place.description)
        if len(matches) == 1:
            selected = per_day.setdefault(entry.day_index, [])
            if matches[0] not in selected:
                selected.append(matches[0])
    # One comma can also mean "Paris, France" or "Portland, Oregon".
    matched = {city for group in per_day.values() for city in group}
    if (
        len(parts) == 2
        and not _ROUTE_SEPARATOR.search(plan.destination)
        and len(matched) != 2
    ):
        return None
    return {day: tuple(places) for day, places in per_day.items()}


def _number(value: object, lower: float, upper: float) -> float | int | None:
    if type(value) in (float, int) and lower <= value <= upper:
        return value
    return None


class WeatherService:
    def __init__(
        self,
        mode: str = "",
        api_key: str = "",
        *,
        fetch_json: Callable = _fetch_json,
        now: Callable = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._key = api_key
        self.enabled = mode == "noncommercial" or (
            mode == "commercial" and bool(api_key)
        )
        prefix = "customer-" if mode == "commercial" else ""
        self._geo = f"https://{prefix}geocoding-api.open-meteo.com/v1/search"
        self._forecast = f"https://{prefix}api.open-meteo.com/v1/forecast"
        self._fetch = fetch_json
        self._now = now
        self._lock = Lock()
        self._parallel = BoundedSemaphore(4)
        self._calls: deque[float] = deque()
        self._cache: OrderedDict[tuple, tuple[float, tuple]] = OrderedDict()
        self._inflight: set[tuple] = set()

    @classmethod
    def from_environment(cls) -> WeatherService:
        return cls(
            os.getenv("GTP_WEATHER_MODE", "noncommercial").strip().casefold(),
            os.getenv("GTP_OPEN_METEO_API_KEY", "").strip(),
        )

    def _request(self, url: str, **params: Any) -> dict:
        with self._lock:
            now = monotonic()
            while self._calls and now - self._calls[0] >= 60:
                self._calls.popleft()
            if len(self._calls) >= 40:
                raise ValueError("Weather request budget reached")
            self._calls.append(now)
        if url.startswith("https://customer-"):
            params["apikey"] = self._key
        return self._fetch(url, params)

    def _resolve(self, query: str) -> tuple:
        name, _, qualifier = query.partition(",")
        key = _place_key(name)
        vietnam_context = not qualifier or _place_key(qualifier) in _VIETNAM
        ninh_binh = key == "ninhbinh" and vietnam_context
        ho_chi_minh = key == "hochiminhcity" and vietnam_context
        if ninh_binh:
            # GeoNames now indexes the former Ninh Bình city centre as Hoa Lư.
            name = query = "Hoa Lư"
        elif ho_chi_minh:
            # The localized name “Sài Gòn” also exists in Hong Kong. Resolve
            # the Vietnamese alias to the canonical city before geocoding.
            name = query = "Ho Chi Minh City"
        filters = {"countryCode": "VN"} if ninh_binh or ho_chi_minh else {}
        candidates = self._request(
            self._geo, name=query, count=20, language="vi", **filters
        )
        matches = {}
        exact_points = set()
        for item in candidates.get("results", []):
            if not isinstance(item, dict):
                continue
            if ho_chi_minh and item.get("country_code") != "VN":
                continue
            label = item.get("name")
            country = item.get("country")
            expected_name = name
            if isinstance(label, str) and item.get("country_code") == "VN":
                # Some GeoNames labels use Latin Eth instead of Vietnamese Đ.
                label = label.replace("Ð", "Đ").replace("ð", "đ")
                expected_name = name.replace("Ð", "Đ").replace("ð", "đ")
            code = item.get("feature_code")
            latitude = _number(item.get("latitude"), -90, 90)
            longitude = _number(item.get("longitude"), -180, 180)
            zone = item.get("timezone")
            if (
                not isinstance(label, str)
                or _place_key(label) != _place_key(expected_name)
                or not isinstance(code, str)
                or not _CITY_FEATURE.fullmatch(code)
                or latitude is None
                or longitude is None
                or not isinstance(zone, str)
            ):
                continue
            if ninh_binh:
                if item.get("id") != 1571968 or item.get("country_code") != "VN":
                    continue
                label = "Hoa Lư (Ninh Bình)"
            point = (round(latitude, 2), round(longitude, 2), zone)
            exact = (
                ninh_binh
                or normalize("NFC", label).casefold() == expected_name.casefold()
            )
            if point not in matches or (exact and point not in exact_points):
                full_label = ", ".join(
                    x for x in (label, country) if isinstance(x, str)
                )
                matches[point] = (
                    (latitude, longitude, zone, full_label),
                    code,
                    _number(item.get("population"), 0, 10_000_000_000),
                    item.get("country_code") or country,
                )
            if exact:
                exact_points.add(point)

        eligible = [matches[p] for p in exact_points] or list(matches.values())
        if len(eligible) != 1:
            # A city can share its exact name with small settlements in the same
            # country. Never use provider order or guess between comparable cities.
            large = [item for item in eligible if (item[2] or 0) >= 30_000]
            if len(large) != 1:
                return ("unresolved", None, None, {})
            center = large[0]
            population = center[2]
            if not center[3] or any(
                country_key != center[3]
                or code != "PPL"
                or (size is not None and size * 10 >= population)
                for result, code, size, country_key in eligible
                if result != center[0]
            ):
                return ("unresolved", None, None, {})
            eligible = large
        latitude, longitude, zone, label = eligible[0][0]
        payload = self._request(
            self._forecast,
            latitude=latitude,
            longitude=longitude,
            timezone=zone,
            forecast_days=_HORIZON,
            daily=",".join(_DAILY_FIELDS),
        )["daily"]
        values = {}
        for index, day in enumerate(payload["time"]):
            data = [
                payload[field][index] if index < len(payload.get(field, [])) else None
                for field in _DAILY_FIELDS
            ]
            code = _number(data[0], 0, 99)
            low = _number(data[1], -100, 80)
            high = _number(data[2], -100, 80)
            rain = _number(data[3], 0, 100)
            if type(code) is not int:
                code = None
            if low is not None and high is not None and low > high:
                low = high = None
            if any(value is not None for value in (code, low, high, rain)):
                values[day] = {
                    "code": code,
                    "low_c": low,
                    "high_c": high,
                    "rain_max": rain,
                }
        return ("ok", label, zone, values)

    def _cached_forecast(self, query: str) -> tuple:
        key = (query.casefold(), self._now().date())
        unavailable = ("unavailable", None, None, {})
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None and cached[0] > monotonic():
                self._cache.move_to_end(key)
                return cached[1]
            if key in self._inflight or not self._parallel.acquire(blocking=False):
                return unavailable
            self._inflight.add(key)
        try:
            try:
                result = self._resolve(query)
            except (OSError, ValueError, TypeError, KeyError, IndexError):
                result = unavailable
            with self._lock:
                ttl = 1800 if result[0] == "ok" else 120
                self._cache[key] = (monotonic() + ttl, result)
                self._cache.move_to_end(key)
                if len(self._cache) > 256:
                    self._cache.popitem(last=False)
            return result
        finally:
            with self._lock:
                self._inflight.remove(key)
                self._parallel.release()

    def for_route(
        self,
        start_date: date,
        day_count: int,
        destinations: dict[int, tuple[str, ...]],
    ) -> dict:
        if not self.enabled:
            return {"status": "disabled", "days": {}}
        # Try every distinct scheduled city. The worker pool and shared
        # request budget bound work without cutting the itinerary short.
        cities = list(
            dict.fromkeys(
                city
                for day in range(1, day_count + 1)
                for city in destinations.get(day, ())
            )
        )
        with ThreadPoolExecutor(max_workers=3) as executor:
            reports = dict(
                zip(
                    cities,
                    executor.map(
                        lambda city: self.for_itinerary(city, start_date, day_count),
                        cities,
                    ),
                )
            )
        days = {}
        places = {}
        for offset in range(
            min(day_count, date.max.toordinal() - start_date.toordinal() + 1)
        ):
            iso = date.fromordinal(start_date.toordinal() + offset).isoformat()
            daily = []
            for city in destinations.get(offset + 1, ()):
                report = reports[city]
                daily.append(
                    {
                        "location": report.get("location", city),
                        "forecast": report["days"].get(
                            iso, {"status": report["status"]}
                        ),
                    }
                )
            if daily:
                places[iso] = daily
            else:
                days[iso] = {"status": "unresolved"}
        return {"status": "ok", "days": days, "places_by_date": places}

    def for_itinerary(self, destination: str, start_date: date, day_count: int) -> dict:
        if not self.enabled:
            return {"status": "disabled", "days": {}}
        today = self._now().date()
        ordinals = range(
            start_date.toordinal(),
            min(start_date.toordinal() + day_count, date.max.toordinal() + 1),
        )
        dates = [date.fromordinal(day) for day in ordinals]
        days = {}
        if not dates:
            return {"status": "unavailable", "days": days}
        # At UTC midnight destination dates can differ by a day either way.
        if (dates[-1] - today).days < -1:
            return {
                "status": "ok",
                "days": {day.isoformat(): {"status": "past"} for day in dates},
            }
        if (dates[0] - today).days > _HORIZON:
            return {
                "status": "ok",
                "days": {day.isoformat(): {"status": "too_far"} for day in dates},
            }
        query = _city_query(destination)
        if query is None:
            return {"status": "unresolved", "days": {}}
        status, location, zone, forecasts = self._cached_forecast(query)
        if status != "ok":
            return {"status": status, "days": {}}
        try:
            local_today = self._now().astimezone(ZoneInfo(zone)).date()
        except (ValueError, ZoneInfoNotFoundError):
            return {"status": "unavailable", "days": {}}
        for day in dates:
            iso = day.isoformat()
            offset = (day - local_today).days
            if offset < 0:
                days[iso] = {"status": "past"}
            elif offset >= _HORIZON:
                days[iso] = {"status": "too_far"}
            elif iso in forecasts:
                days[iso] = {"status": "forecast", **forecasts[iso]}
            else:
                days[iso] = {"status": "unavailable"}
        return {"status": "ok", "location": location, "days": days}
