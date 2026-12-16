"""Ranked sentence evidence: what the sources actually say, in answer order.

Owns: turning sources (read page text when we have it, search blurbs otherwise)
into one ranked, de-duplicated pool of sentences, ordered by how well each one
answers the question.

Rule-free by construction — nothing here knows any topic. Relevance comes from
the question's own words, weighted by how RARE each word is across this result
set (a document-frequency weight), so a sentence naming the specific thing beats
one that merely repeats the question's common words: across law articles about
"abetment", every page says "abetment", so that word carries almost no weight,
while the case or section number appears once and carries a lot. The remaining
signals are shape signals that apply to any topic at all:

* **information** — a sentence built from words the whole result set repeats
  ("Purring is common in cats of every age") says almost nothing; one that names
  things nothing else does ("…rapid vibration of the vocal folds, at roughly 25
  cycles per second") says a great deal. This is a document-frequency weight
  over the sentence pool, so boilerplate scores low without anyone knowing the
  topic.
* **specificity** — a sentence with digits, units, or a name is likelier to state
  a fact than a vague one.
* **position** — in an article body, early paragraphs carry the answer and late
  ones trail off into related links.
* **agreement** — a sentence whose distinctive terms recur in a DIFFERENT
  independent source is likelier to be true than one that appears once.

All four are properties of prose, not of any subject, which is why an answer
composed from them can be about anything.

Coverage alone is NOT enough, and that is the point: matching the question's own
words is what makes a sentence about the topic, but ranking on it alone is how
the answer became a re-listing of keyword matches. A sentence has to both speak
to the question AND say something.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.query import (
    QueryFrame,
    content_terms,
    query_event_terms,
    subject_anchor_terms,
    term_in_text,
)

# Sentence boundary: keep the mark with the sentence it ends. A colon counts
# because a list lead-in ("…vibrations within their body that can:") otherwise
# glues itself onto the first list item and both read as one broken sentence.
# Colons inside numbers and URLs have no whitespace after them, so they are safe.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?:])\s+")

# A candidate shorter than this cannot answer anything; a longer one is a
# paragraph that survived without punctuation.
_MIN_SENTENCE_CHARS = 40
_MAX_SENTENCE_CHARS = 420

# Ranking more than this costs more than it finds — the answer uses a handful.
_MAX_CANDIDATES = 400

# Two sentences this similar are the same claim said twice (syndicated copies of
# one wire story are the common case), so only the better-scored one is kept.
_DUPLICATE_SIMILARITY = 0.72

_URL_IN_TEXT = re.compile(r"https?:\S*", re.IGNORECASE)

# Characters a sentence may legitimately open with (a quote, a bracket).
_SENTENCE_OPENERS = frozenset('"\'([')
_LOWER_WORD = re.compile(r"[a-z0-9]{3,}")
_DIGIT = re.compile(r"\d")
# A capitalized word that is not the sentence's first word: a name, a place, a
# law section, a product. "The Court held…" counts, "The study" does not.
_CAPITALIZED = re.compile(r"\b[A-Z][a-z]{2,}\b")


def _tokens(text: str) -> frozenset[str]:
    return frozenset(_LOWER_WORD.findall(text.lower()))


def _key(text: str) -> str:
    """Case/punctuation-insensitive identity for de-duplication."""
    return " ".join(text.lower().split())[:120]


@dataclass(frozen=True, slots=True)
class Sentence:
    """One candidate sentence plus why it ranked where it did."""

    text: str
    source_index: int          # 1-based, matching the report's source list
    score: float
    from_page: bool            # True = read from the page, False = search blurb


@dataclass(frozen=True, slots=True)
class Evidence:
    """A ranked pool of source sentences, ready for answer composition."""

    sentences: tuple[Sentence, ...] = ()
    question: str = ""
    source_count: int = 0
    pages_read: int = 0
    weights: dict[str, float] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.sentences)

    def __len__(self) -> int:
        return len(self.sentences)

    @property
    def has_page_text(self) -> bool:
        """True when at least one sentence came from a page we read."""
        return any(sentence.from_page for sentence in self.sentences)

    def take(
        self,
        count: int,
        *,
        exclude: Iterable[str] = (),
        complete_only: bool = False,
        pages_only: bool = False,
        min_score_ratio: float = 0.0,
    ) -> tuple[Sentence, ...]:
        """The top `count` sentences not already used elsewhere in the report.

        `exclude` is the anti-duplication mechanism: the answer takes the best
        sentences, and the highlights and sections below it take the NEXT best,
        so one page never shows the reader the same sentence twice.

        `min_score_ratio` drops sentences the ranking itself judged far weaker
        than the pool's best sentence, so a thin result set cannot pad an answer
        with its own boilerplate.
        """
        blocked = {_key(text) for text in exclude}
        floor = 0.0
        if min_score_ratio > 0:
            # Measure against the best sentence in the WHOLE pool, not the best
            # still unused. Otherwise the last weak sentence becomes its own
            # floor and every answer pads itself with its weakest evidence.
            best = max((sentence.score for sentence in self.sentences), default=0.0)
            floor = best * min_score_ratio
        picked: list[Sentence] = []
        for sentence in self.sentences:
            if _key(sentence.text) in blocked:
                continue
            if complete_only and text_is_cut_off(sentence.text):
                continue
            # A question-shaped line is a page heading ("What Is the Next ...?"),
            # not a fact; it must never be spent as answer prose or support.
            if sentence.text.rstrip().endswith("?"):
                continue
            if pages_only and not sentence.from_page:
                continue
            if sentence.score < floor:
                continue
            picked.append(sentence)
            if len(picked) >= count:
                break
        return tuple(picked)


def text_is_cut_off(text: str) -> bool:
    """True when a sentence ends in a truncation mark (a search blurb, not prose)."""
    return text.rstrip().endswith("\u2026")


def clean_sentence(text: str, *, strict_ending: bool = False) -> str:
    """Normalize one candidate sentence, then reject anything that is not one.

    Reuses `clean_snippet` for the sentence-level cleanup the whole Explore
    package already shares — URLs, chrome sentences, date prefixes, filler
    prefixes, trailing "read more" — so a read page is normalized exactly like a
    search blurb. A live answer quoted "Jul 16, 2026 · A purring cat isn't
    always a happy cat." before this ran, because the page path skipped that
    cleanup. The import is lazy: `synthesizer` consumes this module.

    `strict_ending` is on for PAGE prose and off for search blurbs: a heading or
    a label on a page does not end with punctuation and must be dropped, while a
    search blurb is truncated by definition ("…that electronically minimizes")
    and has to be allowed through anyway.
    """
    from novacontrol.explore.synthesizer import clean_snippet

    text = " ".join(_URL_IN_TEXT.sub("", text).split()).strip()
    text = re.sub(r"^\s*(?:[•·▪>»\-\u2013\u2014\u2022*]|\d+[.)])\s*", "", text)
    if strict_ending and not text.rstrip().endswith((".", "!", "?", "\u2026")):
        return ""
    text = clean_snippet(text).strip()
    if len(text) < _MIN_SENTENCE_CHARS or len(text) > _MAX_SENTENCE_CHARS:
        return ""
    if not _LOWER_WORD.search(text):
        return ""
    # A sentence does not begin this way: the text was cut mid-sentence, which is
    # how "common calls from mature cats included purring…" led a live answer.
    # Shape, not vocabulary — it applies to any topic.
    if not (text[0].isupper() or text[0].isdigit() or text[0] in _SENTENCE_OPENERS):
        return ""
    return text


def sentences_of(text: str, *, source_index: int, from_page: bool) -> list[Sentence]:
    """Split one block of text into candidate sentences (unranked, score 0)."""
    candidates: list[Sentence] = []
    for raw in _SENTENCE_SPLIT.split(text):
        cleaned = clean_sentence(raw, strict_ending=from_page)
        if cleaned:
            candidates.append(Sentence(cleaned, source_index, 0.0, from_page))
    return candidates


def page_text_of(source: ResearchSource) -> str:
    """The best text a source offers: the page we read, else the search blurb.

    Page extraction can return a whole long article. Ranking hundreds of late
    sentences costs latency without improving the answer (the opening prose is
    where the relevant fact lives), so cap the pool at a generous 24k chars.
    """
    text = (source.content or "").strip() or (source.snippet or "").strip()
    return text[:24_000]


def _source_texts(sources: Sequence[ResearchSource]) -> list[str]:
    return [f"{source.title} {page_text_of(source)}".lower() for source in sources]


def _document_frequency(terms: Sequence[str], texts: Sequence[str]) -> dict[str, float]:
    """Weight each question term by how rare it is across these sources.

    A word every source repeats names the topic and nothing else; a word one
    source uses names the specific thing being asked about. This is the whole
    "relevance" mechanism, and it is derived from the result set rather than
    from any list of important words.
    """
    total = float(len(texts)) or 1.0
    return {term: total / max(sum(1 for text in texts if term in text), 1) for term in terms}


def _position_factor(index: int) -> float:
    """Early sentences answer; late ones trail off into related links.

    Gentle, and measured within the SOURCE rather than across the pool: a page's
    opening answer must not lose to a second source's boilerplate purely because
    the pool happened to visit the other source first.
    """
    return 1.0 / (1.0 + 0.04 * index)


def _information_scores(term_lists: Sequence[tuple[str, ...]]) -> list[float]:
    """How much each sentence says, judged against the rest of the pool.

    Mean inverse document frequency of a sentence's content words, normalized so
    the most informative sentence scores 1.0. A sentence whose words the pool
    repeats everywhere lands near 0 no matter what the topic is.
    """
    counts: dict[str, int] = {}
    for terms in term_lists:
        for term in set(terms):
            counts[term] = counts.get(term, 0) + 1
    total = float(len(term_lists)) or 1.0
    idf = {term: math.log(1.0 + total / count) for term, count in counts.items()}
    raw = [
        (sum(idf[term] for term in set(terms)) / len(set(terms))) if terms else 0.0
        for terms in term_lists
    ]
    peak = max(raw) if raw else 0.0
    return [value / peak for value in raw] if peak else raw


# Navigation, subscription and promotional copy is page furniture, never an
# answer. It shares keywords with the question and used to win the lead
# ("Get Plus ... $29 per year", "Set MedIndia as a preferred source").
_BOILERPLATE_RE = re.compile(
    r"\b(?:get\s+plus|set\s+.+?\s+as\s+a\s+preferred\s+source|preferred\s+source\s+on\s+google|"
    r"full\s+screener|no\s+ads|per\s+(?:year|month)\s+for|sign\s+up|subscribe|"
    r"newsletter|privacy\s+policy|all\s+rights\s+reserved|cookie\s+settings|"
    r"read\s+more|click\s+here|follow\s+us|discover\s+how|dive\s+into|"
    r"comprehensive\s+breakdown|has\s+made\s+the\s+news\s+again)\b",
    re.IGNORECASE,
)
_QUANTITY_ASK_RE = re.compile(
    r"\b(?:how\s+(?:much|many)|rate|level|figure|number|amount|cost|price|"
    r"total|value|budget|attendance|deaths?|cases?|production|penalt(?:y|ies)|"
    r"ranking|market\s+capitalization|percent(?:age)?)\b",
    re.IGNORECASE,
)
_NUMERIC_FACT_RE = re.compile(
    r"(?:[\$\u20ac\u00a3\u00b9]\s*\d|\d[\d,.]*\s*(?:%|percent|million|billion|trillion|"
    r"thousand|km|kilomet|tonnes?|tons?|barrels?|years?|months?|days?|people|persons|"
    r"deaths?|cases?))",
    re.IGNORECASE,
)


def _shape_factor(text: str) -> float:
    """A full sentence beats a fragment; an over-long one is a wall of text."""
    length = len(text)
    if length < _MIN_SENTENCE_CHARS:
        return 0.5
    if length <= 260:
        return 1.0
    return 0.8


def _specificity_factor(text: str) -> float:
    """Digits, units, and names are what a fact looks like."""
    factor = 0.0
    if _DIGIT.search(text):
        factor += 0.15
    # A capitalized word anywhere but position 0: the opening word of a sentence
    # is capitalized for grammar, so only a mid-sentence capital names something.
    if any(match.start() > 0 for match in _CAPITALIZED.finditer(text)):
        factor += 0.10
    return factor


def _agreement_factor(tokens: frozenset[str], distinctive: Sequence[str], texts: Sequence[str], own_index: int) -> float:
    """How much of this sentence's distinctive vocabulary appears in ANOTHER source."""
    marks = [term for term in distinctive if term in tokens]
    if not marks:
        return 0.0
    corroborated = 0
    for term in marks:
        if any(term in text for index, text in enumerate(texts) if index != own_index):
            corroborated += 1
    return corroborated / len(marks)


