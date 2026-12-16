"""API authentication helpers."""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from hmac import compare_digest

# Cookie carrying a short-lived loopback session credential. The admin API key
# itself must never be written into a page or browser storage.
LOCAL_SESSION_COOKIE = "novacontrol_local_session"


@dataclass(frozen=True, slots=True)
class AuthenticationResult:
    authenticated: bool
    principal: str = "anonymous"
    reason: str | None = None


class LocalSessionTokens:
    """Opaque, short-lived credentials for a loopback browser session.

    The root page hands a local client an HttpOnly cookie holding one of these
    tokens instead of embedding the admin key in the HTML. The cookie
    authenticates every request the page makes (including the SSE stream and
    the isometric poll) without any script-readable credential. Tokens are
    random, expire after ``ttl_seconds``, and die with the process.
    """

    def __init__(
        self,
        ttl_seconds: float = 60 * 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._expiries: dict[str, float] = {}

    def mint(self) -> str:
        self._prune()
        token = secrets.token_urlsafe(32)
        self._expiries[token] = self._clock() + self.ttl_seconds
        return token

    def validate(self, token: str | None) -> bool:
        if not token:
            return False
        expires_at = self._expiries.get(token)
        if expires_at is None:
            return False
        if self._clock() >= expires_at:
            self._expiries.pop(token, None)
            return False
        return True

    def revoke(self, token: str | None) -> None:
        if token:
            self._expiries.pop(token, None)

    def _prune(self) -> None:
        now = self._clock()
        for token, expires_at in list(self._expiries.items()):
            if now >= expires_at:
                self._expiries.pop(token, None)


class ApiTokenAuthenticator:
    """Bearer-token authenticator used by REST and WebSocket entrypoints."""

    def __init__(self, token: str | None = None) -> None:
        self.token = token

    @property
    def enabled(self) -> bool:
        return bool(self.token)

    def authenticate(self, authorization: str | None) -> AuthenticationResult:
        if not self.enabled:
            return AuthenticationResult(True, principal="local")
        if not authorization or not authorization.startswith("Bearer "):
            return AuthenticationResult(False, reason="Missing bearer token.")
        candidate = authorization.removeprefix("Bearer ").strip()
        if compare_digest(candidate, self.token or ""):
            return AuthenticationResult(True, principal="api-token")
        return AuthenticationResult(False, reason="Invalid bearer token.")
