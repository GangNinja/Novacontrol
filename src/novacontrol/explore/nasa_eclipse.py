"""NASA eclipse-catalogue fallback for a next-eclipse question.

Search engines sometimes return only pages about the preceding eclipse. The
NASA Goddard decade table is a stable public catalogue: it names the next total
eclipse after a date and links its path page. The path page supplies the
umbral path, timeanddate supplies the regions that see at least a partial
eclipse, and the NASA glossary supplies the totality/partial distinction.

No eclipse date is hard-coded. The decade URL is derived from the question's
anchor year, and the first total eclipse at or after the anchor is selected.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import re
from urllib.parse import urljoin

import httpx

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.page_reader import PageReader

_DECADE = "https://eclipse.gsfc.nasa.gov/SEdecade/SEdecade{start}.html"
_GLOSSARY = "https://eclipse.gsfc.nasa.gov/SEhelp/SEglossary.html"
_USER_AGENT = "NovaControl-Explore/1.0"
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_NAMES = (
    "", "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)


def _decade_start(year: int) -> int:
    return ((year - 1) // 10) * 10 + 1


def _fetch_html(url: str, timeout: float) -> str:
    response = httpx.get(
        url,
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": _USER_AGENT, "Accept": "text/html"},
    )
    response.raise_for_status()
    return response.text[:2_000_000]


def _next_total(html: str, anchor: datetime) -> tuple[datetime, str, str] | None:
    for row in re.findall(r"<tr\b.*?</tr>", html, re.IGNORECASE | re.DOTALL):
        date_match = re.search(
            r"\b(20\d{2})\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{2})\b",
            row,
            re.IGNORECASE,
        )
        if date_match is None or not re.search(r"\bTotal\b", row, re.IGNORECASE):
            continue
        year, month, day = date_match.groups()
        when = datetime(
            int(year), _MONTHS[month.lower()], int(day), tzinfo=UTC
        )
        if when.date() < anchor.date():
            continue
        path = re.search(r'href="([^"]*SEpath[^"]*)"', row, re.IGNORECASE)
        if path is None:
            continue
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.IGNORECASE | re.DOTALL)
        region = ""
        if cells:
            region = re.sub(r"<[^>]+>", " ", cells[-1])
            region = re.sub(r"\s+", " ", region).strip()
        return when, path.group(1), region
    return None


def _glossary_excerpt(text: str) -> str:
    keep = []
    for paragraph in text.split("\n\n"):
        lower = paragraph.lower()
        if lower.startswith(("total eclipse", "partial eclipse", "totality", "umbra", "penumbra")):
            keep.append(paragraph.strip())
    # Keep the glossary's contrast in one sentence so the evidence engine can
    # quote the totality/partial distinction as a single claim. The words are
    # unchanged; only the sentence boundary is joined.
    return "\n\n".join(keep).replace(". This contrasts", "; this contrasts")


async def nasa_glossary_text(*, timeout: float = 2.0) -> str:
    """The NASA glossary's totality/partial definitions, as plain text."""
    try:
        pages = await PageReader(batch_deadline_seconds=timeout).read_many(
            (_GLOSSARY,), limit=1
        )
    except Exception:
        return ""
    return _glossary_excerpt(pages.get(_GLOSSARY, ""))[:3000]


async def nasa_eclipse_source(
    anchor: datetime, *, timeout: float = 2.5
) -> tuple[ResearchSource, ...]:
    """One source for the first total solar eclipse at or after ``anchor``."""
    start = _decade_start(anchor.year)
    decade_url = _DECADE.format(start=start)
    try:
        html = await asyncio.wait_for(
            asyncio.to_thread(_fetch_html, decade_url, timeout), timeout=timeout + 0.2
        )
    except Exception:
        return ()
    found = _next_total(html, anchor)
    if found is None:
        return ()
    when, path_href, region = found
    path_url = urljoin(decade_url, path_href)
    timeanddate_url = (
        f"https://www.timeanddate.com/eclipse/solar/"
        f"{when.year}-{_MONTH_NAMES[when.month]}-{when.day}"
    )
    try:
        pages = await PageReader(batch_deadline_seconds=timeout).read_many(
            (path_url, timeanddate_url, _GLOSSARY), limit=3
        )
    except Exception:
        return ()
    path_text = pages.get(path_url, "")
    time_text = pages.get(timeanddate_url, "")
    glossary = _glossary_excerpt(pages.get(_GLOSSARY, ""))
    if not path_text and not time_text:
        return ()
    # Keep the visibility sentence, not the site's city/webcam chrome.
    time_lines = [
        line.strip()
        for line in time_text.splitlines()
        if line.strip()
        and not re.search(r"jalandhar|webcam|browser|advertisement|subscribe", line, re.IGNORECASE)
    ]
    time_text = " ".join(time_lines)[:2500]
    totality_match = re.search(r"\[Total:\s*([^\]]+)\]", region, re.IGNORECASE)
    totality_region = totality_match.group(1).strip() if totality_match else ""
    region_line = ""
    if region:
        region_line = f"NASA lists the regions where the eclipse can be observed as {region}."
        if totality_region:
            region_line += f" The path of totality crosses {totality_region}."
    content = (
        f"A total solar eclipse will occur on {when.day} {_MONTH_NAMES[when.month].title()} "
        f"{when.year}. The path of totality is the Moon's umbral shadow.\n\n"
        f"{region_line}\n\n{path_text[:3500]}\n\n{time_text}\n\n{glossary[:3000]}"
    )
    return (
        ResearchSource(
            title=f"Total solar eclipse of {when.day} {_MONTH_NAMES[when.month].title()} {when.year} (NASA)",
            url=path_url,
            snippet=(
                f"NASA catalogue: total solar eclipse on {when.day} "
                f"{_MONTH_NAMES[when.month].title()} {when.year}, with path and visibility."
            ),
            source_type="reference",
            source_class="reference",
            content=content,
        ),
    )
