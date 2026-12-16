"""Group 2 IG-1 — Phase 32 preferences as a bounded Phase 33 input.

The tests deliberately use the real Phase 32 ``PersonalKnowledgeService`` and
the real Phase 33 router. Provider calls are faked so no model download or paid
network request occurs.
"""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

from novacontrol.api.app import create_app
from novacontrol.application import NovaControlApplication
from novacontrol.brain.brain import NovaBrain
from novacontrol.brain.models import BrainRequest
from novacontrol.browser import NoopBrowserRunner
from novacontrol.desktop import NoopDesktopRunner

try:
    from fastapi.testclient import TestClient
except Exception:  # pragma: no cover - httpx is optional in some installations
    TestClient = None  # type: ignore[assignment]

from novacontrol.models.adaptive import (
    AdaptiveModelRouter,
    ModelEndpoint,
    ModelRole,
    ProviderKind,
    ProviderRecord,
    RoutingPreferences,
    TaskProfile,
)
from novacontrol.models.profiles import ModelCapability, ModelProfile, ModelRegistry
from novacontrol.memory import (
    KnowledgeCategory,
    KnowledgeKind,
    KnowledgePrivacy,
    KnowledgeSource,
    MemoryManager,
    PersonalKnowledgeService,
    SqliteMemoryStore,
)


class _FakeMonitor:
    def __init__(self, available_bytes: int = 16 * 1024**3) -> None:
        self.available_bytes = available_bytes

    def available_ram_bytes(self) -> int:
        return self.available_bytes

    def total_ram_bytes(self) -> int:
        return self.available_bytes

    def fits(self, required: int | None) -> bool:
        return required is None or required <= self.available_bytes


class _CountingAdapter:
    def __init__(self, text: str = "ok") -> None:
        self.text = text
        self.calls = 0

    async def complete(self, messages: list[dict[str, str]], **_: Any) -> str:
        self.calls += 1
        return self.text


class _FakeManager:
    def __init__(self, profiles: list[ModelProfile], monitor: _FakeMonitor) -> None:
        self.monitor = monitor
        self.registry = ModelRegistry(profiles, with_defaults=False)

    def provider_name(self) -> str:
        return "ollama"

    def acquire(self, model: str, *, force: bool = False) -> None:
        return None

    def begin_activity(self, model: str) -> None:
        return None

    def release_after_use(self, model: str) -> bool:
        return True


def _profile(
    name: str,
    capabilities: frozenset[ModelCapability],
    *,
    provider: str = "ollama",
    parameters_b: float | None = None,
    memory_bytes: int | None = None,
) -> ModelProfile:
    return ModelProfile(
        name=name,
        capabilities=capabilities,
        provider=provider,
        context_length=32768,
        parameters_b=parameters_b,
        memory_bytes=memory_bytes,
        declared=True,
    )


def _router(
    *,
    monitor: _FakeMonitor | None = None,
    allow_cloud: bool = True,
    prefer_local: bool = True,
) -> AdaptiveModelRouter:
    profiles = [
        _profile(
            "tiny:2b",
            frozenset({ModelCapability.TEXT}),
            parameters_b=2,
            memory_bytes=1024**3,
        ),
        _profile(
            "coder:7b",
            frozenset(
                {
                    ModelCapability.TEXT,
                    ModelCapability.CODING,
                    ModelCapability.REASONING,
                }
            ),
            parameters_b=7,
            memory_bytes=4 * 1024**3,
        ),
        _profile(
            "embed:1b",
            frozenset({ModelCapability.EMBEDDINGS}),
        ),
    ]
    router = AdaptiveModelRouter(
        _FakeManager(profiles, monitor or _FakeMonitor()),  # type: ignore[arg-type]
        preferences=RoutingPreferences(
            allow_cloud=allow_cloud,
            prefer_local=prefer_local,
            max_concurrency=1,
        ),
    )
    router.register_provider(
        ProviderRecord(
            provider_id="cloud:test",
            label="Test cloud",
            kind=ProviderKind.CLOUD,
            models=("cloud-small",),
        )
    )
    router.register_cloud_model(
        provider_id="cloud:test",
        model="cloud-small",
        label="Test cloud",
    )
    return router


