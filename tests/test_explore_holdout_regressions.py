"""Regressions from the 2026-12-08 independent Explore holdout.

Each case is a defect reproduced by the cold 12-question campaign, not a
question-specific answer rule:

* "1979 through 2025" was read as ``upcoming (next 90 days)`` because the
  later phrase "future projections" matched the bare word ``future``;
* "after 8 December 2026" produced no temporal scope at all;
* multi-part questions became one truncated 80-character component plus a
  fragment beginning at the last comma;
* "Compare X with Y" was parsed as an explanation, not a comparison;
* a long multi-sentence question was used verbatim as a search query and
  returned zero provider results;
* a named programme absent from every retrieved page still received an answer
  assembled from similarly-worded, unrelated pages.

The positive controls keep the fixes from becoming blanket rules: a historical
range is not a freshness window, an explicit future date is not a schedule
window, and a name that *is* present is accepted.
"""

from __future__ import annotations

from datetime import UTC, datetime
import unittest

from novacontrol.explore.coverage import analyze_coverage, premise_phrase, premise_supported
from novacontrol.explore.evidence import Sentence, build_evidence, filter_sentences_after
from novacontrol.explore.explainer import ResearchExplainer, select_future_lead
from novacontrol.explore.models import ExploreRequest, ResearchSource
from novacontrol.explore.query import extract_search_topic, parse_query
from novacontrol.explore.synthesizer import (
    clean_snippet,
    comparison_period_note,
    local_answer,
)
from novacontrol.explore.temporal import detect_temporal_scope


class TemporalRangeRegressionTests(unittest.TestCase):
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)

    def test_historical_year_range_beats_future_projections(self) -> None:
        question = (
            "How has Arctic September sea-ice extent changed from 1979 through "
            "2025? Explain the long-term trend and the difference between "
            "observed measurements and future projections."
        )
        scope = detect_temporal_scope(question, now=self.now)
        self.assertEqual(scope.kind, "historical")
        self.assertEqual(scope.label, "1979 through 2025 (historical)")
        self.assertFalse(scope.requires_freshness)
        self.assertFalse(scope.requires_schedule)

    def test_future_projections_alone_is_not_an_event_schedule(self) -> None:
        scope = detect_temporal_scope(
            "Compare observed measurements with future projections for Arctic sea ice.",
            now=self.now,
        )
        self.assertEqual(scope.kind, "none")
        self.assertFalse(scope.requires_schedule)

    def test_after_explicit_date_is_a_future_event_without_schedule_filtering(self) -> None:
        scope = detect_temporal_scope(
            "When is the next total solar eclipse after 8 December 2026?",
            now=self.now,
        )
        self.assertEqual(scope.kind, "future")
        self.assertEqual(scope.start, datetime(2026, 12, 8, tzinfo=UTC))
        self.assertFalse(scope.requires_schedule)
        self.assertIn("after 8 December 2026", scope.label)


class QueryFocusRegressionTests(unittest.TestCase):
    def test_long_multi_question_uses_its_first_subject_sentence(self) -> None:
        question = (
            "Explain the causes of the Suez Crisis of 1956. Distinguish the "
            "nationalisation of the canal, the interests of Egypt, Britain, "
            "France and Israel, the military intervention, and the diplomatic "
            "outcome. Which factors triggered the crisis and which factors ended it?"
        )
        self.assertEqual(
            extract_search_topic(question),
            "causes of suez crisis of 1956",
        )

    def test_compare_with_names_both_sides(self) -> None:
        frame = parse_query(
            "Compare the 1997 Asian Financial Crisis with the 2008 Global "
            "Financial Crisis. Explain their different origins."
        )
        self.assertEqual(frame.kind, "comparison")
        self.assertEqual(
            frame.items,
            ("The 1997 Asian Financial Crisis", "The 2008 Global Financial Crisis"),
        )


