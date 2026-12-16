"""Regressions for the 2026-12-08 holdout defect closure.

These tests pin the generic mechanisms, not a benchmark answer:

* a launch schedule is read from structured rows, with confirmed/tentative
  status and no historical or undated row treated as upcoming;
* a next-event answer drops the preceding eclipse's page and mixed-date
  sentences, and keeps the path/regions/totality distinction;
* coverage splits an imperative deliverable list into independent components,
  so a date-only answer cannot score 1.0 and a missing path is visible.
"""

from __future__ import annotations

from datetime import UTC, datetime
import unittest

from novacontrol.explore.coverage import (
    analyze_coverage,
    apply_schedule_coverage,
    component_matches,
)
from novacontrol.explore.evidence import (
    Evidence,
    Sentence,
    build_evidence,
    filter_sentences_after,
)
from novacontrol.explore.launch_schedule import _row
from novacontrol.explore.models import ResearchSource
from novacontrol.explore.page_reader import _markdown_alternate_url
from novacontrol.explore.query import is_directly_relevant, parse_query
from novacontrol.explore.synthesizer import local_answer
from novacontrol.explore.temporal import detect_temporal_scope, schedule_events


NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
LAUNCH_QUESTION = (
    "What rocket launches are currently scheduled from Europe's Guiana Space "
    "Centre at Kourou during the next 90 days? List the mission, launch vehicle, "
    "scheduled date or window, and whether the date is confirmed or tentative."
)


def _scope(question: str = LAUNCH_QUESTION):
    return detect_temporal_scope(question, now=NOW)


