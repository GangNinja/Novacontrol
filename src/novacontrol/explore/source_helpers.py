"""Source presentation helpers: chips, titles, verification, domains.

Owns: formatting sources for display, verifying source quality.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any
from urllib.parse import urlparse

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.synthesizer import clean_snippet


def domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def is_unverified_aggregator_url(url: str) -> bool:
    """True for a Google News redirect that is not a publisher URL.

    A Google News RSS link is an encoded redirect, not the article's canonical
    URL. Citing it attributes a claim to news.google.com and gives the reader a
    link that may not resolve without Google's consent page. A direct publisher
    URL is never rejected by this predicate.
    """
    host = domain(url)
    return host == "news.google.com" or host.startswith("news.google.")


def reject_unverified_aggregator_sources(
    sources: Sequence[ResearchSource],
) -> tuple[tuple[ResearchSource, ...], int]:
    """Drop unresolved aggregator redirects, returning the count rejected."""
    kept = tuple(source for source in sources if not is_unverified_aggregator_url(source.url))
    return kept, len(sources) - len(kept)


_PUBLICATION_PATTERNS: tuple[str, ...] = (
    r"\b(20\d{2}-\d{2}-\d{2})\b",
    r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2})\b",
    r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},\s*20\d{2})\b",
)


def publication_date(text: str) -> str:
    """Best-effort publication date from source text, or "".

    Explore has no metadata API, so this only accepts explicit date forms and
    never invents one from a query. A date introduced by "updated", "modified"
    or "edited" is NOT the publication date: using it is how an old page with
    fresh metadata would masquerade as current. The report can therefore
    distinguish a dated article from undated reference material.
    """
    sample = (text or "")[:1600]
    # An explicit publication label wins even if an update date appears first.
    for label in ("published", "posted", "publication date", "date published"):
        for pattern in _PUBLICATION_PATTERNS:
            match = re.search(
                rf"{label}[^.\n]{{0,60}}?{pattern}", sample, flags=re.IGNORECASE
            )
            if match:
                return match.group(1)
    # Otherwise take the first date that is not an update/edit timestamp.
    for pattern in _PUBLICATION_PATTERNS:
        for match in re.finditer(pattern, sample, flags=re.IGNORECASE):
            prefix = sample[max(0, match.start() - 50): match.start()].lower()
            if any(marker in prefix for marker in ("updated", "modified", "reviewed", "edited")):
                continue
            return match.group(1)
    return ""


def classify_source(url: str, title: str = "") -> str:
    """Coarse source type, independent of the query that found it.

    This is a discovery/credibility hint for the reader, not a truth score. An
    official page can still be irrelevant; relevance is judged separately.
    """
    host = domain(url)
    combined = f"{host} {title}".lower()
    if any(token in combined for token in ("youtube.", "youtu.be", "vimeo.", "dailymotion.")):
        return "video"
    if (
        host.endswith((".gov", ".mil"))
        or host.startswith(("gov.", "mil."))
        or ".gov." in host
        or ".europa.eu" in host
    ):
        return "official government"
    if host.endswith((".edu", ".ac.uk")) or host in {
        "doi.org", "dx.doi.org", "pubmed.ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov",
        "europepmc.org", "ssrn.com", "papers.ssrn.com", "openalex.org",
    } or any(
        token in host for token in ("arxiv.", "nature.com", "science.org", "jstor.", "cambridge.org", "oxford.", "who.int", "worldbank.org", "imf.org", "pubmed.", "ncbi.nlm.nih.gov", "europepmc.")
    ):
        return "academic / institutional"
    if any(token in host for token in ("wikipedia.", "britannica.", "encyclopedia.")):
        return "reference"
    if any(token in host for token in ("reuters.", "apnews.", "bbc.", "nytimes.", "guardian.", "thedailystar.", "dhakatribune.", "daily-sun.", "mathrubhumi.", "bssnews.")):
        return "news"
    if any(token in host for token in ("medium.", "substack.", "blogspot.", "wordpress.")):
        return "blog"
    return "web"


_REPORT_EDITION_ASK = re.compile(
    r"\b((?:19|20)\d{2})\s+([A-Z][A-Za-z-]+(?:\s+[A-Z][A-Za-z-]+){0,5}?)\s+"
    r"(Report|Review|Assessment|Outlook)\b"
)
_REPORT_EDITION_IN_TITLE = re.compile(
    r"\b(?:report|review|assessment|outlook)\b[^.!?\n]{0,40}?\b((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_REPORT_SUBJECT_STOP = {
    "world", "global", "annual", "the", "and", "of", "for", "on", "in",
}


def requested_report_edition(question: str) -> tuple[str, tuple[str, ...], str] | None:
    """The year, subject words and document noun of a named report edition.

    "What did the 2025 World Malaria Report say" asks for the 2025 edition. A
    page about the 2026 edition can report the same 2025 measurements; using it
    answers a different document than the one requested.
    """
    match = _REPORT_EDITION_ASK.search(question)
    if match is None:
        return None
    subject = tuple(
        word.lower()
        for word in match.group(2).split()
        if len(word) >= 3 and word.lower() not in _REPORT_SUBJECT_STOP
    )
    if not subject:
        return None
    return match.group(1), subject, match.group(3).lower()


def report_edition_conflict(question: str, title: str) -> str:
    """Return the other edition year when a source is a different edition."""
    wanted = requested_report_edition(question)
    if wanted is None:
        return ""
    year, subject, noun = wanted
    title_lower = title.lower()
    if not re.search(rf"\b{re.escape(noun)}\b", title_lower) or not any(
        word in title_lower for word in subject
    ):
        return ""
    editions: set[str] = {str(value) for value in _REPORT_EDITION_IN_TITLE.findall(title)}
    if editions and year not in editions:
        return str(sorted(editions)[0])
    return ""


def _identifies_requested_edition(question: str, text: str) -> bool:
    """True when the text explicitly labels the requested report edition.

    A news story about the 2025 figures is not the 2025 report. Without the
    edition label, a page can carry a newer report's numbers under a title that
    merely mentions the measurement year.
    """
    wanted = requested_report_edition(question)
    if wanted is None:
        return True
    year, subject, noun = wanted
    lowered = text.lower()
    if not re.search(rf"\b{re.escape(noun)}\b", lowered) or not any(
        word in lowered for word in subject
    ):
        return False
    # The year must label the report, not merely appear in the same snippet.
    # "Malaria cases rose in 2025 ... World Malaria Report 2026" mentions both
    # years, but only 2026 is the edition.
    editions: set[str] = {str(value) for value in _REPORT_EDITION_IN_TITLE.findall(lowered)}
    if editions:
        return year in editions
    return bool(
        re.search(
            rf"\b{re.escape(year)}\b[^.!?\n]{{0,60}}?\b{re.escape(noun)}\b",
            lowered,
        )
    )


def filter_report_edition(
    question: str, sources: Sequence[ResearchSource]
) -> tuple[tuple[ResearchSource, ...], str]:
    """Keep only pages that explicitly identify the requested report edition.

    A different edition is rejected, and so is a page that never labels its
    edition: the answer may otherwise merge a 2026 report's 2025 measurements
    into an answer about the 2025 report. If nothing identifies the requested
    edition, the caller abstains rather than substituting a later report.
    """
    if requested_report_edition(question) is None:
        return tuple(sources), ""
    wanted = requested_report_edition(question)
    assert wanted is not None
    kept: list[ResearchSource] = []
    rejected: set[str] = set()
    unidentified = 0
    for source in sources:
        combined = f"{source.title} {source.snippet}"
        other = report_edition_conflict(question, combined)
        if other:
            rejected.add(other)
            continue
        # The TITLE must label the edition. A snippet can mention the requested
        # year while describing a later report's findings, so it is not enough.
        if not _identifies_requested_edition(question, source.title):
            unidentified += 1
            continue
        kept.append(source)
    note = ""
    if not kept and (rejected or unidentified):
        parts: list[str] = []
        if rejected:
            parts.append(
                "the retrieved pages describe the "
                + ", ".join(sorted(rejected))
                + " edition"
            )
        if unidentified:
            parts.append(
                f"{unidentified} page(s) do not label the edition"
            )
        note = (
            "No retrieved page identifies the "
            f"{wanted[0]} edition of the report ("
            + "; ".join(parts)
            + "); they were rejected rather than merged into an answer about "
            "a different report."
        )
    return tuple(kept), note


def source_chips(sources: Sequence[ResearchSource]) -> tuple[dict[str, Any], ...]:
    chips, seen = [], set()
    for source in sources:
        d = domain(source.url)
        if not d or d in seen:
            continue
        seen.add(d)
        clean_title = clean_source_title(source.title, source.url)
        chips.append({
            "label": d,
            "type": source.source_class or source.source_type,
            "title": clean_title,
            "url": source.url,
            "published_at": source.published_at,
        })
        if len(chips) >= 5:
            break
    return tuple(chips)


def clean_source_title(title: str, url: str) -> str:
    cleaned = title.strip()
    # Remove domain prefix patterns
    domain_match = re.match(r"^[a-zA-Z0-9.-]+\.(com|org|net|io)\s+https?://", cleaned)
    if domain_match:
        rest = cleaned[domain_match.end():]
        rest = re.sub(r"^[a-zA-Z0-9.-]+\s*", "", rest)
        rest = re.sub(r"[›»]+", " ", rest)
        rest = re.sub(r"\s+", " ", rest).strip()
        if rest and len(rest) > 5:
            cleaned = rest
    cleaned = re.sub(r"https?://[^\s]+", "", cleaned)
    cleaned = re.sub(r"[›»>]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if ("/" in cleaned or "-" in cleaned) and len(cleaned) < 30:
        cleaned = cleaned.replace("-", " ").replace("_", " ").replace("/", " ").title()
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"^[a-zA-Z0-9.-]+\.(com|org|net|io)\s*", "", cleaned)
    cleaned = re.sub(r"^wiki\s+", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*-\s*$", "", cleaned)
    cleaned = re.sub(r"(\w)\s*-\s*(\w)", r"\1 \2", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < 5 and url:
        try:
            parsed = urlparse(url)
            parts = [p for p in parsed.path.split("/") if p and p != "www"]
            cleaned = " ".join(parts[-2:]).replace("-", " ").replace("_", " ").title()
        except Exception:
            pass
    return cleaned or domain(url) or "Source"


_CLAIM_PERIOD_RE = re.compile(
    r"\b(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|"
    r"Nov|Dec)\s+(?:19|20)\d{2}\b|\b(?:19|20)\d{2}\b",
    re.IGNORECASE,
)


def _claim_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9%$.]+", text.lower())
        if len(token) >= 2 and token not in {
            "the", "and", "for", "that", "with", "from", "this", "are", "was",
            "were", "has", "have", "into", "its", "their", "which", "than",
        }
    }


def answer_claim_checks(
    sources: Sequence[ResearchSource],
    *,
    spent: Sequence[str] = (),
    answer: str = "",
    contradictions: Sequence[Any] = (),
    limit: int = 8,
) -> tuple[dict[str, Any], ...]:
    """Verify answer-level claims against the actual source text.

    Each material sentence gets the source it came from, the passage found in
    that source, publication date, reporting period, verification status and
    any contradictory sentence. A sentence that cannot be found in any source
    is marked unverifiable rather than trusted because it has a citation.
    """
    claims = [text.strip() for text in spent if text and text.strip()]
    if not claims and answer:
        cleaned = re.sub(r"\[\d+\]", "", answer)
        cleaned = re.sub(r"\*\*[^*]+\*\*", " ", cleaned)
        claims = [
            part.strip()
            for part in re.split(r"(?<=[.!?])\s+", cleaned)
            if len(part.strip()) >= 40 and not part.strip().startswith("•")
        ][:limit]
    conflict_rows = [
        {
            "left": str(getattr(item, "left", "") or ""),
            "right": str(getattr(item, "right", "") or ""),
            "reason": str(getattr(item, "reason", "") or ""),
        }
        for item in contradictions
    ]
    rows: list[dict[str, Any]] = []
    for text in claims[:limit]:
        claim_tokens = _claim_tokens(text)
        if not claim_tokens:
            continue
        best_index = 0
        best_passage = ""
        best_overlap = 0.0
        for index, source in enumerate(sources, start=1):
            body = f"{source.title}. {source.content or ''} {source.snippet or ''}"
            sentences = re.split(r"(?<=[.!?])\s+", body)
            for passage in sentences:
                passage_tokens = _claim_tokens(passage)
                if not passage_tokens:
                    continue
                overlap = len(claim_tokens & passage_tokens) / len(claim_tokens)
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_index = index
                    best_passage = passage.strip()
        matched_source = (
            sources[best_index - 1] if 1 <= best_index <= len(sources) else None
        )
        if best_overlap >= 0.85:
            status = "supported"
        elif best_overlap >= 0.55:
            status = "partially_supported"
        elif best_overlap >= 0.25:
            status = "partially_supported"
        else:
            status = "unverifiable"
        conflicts = [
            row for row in conflict_rows
            if text == row["left"] or text == row["right"]
        ]
        if conflicts:
            status = "contradicted"
        period_match = _CLAIM_PERIOD_RE.search(text)
        if not period_match and matched_source is not None:
            period_match = _CLAIM_PERIOD_RE.search(matched_source.title)
        rows.append({
            "claim": text,
            "source_id": f"S{best_index}" if matched_source else "",
            "source_index": best_index if matched_source else None,
            "source_url": matched_source.url if matched_source else "",
            "source_title": matched_source.title if matched_source else "",
            "passage": best_passage[:420],
            "published_at": matched_source.published_at if matched_source else "",
            "reporting_period": period_match.group(0) if period_match else "",
            "status": status,
            "support_overlap": round(best_overlap, 3),
            "contradictions": conflicts,
        })
    return tuple(rows)


def verification(
    sources: Sequence[ResearchSource],
    *,
    provider_status: str,
    pages_read: int = 0,
    sufficient: bool | None = None,
    contradictions: Sequence[Any] = (),
    coverage: dict[str, Any] | None = None,
    temporal: dict[str, Any] | None = None,
    answer: str = "",
    spent: Sequence[str] = (),
) -> dict[str, object]:
    domains = tuple(sorted({d for s in sources if (d := domain(s.url))}))
    independent_count = len(domains)
    has_snippets = sum(1 for s in sources if s.snippet.strip())
    if provider_status == "online":
        # Search blurbs alone are a discovery signal, not verified page
        # evidence. Medium confidence therefore needs at least two pages the
        # reader actually fetched, not merely three domains that returned a
        # snippet.
        if independent_count >= 3 and has_snippets >= 2 and pages_read >= 2:
            confidence = "medium"
        elif independent_count >= 2:
            confidence = "low-medium"
        elif independent_count == 1:
            confidence = "low"
        else:
            confidence = "offline"
    else:
        confidence = "offline"
    notes = [
        f"Checked {len(sources)} source(s) across {independent_count} independent domain(s).",
        "Treat this as verified only to the level supported by the listed sources.",
    ]
    if pages_read:
        notes.append(f"Read the full text of {pages_read} source page(s); citations use those sentences first.")
    else:
        notes.append("No source page could be read; this is based on search summaries, not verified full text.")
    if independent_count < 2:
        notes.append("Use caution: fewer than two independent sources were available.")
    if contradictions:
        notes.append(
            f"{len(contradictions)} conflicting claim pair(s) were found between sources; "
            "both are shown rather than resolved."
        )
    claim_rows = list(answer_claim_checks(
        sources, spent=spent, answer=answer, contradictions=contradictions
    ))
    if not claim_rows:
        claim_rows = list(_claim_checks(sources))
    status_counts: dict[str, int] = {}
    for row in claim_rows:
        key = str(row.get("status", "unverifiable"))
        status_counts[key] = status_counts.get(key, 0) + 1
    return {"confidence": confidence, "source_count": len(sources), "independent_domains": domains,
            "notes": notes, "claims": tuple(claim_rows),
            "claim_verification": tuple(claim_rows),
            "claim_status_counts": status_counts,
            "evidence_sufficient": bool(sufficient) if sufficient is not None else bool(sources),
            "contradictions": [
                {
                    "reason": str(getattr(item, "reason", "")),
                    "left": str(getattr(item, "left", "")),
                    "right": str(getattr(item, "right", "")),
                }
                for item in contradictions
            ],
            "coverage": coverage or {},
            "temporal": temporal or {}}


def _claim_checks(sources: Sequence[ResearchSource]) -> tuple[dict[str, Any], ...]:
    checks = []
    for i, source in enumerate(sources[:5], start=1):
        claim = clean_snippet(source.snippet or source.title)
        if not claim:
            continue
        checks.append({"claim": claim, "source_index": i, "domain": domain(source.url),
                        "status": "supported_by_listed_source"})
    return tuple(checks)
