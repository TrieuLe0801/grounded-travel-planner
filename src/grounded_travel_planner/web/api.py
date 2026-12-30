"""Thin HTTP adapter that keeps itinerary state in one browser session only."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Literal, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from grounded_travel_planner.auth import (
    AUTH_COOKIE_NAME,
    AUTH_PENDING_COOKIE_NAME,
    AUTH_REMEMBER_COOKIE_SECONDS,
    AccessChangeConflict,
    AccountLinkConflict,
    AccountLinkRequired,
    AccountNotFound,
    Auth0ManagementApi,
    Auth0ManagementError,
    Auth0OidcProvider,
    Auth0UserDeleter,
    AuthenticatedUser,
    AuthError,
    AuthRepository,
    OidcProvider,
    PendingLoginCodec,
    PostgresAuthRepository,
    safe_return_to,
)
from grounded_travel_planner.contracts import (
    AgentResponse,
    ConversationTurn,
    SightseeingPlan,
    TripRequest,
)
from grounded_travel_planner.conversation import (
    MAX_CONVERSATION_TURNS,
    MAX_SESSION_SUMMARY,
)
from grounded_travel_planner.i18n import Language, localized, localized_issue_message
from grounded_travel_planner.provider_budget import (
    ProviderBudgetExceeded,
    ProviderCallBudget,
    default_provider_budget,
)
from grounded_travel_planner.runtime_settings import (
    AgentModelSettings,
    RuntimeAgentSettings,
)
from grounded_travel_planner.saved_tours import (
    LIST_LIMIT,
    InvalidSavedTourCursor,
    SavedTour,
    SavedTourError,
    SavedTourPage,
    SavedTourRepository,
)
from grounded_travel_planner.service import TravelPlannerService
from grounded_travel_planner.ui.graph_diagram import compiled_graph_svg
from grounded_travel_planner.ui.turn_runner import (
    PendingTurn,
    TurnCapacityExceeded,
    TurnRunner,
)
from grounded_travel_planner.usage import UsageError, UsageRepository
from grounded_travel_planner.visuals import VisualEnrichmentService
from grounded_travel_planner.weather import WeatherService, route_weather_destinations
from grounded_travel_planner.web.admin_usage_controls import AdminUsageControls
from grounded_travel_planner.web.guest_limits import (
    GuestLimitExceeded,
    GuestLimits,
    GuestTurnAdmission,
)
from grounded_travel_planner.web.turn_rate_limit import (
    TurnQuotaReservation,
    TurnRateLimiter,
    TurnRateLimitExceeded,
)

COOKIE_NAME = "gtp_session"
SAVED_TOURS_OWNER_COOKIE_NAME = "gtp_saved_tours_owner"
SAVED_TOURS_OWNER_MAX_AGE = 365 * 24 * 60 * 60
AUTH_DATABASE_PATH = Path(
    os.getenv("GTP_AUTH_DB_PATH", Path.cwd() / ".local" / "auth.sqlite")
)
DEFAULT_SAVED_TOURS_DATABASE_PATH = Path(
    os.getenv("GTP_SAVED_TOURS_DB_PATH", Path.cwd() / ".local" / "saved_tours.sqlite")
)
DEFAULT_MAX_SESSIONS = 1024
DEFAULT_SESSION_IDLE_SECONDS = 60 * 60
MAX_REQUEST_BODY_BYTES = 64 * 1024
logger = logging.getLogger(__name__)
FRONTEND_DIST = Path(
    os.getenv("GTP_FRONTEND_DIST", Path.cwd() / "frontend" / "dist")
).resolve()


def _auth_login_failure_redirect(return_to: str | None) -> RedirectResponse:
    """Return to the landing page with a safe, localized sign-in error."""

    try:
        target = safe_return_to(return_to)
    except AuthError:
        target = "/"
    parsed = urlsplit(target)
    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if key != "auth_error"
    ]
    query.append(("auth_error", "login_start_failed"))
    location = urlunsplit(
        ("", "", parsed.path or "/", urlencode(query), parsed.fragment)
    )
    return RedirectResponse(location, status_code=303)


class TurnInput(BaseModel):
    """HTTP payload for either a new itinerary or a chat turn."""

    message: str = Field(min_length=1, max_length=4000)
    request: TripRequest | None = None
    replace_plan: bool = False


class EditableCopyInput(BaseModel):
    current_plan_id: str | None
    current_revision: int | None


class LanguageInput(BaseModel):
    language: Literal["vi", "en"]


class AccessInput(BaseModel):
    access_status: Literal["active", "blocked"]


class RuntimeAgentSettingsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    coordinator: AgentModelSettings
    planner: AgentModelSettings
    chat: AgentModelSettings


class AdminUsageControlsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    max_sessions_per_network: int = Field(ge=1, le=1000)
    max_turns_per_network: int = Field(ge=1, le=10000)
    max_turns_per_session: int = Field(ge=1, le=100)
    daily_token_limit: int = Field(ge=1, le=10_000_000_000)
    monthly_token_limit: int = Field(ge=1, le=100_000_000_000)
    daily_tavily_limit: int = Field(ge=1, le=10_000_000)
    monthly_tavily_limit: int = Field(ge=1, le=100_000_000)
    daily_brave_limit: int = Field(ge=1, le=10_000_000)
    monthly_brave_limit: int = Field(ge=1, le=100_000_000)


@dataclass
class WebSession:
    """Volatile state keyed only by an opaque HttpOnly browser cookie."""

    thread_id: str
    owner_user_id: str | None = None
    guest_csrf_token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    guest_trial_id: str = field(default_factory=lambda: secrets.token_hex(16))
    language: Language = "vi"
    current_plan: SightseeingPlan | None = None
    pending: PendingTurn | None = None
    replacement_message: str | None = None
    response: AgentResponse | None = None
    conversation: list[ConversationTurn] = field(default_factory=list)
    session_summary: str = ""
    last_accessed: float = 0.0
    lock: Lock = field(default_factory=Lock)


class SessionCapacityExceeded(RuntimeError):
    """Raised when volatile session capacity is exhausted."""


class RequestBodyLimitMiddleware:
    """Buffer only bounded request bodies before passing them to FastAPI."""

    def __init__(self, app: object, max_bytes: int = MAX_REQUEST_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)  # type: ignore[operator]
            return
        raw_length = dict(scope.get("headers", [])).get(b"content-length")
        if raw_length is not None:
            try:
                if int(raw_length) > self.max_bytes:
                    await self._reject(scope, receive, send)
                    return
            except ValueError:
                await self._reject(scope, receive, send)
                return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > self.max_bytes:
                await self._reject(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        replayed = False

        async def replay() -> dict:
            nonlocal replayed
            if replayed:
                return {"type": "http.request", "body": b"", "more_body": False}
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)  # type: ignore[operator]

    async def _reject(self, scope: dict, receive: Callable, send: Callable) -> None:
        from starlette.responses import JSONResponse

        response = JSONResponse(
            {"detail": "Request body is too large."}, status_code=413
        )
        await response(scope, receive, send)


class SessionStore:
    """Small in-memory store; replacing the process intentionally clears it."""

    def __init__(
        self,
        *,
        max_sessions: int = DEFAULT_MAX_SESSIONS,
        idle_seconds: float = DEFAULT_SESSION_IDLE_SECONDS,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if max_sessions < 1:
            raise ValueError("max_sessions must be positive")
        if idle_seconds <= 0:
            raise ValueError("idle_seconds must be positive")
        self._max_sessions = max_sessions
        self._idle_seconds = idle_seconds
        self._clock = clock
        self._sessions: dict[str, WebSession] = {}
        self._lock = Lock()

    def create(
        self, service: TravelPlannerService, owner_user_id: str | None = None
    ) -> tuple[str, WebSession]:
        with self._lock:
            now = self._clock()
            self._evict_idle(now)
            if len(self._sessions) >= self._max_sessions:
                raise SessionCapacityExceeded("The session capacity is exhausted.")
            session_id = uuid4().hex
            session = WebSession(
                thread_id=service.create_session(),
                owner_user_id=owner_user_id,
                last_accessed=now,
            )
            self._sessions[session_id] = session
        return session_id, session

    def replace(
        self,
        session_id: str | None,
        service: TravelPlannerService,
        owner_user_id: str | None = None,
    ) -> tuple[str, WebSession]:
        """Create a reset session while removing its predecessor atomically."""

        with self._lock:
            now = self._clock()
            self._evict_idle(now)
            previous = self._sessions.get(session_id) if session_id else None
            if previous is None and len(self._sessions) >= self._max_sessions:
                raise SessionCapacityExceeded("The session capacity is exhausted.")
            language: Language = "vi"
            guest_trial_id = secrets.token_hex(16)
            if previous is not None:
                with previous.lock:
                    language = previous.language
                    guest_trial_id = previous.guest_trial_id
            replacement = WebSession(
                thread_id=service.create_session(),
                owner_user_id=owner_user_id,
                language=language,
                guest_trial_id=guest_trial_id,
                last_accessed=now,
            )
            replacement_id = uuid4().hex
            if session_id:
                self._sessions.pop(session_id, None)
            self._sessions[replacement_id] = replacement
        return replacement_id, replacement

    def bind_or_replace(
        self, session_id: str | None, service: TravelPlannerService, owner_user_id: str
    ) -> tuple[str, WebSession]:
        """Bind a legacy session to its verified owner or replace another owner's."""

        with self._lock:
            now = self._clock()
            self._evict_idle(now)
            existing = self._sessions.get(session_id) if session_id else None
            if existing is None:
                if len(self._sessions) >= self._max_sessions:
                    raise SessionCapacityExceeded("The session capacity is exhausted.")
                replacement_id = uuid4().hex
                replacement = WebSession(
                    thread_id=service.create_session(),
                    owner_user_id=owner_user_id,
                    last_accessed=now,
                )
                self._sessions[replacement_id] = replacement
                return replacement_id, replacement
            with existing.lock:
                if existing.owner_user_id in {None, owner_user_id}:
                    existing.owner_user_id = owner_user_id
                    existing.last_accessed = now
                    return session_id or "", existing
            replacement_id = uuid4().hex
            replacement = WebSession(
                thread_id=service.create_session(),
                owner_user_id=owner_user_id,
                last_accessed=now,
            )
            if session_id:
                self._sessions.pop(session_id, None)
            self._sessions[replacement_id] = replacement
            return replacement_id, replacement

    def discard(self, session_id: str | None, owner_user_id: str) -> None:
        """Remove only a session owned by the account that is logging out."""

        if not session_id:
            return
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                return
            with session.lock:
                if session.owner_user_id == owner_user_id:
                    self._sessions.pop(session_id, None)

    def discard_owner(self, owner_user_id: str) -> None:
        """Discard all volatile sessions owned by a blocked account."""

        with self._lock:
            for session_id, session in list(self._sessions.items()):
                with session.lock:
                    if session.owner_user_id == owner_user_id:
                        self._sessions.pop(session_id, None)

    def get(self, session_id: str | None) -> WebSession:
        if not session_id:
            raise HTTPException(status_code=401, detail="Hãy bắt đầu một phiên mới.")
        with self._lock:
            now = self._clock()
            self._evict_idle(now)
            session = self._sessions.get(session_id)
            if session is not None:
                session.last_accessed = now
        if session is None:
            raise HTTPException(
                status_code=401, detail="Phiên đã hết hạn. Hãy tạo lại lịch."
            )
        return session

    @property
    def session_count(self) -> int:
        """Return retained session count after lazy expiry for diagnostics and tests."""

        with self._lock:
            self._evict_idle(self._clock())
            return len(self._sessions)

    def _evict_idle(self, now: float) -> None:
        expired_ids: list[str] = []
        for session_id, session in self._sessions.items():
            if now - session.last_accessed <= self._idle_seconds:
                continue
            with session.lock:
                if session.pending is None or session.pending.future.done():
                    expired_ids.append(session_id)
        for session_id in expired_ids:
            self._sessions.pop(session_id, None)


