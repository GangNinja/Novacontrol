"""Temporal scope: what period the question asks about, and whether the
sources actually fall inside it.

The acceptance campaign found two opposite failures: an unrelated UFO page
answered "the last 24 hours", and a 2022 economy page answered "the last 7
days". The engine read the words but never turned them into a date range, never
parsed a source's publication date, and never rejected a stale page.

This module owns that arithmetic and nothing else:

* ``detect_temporal_scope`` turns relative expressions ("last 7 days", "next 3
  months", "scheduled in 2027") into a concrete UTC half-open window.
* ``filter_sources`` applies the window: reference material is not current
  news, and a page that cannot prove its publication date is rejected for a
  strict freshness window (the pre-read pass may keep it so page reading can
  discover a date, but the final pass does not).
* ``temporal_diagnostics`` reports what was interpreted and which sources were
  verified, without changing the report's existing top-level schema.

Everything is linear in the number of sources (at most six) and uses the
standard library only.
"""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.query import query_event_terms

_WORD_NUMBERS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
    "twenty-four": 24, "twenty four": 24,
}

_UNIT_DAYS: dict[str, float] = {
    "hour": 1 / 24, "hours": 1 / 24,
    "day": 1, "days": 1,
    "week": 7, "weeks": 7,
    "month": 30, "months": 30,
    "year": 365, "years": 365,
}

_LAST_RE = re.compile(
    r"\b(?:last|past|previous|trailing)\s+(\d{1,3}|[a-z][a-z -]{2,12}?)\s+"
    r"(hour|hours|day|days|week|weeks|month|months|year|years)\b",
    re.IGNORECASE,
)
_NEXT_RE = re.compile(
    r"\b(?:next|coming|following)\s+(\d{1,3}|[a-z][a-z -]{2,12}?)\s+"
    r"(hour|hours|day|days|week|weeks|month|months|year|years)\b",
    re.IGNORECASE,
)
_MONTH_YEAR_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|"
    r"Oct|Nov|Dec)\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)

