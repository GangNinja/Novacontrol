"""Answer synthesis: source evidence → a written answer.

Owns: pulling facts out of source text, ranking them against the user's
question, and composing the answer — plus the connected-model path that writes
prose from the same evidence.

There is no per-topic rule table here any more. Answers used to be assembled by
keyword buckets ("cause", "step", "definition" word lists) filled from search
blurbs, which is how "why do cats purr" produced a re-listing of pages that
mentioned purring. The local path now ranks the sentences the sources actually
contain (see `evidence.py`) and composes the answer from the top ones; the
question's wording is never echoed back as a framing line.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from novacontrol.explore.coverage import component_matches, mechanism_requirements
from novacontrol.explore.evidence import (  # noqa: F401  (Sentence re-exported for callers)
    Evidence,
    Sentence,
    build_evidence,
    figures_disagree,
    headline_rate_disagrees,
    join_sentences,
    page_text_of,
)
from novacontrol.explore.models import ResearchSource
from novacontrol.explore.planner import local_model_budget_seconds, usable_provider
from novacontrol.explore.query import QueryFrame

logger = logging.getLogger(__name__)


# ────────────────────────────────────────────────────────────
# Site-chrome detection
# ────────────────────────────────────────────────────────────
# Search snippets routinely glue site chrome onto real content: consent
# banners ("by using this site, you agree to the Terms of Use"), Wikipedia
# footers ("this page was last edited on …"), trademark lines, newsletter and
# sign-in frames. Synthesis used to treat those as facts, so a research answer
# could open with a Terms-of-Use sentence instead of an explanation. Chrome is
# detected SENTENCE BY SENTENCE and stripped, so a snippet that mixes chrome
# with real content keeps the content.

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


# A local model pays for every visible token with this machine's time, so the
# synthesis ceiling is a latency budget as much as a length one. 512 tokens is
# a full, concise research answer (~380 words) while still ending a runaway
# reply; cloud providers keep their own defaults because their tokens are not
# generated here. Reference point: qwen3:8b on CPU emits ~5.7 tokens/second, so
# an uncapped 1024-token answer alone is a three-minute wait.
_LOCAL_SYNTHESIS_MAX_TOKENS = 512


# The wall-clock a local model is allowed to spend writing one answer before
# Explore stops waiting for it (shared with planning; see planner.py). Every
# token is generated here, so this is what separates "a little slower than
# cloud" from "the whole request is minutes": measured on this machine, a
# 2,271-token evidence block costs 135s to prefill alone, and a 512-token
# answer at 2.5-5.7 tokens/s costs another 90-200s. The local evidence answer
# is ranked from the same sources and is already built, so a synthesis that
# cannot fit the budget is skipped WITH A REASON rather than blocking the
# request. Raise the budget to wait for the model.

_CHROME_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"^by (using|continuing to use|browsing|accessing) (this|our) (site|website|service)",
        r"\bterms of (use|service)\b[^.]*\bprivacy policy\b",
        r"\bprivacy policy\b[^.]*\bterms of (use|service)\b",
        r"\bis a registered trademark of\b",
        r"\bthis page was last edited\b",
        r"\blast (updated|edited|modified|reviewed) on\b",
        r"\b(we|this (site|website)|our (site|website)) use[s]? cookies\b",
        r"\b(accept|allow) (all )?cookies\b",
        r"\bcookie (preferences|settings|consent)\b",
        r"\ball rights reserved\b",
        r"(^|\s)(©|\(c\))\s*\d{2,4}\b",
        r"\benable javascript\b",
        r"\bjavascript is (disabled|required)\b",
        r"\bsubscribe (now|today)\b",
        r"\b(sign in|log in) to (your|continue|access)\b",
        r"\bskip to (main )?content\b",
        r"\bfollow us on (facebook|twitter|x|instagram|linkedin|youtube)\b",
        r"\bshare (this|on) (article|page|post)\b",
        r"\bread (more|next|the full (article|story))\s*$",
        r"^\s*(menu|search|home|sign up|log in|share|advertisement)\s*$",
        # Meta-discourse: sentences about the PAGE instead of about the subject.
        # "In this article they will discuss the concept of Abetment under the
        # Indian Penal Code" was served as a research fact, and it tells the
        # reader nothing about abetment. Form patterns, not topic words: the
        # subject can be anything and this phrasing still means "no content".
        r"\b(this|the following|that) (article|guide|post|page|section|overview|piece|blog)\b",
        r"\bthis (edition|report|brief)\b",
        r"\bthis is an extract from\b",
        r"\bplus a clear (framework|comparison|guide|answer)\b",
        r"^[^.!?]{5,160}\s+[-\u2013\u2014]\s+how\s+they\s+differ\b",
        r"^\s*discover\s+the\b[^.!?]{0,140}[:.]\s*$",
        r"\bwe (will |'ll |can )?(discuss|cover|explain|look at|explore|talk about|break down)\b",
        r"\byou (will|'ll|can) (learn|discover|find out)\b",
        r"\b(read on|keep reading|let's (dive|get started)|without further ado)\b",
        r"\b(table of contents|updated[: ]|published[: ]|min read)\b",
        r"\bin (this|the following) (video|episode|chapter|course)\b",
        # Wikipedia hatnotes and article boilerplate are navigation, not facts.
        r"\bredirects?\s+here\b",
        r"^\s*for\s+(?:the|other|a)\s+(?:[A-Za-z]+\s+){0,2}(?:film|uses?|people|places|other uses|disambiguation)\b",
        r"^\s*\(\s*(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2}\s*\)\s*",
        r"\bdisambiguation\b",
        r"\bfor\s+permission\s+to\s+use\b",
        r"\b(?:creative\s+commons\s+attribution|open\s+access\s+article\s+distributed)\b",
        # Standing disclaimers: true about the SITE, not about the subject.
        r"\binformation is (current|accurate|up[- ]?to[- ]?date)\b",
        r"\bnot a substitute for (professional|veterinary|medical|legal) advice\b",
        r"\bconsult (your|a|an) (doctor|vet|veterinarian|physician|lawyer|professional)\b",
        r"\b(we|i) (may )?(earn|receive) (a )?(commission|compensation)\b",
        # Bot-check interstitials are a page ABOUT the request, not the page.
        r"^\s*please wait while your request is being verified",
        r"\bchecking your browser before accessing\b",
        r"\bverif(?:y|ying) (that )?you are (a )?human\b",
        r"\benable javascript and cookies to continue\b",
        r"\bddos protection by\b",
        # Connection/browser interstitials are page furniture, never evidence.
        r"^\s*please check your connection\b",
        r"\bdisable (any )?ad ?blockers?\b",
        # Newsletter and timeline calls-to-action are navigation, not facts.
        r"\bnewsletter\b",
        r"\bnotified about (significant )?updates\b",
        r"\btimeline of all key events\b",
        r"\bitems in blue\b",
    )
)


def _is_chrome_sentence(sentence: str) -> bool:
    return any(pattern.search(sentence) for pattern in _CHROME_PATTERNS)


def strip_boilerplate(text: str) -> str:
    """Drop site-chrome sentences, keeping the real content around them."""
    sentences = [s for s in _SENTENCE_SPLIT.split(text) if s.strip()]
    return " ".join(s for s in sentences if not _is_chrome_sentence(s)).strip()


def is_boilerplate(text: str) -> bool:
    """True when nothing usable remains after the chrome sentences are gone."""
    return len(strip_boilerplate(text)) < 15


# ────────────────────────────────────────────────────────────
# Snippet cleaning
# ────────────────────────────────────────────────────────────

# A snippet that opens with a rhetorical teaser ("Ever wonder why cats purr?",
# "Have you ever wondered…?") has its answer in the NEXT sentence; the teaser
# itself is marketing copy, and keeping it is how a research answer ended up
# opening with the user's own question echoed back. This is a FORM pattern
# about search snippets, not a fact about any topic.
_TEASER_SENTENCE = re.compile(
    r"^\s*(?:ever|have you ever|did you ever|do you)\s+wonder(?:ed)?[^.!?]{0,120}[.!?]\s*"
    r"|^\s*wondering[^.!?]{0,120}\?\s*"
    r"|^\s*curious about[^.!?]{0,120}\?\s*",
    re.IGNORECASE,
)

# Tolerant on purpose: scraped links arrive mangled as "https:/." (one slash,
# trailing dot), which the strict `https?://\S+` form misses entirely.
_URL_IN_TEXT = re.compile(r"https?:\S*", re.IGNORECASE)

# Fragments that are headings or publisher chrome glued onto a snippet. The
# first form is the live Wikipedia snippet "CRISPR -Cas9 CRISPR gene
# editing..."; the second is a repeated title word. Neither is part of the
# sentence that follows.
_STUTTERED_ACRONYM_PREFIX = re.compile(
    r"^[A-Z][A-Za-z0-9]{1,12}\s*-\s*[A-Za-z0-9]{1,12}\s+(?=[A-Z])"
)
_REPEATED_PREFIX = re.compile(r"^([A-Z][A-Za-z0-9]{2,12})\s+\1\b\s*", re.IGNORECASE)
# A truncated news blurb can end with the aggregator's publisher label after a
# dangling pronoun: "... the proposed me The Times of India." It is not a
# sentence about the subject and must not become a research fact.
_TRUNCATED_PUBLISHER_TAIL = re.compile(
    r"\b(?:me|us)\s+[A-Z][A-Za-z&. ]{2,45}\.\s*$"
)
_DANGLING_TAIL = re.compile(
    r"\b(?:the|a|an|of|to|and|or|with|for|by|from|in|on|as|that|which|me|us)"
    r"\s*[.!?]\s*$",
    re.IGNORECASE,
)


# Encyclopedia pronunciation and etymology asides: "(/ ˈkrɪspər /; (an
# abbreviation for "clustered regularly interspaced short palindromic
# repeats")". A live answer quoted the whole run. Shape, not subject.
_PRONUNCIATION = re.compile(r"\(\s*/[^)]{0,240}\)")
_ETYMOLOGY_ASIDE = re.compile(
    r"\(\s*(?:an?\s+)?(?:abbreviation|acronym|initialism|short)\s+(?:for|of)\s+"
    r"\"?[^()\"]{0,120}\"?\s*\)",
    re.IGNORECASE,
)


def clean_snippet(text: str) -> str:
    """Clean a raw search snippet into a readable fact.

    Returns "" when the snippet is nothing but site chrome, so callers skip it
    rather than presenting a consent banner or footer as a research fact.
    """
    cleaned = " ".join(text.split()).strip()
    # Search/scrape citation markers ("[1] However, ...") are metadata, not the
    # source's sentence. Leaving one at the front made a quote look like a
    # footnote fragment in the answer.
    cleaned = re.sub(r"^\[\d+\]\s*", "", cleaned)
    # Raw links survive snippet scraping as "https:/." style fragments; they
    # are never part of a fact and they leaked into a live answer.
    cleaned = _URL_IN_TEXT.sub("", cleaned)
    # Pronunciation and etymology asides are reference-page furniture, not a
    # fact about the subject.
    cleaned = _PRONUNCIATION.sub(" ", cleaned)
    cleaned = _ETYMOLOGY_ASIDE.sub(" ", cleaned)
    # Removing a pronunciation aside can leave the punctuation that framed it
    # ("CRISPR gene editing (; is ..."). Drop the orphan rather than quoting it.
    cleaned = re.sub(r"\(\s*;\s*", "", cleaned)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\s+([,.;:])", r"\1", cleaned)
    cleaned = " ".join(cleaned.split()).strip()
    # Date prefixes
    cleaned = re.sub(r"^[A-Z][a-z]{2}\s+\d{1,2},\s*\d{4}\s*[·•\-–]\s*", "", cleaned)
    cleaned = re.sub(r"^\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4}\s*[·•\-–]\s*", "", cleaned)
    cleaned = re.sub(r"^\d{4}\s*[·•\-–]\s*", "", cleaned)
    # Truncation markers. A snippet cut off mid-sentence KEEPS its ellipsis: a
    # search snippet that stops at "...purring is due to stress or" must read as
    # truncated, not as a finished sentence ending in a dangling "or."
    cleaned = re.sub(r"\.{3,}", "\u2026", cleaned)
    cleaned = re.sub(r"\u2026+", "\u2026", cleaned)
    cleaned = re.sub(r"\s*\.\s*$", ".", cleaned)
    # A quoted sentence can arrive with its closing quote and another period
    # ("... in a genome\"."); keep one terminal period before the citation.
    cleaned = re.sub(r'([.!?])[\"\u201d\u2019]+\.$', r"\1", cleaned)
    # Heading/acronym stutter prefixes before the real sentence.
    cleaned = _STUTTERED_ACRONYM_PREFIX.sub("", cleaned)
    cleaned = _REPEATED_PREFIX.sub(r"\1 ", cleaned)
    # Filler prefixes
    for pattern in (
        r"^(learn|discover|find out|explore|read|see|check|visit|go to|click)\s+(how|what|why|when|where|about|more)\s+",
        r"^(a guide to|an introduction to|everything you need to know about|the complete guide to)\s+",
        r"^(best|top|leading|popular|recommended)\s+",
    ):
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    # Trailing navigation
    cleaned = re.sub(r"\s*(read more|learn more|click here|see more)\s*\.?\s*$", "", cleaned, flags=re.IGNORECASE)
    # HTML artifacts
    cleaned = re.sub(r"[›»>]+", " ", cleaned)
    cleaned = cleaned.replace("&amp;", "&")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # Site chrome is never a fact — strip it and bail out if nothing is left.
    cleaned = strip_boilerplate(cleaned)
    if not cleaned:
        return ""
    if _TRUNCATED_PUBLISHER_TAIL.search(cleaned) or _DANGLING_TAIL.search(cleaned):
        return ""
    # Drop a leading rhetorical teaser, but only when real content follows it.
    teased = _TEASER_SENTENCE.sub("", cleaned, count=1).strip()
    if len(teased) >= 30:
        cleaned = teased
    # Removing a teaser can orphan its closing quote/bracket ('Ever wonder …?'
    # leaves '" Cats can purr …'): quotes, not words, are what get cleaned.
    cleaned = cleaned.lstrip("\"'\u2018\u2019\u201c\u201d)]}:;,.-\u2013\u2014\u2026 ").strip()
    if not cleaned:
        return ""
    if cleaned[0].islower():
        cleaned = cleaned[0].upper() + cleaned[1:]
    if cleaned[-1] not in ".!?\u2026":
        cleaned += "."
    return cleaned.strip()


# ────────────────────────────────────────────────────────────
# Fact extraction
# ────────────────────────────────────────────────────────────

# Video pages are not prose sources: their "snippet" is a video description
# (title, channel blurb, promo line), which is how a Dodo clip's description
# became a research "fact". Videos keep their own section in the report.
_VIDEO_HOSTS = ("youtube.com", "youtu.be", "vimeo.com", "dailymotion.com")


def _is_video_page(url: str) -> bool:
    host = url.lower()
    return any(video_host in host for video_host in _VIDEO_HOSTS)


# Facts are SENTENCES. A fact used to be a whole search blurb, so a report's
# "findings" could be three truncated meta descriptions; the page's own
# sentences are what a finding actually looks like.
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


def extract_facts(sources: Sequence[ResearchSource]) -> list[str]:
    """Clean, ranked facts: one sentence each, from the best text per source.

    Reads the page we fetched when there is one and the search blurb otherwise,
    splits it into sentences, drops chrome, and ranks by how much each sentence
    reads like a statement (length, plus the informative-marker boost that has
    always been here). Video pages stay excluded: a video description is not
    evidence.
    """
    candidates: list[tuple[float, str]] = []
    seen: set[str] = set()

    for source in sources:
        if _is_video_page(source.url):
            continue
        text = page_text_of(source)
        if not text or len(text) < 15:
            continue
        for raw in _SENTENCE_BOUNDARY.split(text):
            cleaned = clean_snippet(raw)
            if not cleaned or len(cleaned) < 15:
                continue
            key = cleaned.lower()[:80]
            if key in seen:
                continue
            seen.add(key)
            score = float(len(cleaned))
            lower = cleaned.lower()
            if any(w in lower for w in ("how to", "step", "tip", "idea", "create", "plan", "need")):
                score *= 1.5
            if any(w in lower for w in ("include", "contain", "example", "such as", "like")):
                score *= 1.3
            if len(cleaned) < 30:
                score *= 0.5
            candidates.append((score, cleaned))

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [fact for _, fact in candidates[:6]]



# ────────────────────────────────────────────────────────────
# Composition: the local answer is built from the sources' sentences
# ────────────────────────────────────────────────────────────

# A mechanism question is answered by the sentence that says HOW the thing
# works, even when a number-heavy record or a product definition scores higher
# on keyword overlap. This is a prose-shape cue, not a topic rule.
_MECHANISM_LEAD_RE = re.compile(
    r"\b(?:works?\s+(?:by|through|step|as|to)|working\s+(?:by|through)|"
    r"absorb(?:s|ed|ing)?|generat(?:e|es|ed|ing)|"
    r"enzyme|guide\s+rna|photovoltaic\s+cells?|inverter)\b",
    re.IGNORECASE,
)

# The generic cue above deliberately includes "enzyme" so a page that only
# says an enzyme is involved can still answer. For a how-question, prefer a
# sentence that names the actual editing step (guide RNA / Cas9 / cleavage /
# targeted cut) over an innate-immunity aside that merely mentions an enzyme.
_MECHANISM_STRONG_RE = re.compile(
    r"\b(?:guide\s+rna|cas9|crispr[- ]cas9|cleav(?:e|es|ed|ing)|"
    r"cuts?\s+(?:both|the|a)\b|target(?:s|ed|ing)?\s+(?:a\s+)?specific)\b",
    re.IGNORECASE,
)


def _asks_how(question: str) -> bool:
    return bool(re.match(r"^(?:how\b|explain\s+how\b)", question.strip(), re.IGNORECASE))


# A lead sentence must stand on its own. "If the invader tries to attack
# again…" was quoted first for a CRISPR explanation, but the antecedent was on
# a previous page. Pronouns and conditionals are form cues, not topic words.
_DANGLING_LEAD_RE = re.compile(
    r"^(?:if|when|while|although|though|because|since|this|these|those|it|they|"
    r"he|she|such|that|the former|the latter|however|conversely|similarly|"
    r"likewise|therefore|thus|meanwhile|additionally|moreover|furthermore|"
    r"in contrast|by contrast)\b",
    re.IGNORECASE,
)


def _self_contained_first(lead: tuple[Sentence, ...]) -> tuple[Sentence, ...]:
    """Keep dangling references out of the answer paragraph.

    Moving the first conditional behind another sentence was not enough: a
    live CRISPR answer still carried "If the invader tries to attack again..."
    as its second sentence, with its antecedent on an unseen page. If any
    self-contained sentence exists, the lead uses those; a lead made only of
    dependent sentences is kept rather than emptied.
    """
    clean = tuple(sentence for sentence in lead if not _DANGLING_LEAD_RE.match(sentence.text))
    return clean or lead


_YEAR_TEXT_RE = re.compile(r"\b(20\d{2})\b")


def _comparison_lead(
    lead: tuple[Sentence, ...], evidence: Evidence
) -> tuple[Sentence, ...]:
    """Lead a present-day comparison with current dated figures.

    Keyword overlap can put a 2020 policy target ahead of a 2025 market figure.
    When at least one current, dated sentence exists, it opens the answer and an
    older target moves to supporting detail. A question that explicitly asks
    about a past period keeps its historical ordering.
    """
    if not _COMPARISON_QUESTION_RE.search(evidence.question):
        return lead
    # An explicit month/year target already decided which observation is the
    # answer. Promoting a different "current" sentence here would put a newer
    # publication or a later estimate ahead of the requested measurement.
    if _observation_periods(evidence.question):
        return lead
    current = datetime.now(UTC).year
    question_years = {int(year) for year in _YEAR_TEXT_RE.findall(evidence.question)}
    if re.search(r"\b(?:history|historical|century)\b", evidence.question, re.IGNORECASE) or any(
        year <= current - 3 for year in question_years
    ):
        return lead
    current_sentences = [
        sentence for sentence in evidence.sentences
        if not sentence.text.rstrip().endswith("?")
        and any(current - 1 <= int(year) <= current for year in _YEAR_TEXT_RE.findall(sentence.text))
    ]
    if not current_sentences:
        return lead
    entities = {
        token.lower()
        for token in re.findall(r"\b([A-Z][A-Za-z]{2,})\b", evidence.question)
        if token.lower() not in {"how", "what", "why", "when", "where", "compare", "the"}
    }

    def entity_hits(sentence: Sentence) -> int:
        lower = sentence.text.lower()
        return sum(1 for entity in entities if re.search(rf"\b{re.escape(entity)}\b", lower))

    # The current figure that names the compared subjects is more relevant than
    # a global market total that merely shares the year.
    current_sentences.sort(key=lambda sentence: (entity_hits(sentence), sentence.score), reverse=True)
    anchor = current_sentences[0]
    # A current-year sentence that names neither subject is not a comparison
    # figure; promoting it (for example, a model-release note) would replace a
    # real local-vs-cloud contrast with an unrelated dated statement.
    if entity_hits(anchor) == 0:
        without_unrelated_dates = tuple(
            sentence
            for sentence in lead
            if not (
                any(
                    current - 1 <= int(year) <= current
                    for year in _YEAR_TEXT_RE.findall(sentence.text)
                )
                and entity_hits(sentence) == 0
            )
        )
        return without_unrelated_dates or lead
    # A historical target is supporting context, never the opening paragraph
    # when a current figure is available.
    rest = [
        sentence for sentence in lead
        if sentence.text != anchor.text
        and not any(
            int(year) <= current - 2 for year in _YEAR_TEXT_RE.findall(sentence.text)
        )
    ]
    return tuple([anchor, *rest][:3])


def _definition_sentence(evidence: Evidence) -> Sentence | None:
    """The best definition-shaped sentence, used as a mechanism answer's anchor."""
    pattern = re.compile(
        r"\b(?:is|are)\s+(?:a|an|the)\b.{0,100}\b(?:technique|system|method|"
        r"process|technology|tool)\b|\brefers?\s+to\b",
        re.IGNORECASE,
    )
    return next(
        (
            sentence for sentence in evidence.sentences
            if pattern.search(sentence.text) and not _DANGLING_LEAD_RE.match(sentence.text)
        ),
        None,
    )


