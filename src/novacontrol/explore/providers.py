"""Online research providers for Explore."""

from __future__ import annotations

import asyncio
import base64
import json
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from html import unescape
from html.parser import HTMLParser
from typing import Any, Protocol, cast, runtime_checkable
from urllib.parse import parse_qs, quote_plus, unquote, urlencode, urlparse
from urllib.request import Request, urlopen

from novacontrol.explore.models import ResearchSource, VideoResult
from novacontrol.explore.source_helpers import is_unverified_aggregator_url
from novacontrol.performance import TtlCache

# One provider attempt may spend at most this long on the socket. It is a
# per-operation ceiling, not the request ceiling: the service's search wave
# bounds the WHOLE wave (see ExploreService).
_SEARCH_TIMEOUT_SECONDS = 4.0

# How long one provider is given before it is abandoned for this query. Every
# provider is asked CONCURRENTLY, so this is the worst case for the whole
# provider stack, not the cost of each surface in turn. Measured on this
# machine, DuckDuckGo Lite answers in 1.0-1.3s, so 2.5s leaves ample headroom.
_DEFAULT_PROVIDER_TIMEOUT_SECONDS = 2.8

# A repeated search inside this window is served from memory. The Explore
# report cache already covers exact repeat questions; this also covers the
# same query arriving from a follow-up, a benchmark run, or a retried request.
_DEFAULT_SEARCH_CACHE_TTL_SECONDS = 300.0

# How long a lower-priority provider's usable answer may be held back waiting
# for a higher-priority one. DuckDuckGo is preferred, but when it is throttled
# (it returns an empty page rather than an error) waiting its full timeout for
# nothing costs the whole retrieval budget. After this grace, a real result
# from Bing/Google is used; if DuckDuckGo finishes first, it still wins.
#
# The grace must cover an ordinary DuckDuckGo answer (~0.9-1.5s measured),
# not only a throttled empty page. At 0.6s a fast, low-value Google News RSS
# set could end the race before DuckDuckGo's six relevant pages arrived; the
# live Python/Java question then reported zero sources. 1.6s keeps the race
# below the 1.8s provider timeout while giving the preferred surface time to
# answer.
_DEFAULT_PRIORITY_GRACE_SECONDS = 2.5

# Hosts that show up in a search engine's own page chrome (cookie/consent
# links, its video vertical, a vendor's help centre). A result set dominated
# by these is a PARSER FAILURE on a bot page, not search results, and must not
# be treated as evidence.
# A provider that answered 403/429/503 is being rate-limited. Re-asking it on the
# very next query does not help, deepens the block, and spends the request
# deadline on a request that is known to fail. The cooldown is PROCESS-WIDE (the
# app has one Explore service, and a block is a property of this host's IP), so
# it is keyed by provider class rather than by instance.
_PROVIDER_COOLDOWNS: dict[str, float] = {}
# A 120 s blanket cooldown turned one 429 into a six-question outage in shared
# mode. A 30 s pause is long enough to let a per-IP burst limit reset between
# sequential questions and short enough that a single throttle does not decide
# the rest of the run. 403/503 are blocked/challenge pages, not burst limits,
# and get a longer pause.
_PROVIDER_COOLDOWN_SECONDS = 30.0
_PROVIDER_LONG_COOLDOWN_SECONDS = 60.0
# Two consecutive provider-specific hard failures (broken parsing/connection
# errors, not timeouts or empty answers) open the circuit briefly. This stops a
# dead or challenged surface from costing every query in a run; it is a circuit
# breaker, not a permanent removal.
_PROVIDER_FAILURE_COOLDOWN_SECONDS = 15.0
_PROVIDER_EMPTY_COOLDOWN_SECONDS = 8.0
_PROVIDER_FAILURES: dict[str, int] = {}
_PROVIDER_EMPTY_RESULTS: dict[str, int] = {}
_THROTTLE_MARKERS = ("403", "429", "503", "Too Many Requests", "Forbidden")
_DESCRIPTIVE_UA = (
    "NovaControlExplore/1.0 (research assistant; contact: local-user@example.invalid)"
)


def _provider_name(provider: object) -> str:
    return type(provider).__name__


def _provider_cooling(name: str) -> bool:
    return _PROVIDER_COOLDOWNS.get(name, 0.0) > time.monotonic()


def _cool_provider(name: str, error: str = "") -> None:
    seconds = (
        _PROVIDER_LONG_COOLDOWN_SECONDS
        if any(marker in error for marker in ("403", "503", "Forbidden"))
        else _PROVIDER_COOLDOWN_SECONDS
    )
    _PROVIDER_COOLDOWNS[name] = time.monotonic() + seconds


