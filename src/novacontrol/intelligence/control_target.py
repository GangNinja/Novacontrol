"""Deterministic reader for *\"find THIS control\"* requests.

The UIA transport takes a typed :class:`UiaDiscoveryRequest`; this module is the
one place a sentence becomes one. It reads only *discovery* intent — the
sentence asks to locate something. It deliberately does not read action intent:
"click the Save button" is not turned into a discovery plus a click here,
because a located control is not an approved action.

Extraction, in the order the grammar is applied:

* trigger — ``find``/``locate``/``look for``/``search for``/``where is``/
  ``is there``/``identify``/``discover`` (or a bare ``<type> named <name>``).
* accessible name — quoted, or ``named``/``called``/``labelled``, or the words
  before a control-type noun.
* control type — a human noun (``checkbox``, ``text field``, ``button``, ...)
  or an explicit ``control type <Name>``, normalized to a canonical name by
  :mod:`novacontrol.desktop.uia_control_types`.
* parent context — ``in|inside|within the X dialog|window|panel|form``.
* automation id — ``automation id txtMessage`` / ``id: txtMessage``.
* a generic element word (``control``/``element``/``widget``) beside a name —
  ``find the control named Apply`` names a control without naming its type.
* operation — only as a *constraint* ("find the Apply button so I can press
  it" keeps the InvokePattern requirement). It never authorizes the press.

Nothing here carries a window identity: which window may be inspected is decided
by the caller from what it actually observed, never by the sentence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from novacontrol.desktop.uia import UiaOperation
from novacontrol.desktop.uia_control_types import control_type_name

__all__ = ["ControlRequest", "parse_control_request"]

#: Human noun -> canonical UIA control type. Longest nouns are matched first.
_CONTROL_NOUNS: tuple[tuple[str, str], ...] = (
    ("check box", "CheckBox"),
    ("checkbox", "CheckBox"),
    ("checkbutton", "CheckBox"),
    ("radio button", "RadioButton"),
    ("toggle button", "CheckBox"),
    ("text field", "Edit"),
    ("text box", "Edit"),
    ("textbox", "Edit"),
    ("input field", "Edit"),
    ("input box", "Edit"),
    ("combo box", "ComboBox"),
    ("combobox", "ComboBox"),
    ("drop down", "ComboBox"),
    ("dropdown", "ComboBox"),
    ("list item", "ListItem"),
    ("list box", "List"),
    ("listbox", "List"),
    ("pull down", "ComboBox"),
    ("menu item", "MenuItem"),
    ("menu bar", "MenuBar"),
    ("tree item", "TreeItem"),
    ("tree view", "Tree"),
    ("tab item", "TabItem"),
    ("tab control", "Tab"),
    ("data grid", "DataGrid"),
    ("datagrid", "DataGrid"),
    ("progress bar", "ProgressBar"),
    ("status bar", "StatusBar"),
    ("scroll bar", "ScrollBar"),
    ("title bar", "TitleBar"),
    ("tool bar", "ToolBar"),
    ("toolbar", "ToolBar"),
    ("tool tip", "ToolTip"),
    ("split button", "SplitButton"),
    ("header item", "HeaderItem"),
    ("push button", "Button"),
    ("hyperlink", "Hyperlink"),
    ("link", "Hyperlink"),
    ("label", "Text"),
    ("slider", "Slider"),
    ("spinner", "Spinner"),
    ("button", "Button"),
    ("edit", "Edit"),
    ("image", "Image"),
    ("picture", "Image"),
    ("pane", "Pane"),
    ("panel", "Pane"),
    ("group", "Group"),
    ("table", "Table"),
    ("document", "Document"),
    ("window", "Window"),
    ("header", "Header"),
    ("menu", "Menu"),
    ("list", "List"),
    ("tree", "Tree"),
    ("tab", "Tab"),
    ("field", "Edit"),
    ("text", "Text"),
)

_TRIGGER = re.compile(
    r"\b(find|locate|look for|search for|where is|where's|is there|identify|discover"
    r"|point (?:me )?(?:to|at))\b",
    re.IGNORECASE,
)
#: A generic element word ("find the control named Apply"). It selects no
#: control TYPE, but it does say the sentence is about an element, so a name
#: given beside it is a real selector rather than a search phrase.
_GENERIC_NOUN = re.compile(r"\b(?:control|element|widget)s?\b", re.IGNORECASE)
#: Words that name a control instead of describing it ("the button named Apply").
_NAMING_WORDS = re.compile(
    r"\b(named|called|labelled|labeled|automation id)\b", re.IGNORECASE
)
_NAMED = re.compile(
    r"\b(?:named|called|labelled|labeled|titled|captioned)\s+[\"']?([^\"',.;]+?)[\"']?"
    r"(?=\s+(?:in|inside|within|on|dialog|window|panel|form|but|and|so)\b|[,.;]|$)",
    re.IGNORECASE,
)
_QUOTED = re.compile(r"[\"']([^\"']{1,120})[\"']")
_AUTOMATION_ID = re.compile(
    r"\bautomation\s*id\b\s*(?:is|of|:|=)?\s*[\"']?([A-Za-z0-9_.:-]+)",
    re.IGNORECASE,
)
_CONTEXT = re.compile(
    r"\b(?:in|inside|within|under|on)\s+(?:the\s+)?([A-Za-z0-9_.\- ]{1,60}?)\s+"
    r"(?:dialog|dialogue|window|panel|form|sheet|box)\b",
    re.IGNORECASE,
)
_OPERATION_WORDS: tuple[tuple[str, UiaOperation], ...] = (
    (r"\b(type|enter|set|fill)\b", UiaOperation.SET_VALUE),
    (r"\b(check|uncheck|toggle|switch)\b", UiaOperation.TOGGLE),
    (r"\b(select|choose|highlight)\b", UiaOperation.SELECT),
    (r"\b(click|press|push|invoke|hit|tap)\b", UiaOperation.INVOKE),
)
#: Words that make a sentence *ask for an action* rather than an inspection.
_ACTION_WORDS = re.compile(
    r"\b(click|press|push|tap|invoke|toggle|check|uncheck|select|choose|type|enter|fill|set)\b",
    re.IGNORECASE,
)
_NEGATED_ACTION = re.compile(
    r"\b(?:do not|don't|dont|without|never|but not)\b[^.].{0,40}?"
    r"\b(?:click|clicking|press|pressing|push|toggle|toggle it|check it"
    r"|select|selecting|type|typing)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class ControlRequest:
    """A typed description of one control, with no window identity attached."""

    name: str = ""
    automation_id: str = ""
    control_type: str = ""
    context: tuple[str, ...] = ()
    operation: UiaOperation | None = None
    #: True when the sentence also asks for an action. The interpreter keeps the
    #: discovery and the action separate: this flag is reported, never acted on.
    action_requested: bool = False
    raw: str = ""

    @property
    def has_selector(self) -> bool:
        return bool(self.name or self.automation_id)

    @property
    def inspection_only(self) -> bool:
        return not self.action_requested

    def to_parameters(self) -> dict[str, object]:
        """Action parameters for ``UIA_DISCOVER`` — everything but the window."""
        parameters: dict[str, object] = {}
        if self.name:
            parameters["name"] = self.name
        if self.automation_id:
            parameters["automation_id"] = self.automation_id
        if self.control_type:
            parameters["control_type"] = self.control_type
        if self.context:
            parameters["context"] = list(self.context)
        if self.operation is not None:
            parameters["operation"] = self.operation.value
        return parameters

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "automation_id": self.automation_id,
            "control_type": self.control_type,
            "context": list(self.context),
            "operation": self.operation.value if self.operation is not None else "",
            "action_requested": self.action_requested,
            "raw": self.raw,
        }


def _control_type_of(text: str) -> str:
    explicit = re.search(
        r"\bcontrol\s*type\b\s*(?:is|=|:|of)?\s*[\"']?([A-Za-z ]{2,30})", text, re.IGNORECASE
    )
    if explicit:
        name = control_type_name(explicit.group(1).strip())
        if name and not name.startswith("Unknown"):
            return name
    lowered = text.lower()
    for noun, canonical in _CONTROL_NOUNS:
        if re.search(rf"\b{re.escape(noun)}s?\b", lowered):
            return canonical
    return ""


def _operation_of(text: str) -> UiaOperation | None:
    for pattern, operation in _OPERATION_WORDS:
        if re.search(pattern, text, re.IGNORECASE):
            return operation
    return None


def parse_control_request(text: str) -> ControlRequest | None:
    """Read a discovery request from one sentence, or ``None``.

    ``None`` means "this is not a request to locate a control": it is not an
    error, and the caller must leave the sentence to its existing path.
    """
    sentence = " ".join(str(text or "").split())
    if not sentence:
        return None
    triggered = bool(_TRIGGER.search(sentence))
    control_type = _control_type_of(sentence)
    if not triggered and not control_type:
        return None
    # Without a trigger verb, only an explicit name/id makes this a request.
    if not triggered and not _NAMING_WORDS.search(sentence):
        return None

    automation_id = ""
    id_match = _AUTOMATION_ID.search(sentence)
    if id_match:
        # An automation id is an identifier: never keep sentence punctuation.
        automation_id = id_match.group(1).strip().strip("\"'").rstrip(".,;:")

    name = ""
    named = _NAMED.search(sentence)
    quoted = _QUOTED.search(sentence)
    if named:
        name = named.group(1).strip()
    elif quoted:
        name = quoted.group(1).strip()

    context: tuple[str, ...] = ()
    ctx = _CONTEXT.search(sentence)
    if ctx:
        phrase = ctx.group(1).strip(" ,")
        # Drop leading articles the regex may swallow ("the export dialog").
        phrase = re.sub(r"^(?:a|an|the)\s+", "", phrase, flags=re.IGNORECASE).strip()
        if phrase:
            context = (phrase,)

    if not name and not automation_id and control_type:
        # "Find the Include subfolders checkbox in the Export dialog": the words
        # between the article and the control-type noun are the name.
        noun = next(
            (
                candidate_noun
                for candidate_noun, canonical in _CONTROL_NOUNS
                if canonical == control_type
                and re.search(rf"\b{re.escape(candidate_noun)}s?\b", sentence.lower())
            ),
            "",
        )
        if noun:
            pattern = re.compile(
                rf"\b(?:the|a|an)\s+(.+?)\s+{re.escape(noun)}s?\b", re.IGNORECASE
            )
            found = pattern.search(sentence)
            if found:
                candidate = found.group(1).strip(" ,")
                candidate = re.sub(
                    r"^(?:find|locate|look for|search for|where is|identify"
                    r"|discover|is there)\s+",
                    "",
                    candidate,
                    flags=re.IGNORECASE,
                ).strip(" ,")
                candidate = re.sub(
                    r"^(?:a|an|the)\s+", "", candidate, flags=re.IGNORECASE
                ).strip()
                if candidate:
                    name = candidate

    negated = bool(_NEGATED_ACTION.search(sentence))
    action_requested = bool(_ACTION_WORDS.search(sentence)) and not negated
    # "Find the Save button, but do not click it yet." stays an inspection: a
    # located control is not an approved action, so the operation is not kept.
    operation = None if (negated or not action_requested) else _operation_of(sentence)

    generic = bool(_GENERIC_NOUN.search(sentence))
    if not control_type and not automation_id and not (generic and name):
        # A sentence can start with "find" and still be about something else
        # ("find a restaurant"): without a control noun, an element word beside a
        # name, or an automation id there is no control description here, so the
        # caller keeps its own path.
        return None

    # A control-type-only phrase ("find the checkbox") names no element in
    # particular, but it IS a discovery request: the transport reports ambiguity
    # rather than guessing which checkbox was meant.
    return ControlRequest(
        name=name,
        automation_id=automation_id,
        control_type=control_type,
        context=context,
        operation=operation,
        action_requested=action_requested,
        raw=sentence,
    )