def _preferences(
    key: str,
    value: str,
    *,
    scope: str = "",
    record_id: str = "memory-1",
) -> dict[str, Any]:
    return {
        "id": record_id,
        "key": key,
        "value": value,
        "content": f"{key}={value}",
        "confidence": 0.96,
        "source": "test",
        "source_type": "user",
        "version": 1,
        "scope": scope,
        "verified": True,
    }


class PersonalKnowledgeRoutingProjectionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.service = PersonalKnowledgeService(
            MemoryManager(SqliteMemoryStore(Path(self._tmp.name) / "memory.sqlite3"))
        )
        await self.service.load()

    async def asyncTearDown(self) -> None:
        self._tmp.cleanup()

    async def _remember(self, content: str, **fields: Any) -> Any:
        result = await self.service.remember(
            content,
            category=fields.pop("category", KnowledgeCategory.PREFERENCE),
            kind=fields.pop("kind", KnowledgeKind.PREFERENCE),
            source_type=fields.pop("source_type", KnowledgeSource.USER),
            source=fields.pop("source", "test:user"),
            **fields,
        )
        self.assertTrue(result.ok, result.to_dict())
        self.assertIsNotNone(result.record)
        return result.record

    async def test_explicit_current_preference_has_provenance(self) -> None:
        record = await self._remember("I prefer local models for coding")
        context = self.service.routing_preferences("write a Python function")
        self.assertTrue(context["available"])
        self.assertEqual(len(context["preferences"]), 1)
        signal = context["preferences"][0]
        self.assertEqual(signal["id"], record.id)
        self.assertEqual(signal["key"], "execution_location")
        self.assertEqual(signal["value"], "local")
        self.assertEqual(signal["scope"], "code")
        self.assertEqual(signal["source_type"], "user")
        self.assertEqual(signal["version"], 1)
        self.assertTrue(signal["verified"])
        self.assertGreater(signal["confidence"], 0.9)

    async def test_irrelevant_preference_is_not_a_routing_signal(self) -> None:
        await self._remember("I prefer a dark dashboard theme")
        context = self.service.routing_preferences("summarise this report")
        self.assertEqual(context["preferences"], [])
        self.assertEqual(context["ignored"], [])

    async def test_project_scoped_preference_requires_a_relevant_task(self) -> None:
        await self._remember("I prefer local models", project="atlas")
        unrelated = self.service.routing_preferences("answer this question")
        self.assertEqual(unrelated["preferences"], [])
        self.assertTrue(
            any(
                "project-scoped preference not referenced" in row["reason"]
                for row in unrelated["ignored"]
            )
        )
        related = self.service.routing_preferences("answer this question for atlas")
        self.assertEqual(related["preferences"][0]["project"], "atlas")

    async def test_inferred_conflict_is_excluded_and_reported(self) -> None:
        await self._remember("I prefer local models")
        await self._remember(
            "The user probably prefers cloud models",
            source_type=KnowledgeSource.INFERENCE,
        )
        context = self.service.routing_preferences("answer this question")
        self.assertEqual(len(context["preferences"]), 1)
        self.assertEqual(context["preferences"][0]["value"], "local")
        self.assertTrue(
            any("not explicit verified user evidence" in row["reason"] for row in context["ignored"])
        )
        self.assertFalse(
            any("cloud" in str(row).lower() for row in context["ignored"]),
            "inferred content must not be echoed in the ignored metadata",
        )

    async def test_correction_replaces_the_current_signal_without_a_cache(self) -> None:
        record = await self._remember("I prefer local models")
        before = self.service.routing_preferences("answer this question")
        self.assertEqual(before["preferences"][0]["value"], "local")

        corrected = await self.service.correct(record.id, "I prefer cloud models")
        self.assertEqual(corrected.record.version, 2)
        after = self.service.routing_preferences("answer this question")
        self.assertEqual(len(after["preferences"]), 1)
        self.assertEqual(after["preferences"][0]["value"], "cloud")
        self.assertEqual(after["preferences"][0]["version"], 2)
        self.assertEqual(after["preferences"][0]["source_type"], "correction")
        self.assertFalse(any(item["value"] == "local" for item in after["preferences"]))

    async def test_deletion_removes_the_signal_immediately(self) -> None:
        record = await self._remember("I prefer local models")
        self.assertTrue(self.service.routing_preferences("task")["preferences"])
        deleted = await self.service.delete(record.id)
        self.assertTrue(deleted)
        context = self.service.routing_preferences("task")
        self.assertEqual(context["preferences"], [])

    async def test_private_and_sensitive_preferences_are_excluded(self) -> None:
        await self._remember(
            "I prefer local models but this is private",
            privacy=KnowledgePrivacy.PRIVATE,
        )
        await self._remember(
            "I prefer cloud models but this is sensitive",
            privacy=KnowledgePrivacy.SENSITIVE,
        )
        context = self.service.routing_preferences("task")
        self.assertEqual(context["preferences"], [])
        # The reason may name the boundary, but never the record's content.
        self.assertFalse(
            any("local models" in str(row).lower() for row in context["ignored"])
        )
        self.assertFalse(
            any("cloud models" in str(row).lower() for row in context["ignored"])
        )

    async def test_unloaded_service_returns_a_safe_unavailable_context(self) -> None:
        service = PersonalKnowledgeService(
            MemoryManager(SqliteMemoryStore(Path(self._tmp.name) / "unloaded.sqlite3"))
        )
        context = service.routing_preferences("answer this")
        self.assertFalse(context["available"])
        self.assertIn("not loaded", context["reason"])
        self.assertEqual(context["preferences"], [])

    async def test_malformed_record_does_not_break_projection(self) -> None:
        self.service.records["broken"] = SimpleNamespace(
            id="broken",
            category=KnowledgeCategory.PREFERENCE,
            kind=KnowledgeKind.PREFERENCE,
            content="I prefer local models",
            predicate="",
            effective_status=lambda: (_ for _ in ()).throw(RuntimeError("bad record")),
        )
        context = self.service.routing_preferences("task")
        self.assertTrue(context["available"])
        self.assertEqual(context["preferences"], [])

    async def test_superseded_record_is_not_the_current_preference(self) -> None:
        old = await self._remember("I prefer local models")
        replacement = await self.service.remember(
            "I prefer cloud models",
            category=KnowledgeCategory.PREFERENCE,
            kind=KnowledgeKind.PREFERENCE,
            source_type=KnowledgeSource.USER,
            source="test:user",
            supersedes=(old.id,),
        )
        self.assertTrue(replacement.ok, replacement.to_dict())
        context = self.service.routing_preferences("task")
        self.assertEqual(len(context["preferences"]), 1)
        self.assertEqual(context["preferences"][0]["value"], "cloud")
        old_record = self.service.records[old.id]
        self.assertNotEqual(old_record.effective_status().value, "current")

    async def test_correction_history_is_not_returned_as_current(self) -> None:
        record = await self._remember("I prefer local models")
        await self.service.correct(record.id, "I prefer local_only execution")
        current = self.service.routing_preferences("task")
        self.assertEqual(current["preferences"][0]["value"], "local_only")
        # The old value remains represented in the record's own history, but the
        # routing projection never emits it.
        stored = self.service.records[record.id]
        self.assertEqual([row.content for row in stored.history], ["I prefer local models"])