def _response_payload(
    response: AgentResponse | None, language: Language
) -> dict[str, object] | None:
    if response is None:
        return None
    payload = response.model_dump(mode="json")
    missing_days = {
        match[1]
        for issue in response.validation_issues
        if issue.code == "itinerary_day_missing"
        if (
            match := re.fullmatch(
                r"Day (\d+) has no grounded itinerary stop\.", issue.message
            )
        )
    }
    located_missing_days = {
        match[1]: match[2]
        for issue in response.validation_issues
        if issue.code == "confirmed_route_day_mismatch"
        if (
            match := re.fullmatch(
                r"Day (\d+) must contain sourced stops in (.+)\.", issue.message
            )
        )
        and match[1] in missing_days
    }
    # Present one actionable, city-specific warning for a missing day. Keep
    # the complete issue list on the domain response and in production traces.
    redundant = {
        ("itinerary_day_missing", f"Day {day} has no grounded itinerary stop.")
        for day in located_missing_days
    } | {
        (
            "itinerary_city_missing",
            f"The itinerary does not represent requested destination/place {city}.",
        )
        for city in located_missing_days.values()
    }
    payload["validation_issues"] = [
        {
            **issue.model_dump(mode="json"),
            "message": localized_issue_message(issue.code, issue.message, language),
        }
        for issue in response.validation_issues
        if (issue.code, issue.message) not in redundant
    ]
    return payload


def _append_conversation(session: WebSession, turn: ConversationTurn) -> None:
    """Store one bounded transcript turn while its caller owns the session lock."""

    session.conversation.append(turn)
    session.conversation = session.conversation[-MAX_CONVERSATION_TURNS:]


def _session_payload(
    session: WebSession, response: AgentResponse | None
) -> dict[str, object]:
    payload: dict[str, object] = {
        "plan": (
            session.current_plan.model_dump(mode="json")
            if session.current_plan
            else None
        ),
        "response": _response_payload(response or session.response, session.language),
        "pending": session.pending is not None,
        "progress": (
            session.pending.progress.snapshot()
            if session.pending is not None and session.pending.progress is not None
            else None
        ),
        "language": session.language,
        "conversation": [turn.model_dump(mode="json") for turn in session.conversation],
    }
    if session.owner_user_id is None:
        payload["csrf_token"] = session.guest_csrf_token
        payload["thread_id"] = session.thread_id
    return payload


def _secure_cookie(request: Request) -> bool:
    """Use Secure by default; allow explicit plain-HTTP local development."""

    configured = os.getenv("GTP_SAVED_TOURS_COOKIE_SECURE", "true").casefold()
    return (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").casefold() == "https"
        or configured not in {"0", "false", "no", "off"}
    )


class SavedTourStore(Protocol):
    """Storage contract used by the HTTP adapter, regardless of database engine."""

    def save_for_user(
        self,
        user_id: str,
        plan: SightseeingPlan,
        visuals_by_entry: dict[str, dict[str, str]] | None = None,
    ) -> SavedTour: ...

    def list_for_user(
        self, user_id: str, *, cursor: str | None = None, limit: int = LIST_LIMIT
    ) -> SavedTourPage: ...

    def get_for_user(self, user_id: str, tour_id: str) -> SavedTour | None: ...

    def delete_for_user(self, user_id: str, tour_id: str) -> bool: ...

    def delete_all_for_user(self, user_id: str) -> int: ...

    def claim_for_user(self, user_id: str, legacy_owner_token: str) -> object: ...


def _saved_tour_store_from_environment() -> SavedTourStore:
    backend = os.getenv("GTP_SAVED_TOURS_BACKEND", "sqlite").casefold()
    if backend == "sqlite":
        return SavedTourRepository(DEFAULT_SAVED_TOURS_DATABASE_PATH)
    if backend == "postgres":
        from grounded_travel_planner.postgres_saved_tours import (
            PostgresSavedTourRepository,
        )

        try:
            port = int(os.getenv("GTP_SAVED_TOURS_POSTGRES_PORT", "5432"))
        except ValueError as error:
            raise SavedTourError("Invalid PostgreSQL saved-tour port.") from error
        return PostgresSavedTourRepository(
            host=os.getenv("GTP_SAVED_TOURS_POSTGRES_HOST", ""),
            database=os.getenv("GTP_SAVED_TOURS_POSTGRES_DATABASE", ""),
            user=os.getenv("GTP_SAVED_TOURS_POSTGRES_USER", ""),
            password=os.getenv("GTP_SAVED_TOURS_POSTGRES_PASSWORD", ""),
            port=port,
        )
    raise SavedTourError("Unsupported saved-tour backend.")


