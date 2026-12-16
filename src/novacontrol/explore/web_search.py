"""Wikipedia search provider for Explore.

The general web search stack lives in providers.py. This module owns the
reference fallback, and its one hard rule: a Wikipedia page may enter the
source pool only when the page itself — its title, or its lead paragraph —
establishes the requested subject.

Why this module is strict. The old provider shipped MediaWiki's search snippet
verbatim. That snippet is cut from anywhere in the article, including "See
also" strips and navigation boxes, so a page about the automotive industry
whose related links mention "Electronics and semiconductor manufacturing
industry in India" was admitted as evidence for a semiconductor question. It
also built article URLs with ``quote_plus``, producing
``/wiki/Automotive+industry+in_India`` — a literal plus sign, not a space.
Both are fixed here by fetching the article's lead extract in the same search
request and validating the title/lead against the question.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.providers import run_http_blocking
from novacontrol.explore.query import (
    _proper_tokens,
    _token,
    is_directly_relevant,
    is_relevant,
    is_wiki_film_result,
    matches_requested_subject,
    subject_anchor_terms,
)

# The Wikipedia fallback is one bounded HTTP call; a 5s socket timeout was
# longer than the whole provider race, so the search was cancelled before it
# could answer. 1.7s fits inside the race's priority grace.
_WIKI_TIMEOUT_SECONDS = 1.7
_WIKI_USER_AGENT = (
    "NovaControlExplore/1.0 (research assistant; contact: local-user@example.invalid)"
)


class _WikiThrottled(Exception):
    """The API asked us to slow down; do not probe more titles."""


async def _fetch_json(url: str) -> Any:
    """Fetch and decode a JSON body off the event loop (``urlopen`` blocks)."""

    def _blocking() -> Any:
        # Wikimedia rejects a bare generic UA with HTTP 429 on this host.
        # A descriptive UA with a contact string is the documented policy.
        request = Request(url, headers={"User-Agent": _WIKI_USER_AGENT, "Accept": "application/json"})
        try:
            with urlopen(request, timeout=_WIKI_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8", errors="replace"))
        except HTTPError as exc:
            if exc.code in (403, 429, 503):
                raise _WikiThrottled(str(exc)) from exc
            raise

    return await run_http_blocking(_blocking)


def wikipedia_url(title: str) -> str:
    """Canonical article URL for a title.

    MediaWiki article paths use underscores for spaces. ``quote_plus`` would
    turn them into ``+``, which is a literal plus in a path — the malformed
    URLs the acceptance campaign found on 70 of 87 sources.
    """
    slug = title.strip().replace(" ", "_")
    return "https://en.wikipedia.org/wiki/" + quote(slug, safe="(),_-.'!")


def _lead_snippet(extract: str, limit: int = 420) -> str:
    """A real lead-paragraph snippet, never a related-links strip."""
    text = " ".join((extract or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    boundary = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if boundary >= 120:
        return cut[: boundary + 1]
    return cut.rsplit(" ", 1)[0] + "…"


def _asks_about_film(query: str) -> bool:
    return bool(re.search(r"\b(film|movie|tv|television|series|actor|actress|director)\b", query, re.IGNORECASE))


def _compact_search_query(topic: str) -> str:
    """The question's searchable core: entities plus distinctive anchors.

    Wikipedia's search ranks a full question poorly when its scaffolding words
    ("what is the difference between") dominate the query: the same RAG question
    returned Gregory Peck and a music glossary, while "RAG fine-tuning"
    returned the retrieval article. This keeps the words that name the subject,
    in the user's order, without any topic-specific rule.
    """
    entities = set(_proper_tokens(topic))
    anchors = set(subject_anchor_terms(topic))
    keep: list[str] = []
    for word in topic.split():
        raw_token = _token(word)
        token = re.sub(r"'s$", "", raw_token).lower()
        if not token:
            continue
        if token in entities or token in anchors:
            keep.append(token)
        elif re.fullmatch(r"(?:19|20)\d{2}", token):
            # Reporting years distinguish the requested edition from a newer
            # report; dropping them searched the wrong year's page.
            keep.append(token)
        elif len(token) == 1 and raw_token.isupper():
            # Short symbols such as "vitamin D" are part of the subject.
            keep.append(token)
        elif 2 <= len(token) <= 5 and raw_token.isupper():
            keep.append(token)
    compact = " ".join(dict.fromkeys(keep)).strip()
    return compact if len(compact.split()) >= 2 else ""


def _admit(query: str, title: str, extract: str, url: str) -> bool:
    """Whether a reference page is evidence for this question.

    Four separate checks, in order of cost:
    1. the page has a real lead (not a stub / empty extract);
    2. a film page is not admitted to a non-film question;
    3. the existing broad + direct relevance gates accept it;
    4. the title or lead establishes a distinctive subject anchor.

    Check 4 is the one the related-links defect needed: the automotive page's
    related links contained every query word, so checks 3 passed; its title and
    lead did not contain the query's distinctive anchor, so check 4 rejects it.
    """
    if not title.strip() or not (extract or "").strip():
        return False
    if is_wiki_film_result(title, extract) and not _asks_about_film(query):
        return False
    if not is_relevant(title, extract, url, query):
        return False
    if not is_directly_relevant(title, extract, url, query):
        return False
    if not matches_requested_subject(title, extract, query):
        return False
    return True


class WikipediaSearchProvider:
    """Search Wikipedia by content, then validate the actual article lead."""

    summary_url = "https://en.wikipedia.org/api/rest_v1/page/summary/"
    search_url = "https://en.wikipedia.org/w/api.php"
    timeout_seconds = 1.8

    async def search(self, query: str, *, limit: int = 6) -> tuple[ResearchSource, ...]:
        try:
            clean = " ".join(query.strip().replace("_", " ").split())
            # Content search FIRST, with the lead extract in the SAME request:
            # one network call returns titles and the prose that must establish
            # the subject. The old implementation returned the search snippet,
            # which is cut from any section (including related links).
            # Compact first for a question-shaped topic; the full wording is
            # the fallback for a phrase whose subject words are not obvious.
            compact = _compact_search_query(clean)
            searches = [compact, clean] if compact and compact.lower() != clean.lower() else [clean]
            for search_query in searches:
                results = await self._search_wiki(
                    search_query, limit=limit, admission_query=clean
                )
                if results:
                    return tuple(results)

            # Then the exact article, which is right for a plain topic name.
            result = await self._fetch_wiki(clean)
            if result:
                return (result,)

            # Last resort: a short prefix may name an article the search missed.
            words = clean.split()
            for n in range(min(len(words), 4), 1, -1):
                candidate = " ".join(words[:n])
                if candidate == clean:
                    continue
                result = await self._fetch_wiki(candidate)
                if result:
                    return (result,)
            return ()
        except _WikiThrottled:
            # A blocked IP does not become unblocked by trying the exact title
            # and three prefixes; returning at once keeps the request deadline
            # for the providers that are still answering.
            return ()
        except Exception:
            return ()

    async def _fetch_wiki(self, title: str) -> ResearchSource | None:
        """The exact article's summary lead, validated like a search result."""
        try:
            url = f"{self.summary_url}{quote(title.strip().replace(' ', '_'), safe='')}"
            data = await _fetch_json(url)

            if data.get("type") == "standard":
                page_title = str(data.get("title", title))
                extract = str(data.get("extract", "") or "")
                # Canonical title URL, not the API's raw link: this is what
                # removes literal '+' path segments and keeps underscores.
                page_url = wikipedia_url(page_title)
                if not _admit(title, page_title, extract, page_url):
                    return None
                return ResearchSource(
                    title=page_title,
                    url=page_url,
                    snippet=_lead_snippet(extract),
                    source_type="wikipedia",
                    snippet_source="lead",
                )
        except _WikiThrottled:
            raise
        except Exception:
            pass
        return None

    async def _search_wiki(
        self, query: str, *, limit: int = 3, admission_query: str | None = None
    ) -> list[ResearchSource]:
        """Search Wikipedia and return only pages whose lead earns admission.

        ``generator=search`` + ``prop=extracts|info`` returns the lead paragraph
        and canonical URL for every hit in one request. That is both cheaper
        than one summary call per result and, crucially, gives the validator the
        page's own prose instead of the search snippet.
        """
        try:
            params = {
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": str(max(1, min(limit, 10))),
                "gsrnamespace": "0",
                "prop": "extracts|info",
                "inprop": "url",
                "exintro": "1",
                "explaintext": "1",
                "exlimit": "max",
                "format": "json",
                "formatversion": "2",
            }
            data = await _fetch_json(f"{self.search_url}?{urlencode(params)}")
            pages = data.get("query", {}).get("pages", [])
            if isinstance(pages, dict):
                # Defensive: older API responses return a pageid-keyed object.
                pages = list(pages.values())
            results: list[ResearchSource] = []
            for item in pages[:limit]:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title", "") or "")
                extract = str(item.get("extract", "") or "")
                page_url = wikipedia_url(title)
                if not _admit(admission_query or query, title, extract, page_url):
                    continue
                results.append(
                    ResearchSource(
                        title=title,
                        url=page_url,
                        snippet=_lead_snippet(extract),
                        source_type="wikipedia",
                        snippet_source="lead",
                    )
                )
            return results
        except _WikiThrottled:
            raise
        except Exception:
            return []