_YEAR_RE = re.compile(
    r"\b(?:scheduled\s+(?:in|for)|in|during|for|by)\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
# "Future projections" is a subject, not a schedule. Only a future EVENT
# phrase may turn a question into an upcoming-90-days window; matching the
# bare word "future" made the Arctic sea-ice question search for scheduled
# events and reject every climate source.
_UPCOMING_RE = re.compile(
    r"\bupcoming\b|\bscheduled\b|"
    r"\bfuture\s+(?:events?|launches?|missions?|conferences?|summits?|"
    r"schedule|plans?)\b",
    re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"\b(?:from|between)\s+((?:19|20)\d{2})\s+"
    r"(?:to|through|until|and)\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_LATEST_RE = re.compile(
    r"\b(latest|recent|recently|current|currently|now|today|this week|"
    r"this month|this year)\b",
    re.IGNORECASE,
)

_MONTHS: dict[str, int] = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9, "october": 10,
    "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}

_MONTH_PATTERN = (
    r"(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)

_ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
_DMY_RE = re.compile(rf"\b(\d{{1,2}})\s+{_MONTH_PATTERN}\s+(20\d{{2}})\b", re.IGNORECASE)
_MDY_RE = re.compile(rf"\b{_MONTH_PATTERN}\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", re.IGNORECASE)
_MY_RE = re.compile(rf"\b{_MONTH_PATTERN}\s+(20\d{{2}})\b", re.IGNORECASE)
_YEAR_ONLY_RE = re.compile(r"\b(20\d{2})\b")
_AFTER_DATE_RE = re.compile(
    rf"\bafter\s+(\d{{1,2}})\s+{_MONTH_PATTERN}\s+(20\d{{2}})\b",
    re.IGNORECASE,
)

_SCHEDULE_CUE = re.compile(
    r"\b(scheduled|schedule|planned|expected|will|set\s+for|due|targeted|"
    r"tentative|postponed|confirmed|to\s+launch|launch(?:es|ed)?|take\s+place|"
    r"conference|summit|event|mission)\b",
    re.IGNORECASE,
)
_TENTATIVE_CUE = re.compile(
    r"\b(planned|expected|tentative|targeted|aims?|may|might|could|proposed|postponed)\b",
    re.IGNORECASE,
)
_STRONG_CUE = re.compile(
    r"\b(confirmed|scheduled|set\s+for|will|due|take\s+place)\b", re.IGNORECASE
)


@dataclass(frozen=True, slots=True)
class TemporalScope:
    """A concrete UTC window interpreted from the question."""

    raw: str = ""
    label: str = "none"
    kind: str = "none"  # none | recent | future | historical
    start: datetime | None = None
    end: datetime | None = None
    requires_freshness: bool = False
    requires_schedule: bool = False
    # "After 8 December 2026" asks for the first event after an anchor. It is
    # not a launch schedule, but dated sentences BEFORE the anchor must not
    # become the answer.
    requires_after: bool = False


def _utc(value: datetime | None = None) -> datetime:
    value = value or datetime.now(UTC)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _amount(value: str) -> int | None:
    value = value.strip().lower()
    if value.isdigit():
        return int(value)
    return _WORD_NUMBERS.get(value)


def _days(amount: int, unit: str) -> timedelta:
    if unit.lower() in {"month", "months"} and amount == 12:
        return timedelta(days=365)
    return timedelta(days=amount * _UNIT_DAYS[unit.lower()])


def _year_window(year: int) -> tuple[datetime, datetime]:
    start = datetime(year, 1, 1, tzinfo=UTC)
    end = datetime(year + 1, 1, 1, tzinfo=UTC) - timedelta(seconds=1)
    return start, end


def detect_temporal_scope(question: str, *, now: datetime | None = None) -> TemporalScope:
    """Interpret the question's time expression, or return ``kind='none'``.

    Explicit windows win over vague recency words: "latest developments in the
    last 7 days" is a seven-day window, not the default thirty-day one.
    """
    text = " ".join((question or "").split())
    current = _utc(now)

    # An explicit historical range is the question's frame even when a later
    # clause talks about "future projections". It also must not be read as a
    # schedule window: 1979-2025 is observed history, not an upcoming event.
    range_match = _RANGE_RE.search(text)
    if range_match:
        first, last = int(range_match.group(1)), int(range_match.group(2))
        if first <= last:
            start = datetime(first, 1, 1, tzinfo=UTC)
            end = datetime(last + 1, 1, 1, tzinfo=UTC) - timedelta(seconds=1)
            if last < current.year:
                return TemporalScope(
                    raw=range_match.group(0),
                    label=f"{first} through {last} (historical)",
                    kind="historical",
                    start=start,
                    end=end,
                )
            if first > current.year:
                return TemporalScope(
                    raw=range_match.group(0),
                    label=f"{first} through {last}",
                    kind="future",
                    start=start,
                    end=end,
                    requires_schedule=True,
                )

    # An explicit month-year ("November 2025", "October 2025") is a concrete
    # window. Before this, the year regex did not see "November 2025" and a
    # historical inflation question had kind=none, so current 2026 data was
    # ranked and presented as the answer to a 2025 question.
    month_years = []
    for month_match in _MONTH_YEAR_RE.finditer(text):
        month = _MONTHS.get(month_match.group(1).lower())
        if month is None:
            continue
        year = int(month_match.group(2))
        try:
            start = datetime(year, month, 1, tzinfo=UTC)
        except ValueError:
            continue
        end = datetime(year, month, calendar.monthrange(year, month)[1], 23, 59, 59, tzinfo=UTC)
        month_years.append((start, end, month_match.group(0)))
    if month_years and not _AFTER_DATE_RE.search(text):
        ordered = sorted(month_years, key=lambda item: item[0])
        start = ordered[0][0]
        end = ordered[-1][1]
        raw = " through ".join(dict.fromkeys(item[2] for item in ordered))
        if end < current:
            return TemporalScope(
                raw=raw,
                label=f"{raw} (historical)",
                kind="historical",
                start=start,
                end=end,
            )
        if start > current:
            return TemporalScope(
                raw=raw,
                label=raw,
                kind="future",
                start=start,
                end=end,
            )
        return TemporalScope(
            raw=raw,
            label=raw,
            kind="recent",
            start=start,
            end=end,
            requires_freshness=True,
        )

    # "After 8 December 2026" asks about the first event following a date. It
    # is a future event question, but its evidence is astronomy/reference
    # material, not a dated launch schedule; do not reject sources merely for
    # lacking an in-window "scheduled" cue.
    after_match = _AFTER_DATE_RE.search(text)
    if after_match:
        month = _MONTHS.get(after_match.group(2).lower())
        if month is not None:
            try:
                anchor = datetime(
                    int(after_match.group(3)), month, int(after_match.group(1)), tzinfo=UTC
                )
            except ValueError:
                anchor = None
            if anchor is not None:
                return TemporalScope(
                    raw=after_match.group(0),
                    label=f"after {after_match.group(1)} {after_match.group(2)} {after_match.group(3)}",
                    kind="future",
                    start=anchor,
                    end=anchor + timedelta(days=365 * 10),
                    requires_after=True,
                )

    match = _LAST_RE.search(text)
    if match:
        amount = _amount(match.group(1))
        if amount:
            unit = match.group(2).lower()
            return TemporalScope(
                raw=match.group(0),
                label=f"last {amount} {unit}",
                kind="recent",
                start=current - _days(amount, unit),
                end=current,
                requires_freshness=True,
            )

    match = _NEXT_RE.search(text)
    if match:
        amount = _amount(match.group(1)) or 1
        unit = match.group(2).lower()
        return TemporalScope(
            raw=match.group(0),
            label=f"next {amount} {unit}",
            kind="future",
            start=current,
            end=current + _days(amount, unit),
            requires_schedule=True,
        )

    match = _YEAR_RE.search(text)
    if match:
        year = int(match.group(1))
        start, end = _year_window(year)
        if year < current.year:
            return TemporalScope(
                raw=match.group(0), label=f"{year} (historical)", kind="historical",
                start=start, end=end,
            )
        if year == current.year:
            return TemporalScope(
                raw=match.group(0),
                label=f"{year} (current year)",
                kind="future" if _UPCOMING_RE.search(text) else "recent",
                start=current if _UPCOMING_RE.search(text) else start,
                end=end,
                requires_schedule=bool(_UPCOMING_RE.search(text)),
                requires_freshness=not bool(_UPCOMING_RE.search(text)),
            )
        return TemporalScope(
            raw=match.group(0), label=f"{year}", kind="future",
            start=start, end=end, requires_schedule=True,
        )

    upcoming = _UPCOMING_RE.search(text)
    if upcoming:
        # "Upcoming events" with no explicit window: the next quarter.
        return TemporalScope(
            raw=upcoming.group(0),
            label="upcoming (next 90 days)",
            kind="future",
            start=current,
            end=current + timedelta(days=90),
            requires_schedule=True,
        )

    match = _LATEST_RE.search(text)
    if match:
        word = match.group(1).lower()
        if word == "current" and re.search(
            r"\bcurrent\s+(research|evidence|understanding|science|state)\b",
            text,
            re.IGNORECASE,
        ):
            # "What does current research say" asks about the state of the
            # evidence, not for the last month's news.
            return TemporalScope()
        # "Why does Mars have no strong magnetic field today?" describes a
        # present STATE, not today's news. A one-day freshness window rejects
        # every reference and explainer page for an explanatory question.
        if word == "today" and re.match(
            r"^(?:why|how|explain|what\s+caused|what\s+happened)\b",
            text,
            re.IGNORECASE,
        ) and not re.search(
            r"\b(?:news|announcement|update|report|headline|latest|recent|"
            r"this\s+week|this\s+month)\b",
            text,
            re.IGNORECASE,
        ):
            return TemporalScope(
                raw=match.group(0),
                label="present state",
                kind="current",
            )
        if word in {"current", "currently"} and re.search(
            r"\b(?:status|schedule|format|requirements?|ranking|membership|"
            r"mandate|policy|rules?|regulations?|operations?|operating|orbit|"
            r"program(?:me)?|mission|version|leader|chief\s+executive|ceo|"
            r"price|rate|level|terms|scope|dates?|targets?|profiles?|"
            r"personnel|contribut(?:e|es|ing|ors?|ion|ions)|deployed|troops)\b",
            text,
            re.IGNORECASE,
        ) and not re.search(
            r"\b(?:news|announcement|update|report|latest|recent|today|"
            r"this\s+week|this\s+month)\b",
            text,
            re.IGNORECASE,
        ):
            # "Current official schedule/status/format" asks for the latest
            # authoritative state, not only reporting from the last 30 days.
            # A status page can be older than a month and still be current.
            return TemporalScope(
                raw=match.group(0),
                label="current state",
                kind="current",
            )
        if word in {"today"}:
            days = 1
        elif word == "this week":
            days = 7
        elif word == "this year":
            days = 365
        else:
            # "latest", "recent", "currently", "this month": a month of news.
            days = 30
        return TemporalScope(
            raw=match.group(0),
            label=f"recent (last {days} days)",
            kind="recent",
            start=current - timedelta(days=days),
            end=current,
            requires_freshness=True,
        )

    return TemporalScope()


def parse_publication_datetime(value: str) -> datetime | None:
    """Parse a source's publication/update date, or return None.

    Accepts ISO-8601 (including a trailing Z), RFC 2822 (Google News RSS),
    and the common human date forms. Never guesses a date from a query.
    """
    text = " ".join((value or "").split())
    if not text:
        return None
    # A date without a time is a calendar day, not midnight. Treating it as
    # midnight made a story dated "today" fall 12 hours before a "last 24
    # hours" window that started at noon.
    date_only = re.fullmatch(r"(20\d{2})-(\d{2})-(\d{2})", text)
    if date_only:
        try:
            return datetime(
                int(date_only.group(1)), int(date_only.group(2)), int(date_only.group(3)),
                23, 59, 59, tzinfo=UTC,
            )
        except ValueError:
            return None
    iso = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(iso)
        return _utc(parsed)
    except ValueError:
        pass
    try:
        parsed = parsedate_to_datetime(text)
        if parsed.year >= 1990:
            return _utc(parsed)
    except (TypeError, ValueError, OverflowError):
        pass
    match = _ISO_DATE_RE.search(text)
    if match:
        try:
            return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)), 23, 59, 59, tzinfo=UTC)
        except ValueError:
            return None
    match = _DMY_RE.search(text)
    if match and match.group(2).lower() in _MONTHS:
        try:
            return datetime(int(match.group(3)), _MONTHS[match.group(2).lower()], int(match.group(1)), 23, 59, 59, tzinfo=UTC)
        except ValueError:
            return None
    match = _MDY_RE.search(text)
    if match and match.group(1).lower() in _MONTHS:
        try:
            return datetime(int(match.group(3)), _MONTHS[match.group(1).lower()], int(match.group(2)), 23, 59, 59, tzinfo=UTC)
        except ValueError:
            return None
    match = _MY_RE.search(text)
    if match and match.group(1).lower() in _MONTHS:
        try:
            month = _MONTHS[match.group(1).lower()]
            year = int(match.group(2))
            return datetime(year, month, calendar.monthrange(year, month)[1], 23, 59, 59, tzinfo=UTC)
        except ValueError:
            return None
    return None


