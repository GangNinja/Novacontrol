"""General regressions from the 2026-12-09 diverse 40-question campaign.

Every example is unrelated to the campaign's subject: the tests pin query
understanding, temporal interpretation, provider fallback and component
coverage rules, not a corpus answer.
"""

from __future__ import annotations

import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

from novacontrol.explore.coverage import (
    CoverageComponent,
    analyze_coverage,
    component_matches,
)
from novacontrol.explore.evidence import (
    Evidence,
    Sentence,
    figures_disagree,
    filter_sentences_to_period,
    headline_rate_disagrees,
)
from novacontrol.explore.models import ResearchSource
from novacontrol.explore.providers import ResilientSearchProvider, _decode_aggregator_url
from novacontrol.explore.query import (
    build_search_queries,
    content_terms,
    extract_search_topic,
    is_directly_relevant,
    parse_query,
    wiki_search_variations,
)
from novacontrol.explore.source_helpers import (
    answer_claim_checks,
    filter_report_edition,
    report_edition_conflict,
    requested_report_edition,
)
from novacontrol.explore.synthesizer import (
    is_period_quantity_ask,
    select_period_evidence,
)
from novacontrol.explore.temporal import detect_temporal_scope

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class TemporalStateRegressionTests(unittest.TestCase):
    def test_today_in_an_explanation_is_a_state_not_todays_news(self) -> None:
        scope = detect_temporal_scope(
            "Why does the Moon have almost no atmosphere today, and what removed it?",
            now=NOW,
        )
        self.assertEqual(scope.kind, "current")
        self.assertFalse(scope.requires_freshness)

    def test_current_official_schedule_is_not_a_30_day_news_window(self) -> None:
        scope = detect_temporal_scope(
            "What is the current official schedule for a long-running research facility?",
            now=NOW,
        )
        self.assertEqual(scope.kind, "current")
        self.assertFalse(scope.requires_freshness)

    def test_month_year_is_a_concrete_historical_window(self) -> None:
        scope = detect_temporal_scope(
            "What was the U.S. annual inflation rate in November 2025, and how did it compare with October 2025?",
            now=NOW,
        )
        self.assertEqual(scope.kind, "historical")
        self.assertEqual(scope.start, datetime(2025, 10, 1, tzinfo=UTC))
        self.assertEqual(scope.end, datetime(2025, 11, 30, 23, 59, 59, tzinfo=UTC))

    def test_latest_news_keeps_a_freshness_window(self) -> None:
        scope = detect_temporal_scope(
            "What were the biggest technology news stories in the last 24 hours?",
            now=NOW,
        )
        self.assertEqual(scope.kind, "recent")
        self.assertTrue(scope.requires_freshness)
        self.assertEqual(scope.start, datetime(2026, 12, 8, 12, 0, tzinfo=UTC))


class QuerySubjectRegressionTests(unittest.TestCase):
    def test_a_subject_tail_with_real_nouns_is_not_clipped(self) -> None:
        topic = (
            "What is the current ranking of the world's largest semiconductor "
            "companies by market capitalization, and how has the ranking changed "
            "over the past year?"
        )
        core = extract_search_topic(topic)
        self.assertIn("semiconductor", core)
        self.assertIn("semiconductor", build_search_queries(topic, 6)[0][0])

    def test_an_abbreviation_is_not_a_sentence_boundary(self) -> None:
        core = extract_search_topic(
            "What was the U.S. annual inflation rate in November 2025, and how did it compare with October 2025?"
        )
        self.assertIn("inflation", core)
        self.assertGreater(len(core.split()), 2)

    def test_an_entity_only_generic_page_is_not_evidence_for_the_ask(self) -> None:
        topic = (
            "What was the U.S. annual inflation rate in November 2025, and how did "
            "it compare with October 2025?"
        )
        self.assertFalse(
            is_directly_relevant(
                "U.S. News & World Report: News, Rankings and Analysis",
                "US News is a recognized leader in college and hospital rankings.",
                "https://example.test/usnews",
                topic,
            )
        )

    def test_an_unrelated_ranking_page_is_rejected(self) -> None:
        topic = (
            "What is the current ranking of the world's largest semiconductor "
            "companies by market capitalization, and how has the ranking changed "
            "over the past year?"
        )
        self.assertFalse(
            is_directly_relevant(
                "List of current boxing rankings",
                "This is a list of current rankings by sanctioning body.",
                "https://example.test/boxing",
                topic,
            )
        )
        self.assertTrue(
            is_directly_relevant(
                "Largest semiconductor companies by market cap",
                "Ranking of the largest chip companies by market capitalization.",
                "https://example.test/chips",
                topic,
            )
        )

    def test_comparison_sides_stop_before_the_dimension_list(self) -> None:
        frame = parse_query(
            "Compare the Orion II and Orion III mission profiles, including the "
            "crew, the vehicle, and the current target dates."
        )
        self.assertEqual(frame.kind, "comparison")
        self.assertEqual(len(frame.items), 2)
        self.assertNotIn("crew", " ".join(frame.items).lower())

    def test_roman_numeral_side_identifiers_survive_tokenization(self) -> None:
        terms = content_terms("Compare the Orion II and Orion III missions")
        self.assertIn("ii", terms)
        self.assertIn("iii", terms)

    def test_wikipedia_fallback_starts_with_content_words(self) -> None:
        variations = wiki_search_variations(
            "Why does the Moon have almost no atmosphere today, and what removed it?"
        )
        self.assertTrue(variations)
        self.assertIn("moon", variations[0].lower())
        self.assertNotIn("why", variations[0].lower())


