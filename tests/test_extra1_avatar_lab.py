"""Extra 1 — the Bible Strong Avatar Lab integration contract.

These tests are deliberately about the integration, not about drawing: the
character is a file exported from Bible Strong Avatar Lab and rendered by that
project's own runtime. What is asserted here is that

* the exported file is present, is the same file in both applications, and is
  never replaced by a hand-made character;
* the official MIT packages are vendored/locked with their licence, and the
  renderer's API (not a reimplementation) is the one called;
* every application event the brief requires maps to a state the published
  catalogue actually has;
* exploration stays read-only;
* the existing bottom companion tab is still there.
"""

from __future__ import annotations

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = ROOT / "src" / "novacontrol" / "web" / "static"
NOVAMARKET = ROOT / "novamarket" / "web"

DEFINITION = STATIC / "companion" / "nova.avatar.json"
MARKET_DEFINITION = NOVAMARKET / "src" / "companion" / "avatar" / "nova.avatar.json"
VENDOR = STATIC / "vendor" / "bible-strong"
BUNDLE = VENDOR / "nova-avatar-runtime.js"
BRIDGE = STATIC / "js" / "companion-avatar.js"
INDEX = STATIC / "index.html"
PRESENCE = NOVAMARKET / "src" / "companion" / "avatar" / "presence.ts"
MARKET_AVATAR = NOVAMARKET / "src" / "companion" / "avatar" / "NovaAvatar.tsx"
MARKET_SHELL = NOVAMARKET / "src" / "companion" / "avatar" / "NovaPresence.tsx"
MARKET_APP = NOVAMARKET / "src" / "App.tsx"
MARKET_DOCK = NOVAMARKET / "src" / "companion" / "Companion.tsx"

# The published catalogue, read from the vendored runtime in the live app.
# Kept here as the set the mapping is allowed to name.
CATALOGUE_STATES = {
    "idle", "listening", "thinking", "streaming", "searching", "reading", "working",
    "coding", "running", "computing", "controlling", "waiting", "blocked", "finished",
    "failed", "sleeping", "waking", "happy", "excited", "laughing", "proud", "curious",
    "playful", "shy", "surprised", "suspicious", "angry", "confused", "sad", "drowsy",
    "bored", "scared", "celebrate", "approving", "progress", "spawning", "dictating",
    "sending", "receiving", "uploading", "writing", "alerting", "bouncing",
    "powering-down", "humming", "notifying", "dragging", "logo", "showcase", "turntable",
}

CATALOGUE_FACES = {
    "neutral", "happy", "surprised", "sad", "sleepy", "squinted", "calm", "inspecting",
    "confused",
}


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


