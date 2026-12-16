"""Versioned untouched-holdout reservation and contamination checks."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import next_session


class HoldoutStatus(StrEnum):
    """Whether a reserved holdout can be evaluated yet."""

    NOT_YET_EVALUABLE = "not_yet_evaluable"
    AVAILABLE = "available"
    BLOCKED = "blocked"


@dataclass(frozen=True, slots=True)
class HoldoutReservation:
    """A chronological window reserved for final evaluation only."""

    name: str
    horizon_sessions: int
    reserved_start_date: date
    latest_verified_session: date
    status: HoldoutStatus
    reason: str
    minimum_required_sessions: int
    reserved_end_date: date | None = None
    available_sessions: int = 0
    source: str = ""
    version: str = "phase7-holdout-v1"
    created_at: str = ""

    def __post_init__(self) -> None:
        if self.horizon_sessions < 1:
            raise ValueError("horizon_sessions must be positive")
        if self.minimum_required_sessions < self.horizon_sessions + 1:
            raise ValueError("minimum_required_sessions must cover the horizon plus one origin")
        if isinstance(self.reserved_start_date, datetime) or not isinstance(
            self.reserved_start_date, date
        ):
            raise ValueError("reserved_start_date must be datetime.date")
        if self.reserved_start_date <= self.latest_verified_session:
            raise ValueError("reserved holdout must start after the latest verified session")
        if self.reserved_end_date is not None and self.reserved_end_date < self.reserved_start_date:
            raise ValueError("reserved_end_date is before reserved_start_date")
        if self.status is HoldoutStatus.AVAILABLE:
            if self.reserved_end_date is None:
                raise ValueError("an available holdout needs a reserved end date")
            if self.available_sessions < self.minimum_required_sessions:
                raise ValueError("an available holdout needs enough sessions")
        if self.status is HoldoutStatus.NOT_YET_EVALUABLE and self.available_sessions >= (
            self.minimum_required_sessions
        ):
            raise ValueError("enough sessions exist; status should be available")
        if not self.reason.strip():
            raise ValueError("a holdout reservation needs a reason")

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "horizon_sessions": self.horizon_sessions,
            "reserved_start_date": self.reserved_start_date.isoformat(),
            "reserved_end_date": (
                None if self.reserved_end_date is None else self.reserved_end_date.isoformat()
            ),
            "latest_verified_session": self.latest_verified_session.isoformat(),
            "status": self.status.value,
            "reason": self.reason,
            "minimum_required_sessions": self.minimum_required_sessions,
            "available_sessions": self.available_sessions,
            "source": self.source,
            "version": self.version,
            "created_at": self.created_at,
        }


@dataclass(frozen=True, slots=True)
class SplitManifest:
    """Versioned development splits plus the untouched-holdout reservation."""

    version: str
    created_at: str
    latest_verified_session: date
    phase6_holdout_reused: bool
    phase6_holdout_start_dates: dict[str, date]
    development_splits: dict[str, dict[str, object]]
    holdout_reservations: tuple[HoldoutReservation, ...]
    dataset_content_sha256: str
    feature_names_sha256: str

    def __post_init__(self) -> None:
        if not self.holdout_reservations:
            raise ValueError("a split manifest needs at least one holdout reservation")
        if not self.dataset_content_sha256.strip():
            raise ValueError("dataset_content_sha256 is required")
        if not self.feature_names_sha256.strip():
            raise ValueError("feature_names_sha256 is required")

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "created_at": self.created_at,
            "latest_verified_session": self.latest_verified_session.isoformat(),
            "phase6_holdout_reused": self.phase6_holdout_reused,
            "phase6_holdout_start_dates": {
                name: value.isoformat()
                for name, value in sorted(self.phase6_holdout_start_dates.items())
            },
            "development_splits": self.development_splits,
            "holdout_reservations": [
                reservation.to_dict() for reservation in self.holdout_reservations
            ],
            "dataset_content_sha256": self.dataset_content_sha256,
            "feature_names_sha256": self.feature_names_sha256,
            "holdout_evaluated": False,
            "holdout_used_for_model_selection": False,
        }

    def manifest_sha256(self) -> str:
        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def assert_holdout_untouched(
        self,
        evaluated_dates: Sequence[date],
        *,
        include_phase6_reused: bool = True,
    ) -> None:
        """Raise if any evaluated date falls in a forbidden holdout window."""
        if not evaluated_dates:
            return
        forbidden: list[tuple[date, date | None, str]] = []
        for reservation in self.holdout_reservations:
            forbidden.append(
                (
                    reservation.reserved_start_date,
                    reservation.reserved_end_date,
                    f"new holdout {reservation.name}",
                )
            )
        if include_phase6_reused:
            for name, start in self.phase6_holdout_start_dates.items():
                forbidden.append(
                    (start, self.latest_verified_session, f"reused Phase 6 holdout {name}")
                )
        for day in evaluated_dates:
            if isinstance(day, datetime) or not isinstance(day, date):
                raise TypeError("evaluated dates must be datetime.date")
            for start, end, label in forbidden:
                if day >= start and (end is None or day <= end):
                    raise ValueError(f"evaluated date {day.isoformat()} is inside {label}")


def reserve_holdout(
    *,
    name: str,
    horizon_sessions: int,
    available_sessions: Sequence[date],
    latest_verified_session: date,
    source: str,
    created_at: str = "",
) -> HoldoutReservation:
    """Reserve the earliest available window, or mark it not yet evaluable."""
    sessions = sorted(set(available_sessions))
    minimum = horizon_sessions + 1
    if not sessions:
        start = next_session(latest_verified_session, "XNSE")
        return HoldoutReservation(
            name=name,
            horizon_sessions=horizon_sessions,
            reserved_start_date=start,
            latest_verified_session=latest_verified_session,
            status=HoldoutStatus.NOT_YET_EVALUABLE,
            reason="no verified session exists after the latest verified session",
            minimum_required_sessions=minimum,
            available_sessions=0,
            source=source,
            created_at=created_at,
        )
    start = sessions[0]
    if start <= latest_verified_session:
        raise ValueError("available sessions must start after the latest verified session")
    if len(sessions) < minimum:
        return HoldoutReservation(
            name=name,
            horizon_sessions=horizon_sessions,
            reserved_start_date=start,
            latest_verified_session=latest_verified_session,
            status=HoldoutStatus.NOT_YET_EVALUABLE,
            reason=f"only {len(sessions)} verified sessions; {minimum} are required",
            minimum_required_sessions=minimum,
            available_sessions=len(sessions),
            source=source,
            created_at=created_at,
        )
    return HoldoutReservation(
        name=name,
        horizon_sessions=horizon_sessions,
        reserved_start_date=start,
        reserved_end_date=sessions[minimum - 1],
        latest_verified_session=latest_verified_session,
        status=HoldoutStatus.AVAILABLE,
        reason=f"{len(sessions)} verified sessions are available",
        minimum_required_sessions=minimum,
        available_sessions=len(sessions),
        source=source,
        created_at=created_at,
    )


def build_phase7_split_manifest(
    *,
    latest_verified_session: date,
    phase6_boundaries: dict[str, tuple[date, date]],
    dataset_content_sha256: str,
    feature_names_sha256: str,
    created_at: str,
    source: str = "Phase 6 verified official bhavcopy panel",
) -> SplitManifest:
    """Build the Phase 7 manifest without evaluating the reserved holdout."""
    reservations: list[HoldoutReservation] = []
    development: dict[str, dict[str, object]] = {}
    for name, (development_cut, phase6_holdout_start) in sorted(phase6_boundaries.items()):
        horizon = {"short_1_session": 1, "medium_3_sessions": 3, "long_5_sessions": 5}[name]
        reservations.append(
            reserve_holdout(
                name=name,
                horizon_sessions=horizon,
                available_sessions=(),
                latest_verified_session=latest_verified_session,
                source=source,
                created_at=created_at,
            )
        )
        development[name] = {
            "development_cut_date": development_cut.isoformat(),
            "validation_end_date": phase6_holdout_start.isoformat(),
            "phase6_holdout_start_date": phase6_holdout_start.isoformat(),
            "evaluated_splits": ["train", "validation"],
            "holdout_evaluated": False,
        }
    return SplitManifest(
        version="phase7-split-manifest-v1",
        created_at=created_at,
        latest_verified_session=latest_verified_session,
        phase6_holdout_reused=True,
        phase6_holdout_start_dates={name: value[1] for name, value in phase6_boundaries.items()},
        development_splits=development,
        holdout_reservations=tuple(reservations),
        dataset_content_sha256=dataset_content_sha256,
        feature_names_sha256=feature_names_sha256,
    )


__all__ = [
    "HoldoutReservation",
    "HoldoutStatus",
    "SplitManifest",
    "build_phase7_split_manifest",
    "reserve_holdout",
]
