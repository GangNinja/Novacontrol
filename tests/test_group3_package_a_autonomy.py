"""Group 3 Package A — autonomous synthesis (35.22) and scheduler autonomy (36.22).

Deterministic fixtures only. No live provider, no network, no money path.
"""

from __future__ import annotations

import asyncio
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from novacontrol.business.models import SourceRef
from novacontrol.business.synthesis import synthesise_source_draft

NOW = datetime(2026, 12, 15, tzinfo=UTC)


def _source(url: str, text: str, *, age_days: int | None = 1, title: str = "") -> dict:
    row: dict = {"url": url, "title": title or url, "excerpt": text}
    if age_days is not None:
        row["retrieved_at"] = (NOW - timedelta(days=age_days)).isoformat()
    return row


PROBLEM = (
    "Small agencies lose money because invoice follow-up is manual. "
    "The problem is that unpaid invoices go unchased for weeks. "
    "The proposed solution is an automatic reminder that sends after 7 days."
)


class SynthesisTests(unittest.TestCase):
    def test_01_strong_supporting_evidence(self) -> None:
        """Also covers case 12: successful synthesis with traceable citations."""
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM)], now=NOW
        )
        self.assertEqual(result["status"], "draft")
        claim = result["claims"][0]
        self.assertIn("unpaid invoices go unchased", claim["problem_quote"])
        self.assertIn("automatic reminder", claim["solution_quote"])
        self.assertEqual(claim["source_url"], "https://example.com/a")
        self.assertTrue(claim["retrieved_at"])
        self.assertEqual(claim["basis"], "explicit_statement")
        self.assertFalse(result["opportunity_created"])
        self.assertNotEqual(result.get("status"), "validated")

    def test_02_insufficient_evidence(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", "Invoice software is popular this year.")],
            now=NOW,
        )
        self.assertEqual(result["status"], "refused")
        self.assertEqual(result["claims"], [])
        self.assertFalse(result["opportunity_created"])

    def test_03_unsupported_factual_claim(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", "Agencies are growing fast.")],
            now=NOW,
        )
        self.assertEqual(result["claims"], [])
        self.assertNotIn("statistic", str(result).lower())

    def test_04_fabricated_citation_attempt(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM)],
            now=NOW,
            requested_urls=["https://invented.example/never-retrieved"],
        )
        for claim in result["claims"]:
            self.assertEqual(claim["source_url"], "https://example.com/a")
        self.assertIn("https://invented.example/never-retrieved", result["rejected_citations"])

    def test_05_conflicting_sources(self) -> None:
        other = (
            "The problem is that unpaid invoices go unchased for weeks. "
            "The proposed solution is a monthly accountant review."
        )
        result = synthesise_source_draft(
            [
                _source("https://example.com/a", PROBLEM),
                _source("https://example.com/b", other),
            ],
            now=NOW,
        )
        self.assertEqual(result["status"], "conflicting")
        self.assertEqual(len(result["claims"]), 2)

    def test_06_duplicate_sources(self) -> None:
        result = synthesise_source_draft(
            [
                _source("https://example.com/a", PROBLEM),
                _source("https://example.com/a", PROBLEM),
            ],
            now=NOW,
        )
        self.assertEqual(len(result["claims"]), 1)
        self.assertEqual(result["duplicates_removed"], 1)

    def test_07_stale_evidence(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM, age_days=400)], now=NOW
        )
        self.assertEqual(result["status"], "draft")
        self.assertEqual(result["claims"][0]["freshness"], "stale")

    def test_08_missing_source_metadata(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM, age_days=None)], now=NOW
        )
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["missing_metadata"], ["https://example.com/a"])

    def test_09_partial_retrieval(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM)],
            now=NOW,
            expected_sources=3,
        )
        self.assertEqual(result["status"], "partial")
        self.assertIn("uncertainty", result)

    def test_10_retrieval_failure(self) -> None:
        result = synthesise_source_draft(None, now=NOW, retrieval_error="timeout")
        self.assertEqual(result["status"], "retrieval_failed")
        self.assertEqual(result["claims"], [])

    def test_11_source_relevance_failure(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", "The weather in Lisbon is mild in May.")],
            now=NOW,
        )
        self.assertEqual(result["claims"], [])

    def test_13_partial_synthesis_with_uncertainty(self) -> None:
        half = "The problem is that unpaid invoices go unchased for weeks."
        result = synthesise_source_draft([_source("https://example.com/a", half)], now=NOW)
        self.assertEqual(result["status"], "partial")
        self.assertIn("no explicit proposed solution", result["uncertainty"])

    def test_15_tool_failure_not_success(self) -> None:
        result = synthesise_source_draft(None, now=NOW, retrieval_error="provider exploded")
        self.assertNotIn(result["status"], {"draft", "validated", "completed"})

    def test_16_local_synthesis_without_providers(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM)], now=NOW, provider=None
        )
        self.assertEqual(result["status"], "draft")
        self.assertEqual(result["provider"], "local_deterministic")

    def test_17_no_implicit_paid_or_cloud_provider(self) -> None:
        result = synthesise_source_draft(
            [_source("https://example.com/a", PROBLEM)], now=NOW
        )
        self.assertFalse(result["external_call"])

    def test_14_abstention_when_required(self) -> None:
        result = synthesise_source_draft([], now=NOW)
        self.assertEqual(result["status"], "refused")
        self.assertFalse(result["opportunity_created"])

    def test_source_ref_staleness_matches_existing_rule(self) -> None:
        ref = SourceRef(
            id="s",
            title="t",
            url="https://example.com",
            retrieved_at=NOW - timedelta(days=200),
        )
        self.assertTrue(ref.stale(now=NOW))