class LaunchScheduleExtractionTests(unittest.TestCase):
    def test_month_window_at_start_is_kept_and_later_month_is_dropped(self) -> None:
        source = ResearchSource(
            "Launch Library 2 upcoming launches for Guiana",
            "https://ll.thespacedevs.com/2.2.0/launch/upcoming/?search=guiana",
            content=(
                "| When (UTC) | Launch | Provider | Rocket | Status |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| December 2026 | Vega-C \\| IRIDE 1 | Avio | Vega-C | To Be Determined |\n"
                "| March 2027 | Ariane 62 \\| PLATO | Arianespace | Ariane 62 | To Be Determined |\n"
            ),
        )
        events = schedule_events(source, _scope())
        dates = {event["date"] for event in events}
        self.assertIn("2026-12-31", dates)
        self.assertNotIn("2027-03-31", dates)

    def test_confirmed_future_launch_has_mission_vehicle_and_date(self) -> None:
        source = ResearchSource(
            "Kourou launch schedule December 2026",
            "https://example.com/kourou/2026-12",
            content=(
                "| When (UTC) | Launch | Provider | Rocket | Status |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| Fri, Dec 18, 2026, 00:36 UTC | Ariane 62 \\| Metop-SG B1 | "
                "Arianespace | Ariane 62 | Go for Launch |"
            ),
        )
        events = schedule_events(source, _scope(), now=NOW)
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event["mission"], "Metop-SG B1")
        self.assertEqual(event["vehicle"], "Ariane 62")
        self.assertEqual(event["operator"], "Arianespace")
        self.assertEqual(event["date"], "2026-12-18")
        self.assertTrue(event["confirmed"])
        self.assertFalse(event["tentative"])

    def test_tentative_month_window_is_not_a_confirmed_day(self) -> None:
        source = ResearchSource(
            "Kourou launch schedule 2027",
            "https://example.com/kourou/2027",
            content=(
                "| When (UTC) | Launch | Provider | Rocket | Status |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| Feb 2027 | Ariane 62 \\| Galileo L15 | Arianespace | Ariane 62 | "
                "Date TBD |"
            ),
        )
        events = schedule_events(source, _scope(), now=NOW)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["date"], "2027-02-01")
        self.assertEqual(events[0]["precision"], "month")
        self.assertTrue(events[0]["tentative"])
        self.assertIn("Feb 2027", events[0]["sentence"])

    def test_historical_row_is_not_an_upcoming_launch(self) -> None:
        source = ResearchSource(
            "Kourou launch schedule 2025",
            "https://example.com/kourou/2025",
            content=(
                "| When (UTC) | Launch | Provider | Rocket | Status |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| Fri, Dec 19, 2025, 00:36 UTC | Ariane 62 \\| Old Mission | "
                "Arianespace | Ariane 62 | Go for Launch |"
            ),
        )
        self.assertEqual(schedule_events(source, _scope(), now=NOW), ())

    def test_undated_promotional_page_is_not_schedule_evidence(self) -> None:
        source = ResearchSource(
            "Guiana Space Centre launch schedule",
            "https://example.com/guide",
            content=(
                "The Guiana Space Centre is Europe's spaceport. Ariane 6 and "
                "Vega-C fly from here. Check back for upcoming missions."
            ),
        )
        self.assertEqual(schedule_events(source, _scope(), now=NOW), ())

    def test_conflicting_dates_are_both_kept_for_verification(self) -> None:
        source = ResearchSource(
            "Kourou launch schedule December 2026",
            "https://example.com/kourou/2026-12",
            content=(
                "| When (UTC) | Launch | Provider | Rocket | Status |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| Fri, Dec 18, 2026, 00:36 UTC | Ariane 62 \\| Metop-SG B1 | "
                "Arianespace | Ariane 62 | Go for Launch |\n"
                "| Sat, Dec 19, 2026, 00:36 UTC | Ariane 62 \\| Metop-SG B1 | "
                "Arianespace | Ariane 62 | Date TBD |"
            ),
        )
        events = schedule_events(source, _scope(), now=NOW)
        self.assertEqual({event["date"] for event in events}, {"2026-12-18", "2026-12-19"})

    def test_unrelated_kourou_page_is_rejected_by_direct_relevance(self) -> None:
        self.assertFalse(
            is_directly_relevant(
                "Falcon 9 launches Starlink from Cape Canaveral",
                "SpaceX launched a Falcon 9 from Florida.",
                "https://example.com/florida",
                LAUNCH_QUESTION,
            )
        )

    def test_no_schedule_evidence_is_an_honest_empty_result(self) -> None:
        source = ResearchSource(
            "Kourou viewing guide",
            "https://example.com/viewing",
            content="A guide to watching rockets from the beaches near Kourou.",
        )
        self.assertEqual(schedule_events(source, _scope(), now=NOW), ())

    def test_markdown_alternate_is_discovered(self) -> None:
        html = (
            '<link rel="alternate" type="application/rss+xml" href="/feed">'
            '<link rel="alternate" type="text/markdown" href="/schedule.md">'
        )
        self.assertEqual(
            _markdown_alternate_url(html, "https://example.com/schedule"),
            "https://example.com/schedule.md",
        )

    def test_launch_library_row_keeps_mission_and_vehicle(self) -> None:
        row = _row(
            {
                "name": "Ariane 62 | Metop-SG B1",
                "net": "2026-12-18T00:36:00Z",
                "net_precision": {"name": "Minute"},
                "status": {"name": "Go for Launch"},
                "launch_service_provider": {"name": "Arianespace"},
                "rocket": {"configuration": {"name": "Ariane 62"}},
                "pad": {"location": {"name": "Guiana Space Centre, French Guiana"}},
            },
            "guiana",
        )
        self.assertIsNotNone(row)
        assert row is not None
        table, sentence = row
        self.assertIn("Metop-SG B1", table)
        self.assertIn("Ariane 62", table)
        self.assertIn("confirmed", sentence)


