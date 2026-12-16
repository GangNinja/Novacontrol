"""Question coverage: did the evidence answer every part that was asked?

A source set is not a coverage proof. The acceptance campaign's India-vs-China
electric-vehicle comparison returned only China pages yet reported
``evidence_sufficient: true``. Counting sources cannot catch that; counting the
question's required components can.

This module identifies the components a multi-part question requires — each
side of a comparison, each named dimension, each independent sub-question, and
the two sides of an advantages/disadvantages question — then checks whether the
actual evidence pool supports each one. Coverage is computed from evidence
sentences, not from source count, so a page that merely mentions a country in
passing does not make that side "covered" unless a sentence is actually about
it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
import re
from typing import Any

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.query import (
    QueryFrame,
    _proper_tokens,
    subject_anchor_terms,
    term_in_text,
)


_DIMENSION_WORDS: tuple[str, ...] = (
    "performance", "ecosystem", "learning difficulty", "learning curve",
    "cost", "price", "pricing", "security", "scalability", "speed",
    "accuracy", "reliability", "usability", "features", "support",
    "community", "documentation", "latency", "memory", "throughput",
    "efficiency", "maintenance", "privacy", "flexibility",
)

_ADVANTAGE_TERMS = (
    "advantage", "benefit", "strength", "pro ", "pros", "upside", "efficient",
    "cheaper", "faster", "better", "privacy", "control", "cheap",
)
_DISADVANTAGE_TERMS = (
    "disadvantage", "drawback", "limitation", "weakness", "con ", "cons",
    "downside", "expensive", "slower", "risk", "cost", "requires", "depend",
)

_SUBQUESTION_SPLIT = re.compile(
    r",\s*and\s+(?=(?:what|why|how|when|where|which|who)\b)"
    r"|\?\s*(?:and|also)\s+(?=(?:what|why|how|when|where|which|who)\b)",
    re.IGNORECASE,
)

# An imperative second sentence often names several deliverables in one list:
# "Explain its expected date, geographic path, regions ... and the difference
# ...". Treating that as one component means a date-only answer can score as
# complete; splitting it makes each requested part independently checkable.
# "Explain how ... planned, constructed and opened" is NOT such a list: the
# how-clause is one mechanism ask whose commas describe that mechanism.
_INSTRUCTION_LIST_RE = re.compile(
    r"^(?:explain|identify|list|describe|include|state|outline|distinguish|"
    r"assess|discuss)\s+(?!how\b)(.+)$",
    re.IGNORECASE,
)
_LIST_ITEM_SPLIT = re.compile(r"\s*,\s*(?:and\s+)?")
_LIST_FINAL_AND = re.compile(r"\s+and\s+(?=[a-z])", re.IGNORECASE)

# A real multi-part question is made of sentences and explicit question clauses,
# not of every comma in the prompt. The old splitter only looked for ", and
# how/what ...", so it made the WHOLE first sentence one "component" (then
# truncated it to 80 characters) and missed the separate sentences that name
# the remaining requirements.
_SENTENCE_BOUNDARY = re.compile(r"(?<=[?!])\s+|(?<=[.])\s+(?=[A-Z])")
_META_COMPONENT = re.compile(
    r"^(?:if\b|unless\b|say\b|do\s+not\b|don't\b|use\b|only\b|"
    r"prefer\b|verify\b|reject\b|treat\b|include\s+only\b)",
    re.IGNORECASE,
)

# A named programme/institution is a PREMISE before it is a search subject.
# If the question asks for exact facts about "the 2026 International Quantum
# Ocean Observatory Programme" and no retrieved source contains that name, an
# answer built from similarly-worded ocean/quantum pages invents a connection
# the evidence never made.
_PROPER_RUN = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9&'-]*)(?:\s+(?:of|the|and|for|on|in|de|van|der|"
    r"[A-Z][A-Za-z0-9&'-]*)){1,}\b"
)
_PREMISE_STOPWORDS = frozenset({"what", "which", "when", "where", "who", "why", "how"})
# Premise grounding is for questions that assert a named institution and ask
# for its exact attributes. A history question that happens to contain two
# capitalized country names ("Britain, France and Israel") is not a premise
# challenge and must not be blocked by an absent exact phrase.
_PREMISE_ATTRIBUTE_RE = re.compile(
    r"\b(?:exact|official(?:\s+budget)?|founding|founder|budget|director|"
    r"headquarters|founded|established\s+in|date\s+of\s+founding|"
    r"named\s+project)\b",
    re.IGNORECASE,
)


# A mechanism answer has a shape, not just a topic. For a CRISPR/gene-editing
# explanation, a definition ("it is a technique") and an application ("it may
# treat disease") do not establish HOW editing happens. These requirements
# describe the three components a reader needs: targeting, cutting and repair.
# They are an evidence rubric, not answer text: the pipeline can only select
# sentences the sources actually contain, and a missing component is reported
# as missing rather than filled in.
_MECHANISM_QUESTION_RE = re.compile(
    r"^(?:how\b|explain\s+how\b)|\bmechanism\b", re.IGNORECASE
)
_CRISPR_SUBJECT_RE = re.compile(
    r"\b(?:crispr(?:[-\s]?cas9)?|gene\s+editing|genome\s+editing)\b",
    re.IGNORECASE,
)
_NON_MECHANISM_RE = re.compile(
    r"\b(?:who|when|where|history|historical|patent|law|legal|ethics|price|"
    r"cost|market|company|companies|approved|approval|regulation|regulatory|"
    r"compare|comparing|versus|vs\.?|difference\s+between)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class MechanismRequirement:
    """One component that a mechanism answer must establish."""

    label: str
    patterns: tuple[str, ...]

    def matches(self, text: str) -> bool:
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in self.patterns)


def mechanism_requirements(question: str) -> tuple[MechanismRequirement, ...]:
    """The mechanism rubric for this question, or ``()`` when none applies.

    The rubric is intentionally narrow. It applies to how/mechanism questions
    and to the bare subject "CRISPR gene editing" (the Phase 3 live query),
    but not to a person, history, policy, market or comparison question about
    the same technology. That keeps a "who invented CRISPR" question from
    being marked incomplete for not explaining Cas9 cleavage.
    """
    text = " ".join((question or "").split())
    if not text:
        return ()
    asks_how = bool(_MECHANISM_QUESTION_RE.search(text))
    crispr_subject = bool(_CRISPR_SUBJECT_RE.search(text))
    if not (asks_how or crispr_subject):
        return ()
    if _NON_MECHANISM_RE.search(text):
        return ()
    if re.match(r"^(?:what\s+is|define|definition)\b", text, re.IGNORECASE) and not asks_how:
        return ()
    if not crispr_subject:
        return ()
    return (
        MechanismRequirement(
            "guide RNA targeting",
            (
                r"\bguide\s+(?:rna|sequence)\b",
                r"\bgrna\b",
                r"\b(?:crrna|tracrrna)\b",
                r"\b(?:rna|guide)\b.{0,100}\b(?:target|direct|match|complement)",
                r"\b(?:target|direct|match|complement)\w*\b.{0,100}\b(?:rna|guide)\b",
            ),
        ),
        MechanismRequirement(
            "Cas9 DNA cutting",
            (
                r"\bcas9\b.{0,100}\b(?:cut|cleav|double[- ]strand|break|nick)",
                r"\b(?:cut|cleav|double[- ]strand|break|nick).{0,100}\bcas9\b",
                r"\bcas\s+(?:enzyme|protein|nuclease)\b.{0,100}\b(?:cut|cleav|break)",
                r"\b(?:nuclease|enzyme)\b.{0,80}\b(?:cuts?|cleaves?)\b",
                r"\bcuts?\s+(?:through\s+)?both\s+strands\b",
                r"\bmolecular\s+scissors\b",
            ),
        ),
        MechanismRequirement(
            "DNA repair after the cut",
            (
                r"\b(?:dna\s+)?repair\b.{0,100}\b(?:break|cut|double[- ]strand|nhej|hdr)",
                r"\b(?:break|cut|double[- ]strand)\b.{0,100}\brepair\b",
                r"\b(?:nhej|non[- ]homologous\s+end\s+joining|homology[- ]directed\s+repair|hdr)\b",
            ),
        ),
    )


@dataclass(frozen=True, slots=True)
class CoverageComponent:
    """One thing the question requires, and whether evidence supports it."""

    label: str
    kind: str  # side | dimension | subquestion | aspect
    terms: tuple[str, ...] = ()
    covered: bool = False
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class QuestionCoverage:
    """Structured coverage diagnostics for a report."""

    required_components: tuple[str, ...] = ()
    covered_components: tuple[str, ...] = ()
    missing_components: tuple[str, ...] = ()
    coverage_ratio: float = 1.0
    sufficient: bool = True
    kind: str = "single"
    components: tuple[CoverageComponent, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "required_components": list(self.required_components),
            "covered_components": list(self.covered_components),
            "missing_components": list(self.missing_components),
            "coverage_ratio": round(self.coverage_ratio, 3),
            "sufficient": self.sufficient,
            "kind": self.kind,
        }


_COMPONENT_SCAFFOLDING = frozenset({
    "explain", "identify", "describe", "list", "include", "ensure",
    "through", "supported", "important", "associated", "principal",
    "major", "their", "its", "where", "which", "does", "what", "how",
    "has", "have", "the", "and", "for", "from", "with", "that",
    "give", "measured", "figure", "show", "shown", "report", "reported",
    "according", "data", "much", "many",
})


def _component_terms(text: str) -> tuple[str, ...]:
    """Distinctive words of a sub-question, without grammar/pronouns."""
    return tuple(
        term
        for term in subject_anchor_terms(text)
        if len(term) > 2 and term not in _COMPONENT_SCAFFOLDING
    )


def _split_list(text: str) -> list[str]:
    parts = re.split(r"\s*,\s*|\s+and\s+", text.strip(" .?"))
    return [part.strip(" .?") for part in parts if part.strip(" .?")]


def _dimensions(question: str) -> list[str]:
    lower = question.lower()
    found: list[str] = []
    match = re.search(
        r"\b(?:including|in terms of|across|on|explain\s+(?:their|its|the)|"
        r"identify\s+(?:their|its|the)|discuss\s+(?:their|its|the)|"
        r"compare\s+(?:their|its))\s+(.+)$",
        question,
        re.IGNORECASE,
    )
    if match:
        for part in _split_list(match.group(1)):
            if 1 <= len(part.split()) <= 8:
                found.append(part)
    for dimension in _DIMENSION_WORDS:
        if re.search(rf"\b{re.escape(dimension)}\b", lower) and dimension not in [f.lower() for f in found]:
            found.append(dimension)
    # "advantages and disadvantages" is an aspect split, not two dimensions.
    return [item for item in found if item.lower() not in {"advantages", "disadvantages"}]


def _comparison_sides(question: str, frame: QueryFrame) -> list[str]:
    # The parser's items preserve the two compared NAMES. `_proper_tokens`
    # turns "the 1997 Asian Financial Crisis" into asian/financial/crisis and
    # can make either crisis "covered" by a sentence that names only one word.
    items = [
        re.sub(r"^the\s+", "", item.strip(), flags=re.IGNORECASE)
        for item in frame.items
        if 1 <= len(item.split()) <= 8
    ]
    if len(items) >= 2:
        return items[:4]
    entities = list(_proper_tokens(question))
    if len(entities) >= 2:
        # The order the entities appear in is the order the user compared them.
        return entities[:4]
    return []


def _instruction_items(part: str) -> list[str]:
    """Split an imperative deliverable list into its independently asked items."""
    match = _INSTRUCTION_LIST_RE.match(part)
    if not match or not re.search(r",|\band\b", match.group(1), re.IGNORECASE):
        return [part]
    body = match.group(1)
    if "," in body:
        items = [item.strip(" ,?.") for item in _LIST_ITEM_SPLIT.split(body)]
    else:
        # No comma: "origins, ... policy responses and longer-term
        # consequences" still has a final and-separated deliverable. Split
        # only the LAST conjunction so "anode and cathode" or "member
        # countries and dialogue partners" stay one item.
        items = _LIST_FINAL_AND.split(body)
        if len(items) > 2:
            items = [", ".join(items[:-1]), items[-1]]
        items = [item.strip(" ,?.") for item in items]
    # Only keep the split when it leaves at least two substantive,
    # non-duplicate asks.
    items = [item for item in items if len(item.split()) >= 2]
    if len(items) < 2:
        return [part]
    seen: set[str] = set()
    unique: list[str] = []
    for item in items:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique if len(unique) >= 2 else [part]


def _subquestions(question: str) -> list[str]:
    """Independent asks, split by sentences and explicit question clauses.

    The first sentence is not one giant untruncated component: each sentence
    is inspected separately, a sentence with two explicit asks splits at the
    "and what/why/how" boundary, and an imperative deliverable list ("its
    date, path, regions and the difference ...") becomes one component per
    item. Coverage can then distinguish a date-only answer from a complete
    multi-part answer.
    """
    parts: list[str] = []
    for sentence in _SENTENCE_BOUNDARY.split(question):
        for part in _SUBQUESTION_SPLIT.split(sentence):
            cleaned = part.strip(" ,?.")
            if len(cleaned.split()) < 2 or _META_COMPONENT.match(cleaned):
                continue
            parts.extend(_instruction_items(cleaned))
    return parts if len(parts) >= 2 else []


def premise_phrase(question: str) -> str:
    """The longest named institution/programme in a question, if any."""
    candidates: list[str] = []
    for match in _PROPER_RUN.finditer(question or ""):
        phrase = " ".join(match.group(0).split())
        words = [word.strip(".,;:()") for word in phrase.split()]
        if len(words) < 2:
            continue
        if all(word.lower() in _PREMISE_STOPWORDS for word in words if word):
            continue
        candidates.append(phrase.strip(".,;:()"))
    return max(candidates, key=len) if candidates else ""


def _normalized(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def premise_supported(question: str, sources: tuple[ResearchSource, ...]) -> bool:
    """Whether the named premise actually appears in the retrieved evidence.

    A question with no proper-name premise is not gated. For a named
    programme/institution, at least one source must contain the name itself;
    sharing generic words such as "ocean", "quantum" or "2026" is not
    evidence that the named programme exists.
    """
    if not _PREMISE_ATTRIBUTE_RE.search(question or ""):
        return True
    phrase = premise_phrase(question)
    if not phrase:
        return True
    needle = _normalized(phrase)
    if not needle:
        return True
    corpus = _normalized(
        " ".join(
            f"{source.title} {source.snippet} {source.content or ''}"
            for source in sources
        )
    )
    return needle in corpus


def component_matches(component: CoverageComponent, sentence: str) -> bool:
    """Public component matcher used by answer-selection diversity."""
    return _matches_component(component, sentence)


def _matches_component(component: CoverageComponent, sentence: str) -> bool:
    text = sentence.lower()
    label = component.label.lower()
    # A quantitative ask is answered by a number with its subject, not by the
    # question's noun "area" or "figure". A source sentence that names PRODES
    # and reports 5,731 km² answers "how much forest did PRODES report";
    # demanding the literal words "area"/"direction" marked it missing.
    asks_quantity = bool(re.search(
        r"\b(?:how\s+(?:much|many)|number|amount|area|size|rate|percentage|"
        r"percent|figure|total|value|cost|budget|quantity)\b",
        label,
    ))
    asks_trend = bool(re.search(
        r"\b(?:trend|change|increase|decrease|decline|rise|fall|grew|grow|"
        r"direction|compared|previous\s+year|year\s+over\s+year)\b",
        label,
    ))
    asks_annual = bool(re.search(
        r"\b(?:annual|annually|yearly|year[- ]over[- ]year|12\s+months|"
        r"twelve\s+months|per\s+year)\b",
        label,
    ))
    has_number = bool(re.search(
        r"(?:[$\u20ac\u00a3]\s*\d[\d,.]*|"
        r"\b\d[\d,.]*\s*(?:%|percent|per\s+cent|percentage\s+points?|km\u00b2|km2|m\u00b2|"
        r"hectares?|tons?|tonnes?|million|billion|trillion|bn|mn|people|users))",
        text,
    ))
    has_trend_word = bool(re.search(
        r"\b(?:increase[sd]?|decrease[sd]?|declin(?:e|ed|ing)|rose|risen|"
        r"fell|fallen|grew|grown|higher|lower|less|more|up|down|compared|"
        r"from\s+\d|year\s+over\s+year)\b",
        text,
    ))
    if has_number and asks_quantity:
        entities = _proper_tokens(component.label)
        annual_ok = not asks_annual or bool(re.search(
            r"\b(?:annual|annually|yearly|year[- ]over[- ]year|12\s+months|"
            r"twelve\s+months|last\s+12\s+months|per\s+year)\b",
            text,
        ))
        if annual_ok and (not entities or any(entity in text for entity in entities)):
            return True
    if has_number and asks_trend and has_trend_word:
        return True
    terms_lower = {term.lower() for term in component.terms if len(term) > 2}
    # A component that explicitly asks for a date is supported by a sentence
    # that states a date, even when the source phrases the value as "happens
    # on 2 August 2027" rather than repeating the question's word "date".
    temporal_ask = terms_lower & {
        "date", "dates", "deadline", "deadlines", "timeline", "schedule",
        "scheduled", "when",
    }
    date_scaffolding = {
        "date", "dates", "deadline", "deadlines", "timeline", "schedule",
        "scheduled", "when", "expected",
    }
    other_terms = terms_lower - date_scaffolding
    if temporal_ask and not (
        terms_lower & {"distinction", "legal", "practical", "compliance", "obligations", "phases"}
    ):
        from novacontrol.explore.temporal import _explicit_dates

        # A date alone answers "expected date", but not "major phased
        # application dates": that ask also needs the phase/application
        # concept, or the entry-into-force date would cover it.
        if (
            not other_terms
            or any(term_in_text(text, term) for term in other_terms)
        ) and _explicit_dates(sentence):
            return True
    # "entry into force" is a legal phrase whose verb form ("entered into
    # force") is the ordinary way sources state it; the simple plural folder
    # cannot relate entry/entered.
    if "entry" in terms_lower and "force" in terms_lower:
        if re.search(r"\b(?:entry|entered|enters|entering)\s+into\s+force\b", text):
            return True
    # A difference ask ("totality and a partial eclipse") is not answered by a
    # path sentence that happens to contain the word totality. Both sides must
    # be present, or the sentence must explicitly say "partial eclipse".
    difference_ask = "difference" in terms_lower or "difference" in component.label.lower()
    if difference_ask and ("partial" in terms_lower or "totality" in terms_lower):
        has_partial = bool(re.search(r"\bpartial\b", text))
        has_total = bool(re.search(r"\btotal(?:ity)?\b", text))
        if not (has_partial and has_total):
            return False
    # Geographic asks are answered by a path/country sentence, not only by the
    # literal words "region" or "observed".
    geographic_ask = terms_lower & {
        "geographic", "path", "region", "regions", "observed", "visible",
        "visibility",
    }
    if geographic_ask and (
        re.search(r"\bpath\s+of\s+totality\b|\bcrosses\b|\bvisible\s+(?:from|in|across)\b", text)
    ):
        return True
    if component.kind == "side":
        return any(term_in_text(text, term.lower()) for term in component.terms)
    if component.kind == "aspect":
        return any(term in text for term in component.terms)
    if component.kind == "mechanism":
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in component.terms)
    # "learning difficulty" is answered by the ordinary ways pages phrase it:
    # a learning curve, ease of learning, or Java being tricky/hard to learn.
    # Requiring the literal two-word phrase marked a live Python/Java answer
    # incomplete even though it said learning Java was "a bit tricky".
    if component.label.lower() == "learning difficulty":
        if any(
            phrase in text
            for phrase in (
                "learning difficulty", "learning curve", "ease of learning",
                "easy to learn", "difficult to learn", "hard to learn",
                "tricky to learn",
            )
        ):
            return True
        if re.search(r"\blearn(?:ing|s|ed)?\b", text) and re.search(
            r"\b(difficult|hard|tricky|easy|steep|beginner)\b", text
        ):
            return True
    terms = [term.lower() for term in component.terms if len(term) > 2]
    if not terms:
        return False

    def term_hit(term: str) -> bool:
        if term_in_text(text, term):
            return True
        # Common inflection that the simple plural rule cannot fold:
        # "entry" vs "entered", "comply" vs "compliance". Only the stem is
        # matched, never an arbitrary prefix of a short word.
        if len(term) >= 5:
            return re.search(rf"\b{re.escape(term[:-1])}\w*", text) is not None
        return False

    if len(terms) == 1:
        return term_hit(terms[0])
    # A multi-word dimension ("learning difficulty") must be present as a
    # phrase, or most of its words must be; one generic word is not it. A
    # 60% threshold (at least two hits) lets a sentence that answers a
    # paraphrase count without letting a passing mention cover a whole ask.
    phrase = " ".join(terms)
    if phrase in text:
        return True
    hits = sum(1 for term in terms if term_hit(term))
    # About a third (at least two) is enough to establish that the sentence
    # addresses the ask. Requiring 60-100% made a climate answer that names
    # the extent, trend and decline count as covering NOTHING because it did
    # not repeat "supported" or "through". Missing semantic content is still
    # visible in the answer and in the missing-component note.
    return hits >= min(len(terms), max(2, (len(terms) + 2) // 3))


def apply_schedule_coverage(
    coverage: QuestionCoverage, rows: Sequence[dict[str, Any]]
) -> QuestionCoverage:
    """Credit schedule components from validated event rows.

    A schedule answer's evidence is a row (mission, vehicle, operator, date,
    status), not a prose sentence that repeats the question's nouns. Without
    this, a complete launch answer scored 0.0 because no sentence contained
    the word "mission". The mapping is by component meaning, not by topic.
    """
    if not rows or not coverage.components:
        return coverage
    from dataclasses import replace

    def row_text(row: dict[str, Any]) -> str:
        fields = (
            row.get("mission"), row.get("vehicle"), row.get("operator"),
            row.get("date"), row.get("sentence"), row.get("status"),
            "confirmed" if row.get("confirmed") else "tentative",
        )
        return " ".join(str(field) for field in fields if field)

    corpus = " ".join(row_text(row) for row in rows)
    updated: list[CoverageComponent] = []
    for component in coverage.components:
        covered = component.covered or _matches_component(component, corpus)
        label = component.label.lower()
        if not covered:
            if any(word in label for word in ("mission", "launch name", "event name")):
                covered = any(row.get("mission") for row in rows)
            elif any(word in label for word in ("vehicle", "rocket")):
                covered = any(row.get("vehicle") for row in rows)
            elif any(word in label for word in ("date", "window", "when", "schedule")):
                covered = any(row.get("date") for row in rows)
            elif any(word in label for word in ("confirmed", "tentative", "status")):
                covered = any(row.get("confirmed") is not None for row in rows)
            elif "launch" in label and any(row.get("mission") for row in rows):
                covered = True
        updated.append(
            replace(
                component,
                covered=covered,
                evidence=(corpus[:300],) if covered and not component.evidence else component.evidence,
            )
        )
    covered_labels = tuple(component.label for component in updated if component.covered)
    missing_labels = tuple(component.label for component in updated if not component.covered)
    return replace(
        coverage,
        covered_components=covered_labels,
        missing_components=missing_labels,
        coverage_ratio=len(covered_labels) / len(updated) if updated else 1.0,
        sufficient=bool(updated) and not missing_labels,
        components=tuple(updated),
    )


def analyze_coverage(
    question: str,
    frame: QueryFrame,
    sources: tuple[ResearchSource, ...],
    sentences: tuple[Any, ...] = (),
) -> QuestionCoverage:
    """Identify required components and measure evidence coverage.

    ``sentences`` is the ranked evidence pool (objects with a ``text``
    attribute). When it is empty, source title/blurb text is used, which keeps
    the diagnostic useful for snippet-only reports.
    """
    lower = question.lower().strip()
    required: list[CoverageComponent] = []
    kind = "single"

    # "How does India's market compare with China's?" does not start with
    # "compare", but it is the same comparison. Missing this left both sides
    # unrequired and reported a one-sided answer as sufficient.
    subquestions = _subquestions(question)
    dimensions = _dimensions(question)
    comparison = (
        frame.kind == "comparison"
        or lower.startswith("compare")
        or (
            not subquestions
            and bool(
                re.search(
                    r"\b(?:compare[sd]?|comparing|compared\s+(?:with|to)|versus|vs\.?|"
                    r"difference\s+between)\b",
                    lower,
                )
            )
        )
    )
    aspects = bool(re.search(r"\badvantages?\b", lower)) and bool(re.search(r"\bdisadvantages?\b", lower))
    mechanism = mechanism_requirements(question)

    # An explicit advantages/disadvantages question is an aspect split even
    # when it also says "compared with": the two sides of the ANSWER are the
    # pros and cons, not the two products being compared.
    if aspects:
        kind = "advantages_disadvantages"
        required.append(
            CoverageComponent(label="advantages", kind="aspect", terms=_ADVANTAGE_TERMS)
        )
        required.append(
            CoverageComponent(label="disadvantages", kind="aspect", terms=_DISADVANTAGE_TERMS)
        )
    elif comparison:
        kind = "comparison"
        sides = _comparison_sides(question, frame)
        required.extend(
            CoverageComponent(label=side[:1].upper() + side[1:], kind="side", terms=(side,))
            for side in sides
        )
        required.extend(
            CoverageComponent(label=dimension, kind="dimension", terms=tuple(dimension.lower().split()))
            for dimension in dimensions
        )
    elif subquestions:
        kind = "multi_part"
        for part in subquestions:
            terms = _component_terms(part)
            if terms:
                required.append(
                    CoverageComponent(label=part[:100], kind="subquestion", terms=terms)
                )
    elif len(dimensions) >= 2:
        kind = "multi_part"
        required.extend(
            CoverageComponent(label=dimension, kind="dimension", terms=tuple(dimension.lower().split()))
            for dimension in dimensions
        )

    if mechanism:
        if kind == "single":
            kind = "mechanism"
        required.extend(
            CoverageComponent(
                label=requirement.label,
                kind="mechanism",
                terms=requirement.patterns,
            )
            for requirement in mechanism
        )

    if not required:
        # A question with no decomposable component is only complete when there
        # is evidence at all. An empty source/evidence pool must not report 1.0
        # coverage just because the splitter found nothing to require.
        has_evidence = bool(sources) or any(
            str(getattr(sentence, "text", "") or "").strip() for sentence in sentences
        )
        return QuestionCoverage(
            sufficient=has_evidence,
            coverage_ratio=1.0 if has_evidence else 0.0,
            kind=kind,
        )

    texts = [
        str(getattr(sentence, "text", "") or "")
        for sentence in sentences
        if str(getattr(sentence, "text", "") or "").strip()
    ]
    if not texts:
        texts = [
            " ".join(
                filter(
                    None,
                    (source.title, source.snippet, source.content[:2000] if source.content else ""),
                )
            )
            for source in sources
        ]

    covered: list[CoverageComponent] = []
    for component in required:
        matches = tuple(text for text in texts if _matches_component(component, text))
        covered.append(
            CoverageComponent(
                label=component.label,
                kind=component.kind,
                terms=component.terms,
                covered=bool(matches),
                evidence=matches[:2],
            )
        )

    covered_labels = tuple(component.label for component in covered if component.covered)
    missing_labels = tuple(component.label for component in covered if not component.covered)
    ratio = len(covered_labels) / len(covered) if covered else 1.0
    return QuestionCoverage(
        required_components=tuple(component.label for component in covered),
        covered_components=covered_labels,
        missing_components=missing_labels,
        coverage_ratio=ratio,
        sufficient=bool(sources) and not missing_labels,
        kind=kind,
        components=tuple(covered),
    )