class CoverageRegressionTests(unittest.TestCase):
    def test_no_sources_and_no_components_is_zero_coverage(self) -> None:
        question = "What is the current population of a small town?"
        coverage = analyze_coverage(question, parse_query(question), (), ())
        self.assertEqual(coverage.coverage_ratio, 0.0)
        self.assertFalse(coverage.sufficient)

    def test_a_unit_bearing_number_covers_a_quantity_and_trend_ask(self) -> None:
        question = (
            "How much land did the national monitoring system report as cleared "
            "in the 2024-2025 year, and what does the figure show about the trend "
            "compared with the previous year? Give the measured area and the "
            "direction of change."
        )
        coverage = analyze_coverage(question, parse_query(question), (), ())
        sentence = (
            "The national monitoring system measured 5,731 km2 cleared in the "
            "2024-2025 year, 12% less than the year before."
        )
        self.assertTrue(all(component_matches(c, sentence) for c in coverage.components))
        self.assertNotEqual(coverage.coverage_ratio, 1.0)


class ConflictRegressionTests(unittest.TestCase):
    def test_same_period_different_death_counts_disagree(self) -> None:
        self.assertTrue(
            figures_disagree(
                "The report counted 610,000 deaths in 2024.",
                "The report counted 634,000 deaths in 2024.",
            )
        )

    def test_different_years_are_not_merged_as_one_period(self) -> None:
        self.assertFalse(
            figures_disagree(
                "The report counted 610,000 deaths in 2024.",
                "The outlet reported 634,000 deaths in 2025.",
            )
        )

    def test_unrelated_metrics_are_not_a_conflict(self) -> None:
        self.assertFalse(
            figures_disagree(
                "The report counted 610,000 deaths in 2024.",
                "The central bank raised its rate to 4.5 percent.",
            )
        )