# ── Scheduler autonomy (36.22) ────────────────────────────────────────────
import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from novacontrol.product.autonomy import SENSITIVE_ROLES, STATES  # noqa: E402
from novacontrol.product.errors import ProductValidationError  # noqa: E402
from novacontrol.product.models import TaskState  # noqa: E402
from novacontrol.product.service import ProductService  # noqa: E402
from test_phase36_product_pipeline import (  # noqa: E402
    architecture_inputs,
    make_service,
    opportunity_detail,
    plan_inputs,
    prd_inputs,
    ready_project,
    verified_executor,
)


async def _started_project(service):
    """A product with development started and READY tasks, but no run call made."""
    created = await service.create_project(
        opportunity_id="opp-1",
        name="Invoice Assistant",
        environment={
            "language": "python",
            "build_command": "python -m compileall src",
            "test_command": "python -m pytest",
        },
    )
    product_id = created["id"]
    service.generate_prd(product_id, prd_inputs(), actor="operator")
    service.approve_requirements(product_id, approved=True, actor="operator", note="ok")
    service.generate_architecture(product_id, architecture_inputs(), actor="operator")
    service.approve_architecture(product_id, approved=True, actor="operator", note="ok")
    service.create_plan(product_id, plan_inputs(), actor="operator")
    service.start_development(product_id, actor="operator")
    return service.detail(product_id)


def _tick(service, **kwargs):
    return asyncio.run(service.autonomous_tick(**kwargs))


def _project_tasks(service, product_id):
    return service._get(product_id).tasks()


