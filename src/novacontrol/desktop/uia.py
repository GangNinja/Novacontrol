"""UI Automation input, the only keyboard-free way into a desktop control.

The DF-6 investigation established that no synthetic-keyboard path inside the
user's interactive session can guarantee containment: an event that has been
dispatched cannot be recalled, and ``SendInput`` targets whatever holds the
foreground *at that event*. UI Automation is different in kind. A pattern such
as ``ValuePattern.SetValue`` is a message to one automation element; no
keyboard event is generated at all, so there is nothing that can land in
another window. Containment here is structural, not verified after the fact.

The honest limit is coverage: custom-drawn surfaces, games, canvas applications
and some Electron views expose no writable pattern. Those must be reported as
``unsupported_capability`` — never silently handed to keyboard injection, which
is how DF-6-L1 happened.

The adapter is deliberately transport-agnostic:

* :class:`UiaBackend` is the seam. The COM backend below talks to the UI
  Automation typelib Windows ships; tests inject a simulated backend and drive
  the same decision logic without touching a desktop.
* The adapter refuses ambiguous, stale, foreign-owned, disabled or
  pattern-less elements *before* interacting, and re-resolves the element
  immediately before the operation so a rebuild of the control is caught.
"""

from __future__ import annotations

import asyncio
import ctypes
import importlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol, cast

from .uia_control_types import control_type_id, control_type_key, control_type_name

__all__ = [
    "ComtypesUiaBackend",
    "UiaAdapter",
    "UiaBackend",
    "UiaCandidate",
    "UiaDiscovery",
    "UiaDiscoveryOutcome",
    "UiaDiscoveryRequest",
    "UiaElement",
    "UiaOperation",
    "UiaRefusal",
    "UiaResult",
    "UiaTarget",
    "rank_candidates",
]


class UiaOperation(StrEnum):
    """The element-scoped operations this build supports."""

    SET_VALUE = "set_value"
    INVOKE = "invoke"
    SELECT = "select"
    TOGGLE = "toggle"


class UiaRefusal(StrEnum):
    """Why a UIA interaction was refused (never why it was silently replaced)."""

    BACKEND_UNAVAILABLE = "backend_unavailable"
    UNSUPPORTED_CAPABILITY = "unsupported_capability"
    STALE_ELEMENT = "stale_element"
    AMBIGUOUS_ELEMENT = "ambiguous_element"
    OWNERSHIP_MISMATCH = "element_ownership_mismatch"
    ELEMENT_UNAVAILABLE = "element_unavailable"
    VERIFICATION_FAILED = "verification_failed"
    TIMED_OUT = "timed_out"


#: How long one element-scoped UIA call may block before the caller is told the
#: provider is unresponsive. Measured calls on this host complete in well under a
#: second; the bound exists so a hung target application yields a refusal instead
#: of a frozen request (see ``UiaAdapter._operate``).
UIA_CALL_TIMEOUT_SECONDS = 10.0


#: Which control pattern each operation needs. The name is the documented
#: pattern, so an unsupported control is reported by name rather than guessed at.
_PATTERN_FOR: dict[UiaOperation, str] = {
    UiaOperation.SET_VALUE: "ValuePattern",
    UiaOperation.INVOKE: "InvokePattern",
    UiaOperation.SELECT: "SelectionItemPattern",
    UiaOperation.TOGGLE: "TogglePattern",
}


@dataclass(frozen=True, slots=True)
class UiaTarget:
    """The objective-bound element a UIA operation is addressed to.

    ``window_handle`` and ``window_pid`` are the D12 identity of the owning
    window; ``name``/``automation_id``/``control_type`` locate the control
    inside it. A target with no control selector is not a target — the adapter
    refuses rather than picking the first element that looks plausible.
    """

    window_handle: int
    window_pid: int
    name: str = ""
    automation_id: str = ""
    control_type: str = ""

    @property
    def has_selector(self) -> bool:
        return bool(self.name or self.automation_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_handle": self.window_handle,
            "window_pid": self.window_pid,
            "name": self.name,
            "automation_id": self.automation_id,
            "control_type": self.control_type,
        }


