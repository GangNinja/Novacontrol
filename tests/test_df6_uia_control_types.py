"""DF-6 control-type mapping: identifiers, canonical names, filtering parity.

Windows speaks numbers (``UIA_EditControlTypeId`` is ``50004``); requests speak
names. ``novacontrol.desktop.uia_control_types`` is the only place that mapping
lives, and ``test_the_table_matches_the_installed_typelib`` proves the table
against the typelib actually installed on this machine rather than against a
memory of it. Everything else here uses simulated trees or a fake COM element —
it is logic evidence, not live Windows evidence.
"""

from __future__ import annotations

import sys
import unittest
from typing import Any

from novacontrol.desktop.uia import (
    ComtypesUiaBackend,
    UiaAdapter,
    UiaDiscoveryOutcome,
    UiaDiscoveryRequest,
    UiaElement,
    rank_candidates,
)
from novacontrol.desktop.uia_control_types import (
    CONTROL_TYPE_IDS,
    CONTROL_TYPES,
    control_type_id,
    control_type_key,
    control_type_name,
    is_known_control_type,
)

WINDOW = 917746
PID = 22888


def element(
    runtime: tuple[int, ...],
    name: str,
    *,
    control_type: Any = "CheckBox",
    automation_id: str = "",
    patterns: tuple[str, ...] = ("TogglePattern",),
) -> UiaElement:
    return UiaElement(
        runtime_id=runtime,
        name=name,
        automation_id=automation_id,
        control_type=control_type,
        pid=PID,
        window_handle=0,
        top_level_handle=WINDOW,
        patterns=frozenset(patterns),
        ancestors=("Export", "NovaProbe"),
    )


def request(**overrides: Any) -> UiaDiscoveryRequest:
    base: dict[str, Any] = {
        "window_handle": WINDOW,
        "window_pid": PID,
        "name": "Include subfolders",
        "operation": "toggle",
    }
    base.update(overrides)
    return UiaDiscoveryRequest(**base)


class StaticTree:
    """A tree the test owns; the second (reacquisition) read is the same tree."""

    def __init__(self, elements: tuple[UiaElement, ...]) -> None:
        self.elements = elements
        self.calls: list[str] = []
        self.transport_events: list[str] = []

    def availability(self) -> tuple[bool, str]:
        return True, "simulated tree"

    def enumerate_window(self, window_handle: int, window_pid: int) -> tuple[UiaElement, ...]:
        self.calls.append("enumerate")
        return tuple(self.elements)

    def resolve(self, target: Any) -> tuple[UiaElement, ...]:
        self.calls.append("resolve")
        return tuple(
            item
            for item in self.elements
            if (not target.automation_id or item.automation_id == target.automation_id)
            and (not target.name or item.name == target.name)
        )


class _ComElement:
    """The property surface ``ComtypesUiaBackend._describe`` reads."""

    def __init__(
        self, *, control_type: int, name: str = "Message:", automation_id: str = ""
    ) -> None:
        self.CurrentControlType = control_type
        self.CurrentName = name
        self.CurrentAutomationId = automation_id
        self.CurrentProcessId = PID
        self.CurrentNativeWindowHandle = 4242
        self.CurrentIsEnabled = True
        self.CurrentIsOffscreen = False
        self.CurrentClassName = "WindowsForms10.EDIT.app.0.1"
        self.CurrentFrameworkId = "WinForm"

    def GetRuntimeId(self) -> tuple[int, ...]:
        return (42, 132898)


