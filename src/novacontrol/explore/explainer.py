"""Research explanation orchestrator.

Coordinates query parsing, answer synthesis, section generation,
and source presentation into an ExploreReport.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any

from novacontrol.explore.coverage import (
    analyze_coverage,
    apply_schedule_coverage,
    premise_phrase,
    premise_supported,
)
from novacontrol.explore.evidence import (
    Sentence,
    build_evidence,
    detect_contradictions,
    filter_sentences_after,
    filter_sentences_to_period,
    filter_sentences_to_window,
)
from novacontrol.explore.models import ExploreReport, ExploreRequest, ResearchSource, VideoResult
from novacontrol.explore.planner import ResearchPlan, usable_provider
from novacontrol.explore.query import parse_query
from novacontrol.explore.sections import (
    answer_highlights,
    build_sections,
    detailed_explanation,
    key_points,
    learning_path,
    next_questions,
    overview,
)
from novacontrol.explore.source_helpers import source_chips, verification
from novacontrol.explore.synthesizer import (
    SynthesisOutcome,
    comparison_period_note,
    is_period_quantity_ask,
    local_answer,
    select_period_evidence,
    try_llm_synthesis,
)


def select_future_lead(
    sentences: Sequence[Sentence], anchor: datetime
) -> tuple[Sentence, ...]:
    """Choose the sentence that explicitly answers "after <anchor>".

    Earliest-date-first alone is not enough: a page can mention the right year
    in a caption or a heading before it states the actual next event. A question
    heading ("What Is the Next ...?") is not a fact; a sentence that says "next"
    outranks a dated sentence that merely describes the same eclipse.
    """
    from novacontrol.explore.temporal import _explicit_dates as _dates

    rows: list[tuple[int, datetime, Sentence]] = []
    for sentence in sentences:
        text = sentence.text.strip()
        if text.endswith("?"):
            continue
        for when, _raw in _dates(text):
            if when < anchor:
                continue
            explicit_next = 1 if "next" in text.lower() else 0
            rows.append((-explicit_next, when, sentence))
    if not rows:
        return ()
    rows.sort(key=lambda row: (row[0], row[1], -row[2].score))
    return (rows[0][2],)


# Re-export for backward compatibility
from novacontrol.explore.query import QueryFrame  # noqa: F401


class ResearchExplainer:
    """Creates a clear, source-aware explanation from research results.

    When a completion_provider (LLM) is available, uses it to synthesize
    coherent answers from source data. Falls back to template-based
    synthesis when no LLM is configured.
    """

    def __init__(self, *, completion_provider: object | None = None) -> None:
        self._completion_provider = completion_provider

    @property
    def completion_provider(self) -> object | None:
        """The live synthesis model (None = local templates).

        ExploreService reads this to plan its searches with the SAME brain that
        will write the answer, so the evidence gathered and the answer that
        uses it come from one view of the question.
        """
        return self._completion_provider

    def set_completion_provider(self, provider: object | None) -> None:
        """Swap the synthesis provider after construction (lazy Ollama upgrade)."""
        self._completion_provider = provider

    async def explain(
        self,
        request: ExploreRequest,
        sources: Sequence[ResearchSource],
        videos: Sequence[VideoResult],
        *,
        warnings: Sequence[str] = (),
        provider_status: str = "online",
        question: str = "",
        plan: ResearchPlan | None = None,
        deadline_seconds: float | None = None,
        temporal: dict[str, Any] | None = None,
        use_llm: bool = True,
    ) -> ExploreReport:
        frame = parse_query(request.topic)
        topic = frame.subject
        candidate_sources = tuple(s for s in sources if s.source_type != "error")

        # The question the answer must answer: the user's own phrasing, plus the
        # planner's reading of it when the model produced one.
        ask = " ".join(str(question or request.topic).split())
        # A named programme/institution is a premise. If no retrieved page even
        # names it, an answer assembled from similarly-worded pages would
        # fabricate a connection between the question and unrelated evidence.
        # Reject those candidates instead of presenting them as support.
        premise_ok = premise_supported(ask, candidate_sources)
        premise_candidates = len(candidate_sources)
        clean_sources = candidate_sources if premise_ok else ()
        # ONE ranked pool of source sentences, built once: the answer takes the
        # best of it, and the highlights and key points take the next best, so
        # the same sentence never appears twice on one report page.
        evidence = build_evidence(ask, frame, clean_sources)
        after_unverified = False
        if temporal and temporal.get("requires_after"):
            try:
                anchor = datetime.fromisoformat(str(temporal.get("interpreted_start", "")))
            except ValueError:
                anchor = None
            if anchor is not None:
                before = len(evidence.sentences)
                evidence = filter_sentences_after(evidence, anchor, clean_sources)
                if len(evidence.sentences) < before:
                    warnings = (
                        *warnings,
                        f"{before - len(evidence.sentences)} dated sentence(s) before "
                        "the requested event date were removed from the answer pool.",
                    )
                from novacontrol.explore.temporal import _explicit_dates as _dates

                if not any(
                    when >= anchor
                    for sentence in evidence.sentences
                    for when, _raw in _dates(sentence.text)
                ):
                    # The pool only describes events before the requested date.
                    # Quoting an undated "totality happened" sentence would
                    # imply the wrong event; abstain instead.
                    warnings = (
                        *warnings,
                        "No evidence sentence established an event date after the "
                        "requested starting date; the answer abstains rather than "
                        "reusing the preceding eclipse.",
                    )
                    evidence = evidence.__class__(
                        sentences=(),
                        question=evidence.question,
                        source_count=evidence.source_count,
                        pages_read=evidence.pages_read,
                        weights=evidence.weights,
                    )
                    after_unverified = True
                    sufficient = False
        if temporal and (
            temporal.get("requires_schedule")
            or temporal.get("temporal_kind") == "historical"
        ):
            window_start: datetime | None = None
            window_end: datetime | None = None
            try:
                window_start = datetime.fromisoformat(str(temporal.get("interpreted_start", "")))
                window_end = datetime.fromisoformat(str(temporal.get("interpreted_end", "")))
            except ValueError:
                window_start = window_end = None
            if window_start is not None and window_end is not None:
                # A dated historical ask ("November 2025 inflation") must not
                # answer with 2026 data from the same page. Undated context is
                # kept; dated sentences outside the requested window are not.
                if temporal.get("temporal_kind") == "historical" and not temporal.get("requires_schedule"):
                    evidence = filter_sentences_to_period(evidence, window_start, window_end)
                else:
                    evidence = filter_sentences_to_window(evidence, window_start, window_end)
        contradictions = detect_contradictions(evidence.sentences)
        coverage = analyze_coverage(ask, frame, clean_sources, evidence.sentences)
        if temporal and temporal.get("requires_schedule"):
            coverage = apply_schedule_coverage(
                coverage, tuple(temporal.get("schedule_evidence") or ())
            )
        # Evidence is "sufficient" when there is corroboration (more than one
        # independent source) or at least one page whose full text was read. A
        # single snippet-only source cannot support a confident answer, and the
        # report says so instead of presenting it as verified.
        sufficient = bool(clean_sources) and (
            evidence.has_page_text or len(clean_sources) >= 2
        )
        # A multi-part question needs every required component, not merely a
        # source count. This is the guard the India-vs-China comparison lacked.
        if coverage.required_components:
            sufficient = bool(clean_sources) and coverage.sufficient
        if temporal and temporal.get("requires_freshness") and not temporal.get("freshness_verified"):
            sufficient = False
        if temporal and temporal.get("requires_schedule") and not temporal.get("schedule_verified"):
            sufficient = False
        # Scheduled dates were validated against the window before the answer
        # is written. They become the answer's lead: otherwise a well-scored
        # undated blurb can open a future-events answer that establishes no date.
        preferred: tuple[Sentence, ...] = ()
        if temporal and temporal.get("requires_schedule"):
            preferred = tuple(
                Sentence(
                    # A validated date is not the same as a confirmed date.
                    # Label every event so a tentative announcement is never
                    # presented as a settled schedule entry.
                    text=(
                        ("Tentative: " if row.get("tentative") else "Confirmed: ")
                        + str(row.get("sentence", "") or "")
                    ),
                    source_index=int(row.get("source_index", 0) or 0),
                    score=1.0,
                    from_page=True,
                )
                for row in temporal.get("schedule_evidence", [])
                if str(row.get("sentence", "") or "").strip()
                and re.search(
                    r"\b(?:scheduled|planned|expected|will|on)\b",
                    str(row.get("sentence", "") or ""),
                    re.IGNORECASE,
                )
            )
        if not preferred and temporal and temporal.get("requires_after") and evidence:
            preferred = select_future_lead(
                evidence.sentences,
                datetime.fromisoformat(str(temporal.get("interpreted_start", ""))),
            )
        period_evidence: tuple[Sentence, ...] = ()
        if not preferred and temporal and temporal.get("temporal_kind") == "historical":
            # A month/year quantity ask gets its own validated observation,
            # not whichever release note the general ranker placed first.
            period_evidence = select_period_evidence(clean_sources, ask, limit=2)
            if period_evidence:
                preferred = period_evidence
        if is_period_quantity_ask(ask) and not period_evidence:
            # No source stated a figure for the requested month/year. The
            # answer must not look complete because a generic table or a
            # release note matched the question's nouns.
            missing_label = "a figure for the requested month and year"
            missing = tuple(coverage.missing_components)
            required = tuple(coverage.required_components)
            if not any("requested month" in item for item in missing):
                missing = (*missing, missing_label)
                required = (*required, missing_label)
            coverage = replace(
                coverage,
                required_components=required,
                missing_components=missing,
                coverage_ratio=(
                    len(coverage.covered_components) / len(required) if required else 0.0
                ),
                sufficient=False,
            )
            warnings = (
                *warnings,
                "No source stated a figure for the requested month and year; the answer is partial rather than a period answer.",
            )
        synthesis = SynthesisOutcome()
        if use_llm and premise_ok:
            synthesis = await self._synthesize(
                topic, frame, clean_sources, request=request, ask=ask, plan=plan,
                deadline_seconds=deadline_seconds,
            )
        llm_answer = synthesis.answer
        spent: tuple[str, ...]
        if llm_answer:
            # A written answer is prose, not quoted sentences, so nothing in the
            # pool has been shown yet and no sentence needs excluding.
            answer, spent = llm_answer, ()
        else:
            answer, spent = local_answer(
                evidence,
                clean_sources,
                topic=topic,
                question=ask,
                missing_components=coverage.missing_components,
                preferred=preferred,
                components=coverage.components,
            )
        if not answer:
            answer = _offline_fallback(frame)
        if after_unverified:
            answer = (
                "**Insufficient evidence:** I could not verify an event date after "
                f"{temporal.get('temporal_scope', 'the requested date') if temporal else 'the requested date'}. "
                "The retrieved pages describe eclipses or events before that "
                "starting date, and I will not present one of those as the next "
                "event. Try a narrower date or retry when the astronomical "
                "calendar source is reachable."
            )
            sufficient = False
        if not premise_ok:
            name = premise_phrase(ask)
            requested = tuple(coverage.required_components)
            if requested:
                missing_text = "; ".join(requested[:6])
                detail = f"the requested facts ({missing_text})"
            else:
                detail = "the requested facts"
            answer = (
                "**Insufficient evidence:** I could not verify that "
                f"\"{name}\" appears in any retrieved source, so I cannot confirm "
                f"{detail}. {premise_candidates} candidate page(s) were returned, "
                "but they describe other subjects; they were not treated as "
                "evidence for this one. This is an abstention, not a finding "
                "that the subject does or does not exist."
            )
            sufficient = False
        if premise_ok and temporal and temporal.get("requires_schedule"):
            schedule_note = _schedule_coverage_note(temporal)
            if schedule_note:
                answer = answer.rstrip() + "\n\n" + schedule_note
        if spent and not (temporal and temporal.get("requires_after")):
            period_note = comparison_period_note(ask, spent)
            if period_note:
                answer = answer.rstrip() + "\n\n" + period_note
        if contradictions and premise_ok and clean_sources:
            # Never resolve a conflict silently. The answer names both claims
            # and the verification block keeps the full pair.
            shown = []
            for item in contradictions[:2]:
                left = " ".join(str(getattr(item, "left", "")).split())[:220]
                right = " ".join(str(getattr(item, "right", "")).split())[:220]
                reason = str(getattr(item, "reason", "")).strip()
                shown.append(f"- “{left}” — versus — “{right}” ({reason}).")
            answer = (
                answer.rstrip()
                + "\n\n**Sources disagree:**\n"
                + "\n".join(shown)
                + "\nBoth claims are retained in the verification record; the answer does not choose one silently."
            )
        # A model-written answer is prose, so the local composer's "not covered"
        # paragraph is added explicitly when a required component is missing.
        if (
            premise_ok
            and clean_sources
            and coverage.missing_components
            and "Not covered by the available evidence" not in answer
        ):
            answer = (
                answer.rstrip()
                + "\n\n**Not covered by the available evidence:** "
                + ", ".join(coverage.missing_components)
                + ". This is a partial answer, not a complete answer to every part of the question."
            )
        # A deliberate skip carries its own reason; the generic "the brain
        # returned nothing" note would be a lie about what happened.
        if synthesis.skipped_reason:
            warnings = (*warnings, synthesis.skipped_reason)
        else:
            warnings = (
                *warnings,
                *self._synthesis_notes(
                    bool(llm_answer), clean_sources, bool(evidence.has_page_text)
                ),
            )
        if contradictions:
            warnings = (
                *warnings,
                f"Sources disagree: {contradictions[0].reason}. Both statements are "
                "kept in the verification below rather than silently resolved.",
            )
        if coverage.missing_components:
            warnings = (
                *warnings,
                "Partial answer: the sources did not cover "
                + ", ".join(coverage.missing_components)
                + ". It is not a complete answer to every part of the question.",
            )
        if not premise_ok:
            warnings = (
                *warnings,
                "Premise not verified: no retrieved source names the programme "
                "or institution the question asks about. Unrelated candidate "
                "pages were rejected rather than used as evidence.",
            )
        if temporal and temporal.get("requires_freshness") and not temporal.get("freshness_verified"):
            if not clean_sources:
                warnings = (
                    *warnings,
                    "No source could be verified as published inside "
                    f"{temporal.get('temporal_scope', 'the requested period')}; the "
                    "answer abstains rather than treating stale or undated material "
                    "as current news.",
                )
            else:
                warnings = (
                    *warnings,
                    "Freshness could not be verified for every source: the requested "
                    f"period was {temporal.get('temporal_scope', 'not stated')}, but at "
                    "least one source has no publication date inside that window. The "
                    "answer is not confirmed to be current.",
                )
        if temporal and temporal.get("requires_schedule") and not temporal.get("schedule_verified"):
            warnings = (
                *warnings,
                "No source established a confirmed scheduled date inside "
                f"{temporal.get('temporal_scope', 'the requested period')}. The "
                "answer does not claim a date that the evidence does not support.",
            )
        elif temporal and temporal.get("requires_schedule"):
            schedule_rows = temporal.get("schedule_evidence") or []
            if schedule_rows and not any(row.get("confirmed") for row in schedule_rows):
                warnings = (
                    *warnings,
                    "The scheduled dates below are tentative announcements; no "
                    "source confirmed them as final.",
                )
        if clean_sources and not llm_answer and not sufficient:
            warnings = (
                *warnings,
                "Partial answer: only one source could be used and its page could "
                "not be read, so this is based on the search summary alone. Treat "
                "the details as unconfirmed.",
            )

        # Every surface below the answer takes a DISJOINT slice of the same
        # ranked pool, in the order the reader meets them: the answer first, then
        # the highlight cards, then the key points, then the sections. Without
        # this the same sentences appeared once in the answer and again as
        # highlight cards underneath it.
        highlights = answer_highlights(frame, clean_sources, evidence=evidence, used=spent)
        points = key_points(frame, clean_sources, evidence=evidence, used=(*spent, *highlights))
        sections = build_sections(
            frame, clean_sources, evidence=evidence, used=(*spent, *highlights, *points)
        )

        return ExploreReport(
            topic=topic,
            overview=overview(topic, clean_sources),
            key_points=points,
            detailed_explanation=detailed_explanation(frame, clean_sources, request.depth),
            sources=clean_sources,
            videos=tuple(videos),
            answer=answer,
            answer_highlights=highlights,
            sections=sections,
            source_chips=source_chips(clean_sources),
            learning_path=learning_path(frame, request.depth),
            follow_up_questions=next_questions(frame),
            warnings=tuple(warnings),
            provider_status=provider_status,
            verification=verification(
                clean_sources,
                provider_status=provider_status,
                pages_read=evidence.pages_read,
                sufficient=sufficient,
                contradictions=contradictions,
                coverage={
                    **coverage.to_dict(),
                    "premise_verified": premise_ok,
                    "premise_candidates": premise_candidates,
                },
                temporal=temporal,
                answer=answer,
                spent=spent,
            ),
        )

    async def _synthesize(
        self,
        topic: str,
        frame: QueryFrame,
        sources: Sequence[ResearchSource],
        *,
        request: ExploreRequest,
        ask: str,
        plan: ResearchPlan | None,
        deadline_seconds: float | None,
    ) -> SynthesisOutcome:
        """Ask the model to write the answer, never past the request deadline.

        A model call is the one stage that can run for minutes on a CPU-bound
        local model or a stalled cloud endpoint. The service hands it whatever
        time is left in the 5s request budget; when that runs out the call is
        cancelled and the same evidence the model would have seen is assembled
        locally, with the reason stated in the report.
        """
        call = try_llm_synthesis(
            self._completion_provider, topic, frame, sources,
            prior_topics=request.prior_topics,
            question=ask,
            focus=plan.focus if plan else "",
        )
        if deadline_seconds is None:
            return await call
        try:
            return await asyncio.wait_for(call, timeout=max(0.05, deadline_seconds))
        except TimeoutError:
            return SynthesisOutcome(
                skipped_reason=(
                    "The connected brain did not answer inside the Explore time "
                    "limit, so the local evidence engine assembled this answer "
                    "from the sources instead."
                )
            )

    def _synthesis_notes(
        self, wrote_answer: bool, sources: Sequence[ResearchSource], read_pages: bool = False
    ) -> tuple[str, ...]:
        """Say who wrote the answer — and say it plainly when nobody could.

        Without this, a research run whose brain is unreachable (a rejected
        cloud key, a stopped Ollama) looks exactly like a healthy one: the report
        is full of matched source text and nothing explains why no one answered
        the question. The failure mode must be visible, and so must the reason
        the local answer is assembled rather than written.
        """
        if wrote_answer or not sources:
            return ()
        provider = self._completion_provider
        if usable_provider(provider):
            name = str(getattr(provider, "name", "") or "the model")
            detail = str(getattr(provider, "last_error", "") or "").strip()
            if detail:
                return (
                    f"The connected brain ({name}) could not write this answer: {detail}. "
                    "What follows is assembled from the sources instead.",
                )
            return (
                f"The connected brain ({name}) returned nothing usable, so what follows "
                "is assembled from the sources instead.",
            )
        if read_pages:
            return (
                "This answer is assembled by the local evidence engine from the sources' "
                "own sentences. To have a model write it, switch the brain to LLM or "
                "Cloud.",
            )
        return (
            "The source pages could not be read, so this is a digest of search summaries "
            "rather than a researched answer. It was assembled by the local evidence "
            "engine; switch the brain to LLM or Cloud for a model-written synthesis, or "
            "try again.",
        )


def _schedule_coverage_note(temporal: dict[str, Any]) -> str:
    """Say how many in-window events were verified, and whether any are final."""
    rows = temporal.get("schedule_evidence") or []
    if not rows:
        return ""
    confirmed = sum(1 for row in rows if row.get("confirmed"))
    tentative = len(rows) - confirmed
    if tentative and not confirmed:
        return (
            "**Schedule coverage:** "
            f"{tentative} in-window event(s) were verified, but all are tentative "
            "announcements; no confirmed event was found. Treat these dates as "
            "provisional."
        )
    if tentative:
        return (
            "**Schedule coverage:** "
            f"{confirmed} confirmed and {tentative} tentative in-window event(s) "
            "were verified. Tentative dates are marked as such."
        )
    return (
        "**Schedule coverage:** "
        f"{confirmed} confirmed in-window event(s) were verified."
    )


def _offline_fallback(frame: QueryFrame) -> str:
    """Honest no-evidence answer; never a confident unsourced template.

    The old fallback produced topic-shaped advice ("to do X, start by defining
    your goal") even when search had returned nothing. That looks like research
    while containing no evidence. When no source can support an answer, the
    only honest response is to say so.
    """
    from novacontrol.explore.query import sentence_subject

    display = sentence_subject(frame.subject)
    return (
        f"I could not find enough reliable, directly relevant evidence to answer "
        f"the question about {display}. No source met the relevance, freshness "
        "and scheduling requirements, so I am not going to fill the answer with "
        "unrelated material. Try a narrower question, or retry when online search "
        "is available."
    )
