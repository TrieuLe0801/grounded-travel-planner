"""Durable, host-shared admin controls for guest and provider admission."""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

DEFAULT_CONTROLS: dict[str, int | bool] = {
    "enabled": True,
    "max_sessions_per_network": 20,
    "max_turns_per_network": 60,
    "max_turns_per_session": 3,
    "daily_token_limit": 10_000_000,
    "monthly_token_limit": 100_000_000,
    "daily_tavily_limit": 10_000,
    "monthly_tavily_limit": 100_000,
    "daily_brave_limit": 10_000,
    "monthly_brave_limit": 100_000,
}


class AdminUsageControls:
    """Persist only aggregate thresholds and admin change history."""

    def __init__(
        self,
        database_path: str | Path | None = None,
        *,
        defaults: Mapping[str, int | bool] | None = None,
    ) -> None:
        self._defaults = {**DEFAULT_CONTROLS, **(defaults or {})}
        self._path = str(
            database_path
            or os.getenv(
                "GTP_PROVIDER_BUDGET_DB_PATH",
                str(Path.cwd() / ".local" / "provider_admission.sqlite"),
            )
        )
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._memory_connection = (
            sqlite3.connect(":memory:", timeout=10, check_same_thread=False)
            if self._path == ":memory:"
            else None
        )
        with self._connection() as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS admin_usage_controls (
                controls_key TEXT PRIMARY KEY CHECK (controls_key = 'global'),
                values_json TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1
            )""")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS admin_usage_control_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_user_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                old_values_json TEXT NOT NULL,
                new_values_json TEXT NOT NULL
            )"""
            )

    def _connection(self) -> sqlite3.Connection:
        if self._memory_connection is not None:
            return self._memory_connection
        return sqlite3.connect(self._path, timeout=10)

    def read(self) -> tuple[dict[str, int | bool], int]:
        try:
            with self._lock, self._connection() as connection:
                row = connection.execute(
                    "SELECT values_json, revision FROM admin_usage_controls WHERE controls_key='global'"
                ).fetchone()
                if row is None:
                    return dict(self._defaults), 0
                return {**self._defaults, **json.loads(row[0])}, int(row[1])
        except (sqlite3.Error, ValueError, TypeError) as error:
            raise RuntimeError("admin_usage_controls_unavailable") from error

    def update(
        self,
        values: dict[str, int | bool],
        actor_user_id: str,
        previous_values: dict[str, int | bool] | None = None,
    ) -> int:
        try:
            with self._lock, self._connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT values_json, revision FROM admin_usage_controls WHERE controls_key='global'"
                ).fetchone()
                old = (
                    json.loads(row[0])
                    if row
                    else dict(previous_values or self._defaults)
                )
                revision = int(row[1]) + 1 if row else 1
                now = datetime.now(timezone.utc).isoformat()
                old_json = json.dumps(old, sort_keys=True, separators=(",", ":"))
                new_json = json.dumps(values, sort_keys=True, separators=(",", ":"))
                connection.execute(
                    """INSERT INTO admin_usage_controls VALUES ('global', ?, ?)
                    ON CONFLICT(controls_key) DO UPDATE SET values_json=excluded.values_json,
                    revision=excluded.revision""",
                    (new_json, revision),
                )
                connection.execute(
                    "INSERT INTO admin_usage_control_events "
                    "(actor_user_id, created_at, old_values_json, new_values_json) VALUES (?, ?, ?, ?)",
                    (actor_user_id, now, old_json, new_json),
                )
                return revision
        except sqlite3.Error as error:
            raise RuntimeError("admin_usage_controls_unavailable") from error
