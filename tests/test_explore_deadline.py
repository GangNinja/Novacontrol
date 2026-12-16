"""Latency and evidence-honesty coverage for the Explore 5-second ceiling.

The contract under test is the one the operator asked for: one request-level
deadline that covers planning, search, page reading, video lookup and
synthesis; a slow provider abandoned instead of walking the whole stack; and a
report that admits when its evidence is thin or contested instead of padding.
"""

from __future__ import annotations

import asyncio
import time
import unittest

from novacontrol.explore.evidence import Sentence, detect_contradictions
from novacontrol.explore.models import ExploreRequest, ResearchSource
from novacontrol.explore.page_reader import PageReader
from novacontrol.explore.providers import ResilientSearchProvider
from novacontrol.explore.service import ExploreService

TRADE_QUERY = "Bangladesh, Pakistan agree to trade essential goods"
TRADE = ResearchSource(
    "Bangladesh, Pakistan agree to trade essential goods",
    "https://news.example/trade",
    "Bangladesh and Pakistan signed a five-year agreement to trade essential goods including rice and wheat.",
    source_type="news",
)
PURR = ResearchSource(
    "Why do cats purr? The science of cat purring",
    "https://cat.example/purr",
    "Cats purr through rapid vocal fold vibration, and purring can signal pain as well as comfort.",
    source_type="web",
)


async def _sleep_forever(seconds: float = 30.0) -> None:
    await asyncio.sleep(seconds)


class SlowSearch:
    """A provider that never answers inside the deadline."""

    def __init__(self, seconds: float = 30.0) -> None:
        self.seconds = seconds
        self.cancelled = False

    async def search(self, query: str, *, limit: int = 6):
        try:
            await asyncio.sleep(self.seconds)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return (TRADE,)


class FastSearch:
    def __init__(self, results=(TRADE,)) -> None:
        self.results = results
        self.queries: list[str] = []

    async def search(self, query: str, *, limit: int = 6):
        self.queries.append(query)
        return self.results


class EmptyWiki:
    async def search(self, query: str, *, limit: int = 6):
        return ()


class EmptyVideos:
    async def search_videos(self, topic: str, *, limit: int = 5):
        return ()


class SleepyReader(PageReader):
    def read(self, url: str) -> str:
        time.sleep(0.6)
        return "text"


class RequestDeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_hanging_provider_cannot_hold_the_answer(self) -> None:
        slow = SlowSearch()
        service = ExploreService(
            search_provider=slow,
            wiki_provider=EmptyWiki(),
            video_provider=EmptyVideos(),
            read_pages=False,
            request_deadline_seconds=0.8,
        )
        started = time.monotonic()
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        elapsed = time.monotonic() - started

        self.assertLess(elapsed, 2.5, "a hanging provider must be abandoned, not waited on")
        self.assertTrue(slow.cancelled, "the abandoned search task must be cancelled")
        self.assertEqual(report.sources, ())
        self.assertEqual(report.provider_status, "offline")
        # Honest absence, not a padded answer.
        self.assertIn("could not find enough reliable", report.answer.lower())
        self.assertEqual(report.verification["deadline_seconds"], 0.8)
        self.assertTrue(report.verification["deadline_met"])
        self.assertLessEqual(report.verification["timings"]["total"], 0.8 + 0.35)

    async def test_every_stage_reports_its_time(self) -> None:
        service = ExploreService(
            search_provider=FastSearch(),
            wiki_provider=EmptyWiki(),
            video_provider=EmptyVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        timings = report.verification["timings"]
        for stage in ("planning", "search", "retrieval", "synthesis", "total"):
            self.assertIn(stage, timings)
        self.assertEqual(report.verification["deadline_seconds"], 5.0)
        self.assertTrue(report.verification["deadline_met"])
        self.assertLess(timings["total"], 1.0, "a fast fake pipeline should finish in well under a second")

    async def test_synthesis_is_bounded_by_the_remaining_deadline(self) -> None:
        """A model that stalls must not outlive the request deadline."""

        class StallingModel:
            name = "stall"
            last_timings = None

            async def complete(self, messages, **kwargs):
                await asyncio.sleep(30)
                return "An answer that arrives far too late to be useful."

        service = ExploreService(
            search_provider=FastSearch(),
            wiki_provider=EmptyWiki(),
            video_provider=EmptyVideos(),
            completion_provider=StallingModel(),
            read_pages=False,
            request_deadline_seconds=1.5,
        )
        started = time.monotonic()
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 2.5)
        self.assertIn("essential goods", report.answer.lower())
        self.assertTrue(report.verification["deadline_met"])
        self.assertTrue(
            any("finish within" in warning.lower() or "time limit" in warning.lower()
                for warning in report.warnings),
            report.warnings,
        )

    async def test_the_explainer_abandons_a_stalled_model_call(self) -> None:
        """The synthesis step itself, not just the service wrapper, is bounded."""

        class StallingModel:
            name = "stall"
            last_timings = None

            async def complete(self, messages, **kwargs):
                await asyncio.sleep(30)
                return "Too late to matter."

        from novacontrol.explore.explainer import ResearchExplainer
        from novacontrol.explore.query import parse_query

        explainer = ResearchExplainer(completion_provider=StallingModel())
        started = time.monotonic()
        report = await explainer.explain(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4),
            (TRADE,),
            (),
            question=TRADE_QUERY,
            deadline_seconds=0.2,
        )
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 1.0)
        self.assertIn("essential goods", report.answer.lower())
        self.assertTrue(any("time limit" in warning.lower() for warning in report.warnings))


class ProviderRaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_hung_provider_costs_its_timeout_not_the_whole_stack(self) -> None:
        providers = (SlowSearch(seconds=30), FastSearch())
        resilient = ResilientSearchProvider(providers=providers, provider_timeout_seconds=0.7)
        started = time.monotonic()
        results = await resilient.search("bangladesh pakistan trade", limit=4)
        elapsed = time.monotonic() - started

        self.assertEqual([result.url for result in results], [TRADE.url])
        self.assertLess(elapsed, 1.1, "the fast fallback must not wait for the hung leader")
        attempts = resilient.last_attempts
        self.assertTrue(
            any(attempt["provider"] == "FastSearch" and attempt["results"] for attempt in attempts),
            attempts,
        )

    async def test_a_fast_result_is_not_held_for_a_hanging_provider(self) -> None:
        providers = (FastSearch(), SlowSearch(seconds=30))
        resilient = ResilientSearchProvider(
            providers=providers, provider_timeout_seconds=2.0, priority_grace_seconds=0.2
        )
        started = time.monotonic()
        results = await resilient.search("bangladesh pakistan trade", limit=4)
        elapsed = time.monotonic() - started

        self.assertTrue(results)
        self.assertLess(elapsed, 0.6, "the priority grace must end the search, not the slow provider")

    async def test_all_providers_hanging_is_bounded_and_empty(self) -> None:
        resilient = ResilientSearchProvider(
            providers=(SlowSearch(seconds=30), SlowSearch(seconds=30)),
            provider_timeout_seconds=0.3,
        )
        started = time.monotonic()
        results = await resilient.search("anything", limit=4)
        elapsed = time.monotonic() - started
        self.assertEqual(results, ())
        self.assertLess(elapsed, 0.7)

    async def test_a_repeated_query_is_served_from_cache(self) -> None:
        search = FastSearch()
        resilient = ResilientSearchProvider(providers=(search,))
        await resilient.search("same question", limit=3)
        await resilient.search("same question", limit=3)
        self.assertEqual(len(search.queries), 1)


class PageBudgetTests(unittest.IsolatedAsyncioTestCase):
    async def test_the_batch_honours_the_callers_remaining_time(self) -> None:
        reader = SleepyReader(concurrency=4)
        started = time.monotonic()
        result = await reader.read_many(
            [f"https://slow.example/{index}" for index in range(4)],
            deadline_seconds=0.15,
        )
        elapsed = time.monotonic() - started
        self.assertEqual(result, {})
        self.assertLess(elapsed, 0.5)


class EvidenceHonestyTests(unittest.IsolatedAsyncioTestCase):
    async def test_a_single_unread_source_is_labelled_partial(self) -> None:
        service = ExploreService(
            search_provider=FastSearch((PURR,)),
            wiki_provider=EmptyWiki(),
            video_provider=EmptyVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest("why do cats purr", include_videos=False, max_sources=4)
        )
        self.assertFalse(report.verification["evidence_sufficient"])
        self.assertTrue(
            any("Partial answer" in warning for warning in report.warnings),
            report.warnings,
        )

    async def test_two_independent_sources_are_not_labelled_partial(self) -> None:
        second = ResearchSource(
            "Cat purring meaning explained",
            "https://other.example/purr",
            "Cats purr when content, hungry, or hurt; the vibration may also promote healing.",
        )
        service = ExploreService(
            search_provider=FastSearch((PURR, second)),
            wiki_provider=EmptyWiki(),
            video_provider=EmptyVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest("why do cats purr", include_videos=False, max_sources=4)
        )
        self.assertTrue(report.verification["evidence_sufficient"])
        self.assertFalse([w for w in report.warnings if "Partial answer" in w])


class ContradictionTests(unittest.TestCase):
    def test_different_figures_between_sources_are_flagged(self) -> None:
        sentences = (
            Sentence(
                "Bangladesh and Pakistan signed a trade agreement covering 5 years of essential goods supplies.",
                1,
                1.0,
                False,
            ),
            Sentence(
                "Bangladesh and Pakistan signed a trade agreement covering 3 years of essential goods supplies.",
                2,
                0.9,
                False,
            ),
        )
        found = detect_contradictions(sentences)
        self.assertEqual(len(found), 1)
        self.assertIn("different figures", found[0].reason)
        self.assertEqual({found[0].left, found[0].right}, {sentences[0].text, sentences[1].text})

    def test_a_negated_claim_is_flagged(self) -> None:
        sentences = (
            Sentence("The trade ban was lifted after the agreement was signed.", 1, 1.0, False),
            Sentence("The trade ban was not lifted after the agreement was signed.", 2, 0.9, False),
        )
        found = detect_contradictions(sentences)
        self.assertTrue(found)
        self.assertIn("negates", found[0].reason)

    def test_claims_from_the_same_source_are_not_cross_source_conflicts(self) -> None:
        sentences = (
            Sentence("The agreement covers 5 years of essential goods trade.", 1, 1.0, False),
            Sentence("The agreement covers 3 years of essential goods trade.", 1, 0.9, False),
        )
        self.assertEqual(detect_contradictions(sentences), ())

    def test_different_statements_are_not_forced_into_a_conflict(self) -> None:
        sentences = (
            Sentence("Rice, wheat, sugar and edible oil are the commodities named in the deal.", 1, 1.0, False),
            Sentence("The signing ceremony took place at the commerce ministry in Dhaka.", 2, 0.9, False),
        )
        self.assertEqual(detect_contradictions(sentences), ())


if __name__ == "__main__":
    unittest.main()