def _is_reference(source: ResearchSource) -> bool:
    url = source.url.lower()
    return (
        source.source_type in {"wikipedia", "reference"}
        or source.source_class == "reference"
        or "wikipedia.org" in url
        or "britannica.com" in url
    )


def _sentence_around(text: str, index: int) -> str:
    """The sentence containing `index`, bounded to a reasonable window."""
    # A title/snippet is often on its own line without a full stop. Treat a
    # newline as a sentence boundary too, or the title is quoted as part of the
    # event sentence.
    start = max(text.rfind(". ", 0, index), text.rfind("\n", 0, index))
    start = 0 if start < 0 else start + 1
    end_candidates = [position for position in (text.find(". ", index), text.find("\n", index)) if position >= 0]
    end = min(end_candidates) + 1 if end_candidates else len(text)
    return text[start:end].strip()


def _explicit_dates(text: str) -> list[tuple[datetime, str]]:
    """Every explicit calendar date in `text`, with the text that matched."""
    candidates: list[tuple[datetime, str]] = []
    for match in _ISO_DATE_RE.finditer(text):
        try:
            candidates.append(
                (datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)), tzinfo=UTC), match.group(0))
            )
        except ValueError:
            continue
    for match in _DMY_RE.finditer(text):
        if match.group(2).lower() not in _MONTHS:
            continue
        try:
            candidates.append(
                (datetime(int(match.group(3)), _MONTHS[match.group(2).lower()], int(match.group(1)), tzinfo=UTC), match.group(0))
            )
        except ValueError:
            continue
    for match in _MDY_RE.finditer(text):
        if match.group(1).lower() not in _MONTHS:
            continue
        try:
            candidates.append(
                (datetime(int(match.group(3)), _MONTHS[match.group(1).lower()], int(match.group(2)), tzinfo=UTC), match.group(0))
            )
        except ValueError:
            continue
    for match in _MY_RE.finditer(text):
        if match.group(1).lower() not in _MONTHS:
            continue
        try:
            candidates.append(
                (datetime(int(match.group(2)), _MONTHS[match.group(1).lower()], 1, tzinfo=UTC), match.group(0))
            )
        except ValueError:
            continue
    return candidates


