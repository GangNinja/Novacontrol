"""Source-bound problem/solution synthesis (Phase 35 row 22, Package A).

Deterministic and model-free. It reads only the source records it is given.
A claim is produced only when one source sentence states a problem and a
solution in an explicit form. Every claim quotes that sentence, names its
source URL and carries the retrieval timestamp.

The result is always a draft. Nothing here creates an opportunity or sets a
validated state. The existing `discover()` and evidence rules still apply.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from novacontrol.business.models import SourceRef, utcnow

PROBLEM_PATTERNS = (
    re.compile(r"\bthe problem is (?:that )?(?P<body>.+)", re.IGNORECASE),
    re.compile(r"\bthe pain point is (?:that )?(?P<body>.+)", re.IGNORECASE),
)
SOLUTION_PATTERNS = (
    re.compile(r"\bthe proposed solution is (?P<body>.+)", re.IGNORECASE),
    re.compile(r"\bthe solution is (?P<body>.+)", re.IGNORECASE),
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
MAX_SOURCES = 50


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split(text) if part.strip()]


def _match(patterns: Sequence[re.Pattern[str]], sentence: str) -> str | None:
    for pattern in patterns:
        found = pattern.search(sentence)
        if found and found.group("body").strip(" ."):
            return found.group(0).strip()
    return None


def _parse_time(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def synthesise_source_draft(
    sources: Sequence[Mapping[str, Any]] | None,
    *,
    now: datetime | None = None,
    expected_sources: int | None = None,
    requested_urls: Sequence[str] = (),
    retrieval_error: str = "",
    provider: str | None = None,
) -> dict[str, Any]:
    """Return a qualified synthesis result. Never raises on bad input."""
    current = now or utcnow()
    base: dict[str, Any] = {
        "provider": "local_deterministic",
        "external_call": False,
        "opportunity_created": False,
        "claims": [],
        "duplicates_removed": 0,
        "missing_metadata": [],
        "rejected_citations": [],
        "uncertainty": "",
    }
    if provider not in (None, "", "local_deterministic"):
        base["status"] = "blocked"
        base["uncertainty"] = "Only the local deterministic provider is enabled."
        return base
    if sources is None or retrieval_error:
        base["status"] = "retrieval_failed"
        base["uncertainty"] = retrieval_error or "No sources were retrieved."
        return base

    seen: set[str] = set()
    usable: list[Mapping[str, Any]] = []
    for row in list(sources)[:MAX_SOURCES]:
        url = str(row.get("url", "")).strip()
        if url in seen:
            base["duplicates_removed"] += 1
            continue
        seen.add(url)
        retrieved = _parse_time(row.get("retrieved_at"))
        if retrieved is None:
            base["missing_metadata"].append(url)
            continue
        usable.append({**row, "_retrieved": retrieved})

    claims: list[dict[str, Any]] = []
    for row in usable:
        text = str(row.get("excerpt", row.get("snippet", "")))
        problem = solution = None
        for sentence in _sentences(text):
            problem = problem or _match(PROBLEM_PATTERNS, sentence)
            solution = solution or _match(SOLUTION_PATTERNS, sentence)
        if problem is None or solution is None:
            continue
        ref = SourceRef(
            id=url_id(row["url"]),
            title=str(row.get("title", row["url"])),
            url=str(row["url"]),
            retrieved_at=row["_retrieved"],
        )
        claims.append(
            {
                "problem_quote": problem,
                "solution_quote": solution,
                "source_url": ref.url,
                "source_title": ref.title,
                "retrieved_at": row["_retrieved"].isoformat(),
                "basis": "explicit_statement",
                "freshness": "stale" if ref.stale(now=current) else "current",
            }
        )

    for url in requested_urls:
        if url not in seen:
            base["rejected_citations"].append(url)

    base["claims"] = claims
    unique_problems = {claim["problem_quote"] for claim in claims}
    unique_solutions = {claim["solution_quote"] for claim in claims}
    partial_retrieval = expected_sources is not None and len(sources) < expected_sources

    partial_only = not claims and any(_has_problem(row) for row in usable)
    if partial_only:
        base["status"] = "partial"
        base["uncertainty"] = "The sources state a problem but no explicit proposed solution."
    elif not claims:
        base["status"] = "refused"
        base["uncertainty"] = (
            "No source states an explicit problem and solution; no draft was made."
        )
    elif len(unique_solutions) > 1 or len(unique_problems) > 1:
        base["status"] = "conflicting"
        base["uncertainty"] = "The sources state different problems or solutions."
    elif partial_retrieval or any(not _has_both(row) for row in usable):
        base["status"] = "partial"
        base["uncertainty"] = (
            "Only some sources were retrieved; the draft is not complete."
            if partial_retrieval
            else "The draft is missing an explicit proposed solution."
        )
    else:
        base["status"] = "draft"
    return base


def _has_problem(row: Mapping[str, Any]) -> bool:
    text = str(row.get("excerpt", row.get("snippet", "")))
    return any(_match(PROBLEM_PATTERNS, s) for s in _sentences(text))


def _has_both(row: Mapping[str, Any]) -> bool:
    text = str(row.get("excerpt", row.get("snippet", "")))
    sentences = _sentences(text)
    return any(_match(PROBLEM_PATTERNS, s) for s in sentences) and any(
        _match(SOLUTION_PATTERNS, s) for s in sentences
    )


def url_id(url: str) -> str:
    return "src-" + re.sub(r"[^a-zA-Z0-9]+", "-", url).strip("-")[:60]


__all__ = ["synthesise_source_draft"]