@dataclass(frozen=True, slots=True)
class UiaElement:
    """One resolved automation element, with the evidence needed to re-check it."""

    runtime_id: tuple[int, ...]
    name: str
    automation_id: str
    control_type: str
    pid: int
    window_handle: int
    patterns: frozenset[str]
    enabled: bool = True
    offscreen: bool = False
    #: The raw numeric ``UIA_ControlTypePropertyId`` this element reported, kept
    #: because Windows speaks numbers (an Edit is ``50004``) while people and
    #: requests speak names. ``control_type`` above is always the canonical name.
    control_type_id: int = 0
    #: ``CurrentClassName`` / ``CurrentFrameworkId``, read from the tree so a
    #: description that names a framework or control class can be checked
    #: against evidence instead of guessed. Empty when the backend cannot read
    #: them (a simulated backend, or a provider that raises).
    class_name: str = ""
    framework_id: str = ""
    #: Ancestor names, nearest first, ending with the top-level window. This is
    #: the context a description says out loud ("inside the Export dialog"), so
    #: it is read from the tree rather than inferred from the control's name.
    ancestors: tuple[str, ...] = ()
    #: The top-level window this element lives in. ``window_handle`` is the
    #: ELEMENT's own handle, which for a child control is its own child HWND
    #: (measured live: a WinForms TextBox reported 393522 while the window was
    #: 917746), so only this field can prove which window an element belongs to.
    #: A backend that models whole windows leaves it at 0, and then
    #: ``window_handle`` is the window identity.
    top_level_handle: int = 0

    def __post_init__(self) -> None:
        # One normalization for every backend: the stored type is always the
        # canonical name, whether the caller passed ``50004`` (COM), ``"Edit"``
        # or ``"check_box"`` (a simulation or a request). An identifier outside
        # the table becomes ``Unknown(<id>)`` with no matching key, so it can
        # never pass a control-type filter by looking plausible.
        raw = self.control_type
        object.__setattr__(self, "control_type", control_type_name(raw))
        if not self.control_type_id:
            object.__setattr__(self, "control_type_id", control_type_id(raw))

    def to_dict(self) -> dict[str, Any]:
        return {
            "runtime_id": list(self.runtime_id),
            "name": self.name,
            "automation_id": self.automation_id,
            "control_type": self.control_type,
            "control_type_id": self.control_type_id,
            "pid": self.pid,
            "window_handle": self.window_handle,
            "top_level_handle": self.top_level_handle,
            "patterns": sorted(self.patterns),
            "enabled": self.enabled,
            "offscreen": self.offscreen,
            "class_name": self.class_name,
            "framework_id": self.framework_id,
            "ancestors": list(self.ancestors),
        }


@dataclass(frozen=True, slots=True)
class UiaResult:
    """Outcome of one UIA interaction, with its containment evidence."""

    ok: bool
    operation: UiaOperation
    refusal: UiaRefusal | None = None
    detail: str = ""
    target: dict[str, Any] | None = None
    element: dict[str, Any] | None = None
    value: str | None = None
    containment: str = "uia"
    keyboard_events: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "operation": self.operation.value,
            "refusal": self.refusal.value if self.refusal is not None else "",
            "detail": self.detail,
            "target": self.target,
            "element": self.element,
            "value": self.value,
            "containment": self.containment,
            "keyboard_events": self.keyboard_events,
        }


class UiaDiscoveryOutcome(StrEnum):
    """The only answers a discovery request may produce.

    Discovery never returns a bare "found": an ambiguous, stale, foreign,
    disabled or pattern-less target has its own outcome, so a caller cannot
    mistake a failed search for an actionable element.
    """

    UNIQUE_MATCH = "unique_match"
    NO_MATCH = "no_match"
    AMBIGUOUS = "ambiguous"
    UNAVAILABLE = "unavailable"
    STALE = "stale"
    UNSUPPORTED = "unsupported"
    REFUSED = "refused"


@dataclass(frozen=True, slots=True)
class UiaDiscoveryRequest:
    """What to find, inside ONE authorized window.

    This is a typed request, not a parser. Turning *"the checkbox named Include
    subfolders inside the Export dialog"* into these fields is the caller's
    job (see ``docs/DF6_UIA_ELEMENT_DISCOVERY_REPORT.md``); this module never
    guesses which words are a control name and which are context.
    """

    window_handle: int
    window_pid: int
    name: str = ""
    automation_id: str = ""
    control_type: str = ""
    context: tuple[str, ...] = ()
    operation: UiaOperation | None = None
    exact_name: bool = True
    require_enabled: bool = True

    @property
    def has_selector(self) -> bool:
        return bool(self.name or self.automation_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_handle": self.window_handle,
            "window_pid": self.window_pid,
            "name": self.name,
            "automation_id": self.automation_id,
            "control_type": self.control_type,
            "context": list(self.context),
            "operation": self.operation.value if self.operation is not None else "",
            "exact_name": self.exact_name,
            "require_enabled": self.require_enabled,
        }

    @classmethod
    def from_parameters(cls, parameters: Mapping[str, Any]) -> UiaDiscoveryRequest:
        """Read a request from action parameters (the controller's door)."""

        def _int(value: object) -> int:
            try:
                return int(str(value).strip())
            except (TypeError, ValueError):
                return 0

        operation = str(parameters.get("operation") or "").strip().lower()
        try:
            parsed_operation: UiaOperation | None = (
                UiaOperation(operation) if operation else None
            )
        except ValueError:
            parsed_operation = None
        raw_context = parameters.get("context") or ()
        if isinstance(raw_context, str):
            context = tuple(part.strip() for part in raw_context.split(",") if part.strip())
        else:
            context = tuple(
                str(part).strip() for part in raw_context if str(part).strip()
            )
        return cls(
            window_handle=_int(parameters.get("window_handle")),
            window_pid=_int(parameters.get("window_pid")),
            name=str(parameters.get("name") or ""),
            automation_id=str(parameters.get("automation_id") or ""),
            control_type=str(parameters.get("control_type") or ""),
            context=context,
            operation=parsed_operation,
            exact_name=bool(parameters.get("exact_name", True)),
            require_enabled=bool(parameters.get("require_enabled", True)),
        )


@dataclass(frozen=True, slots=True)
class UiaCandidate:
    """One control that survived the request's filters, with its evidence."""

    element: UiaElement
    score: int
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "element": self.element.to_dict(),
            "score": self.score,
            "reasons": list(self.reasons),
        }


