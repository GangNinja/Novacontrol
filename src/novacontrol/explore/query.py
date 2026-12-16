"""Query parsing: raw text → structured QueryFrame.

Owns: parsing user questions into kind/subject/items/context.
No other module needs to parse queries.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class QueryFrame:
    original: str
    kind: str
    subject: str
    items: tuple[str, ...] = ()
    context: str = ""


def parse_query(query: str) -> QueryFrame:
    """Parse a user query into a structured frame."""
    original = " ".join(query.strip().split())
    text = re.sub(r"^(please\s+)?(can|could|would)\s+you\s+", "", original, flags=re.IGNORECASE)
    text = re.sub(r"^(please\s+)?", "", text, flags=re.IGNORECASE).strip()

    comparison = _comparison_frame(original, text)
    if comparison is not None:
        return comparison

    kind = "explanation"
    if re.match(r"^(give\s+me\s+some\s+ideas|give\s+me\s+ideas|ideas\s+for|brainstorm|suggest\s+ideas)\b", text, re.IGNORECASE):
        kind = "ideas"
    elif re.match(r"^(recommend|suggest|find|pick|choose|which|what\s+is\s+the\s+best)\b", text, re.IGNORECASE):
        kind = "recommendation"
    elif re.match(r"^why\b", text, re.IGNORECASE):
        kind = "cause"
    elif re.match(r"^(how\s+to|how\s+(do|can|should)\s+i)\b", text, re.IGNORECASE):
        kind = "how_to"
    elif re.match(r"^(plan|create|build|make|set\s+up|start|organize|find|get|prepare|design|develop|implement|write|code)\b", text, re.IGNORECASE):
        kind = "how_to"
    elif re.match(r"^(explain\s+)?how\b", text, re.IGNORECASE):
        kind = "mechanism"

    return QueryFrame(original=original, kind=kind, subject=_clean_topic(text))


def _comparison_frame(original: str, text: str) -> QueryFrame | None:
    match = re.match(r"^(compare|compare\s+and\s+contrast)\s+(.+)$", text, re.IGNORECASE)
    remainder = match.group(2).strip() if match else None
    if remainder is None and re.search(r"\b(vs\.?|versus)\b", text, re.IGNORECASE):
        remainder = text.strip()
    if remainder is None:
        return None
    # The compared items are named in the comparison clause; later clauses
    # explain dimensions ("including the crew, the vehicle ..."). Splitting
    # those clauses on "and" produced fake comparison sides such as
    # "Including the crew" and "the vehicle". Cut the clause at the first
    # dimension marker before splitting the two sides.
    remainder = re.split(r"(?<=[.!?])\s+", remainder, maxsplit=1)[0].strip()
    if not remainder:
        return None
    dimension_start = re.search(
        r"\s*,?\s+(?:including|in\s+terms\s+of|with\s+respect\s+to|"
        r"on\s+the\s+basis\s+of|across|regarding)\s+",
        remainder,
        re.IGNORECASE,
    )
    if dimension_start:
        remainder = remainder[: dimension_start.start()].strip(" ,")
    context_match = re.search(
        r"\s+(for|as|when choosing|to choose|if you want|for choosing)\s+(.+)$",
        remainder, re.IGNORECASE,
    )
    if context_match:
        core = remainder[:context_match.start()].strip(" ,.")
        context = context_match.group(2).strip(" ?.")
    else:
        core, context = remainder.strip(" ?."), ""
    items = _split_comparison_items(core)
    return (
        QueryFrame(original=original, kind="comparison", subject=_join_items(items), items=items, context=context)
        if len(items) >= 2
        else None
    )


def _split_comparison_items(text: str) -> tuple[str, ...]:
    normalized = re.sub(r"\b(vs\.?|versus)\b", ",", text, flags=re.IGNORECASE)
    # "Compare the 1997 Asian Financial Crisis with the 2008 Global Financial
    # Crisis" is a comparison even though it uses "with" rather than "vs".
    # Without this split the whole remainder became ONE item, the frame fell
    # back to "explanation", and coverage never required both crises.
    normalized = re.sub(r"\s+with\s+", ",", normalized, flags=re.IGNORECASE)
    normalized = re.sub(r",?\s+and\s+", ",", normalized, flags=re.IGNORECASE)
    parts = [p.strip(" ,.") for p in normalized.split(",")]
    cleaned, seen = [], set()
    for part in parts:
        if not part or part.lower() in seen:
            continue
        seen.add(part.lower())
        cleaned.append(part[:1].upper() + part[1:] if not part.isupper() or len(part) > 8 else part)
    return tuple(cleaned)


def _join_items(items: Sequence[str]) -> str:
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return f"{', '.join(items[:-1])}, and {items[-1]}"


# ────────────────────────────────────────────────────────────
# Topic cleaning
# ────────────────────────────────────────────────────────────

# Casual question scaffolding: users type "things to know about X", "what
# should i know about X", "whats the deal with X", "tell me stuff about X",
# "wtf is X" — the real topic is what FOLLOWS the marker, not what follows
# "what are". Anchoring on the marker keeps scaffold adjectives like
# "important" out of the search (which is how "...about brics summit 2026"
# ended up returning dictionary pages for the WORD "important").
_SCAFFOLD_MARKERS: tuple[re.Pattern[str], ...] = (
    # "the deal with X" / "whats the deal with X"
    re.compile(r"^(?:what(?:'s|s|\s+is)\s+)?the\s+deal\s+(?:with|about)\s+(.+)$", re.IGNORECASE),
    # "what should i know about X" / "what do i need to know about X"
    re.compile(r"^(?:what|anything)\s+(?:should|do|can|must)\s+i\s+(?:need\s+to\s+|to\s+)?know\s+(?:about|on|regarding)\s+(.+)$", re.IGNORECASE),
    # "tell me stuff about X" / "give me facts on X"
    re.compile(r"^(?:tell|give)\s+(?:me\s+)?(?:some\s+|any\s+)?(?:stuff|things?|facts?|info(?:rmation)?|details?|gist|scoop|lowdown)\s+(?:about|on|regarding)\s+(.+)$", re.IGNORECASE),
    # "wtf is X" / "what the heck is X"
    re.compile(r"^(?:wtf|wth|dafuq|what\s+the\s+(?:heck|hell))\s+(?:is|are|was|were)\s+(.+)$", re.IGNORECASE),
    # "i want to know about X" / "what do you think about X"
    re.compile(r"^(?:i\s+(?:want|need|would\s+like)\s+to\s+|what\s+(?:do|does)\s+[^?]*?\s+)?(?:think|know|hear|read|learn)\s+about\s+(.+)$", re.IGNORECASE),
    # "<adjectives> things/facts/info ... about X" — "the most important
    # things to know about X", "key facts about X", "info on X". The bounded
    # adjective run must not contain comparison scaffolding ("compare laptops
    # with details on pricing" is about the laptops, not "pricing").
    re.compile(
        r"^(?:the\s+|any\s+|some\s+)?"
        r"(?!.*\b(?:compare|versus|vs\.?|with|without|between)\b)"
        r"(?:[\w-]+\s+){0,5}?"
        r"(?:things?|stuff|facts?|info(?:rmation)?|details?|essentials?|gist|scoop|lowdown)\s+"
        r"(?:to\s+know\s+|i\s+should\s+know\s+|should\s+i\s+know\s+|one\s+should\s+know\s+)?"
        r"(?:about|on|regarding|concerning)\s+(.+)$",
        re.IGNORECASE,
    ),
    # "the basics of X" / "the gist of X"
    re.compile(r"^(?:the\s+)?(?:[\w-]+\s+){0,3}?(?:basics|essentials?|gist|scoop|lowdown)\s+of\s+(.+)$", re.IGNORECASE),
)

# Pronoun one-liners: "know about it" carries no topic.
_SCAFFOLD_NON_TOPICS = frozenset({"it", "this", "that", "them", "him", "her", "you", "me", "us"})


def _scaffold_anchor(text: str) -> str | None:
    """Topic anchored after a casual scaffold marker, or None.

    "What are the most important things to know about brics summit 2026?"
    -> "brics summit 2026". Returns None when no marker matches, leaving the
    existing question-prefix extraction in charge.
    """
    for marker in _SCAFFOLD_MARKERS:
        m = marker.match(text.strip())
        if m:
            tail = m.group(1).strip(" ?.!")
            if tail and tail.lower() not in _SCAFFOLD_NON_TOPICS:
                return tail
    return None


def _clean_topic(topic: str) -> str:
    text = " ".join(topic.strip().split())
    text = re.sub(r"^(please\s+)?(can|could|would)\s+you\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^(please\s+)?", "", text, flags=re.IGNORECASE)
    # Casual scaffold anchor, tried on the raw text AND again after removing a
    # leading question word ("what are the most important things to know about
    # X" anchors on the second pass, where the marker regex can match).
    anchor = _scaffold_anchor(text)
    if anchor is None:
        anchor = _scaffold_anchor(re.sub(r"^what(?:'s|s|\s+(?:is|are))\s+", "", text, flags=re.IGNORECASE))
    if anchor is not None:
        # Casual scaffold: the topic is everything after the marker. Skip the
        # question-prefix machinery; the shared suffix cleanup below still runs.
        text = anchor
        how_question = False
    else:
        how_question = text.lower().startswith(("explain how ", "how "))
    personal_how = re.match(r"^how\s+(do|can|should)\s+i\s+(.+)$", text, flags=re.IGNORECASE)
    if personal_how:
        text = personal_how.group(2)
    else:
        work_question = re.match(
            r"^(?:explain\s+)?how\s+(?:exactly\s+)?(?:do|does|did|can|should)\s+(.+?)\s+(?:actually\s+)?work\b.*$",
            text, flags=re.IGNORECASE,
        )
        if work_question:
            text = work_question.group(1)
        else:
            for pattern, replacement in (
                (r"^(please\s+)?explain\s+how\s+", ""),
                (r"^(please\s+)?explain\s+", ""),
                (r"^(please\s+)?research\s+", ""),
                (r"^(please\s+)?recommend\s+", ""),
                (r"^(please\s+)?suggest\s+", ""),
                (r"^(please\s+)?give\s+me\s+some\s+ideas\s+for\s+", ""),
                (r"^(please\s+)?give\s+me\s+ideas\s+for\s+", ""),
                (r"^(please\s+)?ideas\s+for\s+", ""),
                (r"^(please\s+)?brainstorm\s+", ""),
                (r"^(please\s+)?suggest\s+ideas\s+for\s+", ""),
                (r"^(please\s+)?find\s+", ""),
                (r"^(please\s+)?pick\s+", ""),
                (r"^(please\s+)?choose\s+", ""),
                (r"^(please\s+)?teach\s+me\s+(about\s+)?", ""),
                (r"^(please\s+)?tell\s+me\s+about\s+", ""),
                (r"^what\s+(is|are)\s+(the\s+)?", ""),
                (r"^why\s+(do|does|did|is|are|can|should)\s+", ""),
                (r"^pros\s+and\s+cons\s+of\s+", ""),
                (r"^how\s+to\s+", ""),
                (r"^how\s+(do|does|did|can|should)\s+", ""),
            ):
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    if how_question:
        text = re.sub(r"\s+actually\s+work\??$", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s+work\??$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*,?\s*(in simple terms|in plain english|for beginners|step by step|with examples)\??$", "", text, flags=re.IGNORECASE)
    text = text.strip(" ?.")
    for prefix in ("set up ", "create ", "build ", "make ", "start "):
        text = re.sub(r"^" + re.escape(prefix), "", text, flags=re.IGNORECASE)
    text = _strip_leading_article(text.strip())
    return text.strip() or topic.strip()


def display_subject(topic: str) -> str:
    return _strip_leading_article(topic)


def sentence_subject(topic: str) -> str:
    text = _strip_leading_article(topic)
    return text[:1].upper() + text[1:] if text else topic


def _strip_leading_article(topic: str) -> str:
    return re.sub(r"^(a|an|the)\s+", "", topic.strip(), flags=re.IGNORECASE)


# ────────────────────────────────────────────────────────────
# Commerce / shopping context
# ────────────────────────────────────────────────────────────

# Words that describe price or quality rather than the product itself.
# They are too generic to carry relevance alone (a page about the federal
# budget mentions "budget"), so shopping queries require a product-token match.
_SHOPPING_QUALIFIERS = frozenset({
    "budget", "budget-friendly", "cheap", "cheaper", "cheapest",
    "affordable", "inexpensive", "low-cost", "best", "top", "top-rated",
    "great", "good", "price", "priced", "prices", "pricing", "cost",
    "value", "worth", "deal", "deals", "discount", "sale", "under",
    "below", "around", "about", "less", "up", "to", "for",
})

# Strong commerce words: two or more signal buying intent even without an amount.
_COMMERCE_WORDS = (
    "buy", "purchase", "cheap", "affordable", "inexpensive", "low-cost",
    "budget", "price", "priced", "prices", "cost", "deal", "deals",
    "discount", "sale", "best", "top", "recommend", "recommended",
    "pick", "choose", "worth", "value",
)

_AMOUNT_RE = re.compile(
    r"(?:[$\u20ac\u00a3\u20b9]\s?\d[\d,]*"
    r"|\d[\d,]*\s*(?:usd|dollars?|rupees?|euros?|pounds?|inr|bucks?)\b"
    r"|(?:usd|dollars?|rupees?|euros?|pounds?|inr|bucks?)\s?\d[\d,]*"
    r"|(?:under|below|less\s+than|around|about|up\s+to)\s+[$\u20ac\u00a3\u20b9]?\s?\d[\d,]*)",
    re.IGNORECASE,
)


def detect_shopping_context(topic: str) -> bool:
    """Detect buying intent: an explicit price/amount, or commerce wording.

    'best budget laptops under 500' -> True (amount)
    'recommend a laptop for video editing under 1000' -> True (amount)
    'best budget laptops' -> True (best + budget)
    'how does the federal budget work' -> False (only the word 'budget')
    """
    text = topic.strip().lower()
    if _AMOUNT_RE.search(text):
        return True
    hits = sum(1 for word in _COMMERCE_WORDS if re.search(rf"\b{word}\b", text))
    return hits >= 2


def _find_price_phrase(topic: str) -> str:
    """Return the explicit price constraint, e.g. 'under $500' or '50000 rupees'."""
    match = _AMOUNT_RE.search(topic)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(0)).strip()


# ────────────────────────────────────────────────────────────
# Search query generation
# ────────────────────────────────────────────────────────────

# A topic that STARTS like a question or command goes through the question-
# stripping machinery below. Anything else is a headline, a trending-chip
# title, or a pasted phrase — every word carries topical signal, so stripping
# "filler" destroys the subject: 'No trailer for The Paradise: Nani comments…'
# collapsed to 'no trailer' (the preposition clipper ate everything after
# 'for The'), searched for the WORD 'trailer', and surfaced trucker slang and
# an unrelated film platform. Headlines return whole.
_QUESTION_START = re.compile(
    r"^(?:what|whats|why|how|who|where|when|which|is|are|was|were|am|do|does|did|"
    r"can|could|would|should|shall|"
    r"explain|compare|research|tell|give|teach|recommend|suggest|find|pick|choose|"
    r"learn|plan|create|build|make|set\s+up|start|organize|get|pros)\b",
    re.IGNORECASE,
)

_DEFINITION_START = re.compile(r"^(?:what\s+(?:is|are)|define|definition\s+of)\b", re.IGNORECASE)

def extract_search_topic(topic: str) -> str:
    """Extract the core searchable topic from a user question.

    Removes question prefixes, action verbs, and filler words.
    'Plan a fun scavenger hunt in my area' -> 'scavenger hunt'
    'How does quantum computing work?' -> 'quantum computing'

    A topic that is not shaped like a question or command (a news headline, a
    trending-chip title, a pasted phrase) is returned whole: question-stripping
    machinery assumes filler, and a headline has none.
    """
    # A long multi-part question is several sentences. Searching the whole
    # essay-like string made every provider return nothing (the holdout Suez
    # question's 24-word query was rejected by both engines). The FIRST
    # question/instruction sentence names the subject; later sentences are
    # requested dimensions, not additional search terms.
    raw = " ".join((topic or "").split())
    # A period inside an abbreviation ("U.S.", "U.K.", "e.g.") is not a
    # sentence boundary. Splitting there reduced "What was the U.S. annual
    # inflation rate..." to the two-word topic "u.s". New sentences start with
    # a capital letter or digit; an abbreviation is followed by a lowercase
    # noun ("annual", "inflation").
    first_sentence = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9])", raw, maxsplit=1
    )[0].strip()
    if (
        _QUESTION_START.match(first_sentence)
        and len(first_sentence.split()) >= 3
        and len(first_sentence.split()) < len(raw.split())
    ):
        topic = first_sentence
    text = topic.lower().strip(" ?.")
    # Casual scaffold anchor first (same markers as _clean_topic): the topic
    # is what FOLLOWS "things to know about" / "the deal with" / "stuff about"
    # — anchoring here keeps scaffold words like "important" out of searches.
    anchor = _scaffold_anchor(text)
    if anchor is None:
        anchor = _scaffold_anchor(re.sub(r"^what(?:'s|s|\s+(?:is|are))\s+", "", text, flags=re.IGNORECASE))
    if anchor is not None:
        text = anchor
    elif not _QUESTION_START.match(text):
        # Headline / chip / pasted phrase: whole when short, otherwise trimmed
        # to its proper-noun spine (a full 13-word headline as a search query
        # drowns; the names carry the story).
        text = re.sub(r"\s+", " ", text).strip(" .,:;!?" )
        spine = _headline_core(text) or _headline_core(topic)
        if spine:
            return spine
        return text or topic.strip()
    for prefix in (
        r"^(please\s+)?(can|could|would)\s+you\s+",
        r"^(please\s+)?explain\s+(how\s+)?",
        r"^(please\s+)?give\s+me\s+(some\s+)?(ideas\s+for\s+)?",
        r"^(please\s+)?find\s+(me\s+)?",
        r"^(please\s+)?suggest\s+",
        r"^(please\s+)?",
    ):
        text = re.sub(prefix, "", text, flags=re.IGNORECASE)
    text = text.strip(" ?.")
    for starter in (
        r"^(how\s+to|how\s+(do|can|should)\s+i)\s+",
        r"^(how\s+(does|do|did|can|should)\s+)\s*",
        r"^(what\s+(is|are)\s+(the\s+)?(best|most|main|key|important)\s+)?",
        r"^(what\s+(is|are|was|were)\s+(the\s+)?)",
        r"^(why\s+(do|does|did|is|are|can|should)\s+)\s*",
        r"^(compare\s+(and\s+contrast\s+)?)\s*",
        r"^(best\s+)\s*",
        r"^(give\s+me\s+)?",
        r"^(find\s+me\s+)?",
        r"^(suggest\s+)?",
    ):
        text = re.sub(starter, "", text, flags=re.IGNORECASE)
    text = text.strip(" ?.")
    for verb in ("plan", "create", "build", "make", "set up", "start",
                 "organize", "find", "get", "choose", "pick", "learn"):
        if text.startswith(verb):
            text = text[len(verb):].strip()
            break
    # The trailing group is word-bounded. Without `\b`, its one-letter article
    # alternative matched the FIRST LETTER of a name and deleted the rest:
    # "what is the capital of Australia" became "capital" (" of a" + "ustralia"),
    # "...in America" became "...in". That collapsed the search to a single
    # generic word and was a direct cause of irrelevant or empty retrieval.
    # ... but do not clip a phrase that carries the question's named subject:
    # "the fall of the Roman Empire" lost "of the Roman Empire", leaving only
    # "what caused fall" and rejecting every correct article. A tail containing
    # a proper noun is subject, not context ("on a balcony" is context).
    clipper = re.compile(
        r"\s+(in|at|on|for|of|to|from|with|under|over|about)\s+"
        r"(my|the|an|a|your|this|that|some|any|1000|2024|2025)\b.*"
    )
    clip_match = clipper.search(text)
    if clip_match:
        tail = text[clip_match.start():]
        entities = _proper_tokens(topic)
        # A context tail is short ("in my area", "for beginners"). A tail that
        # carries two or more distinctive subject words is the subject itself
        # ("ranking of the world's largest semiconductor companies"); clipping
        # it left a generic two-word query and retrieved unrelated rankings.
        tail_terms = [
            term for term in content_terms(tail)
            if term not in _GENERIC_SUBJECT_TERMS
            and not _is_amount_token(term)
        ]
        # A year in the tail is a reporting-period constraint, not filler:
        # "deforestation in 2025" lost the year and became an undated query.
        has_year = bool(re.search(r"\b(?:19|20)\d{2}\b", tail))
        if not has_year and not any(entity in tail for entity in entities) and len(tail_terms) < 2:
            text = text[: clip_match.start()]
    text = re.sub(r"\s+(work|happening|going|mean|means|called)\??$", "", text)
    text = re.sub(
        r"\b(a|an|the|fun|good|best|great|new|simple|easy|quick|cool|really|very|some|ideas)\b",
        " ", text,
    )
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < 3:
        words = topic.split()
        content = [w for w in words if w.lower() not in {
            'a', 'an', 'the', 'in', 'my', 'your', 'area', 'for', 'with',
            'and', 'or', 'is', 'are', 'how', 'what', 'why', 'can', 'do',
            'does', 'should', 'would', 'could', 'please', 'me', 'i'}]
        text = " ".join(content[-3:]) if len(content) > 3 else " ".join(content)
    return text.strip() or topic


def _search_core(topic: str) -> str:
    """The subject for a search box, with a second deliverable clause cut.

    "...semiconductor ranking, and how has it changed" asks two things. The
    second clause stays in coverage, but including it in the search string
    made the query an essay and hid the real subject. Evidence scoring still
    uses the whole question; only retrieval uses this shorter core.
    """
    core = extract_search_topic(topic)
    second_clause = re.search(
        r"(?:\s+and\s+|,\s*)(?:how|what|which|why|when|where|who|whether)\b",
        core,
        re.IGNORECASE,
    )
    if second_clause and len(core[: second_clause.start()].split()) >= 3:
        return core[: second_clause.start()].strip()
    return core


def keyword_query(topic: str, *, limit: int = 9) -> str:
    """Compact keyword query that keeps years, entities and short symbols.

    ``content_terms`` is tuned for relevance matching and deliberately drops
    tokens shorter than three letters and generic words such as "Change".
    That is wrong for a search box: it turned "vitamin D" into "vitamin",
    "Change Healthcare" into "healthcare" and "in 2025" into no year at all.
    This keeps the user's own casing for short symbols and keeps four-digit
    years, proper nouns and meaningful verbs, dropping only question filler.
    """
    filler = _FUNCTION_WORDS | frozenset({
        "how", "what", "why", "when", "where", "who", "which", "whether",
        "does", "do", "did", "is", "are", "was", "were", "can", "could",
        "should", "would", "will", "has", "have", "had", "be", "been",
        "being", "give", "tell", "explain", "please", "compare", "much", "many",
        "mean",
        "means", "happens", "happen", "there", "their", "they", "them",
        "this", "that", "these", "those", "its", "it", "by", "as", "if",
    })
    tokens: list[str] = []
    seen: set[str] = set()
    raw = " ".join((topic or "").split())
    for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-.]*", raw):
        token = re.sub(r"'s$", "", _token(word), flags=re.IGNORECASE)
        lower = token.lower()
        if not token or lower in filler or lower in seen:
            continue
        if len(token) < 3 and not (
            token.isdigit() or any(char.isupper() for char in token)
        ):
            continue
        seen.add(lower)
        tokens.append(token)
        if len(tokens) >= limit:
            break
    return " ".join(tokens)


def proper_phrase(topic: str) -> str:
    """A multi-word proper name from the question, without its possessive.

    "Change Healthcare" and "United Nations" are exact entities; unquoted
    news search returned generic ransomware or peacekeeping stories instead.
    The phrase is taken from the user's own capitalization, not from a topic
    list.
    """
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-.]*", topic or "")
    stop = {
        "what", "how", "why", "when", "where", "who", "which", "is", "are",
        "was", "were", "does", "do", "did", "can", "should", "would",
        "the", "a", "an", "in", "on", "of", "for", "and", "to", "compare",
    }
    runs: list[str] = []
    current: list[str] = []
    for index, token in enumerate(tokens):
        starts_upper = bool(token) and token[0].isupper()
        if index > 0 and starts_upper and token.lower().strip(".") not in stop:
            current.append(token)
        else:
            if 2 <= len(current) <= 4:
                runs.append(" ".join(current))
            current = []
    if 2 <= len(current) <= 4:
        runs.append(" ".join(current))
    if not runs:
        return ""
    phrase = max(runs, key=lambda item: len(item.split()))
    phrase = re.sub(r"'s$", "", phrase, flags=re.IGNORECASE)
    return phrase


def build_search_queries(topic: str, max_sources: int) -> tuple[tuple[str, str], ...]:
    """Generate topic-aware search queries from cleaned topic words.

    Used when NO synthesis model is connected: `planner.plan_research` has the
    model choose the queries whenever there is one, because a model can read
    what the question actually asks for and no keyword transformation can.

    Headlines that describe an EVENT (``Bangladesh, Pakistan agree to trade
    essential goods``) keep the event words in the search. The old headline
    path reduced every pasted headline to its proper-noun spine, turning that
    query into ``bangladesh pakistan`` — a query that is answered by cricket
    scores and the history of East Pakistan, not by the agreement the reader
    asked about. Entity-only headlines keep their old spine behaviour.
    """
    lower = topic.lower()
    core = _search_core(topic)
    if detect_shopping_context(topic):
        # Re-anchor the price constraint: extract_search_topic can clip amounts
        # like 'under 1000', and for shopping queries the ceiling is essential.
        phrase = _find_price_phrase(topic)
        if phrase and phrase.lower() not in core:
            core = f"{core} {phrase}".strip()

    asked = " ".join(topic.strip().split()).strip("?.")
    # Preserve reporting years in the query core. ``extract_search_topic``
    # drops context tails, and a second clause ("compare with 2024") was cut;
    # both removals lost the period the question explicitly asked about.
    asked_years = list(dict.fromkeys(re.findall(r"\b(?:19|20)\d{2}\b", asked)))
    missing_years = [year for year in asked_years if year not in core]
    if missing_years:
        core = f"{core} {' '.join(missing_years)}".strip()
    # "Current" facts need the current year in the query; without it engines
    # return undated evergreen pages. Only add it when the question has no
    # explicit year of its own.
    if not asked_years and re.search(
        r"\b(?:current|currently|latest|still|today)\b", lower
    ):
        core = f"{core} {datetime.now(UTC).year}".strip()
    event_core = _event_search_core(topic)
    event_terms = query_event_terms(topic)
    if event_terms and not _QUESTION_START.match(asked) and event_core:
        # Preserve the event as its own query. The full headline is preferable
        # when it fits a search box; a very long headline is compressed to its
        # entities plus its event words rather than its entities alone.
        first = asked if len(asked.split()) <= 12 else event_core
        queries: list[tuple[str, str]] = [(first, "headline")]
        if event_core.lower() != first.lower():
            queries.append((event_core, "event"))
        if "news" not in event_core.lower():
            queries.append((f"{event_core} latest news", "news"))
        return tuple(queries[: max(2, min(max_sources, 4))])

    queries = [(core, "web")]
    # A natural-language question is often a poor engine query: keep a compact
    # keyword variant that preserves years, proper names and short symbols
    # ("vitamin D", "Change Healthcare", "2025", "El Nino").
    keywords = keyword_query(asked, limit=8)
    phrase = proper_phrase(asked)
    if phrase and phrase.lower() in keywords.lower():
        keywords = re.sub(
            re.escape(phrase), f'"{phrase}"', keywords, count=1, flags=re.IGNORECASE
        )
    keyword_words = keywords.split()
    if len(keyword_words) >= 3 and keywords.lower() != core.lower():
        queries.append((keywords, "keywords"))
    if phrase:
        # A short quoted-entity query is what news/reference engines answer best
        # ("Change Healthcare" + ransomware attack security). Long natural
        # questions and over-long keyword strings returned unrelated stories.
        phrase_lower = {word.lower() for word in phrase.split()}
        ask_skip = {
            "root", "cause", "main", "countries", "currently", "current",
            "contribute", "most", "work", "works", "level", "what", "how",
            "does", "which", "why", "when", "where", "who", "compare",
            "many", "much", "about", "give", "explain", "still", "today",
        }
        entity_keys = [
            word for word in keyword_query(asked, limit=16).split()
            if word.lower() not in phrase_lower
            and word.lower() not in ask_skip
            and not re.fullmatch(r"(?:19|20)\d{2}", word)
        ][:3]
        if entity_keys:
            queries.append((f'"{phrase}" ' + " ".join(entity_keys), "entity"))
    # A dated statistical ask needs the report for that period. Generic pages
    # update their tables to the current month and push the requested release
    # down the ranking; an exact period phrase brings the release back.
    period_phrase = re.search(
        r"\b(January|February|March|April|May|June|July|August|September|"
        r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|"
        r"Oct|Nov|Dec)\s+(?:19|20)\d{2}\b",
        asked,
        re.IGNORECASE,
    )
    asks_value = re.search(
        r"\b(?:rate|level|figure|number|amount|cost|price|total|value|"
        r"inflation|growth|deaths?|cases?|how\s+much|how\s+many)\b",
        lower,
    )
    if period_phrase and asks_value:
        queries.append(
            (f'"{period_phrase.group(0)}" {core} data report', "period-report")
        )
    elif asked_years and asks_value:
        # Year-only statistical asks ("deforestation in 2025 ... compare
        # 2024") need the same period anchor as month-year asks.
        queries.append((f"{keywords} data report", "period-report"))
    # Evidence and investigation questions are answered by reviews or official
    # reports, not by the first news story that repeats the keywords.
    if re.search(r"\b(?:reliable\s+evidence|systematic\s+review|meta-analysis|conflicting\s+(?:trial|stud|evidence)|clinical\s+trial)\b", lower):
        evidence_noise = {
            "reliable", "evidence", "conflicting", "trial", "trials", "results",
            "interpreted", "prevent", "prevents", "preventing", "highly",
            "effective", "strong", "agree", "estimates", "real-world",
        }
        concise = [
            word for word in keyword_query(asked, limit=14).split()
            if word.lower() not in evidence_noise
        ]
        queries.append((
            " ".join((*concise[:8], "systematic", "review", "meta-analysis")),
            "evidence-review",
        ))
    elif re.search(r"\b(?:root\s+cause|security\s+failure|what\s+went\s+wrong|investigation)\b", lower):
        queries.append((f"{' '.join(keyword_words[:6])} official report investigation", "official-report"))
    # A comparison is answered by evidence about BOTH sides. One combined query
    # can return only the more popular side (Artemis III crowded out Artemis II);
    # one query per compared side restores balance.
    comparison_frame = parse_query(topic)
    if comparison_frame.kind == "comparison":
        for item in comparison_frame.items[:2]:
            side = item.strip(" .,?")
            if not side:
                continue
            if len(side.split()) < 2 and keyword_words:
                # A lone adjective ("Symmetric") does not name the thing being
                # compared; attach the question's own keyword phrase.
                side = f"{side} {' '.join(keyword_words[:4])}"
            if side.lower() != core.lower():
                queries.append((side, "comparison-side"))
    if any(lower.startswith(w) for w in ("how to", "how do", "how can", "plan", "create", "build", "start", "set up", "make", "organize")):
        queries.append((f"{core} step by step guide", "guide"))
    elif any(lower.startswith(w) for w in ("compare", "vs", "versus")):
        queries.append((f"{core} pros cons comparison", "comparison"))
    elif any(lower.startswith(w) for w in ("what is", "what are", "explain")):
        queries.append((f"{core} explained simply", "definition"))
    elif any(lower.startswith(w) for w in ("why", "cause", "reason")):
        queries.append((f"{core} reasons explanation", "explanation"))
    elif any(lower.startswith(w) for w in ("best", "recommend", "suggest", "top")):
        queries.append((f"{core} best options review", "review"))
    else:
        queries.append((f"{core} explained simply", "explanation"))
    # Question-shaped topics get their own words searched too: engines answer "why
    # do cats purr" as a question, and the keyword core alone is what returns
    # pages about the words instead of the question.
    if _QUESTION_START.match(asked) and len(asked.split()) <= 12 and asked.lower() != core.lower():
        queries.append((asked, "question"))
    # "Next X after 8 December 2026" is often answered by a calendar page for
    # the FOLLOWING year, while a search containing the current year returns
    # extensive coverage of the eclipse that just passed. Add a next-year
    # variation derived from the user's own date (not a subject-specific
    # answer): "next total solar eclipse 2027".
    after = re.search(
        r"\bafter\s+\d{1,2}\s+(?:january|february|march|april|may|june|july|"
        r"august|september|october|november|december|jan|feb|mar|apr|jun|jul|"
        r"aug|sep|sept|oct|nov|dec)\s+(20\d{2})\b",
        asked,
        re.IGNORECASE,
    )
    if after:
        event = re.sub(
            r"^(?:when|what|which)\s+(?:is|are|was|were|will)\s+", "", core,
            flags=re.IGNORECASE,
        )
        event = re.sub(r"^next\s+", "", event, flags=re.IGNORECASE)
        event = re.sub(r"\s+after\s+.*$", "", event, flags=re.IGNORECASE)
        if event:
            queries.append((f"next {event} {int(after.group(1)) + 1}", "next-event"))
    # A launch-schedule question is answered by a schedule page, not by the
    # long natural-language question. The place name comes from the question's
    # own capitalized entities; no launch, mission or date is supplied here.
    if re.search(r"\blaunch(?:es)?\b", lower) and re.search(
        r"\b(?:scheduled|schedule|upcoming|next)\b", lower
    ):
        place = " ".join(
            token for token in _proper_tokens(topic)
            if token not in {"europe", "european"}
        )
        if place:
            queries.append((f"{place} launch schedule", "schedule"))
    return tuple(queries[:max(2, min(max_sources, 4))])

def wiki_search_variations(topic: str) -> list[str]:
    """Generate Wikipedia search variations to avoid disambiguation traps."""
    variations: list[str] = []
    core = _search_core(topic)
    # Search engines answer a question-shaped phrase badly. The distinctive
    # content words name the article ("magnetic field Mars", "semiconductor
    # capitalization") and are the best single fallback query. Try the
    # keyword form first, then the natural-language core.
    keywords = keyword_query(topic)
    if len(keywords.split()) >= 2 and keywords.lower() != core.lower():
        variations.append(keywords.title())
    variations.append(core.title())
    variations.append(core)
    words = core.split()
    if len(words) >= 2:
        variations.append("_".join(w.capitalize() for w in words))
    context_words = {
        "scavenger hunt": ["Scavenger hunt (game)"],
        "northern lights": ["Aurora", "Aurora borealis"],
        "aurora borealis": ["Aurora", "Northern lights"],
    }
    text = topic.lower().strip(" ?.")
    for key, extras in context_words.items():
        if key in text:
            variations.extend(extras)
    seen: set[str] = set()
    result: list[str] = []
    for v in variations:
        v_lower = v.lower().strip()
        if v_lower and v_lower not in seen:
            seen.add(v_lower)
            result.append(v)
    return result


def relevance_score(title: str, snippet: str, url: str, topic: str) -> float:
    """Generic relevance of a candidate source to the topic (0..~5).

    Information-retrieval scoring, not rules: (1) how many of the topic's
    capitalized ENTITIES appear, weighted highest — entities define the story;
    (2) full-phrase match; (3) content-word coverage; (4) EVENT-term coverage.
    A page that names the topic's entities in its title out-scores one that
    merely shares a keyword. When the query describes an event, entity overlap
    alone is deliberately capped: cricket and historical pages that mention
    Bangladesh and Pakistan are not evidence of a trade agreement.
    """
    combined = f"{title.lower()} {(snippet or '').lower()}"
    title_lower = title.lower()
    topic_stripped = topic.strip()

    entities = _proper_tokens(topic_stripped)
    entity_hits = sum(1 for e in entities if e in combined)
    entity_boost = 2.0 if entities and entity_hits == len(entities) else (1.0 if entity_hits else 0.0)

    phrase = extract_search_topic(topic_stripped).lower().strip()
    phrase_boost = 1.5 if len(phrase) > 3 and phrase in combined else 0.0

    content = [
        w for w in (_token(w) for w in extract_search_topic(topic_stripped).split())
        if len(w) > 2 and w not in _FUNCTION_WORDS
    ]
    coverage = (sum(1 for w in content if w in combined) / len(content)) if content else 0.0

    title_presence = 0.5 if phrase and phrase in title_lower else 0.0
    event_terms = query_event_terms(topic_stripped)
    event_hits = sum(1 for term in event_terms if term in combined)
    event_boost = (1.5 * event_hits / len(event_terms)) if event_terms else 0.0
    if event_terms and not event_hits:
        # Do not let an authoritative page about a different event in the same
        # countries inherit the full entity score.
        entity_boost = min(entity_boost, 0.75)
    score = entity_boost + phrase_boost + coverage + title_presence + event_boost
    if not event_terms and "news.google.com" in url.lower():
        # A news item matching a non-news question ("capital of Australia"
        # surfacing a capital-markets story) is a weaker answer than a
        # reference page on the same subject. Downweight it so the relevance
        # cutoff drops it; it stays available for genuinely news-shaped queries.
        score -= 0.6
    return score


def is_wiki_film_result(source_title: str, source_snippet: str) -> bool:
    """Check if a Wikipedia result is about a film/TV show instead of the topic."""
    combined = f"{source_title.lower()} {(source_snippet or '').lower()}"
    return any(ind in combined for ind in (
        "american comedy film", "american film", "directed by",
        "starring", "television series", "feature film",
        "release date", "box office",
    ))


# Strong event/relationship cues. These are the words that make a query a
# story about something HAPPENING, not merely a pair of named entities. The
# relevance gate uses them to require event alignment instead of accepting any
# page that mentions the countries/people involved.
_EVENT_CUES = frozenset({
    "agree", "agreed", "agrees", "agreement", "agreements", "announce",
    "announced", "announcement", "announces", "approve", "approved", "approves",
    "ban", "banned", "bans", "buy", "buying", "buys", "ceasefire", "cut",
    "cuts", "deal", "deals", "earthquake", "election", "elections", "enforce",
    "enforces", "export", "exports", "flood", "floods", "hurricane", "import",
    "imports", "impose", "imposed", "imposes", "launch", "launched", "launches",
    "meet", "meeting", "negotiate", "negotiated", "negotiation", "negotiations",
    "pact", "quake", "raise", "raised", "raises", "relations", "remove", "removed",
    "removes", "sanction", "sanctions", "sign", "signed", "signs", "storm", "strikes",
    "summit", "talks", "tariff", "tariffs", "trade", "treaty", "tsunami", "visit",
    "visited", "votes", "war", "wildfire", "wildfires",
})


def query_event_terms(topic: str) -> tuple[str, ...]:
    """Event-bearing content words of a query, or () for a non-event query.

    ``Bangladesh, Pakistan agree to trade essential goods`` -> ``('agree',
    'trade', 'essential', 'goods')``. The named entities are excluded: they
    identify the subjects, not what happened to them. A query containing no
    event cue (``quantum computing``) returns () and keeps the existing
    entity-topic relevance behaviour.
    """
    terms = content_terms(topic)
    if not any(term in _EVENT_CUES for term in terms):
        return ()
    entities = set(_proper_tokens(topic))
    return tuple(term for term in terms if term not in entities)


def requires_event_alignment(topic: str) -> bool:
    """Whether relevance must include the query's event/relationship, not just names."""
    return bool(query_event_terms(topic))