class MultiPartCoverageRegressionTests(unittest.TestCase):
    def test_each_sentence_is_a_component_not_a_truncated_whole(self) -> None:
        question = (
            "Explain how the Channel Tunnel was planned, constructed and opened. "
            "Identify its major construction milestones, the engineering challenge "
            "of connecting the two sides beneath the English Channel, and how "
            "passenger and freight services operate."
        )
        source = ResearchSource(
            "Channel Tunnel",
            "https://example.com/channel",
            "The Channel Tunnel connects England and France.",
            content="The Channel Tunnel connects England and France.",
        )
        coverage = analyze_coverage(question, parse_query(question), (source,), ())
        self.assertEqual(coverage.kind, "multi_part")
        self.assertGreaterEqual(len(coverage.required_components), 3)
        self.assertFalse(coverage.sufficient)
        self.assertTrue(
            any("passenger" in label.lower() for label in coverage.missing_components)
        )

    def test_two_asks_in_one_question_are_distinct(self) -> None:
        question = (
            "Which countries does the Mekong River flow through or border, and "
            "what is the Mekong River Commission? Explain its membership."
        )
        source = ResearchSource(
            "Mekong River Commission",
            "https://example.com/mrc",
            "The Mekong River Commission is an intergovernmental organisation.",
            content="The Mekong River Commission is an intergovernmental organisation.",
        )
        coverage = analyze_coverage(question, parse_query(question), (source,), ())
        self.assertEqual(coverage.kind, "multi_part")
        self.assertTrue(
            any("countries" in label.lower() for label in coverage.required_components)
        )
        self.assertTrue(
            any("Mekong River Commission" in label for label in coverage.required_components)
        )


class FutureAnchorRegressionTests(unittest.TestCase):
    def test_dated_sentence_before_anchor_is_removed(self) -> None:
        from novacontrol.explore.evidence import Evidence

        evidence = Evidence(
            sentences=(
                Sentence("The total eclipse on August 12, 2026 crossed Europe.", 1, 1.0, True),
                Sentence("The next total eclipse is August 2, 2027 over Egypt.", 2, 0.9, True),
                Sentence("Totality is the narrow path where the Moon fully covers the Sun.", 3, 0.8, True),
            )
        )
        filtered = filter_sentences_after(
            evidence, datetime(2026, 12, 8, tzinfo=UTC)
        )
        texts = " ".join(sentence.text for sentence in filtered.sentences)
        self.assertNotIn("August 12, 2026", texts)
        self.assertIn("August 2, 2027", texts)
        self.assertIn("Totality", texts)


class AnswerSelectionRegressionTests(unittest.TestCase):
    question = (
        "Explain how the Channel Tunnel was planned, constructed and opened. "
        "Identify its major construction milestones, the engineering challenge "
        "of connecting the two sides beneath the English Channel, and how "
        "passenger and freight services operate."
    )

    def test_component_directed_selection_adds_a_historical_fact(self) -> None:
        source = ResearchSource(
            "Channel Tunnel history",
            "https://example.com/channel-history",
            (
                "The Channel Tunnel is a rail tunnel beneath the English Channel. "
                "Construction began in 1988 and the tunnel opened in 1994. "
                "Eurostar passenger trains and freight trains operate through it."
            ),
            content=(
                "The Channel Tunnel is a rail tunnel beneath the English Channel. "
                "Construction began in 1988 and the tunnel opened in 1994. "
                "Eurostar passenger trains and freight trains operate through it."
            ),
        )
        frame = parse_query(self.question)
        evidence = build_evidence(self.question, frame, (source,))
        coverage = analyze_coverage(self.question, frame, (source,))
        answer, _used = local_answer(
            evidence,
            (source,),
            topic=frame.subject,
            question=self.question,
            missing_components=coverage.missing_components,
            components=coverage.components,
        )
        self.assertIn("1988", answer)
        self.assertIn("1994", answer)

    def test_historical_two_period_comparison_gets_no_target_warning(self) -> None:
        question = (
            "Compare the 1997 Asian Financial Crisis with the 2008 Global "
            "Financial Crisis. Explain their different origins."
        )
        self.assertEqual(comparison_period_note(question, ("The 2008 crisis began in 2008.",)), "")

    def test_connection_interstitial_is_chrome_not_evidence(self) -> None:
        self.assertEqual(
            clean_snippet(
                "Please check your connection, disable any ad blockers, or try "
                "using a different browser."
            ),
            "",
        )


