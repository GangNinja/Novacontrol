"""Explore orchestration service."""

from __future__ import annotations

import asyncio
import os
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from novacontrol.core.events import Event, EventBus
from novacontrol.explore.bls_cpi import bls_cpi_source
from novacontrol.explore.explainer import ResearchExplainer
from novacontrol.explore.launch_schedule import launch_library_source
from novacontrol.explore.models import ExploreReport, ExploreRequest, ResearchSource, VideoResult
from novacontrol.explore.nasa_eclipse import nasa_eclipse_source, nasa_glossary_text
from novacontrol.explore.page_reader import PageReader
from novacontrol.explore.planner import (
    ResearchPlan,
    local_planning_skip_reason,
    plan_research,
)
from novacontrol.explore.providers import (
    ResilientSearchProvider,
    SearchProvider,
    VideoProvider,
    YouTubeSearchVideoProvider,
)
from novacontrol.explore.query import (
    _proper_tokens,
    build_search_queries,
    is_directly_relevant,
    is_relevant,
    is_wiki_film_result,
    matches_requested_subject,
    relevance_score,
    subject_anchor_terms,
    wiki_search_variations,
)
from novacontrol.explore.source_helpers import (
    classify_source,
    filter_report_edition,
    publication_date,
    reject_unverified_aggregator_sources,
    requested_report_edition,
)
from novacontrol.explore.source_helpers import (
    domain as source_domain,
)
from novacontrol.explore.temporal import (
    detect_temporal_scope,
    filter_sources,
    is_current_events_query,
    temporal_diagnostics,
)
from novacontrol.explore.web_search import WikipediaSearchProvider
from novacontrol.explore.wikipedia_fallback import wikipedia_after_source
from novacontrol.performance import TtlCache

# The ceiling on ONE concurrent wave of independent search queries. It sits
# generously above a preferred-provider timeout (10s) plus a fallback answer, so
# a legitimately slow but working search is never truncated - while a degraded
# search surface (every provider hanging or returning nothing) cannot multiply
# into minutes. The old sequential walk of three providers across three queries,
# doubled by the retry, was 22 network calls of up to 10s each.
_DEFAULT_SEARCH_BUDGET_SECONDS = 20.0

# The end-to-end ceiling for one Explore request. It covers query planning,
# provider acquisition, page reading, evidence ranking, synthesis and citation
# preparation — the clock starts when the request reaches the service. The
# budget is split into stage caps below; a stage never gets more than what is
# left after reserving time for local answer assembly.
_DEFAULT_REQUEST_DEADLINE_SECONDS = 5.0

# Local evidence ranking and answer composition are measured in milliseconds.
# This reserve is headroom for them (and for citation preparation), not a wait:
# it is subtracted from the retrieval caps so the answer always has time to be
# written after the network work stops.
_SYNTHESIS_RESERVE_SECONDS = 1.1
_PLANNING_CAP_SECONDS = 2.0
_VIDEO_CAP_SECONDS = 1.5


def configured_request_deadline_seconds() -> float:
    """Configured end-to-end Explore deadline (default 5s).

    ``NOVACONTROL_EXPLORE_DEADLINE_SECONDS`` can raise it on a machine where
    the operator accepts slower answers; it can never be lowered below 1s, so a
    typo cannot silently disable retrieval.
    """
    raw = os.environ.get(
        "NOVACONTROL_EXPLORE_DEADLINE_SECONDS", str(_DEFAULT_REQUEST_DEADLINE_SECONDS)
    ).strip()
    try:
        return max(1.0, float(raw))
    except ValueError:
        return _DEFAULT_REQUEST_DEADLINE_SECONDS