def headline_subject_terms(topic: str) -> tuple[str, ...]:
    """Non-entity subject words in a headline, e.g. 'football match'.

    Used only by the direct-evidence gate. It keeps a two-country story from
    accepting a page that merely names both countries but is about a completely
    different subject (a football fixture for a trade story, or the reverse).
    """
    if _QUESTION_START.match(topic.strip()):
        return ()
    entities = set(_proper_tokens(topic))
    return tuple(term for term in content_terms(topic) if term not in entities)


def question_focus_terms(topic: str) -> tuple[str, ...]:
    """The words a question is actually asking about, excluding named subjects.

    'Why did the Berlin Wall fall in 1989' -> ('fall', '1989'); a visitor guide
    that mentions the Berlin Wall but neither the fall nor the year is not
    evidence for the question. Non-question topics return ().
    """
    if not _QUESTION_START.match(topic.strip()):
        return ()
    # Use the cleaned question topic, not the raw sentence: "how do vaccines
    # work" asks about vaccines, not about the word "work". Question
    # scaffolding verbs (work/mean/happen/called) describe the ASKING, not the
    # subject, so a page about garbage collection should not be rejected for
    # not containing the word "work".
    entities = set(_proper_tokens(topic))
    return tuple(
        term
        for term in content_terms(extract_search_topic(topic))
        if term not in entities and term not in _QUESTION_SCAFFOLD_TERMS
    )