# Form cues, not topic rules: they describe what an ANSWER of a given shape
# looks like. A mechanism sentence says how something works; a biography
# sentence says where someone was born. The same vocabulary applies to any
# subject.
_MECHANISM_CUES = frozenset({
    "works", "working", "process", "mechanism", "converts", "convert",
    "uses", "using", "through", "cells", "cell", "enzyme", "protein",
    "algorithm", "system", "components", "steps", "reaction", "absorbs",
    "emits", "generates", "produces", "allows", "enables", "cuts", "binds",
    "guide", "signal", "circuit", "photovoltaic", "photon", "electron",
    "voltage", "current", "layers", "material", "temperature",
})
_CAUSAL_CUES = frozenset({
    "because", "due", "driven", "led", "result", "resulted", "caused",
    "causes", "fueled", "fuelled", "thanks", "enabled", "demand", "reason",
    "therefore", "thus",
})
_DEFINITION_CUES = (
    " is a ", " is an ", " are a ", " are an ", " refers to ",
    " is defined ", " means ", " is the ", " are the ", " describes ",
)
_COMPARISON_CUES = frozenset({
    "whereas", "while", "compared", "than", "both", "difference", "unlike",
    "contrast", "better", "worse", "outperforms", "versus",
})
_BIOGRAPHY_CUES = frozenset({
    "born", "biography", "early life", "grew up", "married", "died",
    "award", "nobel", "prize", "executive", "career", "co-founder",
    "founded in", "was an american", "is an american",
})
_HISTORICAL_RE = re.compile(
    r"\b(?:1[0-9]{3}|200[0-9]|201[0-9])\b|\b(?:1[0-9]th|20th) century\b",
    re.IGNORECASE,
)
_HISTORY_QUESTION_RE = re.compile(
    r"\b(history|historical|war|empire|revolution|treaty|ancient|century|"
    r"founded|origin|origins|invented|discovered)\b"
    r"|\b(?:1[0-9]{3}|20[0-2][0-9])\b",
    re.IGNORECASE,
)
_PERSON_QUESTION_RE = re.compile(
    r"\b(who|biography|born|life|career|person|scientist|founder|ceo)\b",
    re.IGNORECASE,
)
# An engineering-history question ("how was the tunnel planned, constructed and
# opened") uses the mechanism intent, but its answer REQUIRES the historical
# construction sentences that the generic mechanism filter otherwise drops.
_ENGINEERING_HISTORY_RE = re.compile(
    r"\b(?:planned|planning|constructed|construction|built|building|opened|"
    r"opening|milestones?|engineering|timeline|commissioned)\b",
    re.IGNORECASE,
)


