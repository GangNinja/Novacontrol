"""Canonical Windows UI Automation control-type names — the ONE mapping.

Windows reports a control's type as a numeric ``UIA_ControlTypePropertyId`` value
(an Edit is ``50004``), so a human-readable filter such as ``CheckBox`` cannot
match a live element without a mapping. That mapping lives here and nowhere
else: the COM backend, the discovery ranking and the controller all call
:func:`control_type_name` / :func:`control_type_key`.

Source of the identifiers: the ``UIA_*ControlTypeId`` constants of the UI
Automation API as exposed by the ``UIAutomationCore`` typelib on this platform
(``IUIAutomationControlType``, ``UIAutomationClient.h``). They are not guessed:
``tests/test_df6_uia_control_types.py`` reads every constant from the installed
typelib and fails if this table disagrees with it.

Three semantics, deliberately separate:

``control_type_name``
    The canonical display name (``"CheckBox"``). An unknown numeric identifier
    becomes ``"Unknown(50099)"`` — never a plausible-looking type.
``control_type_key``
    The normalized matching key (``"checkbox"``). Unknown identifiers return
    ``""``, which can never satisfy a requested control type.
``control_type_id``
    The raw numeric identifier, kept as diagnostic metadata.
"""

from __future__ import annotations

import re

__all__ = [
    "CHECKBOX",
    "CONTROL_TYPES",
    "CONTROL_TYPE_IDS",
    "control_type_id",
    "control_type_key",
    "control_type_name",
    "is_known_control_type",
]

CHECKBOX = "CheckBox"

#: ``UIA_<Name>ControlTypeId`` -> canonical name. Ordered as in the typelib.
CONTROL_TYPE_IDS: dict[int, str] = {
    50000: "Button",
    50001: "Calendar",
    50002: "CheckBox",
    50003: "ComboBox",
    50004: "Edit",
    50005: "Hyperlink",
    50006: "Image",
    50007: "ListItem",
    50008: "List",
    50009: "Menu",
    50010: "MenuBar",
    50011: "MenuItem",
    50012: "ProgressBar",
    50013: "RadioButton",
    50014: "ScrollBar",
    50015: "Slider",
    50016: "Spinner",
    50017: "StatusBar",
    50018: "Tab",
    50019: "TabItem",
    50020: "Text",
    50021: "ToolBar",
    50022: "ToolTip",
    50023: "Tree",
    50024: "TreeItem",
    50025: "Custom",
    50026: "Group",
    50027: "Thumb",
    50028: "DataGrid",
    50029: "DataItem",
    50030: "Document",
    50031: "SplitButton",
    50032: "Window",
    50033: "Pane",
    50034: "Header",
    50035: "HeaderItem",
    50036: "Table",
    50037: "TitleBar",
    50038: "Separator",
    50039: "SemanticZoom",
    50040: "AppBar",
}

#: Normalized name -> numeric identifier (the inverse view, same data).
CONTROL_TYPES: dict[str, int] = {}


def _squash(value: str) -> str:
    """One normalization for matching: letters/digits only, lower-cased.

    ``"CheckBox"``, ``"check box"``, ``"check_box"`` and ``"CHECK-BOX"`` are the
    same control type to a person, so they must be the same key to the matcher.
    """
    return re.sub(r"[^a-z0-9]", "", value.lower())


for _identifier, _name in CONTROL_TYPE_IDS.items():
    CONTROL_TYPES[_squash(_name)] = _identifier
del _identifier, _name


def _numeric(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def control_type_name(value: object) -> str:
    """The canonical name for a control type, or ``"Unknown(<id>)"``.

    A non-numeric string is treated as a name: a known name returns its canonical
    spelling, anything else is returned trimmed as given (a caller's own label)
    — but :func:`control_type_key` will refuse to match it, so it cannot
    accidentally select a control.
    """
    number = _numeric(value)
    if number is not None:
        if number <= 0:
            return ""
        known = CONTROL_TYPE_IDS.get(number)
        return known if known is not None else f"Unknown({number})"
    text = str(value or "").strip()
    if not text:
        return ""
    known_id = CONTROL_TYPES.get(_squash(text))
    if known_id is not None:
        return CONTROL_TYPE_IDS[known_id]
    return text


def control_type_key(value: object) -> str:
    """The matching key, or ``""`` when the type is unknown.

    An empty key can never equal a requested key, which is what makes an unknown
    control type unsatisfiable instead of "probably close enough".
    """
    number = _numeric(value)
    if number is not None:
        known = CONTROL_TYPE_IDS.get(number)
        return _squash(known) if known is not None else ""
    text = str(value or "").strip()
    if not text:
        return ""
    key = _squash(text)
    return key if key in CONTROL_TYPES else ""


def control_type_id(value: object) -> int:
    """The raw numeric identifier, or ``0`` when it cannot be determined."""
    number = _numeric(value)
    if number is not None:
        return number
    return CONTROL_TYPES.get(_squash(str(value or "")), 0)


def is_known_control_type(value: object) -> bool:
    return bool(control_type_key(value))