class HistoricalPeriodRegressionTests(unittest.TestCase):
    def test_a_month_year_window_keeps_its_own_month_and_drops_another(self) -> None:
        evidence = Evidence(
            sentences=(
                Sentence(
                    "The report, released November 10, put annual inflation at 2.7 percent.",
                    1,
                    1.0,
                    True,
                ),
                Sentence(
                    "September's annual inflation rate was 3.7 percent, up from 3.4 percent.",
                    1,
                    0.9,
                    True,
                ),
                Sentence("The index measures consumer prices.", 1, 0.5, True),
            )
        )
        filtered = filter_sentences_to_period(
            evidence,
            datetime(2025, 10, 1, tzinfo=UTC),
            datetime(2025, 11, 30, 23, 59, 59, tzinfo=UTC),
        )
        text = " ".join(item.text for item in filtered.sentences)
        self.assertIn("2.7", text)
        self.assertIn("consumer prices", text)
        self.assertNotIn("3.7", text)

    def test_an_annual_quantity_needs_an_annual_cue(self) -> None:
        component = CoverageComponent("annual inflation rate", "subquestion")
        self.assertFalse(
            component_matches(component, "The index rose 0.2 percent over two months.")
        )
        self.assertTrue(
            component_matches(
                component,
                "The index rose 2.7 percent over the last 12 months.",
            )
        )

    def test_the_requested_month_wins_over_a_newer_publication(self) -> None:
        sources = (
            ResearchSource(
                "Widget Price Index - March 2026",
                "https://stats.example/march-2026",
                "The annual widget price index rose 4.0 percent over 12 months.",
            ),
            ResearchSource(
                "Widget Price Index - February 2025",
                "https://stats.example/feb-2025",
                "The annual widget price index rose 3.0 percent over 12 months.",
            ),
        )
        selected = select_period_evidence(
            sources,
            "What was the annual widget price rate in February 2025?",
        )
        self.assertEqual(len(selected), 1)
        self.assertIn("3.0", selected[0].text)

    def test_multiple_years_select_the_requested_year(self) -> None:
        source = ResearchSource(
            "Widget Price Index - November 2025",
            "https://stats.example/nov-2025",
            "In November 2024 the annual widget rate was 4.0 percent over 12 months. "
            "In November 2025 the annual widget rate was 2.7 percent over 12 months.",
        )
        selected = select_period_evidence(
            (source,), "What was the annual widget rate in November 2025?"
        )
        self.assertEqual(len(selected), 1)
        self.assertIn("2.7", selected[0].text)
        self.assertNotIn("4.0", selected[0].text)

    def test_out_of_order_publication_date_does_not_override_the_named_period(self) -> None:
        source = ResearchSource(
            "Widget Price Index - March 2026",
            "https://stats.example/mar-2026",
            "In January 2025 the annual widget rate was 2.0 percent over 12 months.",
        )
        selected = select_period_evidence(
            (source,), "What was the annual widget rate in January 2025?"
        )
        self.assertEqual(len(selected), 1)
        self.assertIn("2.0", selected[0].text)

    def test_conflicting_publishers_do_not_both_become_the_lead(self) -> None:
        sources = (
            ResearchSource(
                "Widget Price Index - February 2025",
                "https://one.example/feb",
                "The annual widget rate was 2.7 percent over 12 months.",
            ),
            ResearchSource(
                "Widget Price Index - February 2025",
                "https://two.example/feb",
                "The annual widget rate was 3.7 percent over 12 months.",
            ),
        )
        selected = select_period_evidence(
            sources, "What was the annual widget rate in February 2025?"
        )
        self.assertEqual(len(selected), 1)

    def test_a_figure_for_another_year_is_not_selected(self) -> None:
        source = ResearchSource(
            "Widget Price Index - November 2026",
            "https://stats.example/nov-2026",
            "The annual widget rate was 3.7 percent over 12 months.",
        )
        self.assertEqual(
            select_period_evidence(
                (source,), "What was the annual widget rate in November 2025?"
            ),
            (),
        )

    def test_a_missing_latest_period_is_not_filled_by_an_older_one(self) -> None:
        source = ResearchSource(
            "Widget Price Index - 2024 annual review",
            "https://stats.example/2024",
            "The annual widget rate was 2.7 percent in 2024.",
        )
        self.assertEqual(
            select_period_evidence(
                (source,), "What was the annual widget rate in November 2025?"
            ),
            (),
        )

    def test_only_an_explicit_month_year_is_a_period_quantity_ask(self) -> None:
        self.assertTrue(
            is_period_quantity_ask(
                "What was the annual widget rate in November 2025?"
            )
        )
        self.assertFalse(
            is_period_quantity_ask("What is the current annual widget rate?")
        )


class ReportEditionRegressionTests(unittest.TestCase):
    question = (
        "What did the 2025 World Malaria Report say about cases and deaths, "
        "and how did the figures compare with the previous year?"
    )

    def test_a_named_report_edition_is_read_from_the_question(self) -> None:
        self.assertEqual(
            requested_report_edition(self.question), ("2025", ("malaria",), "report")
        )

    def test_a_later_edition_is_not_the_requested_edition(self) -> None:
        self.assertEqual(
            report_edition_conflict(
                self.question, "World malaria report 2026: progress stalls"
            ),
            "2026",
        )
        self.assertEqual(
            report_edition_conflict(
                self.question, "World malaria report 2025: cases and deaths"
            ),
            "",
        )

    def test_filter_keeps_only_the_requested_edition(self) -> None:
        newer = ResearchSource(
            "World malaria report 2026: progress stalls",
            "https://example.test/report-2026",
            "634,000 deaths in 2025.",
        )
        wanted = ResearchSource(
            "World malaria report 2025",
            "https://example.test/report-2025",
            "610,000 deaths in 2024.",
        )
        kept, note = filter_report_edition(self.question, (newer, wanted))
        self.assertEqual(kept, (wanted,))
        self.assertEqual(note, "")

    def test_only_a_later_edition_is_rejected_with_an_explanation(self) -> None:
        newer = ResearchSource(
            "World malaria report 2026: progress stalls",
            "https://example.test/report-2026",
            "634,000 deaths in 2025.",
        )
        kept, note = filter_report_edition(self.question, (newer,))
        self.assertEqual(kept, ())
        self.assertIn("2026 edition", note)

    def test_an_unlabelled_edition_is_not_used(self) -> None:
        unlabelled = ResearchSource(
            "Malaria cases hit 287 million in 2025",
            "https://example.test/malaria-news",
            "WHO reported 287 million cases and 634,000 deaths.",
        )
        kept, note = filter_report_edition(self.question, (unlabelled,))
        self.assertEqual(kept, ())
        self.assertIn("do not label the edition", note)
        self.assertIn("2025 edition", note)