# Verbs/participles that belong to the question's grammar rather than to its
# subject. "How does garbage collection work in Python" is about garbage
# collection, not about the word "work".
_QUESTION_SCAFFOLD_TERMS = frozenset({
    "work", "works", "working", "mean", "means", "meaning", "happen",
    "happens", "happened", "call", "called", "become", "becomes", "known",
})



def is_directly_relevant(
    title: str, snippet: str, url: str, topic: str, *, min_event_terms: int = 2
) -> bool:
    """A stricter gate for event queries: the source must contain the event.

    ``is_relevant`` is the broad candidate gate and intentionally keeps its
    historical entity behaviour. Direct evidence for an event query needs both
    the named subjects and at least two of the query's event terms (or one when
    the query has only one). This is what stops a Bangladesh–Pakistan cricket
    score, or an East Pakistan history page, from becoming evidence for a trade
    agreement. Non-event topics are unchanged.
    """
    if not is_relevant(title, snippet, url, topic):
        return False
    combined = f"{title.lower()} {(snippet or '').lower()}"
    event_terms = query_event_terms(topic)
    entities = _proper_tokens(topic)
    if not event_terms:
        # A headline still has a subject beyond its names, and a question has a
        # focus beyond its named subject. The broad gate remains entity-based
        # for compatibility; this stricter gate asks the source to mention what
        # the user actually asked about. It rejects a visitor guide that only
        # repeats "Berlin Wall" for a question about why it fell.
        subject_terms = headline_subject_terms(topic) or question_focus_terms(topic)
        if entities and not any(entity in combined for entity in entities):
            return False
        # A comparison question is answered by one page per side. A page whose
        # TITLE names one compared side is direct evidence for that side even
        # when its lead does not repeat the generic word "mission".
        if entities and re.search(
            r"\b(?:compare|versus|vs\.?|difference\s+between)\b", topic, re.IGNORECASE
        ) and any(term_in_text(title.lower(), entity) for entity in entities):
            return True
        # The distinctive subject must appear. Entity names alone are not
        # enough when the question names no entity: a page of boxing rankings
        # shares "current ranking" with a chip-industry ranking question but
        # says nothing about semiconductors.
        anchors = subject_anchor_terms(topic)
        comparison_query = bool(
            re.search(r"\b(?:compare|versus|vs\.?|difference\s+between)\b", topic, re.IGNORECASE)
        )
        if anchors and not any(term_in_text(combined, anchor) for anchor in anchors):
            # A comparison page named for one side is the exception (an
            # Artemis II page need not say "mission"). A generic page that only
            # repeats the question's entity ("U.S. News", "U.S. Bank") is not
            # evidence for an inflation-rate question.
            if not (
                comparison_query
                and entities
                and any(term_in_text(title.lower(), entity) for entity in entities)
            ):
                return False
        if subject_terms:
            # Two subject/focus terms, not three: a question names its subject
            # and asks one thing about it, and demanding a third word rejects
            # correct pages that phrase the answer differently (a Canberra page
            # answers "capital of Australia" without repeating "founded").
            needed = min(2, len(subject_terms))
            hits = sum(1 for term in subject_terms if term in combined)
            # A page that names the subject's entity AND answers one focus term
            # is evidence for that part of the question. A multi-part question
            # ("capital of Australia and when was it founded") is answered by
            # two pages, and neither repeats every focus word.
            entity_named = bool(entities) and any(entity in combined for entity in entities)
            if hits < needed and not (hits >= 1 and entity_named):
                return False
            # A one-word definition asks what the thing IS. A travel or
            # shopping page whose title merely contains the word ("Cheap
            # flights inflation") is not a definition.
            if _DEFINITION_START.match(topic.strip()) and len(subject_terms) == 1:
                return title.lower().startswith(subject_terms[0])
            return True
        return True
    matched = [term for term in event_terms if term in combined]
    needed = min_event_terms if len(event_terms) >= min_event_terms else 1
    if len(matched) < needed:
        return False
    if entities:
        entity_hits = sum(1 for entity in entities if entity in combined)
        if len(entities) >= 2 and entity_hits < 2:
            return False
    return True


