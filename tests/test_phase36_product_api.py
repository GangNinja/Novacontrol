"""HTTP integration for the Phase 36 product pipeline."""

from __future__ import annotations

import os
import time
import unittest
from tempfile import TemporaryDirectory
from typing import Any
from unittest import mock

try:
    from fastapi.testclient import TestClient  # requires httpx
except Exception:  # pragma: no cover - optional dependency
    TestClient = None  # type: ignore[assignment]

from novacontrol.api.app import create_app
from novacontrol.application import NovaControlApplication
from novacontrol.browser import NoopBrowserRunner
from novacontrol.desktop import NoopDesktopRunner
from novacontrol.product.workspace import ProductWorkspace


def _detail(*, verdict: str = "validated", stage: str = "validated", conditions=()) -> dict[str, Any]:
    return {
        "id": "opp-api-1",
        "title": "API intake product",
        "description": "Product created through the HTTP surface.",
        "customer_problem": "A real recorded problem.",
        "proposed_solution": "A local workflow.",
        "target_audience": "Small teams",
        "industry": "Software",
        "category": "automation",
        "stage": stage,
        "report": {
            "verdict": verdict,
            "rationale": "Sourced evidence is recorded.",
            "evidence_gaps": list(conditions),
            "sections": [],
            "source_count": 2,
            "primary_count": 1,
            "stale_count": 0,
            "version": 2,
        },
        "score": {"weighted_score": 0.7, "evidence_coverage": 0.6},
        "evidence": [],
        "source_refs": [],
        "uncertainty": [],
        "tags": [],
    }