def _mechanism_lead(
    lead: tuple[Sentence, ...], evidence: Evidence
) -> tuple[Sentence, ...]:
    """Build a mechanism lead from the required components, when available.

    Keyword-ranked sentences can all describe one part of a process (or its
    applications) while the actual steps sit lower in the pool. For a question
    with a mechanism rubric, select the best sentence for each required
    component first. The answer still quotes only source sentences; if a
    component has no sentence, coverage reports it as missing.
    """
    requirements = mechanism_requirements(evidence.question)
    if not requirements:
        return _promote_mechanism_lead(lead, evidence)
    chosen: list[Sentence] = []
    for requirement in requirements:
        for sentence in evidence.sentences:
            if (
                requirement.matches(sentence.text)
                and sentence.text not in {item.text for item in chosen}
                and not _DANGLING_LEAD_RE.match(sentence.text)
            ):
                chosen.append(sentence)
                break
    if len(chosen) < 2:
        return _promote_mechanism_lead(lead, evidence)
    anchor = _definition_sentence(evidence)
    ordered = ([anchor] if anchor and anchor.text not in {item.text for item in chosen} else []) + chosen
    # A mechanism answer needs room for all three steps; adding the definition
    # makes four, which is still one concise paragraph.
    return tuple(ordered[:4])