def _schedule_clause(sentence: str, raw_date: str) -> str | None:
    """The event clause around a date, when a sentence lists several events.

    Conference round-ups often pack past and future editions into one sentence:
    ``Lisbon (Nov 2026), Qatar (Jan/Feb 2027), Vancouver (May 2027)``. The
    whole sentence cannot be quoted for a future window because it also states
    dates outside it. If the date sits inside parentheses, take the parenthetical
    and the event name immediately before it; otherwise the caller keeps the
    sentence and validates every date in it.
    """
    index = sentence.find(raw_date)
    if index < 0:
        return None
    open_index = sentence.rfind("(", 0, index)
    close_index = sentence.find(")", index)
    if open_index < 0 or close_index < 0:
        return None
    prefix = sentence[:open_index]
    start = max(prefix.rfind(","), prefix.rfind(";"), prefix.rfind("|"), prefix.rfind("."))
    clause = sentence[start + 1 : close_index + 1].strip(" ,;:|")
    return clause if len(clause.split()) >= 2 else None


def _schedule_matches(
    text: str, scope: TemporalScope
) -> list[tuple[datetime, str, bool]]:
    """Every explicit scheduled event inside the window, deduplicated.

    A round-up page can list several events, and quoting only the first one
    made a complete schedule look like a single result. Each candidate still
    has to pass the same date-window, cue and mixed-date checks as before.
    """
    candidates = _explicit_dates(text)
    # A bare year is evidence only for a full-year window: "2027" does not
    # establish that a conference is in the next three months.
    if scope.start and scope.end and (scope.end - scope.start).days >= 360:
        for match in _YEAR_ONLY_RE.finditer(text):
            year = int(match.group(1))
            if scope.start.year <= year <= scope.end.year:
                candidates.append((datetime(year, 1, 1, tzinfo=UTC), match.group(0)))

    found: list[tuple[datetime, str, bool]] = []
    seen: set[str] = set()
    for when, raw_date in candidates:
        if scope.start is None or scope.end is None:
            continue
        if not (scope.start <= when <= scope.end):
            continue
        sentence = _sentence_around(text, text.find(raw_date))
        if not _SCHEDULE_CUE.search(sentence):
            continue
        clause = _schedule_clause(sentence, raw_date) or sentence
        # Never quote a mixed-date sentence as if every date in it belongs to
        # the requested window. A validated event clause is enough; otherwise
        # reject the sentence instead of presenting a past or out-of-window
        # edition alongside the current one.
        if any(
            not (scope.start <= other <= scope.end)
            for other, _raw in _explicit_dates(clause)
        ):
            continue
        # The date parsers deliberately overlap (a full date also matches the
        # month/year form). One event clause must not be emitted once per date
        # shape; distinct clauses in a round-up remain distinct.
        key = " ".join(clause.lower().split())
        if key in seen:
            continue
        seen.add(key)
        confirmed = bool(_STRONG_CUE.search(sentence)) and not bool(_TENTATIVE_CUE.search(sentence))
        found.append((when, clause, confirmed))
        if len(found) >= 6:
            break
    return found