class EclipseEventSpecificityTests(unittest.TestCase):
    question = (
        "When is the next total solar eclipse after 8 December 2026? Explain its "
        "expected date, geographic path of totality, regions where it can be "
        "observed, and the difference between totality and a partial eclipse"
    )

    def _sources(self) -> tuple[ResearchSource, ...]:
        return (
            ResearchSource(
                "Solar eclipse of August 12, 2026",
                "https://en.wikipedia.org/wiki/Solar_eclipse_of_August_12,_2026",
                content=(
                    "The total solar eclipse of 12 August 2026 was visible across "
                    "Greenland, Iceland and Spain. Totality lasted about two minutes."
                ),
            ),
            ResearchSource(
                "Next Total Solar Eclipse: 2 August 2027 + Dates to 2038",
                "https://example.com/2027",
                content=(
                    "The next total solar eclipse happens on Monday, 2 August 2027. "
                    "Its path of totality crosses southern Spain, Morocco, Algeria, "
                    "Tunisia, Libya, Egypt, Saudi Arabia, Yemen and Somalia. A total "
                    "solar eclipse can occur globally while your country sees only a "
                    "partial eclipse. The next total solar eclipse after 2027 occurs "
                    "on July 22, 2028."
                ),
            ),
        )

    def test_preceding_eclipse_page_is_not_evidence_for_the_next_event(self) -> None:
        sources = self._sources()
        evidence = build_evidence(self.question, parse_query(self.question), sources)
        filtered = filter_sentences_after(evidence, NOW, sources)
        texts = " ".join(sentence.text for sentence in filtered.sentences)
        self.assertNotIn("12 August 2026", texts)
        self.assertIn("2 August 2027", texts)

    def test_mixed_date_sentence_is_dropped(self) -> None:
        evidence = Evidence(
            sentences=(
                Sentence(
                    "The 12 August 2026 eclipse crossed Spain; the next is 2 August 2027.",
                    1,
                    1.0,
                    True,
                ),
                Sentence("The next total solar eclipse is on 2 August 2027.", 2, 0.9, True),
            )
        )
        filtered = filter_sentences_after(evidence, NOW)
        self.assertEqual([sentence.text for sentence in filtered.sentences], [
            "The next total solar eclipse is on 2 August 2027."
        ])

    def test_later_bare_year_eclipse_is_dropped(self) -> None:
        evidence = Evidence(
            sentences=(
                Sentence("The next total solar eclipse is on 2 August 2027.", 1, 1.0, True),
                Sentence("The 2035 total solar eclipse crosses Beijing and Pyongyang.", 2, 0.9, True),
                Sentence("The 2027 eclipse is the longest total eclipse until 2114.", 3, 0.8, True),
            )
        )
        filtered = filter_sentences_after(evidence, NOW)
        texts = " ".join(sentence.text for sentence in filtered.sentences)
        self.assertNotIn("2035", texts)
        self.assertIn("2114", texts)

    def test_undated_path_from_another_event_is_dropped(self) -> None:
        source = ResearchSource(
            "When Is the Next Eclipse? Dates and Times",
            "https://example.test/eclipses",
            content=(
                "The August 12, 2026 eclipse crosses Europe. "
                "The path of totality crosses far northern Russia and Greenland. "
                "The next total solar eclipse is on 2 August 2027. "
                "Totality occurs in a narrow path across Earth's surface, with the "
                "partial solar eclipse visible over a surrounding region."
            ),
        )
        evidence = Evidence(
            sentences=(
                Sentence("The next total solar eclipse is on 2 August 2027.", 1, 1.0, True),
                Sentence(
                    "The path of totality crosses far northern Russia and Greenland.",
                    1,
                    0.9,
                    True,
                ),
                Sentence(
                    "Totality occurs in a narrow path across Earth's surface, with the "
                    "partial solar eclipse visible over a surrounding region.",
                    1,
                    0.8,
                    True,
                ),
            )
        )
        filtered = filter_sentences_after(evidence, NOW, (source,))
        texts = " ".join(sentence.text for sentence in filtered.sentences)
        self.assertNotIn("far northern Russia", texts)
        self.assertIn("narrow path across Earth's surface", texts)

    def test_path_and_totality_distinction_are_selected(self) -> None:
        sources = self._sources()
        frame = parse_query(self.question)
        evidence = filter_sentences_after(
            build_evidence(self.question, frame, sources), NOW, sources
        )
        coverage = analyze_coverage(self.question, frame, sources, evidence.sentences)
        answer, _used = local_answer(
            evidence,
            sources,
            topic="next total solar eclipse",
            question=self.question,
            missing_components=coverage.missing_components,
            components=coverage.components,
        )
        self.assertIn("2 August 2027", answer)
        self.assertIn("southern Spain", answer)
        self.assertIn("partial eclipse", answer)
        self.assertNotIn("12 August 2026", answer)

    def test_date_only_answer_cannot_receive_full_coverage(self) -> None:
        source = ResearchSource(
            "Next eclipse date",
            "https://example.com/date",
            content="The next total solar eclipse happens on 2 August 2027.",
        )
        coverage = analyze_coverage(
            self.question, parse_query(self.question), (source,), ()
        )
        self.assertLess(coverage.coverage_ratio, 1.0)
        self.assertTrue(
            any("path" in label.lower() for label in coverage.missing_components)
        )

    def test_complete_path_answer_receives_full_coverage(self) -> None:
        sources = self._sources()
        frame = parse_query(self.question)
        evidence = filter_sentences_after(
            build_evidence(self.question, frame, sources), NOW, sources
        )
        coverage = analyze_coverage(self.question, frame, sources, evidence.sentences)
        self.assertEqual(coverage.coverage_ratio, 1.0)
        self.assertEqual(coverage.missing_components, ())

    def test_missing_path_is_reported_not_invented(self) -> None:
        source = ResearchSource(
            "Eclipse date only",
            "https://example.com/date",
            content="The next total solar eclipse happens on 2 August 2027.",
        )
        coverage = analyze_coverage(
            self.question, parse_query(self.question), (source,), ()
        )
        self.assertIn(
            "geographic path of totality", coverage.missing_components
        )