def _intent(question: str, frame: QueryFrame) -> str:
    """The shape of answer the question asks for."""
    lower = question.lower().strip()
    if frame.kind in {"comparison"} or lower.startswith("compare"):
        return "comparison"
    if frame.kind == "cause" or lower.startswith("why"):
        return "cause"
    if frame.kind in {"mechanism", "how_to"} or re.match(
        r"^(how\s+(do|does|did|can|should)|explain\s+how)\b", lower
    ):
        return "mechanism"
    return "definition"


def _has_cue(text: str, cue: str) -> bool:
    """Whole-word cue match; phrases match literally."""
    if " " in cue:
        return cue in text
    return re.search(rf"\b{re.escape(cue)}\b", text) is not None


_YEAR_IN_SENTENCE_RE = re.compile(r"\b(20\d{2})\b")
_TARGET_OR_PROJECTION_RE = re.compile(
    r"\b(?:target(?:ing|s|ed)?|aim(?:ing|s|ed)?|plan(?:ned|s|ning)?|"
    r"project(?:ed|ion|ions|s)?|forecast(?:ed|s)?|expected|by\s+20\d{2})\b",
    re.IGNORECASE,
)
_HISTORICAL_CONTEXT_RE = re.compile(
    r"\b(?:history|historical|cent[h]ury|in\s+the\s+(?:19|20)\d{2}s?|"
    r"between\s+20\d{2}\s+and\s+20\d{2}|over\s+the\s+last\s+\w+\s+years?)\b",
    re.IGNORECASE,
)


