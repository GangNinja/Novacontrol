"""Group 2 closure regressions.

These tests exercise the real Phase 33 model manager and the real Phase 32
knowledge service. They exist because the earlier suites used permissive fakes:
the router's duplicate activity reference and the consolidation relation
redirect both survived a green run until the real objects were inspected.
"""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from novacontrol.memory.manager import MemoryManager
from novacontrol.memory.personal import (
    SCHEMA_VERSION,
    KnowledgeCategory,
    KnowledgeRecord,
    KnowledgeSource,
    PersonalKnowledgeService,
    utcnow,
)
from novacontrol.memory.stores import SqliteMemoryStore
from novacontrol.models.adaptive import AdaptiveModelRouter, RoutingPreferences
from novacontrol.models.hardware import HardwareMonitor
from novacontrol.models.manager import KeepAlivePolicy, KeepAliveSettings, ModelManager
from novacontrol.models.profiles import ModelCapability, ModelProfile, ModelRegistry

GIB = 1024**3


class FixedMonitor(HardwareMonitor):
    """A deterministic memory reading; the OS reading is covered elsewhere."""

    def __init__(self, free_bytes: int = 16 * GIB) -> None:
        super().__init__(resident_models=lambda: ())
        self.free_bytes = free_bytes

    def available_ram_bytes(self) -> int:
        return self.free_bytes

    def total_ram_bytes(self) -> int:
        return 16 * GIB


class RecordingBackend:
    name = "ollama"

    def __init__(self, *, fail: bool = False, resident: set[str] | None = None) -> None:
        self.fail = fail
        self.resident: set[str] = resident if resident is not None else set()

    def list_models(self) -> tuple[str, ...]:
        return ("tiny:2b",)

    def resident_models(self) -> tuple[tuple[str, int], ...]:
        return tuple((name, GIB) for name in sorted(self.resident))

    def load(self, model: str) -> bool:
        if self.fail:
            return False
        self.resident.add(model)
        return True

    def unload(self, model: str) -> bool:
        if model not in self.resident:
            return False
        self.resident.remove(model)
        return True

    def available_memory_bytes(self) -> int:
        return 16 * GIB

    def model_size_bytes(self, model: str) -> int | None:
        return GIB

    def capabilities(self, model: str) -> tuple[str, ...]:
        return ("text",)


class ImmediateAdapter:
    async def complete(self, messages: list[dict[str, str]], **_: Any) -> str:
        return "local answer"


def _profile() -> ModelProfile:
    return ModelProfile(
        name="tiny:2b",
        capabilities=frozenset({ModelCapability.TEXT}),
        provider="ollama",
        context_length=4096,
        parameters_b=2,
        memory_bytes=GIB,
        declared=True,
    )


def _manager(
    backend: RecordingBackend, monitor: FixedMonitor | None = None
) -> ModelManager:
    return ModelManager(
        backend,
        registry=ModelRegistry([_profile()], with_defaults=False),
        monitor=monitor or FixedMonitor(),
        headroom_bytes=0,
        keep_alive=KeepAliveSettings(policy=KeepAlivePolicy.WARM, idle_seconds=3600),
    )


