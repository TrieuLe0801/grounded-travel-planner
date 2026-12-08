"""Atomic process-wide admission for paid provider requests."""

from __future__ import annotations

import logging
import os
import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from grounded_travel_planner.usage import current_account_trace_ref

logger = logging.getLogger(__name__)


class ProviderBudgetExceeded(RuntimeError):
    """Provider request was denied before network dispatch."""


class ProviderCallBudget:
    """Reserve model tokens and source-attributed search calls across sessions."""

    def __init__(
        self,
        *,
        daily_token_limit: int = 10_000_000,
        monthly_token_limit: int = 100_000_000,
        daily_tavily_limit: int = 10_000,
        monthly_tavily_limit: int = 100_000,
        daily_brave_limit: int = 10_000,
        monthly_brave_limit: int = 100_000,
        database_path: str | Path = ":memory:",
    ) -> None:
        if (
            min(
                daily_token_limit,
                monthly_token_limit,
                daily_tavily_limit,
                monthly_tavily_limit,
                daily_brave_limit,
                monthly_brave_limit,
            )
            < 1
        ):
            raise ValueError("provider budgets must be positive")
        self._daily_token_limit = daily_token_limit
        self._monthly_token_limit = monthly_token_limit
        self._daily_tavily_limit = daily_tavily_limit
        self._monthly_tavily_limit = monthly_tavily_limit
        self._daily_brave_limit = daily_brave_limit
        self._monthly_brave_limit = monthly_brave_limit
        self._lock = Lock()
        self._database_path = str(database_path)
        self._limits_reader: Callable[[], dict[str, int | bool]] | None = None
        if self._database_path != ":memory:":
            Path(self._database_path).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(
            self._database_path, timeout=10, check_same_thread=False
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS provider_admission "
            "(period_kind TEXT NOT NULL, period_key TEXT NOT NULL, "
            "provider_kind TEXT NOT NULL, used INTEGER NOT NULL, "
            "PRIMARY KEY (period_kind, period_key, provider_kind))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS provider_admission_scope "
            "(period_kind TEXT NOT NULL, period_key TEXT NOT NULL, "
            "provider_kind TEXT NOT NULL, scope TEXT NOT NULL, used INTEGER NOT NULL, "
            "PRIMARY KEY (period_kind, period_key, provider_kind, scope))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS provider_admission_denials "
            "(period_kind TEXT NOT NULL, period_key TEXT NOT NULL, "
            "provider_kind TEXT NOT NULL, denied INTEGER NOT NULL, "
            "PRIMARY KEY (period_kind, period_key, provider_kind))"
        )
        connection.commit()
        self._connection = connection if self._database_path == ":memory:" else None
        if self._connection is None:
            connection.close()

    @classmethod
    def from_environment(cls) -> ProviderCallBudget:
        def read(name: str, default: int, *, blank_is_unset: bool = False) -> int:
            raw = os.getenv(name, str(default))
            if blank_is_unset and not raw.strip():
                return default
            try:
                value = int(raw)
            except ValueError as error:
                raise ValueError(f"{name} must be a positive integer") from error
            if value < 1:
                raise ValueError(f"{name} must be a positive integer")
            return value

        return cls(
            daily_token_limit=read(
                "GTP_PROVIDER_TOKEN_LIMIT_DAILY",
                int(os.getenv("GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_DAILY", "10000000")),
            ),
            monthly_token_limit=read(
                "GTP_PROVIDER_TOKEN_LIMIT_MONTHLY",
                int(os.getenv("GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_MONTHLY", "100000000")),
            ),
            daily_tavily_limit=read("GTP_TAVILY_REQUEST_LIMIT_DAILY", 10_000),
            monthly_tavily_limit=read("GTP_TAVILY_REQUEST_LIMIT_MONTHLY", 100_000),
            daily_brave_limit=read(
                "GTP_BRAVE_REQUEST_LIMIT_DAILY", 10_000, blank_is_unset=True
            ),
            monthly_brave_limit=read(
                "GTP_BRAVE_REQUEST_LIMIT_MONTHLY", 100_000, blank_is_unset=True
            ),
            database_path=os.getenv(
                "GTP_PROVIDER_BUDGET_DB_PATH",
                str(Path.cwd() / ".local" / "provider_admission.sqlite"),
            ),
        )

    def reserve_model(
        self, input_token_upper_bound: int, max_output_tokens: int
    ) -> None:
        if input_token_upper_bound < 0 or max_output_tokens < 1:
            raise ValueError("model token reservation must be positive")
        self._reserve("model", input_token_upper_bound + max_output_tokens)

    def reserve_tavily(self) -> None:
        self._reserve("tavily", 1)

    def reserve_brave(self) -> None:
        self._reserve("brave", 1)

    def set_limits(
        self,
        *,
        daily_token_limit: int,
        monthly_token_limit: int,
        daily_tavily_limit: int,
        monthly_tavily_limit: int,
        daily_brave_limit: int | None = None,
        monthly_brave_limit: int | None = None,
    ) -> None:
        """Apply validated limits to future reservations immediately."""
        daily_brave_limit = daily_brave_limit or self._daily_brave_limit
        monthly_brave_limit = monthly_brave_limit or self._monthly_brave_limit
        if (
            min(
                daily_token_limit,
                monthly_token_limit,
                daily_tavily_limit,
                monthly_tavily_limit,
                daily_brave_limit,
                monthly_brave_limit,
            )
            < 1
        ):
            raise ValueError("provider budgets must be positive")
        with self._lock:
            self._daily_token_limit = daily_token_limit
            self._monthly_token_limit = monthly_token_limit
            self._daily_tavily_limit = daily_tavily_limit
            self._monthly_tavily_limit = monthly_tavily_limit
            self._daily_brave_limit = daily_brave_limit
            self._monthly_brave_limit = monthly_brave_limit

    def set_limits_reader(self, reader: Callable[[], dict[str, int | bool]]) -> None:
        """Read admin limits before each reservation across worker processes."""
        self._limits_reader = reader

    def limits(self) -> dict[str, int]:
        with self._lock:
            return {
                "daily_token_limit": self._daily_token_limit,
                "monthly_token_limit": self._monthly_token_limit,
                "daily_tavily_limit": self._daily_tavily_limit,
                "monthly_tavily_limit": self._monthly_tavily_limit,
                "daily_brave_limit": self._daily_brave_limit,
                "monthly_brave_limit": self._monthly_brave_limit,
            }

    def snapshot(self) -> dict[str, int]:
        """Return used and remaining reservation counts for current UTC periods."""
        if self._limits_reader is not None:
            try:
                limits = self._limits_reader()
                self.set_limits(
                    daily_token_limit=int(limits["daily_token_limit"]),
                    monthly_token_limit=int(limits["monthly_token_limit"]),
                    daily_tavily_limit=int(limits["daily_tavily_limit"]),
                    monthly_tavily_limit=int(limits["monthly_tavily_limit"]),
                    daily_brave_limit=int(
                        limits.get("daily_brave_limit", self._daily_brave_limit)
                    ),
                    monthly_brave_limit=int(
                        limits.get("monthly_brave_limit", self._monthly_brave_limit)
                    ),
                )
            except Exception as error:
                raise ProviderBudgetExceeded("provider_budget_unavailable") from error
        now = datetime.now(timezone.utc)
        day, month = now.date().isoformat(), now.strftime("%Y-%m")
        with self._lock:
            connection = self._connection
            close_connection = connection is None
            try:
                if connection is None:
                    connection = sqlite3.connect(
                        self._database_path, timeout=10, check_same_thread=False
                    )
                result: dict[str, int] = {}
                for kind, daily_limit, monthly_limit in (
                    ("model", self._daily_token_limit, self._monthly_token_limit),
                    ("tavily", self._daily_tavily_limit, self._monthly_tavily_limit),
                    ("brave", self._daily_brave_limit, self._monthly_brave_limit),
                ):
                    daily = self._read(connection, "day", day, kind)
                    monthly = self._read(connection, "month", month, kind)
                    result.update(
                        {
                            f"{kind}_day_used": daily,
                            f"{kind}_day_remaining": max(0, daily_limit - daily),
                            f"{kind}_month_used": monthly,
                            f"{kind}_month_remaining": max(0, monthly_limit - monthly),
                        }
                    )
                    result[f"{kind}_day_denied"] = self._read_denials(
                        connection, "day", day, kind
                    )
                    result[f"{kind}_month_denied"] = self._read_denials(
                        connection, "month", month, kind
                    )
                    for scope in ("guest", "authenticated"):
                        result[f"{scope}_{kind}_day_used"] = self._read_scope(
                            connection, "day", day, kind, scope
                        )
                        result[f"{scope}_{kind}_month_used"] = self._read_scope(
                            connection, "month", month, kind, scope
                        )
                return result
            except sqlite3.Error as error:
                raise ProviderBudgetExceeded("provider_budget_unavailable") from error
            finally:
                if close_connection and connection is not None:
                    connection.close()

    def _reserve(self, kind: str, amount: int) -> None:
        if self._limits_reader is not None:
            try:
                limits = self._limits_reader()
                self.set_limits(
                    daily_token_limit=int(limits["daily_token_limit"]),
                    monthly_token_limit=int(limits["monthly_token_limit"]),
                    daily_tavily_limit=int(limits["daily_tavily_limit"]),
                    monthly_tavily_limit=int(limits["monthly_tavily_limit"]),
                    daily_brave_limit=int(
                        limits.get("daily_brave_limit", self._daily_brave_limit)
                    ),
                    monthly_brave_limit=int(
                        limits.get("monthly_brave_limit", self._monthly_brave_limit)
                    ),
                )
            except Exception as error:
                logger.error("provider_admission_controls_unavailable")
                raise ProviderBudgetExceeded("provider_budget_unavailable") from error
        now = datetime.now(timezone.utc)
        day, month = now.date().isoformat(), now.strftime("%Y-%m")
        daily_limit, monthly_limit = (
            (self._daily_token_limit, self._monthly_token_limit)
            if kind == "model"
            else (
                (self._daily_brave_limit, self._monthly_brave_limit)
                if kind == "brave"
                else (self._daily_tavily_limit, self._monthly_tavily_limit)
            )
        )
        with self._lock:
            connection = self._connection
            close_connection = connection is None
            try:
                if connection is None:
                    connection = sqlite3.connect(
                        self._database_path, timeout=10, check_same_thread=False
                    )
                connection.execute("BEGIN IMMEDIATE")
                daily_used = self._read(connection, "day", day, kind)
                monthly_used = self._read(connection, "month", month, kind)
                if (
                    daily_used + amount > daily_limit
                    or monthly_used + amount > monthly_limit
                ):
                    connection.rollback()
                    self._record_denial(connection, kind, day, month)
                    suffix = {
                        "model": "model_token",
                        "tavily": "tavily_request",
                        "brave": "brave_request",
                    }[kind]
                    logger.warning("provider_admission_rejected kind=%s", kind)
                    raise ProviderBudgetExceeded(f"{suffix}_budget_exhausted")
                self._write(connection, "day", day, kind, daily_used + amount)
                self._write(connection, "month", month, kind, monthly_used + amount)
                scope = "authenticated" if current_account_trace_ref() else "guest"
                for period, key in (("day", day), ("month", month)):
                    scoped_used = self._read_scope(connection, period, key, kind, scope)
                    self._write_scope(
                        connection, period, key, kind, scope, scoped_used + amount
                    )
                connection.execute(
                    "DELETE FROM provider_admission WHERE "
                    "(period_kind = 'day' AND period_key <> ?) OR "
                    "(period_kind = 'month' AND period_key <> ?)",
                    (day, month),
                )
                for table in (
                    "provider_admission_scope",
                    "provider_admission_denials",
                ):
                    connection.execute(
                        f"DELETE FROM {table} WHERE "
                        "(period_kind = 'day' AND period_key <> ?) OR "
                        "(period_kind = 'month' AND period_key <> ?)",
                        (day, month),
                    )
                connection.commit()
            except ProviderBudgetExceeded:
                raise
            except sqlite3.Error as error:
                if connection is not None:
                    connection.rollback()
                logger.error("provider_admission_store_unavailable")
                raise ProviderBudgetExceeded("provider_budget_unavailable") from error
            finally:
                if close_connection:
                    connection.close()

    def _read(
        self,
        connection: sqlite3.Connection,
        period_kind: str,
        period_key: str,
        provider_kind: str,
    ) -> int:
        row = connection.execute(
            "SELECT used FROM provider_admission WHERE period_kind=? "
            "AND period_key=? AND provider_kind=?",
            (period_kind, period_key, provider_kind),
        ).fetchone()
        return int(row[0]) if row else 0

    def _write(
        self,
        connection: sqlite3.Connection,
        period_kind: str,
        period_key: str,
        provider_kind: str,
        used: int,
    ) -> None:
        connection.execute(
            "INSERT INTO provider_admission VALUES (?, ?, ?, ?) "
            "ON CONFLICT(period_kind, period_key, provider_kind) "
            "DO UPDATE SET used=excluded.used",
            (period_kind, period_key, provider_kind, used),
        )

    def _read_scope(
        self,
        connection: sqlite3.Connection,
        period: str,
        key: str,
        kind: str,
        scope: str,
    ) -> int:
        row = connection.execute(
            "SELECT used FROM provider_admission_scope WHERE period_kind=? "
            "AND period_key=? AND provider_kind=? AND scope=?",
            (period, key, kind, scope),
        ).fetchone()
        return int(row[0]) if row else 0

    def _write_scope(
        self,
        connection: sqlite3.Connection,
        period: str,
        key: str,
        kind: str,
        scope: str,
        used: int,
    ) -> None:
        connection.execute(
            "INSERT INTO provider_admission_scope VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(period_kind, period_key, provider_kind, scope) "
            "DO UPDATE SET used=excluded.used",
            (period, key, kind, scope, used),
        )

    def _read_denials(
        self, connection: sqlite3.Connection, period: str, key: str, kind: str
    ) -> int:
        row = connection.execute(
            "SELECT denied FROM provider_admission_denials "
            "WHERE period_kind=? AND period_key=? AND provider_kind=?",
            (period, key, kind),
        ).fetchone()
        return int(row[0]) if row else 0

    def _record_denial(
        self, connection: sqlite3.Connection, kind: str, day: str, month: str
    ) -> None:
        connection.execute("BEGIN IMMEDIATE")
        for period, key in (("day", day), ("month", month)):
            connection.execute(
                "INSERT INTO provider_admission_denials VALUES (?, ?, ?, 1) "
                "ON CONFLICT(period_kind, period_key, provider_kind) "
                "DO UPDATE SET denied=denied+1",
                (period, key, kind),
            )
        connection.commit()


_default_lock = Lock()
_default_budget: ProviderCallBudget | None = None


def default_provider_budget() -> ProviderCallBudget:
    """Return one shared, durable budget for every worker on this host."""

    global _default_budget
    with _default_lock:
        if _default_budget is None:
            _default_budget = ProviderCallBudget.from_environment()
        return _default_budget