class ExportedAvatarTests(unittest.TestCase):
    """The character is an exported file, present and shared by both apps."""

    def test_the_exported_avatar_is_installed(self) -> None:
        self.assertTrue(DEFINITION.is_file(), f"no exported avatar at {DEFINITION}")
        definition = json.loads(read(DEFINITION))
        self.assertIn("schema", definition, "not a lab-exported avatar file")
        self.assertIn("body", definition)
        self.assertIn("primary", definition["body"])
        self.assertIn("body", definition["colors"])
        self.assertIn("eyes", definition["colors"])
        # A colour the studio exported, not one invented here.
        self.assertRegex(definition["colors"]["body"], r"^#[0-9a-f]{6}$")
        self.assertRegex(definition["colors"]["eyes"], r"^#[0-9a-f]{6}$")

    def test_the_exported_avatar_has_a_real_face_and_expressions(self) -> None:
        """A body-only export renders as a featureless blob (the 2026-12-02 bug).

        The lab's schema carries the face in `expressions`, not in a `face`
        block. Rows must declare visible eyes; the shipped placeholder declared
        1x1 eyes and disabled nose/mouth, which is exactly a cyan capsule.
        """
        definition = json.loads(read(DEFINITION))
        expressions = definition.get("expressions") or {}
        self.assertIn("neutral", expressions, "the export has no neutral expression")
        neutral = expressions["neutral"]
        eyes = neutral.get("eyes") or {}
        for side in ("left", "right"):
            eye = eyes.get(side) or {}
            self.assertGreaterEqual(float(eye.get("width", 0)), 10, f"{side} eye is invisible")
            self.assertGreaterEqual(float(eye.get("height", 0)), 10, f"{side} eye is invisible")
        self.assertGreaterEqual(float(eyes.get("spacing", 0)), 10, "the eyes are on top of each other")
        # Expressions are the official mechanism for the face changing; one is not enough.
        self.assertGreaterEqual(len(expressions), 4, "the export cannot change expression")
        self.assertIn("neutral", definition.get("expressionOrder", []))

    def test_both_applications_use_the_very_same_file(self) -> None:
        self.assertTrue(MARKET_DEFINITION.is_file(), "NovaMarket has no avatar file")
        self.assertEqual(
            DEFINITION.read_bytes(),
            MARKET_DEFINITION.read_bytes(),
            "the two applications drifted onto different avatar files",
        )

    def test_the_left_companion_keeps_its_own_energy_core(self) -> None:
        """Two placements, two characters: the sidebar card is NOT the avatar."""
        index = read(INDEX)
        self.assertIn('id="companionCore"', index, "the original left sentinel is missing")
        self.assertIn('class="companion-core-svg"', index, "the left sentinel lost its visual container")
        self.assertIn('data-core-part="optic"', index, "the left sentinel lost its optical aperture")
        self.assertIn('data-core-part="orbit"', index, "the left sentinel lost its gyroscopic planes")
        self.assertNotIn('id="novaAvatarStageMount"', index, "the Bible Strong avatar took over the left companion")
        self.assertNotIn('id="novaAvatarPanelMount"', index, "the workspace portrait became the Bible Strong avatar")
        self.assertIn('class="companion-core-portrait"', index, "the workspace core lost its original character")

    def test_only_the_floating_companion_uses_the_official_runtime(self) -> None:
        index = read(INDEX)
        self.assertIn('id="novaAvatarFloatMount"', index)
        floating = index[index.index('id="novaFloat"'):]
        self.assertIn('id="novaAvatarFloatMount"', floating)
        self.assertNotIn("data-cp=", floating, "the floating companion still carries hand-drawn parts")
        self.assertNotIn('id="companionFace"', floating)
        bridge = read(BRIDGE)
        self.assertNotIn('"stage"', bridge, "the bridge still mounts a stage instance")
        self.assertNotIn('id="novaAvatarStageMount"', bridge)

    def test_novamarket_does_not_draw_its_own_character(self) -> None:
        dock = read(MARKET_DOCK)
        self.assertNotIn('viewBox="0 0 200 200"', dock, "the hand-drawn NovaMarket character survived")
        self.assertIn("NovaAvatar", dock, "the dock does not render the official character")
        self.assertIn('from "./avatar/NovaAvatar"', dock)