class ControlTypeTableTests(unittest.TestCase):
    def test_every_identifier_maps_to_its_canonical_name(self) -> None:
        self.assertEqual(len(CONTROL_TYPE_IDS), 41)
        for identifier, name in CONTROL_TYPE_IDS.items():
            with self.subTest(identifier=identifier, name=name):
                self.assertEqual(control_type_name(identifier), name)
                self.assertEqual(control_type_name(str(identifier)), name)
                self.assertEqual(control_type_id(name), identifier)
                self.assertTrue(is_known_control_type(identifier))
                self.assertEqual(control_type_key(identifier), name.lower())

    def test_names_are_unique(self) -> None:
        names = list(CONTROL_TYPE_IDS.values())
        self.assertEqual(len(names), len(set(names)))

    def test_the_table_matches_the_installed_typelib(self) -> None:
        """The identifiers come from the platform, not from a plausible guess."""
        if sys.platform != "win32":
            self.skipTest("The UIAutomationCore typelib is Windows-only.")
        import comtypes.client

        module = comtypes.client.GetModule("UIAutomationCore.dll")
        constants = {
            name: value
            for name, value in vars(module).items()
            if name.startswith("UIA_") and name.endswith("ControlTypeId")
        }
        self.assertEqual(len(constants), 41)
        self.assertEqual({int(value) for value in constants.values()}, set(CONTROL_TYPE_IDS))
        for identifier, canonical in CONTROL_TYPE_IDS.items():
            enum_name = f"UIA_{canonical}ControlTypeId"
            with self.subTest(identifier=identifier, enum=enum_name):
                self.assertIn(enum_name, constants)
                self.assertEqual(int(constants[enum_name]), identifier)

    def test_unknown_numeric_identifier_is_explicit(self) -> None:
        self.assertEqual(control_type_name(50099), "Unknown(50099)")
        self.assertEqual(control_type_name("50099"), "Unknown(50099)")
        # An unknown identifier has no matching key at all: it can never equal a
        # requested type, so it cannot be "close enough" to one.
        self.assertEqual(control_type_key(50099), "")
        self.assertFalse(is_known_control_type(50099))
        self.assertEqual(control_type_id(50099), 50099)

    def test_zero_and_empty_are_not_a_control_type(self) -> None:
        for value in (0, "", None, "   "):
            with self.subTest(value=value):
                self.assertEqual(control_type_name(value), "")
                self.assertEqual(control_type_key(value), "")
                self.assertEqual(control_type_id(value), 0)

    def test_case_and_separator_insensitive_matching(self) -> None:
        for spelling in ("CheckBox", "checkbox", "CHECKBOX", "check box", "check_box", "check-box"):
            with self.subTest(spelling=spelling):
                self.assertEqual(control_type_name(spelling), "CheckBox")
                self.assertEqual(control_type_key(spelling), "checkbox")
                self.assertEqual(control_type_id(spelling), 50002)

    def test_a_custom_name_is_kept_but_never_matches(self) -> None:
        self.assertEqual(control_type_name("Frobnicator"), "Frobnicator")
        self.assertEqual(control_type_key("Frobnicator"), "")
        self.assertFalse(is_known_control_type("Frobnicator"))

    def test_control_types_are_the_inverse_of_the_table(self) -> None:
        for key, identifier in CONTROL_TYPES.items():
            with self.subTest(key=key):
                self.assertEqual(control_type_id(key), identifier)


class ComNormalizationTests(unittest.TestCase):
    def _backend(self) -> ComtypesUiaBackend:
        backend = ComtypesUiaBackend()
        # These three touch live COM; the element itself is a fake, so the
        # property surface under test is the one that matters.
        backend._patterns = lambda el: frozenset({"ValuePattern"})  # type: ignore[method-assign]
        backend._top_level_handle = lambda el: WINDOW  # type: ignore[method-assign]
        backend._ancestors = lambda el: ("NovaUiaProbe",)  # type: ignore[method-assign]
        return backend

    def test_describe_turns_the_numeric_identifier_into_a_canonical_name(self) -> None:
        described = self._backend()._describe(_ComElement(control_type=50004))
        self.assertEqual(described.control_type, "Edit")
        self.assertEqual(described.control_type_id, 50004)
        self.assertEqual(described.to_dict()["control_type_id"], 50004)

    def test_describe_keeps_an_unknown_identifier_explicit(self) -> None:
        described = self._backend()._describe(_ComElement(control_type=50099))
        self.assertEqual(described.control_type, "Unknown(50099)")
        self.assertEqual(control_type_key(described.control_type), "")

    def test_simulated_and_com_elements_share_semantics(self) -> None:
        com_backed = self._backend()._describe(_ComElement(control_type=50004))
        simulated = element(
            (42, 132898), "Message:", control_type="Edit", patterns=("ValuePattern",)
        )
        compared = (
            "control_type",
            "control_type_id",
            "name",
            "automation_id",
            "pid",
            "top_level_handle",
        )
        for field in compared:
            with self.subTest(field=field):
                self.assertEqual(getattr(com_backed, field), getattr(simulated, field))
        self.assertEqual(
            com_backed.to_dict()["control_type"], simulated.to_dict()["control_type"]
        )

    def test_a_request_type_is_normalized_the_same_way(self) -> None:
        # ``rank_candidates`` compares keys, so the spelling in a request and the
        # number a provider reports reach the same comparison.
        candidates, rejected = rank_candidates(
            request(name="Include subfolders", control_type="check box"),
            (element((1, 1), "Include subfolders", control_type=50002),),
        )
        self.assertEqual(rejected, ())
        self.assertEqual(len(candidates), 1)