def _note_provider_failure(name: str, error: str) -> None:
    """Open the circuit only for repeated, provider-specific failures.

    A timeout or an empty answer for one query is not proof that a surface is
    unavailable: every provider timing out together is a local/network stall,
    and opening all circuits then turned a two-second blip into several empty
    answers. Rate-limit/block responses and broken parse pages are provider
    specific and do open the circuit; other hard exceptions open it after two.
    """
    if error in {"empty result set", "cancelled after priority grace"} or error.startswith(
        "TimeoutError"
    ):
        return
    if any(marker in error for marker in ("403", "503", "Forbidden", "429", "Too Many Requests")):
        _cool_provider(name, error)
        _PROVIDER_FAILURES[name] = 0
        return
    count = _PROVIDER_FAILURES.get(name, 0) + 1
    _PROVIDER_FAILURES[name] = count
    if count >= 2:
        _PROVIDER_COOLDOWNS[name] = time.monotonic() + _PROVIDER_FAILURE_COOLDOWN_SECONDS
        _PROVIDER_FAILURES[name] = 0


def _note_provider_success(name: str) -> None:
    _PROVIDER_FAILURES.pop(name, None)


_CHROME_HOST_TOKENS = (
    "google.", "youtube.", "microsoft.com", "support.google", "vercel.com",
    "v0.app", "bing.com", "duckduckgo.com",
)


def _is_chrome_result(result: ResearchSource) -> bool:
    """True when a parsed 'result' is really page chrome or a bare host."""
    title = result.title.strip().lower()
    parsed = urlparse(result.url)
    host = parsed.netloc.lower().replace("www.", "")
    if host == "news.google.com":
        # Google News RSS article links are real results, not page chrome.
        return False
    if "wikipedia.org" in host:
        # A one-word article title ("Malaria") is a real reference result.
        return False
    if not title or " " not in title:
        return True
    # Breadcrumb separators only appear in navigation links ("site › section",
    # "site � page"), never in an article headline. This is what a Bing bot
    # page parses into, and it must not outrank a real result set.
    if any(mark in title for mark in ("\u203a", "\ufffd", "\u00b7")):
        return True
    if any(token in host for token in _CHROME_HOST_TOKENS):
        return True
    # A title that is just the site name ("google.co.in", "youtube.com › feed")
    # is navigation, not a headline.
    if title.startswith(host) and len(title) <= len(host) + 12:
        return True
    if parsed.path in ("", "/"):
        return True
    return False


def _is_junk_result_set(results: tuple[ResearchSource, ...]) -> bool:
    """A provider answer whose majority is chrome rather than results."""
    if not results:
        return False
    junk = sum(1 for result in results if _is_chrome_result(result))
    return junk * 2 >= len(results)


# One Explore wave asks several providers for several queries at once. The
# default asyncio thread pool has only a handful of workers on a small machine,
# so 4 queries x 7 blocking provider calls queued behind each other and timed
# out before their socket even started. A dedicated, bounded pool gives every
# in-flight HTTP call its own worker; the provider race still bounds how long
# any of them is awaited.
_HTTP_EXECUTOR = ThreadPoolExecutor(max_workers=48, thread_name_prefix="explore-http")