class OfficialRuntimeTests(unittest.TestCase):
    """The MIT runtime is vendored unmodified, with its licence and its API."""

    def test_the_vendored_packages_keep_their_mit_licence(self) -> None:
        for package in ("avatar-core", "avatar-web"):
            with self.subTest(package=package):
                licence = VENDOR / package / "LICENSE"
                self.assertTrue(licence.is_file(), f"{package} lost its licence")
                text = read(licence)
                self.assertTrue(text.startswith("MIT License"), f"{package} is not MIT")
                meta = json.loads(read(VENDOR / package / "package.json"))
                self.assertEqual(meta["license"], "MIT")
                self.assertEqual(meta["version"], "1.3.0")

    def test_the_browser_bundle_exports_the_official_api(self) -> None:
        self.assertTrue(BUNDLE.is_file(), "the runtime bundle is missing")
        text = read(BUNDLE)
        self.assertIn("createAvatar", text)
        self.assertIn("readCharacter", text)
        # The published ESM has a bare `ajv` import the browser cannot resolve;
        # the bundle is how that is served without a build step at run time.
        self.assertNotIn('from"ajv', text)

    def test_the_import_map_points_at_the_bundle(self) -> None:
        index = read(INDEX)
        map_match = re.search(r'<script type="importmap">(.*?)</script>', index, re.S)
        self.assertIsNotNone(map_match, "the page has no import map")
        mapping = json.loads(map_match.group(1))
        self.assertEqual(
            mapping["imports"]["@bible-strong/avatar-web"],
            "/static/vendor/bible-strong/nova-avatar-runtime.js",
        )
        self.assertEqual(
            mapping["imports"]["@bible-strong/avatar-core"],
            "/static/vendor/bible-strong/nova-avatar-runtime.js",
        )

    def test_the_bridge_uses_the_renderer_instead_of_drawing(self) -> None:
        bridge = read(BRIDGE)
        self.assertIn("createAvatar", bridge)
        self.assertIn(".destroy()", bridge)
        for method in ("setState", "setFace", "poke", "setLookAt"):
            with self.subTest(method=method):
                self.assertIn(f".{method}(", bridge)
        # No SVG of its own: no path/ellipse construction in this module.
        self.assertNotIn("createElementNS", bridge)
        self.assertNotIn("querySelectorAll(`[data-cp", bridge)


class ExpressionMappingTests(unittest.TestCase):
    """Every required event lands on a state the catalogue really publishes."""

    def _mapping(self) -> dict[str, dict]:
        bridge = read(BRIDGE)
        block = re.search(r"const NOVA_STATE_MAP = Object\.freeze\(\{(.*?)\}\);", bridge, re.S)
        self.assertIsNotNone(block, "the mapping table is gone")
        rows: dict[str, dict] = {}
        for key, body in re.findall(r"(\w+): \{ ([^}]*) \}", block.group(1)):
            rows[key] = dict(re.findall(r"(\w+): \"([^\"]+)\"", body))
        return rows

    def test_every_mapped_state_is_in_the_published_catalogue(self) -> None:
        for app_state, row in self._mapping().items():
            with self.subTest(app=app_state):
                self.assertIn(row["state"], CATALOGUE_STATES, f"{app_state} names a state that does not exist")
                if "face" in row:
                    self.assertIn(row["face"], CATALOGUE_FACES)

    def test_the_required_application_events_are_covered(self) -> None:
        rows = self._mapping()
        for required in ("idle", "thinking", "analyzing", "listening", "speaking", "success",
                         "excited", "uncertainty", "warning", "error", "offline"):
            with self.subTest(event=required):
                self.assertIn(required, rows, f"no avatar state for the {required} event")

    def test_unsupported_states_are_declared_not_pretended(self) -> None:
        bridge = read(BRIDGE)
        required = re.search(r"const NOVA_REQUIRED_EVENTS = Object\.freeze\(\[(.*?)\]\);", bridge, re.S)
        self.assertIsNotNone(required)
        block = required.group(1)
        # The three rows with no identical catalogue state must say so.
        self.assertEqual(block.count("exact: false"), 3)
        self.assertIn("streaming", block)
        self.assertIn("suspicious", block)
        self.assertIn("sleeping", block)

    def test_novamarket_declares_the_same_truth(self) -> None:
        presence = read(PRESENCE)
        self.assertIn("NOVA_MARKET_STATE", presence)
        for state in ("listening", "thinking", "searching", "streaming", "working", "happy",
                      "failed", "confused", "waiting", "sleeping"):
            with self.subTest(state=state):
                self.assertIn(f'state: "{state}"', presence)
        self.assertIn("exact: false", presence)


