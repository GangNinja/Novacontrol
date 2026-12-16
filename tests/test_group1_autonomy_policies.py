"""Group 1 — the three operator-approved automatic autonomy policies.

Policy A  learning may retune an automation's recurring interval (recorded,
          bounded, reversible).
Policy B  an objective task may launch its live agent pipeline (same permission
          layer and approval gate, idempotent, lifecycle-tracked).
Policy C  learning may adapt or deprecate a skill from evidence (versions kept,
          recorded, reversible, no safety control touched).
"""

from __future__ import annotations

import asyncio
import unittest
from datetime import UTC, datetime, timedelta

from novacontrol.automation import AutomationEngine, AutomationRunStatus, AutomationStatus
from novacontrol.automation import AUTOMATION_RUN_SCOPE
from novacontrol.automation.models import AutomationKind, AutomationTask
from novacontrol.automation.schedule import Schedule, ScheduleKind
from novacontrol.reliability.permissions import PermissionManager, RiskLevel
from novacontrol.operations import AutonomyLevel, OperationsManager, OperationsService, TaskOutcome
from novacontrol.operations.models import TaskState

from novacontrol.skills import SkillService
from novacontrol.skills.catalog import SkillCatalog
from novacontrol.skills.models import (
    Skill,
    SkillLifecycle,
    SkillReliability,
    SkillStep,
)

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


def _permissions() -> PermissionManager:
    manager = PermissionManager()
    manager.declare(
        AUTOMATION_RUN_SCOPE,
        risk_level=RiskLevel.HIGH,
        requires_confirmation=True,
        reversible=True,
        external_side_effect=False,
    )
    return manager


def _interval_task(seconds: float = 60.0, **changes: object) -> AutomationTask:
    values: dict[str, object] = {
        "request": "rotate the logs",
        "schedule": Schedule(kind=ScheduleKind.INTERVAL, every_seconds=seconds),
        "name": "rotate logs",
        "kind": AutomationKind.RECURRING,
        "status": AutomationStatus.SCHEDULED,
        "enabled": True,
        "approved": True,
        "requires_approval": False,
        "next_run_at": NOW,
    }
    values.update(changes)
    return AutomationTask(**values)  # type: ignore[arg-type]


