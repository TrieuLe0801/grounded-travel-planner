"""Process-local abuse limits for anonymous preview sessions."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import secrets
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock
from time import monotonic


@dataclass(frozen=True)
class GuestTurnAdmission:
    reservation_id: int


@dataclass(frozen=True)
class GuestLimitExceeded:
    retry_after_seconds: int


class GuestLimits:
    """Bound anonymous session issuance and turns without retaining raw IPs."""

    def __init__(
        self,
        *,
        max_sessions_per_network: int = 20,
        max_turns_per_network: int = 60,
        max_turns_per_session: int = 3,
        window_seconds: float = 3600,
        max_networks: int = 4096,
        trusted_proxy_cidrs: tuple[str, ...] = (),
        clock: Callable[[], float] = monotonic,
    ) -> None:
        if (
            min(max_sessions_per_network, max_turns_per_network, max_turns_per_session)
            < 1
        ):
            raise ValueError("guest limits must be positive")
        if window_seconds <= 0 or max_networks < 1:
            raise ValueError("guest limit bounds must be positive")
        self._sessions_limit = max_sessions_per_network
        self._turns_limit = max_turns_per_network
        self._session_turns_limit = max_turns_per_session
        self._enabled = True
        self._window = window_seconds
        self._max_networks = max_networks
        self._clock = clock
        self._lock = Lock()
        self._address_salt = secrets.token_bytes(32)
        self._trusted_proxies = tuple(
            ipaddress.ip_network(value, strict=False) for value in trusted_proxy_cidrs
        )
        self._sessions: dict[str, deque[float]] = {}
        self._turns: dict[str, deque[tuple[float, int]]] = {}
        self._session_turns: dict[str, deque[tuple[float, int]]] = {}
        self._next_reservation = 0
        self._reservations: dict[int, tuple[str, str, float]] = {}

    def network_key(self, address: str | None) -> str:
        """Hash a normalized address without retaining it."""

        if not address:
            return "unknown"
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return "unknown"
        return self._digest_ip(ip)

    def client_network_key(
        self, peer_address: str | None, forwarded_for: str | None = None
    ) -> str:
        """Read forwarded client data only through explicitly trusted peers."""

        try:
            peer = ipaddress.ip_address(peer_address or "")
        except ValueError:
            return self.network_key(None)
        if not any(peer in network for network in self._trusted_proxies):
            return self._digest_ip(peer)
        candidates: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        for item in (forwarded_for or "").split(","):
            try:
                candidates.append(ipaddress.ip_address(item.strip()))
            except ValueError:
                return self._digest_ip(peer)
        for candidate in reversed(candidates):
            if any(candidate in network for network in self._trusted_proxies):
                continue
            return self._digest_ip(candidate)
        return self._digest_ip(peer)

    def _digest_ip(self, ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str:
        network = ipaddress.ip_network(
            f"{ip}/{24 if ip.version == 4 else 64}", strict=False
        )
        return hmac.new(
            self._address_salt, str(network).encode("ascii"), hashlib.sha256
        ).hexdigest()

    @classmethod
    def from_environment(cls) -> GuestLimits:
        proxies = tuple(
            item.strip()
            for item in os.getenv("GTP_TRUSTED_PROXY_CIDRS", "").split(",")
            if item.strip()
        )
        return cls(trusted_proxy_cidrs=proxies)

    def issue_session(self, network: str) -> int | None:
        with self._lock:
            if not self._enabled:
                return 3600
            now = self._clock()
            self._prune(now)
            entries = self._sessions.get(network)
            if entries is None:
                if len(self._sessions) >= self._max_networks:
                    return 3600
                entries = self._sessions[network] = deque()
            if len(entries) >= self._sessions_limit:
                return self._retry(entries, now)
            entries.append(now)
            return None

    def reserve_turn(
        self, network: str, session_id: str
    ) -> GuestTurnAdmission | GuestLimitExceeded:
        with self._lock:
            if not self._enabled:
                return GuestLimitExceeded(3600)
            now = self._clock()
            self._prune(now)
            entries = self._turns.get(network)
            if entries is None:
                if len(self._turns) >= self._max_networks:
                    return GuestLimitExceeded(3600)
                entries = self._turns[network] = deque()
            if len(entries) >= self._turns_limit:
                return GuestLimitExceeded(self._retry(entries, now))
            session_entries = self._session_turns.setdefault(session_id, deque())
            if len(session_entries) >= self._session_turns_limit:
                return GuestLimitExceeded(self._retry(session_entries, now))
            self._next_reservation += 1
            reservation_id = self._next_reservation
            entry = (now, reservation_id)
            entries.append(entry)
            session_entries.append(entry)
            self._reservations[reservation_id] = (network, session_id, now)
            return GuestTurnAdmission(reservation_id)

    def set_limits(
        self,
        *,
        enabled: bool,
        max_sessions_per_network: int,
        max_turns_per_network: int,
        max_turns_per_session: int,
    ) -> None:
        """Update bounded guest admission controls atomically."""
        if (
            min(max_sessions_per_network, max_turns_per_network, max_turns_per_session)
            < 1
        ):
            raise ValueError("guest limits must be positive")
        with self._lock:
            self._enabled = enabled
            self._sessions_limit = max_sessions_per_network
            self._turns_limit = max_turns_per_network
            self._session_turns_limit = max_turns_per_session

    def settings(self) -> dict[str, int | bool]:
        with self._lock:
            return {
                "enabled": self._enabled,
                "max_sessions_per_network": self._sessions_limit,
                "max_turns_per_network": self._turns_limit,
                "max_turns_per_session": self._session_turns_limit,
            }

    def refund_turn(self, admission: GuestTurnAdmission) -> None:
        with self._lock:
            reservation = self._reservations.pop(admission.reservation_id, None)
            if reservation is None:
                return
            network, session_id, created = reservation
            for mapping, key in (
                (self._turns, network),
                (self._session_turns, session_id),
            ):
                entries = mapping.get(key)
                if entries is None:
                    continue
                kept = deque(
                    entry
                    for entry in entries
                    if entry != (created, admission.reservation_id)
                )
                if kept:
                    mapping[key] = kept
                else:
                    mapping.pop(key, None)

    def commit_turn(self, admission: GuestTurnAdmission) -> None:
        with self._lock:
            self._reservations.pop(admission.reservation_id, None)

    def _prune(self, now: float) -> None:
        cutoff = now - self._window
        for key, entries in tuple(self._sessions.items()):
            while entries and entries[0] <= cutoff:
                entries.popleft()
            if not entries:
                self._sessions.pop(key, None)
        for key, entries in tuple(self._turns.items()):
            while entries and entries[0][0] <= cutoff:
                entries.popleft()
            if not entries:
                self._turns.pop(key, None)
        for session_id, entries in tuple(self._session_turns.items()):
            while entries and entries[0][0] <= cutoff:
                entries.popleft()
            if not entries:
                self._session_turns.pop(session_id, None)
        for reservation_id, (_, _, created) in tuple(self._reservations.items()):
            if created <= cutoff:
                self._reservations.pop(reservation_id, None)

    @staticmethod
    def _retry(entries: deque, now: float) -> int:
        oldest = entries[0][0] if isinstance(entries[0], tuple) else entries[0]
        return max(1, int(oldest + 3600 - now + 0.999))