def is_relevant(title: str, snippet: str, url: str, topic: str) -> bool:
    """Check if a search result is relevant to the topic."""
    combined = f"{title.lower()} {snippet.lower()}"
    url_lower = url.lower()
    blocked = ("airtel.in", "jio.com", "flipkart.com", "facebook.com", "twitter.com")
    if any(d in url_lower for d in blocked):
        return False
    if any(p in combined for p in ("dictionary definition", "define ", "meaning of ")):
        if any(d in url_lower for d in ("dictionary", "definition")):
            return False
    wiki_topic = (extract_search_topic(topic).title() or topic).lower()
    topic_words = {w for w in (_token(w) for w in wiki_topic.split()) if len(w) > 2}
    if not topic_words:
        return True
    if detect_shopping_context(topic):
        # Qualifier words ('budget', 'under', digits) must not carry relevance
        # alone: a page about the federal budget matches 'budget' but is not a
        # product result. Require one real product token.
        product_words = {
            w for w in topic_words
            if w not in _SHOPPING_QUALIFIERS and not _is_amount_token(w)
        }
        if product_words:
            return sum(1 for w in product_words if w in combined) >= 1
    # Function words ('and', 'the', 'for') are too common to carry relevance
    # alone; only fall back to them when the topic has no real content tokens.
    # The required content-word match count scales with topic length: a short
    # topic needs TWO matches (a single-word match lets polysemous nouns
    # through — 'container garden' matched Docker's "A script that builds a
    # container image" on "container" alone). A HEADLINE topic (trending chip,
    # pasted title — not question-shaped) anchors on its proper nouns instead:
    # junk pages match the headline's generic words ('trailer', 'returns'),
    # while real sources name its entities ('Paradise', 'Nani'). Exception: a
    # COMPARISON topic ("compare X, Y, Z ...") is a set of sub-topics, and a
    # source covering any single item is legitimately relevant.
    content_words = topic_words - _FUNCTION_WORDS
    if content_words:
        topic_lower = topic.lower()
        is_comparison = topic_lower.startswith("compare") or re.search(r"\bvs\.?\b|\bversus\b", topic_lower) is not None
        if is_comparison:
            needed = 1
        elif not _QUESTION_START.match(topic.strip()):
            proper = [w for w in _proper_tokens(topic) if w in topic_words]
            if proper:
                return any(w in combined for w in proper)
            count = len(content_words)
            needed = min(count, 2 if count <= 4 else 3)
        else:
            count = len(content_words)
            needed = min(count, 2)
        return sum(1 for w in content_words if w in combined) >= needed
    return sum(1 for w in topic_words if w in combined) >= 1