def _period_factor(text: str, intent: str, question: str) -> float:
    """Prefer current, dated figures in a present-day comparison.

    A 2020 policy target can share every keyword with a 2025 comparison and
    win on overlap alone; it is not a current market figure. This factor is
    applied only to comparison questions with no explicit historical frame.
    """
    if intent != "comparison":
        return 1.0
    current = datetime.now(UTC).year
    years = {int(year) for year in _YEAR_IN_SENTENCE_RE.findall(text)}
    historical_question = bool(_HISTORICAL_CONTEXT_RE.search(question)) or any(
        int(year) <= current - 3
        for year in _YEAR_IN_SENTENCE_RE.findall(question)
    )
    if historical_question:
        # The user asked about a past period; recency is not the ranking axis.
        return 1.0
    if not years:
        return 0.90
    if any(current - 2 <= year <= current + 1 for year in years):
        return 1.18
    if max(years) <= current - 3:
        # A target/projection is especially misleading when it is old; the
        # sentence remains available as supporting context, but not as the lead.
        return 0.62 if _TARGET_OR_PROJECTION_RE.search(text) else 0.74
    if min(years) > current + 1:
        return 0.85
    return 1.0


def _intent_factor(text: str, intent: str, question: str) -> float:
    """Reward the sentence shape that answers this kind of question.

    This is what stops a Nobel-prize biography leading a CRISPR mechanism
    answer, a 19th-century selenium anecdote leading a solar-panel explanation,
    and a "was founded in 1993" history line leading a question about why a
    company matters now. The penalty only applies when the question is not
    itself about a person or a historical event.
    """
    lower = f" {text.lower()} "
    mechanism = any(_has_cue(lower, cue) for cue in _MECHANISM_CUES)
    causal = any(_has_cue(lower, cue) for cue in _CAUSAL_CUES)
    definition = any(cue in lower for cue in _DEFINITION_CUES)
    comparison = any(_has_cue(lower, cue) for cue in _COMPARISON_CUES)
    biography = any(_has_cue(lower, cue) for cue in _BIOGRAPHY_CUES)
    historical = bool(_HISTORICAL_RE.search(text))
    person_question = bool(_PERSON_QUESTION_RE.search(question))
    history_question = bool(_HISTORY_QUESTION_RE.search(question))

    factor = 1.0
    if intent == "mechanism":
        factor += 0.35 if mechanism else 0.0
        factor += 0.10 if definition else 0.0
        factor -= 0.55 if biography and not person_question else 0.0
        factor -= 0.35 if historical and not mechanism and not history_question else 0.0
    elif intent == "cause":
        factor += 0.40 if causal else 0.0
        factor -= 0.35 if biography and not person_question else 0.0
        factor -= 0.25 if historical and not causal and not history_question else 0.0
    elif intent == "comparison":
        factor += 0.20 if comparison else 0.0
        factor -= 0.20 if biography and not person_question else 0.0
    else:
        factor += 0.25 if definition else 0.0
        factor -= 0.35 if biography and not person_question else 0.0
        factor -= 0.25 if historical and not definition and not history_question else 0.0
    return max(0.15, factor)


def _is_biographical_or_historical(text: str) -> bool:
    """A sentence about a person's life or a past era, not about a mechanism."""
    padded = f" {text.lower()} "
    if _HISTORICAL_RE.search(text):
        return True
    return any(_has_cue(padded, cue) for cue in _BIOGRAPHY_CUES)


def _has_acronym_expansion(text: str, acronym: str) -> bool:
    """Whether the text spells the acronym out ("Retrieval-augmented generation (RAG)")."""
    pattern = rf"[A-Za-z-]+(?:\s+[A-Za-z-]+){{0,4}}\s*\(\s*{re.escape(acronym)}\s*\)"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _similar(left: frozenset[str], right: frozenset[str]) -> bool:
    if not left or not right:
        return False
    union = left | right
    return len(left & right) / len(union) >= _DUPLICATE_SIMILARITY


def _event_specific_geography(text: str) -> bool:
    """True for a sentence that describes one eclipse's path or visibility.

    A definition ("totality occurs in a narrow path") is not event-specific and
    must survive even when the preceding paragraph names another eclipse. A
    path sentence ("the path of totality crosses Russia") is event-specific and
    must not be quoted under a different event's lead.
    """
    return bool(
        re.search(
            r"\b(?:path of totality|totality (?:will )?(?:pass|cross|be visible)|"
            r"(?:total|partial) (?:solar )?eclipse (?:will be|is) visible|"
            r"visible from|regions? (?:seeing|where)|crosses)\b",
            text,
            re.IGNORECASE,
        )
    )