class ReadOnlyExplorationTests(unittest.TestCase):
    """Exploration reads the workspace; it never acts on it."""

    def test_the_bridge_never_clicks_navigates_or_submits(self) -> None:
        bridge = read(BRIDGE)
        # The only .click() in the module opens the hidden file picker.
        self.assertEqual(
            bridge.count(".click()"), 1, "a click appeared outside the avatar-file picker"
        )
        self.assertIn('const input = byId("novaAvatarFileInput");', bridge)
        self.assertNotIn("navigate(", bridge)
        self.assertNotIn("dispatchEvent", bridge)
        explore = bridge[bridge.index("function destinations()"):bridge.index("function exploreAllowed()")]
        for forbidden in (".click(", "submit(", "dispatchEvent", "navigate(", "requestJson(", "fetch("):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, explore, f"exploration calls {forbidden}")
        self.assertIn("data-panel", bridge)

    def test_novamarket_explores_only_real_rendered_destinations(self) -> None:
        presence = read(PRESENCE)
        self.assertIn("exploreTargets", presence)
        self.assertNotIn(".click()", presence)
        self.assertNotIn("navigate(", presence)
        shell = read(MARKET_SHELL)
        self.assertNotIn(".click()", shell)
        self.assertNotIn("navigate(", shell)
        self.assertIn('data-nav-id', read(MARKET_APP))

    def test_exploration_states_its_limits_in_the_interface(self) -> None:
        self.assertIn("never opens a destination", read(INDEX).replace("&#8212;", "-"))
        self.assertIn("never opens a destination", read(MARKET_SHELL))


class UserControlTests(unittest.TestCase):
    """The brief's controls exist and persist, in both applications."""

    def test_the_control_dock_is_in_the_page(self) -> None:
        index = read(INDEX)
        for control in ("novaFloatToggle", "novaExploreToggle", "novaExplorePause",
                        "novaExploreFrequency", "novaResetPosition", "novaFloatTalk",
                        "novaFloatPanel", "novaAvatarFile"):
            with self.subTest(control=control):
                self.assertIn(f'id="{control}"', index)

    def test_preferences_are_persisted(self) -> None:
        self.assertIn("novacontrol.companion.avatarPrefs", read(BRIDGE))
        self.assertIn("novamarket.novaAvatar.prefs", read(MARKET_SHELL))

    def test_reduced_motion_is_respected(self) -> None:
        bridge = read(BRIDGE)
        self.assertIn("(prefers-reduced-motion: reduce)", bridge)
        # The device preference gates exploration through exploreAllowed(); it is
        # deliberately NOT written into state.prefs, so the reader's own choice
        # survives a device that later goes back to normal motion. Assert the
        # gate itself rather than a preference mutation that never happens.
        self.assertIn("function exploreAllowed()", bridge)
        self.assertIn("return state.reducedMotion ? false", bridge)
        self.assertIn("if (!exploreAllowed()) return false;", bridge)
        self.assertIn("if (state.reducedMotion) stopExplorer();", bridge)
        self.assertNotIn("state.prefs.autoExplore = false", bridge)
        self.assertIn("(prefers-reduced-motion: reduce)", read(MARKET_SHELL))

    def test_the_bottom_companion_tab_is_untouched(self) -> None:
        index = read(INDEX)
        for marker in ('id="companionPanel"', 'id="companionChatLog"', 'id="companionSendButton"',
                       'id="companionTimeline"', 'id="companionContext"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, index)
        self.assertIn("export function CompanionDock()", read(MARKET_DOCK))
        self.assertIn("CompanionWorkspace", read(MARKET_DOCK))


class RuntimeDependencyTests(unittest.TestCase):
    """The dependency is declared where a bundler can resolve it."""

    def test_novamarket_pins_the_official_react_renderer(self) -> None:
        package = json.loads(read(NOVAMARKET / "package.json"))
        self.assertRegex(
            package["dependencies"]["@bible-strong/avatar-react"],
            r"^[\^~]?1\.3\.0$",
            "the official React renderer is not the declared 1.3.0 line",
        )

    def test_novamarket_renders_through_the_official_component(self) -> None:
        avatar = read(MARKET_AVATAR)
        self.assertIn('from "@bible-strong/avatar-react"', avatar)
        self.assertIn("createAvatar(novaAvatarJson)", avatar)
        self.assertNotIn("createElementNS", avatar)

    def test_the_floating_companion_is_mounted_by_the_shell(self) -> None:
        app = read(MARKET_APP)
        self.assertIn("<NovaPresence />", app)


if __name__ == "__main__":
    unittest.main()