def _rejected(reason: str, element: UiaElement) -> dict[str, Any]:
    """Why a control was excluded — kept so a refusal can be audited."""
    return {
        "reason": reason,
        "runtime_id": list(element.runtime_id),
        "name": element.name,
        "automation_id": element.automation_id,
        "control_type": element.control_type,
        "pid": element.pid,
        "window_handle": element.window_handle,
        "top_level_handle": element.top_level_handle,
    }


def rank_candidates(
    request: UiaDiscoveryRequest, elements: Sequence[UiaElement]
) -> tuple[tuple[UiaCandidate, ...], tuple[dict[str, Any], ...]]:
    """Filter, score and order every control in the inspected tree.

    Scoring is additive and explainable; each contribution is recorded in
    ``reasons`` so a caller can see *why* one control outranked another. A
    score never authorizes an action by itself — a tie is ``AMBIGUOUS``.
    """
    survivors: list[UiaCandidate] = []
    rejected: list[dict[str, Any]] = []
    pattern = _PATTERN_FOR[request.operation] if request.operation is not None else ""
    for element in elements:
        owning = element.top_level_handle or element.window_handle
        if element.pid != request.window_pid or owning != request.window_handle:
            rejected.append(_rejected("foreign_window", element))
            continue
        if request.control_type:
            # Compared by normalized key, so ``CheckBox``, ``check box`` and a
            # live ``50002`` are the same type. An unknown type has no key and
            # therefore matches nothing, including another unknown.
            wanted_type = control_type_key(request.control_type)
            actual_type = control_type_key(element.control_type)
            if not wanted_type or not actual_type or actual_type != wanted_type:
                rejected.append(_rejected("control_type", element))
                continue
        if request.automation_id and element.automation_id != request.automation_id:
            rejected.append(_rejected("automation_id", element))
            continue
        if request.name:
            matched = element.name == request.name or (
                element.name.casefold() == request.name.casefold()
            )
            if not matched and not request.exact_name:
                matched = request.name.casefold() in element.name.casefold()
            if not matched:
                rejected.append(_rejected("name", element))
                continue
        if request.require_enabled and not element.enabled:
            rejected.append(_rejected("disabled", element))
            continue
        score = 0
        reasons: list[str] = []
        if request.automation_id and element.automation_id == request.automation_id:
            score += 6
            reasons.append("automation_id_exact")
        if request.name:
            if element.name == request.name:
                score += 6
                reasons.append("name_exact")
            elif element.name.casefold() == request.name.casefold():
                score += 5
                reasons.append("name_case_insensitive")
            else:
                score += 3
                reasons.append("name_contains")
        if request.control_type:
            score += 2
            reasons.append("control_type_match")
        for wanted in request.context:
            if any(wanted.casefold() == ancestor.casefold() for ancestor in element.ancestors):
                score += 2
                reasons.append(f"context:{wanted}")
        if pattern:
            if pattern in element.patterns:
                score += 1
                reasons.append(f"pattern:{pattern}")
            else:
                # Visible in the evidence, and refused before any action below.
                reasons.append(f"missing_pattern:{pattern}")
        survivors.append(UiaCandidate(element=element, score=score, reasons=tuple(reasons)))
    survivors.sort(key=lambda candidate: (-candidate.score, candidate.element.runtime_id))
    return tuple(survivors), tuple(rejected)


@dataclass(frozen=True, slots=True)
class UiaDiscovery:
    """The outcome of one discovery request, with its evidence."""

    outcome: UiaDiscoveryOutcome
    detail: str
    request: dict[str, Any]
    candidates: tuple[UiaCandidate, ...] = ()
    chosen: UiaCandidate | None = None
    inspected: int = 0
    rejected: tuple[dict[str, Any], ...] = ()
    backend: str = ""

    @property
    def ok(self) -> bool:
        return self.outcome is UiaDiscoveryOutcome.UNIQUE_MATCH and self.chosen is not None

    def target(self) -> UiaTarget | None:
        """The validated target, or None when there is no unique match."""
        if not self.ok or self.chosen is None:
            return None
        element = self.chosen.element
        handle = int(self.request.get("window_handle") or 0)
        pid = int(self.request.get("window_pid") or 0)
        return UiaTarget(
            window_handle=handle,
            window_pid=pid,
            name=element.name,
            automation_id=element.automation_id,
            control_type=element.control_type,
        )

    def action_parameters(self) -> dict[str, Any]:
        """Parameters that rebuild this target for an existing ``UIA_*`` action.

        Only addressing fields travel. The controller still re-derives the
        target, re-checks ownership and freshness and re-checks the pattern, so
        these parameters are a pointer, never an authorization.
        """
        target = self.target()
        if target is None:
            return {}
        return {
            "window_handle": target.window_handle,
            "window_pid": target.window_pid,
            "element_name": target.name,
            "automation_id": target.automation_id,
            "control_type": target.control_type,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "outcome": self.outcome.value,
            "ok": self.ok,
            "detail": self.detail,
            "request": dict(self.request),
            "backend": self.backend,
            "inspected": self.inspected,
            "candidates": [candidate.to_dict() for candidate in self.candidates],
            "chosen": self.chosen.to_dict() if self.chosen is not None else None,
            "rejected": [dict(entry) for entry in self.rejected],
            "action_parameters": self.action_parameters(),
            "containment": "uia",
            "keyboard_events": 0,
        }


