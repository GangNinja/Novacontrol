"""Official BLS CPI observations for a dated US inflation question.

Search pages often show the current month's table even when the question asks
for a past month, and the page reader cannot read a PDF release. The BLS public
API is a stable, keyless catalogue of the same CPI series. This adapter turns
the requested month's observations into one ordinary source; the normal
temporal, relevance and evidence rules still decide what reaches the answer.

No figure is stored here. Values are read from the requested month and the same
month one year earlier, and the annual change is calculated from those values.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import json
import re
from urllib.request import Request, urlopen

from novacontrol.explore.models import ResearchSource

_API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH_YEAR = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_SERIES = {
    "all items": "CUUR0000SA0",
    "food": "CUUR0000SAF1",
    "energy": "CUUR0000SA0E",
    "shelter": "CUUR0000SAH1",
}


def _target(question: str) -> tuple[int, int, str] | None:
    text = " ".join(question.split())
    if not re.search(r"\b(?:u\.?s\.?|united states|american)\b", text, re.IGNORECASE):
        return None
    if not re.search(r"\b(?:inflation|consumer price index|cpi)\b", text, re.IGNORECASE):
        return None
    matches = list(_MONTH_YEAR.finditer(text))
    if not matches:
        return None
    # The first month/year is the requested measurement period. A second one is
    # a comparison period and is left to the answer's normal coverage logic.
    match = matches[0]
    month = _MONTHS.get(match.group(1).lower())
    if month is None:
        return None
    return int(match.group(2)), month, match.group(0)


def _fetch(payload: bytes, timeout: float) -> dict[str, object]:
    request = Request(
        _API,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "NovaControl/1.0"},
        method="POST",
    )
    with urlopen(request, timeout=timeout) as response:
        parsed = json.loads(response.read().decode("utf-8", errors="replace"))
    return parsed if isinstance(parsed, dict) else {}


def _value(series: dict[str, object], year: int, month: int) -> tuple[float | None, str]:
    data = series.get("data") or []
    if not isinstance(data, list):
        return None, ""
    needle = f"M{month:02d}"
    for row in data:
        if not isinstance(row, dict) or row.get("year") != str(year) or row.get("period") != needle:
            continue
        value = str(row.get("value", ""))
        note = ""
        footnotes = row.get("footnotes")
        if isinstance(footnotes, list):
            note = " ".join(
                str(item.get("text", ""))
                for item in footnotes
                if isinstance(item, dict)
            ).strip()
        try:
            return float(value), note
        except ValueError:
            return None, note
    return None, ""


def _pct(current: float, previous: float) -> str:
    return f"{((current / previous) - 1) * 100:.1f}"


def _prior_month(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


_MONTH_NAMES = (
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


async def bls_cpi_source(question: str, *, timeout: float = 3.0) -> tuple[ResearchSource, ...]:
    """One source with the requested month's CPI annual changes, or ()."""
    target = _target(question)
    if target is None:
        return ()
    year, month, label = target
    payload = json.dumps(
        {
            "seriesid": list(_SERIES.values()),
            "startyear": str(year - 1),
            "endyear": str(year),
        }
    ).encode("utf-8")
    try:
        body = await asyncio.to_thread(_fetch, payload, timeout)
    except Exception:
        return ()
    results = body.get("Results") if isinstance(body, dict) else None
    series_rows = results.get("series") if isinstance(results, dict) else None
    if not isinstance(series_rows, list):
        return ()
    by_id = {
        str(row.get("seriesID")): row
        for row in series_rows
        if isinstance(row, dict) and row.get("seriesID")
    }
    main = by_id.get(_SERIES["all items"])
    if main is None:
        return ()
    current, note = _value(main, year, month)
    previous, _ = _value(main, year - 1, month)
    if current is None:
        if note:
            sentence = (
                f"The BLS all-items CPI for {label} was unavailable: {note}."
            )
            return (
                ResearchSource(
                    title=f"BLS CPI release - {label}",
                    url="https://www.bls.gov/cpi/",
                    snippet=sentence,
                    content=sentence,
                    source_type="government",
                    source_class="reference",
                ),
            )
        return ()
    if previous is None or previous <= 0:
        return ()
    annual = _pct(current, previous)
    # The comparison month is part of the answer, not background. Without it a
    # "how did it compare with October" ask is answered by one number only.
    prior_year, prior_month = _prior_month(year, month)
    prior_now, prior_note = _value(main, prior_year, prior_month)
    prior_then, _ = _value(main, prior_year - 1, prior_month)
    comparison = ""
    if prior_now is not None and prior_then is not None and prior_then > 0:
        comparison = (
            f", compared with {_pct(prior_now, prior_then)} percent over the 12 "
            f"months ending {_MONTH_NAMES[prior_month]} {prior_year}"
        )
    elif prior_note:
        # A missing observation is not a zero and not last month's figure.
        # Stating why it is missing is the only honest comparison.
        comparison = (
            f"; the CPI for {_MONTH_NAMES[prior_month]} {prior_year} was not "
            f"published ({prior_note.rstrip('.')}), so no {_MONTH_NAMES[prior_month]} "
            "comparison is available"
        )
    component_bits: list[str] = []
    component_values: list[tuple[str, str]] = []
    for name in ("food", "energy", "shelter"):
        row = by_id.get(_SERIES[name])
        if row is None:
            continue
        now_value, _ = _value(row, year, month)
        then_value, _ = _value(row, year - 1, month)
        if now_value is None or then_value is None or then_value <= 0:
            continue
        change = _pct(now_value, then_value)
        component_bits.append(f"{name} rose {change} percent")
        component_values.append((name, change))
    categories = ""
    if component_bits:
        categories = "; over the same 12 months, " + ", ".join(component_bits)
        largest_name, largest_change = max(
            component_values, key=lambda item: abs(float(item[1]))
        )
        categories += (
            f". The largest 12-month increase among these was {largest_name} "
            f"at {largest_change} percent"
        )
    sentence = (
        f"The BLS all-items CPI-U rose {annual} percent over the 12 months ending "
        f"{label} (not seasonally adjusted){comparison}{categories}."
    )
    return (
        ResearchSource(
            title=f"BLS CPI release - {label}",
            url="https://www.bls.gov/cpi/",
            snippet=sentence,
            content=sentence,
            source_type="government",
            source_class="reference",
            published_at=f"{year}-{month:02d}-01",
        ),
    )
