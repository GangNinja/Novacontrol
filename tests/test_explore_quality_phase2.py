"""Phase-2 quality regressions: admission, synthesis, coverage, time.

Every case here is a failure the 36-query real-world acceptance campaign
reproduced, or the minimum positive control that keeps the fix from becoming a
blanket rule:

* a Wikipedia related-links snippet admitted an automotive page for a
  semiconductor question (and built a ``+`` URL);
* the local answer led with a biography, a 19th-century anecdote, or an
  unrelated Singapore company;
* an India-vs-China comparison with only China sources reported sufficient
  evidence;
* "last 24 hours" and "last 7 days" ignored publication dates entirely.

The negative tests are paired with positives (a real semiconductor page, a
history page, a scheduled conference) so the suite pins the line between
"reject contamination" and "reject the topic".
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re
import unittest
from unittest.mock import AsyncMock, patch

from novacontrol.explore.coverage import analyze_coverage, mechanism_requirements
from novacontrol.explore.evidence import build_evidence
from novacontrol.explore.explainer import ResearchExplainer
from novacontrol.explore.models import ExploreRequest, ResearchSource
from novacontrol.explore.query import matches_requested_subject, parse_query
from novacontrol.explore.service import ExploreService
from novacontrol.explore.source_helpers import (
    publication_date,
    reject_unverified_aggregator_sources,
    verification,
)
from novacontrol.explore.synthesizer import (
    clean_snippet,
    comparison_period_note,
    compose_answer,
    local_answer,
)
from novacontrol.explore.temporal import (
    detect_temporal_scope,
    filter_sources,
    schedule_events,
    schedule_evidence,
    temporal_diagnostics,
)
from novacontrol.explore.web_search import (
    WikipediaSearchProvider,
    _compact_search_query,
    wikipedia_url,
)

from conftest import FakeVideoProvider


SEMICONDUCTOR_Q = (
    "What are the latest developments in India's semiconductor manufacturing industry?"
)
AUTO_TITLE = "Automotive industry in India"
AUTO_LEAD = (
    "The automotive industry in India is the world's third-largest by annual "
    "production. Its related links include electronics and semiconductor "
    "manufacturing."
)


def _payload(*pages: tuple[str, str]) -> dict[str, object]:
    return {
        "query": {
            "pages": [
                {"title": title, "extract": extract, "fullurl": wikipedia_url(title)}
                for title, extract in pages
            ]
        }
    }


class NoPages:
    """Page reader double: search blurbs are the only evidence."""

    async def read_many(self, urls, *, limit=6, deadline_seconds=None):
        return {}


class StaticSearch:
    def __init__(self, results: tuple[ResearchSource, ...]) -> None:
        self.results = results

    async def search(self, query: str, *, limit: int = 6):
        return self.results[:limit]


class EmptyWiki:
    async def search(self, query: str, *, limit: int = 6):
        return ()


def _service(search: StaticSearch) -> ExploreService:
    return ExploreService(
        search_provider=search,
        wiki_provider=EmptyWiki(),
        video_provider=FakeVideoProvider(),
        page_reader=NoPages(),
        read_pages=True,
        request_deadline_seconds=5.0,
    )


def _answer(question: str, *contents: str) -> str:
    frame = parse_query(question)
    sources = tuple(
        ResearchSource(
            title=f"Source {index}",
            url=f"https://example.com/{index}",
            content=content,
        )
        for index, content in enumerate(contents, start=1)
    )
    evidence = build_evidence(question, frame, sources)
    return local_answer(evidence, sources, topic=frame.subject, question=question)[0]


class WikipediaAdmissionTests(unittest.TestCase):
    def test_compact_query_drops_question_scaffolding(self) -> None:
        # The full RAG question returned Gregory Peck and a music glossary in
        # Wikipedia's own search; "rag fine-tuning" returned the right article.
        self.assertEqual(
            _compact_search_query("What is the difference between RAG and fine-tuning?"),
            "rag fine-tuning",
        )
        self.assertEqual(
            _compact_search_query("What are the latest developments in India's semiconductor manufacturing industry?"),
            "india semiconductor manufacturing",
        )

    def test_related_links_do_not_establish_the_subject(self) -> None:
        # The automotive page's second sentence mentions the query words; its
        # title and opening sentence do not. That is contamination, not evidence.
        self.assertFalse(matches_requested_subject(AUTO_TITLE, AUTO_LEAD, SEMICONDUCTOR_Q))

    def test_real_semiconductor_page_is_admitted(self) -> None:
        self.assertTrue(
            matches_requested_subject(
                "Semiconductor industry in India",
                "The semiconductor industry in India includes fabrication plants and design centres.",
                SEMICONDUCTOR_Q,
            )
        )

    def test_rag_slang_glossary_is_rejected(self) -> None:
        self.assertFalse(
            matches_requested_subject(
                "Glossary of early twentieth century slang",
                "This is a glossary of slang from the early twentieth century.",
                "What is the difference between RAG and fine-tuning?",
            )
        )

    def test_rag_expansion_is_admitted(self) -> None:
        self.assertTrue(
            matches_requested_subject(
                "Retrieval-augmented generation",
                "Retrieval-augmented generation (RAG) combines a language model with a document retriever.",
                "What is the difference between RAG and fine-tuning?",
            )
        )

    def test_biography_is_not_admitted_for_a_mechanism_question(self) -> None:
        self.assertFalse(
            matches_requested_subject(
                "Jennifer Doudna",
                "Jennifer Doudna is an American biochemist who won the Nobel Prize for CRISPR gene editing.",
                "How does CRISPR gene editing work?",
            )
        )

    def test_history_is_still_admitted_for_a_history_question(self) -> None:
        self.assertTrue(
            matches_requested_subject(
                "Fall of the Western Roman Empire",
                "The fall of the Western Roman Empire was caused by invasions and economic decline.",
                "What caused the fall of the Roman Empire?",
            )
        )

    def test_urls_use_underscores_and_never_plus(self) -> None:
        url = wikipedia_url("Noise-cancelling headphones")
        self.assertEqual(url, "https://en.wikipedia.org/wiki/Noise-cancelling_headphones")
        self.assertNotIn("+", url)

    def test_provider_fetches_lead_and_skips_related_links(self) -> None:
        payload = _payload(
            (AUTO_TITLE, AUTO_LEAD),
            (
                "Semiconductor industry in India",
                "The semiconductor industry in India is a growing sector with fabrication plants.",
            ),
        )
        provider = WikipediaSearchProvider()
        with patch(
            "novacontrol.explore.web_search._fetch_json",
            new=AsyncMock(return_value=payload),
        ):
            results = await_provider_search(provider, SEMICONDUCTOR_Q)
        self.assertEqual([source.title for source in results], ["Semiconductor industry in India"])
        self.assertNotIn("+", results[0].url)
        self.assertEqual(results[0].snippet_source, "lead")

    def test_provider_exact_summary_fallback_uses_canonical_url(self) -> None:
        summary = {
            "type": "standard",
            "title": "CRISPR",
            "extract": (
                "CRISPR gene editing is a technique that lets scientists alter DNA. "
                "The Cas9 enzyme cuts DNA at a targeted sequence."
            ),
        }
        provider = WikipediaSearchProvider()
        with patch(
            "novacontrol.explore.web_search._fetch_json",
            new=AsyncMock(side_effect=[{"query": {"pages": []}}, summary]),
        ):
            results = await_provider_search(provider, "CRISPR gene editing")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].snippet_source, "lead")
        self.assertTrue(results[0].url.endswith("/wiki/CRISPR"))


def await_provider_search(provider: WikipediaSearchProvider, query: str):
    import asyncio

    return asyncio.run(provider.search(query))


class SynthesisQualityTests(unittest.TestCase):
    def test_crispr_leads_with_the_mechanism_not_the_biography(self) -> None:
        answer = _answer(
            "How does CRISPR gene editing work?",
            "Jennifer Doudna was born in 1964 in Washington, D.C. She is an American "
            "biochemist. Doudna won the Nobel Prize in Chemistry in 2020 for her work on "
            "CRISPR gene editing. CRISPR gene editing is a technique that allows scientists "
            "to alter DNA sequences. The CRISPR-Cas9 system works by using a guide RNA to "
            "direct the Cas9 enzyme to a specific DNA sequence, where it cuts both strands.",
        )
        lead = answer.split("**Supporting detail:**")[0].lower()
        self.assertIn("technique", lead)
        self.assertIn("cas9", lead)
        for biography in ("born", "nobel", "doudna"):
            self.assertNotIn(biography, lead)

    def test_solar_leads_with_the_mechanism_not_selenium_history(self) -> None:
        answer = _answer(
            "How do solar panels generate electricity, and what determines their efficiency?",
            "Solar panels use solar energy. In 1883, Charles Fritts built the first solar "
            "cell from selenium. Solar panels generate electricity by converting sunlight "
            "into electrical energy using photovoltaic cells. Photovoltaic cells absorb "
            "photons and release electrons, creating an electric current. Efficiency depends "
            "on the semiconductor material, temperature and sunlight intensity.",
        )
        lead = answer.split("**Supporting detail:**")[0].lower()
        self.assertIn("photovoltaic", lead)
        self.assertIn("efficiency", lead)
        self.assertNotIn("1883", lead)
        self.assertNotIn("selenium", lead)

    def test_mechanism_leads_over_an_efficiency_definition(self) -> None:
        # "…is converted into electricity" matched the old mechanism cue, so an
        # efficiency definition opened a live answer about how panels work.
        answer = _answer(
            "How do solar panels generate electricity, and what determines their efficiency?",
            "Solar cell efficiency is the portion of energy in sunlight that is "
            "converted into electricity by a solar cell. Generating electricity from "
            "solar panels involves an integrated five-stage conversion process. What "
            "Is the Working Principle of Solar Panels? Solar panels work by "
            "converting sunlight into electricity using photovoltaic cells that "
            "generate direct current. Efficiency depends on the semiconductor "
            "material, temperature and sunlight intensity.",
        )
        lead = answer.split("**Supporting detail:**")[0].lower()
        self.assertTrue(lead.startswith("solar panels work by"), lead[:220])
        self.assertNotIn("what is the working principle", lead)

    def test_solar_efficiency_record_does_not_displace_the_mechanism(self) -> None:
        # A live answer opened with the 47.6% record and a solar-shingle product
        # definition, while the mechanism sat in Supporting detail. The record
        # is relevant to the second half, but it is not how panels work.
        answer = _answer(
            "How do solar panels generate electricity, and what determines their efficiency?",
            "As of 2024, the record for solar cell efficiency was 47.6%, set in May "
            "2022 by Fraunhofer ISE, with a four-junction concentrating photovoltaic "
            "cell. Solar shingles are roofing materials designed to function as "
            "conventional roofing while producing electricity. Solar panels generate "
            "electricity by converting sunlight into electrical energy using "
            "photovoltaic cells. Photovoltaic cells absorb photons and release "
            "electrons, creating an electric current. Efficiency depends on the "
            "semiconductor material, temperature and sunlight intensity.",
        )
        lead = answer.split("**Supporting detail:**")[0].lower()
        self.assertIn("photovoltaic cells", lead)
        self.assertIn("convert", lead)

    def test_nvidia_does_not_include_the_unrelated_singapore_company(self) -> None:
        answer = _answer(
            "Why did NVIDIA become such an important company in AI?",
            "NVIDIA was founded in 1993 by Jensen Huang. Alice Huang is an American executive. "
            "Megaspeed is a Singapore-based company that resells Nvidia GPUs. NVIDIA became "
            "important in AI because its GPUs provided the parallel computing power needed to "
            "train large neural networks.",
        )
        lowered = answer.lower()
        self.assertIn("because", lowered)
        self.assertIn("gpu", lowered)
        self.assertNotIn("megaspeed", lowered)
        self.assertNotIn("alice huang", lowered)

    def test_rag_versus_fine_tuning_uses_the_real_subjects(self) -> None:
        answer = _answer(
            "What is the difference between RAG and fine-tuning?",
            "Retrieval-augmented generation (RAG) retrieves documents at query time and "
            "adds them to the model context. Fine-tuning updates the model weights on a "
            "domain-specific dataset so the behaviour is learned rather than retrieved. "
            "A glossary of early twentieth century slang defines rag as a disappointing date.",
        )
        lowered = answer.lower()
        self.assertIn("retriev", lowered)
        self.assertIn("fine-tuning", lowered)
        self.assertNotIn("slang", lowered)

    def test_every_citation_points_at_a_real_source(self) -> None:
        answer = _answer(
            "How does CRISPR gene editing work?",
            "CRISPR gene editing is a technique that allows scientists to alter DNA. "
            "The CRISPR-Cas9 system uses a guide RNA and the Cas9 enzyme to cut DNA.",
        )
        for index in re.findall(r"\[(\d+)\]", answer):
            self.assertGreaterEqual(int(index), 1)
            self.assertLessEqual(int(index), 2)

    def test_encyclopedia_pronunciation_and_etymology_asides_are_removed(self) -> None:
        # A live CRISPR answer quoted "(/ ˈkrɪspər /; (an abbreviation for
        # "clustered regularly interspaced short palindromic repeats")" verbatim.
        answer = _answer(
            "How does CRISPR gene editing work?",
            'CRISPR gene editing (/ \u02c8kr\u026asp\u0259r /; (an abbreviation for "clustered regularly '
            'interspaced short palindromic repeats") is a genetic engineering technique in '
            "molecular biology by which genomes of living organisms may be modified.",
        )
        self.assertIn("genetic engineering technique", answer)
        self.assertNotIn("abbreviation", answer)
        self.assertNotIn("\u02c8", answer)

    def test_conditional_sentence_does_not_lead_the_answer(self) -> None:
        # "If the invader tries to attack again…" led a live CRISPR answer with
        # its antecedent on a different page.
        answer = _answer(
            "How does CRISPR gene editing work?",
            "If the invader tries to attack again, the bacterium recognizes and kills it "
            "by chopping up the part of its DNA that matches the memory using an enzyme. "
            "CRISPR gene editing is a technique that lets scientists alter DNA sequences. "
            "The CRISPR-Cas9 system works by using a guide RNA to direct the Cas9 enzyme "
            "to a specific DNA sequence, where it cuts both strands.",
        )
        lead = answer.split("**Supporting detail:**")[0].strip()
        self.assertFalse(lead.lower().startswith("if "), lead)
        self.assertIn("CRISPR", lead)

    def test_contrast_adverb_does_not_lead_the_answer(self) -> None:
        # "Conversely, Local LLMs..." was the live first sentence of the
        # advantages/disadvantages answer, with its antecedent on a page the
        # reader never sees. A contrast adverb is not a self-contained lead.
        answer = _answer(
            "What are the advantages of local AI models?",
            "Conversely, local models keep prompts on the device. "
            "Local models run on hardware the user controls, which keeps prompts "
            "on the device and reduces data exposure.",
        )
        lead = answer.split("**Supporting detail:**")[0].strip()
        self.assertFalse(lead.lower().startswith("conversely"), lead)
        self.assertIn("keeps prompts", lead)

    def test_meta_intro_is_not_served_as_a_fact(self) -> None:
        answer = _answer(
            "How do solar panels generate electricity?",
            "This article is about solar panels. Solar panels generate electricity by "
            "converting sunlight into electrical energy using photovoltaic cells.",
        )
        self.assertNotIn("this article", answer.lower())
        self.assertIn("photovoltaic", answer.lower())

    def test_document_meta_description_is_not_a_fact(self) -> None:
        # Live Python/Java answer opened with a page's SEO description.
        text = clean_snippet(
            "Python vs java backend compared - how they differ on development speed, "
            "performance, ecosystem and scale, plus a clear framework to choose the right one."
        )
        self.assertEqual(text, "")

    def test_orphaned_pronunciation_punctuation_is_removed(self) -> None:
        # Live CRISPR answer quoted "CRISPR gene editing (; is ...".
        text = clean_snippet(
            "CRISPR gene editing (; is a genetic engineering technique in molecular biology."
        )
        self.assertEqual(text, "CRISPR gene editing is a genetic engineering technique in molecular biology.")

    def test_quoted_sentence_keeps_one_terminal_period(self) -> None:
        text = clean_snippet(
            'CRISPR is a gene editing strategy. It can change genes that cause diseases.".'
        )
        self.assertTrue(text.endswith("."), text)
        self.assertNotIn('\".', text)


class CoverageTests(unittest.TestCase):
    def test_compare_with_phrasing_requires_both_countries(self) -> None:
        question = "How does India's electric vehicle market compare with China's?"
        frame = parse_query(question)
        china = ResearchSource(
            "China electric vehicle market",
            "https://example.com/china",
            "China's electric vehicle market grew rapidly with subsidies and battery supply chains.",
        )
        coverage = analyze_coverage(question, frame, (china,), ())
        self.assertEqual(coverage.kind, "comparison")
        self.assertIn("India", coverage.missing_components)
        self.assertIn("China", coverage.covered_components)
        self.assertFalse(coverage.sufficient)

    def test_india_china_missing_side_is_detected(self) -> None:
        question = "Compare the major developments in electric vehicle markets in India and China."
        frame = parse_query(question)
        china = ResearchSource(
            "China electric vehicle market",
            "https://example.com/china",
            "China's electric vehicle market grew rapidly with subsidies and battery supply chains.",
            content="China's electric vehicle market grew rapidly with subsidies and battery supply chains.",
        )
        coverage = analyze_coverage(question, frame, (china,), ())
        self.assertIn("India", coverage.missing_components)
        self.assertIn("China", coverage.covered_components)
        self.assertFalse(coverage.sufficient)
        self.assertLess(coverage.coverage_ratio, 1.0)

    def test_advantages_and_disadvantages_require_both_sides(self) -> None:
        question = "What are the advantages and disadvantages of local AI models compared with cloud models?"
        frame = parse_query(question)
        source = ResearchSource(
            "Local AI models",
            "https://example.com/local",
            "A major advantage of local AI models is privacy because data stays on the device.",
        )
        coverage = analyze_coverage(question, frame, (source,), ())
        self.assertTrue(any("advantage" in label.lower() for label in coverage.covered_components))
        self.assertTrue(any("disadvantage" in label.lower() for label in coverage.missing_components))
        self.assertFalse(coverage.sufficient)

    def test_three_dimensions_are_tracked_independently(self) -> None:
        question = (
            "Compare Python and Java for backend development, including performance, "
            "ecosystem and learning difficulty."
        )
        frame = parse_query(question)
        source = ResearchSource(
            "Python performance",
            "https://example.com/python",
            "Python performance is strong for CPU-bound backend workloads.",
        )
        coverage = analyze_coverage(question, frame, (source,), ())
        self.assertIn("Python", coverage.covered_components)
        self.assertIn("performance", coverage.covered_components)
        missing = " ".join(coverage.missing_components).lower()
        self.assertIn("java", missing)
        self.assertIn("ecosystem", missing)
        self.assertIn("learning difficulty", missing)

    def test_learning_difficulty_is_covered_by_its_ordinary_phrasing(self) -> None:
        question = (
            "Compare Python and Java for backend development, including performance, "
            "ecosystem and learning difficulty."
        )
        frame = parse_query(question)
        source = ResearchSource(
            "Python vs Java",
            "https://example.com/languages",
            "Learning Java can be a bit tricky compared with Python.",
        )
        coverage = analyze_coverage(question, frame, (source,))
        self.assertIn("learning difficulty", coverage.covered_components)

    def test_two_independent_questions_are_tracked(self) -> None:
        question = "How do solar panels generate electricity, and what determines their efficiency?"
        frame = parse_query(question)
        source = ResearchSource(
            "Solar panels",
            "https://example.com/solar",
            "Solar panels generate electricity using photovoltaic cells.",
        )
        coverage = analyze_coverage(question, frame, (source,), ())
        self.assertEqual(coverage.kind, "multi_part")
        self.assertFalse(coverage.sufficient)
        self.assertTrue(any("efficiency" in label.lower() for label in coverage.missing_components))

    def test_partial_answer_is_labelled_in_the_answer(self) -> None:
        question = "Compare the major developments in electric vehicle markets in India and China."
        frame = parse_query(question)
        source = ResearchSource(
            "China electric vehicle market",
            "https://example.com/china",
            "China's electric vehicle market grew rapidly.",
        )
        evidence = build_evidence(question, frame, (source,))
        answer = compose_answer(
            evidence,
            (source,),
            question=question,
            missing_components=("India",),
        )
        self.assertIn("Not covered by the available evidence", answer)
        self.assertIn("India", answer)
        self.assertIn("partial answer", answer.lower())


class TemporalTests(unittest.TestCase):
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)

    def _scope(self, query: str):
        return detect_temporal_scope(query, now=self.now)

    def test_last_24_hours(self) -> None:
        scope = self._scope("What were the biggest technology news stories in the last 24 hours?")
        self.assertEqual(scope.kind, "recent")
        self.assertTrue(scope.requires_freshness)
        self.assertEqual(scope.start, datetime(2026, 12, 6, 12, 0, tzinfo=UTC))
        self.assertEqual(scope.end, self.now)

    def test_last_7_days(self) -> None:
        scope = self._scope("What major economic developments occurred in the last 7 days?")
        self.assertEqual(scope.label, "last 7 days")
        self.assertEqual(scope.start, datetime(2026, 11, 30, 12, 0, tzinfo=UTC))

    def test_last_30_days(self) -> None:
        scope = self._scope("What were the most important AI announcements in the last 30 days?")
        self.assertEqual(scope.start, datetime(2026, 11, 7, 12, 0, tzinfo=UTC))

    def test_last_12_months(self) -> None:
        scope = self._scope("How has India's inflation trend changed over the last 12 months?")
        self.assertEqual(scope.start, datetime(2025, 12, 7, 12, 0, tzinfo=UTC))

    def test_next_3_months(self) -> None:
        scope = self._scope("What major technology conferences are scheduled in the next 3 months?")
        self.assertEqual(scope.kind, "future")
        self.assertTrue(scope.requires_schedule)
        self.assertEqual(scope.end, datetime(2027, 3, 7, 12, 0, tzinfo=UTC))

    def test_explicit_2027_schedule(self) -> None:
        scope = self._scope("Which major space missions are scheduled for launch in 2027?")
        self.assertEqual(scope.start, datetime(2027, 1, 1, tzinfo=UTC))
        self.assertEqual(scope.end, datetime(2027, 12, 31, 23, 59, 59, tzinfo=UTC))
        self.assertTrue(scope.requires_schedule)

    def test_historical_year_is_not_a_freshness_window(self) -> None:
        scope = self._scope("Explain the economic reforms introduced in India in 1991.")
        self.assertEqual(scope.kind, "historical")
        self.assertFalse(scope.requires_freshness)
        self.assertFalse(scope.requires_schedule)

    def test_reference_material_and_stale_pages_are_dropped(self) -> None:
        scope = self._scope("What major economic developments occurred in the last 7 days?")
        sources = (
            ResearchSource(
                "Economy of Russia",
                "https://en.wikipedia.org/wiki/Economy_of_Russia",
                "The economy of Russia in 2022.",
                source_class="reference",
                published_at="2022-01-01",
            ),
            ResearchSource(
                "Fresh news",
                "https://news.example/fresh",
                "A fresh story.",
                source_type="news",
                published_at="2026-12-05",
            ),
            ResearchSource(
                "Stale news",
                "https://news.example/stale",
                "An old story.",
                source_type="news",
                published_at="2026-11-01",
            ),
        )
        kept, notes = filter_sources(sources, scope, now=self.now)
        self.assertEqual([source.title for source in kept], ["Fresh news"])
        self.assertTrue(any("reference material" in note for note in notes))
        self.assertTrue(any("stale" in note for note in notes))

    def test_unknown_publication_date_is_rejected_not_trusted(self) -> None:
        scope = self._scope("What major economic developments occurred in the last 7 days?")
        source = ResearchSource(
            "Undated news",
            "https://news.example/undated",
            "An undated story.",
            source_type="news",
        )
        kept, notes = filter_sources((source,), scope, now=self.now)
        self.assertEqual(kept, ())
        self.assertTrue(any("could not be verified" in note for note in notes))
        self.assertTrue(any("rejected" in note for note in notes))
        diagnostics = temporal_diagnostics("last 7 days", kept, scope)
        self.assertFalse(diagnostics["freshness_verified"])
        self.assertEqual(diagnostics["source_publication_dates"], [])

    def test_undated_candidate_may_be_read_but_not_accepted_as_fresh(self) -> None:
        # Pre-read keeps the page so its own text can supply a date. The final
        # pass is strict; retaining it after reading would make retrieval
        # success look like proof of currentness.
        scope = self._scope("What major economic developments occurred in the last 7 days?")
        source = ResearchSource(
            "Undated candidate",
            "https://news.example/undated",
            "An undated story.",
            source_type="news",
        )
        read_pass, _notes = filter_sources(
            (source,), scope, now=self.now, allow_undated=True
        )
        self.assertEqual(len(read_pass), 1)
        final_pass, notes = filter_sources(read_pass, scope, now=self.now)
        self.assertEqual(final_pass, ())
        self.assertTrue(any("rejected" in note for note in notes))

    def test_updated_metadata_is_not_a_publication_date(self) -> None:
        # The page says it was updated recently, but the event it describes is
        # old. An update timestamp must not make it current.
        self.assertEqual(
            publication_date(
                "Last updated December 6, 2026. The policy was announced in 2019."
            ),
            "",
        )

    def test_scheduled_conference_is_verified(self) -> None:
        scope = self._scope("What major technology conferences are scheduled in the next 3 months?")
        source = ResearchSource(
            "Technology conference 2027",
            "https://events.example/conf",
            "The conference is scheduled for 12 February 2027 in Berlin.",
            source_type="news",
        )
        evidence = schedule_evidence(source, scope, now=self.now)
        self.assertIsNotNone(evidence)
        assert evidence is not None
        self.assertTrue(evidence["confirmed"])
        kept, _notes = filter_sources((source,), scope, now=self.now)
        self.assertEqual(len(kept), 1)
        diagnostics = temporal_diagnostics("next 3 months", kept, scope)
        self.assertTrue(diagnostics["schedule_verified"])

    def test_tentative_date_is_marked_tentative(self) -> None:
        scope = self._scope("What major technology conferences are scheduled in the next 3 months?")
        source = ResearchSource(
            "Technology conference 2027",
            "https://events.example/conf",
            "The conference is planned for 12 February 2027 in Berlin.",
            source_type="news",
        )
        evidence = schedule_evidence(source, scope, now=self.now)
        self.assertIsNotNone(evidence)
        assert evidence is not None
        self.assertFalse(evidence["confirmed"])
        self.assertTrue(evidence["tentative"])

    def test_mixed_schedule_sentence_quotes_only_the_in_window_edition(self) -> None:
        # A live conference round-up listed Lisbon (Nov 2026), Qatar (Jan/Feb
        # 2027), Vancouver (May 2027) and Rio (June 2027) in one sentence. The
        # old extractor accepted the sentence because Qatar was in the window,
        # then quoted the past and out-of-window editions too.
        scope = self._scope("What major technology conferences are scheduled in the next 3 months?")
        source = ResearchSource(
            "Major tech conferences",
            "https://events.example/roundup",
            "Web Summit now runs four editions: Lisbon (Nov 2026), Qatar "
            "(Jan/Feb 2027), Vancouver (May 2027), and Rio (June 2027), each "
            "with a distinct regional focus.",
            source_type="news",
        )
        evidence = schedule_evidence(source, scope, now=self.now)
        self.assertIsNotNone(evidence)
        assert evidence is not None
        self.assertIn("Qatar", evidence["sentence"])
        self.assertNotIn("Nov 2026", evidence["sentence"])
        self.assertNotIn("May 2027", evidence["sentence"])
        self.assertNotIn("June 2027", evidence["sentence"])

    def test_unrelated_future_page_is_rejected(self) -> None:
        scope = self._scope("What major technology conferences are scheduled in the next 3 months?")
        source = ResearchSource(
            "November 2026 technology outages",
            "https://news.example/outages",
            "Several technology services reported outages in November 2026.",
            source_type="news",
        )
        kept, notes = filter_sources((source,), scope, now=self.now)
        self.assertEqual(kept, ())
        self.assertTrue(any("no explicit scheduled date" in note for note in notes))

    def test_diagnostics_have_the_required_fields(self) -> None:
        scope = self._scope("What major economic developments occurred in the last 7 days?")
        diagnostics = temporal_diagnostics("last 7 days", (), scope)
        for key in (
            "temporal_scope", "interpreted_start", "interpreted_end",
            "source_publication_dates", "freshness_verified",
        ):
            self.assertIn(key, diagnostics)


class ServiceIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_semiconductor_query_never_returns_the_automotive_page(self) -> None:
        auto = ResearchSource(
            AUTO_TITLE,
            "https://en.wikipedia.org/wiki/Automotive_industry_in_India",
            AUTO_LEAD,
            source_type="wikipedia",
            source_class="reference",
        )
        report = await _service(StaticSearch((auto,))).research(
            ExploreRequest(SEMICONDUCTOR_Q, include_videos=False)
        )
        self.assertEqual(report.sources, ())
        self.assertNotIn("Automotive", report.answer)
        self.assertFalse(report.verification["evidence_sufficient"])

    async def test_historical_wikipedia_page_is_retained(self) -> None:
        rome = ResearchSource(
            "Fall of the Western Roman Empire",
            "https://en.wikipedia.org/wiki/Fall_of_the_Western_Roman_Empire",
            "The fall of the Western Roman Empire was caused by invasions, economic decline "
            "and political instability.",
            source_type="wikipedia",
            source_class="reference",
        )
        report = await _service(StaticSearch((rome,))).research(
            ExploreRequest("What caused the fall of the Roman Empire?", include_videos=False)
        )
        self.assertEqual([source.title for source in report.sources], ["Fall of the Western Roman Empire"])
        self.assertTrue(report.answer)

    async def test_one_sided_comparison_is_not_sufficient(self) -> None:
        china = ResearchSource(
            "China electric vehicle market",
            "https://example.com/china",
            "China's electric vehicle market grew rapidly with subsidies and battery supply chains.",
            content="China's electric vehicle market grew rapidly with subsidies and battery supply chains.",
        )
        report = await _service(StaticSearch((china,))).research(
            ExploreRequest(
                "Compare the major developments in electric vehicle markets in India and China.",
                include_videos=False,
            )
        )
        coverage = report.verification["coverage"]
        self.assertIn("India", coverage["missing_components"])
        self.assertFalse(coverage["sufficient"])
        self.assertFalse(report.verification["evidence_sufficient"])
        self.assertIn("Not covered by the available evidence", report.answer)

    async def test_last_24_hours_abstains_when_only_an_undated_source_exists(self) -> None:
        # A search result with no publication date is not evidence that its
        # content is from the last 24 hours. The answer must abstain rather than
        # turn retrieval success into a currentness claim.
        undated = ResearchSource(
            "Today's biggest technology news",
            "https://techstartups.example/undated",
            "A digest of technology news with no publication date.",
            source_type="news",
        )
        report = await _service(StaticSearch((undated,))).research(
            ExploreRequest(
                "What were the biggest technology news stories in the last 24 hours?",
                include_videos=False,
            )
        )
        self.assertEqual(report.sources, ())
        self.assertIn("could not find enough reliable", report.answer.lower())
        self.assertFalse(report.verification["evidence_sufficient"])
        self.assertFalse(report.verification["temporal"]["freshness_verified"])
        self.assertTrue(
            any("abstains" in warning.lower() or "abstain" in warning.lower() for warning in report.warnings)
        )

    async def test_unresolved_google_news_redirect_is_not_cited(self) -> None:
        redirect = ResearchSource(
            "CRISPR gene editing and its application",
            "https://news.google.com/rss/articles/encoded",
            "CRISPR gene editing and its application Britannica",
            source_type="news",
        )
        direct = ResearchSource(
            "CRISPR gene editing",
            "https://en.wikipedia.org/wiki/CRISPR_gene_editing",
            "CRISPR gene editing is a genetic engineering technique.",
            source_type="wikipedia",
            source_class="reference",
        )
        report = await _service(StaticSearch((redirect, direct))).research(
            ExploreRequest("CRISPR gene editing", include_videos=False)
        )
        self.assertEqual([source.url for source in report.sources], [direct.url])
        self.assertTrue(any("redirect" in warning.lower() for warning in report.warnings))

    async def test_last_24_hours_drops_a_stale_source_and_reports_the_window(self) -> None:
        stale = ResearchSource(
            "Technology news from 2021",
            "https://news.example/stale",
            "Technology news stories about an old product launch.",
            source_type="news",
            published_at="2021-05-04",
        )
        fresh = ResearchSource(
            "Technology news today",
            "https://news.example/fresh",
            "Technology news stories about a current product launch.",
            source_type="news",
            published_at=(datetime.now(UTC) - timedelta(hours=1)).isoformat(),
        )
        report = await _service(StaticSearch((stale, fresh))).research(
            ExploreRequest(
                "What were the biggest technology news stories in the last 24 hours?",
                include_videos=False,
            )
        )
        self.assertEqual([source.title for source in report.sources], ["Technology news today"])
        temporal = report.verification["temporal"]
        self.assertEqual(temporal["temporal_kind"], "recent")
        self.assertTrue(temporal["requires_freshness"])
        self.assertTrue(temporal["freshness_verified"])

    async def test_future_schedule_answer_leads_with_the_validated_date(self) -> None:
        conference = ResearchSource(
            "Technology conference 2027",
            "https://events.example/conf",
            "Every technology conference in 2026 and 2027: dates, venues, speakers "
            "and sponsors, verified against each event's own site.",
            content="The conference is scheduled for 12 February 2027 in Berlin.",
            source_type="news",
        )
        question = "What major technology conferences are scheduled in the next 3 months?"
        scope = detect_temporal_scope(
            question, now=datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
        )
        temporal = temporal_diagnostics(question, (conference,), scope)
        self.assertTrue(temporal["schedule_evidence"])
        report = await ResearchExplainer().explain(
            ExploreRequest(question, include_videos=False),
            (conference,),
            (),
            temporal=temporal,
        )
        self.assertIn("12 February 2027", report.answer)
        self.assertNotIn(
            "Every technology conference",
            report.answer.split("**Supporting detail:**")[0],
        )

    async def test_future_schedule_uses_explicit_date_evidence(self) -> None:
        conference = ResearchSource(
            "Technology conference 2027",
            "https://events.example/conf",
            "The conference is scheduled for 12 February 2027 in Berlin.",
            source_type="news",
        )
        no_date = ResearchSource(
            "Technology conference news",
            "https://news.example/conf",
            "A technology conference was discussed but no date was confirmed.",
            source_type="news",
        )
        report = await _service(StaticSearch((conference, no_date))).research(
            ExploreRequest(
                "What major technology conferences are scheduled in the next 3 months?",
                include_videos=False,
            )
        )
        self.assertEqual([source.title for source in report.sources], ["Technology conference 2027"])
        temporal = report.verification["temporal"]
        self.assertTrue(temporal["requires_schedule"])
        self.assertTrue(temporal["schedule_verified"])
        self.assertTrue(temporal["schedule_evidence"])

    async def test_explainer_reports_coverage_missing_components(self) -> None:
        china = ResearchSource(
            "China electric vehicle market",
            "https://example.com/china",
            "China's electric vehicle market grew rapidly.",
            content="China's electric vehicle market grew rapidly.",
        )
        report = await ResearchExplainer().explain(
            ExploreRequest(
                "Compare the major developments in electric vehicle markets in India and China.",
                include_videos=False,
            ),
            (china,),
            (),
        )
        coverage = report.verification["coverage"]
        self.assertIn("India", coverage["missing_components"])
        self.assertFalse(report.verification["evidence_sufficient"])
        self.assertIn("India", report.answer)


class MechanismCompletenessTests(unittest.TestCase):
    QUESTION = "How does CRISPR gene editing work?"
    GUIDE = (
        "The guide RNA is complementary to the target DNA sequence and directs "
        "Cas9 to that exact site."
    )
    CUT = "Cas9 cuts both strands of the DNA at the targeted sequence."
    REPAIR = (
        "After the cut, the cell repairs the double-strand break by non-homologous "
        "end joining or homology-directed repair."
    )

    def test_requirements_name_the_three_mechanism_components(self) -> None:
        labels = [requirement.label for requirement in mechanism_requirements(self.QUESTION)]
        self.assertEqual(
            labels,
            ["guide RNA targeting", "Cas9 DNA cutting", "DNA repair after the cut"],
        )

    def test_all_components_are_covered_by_mechanism_sentences(self) -> None:
        source = ResearchSource(
            "CRISPR mechanism",
            "https://example.com/crispr",
            " ".join((self.GUIDE, self.CUT, self.REPAIR)),
        )
        coverage = analyze_coverage(
            self.QUESTION, parse_query(self.QUESTION), (source,), ()
        )
        self.assertEqual(coverage.kind, "mechanism")
        self.assertTrue(coverage.sufficient)
        self.assertEqual(
            set(coverage.covered_components),
            {"guide RNA targeting", "Cas9 DNA cutting", "DNA repair after the cut"},
        )

    def test_answer_names_targeting_cutting_and_repair(self) -> None:
        answer = _answer(
            self.QUESTION,
            "CRISPR gene editing is a genetic engineering technique. "
            + self.GUIDE + " " + self.CUT + " " + self.REPAIR,
        )
        lead = answer.split("**Supporting detail:**")[0].lower()
        self.assertIn("guide rna", lead)
        self.assertIn("cas9", lead)
        self.assertIn("repair", lead)
        self.assertNotIn("burmese python", lead)

    def test_definition_and_application_do_not_satisfy_the_rubric(self) -> None:
        source = ResearchSource(
            "CRISPR overview",
            "https://example.com/overview",
            "CRISPR gene editing is a genetic engineering technique. It could be used "
            "to treat inherited diseases.",
        )
        coverage = analyze_coverage(
            self.QUESTION, parse_query(self.QUESTION), (source,), ()
        )
        self.assertFalse(coverage.sufficient)
        self.assertEqual(
            set(coverage.missing_components),
            {"guide RNA targeting", "Cas9 DNA cutting", "DNA repair after the cut"},
        )

    def test_non_mechanism_questions_are_not_given_the_rubric(self) -> None:
        self.assertEqual(mechanism_requirements("Who invented CRISPR gene editing?"), ())
        self.assertEqual(
            mechanism_requirements("Compare CRISPR and TALEN gene editing"), ()
        )


class CanonicalSourceTests(unittest.TestCase):
    def test_unresolved_google_news_redirect_is_rejected(self) -> None:
        redirect = ResearchSource(
            "A news result",
            "https://news.google.com/rss/articles/encoded",
            "An article.",
        )
        publisher = ResearchSource(
            "A publisher article",
            "https://example.com/article",
            "An article.",
        )
        kept, rejected = reject_unverified_aggregator_sources((redirect, publisher))
        self.assertEqual(kept, (publisher,))
        self.assertEqual(rejected, 1)

    def test_direct_publisher_url_is_never_treated_as_a_redirect(self) -> None:
        publisher = ResearchSource(
            "A publisher article",
            "https://news.example.com/article",
            "An article.",
        )
        kept, rejected = reject_unverified_aggregator_sources((publisher,))
        self.assertEqual(kept, (publisher,))
        self.assertEqual(rejected, 0)


class SynthesisMalformationTests(unittest.TestCase):
    def test_stuttered_acronym_heading_is_removed(self) -> None:
        text = clean_snippet(
            "CRISPR -Cas9 CRISPR gene editing is a genetic engineering technique in "
            "molecular biology."
        )
        self.assertTrue(text.startswith("CRISPR gene editing is"), text)

    def test_truncated_publisher_tail_is_rejected(self) -> None:
        text = clean_snippet(
            "Florida scientists are exploring CRISPR to control pythons; the proposed "
            "me The Times of India."
        )
        self.assertEqual(text, "")

    def test_wikipedia_hatnotes_are_navigation_not_facts(self) -> None:
        for text in (
            'The fall of the Roman Empire" redirects here.',
            "For the film, see The Fall of the Roman Empire (film).",
            "For the Italian film, see The Fall of Rome (film).",
            "For other uses, see Fall of Rome (disambiguation).",
            "(August 2026) The fall of the Western Roman Empire was a process of loss of central control.",
        ):
            self.assertEqual(clean_snippet(text), "", text)

    def test_open_access_license_boilerplate_is_removed(self) -> None:
        text = clean_snippet(
            "For permission to use (where not already granted under a licence) "
            "please go to This is an Open Access article distributed in accordance "
            "with the terms of the Creative Commons Attribution (CC BY 4.0) license."
        )
        self.assertEqual(text, "")


class ComparisonOrderingTests(unittest.TestCase):
    QUESTION = "How does India's electric vehicle market compare with China's?"

    def test_current_dated_figures_lead_a_historical_policy_target(self) -> None:
        answer = _answer(
            self.QUESTION,
            "The plan targeted 6 to 7 million electric and hybrid vehicle sales "
            "annually by 2020. China retailed 23.74 million passenger vehicles in "
            "2025, about 5.3x India's 4.47 million passenger vehicles in 2025.",
        )
        lead = answer.split("**Supporting detail:**")[0]
        first_sentence = lead.split(" The plan")[0]
        self.assertIn("2025", first_sentence)
        self.assertNotIn("2020", first_sentence)
        self.assertNotIn("2020", lead)

    def test_period_note_labels_historical_targets(self) -> None:
        note = comparison_period_note(
            self.QUESTION,
            (
                "The plan targeted 6 to 7 million sales annually by 2020.",
                "China sold 23.74 million vehicles in 2025 and India sold 4.47 million.",
            ),
            now=datetime(2026, 12, 7, tzinfo=UTC),
        )
        self.assertIn("2020", note)
        self.assertIn("historical", note.lower())

    def test_global_total_does_not_displace_a_named_current_figure(self) -> None:
        answer = _answer(
            self.QUESTION,
            "Globally, over 9.4 million electric vehicles were sold in the first half "
            "of 2026, accounting for almost one quarter of all light-duty vehicles. "
            "China retailed 23.74 million passenger vehicles in 2025, about 5.3x "
            "India's 4.47 million passenger vehicles in 2025.",
        )
        lead = answer.split("**Supporting detail:**")[0]
        first_sentence = lead.split(" Globally")[0]
        self.assertIn("India", first_sentence)
        self.assertIn("China", first_sentence)
        self.assertNotIn("Globally", first_sentence)

    def test_unrelated_current_sentence_does_not_take_a_comparison_lead(self) -> None:
        answer = _answer(
            "What are the advantages and disadvantages of local AI models compared "
            "with cloud models?",
            "Local AI keeps data on-device for privacy, while cloud models offer "
            "easier scaling and access to larger models. 2 Anthropic Claude "
            "Sonnet 4.6 is positioned as the default model for free and paid "
            "Claude users, as of February 2026.",
        )
        lead = answer.split("**Supporting detail:**")[0]
        self.assertNotIn("2 Anthropic", lead)
        self.assertIn("Local AI", lead)


class ComparisonExplanationTests(unittest.IsolatedAsyncioTestCase):
    async def test_answer_carries_a_period_note(self) -> None:
        question = "How does India's electric vehicle market compare with China's?"
        source = ResearchSource(
            "India vs China EV market",
            "https://example.com/ev",
            "The plan targeted 6 to 7 million sales annually by 2020. China retailed "
            "23.74 million passenger vehicles in 2025, about 5.3x India's 4.47 "
            "million passenger vehicles in 2025.",
        )
        report = await ResearchExplainer().explain(
            ExploreRequest(question, include_videos=False),
            (source,),
            (),
        )
        self.assertIn("Period note", report.answer)
        self.assertIn("2020", report.answer)
        self.assertIn("historical", report.answer.lower())


class ScheduleCoverageTests(unittest.IsolatedAsyncioTestCase):
    now = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
    question = "What major technology conferences are scheduled in the next 3 months?"

    def _scope(self):
        return detect_temporal_scope(self.question, now=self.now)

    def test_all_in_window_events_are_extracted_from_one_source(self) -> None:
        source = ResearchSource(
            "Technology conference round-up",
            "https://events.example/roundup",
            "Conference A is scheduled for 12 January 2027 in Berlin. "
            "Conference B is planned for 20 February 2027 in Paris.",
            source_type="news",
        )
        events = schedule_events(source, self._scope(), now=self.now)
        self.assertEqual(len(events), 2)
        self.assertTrue(events[0]["confirmed"])
        self.assertTrue(events[1]["tentative"])

    async def test_tentative_events_are_labelled_and_disclosed(self) -> None:
        source = ResearchSource(
            "Technology conference round-up",
            "https://events.example/roundup",
            "Conference A is planned for 12 January 2027 in Berlin. "
            "Conference B is planned for 20 February 2027 in Paris.",
            source_type="news",
        )
        temporal = temporal_diagnostics(self.question, (source,), self._scope())
        report = await ResearchExplainer().explain(
            ExploreRequest(self.question, include_videos=False),
            (source,),
            (),
            temporal=temporal,
        )
        self.assertIn("Tentative:", report.answer)
        self.assertIn("no confirmed event was found", report.answer.lower())
        self.assertIn("Schedule coverage", report.answer)

    async def test_confirmed_event_is_not_called_tentative(self) -> None:
        source = ResearchSource(
            "Technology conference",
            "https://events.example/conf",
            "The conference is scheduled for 12 February 2027 in Berlin.",
            source_type="news",
        )
        temporal = temporal_diagnostics(self.question, (source,), self._scope())
        report = await ResearchExplainer().explain(
            ExploreRequest(self.question, include_videos=False),
            (source,),
            (),
            temporal=temporal,
        )
        self.assertIn("Confirmed:", report.answer)
        self.assertNotIn("all are tentative", report.answer.lower())