_MONTH_DAY_RE = re.compile(
    rf"\b{_MONTH_PATTERN}\s+(\d{{1,2}})(?!\d)", re.IGNORECASE
)


def _with_context_year(text: str, year: int | None) -> str:
    """Add a source-declared year to a month/day cell that omits it.

    A monthly schedule page's title/URL states the year ("December 2026"); its
    table rows often say only "Dec 18". The year is explicit in the source, so
    this is normalization, not a guessed date.
    """
    if not year or re.search(r"\b20\d{2}\b", text):
        return text
    return _MONTH_DAY_RE.sub(lambda match: f"{match.group(0)}, {year}", text)


def _markdown_schedule_rows(
    text: str, scope: TemporalScope, year_hint: int | None
) -> list[tuple[datetime, str, bool, dict[str, str]]]:
    """Structured rows from a Markdown schedule table.

    A table row is stronger evidence than prose: it names the event, vehicle,
    operator and status in separate cells. Only rows with an explicit date in
    the requested window are returned.
    """
    rows: list[tuple[datetime, str, bool, dict[str, str]]] = []
    for line in text.splitlines():
        if line.count("|") < 3:
            continue
        cells = [
            cell.strip().replace("\\|", "|")
            for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))
        ]
        if len(cells) < 3:
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        if cells[0].lower().startswith(("when", "month", "net")):
            continue
        date_text = _with_context_year(cells[0], year_hint)
        dates = _explicit_dates(date_text)
        if not dates or scope.start is None or scope.end is None:
            continue
        when = min(date for date, _raw in dates)
        # A month-precision row ("December 2026") is a window, not the first
        # day. Use the last day so a window that starts mid-month is not
        # dropped as "before" the requested start.
        if not re.search(r"\b\d{1,2}\b", cells[0]):
            month_match = re.search(
                r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b",
                cells[0],
                re.IGNORECASE,
            )
            if month_match:
                month = datetime.strptime(month_match.group(1).title(), "%B").month
                year = int(month_match.group(2))
                when = datetime(year, month, calendar.monthrange(year, month)[1], tzinfo=UTC)
        if not (scope.start <= when <= scope.end):
            continue
        launch = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cells[1])
        if not launch.strip() or launch.strip().isdigit():
            # A "By month" count table has numbers in the launch column; it is
            # a summary, not an event row.
            continue
        parts = [part.strip() for part in launch.split("|") if part.strip()]
        mission = parts[-1] if parts else launch
        vehicle = parts[0] if len(parts) > 1 else (cells[3] if len(cells) > 3 else "")
        operator = cells[2] if len(cells) > 2 else ""
        status = cells[4] if len(cells) > 4 else ""
        status_lower = status.lower()
        confirmed = (
            "confirmed" in status_lower
            or status_lower.strip() in {"go", "go for launch"}
        ) and "tbd" not in status_lower and "determined" not in status_lower
        sentence = (
            f"{mission} ({vehicle}, {operator}) is scheduled for {cells[0]}."
            if vehicle or operator
            else f"{mission} is scheduled for {cells[0]}."
        )
        rows.append((
            when,
            sentence,
            confirmed,
            {
                "mission": mission,
                "vehicle": vehicle,
                "operator": operator,
                "precision": "month" if not re.search(r"\b\d{1,2}\b", cells[0]) else "day",
                "status": status,
            },
        ))
    return rows