class CoverageCalibrationTests(unittest.TestCase):
    q03 = (
        "Explain the implementation timeline of the European Union AI Act. "
        "Identify its entry into force, the major phased application dates, the "
        "obligations associated with those phases, and the distinction between "
        "the legal effective date and practical compliance deadlines"
    )

    def test_q03_deliverable_list_becomes_independent_components(self) -> None:
        coverage = analyze_coverage(self.q03, parse_query(self.q03), (), ())
        self.assertGreaterEqual(len(coverage.required_components), 5)
        self.assertTrue(
            any("entry into force" in label for label in coverage.required_components)
        )
        self.assertTrue(
            any("phased application dates" in label for label in coverage.required_components)
        )

    def test_q03_supported_milestones_get_credit(self) -> None:
        source = ResearchSource(
            "AI Act timeline",
            "https://example.com/ai-act",
            content=(
                "The EU Artificial Intelligence Act entered into force on 1 August "
                "2024. The Act applies progressively, with the main application "
                "milestones foreseen by 2 August 2028."
            ),
        )
        coverage = analyze_coverage(self.q03, parse_query(self.q03), (source,), ())
        self.assertGreater(coverage.coverage_ratio, 0.0)
        self.assertIn("its entry into force", coverage.covered_components)
        self.assertIn("the major phased application dates", coverage.covered_components)

    def test_q03_missing_milestones_reduce_coverage_proportionally(self) -> None:
        source = ResearchSource(
            "AI Act entry into force",
            "https://example.com/entry",
            content="The EU Artificial Intelligence Act entered into force on 1 August 2024.",
        )
        coverage = analyze_coverage(self.q03, parse_query(self.q03), (source,), ())
        self.assertLess(coverage.coverage_ratio, 1.0)
        self.assertTrue(coverage.missing_components)

    def test_single_component_question_is_not_penalized(self) -> None:
        coverage = analyze_coverage(
            "What is the capital of Australia?",
            parse_query("What is the capital of Australia?"),
            (ResearchSource("Canberra", "https://example.com/canberra", "Canberra is the capital."),),
            (),
        )
        self.assertEqual(coverage.required_components, ())
        self.assertEqual(coverage.coverage_ratio, 1.0)

    def test_schedule_rows_cover_schedule_components(self) -> None:
        coverage = analyze_coverage(
            LAUNCH_QUESTION, parse_query(LAUNCH_QUESTION), (), ()
        )
        rows = (
            {
                "mission": "Metop-SG B1",
                "vehicle": "Ariane 62",
                "operator": "Arianespace",
                "date": "2026-12-18",
                "sentence": "Metop-SG B1 is scheduled for 18 December 2026.",
                "confirmed": True,
                "tentative": False,
            },
        )
        updated = apply_schedule_coverage(coverage, rows)
        self.assertEqual(updated.coverage_ratio, 1.0)
        self.assertEqual(updated.missing_components, ())

    def test_insufficient_evidence_is_zero_not_full(self) -> None:
        coverage = analyze_coverage(self.q03, parse_query(self.q03), (), ())
        self.assertEqual(coverage.coverage_ratio, 0.0)
        self.assertFalse(coverage.sufficient)

    def test_component_matcher_requires_both_sides_of_a_difference(self) -> None:
        coverage = analyze_coverage(
            "When is the next total solar eclipse after 8 December 2026? Explain "
            "its expected date, geographic path of totality, regions where it can "
            "be observed, and the difference between totality and a partial eclipse",
            parse_query(
                "When is the next total solar eclipse after 8 December 2026? Explain "
                "its expected date, geographic path of totality, regions where it can "
                "be observed, and the difference between totality and a partial eclipse"
            ),
            (),
            (),
        )
        difference = next(
            component for component in coverage.components
            if "difference" in component.label.lower()
        )
        self.assertFalse(
            component_matches(
                difference,
                "Its path of totality crosses Spain, Morocco and Egypt.",
            )
        )
        self.assertTrue(
            component_matches(
                difference,
                "A total eclipse is visible only inside the path; outside it, observers see a partial eclipse.",
            )
        )


if __name__ == "__main__":
    unittest.main()