class PolicyAScheduleAdaptationTests(unittest.TestCase):
    """Policy A: automatic, recorded schedule adaptation."""

    def test_a_failed_interval_run_widens_the_schedule_and_records_why(self) -> None:
        task = _interval_task()
        events: list[tuple[str, dict[str, object]]] = []
        engine = AutomationEngine(
            permissions=_permissions(), tasks=(task,), publish=lambda name, **kw: events.append((name, kw))
        )

        async def failing(_task: AutomationTask) -> None:
            raise RuntimeError("the export folder was missing")

        run = asyncio.run(engine.run_now(task.id, failing, now=NOW + timedelta(seconds=5)))

        self.assertIs(run.status, AutomationRunStatus.FAILED)
        updated = engine.get(task.id)
        self.assertEqual(updated.failure_count, 1)
        self.assertEqual(updated.schedule.every_seconds, 120.0)
        entry = updated.schedule_history[-1]
        self.assertEqual(entry["previous_seconds"], 60.0)
        self.assertEqual(entry["new_seconds"], 120.0)
        self.assertIn("failed", str(entry["reason"]))
        self.assertIn("failure_count=1", entry["evidence"])
        self.assertEqual(entry["actor"], "autonomy")
        self.assertIn("automation.schedule_adapted", [name for name, _ in events])
        # The widened interval is what the task is actually armed on.
        self.assertEqual(updated.next_run_at, updated.schedule.next_after(NOW + timedelta(seconds=5)))

    def test_a_second_change_inside_the_cooldown_is_refused(self) -> None:
        task = _interval_task()
        engine = AutomationEngine(permissions=_permissions(), tasks=(task,))
        engine.adapt_schedule(
            task.id, every_seconds=300.0, reason="operator asked for a slower cadence", now=NOW
        )
        with self.assertRaises(ValueError) as caught:
            engine.adapt_schedule(
                task.id,
                every_seconds=600.0,
                reason="another idea immediately afterwards",
                now=NOW + timedelta(seconds=1),
            )
        self.assertIn("cooldown", str(caught.exception))
        self.assertEqual(len(engine.get(task.id).schedule_history), 1)

    def test_rollback_restores_the_interval_that_was_replaced(self) -> None:
        task = _interval_task(seconds=900.0)
        engine = AutomationEngine(permissions=_permissions(), tasks=(task,))
        engine.adapt_schedule(
            task.id, every_seconds=1800.0, reason="runs were timing out", now=NOW
        )
        restored = engine.rollback_schedule(task.id, now=NOW + timedelta(seconds=90))
        self.assertEqual(restored.schedule.every_seconds, 900.0)
        self.assertEqual(restored.schedule_history[-1]["new_seconds"], 900.0)
        self.assertIn("rollback", str(restored.schedule_history[-1]["reason"]))

    def test_a_calendar_schedule_is_never_adapted(self) -> None:
        task = _interval_task(
            schedule=Schedule(kind=ScheduleKind.DAILY, time_of_day=datetime(2026, 1, 1, 9).time())
        )
        engine = AutomationEngine(permissions=_permissions(), tasks=(task,))
        with self.assertRaises(ValueError) as caught:
            engine.adapt_schedule(task.id, every_seconds=120.0, reason="move it", now=NOW)
        self.assertIn("calendar", str(caught.exception))

    def test_adaptation_stays_inside_the_interval_bounds(self) -> None:
        task = _interval_task(seconds=60.0)
        engine = AutomationEngine(permissions=_permissions(), tasks=(task,))
        adapted = engine.adapt_schedule(
            task.id, every_seconds=1e9, reason="an absurd request", now=NOW
        )
        self.assertLessEqual(float(adapted.schedule.every_seconds or 0), 6 * 3600.0)
        self.assertGreaterEqual(float(adapted.schedule.every_seconds or 0), 1.0)


