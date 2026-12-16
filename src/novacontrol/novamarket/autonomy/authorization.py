"""Persistent, scoped, revocable operator authorization for daily paper sessions.

The recurring paper-only schedule must not require a fresh confirmation every
morning, and it must not become a blanket "run anything" permission.  A grant
therefore names exactly what it authorizes:

* the exchanges (and only those),
* each exchange's portfolio ids,
* the instruments,
* fingerprints of the strategy, risk and execution configuration.

Any material change to one of those fingerprints invalidates the grant: the
operator must approve the new scope instead of inheriting the old one.  A grant
is always paper-only, never live, and never broker-connected; those are refused
at construction, not merely checked later.

The module is pure policy.  Persistence, audit events and revocation live in
:class:`novacontrol.novamarket.autonomy.store.AutonomyStore`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.autonomy.models import (
    BROKER_CONNECTED,
    LIVE_TRADING,
    PAPER_ONLY,
)


class AuthorizationError(ValueError):
    """The grant is malformed; nothing was changed."""


class AuthorizationCode(StrEnum):
    """Stable reasons an authorization decision was made."""

    VALID = "VALID"
    MISSING = "MISSING"
    EXPIRED = "EXPIRED"
    NOT_YET_EFFECTIVE = "NOT_YET_EFFECTIVE"
    REVOKED = "REVOKED"
    SCOPE_MISMATCH = "SCOPE_MISMATCH"
    EXCHANGE_NOT_COVERED = "EXCHANGE_NOT_COVERED"
    PORTFOLIO_NOT_COVERED = "PORTFOLIO_NOT_COVERED"
    NOT_RECURRING = "NOT_RECURRING"
    NOT_PAPER_ONLY = "NOT_PAPER_ONLY"
    LIVE_TRADING = "LIVE_TRADING"
    BROKER_CONNECTED = "BROKER_CONNECTED"


def _parse_time(value: object) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(UTC)


def _canonical(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=str
    )


def fingerprint(payload: Mapping[str, Any]) -> str:
    """A stable digest of an authorized configuration surface."""

    return hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class AuthorizationScope:
    """Exactly what one recurring paper-only grant covers."""

    exchanges: tuple[str, ...]
    portfolios: tuple[tuple[str, tuple[str, ...]], ...]
    instruments: tuple[str, ...]
    strategy_fingerprint: str
    risk_fingerprint: str
    execution_fingerprint: str

    def __post_init__(self) -> None:
        exchanges = tuple(
            dict.fromkeys(
                str(item or "").strip().upper()
                for item in self.exchanges
                if str(item or "").strip()
            )
        )
        if not exchanges:
            raise AuthorizationError("an authorization scope must name an exchange")
        object.__setattr__(self, "exchanges", exchanges)
        portfolios: list[tuple[str, tuple[str, ...]]] = []
        for mic, ids in self.portfolios:
            key = str(mic or "").strip().upper()
            if not key:
                raise AuthorizationError("a portfolio scope needs an exchange")
            values = tuple(
                dict.fromkeys(
                    str(item or "").strip()
                    for item in ids
                    if str(item or "").strip()
                )
            )
            if not values:
                raise AuthorizationError(
                    f"the {key} portfolio scope must name at least one portfolio"
                )
            portfolios.append((key, values))
        if not portfolios:
            raise AuthorizationError("an authorization scope must name a portfolio")
        object.__setattr__(self, "portfolios", tuple(portfolios))
        instruments = tuple(
            dict.fromkeys(
                str(item or "").strip().upper()
                for item in self.instruments
                if str(item or "").strip()
            )
        )
        if not instruments:
            raise AuthorizationError("an authorization scope must name an instrument")
        object.__setattr__(self, "instruments", instruments)
        for name in (
            "strategy_fingerprint",
            "risk_fingerprint",
            "execution_fingerprint",
        ):
            value = str(getattr(self, name) or "").strip()
            if not value:
                raise AuthorizationError(f"{name} must not be blank")
            object.__setattr__(self, name, value)

    def portfolio_ids(self, exchange: str) -> tuple[str, ...]:
        key = str(exchange or "").strip().upper()
        for mic, ids in self.portfolios:
            if mic == key:
                return ids
        return ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchanges": list(self.exchanges),
            "portfolios": {mic: list(ids) for mic, ids in self.portfolios},
            "instruments": list(self.instruments),
            "strategy_fingerprint": self.strategy_fingerprint,
            "risk_fingerprint": self.risk_fingerprint,
            "execution_fingerprint": self.execution_fingerprint,
        }

    def digest(self) -> str:
        """The digest compared against a current configuration surface."""

        return fingerprint(self.to_dict())

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> AuthorizationScope:
        portfolios = payload.get("portfolios")
        if not isinstance(portfolios, Mapping):
            raise AuthorizationError("the stored scope has no portfolio map")
        return cls(
            exchanges=tuple(payload.get("exchanges") or ()),
            portfolios=tuple(
                (str(mic), tuple(ids or ()))
                for mic, ids in portfolios.items()
            ),
            instruments=tuple(payload.get("instruments") or ()),
            strategy_fingerprint=str(payload.get("strategy_fingerprint") or ""),
            risk_fingerprint=str(payload.get("risk_fingerprint") or ""),
            execution_fingerprint=str(payload.get("execution_fingerprint") or ""),
        )


@dataclass(frozen=True, slots=True)
class AuthorizationCheck:
    """The verdict for one exchange at one instant, with its reason."""

    allowed: bool
    code: AuthorizationCode
    reason: str
    authorization_id: str = ""
    exchange: str = ""
    expires_at: str = ""
    remaining_seconds: float | None = None
    scope_fingerprint: str = ""
    required_fingerprint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "code": self.code.value,
            "reason": self.reason,
            "authorization_id": self.authorization_id,
            "exchange": self.exchange,
            "expires_at": self.expires_at,
            "remaining_seconds": (
                round(self.remaining_seconds, 3)
                if self.remaining_seconds is not None
                else None
            ),
            "scope_fingerprint": self.scope_fingerprint,
            "required_fingerprint": self.required_fingerprint,
        }


@dataclass(frozen=True, slots=True)
class AuthorizationGrant:
    """One durable operator grant for the recurring paper-only schedule."""

    authorization_id: str
    scope: AuthorizationScope
    granted_by: str
    granted_at: datetime
    effective_from: datetime
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    revocation_reason: str = ""
    reason: str = ""
    recurring: bool = True
    paper_only: bool = True
    live_trading: bool = False
    broker_connected: bool = False

    def __post_init__(self) -> None:
        identifier = str(self.authorization_id or "").strip()
        if not identifier:
            raise AuthorizationError("an authorization needs an id")
        object.__setattr__(self, "authorization_id", identifier)
        if not isinstance(self.scope, AuthorizationScope):
            raise AuthorizationError("an authorization needs an AuthorizationScope")
        for name in ("granted_at", "effective_from"):
            moment = getattr(self, name)
            if not isinstance(moment, datetime) or moment.tzinfo is None:
                raise AuthorizationError(f"{name} must be timezone-aware")
        if self.expires_at is not None:
            if self.expires_at.tzinfo is None:
                raise AuthorizationError("expires_at must be timezone-aware")
            if self.expires_at <= self.effective_from:
                raise AuthorizationError("expires_at must be after effective_from")
        if not str(self.granted_by or "").strip():
            raise AuthorizationError("an authorization needs the operator identity")
        if not self.recurring:
            raise AuthorizationError(
                "the daily schedule requires a recurring authorization; a "
                "one-time diagnostic must be granted as recurring with a short "
                "expiry instead"
            )
        if not self.paper_only or self.live_trading or self.broker_connected:
            raise AuthorizationError(
                "an authorization can only cover paper-only operation: "
                "paper_only=true, live_trading=false, broker_connected=false"
            )
        if not PAPER_ONLY or LIVE_TRADING or BROKER_CONNECTED:
            raise AuthorizationError(
                "the build's safety constants are not the approved paper-only state"
            )

    @property
    def revoked(self) -> bool:
        return self.revoked_at is not None

    def active_at(self, moment: datetime) -> bool:
        return self.check(
            exchange=self.scope.exchanges[0],
            required_fingerprint=self.scope.digest(),
            now=moment,
        ).allowed

    def check(
        self,
        *,
        exchange: str,
        required_fingerprint: str,
        now: datetime,
        portfolio_ids: Sequence[str] = (),
    ) -> AuthorizationCheck:
        """Return the verdict for one exchange, never a bare boolean."""

        if now.tzinfo is None:
            raise AuthorizationError("an authorization check needs a timezone-aware now")
        mic = str(exchange or "").strip().upper()
        base: dict[str, Any] = {
            "authorization_id": self.authorization_id,
            "exchange": mic,
            "expires_at": self.expires_at.isoformat() if self.expires_at else "",
            "scope_fingerprint": self.scope.digest(),
            "required_fingerprint": str(required_fingerprint or ""),
            "remaining_seconds": (
                (self.expires_at - now).total_seconds()
                if self.expires_at is not None
                else None
            ),
        }
        if self.revoked:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.REVOKED,
                reason=(
                    "the operator revoked this authorization"
                    + (f": {self.revocation_reason}" if self.revocation_reason else "")
                ),
                **base,
            )
        if now < self.effective_from:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.NOT_YET_EFFECTIVE,
                reason=(
                    "the authorization is not effective until "
                    f"{self.effective_from.isoformat()}"
                ),
                **base,
            )
        if self.expires_at is not None and now >= self.expires_at:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.EXPIRED,
                reason=(
                    "the authorization expired at "
                    f"{self.expires_at.isoformat()}; a new grant is required"
                ),
                **base,
            )
        if not self.paper_only or self.live_trading or self.broker_connected:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.NOT_PAPER_ONLY,
                reason="the grant does not describe paper-only operation",
                **base,
            )
        if not self.recurring:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.NOT_RECURRING,
                reason="the grant is not a recurring daily-session authorization",
                **base,
            )
        if mic not in self.scope.exchanges:
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.EXCHANGE_NOT_COVERED,
                reason=(
                    f"the authorization covers {', '.join(self.scope.exchanges)}, "
                    f"not {mic or 'an unnamed exchange'}"
                ),
                **base,
            )
        if required_fingerprint and required_fingerprint != self.scope.digest():
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.SCOPE_MISMATCH,
                reason=(
                    "the portfolio, instrument, strategy, risk or execution "
                    "configuration changed after this grant was issued; a new "
                    "authorization is required"
                ),
                **base,
            )
        allowed_ids = set(self.scope.portfolio_ids(mic))
        requested = {
            str(item or "").strip()
            for item in portfolio_ids
            if str(item or "").strip()
        }
        if requested and not requested.issubset(allowed_ids):
            outside = sorted(requested - allowed_ids)
            return AuthorizationCheck(
                allowed=False,
                code=AuthorizationCode.PORTFOLIO_NOT_COVERED,
                reason=(
                    "the authorization does not cover portfolio(s) "
                    + ", ".join(outside)
                ),
                **base,
            )
        return AuthorizationCheck(
            allowed=True,
            code=AuthorizationCode.VALID,
            reason="the recurring paper-only authorization covers this exchange",
            **base,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "authorization_id": self.authorization_id,
            "scope": self.scope.to_dict(),
            "scope_fingerprint": self.scope.digest(),
            "granted_by": self.granted_by,
            "granted_at": self.granted_at.isoformat(),
            "effective_from": self.effective_from.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "revocation_reason": self.revocation_reason,
            "reason": self.reason,
            "recurring": self.recurring,
            "paper_only": self.paper_only,
            "live_trading": self.live_trading,
            "broker_connected": self.broker_connected,
            "active": not self.revoked
            and self.expires_at is not None
            and datetime.now(UTC) < self.expires_at,
        }


def verify_authorization(
    grant: AuthorizationGrant | None,
    *,
    exchange: str,
    required_fingerprint: str,
    now: datetime,
    portfolio_ids: Sequence[str] = (),
) -> AuthorizationCheck:
    """Verify a grant, or report ``MISSING`` — the fail-closed default."""

    if grant is None:
        return AuthorizationCheck(
            allowed=False,
            code=AuthorizationCode.MISSING,
            reason=(
                "no recurring paper-only authorization is stored; the runtime "
                "may not start"
            ),
            exchange=str(exchange or "").strip().upper(),
            required_fingerprint=str(required_fingerprint or ""),
        )
    return grant.check(
        exchange=exchange,
        required_fingerprint=required_fingerprint,
        now=now,
        portfolio_ids=portfolio_ids,
    )


def build_scope(
    *,
    exchanges: Sequence[str],
    portfolios: Mapping[str, Sequence[str]],
    instruments: Sequence[str],
    strategy_fingerprint: str,
    risk_fingerprint: str,
    execution_fingerprint: str,
) -> AuthorizationScope:
    """Build a validated scope from an environment's own configuration."""

    return AuthorizationScope(
        exchanges=tuple(exchanges),
        portfolios=tuple((str(mic), tuple(ids)) for mic, ids in portfolios.items()),
        instruments=tuple(instruments),
        strategy_fingerprint=strategy_fingerprint,
        risk_fingerprint=risk_fingerprint,
        execution_fingerprint=execution_fingerprint,
    )


def parse_time(value: object) -> datetime | None:
    """Parse a stored ISO timestamp, or ``None``; never guesses a timezone."""

    return _parse_time(value)


def authorization_contract() -> dict[str, Any]:
    """The static grant rules, for status and audit surfaces."""

    return {
        "recurring": True,
        "paper_only": True,
        "live_trading": False,
        "broker_connected": False,
        "scope_fields": [
            "exchanges",
            "portfolios",
            "instruments",
            "strategy_fingerprint",
            "risk_fingerprint",
            "execution_fingerprint",
        ],
        "material_change_invalidates": True,
        "missing_grant_blocks": True,
        "expired_grant_blocks": True,
        "revoked_grant_blocks": True,
        "one_grant_per_operator_scope": True,
        "codes": [item.value for item in AuthorizationCode],
    }


__all__ = [
    "AuthorizationCheck",
    "AuthorizationCode",
    "AuthorizationError",
    "AuthorizationGrant",
    "AuthorizationScope",
    "authorization_contract",
    "build_scope",
    "fingerprint",
    "parse_time",
    "verify_authorization",
]
