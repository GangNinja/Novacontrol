"""Regression coverage for the Explore reliability remediation.

The reproduced failure was a Bangladesh–Pakistan trade-agreement query whose
search was reduced to ``bangladesh pakistan`` and whose evidence gate accepted
any page naming either country. Cricket scores and the history of East Pakistan
therefore became the report. These tests pin the two independent fixes:
intent-preserving search queries and event/subject-aware direct evidence.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from novacontrol.explore.models import ExploreRequest, ResearchSource
from novacontrol.explore.query import (
    build_search_queries,
    is_directly_relevant,
    is_relevant,
    query_event_terms,
)
from novacontrol.explore.service import ExploreService


TRADE_QUERY = "Bangladesh, Pakistan agree to trade essential goods"
CRICKET = ResearchSource(
    "Super Fours: Pakistan vs Bangladesh cricket highlights",
    "https://youtube.example/cricket",
    "Highlights from the Asia Cup match in which Pakistan took on Bangladesh.",
    source_type="video",
)
HISTORY = ResearchSource(
    "East Pakistan - Wikipedia",
    "https://wikipedia.example/east-pakistan",
    "East Pakistan was the eastern province of Pakistan between 1956 and 1971, covering the territory of modern Bangladesh.",
    source_type="reference",
)
TRADE = ResearchSource(
    "Bangladesh, Pakistan agree to trade essential goods",
    "https://news.example/trade",
    "Bangladesh and Pakistan signed a five-year government-to-government agreement to trade essential goods including rice, wheat and pulses.",
    source_type="news",
)


class QueryIntentTests(unittest.TestCase):
    def test_event_words_survive_deterministic_search_planning(self) -> None:
        queries = build_search_queries(TRADE_QUERY, 6)
        joined = " ".join(query for query, _kind in queries).lower()
        self.assertIn("agree", joined)
        self.assertIn("trade", joined)
        self.assertIn("essential", joined)
        self.assertNotEqual(queries[0][0].lower(), "bangladesh pakistan")

    def test_event_terms_are_extracted(self) -> None:
        terms = query_event_terms(TRADE_QUERY)
        self.assertEqual(terms, ("agree", "trade", "essential", "goods"))

    def test_cricket_and_historical_pages_are_not_direct_evidence(self) -> None:
        for source in (CRICKET, HISTORY):
            with self.subTest(source=source.title):
                # The broad candidate gate is intentionally unchanged for
                # compatibility; the direct gate is what protects synthesis.
                self.assertTrue(is_relevant(source.title, source.snippet, source.url, TRADE_QUERY))
                self.assertFalse(is_directly_relevant(source.title, source.snippet, source.url, TRADE_QUERY))

    def test_trade_story_is_direct_evidence(self) -> None:
        self.assertTrue(is_directly_relevant(TRADE.title, TRADE.snippet, TRADE.url, TRADE_QUERY))

    def test_two_country_football_query_rejects_a_trade_story(self) -> None:
        query = "Brazil and Norway football match result"
        football = "Brazil beat Norway in an international football friendly with two second-half goals."
        trade = "Brazil and Norway signed a trade agreement on seafood and shipping services."
        self.assertTrue(is_directly_relevant("Brazil vs Norway match report", football, "https://espn.example", query))
        self.assertFalse(is_directly_relevant("Brazil and Norway trade agreement", trade, "https://reuters.example", query))

    def test_question_focus_rejects_a_generic_visitor_page(self) -> None:
        query = "Why did the Berlin Wall fall in 1989"
        self.assertTrue(
            is_directly_relevant(
                "The fall of the Berlin Wall",
                "The Berlin Wall fell in 1989 after protests and border reforms in East Germany.",
                "https://history.example",
                query,
            )
        )
        self.assertFalse(
            is_directly_relevant(
                "Berlin Wall today",
                "A visitor guide to remaining sections of the Berlin Wall and nearby museums.",
                "https://travel.example",
                query,
            )
        )


class FakeSearch:
    def __init__(self, results: tuple[ResearchSource, ...]) -> None:
        self.results = results

    async def search(self, query: str, *, limit: int = 6):
        return self.results


class FakeVideos:
    def __init__(self, results=()) -> None:
        self.results = results

    async def search_videos(self, topic: str, *, limit: int = 5):
        return self.results


class ReliabilityServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_event_research_ships_only_direct_trade_sources(self) -> None:
        service = ExploreService(
            search_provider=FakeSearch((CRICKET, HISTORY, TRADE)),
            video_provider=FakeVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        self.assertEqual([source.url for source in report.sources], [TRADE.url])
        self.assertIn("essential goods", report.answer.lower())
        self.assertNotIn("cricket", report.answer.lower())
        self.assertNotIn("1971", report.answer)
        self.assertEqual(report.provider_status, "online")

    async def test_no_direct_evidence_does_not_pad_a_report(self) -> None:
        service = ExploreService(
            search_provider=FakeSearch((CRICKET, HISTORY)),
            video_provider=FakeVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        self.assertEqual(report.sources, ())
        self.assertEqual(report.provider_status, "offline")
        self.assertTrue(any("no usable web results" in warning for warning in report.warnings))
        self.assertNotIn("cricket", report.answer.lower())

    async def test_citations_are_attached_to_local_claims(self) -> None:
        service = ExploreService(
            search_provider=FakeSearch((TRADE,)),
            video_provider=FakeVideos(),
            read_pages=False,
        )
        report = await service.research(
            ExploreRequest(TRADE_QUERY, include_videos=False, max_sources=4)
        )
        self.assertIn("[1]", report.answer)
        self.assertIn("Sources: 1.", report.answer)


class BenchmarkDatasetTests(unittest.TestCase):
    def test_benchmark_has_at_least_fifty_labelled_cases(self) -> None:
        path = Path(__file__).with_name("fixtures") / "explore_benchmark.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        cases = data["cases"]
        self.assertGreaterEqual(len(cases), 50)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        categories = {case["category"] for case in cases}
        for required in (
            "current news",
            "historical research",
            "comparison",
            "multi-hop",
            "ambiguous",
            "insufficient evidence",
            "adversarial keyword overlap",
            "two countries unrelated topic",
        ):
            self.assertIn(required, categories)
        exact = next(case for case in cases if case["query"] == TRADE_QUERY)
        self.assertTrue(any(candidate["relevant"] for candidate in exact["candidates"]))
        self.assertTrue(any(not candidate["relevant"] for candidate in exact["candidates"]))
        self.assertTrue(exact["abstain_required"] is False)


if __name__ == "__main__":
    unittest.main()