class PolicyBLivePipelineTests(unittest.TestCase):
    """Policy B: an objective may launch its live agent pipeline."""

    def _service(self, *, runner, calls: list[str] | None = None) -> OperationsService:
        calls = calls if calls is not None else []

        async def execute(task) -> TaskOutcome:
            calls.append("single")
            return TaskOutcome(verified=True, detail="single agent run")

        return OperationsService(
            permissions=_permissions(),
            execute_task=execute,
            run_pipeline=runner,
        )

    def _objective(self, manager: OperationsManager) -> tuple[str, str]:
        objective = manager.create_objective(
            "Research", "compare three vendors", autonomy=AutonomyLevel.EXECUTE, now=NOW
        )
        objective, task = manager.add_task(
            objective.id,
            "Compare vendors",
            "compare three vendors on price and lead time",
            agent="pipeline:research",
            now=NOW,
        )
        return objective.id, task.id

    def test_an_objective_task_launches_the_live_pipeline_and_verifies_it(self) -> None:
        manager = OperationsManager()
        objective_id, task_id = self._objective(manager)
        launched: list[str] = []

        async def pipeline(task) -> TaskOutcome:
            launched.append(task.id)
            return TaskOutcome(
                verified=True,
                detail="collaboration collab:1 completed (parallel)",
                evidence=("collaboration:collab:1",),
                steps=tuple(task.steps),
            )

        service = OperationsService(
            manager, permissions=_permissions(), run_pipeline=pipeline
        )
        result = asyncio.run(service.run_task(objective_id, task_id, now=NOW))

        self.assertEqual(result["status"], "completed")
        self.assertEqual(launched, [task_id])
        stored = service.manager.get(objective_id).task(task_id)
        self.assertIs(stored.state, TaskState.COMPLETED)
        self.assertTrue(stored.verified)
        self.assertIn("collaboration:collab:1", stored.evidence)

    def test_a_pipeline_task_without_a_runner_is_blocked_not_run(self) -> None:
        manager = OperationsManager()
        objective_id, task_id = self._objective(manager)
        calls: list[str] = []

        async def execute(_task) -> TaskOutcome:  # the single-agent path must not be used
            calls.append("single")
            return TaskOutcome(verified=True, detail="should not happen")

        service = OperationsService(
            manager, permissions=_permissions(), execute_task=execute
        )
        result = asyncio.run(service.run_task(objective_id, task_id, now=NOW))

        self.assertEqual(result["status"], "blocked")
        self.assertIn("pipeline", result["reason"])
        self.assertEqual(calls, [])
        self.assertIs(
            service.manager.get(objective_id).task(task_id).state, TaskState.BLOCKED
        )

    def test_an_unapproved_pipeline_reaches_the_runner_unapproved_and_fails_honestly(self) -> None:
        manager = OperationsManager()
        objective_id, task_id = self._objective(manager)
        seen: list[bool] = []

        async def pipeline(task) -> TaskOutcome:
            seen.append(bool(task.approved))
            # What the collaboration engine does with authorize=False.
            return TaskOutcome(
                verified=False,
                detail="this collaboration writes or executes; pass authorize=true to run it",
                error="authorization required",
            )

        service = OperationsService(
            manager, permissions=_permissions(), run_pipeline=pipeline
        )
        result = asyncio.run(service.run_task(objective_id, task_id, now=NOW))

        self.assertEqual(seen, [False])
        self.assertEqual(result["status"], "failed")
        self.assertIs(
            service.manager.get(objective_id).task(task_id).state, TaskState.FAILED
        )

    def test_the_application_wires_the_pipeline_seam(self) -> None:
        """The real application must hand the operations service that seam."""
        from tempfile import TemporaryDirectory

        from novacontrol.application import NovaControlApplication

        with TemporaryDirectory() as directory:
            application = NovaControlApplication(data_dir=directory)
            self.assertIsNotNone(application.operations._run_pipeline)
            self.assertEqual(
                application.operations._run_pipeline,
                application._run_operation_pipeline,
            )

    def test_a_pipeline_that_raises_is_a_failed_task_not_a_completion(self) -> None:
        manager = OperationsManager()
        objective_id, task_id = self._objective(manager)

        async def pipeline(_task) -> TaskOutcome:
            raise RuntimeError("the model provider is unavailable")

        service = OperationsService(
            manager, permissions=_permissions(), run_pipeline=pipeline
        )
        result = asyncio.run(service.run_task(objective_id, task_id, now=NOW))

        self.assertEqual(result["status"], "failed")
        self.assertIn("model provider", result["reason"])
        self.assertIs(
            service.manager.get(objective_id).task(task_id).state, TaskState.FAILED
        )


def _skill(**changes: object) -> Skill:
    values: dict[str, object] = {
        "name": "copy a text file",
        "objective": "copy a text file",
        "steps": (SkillStep("copy {source} to {destination}"),),
        "lifecycle": SkillLifecycle.VALIDATED,
        "environments": ("any",),
    }
    values.update(changes)
    return Skill(**values)  # type: ignore[arg-type]