def _token(word: str) -> str:
    """Normalize a topic token: strip surrounding punctuation, keep inner hyphens."""
    return word.strip(".,;:!?'\"()[]{}$\u20ac\u00a3\u20b9&+=%#@*-_")


def _is_amount_token(word: str) -> bool:
    if word.isdigit():
        return True
    stripped = word.lstrip("$\u20ac\u00a3\u20b9")
    return bool(stripped) and stripped.isdigit()


def content_terms(text: str) -> tuple[str, ...]:
    """Content words of a phrase: lowercased, deduped, function words dropped.

    Owned here, beside the tokenizer and the function-word set, so "what counts
    as a topical word" is defined once for the whole Explore package — query
    relevance, term weighting, and fact scoring all ask this function.

    Possessives are reduced to the name they carry: "India's" and "China's"
    must match pages that say "India" and "China", not only the apostrophe
    form a headline happened to use.
    """
    terms: list[str] = []
    seen: set[str] = set()
    for word in text.lower().split():
        token = re.sub(r"'s$", "", _token(word))
        # Roman-numeral side identifiers (Artemis II/III, Super Bowl LVIII)
        # are two or three letters, but they distinguish the compared subjects.
        # Dropping them made a two-sided query search only one side.
        if (
            len(token) < 3
            and token not in {"ii", "iii", "iv", "vi", "ix", "xi", "xii"}
        ) or token in _FUNCTION_WORDS or token in seen:
            continue
        seen.add(token)
        terms.append(token)
    return tuple(terms)