class DiscoveryFilteringTests(unittest.IsolatedAsyncioTestCase):
    async def _discover(self, backend: StaticTree, **overrides: Any):
        return await UiaAdapter(backend).discover(request(**overrides))

    async def test_a_human_readable_filter_matches_a_com_backed_checkbox(self) -> None:
        tree = (
            element((2, 1), "Include subfolders", control_type=50002, patterns=("TogglePattern",)),
            element((2, 2), "Include subfolders", control_type=50000, patterns=("InvokePattern",)),
        )
        discovery = await self._discover(
            StaticTree(tree), control_type="CheckBox", operation=None
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH, discovery.detail)
        self.assertEqual(discovery.chosen.element.runtime_id, (2, 1))
        self.assertEqual(discovery.chosen.element.control_type, "CheckBox")

    async def test_edit_text_button_and_checkbox_stay_distinct(self) -> None:
        tree = (
            element(
                (3, 1),
                "Message",
                control_type=50004,
                patterns=("ValuePattern",),
                automation_id="txt",
            ),
            element((3, 2), "Message", control_type=50020, patterns=()),
            element((3, 3), "Message", control_type=50000, patterns=("InvokePattern",)),
            element((3, 4), "Message", control_type=50002, patterns=("TogglePattern",)),
        )
        expected = {
            "Edit": (3, 1),
            "Text": (3, 2),
            "Button": (3, 3),
            "CheckBox": (3, 4),
        }
        for name, runtime in expected.items():
            with self.subTest(control_type=name):
                discovery = await self._discover(
                    StaticTree(tree), name="Message", control_type=name, operation=None
                )
                self.assertIs(discovery.outcome, UiaDiscoveryOutcome.UNIQUE_MATCH, discovery.detail)
                self.assertEqual(discovery.chosen.element.runtime_id, runtime)
                self.assertEqual(discovery.chosen.element.control_type, name)

    async def test_an_unknown_type_cannot_satisfy_a_specific_request(self) -> None:
        tree = (element((4, 1), "Include subfolders", control_type=50099),)
        discovery = await self._discover(
            StaticTree(tree), control_type="CheckBox", operation=None
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.NO_MATCH)
        self.assertEqual(discovery.rejected[0]["reason"], "control_type")
        self.assertEqual(discovery.action_parameters(), {})

    async def test_an_unknown_requested_type_matches_nothing(self) -> None:
        tree = (element((5, 1), "Include subfolders", control_type=50099),)
        discovery = await self._discover(
            StaticTree(tree), control_type="Frobnicator", operation=None
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.NO_MATCH)

    async def test_an_unknown_type_does_not_satisfy_another_unknown(self) -> None:
        # Two different unknown identifiers must never be "the same type".
        tree = (
            element((6, 1), "Include subfolders", control_type=50099),
            element((6, 2), "Include subfolders", control_type=50098),
        )
        discovery = await self._discover(
            StaticTree(tree), control_type="Unknown(50099)", operation=None
        )
        self.assertIs(discovery.outcome, UiaDiscoveryOutcome.NO_MATCH)

    async def test_ranking_stays_deterministic_with_unknown_types(self) -> None:
        tree = (
            element((7, 1), "Include subfolders", control_type=50099),
            element((7, 2), "Include subfolders", control_type=50002),
            element((7, 3), "Include subfolders", control_type=50004, patterns=("ValuePattern",)),
        )
        candidates, rejected = rank_candidates(
            request(operation=None, control_type="CheckBox"), tree
        )
        self.assertEqual([item.element.runtime_id for item in candidates], [(7, 2)])
        self.assertEqual([item["reason"] for item in rejected], ["control_type", "control_type"])
        self.assertEqual(rejected[0]["control_type"], "Unknown(50099)")


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