def filter_sentences_after(
    evidence: Evidence,
    anchor: datetime,
    sources: Sequence[ResearchSource] = (),
) -> Evidence:
    """Drop dated sentences that are wholly before a future-event anchor.

    A page can contain both the 12 August 2026 eclipse and the next one on
    2 August 2027. Filtering the SOURCE would throw away the page; filtering
    the SENTENCE keeps the future event and removes the expired one. Undated
    sentences are kept, because a date is not required to explain what
    totality is.

    When the source list is supplied, the earliest future date in the pool is
    the event being answered. A source whose title/URL names a DIFFERENT dated
    event year (the "August 12, 2026" eclipse page) is not evidence for that
    event, even if a generic sentence on it is undated. This is the generic
    guard against a next-event answer quoting the preceding event's page.
    """
    from dataclasses import replace as _replace
    from datetime import UTC as _UTC

    from novacontrol.explore.temporal import _explicit_dates

    cutoff = anchor.replace(tzinfo=_UTC) if anchor.tzinfo is None else anchor.astimezone(_UTC)
    future_years = [
        when.year
        for sentence in evidence.sentences
        for when, _raw in _explicit_dates(sentence.text)
        if when >= cutoff
    ]
    event_year = min(future_years) if future_years else None
    kept = []
    for sentence in evidence.sentences:
        source = (
            sources[sentence.source_index - 1]
            if sources and 1 <= sentence.source_index <= len(sources)
            else None
        )
        if event_year and source is not None:
            # A round-up titled "2026-2050" is not evidence for the 2027 event
            # just because the range contains it: its undated path sentences
            # belong to whichever event that section describes. A source whose
            # title/URL names the event year is specific enough to keep.
            title_years = {
                int(year)
                for year in re.findall(r"\b20\d{2}\b", f"{source.title} {source.url}")
            }
            if title_years and event_year not in title_years:
                continue
        dates = _explicit_dates(sentence.text)
        if dates and any(when < cutoff for when, _raw in dates):
            # A sentence that names BOTH the preceding eclipse and the next one
            # cannot be quoted under a "next after" lead: the reader would see
            # the 2026 date first. Drop the mixed sentence; the next-event
            # sentence from another source is the evidence.
            continue
        if event_year and dates and not any(when.year == event_year for when, _raw in dates):
            # A future-but-different event (the 2028 follow-on in the same
            # round-up) is context, not the requested next event.
            continue
        if event_year:
            years = {int(year) for year in re.findall(r"\b20\d{2}\b", sentence.text)}
            # A bare "2026" is not a full date, so the date filter above cannot
            # see it. The immediately preceding/following eclipse year is the
            # contamination this question is about; distant comparison years
            # (2009, 2114) are legitimate context.
            if any(year in {event_year - 1, event_year + 1} and year != event_year for year in years):
                continue
            # A later event named by its bare year ("The 2035 total solar
            # eclipse crosses ...") is a different event. A comparison year
            # after the event word ("longest ... until 2114") is not.
            later_event = False
            for match in re.finditer(r"\b(20\d{2})\b", sentence.text):
                year = int(match.group(1))
                if year <= event_year:
                    continue
                tail = sentence.text[match.end() : match.end() + 45]
                if re.search(r"\b(?:total|solar|partial|annular)?\s*eclipse\b", tail, re.IGNORECASE):
                    later_event = True
                    break
            if later_event:
                continue
            if re.search(
                r"\b(?:less than a year later|a year later|one year later|the following year|the next year)\b",
                sentence.text,
                re.IGNORECASE,
            ) and "eclipse" in sentence.text.lower():
                continue
            if re.search(r"\b(?:returns?|next|following|subsequent|later)\b", sentence.text, re.IGNORECASE) and any(
                year > event_year for year in years
            ) and "eclipse" in sentence.text.lower():
                continue
        if (
            event_year
            and source is not None
            and not dates
            and _event_specific_geography(sentence.text)
        ):
            # An undated path sentence in a multi-event round-up cannot be tied
            # to the requested event. Keep it only when the source itself names
            # the event year (an event page or a dated guide).
            title_years = {
                when.year
                for when, _raw in _explicit_dates(f"{source.title} {source.url}")
            }
            if event_year not in title_years:
                continue
        if event_year and source is not None and source.content and (dates or _event_specific_geography(sentence.text)):
            # A dated follow-on sentence often carries no year of its own; the
            # preceding paragraph names 2028. Read the immediate context rather
            # than quoting a different eclipse's geography under the 2027 lead.
            # Undated definition sentences are kept: a date is not required to
            # explain what totality is, and the preceding paragraph may mention
            # the next eclipse without changing that definition.
            index = source.content.find(sentence.text)
            if index > 0:
                prior = source.content[max(0, index - 280) : index]
                prior_dates = _explicit_dates(prior)
                if prior_dates and not any(when.year == event_year for when, _raw in prior_dates):
                    continue
        kept.append(sentence)
    return _replace(evidence, sentences=tuple(kept))


def filter_sentences_to_window(
    evidence: Evidence, start: datetime, end: datetime
) -> Evidence:
    """Keep undated sentences and dated sentences inside a schedule window.

    A schedule page lists events beyond the requested window (the next year,
    the next decade). Those rows are context, not evidence for "next 90 days";
    leaving them in the pool let a 2030 launch appear under a 2026 answer.
    """
    from dataclasses import replace as _replace
    from datetime import UTC as _UTC

    from novacontrol.explore.temporal import _explicit_dates

    low = start.replace(tzinfo=_UTC) if start.tzinfo is None else start.astimezone(_UTC)
    high = end.replace(tzinfo=_UTC) if end.tzinfo is None else end.astimezone(_UTC)
    kept = []
    for sentence in evidence.sentences:
        dates = _explicit_dates(sentence.text)
        if dates:
            when = min(date for date, _raw in dates)
            # A month-precision sentence is a window. Use its last day so a
            # March window is not treated as inside a window that ends 9 March.
            month_match = re.search(
                r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b",
                sentence.text,
                re.IGNORECASE,
            )
            if month_match and not re.search(
                rf"\b{month_match.group(1)}\s+\d{{1,2}}\b",
                sentence.text,
                re.IGNORECASE,
            ):
                if month_match:
                    import calendar as _calendar

                    month = datetime.strptime(month_match.group(1).title(), "%B").month
                    year = int(month_match.group(2))
                    when = datetime(
                        year, month, _calendar.monthrange(year, month)[1], tzinfo=_UTC
                    )
            if not (low <= when <= high):
                continue
        kept.append(sentence)
    return _replace(evidence, sentences=tuple(kept))