# Words that describe the ASK (recency, presentation, evaluation) rather than
# the SUBJECT. They cannot anchor a source to the requested topic on their own:
# "latest", "developments" and "industry" appear in an unrelated automotive
# page just as readily as in a semiconductor one.
_GENERIC_SUBJECT_TERMS = frozenset({
    "latest", "recent", "recently", "current", "currently", "new", "news",
    "major", "important", "main", "key", "top", "best", "upcoming",
    "developments", "development", "changes", "change", "updates", "update",
    "announcements", "announcement", "stories", "story", "information",
    "explain", "explained", "explanation", "compare", "comparison", "difference",
    "between",
    "differences", "advantages", "disadvantages", "pros", "cons", "overview",
    "guide", "details", "detail", "facts", "things", "stuff", "industry",
    "company", "companies", "market", "markets", "sector", "government",
    "policy", "policies", "project", "projects", "event", "events",
    "scheduled", "schedule", "future", "last", "past", "next", "over",
    "find", "give", "tell", "know", "about", "work", "works", "working",
    "become", "became", "becomes", "called", "mean", "means", "happen",
    "happened", "happens", "introduced", "caused", "make", "made", "get", "got",
    "determines", "determine", "explains", "uses", "use", "used", "including",
    "their", "they", "them", "its", "this", "that", "these", "those",
    "you", "your", "our", "we", "there",
    # Ordering words are an ask about a subject, not a subject. Without these,
    # "current ranking of semiconductor companies" anchored on "ranking" and
    # admitted a page of boxing rankings.
    "ranking", "rankings", "ranked", "list", "lists", "world", "world's",
    "largest", "biggest", "leading", "global", "today", "yesterday",
    "tonight", "happened", "happens",
})