def schedule_events(
    source: ResearchSource,
    scope: TemporalScope,
    *,
    now: datetime | None = None,
    limit: int = 6,
) -> tuple[dict[str, Any], ...]:
    """All explicit scheduling evidence in one source, not just the first.

    Coverage of a schedule question is bounded by the events the source text
    actually states. A source with no explicit in-window date returns ().
    Markdown tables are read as structured rows; prose is the fallback.
    """
    # Keep the title on its own line. Joining it to the first table row made
    # the title's month/year look like a schedule row ("December 2026" became
    # a 31 December event whose mission was the table header).
    text = f"{source.title}\n{source.content or ''}\n{source.snippet}"
    title_dates = _explicit_dates(f"{source.title} {source.url}")
    year_hint = (
        scope.start.year
        if scope.start is not None
        else (title_dates[0][0].year if title_dates else None)
    )
    table_rows = _markdown_schedule_rows(text, scope, year_hint)
    if table_rows:
        events = [(when, sentence, confirmed) for when, sentence, confirmed, _meta in table_rows]
        metadata = [meta for _when, _sentence, _confirmed, meta in table_rows]
    else:
        events = _schedule_matches(text, scope)
        metadata = [{} for _event in events]
    return tuple(
        {
            "date": when.date().isoformat(),
            "sentence": clause[:400],
            "confirmed": confirmed,
            "tentative": not confirmed,
            **meta,
        }
        for (when, clause, confirmed), meta in zip(events[: max(0, limit)], metadata)
    )


def schedule_evidence(
    source: ResearchSource, scope: TemporalScope, *, now: datetime | None = None
) -> dict[str, Any] | None:
    """Explicit scheduling evidence for a future-event question, or None.

    A date alone is not enough: the sentence must say the event is scheduled,
    planned or expected, so an article that merely mentions the year cannot be
    used to infer a launch or conference date. Kept as the single-event view
    for callers that only need to know whether a source is schedule evidence;
    ``schedule_events`` returns every event for answer coverage.
    """
    events = schedule_events(source, scope, now=now, limit=1)
    return dict(events[0]) if events else None


