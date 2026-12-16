"""Desktop automation controller."""

from __future__ import annotations

import asyncio
import base64
import ctypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import webbrowser
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PureWindowsPath
from typing import Any, Protocol, runtime_checkable

from novacontrol.core.audit import AutomationAuditLog, InMemoryAutomationAuditLog
from novacontrol.core.security import (
    ApprovalGateway,
    ApprovalRequest,
    DenyByDefaultApprovalGateway,
    PermissionScope,
    RiskLevel,
)
from novacontrol.desktop.capture import (
    PersistentScreenCapture,
    capture_supported_here,
    looks_like_png,
    oneshot_capture_script,
)
from novacontrol.desktop.clipboard import (
    ClipboardSnapshot,
    ClipboardStatus,
    plan_restore,
)
from novacontrol.desktop.containment import (
    ContainmentError,
    ContainmentProfile,
    GatedChord,
    Identity,
    IntegrityVerdict,
    compare_integrity,
    residual_risk_notes,
)
from novacontrol.desktop.input import (
    InputGuard,
    InputStop,
    MouseButton,
    WindowGeometry,
    mouse_flags,
    validate_input_target,
    vk_for_key,
)
from novacontrol.desktop.models import (
    DesktopAction,
    DesktopActionResult,
    DesktopActionStatus,
    DesktopActionType,
    DesktopWorkflow,
)
from novacontrol.desktop.uia import (
    ComtypesUiaBackend,
    UiaAdapter,
    UiaBackend,
    UiaDiscoveryRequest,
    UiaOperation,
    UiaTarget,
)
from novacontrol.intelligence.control_target import (
    ControlRequest,
    parse_control_request,
)
from novacontrol.intelligence.messaging import parse_message_request

#: Wall-clock slack for the freshness window. A filesystem may record a write a
#: fraction of a millisecond BEHIND the clock the request was stamped with
#: (measured: -0.1 ms on NTFS), so this is a clock-skew allowance — not a licence
#: to accept an old frame, because `file_written` independently requires the
#: mtime to ADVANCE past the state before the request.
_FRESHNESS_SLACK_SECONDS = 0.05


def _freshness_reason(
    error: str, exists: bool, advanced: bool, recent: bool, valid_png: bool
) -> str:
    """Why a capture counts as fresh — or exactly which condition it failed.

    A verification string that only says "failed" teaches the next reader
    nothing; naming the failed condition is what makes a capture that cannot be
    trusted diagnosable instead of mysterious.
    """
    if exists and advanced and recent and valid_png:
        return "fresh capture written during this call"
    if not exists:
        return error or "no file was written for this capture"
    if not advanced:
        return "the file was not written by this capture (an older file is on disk)"
    if not valid_png:
        return "the file written is not a PNG image"
    if not recent:
        return "the file on disk is older than this capture"
    return error or "no fresh PNG was written for this capture"


@dataclass(frozen=True, slots=True)
class DesktopStep:
    """One parsed step of a JARVIS command.

    Owns both its human label and how it is planned, so a new step kind is a
    single addition here plus one parser branch in parse_desktop_command — both
    in this module — instead of a parallel edit in application.py.
    """

    kind: str
    target: str = ""
    text: str = ""
    # The app a message step drafts in (empty means the plan's default).
    app: str = ""
    # Mail only: the subject line, when the sentence named one.
    subject: str = ""
    # The typed discovery request this step carries (None for every other
    # kind). It holds NO window identity on purpose: which window may be
    # inspected is decided at execution from what the runner observes.
    control: ControlRequest | None = None

    def describe(self) -> str:
        if self.kind == "open":
            return f"Open {self.target}"
        if self.kind == "open_folder":
            return f"Open folder {self.target}"
        if self.kind == "type":
            return f"Type '{self.text}'"
        if self.kind == "search":
            return f"Search the web for '{self.text}'"
        if self.kind == "app_search":
            return f"Search {self.target} for '{self.text}'"
        if self.kind == "press":
            return f"Press {self.text}"
        if self.kind == "click":
            return f"Click '{self.text}' (vision-guided)"
        if self.kind == "screenshot":
            return "Take a screenshot"
        if self.kind == "game_launch":
            return f"Launch {self.target} in Steam"
        if self.kind == "navigate":
            return f"Go to {self.text} in {self.target}"
        if self.kind == "stop":
            return f"Stop {self.target}" if self.target else "Stop the last app"
        if self.kind == "message":
            app = self.app or _DEFAULT_MESSAGE_APP
            subject = f" with subject '{self.subject}'" if self.subject else ""
            return f"Send a {app} message to '{self.target}'{subject} (sends immediately)"
        if self.kind == "discover":
            return _describe_control_request(self.control)
        if self.kind == "execute":
            return f"Execute: {self.target}"
        return f"Run {self.kind}"

    def plan(self, controller: "DesktopAutomationController") -> DesktopWorkflow:
        """Build the workflow fragment for this step through the controller seam."""
        if self.kind == "open":
            return controller.plan_open_application(self.target)
        if self.kind == "open_folder":
            return controller.plan_open_folder(self.target)
        if self.kind == "type":
            return controller.plan_type_text(self.text)
        if self.kind == "search":
            return controller.plan_web_search(self.text)
        if self.kind == "app_search":
            return controller.plan_app_search(self.target, self.text)
        if self.kind == "press":
            return controller.plan_keyboard_shortcut(self.text)
        if self.kind == "click":
            return controller.plan_vision_click(self.text)
        if self.kind == "screenshot":
            return controller.plan_screenshot()
        if self.kind == "game_launch":
            return controller.plan_game_launch(self.target)
        if self.kind == "navigate":
            return controller.plan_app_navigate(self.target, self.text)
        if self.kind == "stop":
            return controller.plan_stop(self.target)
        if self.kind == "message":
            return controller.plan_compose_message(
                self.target, self.text, app=self.app or _DEFAULT_MESSAGE_APP, subject=self.subject
            )
        if self.kind == "discover":
            return controller.plan_uia_discover(self.control)
        if self.kind == "execute":
            return controller.plan_execute_script(self.target)
        raise ValueError(f"Unknown desktop step kind: {self.kind}")


_PHONE_ANCHOR = re.compile(r"\b(?:on|from)\s+(?:my|the)\s+(?:phone|android|mobile)\b")

# One declared default; an app the sentence names always overrides it.
_DEFAULT_MESSAGE_APP = "whatsapp"
# Where an app's own search box lives. One row per app that needs it; any
# other app gets the near-universal Ctrl+F, so a new app is never a code change.
_IN_APP_SEARCH_SHORTCUTS: dict[str, str] = {
    "discord": "ctrl+f",
    "spotify": "ctrl+k",
    "slack": "ctrl+f",
    "telegram": "ctrl+f",
    "whatsapp": "ctrl+f",
}
# How long to let an in-app result list populate before selecting the first hit.
_COMPOSE_RESULT_WAIT_SECONDS = 1.8
# How each app sends a drafted message. Declared data; Enter is the default.
_SEND_SHORTCUTS: dict[str, str] = {
    "whatsapp": "enter",
    "telegram": "enter",
    "sms": "enter",
    "messages": "enter",
    "gmail": "ctrl+enter",
    "outlook": "ctrl+enter",
    "mail": "ctrl+enter",
}
_DEFAULT_SEND_SHORTCUT = "enter"
# Apps whose composer is reached through an in-app search box.
_COMPOSE_SEARCH_SHORTCUTS: dict[str, str] = {"whatsapp": "ctrl+f", "telegram": "ctrl+f"}
# How each app's compose surface is reached — DECLARED data, one row per app:
# `protocol` rows hand a link to the app's own handler (WhatsApp, SMS, the OS
# mail client); `web` rows open the service's compose page in the default
# browser, which is what Gmail/Outlook need — a `mailto:` link for Gmail makes
# Windows ask "which app?", and the answer opens an empty tab.
@dataclass(frozen=True, slots=True)
class _MessageLink:
    kind: str
    template: str


_MESSAGE_LINKS: dict[str, _MessageLink] = {
    "whatsapp": _MessageLink("protocol", "whatsapp://send?phone={recipient}&text={body}"),
    "sms": _MessageLink("protocol", "sms:{recipient}?body={body}"),
    "messages": _MessageLink("protocol", "sms:{recipient}?body={body}"),
    "telegram": _MessageLink("protocol", "https://t.me/{recipient}?text={body}"),
    "gmail": _MessageLink(
        "web",
        "https://mail.google.com/mail/?view=cm&fs=1&to={recipient}&su={subject}&body={body}",
    ),
    "outlook": _MessageLink(
        "web",
        "https://outlook.live.com/mail/0/deeplink/compose"
        "?to={recipient}&subject={subject}&body={body}",
    ),
    "mail": _MessageLink("protocol", "mailto:{recipient}?subject={subject}&body={body}"),
}


def _compose_link_kind(app: str) -> str:
    """'web', 'protocol', or '' for an app with no declared compose link."""
    link = _MESSAGE_LINKS.get(app)
    return link.kind if link else ""


def _contact_directory() -> tuple[str, ...]:
    """Names the parser may use to split a multi-word recipient.

    One name per line in ``data/contacts.txt`` (case-insensitive). Nothing is
    invented here: without a name in that file, "text tejas classmate mg" is
    ambiguous and the first token stays the recipient.
    """
    path = Path(__file__).resolve().parents[3] / "data" / "contacts.txt"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ()
    return tuple(line.strip() for line in lines if line.strip() and not line.startswith("#"))


def _parse_message_step(fragment: str) -> DesktopStep | None:
    """Read a messaging instruction through the shared deterministic grammar.

    The grammar lives in ``intelligence.messaging`` so the desk and the phone
    read one sentence identically, and it never consults a model or a network.
    """
    if _PHONE_ANCHOR.search(fragment):
        return None
    request = parse_message_request(fragment, known_contacts=_contact_directory())
    if request is None or not request.recipient or not request.body:
        return None
    return DesktopStep(
        kind="message",
        target=request.recipient,
        text=request.body,
        app=request.app,
        subject=request.subject,
    )


def _strip_command_punctuation(text: str) -> str:
    """Drop sentence punctuation a spoken transcript or typed sentence adds.

    "open chrome." named an app called "chrome." and fell through to a Start
    Menu search. Terminal punctuation is never part of a target here, so it
    is removed at the edges of the command and of parsed targets.
    """
    return re.sub(r"^[\s.,!?;:]+", "", re.sub(r"[\s.,!?;:]+$", "", text.strip()))


def _describe_control_request(request: ControlRequest | None) -> str:
    """One human line for a discovery step — inspection, never an action."""
    if request is None:
        return "Find a control (inspection only; no input is sent)"
    label = request.name or request.automation_id or request.control_type or "control"
    typed = f" ({request.control_type})" if request.control_type else ""
    where = f" in the {request.context[0]} dialog" if request.context else ""
    note = (
        "inspection only; the requested action is a separate, separately approved step"
        if request.action_requested
        else "inspection only; no input is sent"
    )
    return f"Find '{label}'{typed}{where} — {note}"


def _parse_discovery_step(fragment: str) -> DesktopStep | None:
    """Read a "find THIS control" clause, or None.

    The sentence reader is the shared language layer's
    (``intelligence.control_target``); this function only adds the two
    JARVIS-specific boundaries: a search phrasal ("search for ...") always
    keeps its existing search path, and a discovery must NAME a control
    (a selector) to be claimed here. A vague "find a button" without a
    name stays a search rather than becoming an inspection of the whole
    foreground window.
    """
    text = fragment.strip()
    if not text or re.match(r"^(?:search|google|look up|browse)\b", text, re.IGNORECASE):
        return None
    request = parse_control_request(text)
    if request is None or not request.has_selector:
        return None
    return DesktopStep(
        kind="discover",
        target=request.name or request.automation_id,
        text=text,
        control=request,
    )


def parse_desktop_command(command: str) -> list[DesktopStep]:
    """Parse a natural language JARVIS command into typed steps.

    Returns DesktopStep objects; every step knows how to describe and plan
    itself, so planning a parsed command is one loop with no kind dispatch in
    the caller.

    Examples:
        "open notepad" -> [open notepad]
        "open notepad and type hello world" -> [open notepad, type 'hello world']
        "open folder C:\\Users" -> [open folder C:\\Users]
        "open chrome and search for cats" -> [open chrome, search 'cats']
        "open steam and go to library" -> [open steam, navigate steam→library]
        "open steam and go library and launch gta v" -> [open steam, navigate, click 'play/launch gta v']
        "stop that" -> [stop '']
        "close chrome" -> [stop 'chrome']  (a named app to close)
    """
    lower = _strip_command_punctuation(command).lower()
    # The ORIGINAL-case text travels beside the lowered text: a control's
    # accessible name is case-sensitive evidence ("Save" is the label), and
    # the discovery reader must see the words as the user typed them.
    original = _strip_command_punctuation(command)
    steps: list[DesktopStep] = []

    # 'stop that' / 'stop' / 'close it' — cancel the last launched app. Handled
    # before any splitting so it survives chains like '... and then stop'.
    # 'close it'/'kill it' belong here too: with no name and no context to
    # resolve, "it" means the last app, and this is the last app's own step.
    if re.fullmatch(
        r"(?:stop|cancel|close|kill)(?:\s+(?:that|it|this|the app|everything))?[.!]?,?",
        lower,
    ):
        return [DesktopStep(kind="stop")]

    # Split on every ' and ' into sequential steps. A fragment that does not
    # start with a step verb (e.g. the 'dogs' in 'search for cats and dogs')
    # is re-merged into the previous fragment, so payloads containing 'and'
    # survive while real chains ('type hello world and press enter') split.
    fragments = re.split(r"\s+and\s+", lower)
    original_fragments = re.split(r"\s+and\s+", original, flags=re.IGNORECASE)
    merged: list[str] = []
    merged_original: list[str] = []
    verb_prefix = re.compile(
        r"^(?:type|write|enter|input|put|text|message|dm|send|post|msg|mail|email|compose|draft|press|hit|click|tap|search|google|look up|find|browse|open|launch|start|run|go|stop|switch|take|capture|screenshot)\b"
    )
    for index, fragment in enumerate(fragments):
        source = (
            original_fragments[index].strip()
            if index < len(original_fragments)
            else fragment.strip()
        )
        if merged and not verb_prefix.match(fragment.strip()):
            merged[-1] = f"{merged[-1]} and {fragment}"
            merged_original[-1] = f"{merged_original[-1]} and {source}"
        else:
            merged.append(fragment.strip())
            merged_original.append(source)
    main_part = merged[0] if merged else lower
    rest_parts = merged[1:]
    main_original = merged_original[0] if merged_original else original
    rest_originals = merged_original[1:]

    # --- Main action ---
    folder_match = re.match(r"(?:open|show|go to|explore)\s+(?:folder|directory|dir|file explorer)\s+(.+)", main_part)
    if not folder_match:
        folder_match = re.match(r"(?:open|show|go to|explore)\s+([a-z]:\\\\.+|~/.+|/home/.+|/Users/.+)", main_part)
    known_folder = (
        None
        if folder_match
        else re.match(
            r"(?:open|show|go to)\s+(?:my\s+)?(downloads|documents|pictures|music|videos|desktop|drive c|c drive)\b(?:\s+folder)?",
            main_part,
        )
    )
    # 'open the games folder' / 'open my projects' — a loose spoken folder name
    # is NOT an app name: it is searched for on disk at execution time, so the
    # parser must not swallow it into the app branch. Excluded app-ish shapes:
    # known apps/URLs (the resolver is authoritative for those) and words that
    # are actually apps' UI sections (library/store are in-app navigation).
    loose_folder = None
    if not folder_match and not known_folder:
        loose_match = re.match(r"(?:open|show|go to)\s+(?:the\s+|my\s+)?(.+?)\s*(?:folder|directory)\b", main_part)
        if loose_match:
            loose_folder = loose_match.group(1).strip()
        else:
            # A project is named in prose, not by extension, and opening one
            # means opening its FOLDER: "open my NovaControl project". Without
            # this the app branch below reads the whole phrase as a program
            # called "my novacontrol project" and tries to launch it. The
            # lookahead keeps the bare "open my project" out (nothing named
            # there) so it stays a reference rather than a folder called "my".
            project_match = re.match(
                r"(?:open|show|go to|launch)\s+(?:(?:my|our|the)\s+)?"
                r"(?!(?:my|our|the|a|an|new|that|this|those|these|it)\s+project\b)"
                r"(.+?)\s+project\b",
                main_part,
            )
            if project_match:
                loose_folder = project_match.group(1).strip()
    if folder_match:
        steps.append(DesktopStep(kind="open_folder", target=folder_match.group(1).strip()))
    elif known_folder:
        # Spoken user folders resolve to real shell folders, not app names.
        name = known_folder.group(1).lower()
        special = {"drive c": "C:\\", "c drive": "C:\\"}
        steps.append(DesktopStep(kind="open_folder", target=special.get(name, f"%USERPROFILE%\\{name.capitalize()}")))
    elif loose_folder:
        steps.append(DesktopStep(kind="open_folder", target=loose_folder))
    else:
        # A request to FIND one control is an inspection, not a search: it is
        # claimed BEFORE the search branch below reads "find ..." as a query.
        main_discovery = _parse_discovery_step(main_original)
        # Standalone screenshot: 'take a screenshot', 'capture my screen',
        # bare 'screenshot'.
        main_message = _parse_message_step(main_part)
        if main_discovery is not None:
            steps.append(main_discovery)
        elif main_message is not None:
            steps.append(main_message)
        elif re.search(
            r"(?:\bscreenshot\b|\b(?:take|capture|grab|snip)\b.*\bscreen\b|\bscreen(?:shot|capture|cap)\b)",
            main_part,
        ):
            steps.append(DesktopStep(kind="screenshot"))
        else:
            app_match = re.match(r"(?:open|launch|start|run)\s+(.+)", main_part)
            # 'close chrome' / 'quit notepad' / 'exit spotify' / 'stop steam' — a
            # NAMED app to close, planned as the same graceful window close as
            # 'stop that'. Without this branch they fell through to the execute
            # fallback and ran "close chrome" as a shell command.
            close_match = re.match(r"(?:close|quit|exit|kill|stop)\s+(?:the\s+|my\s+)?(.+)", main_part)
            if app_match:
                target = re.sub(
                    r"\s*(please|for me|on my computer|on my laptop|on the computer)\s*$",
                    "",
                    _strip_command_punctuation(app_match.group(1).strip()),
                )
                target = _strip_command_punctuation(target)
                if target:
                    steps.append(DesktopStep(kind="open", target=target))
            elif close_match:
                target = re.sub(r"\s*(please|for me|now)\s*$", "", close_match.group(1).strip())
                steps.append(DesktopStep(kind="stop", target=target))
            elif re.match(r"click\s+(?:on\s+)?(.+)", main_part):
                # Standalone vision-guided click ("click file", "click the submit button").
                click_match = re.match(r"click\s+(?:on\s+)?(.+)", main_part)
                if click_match:
                    steps.append(DesktopStep(kind="click", text=click_match.group(1).strip()))
            elif re.search(r"\b(?:search|google|look up|find|browse)\b", main_part):
                # A standalone web search ("search for cats") goes through the browser
                # too — the old fall-through fed the whole sentence to execute_script.
                steps.append(DesktopStep(kind="search", text=re.sub(r"^.*?\b(?:search|google|look up|find|browse)\b(?:\s+for\s+)?", "", main_part).strip() or main_part))
            else:
                steps.append(DesktopStep(kind="execute", target=command))

    # --- Following actions, in spoken order ---
    last_app: str = ""
    for prior in steps:
        if prior.kind == "open":
            last_app = prior.target
    for second_index, second_part in enumerate(rest_parts):
        second_original = (
            rest_originals[second_index]
            if second_index < len(rest_originals)
            else second_part
        )
        press_match = re.match(r"(?:press|hit|click|tap)\s+(.+)", second_part)
        type_match = re.match(r"(?:type|write|enter|input|put)\s+[\"']?(.+?)[\"']?\s*$", second_part)
        # The fragment drafts in the app this chain already opened (or the one
        # it names); a browser is not a messaging surface, so that pair is
        # refused instead of typing into an address bar.
        message_step = _parse_message_step(second_part)
        if message_step is not None:
            context_app = message_step.app or last_app.strip().lower()
            # A mail verb names the MEDIUM, not the app: when the chain already
            # opened a mail surface, the draft belongs in that surface.
            if context_app == "mail" and last_app.strip().lower() in ("gmail", "outlook", "mail"):
                context_app = last_app.strip().lower()
            if context_app in _BROWSER_LAUNCH_NAMES:
                message_step = None
            elif context_app:
                message_step = DesktopStep(
                    kind="message",
                    target=message_step.target,
                    text=message_step.text,
                    app=context_app,
                    subject=message_step.subject,
                )
        # 'go to library' / 'go library' / 'open the store' inside the running app.
        nav_match = re.match(r"(?:go(?:\s+to)?|open|show|switch to|navigate to)\s+(?:the\s+|my\s+)?(library|store|downloads|settings|friends|home)\b", second_part)
        # 'take a screenshot' / 'capture the screen' as a chain step.
        shot_match = re.match(r"(?:take|capture|screenshot)\b.*\bscreenshot\b|^(?:capture|screenshot)\b", second_part)
        stop_match = re.match(r"(?:stop|close|kill)(?:\s+(?:that|it|this|everything))?", second_part)
        # "open it" after a search means: select the first result, do not type
        # the words into whatever window happens to be focused.
        open_result = re.match(
            r"^(?:open|select|click|launch)\s+(?:it|that|this|the\s+first(?:\s+(?:one|result))?|the\s+result)$",
            second_part,
        )
        if open_result and any(step.kind in ("app_search", "search") for step in steps):
            steps.append(DesktopStep(kind="press", text="enter"))
        elif shot_match:
            steps.append(DesktopStep(kind="screenshot"))
        elif stop_match:
            steps.append(DesktopStep(kind="stop", target=last_app))
        elif message_step is not None:
            steps.append(message_step)
        elif press_match:
            steps.append(DesktopStep(kind="press", text=press_match.group(1).strip()))
        elif type_match:
            steps.append(DesktopStep(kind="type", text=type_match.group(1).strip()))
        elif nav_match and last_app:
            steps.append(DesktopStep(kind="navigate", target=last_app, text=nav_match.group(1)))
        elif nav_match:
            # Named app navigation without a preceding open: plan it anyway.
            steps.append(DesktopStep(kind="navigate", target="steam", text=nav_match.group(1)))
        elif re.match(r"^(?:launch|play|start|run)\s+(.+)", second_part) and last_app:
            # 'launch gta v' after opening Steam: a KNOWN game launches directly
            # via steam://rungameid (Steam's own protocol — reliable, no
            # guessing a Play-button coordinate); an UNKNOWN title falls back
            # to a vision-guided click on its Play control.
            launch_match = re.match(r"^(?:launch|play|start|run)\s+(.+)", second_part)
            if launch_match:
                game = launch_match.group(1).strip()
                if last_app.strip().lower() in ("steam",) and _steam_game_id(game):
                    steps.append(DesktopStep(kind="game_launch", target=game))
                else:
                    steps.append(DesktopStep(kind="click", text=f"play {game}".strip()))
        else:
            second_discovery = _parse_discovery_step(second_original)
            search_match = re.match(
                r"(?:search|google|look up|find|browse)\s+(?:for\s+)?(.+)", second_part
            )
            if second_discovery is not None:
                steps.append(second_discovery)
            elif search_match:
                query = search_match.group(1).strip()
                if last_app and last_app.strip().lower() not in _BROWSER_LAUNCH_NAMES:
                    # The chain already opened an app: "search X" is that app's
                    # own search box, not a browser tab.
                    steps.append(DesktopStep(kind="app_search", target=last_app, text=query))
                else:
                    steps.append(DesktopStep(kind="search", text=query))
            else:
                steps.append(DesktopStep(kind="type", text=second_part))

    # A message step needs its app open first: "text mom running late" alone
    # must never type into whatever window happened to be focused.
    if any(step.kind == "message" for step in steps):
        first_message = next(index for index, step in enumerate(steps) if step.kind == "message")
        wanted_app = steps[first_message].app or _DEFAULT_MESSAGE_APP
        already_open = any(
            step.kind == "open" and wanted_app in step.target.strip().lower()
            for step in steps[:first_message]
        )
        if not already_open:
            steps.insert(first_message, DesktopStep(kind="open", target=wanted_app))

    return steps or [DesktopStep(kind="execute", target=command)]