class FutureLeadRegressionTests(unittest.TestCase):
    anchor = datetime(2026, 12, 8, 0, 0, tzinfo=UTC)

    def test_explicit_next_event_outranks_a_dated_caption_and_heading(self) -> None:
        sentences = (
            Sentence(
                "The 2 August 2027 eclipse is the longest solar eclipse on Earth "
                "between 2009 and 2114.",
                1,
                0.9,
                True,
            ),
            Sentence(
                "What Is the Next Total Solar Eclipse After August 2, 2027?",
                2,
                0.95,
                True,
            ),
            Sentence(
                "The next total solar eclipse is on 2 August 2027.",
                3,
                0.5,
                True,
            ),
        )
        lead = select_future_lead(sentences, self.anchor)
        self.assertEqual(len(lead), 1)
        self.assertIn("next total solar eclipse", lead[0].text)

    def test_future_lead_never_reuses_a_pre_anchor_event(self) -> None:
        lead = select_future_lead(
            (
                Sentence("A total solar eclipse occurred on 12 August 2026.", 1, 1.0, True),
                Sentence("The next total solar eclipse is on 2 August 2027.", 2, 0.5, True),
            ),
            self.anchor,
        )
        self.assertEqual(len(lead), 1)
        self.assertIn("2027", lead[0].text)


class PremiseGroundingRegressionTests(unittest.IsolatedAsyncioTestCase):
    question = (
        "What was the exact date, official budget, founding institution and "
        "named project director of the 2026 International Quantum Ocean "
        "Observatory Programme?"
    )

    def test_named_programme_is_extracted(self) -> None:
        self.assertEqual(
            premise_phrase(self.question),
            "International Quantum Ocean Observatory Programme",
        )

    def test_unrelated_sources_do_not_establish_the_premise(self) -> None:
        sources = (
            ResearchSource(
                "Global Quantum Initiative 2026-2030",
                "https://example.com/quantum",
                "UNESCO launched a quantum science initiative.",
                content="The initiative covers quantum science and capacity building.",
            ),
            ResearchSource(
                "Ocean Observatories Initiative budget",
                "https://example.com/ocean",
                "The FY 2026 budget supports ocean observing.",
                content="The programme maintains ocean observatories.",
            ),
        )
        self.assertFalse(premise_supported(self.question, sources))

    def test_source_that_names_the_programme_is_accepted(self) -> None:
        sources = (
            ResearchSource(
                "International Quantum Ocean Observatory Programme",
                "https://example.com/programme",
                "The programme was founded by a named institution.",
                content="The 2026 International Quantum Ocean Observatory Programme was launched.",
            ),
        )
        self.assertTrue(premise_supported(self.question, sources))

    def test_history_question_is_not_a_premise_challenge(self) -> None:
        sources = (
            ResearchSource(
                "Suez Crisis",
                "https://example.com/suez",
                "The Suez Crisis began in 1956.",
            ),
        )
        self.assertTrue(
            premise_supported(
                "Explain the causes of the Suez Crisis of 1956. "
                "Which factors triggered it and which ended it?",
                sources,
            )
        )

    async def test_explainer_abstains_and_rejects_unrelated_sources(self) -> None:
        sources = (
            ResearchSource(
                "Global Quantum Initiative 2026-2030",
                "https://example.com/quantum",
                "UNESCO launched a quantum science initiative.",
                content="The initiative covers quantum science and capacity building.",
            ),
            ResearchSource(
                "Ocean Observatories Initiative budget",
                "https://example.com/ocean",
                "The FY 2026 budget supports ocean observing.",
                content="The programme maintains ocean observatories.",
            ),
        )
        report = await ResearchExplainer(completion_provider=None).explain(
            ExploreRequest(topic=self.question),
            sources,
            (),
            question=self.question,
            use_llm=False,
        )
        self.assertIn("Insufficient evidence", report.answer)
        self.assertEqual(report.sources, ())
        self.assertFalse(report.verification["coverage"]["premise_verified"])
        self.assertFalse(report.verification["evidence_sufficient"])


if __name__ == "__main__":
    unittest.main()