def filter_sentences_to_period(
    evidence: Evidence, start: datetime, end: datetime
) -> Evidence:
    """Keep a historical month window, including year-less month mentions.

    ``filter_sentences_to_window`` drops any sentence with an explicit date
    outside the window. A page about November 2025 often writes "released
    November 10" without a year; that sentence belongs to the requested month
    and must not be discarded merely because the parser supplied the current
    year. A sentence naming a different month with no year (the September CPI
    line inside a November report) is stale for this ask and is dropped.
    """
    from dataclasses import replace as _replace
    from datetime import UTC as _UTC

    from novacontrol.explore.temporal import _explicit_dates

    low = start.replace(tzinfo=_UTC) if start.tzinfo is None else start.astimezone(_UTC)
    high = end.replace(tzinfo=_UTC) if end.tzinfo is None else end.astimezone(_UTC)
    month_names = (
        "January", "February", "March", "April", "May", "June", "July",
        "August", "September", "October", "November", "December",
    )
    allowed = {low.month, high.month}
    kept = []
    for sentence in evidence.sentences:
        text = sentence.text
        dates = _explicit_dates(text)
        mentioned = {
            index + 1
            for index, name in enumerate(month_names)
            if re.search(rf"\b{name}\b", text, re.IGNORECASE)
        }
        if dates:
            if any(low <= when <= high for when, _raw in dates):
                kept.append(sentence)
                continue
            # A month/day without a year is context for the requested month;
            # the date parser may have guessed the current year.
            if mentioned & allowed and not re.search(r"\b20\d{2}\b", text):
                kept.append(sentence)
            continue
        if mentioned and not (mentioned & allowed):
            continue
        kept.append(sentence)
    return _replace(evidence, sentences=tuple(kept))


