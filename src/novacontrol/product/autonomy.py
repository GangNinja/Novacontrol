"""Local autonomy for product development tasks (Phase 36 row 22, Package A).

The autonomy loop runs READY product tasks on a bounded tick, without a manual
run call. It never runs a sensitive task: a task whose role can act on a real
UI or desktop is parked for operator approval instead.

No financial, order, transfer, deploy or external-provider path is reachable
from here. The loop only calls ``ProductService.run_task`` through the existing
run path, so every existing verification, event and audit rule still applies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

# Roles that can act on a real browser or desktop. Parked, never auto-run.
SENSITIVE_ROLES = frozenset({"browser", "desktop_automation"})

STATES = (
    "not_initialized",
    "initializing",
    "running",
    "degraded",
    "recovering",
    "stopped",
    "failed",
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class ProductAutonomy:
    """Lifecycle and observable status for the product autonomy loop."""

    state: str = "not_initialized"
    registered_schedules: int = 0
    ticks: int = 0
    last_tick_at: str = ""
    last_error: str = ""
    dispatched_total: int = 0
    parked_total: int = 0
    errors: list[str] = field(default_factory=list)

    def set_state(self, state: str) -> None:
        if state not in STATES:
            raise ValueError(f"unknown autonomy state: {state}")
        self.state = state

    def register(self) -> None:
        # One schedule per product tick. Repeat calls never add a second one.
        self.registered_schedules = 1

    def record_tick(self, *, dispatched: int, parked: int, errors: list[str]) -> None:
        self.ticks += 1
        self.last_tick_at = _now()
        self.dispatched_total += dispatched
        self.parked_total += parked
        self.errors = errors[-5:]
        self.last_error = errors[-1] if errors else ""
        if errors:
            self.set_state("degraded")
        elif self.state in {"degraded", "recovering", "initializing"}:
            self.set_state("running")

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "registered_schedules": self.registered_schedules,
            "ticks": self.ticks,
            "last_tick_at": self.last_tick_at,
            "last_error": self.last_error,
            "dispatched_total": self.dispatched_total,
            "parked_total": self.parked_total,
            "sensitive_roles": sorted(SENSITIVE_ROLES),
            "financial_action": False,
            "external_provider_used": False,
        }


__all__ = ["SENSITIVE_ROLES", "STATES", "ProductAutonomy"]