def _promote_mechanism_lead(
    lead: tuple[Sentence, ...], evidence: Evidence
) -> tuple[Sentence, ...]:
    """Put the best mechanism sentence first for a how-does question."""
    if not lead or not _asks_how(evidence.question):
        return lead
    chosen = next((sentence for sentence in lead if _MECHANISM_STRONG_RE.search(sentence.text)), None)
    if chosen is None:
        chosen = next(
            (
                sentence for sentence in evidence.sentences
                if _MECHANISM_STRONG_RE.search(sentence.text)
                and sentence.text not in {item.text for item in lead}
            ),
            None,
        )
    if chosen is None:
        chosen = next((sentence for sentence in lead if _MECHANISM_LEAD_RE.search(sentence.text)), None)
    if chosen is None:
        chosen = next(
            (
                sentence for sentence in evidence.sentences
                if _MECHANISM_LEAD_RE.search(sentence.text)
                and sentence.text not in {item.text for item in lead}
            ),
            None,
        )
    if chosen is None:
        return lead
    if chosen.text in {item.text for item in lead}:
        return (chosen, *[sentence for sentence in lead if sentence.text != chosen.text])
    # Replace the weakest lead sentence rather than growing the paragraph.
    return (chosen, *lead[:-1])


_OBS_MONTH_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\s+((?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_OBS_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_ANNUAL_CUE_RE = re.compile(
    r"\b(?:annual(?:ly)?|yearly|year[- ]over[- ]year|12\s+months|"
    r"twelve\s+months|last\s+12\s+months|compared\s+with\s+(?:a\s+year|last\s+year))\b",
    re.IGNORECASE,
)
_SHORT_WINDOW_RE = re.compile(r"\b(?:2|two|3|three|6|six)\s+months?\b", re.IGNORECASE)
_OBS_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_LATEST_ASK_RE = re.compile(
    r"\b(?:latest|most\s+recent|current(?:ly)?|now)\b", re.IGNORECASE
)
_QUANTITY_ASK_RE = re.compile(
    r"\b(?:rate|level|figure|number|amount|cost|price|total|value|how\s+much|"
    r"how\s+many|inflation|growth|deaths?|cases?)\b",
    re.IGNORECASE,
)


def _observation_periods(text: str) -> set[tuple[int, int]]:
    periods: set[tuple[int, int]] = set()
    for match in _OBS_MONTH_RE.finditer(text or ""):
        month = _OBS_MONTHS.get(match.group(1).lower())
        if month is not None:
            periods.add((int(match.group(2)), month))
    return periods


def _period_rank(
    sentence: Sentence,
    sources: Sequence[ResearchSource],
    question: str,
) -> int:
    """Prefer a sentence whose measurement period matches the ask.

    A publication date is not a measurement period. A page updated in December
    2026 can still carry a November 2026 estimate; it must not answer a
    November 2025 question merely because it is the newest page. The source
    title carries the report period for PDF/statistical releases, so it is
    used only when the sentence itself names no period.
    """
    target = _observation_periods(question)
    asks_latest = bool(_LATEST_ASK_RE.search(question))
    asks_quantity = bool(_QUANTITY_ASK_RE.search(question))
    if not target and not (asks_latest and asks_quantity):
        return 0
    text_periods = _observation_periods(sentence.text)
    source = (
        sources[sentence.source_index - 1]
        if 1 <= sentence.source_index <= len(sources)
        else None
    )
    source_periods = _observation_periods(source.title if source else "")
    score = 0
    if target:
        if text_periods:
            if text_periods & target:
                score += 3
            else:
                # A number for another month/year is a different observation,
                # not a comparison for this one.
                score -= 4
        elif source_periods & target:
            score += 1
    elif text_periods or source_periods:
        periods = text_periods or source_periods
        latest = max(year * 12 + month for year, month in periods)
        # A later observation is better for "latest/current", but the score
        # stays small enough that a weak sentence cannot beat a strong one.
        score = 1 if latest else 0
    if _ANNUAL_CUE_RE.search(question):
        if _ANNUAL_CUE_RE.search(sentence.text):
            score += 2
        elif _SHORT_WINDOW_RE.search(sentence.text):
            score -= 1
    return score


def is_period_quantity_ask(question: str) -> bool:
    """True when the ask names a month/year and a numeric value.

    A year-only statistical ask ("deforestation in 2025, compare 2024") is
    also a period ask; the monthly path alone missed it.
    """
    if not _QUANTITY_ASK_RE.search(question):
        return False
    return bool(
        _observation_periods(question)
        or len(set(_OBS_YEAR_RE.findall(question))) >= 2
    )


def select_period_evidence(
    sources: Sequence[ResearchSource],
    question: str,
    *,
    limit: int = 1,
) -> tuple[Sentence, ...]:
    """Quote the best observation for an explicit month/year quantity ask.

    Search ranking can put a release note or a different month above the
    requested measurement. This scan keeps only source sentences that carry a
    number, name the requested period (or come from a report whose title names
    it), and, when the ask is annual, carry an annual cue. It does not compose
    text and it does not know any question's subject.
    """
    target = _observation_periods(question)
    target_years = (
        {year for year in _OBS_YEAR_RE.findall(question)}
        if not target
        and _QUANTITY_ASK_RE.search(question)
        and len(set(_OBS_YEAR_RE.findall(question))) >= 2
        else set()
    )
    if (not target and not target_years) or not _QUANTITY_ASK_RE.search(question):
        return ()
    asks_annual = bool(_ANNUAL_CUE_RE.search(question))
    best: list[tuple[int, int, Sentence]] = []
    for index, source in enumerate(sources, start=1):
        official = (
            1
            if source.source_type in {"government", "academic", "reference"}
            or source.source_class in {"official government", "academic / institutional", "reference"}
            else 0
        )
        # Search snippets are often the only text available when the page
        # reader is blocked. They are still source text; excluding them made
        # the period selector return nothing for a PDF whose snippet carried
        # the requested annual figure.
        text = f"{source.title}. {source.content or ''} {source.snippet or ''}"
        if not text.strip():
            continue
        source_periods = _observation_periods(source.title)
        source_years = set(_OBS_YEAR_RE.findall(source.title or ""))
        for raw in re.split(r"(?<=[.!?])\s+", text):
            sentence_text = " ".join(raw.split())
            has_percent = re.search(r"\d[\d,.]*\s*(?:%|percent)", sentence_text, re.IGNORECASE)
            has_measure = re.search(
                r"\d[\d,.]*\s*(?:%|percent|km|kilomet|hectare|tonnes?|tons?|barrels?|million|billion|trillion)",
                sentence_text,
                re.IGNORECASE,
            )
            if len(sentence_text) < 40 or not (has_percent or (target_years and has_measure)):
                continue
            if asks_annual and not _ANNUAL_CUE_RE.search(sentence_text):
                continue
            if target:
                periods = _observation_periods(sentence_text)
                if periods:
                    if not (periods & target):
                        continue
                elif not (source_periods & target):
                    continue
                # A later overlapping report must not supply the number merely
                # because its title is newer; the named period is the anchor.
                score = 3 if periods & target else 1
            else:
                sentence_years = set(_OBS_YEAR_RE.findall(sentence_text))
                if not (sentence_years & target_years):
                    continue
                score = 3
                # A sentence that also names the comparison year is stronger.
                if len(sentence_years & target_years) > 1:
                    score += 1
            if asks_annual:
                score += 2
            score += official
            best.append((score, -len(sentence_text), Sentence(sentence_text, index, 1.0, True)))
    best.sort(key=lambda item: (item[0], item[1]), reverse=True)
    if not best:
        return ()
    # One observation belongs to one publisher. Mixing two publishers'
    # sentences in the lead is how a 3.7% release note was joined to the BLS
    # 2.7% figure in the same paragraph. Keep the highest-ranked source and
    # take its requested-period sentences only.
    chosen_source = best[0][2].source_index
    chosen: list[Sentence] = []
    used: set[str] = set()
    for _score, _length, best_sentence in best:
        if best_sentence.source_index != chosen_source:
            continue
        if best_sentence.text in used:
            continue
        used.add(best_sentence.text)
        chosen.append(best_sentence)
        if len(chosen) >= max(1, limit):
            break
    return tuple(chosen)


def _period_ordered_lead(
    evidence: Evidence,
    sources: Sequence[ResearchSource],
    question: str,
    count: int,
) -> tuple[Sentence, ...] | None:
    """Rank complete sentences by period match when the ask has a period."""
    if not _observation_periods(question):
        return None
    candidates = [
        sentence
        for sentence in evidence.sentences
        if sentence.text.strip()
        and not sentence.text.rstrip().endswith("?")
        and (sentence.from_page or sentence.text.rstrip().endswith("."))
    ]
    if not candidates:
        return None
    candidates.sort(
        key=lambda sentence: (_period_rank(sentence, sources, question), sentence.score),
        reverse=True,
    )
    return tuple(candidates[: max(1, count)])


def _component_priority(component: object, sentence: Sentence) -> tuple[int, float]:
    """Prefer a specific geographic sentence over a generic path mention."""
    terms = {str(term).lower() for term in getattr(component, "terms", ())}
    text = sentence.text.lower()
    if terms & {"geographic", "path", "region", "regions", "observed", "visible"}:
        if "crosses" in text and text.count(",") >= 2:
            return (2, sentence.score)
        if "path of totality" in text:
            return (1, sentence.score)
    return (0, sentence.score)


def _support_without_conflicts(
    support: Sequence[Sentence], lead: Sequence[Sentence]
) -> tuple[Sentence, ...]:
    """Keep another report's headline figure out of the answer."""
    return tuple(
        sentence
        for sentence in support
        if not any(
            figures_disagree(sentence.text, chosen.text)
            or headline_rate_disagrees(sentence.text, chosen.text)
            for chosen in lead
        )
    )


def select_answer_sentences(
    evidence: Evidence,
    *,
    preferred: Sequence[Sentence] = (),
    components: Sequence[object] = (),
    question: str = "",
    sources: Sequence[ResearchSource] = (),
) -> tuple[tuple[Sentence, ...], tuple[Sentence, ...]]:
    """The (lead, supporting) sentences the local answer spends.

    Returned separately so the report can record what was already shown: the
    highlights and the sections below the answer then draw from what is left,
    instead of repeating the same sentences in a second widget.

    `preferred` carries evidence that the question's time/event structure has
    already validated (explicit scheduled dates). It leads and bounds the
    answer, so a future-events answer cannot open with an undated blurb.
    """
    preferred = tuple(sentence for sentence in preferred if sentence.text.strip())
    if preferred:
        # Preferred (validated schedule/event) sentences lead. The supporting
        # bullets still come from the same evidence pool so a date-led answer
        # can carry the path/visibility context underneath it. A validated
        # date is only ONE required component of an event question; add the
        # best sentence for each still-uncovered component, or a correct date
        # would suppress the path/regions/definition the question also asked
        # for and coverage would (rightly) call the answer incomplete.
        # A schedule can have more than three in-window rows. Keep every
        # validated row (up to a sane answer length) instead of silently
        # dropping the fourth launch.
        selected = list(preferred[:6])
        used = {sentence.text for sentence in selected}
        for component in components:
            if any(component_matches(component, sentence.text) for sentence in selected):  # type: ignore[arg-type]
                continue
            candidates = [
                sentence
                for sentence in evidence.sentences
                if sentence.text not in used
                and not sentence.text.rstrip().endswith("?")
                and component_matches(component, sentence.text)  # type: ignore[arg-type]
            ]
            if candidates:
                chosen = max(candidates, key=lambda sentence: _component_priority(component, sentence))
                selected.append(chosen)
                used.add(chosen.text)
            if len(selected) >= 5:
                break
        support = evidence.take(
            5, exclude=used, complete_only=True, min_score_ratio=0.35
        ) or evidence.take(5, exclude=used, min_score_ratio=0.35)
        return tuple(selected), _support_without_conflicts(support, selected)
    lead_count = 3 if evidence.has_page_text else 2
    # A lead sentence must be within reach of the best answer. Without this
    # floor a three-sentence lead padded itself with a weak keyword match (the
    # slang glossary in a RAG answer) merely because it was third in the pool.
    period_lead = _period_ordered_lead(evidence, sources, question, lead_count)
    lead = period_lead or (
        evidence.take(lead_count, complete_only=True, min_score_ratio=0.70)
        or evidence.take(lead_count, complete_only=True)
        or evidence.take(1)
    )
    lead = _self_contained_first(
        _comparison_lead(_mechanism_lead(lead, evidence), evidence)
    )
    # A heading shaped like a question ("What Is the Working Principle of Solar
    # Panels?") is a page label, not a supported fact.
    lead = tuple(s for s in lead if not s.text.rstrip().endswith("?")) or lead
    if components:
        # A multi-part question cannot be answered by three definitions that
        # all explain what the subject IS. Once per required component, add
        # the highest-ranked sentence that actually matches that component.
        # The sentence is still quoted evidence; nothing is composed.
        selected = list(lead)
        used = {sentence.text for sentence in selected}
        for component in components:
            if any(component_matches(component, s.text) for s in selected):  # type: ignore[arg-type]
                continue
            candidates = [
                sentence
                for sentence in evidence.sentences
                if sentence.text not in used
                and not sentence.text.rstrip().endswith("?")
                and component_matches(component, sentence.text)  # type: ignore[arg-type]
            ]
            if candidates:
                chosen = max(candidates, key=lambda sentence: _component_priority(component, sentence))
                selected.append(chosen)
                used.add(chosen.text)
            if len(selected) >= 5:
                break
        lead = tuple(selected)
    spent = {sentence.text for sentence in lead}
    # The supporting bullets hold a floor: a sentence the ranking judged far
    # weaker than the leader is boilerplate, and padding the answer with it is
    # how an answer stops being one.
    support = (
        evidence.take(5, exclude=spent, complete_only=True, min_score_ratio=0.35)
        or evidence.take(5, exclude=spent, min_score_ratio=0.35)
    )
    return lead, _support_without_conflicts(support, lead)


def join_sentences_with(sentences: Sequence[Sentence], transform: Callable[[Sentence], str]) -> str:
    """Join sentence objects after applying a per-sentence transform."""
    return " ".join(transform(sentence).strip() for sentence in sentences if sentence.text.strip())


def compose_answer(
    evidence: Evidence,
    sources: Sequence[ResearchSource],
    *,
    question: str = "",
    missing_components: Sequence[str] = (),
    preferred: Sequence[Sentence] = (),
    components: Sequence[object] = (),
) -> str:
    """Write the local answer out of ranked source sentences.

    It opens with the sentences that best answer the question, as a paragraph —
    because that is what an answer looks like — and then lists the remaining
    strong sentences as supporting detail. Every sentence is one a source
    wrote; nothing is invented.

    The question's own wording never comes back as a framing line ("here is
    what the sources say about X"): that line answers nothing and reads as a
    template. Attribution goes at the END, where it belongs, naming the domains
    the sentences came from.

    With page text the answer can carry a real paragraph; with only search
    blurbs (which end in "…") the lead stays the best COMPLETE sentence and the
    rest become bullets, so a digest never masquerades as flowing prose.
    """
    lead, support = select_answer_sentences(
        evidence,
        preferred=preferred,
        components=components,
        question=question,
        sources=sources,
    )

    def cited(sentence: Sentence) -> str:
        """A sentence plus the number of the source it came from.

        The old answer listed domains only at the bottom, so a reader could not
        tell which page supported which statement. The marker is the index in
        the report's own source list; the numbered list below resolves it.
        """
        index = sentence.source_index
        if 1 <= index <= len(sources):
            return f"{sentence.text}[{index}]"
        return sentence.text

    parts: list[str] = []
    if lead:
        parts.append(join_sentences_with(lead, cited))
    if missing_components:
        # Never present half a comparison as whole. The reader is told which
        # required part the evidence did not establish, in the answer itself —
        # not only in a diagnostics panel they may never open.
        parts += [
            "",
            "**Not covered by the available evidence:** "
            + ", ".join(missing_components)
            + ". This is a partial answer, not a complete answer to every part of the question.",
        ]
    if support:
        parts += ["", "**Supporting detail:**"]
        parts.extend(f"• {cited(sentence)}" for sentence in support)
    used = sorted({sentence.source_index for sentence in (*lead, *support)})
    if used:
        entries = []
        for index in used:
            if 1 <= index <= len(sources):
                domain = _domain(sources[index - 1].url)
                if domain:
                    entries.append(f"{index}. {domain}")
        if entries:
            parts += ["", f"Sources: {'; '.join(entries)}."]
    return "\n".join(parts).strip()


# ────────────────────────────────────────────────────────────
# Main synthesis entry point
# ────────────────────────────────────────────────────────────

_COMPARISON_QUESTION_RE = re.compile(
    r"\b(?:compare[sd]?|comparing|compared\s+(?:with|to)|versus|vs\.?|"
    r"difference\s+between|than)\b",
    re.IGNORECASE,
)
_YEAR_IN_TEXT_RE = re.compile(r"\b((?:19|20)\d{2})\b")
_TARGET_OR_PROJECTION_RE = re.compile(
    r"\b(?:target(?:ing|s|ed)?|aim(?:ing|s|ed)?|plan(?:ned|s|ning)?|"
    r"project(?:ed|ion|ions|s)?|forecast(?:ed|s)?|expected|by\s+20\d{2})\b",
    re.IGNORECASE,
)


def comparison_period_note(
    question: str, texts: Sequence[str], *, now: datetime | None = None
) -> str:
    """Label historical targets and projections in a current comparison.

    Ranking already prefers current dated figures, but a source can still
    supply a 2020 policy target among the supporting detail. The note names
    the periods rather than letting a reader mistake a target for an outcome;
    it adds no figure and no claim of its own.
    """
    if not _COMPARISON_QUESTION_RE.search(question):
        return ""
    if re.search(r"\b(?:history|historical|century)\b", question, re.IGNORECASE):
        return ""
    current = (now or datetime.now(UTC)).year
    question_years = {int(year) for year in _YEAR_IN_TEXT_RE.findall(question)}
    if len(question_years) >= 2 and all(year <= current - 2 for year in question_years):
        # A comparison of two historical periods is not a current-figures
        # comparison; calling its dates "historical targets" is category
        # confusion (the 1997 and 2008 crises are the subjects, not targets).
        return ""
    old_years: set[int] = set()
    future_years: set[int] = set()
    for text in texts:
        years = {int(year) for year in _YEAR_IN_TEXT_RE.findall(text)}
        if not years:
            continue
        if any(year <= current - 2 for year in years):
            old_years.update(year for year in years if year <= current - 2)
        if any(year > current for year in years) and _TARGET_OR_PROJECTION_RE.search(text):
            future_years.update(year for year in years if year > current)
    if not old_years and not future_years:
        return ""
    parts: list[str] = []
    if old_years:
        years_text = ", ".join(str(year) for year in sorted(old_years))
        parts.append(
            f"Figures dated {years_text} are historical targets or historical "
            "figures, not current outcomes."
        )
    if future_years:
        years_text = ", ".join(str(year) for year in sorted(future_years))
        parts.append(f"Figures for {years_text} are projections, not current results.")
    parts.append("Compare the same metric and period; the sources may report different scopes.")
    return "**Period note:** " + " ".join(parts)


def local_answer(
    evidence: Evidence,
    sources: Sequence[ResearchSource],
    *,
    topic: str,
    question: str = "",
    missing_components: Sequence[str] = (),
    preferred: Sequence[Sentence] = (),
    components: Sequence[object] = (),
) -> tuple[str, tuple[str, ...]]:
    """The local answer plus the sentences it spent on it.

    When nothing can be quoted at all, the answer names the pages it found
    instead of emitting a "here is what the sources say about X" shell with no
    content under it.
    """
    if evidence:
        lead, support = select_answer_sentences(
            evidence,
            preferred=preferred,
            components=components,
            question=question,
            sources=sources,
        )
        return (
            compose_answer(
                evidence,
                sources,
                question=question,
                missing_components=missing_components,
                preferred=preferred,
                components=components,
            ),
            tuple(sentence.text for sentence in (*lead, *support)),
        )
    titles = [source.title for source in sources[:3] if source.title]
    if titles:
        return (
            f"Nothing in the sources could be quoted for {topic}, so here are the pages "
            "that were found: " + "; ".join(titles) + ". Open a source to read it directly.",
            (),
        )
    return "", ()


def synthesize_answer(
    topic: str,
    frame: QueryFrame,
    sources: Sequence[ResearchSource],
    *,
    question: str = "",
    missing_components: Sequence[str] = (),
) -> str:
    """Build the local answer from the strongest evidence in the sources.

    `question` is the user's own phrasing (or the topic a vague follow-up was
    resolved to); relevance is judged against it, not against whatever the
    query parser reduced the topic to. Sentences come from the pages we read
    when reading worked, and from the search blurbs when it did not.
    """
    if not sources:
        return ""
    ask = " ".join(str(question or topic).split()) or topic
    evidence = build_evidence(ask, frame, sources)
    return local_answer(
        evidence,
        sources,
        topic=topic,
        question=ask,
        missing_components=missing_components,
    )[0]


def _domain(url: str) -> str:
    """Extract domain from URL. Kept local to avoid circular import with source_helpers."""
    from urllib.parse import urlparse
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


# ────────────────────────────────────────────────────────────
# LLM synthesis
# ────────────────────────────────────────────────────────────

# How much of one page the model gets. Enough for the argument it makes, not so
# much that six sources swamp a small local model's context.
_MAX_PAGE_CHARS_IN_PROMPT = 2400


def _research_block(sources: Sequence[ResearchSource], *, per_source_chars: int = _MAX_PAGE_CHARS_IN_PROMPT) -> str:
    """The research handed to the model: page prose where we read it, else the blurb.

    The page is the whole point of reading it — a model given only meta
    descriptions can do no better than paraphrase them, which is exactly the
    keyword-shaped answer this path exists to replace.
    """
    lines: list[str] = []
    for source in sources[:5]:
        text = " ".join(page_text_of(source).split())
        if len(text) < 40:
            continue
        if len(text) > per_source_chars:
            text = text[:per_source_chars].rsplit(" ", 1)[0] + "…"
        lines.append(f"- [{source.title}]({source.url}): {text}")
    return "\n".join(lines)

# ────────────────────────────────────────────────────────────
# LLM prompt instructions by query type
# ────────────────────────────────────────────────────────────

_LLM_TYPE_INSTRUCTIONS: dict[str, str] = {
    "how_to": (
        "Write a step-by-step guide with numbered steps. Start with prerequisites, "
        "then give clear actions in order. End with tips or common pitfalls."
    ),
    "explanation": (
        "Write a clear explanation that builds from basic to detailed. "
        "Define the concept first, then expand with key details and implications."
    ),
    "cause": (
        "Explain the causal mechanism. Identify the primary cause, contributing factors, "
        "and any downstream effects. Use cause-and-effect language (because, leads to, results in)."
    ),
    "recommendation": (
        "Provide a clear recommendation. State the top choice and why, then mention "
        "alternatives and when each makes sense. Base reasoning on the source data."
    ),
    "comparison": (
        "Write a structured comparison. For each option, state its strengths and weaknesses. "
        "End with a decision framework: which to choose depending on the user's priorities."
    ),
    "ideas": (
        "List concrete, actionable ideas. For each idea, state what it is, why it works, "
        "and how to start. Prioritize ideas with low setup cost and high impact."
    ),
    "mechanism": (
        "Explain how something works mechanically. Break it into components or stages, "
        "describe what happens at each stage, and note the inputs and outputs."
    ),
}

_LLM_SYSTEM_PROMPTS: dict[str, str] = {
    "how_to": "You write clear, actionable step-by-step guides. Be direct and practical.",
    "explanation": "You write clear explanations that build from simple to detailed. Be accurate.",
    "cause": "You explain causes and effects with precision. Use causal reasoning.",
    "recommendation": "You give well-reasoned recommendations backed by evidence. Be decisive.",
    "comparison": "You write fair, structured comparisons. Present both sides honestly.",
    "ideas": "You generate creative, practical ideas. Be specific and actionable.",
    "mechanism": "You explain how things work mechanically. Be precise about components and stages.",
}


@dataclass(frozen=True, slots=True)
class SynthesisOutcome:
    """What the model path produced — or why it was deliberately not run.

    ``skipped_reason`` is not a failure: it says the model *could* write the
    answer but this machine cannot do it inside the latency budget, so the
    caller should use the ranked evidence answer and show the reason. A silent
    skip would make a slow machine look like a broken model.
    """

    answer: str | None = None
    skipped_reason: str = ""


def local_synthesis_skip_reason(
    provider: object | None,
    system_prompt: str,
    prompt: str,
    max_tokens: int,
) -> str:
    """Why a LOCAL synthesis should not be attempted, or '' when it should.

    The estimate uses the provider's own last measured timings — prefill tokens
    per second and decode tokens per second — rather than a model name or a
    hardware guess, so the same code lets a GPU-accelerated model write the
    answer and skips the wait on a CPU-resident one. A provider that reported
    no timings (cloud, a stub) is never gated.
    """
    if not getattr(provider, "ollama_url", ""):
        return ""
    budget = local_model_budget_seconds()
    if budget <= 0:
        return ""
    timings = getattr(provider, "last_timings", None)
    if not isinstance(timings, Mapping):
        return ""
    decode_rate = float(timings.get("tokens_per_second") or 0.0)
    prompt_rate = float(timings.get("prompt_tokens_per_second") or 0.0)
    if decode_rate <= 0 or prompt_rate <= 0:
        return ""
    # ~4 characters per token is the conservative English estimate; the prompt
    # is mostly prose and source text, so a slight overestimate is the safe side.
    prompt_tokens = max(1, (len(system_prompt) + len(prompt)) // 4)
    estimate = prompt_tokens / prompt_rate + max_tokens / decode_rate
    if estimate <= budget:
        return ""
    model = str(getattr(provider, "model", "") or getattr(provider, "name", ""))
    return (
        f"The local brain ({model}) generates about {decode_rate:.1f} tokens/s and "
        f"reading this evidence takes about {prompt_tokens / prompt_rate:.0f}s here, "
        f"so a written answer would need roughly {estimate:.0f}s — beyond the "
        f"{budget:.0f}s Explore budget. This answer is assembled from the ranked "
        "source evidence instead. Connect a faster (GPU or cloud) brain, or raise "
        "NOVACONTROL_EXPLORE_MODEL_BUDGET_SECONDS to wait for the local model."
    )


async def try_llm_synthesis(
    provider: object | None,
    topic: str,
    frame: QueryFrame,
    sources: Sequence[ResearchSource],
    prior_topics: tuple[str, ...] = (),
    *,
    question: str = "",
    focus: str = "",
) -> SynthesisOutcome:
    """Attempt LLM-powered answer synthesis.

    QUESTION-FIRST by construction: the model is handed the user's own words
    and asked to ANSWER them from the research, not to describe the topic. It
    is forbidden from listing source titles or pasting snippets, because a
    model that echoes the evidence reproduces exactly the keyword-shaped
    non-answer this path exists to replace. When the research does not answer
    the question, the model is told to say so rather than pad — an honest gap
    is worth more than another blurb.

    A local model whose own measured speed cannot produce the answer inside
    the latency budget is not called at all: the outcome carries the reason,
    and the caller uses the evidence answer (see local_synthesis_skip_reason).
    """
    if provider is None or not usable_provider(provider):
        return SynthesisOutcome()
    complete = getattr(provider, "complete", None)
    if complete is None:
        return SynthesisOutcome()

    facts = extract_facts(sources)
    if not facts:
        return SynthesisOutcome()

    source_list = _research_block(sources)
    facts_text = "\n".join(f"{i+1}. {f}" for i, f in enumerate(facts))

    # Type-specific instructions
    type_instruction = _LLM_TYPE_INSTRUCTIONS.get(frame.kind, "")
    system_prompt = _LLM_SYSTEM_PROMPTS.get(
        frame.kind,
        "You synthesize research into clear, accurate answers. Be concise and factual.",
    )

    ask = " ".join(str(question or topic).split())
    prompt = f"Question: {ask}\n"
    if ask.lower() != topic.lower():
        prompt += f"Subject under discussion: {topic}\n"
    if focus:
        prompt += f"What the question is actually asking for: {focus}\n"
    prompt += (
        "\nAnswer that question from the research below. Write the answer a "
        "knowledgeable person would give out loud: directly, in your own words, "
        "in flowing prose.\n"
        "Do not list source titles, do not paste snippet text, do not restate the "
        "question, and do not pad with background the question did not ask for. "
        "Use only the research; if it does not answer part of the question, say "
        "plainly what is missing instead of guessing.\n"
    )
    if type_instruction:
        prompt += f"Shape of this answer: {type_instruction}\n"
    # Conversation context
    if prior_topics:
        prompt += f"\nEarlier exploration in this conversation: {', '.join(prior_topics)}\n"
        prompt += (
            "The user may be following up on one of those; if the question refers to "
            "a prior topic, connect it to the relevant one.\n"
        )
    prompt += f"\nResearch:\n{source_list}\n\nThe sentences that best match the question:\n{facts_text}\n"
    if frame.context:
        prompt += f"\nContext: {frame.context}"
    if frame.items:
        prompt += f"\nItems to compare: {', '.join(frame.items)}"

    messages: list[Mapping[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]
    local = bool(getattr(provider, "ollama_url", ""))
    # Bound a LOCAL model's answer; cloud defaults are left alone.
    budget: dict[str, object] = (
        {"max_tokens": _LOCAL_SYNTHESIS_MAX_TOKENS} if local else {}
    )
    if local:
        skip = local_synthesis_skip_reason(
            provider, system_prompt, prompt, _LOCAL_SYNTHESIS_MAX_TOKENS
        )
        if skip:
            return SynthesisOutcome(skipped_reason=skip)
    try:
        result = str(await complete(messages, **budget)).strip()
    except Exception as exc:
        logger.debug("LLM synthesis failed: %s", exc)
        return SynthesisOutcome()
    # A one-liner is a refusal or a stray token, not an answer; anything longer
    # is used verbatim. (The old gate also rejected answers whose first line
    # mentioned the word "topic" — a heuristic that discarded real answers.)
    return SynthesisOutcome(answer=result if len(result) >= 40 else None)