class HeadlineRateRegressionTests(unittest.TestCase):
    def test_different_november_annual_rates_are_a_conflict(self) -> None:
        self.assertTrue(
            headline_rate_disagrees(
                "The all-items CPI-U rose 2.7 percent over the 12 months ending November 2025.",
                "November inflation held steady at 3.7 percent.",
            )
        )

    def test_not_seasonally_adjusted_is_not_a_monthly_cue(self) -> None:
        self.assertTrue(
            headline_rate_disagrees(
                "The all-items CPI-U rose 2.7 percent over the 12 months ending November 2025 (not seasonally adjusted).",
                "The US inflation rate held steady at 3.7% in November.",
            )
        )

    def test_a_monthly_change_is_not_the_annual_rate(self) -> None:
        self.assertFalse(
            headline_rate_disagrees(
                "The all-items CPI-U rose 2.7 percent over the 12 months ending November 2025.",
                "The CPI-U rose 0.2 percent on a seasonally adjusted basis in November 2025.",
            )
        )

    def test_rates_from_different_months_are_not_a_conflict(self) -> None:
        self.assertFalse(
            headline_rate_disagrees(
                "The all-items CPI-U rose 2.7 percent over the 12 months ending November 2025.",
                "October inflation was 3.0 percent.",
            )
        )


class _RedirectProvider:
    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        return (
            ResearchSource(
                "Aggregated item",
                "https://news.google.com/rss/articles/abc123",
                "A headline.",
            ),
        )


class _DirectProvider:
    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        return (
            ResearchSource(
                "Publisher item",
                "https://publisher.example/article",
                "A directly citable article.",
            ),
        )


class _TimeoutProvider:
    def __init__(self) -> None:
        self.calls = 0

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        self.calls += 1
        raise TimeoutError("simulated slow surface")


class ProviderFallbackRegressionTests(unittest.IsolatedAsyncioTestCase):
    def test_bing_rss_click_url_is_unwrapped_to_the_publisher(self) -> None:
        wrapped = (
            "http://www.bing.com/news/apiclick.aspx?ref=RSS&url="
            "https%3A%2F%2Fpublisher.example%2Fstory"
        )
        self.assertEqual(
            _decode_aggregator_url(wrapped), "https://publisher.example/story"
        )

    async def test_aggregator_redirects_do_not_mask_a_direct_provider(self) -> None:
        provider = ResilientSearchProvider(
            providers=(_RedirectProvider(), _DirectProvider()),
            provider_timeout_seconds=1.0,
            priority_grace_seconds=0.0,
            cache_ttl_seconds=0.0,
        )
        results = await provider.search("test query", limit=6)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].url, "https://publisher.example/article")

    async def test_timeout_does_not_open_the_provider_circuit(self) -> None:
        provider = _TimeoutProvider()
        resilient = ResilientSearchProvider(
            providers=(provider,),
            provider_timeout_seconds=0.05,
            priority_grace_seconds=0.0,
            cache_ttl_seconds=0.0,
        )
        await resilient.search("first query", limit=2)
        await resilient.search("second query", limit=2)
        self.assertEqual(provider.calls, 2)


class Phase2QueryAndClaimRegressionTests(unittest.TestCase):
    def test_multiword_entity_gets_a_short_quoted_news_query(self) -> None:
        queries = build_search_queries(
            "What was the root cause of the 2024 Change Healthcare ransomware "
            "attack, and which security failures allowed it to spread?",
            6,
        )
        self.assertIn(
            ('"Change Healthcare" ransomware attack security', "entity"),
            queries,
        )

    def test_claim_check_records_source_passage_period_and_contradiction(self) -> None:
        source = ResearchSource(
            "Formula One cost cap 2026",
            "https://example.test/f1-cap",
            snippet="Formula One's cost cap is 215 million dollars in 2026.",
            published_at="2026-01-15",
        )
        claim = "Formula One's cost cap is 215 million dollars in 2026."
        rows = answer_claim_checks([source], spent=(claim,))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["status"], "supported")
        self.assertEqual(row["source_id"], "S1")
        self.assertIn("cost cap", row["passage"])
        self.assertEqual(row["reporting_period"], "2026")
        self.assertEqual(row["published_at"], "2026-01-15")
        conflict = SimpleNamespace(
            left=claim,
            right="Another source says the cap is different.",
            reason="different amounts for the same period",
        )
        contradicted = answer_claim_checks(
            [source], spent=(claim,), contradictions=(conflict,)
        )
        self.assertEqual(contradicted[0]["status"], "contradicted")
        self.assertEqual(len(contradicted[0]["contradictions"]), 1)


if __name__ == "__main__":
    unittest.main()