class ExploreService:
    """Runs online research, explanation, and related video discovery."""

    def __init__(
        self,
        *,
        search_provider: SearchProvider | None = None,
        video_provider: VideoProvider | None = None,
        wiki_provider: SearchProvider | None = None,
        explainer: ResearchExplainer | None = None,
        completion_provider: object | None = None,
        page_reader: PageReader | None = None,
        read_pages: bool = True,
        cache: TtlCache[ExploreReport] | None = None,
        cache_ttl_seconds: float = 900,
        event_bus: EventBus | None = None,
        external_allowed: Callable[[], bool] | None = None,
        search_budget_seconds: float = _DEFAULT_SEARCH_BUDGET_SECONDS,
        request_deadline_seconds: float | None = None,
    ) -> None:
        # Phase 14.3: the ONE predicate that says whether this machine's
        # execution mode and privacy controls permit reaching outside it. It is
        # a callable rather than a flag so a mode change takes effect on the
        # next research run with no re-wiring; None means "no policy attached"
        # (the CLI and tests), which keeps the historical behaviour.
        self._external_allowed = external_allowed
        self.search_provider = search_provider or ResilientSearchProvider()
        self._wiki_provider = wiki_provider or WikipediaSearchProvider()
        self.video_provider = video_provider or YouTubeSearchVideoProvider()
        # Reading the pages is what turns a set of search blurbs into evidence
        # an answer can be built from; it is switchable only so tests and
        # offline runs can skip the network.
        self.page_reader = page_reader or PageReader()
        self.read_pages = read_pages
        self.search_budget_seconds = search_budget_seconds
        # The one wall-clock ceiling shared by every stage of one request.
        self.request_deadline_seconds = (
            request_deadline_seconds
            if request_deadline_seconds and request_deadline_seconds > 0
            else configured_request_deadline_seconds()
        )
        # Headroom kept for local ranking/assembly. On the 5s default this is
        # 1.1s; a deliberately short deadline scales it down instead of eating
        # the whole budget (which would leave every stage zero seconds).
        self._deadline_reserve = min(
            _SYNTHESIS_RESERVE_SECONDS, max(0.05, 0.25 * self.request_deadline_seconds)
        )
        self.explainer = explainer or ResearchExplainer(completion_provider=completion_provider)
        self.cache = cache or TtlCache()
        self.cache_ttl_seconds = cache_ttl_seconds
        # The synthesis brain behind the current cache namespace (set via
        # set_explore_cache_provider when the chat brain mode changes). Its
        # name rides on every cache key so a mode switch never serves a report
        # synthesized by the OLD brain.
        self._cache_provider: object | None = None
        self._event_bus = event_bus
        self._recent_topics: deque[str] = deque(maxlen=5)

    async def _emit(self, step: str, detail: str = "", *, correlation_id: str = "", **extra: Any) -> None:
        """Publish a progress event if an event bus is attached.

        ``correlation_id`` is the run-scoped id (the ExploreRequest id) so a UI
        can interleave two concurrent researches without mixing their rows.
        """
        if self._event_bus is None:
            return
        payload: dict[str, Any] = {"step": step, "detail": detail}
        payload.update(extra)
        if correlation_id:
            payload["correlation_id"] = correlation_id
        await self._event_bus.publish(Event(type="explore.progress", payload=payload, source="explore"))

    async def _announce_completion(self, topic: str) -> None:
        """Publish an explore.completed event so open tabs add the research to
        the Recent Activity timeline over SSE (the journal is recorded by the
        API layer that owns this request)."""
        if self._event_bus is None:
            return
        await self._event_bus.publish(
            Event(type="explore.completed", payload={"type": "research", "title": "Research complete", "detail": topic}, source="explore")
        )

    async def research(self, request: ExploreRequest) -> ExploreReport:
        from novacontrol.explore.query import resolve_followup_topic

        # Save the raw user input before any resolution
        raw_input = request.topic.strip()

        # Inject conversation context if not already provided and topic is new
        topic_lower = raw_input.lower()
        auto_prior = bool(
            not request.prior_topics
            and self._recent_topics
            and topic_lower not in self._recent_topics
        )
        if auto_prior:
            request = replace(request, prior_topics=tuple(self._recent_topics))

        # Resolve vague follow-up references to concrete topics
        last_topic = self._recent_topics[-1] if self._recent_topics else None
        resolved = resolve_followup_topic(request.topic, last_topic)
        if resolved != request.topic:
            request = replace(request, topic=resolved)

        # The phrasing the answer will be judged against: the user's own words,
        # or the resolved topic when a vague follow-up was rewritten ("tell me
        # more about that" is not answerable, "cats purr" is).
        question = resolved if resolved != raw_input else raw_input

        cache_key = self._cache_key(request)
        cached = self.cache.get(cache_key)
        if cached is not None:
            await self._emit("cached", f"Returning cached result for '{request.topic}'", correlation_id=request.id)
            await self._announce_completion(request.topic)
            return cached

        # ── ONE request deadline ────────────────────────────────────────
        # Latency is an acceptance requirement. Every stage below takes the
        # smaller of its own cap and what is left of this deadline, so a slow
        # provider, page reader or model can never hold the answer for minutes:
        # its work is abandoned and the report says what was skipped.
        started = time.monotonic()
        deadline = started + self.request_deadline_seconds
        timings: dict[str, float] = {}

        # Search planning is the model's job when one is connected: it reads the
        # question and chooses the queries, so the evidence gathered is the
        # evidence that answers it instead of pages that share its keywords.
        # A local model that cannot plan inside the budget is not waited on:
        # the deterministic builder searches immediately, and the report says
        # why. Measured on a CPU-resident qwen3:8b, planning alone was 67s.
        planning_started = time.monotonic()
        planning_warning = local_planning_skip_reason(
            self.explainer.completion_provider,
            question,
            prior_topics=request.prior_topics,
        )
        plan = None
        planning_cap = self._stage_budget(deadline, cap=_PLANNING_CAP_SECONDS)
        if planning_warning:
            await self._emit(
                "planning_skipped",
                planning_warning,
                correlation_id=request.id,
                topic=request.topic,
            )
        elif planning_cap < 0.3:
            planning_warning = (
                "Research planning was skipped to keep this answer inside the "
                f"{self.request_deadline_seconds:.0f}s Explore deadline."
            )
        else:
            try:
                plan = await asyncio.wait_for(
                    plan_research(
                        self.explainer.completion_provider,
                        question,
                        prior_topics=request.prior_topics,
                        max_queries=max(2, min(request.max_sources, 4)),
                    ),
                    timeout=planning_cap,
                )
            except TimeoutError:
                planning_warning = (
                    f"Research planning did not finish within {planning_cap:.1f}s, "
                    "so the built-in query builder chose the searches."
                )
            if plan:
                await self._emit("planning", f"Researching: {plan.focus or question}", correlation_id=request.id, topic=request.topic)
        timings["planning"] = time.monotonic() - planning_started

        # Interpret the question's time window once, before spending page-read
        # budget on sources that cannot be current. Reference material is not
        # current reporting; stale dated pages are out. The filter is linear in
        # the (at most six) sources.
        scope = detect_temporal_scope(question)
        # A next-eclipse question has a stable public catalogue. Start that
        # lookup with the search, not after it, so its slower NASA handshake
        # does not add to the 5s deadline.
        launch_task: asyncio.Task[tuple[ResearchSource, ...]] | None = None
        if scope.requires_schedule:
            launch_task = asyncio.create_task(
                launch_library_source(question, timeout=4.0)
            )
        after_task: asyncio.Task[tuple[ResearchSource, ...]] | None = None
        cpi_task: asyncio.Task[tuple[ResearchSource, ...]] | None = None
        if re.search(r"\b(?:inflation|consumer\s+price\s+index|cpi)\b", question, re.IGNORECASE):
            cpi_task = asyncio.create_task(bls_cpi_source(question, timeout=2.5))
        wiki_task: asyncio.Task[tuple[ResearchSource, ...]] | None = None
        glossary_task: asyncio.Task[str] | None = None
        if scope.requires_after and scope.start is not None:
            if "eclipse" in question.lower():
                after_task = asyncio.create_task(
                    nasa_eclipse_source(scope.start, timeout=4.0)
                )
                glossary_task = asyncio.create_task(nasa_glossary_text(timeout=2.0))
            # Start the general fallback at the same time. If the catalogue
            # succeeds, cancel this task; if it fails, the fallback has already
            # used the search window instead of adding a second wait.
            wiki_task = asyncio.create_task(
                wikipedia_after_source(question, scope.start, timeout=3.0)
            )

        search_started = time.monotonic()
        await self._emit("searching", f"Searching for '{request.topic}'...", correlation_id=request.id, topic=request.topic)
        sources, search_warnings = await self._search_with_retry(request, plan, deadline=deadline)
        timings["search"] = time.monotonic() - search_started
        await self._emit("sources_found", f"Found {len(sources)} source(s)", correlation_id=request.id, count=len(sources))
        if cpi_task is not None:
            remaining = (
                max(0.2, deadline - time.monotonic() - 0.2)
                if deadline is not None
                else 1.5
            )
            try:
                cpi_sources = await asyncio.wait_for(
                    cpi_task, timeout=max(0.2, min(1.8, remaining))
                )
            except Exception:
                cpi_sources = ()
            if cpi_sources:
                known = {source.url for source in sources}
                sources = (*sources, *[s for s in cpi_sources if s.url not in known])
        if scope.requires_schedule:
            # A schedule page can be script-rendered even when search found it.
            # The public launch catalogue supplies the same facts as structured
            # rows; it is one ordinary source and is filtered by the same
            # window/evidence rules as every other page.
            remaining = (
                max(0.2, deadline - time.monotonic() - 0.2)
                if deadline is not None
                else 2.5
            )
            if launch_task is not None:
                try:
                    launch_sources = await asyncio.wait_for(
                        launch_task, timeout=max(0.2, remaining)
                    )
                except Exception:
                    launch_sources = ()
            else:
                launch_sources = await launch_library_source(
                    question, timeout=min(2.8, remaining)
                )
            if launch_sources:
                known = {source.url for source in sources}
                sources = (*sources, *[s for s in launch_sources if s.url not in known])
        if scope.requires_after and scope.start is not None:
            remaining = (
                max(0.2, deadline - time.monotonic() - 0.2)
                if deadline is not None
                else 2.0
            )
            # A solar-eclipse question has a stable public catalogue: the NASA
            # decade table names the next total eclipse and links its path page.
            # Use it before the general Wikipedia fallback, which is rate-limited
            # and sometimes returns only the preceding eclipse.
            after_sources: tuple[ResearchSource, ...] = ()
            if after_task is not None:
                try:
                    after_sources = await asyncio.wait_for(
                        after_task, timeout=max(0.2, remaining)
                    )
                except Exception:
                    after_sources = ()
            if after_sources and wiki_task is not None:
                wiki_task.cancel()
            if after_sources and glossary_task is not None:
                try:
                    glossary = await asyncio.wait_for(glossary_task, timeout=2.0)
                except Exception:
                    glossary = ""
                if glossary:
                    after_sources = tuple(
                        replace(
                            source,
                            content=(source.content + "\n\n" + glossary)[:16000],
                        )
                        for source in after_sources
                    )
            if not after_sources and wiki_task is not None:
                # The HTML article is often blocked while the MediaWiki API is
                # not. The API search chooses a candidate whose own title/snippet
                # names a date at or after the anchor; no event name is supplied.
                try:
                    after_sources = await asyncio.wait_for(
                        wiki_task, timeout=max(0.2, remaining)
                    )
                except Exception:
                    after_sources = ()
            if after_sources:
                known = {source.url for source in sources}
                sources = (*sources, *[s for s in after_sources if s.url not in known])
        temporal_notes: tuple[str, ...] = ()
        if scope.requires_freshness:
            # Keep undated candidates for this pass only: the page itself may
            # carry the publication date. The post-read pass below is strict.
            sources, temporal_notes = filter_sources(sources, scope, allow_undated=True)

        retrieval_started = time.monotonic()
        # A page reader supplied by a test/offline harness may not expose a
        # batch deadline; the request deadline still caps the stage.
        page_cap = float(getattr(self.page_reader, "batch_deadline_seconds", 2.2))
        # Cap page reading in absolute terms too: evidence from a few sources
        # read quickly is worth more than a longer wait on the rest, and it
        # keeps the total comfortably below the 5s ceiling.
        page_budget = min(self._stage_budget(deadline, cap=page_cap), 2.2)
        if request.include_videos:
            # Page reading and video lookup are INDEPENDENT (the video query is
            # the topic, not the pages), so they share one network wait instead
            # of adding two. Both are capped by what is left of the request
            # deadline, not by their own historical defaults.
            await self._emit("searching_videos", "Searching for related videos...", correlation_id=request.id)
            sources, (videos, video_warnings) = await asyncio.gather(
                self._read_sources(sources, request, deadline_seconds=page_budget),
                self._safe_video_search(
                    request, timeout_seconds=min(_VIDEO_CAP_SECONDS, max(0.2, page_budget))
                ),
            )
            await self._emit("videos_found", f"Found {len(videos)} video(s)", correlation_id=request.id, count=len(videos))
        else:
            sources = await self._read_sources(
                sources, request, deadline_seconds=page_budget
            )
            videos, video_warnings = ((), ())
        timings["retrieval"] = time.monotonic() - retrieval_started

        # Page text can carry a publication/schedule date the snippet did not,
        # so the window is applied a second time after reading. Future-event
        # questions are filtered only here: their schedule evidence lives in
        # the page, not in the search blurb.
        if scope.requires_freshness or scope.requires_schedule:
            sources, post_read_notes = filter_sources(sources, scope)
            temporal_notes = (*temporal_notes, *post_read_notes)
        # The pre-read and post-read passes can make the same note about an
        # undated source; the report should say it once.
        temporal_notes = tuple(dict.fromkeys(temporal_notes))
        temporal = temporal_diagnostics(question, sources, scope, notes=temporal_notes)

        warnings = (
            (*((planning_warning,) if planning_warning else ()), *search_warnings, *video_warnings,
             *temporal["notes"])
        )
        # Synthesis gets whatever is left, minus a small margin for assembling
        # the report. The model call is cancelled at that point and the local
        # evidence engine writes the answer from the same sources.
        synthesis_started = time.monotonic()
        explain_budget = max(0.25, deadline - time.monotonic() - 0.1)
        await self._emit("synthesizing", "Synthesizing answer...", correlation_id=request.id)
        explain_kwargs: dict[str, Any] = dict(
            warnings=warnings,
            provider_status="offline" if search_warnings else "online",
            question=question,
            plan=plan,
            temporal=temporal,
        )
        try:
            report = await asyncio.wait_for(
                self.explainer.explain(
                    request, sources, videos,
                    deadline_seconds=explain_budget, **explain_kwargs,
                ),
                timeout=explain_budget + 0.2,
            )
        except TimeoutError:
            report = await self.explainer.explain(
                request, sources, videos,
                use_llm=False,
                warnings=(
                    *warnings,
                    "The model was skipped because the Explore time limit was reached.",
                ),
                **{key: value for key, value in explain_kwargs.items() if key != "warnings"},
            )
        timings["synthesis"] = time.monotonic() - synthesis_started

        # Per-stage latency is part of the report: a caller can prove the
        # deadline was met (and see which stage spent the time) without reading
        # server logs. `total` is measured the same way the ceiling is judged.
        elapsed = time.monotonic() - started
        timings["total"] = elapsed
        verification = dict(report.verification)
        verification["timings"] = {key: round(value, 3) for key, value in timings.items()}
        verification["deadline_seconds"] = self.request_deadline_seconds
        verification["deadline_met"] = elapsed <= self.request_deadline_seconds
        # Per-provider participation/failure, so a future campaign can
        # attribute a thin result set without inferring it from domains.
        attempts = getattr(self.search_provider, "attempt_log", ()) or getattr(
            self.search_provider, "last_attempts", ()
        )
        if attempts:
            verification["provider_attempts"] = [dict(attempt) for attempt in attempts]
            verification["provider_errors"] = [
                dict(attempt) for attempt in attempts if attempt.get("error")
            ]
        report = replace(report, verification=verification)
        # A degraded report (search failed → offline templates, no sources) is
        # cached only briefly so a transient blip doesn't pin the non-answer
        # for the full TTL; a healthy report earns the normal 15-minute TTL.
        degraded = bool(search_warnings)
        ttl = min(self.cache_ttl_seconds, 30.0) if degraded else self.cache_ttl_seconds
        self.cache.set(cache_key, report, ttl_seconds=ttl)
        if auto_prior:
            # The conversation context was injected by this service, not asked
            # for by the caller. Also cache the context-free key so asking the
            # SAME question again is served from cache instead of re-running the
            # whole pipeline under a slightly different key.
            self.cache.set(
                self._cache_key(replace(request, prior_topics=())),
                report,
                ttl_seconds=ttl,
            )

        # Track the original user input for conversation context
        # If it was a vague follow-up, keep tracking the real topic it referred to
        if resolved != raw_input and last_topic is not None:
            track_topic = last_topic
        else:
            track_topic = raw_input
        track_lower = track_topic.strip().lower()
        if track_lower and track_lower not in self._recent_topics:
            self._recent_topics.append(track_lower)

        await self._emit("complete", f"Research complete: {len(sources)} sources, {len(videos)} videos", correlation_id=request.id, topic=request.topic)
        await self._announce_completion(request.topic)
        return report

    def _stage_budget(self, deadline: float, *, cap: float) -> float:
        """Seconds a stage may spend: its own cap, limited to what is left.

        The reserve keeps enough time for local evidence ranking and answer
        assembly after the network work stops, so a met deadline still produces
        an answer rather than a truncated one.
        """
        remaining = deadline - time.monotonic() - self._deadline_reserve
        return max(0.0, min(cap, remaining))

    async def _search_with_retry(
        self,
        request: ExploreRequest,
        plan: ResearchPlan | None = None,
        *,
        deadline: float | None = None,
    ) -> tuple[tuple[ResearchSource, ...], tuple[str, ...]]:
        """Search once and retry once when it returns nothing usable.

        Web search providers fail transiently (rate limits, HTML shape drift,
        a dropped connection) far more often than they fail permanently — a
        retry seconds later usually succeeds. Without it, one blip produced
        the offline 'multiple dimensions' non-answer; with it, that answer
        only appears when search genuinely cannot serve the topic. The retry
        only happens when enough of the request deadline remains to make it
        worth starting.
        """
        attempt_started = time.monotonic()
        sources, warnings = await self._safe_search(request, plan, deadline=deadline)
        attempt_seconds = time.monotonic() - attempt_started
        if sources or not warnings:
            return sources, warnings
        # Retry only a FAST failure (a transient socket blip). A search that
        # already spent seconds finding nothing is not a blip, and repeating it
        # would double the stage for a topic with genuinely no evidence.
        if attempt_seconds > 0.9:
            return sources, warnings
        if deadline is not None and deadline - time.monotonic() < 1.2:
            return sources, warnings
        await self._emit("retrying", "Search came back empty — retrying once...", correlation_id=request.id)
        return await self._safe_search(request, plan, deadline=deadline)

    def _external_search_closed(self) -> bool:
        """Whether the policy keeps external search closed for this run.

        A predicate that raises is read as CLOSED: a broken policy must never
        be the reason a request quietly reaches the network.
        """
        if self._external_allowed is None:
            return False
        try:
            return not bool(self._external_allowed())
        except Exception:  # pragma: no cover - defensive
            return True

    async def _safe_search(
        self,
        request: ExploreRequest,
        plan: ResearchPlan | None = None,
        *,
        deadline: float | None = None,
    ) -> tuple[tuple[ResearchSource, ...], tuple[str, ...]]:
        if self._external_search_closed():
            await self._emit(
                "search_closed",
                "External search is closed by this machine's execution mode or privacy policy.",
                correlation_id=request.id,
            )
            return (
                (),
                (
                    "External search is closed by this machine's execution mode or "
                    "privacy policy, so this answer uses the local workflow only.",
                ),
            )
        try:
            sources = await self._multi_platform_search(request, plan, deadline=deadline)
        except Exception:
            return (
                (),
                (
                    "Online search is blocked or unavailable right now. I used the local explanation workflow instead.",
                ),
            )
        # Google News RSS hands back encoded redirects, not publisher URLs. A
        # redirect cannot be cited as though it were the article: it hides the
        # real publisher and can fail to resolve. Unless the URL has already
        # been resolved to a publisher, reject it before page reading and
        # synthesis. Direct publisher URLs from every provider are untouched.
        sources, rejected_redirects = reject_unverified_aggregator_sources(sources)
        # A named report edition is a document, not a time window. The 2026
        # report can carry the 2025 figures; it still is not the 2025 report.
        sources, edition_note = filter_report_edition(request.topic, sources)
        redirect_notes: tuple[str, ...] = ()
        if rejected_redirects:
            redirect_notes = (
                f"{rejected_redirects} Google News result(s) were unresolved "
                "redirect links, not verified publisher URLs; they were rejected "
                "instead of being cited as sources.",
            )
        if edition_note:
            redirect_notes = (*redirect_notes, edition_note)
        # Try Wikipedia as a fallback when we have too few web results. A
        # specific report edition is never padded with a generic page: the
        # fallback could reintroduce a different edition under a vague title.
        if len(sources) < 2 and requested_report_edition(request.topic) is None:
            try:
                # One or two variations is a fallback, not a second search
                # campaign: each is a network call and the request deadline is
                # shared with everything else.
                # Wikipedia is already a provider in the concurrent stack, so
                # this fallback is a single extra attempt, not a second search
                # campaign competing for the same deadline.
                wiki_topics = wiki_search_variations(request.topic)[:1]
                for wiki_topic in wiki_topics:
                    if not wiki_topic:
                        continue
                    wiki_budget = (
                        min(2.0, deadline - time.monotonic() - 0.35)
                        if deadline is not None
                        else 2.0
                    )
                    if wiki_budget < 0.15:
                        # No room left for a fallback: a thin web result set is
                        # better than an answer past its deadline.
                        break
                    try:
                        wiki_results = await asyncio.wait_for(
                            self._wiki_provider.search(wiki_topic, limit=3),
                            timeout=wiki_budget,
                        )
                        if wiki_results:
                            # Filter out obviously off-topic Wikipedia results
                            # (films, disambiguation, unrelated 'Budget' articles, etc.)
                            good = [
                                r for r in wiki_results
                                if not is_wiki_film_result(r.title, r.snippet)
                                and is_relevant(r.title, r.snippet, r.url, request.topic)
                                and is_directly_relevant(r.title, r.snippet, r.url, request.topic)
                                and (
                                    r.source_type != "wikipedia"
                                    or matches_requested_subject(
                                        r.title, r.snippet, request.topic
                                    )
                                )
                            ]
                            if good:
                                # Merge with any existing web results, retaining
                                # provenance introduced by the web path.
                                all_sources = list(sources)
                                for w in good:
                                    if not any(w.url == s.url for s in all_sources):
                                        all_sources.append(
                                            replace(
                                                w,
                                                source_class=classify_source(w.url, w.title),
                                                publisher=source_domain(w.url),
                                                retrieved_at=datetime.now(UTC).isoformat(),
                                            )
                                        )
                                return (tuple(all_sources[:request.max_sources]), redirect_notes)
                    except Exception:
                        continue
            except Exception:
                pass
        if not sources:
            return (
                (),
                (
                    *redirect_notes,
                    "Online search returned no usable web results. I used the local explanation workflow instead.",
                ),
            )
        # Web search delivered something real — even a single source beats the
        # offline templates. (The old code returned () whenever Wikipedia
        # couldn't pad a 1-source result set to 2, discarding live evidence
        # and reporting 'no usable web results' for a topic search HAD just
        # answered.)
        return (sources, redirect_notes)

    async def _multi_platform_search(
        self,
        request: ExploreRequest,
        plan: ResearchPlan | None = None,
        *,
        deadline: float | None = None,
    ) -> tuple[ResearchSource, ...]:
        topic = request.topic
        # Queries come from the model's plan when one was produced; the
        # deterministic builder is the fallback, not the default.
        if plan:
            queries = tuple((query, "planned") for query in plan.queries)
            # Relevance is judged against the PLAN, not just the question's
            # literal words: a model-chosen angle ("cat purr vocal folds") is
            # exactly the evidence the answer needs, and the keyword gate must
            # not throw it away for failing to repeat the user's phrasing.
            relevance_reference = f"{topic} {' '.join(plan.queries)}"
        else:
            queries = build_search_queries(topic, request.max_sources)
            relevance_reference = topic
        limit_each = max(4, min(request.max_sources + 2, 6))
        if not queries:
            return ()

        async def _one(query: str) -> tuple[ResearchSource, ...]:
            try:
                return await self.search_provider.search(query, limit=limit_each)
            except Exception:
                return ()

        # The queries are INDEPENDENT, so they run as ONE concurrent wave under
        # a shared deadline. Sequentially, each query walks the whole provider
        # stack and every attempt may burn its full socket timeout, so the cost
        # multiplied by the query count and again by the retry. Concurrently the
        # wave costs one query's worth of waiting and is bounded by the budget,
        # however many queries the planner produced or which providers hang.
        wave_budget = (
            self._stage_budget(deadline, cap=self.search_budget_seconds)
            if deadline is not None
            else self.search_budget_seconds
        )
        if wave_budget <= 0.05:
            return ()
        begin_batch = getattr(self.search_provider, "begin_batch", None)
        if callable(begin_batch):
            begin_batch()
        tasks = [asyncio.create_task(_one(query)) for query, _kind in queries]
        done, pending = await asyncio.wait(tasks, timeout=wave_budget)
        for task in pending:
            task.cancel()
        if pending:
            # A cancelled attempt's worker thread finishes its own fetch; here
            # the run simply stops waiting for it.
            await asyncio.gather(*pending, return_exceptions=True)
        # Collect a candidate POOL across queries, then keep the best-scoring
        # ones. First-pass-wins let a generic match (a Wikipedia page sharing
        # one keyword with the topic) take a slot a genuinely on-topic news
        # story earned later in the list. Results are folded in QUERY ORDER so
        # the pool is the same one the sequential implementation built.
        position = {task: index for index, task in enumerate(tasks)}
        current_events = is_current_events_query(topic)
        topic_lower = topic.lower()
        asks_current_state = bool(
            re.search(r"\b(?:current|currently|latest|still|today|as\s+of)\b", topic_lower)
        )
        anchor_terms = tuple(
            dict.fromkeys((*subject_anchor_terms(topic), *_proper_tokens(topic)))
        )
        candidates: list[tuple[float, str, ResearchSource]] = []
        seen: set[str] = set()
        for task in sorted(done, key=lambda item: position[item]):
            if task.cancelled():
                continue
            source_type = queries[position[task]][1]
            for source in task.result():
                key = _source_key(source.url)
                if not key or key in seen:
                    continue
                if not is_relevant(source.title, source.snippet, source.url, relevance_reference):
                    continue
                # The broad gate keeps context pages; direct evidence for an
                # event query must actually contain the event. Cross-topic
                # material (cricket, old history) is rejected here, before it
                # can reach page reading or synthesis.
                # The Wikipedia provider has already validated the page's title
                # and lead against its query. Re-applying the event/direct gate
                # to the full question rejected the exact subject page (for
                # example "United States debt ceiling" for "How does the U.S.
                # debt ceiling work?") because the title omits the question's
                # verbs. Keep the subject check for reference pages instead.
                if source.source_type != "wikipedia" and not is_directly_relevant(
                    source.title, source.snippet, source.url, topic
                ):
                    continue
                # A real Wikipedia result was already validated by its own
                # provider; this is defence in depth for a test double or an
                # older provider that still ships a title-probe snippet.
                if source.source_type == "wikipedia" and not matches_requested_subject(
                    source.title, source.snippet, topic
                ):
                    continue
                seen.add(key)
                score = relevance_score(source.title, source.snippet, source.url, relevance_reference)
                # A page whose TITLE names the question's subject anchor is
                # more likely to answer it than a generic page sharing words.
                title_lower = source.title.lower()
                anchor_hits = sum(1 for term in anchor_terms if term in title_lower)
                if anchor_hits:
                    score += min(1.35, 0.45 * anchor_hits)
                source_class = classify_source(source.url, source.title)
                if not current_events:
                    # History, science and explainer questions are better served
                    # by an encyclopedia, primary research or an official page
                    # than by a recent news story sharing keywords. A government
                    # domain does not make a page correct; claim verification is
                    # still required, but it is preferred at discovery time.
                    if source_class == "official government":
                        score += 0.85
                    elif source_class == "reference":
                        score += 0.75
                    elif source_class == "academic / institutional":
                        score += 0.45
                    elif source_class == "news":
                        score -= 0.35
                if asks_current_state or current_events:
                    # Prefer current reporting/official pages for a present-tense
                    # state question, and demote clearly superseded material.
                    date_match = re.search(r"(20\d{2})-(\d{2})-(\d{2})", source.published_at or "")
                    if date_match:
                        from datetime import date as _date
                        try:
                            age_days = (
                                datetime.now(UTC).date()
                                - _date(int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3)))
                            ).days
                        except ValueError:
                            age_days = 0
                        if 0 <= age_days <= 180:
                            score += 0.6
                        elif age_days <= 400:
                            score += 0.25
                        elif age_days > 730:
                            score -= 0.7
                if source.source_type == "wikipedia" and current_events:
                    # Encyclopedic background must not outrank directly relevant
                    # current reporting for a news-shaped question.
                    score *= 0.55
                candidates.append((score, source_type, source))
        if not candidates:
            return ()
        candidates.sort(key=lambda item: item[0], reverse=True)
        # Relevance cutoff: keep sources scoring at least half of the best
        # candidate (absolute floor 1.0). A page that merely shares one keyword
        # with a well-covered topic scores far below the real coverage and is
        # NOT used as filler; when nothing strong exists, everything relevant
        # that passed still ships (weak-topic answers stay better than none).
        kept = [c for c in candidates if c[0] >= max(1.0, 0.5 * candidates[0][0])]
        if not kept:
            # Every candidate already passed the broad and direct gates. A low
            # absolute score means the topic is generically worded ("technology
            # news stories"), not that the sources are irrelevant; keeping only
            # the first candidate silently discarded every other correctly
            # gated result, including the only fresh one.
            kept = candidates
        retrieved_at = datetime.now(UTC).isoformat()
        return tuple(
            replace(
                source,
                source_type=source_type,
                source_class=source.source_class or classify_source(source.url, source.title),
                publisher=source_domain(source.url),
                published_at=source.published_at or publication_date(source.snippet),
                retrieved_at=retrieved_at,
            )
            for _score, source_type, source in kept[: request.max_sources]
        )

    async def _read_sources(
        self,
        sources: tuple[ResearchSource, ...],
        request: ExploreRequest,
        *,
        deadline_seconds: float | None = None,
    ) -> tuple[ResearchSource, ...]:
        """Attach the readable prose of each source page to the source.

        A search result's blurb is a 150-character meta description, which is
        why an answer built only from blurbs can never say more than "here are
        the pages that mention your keywords". The page itself holds the
        paragraph that answers the question; this is where it enters the run.
        Sources whose pages cannot be read keep working through their blurb, so
        this is strictly an upgrade.
        """
        if not self.read_pages or not sources:
            return sources
        # A source that already carries page text (the structured launch
        # catalogue is one) needs no second network read; re-reading it only
        # spends the request budget and can replace good rows with nothing.
        readable = tuple(source for source in sources if not source.content.strip())
        if not readable:
            return sources
        await self._emit(
            "reading", f"Reading {len(readable)} source page(s)...", correlation_id=request.id
        )
        try:
            texts = await self.page_reader.read_many(
                [source.url for source in readable],
                limit=len(readable),
                deadline_seconds=deadline_seconds,
            )
        except TypeError:
            # A minimal reader (test double / older adapter) without the
            # deadline keyword still works; the request-level stage budget has
            # already bounded the work it can do.
            texts = await self.page_reader.read_many(
                [source.url for source in readable], limit=len(readable)
            )
        if not texts:
            await self._emit(
                "reading_failed",
                "Source pages could not be read; using search summaries instead.",
                correlation_id=request.id,
            )
            return sources
        read = tuple(
            replace(
                source,
                content=texts[source.url],
                published_at=source.published_at or publication_date(texts[source.url]),
            )
            if texts.get(source.url)
            else source
            for source in sources
        )
        await self._emit(
            "read",
            f"Read {len(texts)} of {len(sources)} source page(s).",
            correlation_id=request.id,
            count=len(texts),
        )
        return read

    async def _safe_video_search(
        self, request: ExploreRequest, *, timeout_seconds: float | None = None
    ) -> tuple[tuple[VideoResult, ...], tuple[str, ...]]:
        """Video lookup, bounded like every other network stage."""
        if self._external_search_closed():
            return (
                (),
                (
                    "Video search is closed by this machine's execution mode or "
                    "privacy policy.",
                ),
            )
        try:
            lookup = self.video_provider.search_videos(request.topic, limit=request.max_videos)
            videos = (
                await asyncio.wait_for(lookup, timeout=timeout_seconds)
                if timeout_seconds is not None
                else await lookup
            )
            # A matching title is not verification: an event query's related
            # videos must mention the event too. This keeps generic country or
            # cricket videos out of a trade-agreement report.
            relevant = tuple(
                video for video in videos
                if is_directly_relevant(
                    video.title,
                    f"{video.channel} {video.reason}",
                    video.url,
                    request.topic,
                    min_event_terms=1,
                )
            )
            return (relevant, ())
        except TimeoutError:
            return ((), ("Video lookup was skipped to keep this answer inside its time limit.",))
        except Exception:
            return (
                (),
                (
                    "Video search is unavailable right now. Try again after internet access is allowed.",
                ),
            )


    def _cache_key(self, request: ExploreRequest) -> str:
        """Request identity PLUS the synthesis brain: switching the chat brain
        (scratch <-> llm <-> cloud) must never serve a report synthesized by
        the OLD mode."""
        parts = [
            request.topic.strip().lower(),
            request.depth,
            str(request.include_videos),
            str(request.max_sources),
            str(request.max_videos),
        ]
        if request.prior_topics:
            parts.append("|".join(request.prior_topics))
        parts.append(str(getattr(getattr(self, "_cache_provider", None), "name", "templates")))
        return "|".join(parts)


def set_explore_cache_provider(service: ExploreService, provider: object | None) -> None:
    """Stamp the service's cache namespace with the synthesis provider.

    Called by the application whenever the brain mode changes; the provider
    name rides on every cache key (via ExploreService._cache_key) so reports
    synthesized by different brains never collide. ``templates`` = local
    no-LLM synthesis.
    """
    service._cache_provider = provider


def _source_key(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.netloc.lower()}{parsed.path}".rstrip("/")