def test_01_automatic_initialization(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    assert service.autonomy_status()["state"] == "not_initialized"
    assert service.start_autonomy()["state"] == "running"


def test_02_automatic_schedule_registration(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    service.start_autonomy()
    assert service.autonomy_status()["registered_schedules"] == 1


def test_03_automatic_dispatch_of_due_work(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    project = asyncio.run(_started_project(service))
    service.start_autonomy()
    result = _tick(service)
    assert result["dispatched"] >= 1
    assert result["dispatched_product_ids"] == [project["id"]]
    assert result["skipped"] == ""


def test_04_repeated_initialization_is_idempotent(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    service.start_autonomy()
    service.start_autonomy()
    assert service.autonomy_status()["registered_schedules"] == 1
    assert service.autonomy_status()["state"] == "running"


def test_05_duplicate_schedule_prevention(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    for _ in range(3):
        service.start_autonomy()
    assert service.autonomy_status()["registered_schedules"] == 1


def test_06_restart_recovery(tmp_path: Path) -> None:
    service, store = make_service(tmp_path)
    asyncio.run(ready_project(service))
    service.start_autonomy()
    _tick(service)
    restarted, _ = make_service(tmp_path, store=store)
    assert restarted.autonomy_status()["state"] == "not_initialized"
    assert restarted.start_autonomy()["state"] == "running"


def test_07_missed_schedule_recovery(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(_started_project(service))
    # The product was not ticked before a restart; the next tick must recover it.
    service.start_autonomy()
    result = _tick(service)
    assert result["dispatched"] >= 1


def test_08_delayed_dispatch_runs_on_next_tick(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(_started_project(service))
    service.start_autonomy()
    first = _tick(service, limit=0)
    second = _tick(service)
    assert first["dispatched"] == 0
    assert second["dispatched"] >= 1


def test_09_concurrent_ownership_exclusion(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(_started_project(service))
    service.start_autonomy()

    async def both():
        return await asyncio.gather(service.autonomous_tick(), service.autonomous_tick())

    first, second = asyncio.run(both())
    total = first["dispatched"] + second["dispatched"]
    project = next(iter(service._projects.values()))
    ran = [t for t in project.tasks() if t.get("attempts", 0) > 0]
    # Each task is attempted at most once across both concurrent ticks.
    assert all(int(t.get("attempts", 0)) <= 1 for t in ran)
    assert len(ran) == total


def test_10_task_failure_is_recorded(tmp_path: Path) -> None:
    def failing_executor(*args, **kwargs):
        raise RuntimeError("executor down")

    service, _ = make_service(tmp_path, executor=failing_executor)
    asyncio.run(_started_project(service))
    service.start_autonomy()
    result = _tick(service)
    project = next(iter(service._projects.values()))
    assert result["dispatched"] >= 1
    assert not any(t.get("status") == TaskState.COMPLETED.value for t in project.tasks())
    assert service.autonomy_status()["ticks"] == 1


def test_11_retry_and_idempotency(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(_started_project(service))
    service.start_autonomy()
    _tick(service)
    second = _tick(service)
    assert second["dispatched"] == 0


def test_12_shutdown_and_clean_restart(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    service.start_autonomy()
    assert service.stop_autonomy()["state"] == "stopped"
    result = _tick(service)
    assert result["skipped"] == "stopped"
    assert service.start_autonomy()["state"] == "running"


def test_13_initialization_failure_is_truthful(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    service._autonomy_fault = RuntimeError("boom")
    status = service.start_autonomy()
    assert status["state"] == "failed"
    assert status["last_error"] == "boom"


def test_14_dispatch_failure_is_truthful(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(ready_project(service))
    service.start_autonomy()

    async def broken(*args, **kwargs):
        raise RuntimeError("dispatch down")

    service.run_ready_tasks = broken
    result = _tick(service)
    assert result["dispatched"] == 0
    assert "dispatch down" in result["errors"][0]
    assert service.autonomy_status()["state"] == "degraded"


def test_15_truthful_persisted_status(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    service.start_autonomy()
    _tick(service)
    status = service.autonomy_status()
    assert status["state"] in STATES
    assert status["last_tick_at"]
    assert status["ticks"] == 1


def test_16_blocked_capability_remains_blocked(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    project = asyncio.run(ready_project(service))
    stored = service._get(project["id"])
    stored.tasks()[0]["role"] = "browser"
    stored.tasks()[0]["status"] = TaskState.READY.value
    service.start_autonomy()
    result = _tick(service)
    assert result["parked"] >= 1
    parked = [t for t in stored.tasks() if t.get("role") == "browser"]
    assert parked and parked[0]["status"] == TaskState.NEEDS_REVIEW.value
    assert "needs operator approval" in parked[0]["review_reason"]
    assert {"browser", "desktop_automation"} <= set(SENSITIVE_ROLES)


def test_17_no_unauthorized_financial_execution(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(ready_project(service))
    service.start_autonomy()
    result = _tick(service)
    assert result["financial_action"] is False
    assert service.autonomy_status()["financial_action"] is False


def test_18_no_external_provider_activation(tmp_path: Path) -> None:
    service, _ = make_service(tmp_path)
    asyncio.run(ready_project(service))
    service.start_autonomy()
    result = _tick(service)
    assert result["external_provider_used"] is False
    assert service.autonomy_status()["external_provider_used"] is False


# ── Product autonomy ticker wiring (Phase 36 row 22) ─────────────────────────


def test_19_product_autonomy_defaults_on_for_local_use() -> None:
    from novacontrol.core.config import ProductAutonomySettings

    settings = ProductAutonomySettings()
    assert settings.enabled is True
    assert settings.tick_seconds == 30.0
    assert ProductAutonomySettings.from_mapping({"enabled": False}).enabled is False


def test_20_disabled_switch_starts_no_ticker() -> None:
    from types import SimpleNamespace

    from novacontrol.application import NovaControlApplication
    from novacontrol.core.config import ProductAutonomySettings

    started: list[str] = []

    async def run() -> None:
        stub = SimpleNamespace(
            config=SimpleNamespace(product_autonomy=ProductAutonomySettings(enabled=False)),
            _product_autonomy_ticker=None,
            product_autonomy_enabled=lambda: False,
            _product_service_autonomy_state=lambda state: started.append(state),
            _product_autonomy_loop=lambda: started.append("loop"),
        )
        NovaControlApplication._start_product_autonomy_ticker(stub)  # type: ignore[arg-type]
        assert stub._product_autonomy_ticker is None

    asyncio.run(run())
    assert started == []


# --- Sensitive-role boundary (Package A workstream 3) -------------------------
# Each case forces a sensitive task to READY, then calls the direct run path.
# The executor counter proves whether the task body ran.


def _sensitive_setup(tmp_path: Path, role: str = "browser"):
    calls: list[str] = []

    def executor(task):
        calls.append(task.id)
        return verified_executor(task)

    service, store = make_service(tmp_path, executor=executor)
    project = asyncio.run(_started_project(service))
    stored = service._get(project["id"])
    target = stored.tasks()[0]
    target["role"] = role
    target["status"] = TaskState.READY.value
    target["dependencies"] = []
    return service, store, stored, target, calls


def _approval_row(
    target,
    *,
    expires_at: str,
    role: str | None = None,
    approved=True,
    actor="operator",
    kind="sensitive_task",
):
    return {
        "kind": kind,
        "target_id": target["id"],
        "approved": approved,
        "actor": actor,
        "role": role or target["role"],
        "expires_at": expires_at,
        "note": "",
        "at": NOW.isoformat(),
        "automated_recommendation": False,
    }


FUTURE = (datetime.now(UTC) + timedelta(days=1)).isoformat()
PAST = (NOW - timedelta(days=1)).isoformat()


def test_30_direct_run_refuses_unauthorized_sensitive_task(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    result = asyncio.run(service.run_task(stored.id, target["id"], actor="caller"))
    assert result["status"] == TaskState.NEEDS_REVIEW.value
    assert "needs operator approval" in result["review_reason"]
    assert calls == []
    events = [e for e in stored.events if e.get("type") == "sensitive_task_refused"]
    assert events and events[-1]["detail"]["authorized"] is False
    assert events[-1]["actor"] == "caller"


def test_31_manipulated_ready_record_still_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path, role="desktop_automation")
    target["status"] = TaskState.READY.value
    target["attempts"] = 0
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert target["status"] == TaskState.NEEDS_REVIEW.value


def test_32_missing_approval_refused_even_with_approval_for_other_task(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    other = {"id": "other-task", "role": "browser"}
    stored.approvals.append(_approval_row(other, expires_at=FUTURE))
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []


def test_33_unapproved_row_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    stored.approvals.append(_approval_row(target, expires_at=FUTURE, approved=False))
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert "no valid operator approval" in target["review_reason"]


def test_34_approval_without_named_actor_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    stored.approvals.append(_approval_row(target, expires_at=FUTURE, actor=""))
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []


def test_35_expired_approval_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    stored.approvals.append(_approval_row(target, expires_at=PAST))
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert "has expired" in target["review_reason"]


def test_36_malformed_expiry_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    for bad in ("not-a-date", (NOW + timedelta(days=1)).replace(tzinfo=None).isoformat(), ""):
        stored.approvals[:] = [_approval_row(target, expires_at=bad)]
        target["status"] = TaskState.READY.value
        asyncio.run(service.run_task(stored.id, target["id"]))
        assert "malformed expiry" in target["review_reason"]
    assert calls == []


def test_37_approval_for_different_role_refused(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    stored.approvals.append(_approval_row(target, expires_at=FUTURE, role="desktop_automation"))
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert "different role" in target["review_reason"]


def test_38_valid_approval_allows_execution_and_is_audited(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE, note="reviewed"
    )
    result = asyncio.run(service.run_task(stored.id, target["id"], actor="operator"))
    assert calls == [target["id"]]
    assert result["status"] == TaskState.COMPLETED.value
    assert result.get("review_reason", "") == ""
    kinds = [e.get("type") for e in stored.events]
    assert "sensitive_task_approved" in kinds
    assert "sensitive_task_refused" not in kinds[kinds.index("sensitive_task_approved"):]
    approved = [e for e in stored.events if e.get("type") == "sensitive_task_approved"][-1]
    assert approved["actor"] == "operator"
    assert approved["product_id"] == stored.id
    assert approved["at"]
    assert approved["detail"]["task_id"] == target["id"]
    assert approved["detail"]["authorized"] is True


def test_39_approval_api_rejects_bad_input(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    for kwargs in (
        {"actor": "", "expires_at": FUTURE},
        {"actor": "operator", "expires_at": PAST},
        {"actor": "operator", "expires_at": "tomorrow"},
        {
            "actor": "operator",
            "expires_at": (NOW + timedelta(days=1)).replace(tzinfo=None).isoformat(),
        },
    ):
        with pytest.raises(ProductValidationError):
            service.approve_sensitive_task(stored.id, target["id"], **kwargs)
    assert not [r for r in stored.approvals if r.get("kind") == "sensitive_task"]
    assert calls == []


def test_40_restart_does_not_upgrade_unauthorized_task(tmp_path: Path) -> None:
    service, store, stored, target, calls = _sensitive_setup(tmp_path)
    asyncio.run(service.run_task(stored.id, target["id"]))
    assert target["status"] == TaskState.NEEDS_REVIEW.value
    restarted = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
    )
    restarted._load()
    reloaded = restarted._get(stored.id)
    reloaded_task = reloaded.task(target["id"])
    reloaded_task["status"] = TaskState.READY.value
    asyncio.run(restarted.run_task(stored.id, target["id"]))
    assert calls == []
    assert reloaded_task["status"] == TaskState.NEEDS_REVIEW.value


def test_41_approval_row_survives_restart_and_allows_once_completed(tmp_path: Path) -> None:
    service, store, stored, target, calls = _sensitive_setup(tmp_path)
    service.approve_sensitive_task(stored.id, target["id"], actor="operator", expires_at=FUTURE)
    restarted = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
    )
    restarted._load()
    reloaded = restarted._get(stored.id)
    reloaded_task = reloaded.task(target["id"])
    reloaded_task["status"] = TaskState.READY.value
    asyncio.run(restarted.run_task(stored.id, target["id"]))
    assert calls == [target["id"]]
    again = asyncio.run(restarted.run_task(stored.id, target["id"]))
    assert again["status"] == TaskState.COMPLETED.value
    assert calls == [target["id"]]


def test_42_stale_review_reason_is_cleared_after_approval(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    refused = asyncio.run(service.run_task(stored.id, target["id"], actor="caller"))
    assert refused["status"] == TaskState.NEEDS_REVIEW.value
    assert "needs operator approval" in refused["review_reason"]
    service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE, note="reviewed"
    )
    assert target.get("review_reason", "") == ""
    service.retry_task(stored.id, target["id"], actor="operator")
    assert target["status"] == TaskState.READY.value
    result = asyncio.run(service.run_task(stored.id, target["id"], actor="operator"))
    assert calls == [target["id"]]
    assert result["status"] == TaskState.COMPLETED.value
    assert result.get("review_reason", "") == ""
    kinds = [e.get("type") for e in stored.events]
    assert kinds.index("sensitive_task_refused") < kinds.index("sensitive_task_approved")
    assert kinds.index("sensitive_task_approved") < kinds.index(
        "task_started", kinds.index("sensitive_task_approved")
    )


def test_43_restart_does_not_extend_approval_validity(tmp_path: Path) -> None:
    from datetime import UTC as _UTC

    service, store, stored, target, calls = _sensitive_setup(tmp_path)
    anchor = datetime.now(_UTC)
    service.approve_sensitive_task(
        stored.id,
        target["id"],
        actor="operator",
        expires_at=(anchor + timedelta(hours=1)).isoformat(),
    )
    restarted = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
        clock=lambda: anchor + timedelta(hours=2),
    )
    restarted._load()
    reloaded = restarted._get(stored.id)
    reloaded_task = reloaded.task(target["id"])
    reloaded_task["status"] = TaskState.READY.value
    result = asyncio.run(restarted.run_task(stored.id, target["id"]))
    assert calls == []
    assert result["status"] == TaskState.NEEDS_REVIEW.value
    assert "has expired" in result["review_reason"]


def test_44_approval_in_another_product_does_not_authorize(tmp_path: Path) -> None:
    from test_phase36_product_pipeline import (
        MemoryStore,
        architecture_inputs,
        opportunity_detail,
        plan_inputs,
        prd_inputs,
        verified_executor,
    )

    calls: list[str] = []

    def executor(task):
        calls.append(task.product_id)
        return verified_executor(task)

    service = ProductService(
        store=MemoryStore(),
        opportunities=lambda opportunity_id: opportunity_detail(opportunity_id=opportunity_id),
        workspace_root=tmp_path / "products",
        task_executor=executor,
        actor="operator",
    )

    async def seed(opportunity_id: str, name: str) -> str:
        created = await service.create_project(
            opportunity_id=opportunity_id, name=name, environment={"language": "python"}
        )
        product_id = created["id"]
        service.generate_prd(product_id, prd_inputs(), actor="operator")
        service.approve_requirements(product_id, approved=True, actor="operator", note="ok")
        service.generate_architecture(product_id, architecture_inputs(), actor="operator")
        service.approve_architecture(product_id, approved=True, actor="operator", note="ok")
        service.create_plan(product_id, plan_inputs(), actor="operator")
        service.start_development(product_id, actor="operator")
        return product_id

    first = asyncio.run(seed("opp-1", "First"))
    second = asyncio.run(seed("opp-2", "Second"))
    tasks_first = service._get(first).tasks()
    tasks_second = service._get(second).tasks()
    assert tasks_first[0]["id"] == tasks_second[0]["id"]
    for task in (tasks_first[0], tasks_second[0]):
        task["role"] = "browser"
        task["status"] = TaskState.READY.value
        task["dependencies"] = []
    service.approve_sensitive_task(
        first, tasks_first[0]["id"], actor="operator", expires_at=FUTURE
    )
    ran = asyncio.run(service.run_task(first, tasks_first[0]["id"], actor="operator"))
    assert ran["status"] == TaskState.COMPLETED.value
    refused = asyncio.run(service.run_task(second, tasks_second[0]["id"], actor="operator"))
    assert refused["status"] == TaskState.NEEDS_REVIEW.value
    assert "needs operator approval" in refused["review_reason"]
    assert calls == [first]


def test_45_interrupted_task_recovers_to_pending_and_stays_bounded(tmp_path: Path) -> None:
    service, store, stored, target, calls = _sensitive_setup(tmp_path, role="coding")
    target["status"] = TaskState.RUNNING.value
    target["attempts"] = 1
    service._persist()
    restarted = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
    )
    restarted._load()
    reloaded = restarted._get(stored.id)
    recovered = reloaded.task(target["id"])
    assert recovered["status"] == TaskState.PENDING.value
    assert "interrupted by a restart" in recovered["last_error"]
    assert recovered["attempts"] == 1
    assert calls == []
    restarted.start_autonomy()
    asyncio.run(restarted.autonomous_tick())
    assert recovered["status"] == TaskState.COMPLETED.value
    assert recovered["attempts"] == 2
    asyncio.run(restarted.autonomous_tick())
    assert recovered["attempts"] == 2
    assert calls.count(target["id"]) == 1


def _detail_task(service: ProductService, product_id: str, task_id: str) -> dict:
    detail = service.detail(product_id)
    return next(task for task in detail["plan"]["tasks"] if task["id"] == task_id)


def test_46_revoked_approval_blocks_execution_and_is_audited(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    approval = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE, note="reviewed"
    )
    approval_id = approval["approval_id"]
    assert approval_id.startswith("sapr-")
    assert _detail_task(service, stored.id, target["id"])["authorization"]["state"] == "approved"
    revoked = service.revoke_sensitive_task(
        stored.id,
        target["id"],
        actor="operator",
        approval_id=approval_id,
        note="no longer needed",
    )
    assert revoked["state"] == "revoked"
    assert revoked["approval_id"] == approval_id
    assert revoked["authorized"] is False
    assert revoked["already_revoked"] is False
    assert revoked["revoked_by"] == "operator"
    assert revoked["revoked_at"]
    assert revoked["task_status"] == TaskState.NEEDS_REVIEW.value
    assert "revoked" in revoked["review_reason"]
    # A READY task is rechecked by the run gate and the tick; the body never runs.
    target["status"] = TaskState.READY.value
    refused = asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert refused["status"] == TaskState.NEEDS_REVIEW.value
    assert "revoked" in refused["review_reason"]
    service.start_autonomy()
    target["status"] = TaskState.READY.value
    asyncio.run(service.autonomous_tick())
    assert calls.count(target["id"]) == 0
    assert target["status"] == TaskState.NEEDS_REVIEW.value
    assert "revoked" in target["review_reason"]
    events = [e for e in stored.events if e.get("type") == "sensitive_task_revoked"]
    assert len(events) == 1
    event = events[0]
    assert event["actor"] == "operator"
    assert event["product_id"] == stored.id
    assert event["at"]
    assert event["detail"]["task_id"] == target["id"]
    assert event["detail"]["approval_id"] == approval_id
    assert event["detail"]["authorized"] is False
    assert event["detail"]["approved_by"] == "operator"


def test_47_revocation_requires_a_named_actor(tmp_path: Path) -> None:
    from novacontrol.product.errors import ProductValidationError

    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE
    )
    with pytest.raises(ProductValidationError):
        service.revoke_sensitive_task(stored.id, target["id"], actor="   ")
    assert _detail_task(service, stored.id, target["id"])["authorization"]["state"] == "approved"
    result = asyncio.run(service.run_task(stored.id, target["id"], actor="operator"))
    assert result["status"] == TaskState.COMPLETED.value
    assert calls == [target["id"]]


def test_48_repeated_revocation_is_idempotent(tmp_path: Path) -> None:
    service, _, stored, target, _ = _sensitive_setup(tmp_path)
    approval = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE, note="reviewed"
    )
    first = service.revoke_sensitive_task(
        stored.id,
        target["id"],
        actor="operator",
        approval_id=approval["approval_id"],
        note="first revoke",
    )
    events_before = len([e for e in stored.events if e.get("type") == "sensitive_task_revoked"])
    rows_before = len(stored.approvals)
    again = service.revoke_sensitive_task(
        stored.id, target["id"], actor="other-operator", note="second revoke"
    )
    assert again["already_revoked"] is True
    assert again["revoked_by"] == "operator"
    assert again["revoked_at"] == first["revoked_at"]
    assert again["note"] == "first revoke"
    by_id = service.revoke_sensitive_task(
        stored.id, target["id"], actor="third-operator", approval_id=approval["approval_id"]
    )
    assert by_id["already_revoked"] is True
    assert by_id["revoked_at"] == first["revoked_at"]
    revoked_events = [
        e for e in stored.events if e.get("type") == "sensitive_task_revoked"
    ]
    assert len(revoked_events) == events_before
    assert len(stored.approvals) == rows_before
    assert _detail_task(service, stored.id, target["id"])["authorization"]["state"] == "revoked"


def test_49_restart_does_not_restore_revoked_approval(tmp_path: Path) -> None:
    service, store, stored, target, calls = _sensitive_setup(tmp_path)
    approval = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE
    )
    service.revoke_sensitive_task(
        stored.id,
        target["id"],
        actor="operator",
        approval_id=approval["approval_id"],
        note="revoked before restart",
    )
    restarted = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
    )
    restarted._load()
    reloaded = restarted._get(stored.id)
    reloaded_task = reloaded.task(target["id"])
    reloaded_task["status"] = TaskState.READY.value
    result = asyncio.run(restarted.run_task(stored.id, target["id"]))
    assert calls == []
    assert result["status"] == TaskState.NEEDS_REVIEW.value
    assert "revoked" in result["review_reason"]
    authorization = _detail_task(restarted, stored.id, target["id"])["authorization"]
    assert authorization["state"] == "revoked"
    assert authorization["revoked_by"] == "operator"
    assert authorization["approval_id"] == approval["approval_id"]


def test_50_authorization_read_model_distinguishes_states(tmp_path: Path) -> None:
    service, store, stored, target, _ = _sensitive_setup(tmp_path)
    never = _detail_task(service, stored.id, target["id"])["authorization"]
    assert never["state"] == "never_approved"
    assert "needs operator approval" in never["reason"]
    approval = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE
    )
    approved = _detail_task(service, stored.id, target["id"])["authorization"]
    assert approved["state"] == "approved"
    assert approved["reason"] == ""
    assert approved["approved_by"] == "operator"
    assert approved["approval_id"] == approval["approval_id"]
    assert approved["expires_at"]
    service.revoke_sensitive_task(stored.id, target["id"], actor="operator")
    revoked = _detail_task(service, stored.id, target["id"])["authorization"]
    assert revoked["state"] == "revoked"
    assert revoked["revoked_by"] == "operator"
    assert "revoked" in revoked["reason"]
    anchor = datetime.now(UTC)
    later = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: verified_executor(task),
        actor="operator",
        clock=lambda: anchor + timedelta(days=3),
    )
    later._load()
    assert _detail_task(later, stored.id, target["id"])["authorization"]["state"] == "revoked"
    other = stored.tasks()[1]
    assert "authorization" not in _detail_task(service, stored.id, other["id"])


def test_51_expired_state_is_reported_without_a_write(tmp_path: Path) -> None:
    service, store, stored, target, calls = _sensitive_setup(tmp_path)
    anchor = datetime.now(UTC)
    service.approve_sensitive_task(
        stored.id,
        target["id"],
        actor="operator",
        expires_at=(anchor + timedelta(hours=1)).isoformat(),
    )
    later = ProductService(
        store=store,
        opportunities=lambda opportunity_id: opportunity_detail(),
        workspace_root=tmp_path / "products",
        task_executor=lambda task: calls.append(task.id) or verified_executor(task),
        actor="operator",
        clock=lambda: anchor + timedelta(hours=2),
    )
    later._load()
    expired = _detail_task(later, stored.id, target["id"])["authorization"]
    assert expired["state"] == "expired"
    assert "has expired" in expired["reason"]
    reloaded_task = later._get(stored.id).task(target["id"])
    assert reloaded_task["status"] == TaskState.READY.value
    result = asyncio.run(later.run_task(stored.id, target["id"]))
    assert calls == []
    assert result["status"] == TaskState.NEEDS_REVIEW.value
    assert "has expired" in result["review_reason"]


def test_52_reapproval_after_revocation_is_a_new_decision(tmp_path: Path) -> None:
    service, _, stored, target, calls = _sensitive_setup(tmp_path)
    first = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE
    )
    service.revoke_sensitive_task(
        stored.id, target["id"], actor="operator", approval_id=first["approval_id"]
    )
    target["status"] = TaskState.READY.value
    refused = asyncio.run(service.run_task(stored.id, target["id"]))
    assert calls == []
    assert refused["status"] == TaskState.NEEDS_REVIEW.value
    second = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE, note="new decision"
    )
    assert second["approval_id"] != first["approval_id"]
    assert target.get("review_reason", "") == ""
    authorization = _detail_task(service, stored.id, target["id"])["authorization"]
    assert authorization["state"] == "approved"
    assert authorization["approval_id"] == second["approval_id"]
    service.retry_task(stored.id, target["id"], actor="operator")
    result = asyncio.run(service.run_task(stored.id, target["id"], actor="operator"))
    assert result["status"] == TaskState.COMPLETED.value
    assert calls == [target["id"]]
    rows = [
        row
        for row in stored.approvals
        if row.get("kind") == "sensitive_task" and row.get("target_id") == target["id"]
    ]
    assert [row["approval_id"] for row in rows] == [
        first["approval_id"],
        second["approval_id"],
    ]
    assert rows[0].get("revoked") is True
    assert rows[1].get("revoked") is not True


def test_53_revoke_rejects_unknown_approval_and_nonsensitive_task(tmp_path: Path) -> None:
    from novacontrol.product.errors import ProductConflict, ProductValidationError

    service, _, stored, target, _ = _sensitive_setup(tmp_path)
    with pytest.raises(ProductConflict):
        service.revoke_sensitive_task(stored.id, target["id"], actor="operator")
    other = stored.tasks()[1]
    with pytest.raises(ProductValidationError):
        service.revoke_sensitive_task(stored.id, other["id"], actor="operator")
    approval = service.approve_sensitive_task(
        stored.id, target["id"], actor="operator", expires_at=FUTURE
    )
    with pytest.raises(ProductConflict):
        service.revoke_sensitive_task(
            stored.id, target["id"], actor="operator", approval_id="sapr-doesnotexist"
        )
    authorization = _detail_task(service, stored.id, target["id"])["authorization"]
    assert authorization["approval_id"] == approval["approval_id"]
    assert authorization["state"] == "approved"