class AdaptiveRouterPreferenceTests(unittest.TestCase):
    def test_local_only_preference_rejects_cloud_candidates(self) -> None:
        router = _router(allow_cloud=True, prefer_local=False)
        decision = router.route(
            "answer this question",
            task=TaskProfile(text="answer this question", category="chat"),
            memory_context={
                "available": True,
                "preferences": [_preferences("execution_location", "local_only")],
            },
        )
        self.assertTrue(decision.found)
        self.assertEqual(decision.route, "local")
        cloud = [
            candidate
            for candidate in decision.candidates
            if candidate.endpoint.provider_id == "cloud:test"
        ]
        self.assertTrue(cloud and not cloud[0].eligible)
        self.assertIn(
            "personal memory preference requires local execution",
            " ".join(cloud[0].rejected_because),
        )
        self.assertTrue(any("personal preference" in row for row in decision.rationale))

    def test_preferred_model_cannot_make_an_incompatible_model_eligible(self) -> None:
        router = _router()
        decision = router.route(
            "answer this text question",
            task=TaskProfile(text="answer this text question", category="chat"),
            memory_context={
                "available": True,
                "preferences": [_preferences("preferred_model", "embed:1b")],
            },
        )
        self.assertNotEqual(decision.model, "embed:1b")
        self.assertTrue(
            any("not eligible" in row for row in decision.rationale),
            decision.rationale,
        )
        embed = [
            candidate for candidate in decision.candidates if candidate.endpoint.model == "embed:1b"
        ]
        self.assertTrue(embed and not embed[0].eligible)

    def test_preference_cannot_override_resource_or_capability_safety(self) -> None:
        monitor = _FakeMonitor(available_bytes=1024**3)
        router = _router(monitor=monitor)
        decision = router.route(
            "answer this question",
            task=TaskProfile(text="answer this question", category="chat"),
            memory_context={
                "available": True,
                "preferences": [_preferences("preferred_model", "coder:7b")],
            },
        )
        # coder:7b needs 4 GiB; only 1 GiB is available. A preference cannot
        # make the hardware gate pass.
        self.assertNotEqual(decision.model, "coder:7b")
        self.assertTrue(decision.found)
        self.assertTrue(
            any("not eligible" in row for row in decision.rationale),
            decision.rationale,
        )

    def test_cloud_preference_cannot_bypass_cloud_authorization(self) -> None:
        router = _router(allow_cloud=False, prefer_local=True)
        decision = router.route(
            "answer this question",
            task=TaskProfile(text="answer this question", category="chat"),
            memory_context={
                "available": True,
                "preferences": [_preferences("execution_location", "cloud")],
            },
        )
        self.assertTrue(decision.found)
        self.assertEqual(decision.route, "local")
        cloud = [
            candidate
            for candidate in decision.candidates
            if candidate.endpoint.provider_id == "cloud:test"
        ]
        self.assertTrue(cloud and not cloud[0].eligible)

    def test_memory_scope_only_applies_to_the_matching_task(self) -> None:
        router = _router(allow_cloud=True, prefer_local=False)
        scoped = _preferences("execution_location", "local_only", scope="code")
        coding = router.route(
            "debug this code",
            task=TaskProfile(text="debug this code", category="code"),
            memory_context={"available": True, "preferences": [scoped]},
        )
        cloud_coding = [
            row
            for row in coding.candidates
            if row.endpoint.provider_id == "cloud:test"
        ]
        self.assertTrue(cloud_coding and not cloud_coding[0].eligible)

        chat = router.route(
            "answer this question",
            task=TaskProfile(text="answer this question", category="chat"),
            memory_context={"available": True, "preferences": [scoped]},
        )
        cloud_chat = [
            row for row in chat.candidates if row.endpoint.provider_id == "cloud:test"
        ]
        self.assertTrue(cloud_chat and cloud_chat[0].eligible)
        self.assertEqual(chat.memory_context.get("preferences"), [])
        self.assertFalse(
            any("personal preference" in reason for reason in chat.rationale)
        )

    def test_local_only_memory_prevents_even_an_explicit_cloud_completion(self) -> None:
        router = _router(allow_cloud=True, prefer_local=False)
        local_adapter = _CountingAdapter("local answer")
        cloud_adapter = _CountingAdapter("cloud answer")
        router._adapters["ollama"] = local_adapter
        router._adapters["cloud:test"] = cloud_adapter

        async def run() -> Any:
            return await router.complete(
                [{"role": "user", "content": "answer this question"}],
                text="answer this question",
                task=TaskProfile(text="answer this question", category="chat"),
                local_only=True,
                memory_context={
                    "available": True,
                    "preferences": [_preferences("execution_location", "cloud")],
                },
            )

        import asyncio

        outcome = asyncio.run(run())
        self.assertTrue(outcome.answered)
        self.assertNotEqual(outcome.provider_id, "cloud:test")
        self.assertEqual(cloud_adapter.calls, 0)
        self.assertEqual(local_adapter.calls, 1)

    def test_unavailable_memory_is_explained_and_routing_still_works(self) -> None:
        router = _router()
        decision = router.route(
            "answer this question",
            task=TaskProfile(text="answer this question", category="chat"),
            memory_context={
                "available": False,
                "reason": "personal knowledge index is not loaded",
            },
        )
        self.assertTrue(decision.found)
        self.assertTrue(
            any("personal memory is unavailable" in row for row in decision.rationale)
        )
        self.assertIn("memory_context", decision.to_dict())
        self.assertFalse(decision.memory_context.get("available"))