class UiaBackend(Protocol):
    """The transport the adapter reasons over.

    Implementations are synchronous — the adapter runs them in a worker thread —
    because COM calls must not block the event loop.
    """

    def availability(self) -> tuple[bool, str]: ...

    def resolve(self, target: UiaTarget) -> tuple[UiaElement, ...]: ...

    def enumerate_window(
        self, window_handle: int, window_pid: int
    ) -> tuple[UiaElement, ...]: ...

    def read_value(self, element: UiaElement) -> str | None: ...

    def set_value(self, element: UiaElement, text: str) -> None: ...

    def invoke(self, element: UiaElement) -> None: ...

    def select(self, element: UiaElement) -> None: ...

    def toggle(self, element: UiaElement) -> None: ...


class UiaAdapter:
    """Resolve, verify and drive one automation element. Never falls back.

    Every refusal is explicit: a control without the needed pattern is
    ``unsupported_capability`` and the caller must either report it or move the
    work to an isolated session. There is no code path here that reaches for
    the keyboard.
    """

    def __init__(
        self,
        backend: UiaBackend | None = None,
        *,
        timeout_seconds: float = UIA_CALL_TIMEOUT_SECONDS,
    ) -> None:
        self._backend = backend
        self.timeout_seconds = timeout_seconds

    def availability(self) -> dict[str, Any]:
        """Whether a UIA transport exists on this host, and which one."""
        if self._backend is None:
            return {
                "available": False,
                "backend": "",
                "detail": (
                    "No UI Automation transport is configured, so UIA-pattern "
                    "input cannot be attempted on this host."
                ),
                "verified_live": False,
            }
        ok, detail = self._backend.availability()
        return {
            "available": ok,
            "backend": type(self._backend).__name__,
            "detail": detail,
            "verified_live": bool(getattr(self._backend, "verified_live", False)),
        }

    async def discover(self, request: UiaDiscoveryRequest) -> UiaDiscovery:
        """Find one control from a typed description, and validate it.

        Discovery is a snapshot, not a handle: the chosen element is reacquired
        before this returns, and the controller re-validates again immediately
        before any action, so a discovery result can never be replayed into a
        stale control.
        """
        backend = self._backend
        if backend is None:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.UNAVAILABLE,
                detail=(
                    "No UI Automation transport is configured, so nothing can be "
                    "inspected and no keyboard fallback exists in this profile."
                ),
                request=request.to_dict(),
            )
        available, detail = backend.availability()
        if not available:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.UNAVAILABLE,
                detail=detail or "The UI Automation transport reported unavailable.",
                request=request.to_dict(),
                backend=type(backend).__name__,
            )
        if not request.has_selector:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.UNSUPPORTED,
                detail=(
                    "The request names no control (neither an accessible name nor "
                    "an automation id), so it addresses no element. Searching for "
                    "\"a control\" in general would be a guess."
                ),
                request=request.to_dict(),
                backend=type(backend).__name__,
            )
        try:
            elements = await asyncio.wait_for(
                asyncio.to_thread(
                    backend.enumerate_window, request.window_handle, request.window_pid
                ),
                timeout=self.timeout_seconds,
            )
        except TimeoutError:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.UNAVAILABLE,
                detail=(
                    "The UI Automation call did not return within "
                    f"{self.timeout_seconds:g}s, so nothing was inspected. The "
                    "worker thread is abandoned, not killed: a blocking COM call "
                    "cannot be cancelled."
                ),
                request=request.to_dict(),
                backend=type(backend).__name__,
            )
        except Exception as exc:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.UNAVAILABLE,
                detail=f"The UI Automation tree could not be read: {type(exc).__name__}: {exc}",
                request=request.to_dict(),
                backend=type(backend).__name__,
            )
        candidates, rejected = rank_candidates(request, elements)
        base: dict[str, Any] = {
            "request": request.to_dict(),
            "inspected": len(elements),
            "rejected": rejected,
            "backend": type(backend).__name__,
        }
        if request.operation is not None:
            pattern = _PATTERN_FOR[request.operation]
            capable = tuple(
                candidate
                for candidate in candidates
                if pattern in candidate.element.patterns
            )
            if candidates and not capable:
                return UiaDiscovery(
                    outcome=UiaDiscoveryOutcome.UNSUPPORTED,
                    detail=(
                        f"The matching control exposes "
                        f"{sorted(candidates[0].element.patterns) or 'no patterns'}, "
                        f"not {pattern}, so {request.operation.value} cannot be "
                        "performed on it."
                    ),
                    candidates=candidates,
                    **base,
                )
            candidates = capable
        if not candidates:
            reasons = {str(entry["reason"]) for entry in rejected}
            if reasons == {"foreign_window"}:
                return UiaDiscovery(
                    outcome=UiaDiscoveryOutcome.REFUSED,
                    detail=(
                        "Every control found belongs to another process or window; "
                        "the request's window is not the tree that was inspected."
                    ),
                    **base,
                )
            if "disabled" in reasons:
                return UiaDiscovery(
                    outcome=UiaDiscoveryOutcome.UNSUPPORTED,
                    detail=(
                        "The only controls matching the description are disabled; "
                        "interacting with one would not be a real interaction."
                    ),
                    **base,
                )
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.NO_MATCH,
                detail="No control in the bound window matches the description.",
                **base,
            )
        best = candidates[0].score
        top = tuple(candidate for candidate in candidates if candidate.score == best)
        if len(top) > 1:
            names = ", ".join(
                repr(candidate.element.name or candidate.element.automation_id)
                for candidate in top
            )
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.AMBIGUOUS,
                detail=(
                    f"{len(top)} controls match equally well ({names}); a caller "
                    "must choose one. Nothing was selected."
                ),
                candidates=candidates,
                **base,
            )
        chosen = top[0]
        # Reacquire before returning: a rebuilt control has a new runtime id, and
        # a result that names a vanished element is worth nothing downstream.
        # This second read is selector-scoped instead of a second full-tree
        # enumeration: UIA pushes the property condition into the provider, so
        # only the controls that could be the same one are described. It is
        # still a FRESH read, so a rebuilt control is still caught below — the
        # revalidation is cheaper, not weaker (measured live; see
        # docs/DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md §Performance).
        reacquire = UiaTarget(
            window_handle=chosen.element.top_level_handle or chosen.element.window_handle,
            window_pid=request.window_pid,
            name=chosen.element.name,
            automation_id=chosen.element.automation_id,
            control_type=chosen.element.control_type,
        )
        try:
            fresh = await asyncio.wait_for(
                asyncio.to_thread(backend.resolve, reacquire),
                timeout=self.timeout_seconds,
            )
        except Exception as exc:
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.STALE,
                detail=(
                    "The chosen control could not be reacquired before returning "
                    f"({type(exc).__name__})."
                ),
                candidates=candidates,
                **base,
            )
        again = next(
            (element for element in fresh if element.runtime_id == chosen.element.runtime_id),
            None,
        )
        if (
            again is None
            or again.name != chosen.element.name
            or again.pid != chosen.element.pid
            or (again.top_level_handle or again.window_handle)
            != (chosen.element.top_level_handle or chosen.element.window_handle)
        ):
            return UiaDiscovery(
                outcome=UiaDiscoveryOutcome.STALE,
                detail=(
                    "The chosen control changed or disappeared between inspection "
                    "and reacquisition; refusing to hand back a stale element."
                ),
                candidates=candidates,
                **base,
            )
        return UiaDiscovery(
            outcome=UiaDiscoveryOutcome.UNIQUE_MATCH,
            detail=(
                f"One control matches: {chosen.element.name or chosen.element.automation_id!r} "
                f"({chosen.element.control_type})."
            ),
            candidates=candidates,
            chosen=chosen,
            **base,
        )

    async def set_text(self, target: UiaTarget, text: str) -> UiaResult:
        """Set a field's value through ``ValuePattern`` and read it back."""
        return await self._operate(target, UiaOperation.SET_VALUE, text=text)

    async def invoke(self, target: UiaTarget) -> UiaResult:
        return await self._operate(target, UiaOperation.INVOKE)

    async def select(self, target: UiaTarget) -> UiaResult:
        return await self._operate(target, UiaOperation.SELECT)

    async def toggle(self, target: UiaTarget) -> UiaResult:
        return await self._operate(target, UiaOperation.TOGGLE)

    async def _operate(
        self, target: UiaTarget, operation: UiaOperation, *, text: str | None = None
    ) -> UiaResult:
        backend = self._backend
        if backend is None:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.BACKEND_UNAVAILABLE,
                detail=(
                    "No UI Automation transport is configured; no keyboard "
                    "fallback is available in this profile."
                ),
                target=target.to_dict(),
            )
        available, detail = backend.availability()
        if not available:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.BACKEND_UNAVAILABLE,
                detail=detail or "The UI Automation transport reported unavailable.",
                target=target.to_dict(),
            )
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(self._perform, backend, target, operation, text),
                timeout=self.timeout_seconds,
            )
        except TimeoutError:
            # A hung provider must not become a hung request. The worker thread
            # is ABANDONED, not killed: a blocking COM call cannot be cancelled,
            # so the thread stays occupied until (if ever) the call returns.
            # That cost is reported here rather than hidden — the alternative
            # (no bound at all) froze the caller for as long as the target
            # application was unresponsive, and every retry leaked another
            # thread. No keyboard fallback exists on this path.
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.TIMED_OUT,
                detail=(
                    "The UI Automation call did not return within "
                    f"{self.timeout_seconds:g}s, so the element was not "
                    "interacted with. The target application's automation "
                    "provider is unresponsive; nothing was typed and nothing "
                    "was retried through the keyboard."
                ),
                target=target.to_dict(),
            )

    def _perform(
        self,
        backend: UiaBackend,
        target: UiaTarget,
        operation: UiaOperation,
        text: str | None,
    ) -> UiaResult:
        """The decision logic, run off the event loop (COM calls are blocking)."""
        if not target.has_selector:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.UNSUPPORTED_CAPABILITY,
                detail=(
                    "The target names a window but no control inside it, so "
                    "there is no element to address. Addressing the window "
                    "itself would require keyboard input, which this profile "
                    "does not do."
                ),
                target=target.to_dict(),
            )
        try:
            matches = backend.resolve(target)
        except Exception as exc:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.BACKEND_UNAVAILABLE,
                detail=f"The UI Automation transport failed: {type(exc).__name__}: {exc}",
                target=target.to_dict(),
            )
        if not matches:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.STALE_ELEMENT,
                detail=(
                    f"No element matching {target.name or target.automation_id!r} "
                    "exists in the bound window now."
                ),
                target=target.to_dict(),
            )
        if len(matches) > 1:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.AMBIGUOUS_ELEMENT,
                detail=(
                    f"{len(matches)} elements match "
                    f"{target.name or target.automation_id!r}; refusing to "
                    "choose one. The target must identify a single control."
                ),
                target=target.to_dict(),
            )
        element = matches[0]
        ownership = self._ownership_problem(target, element)
        if ownership:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.OWNERSHIP_MISMATCH,
                detail=ownership,
                target=target.to_dict(),
                element=element.to_dict(),
            )
        if not element.enabled or element.offscreen:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.ELEMENT_UNAVAILABLE,
                detail=(
                    "The element is "
                    + ("disabled" if not element.enabled else "offscreen")
                    + "; interacting with it would not be a real interaction."
                ),
                target=target.to_dict(),
                element=element.to_dict(),
            )
        pattern = _PATTERN_FOR[operation]
        if pattern not in element.patterns:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.UNSUPPORTED_CAPABILITY,
                detail=(
                    f"The control exposes {sorted(element.patterns) or 'no patterns'}, "
                    f"not {pattern}. This application type is unsupported by the "
                    "UIA profile and needs an isolated session instead."
                ),
                target=target.to_dict(),
                element=element.to_dict(),
            )
        # Re-resolve immediately before the interaction: a rebuilt control has a
        # new runtime id, and acting on the old one would address a stale element.
        try:
            fresh = backend.resolve(target)
        except Exception as exc:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.BACKEND_UNAVAILABLE,
                detail=f"The UI Automation re-check failed: {type(exc).__name__}: {exc}",
                target=target.to_dict(),
                element=element.to_dict(),
            )
        if len(fresh) != 1 or fresh[0].runtime_id != element.runtime_id:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.STALE_ELEMENT,
                detail=(
                    "The element changed between resolution and interaction; "
                    "refusing to act on a stale control."
                ),
                target=target.to_dict(),
                element=element.to_dict(),
            )
        try:
            if operation is UiaOperation.SET_VALUE:
                backend.set_value(element, text or "")
            elif operation is UiaOperation.INVOKE:
                backend.invoke(element)
            elif operation is UiaOperation.SELECT:
                backend.select(element)
            else:
                backend.toggle(element)
        except Exception as exc:
            return UiaResult(
                ok=False,
                operation=operation,
                refusal=UiaRefusal.VERIFICATION_FAILED,
                detail=f"The pattern call failed: {type(exc).__name__}: {exc}",
                target=target.to_dict(),
                element=element.to_dict(),
            )
        value: str | None = None
        if operation is UiaOperation.SET_VALUE:
            try:
                value = backend.read_value(element)
            except Exception as exc:
                return UiaResult(
                    ok=False,
                    operation=operation,
                    refusal=UiaRefusal.VERIFICATION_FAILED,
                    detail=(
                        "The value was written but could not be read back: "
                        f"{type(exc).__name__}: {exc}"
                    ),
                    target=target.to_dict(),
                    element=element.to_dict(),
                )
            if value != (text or ""):
                return UiaResult(
                    ok=False,
                    operation=operation,
                    refusal=UiaRefusal.VERIFICATION_FAILED,
                    detail="The control's value did not match the requested text after SetValue.",
                    target=target.to_dict(),
                    element=element.to_dict(),
                    value=value,
                )
        return UiaResult(
            ok=True,
            operation=operation,
            detail=f"{pattern} succeeded on {element.name or element.automation_id!r}.",
            target=target.to_dict(),
            element=element.to_dict(),
            value=value,
        )

    @staticmethod
    def _ownership_problem(target: UiaTarget, element: UiaElement) -> str:
        """Why this element does not belong to the bound window, or ``""``."""
        if element.pid != target.window_pid:
            return (
                f"The element belongs to pid {element.pid}, not the bound pid "
                f"{target.window_pid} — refusing to interact with another process."
            )
        # Compare the element's TOP-LEVEL window, never its own handle: a child
        # control's handle is a child HWND, so the previous comparison refused
        # every control inside the bound window (measured live against the
        # disposable probe: `element_hwnd 393522, expected 917746`).
        owning = element.top_level_handle or element.window_handle
        if owning != target.window_handle:
            return (
                f"The element lives in window {owning}, not the "
                f"bound window {target.window_handle}."
            )
        return ""