def _auth_repository_from_environment() -> AuthRepository | PostgresAuthRepository:
    backend = os.getenv("GTP_SAVED_TOURS_BACKEND", "sqlite").casefold()
    if backend == "sqlite":
        return AuthRepository(AUTH_DATABASE_PATH)
    if backend == "postgres":
        try:
            port = int(os.getenv("GTP_SAVED_TOURS_POSTGRES_PORT", "5432"))
        except ValueError as error:
            raise AuthError("Invalid PostgreSQL auth port.") from error
        return PostgresAuthRepository(
            host=os.getenv("GTP_SAVED_TOURS_POSTGRES_HOST", ""),
            database=os.getenv("GTP_SAVED_TOURS_POSTGRES_DATABASE", ""),
            user=os.getenv("GTP_SAVED_TOURS_POSTGRES_USER", ""),
            password=os.getenv("GTP_SAVED_TOURS_POSTGRES_PASSWORD", ""),
            port=port,
        )
    raise AuthError("Unsupported auth storage backend.")


def create_app(
    service: TravelPlannerService | None = None,
    visual_service: VisualEnrichmentService | None = None,
    turn_runner: TurnRunner | None = None,
    session_store: SessionStore | None = None,
    saved_tour_repository: SavedTourStore | None = None,
    auth_provider: OidcProvider | None = None,
    auth_repository: AuthRepository | PostgresAuthRepository | None = None,
    turn_rate_limiter: TurnRateLimiter | None = None,
    usage_repository: UsageRepository | None = None,
    require_auth: bool = True,
    auth0_user_deleter: Auth0UserDeleter | None = None,
    guest_limits: GuestLimits | None = None,
    provider_call_budget: ProviderCallBudget | None = None,
    weather_service: WeatherService | None = None,
) -> FastAPI:
    """Create an injectable app so endpoint tests need no live provider calls."""

    load_dotenv()
    usage = usage_repository or UsageRepository.from_environment()
    planner_service = service or TravelPlannerService.from_environment()
    visuals = visual_service or VisualEnrichmentService.from_environment()
    weather = weather_service or WeatherService.from_environment()
    runner = turn_runner or TurnRunner()
    sessions = session_store or SessionStore()
    saved_tours = saved_tour_repository or _saved_tour_store_from_environment()
    auth = auth_repository or _auth_repository_from_environment()
    rate_limiter = turn_rate_limiter or TurnRateLimiter.from_environment()
    guest_rate_limits = guest_limits or GuestLimits.from_environment()
    custom_guest_limits = guest_limits is not None
    service_budget = getattr(planner_service, "provider_budget", None)
    token_budget = (
        provider_call_budget
        or service_budget
        or (
            default_provider_budget()
            if service is None
            else ProviderCallBudget.from_environment()
        )
    )
    # Existing SQLite rows can predate Brave. Use configured startup limits
    # for missing Brave fields, not the high generic defaults or mutable caps.
    startup_limits = token_budget.limits()
    admin_controls = AdminUsageControls(
        defaults={
            "daily_brave_limit": startup_limits["daily_brave_limit"],
            "monthly_brave_limit": startup_limits["monthly_brave_limit"],
        }
    )
    try:
        initial_controls, controls_revision = admin_controls.read()
        if controls_revision == 0:
            initial_controls.update(token_budget.limits())
            if not custom_guest_limits:
                initial_controls.update(guest_rate_limits.settings())
        if not custom_guest_limits or controls_revision:
            guest_rate_limits.set_limits(
                enabled=bool(initial_controls["enabled"]),
                max_sessions_per_network=int(
                    initial_controls["max_sessions_per_network"]
                ),
                max_turns_per_network=int(initial_controls["max_turns_per_network"]),
                max_turns_per_session=int(initial_controls["max_turns_per_session"]),
            )
        token_budget.set_limits(
            daily_token_limit=int(initial_controls["daily_token_limit"]),
            monthly_token_limit=int(initial_controls["monthly_token_limit"]),
            daily_tavily_limit=int(initial_controls["daily_tavily_limit"]),
            monthly_tavily_limit=int(initial_controls["monthly_tavily_limit"]),
            daily_brave_limit=int(initial_controls["daily_brave_limit"]),
            monthly_brave_limit=int(initial_controls["monthly_brave_limit"]),
        )
    except (RuntimeError, ValueError, KeyError) as error:
        raise RuntimeError("Administrator usage controls unavailable.") from error

    def effective_admin_controls() -> tuple[dict[str, int | bool], int]:
        values, revision = admin_controls.read()
        if revision == 0:
            values.update(token_budget.limits())
            if not custom_guest_limits:
                values.update(guest_rate_limits.settings())
        return values, revision

    token_budget.set_limits_reader(lambda: effective_admin_controls()[0])

    def refresh_guest_controls() -> None:
        try:
            settings, revision = effective_admin_controls()
            if custom_guest_limits and revision == 0:
                return
            guest_rate_limits.set_limits(
                enabled=bool(settings["enabled"]),
                max_sessions_per_network=int(settings["max_sessions_per_network"]),
                max_turns_per_network=int(settings["max_turns_per_network"]),
                max_turns_per_session=int(settings["max_turns_per_session"]),
            )
        except (RuntimeError, ValueError, KeyError) as error:
            raise HTTPException(
                status_code=503, detail="Preview controls unavailable."
            ) from error

    budget_setter = getattr(planner_service, "set_provider_budget", None)
    if callable(budget_setter):
        budget_setter(token_budget)
    provider = auth_provider
    password_reset_lock = Lock()
    password_reset_times: dict[str, float] = {}
    app = FastAPI(title="Grounded Travel Planner", docs_url=None, redoc_url=None)
    app.add_middleware(RequestBodyLimitMiddleware)
    app.state.auth0_user_deleter = auth0_user_deleter

    settings_reader = getattr(auth, "get_runtime_model_settings", None)
    if callable(settings_reader):

        def turn_settings_snapshot() -> RuntimeAgentSettings | None:
            try:
                stored = settings_reader()
            except AuthError as error:
                if "migration is required" in str(error).casefold():
                    return None
                raise
            if stored is None:
                return None
            return RuntimeAgentSettings.model_validate_json(stored[0])

        settings_binder = getattr(planner_service, "set_runtime_settings_source", None)
        if callable(settings_binder):
            settings_binder(turn_settings_snapshot)

    def current_user(auth_token: str | None) -> AuthenticatedUser:
        try:
            user = auth.authenticated(auth_token)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xác thực lúc này."
            ) from error
        if user is None:
            raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")
        if user.access_status != "active":
            raise HTTPException(
                status_code=403, detail="Vui lòng đăng nhập lại để hoàn tất tài khoản."
            )
        return user

    def current_session(session_id: str | None, auth_token: str | None) -> WebSession:
        """Return live state only when its owner matches the verified account."""
        session = sessions.get(session_id)
        if not require_auth:
            return session
        try:
            user = auth.authenticated(auth_token)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xác thực lúc này."
            ) from error
        if session.owner_user_id is None and user is None:
            return session
        if (
            user is None
            or user.access_status != "active"
            or session.owner_user_id != user.user_id
        ):
            raise HTTPException(
                status_code=401, detail="Phiên không thuộc tài khoản này."
            )
        return session

    def mutation_user(
        auth_token: str | None, csrf_token: str | None
    ) -> AuthenticatedUser | None:
        """Require CSRF before any authenticated planner state mutation."""

        if not require_auth:
            return None
        if not auth_token:
            return None
        return csrf_user(auth_token, csrf_token)

    def mutation_session(
        session_id: str | None, auth_token: str | None, csrf_token: str | None
    ) -> WebSession:
        """Return an owned live session only after the CSRF check succeeds."""

        user = mutation_user(auth_token, csrf_token)
        if user is None:
            session = sessions.get(session_id)
            if require_auth and not hmac.compare_digest(
                csrf_token or "", session.guest_csrf_token
            ):
                raise HTTPException(
                    status_code=403, detail="Yêu cầu bảo mật không hợp lệ."
                )
            if session.owner_user_id is not None:
                raise HTTPException(
                    status_code=401, detail="Phiên thuộc tài khoản đã đăng nhập."
                )
            return session
        session = sessions.get(session_id)
        if session.owner_user_id != user.user_id:
            raise HTTPException(
                status_code=401, detail="Phiên không thuộc tài khoản này."
            )
        return session

    def turn_principal(session: WebSession, auth_token: str | None) -> str:
        """Use only server-verified account identity or an opaque session ID."""

        try:
            user = auth.authenticated(auth_token)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xác thực lúc này."
            ) from error
        if user is not None and user.access_status == "active":
            return f"account:{user.user_id}"
        return f"session:{session.thread_id}"

    def csrf_user(
        auth_token: str | None,
        csrf_token: str | None,
        *,
        require_active: bool = True,
    ) -> AuthenticatedUser:
        try:
            user = auth.verify_csrf(auth_token, csrf_token)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xác thực lúc này."
            ) from error
        if user is None:
            if not auth_token:
                raise HTTPException(status_code=401, detail="Bạn cần đăng nhập.")
            raise HTTPException(status_code=403, detail="Yêu cầu bảo mật không hợp lệ.")
        if require_active and user.access_status != "active":
            raise HTTPException(
                status_code=403, detail="Vui lòng đăng nhập lại để hoàn tất tài khoản."
            )
        return user

    def auth_public_origin(request: Request) -> str:
        origin = os.getenv("GTP_AUTH_PUBLIC_ORIGIN", "").strip().rstrip("/")
        if not origin:
            if isinstance(provider, Auth0OidcProvider):
                raise AuthError("The public auth origin is not configured.")
            return str(request.base_url).rstrip("/")

        parsed = urlsplit(origin)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.hostname is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise AuthError("The public auth origin is invalid.")
        if parsed.netloc.casefold() != request.headers.get("host", "").casefold():
            raise AuthError("The request host is not the configured auth origin.")
        return origin

    def callback_uri(request: Request) -> str:
        return f"{auth_public_origin(request)}/api/auth/callback"

    def logout_return_to(request: Request) -> str:
        return f"{auth_public_origin(request)}/"

    def pending_codec() -> PendingLoginCodec:
        secret = os.getenv("GTP_AUTH_SESSION_SECRET", "")
        return PendingLoginCodec(secret)

    def password_connection() -> str:
        connection = os.getenv("GTP_AUTH0_PASSWORD_CONNECTION", "").strip()
        if not connection:
            raise AuthError("The Auth0 password connection is not configured.")
        return connection

    def collect(session: WebSession) -> AgentResponse | None:
        if session.pending is None:
            return session.response
        completed = TurnRunner.collect(session.pending)
        if completed is None:
            return None
        session.pending = None
        session.response = completed
        replacement_message = session.replacement_message
        session.replacement_message = None
        if completed.committed and completed.current_plan is not None:
            session.current_plan = completed.current_plan
            if replacement_message is not None:
                session.conversation = [
                    ConversationTurn(role="user", content=replacement_message)
                ]
                session.session_summary = ""
        elif replacement_message is not None:
            # Expose the failure status without contaminating the prior trip's context.
            return completed
        _append_conversation(
            session,
            ConversationTurn(
                role="assistant",
                content=completed.message,
                source_references=completed.source_references,
            ),
        )
        session.session_summary = str(
            completed.metadata.get("session_summary", session.session_summary)
        )[:MAX_SESSION_SUMMARY]
        return completed

    @app.post("/api/session", status_code=201)
    def start_session(
        response: Response,
        request: Request,
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        user = mutation_user(gtp_auth, x_csrf_token)
        user_id = user.user_id if user is not None else None
        network = guest_rate_limits.client_network_key(
            request.client.host if request.client else None,
            request.headers.get("x-forwarded-for"),
        )
        if user is None:
            refresh_guest_controls()
            retry_after = guest_rate_limits.issue_session(network)
            if retry_after is not None:
                logger.info("guest_session_rejected scope=network")
                raise HTTPException(
                    status_code=429,
                    detail="Too many preview sessions. Try again later.",
                    headers={"Retry-After": str(retry_after)},
                )
        try:
            session_id, session = sessions.create(planner_service, user_id)
        except SessionCapacityExceeded as error:
            raise HTTPException(
                status_code=503,
                detail=localized("session_capacity_exhausted", "vi"),
            ) from error
        response.set_cookie(
            COOKIE_NAME,
            session_id,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/",
        )
        return {**_session_payload(session, None), "thread_id": session.thread_id}

    @app.post("/api/session/reset")
    def reset_session(
        response: Response,
        request: Request,
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        session = mutation_session(gtp_session, gtp_auth, x_csrf_token)
        try:
            session_id, session = sessions.replace(
                gtp_session, planner_service, session.owner_user_id
            )
        except SessionCapacityExceeded as error:
            raise HTTPException(
                status_code=503,
                detail=localized("session_capacity_exhausted", "vi"),
            ) from error
        response.set_cookie(
            COOKIE_NAME,
            session_id,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/",
        )
        return {**_session_payload(session, None), "thread_id": session.thread_id}

    @app.put("/api/session/language")
    def update_language(
        payload: LanguageInput,
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        """Change only UI/next-turn language for this existing browser session."""

        session = mutation_session(gtp_session, gtp_auth, x_csrf_token)
        with session.lock:
            session.language = payload.language
            return _session_payload(session, session.response)

    @app.get("/api/session")
    def read_session(
        response: Response,
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
    ) -> dict[str, object]:
        session = current_session(gtp_session, gtp_auth)
        response.headers["Cache-Control"] = "private, no-store"
        with session.lock:
            completed = collect(session)
            return _session_payload(session, completed)

    @app.post("/api/turns", status_code=202)
    def submit_turn(
        payload: TurnInput,
        request: Request,
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, bool]:
        session = mutation_session(gtp_session, gtp_auth, x_csrf_token)
        with session.lock:
            collect(session)
            if session.pending is not None:
                raise HTTPException(
                    status_code=409,
                    detail=localized("turn_pending", session.language),
                )
            if payload.replace_plan and payload.request is None:
                raise HTTPException(
                    status_code=422,
                    detail="Replacing a trip requires a complete trip request.",
                )
            guest_admission: GuestTurnAdmission | None = None
            if require_auth and session.owner_user_id is None:
                refresh_guest_controls()
                if payload.request is not None and payload.request.day_count > 3:
                    raise HTTPException(
                        status_code=422,
                        detail="Guest previews support trips up to three days.",
                    )
                network = guest_rate_limits.client_network_key(
                    request.client.host if request.client else None,
                    request.headers.get("x-forwarded-for"),
                )
                admission = guest_rate_limits.reserve_turn(
                    network, session.guest_trial_id
                )
                if isinstance(admission, GuestLimitExceeded):
                    logger.info("guest_turn_rejected scope=network_or_session")
                    raise HTTPException(
                        status_code=429,
                        detail="Preview limit reached. Sign in to continue planning.",
                        headers={"Retry-After": str(admission.retry_after_seconds)},
                    )
                guest_admission = admission
            quota = rate_limiter.reserve(turn_principal(session, gtp_auth))
            if isinstance(quota, TurnRateLimitExceeded):
                if guest_admission is not None:
                    guest_rate_limits.refund_turn(guest_admission)
                key = (
                    "turn_global_limit_exhausted"
                    if quota.scope in {"global", "principal_capacity"}
                    else "turn_rate_limit_exhausted"
                )
                raise HTTPException(
                    status_code=429,
                    detail=localized(key, session.language),
                    headers={"Retry-After": str(quota.retry_after_seconds)},
                )
            assert isinstance(quota, TurnQuotaReservation)
            try:
                pending = runner.submit(
                    planner_service,
                    thread_id=session.thread_id,
                    message=payload.message,
                    # Keep the existing plan in the session, but do not let the
                    # coordinator reinterpret a replacement as a revision of it.
                    current_plan=None if payload.replace_plan else session.current_plan,
                    request=payload.request,
                    session_summary=(
                        "" if payload.replace_plan else session.session_summary
                    ),
                    conversation_history=(
                        []
                        if payload.replace_plan
                        else session.conversation[-(MAX_CONVERSATION_TURNS - 1) :]
                    ),
                    language=session.language,
                    account_id=session.owner_user_id,
                    track_progress=True,
                    max_days=(
                        3 if require_auth and session.owner_user_id is None else None
                    ),
                )
            except TurnCapacityExceeded as error:
                rate_limiter.refund(quota)
                if guest_admission is not None:
                    guest_rate_limits.refund_turn(guest_admission)
                raise HTTPException(
                    status_code=429,
                    detail=localized("turn_capacity_exhausted", session.language),
                ) from error
            except Exception as error:
                rate_limiter.refund(quota)
                if guest_admission is not None:
                    guest_rate_limits.refund_turn(guest_admission)
                logger.error("turn_schedule_failed")
                raise HTTPException(
                    status_code=503,
                    detail=localized("service_unavailable", session.language),
                ) from error
            if guest_admission is not None:
                guest_rate_limits.commit_turn(guest_admission)
            session.response = None
            if payload.replace_plan:
                session.replacement_message = payload.message
            else:
                _append_conversation(
                    session, ConversationTurn(role="user", content=payload.message)
                )
            session.pending = pending
        return {"accepted": True}

    @app.get("/api/graph")
    def graph() -> dict[str, str]:
        """Return the SVG fallback when the PNG renderer is unavailable."""

        return {"svg": compiled_graph_svg(planner_service.graph)}

    @app.get("/api/graph/image")
    def graph_image() -> Response:
        """Return a locally rendered graph SVG without running a planning turn."""

        try:
            image = compiled_graph_svg(planner_service.graph)
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail="Không thể tạo ảnh kiến trúc graph lúc này.",
            ) from error
        return Response(content=image, media_type="image/svg+xml")

    @app.get("/api/weather")
    def plan_weather(
        response: Response,
        plan_id: str = Query(min_length=1, max_length=80),
        revision: int = Query(ge=1),
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
    ) -> dict[str, object]:
        session = current_session(gtp_session, gtp_auth)
        with session.lock:
            plan = session.current_plan
            if plan is None or plan.plan_id != plan_id or plan.revision != revision:
                raise HTTPException(status_code=409, detail="Lịch trình đã thay đổi.")
            destination, start_date, day_count = (
                plan.destination,
                plan.start_date,
                plan.day_count,
            )
            route_destinations = route_weather_destinations(plan)
        # Optional provider work must not hold the session lock or mutate the plan.
        response.headers["Cache-Control"] = "private, no-store"
        if route_destinations is not None:
            return weather.for_route(start_date, day_count, route_destinations)
        return weather.for_itinerary(destination, start_date, day_count)

    @app.get("/api/visuals")
    def plan_visuals(
        revision: int = Query(ge=1),
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None, alias=AUTH_COOKIE_NAME),
    ) -> dict[str, object]:
        session = current_session(gtp_session, gtp_auth)
        with session.lock:
            plan = session.current_plan
            if plan is None or plan.revision != revision:
                raise HTTPException(status_code=409, detail="Lịch trình đã thay đổi.")
            captured_plan = plan.model_copy(deep=True)
        # Public image lookups are optional and may be slow. Do not hold the
        # session lock or let them affect the committed itinerary.
        try:
            resolved = visuals.resolve(captured_plan)
        except Exception:  # noqa: BLE001 - optional presentation data must not block UI
            resolved = {}
        return {
            "revision": revision,
            "visuals_by_entry": {
                entry_id: {
                    "image_url": visual.image_url,
                    "image_page_url": visual.image_page_url,
                    "image_alt": visual.image_alt,
                    "image_credit": visual.image_credit,
                    "image_license": visual.image_license,
                }
                for entry_id, visual in resolved.items()
            },
        }

    @app.get("/api/auth/me")
    def auth_me(
        response: Response,
        request: Request,
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        response.headers["Cache-Control"] = "private, no-store"
        try:
            user = auth.authenticated(gtp_auth)
            methods = auth.login_methods(user.user_id) if user is not None else []
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xác thực lúc này."
            ) from error
        if user is None:
            if gtp_auth is not None:
                # A rejected login must not keep the next request on the account path.
                response.delete_cookie(
                    AUTH_COOKIE_NAME,
                    path="/",
                    secure=_secure_cookie(request),
                    httponly=True,
                    samesite="lax",
                )
            return {"authenticated": False}
        if user.persistent_login and gtp_auth is not None:
            response.set_cookie(
                AUTH_COOKIE_NAME,
                gtp_auth,
                max_age=AUTH_REMEMBER_COOKIE_SECONDS,
                httponly=True,
                samesite="lax",
                secure=_secure_cookie(request),
                path="/",
            )
        return {
            "authenticated": True,
            "user_id": user.user_id,
            "email": user.email,
            "csrf_token": user.csrf_token,
            "access_status": user.access_status,
            "is_admin": user.is_admin,
            "login_methods": methods,
        }

    def admin_user(auth_token: str | None) -> AuthenticatedUser:
        user = current_user(auth_token)
        if not user.is_admin:
            raise HTTPException(status_code=403, detail="Cần quyền quản trị.")
        return user

    def environment_runtime_settings() -> RuntimeAgentSettings:
        config = planner_service.config
        return RuntimeAgentSettings(
            coordinator=AgentModelSettings(
                provider=config.coordinator_model_provider,
                model=config.model_name or "",
                max_output_tokens=config.coordinator_max_output_tokens,
            ),
            planner=AgentModelSettings(
                provider=config.planner_model_provider,
                model=config.planner_model_name or "",
                max_output_tokens=config.planner_max_output_tokens,
            ),
            chat=AgentModelSettings(
                provider=config.chat_model_provider,
                model=config.chat_model_name or "",
                max_output_tokens=config.chat_max_output_tokens,
            ),
        )

    @app.get("/api/admin/model-settings")
    def admin_get_model_settings(
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        admin_user(gtp_auth)
        if not callable(settings_reader):
            raise HTTPException(status_code=503, detail="Cấu hình chưa khả dụng.")
        try:
            stored = settings_reader()
            config = (
                RuntimeAgentSettings.model_validate_json(stored[0])
                if stored
                else environment_runtime_settings()
            )
        except AuthError as error:
            if "migration is required" in str(error).casefold():
                raise HTTPException(
                    status_code=503,
                    detail="Cần chạy scripts/migrate_runtime_model_settings.py trước.",
                ) from error
            raise HTTPException(
                status_code=503, detail="Không thể tải cấu hình mô hình."
            ) from error
        except ValueError as error:
            raise HTTPException(
                status_code=503, detail="Không thể tải cấu hình mô hình."
            ) from error
        return {
            "revision": stored[1] if stored else 0,
            "settings": config.model_dump(mode="json"),
        }

    @app.get("/api/admin/usage")
    def admin_usage(
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        admin_user(gtp_auth)
        try:
            controls, revision = effective_admin_controls()
            reservations = token_budget.snapshot()
        except (RuntimeError, ProviderBudgetExceeded) as error:
            raise HTTPException(
                status_code=503, detail="Không thể tải usage."
            ) from error
        return {
            "revision": revision,
            "controls": controls,
            "reservations": reservations,
            "reservation_note": "Reserved token and call estimates; not invoice cost.",
            "usage_split": "Guest and authenticated reservations are split by anonymous or account-bound turn context.",
        }

    @app.put("/api/admin/usage")
    def admin_update_usage(
        payload: AdminUsageControlsInput,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        actor = csrf_user(gtp_auth, x_csrf_token)
        if not actor.is_admin:
            raise HTTPException(status_code=403, detail="Cần quyền quản trị.")
        values = payload.model_dump()
        if values["daily_token_limit"] > values["monthly_token_limit"]:
            raise HTTPException(
                status_code=422, detail="Daily limit exceeds monthly limit."
            )
        if values["daily_tavily_limit"] > values["monthly_tavily_limit"]:
            raise HTTPException(
                status_code=422, detail="Daily limit exceeds monthly limit."
            )
        if values["daily_brave_limit"] > values["monthly_brave_limit"]:
            raise HTTPException(
                status_code=422, detail="Daily limit exceeds monthly limit."
            )
        try:
            previous_values, _ = effective_admin_controls()
            revision = admin_controls.update(values, actor.user_id, previous_values)
            guest_rate_limits.set_limits(
                enabled=values["enabled"],
                max_sessions_per_network=values["max_sessions_per_network"],
                max_turns_per_network=values["max_turns_per_network"],
                max_turns_per_session=values["max_turns_per_session"],
            )
            token_budget.set_limits(
                daily_token_limit=values["daily_token_limit"],
                monthly_token_limit=values["monthly_token_limit"],
                daily_tavily_limit=values["daily_tavily_limit"],
                monthly_tavily_limit=values["monthly_tavily_limit"],
                daily_brave_limit=values["daily_brave_limit"],
                monthly_brave_limit=values["monthly_brave_limit"],
            )
        except (RuntimeError, ValueError) as error:
            raise HTTPException(
                status_code=503, detail="Không thể lưu usage limits."
            ) from error
        return {"revision": revision, "controls": values}

    @app.put("/api/admin/model-settings")
    def admin_update_model_settings(
        payload: RuntimeAgentSettingsInput,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        actor = csrf_user(gtp_auth, x_csrf_token)
        if not actor.is_admin:
            raise HTTPException(status_code=403, detail="Cần quyền quản trị.")
        if not callable(settings_reader):
            raise HTTPException(status_code=503, detail="Cấu hình chưa khả dụng.")
        settings = RuntimeAgentSettings.model_validate(payload.model_dump())
        try:
            previous = settings_reader()
            before = (
                RuntimeAgentSettings.model_validate_json(previous[0])
                if previous
                else environment_runtime_settings()
            )
            changed_fields = [
                f"{role}.{field_name}"
                for role in ("coordinator", "planner", "chat")
                for field_name, value in getattr(settings, role).model_dump().items()
                if getattr(before, role).model_dump().get(field_name) != value
            ]
            revision = auth.update_runtime_model_settings(
                settings.model_dump_json(),
                json.dumps(changed_fields, separators=(",", ":")),
                actor.user_id,
            )
        except (AuthError, ValueError) as error:
            if (
                isinstance(error, AuthError)
                and "migration is required" in str(error).casefold()
            ):
                raise HTTPException(
                    status_code=503,
                    detail="Cần chạy scripts/migrate_runtime_model_settings.py trước.",
                ) from error
            raise HTTPException(
                status_code=503, detail="Không thể lưu cấu hình mô hình."
            ) from error
        return {"revision": revision, "settings": settings.model_dump(mode="json")}

    @app.get("/api/admin/users")
    def admin_list_users(
        limit: int = Query(default=50, ge=1, le=50),
        cursor: str | None = Query(default=None),
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        admin_user(gtp_auth)
        try:
            offset = int(cursor) if cursor is not None else 0
            if offset < 0:
                raise ValueError("negative offset")
        except ValueError as error:
            raise HTTPException(
                status_code=400, detail="Trang không hợp lệ."
            ) from error
        try:
            accounts = auth.list_users(limit=limit + 1, offset=offset)
            visible = accounts[:limit]
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể tải tài khoản."
            ) from error
        try:
            user_ids = [account.id for account in visible]
            summaries = usage.summary_for_users(
                user_ids,
                account_aliases=auth.usage_aliases_for_users(user_ids),
            )
            usage_available = True
        except (AuthError, UsageError):
            summaries = {}
            usage_available = False
        items = []
        for account in visible:
            summary = summaries.get(account.id)
            items.append(
                {
                    "id": account.id,
                    "email": account.email,
                    "created_at": account.created_at,
                    "access_status": account.access_status,
                    "is_admin": account.is_admin,
                    "input_tokens": (
                        (summary.input_tokens if summary else 0)
                        if usage_available
                        else None
                    ),
                    "output_tokens": (
                        (summary.output_tokens if summary else 0)
                        if usage_available
                        else None
                    ),
                    "estimated_cost_usd": (
                        float(summary.estimated_cost_usd)
                        if summary and summary.estimated_cost_usd is not None
                        else None
                    ),
                    "unpriced_calls": (
                        (summary.unpriced_calls if summary else 0)
                        if usage_available
                        else None
                    ),
                }
            )
        has_more = len(accounts) > limit
        return {
            "items": items,
            "usage_available": usage_available,
            "has_more": has_more,
            "next_cursor": str(offset + limit) if has_more else None,
        }

    @app.post("/api/admin/users/{user_id}/access")
    def admin_set_user_access(
        user_id: str,
        payload: AccessInput,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        actor = csrf_user(gtp_auth, x_csrf_token)
        if not actor.is_admin:
            raise HTTPException(status_code=403, detail="Cần quyền quản trị.")
        try:
            account = auth.set_access(
                user_id,
                active=payload.access_status == "active",
                actor_user_id=actor.user_id,
            )
        except AccountNotFound as error:
            raise HTTPException(
                status_code=404, detail="Không tìm thấy tài khoản."
            ) from error
        except AccessChangeConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể đổi quyền."
            ) from error
        if payload.access_status == "blocked":
            sessions.discard_owner(user_id)
        return {
            "id": account.id,
            "access_status": account.access_status,
            "is_admin": account.is_admin,
        }

    @app.post("/api/admin/users/{user_id}/delete", status_code=204)
    def admin_delete_user(
        user_id: str,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        actor = csrf_user(gtp_auth, x_csrf_token)
        if not actor.is_admin:
            raise HTTPException(status_code=403, detail="Cần quyền quản trị.")

        auth0_succeeded = False

        def delete_auth0_users(identities: Sequence[tuple[str, str]]) -> None:
            nonlocal auth0_succeeded
            deleter = (
                app.state.auth0_user_deleter or Auth0ManagementApi.from_environment()
            )
            deleter.delete_users(identities)
            auth0_succeeded = True

        try:
            auth.begin_account_deletion(
                user_id,
                actor_user_id=actor.user_id,
                delete_auth0_users=delete_auth0_users,
            )
        except AccountNotFound as error:
            raise HTTPException(
                status_code=404, detail="Không tìm thấy tài khoản."
            ) from error
        except AccessChangeConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except Auth0ManagementError as error:
            raise HTTPException(
                status_code=502, detail="Không thể xóa người dùng Auth0."
            ) from error
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xóa tài khoản lúc này."
            ) from error

        sessions.discard_owner(user_id)
        try:
            saved_tours.delete_all_for_user(user_id)
            auth.complete_account_deletion(user_id, actor.user_id)
        except AccountNotFound as error:
            raise HTTPException(
                status_code=404, detail="Không tìm thấy tài khoản."
            ) from error
        except AccessChangeConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except (AuthError, SavedTourError) as error:
            # Auth0 deletion already succeeded. Keep retry safe and revoke any
            # stale application session if local cleanup did not commit.
            if auth0_succeeded:
                try:
                    auth.revoke_user_sessions(user_id)
                except AuthError:
                    pass
            raise HTTPException(
                status_code=503, detail="Không thể hoàn tất xóa tài khoản."
            ) from error
        return Response(status_code=204)

    @app.get("/api/admin/users/{user_id}/usage")
    def admin_user_usage(
        user_id: str,
        start: date | None = None,
        end: date | None = None,
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        admin_user(gtp_auth)
        if start is not None and end is not None and end < start:
            raise HTTPException(status_code=422, detail="Khoảng ngày không hợp lệ.")
        try:
            account = auth.get_user(user_id)
            if account is None or account.access_status in {
                "merged",
                "deleting",
                "deleted",
            }:
                raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
            account_aliases = auth.usage_aliases_for_users([user_id])
            from_time = (
                datetime.combine(start, time.min, tzinfo=timezone.utc).isoformat()
                if start is not None
                else None
            )
            through_time = (
                datetime.combine(
                    end + timedelta(days=1), time.min, tzinfo=timezone.utc
                ).isoformat()
                if end is not None and end < date.max
                else None
            )
            summary, details = usage.usage_for_user(
                user_id,
                start=from_time,
                end=through_time,
                account_aliases=account_aliases,
            )
        except (AuthError, UsageError) as error:
            raise HTTPException(
                status_code=503, detail="Không thể tải usage."
            ) from error
        return {
            "input_tokens": summary.input_tokens if summary else 0,
            "output_tokens": summary.output_tokens if summary else 0,
            "estimated_cost_usd": (
                float(summary.estimated_cost_usd)
                if summary and summary.estimated_cost_usd is not None
                else None
            ),
            "unpriced_calls": summary.unpriced_calls if summary else 0,
            "by_model": [
                {
                    **detail,
                    "estimated_cost_usd": (
                        float(detail["estimated_cost_usd"])
                        if detail["estimated_cost_usd"] is not None
                        else None
                    ),
                }
                for detail in details
            ],
        }

    @app.get("/api/auth/login")
    def auth_login(
        request: Request,
        return_to: str | None = Query(default=None),
        remember_login: bool = Query(default=False),
        intent: Literal[
            "login", "google", "email", "signup", "otp", "existing"
        ] = Query(default="login"),
    ) -> Response:
        nonlocal provider
        try:
            redirect_uri = callback_uri(request)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể bắt đầu đăng nhập."
            ) from error
        if provider is None:
            try:
                provider = Auth0OidcProvider.from_environment()
            except AuthError:
                return _auth_login_failure_redirect(return_to)
        try:
            codec = pending_codec()
            pending, fields = codec.issue(
                return_to=safe_return_to(return_to), remember_login=remember_login
            )
            authorization_parameters = {
                "state": fields["state"],
                "nonce": fields["nonce"],
                "code_verifier": fields["verifier"],
                "redirect_uri": redirect_uri,
            }
            if intent == "signup":
                authorization_parameters["screen_hint"] = "signup"
                authorization_parameters["prompt"] = "login"
            if intent in {"email", "signup"}:
                authorization_parameters["connection"] = password_connection()
            if intent == "google":
                authorization_parameters["connection"] = "google-oauth2"
            if intent == "otp":
                authorization_parameters["connection"] = "email"
            if intent == "existing":
                authorization_parameters["prompt"] = "login"
            redirect = provider.authorization_url(**authorization_parameters)
        except AuthError:
            return _auth_login_failure_redirect(return_to)
        response = RedirectResponse(redirect, status_code=307)
        response.set_cookie(
            AUTH_PENDING_COOKIE_NAME,
            pending,
            max_age=10 * 60,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/api/auth",
        )
        return response

    @app.post("/api/auth/link/google")
    def auth_link_google(
        request: Request,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        return begin_identity_link(
            request, gtp_auth, x_csrf_token, method="google", signup=False
        )

    @app.post("/api/auth/link/password")
    def auth_link_password(
        request: Request,
        mode: Literal["signup", "link"] = Query(default="link"),
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        return begin_identity_link(
            request, gtp_auth, x_csrf_token, method="password", signup=mode == "signup"
        )

    @app.post("/api/auth/link/email-otp")
    def auth_link_email_otp(
        request: Request,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        return begin_identity_link(
            request, gtp_auth, x_csrf_token, method="email_otp", signup=False
        )

    def begin_identity_link(
        request: Request,
        auth_token: str | None,
        csrf_token: str | None,
        *,
        method: Literal["google", "password", "email_otp"],
        signup: bool,
    ) -> Response:
        nonlocal provider
        user = csrf_user(auth_token, csrf_token)
        try:
            if method in auth.login_methods(user.user_id):
                raise HTTPException(
                    status_code=409, detail="Phương thức này đã được liên kết."
                )
            if not auth.recent_session(auth_token):
                raise HTTPException(
                    status_code=409, detail="Vui lòng đăng nhập lại tài khoản cũ."
                )
            if provider is None:
                provider = Auth0OidcProvider.from_environment()
            codec = pending_codec()
            pending, fields = codec.issue(
                return_to="/?view=profile",
                link_user_id=user.user_id,
                link_auth_hash=hashlib.sha256((auth_token or "").encode()).hexdigest(),
                link_method=method,
            )
            if method == "google":
                connection = "google-oauth2"
            elif method == "password":
                connection = password_connection()
            else:
                connection = "email"
            parameters = {
                "state": fields["state"],
                "nonce": fields["nonce"],
                "code_verifier": fields["verifier"],
                "redirect_uri": callback_uri(request),
                "connection": connection,
                "prompt": "login",
            }
            if signup:
                parameters["screen_hint"] = "signup"
            redirect = provider.authorization_url(**parameters)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể bắt đầu liên kết tài khoản."
            ) from error
        response = Response(
            content=json.dumps({"authorization_url": redirect}),
            media_type="application/json",
        )
        response.set_cookie(
            AUTH_PENDING_COOKIE_NAME,
            pending,
            max_age=10 * 60,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/api/auth",
        )
        return response

    @app.post("/api/auth/password/reset")
    def auth_password_reset(
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, bool]:
        nonlocal provider
        user = csrf_user(gtp_auth, x_csrf_token)
        try:
            if "password" not in auth.login_methods(user.user_id) or not user.email:
                raise HTTPException(
                    status_code=409, detail="Tài khoản chưa có mật khẩu."
                )
            connection = password_connection()
            now = monotonic()
            with password_reset_lock:
                last = password_reset_times.get(user.user_id, float("-inf"))
                if now - last < 60:
                    raise HTTPException(
                        status_code=429,
                        detail="Vui lòng chờ trước khi gửi lại email.",
                        headers={"Retry-After": str(max(1, int(60 - (now - last))))},
                    )
                if len(password_reset_times) >= 1024:
                    password_reset_times.clear()
                password_reset_times[user.user_id] = now
            if provider is None:
                provider = Auth0OidcProvider.from_environment()
            provider.request_password_reset(email=user.email, connection=connection)
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể gửi email đổi mật khẩu."
            ) from error
        return {"sent": True}

    @app.get("/api/auth/callback")
    def auth_callback(
        request: Request,
        code: str | None = Query(default=None),
        state: str | None = Query(default=None),
        gtp_auth_pending: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None),
        gtp_session: str | None = Cookie(default=None),
    ) -> Response:
        nonlocal provider
        if not code or not state or not gtp_auth_pending:
            raise HTTPException(
                status_code=400, detail="Phản hồi đăng nhập không hợp lệ."
            )
        try:
            codec = pending_codec()
            pending = codec.read(gtp_auth_pending)
            if not hmac.compare_digest(pending["state"], state):
                raise HTTPException(
                    status_code=400, detail="Trạng thái đăng nhập không hợp lệ."
                )
            if provider is None:
                provider = Auth0OidcProvider.from_environment()
            identity = provider.verify_callback(
                code=code,
                nonce=pending["nonce"],
                code_verifier=pending["verifier"],
                redirect_uri=callback_uri(request),
            )
            if "link_user_id" in pending:
                if not identity.email_verified:
                    unverified = RedirectResponse(
                        "/?view=profile&auth_error=email_unverified", status_code=303
                    )
                    unverified.delete_cookie(AUTH_PENDING_COOKIE_NAME, path="/api/auth")
                    return unverified
                user = auth.authenticated(gtp_auth)
                fingerprint = hashlib.sha256((gtp_auth or "").encode()).hexdigest()
                if (
                    user is None
                    or user.access_status != "active"
                    or user.user_id != pending["link_user_id"]
                    or not hmac.compare_digest(fingerprint, pending["link_auth_hash"])
                    or not auth.recent_session(gtp_auth)
                ):
                    raise AccountLinkConflict("The original account session changed.")
                if pending["link_method"] == "google":
                    auth.link_google_identity(identity, user.user_id)
                    target = "/?auth_link=linked"
                elif pending["link_method"] == "password":
                    auth.link_password_identity(identity, user.user_id)
                    target = "/?view=profile&auth_link=password"
                else:
                    auth.link_email_otp_identity(identity, user.user_id)
                    target = "/?view=profile&auth_link=email_otp"
                completed_link = RedirectResponse(target, status_code=303)
                completed_link.delete_cookie(AUTH_PENDING_COOKIE_NAME, path="/api/auth")
                return completed_link
            if not identity.email_verified:
                unverified = RedirectResponse(
                    "/?auth_error=email_unverified", status_code=303
                )
                unverified.delete_cookie(AUTH_PENDING_COOKIE_NAME, path="/api/auth")
                return unverified
            user_id, email = auth.find_or_create_user(identity)
            auth.revoke(gtp_auth)
            remember_login = pending.get("remember_login") == "True"
            auth_token, _ = auth.issue_session(
                user_id, email, remember_login=remember_login
            )
            session_id, _ = sessions.bind_or_replace(
                gtp_session, planner_service, user_id
            )
        except (AuthError, SessionCapacityExceeded) as error:
            if "pending" in locals() and "link_user_id" in pending:
                failure = "link_failed"
            elif isinstance(error, AccountLinkRequired):
                failure = "link_required"
            else:
                failure = "login_failed"
            failed = RedirectResponse(f"/?auth_error={failure}", status_code=303)
            failed.delete_cookie(AUTH_PENDING_COOKIE_NAME, path="/api/auth")
            return failed
        completed = RedirectResponse(
            safe_return_to(pending["return_to"]), status_code=303
        )
        completed.delete_cookie(AUTH_PENDING_COOKIE_NAME, path="/api/auth")
        completed.set_cookie(
            AUTH_COOKIE_NAME,
            auth_token,
            max_age=AUTH_REMEMBER_COOKIE_SECONDS if remember_login else None,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/",
        )
        completed.set_cookie(
            COOKIE_NAME,
            session_id,
            httponly=True,
            samesite="lax",
            secure=_secure_cookie(request),
            path="/",
        )
        return completed

    @app.post("/api/auth/logout")
    def auth_logout(
        request: Request,
        gtp_auth: str | None = Cookie(default=None),
        gtp_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        nonlocal provider
        user = csrf_user(gtp_auth, x_csrf_token, require_active=False)
        # Revoke first so a provider outage cannot leave an app session usable.
        auth.revoke(gtp_auth)
        sessions.discard(gtp_session, user.user_id)
        try:
            if provider is None:
                provider = Auth0OidcProvider.from_environment()
            logout_url = provider.logout_url(return_to=logout_return_to(request))
        except AuthError as error:
            raise HTTPException(
                status_code=503, detail="Không thể đăng xuất lúc này."
            ) from error
        completed = Response(
            content=json.dumps({"logout_url": logout_url}),
            media_type="application/json",
        )
        completed.delete_cookie(AUTH_COOKIE_NAME, path="/")
        completed.delete_cookie(COOKIE_NAME, path="/")
        return completed

    @app.get("/api/saved-tours")
    def list_saved_tours(
        request: Request,
        cursor: str | None = Query(default=None, max_length=512),
        limit: int = Query(default=LIST_LIMIT, ge=1, le=LIST_LIMIT),
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        """List only snapshots belonging to the durable browser owner cookie."""

        try:
            if "offset" in request.query_params:
                raise InvalidSavedTourCursor("Offset pagination is not supported.")
            if cursor is not None:
                SavedTourRepository.decode_cursor(cursor)
            user = current_user(gtp_auth)
            page = saved_tours.list_for_user(user.user_id, cursor=cursor, limit=limit)
        except InvalidSavedTourCursor as error:
            raise HTTPException(
                status_code=422, detail="Cursor không hợp lệ."
            ) from error
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Không thể tải tour đã lưu lúc này."
            ) from error
        return {
            "items": [item.payload() for item in page.items],
            "has_more": page.has_more,
            "next_cursor": page.next_cursor,
        }

    @app.post("/api/saved-tours")
    def save_current_tour(
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        """Persist the current accepted plan only after an explicit user action."""

        user = csrf_user(gtp_auth, x_csrf_token)
        session = current_session(gtp_session, gtp_auth)
        with session.lock:
            if session.pending is not None:
                raise HTTPException(
                    status_code=409,
                    detail=localized("turn_pending", session.language),
                )
            if session.current_plan is None:
                raise HTTPException(
                    status_code=409, detail="Chưa có lịch trình hợp lệ để lưu."
                )
            plan = session.current_plan.model_copy(deep=True)
        try:
            resolved_visuals = visuals.resolve_saved(plan)
        except Exception:  # noqa: BLE001 - optional images cannot block a save
            resolved_visuals = {}
        visuals_by_entry = {
            entry_id: {
                key: value
                for key, value in {
                    "image_url": visual.image_url,
                    "image_page_url": visual.image_page_url,
                    "image_alt": visual.image_alt,
                    "image_credit": visual.image_credit,
                    "image_license": visual.image_license,
                    "image_data_base64": visual.image_data_base64,
                    "image_media_type": visual.image_media_type,
                }.items()
                if isinstance(value, str)
            }
            for entry_id, visual in resolved_visuals.items()
            if visual.image_data_base64 and visual.image_media_type
        }
        try:
            saved_tour = saved_tours.save_for_user(
                user.user_id, plan, visuals_by_entry=visuals_by_entry
            )
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Không thể lưu tour lúc này."
            ) from error
        return saved_tour.payload()

    @app.get("/api/saved-tours/{tour_id}")
    def read_saved_tour(
        tour_id: str,
        gtp_auth: str | None = Cookie(default=None),
    ) -> dict[str, object]:
        user = current_user(gtp_auth)
        try:
            saved_tour = saved_tours.get_for_user(user.user_id, tour_id)
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Không thể đọc tour đã lưu lúc này."
            ) from error
        if saved_tour is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy tour đã lưu.")
        return saved_tour.payload()

    @app.post("/api/saved-tours/{tour_id}/editable-copy")
    def copy_saved_tour(
        tour_id: str,
        payload: EditableCopyInput,
        gtp_session: str | None = Cookie(default=None),
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> dict[str, object]:
        """Load a fresh editable identity from an owned immutable snapshot."""

        user = csrf_user(gtp_auth, x_csrf_token)
        session = current_session(gtp_session, gtp_auth)
        if session.owner_user_id != user.user_id:
            raise HTTPException(status_code=401, detail="Session owner mismatch.")
        try:
            saved_tour = saved_tours.get_for_user(user.user_id, tour_id)
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Cannot read the saved tour right now."
            ) from error
        if saved_tour is None:
            raise HTTPException(status_code=404, detail="Saved tour not found.")
        with session.lock:
            if session.pending is not None:
                raise HTTPException(
                    status_code=409,
                    detail=localized("turn_pending", session.language),
                )
            current = session.current_plan
            if (payload.current_plan_id, payload.current_revision) != (
                current.plan_id if current else None,
                current.revision if current else None,
            ):
                raise HTTPException(
                    status_code=409, detail="The working itinerary changed."
                )
            session.thread_id = planner_service.create_session()
            session.current_plan = saved_tour.plan.model_copy(
                deep=True, update={"plan_id": uuid4().hex, "revision": 1}
            )
            session.response = None
            session.conversation.clear()
            session.session_summary = ""
            return {
                **_session_payload(session, None),
                "visuals_by_entry": saved_tour.visuals_by_entry,
            }

    @app.delete("/api/saved-tours/{tour_id}", status_code=204)
    def delete_saved_tour(
        tour_id: str,
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ) -> Response:
        user = csrf_user(gtp_auth, x_csrf_token)
        try:
            deleted = saved_tours.delete_for_user(user.user_id, tour_id)
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Không thể xóa tour đã lưu lúc này."
            ) from error
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy tour đã lưu.")
        return Response(status_code=204)

    @app.post("/api/saved-tours/claim")
    def claim_saved_tours(
        gtp_auth: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
        gtp_saved_tours_owner: str | None = Cookie(default=None),
    ) -> object:
        user = csrf_user(gtp_auth, x_csrf_token)
        if not gtp_saved_tours_owner:
            raise HTTPException(status_code=409, detail="Không có tour cũ để nhận.")
        try:
            return saved_tours.claim_for_user(user.user_id, gtp_saved_tours_owner)
        except SavedTourError as error:
            raise HTTPException(
                status_code=503, detail="Không thể nhận tour cũ lúc này."
            ) from error

    if FRONTEND_DIST.is_dir():
        app.mount(
            "/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets"
        )

        @app.get("/{path:path}")
        def frontend(path: str) -> FileResponse:
            candidate = (FRONTEND_DIST / path).resolve()
            return FileResponse(
                candidate
                if path
                and candidate.is_relative_to(FRONTEND_DIST)
                and candidate.is_file()
                else FRONTEND_DIST / "index.html"
            )

    return app


app = create_app()