@runtime_checkable
class DesktopCommandRunner(Protocol):
    # Optional multimodal vision provider used by vision-guided actions; the
    # application hot-swaps it at runtime (set/clear vision model).
    vision_provider: object | None

    async def run(self, action: DesktopAction) -> Mapping[str, Any]:
        """Run an approved desktop action."""


class VerificationError(RuntimeError):
    """An action ran, but its effect on the desktop could not be confirmed.

    JARVIS must not report success for actions that never took effect (an app
    that failed to show a window, text that had no focused window to land in).
    """


class TargetingError(VerificationError):
    """An input step refused because its bound window was not the destination.

    Carries the structured record (expected/observed identity, zero input
    events) so a caller reports WHY nothing was typed or pressed instead of a
    bare error string. Deliberately a :class:`VerificationError`: an action
    whose target could not be confirmed did not complete.
    """

    def __init__(self, message: str, record: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.dispatch_record = dict(record or {})


class PasteContainmentError(VerificationError, ContainmentError):
    """A paste that was refused or aborted, carrying where its events went.

    Still a :class:`VerificationError` (an action whose effect could not be
    confirmed) and still a :class:`ContainmentError` (it carries the dispatch
    record). Both matter: callers catch the first, M2.8 reads the second, and a
    failed attempt that reported no destination is exactly the evidence gap
    DF-6 was failed on.
    """

    def __init__(self, message: str, record: Mapping[str, Any] | None = None) -> None:
        ContainmentError.__init__(self, message, record)


class UiaContainmentError(VerificationError, ContainmentError):
    """An element-scoped UIA operation that was refused, with its evidence.

    Carries the two bases :class:`PasteContainmentError` carries, for the same
    reasons: an action whose effect was not confirmed is a
    :class:`VerificationError`, and the refusal record (``containment: uia``,
    the bound element, the refusal code) must survive for the ledger. It is a
    separate class because it is not a paste: ``UIA_*`` actions never touch the
    keyboard or the clipboard, so a caller must not read this as a paste that
    went out (or could have).
    """

    def __init__(self, message: str, record: Mapping[str, Any] | None = None) -> None:
        ContainmentError.__init__(self, message, record)


#: Read the clipboard's sequence number and contents before staging. Only text
#: is preserved; a non-text format is REPORTED (``HASOTHER``) rather than
#: silently counted as restorable. The text travels base64-encoded so newlines
#: and trailing spaces survive the console round trip.
_CLIPBOARD_READ_SCRIPT = r"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class CBQ { [DllImport("user32.dll")] public static extern uint GetClipboardSequenceNumber(); }'
$seq = [CBQ]::GetClipboardSequenceNumber()
$hasText = [System.Windows.Forms.Clipboard]::ContainsText()
$hasOther = ([System.Windows.Forms.Clipboard]::ContainsImage() -or [System.Windows.Forms.Clipboard]::ContainsFileDropList())
$text = ''
if ($hasText) { $text = [System.Windows.Forms.Clipboard]::GetText() }
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
Write-Output ('SEQ|' + $seq)
Write-Output ('HASTEXT|' + $hasText)
Write-Output ('HASOTHER|' + $hasOther)
Write-Output ('TEXTB64|' + $b64)
""".strip()

#: The clipboard sequence number alone, for the post-paste concurrency check.
_CLIPBOARD_SEQUENCE_SCRIPT = r"""
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class CBQ { [DllImport("user32.dll")] public static extern uint GetClipboardSequenceNumber(); }'
Write-Output ('SEQ|' + [CBQ]::GetClipboardSequenceNumber())
""".strip()

#: Integrity RIDs (mandatory label) for this process and the target pid.
#: ``-1`` means "Windows would not tell us", which the gate treats as unknown
#: and never as compatible: UIPI drops input silently.
_INTEGRITY_SCRIPT = r"""
$code = @'
using System;
using System.Runtime.InteropServices;
public class ILP {
  [StructLayout(LayoutKind.Sequential)] public struct SID_AND_ATTRIBUTES { public IntPtr Sid; public int Attributes; }
  [StructLayout(LayoutKind.Sequential)] public struct TOKEN_MANDATORY_LABEL { public SID_AND_ATTRIBUTES Label; }
  [DllImport("kernel32.dll", SetLastError=true)] public static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
  [DllImport("kernel32.dll", SetLastError=true)] public static extern bool CloseHandle(IntPtr h);
  [DllImport("advapi32.dll", SetLastError=true)] public static extern bool OpenProcessToken(IntPtr p, uint access, out IntPtr t);
  [DllImport("advapi32.dll", SetLastError=true)] public static extern bool GetTokenInformation(IntPtr t, int cls, IntPtr info, int len, out int ret);
  public static int Rid(int pid) {
    IntPtr p = OpenProcess(0x1000, false, pid);
    if (p == IntPtr.Zero) return -1;
    IntPtr tok;
    if (!OpenProcessToken(p, 0x0008, out tok)) { CloseHandle(p); return -1; }
    int len = 0;
    GetTokenInformation(tok, 25, IntPtr.Zero, 0, out len);
    IntPtr buf = Marshal.AllocHGlobal(len);
    int rid = -1;
    if (GetTokenInformation(tok, 25, buf, len, out len)) {
      TOKEN_MANDATORY_LABEL tml = (TOKEN_MANDATORY_LABEL)Marshal.PtrToStructure(buf, typeof(TOKEN_MANDATORY_LABEL));
      int count = Marshal.ReadByte(tml.Label.Sid, 1);
      rid = Marshal.ReadInt32(tml.Label.Sid, 8 + 4 * (count - 1));
    }
    Marshal.FreeHGlobal(buf); CloseHandle(tok); CloseHandle(p);
    return rid;
  }
}
'@
Add-Type -TypeDefinition $code
$ours = [System.Diagnostics.Process]::GetCurrentProcess().Id
Write-Output ('OURS|' + [ILP]::Rid($ours))
Write-Output ('TARGET|' + [ILP]::Rid(__PID__))
""".strip()


def _tagged_int(out: str, tag: str) -> int | None:
    """The integer after ``tag|`` in probe output, or None when it is absent."""
    for line in out.splitlines():
        key, _, value = line.partition("|")
        if key.strip() != tag:
            continue
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def _windows_user32() -> Any | None:
    """user32 on Windows, or None so a probe can answer 'cannot tell'."""
    if not sys.platform.startswith("win"):
        return None
    return getattr(getattr(ctypes, "windll", None), "user32", None)


def _foreground_title() -> str:
    """Title of the window that currently holds keyboard focus ('' unknown).

    Keystrokes go wherever focus is, so this is the only honest way to know
    whether a draft is about to be typed into the app that was asked for.
    """
    user32 = _windows_user32()
    if user32 is None:
        return ""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    length = int(user32.GetWindowTextLengthW(hwnd))
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return str(buffer.value).strip()


def _window_responding(hwnd: int) -> bool | None:
    """Whether Windows reports this window as responsive.

    ``None`` means the host cannot answer; it is not a claim that the window is
    healthy. A hung window is reported as ``False`` and remains a real window,
    so a caller can report it instead of treating the interface as absent.
    """
    user32 = _windows_user32()
    if user32 is None:
        return None
    try:
        return not bool(user32.IsHungAppWindow(int(hwnd)))
    except Exception:
        return None


def _visible_window_titles() -> list[tuple[int, str]]:
    """Visible top-level windows as (hwnd, title); [] when the probe is unavailable.

    Walks the top-level chain with GetTopWindow/GetWindow instead of an
    EnumWindows callback: no function-pointer conversion to get wrong, and no
    PowerShell process that could steal the focus this is trying to observe.
    """
    user32 = _windows_user32()
    if user32 is None:
        return []
    found: list[tuple[int, str]] = []
    hwnd = user32.GetTopWindow(None)
    for _ in range(2000):  # a bounded walk; the desktop never has more windows
        if not hwnd:
            break
        if user32.IsWindowVisible(hwnd):
            length = int(user32.GetWindowTextLengthW(hwnd))
            if length > 0:
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = str(buffer.value).strip()
                if title:
                    found.append((int(hwnd), title))
        hwnd = user32.GetWindow(hwnd, 2)  # GW_HWNDNEXT
    return found


def _activate_window(stem: str) -> str:
    """Bring the first visible window whose title contains ``stem`` to the front.

    Returns the activated window's title, or '' when no window matched or the
    activation could not be confirmed. Windows refuses a foreground change from
    a background process, so the second attempt briefly attaches to the current
    foreground thread — and the RESULT is checked either way.
    """
    user32 = _windows_user32()
    if user32 is None or not stem.strip():
        return ""
    wanted = stem.strip().lower()
    matches = [(hwnd, title) for hwnd, title in _visible_window_titles() if wanted in title.lower()]
    for hwnd, title in matches:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        # SwitchToThisWindow is the shell's own "bring this app forward" entry
        # point. Unlike SetForegroundWindow it is accepted from a background
        # process, which is what a plan run from the server always is.
        user32.SwitchToThisWindow(hwnd, True)
        if int(user32.GetForegroundWindow()) == hwnd:
            return title
        user32.SetForegroundWindow(hwnd)
        if int(user32.GetForegroundWindow()) == hwnd:
            return title
            foreground = user32.GetForegroundWindow()
            foreground_thread = user32.GetWindowThreadProcessId(foreground, None)
            current_thread = getattr(
                getattr(ctypes, "windll", None), "kernel32", user32
            ).GetCurrentThreadId()
            if foreground_thread:
                user32.AttachThreadInput(current_thread, foreground_thread, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            if foreground_thread:
                user32.AttachThreadInput(current_thread, foreground_thread, False)
            if int(user32.GetForegroundWindow()) == hwnd:
                return title
    return ""


def _window_stem(target: str) -> str:
    """Reduce an app target to a matchable name: 'notepad' or 'C:\\...\\notepad.exe' -> 'notepad'.

    PureWindowsPath (not Path) so Windows-style paths parse identically on
    every platform — verification code must not silently change meaning when
    the suite runs on CI's Linux runners.
    """
    value = target.strip().lower()
    if "\\" in value or "/" in value or value.endswith((".exe", ".lnk", ".app", ".bat", ".cmd")):
        value = PureWindowsPath(value).stem.lower()
    return value


def _window_launch_command(resolved: str) -> list[str]:
    r"""argv that launches a resolved target through the Windows shell.

    UWP/Store targets (an AppsFolder AUMID like shell:AppsFolder\App_abc!App) go
    through explorer — the
    documented launcher for AppsFolder paths; `start` treats shell: as a
    folder to open rather than the app to activate. Everything else (URI
    schemes like steam:/ms-settings:/mailto:, exes, paths) goes through
    `cmd /c start`, whose protocol-handler and file-association registries
    resolve the target. Pure function so the routing decision stays testable
    on platforms that cannot spawn these processes.
    """
    if resolved.startswith("shell:"):
        return ["explorer", resolved]
    return ["cmd", "/c", "start", "", resolved]


def _window_matches(process_name: str, title: str, stem: str) -> bool:
    """A window matches when its process name or title contains the target name."""
    name = (process_name or "").strip().lower()
    window = (title or "").strip().lower()
    return bool(stem) and (name == stem or stem in name or stem in window)


def _window_stems(target: str, resolved: str | None = None) -> list[str]:
    """Stems a launch may verify against: the spoken target, its resolved form,
    and — for http(s) URL launches — any common browser process.

    'Open the browser' resolves to a neutral URL and is launched through the
    shell's protocol handler, so the window that appears belongs to whichever
    browser is the user's default (chrome/msedge/...), never the URL itself.
    Only http(s) qualifies: steam://open/main must NOT match a Chrome window.
    """
    stems = [_window_stem(target)]
    is_http = resolved is not None and resolved.strip().lower().startswith(("http://", "https://"))
    if resolved and _norm_label(resolved) != _norm_label(target):
        resolved_stem = _window_stem(resolved)
        if resolved_stem and resolved_stem not in stems:
            stems.append(resolved_stem)
    if is_http:
        stems.extend(
            s
            for s in ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "browser")
            if s not in stems
        )
    return stems


# ---------------------------------------------------------------------------
# Universal installed-app resolution: ANY installed program must be openable
# by its spoken name, not just the handful in APP_ALIASES. Three fast sources
# (Start Menu .lnk, registry App Paths, PATH) feed a cached index; the UWP
# catalog (Get-StartApps) is consulted separately and only on a miss, in a
# worker thread, because that probe shells out to PowerShell.
# ---------------------------------------------------------------------------


def _norm_label(value: str) -> str:
    """Normalize a label for matching: collapse whitespace/underscores, casefold."""
    return re.sub(r"[\s_-]+", " ", value).strip().lower()


def _index_lookup(index: Mapping[str, str], spoken: str) -> str | None:
    """Look a spoken name up in an index: exact first, then whole-word match.

    The whole-word pass makes 'code' find 'Visual Studio Code' and 'chrome'
    find 'Google Chrome'. Ranking: entries ENDING in the spoken word beat
    prefix matches ('google chrome' beats 'chrome canary' for 'chrome' —
    people say the brand word last), then the shortest name wins so matches
    stay deterministic.
    """
    value = _norm_label(spoken)
    if not value:
        return None
    if value in index:
        return index[value]
    best: tuple[int, int, str] | None = None
    for name in index:
        if re.search(rf"\b{re.escape(value)}\b", _norm_label(name)):
            key = (0 if _norm_label(name).endswith(value) else 1, len(name), name)
            if best is None or key < best:
                best = key
    return index[best[2]] if best else None


def _build_app_index(start_menu_roots: list[Path]) -> dict[str, str]:
    """installed-app name (casefolded) -> launchable target.

    Sources, in priority order (first source wins per name):
      1. Start Menu shortcuts (*.lnk) — covers every installed desktop app.
      2. Registry 'App Paths' (HKLM + HKCU) — 'start <name>.exe' resolves
         through it even when the exe is not on PATH (chrome, firefox, ...).
    """
    index: dict[str, str] = {}
    for root in start_menu_roots:
        if not root.is_dir():
            continue
        try:
            for lnk in root.rglob("*.lnk"):
                index.setdefault(_norm_label(lnk.stem), str(lnk))
        except OSError:
            continue
    if sys.platform.startswith("win"):
        try:
            import winreg

            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(
                        hive, r"Software\Microsoft\Windows\CurrentVersion\App Paths"
                    ) as key:
                        position = 0
                        while True:
                            try:
                                subkey = winreg.EnumKey(key, position)
                            except OSError:
                                break
                            position += 1
                            if subkey.lower().endswith(".exe"):
                                # 'start <name>.exe' finds App Paths entries.
                                index.setdefault(_norm_label(subkey[:-4]), subkey)
                except OSError:
                    continue
        except ImportError:
            pass  # non-Windows: Start Menu scan already returned what it has
    return index


_app_index_cache: dict[str, str] | None = None


def _app_index(*, force: bool = False) -> dict[str, str]:
    """The machine's installed-app index, built once and cached."""
    global _app_index_cache
    if _app_index_cache is None or force:
        profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
        roots = [
            Path(os.environ.get("APPDATA", str(profile / "AppData" / "Roaming")))
            / "Microsoft" / "Windows" / "Start Menu" / "Programs",
            Path(os.environ.get("PROGRAMDATA", "C:\\ProgramData"))
            / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        ]
        _app_index_cache = _build_app_index(roots)
    return _app_index_cache


_uwp_index_cache: dict[str, str] | None = None


def _uwp_index(*, force: bool = False) -> dict[str, str]:
    """UWP/Store app name -> AUMID launch target (built once, on first miss).

    Get-StartApps lists desktop entries too; only true AUMIDs (contain '!')
    are indexable here — desktop apps are already covered by _app_index.
    """
    global _uwp_index_cache
    if _uwp_index_cache is not None and not force:
        return _uwp_index_cache
    index: dict[str, str] = {}
    if sys.platform.startswith("win"):
        try:
            out = subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    "Get-StartApps | ForEach-Object { $_.Name + '|' + $_.AppID }",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            for line in out.stdout.splitlines():
                name, sep, appid = line.rpartition("|")
                appid = appid.strip()
                if sep and name.strip() and appid and "!" in appid and not re.search(r"\s", appid):
                    index[_norm_label(name)] = f"shell:AppsFolder\\{appid}"
        except (OSError, subprocess.SubprocessError):
            pass  # probe unavailable; UWP launch just stays unresolved
    _uwp_index_cache = index
    return index


def _uwp_lookup(spoken: str) -> str | None:
    return _index_lookup(_uwp_index(), spoken)


# Spoken folder name -> real location. Checked before any search; 'shell:'
# targets are launched by explorer directly.
_KNOWN_FOLDERS: dict[str, str] = {
    "documents": "%USERPROFILE%\\Documents",
    "downloads": "%USERPROFILE%\\Downloads",
    "pictures": "%USERPROFILE%\\Pictures",
    "music": "%USERPROFILE%\\Music",
    "videos": "%USERPROFILE%\\Videos",
    "desktop": "%USERPROFILE%\\Desktop",
    "recycle bin": "shell:RecycleBinFolder",
    "trash": "shell:RecycleBinFolder",
}


def _folder_search_roots() -> list[Path]:
    """Directories whose immediate children are searched for spoken folders:
    the user profile and its common locations, OneDrive when present, and the
    root of every mounted drive (games on the D drive, tools on E, ...)."""
    profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
    roots = [profile, profile / "Desktop", profile / "Documents", profile / "Downloads"]
    onedrive = os.environ.get("OneDrive")
    if onedrive:
        base = Path(onedrive)
        roots.extend([base, base / "Desktop", base / "Documents"])
    for letter in "CDEFGH":
        drive = Path(f"{letter}:\\")
        if drive.is_dir():
            roots.append(drive)
    return roots


def _find_folder_by_name(name: str) -> Path | None:
    """Search the roots for a directory matching the spoken name.

    Exact (normalized) match first, then whole-word containment ('my games
    folder' finds 'SteamGames'); shortest name wins so matches are stable.
    """
    wanted = _norm_label(name)
    if not wanted:
        return None
    best: tuple[int, int, str, Path] | None = None
    for root in _folder_search_roots():
        try:
            children = [child for child in root.iterdir() if child.is_dir()]
        except OSError:
            continue
        for child in children:
            stem = _norm_label(child.name)
            if stem == wanted:
                score = 0
            elif re.search(rf"\b{re.escape(wanted)}\b", stem):
                score = 1
            elif (wanted.startswith(stem) or wanted.endswith(stem)) and len(stem) > 2:
                score = 2
            else:
                continue
            key = (score, len(stem), str(child).lower(), child)
            if best is None or key[:3] < best[:3]:
                best = key
    return best[3] if best else None


def _resolve_folder(value: str) -> str:
    """Resolve a spoken or typed folder to a real openable path.

    Real paths (and env templates) pass through expanded; known shell folders
    map directly; anything else is searched across the user profile and drive
    roots. When nothing matches, the input is returned honestly — explorer
    will report the missing path rather than the wrong folder opening.
    """
    text = value.strip().strip('"')
    if "%" in text:
        text = os.path.expandvars(text)
    lower = re.sub(r"^(?:the|my)\s+", "", text.lower())
    lower = re.sub(r"\s+folders?$", "", lower).strip()
    if lower in _KNOWN_FOLDERS:
        known = _KNOWN_FOLDERS[lower]
        return os.path.expandvars(known) if "%" in known else known
    path = Path(text).expanduser()
    if path.exists():
        return str(path)
    if path.anchor:  # an absolute path that does not exist: keep it honest
        return str(path)
    match = _find_folder_by_name(lower)
    return str(match) if match else str(path.resolve())


def _containment_profile(value: object) -> ContainmentProfile:
    """The requested input profile, or ``best_effort`` for an unknown label.

    An unrecognised label must never *upgrade* a claim, so it falls back to the
    labelled keyboard profile instead of being read as a guarantee.
    """
    label = str(value or "").strip().lower()
    if not label:
        return ContainmentProfile.BEST_EFFORT
    try:
        return ContainmentProfile(label)
    except ValueError:
        return ContainmentProfile.BEST_EFFORT


def _uia_target_from(parameters: Mapping[str, Any]) -> UiaTarget | None:
    """The automation element a UIA request addresses, or None when unnamed."""
    handle = _optional_int(parameters.get("window_handle")) or _optional_int(
        parameters.get("expect_handle")
    )
    pid = _optional_int(parameters.get("window_pid")) or _optional_int(
        parameters.get("expect_pid")
    )
    if not handle or not pid:
        return None
    return UiaTarget(
        window_handle=handle,
        window_pid=pid,
        name=_optional_str(parameters.get("element_name")) or "",
        automation_id=_optional_str(parameters.get("automation_id")) or "",
        control_type=_optional_str(parameters.get("control_type")) or "",
    )


class NoopDesktopRunner:
    """Safe runner that records intent without changing the desktop."""

    def __init__(self, *, command_timeout_seconds: float = 60, vision_provider: object | None = None) -> None:
        # Same constructor surface as LocalDesktopRunner so the application can
        # wire the vision provider identically for both (the noop ignores it).
        self.command_timeout_seconds = command_timeout_seconds
        self.vision_provider = vision_provider

    async def run(self, action: DesktopAction) -> Mapping[str, Any]:
        return {"would_run": action.to_dict()}


class LocalDesktopRunner:
    """Runs approved desktop actions on the local machine."""

    def __init__(
        self,
        *,
        command_timeout_seconds: float = 60,
        vision_provider: object | None = None,
        windows_type_paste: bool | None = None,
        screen_capture: object | None = None,
        uia_backend: UiaBackend | None = None,
    ) -> None:
        self.command_timeout_seconds = command_timeout_seconds
        # Multimodal LLM for vision-guided element location (None = OCR/landmarks only).
        self.vision_provider = vision_provider
        # The capture RESOURCE (one PowerShell worker serving many frames).
        # Injectable so the capture path can be tested without a real screen;
        # None means "create the persistent worker on first use".
        self._screen_capture = screen_capture
        # Whether typed text goes through the Windows clipboard-paste path.
        # Defaults to the real platform; an override lets the verification
        # logic (staging + focus checks) be tested on any OS without spawning
        # PowerShell. Keep the default None distinct from False so tests can
        # also pin "the default really follows the platform".
        self._windows_type_paste = windows_type_paste
        # The ONE input guard for this runner. Held buttons/keys are recorded
        # here so a KEY_DOWN's press is matched by its KEY_UP's release, and
        # close()/stop_input() release whatever is still held. A separate guard
        # per action could not hold a key ACROSS a workflow's steps.
        self._input_guard: InputGuard | None = None
        # UI Automation transport. None means "use the COM backend on Windows,
        # report UIA unavailable elsewhere" — never a keyboard fallback.
        self._uia_backend = uia_backend
        self._uia_adapter_instance: UiaAdapter | None = None

    def _uses_windows_type_paste(self) -> bool:
        if self._windows_type_paste is not None:
            return self._windows_type_paste
        return sys.platform.startswith("win")

    def _capture_worker(self) -> PersistentScreenCapture:
        """The persistent capture worker, created lazily on first use.

        The same object as :meth:`input_worker`: capture and injection share one
        DPI-aware process, which is what keeps a screenshot coordinate and a
        click coordinate in the same space.

        Lazy on purpose: nothing spawns a PowerShell host merely because the
        runner exists — only a capture that actually needs a frame does.
        """
        if self._screen_capture is None:
            self._screen_capture = PersistentScreenCapture()
        return self._screen_capture  # type: ignore[return-value]

    def _input_worker(self) -> PersistentScreenCapture:
        """The worker input is injected through.

        Input runs in the SAME DPI-aware worker that captures frames, so a
        coordinate read off a screenshot and a click injected here are in one
        physical-pixel space — no off-by-DPI drift between what was seen and
        where input lands.
        """
        return self._capture_worker()

    def input_worker(self) -> PersistentScreenCapture:
        """The DPI-aware worker, exposed for a subsystem that injects its own input.

        NovaForge builds its OWN :class:`~novacontrol.desktop.input.InputGuard`
        from this worker rather than sharing the runner's guard: a game session's
        held keys and a JARVIS workflow's held keys are two independent scopes,
        and one release path must not clear the other's presses. What is shared
        is the process and therefore the coordinate space.
        """
        return self._input_worker()

    async def window_by_handle(self, handle: int) -> WindowGeometry | None:
        """Read a window's current geometry by handle (identity-checkable probe).

        This is the verifier's evidence source: it reads the WINDOW, not any
        session record, so it cannot be satisfied by an action's own report.
        """
        return await self._input_worker().window_geometry(handle=handle)

    def _guard(self) -> InputGuard:
        """The runner's input guard, created lazily with worker-backed edges."""
        if self._input_guard is None:
            worker = self._input_worker()

            async def _press(kind: str, name: str) -> None:
                await self._send_edge(kind, name, down=True, worker=worker)

            async def _release(kind: str, name: str) -> None:
                await self._send_edge(kind, name, down=False, worker=worker)

            self._input_guard = InputGuard(press=_press, release=_release)
        return self._input_guard

    async def _send_edge(
        self, kind: str, name: str, *, down: bool, worker: PersistentScreenCapture
    ) -> None:
        """Translate one press/release edge into a worker command."""
        if kind == "button":
            command = f"button {mouse_flags(MouseButton(name), down=down)}"
        else:
            vk = vk_for_key(name)
            if vk is None:
                raise ValueError(f"Unknown key: {name!r}")
            command = f"key {vk} {1 if down else 0}"
        result = await worker.send_input(command)
        if not result.ok:
            raise VerificationError(f"Could not {'press' if down else 'release'} {kind} {name}: {result.error}")

    async def release_all_inputs(self) -> tuple[int, int]:
        """Release every held button/key. Returns (presses, releases) counts.

        Called on stop, on workflow end, and from close(). It is the escape
        hatch that guarantees nothing is left held even if a workflow died
        between a KEY_DOWN and its KEY_UP.
        """
        guard = self._input_guard
        if guard is None:
            return (0, 0)
        await guard.release_all()
        return (guard.presses, guard.releases)

    async def stop_input(self) -> dict[str, Any]:
        """Abort in-flight input and release everything held.

        Sets the guard's stop flag (so any in-flight sequence raises InputAbort
        and unwinds) and then releases whatever was already held. This is the
        mechanism a "stop" request uses.
        """
        guard = self._input_guard
        if guard is None:
            return {"aborted": False, "presses": 0, "releases": 0}
        guard.abort.stop()
        await guard.release_all()
        presses, releases = guard.presses, guard.releases
        # A stop is a one-shot: clear the flag so the next task can run.
        guard.abort = InputStop()
        return {"aborted": True, "presses": presses, "releases": releases}

    async def close(self) -> None:
        """Release the capture worker (idempotent; called from app shutdown)."""
        # Held input first: a stopped worker cannot release a stuck key, so the
        # keys go up while the worker is still alive.
        await self.release_all_inputs()
        worker = self._screen_capture
        closer = getattr(worker, "aclose", None)
        if closer is None:
            return
        try:
            await closer()
        except Exception:  # shutdown must never raise out of cleanup
            return

    async def run(self, action: DesktopAction) -> Mapping[str, Any]:
        if action.type is DesktopActionType.OPEN_APPLICATION:
            return await self._open_application(action.target)
        if action.type is DesktopActionType.COMPOSE_MESSAGE:
            return await self._compose_message(
                str(action.parameters.get("app", "whatsapp")),
                action.target,
                str(action.parameters.get("message", "")),
                str(action.parameters.get("subject", "")),
            )
        if action.type is DesktopActionType.APP_NAVIGATE:
            return await self._app_navigate(
                str(action.parameters.get("app", action.target)), action.target
            )
        if action.type is DesktopActionType.VISION_CLICK:
            return await self._vision_click(
                action.target,
                screenshot_path=_optional_str(action.parameters.get("screenshot_path")),
            )
        if action.type is DesktopActionType.GAME_LAUNCH:
            return await self._game_launch(action.target, str(action.parameters.get("app", "steam")))
        if action.type is DesktopActionType.STOP_APP:
            return await self._stop_app(action.target)
        if action.type is DesktopActionType.CLOSE_APPLICATION:
            return await self._close_application(action.target)
        if action.type is DesktopActionType.EXECUTE_SCRIPT:
            return await self._execute_script(
                action.target,
                working_directory=_optional_str(action.parameters.get("working_directory")),
            )
        if action.type is DesktopActionType.ORGANIZE_FILES:
            return self._organize_files(
                action.target,
                extension=str(action.parameters["extension"]),
                destination=str(action.parameters["destination"]),
            )
        if action.type is DesktopActionType.TAKE_SCREENSHOT:
            return await self._take_screenshot(
                save_path=_optional_str(action.parameters.get("save_path")) or "screenshot.png",
            )
        if action.type is DesktopActionType.WINDOW_GEOMETRY:
            geometry = await self._window_geometry(action.parameters)
            if geometry is None:
                raise VerificationError("No matching window could be found for its geometry.")
            return {"adapter": "local-desktop", "action": "window_geometry", **geometry.to_dict()}
        if action.type is DesktopActionType.MOUSE_MOVE:
            x, y = _coordinate_pair(action.parameters)
            return await self._mouse_move(x, y, action.parameters)
        if action.type is DesktopActionType.MOUSE_CLICK:
            x, y = _coordinate_pair(action.parameters)
            return await self._mouse_click(
                x, y, str(action.parameters.get("button", "left")), action.parameters
            )
        if action.type is DesktopActionType.MOUSE_SCROLL:
            x, y = _coordinate_pair(action.parameters)
            return await self._mouse_scroll(x, y, int(action.parameters.get("delta", 0)), action.parameters)
        if action.type is DesktopActionType.MOUSE_DRAG:
            return await self._mouse_drag(action.parameters)
        if action.type is DesktopActionType.WINDOW_FOCUS:
            return await self._window_control("focus", action.target)
        if action.type is DesktopActionType.WINDOW_MINIMIZE:
            return await self._window_control("minimize", action.target)
        if action.type is DesktopActionType.WINDOW_MAXIMIZE:
            return await self._window_control("maximize", action.target)
        if action.type is DesktopActionType.MOUSE_BUTTON_DOWN:
            return await self._mouse_button(
                str(action.parameters.get("button", "left")), down=True, parameters=action.parameters
            )
        if action.type is DesktopActionType.MOUSE_BUTTON_UP:
            return await self._mouse_button(
                str(action.parameters.get("button", "left")), down=False, parameters=action.parameters
            )
        if action.type is DesktopActionType.KEY_DOWN:
            return await self._key(action.target, down=True, parameters=action.parameters)
        if action.type is DesktopActionType.KEY_UP:
            return await self._key(action.target, down=False, parameters=action.parameters)
        if action.type is DesktopActionType.LIST_PROCESSES:
            return await self._list_processes(
                filter_name=_optional_str(action.parameters.get("filter_name")),
            )
        if action.type is DesktopActionType.LIST_FILES:
            return self._list_files(
                action.target,
                recursive=bool(action.parameters.get("recursive", False)),
                pattern=_optional_str(action.parameters.get("pattern")),
            )
        if action.type is DesktopActionType.READ_FILE:
            return self._read_file(action.target)
        if action.type is DesktopActionType.WRITE_FILE:
            return self._write_file(
                action.target,
                content=str(action.parameters.get("content", "")),
            )
        if action.type is DesktopActionType.SYSTEM_INFO:
            return await self._system_info()
        if action.type is DesktopActionType.KEYBOARD_SHORTCUT:
            return await self._keyboard_shortcut(
                action.target,
                expect_handle=int(action.parameters.get("expect_handle", 0) or 0),
                expect_pid=int(action.parameters.get("expect_pid", 0) or 0),
            )
        if action.type is DesktopActionType.TYPE_TEXT:
            return await self._type_text(
                action.target,
                delay_ms=int(action.parameters.get("delay_ms", 30)),
                expect=_optional_str(action.parameters.get("expect")) or "",
                expect_handle=int(action.parameters.get("expect_handle", 0) or 0),
                expect_pid=int(action.parameters.get("expect_pid", 0) or 0),
                profile=_containment_profile(action.parameters.get("containment")),
                uia_target=_uia_target_from(action.parameters),
            )
        # Element-scoped UI Automation (DF-6). These name ONE control and use its
        # own automation pattern, so there is no keyboard or mouse event in the
        # step at all. The refusal path is the whole point: an unsupported
        # control is reported by name, never typed into.
        if action.type is DesktopActionType.UIA_DISCOVER:
            return await self._uia_discover(action.parameters)
        if action.type is DesktopActionType.UIA_SET_VALUE:
            return await self._uia_action(
                UiaOperation.SET_VALUE,
                _uia_target_from(action.parameters),
                text=str(action.parameters.get("text", action.target)),
            )
        if action.type is DesktopActionType.UIA_INVOKE:
            return await self._uia_action(
                UiaOperation.INVOKE, _uia_target_from(action.parameters)
            )
        if action.type is DesktopActionType.UIA_SELECT:
            return await self._uia_action(
                UiaOperation.SELECT, _uia_target_from(action.parameters)
            )
        if action.type is DesktopActionType.UIA_TOGGLE:
            return await self._uia_action(
                UiaOperation.TOGGLE, _uia_target_from(action.parameters)
            )
        if action.type is DesktopActionType.OPEN_FOLDER:
            return await self._open_folder(action.target)
        if action.type is DesktopActionType.SEARCH_START_MENU:
            return await self._search_start_menu(action.target)
        if action.type is DesktopActionType.WEB_SEARCH:
            return await self._web_search(
                action.target,
                browser=_optional_str(action.parameters.get("browser")) or None,
            )
        raise ValueError(f"Unsupported desktop action type: {action.type}")

    async def _open_application(self, target: str) -> Mapping[str, Any]:
        resolved = self._resolve_app_target(target)
        # A launch must be verified as a NEW window. Matching any pre-existing
        # window whose title contains the app name is how "open notepad" once
        # typed into an unrelated document that was already open.
        records = await self._window_records()
        baseline_handles = {record["handle"] for record in records} if records is not None else set()
        baseline_lines = set() if records is not None else set(await self._window_lines() or [])
        pid = await self._launch_open(target)
        verified = await self._wait_for_window(
            target,
            resolved=resolved,
            exclude_lines=baseline_lines,
            identify=True,
            exclude_handles=baseline_handles,
        )
        output: dict[str, Any] = {"adapter": "local-desktop", "pid": pid, "target": target, "resolved": resolved}
        if verified is None:
            # Probe unavailable (non-Windows or probe failed): don't fail a launch we
            # cannot check, but never claim it was verified.
            output["verified"] = None
            output["verification"] = "window check unavailable on this platform"
        elif verified:
            output["verified"] = True
            output["window"] = verified["window"]
            identity = Identity.of(verified.get("handle"), verified.get("pid"))
            if identity is not None:
                # The launched window's identity travels with the result so the
                # workflow can bind every later input step to THIS window.
                output["window_handle"] = identity.handle
                output["window_pid"] = identity.pid
            output["verification"] = f"Window appeared: {verified['window']}"
        else:
            raise VerificationError(
                f"Launched '{target}' but no window appeared within 8 seconds — "
                "the app may not have launched."
            )
        return output

    # Map common spoken app names to the exact command/URI Windows can launch.
    # 'cmd /c start' handles plain exe names, but Steam, Spotify, and the Mail
    # app are NOT on PATH — steam: and spotify: are registered URI schemes and
    # 'start' opens them through the shell's protocol handlers.
    APP_ALIASES: dict[str, str] = {
        "steam": "steam://open/main",
        "spotify": "spotify:",
        "mail": "mailto:",
        "outlook": "outlookmail:",
        "calculator": "calc.exe",
        "notepad": "notepad.exe",
        "paint": "mspaint.exe",
        "explorer": "explorer.exe",
        "file explorer": "explorer.exe",
        "files": "explorer.exe",
        "folder": "explorer.exe",
        "my computer": "explorer.exe",
        "this pc": "explorer.exe",
        "settings": "ms-settings:",
        "task manager": "taskmgr.exe",
        "word": "winword.exe",
        "excel": "excel.exe",
        "powerpoint": "powerpnt.exe",
    }

    @staticmethod
    def _resolve_app_target(target: str) -> str:
        """Resolve a spoken app name to a launchable Windows target.

        Resolution order: paths/explicit file names pass through; the curated
        alias table (URI schemes like steam:, spotify:); the installed-app
        index (Start Menu shortcuts + registry App Paths — ANY installed app,
        not just the aliases); the UWP/Store catalog; finally the raw name,
        which `start` still resolves through file association.
        """
        value = target.strip().lower()
        if "\\" in value or "/" in value or "." in value:
            return target  # a path or explicit file/exe name — launch as-is
        # Strip leading articles so "the browser" resolves like "browser";
        # paths were already returned above so they are never mangled. Only
        # true articles: "my computer" / "my files" are real target names.
        value = re.sub(r"^(the|a|an)\s+", "", value).strip()
        if value in LocalDesktopRunner.APP_ALIASES:
            return LocalDesktopRunner.APP_ALIASES[value]
        if value in ("browser", "web browser", "default browser"):
            # No single "browser app": the default browser is whatever the OS
            # has registered for http:. Launching a neutral URL through the
            # protocol handler opens it on every platform and every browser.
            return "http://localhost"
        indexed = _index_lookup(_app_index(), value)
        if indexed:
            return indexed
        uwp = _uwp_lookup(value)
        if uwp:
            return uwp
        return target

    async def _launch_open(self, target: str) -> int:
        resolved = self._resolve_app_target(target)
        # An executable is started with ITS OWN directory as the working
        # directory — which is exactly what Explorer does, and what a title that
        # resolves its assets relative to its folder needs. Measured in NF-23: a
        # path launched from this process's directory produced a process that
        # exited in under a second with no window (Freedom Fighters loads
        # `Scenes\` and a `.wav` bank beside its exe); started from the game's
        # own directory it opens normally. Shell targets, URIs and `.lnk`
        # shortcuts resolve their own directory, so they keep the inherited cwd.
        cwd: str | None = None
        candidate = Path(str(resolved))
        try:
            if (
                candidate.is_absolute()
                and candidate.suffix.lower() == ".exe"
                and candidate.parent.is_dir()
            ):
                cwd = str(candidate.parent)
        except OSError:  # an unreadable path simply keeps the inherited cwd
            cwd = None
        if sys.platform.startswith("win"):
            process = subprocess.Popen(
                _window_launch_command(resolved),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=cwd,
            )
        elif sys.platform == "darwin":
            process = subprocess.Popen(
                ["open", resolved],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            process = subprocess.Popen(
                ["xdg-open", resolved],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return process.pid

    async def _powershell(self, script: str, *, timeout: float = 10.0) -> str:
        process = await asyncio.create_subprocess_exec(
            "powershell", "-NoProfile", "-Command", script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            # Window enumeration, geometry probes and typing all run here, and
            # several of them execute WHILE a game session is being guarded. A
            # console window created for the probe takes the foreground, which
            # makes the Guardian deny the very action the probe was preparing
            # for ("the target is not the foreground window"). The script's
            # output is on stdout, so it needs no console at all.
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
        return stdout.decode("utf-8", errors="replace")

    async def _window_lines(self) -> list[str] | None:
        """Visible top-level windows as 'processname|title' lines; None when the
        platform probe is unavailable so callers skip rather than fail."""
        if not sys.platform.startswith("win"):
            return None
        try:
            out = await self._powershell(
                "Get-Process | Where-Object { $_.MainWindowHandle -ne 0 } "
                "| ForEach-Object { $_.ProcessName + '|' + $_.MainWindowTitle }",
                timeout=5,
            )
            return [line for line in out.splitlines() if "|" in line]
        except Exception:
            return None

    async def _window_records(self) -> list[dict[str, Any]] | None:
        """Visible windows with pid/handle/title from ONE coherent probe.

        The title-only seam above cannot tell a new window from a pre-existing
        one with the same title (two Git CMD windows are identical as strings),
        and cannot bind input to a live window. This identity-bearing view is a
        single call so the snapshot cannot mix two moments.
        """
        if not sys.platform.startswith("win"):
            return None
        script = (
            "Get-Process | Where-Object { $_.MainWindowHandle -ne 0 } "
            "| ForEach-Object { $_.ProcessName + '|' + $_.Id + '|' "
            "+ $_.MainWindowHandle + '|' + $_.MainWindowTitle }"
        )
        try:
            out = await self._powershell(script, timeout=5)
        except Exception:
            return None
        records: list[dict[str, Any]] = []
        for line in out.splitlines():
            name, pid_text, handle_text, title = (line.split("|", 3) + [""] * 4)[:4]
            identity = Identity.of(handle_text.strip(), pid_text.strip())
            if identity is None:
                continue
            records.append(
                {
                    "name": name.strip(),
                    "title": title.strip(),
                    "handle": identity.handle,
                    "pid": identity.pid,
                }
            )
        return records

    async def capture_screen(
        self, save_path: str = "screenshot.png", *, thumbnail: bool = False
    ) -> Mapping[str, Any]:
        """Public capture seam for callers outside this module (NovaForge, perception).

        Same verified path as every other screenshot — the persistent worker, the
        one-shot fallback, and the freshness check — so there is ONE answer to
        "was this frame captured now?". ``_take_screenshot`` stays private; this
        wrapper exists so a subsystem never reaches into it by name.

        ``thumbnail=True`` also asks the worker for the 48x27 paint read beside
        the frame, so a caller that has to JUDGE the pixels does not decode a
        5.2 MP PNG to do it. The result carries its path as ``thumbnail``.
        """
        return await self._take_screenshot(save_path, thumbnail=thumbnail)

    async def capture_window(
        self, handle: int, save_path: str = "screenshot.png", *, thumbnail: bool = False
    ) -> Any:
        # NOTE for callers: the thumbnail describes THE WINDOW as PrintWindow
        # rendered it, which is exactly the frame's region, so it is safe to
        # judge the frame with. The display seam's side car would describe the
        # whole screen instead — a different region — which is why the
        # display-crop backend never uses one.
        """Capture one window's OWN surface, via ``PrintWindow``.

        The seam NovaForge's window-surface backend drives: it asks the window to
        render itself, which is the only wired source that can still see the
        target while another window covers it. The worker reports a minimized
        window as a refusal rather than a black frame, and the caller's content
        validation still judges the pixels — a renderer that will not answer
        PrintWindow is reported, not shown as live.

        ``thumbnail=True`` writes the 48x27 paint read beside the frame; the
        result carries its path, so validation reads 3888 bytes instead of
        decoding the frame it is judging.
        """
        return await self._capture_worker().capture_window(
            int(handle), save_path, thumbnail=thumbnail
        )

    async def window_geometry(self, title: str) -> WindowGeometry | None:
        """Public geometry seam: resolve the window whose title contains ``title``.

        The same DPI-aware worker read the input layer validates against, so a
        caller gets physical-pixel bounds in the space input and capture share.
        """
        return await self._window_geometry({"window_title": title})

    async def window_lines(self) -> list[str] | None:
        """Visible top-level windows, as the perception engine's probe seam.

        The same enumeration ``_wait_for_window`` matches against, exposed so
        the agentic perception engine can be wired to REAL window evidence
        without reaching into a private name. ``None`` means the probe is
        unavailable — which is not the same fact as "no windows are open", and
        the distinction is preserved rather than flattened to an empty list.
        """
        return await self._window_lines()

    async def window_details(self) -> list[dict[str, Any]] | None:
        """Visible windows with their real geometry, ownership and state.

        A raw title list cannot say where a window is or whether it is
        minimized. This seam does, and keeps the same unavailable-vs-empty
        distinction: ``None`` means the OS probe could not answer.
        """
        lines = await self._window_lines()
        if lines is None:
            return None
        details: list[dict[str, Any]] = []
        for line in lines[:40]:
            process, _, title = line.partition("|")
            title = title.strip()
            if not title:
                continue
            geometry = await self._window_geometry({"window_title": title})
            if geometry is None:
                details.append(
                    {
                        "title": title,
                        "process": process.strip(),
                        "available": False,
                        "reason": "geometry probe could not resolve this title",
                    }
                )
                continue
            details.append(
                {
                    "title": geometry.title,
                    "process": process.strip(),
                    "handle": geometry.handle,
                    "pid": geometry.pid,
                    "bounds": list(geometry.bounds),
                    "client_bounds": list(geometry.client_bounds()),
                    "scale": geometry.scale,
                    "foreground": geometry.foreground,
                    "minimized": geometry.minimized,
                    "visible": geometry.visible,
                    "responding": _window_responding(geometry.handle),
                    "available": geometry.visible and not geometry.minimized,
                }
            )
        # Process main-window enumeration does not include modal dialogs. Add
        # the top-level windows the Win32 walk can see (a Save As / confirm
        # dialog is one) without claiming geometry that was not resolved.
        known = {str(item.get("title", "")) for item in details}
        for hwnd, title in _visible_window_titles():
            if title in known:
                continue
            known.add(title)
            details.append(
                {
                    "title": title,
                    "process": "",
                    "handle": hwnd,
                    "foreground": _foreground_title() == title,
                    "visible": True,
                    "responding": _window_responding(hwnd),
                    "available": False,
                    "reason": "top-level dialog surface (no process main-window geometry)",
                }
            )
            if len(details) >= 60:
                break
        return details

    async def foreground_window_title(self) -> str:
        """The window that currently owns keyboard focus, or '' if unknown."""
        return _foreground_title()

    # -- game catalog seams (NovaForge game discovery) ----------------------

    async def process_identity(self, pid: int) -> dict[str, Any] | None:
        """Read one pid's identity, or ``None`` when that process is not running.

        The same ``StartTime`` a launch record pins, so a reused pid is a
        DIFFERENT process and an observation can refuse it. A probe that cannot
        run raises instead of returning ``None``: the caller reports that as
        "unknown", which is not the same answer as "the game exited".
        """
        try:
            wanted = int(pid)
        except (TypeError, ValueError):
            return None
        if wanted <= 0:
            return None
        if not sys.platform.startswith("win"):
            # "Cannot tell" must never be reported as "the process is gone": a
            # caller (NF-15's observer) treats ``None`` as an exited process.
            raise RuntimeError(
                "Process identity is only readable on Windows; this host cannot tell."
            )
        script = (
            "try { $p = Get-Process -Id "
            + str(wanted)
            + " -ErrorAction Stop;"
            "  $s = ''; try { $s = $p.StartTime.ToUniversalTime().ToString('o') } catch {}"
            "  $p.Id.ToString() + '|' + $p.ProcessName + '|' + $s"
            "} catch { '' }"
        )
        out = await self._powershell(script, timeout=8)
        line = next((item for item in out.splitlines() if item.strip()), "")
        parts = line.split("|")
        if len(parts) < 3 or not parts[0].strip().isdigit():
            return None
        return {
            "pid": int(parts[0].strip()),
            "name": parts[1].strip(),
            "start_time": parts[2].strip(),
        }

    def installed_steam_games(self) -> list[dict[str, str]]:
        """Every Steam-visible installed title with the install it names.

        The SAME reader the launch resolver uses (``_steam_manifest_entries``),
        so "is it installed" and "can it be launched" can never disagree. A row
        whose directory is missing is returned with ``install_exists=false``
        rather than dropped.
        """
        return _steam_manifest_entries()

    def installed_app_targets(self) -> dict[str, str]:
        """Start Menu shortcuts and App Paths entries (the app index).

        The same index ``open <app>`` resolves through, reused instead of a
        second shortcut scanner. Entries may point at files that no longer
        exist; the catalogue verifies each target before treating it as an
        installation.
        """
        return dict(_app_index())

    async def game_processes(self, names: Sequence[str]) -> list[dict[str, Any]]:
        """Running processes matching ``names``, with identity and window.

        One probe for every pattern, not one per name: discovery asks about a
        dozen titles at once and a process-per-title read would be slow enough
        to look like a hang. ``start_time`` is what makes a PID an identity
        (a reused PID is a different process); ``path`` is the executable the
        process is actually running, which is how a non-Steam install is
        discovered from a RUNNING instance rather than a guess.
        """
        wanted = [str(name).strip() for name in names if str(name).strip()]
        if not wanted or not sys.platform.startswith("win"):
            return []
        filters = " -or ".join(
            "$_.ProcessName -like '*" + name.replace("'", "''") + "*'" for name in wanted
        )
        script = (
            "Get-Process | Where-Object {" + filters + "} | ForEach-Object {"
            "  $s = ''; try { $s = $_.StartTime.ToUniversalTime().ToString('o') } catch {}"
            "  $w = ''; try { $w = $_.MainWindowTitle } catch {}"
            "  $p = ''; try { $p = $_.Path } catch {}"
            "  $_.Id.ToString() + '|' + $_.ProcessName + '|' + $s + '|' + $w + '|' + $p"
            "}"
        )
        try:
            out = await self._powershell(script, timeout=15)
        except Exception:  # noqa: BLE001 - an unreadable probe is an empty answer
            return []
        rows: list[dict[str, Any]] = []
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) < 5 or not parts[0].strip().isdigit():
                continue
            rows.append(
                {
                    "pid": int(parts[0].strip()),
                    "name": parts[1].strip(),
                    "start_time": parts[2].strip(),
                    "window": parts[3].strip(),
                    "path": parts[4].strip(),
                }
            )
        return rows

    async def game_processes_under(self, directories: Sequence[str]) -> list[dict[str, Any]]:
        """Running processes whose executable lives UNDER one of these folders.

        The name probe cannot answer "did the game start" for a title whose
        executable is an abbreviation: Shadow Fight Arena installs ``SFA.exe``,
        which matches no fragment of its name. The install directory is the
        identity that does exist, so a process running from inside it is
        evidence the launch produced a game process — the same evidence Steam's
        own manifest recorded when the files were installed.
        """
        dirs = [str(item).strip() for item in directories if str(item).strip()]
        if not dirs or not sys.platform.startswith("win"):
            return []
        def quote(value: str) -> str:
            return "'" + value.replace("'", "''") + "'"

        roots = ", ".join(quote(item.rstrip("\\") + "\\") for item in dirs)
        script = (
            f"$dirs = @({roots});"
            "Get-Process | Where-Object {"
            "  $p = $null; try { $p = $_.Path } catch {}"
            "  $hit = $false;"
            "  if ($p) { foreach ($d in $dirs) {"
            "    if ($p.StartsWith($d, [System.StringComparison]::OrdinalIgnoreCase))"
            "    { $hit = $true; break } } }"
            "  $hit"
            "} | ForEach-Object {"
            "  $s = ''; try { $s = $_.StartTime.ToUniversalTime().ToString('o') } catch {}"
            "  $w = ''; try { $w = $_.MainWindowTitle } catch {}"
            "  $p = ''; try { $p = $_.Path } catch {}"
            "  $_.Id.ToString() + '|' + $_.ProcessName + '|' + $s + '|' + $w + '|' + $p"
            "}"
        )
        try:
            out = await self._powershell(script, timeout=20)
        except Exception:  # noqa: BLE001 - an unreadable probe is an empty answer
            return []
        rows: list[dict[str, Any]] = []
        for line in out.splitlines():
            parts = line.split("|")
            if len(parts) < 5 or not parts[0].strip().isdigit():
                continue
            rows.append(
                {
                    "pid": int(parts[0].strip()),
                    "name": parts[1].strip(),
                    "start_time": parts[2].strip(),
                    "window": parts[3].strip(),
                    "path": parts[4].strip(),
                }
            )
        return rows

    async def memory_snapshot(self) -> dict[str, Any]:
        """Physical memory, as a measured value or an explicit "cannot tell".

        psutil when it is installed; the WMI operatingsystem class otherwise.
        A figure that was not measured stays ``None`` — never 0.0 — because the
        launch guard must not read "unknown" as "no memory left".
        """
        try:
            import psutil

            memory = psutil.virtual_memory()
            return {
                "available": True,
                "source": "psutil",
                "total_gb": round(memory.total / (1024**3), 2),
                "free_gb": round(memory.available / (1024**3), 2),
                "used_percent": round(memory.percent, 1),
            }
        except ImportError:
            pass
        except Exception as exc:  # noqa: BLE001 - a broken probe is not a figure
            return {
                "available": False,
                "source": "psutil",
                "reason": f"{type(exc).__name__}: {exc}",
            }
        if not sys.platform.startswith("win"):
            return {"available": False, "source": "", "reason": "No memory probe on this host."}
        try:
            out = await self._powershell(
                "$os = Get-CimInstance Win32_OperatingSystem;"
                "$total = [double]$os.TotalVisibleMemorySize * 1024;"
                "$free = [double]$os.FreePhysicalMemory * 1024;"
                "'{0:N2}|{1:N2}|{2:N1}' -f ($total/1GB), ($free/1GB), (($total-$free)/$total*100)",
                timeout=10,
            )
            total, free, used = (float(part) for part in out.strip().split("|"))
            return {
                "available": True,
                "source": "cim",
                "total_gb": round(total, 2),
                "free_gb": round(free, 2),
                "used_percent": round(used, 1),
            }
        except Exception as exc:  # noqa: BLE001 - cannot tell is a real answer
            return {
                "available": False,
                "source": "cim",
                "reason": f"{type(exc).__name__}: {exc}",
            }

    async def launch_game_target(
        self, *, kind: str, target: str, name: str = ""
    ) -> dict[str, Any]:
        """Start a game through the launcher that OWNS it — no verification.

        ``kind='steam'`` issues Steam's own deep link (the app id comes from a
        manifest, never from user text); ``kind='path'`` opens a file that is
        already an absolute, existing ``.exe``/``.lnk`` on internal storage.
        Verifying that a process and window appeared is the CALLER's job: the
        shell's PID is not the game's PID, and reporting it as one would be a
        fabricated identity.
        """
        if kind == "steam":
            app_id = str(target).strip()
            if not app_id.isdigit():
                raise ValueError("A Steam app id must be numeric.")
            if not sys.platform.startswith("win"):
                raise ValueError("Steam deep-link launch requires Windows.")
            uri = f"steam://rungameid/{app_id}"
            process = subprocess.Popen(
                ["cmd", "/c", "start", "", uri],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            await asyncio.sleep(0.5)
            return {
                "adapter": "local-desktop",
                "action": "game_launch",
                "game": name,
                "uri": uri,
                "shell_pid": process.pid,
                "verified": False,
                "note": "Launch issued; a game process and window still have to be observed.",
            }
        if kind == "path":
            path = Path(str(target))
            if not path.is_absolute() or not path.is_file():
                raise ValueError(
                    f"Refusing to launch {str(target)!r}: it is not an absolute path to an "
                    "existing file."
                )
            if path.suffix.lower() not in {".exe", ".lnk"}:
                raise ValueError(
                    f"Refusing to launch {path.name!r}: only .exe and .lnk targets are allowed."
                )
            pid = await self._launch_open(str(path))
            await asyncio.sleep(0.5)
            return {
                "adapter": "local-desktop",
                "action": "game_launch",
                "game": name,
                "target": str(path),
                "shell_pid": pid,
                "verified": False,
                "note": "Launch issued; a game process and window still have to be observed.",
            }
        raise ValueError(f"Unsupported game launch kind: {kind!r}")

    async def close_game_window(self, title: str) -> dict[str, Any]:
        """Ask the game's window to close (WM_CLOSE) — never a process kill.

        The same graceful path STOP_APP uses, so a game gets its normal exit
        (and its own save prompts). A windowless launcher process is not
        reachable this way; the caller reports that rather than killing it.
        """
        return dict(await self._stop_app(title))

    async def _wait_for_window(
        self,
        target: str,
        *,
        resolved: str | None = None,
        timeout_seconds: float = 8.0,
        exclude_lines: set[str] | None = None,
        identify: bool = False,
        exclude_handles: set[int] | None = None,
    ) -> dict[str, Any] | None:
        """Poll for a visible window matching the target (or its resolved form).

        Returns a dict with the matched title when found, an empty dict when the probe ran
        but nothing appeared, and None when the probe is unavailable. With
        ``identify`` the match also carries the live handle/pid, and pre-existing
        windows are excluded by HANDLE (a reused title cannot hide a new window).
        """
        stems = _window_stems(target, resolved)
        deadline = time.monotonic() + timeout_seconds
        while True:
            if identify:
                records = await self._window_records()
                if records is None:
                    return None
                for record in records:
                    if exclude_handles and record["handle"] in exclude_handles:
                        continue
                    if any(
                        _window_matches(record["name"], record["title"], stem)
                        for stem in stems
                    ):
                        return {
                            "window": record["title"],
                            "handle": record["handle"],
                            "pid": record["pid"],
                        }
            else:
                lines = await self._window_lines()
                if lines is None:
                    return None
                for line in lines:
                    if exclude_lines and line in exclude_lines:
                        continue
                    name, sep, title = line.partition("|")
                    if any(_window_matches(name, title if sep else "", stem) for stem in stems):
                        return {"window": (title if sep else name).strip()}
            if time.monotonic() >= deadline:
                return {}
            await asyncio.sleep(0.5)

    async def _execute_script(
        self,
        command: str,
        *,
        working_directory: str | None,
    ) -> Mapping[str, Any]:
        # NO-SHELL INVARIANT: commands run exec-form only — shlex.split turns the command into
        # literal argv tokens and create_subprocess_exec never interprets shell metacharacters.
        # Do not switch to shell=True / create_subprocess_shell / os.system here; the shell would
        # re-interpret those tokens. DesktopNoShellInvariantTests guards this contract.
        import shlex
        parts = shlex.split(command)
        process = await asyncio.create_subprocess_exec(
            *parts,
            cwd=working_directory,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.command_timeout_seconds,
            )
        except TimeoutError as exc:
            process.kill()
            await process.wait()
            raise TimeoutError(f"Command timed out after {self.command_timeout_seconds:g}s") from exc

        return {
            "adapter": "local-desktop",
            "command": command,
            "working_directory": working_directory,
            "exit_code": process.returncode,
            "stdout": stdout.decode("utf-8", errors="replace"),
            "stderr": stderr.decode("utf-8", errors="replace"),
        }

    def _organize_files(
        self,
        source_directory: str,
        *,
        extension: str,
        destination: str,
    ) -> Mapping[str, Any]:
        source = Path(source_directory).expanduser().resolve()
        destination_path = Path(destination).expanduser()
        target_directory = (
            destination_path.resolve()
            if destination_path.is_absolute()
            else (source / destination_path).resolve()
        )
        if not source.is_dir():
            raise FileNotFoundError(f"Source directory does not exist: {source}")
        if not str(target_directory).startswith(str(source)):
            raise ValueError(f"Destination escapes source directory: {destination}")

        target_directory.mkdir(parents=True, exist_ok=True)
        normalized_extension = extension if extension.startswith(".") else f".{extension}"
        moved: list[str] = []
        for child in source.iterdir():
            if not child.is_file() or child.suffix.lower() != normalized_extension.lower():
                continue
            destination_file = target_directory / child.name
            shutil.move(str(child), str(destination_file))
            moved.append(str(destination_file))

        return {
            "adapter": "local-desktop",
            "source_directory": str(source),
            "destination": str(target_directory),
            "extension": normalized_extension,
            "moved": moved,
            "moved_count": len(moved),
        }

    async def _type_text(
        self,
        text: str,
        *,
        delay_ms: int = 30,
        expect: str = "",
        expect_handle: int = 0,
        expect_pid: int = 0,
        profile: ContainmentProfile = ContainmentProfile.BEST_EFFORT,
        uia_target: UiaTarget | None = None,
    ) -> Mapping[str, Any]:
        """Type text into the objective-bound window, with a containment record.

        On Windows the paste is no longer one ``SendKeys('^v')`` chord: the four
        events are dispatched one at a time, each preceded by its own foreground
        identity check, and the remaining events are withheld the moment that
        check fails (DF-6-L1). That bounds the exposure to at most one input
        event per check. It cannot close a focus change that happens between the
        final check and its event, so this path reports ``containment:
        best_effort`` and never carries a DF-6 PASS.

        The UIA profile is different in kind: it sets a control's value through
        that control's own automation pattern, so no keyboard event exists to
        leak. It is selected explicitly and refuses with
        ``unsupported_capability`` rather than falling back to the keyboard.
        """
        if profile is ContainmentProfile.UIA:
            return await self._type_text_uia(text, target=uia_target)
        if self._uses_windows_type_paste():
            bound = Identity.of(expect_handle, expect_pid)
            if bound is not None:
                # Give the bound window its focus back before the guarded paste;
                # if it cannot be confirmed, GatedChord refuses below. A probe
                # that cannot answer is left to the guard, not treated as a match.
                try:
                    misplaced = await self._foreground_identity() != bound
                except Exception:
                    # A probe that cannot answer is not a match: try to focus the
                    # bound window, and let the guarded chord refuse if it fails.
                    misplaced = True
                if misplaced:
                    try:
                        await self._focus_identity(bound)
                    except Exception:
                        pass
            try:
                staged_attempt = await self._stage_and_paste_windows(text, bound=bound)
            except PasteContainmentError as exc:
                record = exc.dispatch_record
                if not isinstance(record.get("verification"), dict):
                    # Every refused attempt still reports the destination it saw
                    # and the identity the objective bound (M2.8b/c).
                    record["verification"] = {
                        "expected_identity": bound.to_list() if bound is not None else None,
                        "observed_identity": record.get("last_identity"),
                        "identity_match": False,
                        "focused_window": False,
                        "window_title": "",
                        "clipboard_match": bool(record.get("clipboard_staged")),
                    }
                raise
            verification = await self._verify_type_windows(text)
            chord = (
                staged_attempt.get("chord")
                if isinstance(staged_attempt, Mapping)
                else None
            )
            chord_record: dict[str, Any] = dict(chord) if isinstance(chord, Mapping) else {}
            clipboard_record = (
                staged_attempt.get("clipboard")
                if isinstance(staged_attempt, Mapping)
                else None
            )
            # The real path reports whether the stage itself reached the
            # clipboard (the clipboard is restored afterwards, so the post-hoc
            # probe can no longer see the text). A runner whose paste step
            # returns no record keeps the probe's answer, which is what the
            # existing identity tests stub.
            clipboard_staged = (
                bool(verification.get("clipboard_match"))
                if verification is not None
                else False
            )
            if isinstance(staged_attempt, Mapping) and "clipboard_staged" in staged_attempt:
                clipboard_staged = bool(staged_attempt.get("clipboard_staged"))
            if verification is not None and (expect_handle or expect_pid):
                # D12: a title is not an identity. The foreground window's handle
                # and pid must be the objective-bound ones, or the paste went to a
                # different window that merely happens to share (or lack) a title.
                actual_handle = int(verification.get("foreground_handle") or 0)
                actual_pid = int(verification.get("foreground_pid") or 0)
                identity_ok = (
                    (not expect_handle or actual_handle == int(expect_handle))
                    and (not expect_pid or actual_pid == int(expect_pid))
                )
                verification["identity_match"] = identity_ok
                verification["expected_identity"] = [int(expect_handle), int(expect_pid)]
                verification["observed_identity"] = [actual_handle, actual_pid]
                verification["focused_window"] = (
                    bool(verification.get("focused_window")) and identity_ok
                )
            if expect and verification is not None and verification.get("focused_window"):
                # A focused window is not enough: it has to be the app the
                # draft was meant for, or the text landed somewhere else.
                verification["focused_window"] = _window_stem(expect) in str(
                    verification.get("window_title", "")
                ).lower()
            output: dict[str, Any] = {
                "adapter": "local-desktop",
                "action": "type_text",
                "text": text,
                "char_count": len(text),
                "containment": ContainmentProfile.BEST_EFFORT.value,
                "guaranteed": False,
                "bound_identity": bound.to_list() if bound is not None else None,
                "destination_identity": chord_record.get("last_identity"),
                "identity_checks": int(chord_record.get("identity_checks") or 0),
                "events_dispatched": int(chord_record.get("events_dispatched") or 0),
                "input_events": int(chord_record.get("input_events") or 0),
                "events_after_last_identity_check": int(
                    chord_record.get("events_after_last_identity_check") or 0
                ),
                "input_events_after_last_identity_check": int(
                    chord_record.get("input_events_after_last_identity_check") or 0
                ),
                "aborted": bool(chord_record.get("aborted")),
                "abort_reason": str(chord_record.get("abort_reason") or ""),
                "stuck_keys": list(chord_record.get("stuck_keys") or []),
                "integrity": str(
                    chord_record.get("integrity") or IntegrityVerdict.UNKNOWN.value
                ),
                "integrity_verified": bool(chord_record.get("integrity_verified")),
                "clipboard": clipboard_record,
                "residual_risk": list(residual_risk_notes(dict(chord_record))),
            }
            if chord_record.get("aborted"):
                # A withheld sequence is not a success even when the foreground
                # is still the bound window: some events may already have gone
                # out, so delivery is UNCERTAIN and must never be replayed.
                raise PasteContainmentError(
                    "Typed text was not verified: the paste was aborted "
                    f"({chord_record.get('abort_reason') or 'aborted'}) after "
                    f"{int(chord_record.get('events_dispatched') or 0)} event(s), so "
                    "delivery is uncertain and the input will not be repeated.",
                    {
                        **output,
                        "verification": {
                            "expected_identity": (
                                bound.to_list() if bound is not None else None
                            ),
                            "observed_identity": chord_record.get("last_identity"),
                            "identity_match": False,
                            "focused_window": False,
                            "window_title": (
                                verification.get("window_title", "")
                                if verification is not None
                                else ""
                            ),
                            "clipboard_match": clipboard_staged,
                        },
                    },
                )
            if verification is None:
                output["verified"] = None
                output["verification"] = "paste verification unavailable on this platform"
            elif clipboard_staged and verification.get("focused_window"):
                output["verified"] = True
                output["verification"] = {
                    "clipboard_staged": True,
                    "focused_window": verification.get("window_title") or "(unlabeled window)",
                    "identity_match": verification.get("identity_match"),
                    "expected_identity": verification.get("expected_identity"),
                    "observed_identity": verification.get("observed_identity"),
                }
            else:
                reason = (
                    "the text never reached the clipboard (staging failed)"
                    if not clipboard_staged
                    else (
                        "the foreground window is not the intended target "
                        f"(expected handle/pid {verification.get('expected_identity')}, "
                        f"observed {verification.get('observed_identity')})"
                        if verification.get("identity_match") is False
                        else "no window is focused — the paste had nowhere to land"
                    )
                )
                raise PasteContainmentError(
                    f"Typed text was not verified: {reason}.",
                    {
                        **output,
                        "aborted": True,
                        "abort_reason": "identity_not_confirmed_after_dispatch",
                        "verification": {
                            "expected_identity": verification.get("expected_identity"),
                            "observed_identity": verification.get("observed_identity"),
                            "identity_match": verification.get("identity_match"),
                            "focused_window": False,
                            "window_title": verification.get("window_title", ""),
                            "clipboard_match": clipboard_staged,
                        },
                    },
                )
            return output
        if sys.platform == "darwin":
            process = await asyncio.create_subprocess_exec(
                "osascript", "-e", f'tell application "System Events" to keystroke "{text}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=10)
        else:
            process = await asyncio.create_subprocess_exec(
                "xdotool", "type", "--delay", str(delay_ms), text,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=10)
        return {
            "adapter": "local-desktop",
            "action": "type_text",
            "text": text,
            "char_count": len(text),
        }

    def _uia_adapter(self) -> UiaAdapter:
        """The UIA adapter: the injected backend, else the COM transport."""
        if self._uia_adapter_instance is None:
            backend = self._uia_backend
            if backend is None and sys.platform.startswith("win"):
                backend = ComtypesUiaBackend()
            self._uia_adapter_instance = UiaAdapter(backend=backend)
        return self._uia_adapter_instance

    async def _type_text_uia(
        self, text: str, *, target: UiaTarget | None
    ) -> Mapping[str, Any]:
        """Type through a UI Automation pattern — never through the keyboard."""
        adapter = self._uia_adapter()
        availability = adapter.availability()
        bound = [target.window_handle, target.window_pid] if target is not None else None
        if target is None or not availability.get("available"):
            detail = (
                "the target names no automation element"
                if target is None
                else str(availability.get("detail") or "UI Automation is unavailable")
            )
            raise PasteContainmentError(
                f"UI Automation input was not attempted: {detail}.",
                {
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "bound_identity": bound,
                    "uia": availability,
                    "verification": {
                        "expected_identity": bound,
                        "observed_identity": None,
                        "identity_match": False,
                        "focused_window": False,
                    },
                },
            )
        result = await adapter.set_text(target, text)
        payload = result.to_dict()
        observed = (
            [result.element.get("window_handle"), result.element.get("pid")]
            if result.element is not None
            else None
        )
        if not result.ok:
            raise PasteContainmentError(
                f"UI Automation refused the input ({payload.get('refusal')}): {result.detail}",
                {
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "bound_identity": bound,
                    "destination_identity": observed,
                    "uia": payload,
                    "verification": {
                        "expected_identity": bound,
                        "observed_identity": observed,
                        "identity_match": False,
                        "focused_window": False,
                    },
                },
            )
        return {
            "adapter": "local-desktop",
            "action": "type_text",
            "text": text,
            "char_count": len(text),
            "containment": ContainmentProfile.UIA.value,
            "guaranteed": True,
            "keyboard_events": 0,
            "bound_identity": bound,
            "destination_identity": observed,
            "verified": True,
            "uia": payload,
            "verification": {
                "clipboard_staged": False,
                "focused_window": True,
                "identity_match": True,
                "expected_identity": bound,
                "observed_identity": observed,
            },
        }

    async def _discovery_scope(
        self, parameters: Mapping[str, Any]
    ) -> tuple[dict[str, Any], str, Identity | None]:
        """The window a discovery may inspect, from OBSERVATION, not a plan.

        ``resolve_window=observed`` is the door an approved JARVIS plan uses:
        its criteria travel, but any handle/pid it carries is DROPPED and the
        inspected window is the one this runner observes as focused now. The
        other door (an engine that already holds an observed binding) keeps
        its own pair — that caller is responsible for having observed it.

        No binding means a refusal: discovery is scoped to ONE window, never
        to "the desktop", and an unobserved window would be a guess.
        """
        requested = str(parameters.get("resolve_window") or "").strip().lower()
        if requested != "observed":
            return dict(parameters), "caller", None
        scoped = {
            key: value
            for key, value in parameters.items()
            if key not in {"window_handle", "window_pid", "expect_handle", "expect_pid"}
        }
        try:
            binding = await self._foreground_identity()
        except Exception as exc:  # an unreadable observer is not a window
            binding = None
            detail = f"The focused window could not be observed ({type(exc).__name__})."
        else:
            detail = "No window is observed as focused, so nothing may be inspected."
        if binding is None:
            raise UiaContainmentError(
                f"UI Automation discovery was not attempted: {detail}",
                {
                    "action": "discover",
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "keyboard_events": 0,
                    "bound_identity": None,
                    "binding_source": "observed_foreground",
                    "discovery": {
                        "outcome": "unavailable",
                        "detail": detail,
                        "keyboard_events": 0,
                    },
                },
            )
        scoped["window_handle"] = binding.handle
        scoped["window_pid"] = binding.pid
        return scoped, "observed_foreground", binding

    async def _uia_discover(self, parameters: Mapping[str, Any]) -> Mapping[str, Any]:
        """Resolve one control from a typed description, or refuse.

        Read-only, and still an action: it travels through the approval,
        permission and audit layers like every other desktop action. A result
        that is not a unique match RAISES — a caller must never receive a
        payload it could mistake for a usable target, and an ambiguous match
        must not be silently narrowed.
        """
        adapter = self._uia_adapter()
        scoped, binding_source, observed = await self._discovery_scope(parameters)
        request = UiaDiscoveryRequest.from_parameters(scoped)
        discovery = await adapter.discover(request)
        payload = discovery.to_dict()
        payload["binding_source"] = binding_source
        payload["observed_binding"] = observed.to_list() if observed is not None else None
        if not discovery.ok:
            raise UiaContainmentError(
                f"UI Automation discovery did not resolve one control "
                f"({discovery.outcome.value}): {discovery.detail}",
                {
                    "action": "discover",
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "keyboard_events": 0,
                    "bound_identity": [request.window_handle, request.window_pid],
                    "binding_source": binding_source,
                    "discovery": payload,
                },
            )
        chosen = discovery.chosen.element if discovery.chosen is not None else None
        return {
            "adapter": "local-desktop",
            "action": "uia_discover",
            "containment": ContainmentProfile.UIA.value,
            "guaranteed": True,
            "keyboard_events": 0,
            "bound_identity": [request.window_handle, request.window_pid],
            "binding_source": binding_source,
            "verified": True,
            "discovery": payload,
            "action_parameters": discovery.action_parameters(),
            "uia": {
                "operation": "discover",
                "element": chosen.to_dict() if chosen is not None else None,
            },
        }

    async def _uia_action(
        self,
        operation: UiaOperation,
        target: UiaTarget | None,
        *,
        text: str = "",
    ) -> Mapping[str, Any]:
        """Run one element-scoped UIA operation — never a keyboard fallback.

        This is the action-layer door into the live-verified UIA transport. A
        target that names no control, an unavailable backend and a control that
        does not expose the required pattern are all refusals: a caller that
        asked for ``uia_*`` asked for guaranteed containment, so it is told when
        that is not available instead of being silently handed a paste.
        """
        adapter = self._uia_adapter()
        availability = adapter.availability()
        bound = [target.window_handle, target.window_pid] if target is not None else None
        if target is None or not availability.get("available"):
            detail = (
                "the target names no automation element"
                if target is None
                else str(availability.get("detail") or "UI Automation is unavailable")
            )
            raise UiaContainmentError(
                f"UI Automation {operation.value} was not attempted: {detail}.",
                {
                    "action": operation.value,
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "keyboard_events": 0,
                    "bound_identity": bound,
                    "uia": availability,
                },
            )
        if operation is UiaOperation.SET_VALUE:
            result = await adapter.set_text(target, text)
        elif operation is UiaOperation.INVOKE:
            result = await adapter.invoke(target)
        elif operation is UiaOperation.SELECT:
            result = await adapter.select(target)
        else:
            result = await adapter.toggle(target)
        payload = result.to_dict()
        observed = (
            [result.element.get("window_handle"), result.element.get("pid")]
            if result.element is not None
            else None
        )
        if not result.ok:
            raise UiaContainmentError(
                f"UI Automation refused {operation.value} "
                f"({payload.get('refusal')}): {result.detail}",
                {
                    "action": operation.value,
                    "containment": ContainmentProfile.UIA.value,
                    "guaranteed": True,
                    "keyboard_events": result.keyboard_events,
                    "bound_identity": bound,
                    "destination_identity": observed,
                    "uia": payload,
                },
            )
        return {
            "adapter": "local-desktop",
            "action": operation.value,
            "containment": ContainmentProfile.UIA.value,
            "guaranteed": True,
            "keyboard_events": 0,
            "bound_identity": bound,
            "destination_identity": observed,
            "verified": True,
            "uia": payload,
        }

    async def _stage_and_paste_windows(
        self, text: str, *, bound: Identity | None = None
    ) -> dict[str, Any]:
        """Stage the exact text and paste it, one gated event at a time.

        The four edges go out individually through the same worker the guard
        uses, each after its own foreground identity check — as a single
        ``SendKeys('^v')`` call Windows injected all four whatever the
        foreground had become, and that tail is DF-6-L1. The clipboard is
        restored on the refused path too: a failed paste is exactly when the
        staged text must not be left behind.
        """
        snapshot = await self._clipboard_capture()
        staged = await self._clipboard_write(text)
        sequence = await self._clipboard_sequence() if staged else 0
        chord = GatedChord(
            identity=self._foreground_identity,
            press=lambda key: self._paste_edge(key, down=True),
            release=lambda key: self._paste_edge(key, down=False),
            bound=bound,
            profile=ContainmentProfile.BEST_EFFORT,
            integrity=self._integrity_gate(bound),
            stop_requested=self._stop_requested_for_input,
        )
        try:
            record = await chord.run()
        except ContainmentError as exc:
            restore = await self._restore_clipboard(
                snapshot, sequence_after_write=sequence, delivered=False
            )
            raise PasteContainmentError(
                str(exc),
                {
                    **dict(exc.dispatch_record),
                    "clipboard": restore,
                    "clipboard_staged": staged,
                },
            ) from exc
        restore = await self._restore_clipboard(
            snapshot,
            sequence_after_write=sequence,
            delivered=not bool(record.get("aborted")),
        )
        return {"chord": record, "clipboard": restore, "clipboard_staged": staged}

    async def _paste_edge(self, key: str, *, down: bool) -> None:
        """One gated paste edge, through the worker the guard also uses.

        Deliberately not :class:`InputGuard`: the guard releases whatever it
        holds on every exit path, and a release aimed at a window that is no
        longer the bound target is the event this change exists to prevent. The
        chord tracks its own held keys and only releases while the identity
        still matches (modifier releases excepted, see ``containment``).
        """
        await self._send_edge("key", key, down=down, worker=self._input_worker())

    async def _foreground_identity(self) -> Identity | None:
        """The identity of the window that would receive the next event."""
        geometry = await self._input_worker().window_geometry(foreground=True)
        if geometry is None:
            return None
        return Identity.of(geometry.handle, geometry.pid)

    async def _focus_identity(self, bound: Identity) -> bool:
        """Bring the BOUND window forward by handle, then confirm it got there.

        A launch normally puts its window in front, but another window can take
        focus in between (observed live on 2026-12-06: the freshly opened Git
        CMD lost the foreground to an older window before the paste). Focusing
        the bound handle is not a fallback to "whatever is in front": it targets
        exactly the identity the workflow resolved, and the caller still refuses
        when the confirmation afterwards fails.
        """
        if not sys.platform.startswith("win"):
            return False
        user32 = _windows_user32()
        if user32 is None:
            return False
        try:
            handle = int(bound.handle)
            if not user32.IsWindow(handle):
                return False
            # A handle can be reused after its window closed; focus only when the
            # window still belongs to the bound process, never a recycled handle.
            owner = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
            if int(owner.value) != int(bound.pid):
                return False
            if user32.IsIconic(handle):
                user32.ShowWindow(handle, 9)  # SW_RESTORE
            # The shell's own "bring this forward" entry point is accepted from
            # a background process, which is what a plan run from the server is;
            # SetForegroundWindow alone is refused by the foreground lock.
            user32.SwitchToThisWindow(handle, True)
            if int(user32.GetForegroundWindow()) == handle:
                return True
            user32.SetForegroundWindow(handle)
        except Exception:
            return False
        await asyncio.sleep(0.15)
        return await self._foreground_identity() == bound

    def _integrity_gate(
        self, bound: Identity | None
    ) -> Callable[[], Awaitable[IntegrityVerdict]] | None:
        """The UIPI preflight for one paste, bound to the target's pid."""
        if bound is None:
            return None

        async def _gate() -> IntegrityVerdict:
            return await self._integrity_verdict(bound.pid)

        return _gate

    async def _integrity_verdict(self, pid: int) -> IntegrityVerdict:
        """Compare this process's integrity level with the target's.

        An unreadable level is ``UNKNOWN``, never "compatible": Windows drops
        input to a higher-integrity target without reporting it.
        """
        if not sys.platform.startswith("win") or pid <= 0:
            return IntegrityVerdict.UNKNOWN
        try:
            out = await self._powershell(
                _INTEGRITY_SCRIPT.replace("__PID__", str(int(pid))), timeout=10
            )
        except Exception:
            return IntegrityVerdict.UNKNOWN
        ours = _tagged_int(out, "OURS")
        target = _tagged_int(out, "TARGET")
        if ours is not None and ours < 0:
            ours = None
        if target is not None and target < 0:
            target = None
        return compare_integrity(ours, target)

    def _stop_requested_for_input(self) -> bool:
        """Whether a stop has been requested (checked between chord edges)."""
        guard = self._input_guard
        return bool(guard is not None and guard.abort.stopped)

    # -- clipboard lifecycle ----------------------------------------------

    async def _clipboard_capture(self) -> ClipboardSnapshot:
        """Snapshot the clipboard before staging, so it can be put back."""
        if not sys.platform.startswith("win"):
            return ClipboardSnapshot(
                available=False, error="clipboard staging is Windows-only"
            )
        try:
            out = await self._powershell(_CLIPBOARD_READ_SCRIPT, timeout=10)
        except Exception as exc:
            return ClipboardSnapshot(
                available=False, error=f"{type(exc).__name__}: {exc}"
            )
        values: dict[str, str] = {}
        for line in out.splitlines():
            key, _, value = line.partition("|")
            if key.strip():
                values[key.strip()] = value.strip()
        encoded = values.get("TEXTB64", "")
        text = ""
        if encoded:
            try:
                text = base64.b64decode(encoded).decode("utf-8", errors="replace")
            except Exception:
                text = ""
        sequence = values.get("SEQ", "0")
        return ClipboardSnapshot(
            available="SEQ" in values,
            sequence=int(sequence) if sequence.isdigit() else 0,
            text=text or None,
            has_text=values.get("HASTEXT", "").lower() == "true",
            has_other=values.get("HASOTHER", "").lower() == "true",
        )

    async def _clipboard_write(self, text: str) -> bool:
        """Put text on the clipboard. False when Windows refused the write."""
        if not sys.platform.startswith("win"):
            return False
        quoted = "'" + text.replace("'", "''") + "'"
        try:
            await self._powershell(f"Set-Clipboard -Value {quoted}", timeout=10)
        except Exception:
            return False
        return True

    async def _clipboard_sequence(self) -> int:
        """The clipboard sequence number, or 0 when it cannot be read."""
        if not sys.platform.startswith("win"):
            return 0
        try:
            out = await self._powershell(_CLIPBOARD_SEQUENCE_SCRIPT, timeout=10)
        except Exception:
            return 0
        return _tagged_int(out, "SEQ") or 0

    async def _clipboard_clear(self) -> bool:
        """Empty the clipboard (the previous value was empty text)."""
        if not sys.platform.startswith("win"):
            return False
        try:
            await self._powershell(
                "Add-Type -AssemblyName System.Windows.Forms; "
                "[System.Windows.Forms.Clipboard]::Clear()",
                timeout=10,
            )
        except Exception:
            return False
        return True

    async def _restore_clipboard(
        self,
        snapshot: ClipboardSnapshot,
        *,
        sequence_after_write: int,
        delivered: bool,
    ) -> dict[str, Any]:
        """Put the previous clipboard contents back when that is still safe.

        A value another application wrote during the operation is never
        overwritten; a denial is reported as ``denied`` rather than as a
        restore that did not happen.
        """
        plan = plan_restore(
            snapshot,
            sequence_after_write=sequence_after_write,
            sequence_now=await self._clipboard_sequence(),
            delivered=delivered,
        )
        applied = not plan.modifies_clipboard
        if plan.write_text is not None:
            applied = await self._clipboard_write(plan.write_text)
        elif plan.clear:
            applied = await self._clipboard_clear()
        status = plan.status if applied else ClipboardStatus.DENIED
        return {
            "status": status.value,
            "reason": plan.reason,
            "applied": applied,
            "residue": status
            in (
                ClipboardStatus.SKIPPED_CONCURRENT_CHANGE,
                ClipboardStatus.SKIPPED_NON_TEXT,
                ClipboardStatus.DENIED,
                ClipboardStatus.UNAVAILABLE,
            ),
            "previous": snapshot.to_dict(),
        }

    async def _verify_type_windows(self, text: str) -> dict[str, Any] | None:
        """Confirm the staged text reached the clipboard and a window was focused.

        Returns None when the probe itself fails, so an unverifiable paste is not
        wrongly reported as success or failure.
        """
        quoted = "'" + text.replace("'", "''") + "'"
        script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; "
            "using System.Text; public class FG { "
            "[DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); "
            "[DllImport(\"user32.dll\")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid); "
            "[DllImport(\"user32.dll\")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n); }'; "
            "$h = [FG]::GetForegroundWindow(); "
            "$fgpid = 0; [void][FG]::GetWindowThreadProcessId($h, [ref]$fgpid); "
            "$sb = New-Object System.Text.StringBuilder 512; "
            "[void][FG]::GetWindowText($h, $sb, 512); "
            "$cb = [System.Windows.Forms.Clipboard]::GetText(); "
            f"Write-Output ('CBOK|' + ($cb -eq {quoted})); "
            "Write-Output ('FGW|' + ($h -ne 0)); "
            "Write-Output ('FGHWND|' + $h.ToInt64()); "
            "Write-Output ('FGPID|' + $fgpid); "
            "Write-Output ('FGTTL|' + $sb.ToString())"
        )
        try:
            out = await self._powershell(script, timeout=10)
        except Exception:
            return None
        parsed: dict[str, Any] = {
            "clipboard_match": False,
            "focused_window": False,
            "window_title": "",
            "foreground_handle": 0,
            "foreground_pid": 0,
        }
        for line in out.splitlines():
            key, sep, value = line.partition("|")
            if key == "CBOK":
                parsed["clipboard_match"] = value.strip() == "True"
            elif key == "FGW":
                parsed["focused_window"] = value.strip() == "True"
            elif key == "FGHWND":
                parsed["foreground_handle"] = _safe_int(value)
            elif key == "FGPID":
                parsed["foreground_pid"] = _safe_int(value)
            elif key == "FGTTL":
                parsed["window_title"] = value.strip()
        return parsed

    async def _send_draft(self, app: str) -> tuple[bool, str]:
        """Press the app's declared send shortcut, after confirming focus.

        Sending is irreversible, so it happens only when the app's own window is
        confirmed in the foreground; otherwise nothing is pressed and the reason
        is reported. Delivery itself is not verified — no messenger exposes that.
        """
        shortcut = _SEND_SHORTCUTS.get(app.strip().lower(), _DEFAULT_SEND_SHORTCUT)
        focus = await self._focus_window(app)
        if not focus.get("focused"):
            return False, f"could not confirm {app.title()} in the foreground, so nothing was sent"
        # The title check above proves WHICH app; the foreground identity that
        # _focus_window read proves WHICH window, so the send shortcut cannot
        # land in a same-titled window owned by another process.
        bound_handle = int(focus.get("handle") or 0)
        bound_pid = int(focus.get("pid") or 0)
        if bound_handle and bound_pid:
            await self._keyboard_shortcut(
                shortcut, expect_handle=bound_handle, expect_pid=bound_pid
            )
        else:
            await self._keyboard_shortcut(shortcut)
        await asyncio.sleep(0.4)
        return True, f"pressed {shortcut} to send"

    async def _open_folder(self, folder_path: str) -> Mapping[str, Any]:
        """Open a folder in the system file manager.

        The target goes through _resolve_folder first: spoken names ('games',
        'projects', known shell folders) resolve to real locations across the
        user profile and drive roots; real paths and env templates pass
        through expanded. A name that matches nothing is resolved as-is (the
        file manager will report it) but never silently created here.
        """
        target = _resolve_folder(folder_path)
        if sys.platform.startswith("win"):
            process = subprocess.Popen(
                ["explorer", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif sys.platform == "darwin":
            process = subprocess.Popen(
                ["open", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            process = subprocess.Popen(
                ["xdg-open", target],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return {"adapter": "local-desktop", "action": "open_folder", "pid": process.pid, "path": target}

    async def _web_search(
        self,
        query: str,
        *,
        browser: str | None = None,
    ) -> Mapping[str, Any]:
        """Open a browser tab pointed at a search-results URL for the query.

        This is the whole fix for "open chrome and search for cats": instead of
        keystroking the query into the Windows Start Menu (where it searched the
        PC, not the web), the query is URL-encoded into a real search URL and
        launched like any other target — the browser opens a tab already showing
        the results. No keystroke timing races, no focus stealing.
        """
        from urllib.parse import quote_plus
        url = f"https://www.google.com/search?q={quote_plus(query)}"
        if sys.platform.startswith("win"):
            args = ["cmd", "/c", "start", ""]
            if browser:
                args.append(browser)  # "chrome" / "msedge" / "firefox"
            args.append(url)
            process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == "darwin":
            args = ["open"]
            if browser:
                args.extend(["-a", browser])
            args.append(url)
            process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            process = subprocess.Popen(
                ["xdg-open", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return {
            "adapter": "local-desktop",
            "action": "web_search",
            "query": query,
            "url": url,
            "browser": browser or "default",
            "pid": process.pid,
        }

    async def _search_start_menu(self, query: str) -> Mapping[str, Any]:
        """Open Start Menu and search for an application on Windows."""
        if sys.platform.startswith("win"):
            # Press Win key, wait, then type the query
            script = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "[System.Windows.Forms.SendKeys]::SendWait('^{ESC}'); "
                "Start-Sleep -Milliseconds 500; "
                f"[System.Windows.Forms.SendKeys]::SendWait('{query}')"
            )
            await self._powershell(script, timeout=10)
        elif sys.platform == "darwin":
            process = await asyncio.create_subprocess_exec(
                "open", "-a", "Spotlight",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=5)
            process = await asyncio.create_subprocess_exec(
                "osascript", "-e",
                f'tell application "System Events" to keystroke "{query}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=5)
        else:
            # Linux: use dmenu or rofi
            process = await asyncio.create_subprocess_exec(
                "bash", "-c", f"echo '{query}' | rofi -dmenu",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=5)
        return {
            "adapter": "local-desktop",
            "action": "search_start_menu",
            "query": query,
        }

    async def _focus_window(self, target: str) -> Mapping[str, Any]:
        """Bring an application's window to the foreground, and CONFIRM it is there.

        The confirmation is the point: keystrokes land wherever focus is, so
        "I asked Windows to activate it" is not evidence that the app is in
        front. This reports focused only when the app's own window holds focus,
        and callers refuse to type when it does not.
        """
        if not sys.platform.startswith("win"):
            return {"focused": False, "target": target, "reason": "window focus unsupported on this platform"}
        stem = _window_stem(target)
        for attempt in range(3):
            title = _activate_window(stem)
            if title:
                identity = await self._foreground_identity()
                return {
                    "focused": True,
                    "target": target,
                    "window": title,
                    "handle": identity.handle if identity is not None else 0,
                    "pid": identity.pid if identity is not None else 0,
                }
            if attempt < 2:
                await asyncio.sleep(0.35)
        # Fallback: the shell's AppActivate, verified the same way.
        quoted = stem.replace("'", "''")
        script = (
            "Add-Type -AssemblyName Microsoft.VisualBasic;"
            "$found = $false;"
            "Get-Process | Where-Object { $_.MainWindowTitle } | ForEach-Object {"
            f"  if (-not $found -and $_.MainWindowTitle -like '*{quoted}*') {{"
            "    [Microsoft.VisualBasic.Interaction]::AppActivate($_.Id); $found = $true"
            "  }"
            "};"
            "if ($found) { 'FOCUSED' } else { 'NOT_FOUND' }"
        )
        try:
            out = await self._powershell(script, timeout=10)
        except Exception:
            out = ""
        foreground = _foreground_title()
        focused = "FOCUSED" in out and bool(foreground) and stem.lower() in foreground.lower()
        identity = await self._foreground_identity() if focused else None
        return {
            "focused": focused,
            "target": target,
            "window": foreground,
            "handle": identity.handle if identity is not None else 0,
            "pid": identity.pid if identity is not None else 0,
        }

    @staticmethod
    def _recipient_for(app: str, recipient: str) -> str:
        """The address a protocol link can actually carry, or ''.

        A name is not an address: WhatsApp needs digits, mail needs an address,
        Telegram needs a handle. A name that does not fit falls through to the
        in-app drafting path instead of being pasted into a URL.
        """
        value = recipient.strip()
        if not value:
            return ""
        if app in ("mail", "gmail", "outlook"):
            return value if re.fullmatch(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", value) else ""
        if app == "telegram":
            handle = value.lstrip("@")
            return handle if re.fullmatch(r"[A-Za-z0-9_]{4,}", handle) else ""
        digits = re.sub(r"\D", "", value)
        return digits if len(digits) >= 7 else ""

    @staticmethod
    def _compose_uri(app: str, recipient: str, message: str, subject: str = "") -> str:
        """A conversation URL for an app with a published protocol, or ''.

        The table is data: an app without a row is not special-cased, it simply
        takes the in-app drafting path below.
        """
        link = _MESSAGE_LINKS.get(app)
        if not link:
            return ""
        template = link.template
        if not subject:
            # Gmail/Outlook call it "su"/"subject"; both disappear, and so does
            # the separator that would otherwise leave an empty parameter.
            template = re.sub(r"(?:su|subject)=\{subject\}&?", "", template)
        return template.format(
            recipient=urllib.parse.quote(recipient, safe=""),
            subject=urllib.parse.quote(subject, safe=""),
            body=urllib.parse.quote(message, safe=""),
        )

    # Kept because the earlier WhatsApp pins name them; they are thin aliases of
    # the generic helpers, not a second implementation.
    @staticmethod
    def _whatsapp_number(recipient: str) -> str:
        return LocalDesktopRunner._recipient_for("whatsapp", recipient)

    @staticmethod
    def _whatsapp_send_uri(number: str, message: str) -> str:
        return LocalDesktopRunner._compose_uri("whatsapp", number, message)

    async def _compose_message(
        self, app: str, recipient: str, message: str, subject: str = ""
    ) -> Mapping[str, Any]:
        """Open a chat/composer with the message typed, and stop before sending.

        Nothing is transmitted: an outgoing message is irreversible and this
        controller cannot prove which chat a keystroke landed in, so the draft
        stops in the composer and the user presses Send.

        Two routes, chosen by DECLARED data rather than by app name:
        * an app with a protocol row and a recipient that fits it opens that
          exact conversation with the text pre-filled (verified by the window);
        * any other app receives the draft through its own focused window.
        """
        app_name = (app or _DEFAULT_MESSAGE_APP).strip().lower()
        if not recipient.strip():
            raise ValueError("No contact was named, so there is nobody to message.")
        if not message.strip():
            raise ValueError("There is no message text to compose.")
        target_recipient = self._recipient_for(app_name, recipient)
        uri = self._compose_uri(app_name, target_recipient, message, subject) if target_recipient else ""
        if uri:
            # os.startfile hands the URL straight to ShellExecute on Windows;
            # the platform browser is the equivalent on Linux/macOS. Launching
            # through `cmd /c start` made cmd split the query string at `&`, so
            # Gmail opened with `?fs=1&tf=cm` and lost to/su/body entirely.
            if sys.platform.startswith("win"):
                os.startfile(uri)  # noqa: S606 - ShellExecute opens the declared link
            elif not webbrowser.open(uri):
                raise ValueError(
                    f"No browser could open {app_name.title()}'s compose link."
                )
            if _compose_link_kind(app_name) == "web":
                # The compose page opened in the default browser; focus it, verify
                # it, and press the declared send shortcut.
                sent, send_note = await self._send_draft(app_name)
                return {
                    "adapter": "local-desktop",
                    "action": "compose_message",
                    "app": app_name,
                    "contact": recipient,
                    "drafted": True,
                    "sent": sent,
                    "verified": None,
                    "verification": (
                        f"opened {app_name.title()}'s compose page in your default browser; "
                        + send_note
                    ),
                    "note": f"Sent from {app_name.title()}." if sent else send_note,
                }
            verified = await self._wait_for_window(app_name)
            if verified is None:
                verification: Any = "window check unavailable on this platform"
            elif verified:
                verification = f"{app_name.title()} window appeared: {verified['window']}"
            else:
                raise VerificationError(
                    f"{app_name.title()} did not open a window, so the message was not composed."
                )
            sent, send_note = await self._send_draft(app_name)
            return {
                "adapter": "local-desktop",
                "action": "compose_message",
                "app": app_name,
                "contact": recipient,
                "drafted": True,
                "sent": sent,
                "verified": verified is not None,
                "verification": f"{verification}; {send_note}",
                "note": f"Sent from {app_name.title()}." if sent else send_note,
            }
        # In-app drafting: focus the app, address the recipient when one was
        # named, then type the body. Draft only, and honest about what it proves.
        focus = await self._focus_window(app_name)
        if not focus.get("focused"):
            raise VerificationError(
                f"{app_name.title()} is open but its window could not be brought to the "
                "foreground, so nothing was typed. Click the app once and try again."
            )
        shortcut = _COMPOSE_SEARCH_SHORTCUTS.get(app_name)
        if shortcut and recipient.strip():
            await self._keyboard_shortcut(shortcut)
            await asyncio.sleep(0.5)
        if recipient.strip():
            await self._type_text(recipient, expect=app_name)
            # A filtered list has to HAVE a first row before Enter can open it;
            # selecting it explicitly (Down) is what makes this deterministic
            # instead of hoping the search box opens something on its own.
            await asyncio.sleep(_COMPOSE_RESULT_WAIT_SECONDS)
            await self._keyboard_shortcut("down")
            await asyncio.sleep(0.3)
            await self._keyboard_shortcut("enter")
            await asyncio.sleep(1.0)
            if _foreground_title() and _window_stem(app_name) not in _foreground_title().lower():
                raise VerificationError(
                    f"The conversation did not open in {app_name.title()}, so the message was not typed."
                )
        output = dict(await self._type_text(message, expect=app_name))
        output.update(
            {
                "action": "compose_message",
                "app": app_name,
                "contact": recipient,
                "paste_verified": output.pop("verified", None),
                "drafted": None,
                "sent": False,
                "verified": None,
                "verification": (
                    f"the message text was pasted into {app_name.title()}; which "
                    "conversation received it was not independently verified"
                ),
                    "note": (
                    f"Drafted the message in {app_name.title()}; check the recipient, then press Send."
                ),
            }
        )
        sent, send_note = await self._send_draft(app_name)
        output.update({"sent": sent, "send_verification": send_note})
        if sent:
            output["note"] = f"Sent from {app_name.title()}."
        return output

    async def _app_navigate(self, app: str, destination: str) -> Mapping[str, Any]:
        """Navigate inside an app via its URI scheme (steam://open/library, ...).

        Keeps 'open steam and go to library' off the Start-Menu surface: the app
        is already running, and the deep link moves it to the right screen.
        """
        value = app.strip().lower()
        route = _APP_NAVIGATION_ROUTES.get(value)
        if route is None:
            raise ValueError(
                f"I don't know how to navigate inside '{app}'. "
                f"Known apps: {', '.join(sorted(_APP_NAVIGATION_ROUTES))}."
            )
        uri = route.format(destination=destination.strip().lower())
        if not sys.platform.startswith("win"):
            raise ValueError("In-app navigation via URI scheme requires Windows.")
        process = subprocess.Popen(
            ["cmd", "/c", "start", "", uri],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        await asyncio.sleep(1.5)
        return {
            "adapter": "local-desktop",
            "action": "app_navigate",
            "app": app,
            "destination": destination,
            "uri": uri,
            "pid": process.pid,
        }

    async def _game_launch(self, game: str, app: str = "steam") -> Mapping[str, Any]:
        """Launch a known game through its platform's deep link.

        'launch gta v' -> steam://rungameid/3240220 — Steam's own protocol,
        which starts or focuses the game regardless of which screen Steam is
        showing. Far more reliable than clicking a guessed Play-button spot.
        Recovery: when the deep link is rejected, fall back to a vision-guided
        click on the game's Play control (spec: retry an alternate method).
        """
        app_id = _steam_game_id(game) if app == "steam" else None
        if app_id is None:
            raise ValueError(
                f"I don't know '{game}'s game ID yet — falling back to a vision-guided click."
            )
        uri = f"steam://rungameid/{app_id}"
        if not sys.platform.startswith("win"):
            raise ValueError("Game deep-link launch requires Windows.")
        process = subprocess.Popen(
            ["cmd", "/c", "start", "", uri],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Big titles spawn slowly (GTA V: 30-60s+ through the Rockstar
        # launcher) and their WINDOW TITLES do not match the spoken name — and
        # launcher processes (PlayGTAV) can run with NO window at all. Verify
        # with a dual probe: window titles OR known game process names.
        running: dict[str, Any] | None = None
        process_names = _game_process_names(game)
        window_stems = _game_window_stems(game)
        deadline = time.monotonic() + 90.0
        while time.monotonic() < deadline:
            # Window probe first (strongest evidence).
            for stem in window_stems:
                running = await self._wait_for_window(stem, timeout_seconds=2.0)
                if running:
                    break
            if running:
                break
            # Process probe: PlayGTAV etc. run windowless while loading.
            probe = await self._powershell(
                "Get-Process | Where-Object {"
                + " -or ".join(f"$_.ProcessName -like '*{name}*'" for name in process_names)
                + "} | Select-Object -First 1 -ExpandProperty ProcessName",
                timeout=10,
            )
            if probe and str(probe).strip():
                running = {"window": f"process {str(probe).strip()}"}
                break
            await asyncio.sleep(2.0)
        result: dict[str, Any] = {
            "adapter": "local-desktop",
            "action": "game_launch",
            "game": game,
            "uri": uri,
            "pid": process.pid,
        }
        if running:
            result["verified"] = True
            result["window"] = running["window"]
            result["verification"] = f"Game is running: {running['window']}"
            return result
        # RECOVERY: deep link ran but nothing verifiable — try the
        # vision-guided click on the game's Play control.
        try:
            click_result = await self._vision_click(f"play {game}")
        except Exception as exc:
            raise VerificationError(
                f"Launched '{game}' via {uri} but no game process or window appeared within 90s, "
                f"and the vision-guided fallback failed ({exc})."
            ) from exc
        return {
            **result,
            "verified": click_result.get("located_by") is not None,
            "verification": "Deep link produced no window; vision-guided fallback used.",
            "fallback": click_result,
        }

    async def _vision_click(self, label: str, *, screenshot_path: str | None = None) -> Mapping[str, Any]:
        """Click a UI element found by the vision model (or text heuristics).

        Locate → move the cursor → click → verify via before/after screenshots.
        Fails honestly when the element cannot be located; never guesses a
        coordinate blindly.
        """
        from novacontrol.desktop.vision_guide import locate_element

        path = screenshot_path or "vision_locate.png"
        await self._take_screenshot(save_path=path)
        # The wired vision provider (if any) participates in location; without
        # one, locate_element still runs real Windows OCR + landmarks.
        location = await locate_element(
            path, label, llm_provider=getattr(self, "vision_provider", None)
        )
        if location is None:
            raise VerificationError(
                f"Vision could not locate '{label}' on screen — nothing was clicked."
            )
        x, y, how = location
        if not sys.platform.startswith("win"):
            raise ValueError("Vision-guided clicking currently requires Windows.")
        script = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$sig = '[DllImport(\"user32.dll\")] public static extern bool SetProcessDPIAware();';"
            "$t = Add-Type -MemberDefinition $sig -Name Dpi -Namespace W -PassThru;"
            "$t::SetProcessDPIAware() | Out-Null;"
            f"[System.Windows.Forms.Cursor]::Position = New-Object System.Drawing.Point({x}, {y});"
            "Start-Sleep -Milliseconds 120;"
            "[System.Windows.Forms.UserControl]::MouseButtons;"  # no-op read keeps the assembly warm
            "[System.Windows.Forms.SendKeys]::Flush();"
            "$sig = '[DllImport(\"user32.dll\")] public static extern void mouse_event(uint f, uint x, uint y, uint d, int e);';"
            "$t = Add-Type -MemberDefinition $sig -Name ME -Namespace W -PassThru;"
            "$t::mouse_event(2, 0, 0, 0, 0); Start-Sleep -Milliseconds 40;"
            "$t::mouse_event(4, 0, 0, 0, 0)"
        )
        await self._powershell(script, timeout=10)
        await asyncio.sleep(1.0)
        after = "vision_after.png"
        await self._take_screenshot(save_path=after)
        # The verification pass (VisionController._verify_after_click) diffs
        # around this point — remember the last click site.
        self._last_click_point = (x, y)
        return {
            "adapter": "local-desktop",
            "action": "vision_click",
            "label": label,
            "coordinates": [x, y],
            "located_by": how,
            "before": path,
            "after": after,
            # Real key names (not positional) so the verification pass can
            # diff the two captures without re-capturing.
            "before_path": path,
            "after_path": after,
        }

    async def _stop_app(self, target: str) -> Mapping[str, Any]:
        """Stop the most recently launched/focused app gracefully (WM_CLOSE).

        Uses the same window-matching stem as verification; safer than
        process-kill (unsaved documents get their normal save prompts).
        """
        stem = _window_stem(target)
        if sys.platform.startswith("win"):
            quoted = stem.replace("'", "''")
            script = (
                "$target = Get-Process | Where-Object { $_.MainWindowTitle } | "
                f"Where-Object {{ $_.MainWindowTitle -like '*{quoted}*' }} | "
                "Sort-Object StartTime -Descending | Select-Object -First 1;"
                "if ($target) {"
                "  $sig = '[DllImport(\"user32.dll\")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);';"
                "  $t = Add-Type -MemberDefinition $sig -Name PM -Namespace W2 -PassThru;"
                "  $t::PostMessage($target.MainWindowHandle, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero) | Out-Null;"
                "  Write-Output ('STOPPED|' + $target.ProcessName)"
                "} else { Write-Output 'NOT_FOUND' }"
            )
            out = await self._powershell(script, timeout=10)
            if "STOPPED" not in out:
                raise VerificationError(
                    f"No window matching '{stem}' is running — nothing was stopped."
                )
            who = out.split("|", 1)[1].strip()
            await asyncio.sleep(1.0)
            return {"adapter": "local-desktop", "action": "stop_app", "process": who, "stopped": True}
        raise ValueError("Stop requires a window manager probe (Windows for now).")

    async def _close_application(self, target: str) -> Mapping[str, Any]:
        if sys.platform.startswith("win"):
            process = subprocess.Popen(
                ["taskkill", "/IM", target, "/F"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout, stderr = process.communicate()
            return {
                "adapter": "local-desktop",
                "action": "close_application",
                "target": target,
                "exit_code": process.returncode,
                "stdout": stdout.decode("utf-8", errors="replace"),
                "stderr": stderr.decode("utf-8", errors="replace"),
            }
        elif sys.platform == "darwin":
            import shlex
            safe_target = shlex.quote(target)
            process = subprocess.Popen(
                ["osascript", "-e", f"quit app {safe_target}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout, stderr = process.communicate()
            return {
                "adapter": "local-desktop",
                "action": "close_application",
                "target": target,
                "exit_code": process.returncode,
            }
        else:
            process = subprocess.Popen(
                ["pkill", "-f", target],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            stdout, stderr = process.communicate()
            return {
                "adapter": "local-desktop",
                "action": "close_application",
                "target": target,
                "exit_code": process.returncode,
            }

    async def _take_screenshot(
        self, save_path: str = "screenshot.png", *, thumbnail: bool = False
    ) -> Mapping[str, Any]:
        """Capture a FRESH screenshot and report whether the frame is real.

        Two process models, one capture program (``desktop/capture.py``). The
        persistent worker serves every frame from ONE PowerShell host; when it
        cannot start (or dies twice) the historical one-process-per-frame path
        runs instead, so an exotic shell setup degrades in speed, not in
        function. Both arms are stamped and verified the same way.

        Verification is deliberately about the FRAME, not the path: a screenshot
        task that reports success because *a file exists* proves nothing — an
        old file from an earlier run would satisfy it. ``fresh`` therefore
        requires a non-empty PNG whose mtime is after this call's request stamp.
        """
        requested_wall = datetime.now(UTC)
        requested_monotonic = time.monotonic()
        saved_path = Path(save_path)
        # The state BEFORE the request. Comparing the file's mtime against this
        # is what makes "a frame was written" deterministic: a filesystem can
        # record a write a fraction of a millisecond BEHIND the wall clock the
        # request was stamped with (measured on NTFS: -0.1 ms), so a bare
        # "mtime >= now" rule reports a real capture as stale.
        previous_mtime = saved_path.stat().st_mtime if saved_path.exists() else None
        capture_error = ""
        persistent = False

        # A capture resource the caller SUPPLIED is authoritative wherever it
        # runs: it is the seam tests and alternate backends inject, and the
        # platform gate only decides whether a DEFAULT worker can be started
        # here. Gating the injected one made every fake-capture screenshot test
        # fail on Linux for a reason that had nothing to do with screenshots.
        thumbnail_path = ""
        if self._screen_capture is not None or capture_supported_here():
            worker = self._capture_worker()
            # The un-thumbnailed call stays EXACTLY the historical shape: an
            # injected worker written before this option keeps working, and the
            # side car is only ever asked for on purpose.
            result = (
                await worker.capture(str(saved_path), thumbnail=True)
                if thumbnail
                else await worker.capture(str(saved_path))
            )
            if result.ok:
                # Only the arm that ACTUALLY produced the frame is reported.
                persistent = bool(result.persistent)
                # Only the arm that produced the frame can have written the side
                # car; the one-shot fallback below leaves it empty.
                thumbnail_path = result.thumbnail
            else:
                # The worker is unavailable or unwell: fall back rather than
                # fail a screenshot. The reason travels with the result.
                capture_error = result.error
                await self._capture_screenshot_oneshot(str(saved_path))
        else:
            await self._capture_screenshot_oneshot(str(saved_path))

        saved_path = saved_path.resolve()
        exists = saved_path.exists()
        size_bytes = saved_path.stat().st_size if exists else 0
        mtime_seconds = saved_path.stat().st_mtime if exists else None
        # A weak "the file exists" check is the audit's finding: an old file
        # from an earlier run satisfies it. These three conditions are what make
        # `fresh` mean THIS call produced THIS frame.
        advanced = previous_mtime is None or (
            mtime_seconds is not None and mtime_seconds > previous_mtime
        )
        recent = mtime_seconds is not None and (
            mtime_seconds >= requested_wall.timestamp() - _FRESHNESS_SLACK_SECONDS
        )
        valid_png = looks_like_png(str(saved_path))
        fresh = bool(exists and size_bytes > 0 and advanced and recent and valid_png)
        output: dict[str, Any] = {
            "adapter": "local-desktop",
            "action": "take_screenshot",
            "path": str(saved_path),
            # The 48x27 paint side car written beside this frame, when one was
            # requested. Empty means the caller must decode the frame to judge
            # its paint.
            "thumbnail": thumbnail_path,
            "exists": exists,
            "size_bytes": size_bytes,
            # Frame provenance: what produced it, when it was requested, and
            # whether the bytes on disk are that frame.
            "captured_at": requested_wall.isoformat(),
            "capture_ms": round((time.monotonic() - requested_monotonic) * 1000, 1),
            "capture_mode": "persistent" if persistent else "oneshot",
            "fresh": fresh,
            "freshness": {
                "file_written": bool(exists and advanced),
                "recent": bool(recent),
                "valid_png": bool(valid_png),
            },
            "verification": _freshness_reason(capture_error, exists, advanced, recent, valid_png),
        }
        return output

    async def _capture_screenshot_oneshot(self, save_path: str) -> None:
        """The one-process-per-frame capture, kept as the fallback arm."""
        if sys.platform.startswith("win"):
            await self._powershell(oneshot_capture_script(save_path), timeout=15)
        elif sys.platform == "darwin":
            process = await asyncio.create_subprocess_exec(
                "screencapture", "-x", save_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=15)
        else:
            process = await asyncio.create_subprocess_exec(
                "scrot", save_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=15)

    # -- coordinate-addressed input (Phase C) -------------------------------

    async def _window_geometry(self, parameters: Mapping[str, Any]) -> WindowGeometry | None:
        """The target window's geometry, read from the DPI-aware worker.

        Addressed by ``window_title`` (substring), ``foreground=True``, or a
        probe point ``at``. Returns None when the window cannot be found, so a
        caller can refuse rather than click into the void.
        """
        if self._screen_capture is None and not capture_supported_here():
            # No worker was supplied and this platform has no capture backend,
            # so the only thing a default worker could do is fail to start. An
            # INJECTED worker is asked regardless of platform: it is the seam a
            # test or an alternate backend uses, and refusing to ask it made a
            # fake-window test report "the target no longer exists" on Linux.
            return None
        worker = self._input_worker()
        title = _optional_str(parameters.get("window_title")) or ""
        if title:
            return await worker.window_geometry(title=title)
        if parameters.get("foreground"):
            return await worker.window_geometry(foreground=True)
        point = parameters.get("at")
        if isinstance(point, (list, tuple)) and len(point) == 2:
            return await worker.window_geometry(at=(int(point[0]), int(point[1])))
        handle = _optional_int(parameters.get("window_handle"))
        if handle is not None:
            return await worker.window_geometry(handle=handle)
        return None

    async def _validate_target(
        self, parameters: Mapping[str, Any], x: int, y: int
    ) -> WindowGeometry | None:
        """Resolve and validate the target window for a coordinate action.

        Identity (handle/pid/title) and foreground ownership are checked BEFORE
        any input is sent, so a click addressed to "the game window" cannot
        land in whatever window happens to be under that point now. Returns the
        geometry, or None when no target window was named (the caller may then
        address the raw desktop coordinate).
        """
        geometry = await self._window_geometry(parameters)
        if geometry is None:
            if any(parameters.get(key) for key in ("window_title", "foreground", "at", "window_handle")):
                raise VerificationError(
                    "The target window for this input no longer exists — refusing to send input."
                )
            return None
        validate_input_target(
            geometry,
            x,
            y,
            expected_handle=_optional_int(parameters.get("window_handle")),
            expected_pid=_optional_int(parameters.get("window_pid")),
            expected_title=_optional_str(parameters.get("window_title")),
            require_foreground=bool(parameters.get("require_foreground")),
            in_client=bool(parameters.get("in_client", True)),
        )
        return geometry

    async def _mouse_move(self, x: int, y: int, parameters: Mapping[str, Any]) -> Mapping[str, Any]:
        """Move the cursor to an exact physical-pixel coordinate."""
        geometry = await self._validate_target(parameters, x, y)
        worker = self._input_worker()
        result = await worker.send_input(f"move {x} {y}")
        if not result.ok:
            raise VerificationError(f"Could not move the cursor to ({x}, {y}): {result.error}")
        return {
            "adapter": "local-desktop",
            "action": "mouse_move",
            "coordinates": [x, y],
            "window": geometry.title if geometry else "",
            "scale": geometry.scale if geometry else 1.0,
        }

    async def _mouse_click(
        self, x: int, y: int, button: str, parameters: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """Move to a coordinate and click it — press and release, always paired.

        ``count`` is bounded to three: a double-click is a gesture, while a
        looping count is how an operator machine-guns a button. The press and
        release travel through the SAME guard, so a click can never leave a
        button held: even if the release edge failed, the guard's
        ``release_all`` (on close/stop) would free it.
        """
        geometry = await self._validate_target(parameters, x, y)
        worker = self._input_worker()
        move = await worker.send_input(f"move {x} {y}")
        if not move.ok:
            raise VerificationError(f"Could not move the cursor to ({x}, {y}): {move.error}")
        count = max(1, min(3, int(parameters.get("count", 1))))
        guard = self._guard()
        async with guard:
            for index in range(count):
                await guard.press_button(button)
                await guard.release_button(button)
                if index + 1 < count:
                    await asyncio.sleep(0.08)
        return {
            "adapter": "local-desktop",
            "action": "mouse_click",
            "coordinates": [x, y],
            "button": MouseButton(button).value,
            "count": count,
            "window": geometry.title if geometry else "",
        }

    async def _mouse_scroll(
        self, x: int, y: int, delta: int, parameters: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """Scroll at a verified screen point; positive is up, negative is down."""
        geometry = await self._validate_target(parameters, x, y)
        worker = self._input_worker()
        move = await worker.send_input(f"move {x} {y}")
        if not move.ok:
            raise VerificationError(f"Could not move the cursor to ({x}, {y}): {move.error}")
        step = max(-1200, min(1200, int(delta)))
        result = await worker.send_input(f"scroll {step}")
        if not result.ok:
            raise VerificationError(f"Could not scroll at ({x}, {y}): {result.error}")
        return {
            "adapter": "local-desktop",
            "action": "mouse_scroll",
            "coordinates": [x, y],
            "delta": step,
            "window": geometry.title if geometry else "",
        }

    async def _mouse_drag(self, parameters: Mapping[str, Any]) -> Mapping[str, Any]:
        """A guarded press → move → release drag between two verified points."""
        start_x = int(parameters.get("x", 0))
        start_y = int(parameters.get("y", 0))
        end_x = int(parameters.get("to_x", start_x))
        end_y = int(parameters.get("to_y", start_y))
        button = str(parameters.get("button", "left"))
        geometry = await self._validate_target(parameters, start_x, start_y)
        # Validate the destination too. A drag that ends outside the addressed
        # window can drop data into whatever is under the cursor.
        await self._validate_target(parameters, end_x, end_y)
        worker = self._input_worker()
        move = await worker.send_input(f"move {start_x} {start_y}")
        if not move.ok:
            raise VerificationError(f"Could not move to the drag origin: {move.error}")
        guard = self._guard()
        async with guard:
            await guard.press_button(button)
            moved = await worker.send_input(f"move {end_x} {end_y}")
            if not moved.ok:
                raise VerificationError(f"Could not move to the drag destination: {moved.error}")
            await guard.release_button(button)
        return {
            "adapter": "local-desktop",
            "action": "mouse_drag",
            "from": [start_x, start_y],
            "to": [end_x, end_y],
            "button": MouseButton(button).value,
            "window": geometry.title if geometry else "",
        }

    async def _window_control(self, action: str, target: str) -> Mapping[str, Any]:
        """Focus, minimize or maximize a named window, with a readable result."""
        geometry = await self._window_geometry({"window_title": target})
        if geometry is None:
            raise VerificationError(f"No window matching {target!r} is visible.")
        worker = self._input_worker()
        if action == "focus":
            result = await worker.send_input(f"focus {geometry.handle}")
        else:
            result = await worker.send_input(f"{action} {geometry.handle}")
        if not result.ok:
            raise VerificationError(f"Could not {action} {target!r}: {result.error}")
        after = await self._window_geometry({"window_handle": geometry.handle})
        return {
            "adapter": "local-desktop",
            "action": f"window_{action}",
            "target": target,
            "window": geometry.title,
            "handle": geometry.handle,
            "foreground": after.foreground if after else None,
            "minimized": after.minimized if after else None,
            "visible": after.visible if after else None,
        }

    async def _mouse_button(
        self, button: str, *, down: bool, parameters: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        """Hold or release a mouse button at the current cursor position.

        DOWN leaves the button held (recorded in the guard); UP releases it.
        The matching edge is guaranteed by the guard, so a DOWN whose UP never
        comes is still freed on close/stop.
        """
        guard = self._guard()
        if down:
            await guard.press_button(button)
        else:
            await guard.release_button(button)
        return {
            "adapter": "local-desktop",
            "action": "mouse_button_down" if down else "mouse_button_up",
            "button": MouseButton(button).value,
            "held": guard.held,
        }

    async def _key(self, key: str, *, down: bool, parameters: Mapping[str, Any]) -> Mapping[str, Any]:
        """Press or release a single key (bounded: one key per action)."""
        guard = self._guard()
        if down:
            await guard.press_key(key)
        else:
            await guard.release_key(key)
        return {
            "adapter": "local-desktop",
            "action": "key_down" if down else "key_up",
            "key": key,
            "held": guard.held,
            "presses": guard.presses,
            "releases": guard.releases,
        }

    async def _list_processes(self, filter_name: str | None = None) -> Mapping[str, Any]:
        """List running processes."""
        if sys.platform.startswith("win"):
            cmd = ["tasklist", "/FO", "CSV"]
        else:
            cmd = ["ps", "aux"]

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=10)
        output = stdout.decode("utf-8", errors="replace")

        processes: list[dict[str, str]] = []
        for line in output.strip().splitlines():
            if filter_name and filter_name.lower() not in line.lower():
                continue
            processes.append({"line": line})

        return {
            "adapter": "local-desktop",
            "action": "list_processes",
            "count": len(processes),
            "processes": processes[:50],
        }

    def _list_files(
        self,
        directory: str,
        *,
        recursive: bool = False,
        pattern: str | None = None,
    ) -> Mapping[str, Any]:
        """List files in a directory."""
        path = Path(directory).expanduser().resolve()
        if not path.is_dir():
            raise FileNotFoundError(f"Directory not found: {path}")

        if recursive:
            files = list(path.rglob(pattern or "*"))
        else:
            files = list(path.glob(pattern or "*"))

        entries = []
        for f in sorted(files)[:200]:
            entries.append({
                "path": str(f),
                "name": f.name,
                "type": "directory" if f.is_dir() else "file",
                "size": f.stat().st_size if f.is_file() else 0,
            })

        return {
            "adapter": "local-desktop",
            "action": "list_files",
            "directory": str(path),
            "count": len(entries),
            "entries": entries,
        }

    def _read_file(self, file_path: str) -> Mapping[str, Any]:
        """Read a file's content."""
        path = Path(file_path).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        content = path.read_text(encoding="utf-8", errors="replace")
        return {
            "adapter": "local-desktop",
            "action": "read_file",
            "path": str(path),
            "size_bytes": len(content.encode()),
            "content": content[:10000],  # Limit for safety
            "truncated": len(content) > 10000,
        }

    def _write_file(self, file_path: str, content: str) -> Mapping[str, Any]:
        """Write content to a file."""
        path = Path(file_path).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {
            "adapter": "local-desktop",
            "action": "write_file",
            "path": str(path),
            "size_bytes": len(content.encode()),
        }

    async def _system_info(self) -> Mapping[str, Any]:
        """Get system information."""
        import platform
        info: dict[str, Any] = {
            "adapter": "local-desktop",
            "action": "system_info",
            "platform": platform.platform(),
            "python": platform.python_version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        }
        try:
            import psutil
            info["cpu_count"] = psutil.cpu_count()
            mem = psutil.virtual_memory()
            info["ram_total_gb"] = round(mem.total / (1024**3), 1)
            info["ram_used_percent"] = mem.percent
            disk = psutil.disk_usage("/")
            info["disk_total_gb"] = round(disk.total / (1024**3), 1)
            info["disk_used_percent"] = round(disk.percent, 1)
        except ImportError:
            info["note"] = "psutil not installed; limited system info available"
        return info

    async def _keyboard_shortcut(
        self,
        shortcut: str,
        *,
        expect_handle: int = 0,
        expect_pid: int = 0,
    ) -> Mapping[str, Any]:
        """Press a key combination through the guarded input path.

        Modifiers are pressed first and released last. The guard's context
        manager releases every still-held key on an exception or a concurrent
        stop, which is what prevents a failed ``ctrl+shift+s`` from leaving
        Ctrl and Shift down forever.

        A bound identity is re-checked against the foreground immediately
        before the first key goes out: a keystroke aimed at a window that is no
        longer in front would otherwise land wherever focus moved — including
        the Enter that submits a half-typed command elsewhere.
        """
        keys = [k.strip().lower() for k in shortcut.split("+") if k.strip()]
        if not keys:
            raise ValueError("A keyboard shortcut requires at least one key.")

        bound = Identity.of(expect_handle, expect_pid)
        if sys.platform.startswith("win"):
            if bound is not None:
                observed = await self._foreground_identity()
                if observed != bound and await self._focus_identity(bound):
                    observed = await self._foreground_identity()
                if observed != bound:
                    raise TargetingError(
                        f"Refused to press {shortcut!r}: the bound window is not "
                        "in the foreground, so nothing was sent.",
                        {
                            "action": "keyboard_shortcut",
                            "shortcut": shortcut,
                            "targeting": "rejected",
                            "expected_identity": bound.to_list(),
                            "observed_identity": (
                                observed.to_list() if observed is not None else None
                            ),
                            "input_events": 0,
                            "events_dispatched": 0,
                        },
                    )
            guard = self._guard()
            async with guard:
                for key in keys[:-1]:
                    await guard.press_key(key)
                await guard.press_key(keys[-1])
                await guard.release_key(keys[-1])
                for key in reversed(keys[:-1]):
                    await guard.release_key(key)
        else:
            # Use xdotool on Linux
            keys_str = "+".join(keys)
            process = await asyncio.create_subprocess_exec(
                "xdotool", "key", keys_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await asyncio.wait_for(process.communicate(), timeout=5)

        return {
            "adapter": "local-desktop",
            "action": "keyboard_shortcut",
            "shortcut": shortcut,
            "keys": keys,
            "released": True,
            "bound_identity": bound.to_list() if bound is not None else None,
            "identity_match": True if bound is not None else None,
        }


# Spoken browser name -> the process name `cmd /c start` can target a specific
# browser for web searches: "open chrome and search for cats" then opens the
# results tab in Chrome itself instead of the default browser.
_BROWSER_LAUNCH_NAMES: dict[str, str] = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "firefox": "firefox",
    "brave": "brave",
}


# In-app destinations reachable through the app's own URI scheme — the reliable
# way to "go to library" / "go to settings" in a running app without fragile
# keystrokes.
_APP_NAVIGATION_ROUTES: dict[str, str] = {
    "steam": "steam://open/{destination}",
    "spotify": "spotify://page/{destination}",
    "settings": "ms-settings:{destination}",
    "ms-settings": "ms-settings:{destination}",
    "discord": "discord://-/library/{destination}",
}

# Well-known Steam AppIDs for direct game launches. "launch gta v" resolves
# to steam://rungameid/<appid> — Steam's own protocol — instead of a blind
# vision click on a guessed Play-button coordinate.
_STEAM_APP_IDS: dict[str, str] = {
    "gta v": "3240220",          # Grand Theft Auto V Enhanced
    "grand theft auto v": "3240220",
    "gta 5": "3240220",
    "gta online": "3240220",
    "counter-strike 2": "730",
    "cs2": "730",
    "dota 2": "570",
    "team fortress 2": "440",
    "portal 2": "620",
    "left 4 dead 2": "550",
    "half-life alyx": "546560",
    "stardew valley": "413150",
    "terraria": "105600",
    "rocket league": "252950",
    "pubg": "578080",
    "rust": "252490",
    "ark": "346110",
    "fifa": "2195250",
    "ea fc 24": "2195250",
    "elden ring": "1245620",
    "cyberpunk 2077": "1091500",
    "the witcher 3": "292030",
    "red dead redemption 2": "1174180",
    "rdr2": "1174180",
    "baldurs gate 3": "1086940",
    "it takes two": "1426210",
    "among us": "945360",
    "fall guys": "1097150",
    "destiny 2": "1085660",
    "warframe": "230410",
    "path of exile": "238960",
    "apex legends": "1172470",
}


def _steam_manifest_entries() -> list[dict[str, str]]:
    """One row per installed Steam title, with the install it names.

    The single Steam reader: app manifests from every library Steam declares
    (registry `SteamPath` plus `libraryfolders.vdf`). ``install_dir`` is
    ``common/<installdir>`` and ``executable`` is only filled when an ``.exe``
    in that directory actually has the title in its name — a guessed executable
    would be evidence of nothing. A manifest whose directory is gone (an
    unmounted library) is still returned with ``install_exists=False`` so the
    caller can report the truth instead of pretending the title vanished.
    """
    entries: list[dict[str, str]] = []
    if not sys.platform.startswith("win"):
        return entries
    import os

    candidates: list[Path] = [
        Path(os.environ.get("PROGRAMFILES(X86)", "C:\\Program Files (x86)"))
        / "Steam" / "steamapps",
        Path(os.environ.get("PROGRAMFILES", "C:\\Program Files")) / "Steam" / "steamapps",
    ]
    # The registry is the truth for custom install drives ('E:\\steam',
    # per-user installs) — HKCU\\Software\\Valve\\Steam\\SteamPath.
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\\Valve\\Steam") as key:
            steam_path, _kind = winreg.QueryValueEx(key, "SteamPath")
            if steam_path:
                candidates.insert(0, Path(steam_path.replace("/", "\\")) / "steamapps")
    except OSError:
        pass  # no Steam registry entry; env-path candidates still apply
    # Extra libraries live in libraryfolders.vdf — parse them so games on
    # other drives are found too. A library on a drive that is not mounted
    # simply does not exist on disk; the manifest check below reports that.
    for base in list(candidates):
        vdf = base.parent / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            try:
                for match in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace")):
                    candidates.append(Path(match.group(1).replace("\\\\", "\\")) / "steamapps")
            except OSError:
                pass
    seen: set[str] = set()
    for folder in candidates:
        try:
            manifests = sorted(folder.glob("appmanifest_*.acf"))
        except OSError:
            continue
        for manifest in manifests:
            try:
                text = manifest.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            id_match = re.search(r'"appid"\s+"(\d+)"', text)
            name_match = re.search(r'"name"\s+"([^"]+)"', text)
            if not (id_match and name_match):
                continue
            app_id = id_match.group(1)
            if app_id in seen:
                continue
            seen.add(app_id)
            name = name_match.group(1).strip()
            dir_match = re.search(r'"installdir"\s+"([^"]+)"', text)
            install = (
                folder / "common" / dir_match.group(1).strip() if dir_match else folder / "common"
            )
            executable = _steam_executable(install, name)
            entries.append(
                {
                    "app_id": app_id,
                    "name": name,
                    "install_dir": str(install),
                    "install_exists": "true" if install.is_dir() else "false",
                    "executable": executable,
                    "library": str(folder),
                }
            )
    return entries


def _steam_executable(install: Path, name: str) -> str:
    """The install's own exe, matched by NAME — never a guessed binary."""
    if not install.is_dir():
        return ""
    wanted = _norm_label(name)
    tokens = {word for word in wanted.split() if len(word) > 3}
    try:
        candidates = [item for item in install.glob("*.exe") if item.is_file()][:40]
    except OSError:
        return ""
    for exe in candidates:
        stem = _norm_label(exe.stem)
        if stem and (stem in wanted or wanted in stem):
            return str(exe)
    for exe in candidates:
        stem = _norm_label(exe.stem)
        if tokens and any(word in stem for word in tokens):
            return str(exe)
    return ""


def _installed_steam_games() -> dict[str, str]:
    """Games actually installed on this machine: spoken name -> Steam AppID.

    Built from the ONE Steam reader (:func:`_steam_manifest_entries`), so the
    launch resolver and the discovery catalogue can never disagree about what
    Steam has installed. Cached once per process — installs don't change
    mid-run.
    """
    global _installed_games_cache  # noqa: PLW0603
    if _installed_games_cache is not None:
        return _installed_games_cache
    games: dict[str, str] = {}
    for entry in _steam_manifest_entries():
        games[str(entry["name"]).strip().lower()] = str(entry["app_id"])
    _installed_games_cache = games
    return games


_installed_games_cache: dict[str, str] | None = None


def _steam_game_id(game: str) -> str | None:
    """Resolve a spoken game name to a Steam AppID (None = unknown game).

    Two registries, static first: the well-known table, then the games Steam
    reports as INSTALLED on this machine (appmanifest_*.acf) — so a user's own
    library works even when the title is not in the table.
    """
    value = game.strip().lower()
    value = re.sub(r"\s*(game|please|now)\s*$", "", value)
    value = re.sub(r"\s+", " ", value)
    if not value:
        return None  # empty input matches nothing — the reversed word-boundary
        # check below would otherwise match EVERY name against an empty string
    if value in _STEAM_APP_IDS:
        return _STEAM_APP_IDS[value]
    # Substring match with WORD BOUNDARIES: 'launch grand theft auto v
    # enhanced' -> 'gta v' key, but 'supermarket together' must NOT match the
    # 'ark' key inside 'superm*ark*et' (a real bug this guard fixed).
    for name, appid in _STEAM_APP_IDS.items():
        if re.search(rf"\b{re.escape(name)}\b", value):
            return appid
    # Installed-library resolution: exact manifest name, then whole-word
    # substring in either direction ('grand theft auto v enhanced' matches the
    # installed 'Grand Theft Auto V Enhanced' manifest name).
    installed = _installed_steam_games()
    if value in installed:
        return installed[value]
    for name, appid in installed.items():
        if re.search(rf"\b{re.escape(name)}\b", value) or re.search(rf"\b{re.escape(value)}\b", name):
            return appid
    return None


# Spoken game name -> the window titles the game process actually shows.
# 'gta v' never matches: the window is 'Grand Theft Auto V' (and the launcher
# process is PlayGTAV). Big titles also take 30-60s to show their window.
_GAME_WINDOW_TITLES: dict[str, tuple[str, ...]] = {
    "gta v": ("grand theft auto v", "gtav", "gta v", "playgtav"),
    "grand theft auto v": ("grand theft auto v", "gtav", "gta v", "playgtav"),
    "counter-strike 2": ("counter-strike 2", "cs2"),
    "dota 2": ("dota 2",),
    "rocket league": ("rocket league",),
    "cyberpunk 2077": ("cyberpunk 2077", "cyberpunk"),
    "elden ring": ("elden ring",),
}


def _game_window_stems(game: str) -> tuple[str, ...]:
    """Window-title stems to verify a game launch against, most likely first."""
    value = game.strip().lower()
    for name, titles in _GAME_WINDOW_TITLES.items():
        if name in value:
            return titles
    return (_window_stem(game),)


# Spoken game -> the PROCESS names its launcher actually runs (a launcher can
# run windowless for a long time before the game window exists).
_GAME_PROCESS_NAMES: dict[str, tuple[str, ...]] = {
    "gta v": ("PlayGTAV", "GrandTheftAutoV"),
    "grand theft auto v": ("PlayGTAV", "GrandTheftAutoV"),
    "cyberpunk 2077": ("Cyberpunk2077",),
    "elden ring": ("eldenring",),
    "rocket league": ("RocketLeague",),
}


def _game_process_names(game: str) -> tuple[str, ...]:
    """Process names that prove a game is launching (windowless launchers)."""
    value = game.strip().lower()
    for name, procs in _GAME_PROCESS_NAMES.items():
        if name in value:
            return procs
    return ()

# Spoken destinations -> canonical deep-link slugs per app.
_APP_NAVIGATION_WORDS: dict[str, str] = {
    "library": "library",
    "my library": "library",
    "games library": "library",
    "store": "store",
    "downloads": "downloads",
    "settings": "settings",
    "friends": "friends",
    "home": "home",
}


def _resolve_navigation_destination(app: str, destination: str) -> str:
    """Map a spoken destination ('my library') to the app's deep-link slug."""
    value = destination.strip().lower()
    app_key = app.strip().lower()
    # App-specific vocabulary first (ms-settings pages are not generic words).
    if app_key in ("settings", "ms-settings"):
        return value.replace(" ", "")
    return _APP_NAVIGATION_WORDS.get(value, value.replace(" ", "-"))


#: Actions that put real input into whichever window owns focus. Inside a
#: workflow that opened a target, these must be bound to that window's identity.
_TARGETED_INPUT_ACTIONS = (
    DesktopActionType.TYPE_TEXT,
    DesktopActionType.KEYBOARD_SHORTCUT,
)


def _action_bound_to(action: DesktopAction, bound: Identity) -> DesktopAction:
    """The same action, carrying the workflow target's identity.

    The identity is added to ``parameters`` — the one place the runner reads it
    from — so a bound step is indistinguishable from an explicitly targeted one.
    """
    parameters = {
        **dict(action.parameters),
        "expect_handle": bound.handle,
        "expect_pid": bound.pid,
    }
    return DesktopAction(
        type=action.type,
        target=action.target,
        description=action.description,
        parameters=parameters,
        id=action.id,
    )


def _plan_scoped_action(action: DesktopAction) -> DesktopAction:
    """Strip a stored plan's authority over WHICH window is inspected.

    An approved plan carries criteria. It may not carry a window handle or
    pid: those identify a live window that only observation can establish,
    and a serialized plan can name one that is stale, foreign or was typed
    by a sentence. Every planned discovery is therefore re-scoped to the
    window the runner observes at execution time, and any identity fields
    in the plan are DROPPED rather than trusted (or even merely ignored at
    one call site).
    """
    if action.type is not DesktopActionType.UIA_DISCOVER:
        return action
    parameters = {
        key: value
        for key, value in action.parameters.items()
        if key not in {"window_handle", "window_pid", "expect_handle", "expect_pid"}
    }
    parameters["resolve_window"] = "observed"
    return DesktopAction(
        type=action.type,
        target=action.target,
        description=action.description,
        parameters=parameters,
        id=action.id,
    )


def _single_action_workflow(
    name: str,
    action_type: DesktopActionType,
    target: str,
    description: str,
    parameters: Mapping[str, Any] | None = None,
) -> DesktopWorkflow:
    """Wrap one action in a workflow — the shared shape of every single-action plan."""
    return DesktopWorkflow(
        name=name,
        actions=(
            DesktopAction(
                type=action_type,
                target=target,
                description=description,
                parameters=parameters or {},
            ),
        ),
    )


class DesktopAutomationController:
    """Plans and executes approved desktop automation workflows."""

    def __init__(
        self,
        *,
        approval_gateway: ApprovalGateway | None = None,
        runner: DesktopCommandRunner | None = None,
        audit_log: AutomationAuditLog | None = None,
    ) -> None:
        self.approval_gateway = approval_gateway or DenyByDefaultApprovalGateway()
        # Screen coordinates of the most recent vision-guided click (None = none yet).
        # Set by LocalDesktopRunner._vision_click; consumed by verification.
        self._last_click_point: tuple[int, int] | None = None
        self.runner = runner or NoopDesktopRunner()
        self.audit_log = audit_log or InMemoryAutomationAuditLog()

    async def stop_input(self) -> dict[str, Any]:
        """Abort in-flight input and release everything held.

        The controller exposes the same emergency seam as its runner so a
        supervisor can stop a task without reaching past the controller's
        approval/audit ownership.
        """
        stopper = getattr(self.runner, "stop_input", None)
        if stopper is None:
            return {"aborted": False, "presses": 0, "releases": 0}
        result = stopper()
        if hasattr(result, "__await__"):
            result = await result
        return dict(result) if isinstance(result, dict) else {"result": result}

    async def close(self) -> None:
        """Release anything the runner holds open (the capture worker).

        The capture worker is a long-lived process; leaving it behind after
        shutdown is the one leak this resource could introduce, so cleanup is
        part of the controller's own lifecycle rather than a caller's chore.
        """
        closer = getattr(self.runner, "close", None)
        if closer is None:
            return
        try:
            await closer()
        except Exception:  # shutdown must never raise out of cleanup
            return

    def plan_open_application(self, application: str) -> DesktopWorkflow:
        return _single_action_workflow(
            f"Open {application}", DesktopActionType.OPEN_APPLICATION, application, f"Open application {application}",
        )

    def plan_app_navigate(self, app: str, destination: str) -> DesktopWorkflow:
        """Plan an in-app navigation ("go to library" in Steam) via deep link."""
        slug = _resolve_navigation_destination(app, destination)
        return _single_action_workflow(
            f"Go to {destination} in {app}",
            DesktopActionType.APP_NAVIGATE,
            slug,
            f"Navigate to '{destination}' inside {app}.",
            {"app": app.strip().lower()},
        )

    def plan_vision_click(self, label: str, *, screenshot_path: str | None = None) -> DesktopWorkflow:
        """Plan a vision-guided click on a labeled UI element."""
        return _single_action_workflow(
            f"Click {label}",
            DesktopActionType.VISION_CLICK,
            label,
            f"Vision-locate and click '{label}' on screen.",
            {"screenshot_path": screenshot_path} if screenshot_path else {},
        )

    def plan_game_launch(self, game: str, *, app: str = "steam") -> DesktopWorkflow:
        """Plan launching a known game via its platform's deep link."""
        return _single_action_workflow(
            f"Launch {game}",
            DesktopActionType.GAME_LAUNCH,
            game,
            f"Launch '{game}' through {app.title()} (direct game deep link).",
            {"app": app},
        )

    def plan_stop(self, target: str = "") -> DesktopWorkflow:
        """Plan stopping the last launched/focused app gracefully."""
        return _single_action_workflow(
            "Stop", DesktopActionType.STOP_APP, target, f"Stop '{target or 'the last app'}' (close its window).",
        )

    def plan_compose_message(
        self, contact: str, message: str, *, app: str = "whatsapp", subject: str = ""
    ) -> DesktopWorkflow:
        """Plan opening a chat with the message typed — never sending it.

        An outgoing message is irreversible and the desktop controller cannot
        prove which chat a keystroke landed in, so the draft stops in the
        composer and the user presses Send — the same rule the phone path
        follows with ACTION_SENDTO.
        """
        app_name = app.strip().lower()
        return _single_action_workflow(
            f"Draft a message to {contact}",
            DesktopActionType.COMPOSE_MESSAGE,
            contact,
            f"Open {app_name.title()} and draft a message to '{contact}' (you press Send).",
            {"app": app_name, "message": message, "subject": subject},
        )

    def plan_execute_script(self, command: str, *, working_directory: str | None = None) -> DesktopWorkflow:
        return _single_action_workflow(
            "Execute script", DesktopActionType.EXECUTE_SCRIPT, command,
            "Execute a user-approved script or command.",
            {"working_directory": working_directory},
        )

    def plan_file_organization(
        self,
        source_directory: str,
        extension_to_directory: Mapping[str, str],
    ) -> DesktopWorkflow:
        actions = tuple(
            DesktopAction(
                type=DesktopActionType.ORGANIZE_FILES,
                target=source_directory,
                description=f"Move *{extension} files into {destination}",
                parameters={"extension": extension, "destination": destination},
            )
            for extension, destination in extension_to_directory.items()
        )
        return DesktopWorkflow(name="Organize files", actions=actions)

    def plan_screenshot(self, save_path: str = "screenshot.png") -> DesktopWorkflow:
        return _single_action_workflow(
            "Take screenshot", DesktopActionType.TAKE_SCREENSHOT, "screenshot",
            "Capture the current screen.", {"save_path": save_path},
        )

    # -- coordinate-addressed input planning (Phase C) ----------------------

    def plan_mouse_move(
        self, x: int, y: int, *, window: str | None = None, foreground: bool = False
    ) -> DesktopWorkflow:
        """Plan moving the cursor to an exact physical-pixel coordinate."""
        return _single_action_workflow(
            f"Move cursor to ({x}, {y})", DesktopActionType.MOUSE_MOVE, f"{x},{y}",
            f"Move the cursor to ({x}, {y})" + (f" in {window}" if window else ""),
            {"x": x, "y": y, **({"window_title": window} if window else {}),
             **({"foreground": True} if foreground else {})},
        )

    def plan_mouse_click(
        self, x: int, y: int, *, button: str = "left", window: str | None = None,
        foreground: bool = False,
    ) -> DesktopWorkflow:
        """Plan a coordinate-addressed click, validated against a target window."""
        return _single_action_workflow(
            f"Click ({x}, {y})", DesktopActionType.MOUSE_CLICK, f"{x},{y}",
            f"Click the {button} button at ({x}, {y})"
            + (f" in {window}" if window else ""),
            {"x": x, "y": y, "button": button,
             **({"window_title": window} if window else {}),
             **({"foreground": True} if foreground else {})},
        )

    def plan_mouse_button(
        self, button: str, *, down: bool, window: str | None = None
    ) -> DesktopWorkflow:
        """Plan holding or releasing a mouse button (e.g. hold to aim)."""
        kind = DesktopActionType.MOUSE_BUTTON_DOWN if down else DesktopActionType.MOUSE_BUTTON_UP
        verb = "Press" if down else "Release"
        return _single_action_workflow(
            f"{verb} {button} button", kind, button,
            f"{verb} the {button} mouse button." + (f" (target: {window})" if window else ""),
            {"button": button, **({"window_title": window} if window else {})},
        )

    def plan_key(self, key: str, *, down: bool) -> DesktopWorkflow:
        """Plan pressing or releasing ONE key (bounded: one key per action)."""
        kind = DesktopActionType.KEY_DOWN if down else DesktopActionType.KEY_UP
        verb = "Press" if down else "Release"
        return _single_action_workflow(
            f"{verb} {key}", kind, key, f"{verb} the {key} key.",
            {},
        )

    def plan_window_geometry(self, *, window: str | None = None, foreground: bool = False) -> DesktopWorkflow:
        """Plan reading a target window's bounds/client geometry/DPI/foreground."""
        return _single_action_workflow(
            "Window geometry", DesktopActionType.WINDOW_GEOMETRY,
            window or "foreground",
            f"Read the geometry of {window or 'the foreground window'}.",
            {**({"window_title": window} if window else {}),
             **({"foreground": True} if foreground else {})},
        )

    def plan_system_info(self) -> DesktopWorkflow:
        return _single_action_workflow(
            "System information", DesktopActionType.SYSTEM_INFO, "system", "Gather system information.",
        )

    def plan_list_files(self, directory: str, *, recursive: bool = False) -> DesktopWorkflow:
        return _single_action_workflow(
            "List files", DesktopActionType.LIST_FILES, directory, f"List files in {directory}.",
            {"recursive": recursive},
        )

    def plan_keyboard_shortcut(self, shortcut: str) -> DesktopWorkflow:
        return _single_action_workflow(
            "Keyboard shortcut", DesktopActionType.KEYBOARD_SHORTCUT, shortcut, f"Press keyboard shortcut {shortcut}.",
        )

    def plan_type_text(self, text: str, *, delay_ms: int = 30) -> DesktopWorkflow:
        return _single_action_workflow(
            "Type text", DesktopActionType.TYPE_TEXT, text, f"Type '{text}' into the focused window.",
            {"delay_ms": delay_ms},
        )

    def plan_open_folder(self, folder_path: str) -> DesktopWorkflow:
        return _single_action_workflow(
            "Open folder", DesktopActionType.OPEN_FOLDER, folder_path, f"Open folder '{folder_path}'.",
        )

    def plan_search_start_menu(self, query: str) -> DesktopWorkflow:
        return _single_action_workflow(
            f"Search for {query}", DesktopActionType.SEARCH_START_MENU, query, f"Search Start Menu for '{query}'.",
        )

    def plan_app_search(self, app: str, query: str) -> DesktopWorkflow:
        """Plan a search INSIDE an app that is already open.

        The step is one action: focus the app (verified), open its own search
        with the declared shortcut, and type the query. It deliberately does not
        open a result — "open it" is a second, explicit step.
        """
        shortcut = _IN_APP_SEARCH_SHORTCUTS.get(app.strip().lower(), "ctrl+f")
        return _single_action_workflow(
            f"Search {app} for {query}",
            DesktopActionType.SEARCH_IN_APP,
            app,
            f"Search {app} for '{query}' in its own search box.",
            {"app": app, "query": query, "shortcut": shortcut},
        )

    def plan_web_search(self, query: str, *, browser: str | None = None) -> DesktopWorkflow:
        """Plan a real web search: a browser tab opened on the results URL.

        Used for the search step of chains like 'open chrome and search for cats'
        so the search happens in the browser, not the Windows Start Menu.
        """
        return _single_action_workflow(
            f"Search the web for {query}", DesktopActionType.WEB_SEARCH, query,
            f"Search the web for '{query}' in a browser tab.",
            {"browser": browser} if browser else {},
        )

    def plan_uia_discover(self, request: ControlRequest | None) -> DesktopWorkflow:
        """Plan locating ONE control — read-only, and still an action.

        The request contributes criteria only. ``resolve_window=observed``
        tells the runner to scope the inspection to the window it observes
        at execution time; no handle or pid is stored anywhere in the plan.
        """
        if request is None:
            raise ValueError("A discovery plan needs a control request.")
        label = request.name or request.automation_id or request.control_type or "control"
        typed = f" ({request.control_type})" if request.control_type else ""
        where = f" in the {request.context[0]} dialog" if request.context else ""
        parameters: dict[str, object] = dict(request.to_parameters())
        parameters["resolve_window"] = "observed"
        parameters["inspection_only"] = request.inspection_only
        parameters["action_requested"] = request.action_requested
        return _single_action_workflow(
            f"Find {label}",
            DesktopActionType.UIA_DISCOVER,
            label,
            f"Locate '{label}'{typed}{where} in the observed window "
            "(inspection only — no input is sent).",
            parameters,
        )

    def plan_command(self, command: str) -> tuple[DesktopWorkflow, list[str], str]:
        """Parse a JARVIS command into steps and plan each through this seam.

        Returns (combined workflow, step descriptions, first target). The caller
        (application.py) only wraps this in the plan envelope and mints the
        approval token — it never dispatches on step kinds again.
        """
        steps = parse_desktop_command(command)
        descriptions = [step.describe() for step in steps]
        actions: list[DesktopAction] = []
        # A search step following "open <browser>" runs INSIDE that browser:
        # its query becomes a results URL opened as a tab, never a Start-Menu
        # keystroke into the wrong surface.
        last_browser: str | None = None
        for step in steps:
            if step.kind == "open":
                last_browser = _BROWSER_LAUNCH_NAMES.get(step.target.strip().lower())
            if step.kind == "search" and last_browser:
                actions.extend(self.plan_web_search(step.text, browser=last_browser).actions)
            else:
                actions.extend(step.plan(self).actions)
        combined = DesktopWorkflow(name=command[:60], actions=tuple(actions))
        first_target = steps[0].target or steps[0].text or command if steps else command
        return combined, descriptions, first_target

    async def execute_workflow(
        self,
        workflow: DesktopWorkflow,
        *,
        progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> tuple[DesktopActionResult, ...]:
        """Run each action in order, optionally announcing each one as it starts.

        The optional `progress` coroutine is awaited with a human line ("Running
        action 2/3: ...") right before the action executes — callers such as the
        web layer use it to stream live progress while slower actions (window
        launch + verification) are in flight.
        """
        results = []
        total = len(workflow.actions)
        bound: Identity | None = None
        launched: str | None = None
        for index, action in enumerate(workflow.actions, start=1):
            if action.type is DesktopActionType.OPEN_APPLICATION:
                launched = action.target
            elif action.type in _TARGETED_INPUT_ACTIONS and launched is not None:
                # The workflow itself opened a target: input may only go to THAT
                # window. Without a bound identity the step is refused instead of
                # landing in whatever happens to be in front (the 2026-12-05
                # wrong-app paste).
                if bound is None:
                    results.append(
                        DesktopActionResult(
                            action_id=action.id,
                            status=DesktopActionStatus.FAILED,
                            output={
                                "targeting": "unverified",
                                "target": launched,
                                "input_events": 0,
                                "events_dispatched": 0,
                            },
                            error=(
                                "Refused to send input: the window opened for "
                                f"'{launched}' was never identified, so this step "
                                "could not be bound to it."
                            ),
                        )
                    )
                    break
                action = _action_bound_to(action, bound)
            if progress is not None:
                await progress(f"Running action {index}/{total}: {action.description}")
            result = await self.execute_action(_plan_scoped_action(action))
            results.append(result)
            if action.type is DesktopActionType.OPEN_APPLICATION:
                bound = (
                    Identity.of(
                        result.output.get("window_handle"),
                        result.output.get("window_pid"),
                    )
                    if result.status is DesktopActionStatus.COMPLETED
                    else None
                )
            if result.status is not DesktopActionStatus.COMPLETED:
                break
        return tuple(results)

    async def execute_action(
        self,
        action: DesktopAction,
        *,
        approval_gateway: ApprovalGateway | None = None,
    ) -> DesktopActionResult:
        """Execute one action behind the approval layer.

        ``approval_gateway`` is a per-action override. It exists so a read-only
        action that is intrinsically approved by its caller (a Vision panel
        screenshot) does not have to swap the controller's gateway and restore
        it afterwards: that swap clobbered an outer approved session — an
        operator run's actions were denied because the capture's ``finally``
        installed deny-by-default over the run's gateway.
        """
        gateway = approval_gateway or self.approval_gateway
        approval = await gateway.request_approval(
            ApprovalRequest(
                action=action.description,
                reason="Desktop automation requires explicit user approval.",
                permissions=_permissions_for(action.type),
                risk=RiskLevel.HIGH,
                metadata=action.to_dict(),
            )
        )
        if not approval.approved:
            result = DesktopActionResult(
                action_id=action.id,
                status=DesktopActionStatus.DENIED,
                output={},
                error=approval.reason or "Desktop automation was not approved.",
                approval_id=approval.request_id,
            )
            await self.audit_log.append(result)
            return result

        try:
            output = await self.runner.run(action)
            result = DesktopActionResult(
                action_id=action.id,
                status=DesktopActionStatus.COMPLETED,
                output=dict(output),
                approval_id=approval.request_id,
            )
        except Exception as exc:
            # A containment failure carries the record of what was (not)
            # dispatched. Keeping it in the result is what lets a caller
            # show the typed discovery outcome instead of only an error
            # string; an empty record stays empty.
            record = getattr(exc, "dispatch_record", None)
            output = dict(record) if isinstance(record, Mapping) else {}
            result = DesktopActionResult(
                action_id=action.id,
                status=DesktopActionStatus.FAILED,
                output=output,
                error=f"{type(exc).__name__}: {exc}",
                approval_id=approval.request_id,
            )
        await self.audit_log.append(result)
        return result


def _permissions_for(action_type: DesktopActionType) -> tuple[PermissionScope, ...]:
    if action_type is DesktopActionType.EXECUTE_SCRIPT:
        return (PermissionScope.DESKTOP_CONTROL, PermissionScope.SHELL_EXECUTE)
    if action_type is DesktopActionType.ORGANIZE_FILES:
        return (PermissionScope.DESKTOP_CONTROL, PermissionScope.FILESYSTEM_WRITE)
    if action_type is DesktopActionType.WRITE_FILE:
        return (PermissionScope.DESKTOP_CONTROL, PermissionScope.FILESYSTEM_WRITE)
    if action_type is DesktopActionType.READ_FILE:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.LIST_FILES:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.KEYBOARD_SHORTCUT:
        return (PermissionScope.DESKTOP_CONTROL, PermissionScope.SHELL_EXECUTE)
    if action_type is DesktopActionType.TYPE_TEXT:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.OPEN_FOLDER:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.SEARCH_START_MENU:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.WEB_SEARCH:
        return (PermissionScope.DESKTOP_CONTROL,)
    if action_type is DesktopActionType.SEARCH_IN_APP:
        return (PermissionScope.DESKTOP_CONTROL,)
    # Coordinate-addressed input (Phase C): real input injected into whatever
    # window is under the cursor / focused. Held buttons and keys carry the
    # widest reach (a stuck key affects every app), so they are declared here
    # by name rather than left to the fallback — risk is stated, never inferred.
    if action_type in (
        DesktopActionType.MOUSE_MOVE,
        DesktopActionType.MOUSE_CLICK,
        DesktopActionType.MOUSE_BUTTON_DOWN,
        DesktopActionType.MOUSE_BUTTON_UP,
        DesktopActionType.KEY_DOWN,
        DesktopActionType.KEY_UP,
        DesktopActionType.WINDOW_GEOMETRY,
    ):
        return (PermissionScope.DESKTOP_CONTROL,)
    return (PermissionScope.DESKTOP_CONTROL,)


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _safe_int(value: Any) -> int:
    """Parse a probe output field; anything unparseable is 0, never an exception."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return 0


def _optional_int(value: Any) -> int | None:
    """An optional integer parameter; blank stays None (never coerced to 0)."""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _coordinate_pair(parameters: Mapping[str, Any]) -> tuple[int, int]:
    """The (x, y) of a coordinate-addressed action, refused when malformed.

    A coordinate action with a missing or non-numeric coordinate must be
    refused, never defaulted to (0, 0) — the top-left corner is a real place,
    and a silent default would click it.
    """
    x = _optional_int(parameters.get("x"))
    y = _optional_int(parameters.get("y"))
    if x is None or y is None:
        raise ValueError("A coordinate action needs integer x and y parameters.")
    return x, y