async def run_http_blocking(function: Any, *args: Any) -> Any:
    """Run one blocking HTTP call on Explore's bounded worker pool."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(_HTTP_EXECUTOR, function, *args)


async def _fetch_text(
    url: str, *, headers: dict[str, str], timeout: float = _SEARCH_TIMEOUT_SECONDS
) -> str:
    """Fetch a page body WITHOUT blocking the event loop.

    ``urlopen`` is blocking. Called directly from an ``async def`` it freezes
    every other task in the process for as long as the socket takes — one
    Explore run stalled the whole server (chat, SSE, other requests) for
    seconds at a time. The blocking read therefore happens on Explore's own
    worker pool.
    """

    def _blocking() -> str:
        request = Request(url, headers=dict(headers))
        with urlopen(request, timeout=timeout) as response:
            # `urlopen` is untyped, so the decoded body is annotated here: the
            # helper promises a str, and mypy strict refuses to launder Any.
            body = response.read().decode("utf-8", errors="replace")
            return cast(str, body)

    return cast(str, await run_http_blocking(_blocking))


@runtime_checkable
class SearchProvider(Protocol):
    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        """Search online sources."""


@runtime_checkable
class VideoProvider(Protocol):
    async def search_videos(self, query: str, *, limit: int = 5) -> tuple[VideoResult, ...]:
        """Search related videos."""


class DuckDuckGoLiteSearchProvider:
    """Standard-library web search provider using DuckDuckGo Lite HTML."""

    endpoint = "https://lite.duckduckgo.com/lite/"
    timeout_seconds = 2.0

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        url = f"{self.endpoint}?q={quote_plus(query)}"
        html = await _fetch_text(url, headers={"User-Agent": "Mozilla/5.0"})
        parser = _DuckDuckGoLiteParser(limit=limit)
        parser.feed(html)
        return parser.results()


class BingSearchProvider:
    """Fallback standard-library web search provider using Bing HTML."""

    endpoint = "https://www.bing.com/search"
    timeout_seconds = 1.8

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        url = f"{self.endpoint}?q={quote_plus(query)}"
        html = await _fetch_text(
            url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        parser = _BingSearchParser(limit=limit)
        parser.feed(html)
        return parser.results()


class GoogleSearchProvider:
    """Web search provider using Google HTML scraping."""

    endpoint = "https://www.google.com/search"
    timeout_seconds = 1.6

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        url = f"{self.endpoint}?q={quote_plus(query)}&num={limit}"
        html = await _fetch_text(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        })
        parser = _GoogleSearchParser(limit=limit)
        parser.feed(html)
        return parser.results()


class BingNewsRssSearchProvider:
    """Keyless news search via Bing's RSS surface.

    Bing's HTML page is a consent/bot shell on this host, but the same query
    with ``format=RSS`` returns publisher links. Those links are wrapped in a
    Bing click URL; the real publisher URL is decoded before the result enters
    the pool, so no aggregator redirect is cited.
    """

    endpoint = "https://www.bing.com/news/search"
    timeout_seconds = 2.1

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        url = f"{self.endpoint}?q={quote_plus(query)}&format=RSS"
        xml = await _fetch_text(url, headers={"User-Agent": "Mozilla/5.0"})
        parser = _GoogleNewsRssParser(limit=limit)
        parser.feed(xml)
        return parser.results()


class GoogleNewsRssSearchProvider:
    """Free, keyless news search via Google News RSS.

    The HTML search surfaces are rate-limited and change shape; the RSS feed
    answers a query with recent articles (title, link, date) and stays
    available. It is the reliable acquisition surface for current events, and
    its results go through the same relevance gate as every other provider.
    """

    endpoint = "https://news.google.com/rss/search"
    timeout_seconds = 1.8

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        url = (
            f"{self.endpoint}?q={quote_plus(query)}"
            "&hl=en-IN&gl=IN&ceid=IN:en"
        )
        xml = await _fetch_text(url, headers={"User-Agent": "Mozilla/5.0"})
        parser = _GoogleNewsRssParser(limit=limit)
        parser.feed(xml)
        return parser.results()


class _GoogleNewsRssParser(HTMLParser):
    """Minimal RSS reader: item title/link/description/pubDate."""

    def __init__(self, *, limit: int) -> None:
        super().__init__()
        self.limit = limit
        self._in_item = False
        self._field = ""
        self._text: list[str] = []
        self._title = ""
        self._link = ""
        self._description = ""
        self._published = ""
        self._results: list[ResearchSource] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "item":
            self._in_item = True
            self._reset_item()
        elif self._in_item and tag in ("title", "link", "description", "pubdate"):
            self._field = tag
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._field:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "item":
            self._finish_item()
        elif self._field and tag == self._field:
            value = " ".join("".join(self._text).split())
            if self._field == "title":
                self._title = value
            elif self._field == "link":
                self._link = value
            elif self._field == "description":
                self._description = value
            else:
                self._published = value
            self._field = ""
            self._text = []

    def _reset_item(self) -> None:
        self._title = self._link = self._description = self._published = ""
        self._field = ""
        self._text = []

    def _finish_item(self) -> None:
        self._in_item = False
        title = unescape(re.sub(r"\s+-\s+[^-]{2,60}$", "", self._title)).strip()
        snippet = unescape(re.sub(r"<[^>]+>", " ", self._description))
        snippet = " ".join(snippet.split())
        link = _decode_aggregator_url(self._link)
        if title and link and len(self._results) < self.limit:
            self._results.append(
                ResearchSource(
                    title=title,
                    url=link,
                    snippet=snippet[:400],
                    source_type="news",
                    # The RSS item carries the publication date; discarding it
                    # was why no report could ever prove a story was current.
                    published_at=self._published.strip(),
                    snippet_source="rss",
                )
            )
        self._reset_item()

    def results(self) -> tuple[ResearchSource, ...]:
        return tuple(self._results[: self.limit])


class OpenAlexSearchProvider:
    """Keyless scholarly search via the OpenAlex API.

    OpenAlex returns titles, abstracts and publication dates for published
    research without an API key. It gives evidence questions (systematic
    reviews, trials, technical standards) a primary-literature surface that the
    scraped web pages do not provide reliably.
    """

    endpoint = "https://api.openalex.org/works"
    timeout_seconds = 2.4

    @staticmethod
    def _abstract_text(record: dict[str, Any]) -> str:
        inverted = record.get("abstract_inverted_index")
        if not isinstance(inverted, dict) or not inverted:
            return ""
        positions: dict[int, str] = {}
        for word, indexes in inverted.items():
            if not isinstance(indexes, list):
                continue
            for position in indexes:
                if isinstance(position, int):
                    positions[position] = str(word)
        if not positions:
            return ""
        text = " ".join(positions[index] for index in sorted(positions))
        if len(text) > 650:
            cut = text[:650]
            boundary = cut.rfind(". ")
            text = cut[: boundary + 1] if boundary >= 180 else cut.rsplit(" ", 1)[0] + "…"
        return text

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        words = query.split()
        research_cue = re.search(
            r"\b(?:systematic|meta-analysis|meta\s+analysis|randomi[sz]ed|trial|trials|"
            r"study|studies|research|evidence|clinical|review|journal|preprint|"
            r"literature|cohort|patients?|treatment|efficacy|safety)\b",
            query,
            re.IGNORECASE,
        )
        if (
            not words
            or len(words) > 20
            or not research_cue
            or query.rstrip().endswith("?")
            or words[0].lower() in {
                "how", "what", "why", "when", "where", "which", "who",
                "is", "are", "was", "were", "does", "do", "did", "can",
            }
        ):
            return ()
        params = {
            "search": " ".join(words[:16]),
            "per-page": str(max(1, min(limit, 4))),
            "select": "id,doi,display_name,publication_date,primary_location,abstract_inverted_index",
            "mailto": "local-user@example.invalid",
        }
        url = f"{self.endpoint}?{urlencode(params)}"
        body = await _fetch_text(
            url,
            headers={"User-Agent": _DESCRIPTIVE_UA, "Accept": "application/json"},
            timeout=min(self.timeout_seconds, _SEARCH_TIMEOUT_SECONDS),
        )
        data = json.loads(body)
        results: list[ResearchSource] = []
        for record in data.get("results", [])[:limit]:
            if not isinstance(record, dict):
                continue
            title = " ".join(str(record.get("display_name") or "").split())
            if not title:
                continue
            doi = str(record.get("doi") or "")
            location = record.get("primary_location") or {}
            landing = str(location.get("landing_page_url") or "") if isinstance(location, dict) else ""
            url = doi or landing or str(record.get("id") or "")
            if not url.startswith("http"):
                continue
            abstract = self._abstract_text(record)
            results.append(
                ResearchSource(
                    title=title,
                    url=url,
                    snippet=abstract or title,
                    source_type="academic",
                    source_class="academic / institutional",
                    publisher="OpenAlex",
                    published_at=str(record.get("publication_date") or ""),
                    snippet_source="abstract" if abstract else "title",
                )
            )
        return tuple(results)


def _default_providers() -> tuple[SearchProvider, ...]:
    """The production provider stack, in preference order.

    DuckDuckGo Lite is the best general surface when it answers, then Bing,
    then the keyless Google News feed (reliable for current events), then
    Bing News RSS, Google HTML, Wikipedia's content search, and finally the
    OpenAlex scholarly API. All surfaces are asked concurrently; relevance and
    authority decide the evidence set, and an empty or challenged surface is
    recorded as a failure rather than treated as a successful search.
    """
    from novacontrol.explore.web_search import WikipediaSearchProvider

    return (
        DuckDuckGoLiteSearchProvider(),
        BingSearchProvider(),
        GoogleNewsRssSearchProvider(),
        BingNewsRssSearchProvider(),
        GoogleSearchProvider(),
        WikipediaSearchProvider(),
        OpenAlexSearchProvider(),
    )


class ResilientSearchProvider:
    """Ask every web search provider at once; return the best usable result set.

    The previous implementation walked the providers SEQUENTIALLY, so one
    hanging or blocked surface held the request for its full socket timeout
    before the next provider was even tried — three providers at 10s each made
    a single search query cost 30s, and the service paid that per query. Now
    all providers are asked concurrently under one short per-provider timeout.
    Priority still decides the winner: DuckDuckGo's results are preferred over
    Bing's over Google's, and a lower-priority provider is used only once every
    higher-priority one has finished without a usable result set.

    A short TTL cache serves a repeated identical query (a follow-up, a retried
    request, a benchmark pass) without touching the network again.
    """

    def __init__(
        self,
        providers: tuple[SearchProvider, ...] | None = None,
        *,
        provider_timeout_seconds: float = _DEFAULT_PROVIDER_TIMEOUT_SECONDS,
        priority_grace_seconds: float = _DEFAULT_PRIORITY_GRACE_SECONDS,
        cache_ttl_seconds: float = _DEFAULT_SEARCH_CACHE_TTL_SECONDS,
        cache: TtlCache[tuple[ResearchSource, ...]] | None = None,
    ) -> None:
        self.providers = providers or _default_providers()
        self.provider_timeout_seconds = max(0.1, provider_timeout_seconds)
        self.priority_grace_seconds = max(0.0, priority_grace_seconds)
        self.cache_ttl_seconds = cache_ttl_seconds
        self.cache = cache or TtlCache()
        # Per-provider outcome of the last search, for diagnostics/tracing.
        self.last_attempts: tuple[dict[str, Any], ...] = ()
        # Aggregated across the concurrent query wave (each query overwrites
        # last_attempts otherwise), so failures from all queries stay visible.
        self.attempt_log: list[dict[str, Any]] = []

    def begin_batch(self) -> None:
        self.attempt_log.clear()

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        key = f"{query.strip().lower()}|{limit}"
        cached = self.cache.get(key)
        if cached is not None:
            self.last_attempts = ({"query": query, "cached": True, "results": len(cached)},)
            return cached

        started = time.perf_counter()
        deadline = started + self.provider_timeout_seconds
        now = time.monotonic()

        async def _attempt(provider: SearchProvider) -> tuple[tuple[ResearchSource, ...], str]:
            name = _provider_name(provider)
            own_timeout = float(
                getattr(provider, "timeout_seconds", None) or self.provider_timeout_seconds
            )
            own_timeout = max(0.3, min(own_timeout, self.provider_timeout_seconds))
            last_error = ""
            retried = False
            for attempt in range(2):
                remaining = deadline - time.perf_counter()
                if remaining <= 0.05:
                    break
                try:
                    results = await asyncio.wait_for(
                        provider.search(query, limit=limit),
                        timeout=min(own_timeout, remaining),
                    )
                    if _is_junk_result_set(results):
                        # A bot/consent page parsed as results. Report it as a
                        # failed attempt so the race falls through instead of
                        # shipping navigation chrome as evidence.
                        last_error = "Search page returned site chrome, not results"
                        _note_provider_failure(name, last_error)
                        break
                    # Google News RSS returns encoded redirects, not publisher
                    # URLs. A set of them cannot be cited and must not mask a
                    # lower-priority provider's direct publisher pages.
                    direct = tuple(
                        source for source in results
                        if not is_unverified_aggregator_url(source.url)
                    )
                    if results and not direct:
                        last_error = "Search returned only unresolved aggregator redirects"
                        _note_provider_failure(name, last_error)
                        break
                    if not direct:
                        last_error = "empty result set"
                        break
                    _note_provider_success(name)
                    suffix = " (retried once)" if retried else ""
                    return direct, suffix
                except (TimeoutError, asyncio.TimeoutError):
                    # The concurrent fallback providers are the retry path for a
                    # timeout. Re-running the same slow socket inside the same
                    # query doubled the cost and never beat the deadline.
                    last_error = f"TimeoutError: provider exceeded {own_timeout:.1f}s"
                    break
                except Exception as exc:  # provider/network error
                    detail = f"{type(exc).__name__}: {exc}"
                    last_error = detail
                    transient = any(
                        marker in detail
                        for marker in ("Connection", "URLError", "500", "502", "504", "RemoteDisconnected")
                    )
                    if (
                        attempt == 0
                        and transient
                        and deadline - time.perf_counter() > 0.5
                    ):
                        retried = True
                        await asyncio.sleep(0.12 + random.uniform(0.0, 0.12))
                        continue
                    _note_provider_failure(name, detail)
                    break
            suffix = " (retried once)" if retried else ""
            return (), f"{last_error}{suffix}" if last_error else "no attempt completed"

        live: list[tuple[int, SearchProvider]] = []
        skipped: dict[int, tuple[tuple[ResearchSource, ...], str, float]] = {}
        for index, provider in enumerate(self.providers):
            name = _provider_name(provider)
            if _provider_cooling(name):
                left = max(0.0, _PROVIDER_COOLDOWNS.get(name, 0.0) - now)
                skipped[index] = ((), f"circuit open: cooling down ({left:.0f}s left)", 0.0)
            else:
                live.append((index, provider))
        if not live:
            # Every surface is cooling down after failures. Do not spend the
            # deadline re-asking; report the open circuits and return empty.
            self._record(query, skipped, cache_hit=False)
            return ()
        tasks = {
            index: asyncio.create_task(_attempt(provider))
            for index, provider in live
        }
        finished: dict[int, tuple[tuple[ResearchSource, ...], str, float]] = dict(skipped)
        pending: set[asyncio.Task[tuple[tuple[ResearchSource, ...], str]]] = set(tasks.values())

        while pending:
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                break
            wait_timeout = remaining
            if any(results for results, _error, _seconds in finished.values()):
                # A usable set already exists: wake at the grace deadline so a
                # hanging sibling cannot extend the wait to its full timeout.
                grace_left = self.priority_grace_seconds - (time.perf_counter() - started)
                if grace_left <= 0:
                    break
                wait_timeout = min(wait_timeout, grace_left)
            done, pending = await asyncio.wait(
                pending, timeout=wait_timeout, return_when=asyncio.FIRST_COMPLETED
            )
            if not done:
                break
            for index, task in tasks.items():
                if task in done and index not in finished and not task.cancelled():
                    try:
                        results, error = task.result()
                    except Exception as exc:  # defensive: task should not raise
                        results, error = (), f"{type(exc).__name__}: {exc}"
                    finished[index] = (results, error, time.perf_counter() - started)
            if not pending:
                break
            if (
                time.perf_counter() - started >= self.priority_grace_seconds
                and any(results for results, _error, _seconds in finished.values())
            ):
                break

        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        # Cancelled providers stay visible in diagnostics. They were abandoned
        # for latency after the priority grace, not silently successful.
        canceled_error = "cancelled after priority grace"
        for index, task in tasks.items():
            if index not in finished:
                finished[index] = ((), canceled_error, time.perf_counter() - started)

        self._record(query, finished, cache_hit=False)
        merged: list[ResearchSource] = []
        seen_urls: set[str] = set()
        for index in sorted(finished):
            results, _error, _seconds = finished[index]
            for result in results:
                url_key = result.url.rstrip("/").lower()
                if not url_key or url_key in seen_urls:
                    continue
                seen_urls.add(url_key)
                merged.append(result)
        if merged:
            self.cache.set(key, tuple(merged), ttl_seconds=self.cache_ttl_seconds)
            return tuple(merged)
        return ()

    def _record(
        self,
        query: str,
        finished: dict[int, tuple[tuple[ResearchSource, ...], str, float]],
        *,
        cache_hit: bool,
    ) -> None:
        rows = tuple(
            {
                "query": query,
                "provider": type(self.providers[index]).__name__,
                "seconds": round(seconds, 3),
                "results": len(results),
                "error": error,
                "cached": cache_hit,
            }
            for index, (results, error, seconds) in sorted(finished.items())
        )
        self.last_attempts = rows
        self.attempt_log.extend(rows)
        if len(self.attempt_log) > 120:
            del self.attempt_log[: len(self.attempt_log) - 120]


class YouTubeSearchVideoProvider:
    """Video provider that returns YouTube search result links for a topic."""

    async def search_videos(self, query: str, *, limit: int = 5) -> tuple[VideoResult, ...]:
        search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        try:
            html = await _fetch_text(
                search_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=_SEARCH_TIMEOUT_SECONDS
            )
            videos = _extract_youtube_videos(html, limit=limit)
            if videos:
                return videos
        except Exception:
            pass
        return (
            VideoResult(
                title=f"Search YouTube for {query}",
                url=search_url,
                channel="YouTube",
                reason="Open this result to choose current videos related to the topic.",
            ),
        )[:limit]


class _DuckDuckGoLiteParser(HTMLParser):
    def __init__(self, *, limit: int) -> None:
        super().__init__()
        self.limit = limit
        self._in_link = False
        self._in_snippet = False
        self._current_href = ""
        self._current_text: list[str] = []
        self._snippet_text: list[str] = []
        self._results: list[ResearchSource] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name: value or "" for name, value in attrs}
        if tag == "td" and "result-snippet" in attrs_dict.get("class", ""):
            self._in_snippet = True
            self._snippet_text = []
            return
        if tag != "a":
            return
        href = attrs_dict.get("href", "")
        if "uddg=" in href or href.startswith("http"):
            self._in_link = True
            self._current_href = href
            self._current_text = []

    def handle_data(self, data: str) -> None:
        if self._in_link:
            self._current_text.append(data)
        if self._in_snippet:
            self._snippet_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "td" and self._in_snippet:
            snippet = " ".join(" ".join(self._snippet_text).split())
            if snippet and self._results:
                self._results[-1] = replace(self._results[-1], snippet=snippet)
            self._in_snippet = False
            self._snippet_text = []
            return
        if tag != "a" or not self._in_link:
            return
        title = " ".join(" ".join(self._current_text).split())
        url = _clean_url(self._current_href)
        if title and url and _is_usable_result(title, url) and not _is_duplicate(url, self._results):
            self._results.append(ResearchSource(title=title, url=url))
        self._in_link = False
        self._current_href = ""
        self._current_text = []

    def results(self) -> tuple[ResearchSource, ...]:
        return tuple(self._results[: self.limit])


class _BingSearchParser(HTMLParser):
    def __init__(self, *, limit: int) -> None:
        super().__init__()
        self.limit = limit
        self._in_result = False
        self._result_depth = 0
        self._in_title = False
        self._in_snippet = False
        self._href = ""
        self._title_text: list[str] = []
        self._snippet_text: list[str] = []
        self._results: list[ResearchSource] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name: value or "" for name, value in attrs}
        classes = attrs_dict.get("class", "")
        if tag == "li" and "b_algo" in classes:
            self._in_result = True
            self._result_depth = 1
            self._href = ""
            self._title_text = []
            self._snippet_text = []
            return
        if not self._in_result:
            return
        self._result_depth += 1
        if tag == "a" and not self._href:
            href = attrs_dict.get("href", "")
            if href:
                self._href = href
                self._in_title = True
        elif tag == "p":
            self._in_snippet = True

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_text.append(data)
        elif self._in_snippet:
            self._snippet_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_result:
            return
        if tag == "a":
            self._in_title = False
        elif tag == "p":
            self._in_snippet = False
        self._result_depth -= 1
        if tag == "li" and self._result_depth <= 0:
            self._finish_result()

    def _finish_result(self) -> None:
        title = _clean_html_text(" ".join(self._title_text))
        url = _clean_url(self._href)
        snippet = _clean_html_text(" ".join(self._snippet_text))
        if title and url and _is_usable_result(title, url) and not _is_duplicate(url, self._results):
            self._results.append(ResearchSource(title=title, url=url, snippet=snippet))
        self._in_result = False
        self._result_depth = 0
        self._in_title = False
        self._in_snippet = False
        self._href = ""
        self._title_text = []
        self._snippet_text = []

    def results(self) -> tuple[ResearchSource, ...]:
        return tuple(self._results[: self.limit])


class _GoogleSearchParser(HTMLParser):
    """Parser for Google search results HTML."""

    def __init__(self, *, limit: int) -> None:
        super().__init__()
        self.limit = limit
        self._in_link = False
        self._in_snippet_div = False
        self._href = ""
        self._title_text: list[str] = []
        self._snippet_text: list[str] = []
        self._results: list[ResearchSource] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {name: value or "" for name, value in attrs}
        classes = attrs_dict.get("class", "")

        # Detect result links - Google wraps titles in <a> tags with /url?q= format
        if tag == "a":
            href = attrs_dict.get("href", "")
            if "/url?q=" in href or (href.startswith("http") and "google" not in href.lower()):
                if not self._in_link:
                    self._in_link = True
                    self._href = href
                    self._title_text = []
                    self._snippet_text = []

        # Detect snippet containers
        if tag == "div" and any(cls in classes for cls in ("VwiC3b", "IsZvec", "s3v9rd")):
            self._in_snippet_div = True
            self._snippet_text = []

        if self._in_link or self._in_snippet_div:
            self._depth += 1

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if not text:
            return
        if self._in_link:
            self._title_text.append(text)
        if self._in_snippet_div:
            self._snippet_text.append(text)

    def handle_endtag(self, tag: str) -> None:
        if self._depth > 0:
            self._depth -= 1

        if tag == "a" and self._in_link and self._depth <= 0:
            self._finish_link()

        if tag == "div" and self._in_snippet_div and self._depth <= 0:
            self._finish_snippet()

    def _finish_link(self) -> None:
        title = _clean_html_text(" ".join(self._title_text))
        url = _clean_url(self._href)
        if title and url and _is_usable_result(title, url) and not _is_duplicate(url, self._results):
            self._results.append(ResearchSource(title=title, url=url))
        self._in_link = False
        self._href = ""
        self._title_text = []

    def _finish_snippet(self) -> None:
        snippet = _clean_html_text(" ".join(self._snippet_text))
        if snippet and self._results:
            last = self._results[-1]
            if not last.snippet:
                self._results[-1] = replace(last, snippet=snippet)
        self._in_snippet_div = False
        self._snippet_text = []

    def results(self) -> tuple[ResearchSource, ...]:
        return tuple(self._results[: self.limit])


def _decode_aggregator_url(value: str) -> str:
    """Unwrap a Bing News RSS click URL to the publisher URL it names.

    Google News RSS uses an opaque encoded article id that cannot be resolved
    without another network call; those stay wrapped and are rejected by the
    existing unresolved-aggregator filter. Bing's wrapper carries the direct
    URL in its query string, so it can be unwrapped without inventing a link.
    """
    parsed = urlparse(value)
    host = parsed.netloc.lower().replace("www.", "")
    if host == "bing.com" and parsed.path.startswith("/news/apiclick"):
        target = parse_qs(parsed.query).get("url", [""])[0]
        if target:
            return unquote(target)
    return value


def _clean_url(value: str) -> str:
    parsed = urlparse(value)
    query = parse_qs(parsed.query)
    if "uddg" in query:
        return unquote(query["uddg"][0])
    if "q" in query and parsed.netloc.endswith("google.com"):
        return unquote(query["q"][0])
    if parsed.netloc.endswith("bing.com") and parsed.path == "/ck/a":
        # Bing HTML-encodes ampersands, so keys become 'amp;u' instead of 'u'
        u_param = query.get("u", query.get("amp;u", []))
        if u_param:
            decoded = _decode_bing_url(u_param[0])
            if decoded:
                return decoded
    return value


def _decode_bing_url(value: str) -> str:
    payload = value[2:] if value.startswith("a1") else value
    padding = "=" * (-len(payload) % 4)
    try:
        decoded = base64.urlsafe_b64decode(f"{payload}{padding}").decode("utf-8", errors="replace")
    except Exception:
        return ""
    return decoded if decoded.startswith(("http://", "https://")) else ""


def _clean_html_text(value: str) -> str:
    return " ".join(unescape(value).split())


def _is_duplicate(url: str, results: list[ResearchSource]) -> bool:
    return any(result.url == url for result in results)


def _is_usable_result(title: str, url: str) -> bool:
    parsed = urlparse(url)
    lower_title = title.strip().lower()
    if lower_title in {"more info", "ad", "ads"}:
        return False
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path in {"/y.js", "/duckduckgo-help-pages/company/ads-by-microsoft-on-duckduckgo-private-search/"}:
        return False
    return True


def _youtube_thumbnail_from_url(url: str) -> str:
    parsed = urlparse(url)
    video_id = ""
    if parsed.netloc.endswith("youtube.com"):
        video_id = parse_qs(parsed.query).get("v", [""])[0]
    elif parsed.netloc.endswith("youtu.be"):
        video_id = parsed.path.strip("/")
    if not video_id:
        return ""
    return f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"


def _extract_youtube_videos(html: str, *, limit: int) -> tuple[VideoResult, ...]:
    marker = "var ytInitialData ="
    start = html.find(marker)
    if start == -1:
        start = html.find("ytInitialData")
    if start == -1:
        return ()
    json_text = _extract_json_object(html, html.find("{", start))
    if not json_text:
        return ()
    try:
        payload = json.loads(json_text)
    except json.JSONDecodeError:
        return ()
    results: list[VideoResult] = []
    for renderer in _walk_video_renderers(payload):
        video_id = str(renderer.get("videoId", ""))
        title = _runs_text(renderer.get("title", {}))
        if not video_id or not title:
            continue
        url = f"https://www.youtube.com/watch?v={video_id}"
        thumbnail = _thumbnail(renderer) or _youtube_thumbnail_from_url(url)
        video = VideoResult(
            title=title,
            url=url,
            channel=_runs_text(renderer.get("ownerText", {})),
            duration=_duration(renderer),
            reason="Current YouTube result for this topic.",
            thumbnail_url=thumbnail,
        )
        if all(existing.url != video.url for existing in results):
            results.append(video)
        if len(results) >= limit:
            break
    return tuple(results)


def _extract_json_object(text: str, start: int) -> str:
    if start < 0:
        return ""
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return ""


def _walk_video_renderers(value: object) -> tuple[dict[str, object], ...]:
    found: list[dict[str, object]] = []
    if isinstance(value, dict):
        renderer = value.get("videoRenderer")
        if isinstance(renderer, dict):
            found.append(renderer)
        for child in value.values():
            found.extend(_walk_video_renderers(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_walk_video_renderers(child))
    return tuple(found)


def _runs_text(value: object) -> str:
    if not isinstance(value, dict):
        return ""
    if value.get("simpleText"):
        return str(value["simpleText"])
    runs = value.get("runs")
    if isinstance(runs, list):
        return " ".join(str(run.get("text", "")) for run in runs if isinstance(run, dict)).strip()
    return ""


def _thumbnail(renderer: dict[str, object]) -> str:
    thumbnail = renderer.get("thumbnail", {})
    if not isinstance(thumbnail, dict):
        return ""
    thumbnails = thumbnail.get("thumbnails", [])
    if not isinstance(thumbnails, list) or not thumbnails:
        return ""
    candidate = thumbnails[-1]
    if not isinstance(candidate, dict):
        return ""
    return re.sub(r"&amp;", "&", str(candidate.get("url", "")))


def _duration(renderer: dict[str, object]) -> str:
    length_text = renderer.get("lengthText", {})
    return _runs_text(length_text)


# ────────────────────────────────────────────────────────────
# Trending research topics (daily world updates)
# ────────────────────────────────────────────────────────────

class _RssHeadlineParser(HTMLParser):
    """Minimal RSS reader: <item><title>/<pubDate> pairs from a news feed."""

    def __init__(self) -> None:
        super().__init__()
        self._in_item = False
        self._in_title = False
        self._in_date = False
        self._text: list[str] = []
        self.headlines: list[tuple[str, str]] = []  # (title, pubDate)
        self._title = ""
        self._date = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "item":
            self._in_item = True
            self._title = ""
        elif self._in_item and tag == "title":
            self._in_title = True
            self._text = []
        elif self._in_item and tag == "pubdate":
            self._in_date = True
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._in_title or self._in_date:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title" and self._in_title:
            self._title = " ".join("".join(self._text).split())
            self._in_title = False
        elif tag == "pubdate" and self._in_date:
            self._in_date = False
        elif tag == "item" and self._in_item:
            self._in_item = False
            if self._title:
                self.headlines.append((self._title, self._date))
            self._date = ""


def _news_feed_url(edition: str) -> str:
    """Google News RSS top-stories URL for a home-country edition.

    ``edition`` is an ISO-ish country code ("us", "in", "gb"); unknown codes
    fall back to the US edition rather than erroring.
    """
    code = (edition or "us").strip().lower() or "us"
    supported = {"us": ("en-US", "US", "US:en"), "in": ("en-IN", "IN", "IN:en"), "gb": ("en-GB", "GB", "GB:en")}
    hl, gl, ceid = supported.get(code, supported["us"])
    return f"https://news.google.com/rss?hl={hl}&gl={gl}&ceid={ceid}"


def fetch_trending_headlines(*, edition: str = "us", timeout: int = 8) -> tuple[str, ...]:
    """Live top-story headlines from Google News RSS (standard library only).

    Returns clean headline strings (publisher suffix stripped). Empty tuple on
    any failure — callers own the fallback, network problems must never raise
    into the API layer.
    """
    url = _news_feed_url(edition)
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=timeout) as response:
            xml = response.read().decode("utf-8", errors="replace")
    except Exception:
        return ()
    parser = _RssHeadlineParser()
    try:
        parser.feed(xml)
    except Exception:
        return ()
    titles: list[str] = []
    for title, _date in parser.headlines:
        # Google News appends " - Publisher"; the research topic is the story.
        cleaned = re.sub(r"\s+-\s+[^-]{2,40}$", "", title).strip()
        cleaned = unescape(cleaned)
        if len(cleaned) >= 8:
            titles.append(cleaned)
    return tuple(titles)