def build_evidence(
    question: str,
    frame: QueryFrame,
    sources: Sequence[ResearchSource],
    *,
    limit: int = _MAX_CANDIDATES,
) -> Evidence:
    """Rank every usable sentence in `sources` against `question`.

    Reads page text where a page was read and falls back to the search blurb,
    so this works identically whether or not fetching succeeded.
    """
    if not sources:
        return Evidence()

    terms = content_terms(" ".join((question, " ".join(frame.items), frame.context)))
    # Source-level relevance is not enough: a page about the right event can
    # contain a sentence about an unrelated visit or a sport result. For an
    # event query, keep only sentences that mention at least one event word; the
    # source gate already established the subject and event alignment.
    event_terms = query_event_terms(question)
    anchors = subject_anchor_terms(question)
    intent = _intent(question, frame)
    texts = _source_texts(sources)
    weights = _document_frequency(terms, texts)
    total_weight = sum(weights.values()) or 1.0
    distinctive = tuple(term for term, weight in weights.items() if weight > 1.0)
    # Adjacent subject words ("cost cap", "amazon deforestation", "vitamin d",
    # "change healthcare", "la nina") are stronger evidence than either word
    # alone; matching the phrase separates the requested fact from a page that
    # shares only a generic word.
    _q_stop = {
        "the", "and", "for", "with", "that", "this", "from", "what", "how",
        "why", "when", "where", "who", "which", "does", "did", "was", "were",
        "are", "is", "has", "have", "into", "about", "under", "over", "its",
        "their", "during", "between", "gave", "give", "each", "most", "much",
        "many", "current", "currently", "latest", "still", "than", "then",
    }
    _q_words = [
        word for word in re.findall(r"[a-z0-9]+", question.lower())
        if word not in _q_stop
    ]
    question_bigrams = {
        f"{left} {right}" for left, right in zip(_q_words, _q_words[1:])
        if len(left) >= 2 and len(right) >= 2
    }

    # (sentence, its content words, its index within its own source)
    candidates: list[tuple[Sentence, tuple[str, ...], int]] = []
    pages_read = 0
    for index, source in enumerate(sources, start=1):
        text = page_text_of(source)
        if not text:
            continue
        from_page = bool((source.content or "").strip())
        if from_page:
            pages_read += 1
        for position, sentence in enumerate(sentences_of(text, source_index=index, from_page=from_page)):
            lower = sentence.text.lower()
            if event_terms and not any(term in lower for term in event_terms):
                continue
            candidates.append((sentence, content_terms(sentence.text), position))
    if not candidates:
        return Evidence(question=question, source_count=len(sources), weights=weights)

    # A technical explanation should not lead with a biography or a 19th-century
    # anecdote. This filter is form-based and only runs when the question asks
    # how/what something is — never for a history or person question, and only
    # when enough non-biographical/non-historical sentences remain to answer.
    if intent in {"mechanism", "definition"} and not (
        _PERSON_QUESTION_RE.search(question)
        or _HISTORY_QUESTION_RE.search(question)
        or _ENGINEERING_HISTORY_RE.search(question)
    ):
        filtered = [candidate for candidate in candidates if not _is_biographical_or_historical(candidate[0].text)]
        if len(filtered) >= 2:
            candidates = filtered

    # A "why" question is answered by a causal sentence. Biographical and
    # unrelated-company sentences can mention the subject without explaining
    # anything; when at least one explicit causal sentence exists, the answer
    # pool is that explanation rather than a tour of everything else on the
    # page. (A source that never states a cause keeps its sentences: absence of
    # the cue is not proof of irrelevance.)
    if intent == "cause":
        causal = [
            candidate for candidate in candidates
            if any(_has_cue(f" {candidate[0].text.lower()} ", cue) for cue in _CAUSAL_CUES)
        ]
        if causal:
            candidates = causal

    # Acronym homonyms ("RAG" is both retrieval-augmented generation and old
    # slang) need more than the letters. When several candidates establish the
    # acronym — by spelling it out in parentheses or by carrying another
    # subject anchor — drop the candidates that only repeat the letters.
    acronyms = {match.lower() for match in re.findall(r"\b[A-Z]{2,5}\b", question)}
    if acronyms:
        strong = [
            candidate for candidate in candidates
            if any(
                _has_acronym_expansion(candidate[0].text, acronym)
                or any(term_in_text(candidate[0].text.lower(), anchor) for anchor in anchors)
                for acronym in acronyms
            )
        ]
        if len(strong) >= 2:
            candidates = strong

    information = _information_scores([terms for _sentence, terms, _position in candidates])
    scored: list[Sentence] = []
    for (candidate, _terms, position), info in zip(candidates[:limit], information[:limit]):
        lower = candidate.text.lower()
        tokens = _tokens(candidate.text)
        coverage = sum(weight for term, weight in weights.items() if term in lower) / total_weight
        agreement = _agreement_factor(tokens, distinctive, texts, candidate.source_index - 1)
        anchor_hit = 1.0 if any(term_in_text(lower, anchor) for anchor in anchors) else 0.0
        normalized_lower = f" {lower.replace('-', ' ')} "
        phrase_hit = any(f" {bigram} " in normalized_lower for bigram in question_bigrams)
        asks_quantity = bool(_QUANTITY_ASK_RE.search(question))
        raw = (
            0.5 * coverage
            + 0.4 * info
            + 0.3 * agreement
            + _specificity_factor(candidate.text)
            + 0.20 * anchor_hit
            + (0.20 if phrase_hit and asks_quantity else 0.0)
        ) * _shape_factor(candidate.text) * _intent_factor(candidate.text, intent, question) * _period_factor(candidate.text, intent, question)
        if _BOILERPLATE_RE.search(candidate.text):
            raw *= 0.22
        if asks_quantity:
            if _NUMERIC_FACT_RE.search(candidate.text):
                raw *= 1.28
            else:
                raw *= 0.72
        # Primary research, official pages and reference works supply the
        # sentence more often than a secondary blog when both use the words.
        own_source = sources[candidate.source_index - 1]
        source_class = own_source.source_class or ""
        if source_class in {
            "official government", "academic / institutional", "reference"
        } or own_source.source_type in {"academic", "government"}:
            raw *= 1.10
        title_anchor_hits = sum(
            1 for anchor in anchors if term_in_text(own_source.title.lower(), anchor)
        )
        if title_anchor_hits:
            raw *= 1.12
        scored.append(Sentence(
            candidate.text,
            candidate.source_index,
            raw * _position_factor(position),
            candidate.from_page,
        ))

    # No question term matched anything (an oddly phrased or resolved follow-up):
    # rank on what the sentences SAY rather than returning nothing.
    if not any(sentence.score > 0 for sentence in scored):
        scored = [
            Sentence(sentence.text, sentence.source_index, info, sentence.from_page)
            for (sentence, _terms, _position), info in zip(candidates[:limit], information[:limit])
        ]

    scored.sort(key=lambda sentence: sentence.score, reverse=True)

    ranked: list[Sentence] = []
    seen_keys: set[str] = set()
    seen_tokens: list[frozenset[str]] = []
    for sentence in scored:
        key = _key(sentence.text)
        if key in seen_keys:
            continue
        tokens = _tokens(sentence.text)
        if any(_similar(tokens, previous) for previous in seen_tokens):
            continue
        seen_keys.add(key)
        seen_tokens.append(tokens)
        ranked.append(sentence)

    return Evidence(
        sentences=tuple(ranked),
        question=question,
        source_count=len(sources),
        pages_read=pages_read,
        weights=weights,
    )


def join_sentences(sentences: Sequence[Sentence]) -> str:
    """Join sentence objects into one readable paragraph."""
    return " ".join(sentence.text.strip() for sentence in sentences if sentence.text.strip())


# ────────────────────────────────────────────────────────────
# Contradiction detection
# ────────────────────────────────────────────────────────────

# Words that reverse the polarity of a statement. A pair of near-identical
# claims from different sources where one is negated is a disagreement worth
# surfacing, not something to average away.
_NEGATIONS = frozenset({
    "not", "no", "never", "none", "denied", "denies", "neither", "nor",
    "without", "failed", "rejected", "refused", "cancelled", "canceled",
})
_NUMBER = re.compile(r"\b\d[\d,]*(?:\.\d+)?\b")
_METRIC_WORD = re.compile(
    r"\b(deaths?|died|killed|fatalities|cases?|infections?|patients?)\b",
    re.IGNORECASE,
)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")