@unittest.skipIf(TestClient is None, "fastapi.testclient.TestClient requires httpx")
class MemoryRoutingApiTests(unittest.TestCase):
    """The HTTP routing surface must expose the same bounded Phase 32 context."""

    def setUp(self) -> None:
        if TestClient is None:
            self.skipTest("httpx not installed")
        self._tmp = tempfile.TemporaryDirectory()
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
        ApplicationMemoryRoutingTests._register_models(self._nova)

    def tearDown(self) -> None:
        self._client.__exit__(None, None, None)
        for patcher in reversed(self._patchers):
            patcher.stop()
        self._tmp.cleanup()

    def _isolated_application(self, **kwargs: Any) -> NovaControlApplication:
        kwargs["data_dir"] = self._tmp.name
        app = NovaControlApplication(**kwargs)  # type: ignore[arg-type]
        self._nova = app
        return app

    def test_routing_api_consumes_an_explicit_preference(self) -> None:
        created = self._client.post(
            "/memory/personal",
            json={
                "content": "I prefer local-only execution",
                "category": "preference",
                "kind": "preference",
                "predicate": "execution_location",
                "source": "test:api-ig1",
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        routed = self._client.post(
            "/models/routing/route",
            json={"text": "answer this question"},
        )
        self.assertEqual(routed.status_code, 200, routed.text)
        body = routed.json()
        self.assertEqual(body["route"], "local")
        self.assertTrue(body["memory_context"]["available"])
        self.assertEqual(
            body["memory_context"]["preferences"][0]["value"], "local_only"
        )
        self.assertTrue(any("personal preference" in row for row in body["rationale"]))

    def test_routing_api_ignores_an_irrelevant_preference(self) -> None:
        created = self._client.post(
            "/memory/personal",
            json={
                "content": "I prefer a dark dashboard theme",
                "category": "preference",
                "kind": "preference",
                "source": "test:api-ig1",
            },
        )
        self.assertEqual(created.status_code, 200, created.text)
        routed = self._client.post(
            "/models/routing/route",
            json={"text": "summarise this report"},
        )
        self.assertEqual(routed.status_code, 200, routed.text)
        self.assertEqual(routed.json()["memory_context"]["preferences"], [])


class BrainChatPreferenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_completion_receives_the_bounded_context(self) -> None:
        class Provider:
            name = "fake-local"
            model = "qwen3:8b"

            async def complete(self, messages: list[dict[str, str]], **_: Any) -> str:
                return "fallback answer"

        class Router:
            def __init__(self) -> None:
                self.kwargs: dict[str, Any] = {}

            async def complete(self, messages: Any, **kwargs: Any) -> Any:
                self.kwargs = kwargs
                return SimpleNamespace(
                    answered=True,
                    text="routed answer",
                    provider_id="local-test",
                    model="tiny:2b",
                    fallback_used=False,
                    attempts=[],
                    decision=SimpleNamespace(
                        route="local",
                        rationale=["personal preference"],
                    ),
                )

        router = Router()
        brain = NovaBrain(completion_provider=Provider())
        brain.set_model_router(router)
        brain.set_routing_preference_provider(
            lambda text: {
                "available": True,
                "query": text,
                "preferences": [
                    {
                        "id": "m1",
                        "key": "execution_location",
                        "value": "local_only",
                        "confidence": 0.96,
                        "source_type": "user",
                        "verified": True,
                    }
                ],
            }
        )
        response = await brain.chat(BrainRequest("answer this question"))
        self.assertEqual(response.summary, "routed answer")
        self.assertEqual(
            router.kwargs["memory_context"]["preferences"][0]["value"],
            "local_only",
        )
        self.assertIn("memory_context", response.payload["model_routing"])


class ApplicationMemoryRoutingTests(unittest.IsolatedAsyncioTestCase):
    """Scenario paths through the real application and router composition."""

    async def asyncSetUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.app = NovaControlApplication(data_dir=self._tmp.name)
        await self.app.start()
        self._register_models(self.app)

    async def asyncTearDown(self) -> None:
        await self.app.stop()
        self._tmp.cleanup()

    @staticmethod
    def _register_models(app: NovaControlApplication) -> None:
        router = app.model_router
        router.register_provider(
            ProviderRecord(
                provider_id="local-test",
                label="Local test",
                kind=ProviderKind.LOCAL,
                models=("tiny:2b", "coder:7b"),
            )
        )
        router.register_endpoint(
            ModelEndpoint(
                provider_id="local-test",
                model="tiny:2b",
                profile=_profile(
                    "tiny:2b",
                    frozenset({ModelCapability.TEXT}),
                    provider="local-test",
                    parameters_b=2,
                    memory_bytes=1024**3,
                ),
                role=ModelRole.LIGHTWEIGHT,
                family="test",
                input_modalities=("text",),
                context_length=32768,
                pricing_per_1m_input=0.0,
                pricing_per_1m_output=0.0,
            )
        )
        router.register_endpoint(
            ModelEndpoint(
                provider_id="local-test",
                model="coder:7b",
                profile=_profile(
                    "coder:7b",
                    frozenset(
                        {
                            ModelCapability.TEXT,
                            ModelCapability.CODING,
                            ModelCapability.REASONING,
                        }
                    ),
                    provider="local-test",
                    parameters_b=7,
                    memory_bytes=4 * 1024**3,
                ),
                role=ModelRole.CODING,
                family="test",
                input_modalities=("text",),
                context_length=32768,
                pricing_per_1m_input=0.0,
                pricing_per_1m_output=0.0,
            )
        )
        router.register_cloud_model(
            provider_id="cloud:test",
            model="cloud-small",
            label="Test cloud",
        )
        router.preferences = RoutingPreferences(
            allow_cloud=True,
            prefer_local=False,
            max_concurrency=1,
        )

    async def _remember(self, content: str, **fields: Any) -> Any:
        result = await self.app.personal_memory.remember(
            content,
            category=fields.pop("category", KnowledgeCategory.PREFERENCE),
            kind=fields.pop("kind", KnowledgeKind.PREFERENCE),
            source_type=fields.pop("source_type", KnowledgeSource.USER),
            source=fields.pop("source", "test:app"),
            **fields,
        )
        self.assertTrue(result.ok, result.to_dict())
        return result.record

    async def test_scenario_a_explicit_preference_is_consumed_and_explained(self) -> None:
        await self._remember("I prefer local-only execution")
        decision = self.app.route_model("answer this question")
        self.assertTrue(decision["model"])
        self.assertEqual(decision["route"], "local")
        self.assertTrue(decision["memory_context"]["available"])
        signals = decision["memory_context"]["preferences"]
        self.assertEqual(signals[0]["key"], "execution_location")
        self.assertEqual(signals[0]["value"], "local_only")
        self.assertTrue(any("personal preference" in row for row in decision["rationale"]))
        cloud = [
            row for row in decision["candidates"] if row["endpoint"]["provider_id"] == "cloud:test"
        ]
        self.assertTrue(cloud and not cloud[0]["eligible"])

    async def test_scenario_b_irrelevant_preference_does_not_influence(self) -> None:
        await self._remember("I prefer a dark dashboard theme")
        decision = self.app.route_model("summarise this report")
        self.assertTrue(decision["memory_context"]["available"])
        self.assertEqual(decision["memory_context"]["preferences"], [])
        self.assertFalse(any("personal preference" in row for row in decision["rationale"]))

    async def test_scenario_c_corrected_preference_is_the_only_current_signal(self) -> None:
        record = await self._remember("I prefer cloud models")
        await self.app.personal_memory.correct(record.id, "I prefer local-only execution")
        decision = self.app.route_model("answer this question")
        signals = decision["memory_context"]["preferences"]
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["value"], "local_only")
        self.assertEqual(signals[0]["version"], 2)
        self.assertEqual(decision["route"], "local")
        self.assertFalse(any("cloud" in row["value"] for row in signals))

    async def test_scenario_d_inferred_preference_never_overrides_explicit(self) -> None:
        await self._remember("I prefer local-only execution")
        await self._remember(
            "The user probably prefers cloud models",
            source_type=KnowledgeSource.INFERENCE,
        )
        decision = self.app.route_model("answer this question")
        signals = decision["memory_context"]["preferences"]
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["value"], "local_only")
        self.assertTrue(
            any(
                "not explicit verified user evidence" in row["reason"]
                for row in decision["memory_context"]["ignored"]
            )
        )

    async def test_scenario_e_missing_memory_has_a_safe_deterministic_fallback(self) -> None:
        original = self.app.personal_memory
        self.app.personal_memory = None
        try:
            decision = self.app.route_model("answer this question")
        finally:
            self.app.personal_memory = original
        self.assertFalse(decision["memory_context"]["available"])
        self.assertTrue(decision["model"])
        self.assertTrue(any("personal memory is unavailable" in row for row in decision["rationale"]))

    async def test_scenario_f_resource_safety_beats_preferred_model(self) -> None:
        self.app.model_router.monitor = _FakeMonitor(available_bytes=1024**3)
        await self._remember("My preferred model is coder:7b")
        decision = self.app.route_model("answer this question")
        self.assertNotEqual(decision["model"], "coder:7b")
        self.assertTrue(decision["model"])
        self.assertTrue(any("not eligible" in row for row in decision["rationale"]))
        coder = [
            row for row in decision["candidates"] if row["endpoint"]["model"] == "coder:7b"
        ]
        self.assertTrue(coder and not coder[0]["eligible"])

    async def test_scenario_g_cloud_preference_cannot_open_cloud_authorization(self) -> None:
        await self._remember("I prefer cloud models")
        self.app.brain._cloud_blocked = True
        decision = self.app.route_model("answer this question")
        self.assertNotEqual(decision["route"], "cloud")
        self.assertTrue(decision["model"])
        cloud = [
            row for row in decision["candidates"] if row["endpoint"]["provider_id"] == "cloud:test"
        ]
        self.assertTrue(cloud and not cloud[0]["eligible"])

    async def test_memory_query_is_fast_nlu_and_retrieves_once(self) -> None:
        await self._remember("I prefer local models")
        understood = self.app.intelligence.understand(
            "what do you remember about local models"
        )
        self.assertEqual(understood.intent.intent.value, "recall")
        self.assertEqual(understood.strategy, "fast_path")

        calls: list[str] = []
        original = self.app.personal_memory.retrieve

        async def counted(*args: Any, **kwargs: Any) -> Any:
            calls.append(str(kwargs.get("query", args[0] if args else "")))
            return await original(*args, **kwargs)

        self.app.personal_memory.retrieve = counted  # type: ignore[method-assign]
        started = time.perf_counter()
        response = await self.app.handle_request(
            "what do you remember about local models"
        )
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self.assertEqual(response.route, "memory")
        self.assertEqual(response.payload.get("mode"), "memory_recall")
        self.assertEqual(len(calls), 1, "the same personal retrieval must not run twice")
        self.assertIn("I prefer local models", response.payload.get("message", ""))
        self.assertLess(elapsed_ms, 5000.0, "a simple memory recall must not wait for an 8B NLU")

    async def test_restart_durability(self) -> None:
        await self._remember("I prefer local-only execution")
        await self.app.stop()

        second = NovaControlApplication(data_dir=self._tmp.name)
        await second.start()
        self.app = second
        self._register_models(second)
        decision = second.route_model("answer this question")
        self.assertEqual(decision["route"], "local")
        self.assertEqual(
            decision["memory_context"]["preferences"][0]["value"],
            "local_only",
        )