class ComtypesUiaBackend:
    """UI Automation through the COM typelib Windows ships (``UIAutomationCore``).

    ``verified_live`` is True: this transport resolved an element by
    AutomationId, wrote through ``ValuePattern.SetValue``, invoked through
    ``InvokePattern.Invoke`` and refused all six unsafe controls against a
    disposable WinForms probe, with zero keyboard and zero mouse events (see
    ``docs/DF6_LIVE_UIA_VERIFICATION_REPORT.md``). That is a statement about
    the transport, not about coverage of arbitrary applications: the probe's
    Panel exposed no pattern at all, which is exactly what makes custom-drawn
    surfaces and games unsupported.

    A host where the typelib or COM registration is unavailable reports
    ``available: False`` with the reason, so an unsupported host is never
    mistaken for a working one.
    """

    verified_live = True

    #: CLSID_CUIAutomation — the UI Automation client object.
    _CLSID = "{ff48dba4-60ef-4201-aa87-54103eef594e}"

    def __init__(self) -> None:
        self._uia: Any = None
        self._module: Any = None
        self._error = ""

    # -- connection -------------------------------------------------------

    def _connect(self) -> Any:
        if self._uia is not None:
            return self._uia
        if self._error:
            raise RuntimeError(self._error)
        try:
            comtypes_module = importlib.import_module("comtypes")
            comtypes_client = importlib.import_module("comtypes.client")
            # comtypes 1.5 moved GUID to the package root and stopped
            # re-exporting it from comtypes.client, so a host that upgrades
            # would lose UIA entirely. Accept either location: the transport
            # must not depend on one point release's re-export.
            guid_factory = getattr(comtypes_client, "GUID", None) or getattr(
                comtypes_module, "GUID"
            )
            module = comtypes_client.GetModule("UIAutomationCore.dll")
            uia = comtypes_client.CreateObject(
                guid_factory(self._CLSID),
                interface=module.IUIAutomation,
            )
        except Exception as exc:
            self._error = (
                "UI Automation is unavailable on this host: "
                f"{type(exc).__name__}: {exc}"
            )
            raise RuntimeError(self._error) from exc
        self._module = module
        self._uia = uia
        return uia

    def availability(self) -> tuple[bool, str]:
        try:
            self._connect()
        except Exception as exc:
            return False, str(exc)
        return True, "UI Automation client created and verified live (disposable probe)."

    # -- element resolution ----------------------------------------------

    def _property_ids(self) -> tuple[int, int]:
        module = self._module
        return (
            cast(int, module.UIA_NamePropertyId),
            cast(int, module.UIA_AutomationIdPropertyId),
        )

    def _patterns(self, element: Any) -> frozenset[str]:
        module = self._module
        found: set[str] = set()
        for name, attribute in (
            ("ValuePattern", "UIA_ValuePatternId"),
            ("InvokePattern", "UIA_InvokePatternId"),
            ("SelectionItemPattern", "UIA_SelectionItemPatternId"),
            ("TogglePattern", "UIA_TogglePatternId"),
        ):
            pattern_id = getattr(module, attribute, None)
            if pattern_id is None:
                continue
            try:
                pattern = element.GetCurrentPattern(pattern_id)
            except Exception:
                continue
            # ``GetCurrentPattern`` returns S_OK with a NULL pointer when the
            # element does not support the pattern, and comtypes hands that back
            # as an empty POINTER instance. ``is not None`` therefore reported
            # EVERY pattern on EVERY element (measured live: a WinForms Panel
            # "exposed" all four, and so did a TextBox), which silently disabled
            # the unsupported-capability refusal below.
            if pattern:
                found.add(name)
        return frozenset(found)

    def _top_level_handle(self, element: Any) -> int:
        """The window handle of the top-level window this element lives in.

        Walks the raw view upward and stops at the desktop root. The desktop is
        NOT handle 0 — it is the ``#32769`` window and it reports its own handle
        (measured live: 65548), so a walk that only stopped at 0 climbed into it
        and reported the desktop as the element's window. A failure part-way
        leaves the last element that had a handle, which is no worse than before.
        """
        try:
            walker = self._uia.RawViewWalker
        except Exception:
            walker = None
        desktop = 0
        try:
            desktop = int(getattr(ctypes, "windll").user32.GetDesktopWindow())
        except Exception:  # pragma: no cover - not Windows
            desktop = 0
        current = element
        for _ in range(64):
            if walker is None:
                break
            try:
                parent = walker.GetParentElement(current)
            except Exception:
                break
            if parent is None:
                break
            try:
                parent_handle = int(parent.CurrentNativeWindowHandle)
            except Exception:
                parent_handle = 0
            if not parent_handle or (desktop and parent_handle == desktop):
                break
            current = parent
        try:
            return int(current.CurrentNativeWindowHandle) or 0
        except Exception:
            return 0

    def _describe(self, element: Any) -> UiaElement:
        runtime = element.GetRuntimeId()
        runtime_id = tuple(int(part) for part in (runtime or ()))
        return UiaElement(
            runtime_id=runtime_id,
            name=str(element.CurrentName or ""),
            automation_id=str(element.CurrentAutomationId or ""),
            control_type=str(element.CurrentControlType),
            pid=int(element.CurrentProcessId),
            window_handle=int(element.CurrentNativeWindowHandle),
            top_level_handle=self._top_level_handle(element),
            patterns=self._patterns(element),
            enabled=bool(element.CurrentIsEnabled),
            offscreen=bool(element.CurrentIsOffscreen),
            class_name=self._text(element, "CurrentClassName"),
            framework_id=self._text(element, "CurrentFrameworkId"),
            ancestors=self._ancestors(element),
        )

    @staticmethod
    def _text(element: Any, attribute: str) -> str:
        """A string property, or "" when the provider raises for it."""
        try:
            return str(getattr(element, attribute) or "")
        except Exception:
            return ""

    def _ancestors(self, element: Any) -> tuple[str, ...]:
        """Ancestor names, nearest first, including the top-level window.

        The walk stops at the first ancestor that has a native window handle
        (that is the top-level window, whose name is what a description calls
        the dialog) or at the desktop root. A provider that raises part-way
        yields the names collected so far — context is evidence, never a
        requirement for correctness.
        """
        try:
            walker = self._uia.RawViewWalker
        except Exception:
            return ()
        if walker is None:
            return ()
        desktop = 0
        try:
            desktop = int(getattr(ctypes, "windll").user32.GetDesktopWindow())
        except Exception:  # pragma: no cover - not Windows
            desktop = 0
        names: list[str] = []
        current = element
        for _ in range(16):
            try:
                parent = walker.GetParentElement(current)
            except Exception:
                break
            if parent is None:
                break
            try:
                handle = int(parent.CurrentNativeWindowHandle)
            except Exception:
                handle = 0
            if desktop and handle == desktop:
                break
            name = self._text(parent, "CurrentName")
            if name:
                names.append(name)
            if handle:
                break
            current = parent
        return tuple(names)

    def enumerate_window(
        self, window_handle: int, window_pid: int
    ) -> tuple[UiaElement, ...]:
        """Describe every descendant control of one window (read-only).

        ``window_pid`` is accepted for symmetry with the rest of the transport
        but does not filter here: ownership is judged by the caller, so a
        foreign tree is reported as a refusal instead of quietly looking empty.
        """
        uia = self._connect()
        root = uia.ElementFromHandle(window_handle)
        if root is None:
            return ()
        collection = root.FindAll(
            cast(int, self._module.TreeScope_Descendants), uia.CreateTrueCondition()
        )
        if collection is None:
            return ()
        found: list[UiaElement] = []
        for index in range(int(collection.Length)):
            element = collection.GetElement(index)
            if element is None:
                continue
            try:
                found.append(self._describe(element))
            except Exception:
                # One unreadable control must not hide the rest of the tree.
                continue
        return tuple(found)

    def resolve(self, target: UiaTarget) -> tuple[UiaElement, ...]:
        uia = self._connect()
        module = self._module
        root = uia.ElementFromHandle(target.window_handle)
        if root is None:
            return ()
        wanted_type = control_type_key(target.control_type)
        if target.control_type and not wanted_type:
            # An unrecognized control type addresses nothing: fail closed rather
            # than treat the condition as "no type filter".
            return ()
        name_id, automation_id_id = self._property_ids()
        if target.automation_id:
            condition = uia.CreatePropertyCondition(automation_id_id, target.automation_id)
        else:
            condition = uia.CreatePropertyCondition(name_id, target.name)
        collection = root.FindAll(cast(int, module.TreeScope_Descendants), condition)
        if collection is None:
            return ()
        found: list[UiaElement] = []
        for index in range(int(collection.Length)):
            element = collection.GetElement(index)
            if element is None:
                continue
            described = self._describe(element)
            if wanted_type and control_type_key(described.control_type) != wanted_type:
                continue
            found.append(described)
        return tuple(found)

    # -- patterns ---------------------------------------------------------

    def _element(self, element: UiaElement) -> Any:
        """Re-find an element by runtime id inside its own window."""
        uia = self._connect()
        # Search from the TOP-LEVEL window: ``element.window_handle`` is the
        # element's own child handle, and asking UIA for that handle returns the
        # control itself, whose descendants contain nothing (measured live:
        # every SetValue failed with "no longer present in its window").
        window = element.top_level_handle or element.window_handle
        root = uia.ElementFromHandle(window)
        if root is None:
            raise RuntimeError("The element's window no longer exists.")
        collection = root.FindAll(
            cast(int, self._module.TreeScope_Descendants), uia.CreateTrueCondition()
        )
        if collection is None:
            raise RuntimeError("The element's window lists no elements.")
        for index in range(int(collection.Length)):
            candidate = collection.GetElement(index)
            if candidate is None:
                continue
            runtime = tuple(int(part) for part in (candidate.GetRuntimeId() or ()))
            if runtime == element.runtime_id:
                return candidate
        raise RuntimeError("The element is no longer present in its window.")

    def _pattern(self, element: UiaElement, interface: str) -> Any:
        module = self._module
        pattern_id = getattr(module, f"UIA_{interface}Id")
        raw = self._element(element).GetCurrentPattern(pattern_id)
        # Truthiness, not ``is None``: an unsupported pattern comes back as a
        # NULL pointer object, which is not None (see ``_patterns``).
        if not raw:
            raise RuntimeError(f"The element no longer exposes {interface}.")
        interface_type = getattr(module, f"IUIAutomation{interface}")
        return cast(Any, raw).QueryInterface(interface_type)

    def read_value(self, element: UiaElement) -> str | None:
        return str(self._pattern(element, "ValuePattern").CurrentValue)

    def set_value(self, element: UiaElement, text: str) -> None:
        self._pattern(element, "ValuePattern").SetValue(text)

    def invoke(self, element: UiaElement) -> None:
        self._pattern(element, "InvokePattern").Invoke()

    def select(self, element: UiaElement) -> None:
        self._pattern(element, "SelectionItemPattern").Select()

    def toggle(self, element: UiaElement) -> None:
        self._pattern(element, "TogglePattern").Toggle()