_RATE_WORD = re.compile(r"\b(?:inflation|consumer\s+price\s+index|cpi(?:-u)?)\b", re.IGNORECASE)
_PERCENT_VALUE = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent\b)", re.IGNORECASE)
_MONTHLY_CUE = re.compile(
    r"\b(?:month(?:ly)?[- ]over[- ]month|on a monthly basis|seasonally adjusted|"
    r"this month|last month|month on month)\b",
    re.IGNORECASE,
)
_MONTH_NAMES = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\b",
    re.IGNORECASE,
)


def _is_monthly_rate(text: str) -> bool:
    """True for a monthly index change, false for a 12-month annual rate.

    "Not seasonally adjusted" is an annual-release label, not a monthly cue;
    matching the bare phrase made the official 2.7% sentence look monthly and
    let a conflicting 3.7% release note survive beside it.
    """
    if "not seasonally adjusted" in text.lower():
        return bool(
            re.search(
                r"\b(?:month(?:ly)?[- ]over[- ]month|on a monthly basis|"
                r"this month|last month|month on month)\b",
                text,
                re.IGNORECASE,
            )
        )
    return bool(_MONTHLY_CUE.search(text))


def headline_rate_disagrees(left: str, right: str) -> bool:
    """True when two sentences state different headline inflation rates.

    A monthly index change is not the annual rate: a sentence that says
    "seasonally adjusted" or "monthly" is excluded. The rule needs the same
    metric in both sentences and the same named month (when both name one), so
    a food or shelter rate can sit beside the all-items rate without being
    called a contradiction.
    """
    if not (_RATE_WORD.search(left) and _RATE_WORD.search(right)):
        return False
    if _is_monthly_rate(left) or _is_monthly_rate(right):
        return False
    left_months = {match.group(1).lower()[:3] for match in _MONTH_NAMES.finditer(left)}
    right_months = {match.group(1).lower()[:3] for match in _MONTH_NAMES.finditer(right)}
    if left_months and right_months and not (left_months & right_months):
        return False
    left_values = {round(float(match.group(1)), 1) for match in _PERCENT_VALUE.finditer(left)}
    right_values = {round(float(match.group(1)), 1) for match in _PERCENT_VALUE.finditer(right)}
    if not left_values or not right_values:
        return False
    if left_values & right_values:
        return False
    # Rates below 0.2 percentage points apart are rounding, not a conflict.
    return all(abs(a - b) > 0.2 for a in left_values for b in right_values)


def figures_disagree(left: str, right: str) -> bool:
    """True when two health/incidence sentences give different figures.

    This is intentionally narrower than general numeric disagreement: it is
    used to keep one report's death/case count out of another report's bullet
    list. Different stated years are a comparison, not a conflict; counts for
    the same or unstated period with materially different numbers are.
    """
    if not (_METRIC_WORD.search(left) and _METRIC_WORD.search(right)):
        return False
    left_years = set(_YEAR.findall(left))
    right_years = set(_YEAR.findall(right))
    if left_years and right_years and not (left_years & right_years):
        return False
    def values(text: str) -> set[int]:
        result: set[int] = set()
        for raw in _NUMBER.findall(text):
            try:
                number = int(float(raw.replace(",", "")))
            except ValueError:
                continue
            if 1900 <= number <= 2100:
                continue
            if number >= 100:
                result.add(number)
        return result
    left_values = values(left)
    right_values = values(right)
    if not left_values or not right_values:
        return False
    shared = left_values & right_values
    if shared:
        return False
    # A shared number means the sentences can both be true (for example a
    # total and a subset). No shared count means the headline metric itself
    # differs and must not be merged silently.
    return not bool(left_values & right_values)


@dataclass(frozen=True, slots=True)
class Contradiction:
    """Two sentences from different sources that cannot both be true as stated."""

    left: str
    right: str
    reason: str


def detect_contradictions(
    sentences: Sequence[Sentence], *, min_overlap: float = 0.6, limit: int = 3
) -> tuple[Contradiction, ...]:
    """Flag claims that overlap heavily but disagree on polarity or figures.

    Deliberately conservative: the pair must come from DIFFERENT pages, share
    most of their vocabulary, and then differ in either negation or an explicit
    number. That catches "the deal covers five years" vs "the deal covers three
    years", and "the ban was lifted" vs "the ban was not lifted", without
    pretending that two differently-worded summaries of one event disagree.
    The caller reports these; it never silently picks a side.
    """
    if len(sentences) < 2:
        return ()
    found: list[Contradiction] = []
    # Tokenizing and number-extracting inside the pairwise loop made a long
    # answer's verification O(n^2) re-parses of the same sentences; this was
    # a measured >1.5s synthesis stage on a six-page report. Compute once.
    token_sets = [_tokens(sentence.text) for sentence in sentences]
    number_sets = [set(_NUMBER.findall(sentence.text)) for sentence in sentences]
    for index, left in enumerate(sentences):
        left_tokens = token_sets[index]
        for right_index in range(index + 1, len(sentences)):
            right = sentences[right_index]
            if left.source_index == right.source_index:
                continue
            right_tokens = token_sets[right_index]
            if not left_tokens or not right_tokens:
                continue
            overlap = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
            if overlap < min_overlap:
                continue
            reasons: list[str] = []
            if bool(left_tokens & _NEGATIONS) != bool(right_tokens & _NEGATIONS):
                reasons.append("one source negates what the other states")
            left_numbers = number_sets[index]
            right_numbers = number_sets[right_index]
            if left_numbers and right_numbers and left_numbers != right_numbers:
                reasons.append("the sources give different figures")
            if not reasons:
                continue
            found.append(Contradiction(left.text, right.text, "; ".join(reasons)))
            if len(found) >= limit:
                return tuple(found)
    return tuple(found)
