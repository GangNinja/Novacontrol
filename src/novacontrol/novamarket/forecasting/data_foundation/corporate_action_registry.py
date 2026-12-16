"""Append-only corporate-action review and correction history."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum

from novacontrol.novamarket.forecasting.data_foundation.corporate_actions import (
    ConflictingCorporateActionError,
    CorporateAction,
    validate_action_set,
)


class ReviewStatus(StrEnum):
    """Review state of one action revision."""

    PROPOSED = "proposed"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


@dataclass(frozen=True, slots=True)
class ActionRevision:
    """One immutable version of an action with its review metadata."""

    action: CorporateAction
    version: int
    status: ReviewStatus
    reviewed_at: str
    reviewer: str
    note: str = ""
    source_sha256: str = ""

    def __post_init__(self) -> None:
        if self.version < 1:
            raise ValueError("version must be positive")
        if not self.reviewed_at.strip() or not self.reviewer.strip():
            raise ValueError("reviewed_at and reviewer are required")

    def to_dict(self) -> dict[str, object]:
        return {
            "action": self.action.to_dict(),
            "version": self.version,
            "status": self.status.value,
            "reviewed_at": self.reviewed_at,
            "reviewer": self.reviewer,
            "note": self.note,
            "source_sha256": self.source_sha256,
        }


class CorporateActionLedger:
    """Append-only revisions; corrections never edit an old revision in place."""

    def __init__(self, revisions: tuple[ActionRevision, ...] = ()) -> None:
        self._revisions: list[ActionRevision] = list(revisions)
        self._validate_history()

    def _validate_history(self) -> None:
        seen: set[tuple[str, int]] = set()
        for revision in self._revisions:
            key = (revision.action.key, revision.version)
            if key in seen:
                raise ValueError(f"duplicate action revision {key}")
            seen.add(key)
        for action_key in {revision.action.key for revision in self._revisions}:
            versions = sorted(
                revision.version
                for revision in self._revisions
                if revision.action.key == action_key
            )
            if versions != list(range(1, len(versions) + 1)):
                raise ValueError(f"non-contiguous revision history for {action_key}")

    def _latest(self, action_key: str) -> ActionRevision | None:
        revisions = [revision for revision in self._revisions if revision.action.key == action_key]
        return max(revisions, key=lambda revision: revision.version) if revisions else None

    def add(
        self,
        action: CorporateAction,
        *,
        status: ReviewStatus = ReviewStatus.VERIFIED,
        reviewed_at: str,
        reviewer: str,
        note: str = "",
        source_sha256: str = "",
    ) -> ActionRevision:
        """Import an action once; an identical replay is idempotent."""
        latest = self._latest(action.key)
        if latest is not None:
            if latest.action == action and latest.status is status:
                return latest
            raise ConflictingCorporateActionError(
                f"action {action.key} already has a revision; use correct()"
            )
        revision = ActionRevision(
            action=action,
            version=1,
            status=status,
            reviewed_at=reviewed_at,
            reviewer=reviewer,
            note=note,
            source_sha256=source_sha256,
        )
        self._revisions.append(revision)
        return revision

    def correct(
        self,
        action_key: str,
        action: CorporateAction,
        *,
        reviewed_at: str,
        reviewer: str,
        note: str = "",
        source_sha256: str = "",
    ) -> ActionRevision:
        """Supersede the latest verified revision with a new verified version."""
        if action.key != action_key:
            raise ValueError("correction must keep the same action key")
        latest = self._latest(action_key)
        if latest is None:
            raise KeyError(f"unknown action {action_key}")
        if latest.status is not ReviewStatus.VERIFIED:
            raise ValueError("only a verified action can be corrected")
        if action == latest.action:
            return latest
        superseded = replace(
            latest,
            status=ReviewStatus.SUPERSEDED,
            note=f"superseded by version {latest.version + 1}: {note}".strip(),
        )
        self._revisions[self._revisions.index(latest)] = superseded
        revision = ActionRevision(
            action=action,
            version=latest.version + 1,
            status=ReviewStatus.VERIFIED,
            reviewed_at=reviewed_at,
            reviewer=reviewer,
            note=note,
            source_sha256=source_sha256,
        )
        self._revisions.append(revision)
        return revision

    def reject(
        self,
        action_key: str,
        *,
        reviewed_at: str,
        reviewer: str,
        note: str = "",
    ) -> ActionRevision:
        """Mark the latest revision rejected without deleting its history."""
        latest = self._latest(action_key)
        if latest is None:
            raise KeyError(f"unknown action {action_key}")
        if latest.status is not ReviewStatus.VERIFIED:
            raise ValueError("only a verified action can be rejected")
        rejected = replace(
            latest,
            status=ReviewStatus.REJECTED,
            reviewed_at=reviewed_at,
            reviewer=reviewer,
            note=note,
        )
        self._revisions[self._revisions.index(latest)] = rejected
        return rejected

    def active(self) -> tuple[CorporateAction, ...]:
        """Latest verified action per key, in deterministic key order."""
        latest: dict[str, ActionRevision] = {}
        for revision in self._revisions:
            current = latest.get(revision.action.key)
            if current is None or revision.version > current.version:
                latest[revision.action.key] = revision
        actions = [
            revision.action
            for revision in latest.values()
            if revision.status is ReviewStatus.VERIFIED
        ]
        actions.sort(key=lambda action: action.key)
        return validate_action_set(actions)

    def effective_as_of(self, as_of: date) -> tuple[CorporateAction, ...]:
        """Active actions whose ex-date is on or before ``as_of``."""
        if isinstance(as_of, datetime) or not isinstance(as_of, date):
            raise TypeError("as_of must be datetime.date")
        return tuple(action for action in self.active() if action.ex_date <= as_of)

    def to_manifest(self) -> dict[str, object]:
        revisions = [
            revision.to_dict()
            for revision in sorted(
                self._revisions,
                key=lambda revision: (revision.action.key, revision.version),
            )
        ]
        payload: dict[str, object] = {
            "version": "phase7-corporate-action-ledger-v1",
            "revisions": revisions,
            "active_keys": [action.key for action in self.active()],
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        payload["manifest_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return payload


__all__ = [
    "ActionRevision",
    "CorporateActionLedger",
    "ReviewStatus",
]