class LifecycleRegressionTests(unittest.TestCase):
    def test_router_closes_the_activity_that_acquire_opened(self) -> None:
        """A completed local request must not stay permanently IN USE.

        ``acquire`` takes one reference; the router used to take a second and
        release only one, so every completed request leaked an active reference
        and the manager could never evict or keep-alive the model.
        """

        async def scenario() -> tuple[bool, tuple[str, ...], tuple[str, ...]]:
            backend = RecordingBackend()
            manager = _manager(backend)
            router = AdaptiveModelRouter(
                manager,
                preferences=RoutingPreferences(
                    allow_cloud=False, prefer_local=True, max_concurrency=1
                ),
            )
            router._adapters["ollama"] = ImmediateAdapter()
            first = await router.complete(
                [{"role": "user", "content": "hello there"}], timeout_seconds=5
            )
            second = await router.complete(
                [{"role": "user", "content": "hello again"}], timeout_seconds=5
            )
            self.assertTrue(first.answered and second.answered)
            active = manager.active_models()
            released = manager.unload("tiny:2b")
            return first.answered, active, released

        answered, active, released = asyncio.run(scenario())
        self.assertTrue(answered)
        self.assertEqual(active, ())
        self.assertEqual(released, ("tiny:2b",))

    def test_refused_acquire_releases_its_activity_and_recovers(self) -> None:
        """A resource refusal is not a use, and a later attempt can succeed."""
        monitor = FixedMonitor(free_bytes=GIB // 2)
        backend = RecordingBackend()
        manager = _manager(backend, monitor)

        refused = manager.acquire("tiny:2b")
        self.assertTrue(refused.refused)
        self.assertFalse(refused.loaded)
        self.assertEqual(manager.active_models(), ())
        self.assertEqual(backend.resident, set())

        monitor.free_bytes = 16 * GIB
        loaded = manager.acquire("tiny:2b")
        self.assertTrue(loaded.loaded)
        self.assertEqual(manager.active_models(), ("tiny:2b",))
        manager.release_after_use("tiny:2b")
        self.assertEqual(manager.active_models(), ())
        self.assertEqual(manager.unload("tiny:2b"), ("tiny:2b",))

    def test_warm_keep_alive_can_unload_after_the_idle_window(self) -> None:
        now = [0.0]
        backend = RecordingBackend()
        manager = ModelManager(
            backend,
            registry=ModelRegistry([_profile()], with_defaults=False),
            monitor=FixedMonitor(),
            headroom_bytes=0,
            keep_alive=KeepAliveSettings(policy=KeepAlivePolicy.WARM, idle_seconds=10),
            clock=lambda: now[0],
        )
        self.assertTrue(manager.acquire("tiny:2b").loaded)
        manager.release_after_use("tiny:2b")
        self.assertEqual(manager.active_models(), ())
        self.assertEqual(manager.enforce_keep_alive(now=now[0]), ())
        self.assertIn("tiny:2b", backend.resident)

        now[0] = 11.0
        self.assertEqual(manager.enforce_keep_alive(now=now[0]), ("tiny:2b",))
        self.assertNotIn("tiny:2b", backend.resident)

    def test_failed_load_does_not_mark_a_model_and_a_retry_can_recover(self) -> None:
        backend = RecordingBackend(fail=True)
        manager = _manager(backend)
        failed = manager.acquire("tiny:2b")
        self.assertFalse(failed.loaded)
        self.assertFalse(failed.refused)
        self.assertEqual(manager.active_models(), ())
        self.assertEqual(backend.resident, set())

        backend.fail = False
        recovered = manager.acquire("tiny:2b")
        self.assertTrue(recovered.loaded)
        self.assertIn("tiny:2b", backend.resident)
        manager.release_after_use("tiny:2b")
        self.assertEqual(manager.active_models(), ())


class ConsolidationRelationRegressionTests(unittest.TestCase):
    def test_consolidation_redirects_incoming_relations_to_canonical(self) -> None:
        """Merging a duplicate must not orphan a relation that pointed at it."""

        async def scenario() -> tuple[dict[str, Any], dict[str, Any], list[tuple[str, str]]]:
            with TemporaryDirectory() as directory:
                memory = MemoryManager(
                    SqliteMemoryStore(str(Path(directory) / "knowledge.sqlite3"))
                )
                now = utcnow()

                def record(record_id: str, content: str, confidence: float) -> KnowledgeRecord:
                    return KnowledgeRecord(
                        id=record_id,
                        content=content,
                        subject="user",
                        predicate="style",
                        category=KnowledgeCategory.PREFERENCE,
                        source_type=KnowledgeSource.USER,
                        source="chat",
                        confidence=confidence,
                        verified=True,
                        created_at=now,
                        updated_at=now,
                    )

                duplicate = record("dup-low", "The user prefers concise updates", 0.8)
                canonical = record("dup-high", "The user prefers concise updates", 0.9)
                other = KnowledgeRecord(
                    id="other",
                    content="Project Atlas uses SQLite",
                    subject="Atlas",
                    predicate="db",
                    category=KnowledgeCategory.FACT,
                    source_type=KnowledgeSource.USER,
                    source="chat",
                    confidence=0.8,
                    verified=True,
                    created_at=now,
                    updated_at=now,
                )
                for item in (duplicate, canonical, other):
                    await memory.remember(
                        "long_term",
                        f"pk:{item.id}",
                        {"schema": SCHEMA_VERSION, "record": item.to_dict()},
                        text=item.content,
                        importance=item.confidence,
                    )

                service = PersonalKnowledgeService(memory)
                await service.load()
                relation = await service.relate("other", "related to", target_id=duplicate.id)
                self.assertIsNotNone(relation)
                result = await service.consolidate()
                self.assertEqual(result.merged, ("dup-low",))
                self.assertEqual(result.kept, ("dup-high",))

                graph = await service.graph("dup-high")
                edges = [(edge.source_id, edge.target_id) for edge in graph.edges]
                self.assertIn(("other", "dup-high"), edges)

                # The redirect is persisted, not only an in-memory view.
                reloaded = PersonalKnowledgeService(memory)
                await reloaded.load()
                reloaded_edges = [
                    (edge.source_id, edge.target_id)
                    for edge in (await reloaded.graph("dup-high")).edges
                ]
                self.assertIn(("other", "dup-high"), reloaded_edges)
                return result.to_dict(), {"edges": edges}, reloaded_edges

        result, _, reloaded_edges = asyncio.run(scenario())
        self.assertEqual(result["reasons"], [])
        self.assertIn(("other", "dup-high"), reloaded_edges)


if __name__ == "__main__":
    unittest.main()
