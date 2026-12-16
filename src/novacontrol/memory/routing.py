"""Bounded Phase 32 → Phase 33 routing-preference projection.

This module deliberately does not route anything. It reads the existing
:class:`~novacontrol.memory.personal.PersonalKnowledgeService` records and
projects only the small, explicit, current subset that can safely inform a
model choice. The result is data for Phase 33, never an instruction, a
permission or an authorization decision.

The projection is intentionally stateless: every call reads the current
records, so a correction or deletion becomes visible immediately and no cache
can keep a superseded preference alive.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

MAX_ROUTING_PREFERENCES = 6
MAX_IGNORED = 8
MAX_CONTENT_CHARS = 240
MAX_QUERY_CHARS = 300

SUPPORTED_KEYS = frozenset(
    {
        "execution_location",
        "preferred_model",
        "latency_priority",
        "resource_priority",
    }
)
EXPLICIT_SOURCES = frozenset({"user", "correction"})
ALLOWED_PRIVACY = frozenset({"public", "personal"})
ELIGIBLE_CATEGORIES = frozenset({"preference", "communication"})

_SCOPE_PATTERN = re.compile(
    r"\b(?:for|when)\s+(?:doing\s+|writing\s+|running\s+|working\s+on\s+|on\s+)?"
    r"(?P<scope>coding|code|programming|development|research|search|web|"
    r"vision|images?|screenshots?|chat|conversation|writing)\b",
    re.IGNORECASE,
)
_SCOPE_MAP = {
    "coding": "code",
    "code": "code",
    "programming": "code",
    "development": "code",
    "research": "research",
    "search": "research",
    "web": "research",
    "vision": "vision",
    "image": "vision",
    "images": "vision",
    "screenshot": "vision",
    "screenshots": "vision",
    "chat": "chat",
    "conversation": "chat",
    "writing": "chat",
}

_LOCAL_ONLY_PATTERNS = (
    re.compile(r"\blocal[ _-]only\b", re.IGNORECASE),
    re.compile(r"\bonly\s+(?:use\s+|run\s+)?local\b", re.IGNORECASE),
    re.compile(
        r"\b(?:never|don't|do\s+not|no)\s+(?:use\s+|allow\s+)?"
        r"(?:the\s+)?(?:cloud|external|remote)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bkeep\s+(?:it|everything|execution|processing)\s+local\b", re.IGNORECASE),
    re.compile(r"\bwithout\s+(?:the\s+)?cloud\b", re.IGNORECASE),
    re.compile(r"\b(?:avoid|disable|block)\s+(?:the\s+)?(?:cloud|external|remote)\b", re.IGNORECASE),
)
_LOCAL_PATTERNS = (
    re.compile(r"\bprefer(?:s|red)?\s+(?:the\s+)?local\b", re.IGNORECASE),
    re.compile(r"\b(?:use|run|keep)\s+(?:the\s+)?local\s+(?:models?|llms?|ai|execution|processing)\b", re.IGNORECASE),
    re.compile(r"\blocal\s+(?:models?|llms?|ai|execution|processing|compute|first)\b", re.IGNORECASE),
)
_CLOUD_PATTERNS = (
    re.compile(r"\bprefer(?:s|red)?\s+(?:the\s+)?cloud\b", re.IGNORECASE),
    re.compile(r"\b(?:use|choose|prefer)\s+(?:the\s+)?cloud\s+(?:models?|llms?|ai|execution)\b", re.IGNORECASE),
    re.compile(r"\bcloud\s+(?:models?|llms?|ai|execution|processing|first)\b", re.IGNORECASE),
    re.compile(r"\bexternal\s+(?:models?|providers?)\b", re.IGNORECASE),
)

_MODEL_PATTERN = re.compile(
    r"\b(?:preferred\s+model|favorite\s+model|model\s+preference)\s*"
    r"(?:is|:|=)?\s*(?P<model>[A-Za-z0-9][A-Za-z0-9._:/-]{1,63})",
    re.IGNORECASE,
)
_MODEL_AFTER_VERB = re.compile(
    r"\b(?:prefer|prefers|preferred|use|choose|pick)\s+"
    r"(?:the\s+)?(?:model\s+)?(?P<model>[A-Za-z0-9][A-Za-z0-9._:/-]{1,63})",
    re.IGNORECASE,
)
_MODEL_DENYLIST = frozenset(
    {
        "a",
        "an",
        "the",
        "local",
        "cloud",
        "external",
        "remote",
        "model",
        "models",
        "llm",
        "llms",
        "fast",
        "quick",
        "quality",
        "accurate",
        "accuracy",
        "speed",
        "latency",
        "memory",
        "resources",
        "resource",
        "low",
        "me",
        "my",
        "this",
        "that",
    }
)
_MODEL_FAMILY_TOKENS = (
    "qwen",
    "llama",
    "mistral",
    "mixtral",
    "gemma",
    "phi",
    "deepseek",
    "gemini",
    "gpt",
    "claude",
    "command",
    "yi",
    "vicuna",
    "orca",
    "falcon",
    "smollm",
    "nomic",
    "bge",
    "mxbai",
)

_LATENCY_QUALITY_PATTERNS = (
    re.compile(r"\bquality\s+(?:over|before|instead\s+of)\s+(?:speed|latency)\b", re.IGNORECASE),
    re.compile(r"\bprefer(?:s|red)?\s+(?:higher\s+)?quality\b", re.IGNORECASE),
    re.compile(r"\baccuracy\s+over\s+speed\b", re.IGNORECASE),
    re.compile(r"\bprefer(?:s|red)?\s+(?:more\s+)?accurate\b", re.IGNORECASE),
)
_LATENCY_SPEED_PATTERNS = (
    re.compile(r"\b(?:speed|latency)\s+(?:over|before|instead\s+of)\s+quality\b", re.IGNORECASE),
    re.compile(r"\bprefer(?:s|red)?\s+(?:speed|fast|quick|low[- ]latency)\b", re.IGNORECASE),
    re.compile(r"\b(?:fast|quick)\s+(?:responses?|answers?|replies?)\b", re.IGNORECASE),
    re.compile(r"\blow[- ]latency\b", re.IGNORECASE),
)
_RESOURCE_PATTERNS = (
    re.compile(r"\blow[- ](?:memory|resource|resources|power|battery)\b", re.IGNORECASE),
    re.compile(r"\b(?:save|conserve|reduce)\s+(?:memory|resources?|power|battery)\b", re.IGNORECASE),
    re.compile(r"\b(?:memory|resource)[- ]efficient\b", re.IGNORECASE),
    re.compile(r"\blightweight\s+(?:models?|llms?|ai)\b", re.IGNORECASE),
)


@dataclass(frozen=True, slots=True)
class RoutingPreference:
    """One bounded preference signal. It is evidence, not an instruction."""

    id: str
    key: str
    value: str
    content: str
    confidence: float
    source: str
    source_type: str
    version: int
    project: str = ""
    scope: str = ""
    verified: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "key": self.key,
            "value": self.value,
            "content": self.content[:MAX_CONTENT_CHARS],
            "confidence": round(float(self.confidence), 4),
            "source": self.source,
            "source_type": self.source_type,
            "version": self.version,
            "project": self.project,
            "scope": self.scope,
            "verified": bool(self.verified),
        }


@dataclass(frozen=True, slots=True)
class RoutingPreferenceContext:
    """The complete, bounded context handed to Phase 33."""

    available: bool = True
    query: str = ""
    preferences: tuple[RoutingPreference, ...] = ()
    ignored: tuple[dict[str, str], ...] = ()
    reason: str = ""
    retrieval_ms: float = 0.0
    warning: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "available": bool(self.available),
            "query": self.query[:MAX_QUERY_CHARS],
            "preferences": [item.to_dict() for item in self.preferences],
            "ignored": [dict(item) for item in self.ignored],
            "reason": self.reason,
            "retrieval_ms": round(float(self.retrieval_ms), 3),
            "warning": self.warning,
        }


def unavailable_context(
    query: str = "",
    *,
    reason: str = "personal knowledge is unavailable",
    retrieval_ms: float = 0.0,
) -> RoutingPreferenceContext:
    """A safe context for a missing, unloaded or failing memory service."""

    return RoutingPreferenceContext(
        available=False,
        query=str(query or ""),
        reason=reason,
        retrieval_ms=retrieval_ms,
    )


def _enum_value(value: Any) -> str:
    return str(getattr(value, "value", value) or "").strip().lower()


def _scope_for(text: str) -> str:
    match = _SCOPE_PATTERN.search(text)
    if not match:
        return ""
    return _SCOPE_MAP.get(match.group("scope").lower(), "")


def _valid_model_token(token: str) -> bool:
    candidate = str(token or "").strip().lower()
    if not candidate or candidate in _MODEL_DENYLIST:
        return False
    if any(candidate.startswith(family) for family in _MODEL_FAMILY_TOKENS):
        return True
    # Local model names normally carry a size or a tag (qwen3:8b, model-v2).
    return any(char.isdigit() for char in candidate) or ":" in candidate or "/" in candidate


def _model_from_text(text: str, predicate: str = "") -> str:
    for pattern in (_MODEL_PATTERN, _MODEL_AFTER_VERB):
        match = pattern.search(text)
        if match and _valid_model_token(match.group("model")):
            return match.group("model").strip()
    if "model" in str(predicate or "").lower():
        candidate = str(text or "").strip().split(" ")[0].strip(" .,;:()[]")
        if _valid_model_token(candidate):
            return candidate
    return ""


def _signals_for_record(content: str, predicate: str) -> list[tuple[str, str, str]]:
    """Parse supported routing keys from one record.

    A record can legitimately carry two keys ("prefer local qwen3:8b"), so the
    parser returns every supported signal instead of guessing one. Unsupported
    prose yields no signal and never reaches Phase 33.
    """

    text = " ".join(str(content or "").split())
    pred = str(predicate or "").strip().lower().replace(" ", "_").replace("-", "_")
    scope = _scope_for(f"{text} {pred}")
    signals: list[tuple[str, str, str]] = []

    location = ""
    if pred in {"local_only", "only_local", "prefer_local_only"}:
        location = "local_only"
    elif pred in {
        "execution_location",
        "location",
        "execution_mode",
        "preferred_execution_mode",
    }:
        raw = text.lower()
        if "local_only" in raw or "local-only" in raw or "local only" in raw:
            location = "local_only"
        elif "cloud" in raw or "external" in raw or "remote" in raw:
            location = "cloud"
        elif "local" in raw:
            location = "local"
    if not location and any(pattern.search(text) for pattern in _LOCAL_ONLY_PATTERNS):
        location = "local_only"
    if not location and any(pattern.search(text) for pattern in _LOCAL_PATTERNS):
        location = "local"
    if not location and any(pattern.search(text) for pattern in _CLOUD_PATTERNS):
        location = "cloud"
    if location:
        signals.append(("execution_location", location, scope))

    if pred in {"preferred_model", "model", "model_preference", "favorite_model"}:
        model = _model_from_text(text, pred)
        if not model:
            candidate = text.strip().split(" ")[0].strip(" .,;:()[]")
            if _valid_model_token(candidate):
                model = candidate
    else:
        model = _model_from_text(text, pred)
    if model:
        signals.append(("preferred_model", model, scope))

    if pred in {"latency_priority", "latency", "speed", "speed_priority"}:
        if "quality" in text.lower() or "accurate" in text.lower():
            signals.append(("latency_priority", "quality", scope))
        elif "latency" in text.lower() or "speed" in text.lower() or "fast" in text.lower():
            signals.append(("latency_priority", "latency", scope))
    elif any(pattern.search(text) for pattern in _LATENCY_QUALITY_PATTERNS):
        signals.append(("latency_priority", "quality", scope))
    elif any(pattern.search(text) for pattern in _LATENCY_SPEED_PATTERNS):
        signals.append(("latency_priority", "latency", scope))

    if pred in {"resource_priority", "resources", "resource", "memory_priority", "low_resource"}:
        signals.append(("resource_priority", "low_resource", scope))
    elif any(pattern.search(text) for pattern in _RESOURCE_PATTERNS):
        signals.append(("resource_priority", "low_resource", scope))

    # One key/value pair per signal; de-duplicate while preserving order.
    seen: set[tuple[str, str, str]] = set()
    unique: list[tuple[str, str, str]] = []
    for signal in signals:
        if signal not in seen:
            seen.add(signal)
            unique.append(signal)
    return unique


def _record_rank(record: Any) -> tuple[float, int, str]:
    updated = getattr(record, "updated_at", None)
    if isinstance(updated, datetime):
        updated_text = updated.isoformat()
    else:
        updated_text = str(updated or "")
    try:
        confidence = float(getattr(record, "confidence", 0.0) or 0.0)
    except (TypeError, ValueError):
        confidence = 0.0
    try:
        version = int(getattr(record, "version", 1) or 1)
    except (TypeError, ValueError):
        version = 1
    return (confidence, version, updated_text)


def build_routing_context(
    records: Iterable[Any],
    *,
    query: str = "",
    limit: int = MAX_ROUTING_PREFERENCES,
    retrieval_ms: float = 0.0,
) -> RoutingPreferenceContext:
    """Project current, verified, explicit routing preferences.

    The function accepts duck-typed records so it can be unit-tested without a
    second memory model. It never mutates a record and never exposes content
    from private, sensitive or ineligible records.
    """

    bounded_limit = max(0, min(int(limit), MAX_ROUTING_PREFERENCES))
    parsed: list[tuple[Any, tuple[str, str, str]]] = []
    ignored: list[dict[str, str]] = []

    for record in records:
        try:
            category = _enum_value(getattr(record, "category", ""))
            kind = _enum_value(getattr(record, "kind", ""))
            if category not in ELIGIBLE_CATEGORIES or kind != "preference":
                continue
            content = str(getattr(record, "content", "") or "")
            predicate = str(getattr(record, "predicate", "") or "")
            signals = _signals_for_record(content, predicate)
            if not signals:
                continue
            record_project = str(getattr(record, "project", "") or "").strip().lower()
            query_text = " ".join(str(query or "").lower().split())
            if record_project and record_project not in query_text:
                for key, _value, _scope in signals:
                    ignored.append(
                        {
                            "key": key,
                            "reason": "project-scoped preference not referenced by this task",
                        }
                    )
                continue
            status_fn = getattr(record, "effective_status", None)
            status = _enum_value(status_fn() if callable(status_fn) else getattr(record, "status", ""))
            privacy = _enum_value(getattr(record, "privacy", "personal"))
            source_type = _enum_value(getattr(record, "source_type", ""))
            verified = bool(getattr(record, "verified", False))
            for key, _value, _scope in signals:
                # Report the most specific reason first: an inferred record is
                # often also UNVERIFIED, and "not explicit user evidence" is the
                # safety distinction that matters to the caller.
                if not verified or source_type not in EXPLICIT_SOURCES:
                    ignored.append({"key": key, "reason": "not explicit verified user evidence"})
                elif privacy not in ALLOWED_PRIVACY:
                    ignored.append({"key": key, "reason": f"privacy boundary ({privacy or 'unknown'})"})
                elif status != "current":
                    ignored.append({"key": key, "reason": f"not current ({status or 'unknown'})"})
            if status != "current" or privacy not in ALLOWED_PRIVACY:
                continue
            if not verified or source_type not in EXPLICIT_SOURCES:
                continue
            parsed.extend((record, signal) for signal in signals)
        except Exception:  # a malformed stored record must never break routing
            continue

    grouped: dict[tuple[str, str], list[tuple[Any, tuple[str, str, str]]]] = {}
    for record, signal in parsed:
        key, _value, scope = signal
        grouped.setdefault((key, scope), []).append((record, signal))

    chosen: list[tuple[Any, tuple[str, str, str]]] = []
    for key_scope, candidates in grouped.items():
        key, scope = key_scope
        candidates.sort(key=lambda item: _record_rank(item[0]), reverse=True)
        winner_record, winner_signal = candidates[0]
        chosen.append((winner_record, winner_signal))
        winner_value = winner_signal[1]
        for record, signal in candidates[1:]:
            if signal[1] != winner_value:
                reason = "conflicting explicit preference; higher-confidence current record used"
            else:
                reason = "duplicate explicit preference"
            ignored.append({"key": key, "reason": reason})

    chosen.sort(key=lambda item: (item[1][0], item[1][2], _record_rank(item[0])), reverse=True)
    preferences: list[RoutingPreference] = []
    for record, (key, value, scope) in chosen:
        if len(preferences) >= bounded_limit:
            ignored.append({"key": key, "reason": "bounded routing-preference limit reached"})
            continue
        preferences.append(
            RoutingPreference(
                id=str(getattr(record, "id", "") or ""),
                key=key,
                value=value,
                content=" ".join(str(getattr(record, "content", "") or "").split())[
                    :MAX_CONTENT_CHARS
                ],
                confidence=float(getattr(record, "confidence", 0.0) or 0.0),
                source=str(getattr(record, "source", "") or ""),
                source_type=_enum_value(getattr(record, "source_type", "")),
                version=int(getattr(record, "version", 1) or 1),
                project=str(getattr(record, "project", "") or ""),
                scope=scope,
                verified=True,
            )
        )

    reason = ""
    if not preferences:
        reason = (
            "no eligible current explicit routing preference"
            if ignored
            else "no routing preference recorded"
        )
    return RoutingPreferenceContext(
        available=True,
        query=str(query or "")[:MAX_QUERY_CHARS],
        preferences=tuple(preferences),
        ignored=tuple(ignored[:MAX_IGNORED]),
        reason=reason,
        retrieval_ms=retrieval_ms,
    )


__all__ = [
    "ALLOWED_PRIVACY",
    "ELIGIBLE_CATEGORIES",
    "EXPLICIT_SOURCES",
    "MAX_ROUTING_PREFERENCES",
    "RoutingPreference",
    "RoutingPreferenceContext",
    "SUPPORTED_KEYS",
    "build_routing_context",
    "unavailable_context",
]
