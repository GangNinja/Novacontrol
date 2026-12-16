"""Fail-closed readiness aggregation for the paper runtime.

The 30 November 2026 C7 preflight reported ``ready=true`` with 20 PASS, 3 NOT
RUN and 2 WARN. The gate only appended a blocker for a missing daily session;
every other prerequisite was advisory, so an unverified mandatory condition
could not make readiness false. That is a fail-OPEN gate.

This module is the ONE readiness aggregator, and it decides from EXPLICIT
mandatory prerequisites rather than from aggregate counts:

* A mandatory requirement is satisfied only by ``PASS``.
* A mandatory ``WARN`` blocks unless it carries a documented non-blocking
  reason; the downgrade is itself reported.
* A mandatory ``NOT RUN``, ``BLOCKED`` or ``FAIL`` blocks.
* An unrecognised status is treated as ``BLOCKED`` (fail closed), never as a
  pass.
* A required check that is absent from the evidence is synthesised as
  ``BLOCKED``, so a check that never ran cannot silently vanish.
* Optional diagnostics never block, and never hide a mandatory failure.
* Every unmet requirement is listed with the reason it is unmet.

Callers own the checks; this module owns only the verdict. Do not add a second
readiness calculation beside it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from novacontrol.novamarket.contracts import ConfigurationError


class ReadinessError(ConfigurationError):
    """The readiness evidence itself is malformed."""


class RequirementStatus(StrEnum):
    """The only statuses a prerequisite may report."""

    PASS = "PASS"
    WARN = "WARN"
    NOT_RUN = "NOT RUN"
    BLOCKED = "BLOCKED"
    FAIL = "FAIL"


_STATUS_ALIASES: Mapping[str, RequirementStatus] = {
    "PASS": RequirementStatus.PASS,
    "PASSED": RequirementStatus.PASS,
    "OK": RequirementStatus.PASS,
    "WARN": RequirementStatus.WARN,
    "WARNING": RequirementStatus.WARN,
    "NOT RUN": RequirementStatus.NOT_RUN,
    "NOTRUN": RequirementStatus.NOT_RUN,
    "SKIPPED": RequirementStatus.NOT_RUN,
    "BLOCKED": RequirementStatus.BLOCKED,
    "FAIL": RequirementStatus.FAIL,
    "FAILED": RequirementStatus.FAIL,
    "ERROR": RequirementStatus.FAIL,
}


def coerce_status(value: object) -> RequirementStatus | None:
    """Return the known status, or ``None`` when the value is not recognisable."""

    if isinstance(value, RequirementStatus):
        return value
    text = str(value or "").strip().upper().replace("_", " ")
    return _STATUS_ALIASES.get(text)


@dataclass(frozen=True, slots=True)
class Requirement:
    """One prerequisite, its status and the evidence behind it."""

    name: str
    status: RequirementStatus | str
    mandatory: bool = True
    detail: object = None
    #: Only a mandatory WARN may be downgraded, and only with a written reason.
    non_blocking_reason: str = ""

    def __post_init__(self) -> None:
        name = str(self.name or "").strip()
        if not name:
            raise ReadinessError("a readiness requirement needs a name")
        object.__setattr__(self, "name", name)
        if not isinstance(self.mandatory, bool):
            raise ReadinessError(f"{name}: mandatory must be a boolean")
        object.__setattr__(
            self, "non_blocking_reason", str(self.non_blocking_reason or "").strip()
        )


@dataclass(frozen=True, slots=True)
class RequirementEvaluation:
    """A requirement after the verdict has been applied."""

    name: str
    status: RequirementStatus
    mandatory: bool
    satisfied: bool
    reason: str
    detail: object = None
    reported_status: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "precondition": self.name,
            "status": self.status.value,
            "reported_status": self.reported_status or self.status.value,
            "mandatory": self.mandatory,
            "satisfied": self.satisfied,
            "reason": self.reason,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    """The verdict plus every unmet requirement and its reason."""

    ready: bool
    generated_at: str
    requirements: tuple[RequirementEvaluation, ...]
    blocking: tuple[str, ...]
    unmet: tuple[dict[str, Any], ...]
    counts: Mapping[str, int]

    @property
    def mandatory_failures(self) -> tuple[str, ...]:
        return self.blocking

    def item(self, name: str) -> RequirementEvaluation | None:
        for row in self.requirements:
            if row.name == name:
                return row
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ready": self.ready,
            "generated_at": self.generated_at,
            "blocking": list(self.blocking),
            "unmet": [dict(row) for row in self.unmet],
            "counts": dict(self.counts),
            "items": [row.to_dict() for row in self.requirements],
        }


def _reason(requirement: Requirement, resolved: RequirementStatus) -> str:
    detail = requirement.detail
    text = ""
    if isinstance(detail, str):
        text = detail.strip()
    elif isinstance(detail, Mapping):
        for key in ("reason", "error", "detail", "why", "message"):
            value = detail.get(key)
            if isinstance(value, str) and value.strip():
                text = value.strip()
                break
        if not text:
            reasons = detail.get("reasons")
            if isinstance(reasons, (list, tuple)):
                text = "; ".join(
                    str(item).strip() for item in reasons if str(item).strip()
                )
    if resolved is RequirementStatus.WARN:
        if requirement.non_blocking_reason:
            return f"non-blocking warning: {requirement.non_blocking_reason}"
        return (
            "mandatory warning has no documented non-blocking justification"
            + (f": {text}" if text else "")
        )
    if resolved is RequirementStatus.NOT_RUN:
        return "mandatory check did not run" + (f": {text}" if text else "")
    if resolved is RequirementStatus.BLOCKED:
        return "blocked" + (f": {text}" if text else "")
    if resolved is RequirementStatus.FAIL:
        return "failed" + (f": {text}" if text else "")
    return ""


def evaluate_readiness(
    requirements: Sequence[Requirement],
    *,
    required: Sequence[str] = (),
    now: datetime | None = None,
) -> ReadinessReport:
    """Apply fail-closed semantics to the collected prerequisites.

    ``required`` names the prerequisites that MUST be present. A required name
    with no evidence is reported as BLOCKED, which is what stops an aggregate
    status from hiding a mandatory prerequisite that was simply not checked.
    """

    if requirements is None:
        raise ReadinessError("readiness needs a requirement sequence")
    seen: set[str] = set()
    evaluations: list[RequirementEvaluation] = []
    for requirement in requirements:
        if not isinstance(requirement, Requirement):
            raise ReadinessError(
                f"readiness item must be a Requirement, got {type(requirement).__name__}"
            )
        if requirement.name in seen:
            raise ReadinessError(
                f"duplicate readiness requirement {requirement.name!r}; one check "
                "cannot be counted twice"
            )
        seen.add(requirement.name)

    for name in required:
        key = str(name or "").strip()
        if not key:
            raise ReadinessError("a required readiness name must not be blank")
        if key in seen:
            continue
        seen.add(key)
        requirements = tuple(requirements) + (
            Requirement(
                name=key,
                status=RequirementStatus.BLOCKED,
                mandatory=True,
                detail="no evidence was supplied for this mandatory check",
            ),
        )

    for requirement in requirements:
        resolved = coerce_status(requirement.status)
        reported = str(requirement.status)
        if resolved is None:
            resolved = RequirementStatus.BLOCKED
            reason = (
                f"unrecognised status {reported!r}; treated as BLOCKED (fail closed)"
            )
            satisfied = False
        elif resolved is RequirementStatus.PASS:
            satisfied = True
            reason = ""
        elif resolved is RequirementStatus.WARN:
            satisfied = bool(requirement.non_blocking_reason) and requirement.mandatory
            if not requirement.mandatory:
                satisfied = True
                reason = "optional warning" + (
                    f": {requirement.non_blocking_reason}"
                    if requirement.non_blocking_reason
                    else ""
                )
            else:
                reason = _reason(requirement, resolved)
        else:
            satisfied = not requirement.mandatory
            reason = (
                _reason(requirement, resolved)
                if requirement.mandatory
                else f"optional diagnostic: {resolved.value}"
            )
        evaluations.append(
            RequirementEvaluation(
                name=requirement.name,
                status=resolved,
                mandatory=requirement.mandatory,
                satisfied=satisfied,
                reason=reason,
                detail=requirement.detail,
                reported_status=reported if resolved is not requirement.status else "",
            )
        )

    blocking = tuple(row.name for row in evaluations if not row.satisfied)
    unmet = tuple(
        {
            "precondition": row.name,
            "status": row.status.value,
            "mandatory": row.mandatory,
            "reason": row.reason,
        }
        for row in evaluations
        if not row.satisfied
    )
    counts = {
        "pass": sum(row.status is RequirementStatus.PASS for row in evaluations),
        "fail": sum(row.status is RequirementStatus.FAIL for row in evaluations),
        "blocked": sum(row.status is RequirementStatus.BLOCKED for row in evaluations),
        "not_run": sum(row.status is RequirementStatus.NOT_RUN for row in evaluations),
        "warn": sum(row.status is RequirementStatus.WARN for row in evaluations),
        "mandatory": sum(row.mandatory for row in evaluations),
        "blocking": len(blocking),
    }
    moment = now or datetime.now(UTC)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ReadinessError("readiness needs a timezone-aware 'now'")
    return ReadinessReport(
        ready=not blocking,
        generated_at=moment.isoformat(),
        requirements=tuple(evaluations),
        blocking=blocking,
        unmet=unmet,
        counts=counts,
    )


__all__ = [
    "ReadinessError",
    "ReadinessReport",
    "Requirement",
    "RequirementEvaluation",
    "RequirementStatus",
    "coerce_status",
    "evaluate_readiness",
]
