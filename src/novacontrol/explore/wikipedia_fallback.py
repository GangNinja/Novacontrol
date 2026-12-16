"""Wikipedia API fallback for a next-event question.

The HTML Wikipedia page is often blocked to the page reader, while the public
MediaWiki API returns the same article as plain text. For a question shaped
"the next X after <date>", the API search result itself names candidate events;
only a candidate whose title/snippet carries a date at or after the anchor is
read. No event name or date is supplied by this module.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import json
import re
from typing import cast
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.temporal import _explicit_dates

_API = "https://en.wikipedia.org/w/api.php"
_USER_AGENT = "NovaControl-Explore/1.0"


def _get(url: str, timeout: float) -> dict[str, object]:
    request = Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return cast(
            dict[str, object],
            json.loads(response.read(2_000_000).decode("utf-8", errors="replace")),
        )


def _future_title(payload: dict[str, object], anchor: datetime) -> tuple[str, str] | None:
    query = payload.get("query") or {}
    rows = query.get("search") if isinstance(query, dict) else None
    if not isinstance(rows, list):
        return None
    for row in rows:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "")
        snippet = re.sub(r"<[^>]+>", "", str(row.get("snippet") or ""))
        dates = _explicit_dates(f"{title} {snippet}")
        if title and any(when >= anchor for when, _raw in dates):
            return title, str(row.get("timestamp") or "")
    return None


def _extract(payload: dict[str, object]) -> str:
    query = payload.get("query") or {}
    pages = query.get("pages") if isinstance(query, dict) else None
    if not isinstance(pages, dict):
        return ""
    for page in pages.values():
        if isinstance(page, dict):
            text = str(page.get("extract") or "").strip()
            if text:
                return text
    return ""


async def wikipedia_after_source(
    question: str, anchor: datetime, *, timeout: float = 2.0
) -> tuple[ResearchSource, ...]:
    """One plain-text Wikipedia article for the first future event it names."""
    search_url = (
        f"{_API}?action=query&list=search&format=json&srlimit=8"
        f"&srsearch={quote_plus(question)}"
    )
    try:
        search = await asyncio.wait_for(
            asyncio.to_thread(_get, search_url, timeout), timeout=timeout + 0.2
        )
    except Exception:
        return ()
    found = _future_title(search, anchor)
    if found is None:
        return ()
    title, timestamp = found
    extract_url = (
        f"{_API}?action=query&prop=extracts&explaintext=1&format=json"
        f"&titles={quote_plus(title)}"
    )
    try:
        page = await asyncio.wait_for(
            asyncio.to_thread(_get, extract_url, timeout), timeout=timeout + 0.2
        )
    except Exception:
        return ()
    text = _extract(page)
    if not text:
        return ()
    return (
        ResearchSource(
            title=title,
            url=f"https://en.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}",
            snippet=text[:300],
            source_type="wikipedia",
            source_class="reference",
            publisher="wikipedia.org",
            published_at=timestamp,
            content=text,
            retrieved_at=datetime.now(UTC).isoformat(),
        ),
    )