def subject_anchor_terms(topic: str) -> tuple[str, ...]:
    """The distinctive words that identify what a question is about.

    These are the terms a source's TITLE (or, failing that, its lead) must
    establish before the source can be treated as evidence for the question.
    Recency/presentation words are removed, and named entities are kept in the
    fallback so a question whose only subject word is a name still has an
    anchor. The first anchor is the most specific one for the common query
    shape ("... India's semiconductor manufacturing industry" -> semiconductor).
    """
    core = extract_search_topic(topic) or topic
    terms = content_terms(core)
    entities = set(_proper_tokens(topic))
    anchors = tuple(
        term for term in terms
        if term not in entities
        and term not in _GENERIC_SUBJECT_TERMS
        and not _is_amount_token(term)
    )
    if anchors:
        return anchors
    # No non-entity anchor ("why is Nvidia important"): the named entity is the
    # subject, and a page must name it to be admitted.
    return tuple(term for term in terms if term not in _GENERIC_SUBJECT_TERMS)


def term_in_text(text: str, term: str) -> bool:
    """Whether `text` contains `term`, tolerating simple plural/adjective forms.

    "India's semiconductor industry" must match "Semiconductor industry in
    India"; "Indian policy" must match a page titled "Government of India";
    "solar panels" must match "Solar panel". Only simple suffixes are folded —
    no stemmer, no topic word list.
    """
    if not text or not term:
        return False
    if term in text:
        return True
    # "U.S. debt ceiling" and "United States debt ceiling" name the same
    # country. Without this fold, a correct United States page failed the
    # entity check on a question written with the abbreviation.
    if term in {"u.s", "us", "usa"} and (
        "united states" in text or "u.s." in text or "u.s.a." in text
    ):
        return True
    if len(term) > 4 and term.endswith("s") and term[:-1] in text:
        return True
    if len(term) > 5 and term.endswith("n") and term[-2] == "a" and term[:-1] in text:
        return True
    return False


def matches_requested_subject(title: str, text: str, topic: str) -> bool:
    """Does a reference page actually establish the requested subject?

    A page whose TITLE names a distinctive subject word is admitted ("Fall of
    the Western Roman Empire" for a question about the fall of Rome). A title
    that names only the question's named entity is admitted only when the
    page's own opening sentences carry the first distinctive anchor — this is
    what lets "CRISPR" answer a CRISPR mechanism question while rejecting a
    biography of a CRISPR scientist, and what lets a semiconductor page through
    while rejecting an automotive page whose related-links strip happens to
    mention semiconductors.

    A page with neither the title anchor nor the entity-plus-lead combination
    is not evidence about the requested subject, however many query words its
    navigation, categories or related links contain.
    """
    if not title.strip():
        return False
    anchors = subject_anchor_terms(topic)
    entities = _proper_tokens(topic)
    title_lower = title.lower()
    body = " ".join((text or "").split())
    # The OPENING sentence, not the whole page: a related-links strip at the
    # bottom — or even a second lead sentence listing related topics — must not
    # supply the missing subject word.
    lead = _lead_sentences(body, 1).lower()
    acronyms = {match.lower() for match in re.findall(r"\b[A-Z]{2,5}\b", topic)}
    if any(
        entity in acronyms and _initials_match(title_lower, entity)
        for entity in entities
    ):
        # "Retrieval-augmented generation" is the expansion of RAG; the title
        # itself establishes the acronym.
        return True
    if not anchors:
        return not entities or any(term_in_text(title_lower, entity) for entity in entities)
    # A comparison question is answered by one page per side. A page whose
    # title is the side's own name ("Artemis II") is evidence for that side
    # even when the lead does not repeat the ask's generic word "mission".
    comparison_question = bool(
        re.search(r"\b(compare|versus|vs\.?|difference\s+between)\b", topic, re.IGNORECASE)
    )
    if comparison_question and any(term_in_text(title_lower, entity) for entity in entities):
        return True
    # Anchors that are also named entities are the fallback set; then the title
    # itself must name the entity. "British Raj" does not become a page about
    # the Indian government merely because its lead says "Indian".
    distinctive = [anchor for anchor in anchors if anchor not in entities]
    if not distinctive:
        return any(term_in_text(title_lower, anchor) for anchor in anchors)
    first = distinctive[0]
    # A title naming the requested aspect must also name one of the question's
    # entities, or "Fall of Constantinople" would answer "fall of the Roman
    # Empire" merely because both contain "fall". Comparison questions are the
    # exception: one side's page ("Fine-tuning") legitimately names no other
    # side.
    if term_in_text(title_lower, first) and (
        not entities
        or comparison_question
        or any(term_in_text(title_lower, entity) for entity in entities)
    ):
        return True
    # A mechanism question must name its subject in the TITLE before its lead
    # can admit the page: a biochemist's biography naturally contains "CRISPR
    # gene editing", but it is not an explanation of how editing works.
    mechanism_question = bool(
        re.match(r"^(how\b|explain\s+how\b|what\s+is\s+the\s+mechanism)", topic, re.IGNORECASE)
    )
    title_has_entity = any(term_in_text(title_lower, entity) for entity in entities)
    if (
        term_in_text(lead, first)
        and all(term_in_text(f"{title_lower} {lead}", entity) for entity in entities)
        and (
            not mechanism_question
            or not entities
            or title_has_entity
            # A mechanism page titled with the subject anchor ("United States
            # debt ceiling") is on-subject even when the title uses the full
            # country name rather than the question's abbreviation.
            or term_in_text(title_lower, first)
        )
    ):
        return True
    # An entity-centric historical question ("Treaty of Versailles") can be
    # answered by a title naming exactly its entities even when the question's
    # abstract word ("significance") is not in the lead.
    if (
        len(entities) >= 2
        and all(term_in_text(title_lower, entity) for entity in entities)
        and _title_names_only_entities(title, entities)
    ):
        return True
    return False


def _initials_match(text: str, acronym: str) -> bool:
    """Whether the title's word initials spell the acronym (RAG -> R.A.G.)."""
    words = re.findall(r"[a-z]+", text.lower())
    if len(words) < 2:
        return False
    initials = "".join(word[0] for word in words)
    return acronym in initials


def _title_names_only_entities(title: str, entities: tuple[str, ...]) -> bool:
    """True when a title is the entity name itself, not a larger different one.

    "Treaty of Versailles" is the entity; "Holy Roman Empire" is not the Roman
    Empire, and must not pass an entity-only exception for a question about
    Rome. Extra content words mean the page is about something else.
    """
    words = [
        word for word in re.findall(r"[a-z0-9]+", title.lower())
        if len(word) > 2 and word not in _FUNCTION_WORDS
    ]
    return not [
        word for word in words
        if not any(term_in_text(word, entity) or term_in_text(entity, word) for entity in entities)
    ]