class PolicyCSkillCurationTests(unittest.TestCase):
    """Policy C: learning may adapt or deprecate a skill from evidence."""

    def _service(self, skill: Skill) -> SkillService:
        catalog = SkillCatalog()
        catalog.add(skill)
        return SkillService(catalog=catalog, permissions=_permissions())

    def test_adverse_evidence_deprecates_the_version_and_records_the_evidence(self) -> None:
        skill = _skill(reliability=SkillReliability(trials=5, successes=1, failures=4))
        service = self._service(skill)

        report = service.autonomy_review()

        self.assertTrue(report["enabled"])
        action = report["actions"][0]
        self.assertEqual(action["action"], "deprecated")
        self.assertEqual(action["version"], 1)
        self.assertIn("failed", action["reason"])
        self.assertIn("failures=4", action["evidence"])
        self.assertIs(service.catalog.get(skill.id, 1).lifecycle, SkillLifecycle.DEPRECATED)
        # The history is kept: the version object still exists.
        self.assertEqual(len(service.catalog.versions(skill.id)), 1)

    def test_a_restore_brings_the_version_back(self) -> None:
        skill = _skill(reliability=SkillReliability(trials=5, successes=1, failures=4))
        service = self._service(skill)
        service.autonomy_review()

        restored = service.restore_autonomy_action(skill.id, 1)

        self.assertIs(restored.lifecycle, SkillLifecycle.VALIDATED)
        self.assertIs(service.catalog.get(skill.id).lifecycle, SkillLifecycle.VALIDATED)
        self.assertEqual(service.autonomy_actions[-1]["action"], "restored")

    def test_insufficient_evidence_leaves_the_skill_alone(self) -> None:
        skill = _skill(reliability=SkillReliability(trials=1, successes=0, failures=1))
        service = self._service(skill)

        report = service.autonomy_review()

        self.assertEqual(report["actions"], [])
        self.assertIs(service.catalog.get(skill.id).lifecycle, SkillLifecycle.VALIDATED)

    def test_a_deprecated_skill_is_not_reported_twice(self) -> None:
        skill = _skill(reliability=SkillReliability(trials=5, successes=1, failures=4))
        service = self._service(skill)
        service.autonomy_review()

        second = service.autonomy_review()

        self.assertEqual(second["actions"], [])
        self.assertEqual(
            len([row for row in service.autonomy_actions if row["action"] == "deprecated"]),
            1,
        )

    def test_the_policy_can_be_switched_off(self) -> None:
        skill = _skill(reliability=SkillReliability(trials=5, successes=1, failures=4))
        service = self._service(skill)
        service.autonomy_enabled = False

        report = service.autonomy_review()

        self.assertFalse(report["enabled"])
        self.assertEqual(report["actions"], [])
        self.assertIs(service.catalog.get(skill.id).lifecycle, SkillLifecycle.VALIDATED)

    def test_repeated_transfer_failures_into_one_environment_produce_an_adaptation(self) -> None:
        skill = _skill(
            lifecycle=SkillLifecycle.VALIDATED,
            reliability=SkillReliability(trials=4, successes=4, failures=0, transfers_failed=3),
        )
        service = self._service(skill)
        for _ in range(3):
            service.adaptation_failures.append(
                {
                    "skill_id": skill.id,
                    "source_version": 1,
                    "goal": "copy a text file",
                    "environment": "linux",
                    "reasons": ["the step is declared for 'windows'"],
                    "at": NOW.isoformat(),
                }
            )

        report = service.autonomy_review()

        self.assertEqual(report["actions"][0]["action"], "adapted")
        versions = service.catalog.versions(skill.id)
        self.assertEqual(len(versions), 2)
        adapted = max(versions, key=lambda item: item.version)
        self.assertIs(adapted.lifecycle, SkillLifecycle.ADAPTED)
        # The source version is untouched and the adaptation is not trusted yet.
        self.assertIs(service.catalog.get(skill.id, 1).lifecycle, SkillLifecycle.VALIDATED)
        self.assertFalse(adapted.lifecycle is SkillLifecycle.VALIDATED)

    def test_adaptation_needs_more_than_one_failure(self) -> None:
        skill = _skill(
            reliability=SkillReliability(trials=4, successes=4, failures=0, transfers_failed=1)
        )
        service = self._service(skill)
        service.adaptation_failures.append(
            {
                "skill_id": skill.id,
                "source_version": 1,
                "goal": "copy a text file",
                "environment": "linux",
                "reasons": ["declared for windows"],
                "at": NOW.isoformat(),
            }
        )

        report = service.autonomy_review()

        self.assertEqual(report["actions"], [])
        self.assertEqual(len(service.catalog.versions(skill.id)), 1)