@unittest.skipIf(TestClient is None, "fastapi.testclient.TestClient requires httpx")
class ProductApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self._nova: NovaControlApplication | None = None
        self._patchers = [
            mock.patch(
                "novacontrol.api.app.NovaControlApplication",
                side_effect=self._isolated_application,
            ),
            mock.patch("novacontrol.application.LocalDesktopRunner", NoopDesktopRunner),
            mock.patch("novacontrol.application.PlaywrightBrowserRunner", NoopBrowserRunner),
        ]
        for patcher in self._patchers:
            patcher.start()
        self._client = TestClient(create_app())
        self._client.__enter__()
        assert self._nova is not None
        self._nova.product_pipeline._opportunities = lambda opportunity_id: _detail()
        self._nova.product_pipeline._workspace = ProductWorkspace(
            self._tmp.name + "/product-api-workspace"
        )

    def tearDown(self) -> None:
        self._client.__exit__(None, None, None)
        for patcher in reversed(self._patchers):
            patcher.stop()
        self._tmp.cleanup()

    def _isolated_application(self, **kwargs: object) -> NovaControlApplication:
        kwargs["data_dir"] = self._tmp.name
        app = NovaControlApplication(**kwargs)  # type: ignore[arg-type]
        self._nova = app
        return app

    def _create(self) -> dict[str, Any]:
        response = self._client.post(
            "/product/projects",
            json={
                "opportunity_id": "opp-api-1",
                "name": "API Product",
                "environment": {
                    "language": "python",
                    "build_command": "python -m compileall src",
                },
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_frontend_workspace_is_served_and_wired(self) -> None:
        page = self._client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("productPanel", page.text)
        self.assertIn("Product Development", page.text)
        self.assertIn("render-product.js", page.text)
        script = self._client.get("/static/js/render-product.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("renderProductProject", script.text)
        self.assertIn("setupProductWorkspace", script.text)
        self.assertIn("productPrdDependencies", page.text)
        self.assertIn("productPrdDependencies", script.text)
        self.assertIn("conditions/resolve", script.text)
        # The detail entry point must call a distinct implementation. Calling
        # loadProductProject from its own window wrapper recurses until the
        # browser freezes when an operator opens a product workspace.
        self.assertIn("async function loadProductProjectDetail(", script.text)
        self.assertIn("() => loadProductProjectDetail(id)", script.text)
        self.assertNotIn("() => loadProductProject(id)", script.text)
        # Internal refreshes must call the implementation, not the window
        # entry point; a wrapper call would start a second run() from inside
        # the first and break every mutation with an undefined detail.
        self.assertNotIn("return loadProductProject(productSelectedId)", script.text)
        self.assertNotIn("return loadProductProject(created.id)", script.text)

    def _sensitive_ready_product(self) -> tuple[str, str]:
        """Plan a product through HTTP-created state, then mark one task sensitive and READY."""
        from novacontrol.product.models import TaskState
        from test_phase36_product_pipeline import architecture_inputs, plan_inputs, prd_inputs

        assert self._nova is not None
        pipeline = self._nova.product_pipeline
        created = self._create()
        pid = created["id"]
        pipeline.generate_prd(pid, prd_inputs(), actor="operator")
        pipeline.approve_requirements(pid, approved=True, actor="operator", note="ok")
        pipeline.generate_architecture(pid, architecture_inputs(), actor="operator")
        pipeline.approve_architecture(pid, approved=True, actor="operator", note="ok")
        pipeline.create_plan(pid, plan_inputs(), actor="operator")
        pipeline.start_development(pid, actor="operator")
        stored = pipeline._get(pid)
        task = stored.tasks()[0]
        task["role"] = "browser"
        task["status"] = TaskState.READY.value
        task["dependencies"] = []
        return pid, task["id"]

    def test_sensitive_task_is_refused_over_http_until_a_named_approval_exists(self) -> None:
        from datetime import UTC, datetime, timedelta

        pid, tid = self._sensitive_ready_product()
        run_path = f"/product/projects/{pid}/tasks/{tid}/run"
        approval_path = f"/product/projects/{pid}/tasks/{tid}/sensitive-approval"

        # No approval: the run call returns the parked task and the task never executes.
        refused = self._client.post(run_path)
        self.assertEqual(refused.status_code, 200, refused.text)
        self.assertEqual(refused.json()["status"], "needs_review")
        self.assertIn("needs operator approval", refused.json()["review_reason"])
        # The supported detail API shows the same parked state and reason.
        parked = next(
            task
            for task in self._client.get(f"/product/projects/{pid}").json()["plan"]["tasks"]
            if task["id"] == tid
        )
        self.assertEqual(parked["status"], "needs_review")
        self.assertIn("needs operator approval", parked["review_reason"])

        # Malformed or expired approval is rejected at the API boundary.
        for body in (
            {},
            {"expires_at": "tomorrow"},
            {"expires_at": (datetime.now(UTC) - timedelta(days=1)).isoformat()},
        ):
            rejected = self._client.post(approval_path, json=body)
            self.assertIn(rejected.status_code, (400, 409, 422), rejected.text)

        # A valid approval is recorded for the authenticated principal, then the run succeeds.
        future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        approved = self._client.post(approval_path, json={"expires_at": future, "note": "reviewed"})
        self.assertEqual(approved.status_code, 200, approved.text)
        # The approver is the authenticated principal the API resolved, never a body field.
        self.assertTrue(approved.json()["actor"])
        self.assertNotEqual(approved.json()["actor"], "")

        # The refused task is parked in needs_review. The supported retry route
        # returns it to the queue; the next run then executes it through the gates.
        retried = self._client.post(f"/product/projects/{pid}/tasks/{tid}/retry")
        self.assertEqual(retried.status_code, 200, retried.text)
        ran = self._client.post(run_path)
        self.assertEqual(ran.status_code, 200, ran.text)
        # The gate now passes: the run starts. The executor's own outcome is
        # separate; here the browser stub returns no evidence, so the existing
        # evidence rule parks it. The sensitive gate must not refuse it again.
        self.assertNotIn("needs operator approval", ran.json().get("review_reason", ""))
        self.assertEqual(ran.json()["attempts"], 1)

        history = self._client.get(f"/product/projects/{pid}/history").json()["events"]
        types = [event["type"] for event in history]
        self.assertIn("sensitive_task_refused", types)
        self.assertIn("sensitive_task_approved", types)
        # Execution started only after the approval, and the refusal came first.
        self.assertLess(
            types.index("sensitive_task_refused"), types.index("sensitive_task_approved")
        )
        self.assertLess(types.index("sensitive_task_approved"), types.index("task_started"))
        self.assertNotIn("sk-", str(history))
        # The audit records name the approver, product, task and authorization outcome.
        approved_event = next(e for e in history if e["type"] == "sensitive_task_approved")
        self.assertTrue(approved_event["actor"])
        self.assertEqual(approved_event["product_id"], pid)
        self.assertEqual(approved_event["detail"]["task_id"], tid)
        self.assertIs(approved_event["detail"]["authorized"], True)
        self.assertTrue(approved_event["at"])
        refused_event = next(e for e in history if e["type"] == "sensitive_task_refused")
        self.assertIs(refused_event["detail"]["authorized"], False)
        self.assertEqual(refused_event["detail"]["task_id"], tid)

    def test_task_review_reason_is_rendered_in_the_workspace(self) -> None:
        script = self._client.get("/static/js/render-product.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("task.review_reason", script.text)

    def test_status_list_create_detail_and_history(self) -> None:
        status = self._client.get("/product/status")
        self.assertEqual(status.status_code, 200)
        self.assertFalse(status.json()["boundaries"]["external_launch_executed"])
        assert self._nova is not None
        self.assertEqual(self._nova.agent_registry.get("product-pipeline-agent").role.value, "project_manager")
        self.assertTrue(status.json()["configured"]["opportunity_loader"])
        self.assertTrue(status.json()["configured"]["agent_registry"])
        created = self._create()
        listing = self._client.get("/product/projects").json()
        self.assertEqual(listing["total"], 1)
        detail = self._client.get(f"/product/projects/{created['id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["opportunity_id"], "opp-api-1")
        history = self._client.get(f"/product/projects/{created['id']}/history")
        self.assertEqual(history.status_code, 200)
        self.assertTrue(history.json()["events"])
        duplicate = self._client.post(
            "/product/projects", json={"opportunity_id": "opp-api-1"}
        )
        self.assertEqual(duplicate.status_code, 409)
        missing = self._client.get("/product/projects/missing")
        self.assertEqual(missing.status_code, 404)

    def test_approval_endpoints_require_a_note_and_correct_bools(self) -> None:
        created = self._create()
        product_id = created["id"]
        prd = self._client.post(
            f"/product/projects/{product_id}/prd",
            json={
                "vision": "A tested product",
                "functional_requirements": ["Do the work"],
            },
        )
        self.assertEqual(prd.status_code, 200, prd.text)
        no_note = self._client.post(
            f"/product/projects/{product_id}/prd/approval",
            json={"approved": True, "note": ""},
        )
        self.assertEqual(no_note.status_code, 422)
        approved = self._client.post(
            f"/product/projects/{product_id}/prd/approval",
            json={"approved": True, "note": "Reviewed by operator."},
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        architecture = self._client.post(
            f"/product/projects/{product_id}/architecture", json={}
        )
        self.assertEqual(architecture.status_code, 200, architecture.text)
        bad_bool = self._client.post(
            f"/product/projects/{product_id}/architecture/approval",
            json={"approved": "yes", "note": "Reviewed."},
        )
        self.assertEqual(bad_bool.status_code, 422)
        bad_approval = self._client.post(
            f"/product/projects/{product_id}/architecture/approval",
            json={"approved": True, "note": "Reviewed."},
        )
        self.assertEqual(bad_approval.status_code, 200, bad_approval.text)
        plan = self._client.post(f"/product/projects/{product_id}/plan", json={})
        self.assertEqual(plan.status_code, 200, plan.text)
        started = self._client.post(
            f"/product/projects/{product_id}/development/start"
        )
        self.assertEqual(started.status_code, 200, started.text)
        cancelled = self._client.post(
            f"/product/projects/{product_id}/cancel", json={"reason": "Stop."}
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertTrue(cancelled.json()["cancelled"])

    def test_conditional_opportunity_requires_approval_payload(self) -> None:
        assert self._nova is not None
        self._nova.product_pipeline._opportunities = lambda opportunity_id: _detail(
            verdict="conditionally_validated",
            stage="conditionally_validated",
            conditions=["One interview remains."],
        )
        response = self._client.post(
            "/product/projects", json={"opportunity_id": "opp-api-1"}
        )
        self.assertEqual(response.status_code, 422)
        response = self._client.post(
            "/product/projects",
            json={
                "opportunity_id": "opp-api-1",
                "approved": True,
                "approval_note": "Proceed while the interview is scheduled.",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["conditions"], ["One interview remains."])

    def test_malformed_payloads_are_rejected(self) -> None:
        response = self._client.post(
            "/product/projects", json={"opportunity_id": "opp-api-1", "approved": "yes"}
        )
        self.assertEqual(response.status_code, 422)
        response = self._client.post(
            "/product/projects",
            json={"opportunity_id": "opp-api-1", "environment": "bad"},
        )
        self.assertEqual(response.status_code, 422)
        created = self._create()
        response = self._client.post(
            f"/product/projects/{created['id']}/workspace/files",
            json={"path": "../escape.py", "content": "x = 1"},
        )
        self.assertEqual(response.status_code, 422)
        response = self._client.post(
            f"/product/projects/{created['id']}/workspace/files",
            json={"path": "src/app.py", "content": "x = 1", "overwrite": "yes"},
        )
        self.assertEqual(response.status_code, 422)
        response = self._client.post(
            f"/product/projects/{created['id']}/build",
            json={
                "command": "python -m compileall src",
                "exit_code": 1,
                "validated": True,
            },
        )
        self.assertEqual(response.status_code, 422)

    def test_sensitive_approval_revocation_http_lifecycle(self) -> None:
        from datetime import UTC, datetime, timedelta

        pid, tid = self._sensitive_ready_product()
        task_path = f"/product/projects/{pid}/tasks/{tid}"
        approval_path = f"{task_path}/sensitive-approval"
        revoke_path = f"{approval_path}/revoke"

        def task_state() -> dict[str, Any]:
            detail = self._client.get(f"/product/projects/{pid}").json()
            return next(task for task in detail["plan"]["tasks"] if task["id"] == tid)

        self.assertEqual(task_state()["authorization"]["state"], "never_approved")
        missing = self._client.post(revoke_path, json={})
        self.assertEqual(missing.status_code, 409, missing.text)

        future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        approved = self._client.post(approval_path, json={"expires_at": future, "note": "reviewed"})
        self.assertEqual(approved.status_code, 200, approved.text)
        approval_id = approved.json()["approval_id"]
        self.assertTrue(approval_id.startswith("sapr-"))
        self.assertEqual(task_state()["authorization"]["state"], "approved")

        # The body actor is ignored: the revoker is the authenticated principal.
        revoked = self._client.post(
            revoke_path,
            json={"approval_id": approval_id, "actor": "mallory", "note": "no longer needed"},
        )
        self.assertEqual(revoked.status_code, 200, revoked.text)
        body = revoked.json()
        self.assertEqual(body["state"], "revoked")
        self.assertEqual(body["approval_id"], approval_id)
        self.assertFalse(body["already_revoked"])
        self.assertFalse(body["authorized"])
        self.assertTrue(body["revoked_by"])
        self.assertNotEqual(body["revoked_by"], "mallory")
        self.assertTrue(body["revoked_at"])
        self.assertEqual(body["task_status"], "needs_review")
        self.assertIn("revoked", body["review_reason"])
        parked = task_state()
        self.assertEqual(parked["authorization"]["state"], "revoked")
        self.assertEqual(parked["authorization"]["revoked_by"], body["revoked_by"])
        self.assertEqual(parked["status"], "needs_review")
        self.assertIn("revoked", parked["review_reason"])

        events_before = self._client.get(f"/product/projects/{pid}/history").json()["events"]
        again = self._client.post(revoke_path, json={"approval_id": approval_id})
        self.assertEqual(again.status_code, 200, again.text)
        self.assertTrue(again.json()["already_revoked"])
        self.assertEqual(again.json()["revoked_at"], body["revoked_at"])
        events_after = self._client.get(f"/product/projects/{pid}/history").json()["events"]
        self.assertEqual(
            len([e for e in events_before if e["type"] == "sensitive_task_revoked"]),
            len([e for e in events_after if e["type"] == "sensitive_task_revoked"]),
        )

        # A READY task is rechecked: retry queues it, the run gate refuses it again.
        retried = self._client.post(f"{task_path}/retry")
        self.assertEqual(retried.status_code, 200, retried.text)
        refused = self._client.post(f"{task_path}/run")
        self.assertEqual(refused.status_code, 200, refused.text)
        self.assertEqual(refused.json()["status"], "needs_review")
        self.assertIn("revoked", refused.json()["review_reason"])
        self.assertEqual(refused.json()["attempts"], 0)

        history = self._client.get(f"/product/projects/{pid}/history").json()["events"]
        revoke_events = [e for e in history if e["type"] == "sensitive_task_revoked"]
        self.assertEqual(len(revoke_events), 1)
        event = revoke_events[0]
        self.assertEqual(event["actor"], body["revoked_by"])
        self.assertEqual(event["product_id"], pid)
        self.assertTrue(event["at"])
        self.assertEqual(event["detail"]["task_id"], tid)
        self.assertEqual(event["detail"]["approval_id"], approval_id)
        self.assertIs(event["detail"]["authorized"], False)
        self.assertEqual(event["detail"]["approved_by"], approved.json()["actor"])
        rows = [
            row
            for row in self._client.get(f"/product/projects/{pid}").json()["approvals"]
            if row.get("kind") == "sensitive_task" and row.get("target_id") == tid
        ]
        self.assertEqual(len(rows), 1)
        self.assertIs(rows[0]["revoked"], True)
        self.assertEqual(rows[0]["revoked_by"], body["revoked_by"])
        self.assertEqual(rows[0]["approval_id"], approval_id)

    def test_task_authorization_states_are_rendered_in_the_workspace(self) -> None:
        script = self._client.get("/static/js/render-product.js")
        self.assertEqual(script.status_code, 200)
        for token in (
            "task.authorization",
            "Sensitive-task approval:",
            "Never approved",
            "Revoked",
            "Expired",
            "revocation_note",
        ):
            self.assertIn(token, script.text)


@unittest.skipIf(TestClient is None, "fastapi.testclient.TestClient requires httpx")
class ProductApiAuthTests(unittest.TestCase):
    def test_product_routes_require_the_configured_bearer_token(self) -> None:
        with TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"NOVACONTROL_API_TOKEN": "product-secret"}
        ), mock.patch(
            "novacontrol.api.app.NovaControlApplication",
            side_effect=lambda **kwargs: NovaControlApplication(data_dir=tmp),
        ), mock.patch(
            "novacontrol.application.LocalDesktopRunner", NoopDesktopRunner
        ), mock.patch(
            "novacontrol.application.PlaywrightBrowserRunner", NoopBrowserRunner
        ):
            with TestClient(create_app()) as client:
                unauthorized = client.get("/product/status")
                self.assertEqual(unauthorized.status_code, 401)
                authorized = client.get(
                    "/product/status",
                    headers={"Authorization": "Bearer product-secret"},
                )
                self.assertEqual(authorized.status_code, 200, authorized.text)

    def test_sensitive_revocation_route_requires_authentication(self) -> None:
        with (
            TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"NOVACONTROL_API_TOKEN": "product-secret"}),
            mock.patch(
                "novacontrol.api.app.NovaControlApplication",
                side_effect=lambda **kwargs: NovaControlApplication(data_dir=tmp),
            ),
            mock.patch("novacontrol.application.LocalDesktopRunner", NoopDesktopRunner),
            mock.patch("novacontrol.application.PlaywrightBrowserRunner", NoopBrowserRunner),
            TestClient(create_app()) as client,
        ):
            path = "/product/projects/missing/tasks/TASK-001/sensitive-approval/revoke"
            self.assertEqual(client.post(path, json={}).status_code, 401)
            self.assertEqual(
                client.post(
                    path, json={}, headers={"Authorization": "Bearer wrong"}
                ).status_code,
                401,
            )
            authorized = client.post(
                path, json={}, headers={"Authorization": "Bearer product-secret"}
            )
            self.assertEqual(authorized.status_code, 404, authorized.text)


@unittest.skipIf(TestClient is None, "fastapi.testclient.TestClient requires httpx")
class ProductAutonomyApplicationTests(unittest.TestCase):
    """The real application lifecycle: startup ticker -> tick -> run -> persisted result."""

    def _launch(self, data_dir: str) -> tuple[Any, NovaControlApplication]:
        from test_phase36_product_pipeline import opportunity_detail

        holder: dict[str, Any] = {}

        def build(**kwargs: object) -> NovaControlApplication:
            kwargs["data_dir"] = data_dir
            app = NovaControlApplication(**kwargs)  # type: ignore[arg-type]
            holder["app"] = app
            return app

        with mock.patch("novacontrol.api.app.NovaControlApplication", side_effect=build), \
                mock.patch("novacontrol.application.LocalDesktopRunner", NoopDesktopRunner), \
                mock.patch("novacontrol.application.PlaywrightBrowserRunner", NoopBrowserRunner):
            api_app = create_app()
        nova = holder["app"]
        nova.product_pipeline._opportunities = lambda opportunity_id: opportunity_detail(
            opportunity_id=opportunity_id
        )
        nova.product_pipeline._workspace = ProductWorkspace(os.path.join(data_dir, "products"))
        return api_app, nova

    def _seed(self, client: Any, nova: NovaControlApplication) -> str:
        from test_phase36_product_pipeline import (
            architecture_inputs,
            plan_inputs,
            prd_inputs,
        )

        created = client.post(
            "/product/projects",
            json={
                "opportunity_id": "opp-autonomy-1",
                "name": "Autonomy App Product",
                "environment": {"language": "python", "build_command": "python -m compileall src"},
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        pid = created.json()["id"]
        for path, body in (
            ("prd", prd_inputs()),
            ("prd/approval", {"approved": True, "note": "ok"}),
            ("architecture", architecture_inputs()),
            ("architecture/approval", {"approved": True, "note": "ok"}),
            ("plan", plan_inputs()),
        ):
            response = client.post(f"/product/projects/{pid}/{path}", json=body)
            self.assertEqual(response.status_code, 200, f"{path}: {response.text}")
        # TASK-001 becomes a sensitive browser task. No manual run route is called.
        nova.product_pipeline._get(pid).tasks()[0]["role"] = "browser"
        started = client.post(f"/product/projects/{pid}/development/start")
        self.assertEqual(started.status_code, 200, started.text)
        return pid

    def _wait_for(self, predicate: Any, *, timeout: float = 15.0) -> Any:
        deadline = time.time() + timeout
        while time.time() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(0.2)
        self.fail("condition was not reached in time")

    def test_ticker_runs_ready_tasks_without_a_manual_run_call_and_parks_sensitive(self) -> None:
        with TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS": "0.5"}
        ):
            api_app, nova = self._launch(tmp)
            with TestClient(api_app) as client:
                pid = self._seed(client, nova)

                def tasks() -> dict[str, dict[str, Any]]:
                    detail = client.get(f"/product/projects/{pid}").json()
                    return {task["id"]: task for task in detail["plan"]["tasks"]}

                rows = self._wait_for(
                    lambda: (
                        rows
                        if (rows := tasks())["TASK-001"]["status"] == "needs_review"
                        and rows["TASK-002"]["status"] == "completed"
                        else None
                    )
                )
                detail = client.get(f"/product/projects/{pid}").json()
                started = [e for e in detail["events"] if e["type"] == "task_started"]
                self.assertTrue(started)
                self.assertTrue(all(e["actor"] == "autonomy" for e in started))
                self.assertEqual(rows["TASK-002"]["status"], "completed")
                self.assertEqual(rows["TASK-002"]["attempts"], 1)
                self.assertEqual(rows["TASK-001"]["status"], "needs_review")
                self.assertEqual(rows["TASK-001"]["attempts"], 0)
                self.assertIn("needs operator approval", rows["TASK-001"]["review_reason"])
                self.assertEqual(rows["TASK-003"]["status"], "pending")
                autonomy = client.get("/product/status").json()["autonomy"]
                self.assertEqual(autonomy["state"], "running")
                self.assertGreaterEqual(autonomy["ticks"], 1)
                self.assertGreaterEqual(autonomy["dispatched_total"], 1)
                self.assertGreaterEqual(autonomy["parked_total"], 1)
                self.assertFalse(autonomy["financial_action"])
                self.assertFalse(autonomy["external_provider_used"])
                self.assertIn("browser", autonomy["sensitive_roles"])
                # Further ticks never run the same task twice.
                time.sleep(1.2)
                later = tasks()
                self.assertEqual(later["TASK-001"]["attempts"], 0)
                self.assertEqual(later["TASK-002"]["attempts"], 1)
                self.assertEqual(later["TASK-003"]["attempts"], 0)
            self.assertEqual(nova.product_pipeline.autonomy_status()["state"], "stopped")
            sys_ticks = nova.product_pipeline.autonomy_status()["ticks"]
            time.sleep(0.7)
            self.assertEqual(nova.product_pipeline.autonomy_status()["ticks"], sys_ticks)
            # Restart on the same store: state recovers and nothing executes twice.
            with mock.patch.dict(
                os.environ, {"NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS": "0.5"}
            ):
                api_app2, nova2 = self._launch(tmp)
                with TestClient(api_app2) as client2:
                    before = {
                        task["id"]: (task["status"], task["attempts"])
                        for task in client2.get(f"/product/projects/{pid}").json()["plan"]["tasks"]
                    }
                    time.sleep(1.6)
                    after_detail = client2.get(f"/product/projects/{pid}").json()
                    after = {
                        task["id"]: (task["status"], task["attempts"])
                        for task in after_detail["plan"]["tasks"]
                    }
                    self.assertEqual(before, after)
                    self.assertEqual(after["TASK-002"], ("completed", 1))
                    self.assertEqual(after["TASK-001"], ("needs_review", 0))
                    self.assertGreaterEqual(nova2.product_pipeline.autonomy_status()["ticks"], 1)
                    self.assertTrue(
                        any(e["type"] == "task_started" for e in after_detail["events"])
                    )

    def test_sensitive_task_runs_through_the_tick_only_after_http_approval(self) -> None:
        from datetime import UTC, datetime, timedelta

        with TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS": "0.5"}
        ):
            api_app, nova = self._launch(tmp)
            with TestClient(api_app) as client:
                pid = self._seed(client, nova)

                def rows() -> dict[str, dict[str, Any]]:
                    detail = client.get(f"/product/projects/{pid}").json()
                    return {task["id"]: task for task in detail["plan"]["tasks"]}

                self._wait_for(lambda: rows()["TASK-001"]["status"] == "needs_review")
                future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
                approved = client.post(
                    f"/product/projects/{pid}/tasks/TASK-001/sensitive-approval",
                    json={"expires_at": future, "note": "reviewed"},
                )
                self.assertEqual(approved.status_code, 200, approved.text)
                retried = client.post(f"/product/projects/{pid}/tasks/TASK-001/retry")
                self.assertEqual(retried.status_code, 200, retried.text)
                ran = self._wait_for(
                    lambda: rows()["TASK-001"] if rows()["TASK-001"]["attempts"] == 1 else None
                )
                self.assertEqual(ran["attempts"], 1)
                self.assertNotIn("needs operator approval", ran.get("review_reason", ""))
                detail = client.get(f"/product/projects/{pid}").json()
                types = [e["type"] for e in detail["events"]]
                self.assertIn("sensitive_task_refused", types)
                self.assertIn("sensitive_task_approved", types)
                self.assertLess(
                    types.index("sensitive_task_refused"), types.index("sensitive_task_approved")
                )
                started = [
                    e
                    for e in detail["events"]
                    if e["type"] == "task_started" and e["detail"].get("task_id") == "TASK-001"
                ]
                self.assertTrue(started)
                self.assertEqual(started[-1]["actor"], "autonomy")