def filter_sources(
    sources: tuple[ResearchSource, ...],
    scope: TemporalScope,
    *,
    now: datetime | None = None,
    allow_undated: bool = False,
) -> tuple[tuple[ResearchSource, ...], tuple[str, ...]]:
    """Apply the interpreted window, with human-readable reasons.

    Recent windows reject reference material and stale pages. By default an
    undated page is rejected too: retrieval success is not evidence of
    currentness. The pre-read pass may set ``allow_undated=True`` so a page's
    own text has a chance to supply a publication date; the post-read pass is
    strict. Future windows keep only pages with an explicit scheduled date
    inside the window.
    """
    if not (scope.requires_freshness or scope.requires_schedule):
        return tuple(sources), ()

    kept: list[ResearchSource] = []
    notes: list[str] = []
    for source in sources:
        if scope.requires_freshness:
            if _is_reference(source):
                notes.append(
                    f"'{source.title}' is reference material without a verifiable "
                    f"publication date for {scope.label}; it was not treated as current reporting."
                )
                continue
            published = parse_publication_datetime(source.published_at)
            if published is None:
                if allow_undated:
                    # Keep the candidate for the page reader, but never count it
                    # as fresh: the final pass will require a date.
                    kept.append(source)
                else:
                    notes.append(
                        f"'{source.title}': publication date could not be verified "
                        f"inside {scope.label}; it was rejected rather than treated "
                        "as current."
                    )
                continue
            if scope.start is not None and published < scope.start:
                notes.append(
                    f"'{source.title}' was published {published.date().isoformat()}, "
                    f"before {scope.label}; it was rejected as stale."
                )
                continue
            if scope.end is not None and published > scope.end:
                notes.append(
                    f"'{source.title}' was published {published.date().isoformat()}, "
                    f"after {scope.label}; it was rejected."
                )
                continue
            kept.append(source)
            continue

        # Future window: require an explicit scheduled date in the source.
        evidence = schedule_evidence(source, scope, now=now)
        if evidence is None:
            notes.append(
                f"'{source.title}' contains no explicit scheduled date inside "
                f"{scope.label}; it was not used as schedule evidence."
            )
            continue
        kept.append(source)
    return tuple(kept), tuple(notes)


def temporal_diagnostics(
    question: str,
    sources: tuple[ResearchSource, ...],
    scope: TemporalScope,
    *,
    notes: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Structured, additive temporal diagnostics for the report."""
    source_dates: list[dict[str, Any]] = []
    verified = 0
    scheduled = 0
    schedule_rows: list[dict[str, Any]] = []
    for index, source in enumerate(sources, start=1):
        published = parse_publication_datetime(source.published_at)
        status = "unknown"
        if published is not None:
            if scope.start is not None and published < scope.start:
                status = "before_window"
            elif scope.end is not None and published > scope.end:
                status = "after_window"
            else:
                status = "within_window"
        if status == "within_window":
            verified += 1
        row: dict[str, Any] = {
            "source_index": index,
            "title": source.title,
            "published_at": source.published_at,
            "status": status,
        }
        if scope.requires_schedule:
            events = schedule_events(source, scope)
            if events:
                scheduled += 1
                row["status"] = "scheduled"
                schedule_rows.extend(
                    {"source_index": index, **event} for event in events
                )
        source_dates.append(row)

    if not (scope.requires_freshness or scope.requires_schedule):
        freshness_verified = True
    elif scope.requires_freshness:
        freshness_verified = bool(sources) and verified == len(sources)
    else:
        freshness_verified = False

    return {
        "temporal_scope": scope.label,
        "temporal_kind": scope.kind,
        "interpreted_start": scope.start.isoformat() if scope.start else "",
        "interpreted_end": scope.end.isoformat() if scope.end else "",
        "requires_freshness": scope.requires_freshness,
        "requires_schedule": scope.requires_schedule,
        "requires_after": scope.requires_after,
        "source_publication_dates": source_dates,
        "freshness_verified": freshness_verified,
        "schedule_verified": bool(sources) and scheduled == len(sources),
        "schedule_evidence": schedule_rows,
        "notes": list(notes),
    }


def is_current_events_query(question: str) -> bool:
    """Whether the question asks for current reporting rather than background."""
    scope = detect_temporal_scope(question)
    if scope.requires_freshness or scope.requires_schedule:
        return True
    if query_event_terms(question):
        return True
    return bool(re.search(r"\b(news|latest|recent|recently|announced|upcoming|scheduled)\b", question, re.IGNORECASE))