def _lead_sentences(text: str, count: int) -> str:
    """The first `count` sentences of a block of prose."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(parts[:count]).strip()


# High-frequency function words that add no topical signal.
_FUNCTION_WORDS = frozenset({
    "the", "and", "for", "with", "from", "into", "how", "why", "what",
    "are", "was", "were", "but", "you", "your", "this", "that", "its",
    "not", "all", "can", "has", "have", "who", "when", "where", "which",
    "should", "would", "could", "does", "did", "than", "them", "they",
})


# Words that never count as proper-noun anchors even when capitalized
# ("The Paradise" — only 'Paradise' carries the entity).
_PROPER_STOP = _FUNCTION_WORDS | {
    "i", "no", "not", "yes", "new", "amid", "after", "before",
    # Imperative verbs and question scaffolding can be capitalized at the
    # start of a LATER sentence ("... databases. Explain their data models").
    # Treating those as named entities made every relevant page fail the
    # direct-relevance gate for lack of the word "explain".
    "compare", "contrast", "explain", "describe", "tell", "give", "find",
    "recommend", "suggest", "discuss", "show", "distinguish", "identify",
    "list", "include", "ensure", "verify", "reject", "treat", "use",
    # Calendar words are dates, not named institutions. "8 December 2026"
    # made "December" a required entity, so every eclipse page without that
    # word failed the direct-relevance gate.
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept",
    "oct", "nov", "dec",
}

# Capitalized common nouns that lead a headline ("Economy of the Roman
# Empire", "History of the Paris Agreement"). They are the headline's subject,
# not a named entity; treating them as entities made every page mentioning
# Rome/Roman pass a query about Rome's economy.
_LEADING_COMMON = frozenset({
    "economy", "history", "causes", "cause", "effect", "effects", "impact",
    "benefits", "advantages", "limitations", "risks", "overview", "definition",
    "meaning", "future", "best", "guide", "explained", "comparison",
    # Imperative verbs open a question but name no subject; "Compare" was
    # being counted as one side of a comparison.
    "compare", "contrast", "explain", "describe", "tell", "give", "find",
    "recommend", "suggest", "discuss", "show",
})


def _proper_tokens(topic: str) -> tuple[str, ...]:
    """Capitalized words of a topic, lowercased, order kept.

    'Trump signs Russia sanctions bill…' -> ('trump', 'russia', 'india', 'china')
    — the capitalized entities define a headline; junk pages match the
    sentence's generic words instead. The LEADING capitalized word is included
    (it is usually the story's main entity — 'Trump …' IS about Trump);
    sentence-initial stopwords ('What', 'Tell', 'Is') are still excluded via
    _PROPER_STOP, and a leading lowercase word is never an entity.
    """
    words = topic.strip().split()
    tokens: list[str] = []
    seen: set[str] = set()
    for index, word in enumerate(words):
        stripped = _token(word)
        # Possessives carry the name without the clutter: "Odela's" -> "odela".
        stripped = re.sub(r"'s$", "", stripped, flags=re.IGNORECASE)
        if not stripped or not stripped[0].isupper():
            continue
        lower = stripped.lower()
        if lower in _PROPER_STOP or lower in _LEADING_COMMON:
            continue
        if index == 0 and lower in _PROPER_STOP:
            continue
        if len(lower) <= 2 or lower in seen:
            continue
        seen.add(lower)
        tokens.append(lower)
    return tuple(tokens)


def _headline_core(topic: str) -> str | None:
    """Search core for a long headline: its proper-noun spine.

    Search engines drown a 13-word headline (results for the full string were
    dictionary pages for the word 'no'); the capitalized names carry the
    story. Returns None when the headline is short or has no proper nouns.
    This remains the entity-only fallback; event headlines use
    ``_event_search_core`` so the action is not discarded.
    """
    if len(topic.strip().split()) <= 6:
        return None
    spine = " ".join(_proper_tokens(topic))
    return spine or None


def _event_search_core(topic: str) -> str:
    """Ordered entity + event words of a headline, for a compact search.

    Keeps the original word order and drops scaffolding/punctuation, so the
    search still reads as the user's story: ``Bangladesh, Pakistan agree to
    trade essential goods`` -> ``bangladesh pakistan agree trade essential
    goods``. Returns "" for a query with no event cue.
    """
    terms = query_event_terms(topic)
    if not terms:
        return ""
    entities = set(_proper_tokens(topic))
    event = set(terms)
    keep = [
        _token(word).lower()
        for word in topic.split()
        if _token(word).lower() in entities or _token(word).lower() in event
    ]
    # Dedupe while preserving order.
    seen: set[str] = set()
    ordered: list[str] = []
    for word in keep:
        if word and word not in seen:
            seen.add(word)
            ordered.append(word)
    return " ".join(ordered)


# ────────────────────────────────────────────────────────────
# Follow-up reference resolution
# ────────────────────────────────────────────────────────────

_VAGUE_FOLLOWUP_PATTERNS: list[tuple[str, str]] = [
    (r"^tell me more (about|on)\s+(that|this|it)\s*$", "more_details"),
    (r"^(give me )?(more|additional|further)\s+(detail|info|information|explanation)\s*(about|on|for)?\s*(that|this|it)?\s*$", "more_details"),
    (r"^(go )?(deeper|further|into detail|in detail)\s*(on|about|into)?\s*(that|this|it)?\s*$", "deeper"),
    (r"^(what about|how about|and|also)\s+(that|this|it)\s*$", "more_details"),
    (r"^(can you )?(explain|elaborate|expand)\s*(on|about)?\s*(that|this|it)?\s*$", "more_details"),
    (r"^(i want|give me|show me)\s+(more|examples|options|alternatives)\s*(about|on|for|of)?\s*(that|this|it)?\s*$", "more_details"),
    (r"^(continue|keep going|go on)\s*$", "more_details"),
    (r"^(what )?(else|else can|else do|else is)\s*$", "more_details"),
    (r"^(tell me )?(about|more about|something about)\s+(that|this|it)\s*$", "more_details"),
    (r"^(compare|versus|vs|compared to)\s+(that|this|it)\s*$", "comparison"),
    (r"^(why|how|when|where)\s+(does|do|did|is|are|was|were|can|could|should)\s+(that|this|it)\s*$", "deeper"),
    (r"^(and )?(the )?(other|next|alternative|second)\s+(one|option|thing)?\s*$", "other_options"),
    (r"^(any|what)\s+(other|more|additional)\s+(questions?|topics?|ideas?)\s*$", "more_details"),
]

_VAGUE_KEYWORDS = (
    "tell me more", "more detail", "more info", "go deeper",
    "elaborate", "expand", "continue", "keep going",
    "what else", "and that", "about that", "about it",
    "about this", "the other one", "the next one",
    "give me more", "show me more",
)


def resolve_followup_topic(topic: str, last_topic: str | None = None) -> str:
    """Resolve a vague follow-up query to a concrete topic.

    If the user says 'tell me more about that' and the last topic was
    'photosynthesis', this returns 'photosynthesis deeper details'.

    If no prior topic exists, returns the original topic unchanged.
    """
    if not last_topic:
        return topic

    lower = topic.strip().lower()

    # Check regex patterns
    for pattern, intent in _VAGUE_FOLLOWUP_PATTERNS:
        if re.match(pattern, lower, re.IGNORECASE):
            return _build_resolved_topic(last_topic, intent)

    # Check keyword containment (less strict match)
    for keyword in _VAGUE_KEYWORDS:
        if keyword in lower:
            # Make sure it's mostly a vague reference, not a real topic
            # e.g. "tell me more about quantum computing" is NOT vague
            remaining = lower.replace(keyword, "").strip()
            # If what's left is just 'about that/it/this' or empty → vague
            remaining_clean = re.sub(r"^(about|on|for|of|to)?\s*(that|this|it)?\s*$", "", remaining).strip()
            if not remaining_clean or remaining_clean in ("that", "this", "it"):
                return _build_resolved_topic(last_topic, "more_details")

    return topic


def _build_resolved_topic(last_topic: str, intent: str) -> str:
    """Build a concrete search topic from the last topic and an intent."""
    clean = extract_search_topic(last_topic)
    suffixes = {
        "more_details": "detailed explanation examples",
        "deeper": "in depth advanced detailed",
        "comparison": "compared to alternatives pros cons",
        "other_options": "alternatives other options similar",
    }
    suffix = suffixes.get(intent, "detailed explanation")
    return f"{clean} {suffix}"
