"""Atomic process-wide admission for paid provider requests."""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

logger = logging.getLogger(__name__)


class ProviderBudgetExceeded(RuntimeError):
    """Provider request was denied before network dispatch."""


class ProviderCallBudget:
    """Reserve worst-case model tokens and Tavily calls across all app sessions."""

    def __init__(
        self,
        *,
        daily_token_limit: int = 10_000_000,
        monthly_token_limit: int = 100_000_000,
        daily_tavily_limit: int = 10_000,
        monthly_tavily_limit: int = 100_000,
        database_path: str | Path = ":memory:",
    ) -> None:
        if (
            min(
                daily_token_limit,
                monthly_token_limit,
                daily_tavily_limit,
                monthly_tavily_limit,
            )
            < 1
        ):
            raise ValueError("provider budgets must be positive")
        self._daily_token_limit = daily_token_limit
        self._monthly_token_limit = monthly_token_limit
        self._daily_tavily_limit = daily_tavily_limit
        self._monthly_tavily_limit = monthly_tavily_limit
        self._lock = Lock()
        self._database_path = str(database_path)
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
        connection.commit()
        self._connection = connection if self._database_path == ":memory:" else None
        if self._connection is None:
            connection.close()

    @classmethod
    def from_environment(cls) -> ProviderCallBudget:
        def read(name: str, default: int) -> int:
            raw = os.getenv(name, str(default))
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

    def _reserve(self, kind: str, amount: int) -> None:
        now = datetime.now(timezone.utc)
        day, month = now.date().isoformat(), now.strftime("%Y-%m")
        daily_limit, monthly_limit = (
            (self._daily_token_limit, self._monthly_token_limit)
            if kind == "model"
            else (self._daily_tavily_limit, self._monthly_tavily_limit)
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
                    suffix = "model_token" if kind == "model" else "tavily_request"
                    logger.warning("provider_admission_rejected kind=%s", kind)
                    raise ProviderBudgetExceeded(f"{suffix}_budget_exhausted")
                self._write(connection, "day", day, kind, daily_used + amount)
                self._write(connection, "month", month, kind, monthly_used + amount)
                connection.execute(
                    "DELETE FROM provider_admission WHERE "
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


_default_lock = Lock()
_default_budget: ProviderCallBudget | None = None


def default_provider_budget() -> ProviderCallBudget:
    """Return one shared, durable budget for every worker on this host."""

    global _default_budget
    with _default_lock:
        if _default_budget is None:
            _default_budget = ProviderCallBudget.from_environment()
        return _default_budget
