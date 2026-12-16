from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from novacontrol.api import ApiSurface
from novacontrol.api.route_consumers import NON_RENDER_ROLES, ROUTE_CONSUMERS as ROUTE_CONSUMER_TABLE
from novacontrol.brain import BrainIntent


class WebPlatformTests(unittest.TestCase):
    """Test the web UI has the required structural contracts."""

    def setUp(self) -> None:
        static = Path("src/novacontrol/web/static")
        self.html = (static / "index.html").read_text(encoding="utf-8")
        # All stylesheets participate so an additional layer (e.g. nc-os.css)
        # can never bypass the UI contracts pinned against styles.css.
        self.css = "\n".join(
            p.read_text(encoding="utf-8") for p in sorted(static.glob("*.css"))
        )
        js_files = [static / "app.js"]
        js_dir = static / "js"
        if js_dir.is_dir():
            js_files.extend(sorted(js_dir.glob("*.js")))
        self.js = "\n".join(f.read_text(encoding="utf-8") for f in js_files)

    def test_static_assets_exist(self) -> None:
        static = Path("src/novacontrol/web/static")
        self.assertTrue((static / "index.html").exists())
        self.assertTrue((static / "styles.css").exists())
        self.assertTrue((static / "app.js").exists())
        self.assertTrue((static / "js" / "dom.js").exists())
        self.assertTrue((static / "js" / "state.js").exists())

    def test_api_key_section_persists_one_shared_credential(self) -> None:
        """Settings → API access is the way in, and the key is stored once.

        The sidebar field, Settings card, fetch helper, SSE URL and isometric
        poll must all read the SAME stored credential: the locked-out bug was a
        key that lived only in #tokenInput for the current page session.
        """
        for marker in (
            'id="apiKeyInput"',
            'id="apiKeySaveButton"',
            'id="apiKeyForgetButton"',
            'id="apiKeyStatus"',
        ):
            self.assertIn(marker, self.html)
        static = Path("src/novacontrol/web/static")
        state = (static / "js" / "state.js").read_text(encoding="utf-8")
        self.assertIn('const API_KEY_STORAGE = "novacontrol.apiKey";', state)
        self.assertIn("function rememberApiKey(", state)
        self.assertIn("function hydrateApiKey(", state)
        self.assertIn("const token = apiKey();", state)
        # Local launch: the / route issues a short-lived HttpOnly session cookie
        # and tells the page (non-secret flag) not to store any API key.
        self.assertIn('name="novacontrol-local-session"', self.html)
        self.assertIn("function localSessionActive(", state)
        self.assertNotIn("__NC_LOCAL_API_KEY__", self.html)
        render_utils = (static / "js" / "render-utils.js").read_text(encoding="utf-8")
        self.assertIn("const token = apiKey();", render_utils)
        self.assertNotIn('byId("tokenInput").value.trim()', render_utils)
        isometric = (static / "js" / "isometric.js").read_text(encoding="utf-8")
        self.assertNotIn('document.getElementById("tokenInput")', isometric)
        app = (static / "app.js").read_text(encoding="utf-8")
        self.assertIn("setupApiAccess();", app)
        self.assertIn("reloadAfterApiKeyChange();", app)

    def test_routing_preview_survives_the_catalogue_refresh(self) -> None:
        """The preview result must be rendered AFTER the card is rebuilt.

        Live defect: clicking Preview rendered the result and then
        refreshModelRouting() replaced #modelRoutingStatus, so the operator saw
        an empty box. The refresh must happen first.
        """
        app = (Path("src/novacontrol/web/static") / "app.js").read_text(encoding="utf-8")
        block = app.split('if (target.id === "modelRoutingPreviewButton")', 1)[1]
        block = block.split('if (target.id === "modelRoutingApplyButton")', 1)[0]
        self.assertIn("await refreshModelRouting();", block)
        self.assertIn("showRoutingPreview(data);", block)
        self.assertLess(
            block.index("await refreshModelRouting();"),
            block.index("showRoutingPreview(data);"),
            "the preview must be rendered after the catalogue refresh",
        )
        # A deterministic route has no model by design; saying "no compatible
        # model" made a working local answer look unavailable.
        self.assertIn("local deterministic path", app)

    def test_all_panels_have_ids(self) -> None:
        for panel in ("homePanel", "chatPanel", "explorePanel", "buildPanel",
                       "learnPanel", "systemPanel", "settingsPanel", "cliPanel"):
            self.assertIn(f'id="{panel}"', self.html, f"Missing panel: {panel}")

    def test_input_elements_have_ids(self) -> None:
        for input_id in ("commandInput", "chatInput", "exploreInput", "planInput",
                          "improveInput", "learnGoal", "learnFeedback"):
            self.assertIn(f'id="{input_id}"', self.html, f"Missing input: {input_id}")

    def test_action_buttons_have_ids(self) -> None:
        for btn_id in ("askButton", "exploreButton", "planButton", "improveButton",
                        "previewButton", "approveButton", "learnButton", "trainButton",
                        "commandPlanButton", "commandRunButton"):
            self.assertIn(f'id="{btn_id}"', self.html, f"Missing button: {btn_id}")

    def test_voice_controls_present(self) -> None:
        self.assertIn("voiceButton", self.html)
        self.assertIn("voiceChatButton", self.html)
        self.assertIn("stopVoiceButton", self.html)

    def test_javascript_implements_core_renderers(self) -> None:
        for fn in ("submitChat", "renderCommand", "renderWorkflow",
                    "renderAiAnswerPage", "renderAnswerSections"):
            self.assertIn(fn, self.js, f"Missing JS function: {fn}")

    def test_system_panel_has_wired_brain_status_card(self) -> None:
        """The System panel shows the detected LLM (provider + model) without JSON."""
        self.assertIn('id="brainStatus"', self.html, "System panel lacks the brain status container")
        self.assertIn("function renderBrainStatus(", self.js, "renderBrainStatus is missing")
        self.assertIn(
            "renderBrainStatus(status)", self.js,
            "refreshStatus() must feed /status into renderBrainStatus",
        )
        # The card reads the brain block the backend serves (pinned over HTTP in
        # test_web_api.py) and names the provider/model, falling back to scratch.
        self.assertIn("status?.app?.brain", self.js)
        self.assertIn("brain.model", self.js)

    def test_javascript_has_api_routes(self) -> None:
        for route in ("/command/plan", "/command/execute", "/explore",
                       "/improve/preview", "/improve/approve", "/learn", "/train"):
            self.assertIn(route, self.js, f"Missing API route: {route}")

    def test_css_has_layout_system(self) -> None:
        for cls in ("app-shell", "sidebar", "workspace", "panel", "ai-answer-layout",
                     "source-rail", "answer-card", "structured-section"):
            self.assertIn(cls, self.css, f"Missing CSS class: {cls}")

    def test_phone_deck_keeps_workspace_usable_and_wraps_long_evidence(self) -> None:
        # On a 390x844 phone the wrapped navigation is taller than the viewport.
        # Bound the deck and let it scroll, or the workspace gets only ~147 px.
        self.assertIn("max-height: 40dvh", self.css)
        self.assertIn("overflow-wrap: anywhere", self.css)
        # These selectors must outrank the later `.sidebar .nav` rule.
        self.assertIn(".app-shell .sidebar", self.css)
        self.assertIn(".app-shell .sidebar .nav", self.css)

    def test_every_interactive_element_maps_to_a_focus_visible_rule(self) -> None:
        """Freeze the keyboard ring coverage verified live: each interactive
        element authored in index.html must be covered by a :focus-visible rule
        that declares an outline.

        Strictly keyboard-scoped: a plain :focus rule does NOT satisfy this.
        The live walk proved rings are :focus-visible (mouse clicks correctly
        show no ring), so coverage by a mouse-focus-only rule would silently
        break that contract. The one deliberate exception is .skip-link, which
        uses plain :focus so its ring also appears on programmatic focus after
        a skip jump.
        """
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        rules = [(s, b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
                 if ":focus-visible" in s]
        interactive = re.finditer(r"<(a|button|input|select|textarea)\b([^>]*)>", self.html)
        uncovered = []
        for m in interactive:
            attrs = m.group(2)
            if attrs.lstrip().startswith("/"):
                continue
            classes = re.search(r'class="([^"]+)"', attrs)
            if not classes:
                continue  # no class selector to map (none occur in index.html)
            covered = any(
                re.search(rf"(?:^|[^\w-])\.{re.escape(cls)}(?![\w-])", sel)
                and "outline" in body and "outline: none" not in body
                for cls in classes.group(1).split()
                for sel, body in rules
            )
            if covered:
                continue
            if classes.group(1).split() == ["skip-link"]:
                continue  # documented exception: plain :focus ring by design
            name = re.search(r'id="([^"]+)"', attrs)
            uncovered.append(
                f"<{m.group(1)} class=\"{classes.group(1)}\""
                + (f" id={name.group(1)}" if name else "") + ">"
            )
        self.assertEqual(
            uncovered, [],
            "interactive index.html elements have no :focus-visible ring rule: "
            + ", ".join(uncovered),
        )

    def _reduced_motion_block(self) -> str:
        """Extract the body of the prefers-reduced-motion media block."""
        marker = "@media (prefers-reduced-motion: reduce) {"
        start = self.css.find(marker)
        self.assertNotEqual(start, -1, "Missing prefers-reduced-motion media query")
        depth = 0
        for i in range(start, len(self.css)):
            if self.css[i] == "{":
                depth += 1
            elif self.css[i] == "}":
                depth -= 1
                if depth == 0:
                    return self.css[start : i + 1]
        self.fail("Unterminated prefers-reduced-motion media block")

    def test_reduced_motion_emulation_disables_animations(self) -> None:
        """Emulating prefers-reduced-motion must collapse all CSS motion app-wide.

        The static file is the served output (no build step), so asserting the
        block contents here is the check that reduced-motion users get no
        animations, transitions, smooth scroll, or will-change compositing.
        """
        block = self._reduced_motion_block()
        self.assertIn("*, *::before, *::after", block, "Reduced-motion block must cover pseudo-elements")
        for decl in (
            "animation-duration: 0.01ms !important",
            "animation-iteration-count: 1 !important",
            "animation-delay: 0s !important",
            "transition-duration: 0.01ms !important",
            "transition-delay: 0s !important",
            "scroll-behavior: auto !important",
        ):
            self.assertIn(decl, block, f"Reduced-motion block missing disable rule: {decl}")

    def test_reduced_motion_gates_js_driven_motion(self) -> None:
        """JS motion must read the same prefers-reduced-motion signal the CSS uses.

        effects.js owns all JS-driven motion (3D background canvas loop + card
        tilt). Each effect must bind the media query into a shared
        ``motionQuery`` const, gate its motion on it at startup (background
        gate before its requestAnimationFrame loop, tilt gate before its
        transform writes), AND register a "change" listener so the policy also
        reacts when the OS toggles reduced motion MID-SESSION — the stop
        machinery (cancelAnimationFrame + canvas blank; tilt unbind + transform
        clear) must exist for the ON direction. The static file is the served
        output (no build step), so this pin is the check that reduced-motion
        users get no canvas redraw or tilt, at boot or after a live toggle.
        """
        static = Path("src/novacontrol/web/static")
        effects = (static / "js" / "effects.js").read_text(encoding="utf-8")
        render_utils = (static / "js" / "render-utils.js").read_text(encoding="utf-8")

        # One media-query binding per effect (background + tilt), hoisted so
        # both the boot gate and the live change listener share it.
        self.assertEqual(
            effects.count('matchMedia("(prefers-reduced-motion: reduce)")'), 2,
            "each JS motion effect (background canvas + card tilt) must bind "
            "the reduced-motion media query exactly once",
        )
        # Each effect must own its live policy and wire the OS toggle to it
        # (standard addEventListener + legacy addListener fallback).
        self.assertEqual(
            effects.count("function applyMotionPolicy"), 2,
            "each effect must own an applyMotionPolicy applied at boot AND on change",
        )
        self.assertEqual(
            effects.count('addEventListener("change", applyMotionPolicy)'), 2,
            "each effect must listen for matchMedia change events so a live OS "
            "toggle stops (or restarts) the motion mid-session",
        )

        # Ordering: the media query is bound before ANY motion code exists
        # (first requestAnimationFrame reference, first tilt transform write),
        # so the policy owns the signal from the top of the file. Startup and
        # live-toggle behavior are proven in the browser by the e2e spec.
        positions = {
            "reduced-motion media query": effects.find(
                'matchMedia("(prefers-reduced-motion: reduce)")'
            ),
            "canvas loop (requestAnimationFrame)": effects.find("requestAnimationFrame("),
            "tilt rotate write": effects.find("perspective(800px)"),
        }
        keys = list(positions)
        for i in range(len(keys) - 1):
            prev, nxt = keys[i], keys[i + 1]
            self.assertLess(
                positions[prev], positions[nxt],
                f"{prev} must precede {nxt} so motion never starts before its reduced-motion gate",
            )

        # The ON-direction stop machinery must exist: the loop is cancellable
        # and the canvas blankable; tilt listeners are detachable and their
        # transforms clearable.
        for needle in (
            "function stopLoop",
            "cancelAnimationFrame(rafId)",
            "function clearTilt",
            "function unbindTilt",
        ):
            self.assertIn(needle, effects, f"missing live-stop machinery: {needle}")

        # render-utils.js owns no animation of its own; keep it loop-free so it
        # can never start unguarded motion (no rAF, no transform writes).
        self.assertNotIn("requestAnimationFrame", render_utils)
        self.assertNotIn("style.transform", render_utils)

    def test_the_card_tilt_never_transforms_an_ancestor_of_a_control(self) -> None:
        """A 3D-tilted card can retarget pointer input, so control-bearing cards are skipped.

        Measured defect: once a card has carried the tilt transform, the browser
        hit-tests input through it, and a click on a control inside the card is
        delivered to the card instead — on the JARVIS console the second
        "Approve And Run" mousedown landed on ARTICLE.command-console and the
        handler never ran (see tests/test_browser_token_reuse_e2e.py, whose
        two-click flow failed before this guard and passes after it). The
        behavioural proof lives in that browser spec; this pin keeps the guard
        from being deleted, since no browser runs in CI to notice.
        """
        effects = (
            Path("src/novacontrol/web/static/js/effects.js").read_text(encoding="utf-8")
        )
        for needle in (
            "INTERACTIVE_SELECTOR",
            "function isTiltable",
            'button, a[href], input, select, textarea',
        ):
            self.assertIn(needle, effects, f"the tilt lost its interactive-control guard: {needle}")
        self.assertIn(
            "new WeakMap()", effects,
            "the control check must be cached per card, not re-queried on every mousemove",
        )
        # The guard is consulted INSIDE the tilt loop, before it can write.
        move = effects.find("function onMouseMove")
        self.assertGreater(move, 0, "the tilt lost its mousemove handler")
        guard = effects.find("isTiltable(card)", move)
        write = effects.find("perspective(800px)", move)
        self.assertGreater(guard, 0, "onMouseMove no longer consults isTiltable")
        self.assertLess(
            guard, write,
            "the interactive-control guard must run before the tilt transform is written",
        )

    def test_asset_versions_use_server_injected_marker(self) -> None:
        """Cache-bust tokens are injected at serve time, never hardcoded by hand."""
        self.assertIn("?v=__NC_ASSET_VERSION__", self.html)
        self.assertNotIn("?v=2026", self.html, "hardcoded date token found — use the server-injected marker")

    def test_ui_version_stamp_uses_injected_marker(self) -> None:
        """The visible sidebar stamp must show the served build id, not a hand-written date."""
        self.assertIn('id="uiVersion"', self.html, "Missing sidebar UI version stamp")
        self.assertIn("UI v__NC_UI_VERSION__", self.html, "UI stamp must use the server-injected marker")
        self.assertNotIn("UI v2026", self.html, "hardcoded date in UI stamp — use __NC_UI_VERSION__")

    def test_raw_output_only_in_cli_panel(self) -> None:
        self.assertIn('id="cliOutput"', self.html)
        self.assertNotIn('id="buildOutput" class="cli-output"', self.html)
        self.assertNotIn('id="exploreOutput" class="cli-output"', self.html)


class ExtractAnswerTextTests(unittest.TestCase):
    """Pin the shared chat-answer text extractor (state.js extractAnswerText).

    Runs the REAL static JS in Node against a table of response shapes so a
    future reorder of the documented field precedence, a weakened leak scrub,
    or a lost fallback fails CI instead of silently changing chat answers.
    Skips cleanly on machines without Node (the app itself is pure Python).
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")

    # (name, JS expression, expected result) — precedence is documented in
    # extractAnswerText's header comment; this table is the executable copy.
    CASES = [
        # /ask envelope: data.message wins over the top-level summary.
        ("ask-envelope", "cleanSummary({data:{message:'**bold** answer'},summary:'short'})", "**bold** answer"),
        # Payload answer beats a top-level summary.
        ("data-answer", "extractAnswerText({data:{answer:'full answer'},summary:'short'})", "full answer"),
        # Payload content is the free-text fallback when message/answer absent.
        ("data-content", "extractAnswerText({data:{content:'free text'}})", "free text"),
        # Flat body (no data key): top-level fields are scanned in the same order.
        ("flat-message", "extractAnswerText({message:'top message'})", "top message"),
        ("flat-summary", "cleanSummary({command:'x',summary:'Prepared a phone action.'})", "Prepared a phone action."),
        # Empty result falls back to the caller-provided default.
        ("empty-default", "cleanSummary({})", "I completed the request."),
        ("string-empty-fallback", "extractAnswerText('', 'fb')", "fb"),
        # Leaked internal routing context is scrubbed to a friendly line.
        ("leak-scrub", "extractAnswerText({data:{content:'Request: hi\\nIntent: scratch\\nPayload: {...}'}})", "I routed this through NovaControl and prepared a clear result."),
        # Bare strings pass through (trimmed).
        ("string", "cleanSummary('plain')", "plain"),
        # textForSpeech: shared precedence first, then speech-only fallbacks.
        ("speech-message", "textForSpeech({data:{message:'m'}})", "m"),
        ("speech-training", "textForSpeech({training_scope:'scope text'})", "scope text"),
        ("speech-ready", "textForSpeech({ready:true})", "Ready"),
        ("speech-default", "textForSpeech({})", "Result ready."),
        ("speech-empty", "textForSpeech('')", ""),
    ]

    def _node_run(self, script: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)  # type: ignore[list-item]

    def test_extractor_precedence_is_pinned(self) -> None:
        if self.NODE is None:
            self.skipTest("node is not installed")
        # expr is emitted as a JSON string so node stores the SOURCE, then evals
        # it in the loop below — emitting it raw would evaluate it at array-build
        # time and turn expr into the result instead of the expression.
        cases = "\n".join(
            f"  [{json.dumps(name)}, {json.dumps(expr)}, {json.dumps(want)}]," for name, expr, want in self.CASES
        )
        script = (
            "const fs = require('fs');"
            "eval(fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8'));"
            "eval(fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8'));"
            "const cases = [\n" + cases + "\n];"
            "let failed = 0;"
            "for (const [name, expr, want] of cases) {"
            "  let got;"
            "  try { got = eval(expr); } catch (e) { got = 'THREW: ' + e.message; }"
            "  if (got !== want) {"
            "    console.error('FAIL ' + name + ': ' + JSON.stringify(got) + ' !== ' + JSON.stringify(want));"
            "    failed++;"
            "  }"
            "}"
            "console.error(failed ? failed + ' case(s) failed' : 'all extractor cases passed');"
            "process.exit(failed ? 1 : 0);"
        )
        proc = self._node_run(script)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("all extractor cases passed", proc.stderr)

    def test_no_call_site_reimplements_field_precedence(self) -> None:
        """The inline chains this pass removed must not come back."""
        render_panels = (self.STATIC / "js" / "render-panels.js").read_text(encoding="utf-8")
        app = (self.STATIC / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("payload.message || payload.content || data.summary", render_panels)
        self.assertNotIn("payload.answer || payload.message || payload.content", app)

    # Reachability pin for the `content` branch of extractAnswerText: the /ask
    # agent fallback (_handle_agent → AgentResponse.to_dict()) is the one handler
    # that produces a payload with content and NO message. Proven live:
    #   POST /ask {"request": "create tests for this module"}
    #   → data = {task_id, agent_name, role, status, content, metadata, brain_mode}
    # The inner-data scan must hit data.content BEFORE the envelope summary, so
    # the chat bubble shows the agent's real text, not the generic fallback.
    def test_agent_fallback_payload_is_content_only_and_reachable(self) -> None:
        if self.NODE is None:
            self.skipTest("node is not installed")
        agent_payload = {
            "task_id": "t1", "agent_name": "TestAgent", "role": "testing",
            "status": "completed", "content": "Agent prepared the test plan.",
            "metadata": {}, "brain_mode": "scratch",
        }
        cases = [
            # Exact live agent-fallback shape: content wins over envelope summary.
            ("agent-content-only", json.dumps({"route": "agent", "summary": "Test strategy prepared.", "data": agent_payload}), "Agent prepared the test plan."),
            # Deleting the content branch must fail this: content gone → summary leaks through.
            ("content-beats-summary", json.dumps({"data": {"content": "real answer"}, "summary": "envelope summary"}), "real answer"),
        ]
        cases_js = "\n".join(
            f"  [{json.dumps(name)}, {json.dumps(expr)}, {json.dumps(want)}]," for name, expr, want in cases
        )
        script = (
            "const fs = require('fs');"
            "eval(fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8'));"
            "eval(fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8'));"
            "const cases = [\n" + cases_js + "\n];"
            "let failed = 0;"
            "for (const [name, expr, want] of cases) {"
            # Parens around the eval are load-bearing: a bare {…} would parse as
            # a block, not an object. No // comments inside the JS string — the
            # script is one line, so a line comment would eat the whole program.
            "  const got = cleanSummary(eval('(' + expr + ')'));"
            "  if (got !== want) {"
            "    console.error('FAIL ' + name + ': ' + JSON.stringify(got) + ' !== ' + JSON.stringify(want));"
            "    failed++;"
            "  }"
            "}"
            "console.error(failed ? failed + ' case(s) failed' : 'all reachability cases passed');"
            "process.exit(failed ? 1 : 0);"
        )
        proc = self._node_run(script)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("all reachability cases passed", proc.stderr)

    def test_no_envelope_payload_sniffing_remains(self) -> None:
        """/ask envelopes nest under `data`; no renderer may probe `payload` again.

        The old tryRenderResearch probed candidates [data.payload, data, data.report],
        extractAnswerText unwrapped value.payload, and renderBuild kept a dead
        `data.payload || data` fallback (its /plan body is always flat). After the
        flatten, every one of these probes must stay gone.
        """
        render_explore = (self.STATIC / "js" / "render-explore.js").read_text(encoding="utf-8")
        state = (self.STATIC / "js" / "state.js").read_text(encoding="utf-8")
        render_panels = (self.STATIC / "js" / "render-panels.js").read_text(encoding="utf-8")
        self.assertNotIn("data.payload", render_explore)
        self.assertNotIn("data.report", render_explore)
        self.assertNotIn("value.payload", state)
        self.assertNotIn("data.payload", render_panels)


class RenderGeneralAiPageDomTests(unittest.TestCase):
    """DOM-level pins for renderGeneralAiPage (render-panels.js).

    Two historical regressions are frozen here, driving the REAL static JS in
    Node (like ExtractAnswerTextTests) against a minimal DOM shim:

    1. Leaked routing text. renderGeneralAiPage must never read
       payload.message/payload.content as answer text — the lead (summary)
       is the only place the answer renders, and the section below the heading
       is STRUCTURE ONLY. A raw field read there re-leaked scrubbed
       Request:/Intent:/Payload: routing text (the payload.message !== summary
       guard fired on sanitizer deltas) and duplicated content in lead+body.
    2. Answer rendered exactly once. A message-only payload must produce the
       answer text exactly once across the whole layout (the lead), with the
       neutral placeholder in the section — never the same text twice.

    The shim implements only the DOM surface the renderer touches
    (createElement/createTextNode/createDocumentFragment, appendChild,
    textContent, className, classList, querySelectorAll) so the REAL el(),
    renderMd(), richBullet(), and renderGeneralAiPage() run unmodified.
    Skips cleanly on machines without Node (the app itself is pure Python).
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")

    # Same load order as index.html, minus effects.js (canvas) and app.js
    # (init bindings — its top level would explode without a full DOM; the
    # renderer under test only needs dom.js + state.js + render-utils.js
    # helpers plus render-panels.js itself).
    SCRIPTS = ("js/dom.js", "js/state.js", "js/render-utils.js", "js/render-panels.js")

    # ── DOM shim ────────────────────────────────────────────
    # JS source (kept as a Python template; { } are doubled for .format).
    # Every node records its tag/class/text so assertions can walk the tree.
    SHIM = r'''
function makeNode(tag) {{
  const node = {{
    tagName: String(tag).toUpperCase(),
    children: [],
    _text: "",
    className: "",
    style: {{}},
    parentNode: null,
    _classes() {{ return this.className ? this.className.split(/\s+/) : []; }},
    appendChild(child) {{
      if (child && child.__fragment) {{
        for (const c of child.children.slice()) this.appendChild(c);
        return child;
      }}
      child.parentNode = this;
      this.children.push(child);
      return child;
    }},
    removeChild(child) {{
      const i = this.children.indexOf(child);
      if (i !== -1) this.children.splice(i, 1);
      child.parentNode = null;
      return child;
    }},
    get firstChild() {{ return this.children[0] || null; }},
    get lastChild() {{ return this.children[this.children.length - 1] || null; }},
    addEventListener(type, fn) {{ (this._listeners = this._listeners || {{}})[type] = fn; }},
    // Simulated user click: fire the stored "click" listener (if any).
    click() {{ const fn = this._listeners && this._listeners.click; if (fn) fn(); }},
    get classList() {{
      const self = this;
      return {{
        add(...names) {{ const s = new Set(self._classes()); names.forEach(n => s.add(n)); self.className = [...s].join(" "); }},
        remove(...names) {{ const s = new Set(self._classes()); names.forEach(n => s.delete(n)); self.className = [...s].join(" "); }},
        toggle(name, on) {{ const s = new Set(self._classes()); (on === undefined ? !s.has(name) : on) ? s.add(name) : s.delete(name); self.className = [...s].join(" "); }},
        contains(name) {{ return self._classes().includes(name); }},
      }};
    }},
    get textContent() {{
      if (this.children.length === 0) return this._text;
      return this.children.map(c => c.textContent).join("");
    }},
    set textContent(value) {{ this._text = String(value); this.children = []; }},
  }};
  if (tag === "#fragment") node.__fragment = true;
  return node;
}}
function flatten(node, out = []) {{
  out.push(node);
  for (const c of node.children || []) flatten(c, out);
  return out;
}}
// Walk-like querySelectorAll supporting only the selector shapes the assertions
// use: ".class" and bare tag names ("li") at any depth. Not a CSS engine.
function qsa(root, selector) {{
  const cls = selector.startsWith(".") ? selector.slice(1) : null;
  const tag = cls ? null : selector.toUpperCase();
  return flatten(root).filter(
    n => n !== root && (cls ? n._classes().includes(cls) : n.tagName === tag)
  );
}}
const document = {{
  createElement: (tag) => makeNode(tag),
  createTextNode: (text) => {{ const n = makeNode("#text"); n._text = String(text); return n; }},
  createDocumentFragment: () => makeNode("#fragment"),
}};
'''

    def _run_renderer(self, payload: dict, summary_expr: str) -> dict:
        """Eval the real scripts + shim in one sloppy-mode eval, then run
        renderGeneralAiPage and return a serializable inspection of the layout.

        One eval (not separate evals) keeps function declarations (el, renderMd,
        richBullet, renderGeneralAiPage) AND the shim's const bindings in the
        same scope — the DOM shim must exist before the renderer runs.
        """
        if self.NODE is None:
            self.skipTest("node is not installed")
        scripts = "\n".join(
            (self.STATIC / name).read_text(encoding="utf-8") for name in self.SCRIPTS
        )
        driver = f"""
const payload = {json.dumps(payload)};
const summaryExpr = {json.dumps(summary_expr)};
const summary = eval(summaryExpr);  // cleanSummary(payload) — the real call site
const layout = el("article", "ai-answer-layout");
renderGeneralAiPage(layout, {{ query: "What is 2+2", summary, route: "chat", payload }});
console.log(JSON.stringify({{
  lead: qsa(layout, ".answer-lead").map(n => n.textContent),
  placeholder: qsa(layout, ".answer-section").map(n => n.textContent),
  bullets: qsa(layout, "li").map(n => n.textContent),
  rail: qsa(layout, ".rail-card").map(n => n.textContent),
  cards: qsa(layout, ".info-card").map(n => n.textContent),
}}));
"""
        script = (
            "const fs = require('fs');"
            + self.SHIM.format()
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-panels.js','utf8') + '\\n'"
            " + " + json.dumps(driver) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"renderer crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    def _walk_text(self, result: dict) -> list[str]:
        """Every text the layout emitted (lead, sections, bullets, rail)."""
        return result["lead"] + result["placeholder"] + result["bullets"] + result["rail"]



    # ── 1. Scrubbed routing text never leaks ───────────────

    def test_scrubbed_routing_text_never_leaks_anywhere(self) -> None:
        """The historical leak: a payload whose message/content carry raw
        Request:/Intent:/Payload: text. The lead must show the friendly scrub
        line (via cleanSummary -> sanitizeAnswerText), and NO node anywhere in
        the layout may echo the raw routing text — not the lead, not the
        section, not the rail.
        """
        raw = "Request: hi\nIntent: scratch\nPayload: {'a': 1}"
        result = self._run_renderer(
            {"message": raw, "content": raw, "provider": "scratch"},
            "cleanSummary(payload)",
        )
        texts = self._walk_text(result)
        self.assertTrue(texts, "layout rendered no text at all")
        for needle in ("Request: hi", "Intent: scratch", "Payload:"):
            self.assertFalse(
                any(needle in t for t in texts),
                f"routing text {needle!r} leaked into the layout: {texts!r}",
            )
        self.assertIn(
            "I routed this through NovaControl and prepared a clear result.",
            "\n".join(texts),
            "the friendly scrub line must be what actually renders",
        )

    def test_rail_reports_brain_mode_without_re_reading_message(self) -> None:
        """The Context rail reads brain_mode/provider only — a hostile message
        full of routing text must not surface there (it used to).
        """
        raw = "Request: x\nIntent: chat\nPayload: {...}"
        result = self._run_renderer(
            {"message": raw, "brain_mode": "scratch", "provider": "scratch"},
            "cleanSummary(payload)",
        )
        rail = "\n".join(result["rail"])
        self.assertIn("Brain mode: scratch.", rail)
        self.assertNotIn("Request: x", rail)

    # ── 2. Message-only payloads render exactly once ────────

    def test_message_only_payload_renders_answer_exactly_once(self) -> None:
        """A payload with ONLY a message: the answer appears exactly once (the
        lead), the section carries the neutral placeholder, and the layout has
        no suggestion chips / plan list / reasoning blocks that could duplicate
        the answer text.
        """
        answer = "The capital of France is Paris."
        result = self._run_renderer(
            {"message": answer, "provider": "scratch"},
            "cleanSummary(payload)",
        )
        self.assertEqual(result["lead"], [answer], "the lead must render the answer verbatim, once")
        section = "\n".join(result["placeholder"])
        self.assertIn("I prepared the result in the local runtime.", section)
        self.assertIn("Chat", section, "label(route) drives the section heading")
        self.assertNotIn(answer, section, "the section must not echo the answer text again")

    def test_structured_payload_renders_each_piece_once(self) -> None:
        """Suggestions render as chips (never also as bullets); sections render
        their items once. Structural duplication is the same bug as text
        duplication — both mean a renderer bypass or a second pass.
        """
        result = self._run_renderer(
            {
                "message": "Answer text.",
                "sections": [{"title": "Reasoning", "items": ["step one", "step two"]}],
            },
            "cleanSummary(payload)",
        )
        texts = self._walk_text(result)
        self.assertEqual(texts.count("step one"), 1)
        self.assertEqual(texts.count("step two"), 1)
        self.assertEqual(texts.count("Answer text."), 1, "lead only — the section is structure-only")


    # ── 3. waiting_for_phone_bridge renders blocked, not approvable ──

class RenderCommandBridgeBlockedTests(unittest.TestCase):
    """DOM-level pins for renderCommand's waiting_for_phone_bridge state.

    The phone plan shape must render a distinct blocked card (pairing
    next-steps, NOT an approval banner) and must NOT render an inline Approve
    And Run button — execution is impossible until a device reports available.
    Drives the real render-panels.js in Node against the same DOM shim as
    RenderGeneralAiPageDomTests; skips cleanly without Node.
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")
    SCRIPTS = ("js/dom.js", "js/state.js", "js/render-utils.js", "js/render-panels.js")

    def _run_render_command(self, data: dict) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        shim = RenderGeneralAiPageDomTests.SHIM.format()
        scripts = "\n".join(
            (self.STATIC / name).read_text(encoding="utf-8") for name in self.SCRIPTS
        )
        driver = f"""
const data = {json.dumps(data)};
const out = makeNode("div");
renderCommand(out, data);
const buttons = flatten(out).filter(n => n.tagName === "BUTTON");
console.log(JSON.stringify({{
  summaries: qsa(out, ".summary").map(n => n.textContent),
  cards: qsa(out, ".info-card").map(n => ({{ classes: n.className, text: n.textContent }})),
  banners: qsa(out, ".approval-banner").map(n => n.textContent),
  buttons: buttons.map(n => ({{ text: n.textContent, disabled: !!n.disabled }})),
  steps: qsa(out, "li").map(n => n.textContent),
}}));
"""
        script = (
            "const fs = require('fs');"
            + shim
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-panels.js','utf8') + '\\n'"
            " + " + json.dumps(driver) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"renderCommand crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    BRIDGE_PLAN = {
        "route": "phone_control",
        "status": "waiting_for_phone_bridge",
        "command": "text mom on my phone saying hi",
        "target": "mom",
        "summary": "Prepared a text message for your phone.",
        # Carries a token deliberately (stale/replayed plan scenario): even when a
        # token is present, a waiting_for_phone_bridge plan must never offer
        # execution — the state check, not token absence, is what gates the button.
        "approval": {"required": True, "approved": False, "message": "Pair and review the phone action before running it.", "token": "tok-stale"},
        "bridge": {
            "available": False, "state": "not_configured", "adapter": "adb",
            "next_steps": (
                "Install Android platform tools and make adb available on PATH.",
                "Pair the phone explicitly before executing actions.",
            ),
        },
        "workflow": {"id": "wf", "name": "Send text on phone", "actions": [
            {"id": "a1", "type": "send_text", "target": "mom", "description": "Send a text message on the paired phone", "parameters": {"recipient": "mom", "message": "hi"}},
        ]},
    }

    READY_PLAN = {
        **BRIDGE_PLAN,
        "status": "waiting_for_approval",
        "approval": {"required": True, "approved": False, "message": "Review the phone action before running it.", "token": "tok-1"},
        "bridge": {"available": True, "state": "device_connected", "adapter": "adb", "next_steps": ()},
    }

    def test_blocked_plan_shows_pairing_guidance_and_no_run_button(self) -> None:
        out = self._run_render_command(self.BRIDGE_PLAN)
        joined = " ".join(card["text"] for card in out["cards"])
        self.assertTrue(any("Phone bridge needed" in card["text"] for card in out["cards"]), joined)
        self.assertTrue(any("Install Android platform tools" in text for text in out["steps"]), out["steps"])
        self.assertTrue(any("Pair the phone explicitly" in text for text in out["steps"]), out["steps"])
        self.assertEqual(out["banners"], [], "blocked state must not render the approval banner")
        self.assertEqual(
            [b for b in out["buttons"] if "Approve And Run" in b["text"]],
            [],
            "blocked state must not offer execution",
        )

    def test_ready_plan_keeps_approval_banner_and_run_button(self) -> None:
        out = self._run_render_command(self.READY_PLAN)
        self.assertTrue(any("Approval needed" in text for text in out["banners"]), out["banners"])
        self.assertEqual(
            [b["text"] for b in out["buttons"] if "Approve And Run" in b["text"]],
            ["Approve And Run"],
        )
        # The ready path keeps the compact bridge card (device ready), not the blocked card.
        self.assertFalse(any("Phone bridge needed" in card["text"] for card in out["cards"]))

class StatePreviewTokenTests(unittest.TestCase):
    """Pin the improvement-preview token helpers in state.js.

    Approve And Apply must reuse the preview id bound to THIS goal (no server
    re-derive on every click), skip approve responses that already applied,
    and clear after use. Runs the REAL static JS in Node; skips without node.
    """

    NODE = shutil.which("node")

    def test_preview_helpers_bind_goal_and_lifecycle(self) -> None:
        if self.NODE is None:
            self.skipTest("node is not installed")
        checks = "\n".join([
            "let failed = 0;",
            "const check = (name, got, want) => {",
            "  if (got !== want) {",
            "    console.error('FAIL ' + name + ': ' + JSON.stringify(got) + ' !== ' + JSON.stringify(want));",
            "    failed++;",
            "  }",
            "};",
            # A fresh, unapproved preview binds its id to its goal.
            "rememberPreview({goal:'g1',preview:{id:'p1'},status:'temporary_preview_ready',"
            "approval:{required:true,approved:false}});",
            "check('stores-fresh-preview', state.preview && state.preview.previewId, 'p1');",
            "check('reused-for-same-goal', previewFor('g1'), 'p1');",
            "check('other-goal-no-reuse', previewFor('g2'), '');",
            "check('empty-goal-no-reuse', previewFor(''), '');",
            # An approve response carries the preview back already applied: skip it.
            "rememberPreview({goal:'g2',preview:{id:'p2'},status:'approved_and_applied',"
            "approval:{required:true,approved:true}});",
            "check('approve-response-not-remembered', previewFor('g2'), '');",
            # A successful apply clears the stored id (no silent re-apply).
            "rememberPreview({goal:'g3',preview:{id:'p3'},approval:{approved:false}});",
            "clearPreview('g3');",
            "check('cleared-after-apply', previewFor('g3'), '');",
            # A stale preview (past the client TTL) is dropped, not reused.
            "rememberPreview({goal:'g4',preview:{id:'p4'},approval:{approved:false}});",
            "state.preview.mintedAt = Date.now() - 6 * 60 * 1000;",
            "check('expired-preview-not-reused', previewFor('g4'), '');",
            "console.error(failed ? failed + ' case(s) failed' : 'all preview-token cases passed');",
            "process.exit(failed ? 1 : 0);",
        ])
        # The checks must live in the SAME eval as state.js: its `state` binding
        # is scoped to that eval text, not the enclosing node -e module.
        script = (
            "const fs = require('fs');"
            "const src = fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8');"
            "eval(src + '\\n' + " + repr(checks) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("all preview-token cases passed", proc.stderr)


class ActivityTimelineDomTests(unittest.TestCase):
    """DOM-level pins for the server-fed Recent Activity timeline (activity.js).

    The feed used to be localStorage-written by whichever tab initiated the
    action, so it missed CLI/GUI/second-tab activity. It is now seeded from
    /activity and appended live from <family>.completed SSE events. These
    tests drive the REAL activity.js in Node (like ExtractAnswerTextTests)
    against a minimal DOM shim: completions render newest-first, events from
    any family map to the right pill, unknown families are ignored, and the
    5-second de-dupe window suppresses a seed/stream double-append.
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")

    def _run_activity(self, driver: str) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        scripts = "\n".join(
            (self.STATIC / name).read_text(encoding="utf-8")
            for name in ("js/dom.js", "js/state.js", "js/render-utils.js", "js/activity.js")
        )
        shim = """
function makeNode(tag) {
  const node = {
    tagName: String(tag).toUpperCase(), children: [], _text: "", className: "", style: {},
    _classes() { return this.className ? this.className.split(/\\s+/) : []; },
    appendChild(child) { child.parentNode = this; this.children.push(child); return child; },
    get firstChild() { return this.children[0] || null; },
    removeChild(child) {
      const i = this.children.indexOf(child);
      if (i >= 0) this.children.splice(i, 1);
      return child;
    },
    addEventListener() {},
    get classList() {
      const self = this;
      return {
        add(...n) { const s = new Set(self._classes()); n.forEach(x => s.add(x)); self.className = [...s].join(" "); },
        remove(...n) { const s = new Set(self._classes()); n.forEach(x => s.delete(x)); self.className = [...s].join(" "); },
        toggle(name, on) { const s = new Set(self._classes()); (on === undefined ? !s.has(name) : on) ? s.add(name) : s.delete(name); self.className = [...s].join(" "); },
        contains(name) { return self._classes().includes(name); },
      };
    },
    get textContent() {
      if (this.children.length === 0) return this._text;
      return this.children.map(c => c.textContent).join("");
    },
    set textContent(value) { this._text = String(value); this.children = []; },
  };
  return node;
}
function flatten(node, out = []) { out.push(node); for (const c of node.children || []) flatten(c, out); return out; }
function qsa(root, selector) {
  const cls = selector.startsWith(".") ? selector.slice(1) : null;
  const tag = cls ? null : selector.toUpperCase();
  return flatten(root).filter(n => n !== root && (cls ? n._classes().includes(cls) : n.tagName === tag));
}
const registry = new Map();
const byIdEl = makeNode("div"); registry.set("homeActivity", byIdEl);
const document = {
  createElement: (tag) => makeNode(tag),
  createTextNode: (text) => { const n = makeNode("#text"); n._text = String(text); return n; },
  getElementById: (id) => registry.get(id) || null,
  querySelector: () => null,
};
"""
        script = (
            "const fs = require('fs');"
            + shim
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/activity.js','utf8') + '\\n'"
            " + " + json.dumps(driver) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_completions_render_newest_first_with_pills(self) -> None:
        driver = """
recordActivityFromEvent({ type: "command.completed", title: "Command executed", detail: "open notepad", at: Date.now() });
recordActivityFromEvent({ type: "explore.completed", title: "Research complete", detail: "black holes", at: Date.now() });
recordActivityFromEvent({ type: "learn.completed", title: "Learning cycle", detail: "improve memory", at: Date.now() });
console.log(JSON.stringify({
  rows: qsa(byId("homeActivity"), ".activity-item").map(r => r.textContent),
  pills: qsa(byId("homeActivity"), ".activity-type").map(p => p.textContent),
}));
"""
        result = self._run_activity(driver)
        self.assertEqual(len(result["rows"]), 3)
        self.assertIn("improve memory", result["rows"][0])  # newest first
        self.assertIn("open notepad", result["rows"][2])
        self.assertEqual(result["pills"], ["Learn", "Research", "Command"])

    def test_unknown_family_and_empty_title_are_ignored(self) -> None:
        driver = """
recordActivityFromEvent({ type: "vision.completed", title: "Nope", detail: "x", at: Date.now() });
recordActivityFromEvent({ type: "command.completed", title: "", detail: "x", at: Date.now() });
recordActivityFromEvent({ type: "command.completed", title: "Command executed", detail: "open calc", at: Date.now() });
console.log(JSON.stringify({ rows: qsa(byId("homeActivity"), ".activity-item").map(r => r.textContent) }));
"""
        result = self._run_activity(driver)
        self.assertEqual(len(result["rows"]), 1)
        self.assertIn("open calc", result["rows"][0])

    def test_dedupe_window_suppresses_seed_and_stream_double(self) -> None:
        now = 1_700_000_000_000
        driver = f"""
// Simulate the real seed: loadActivityFromServer fills the array AND renders.
activityEntries = [{{ type: "command", title: "Command executed", detail: "open steam", at: {now} }}];
renderActivityFeed();
// The completing tab also receives its own SSE event for the same action —
// the 5s de-dupe window must drop it, leaving exactly one row.
recordActivityFromEvent({{ type: "command.completed", title: "Command executed", detail: "open steam", at: {now + 1000} }});
console.log(JSON.stringify({{ rows: qsa(byId("homeActivity"), ".activity-item").map(r => r.textContent) }}));
"""
        result = self._run_activity(driver)
        self.assertEqual(len(result["rows"]), 1)  # duplicate within 5s window dropped


class BackendFrontendContractTests(unittest.TestCase):
    """Every backend surface must map to an intended frontend render branch.

    The contract registry below is the single place that answers "what renders
    this response?": each (method, path) either names the renderer that owns its
    body, names renderGeneric (the explicit fallback), or is enumerated as a
    non-render consumer (infrastructure probe, EventSource channel, form fill,
    CLI-only API). Drift in either direction fails: a new backend route without
    a declared consumer, or a declared consumer whose endpoint disappears.
    """

    def setUp(self) -> None:
        static = Path("src/novacontrol/web/static")
        js_files = [static / "app.js"]
        js_dir = static / "js"
        if js_dir.is_dir():
            js_files.extend(sorted(js_dir.glob("*.js")))
        self.js = "\n".join(f.read_text(encoding="utf-8") for f in js_files)
        self.render_utils = (static / "js" / "render-utils.js").read_text(encoding="utf-8")
        self.render_panels = (static / "js" / "render-panels.js").read_text(encoding="utf-8")

    # Route -> renderer that owns the body, or one of the NON_RENDER_ROLES markers
    # (no-render — infrastructure / channel / CLI-only endpoint with no panel;
    #  load-settings — GET /settings fills the settings form, no render).
    # The table is the SHARED registry in novacontrol.api.route_consumers:
    # scripts/generate_api_reference.py regenerates docs/API.md from the same
    # rows, so the test, the docs, and the wire contract cannot drift apart.
    ROUTE_CONSUMERS = ROUTE_CONSUMER_TABLE
    ALLOWED_NON_RENDER = set(NON_RENDER_ROLES)

    # run(type) -> renderer dispatch, mirroring render() in render-utils.js.
    RENDER_DISPATCH = [
        ("chat", "renderChatResult"),
        ("explore", "renderExplore"),
        ("command", "renderCommand"),
        ("build", "renderBuild"),
        ("workflow", "renderWorkflow"),
        ("learn", "renderLearning"),
        ("health", "renderHealth"),
        ("settings", "renderSettingsResult"),
        ("generic", "renderGeneric"),
    ]

    # /ask envelope routes (decision.intent values) -> branch inside renderChatResult.
    INTENT_BRANCH: dict[str, str] = {
        "explore": "report",  # payload is a research report -> tryRenderResearch
        "desktop_automation": "command",  # approval plan -> renderCommand
        "browser_automation": "command",
        "phone_control": "command",
        "chat": "general",  # scratch/LLM chat answer -> renderGeneralAiPage
        "plan": "general",
        "self_improvement": "general",
        "agent": "general",
        "memory": "general",
        "project": "general",
        "clarify": "general",
        # Measured readings and vision results are rendered by the GENERAL branch:
        # they carry a finished sentence in `summary` plus their structured data,
        # which is exactly what renderGeneralAiPage consumes.
        "system_status": "general",
        "vision": "general",
    }
    ALLOWED_BRANCHES = {"report", "command", "general"}

    def test_every_api_route_has_a_declared_frontend_consumer(self) -> None:
        """ApiSurface and the registry must agree exactly (drift fails both ways)."""
        routes = {(route.method, route.path) for route in ApiSurface.default().routes}
        self.assertEqual(routes, set(self.ROUTE_CONSUMERS))

    def test_consumer_is_render_branch_or_explicit_fallback(self) -> None:
        """Each consumer names a real renderer or an enumerated non-render role."""
        for route, consumer in self.ROUTE_CONSUMERS.items():
            with self.subTest(route=route):
                if consumer in self.ALLOWED_NON_RENDER:
                    continue
                self.assertTrue(
                    consumer.startswith("render"),
                    f"{route} consumer must name a renderer or be an allowed marker: {consumer}",
                )
                self.assertIn(f"function {consumer}(", self.js, f"missing renderer {consumer}")

    def test_render_dispatches_each_type_to_its_renderer(self) -> None:
        """render() maps every run(type) to the renderer the registry names.

        generic has no explicit `type === "generic"` branch — it IS the final
        `else renderGeneric(...)` fallback, asserted separately.
        """
        for render_type, renderer in self.RENDER_DISPATCH:
            with self.subTest(type=render_type):
                if render_type == "generic":
                    self.assertIn("else renderGeneric(", self.render_utils)
                else:
                    self.assertIn(f'type === "{render_type}"', self.render_utils)
                self.assertIn(f"function {renderer}(", self.js)

    def test_every_ask_intent_has_a_render_branch(self) -> None:
        """Every brain intent value maps to a documented renderChatResult branch."""
        intents = {intent.value for intent in BrainIntent}
        self.assertEqual(intents, set(self.INTENT_BRANCH), "add new intents to INTENT_BRANCH")
        self.assertTrue(set(self.INTENT_BRANCH.values()) <= self.ALLOWED_BRANCHES)
        # Each allowed branch must actually exist in renderChatResult's code.
        # Report branch: the research ANSWER renders as a chat bubble (with
        # source chips), never the full Explore page inside the conversation.
        self.assertIn("looksLikeResearch(payload)", self.render_panels)  # report branch
        self.assertIn("renderResearchBubble(stream, payload)", self.render_panels)
        self.assertIn("function renderResearchBubble(", self.render_panels)
        self.assertNotIn("tryRenderResearch(stream, payload)", self.render_panels)  # no Explore page in chat
        self.assertIn("renderCommand(stream, payload)", self.render_panels)  # command branch
        # General branch: renderGeneralAiPage with its neutral explicit fallback.
        self.assertIn("function renderGeneralAiPage(", self.render_panels)
        self.assertIn("I prepared the result in the local runtime.", self.render_panels)

    def test_destructive_clear_all_tasks_is_double_guarded(self) -> None:
        """Delete All Tasks needs arm-to-confirm AND a toast Undo path.

        A misclick must never wipe history: the first click only arms (nothing
        is deleted), and the actual wipe returns a server undo token that the
        toast action consumes within the window.
        """
        # Guard 1 — arm-to-confirm on the button.
        self.assertIn('classList.contains("armed")', self.render_panels)
        self.assertIn('classList.add("armed")', self.render_panels)
        self.assertIn("Click again to delete ALL", self.render_panels)
        self.assertIn("disarmClearTasksButton", self.render_panels)
        # Guard 2 — the undo contract: the clear handler must read the token
        # and the action primitive must exist with a one-shot settle.
        self.assertIn('requestJson("/tasks/clear"', self.render_panels)
        self.assertIn('requestJson("/tasks/clear/undo"', self.render_panels)
        self.assertIn("showToastWithAction", self.render_panels)
        self.assertIn("function showToastWithAction(", self.js)
        self.assertIn("_pendingAction", self.js)
        # The undo endpoint is a declared, authenticated surface.
        routes = {(route.method, route.path) for route in ApiSurface.default().routes}
        self.assertIn(("POST", "/tasks/clear/undo"), routes)

    def test_chat_history_is_server_fed_not_localstorage_fed(self) -> None:
        """The chat thread is the SHARED server transcript: the panel seeds
        from GET /chat/history and any localStorage use is limited to the
        one-time migration marker — a browser must never own the only copy of
        the conversation.

        APPENDING is the server's job: it records the turn pair inside
        ``handle_request``, the path the UI, the CLI and the GUI all take. The
        browser used to POST /chat/history too, which stored every message
        twice and rendered each one twice after a reload, so the client-side
        append must not come back."""
        # The seed and the one-time migration both read the server surface.
        self.assertIn('requestJson("/chat/history")', self.js)
        self.assertIn('requestJson("/chat/history", { action: "migrate"', self.js)
        # No client-side append: the server is the only writer of turns.
        self.assertNotIn('requestJson("/chat/history", { role', self.js)
        self.assertNotIn("recordChatTurn(", self.js)
        # The old per-browser WRITE path is gone (reads for migration only).
        self.assertNotIn('localStorage.setItem("novacontrol.chatHistory"', self.js)
        # The migration is once-per-browser and idempotent server-side.
        self.assertIn("CHAT_MIGRATION_KEY", self.js)
        # The endpoints are declared, authenticated surfaces.
        routes = {(route.method, route.path) for route in ApiSurface.default().routes}
        self.assertIn(("GET", "/chat/history"), routes)
        self.assertIn(("POST", "/chat/history"), routes)

    def test_build_artifact_is_editable_and_savable(self) -> None:
        """The Build tab closes the loop: the drafted artifact renders as an
        EDITOR pane with Copy + Save-to-disk actions wired to /build/save —
        not a dead <pre> the user can only stare at."""
        self.assertIn("function renderEditableArtifact(", self.render_panels)
        self.assertIn('requestJson("/build/save"', self.render_panels)
        self.assertIn("artifact-code-editor", self.render_panels)
        self.assertIn("navigator.clipboard.writeText", self.render_panels)
        # The endpoint is a declared, authenticated surface.
        routes = {(route.method, route.path) for route in ApiSurface.default().routes}
        self.assertIn(("POST", "/build/save"), routes)

    def test_build_coding_agent_trace_is_rendered_and_model_hint_shown(self) -> None:
        """The coding agent (draft → run → fix loop) is visible: the Build tab
        renders the agent's real step trace, and the panel states UPFRONT
        whether a coding-capable model is configured (agent) or only the
        scaffold fallback is possible."""
        self.assertIn("function renderAgentTrace(", self.render_panels)
        self.assertIn("agent-trace", self.render_panels)
        self.assertIn("agent.fix_rounds", self.render_panels)
        # The no-model hint: server-fed from /status app.brain.model_configured.
        self.assertIn("renderBuildModelHint(", self.js)
        self.assertIn('id="buildModelHint"', (Path("src/novacontrol/web/static") / "index.html").read_text(encoding="utf-8"))
        self.assertIn("brain.model_configured", self.js)

    def test_build_project_mode_and_saved_artifact_runner(self) -> None:
        """Project mode: a Plan Project surface POSTs /build/project, the
        renderer shows the file map + entry + trace + per-file editors, and
        the saved-artifacts strip offers Run buttons for runnable files."""
        html = (Path("src/novacontrol/web/static") / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="codeProjectButton"', html)
        self.assertIn('id="codeProjectInput"', html)
        self.assertIn('id="workspaceArtifacts"', html)
        self.assertIn('requestJson("/build/project"', self.js)
        self.assertIn('requestJson("/build/run"', self.js)
        self.assertIn('requestJson("/build/artifacts"', self.js)
        self.assertIn('data.mode === "code_project"', self.render_panels)
        self.assertIn("refreshWorkspaceArtifacts", self.render_panels)
        # Backend contract: the project route exists and requires a model.
        app_py = (Path("src/novacontrol/api") / "app.py").read_text(encoding="utf-8")
        self.assertIn('"/build/project"', app_py)
        self.assertIn('"/build/artifacts"', app_py)
        self.assertIn('"/build/run"', app_py)

    def test_cloud_test_connection_button_wired_before_connect(self) -> None:
        """Settings: a Test Connection button pings the provider with the
        PASTED key (nothing saved) BEFORE the user commits via Connect."""
        html = (Path("src/novacontrol/web/static") / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="cloudTestButton"', html)
        self.assertIn("function testCloudLlm(", self.js)
        self.assertIn('requestJson("/brain/cloud/test"', self.js)
        # The button sits BEFORE Connect in the row (test-first order).
        self.assertLess(
            html.index('id="cloudTestButton"'),
            html.index('id="cloudConnectButton"'),
        )
        # The endpoint is a declared, authenticated surface.
        routes = {(route.method, route.path) for route in ApiSurface.default().routes}
        self.assertIn(("POST", "/brain/cloud/test"), routes)


class BackendIntentRendererContractTests(unittest.TestCase):
    """Every intent route the brain can emit has a JS renderer that consumes the
    flat {route, intent, summary, data} envelope, generated from the dispatch
    table so future routes fail loudly.

    The backend emits two shapes of response:

      * Flat handler payloads for non-/ask routes, rendered through run(type) in
        render-utils.js, where type is the handler's route string.
      * The /ask envelope {route, intent, summary, data}, where route is the
        handler route and intent is the decision.intent value, rendered by
        renderChatResult (the single chat renderer) which branch-guards on the
        report/command/general paths.

    The BEST_VERSION dispatch table below is generated from the backend handlers
    in application.py (_HANDLERS) plus the flat /plan, /improve/*, /learn/*,
    /system/health, /settings endpoints and the generic fallback routes. Any
    BrainIntent value is a possible /ask intent, so the intent map is generated
    from BrainIntent and asserted to cover every value.

    If a new intent is added to BrainIntent, or a new handler route is emitted,
    this contract must be extended before the change lands — adding a route
    without a renderer is a contract violation, not a silent miss.
    """

    def setUp(self) -> None:
        static = Path("src/novacontrol/web/static")
        js_files = [static / "app.js"]
        js_dir = static / "js"
        if js_dir.is_dir():
            js_files.extend(sorted(js_dir.glob("*.js")))
        self.js = "\n".join(f.read_text(encoding="utf-8") for f in js_files)
        self.render_utils = (static / "js" / "render-utils.js").read_text(encoding="utf-8")
        self.render_panels = (static / "js" / "render-panels.js").read_text(encoding="utf-8")

    # Flat route -> (run type, renderer function). Generated from the backend
    # handler table: each handler route == the run type, and each run type is
    # asserted to map to a real renderer in render() below.
    FLAT_DISPATCH: dict[str, str] = {
        "chat": "renderChatResult",
        "explore": "renderExplore",
        "command": "renderCommand",
        "build": "renderBuild",
        "workflow": "renderWorkflow",
        "learn": "renderLearning",
        "health": "renderHealth",
        "settings": "renderSettingsResult",
    }

    # /ask envelope intent -> branch path inside renderChatResult. Generated from
    # the three real branches the chat renderer owns:
    #   report  -> looksLikeResearch(payload) + renderResearchBubble(stream, payload)
    #              (sourced answer bubble + source chips, NOT the Explore page)
    #   command -> renderCommand(stream, payload)
    #   general -> renderGeneralAiPage(stream, { query, summary, route, payload })
    # Every BrainIntent.value must map here; if a new intent would not clearly
    # own report or command, it lands on general.
    INTENT_BRANCH: dict[str, str] = {
        "explore": "report",
        "desktop_automation": "command",
        "browser_automation": "command",
        "phone_control": "command",
        "chat": "general",
        "plan": "general",
        "self_improvement": "general",
        "agent": "general",
        "memory": "general",
        "project": "general",
        "clarify": "general",
        # Measured readings and vision results are rendered by the GENERAL branch:
        # they carry a finished sentence in `summary` plus their structured data,
        # which is exactly what renderGeneralAiPage consumes.
        "system_status": "general",
        "vision": "general",
    }
    ALLOWED_BRANCHES = frozenset({"report", "command", "general"})

    # /ask routes the envelope can carry, transcribed from application.py's
    # handlers (route strings differ from intent values: PLAN -> "planning",
    # CLARIFY -> "brain", AGENT falls through to _handle_agent). Each route
    # must land on a documented renderChatResult branch, so a new handler route
    # without a render path fails here.
    HANDLER_ROUTES: dict[str, str] = {
        "brain": "general",
        "chat": "general",
        "explore": "report",
        "planning": "general",
        "self_improvement": "general",
        "desktop_automation": "command",
        "phone_control": "command",
        "browser_automation": "command",
        "memory": "general",
        "project": "general",
        "agent": "general",
        "system": "general",
        "vision": "general",
    }

    # Intent -> the route its handler emits (mirrors _HANDLERS + the AGENT
    # fallback). Generated from BrainIntent so a new intent fails until routed.
    INTENT_TO_ROUTE: dict[str, str] = {
        "chat": "chat",
        "explore": "explore",
        "plan": "planning",
        "agent": "agent",
        "self_improvement": "self_improvement",
        "desktop_automation": "desktop_automation",
        "phone_control": "phone_control",
        "browser_automation": "browser_automation",
        "memory": "memory",
        "project": "project",
        "clarify": "brain",
        "system_status": "system",
        "vision": "vision",
    }

    def test_every_envelope_route_has_a_render_branch(self) -> None:
        """Every handler route the /ask envelope can carry maps to a branch."""
        self.assertEqual(
            set(self.INTENT_TO_ROUTE),
            {intent.value for intent in BrainIntent},
            "every BrainIntent needs an intent->route mapping",
        )
        self.assertEqual(
            set(self.INTENT_TO_ROUTE.values()),
            set(self.HANDLER_ROUTES),
            "intent->route table and route->branch table must cover the same routes",
        )
        self.assertEqual(
            set(self.HANDLER_ROUTES.values()),
            {"general", "report", "command"},
            "every handler route must land on one of the three real branches",
        )
        for route, branch in self.HANDLER_ROUTES.items():
            with self.subTest(route=route):
                if branch == "report":
                    self.assertIn("looksLikeResearch(payload)", self.render_panels)
                    self.assertIn("renderResearchBubble(stream, payload)", self.render_panels)
                elif branch == "command":
                    self.assertIn("renderCommand(stream, payload)", self.render_panels)
                else:
                    self.assertIn("renderGeneralAiPage(stream", self.render_panels)

    def test_every_run_type_is_a_real_branch_in_render(self) -> None:
        """Each run(type) is an explicit branch in render() and maps to its renderer."""
        for run_type, renderer in self.FLAT_DISPATCH.items():
            with self.subTest(run_type=run_type):
                self.assertIn(f'type === "{run_type}"', self.render_utils, f"run type {run_type} has no render branch")
                self.assertIn(f"function {renderer}(", self.js, f"renderer {renderer} missing for run type {run_type}")

    def test_generic_fallback_is_the_final_else_branch(self) -> None:
        """The generic fallback renders through renderGeneric as the else case."""
        self.assertIn("else renderGeneric(", self.render_utils)
        self.assertIn("function renderGeneric(", self.js)

    def test_every_brain_intent_has_an_envelope_branch(self) -> None:
        """Every BrainIntent value the /ask envelope can carry maps to a real branch."""
        intents = {intent.value for intent in BrainIntent}
        self.assertEqual(intents, set(self.INTENT_BRANCH), "add new BrainIntent values to INTENT_BRANCH")
        self.assertTrue(set(self.INTENT_BRANCH.values()) <= self.ALLOWED_BRANCHES)

        # Each intent's route lands on a branch that exists in renderChatResult.
        for intent in BrainIntent:
            route = self.INTENT_TO_ROUTE[intent.value]
            branch = self.HANDLER_ROUTES[route]
            with self.subTest(intent=intent.value, route=route, branch=branch):
                if branch == "report":
                    self.assertIn("looksLikeResearch(payload)", self.render_panels)
                    self.assertIn("renderResearchBubble(stream, payload)", self.render_panels)
                elif branch == "command":
                    self.assertIn("renderCommand(stream, payload)", self.render_panels)
                else:
                    self.assertIn("renderGeneralAiPage(stream", self.render_panels)


class ChatResearchBubbleDomTests(unittest.TestCase):
    """Research answers INSIDE Chat render as conversation bubbles, not an
    Explore page.

    The user's complaint: asking a research question in Chat produced the full
    Explore dashboard inside the chat stream — query chip, section headings,
    "Ask Next" question chips, sources rail — instead of an answer bubble.
    renderChatResult must route report payloads to renderResearchBubble (answer
    text + source chips only) and never call tryRenderResearch.

    Runs the REAL static JS in Node against the same minimal DOM shim the
    renderGeneralAiPage tests use; skips without Node.
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")

    # index.html load order (effects.js/app.js excluded like the general-page
    # harness; render-explore.js is REQUIRED here — the bubble path consumes
    # looksLikeResearch and sourceChips from it).
    SCRIPTS = ("js/dom.js", "js/state.js", "js/render-utils.js", "js/render-explore.js", "js/render-panels.js")

    def _run_chat_render(self, envelope: dict, query: str) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        scripts = "\\n".join(
            (self.STATIC / name).read_text(encoding="utf-8") for name in self.SCRIPTS
        )
        driver = f"""
const envelope = {json.dumps(envelope)};
state.lastQuery = {json.dumps(query)};
const stream = makeNode("div");
stream.id = "chatStream";
// Minimal querySelector: only the selector renderResearchBubble uses.
stream.querySelector = (sel) => {{
  if (sel.startsWith(".message.assistant")) {{
    const msgs = qsa(stream, ".message").filter((n) => n._classes().includes("assistant"));
    return msgs.length ? msgs[msgs.length - 1] : null;
  }}
  return null;
}};
document.getElementById = (id) => (id === "chatStream" ? stream : null);
// Track nav hand-off without a real SPA: the explore chip must click the
// Explore nav item, never re-run research (no exploreButton click).
var navClicks = 0;
document.querySelector = (sel) => {{
  if (sel === '.nav-item[data-panel="explorePanel"]') return {{ click: () => {{ navClicks += 1; }} }};
  return null;
}};
renderChatResult(envelope);
// Simulated user click on the explore hand-off chip: must switch panels
// (navClicks) without re-running research (exploreButton must stay untouched).
const handoff = qsa(stream, ".explore-handoff")[0];
if (handoff) handoff.click();
console.log(JSON.stringify({{
  messages: qsa(stream, ".message").map((n) => ({{ cls: n.className, text: n.textContent }})),
  chips: qsa(stream, ".source-chip").map((n) => n.textContent),
  exploreHandoffs: qsa(stream, ".explore-handoff").map((n) => n.textContent),
  navClicks: navClicks,
  explorePage: {{
    layouts: qsa(stream, ".ai-answer-layout").length,
    queryChips: qsa(stream, ".query-chip").length,
    sections: qsa(stream, ".answer-section").length,
    followups: qsa(stream, ".followup-chip").length,
    rails: qsa(stream, ".source-rail").length,
    highlights: qsa(stream, ".highlight-grid").length,
  }},
}}));
"""
        script = (
            "const fs = require('fs');"
            + RenderGeneralAiPageDomTests.SHIM.format()
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            + "".join(
                f" + fs.readFileSync('src/novacontrol/web/static/js/{name.split('/')[-1]}','utf8') + '\\n'"
                for name in self.SCRIPTS[1:]
            )
            + " + " + json.dumps(driver) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"chat renderer crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    def _report_envelope(self) -> tuple[dict, str]:
        query = "explain quantum computing in simple terms"
        report = {
            "topic": "quantum computing",
            "overview": "Research on quantum computing from example.edu: 2 source(s) analyzed.",
            "answer": (
                "Based on research from example.edu, here is what you need to know about quantum computing:\n\n"
                "**What it is:**\n- A quantum computer stores information in qubits, which can hold "
                "superpositions of 0 and 1 at the same time.\n- Entanglement links qubits so measuring "
                "one instantly constrains the other."
            ),
            "key_points": ["Qubits superpose.", "Entanglement links qubits."],
            "source_chips": [
                {"label": "example.edu", "url": "https://example.edu/quantum"},
                {"label": "physics.stackexchange.com", "url": "https://physics.stackexchange.com/qubits"},
            ],
            "sources": [
                {"title": "Quantum basics", "url": "https://example.edu/quantum", "snippet": "Qubits superpose.", "source_type": "web"},
            ],
            "learning_path": ["Learn qubits.", "Learn entanglement.", "Build a circuit."],
            "follow_up_questions": ["What is a qubit?", "How does entanglement work?"],
        }
        return {"route": "explore", "intent": "explore", "summary": report["answer"], "data": report}, query

    def test_research_answer_renders_as_a_conversation_bubble(self) -> None:
        """The explore branch renders user+assistant bubbles with the structured
        answer text (intro line, "What it is:" heading, bullets), source chips,
        and an explore hand-off chip — and NONE of the Explore-page furniture
        (no "Ask Next" question chips, no sources rail, no page layout)."""
        envelope, query = self._report_envelope()
        result = self._run_chat_render(envelope, query)

        self.assertEqual(len(result["messages"]), 2, "expected the user bubble + the answer bubble")
        user, assistant = result["messages"]
        self.assertIn("user", user["cls"])
        self.assertIn(query, user["text"])
        self.assertIn("assistant", assistant["cls"])
        # The structured answer body: intro line + section heading + bullets.
        self.assertIn("here is what you need to know about quantum computing", assistant["text"])
        self.assertIn("What it is:", assistant["text"])
        self.assertIn("superpositions of 0 and 1", assistant["text"])  # the real answer body
        # Sourced claims stay clickable.
        self.assertEqual(result["chips"], ["example.edu", "physics.stackexchange.com"])
        # The explore hand-off chip is present, and clicking it switches to the
        # Explore panel — it must NOT re-run research (no exploreButton click).
        self.assertEqual(result["exploreHandoffs"], ["explore"])
        self.assertGreaterEqual(result["navClicks"], 1, "explore chip must switch to the Explore panel")

        # The Explore page must NOT appear inside the conversation.
        page = result["explorePage"]
        self.assertEqual(page["layouts"], 0, "no ai-answer-layout in the chat stream")
        self.assertEqual(page["queryChips"], 0, "no query chip in the chat stream")
        self.assertEqual(page["sections"], 0, "no Explore answer-sections in the chat stream")
        self.assertEqual(page["followups"], 0, "no Ask Next question chips in chat")
        self.assertEqual(page["rails"], 0, "no sources rail in the chat stream")
        self.assertEqual(page["highlights"], 0, "no highlight grid in the chat stream")

    def test_empty_research_answer_falls_back_to_honest_text(self) -> None:
        """A report with no answer text must not render an empty bubble."""
        envelope, query = self._report_envelope()
        envelope["data"]["answer"] = ""
        envelope["data"]["overview"] = ""  # extractor would fall back to overview otherwise
        result = self._run_chat_render(envelope, query)
        assistant = result["messages"][-1]
        self.assertIn("sources returned nothing usable", assistant["text"])


if __name__ == "__main__":
    unittest.main()


class ExecutionStatusBannerDomTests(unittest.TestCase):
    """DOM-level pins for renderCommand's execution verdict (defect A).

    The banner and the summary line used to be written independently: the banner
    said "Approved & Executed / All planned actions completed" whenever the
    approval token had been consumed, while the summary counted real results. A
    refused discovery therefore read as a completed run. These tests drive the
    real render-panels.js in Node against the shared DOM shim and require ONE
    authoritative verdict for both, covering success, partial, failure, refusal,
    zero-action workflows and read-only discovery.
    """

    NODE = shutil.which("node")
    STATIC = Path("src/novacontrol/web/static")
    SCRIPTS = RenderGeneralAiPageDomTests.SCRIPTS
    OLD_CLAIM = "All planned actions completed"

    def _render_command(self, data: dict) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        shim = RenderGeneralAiPageDomTests.SHIM.format()
        driver = f"""
const data = {json.dumps(data)};
const out = makeNode("div");
renderCommand(out, data);
console.log(JSON.stringify({{
  summaries: qsa(out, ".summary").map(n => n.textContent),
  banners: qsa(out, ".approval-banner").map(n => ({{ cls: n.className, text: n.textContent }})),
  cards: qsa(out, ".info-card").map(n => n.textContent),
  buttons: flatten(out).filter(n => n.tagName === "BUTTON").map(n => n.textContent),
}}));
"""
        # ONE eval: the shim's const bindings and the scripts' function
        # declarations must share scope (the harness rule from
        # RenderGeneralAiPageDomTests).
        source = (
            "const fs = require('fs');"
            + shim
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-panels.js','utf8') + '\\n'"
            " + " + json.dumps(driver) + ");"
        )
        proc = subprocess.run([self.NODE, "-e", source], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"renderCommand crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    # ── payload builders ────────────────────────────────────

    def _payload(self, actions, results, *, approved=True, summary=None):
        return {
            "route": "desktop_automation",
            "family": "desktop",
            "status": "executed" if approved else "waiting_for_approval",
            "command": "find the Include subfolders checkbox in the Export dialog",
            "target": "Include subfolders",
            "summary": summary,
            "approval": {
                "required": True,
                "approved": approved,
                "token": None if approved else "approval-token-123",
                "message": "Review the actions before running them on your computer.",
            },
            "workflow": {"id": "wf", "name": "command", "actions": actions},
            "execution_results": results,
        }

    @staticmethod
    def _action(action_id: str, action_type: str) -> dict:
        return {"id": action_id, "type": action_type, "target": "Include subfolders", "parameters": {}}

    @staticmethod
    def _result(action_id: str, status: str, discovery: dict | None = None) -> dict:
        output = {"keyboard_events": 0}
        if discovery is not None:
            output.update({"discovery": discovery, "binding_source": "observed_foreground"})
        return {"action_id": action_id, "status": status, "output": output, "error": None}

    def _banner(self, data: dict) -> dict:
        out = self._render_command(data)
        self.assertTrue(out["banners"], f"no banner rendered for {data.get('status')}: {out}")
        return {"banner": out["banners"][0], "summary": out["summaries"][0], "raw": out}

    # ── 1. approved + executed successfully ─────────────────

    def test_successful_execution_reports_completion(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_toggle")],
            [self._result("a1", "completed")],
        )
        out = self._banner(data)
        self.assertIn("Completed successfully", out["banner"]["text"])
        self.assertIn("all 1 required action(s) completed", out["banner"]["text"])
        self.assertEqual(out["summary"], "Executed 1/1 action(s) successfully.")
        self.assertIn("approved", out["banner"]["cls"], "a full success keeps the green skin")

    def test_approval_alone_is_never_reported_as_completion(self) -> None:
        """Consuming the token must not be enough to claim success."""
        data = self._payload(
            [self._action("a1", "uia_toggle")],
            [self._result("a1", "failed")],
        )
        out = self._banner(data)
        self.assertTrue(data["approval"]["approved"], "precondition: the token was consumed")
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])
        self.assertNotIn("Completed successfully", out["banner"]["text"])
        self.assertIn("Failed", out["banner"]["text"])

    # ── 2. zero successful actions ──────────────────────────

    def test_zero_success_never_claims_all_actions_completed(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_toggle"), self._action("a2", "uia_invoke")],
            [self._result("a1", "failed"), self._result("a2", "failed")],
        )
        out = self._banner(data)
        joined = out["banner"]["text"] + " " + out["summary"]
        self.assertNotIn(self.OLD_CLAIM, joined)
        self.assertIn("Failed", out["banner"]["text"])
        self.assertIn("No action completed", out["banner"]["text"])
        self.assertEqual(out["summary"], "Executed 0/2 action(s) successfully.")
        self.assertIn("failed", out["banner"]["cls"], "a failure must not wear the success skin")

    # ── 3. partial ──────────────────────────────────────────

    def test_partial_execution_is_named_partial(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_invoke"), self._action("a2", "uia_toggle")],
            [self._result("a1", "completed"), self._result("a2", "failed")],
        )
        out = self._banner(data)
        self.assertIn("Partially completed", out["banner"]["text"])
        self.assertIn("1 of 2 action(s) completed; 1 did not", out["banner"]["text"])
        self.assertEqual(
            out["summary"], "Executed 1/2 action(s) successfully; 1 did not complete."
        )
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])

    # ── 4. refusal ──────────────────────────────────────────

    def test_refused_execution_is_reported_as_refused(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_toggle")],
            [self._result("a1", "denied")],
        )
        out = self._banner(data)
        self.assertIn("Refused", out["banner"]["text"])
        self.assertIn("denied; nothing ran", out["banner"]["text"])
        self.assertEqual(out["summary"], "Executed 0/1 action(s): denied.")
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])

    # ── 5. read-only discovery ──────────────────────────────

    def test_discovery_unique_match_is_an_inspection_not_a_completed_action(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_discover")],
            [
                self._result(
                    "a1",
                    "completed",
                    {
                        "outcome": "unique_match",
                        "ok": True,
                        "detail": "One control matches: 'Include subfolders' (CheckBox).",
                        "chosen": {
                            "element": {
                                "name": "Include subfolders",
                                "automation_id": "chkInclude",
                                "control_type": "CheckBox",
                            }
                        },
                        "candidates": [{"element": {"name": "Include subfolders"}}],
                        "inspected": 9,
                    },
                )
            ],
        )
        out = self._banner(data)
        text = out["banner"]["text"]
        self.assertIn("Inspection complete", text)
        self.assertIn("nothing was activated", text)
        self.assertIn("Located 'Include subfolders' (CheckBox).", text)
        self.assertIn("read-only", text)
        self.assertNotIn("Action completed successfully", text)
        self.assertNotIn("desktop action", text.lower())
        self.assertEqual(out["summary"], "Discovery completed: unique match. Nothing was activated.")
        # The typed result card is still rendered from the same payload.
        self.assertTrue(any("Include subfolders" in card for card in out["raw"]["cards"]))

    def test_discovery_no_match_is_a_refusal(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_discover")],
            [
                self._result(
                    "a1",
                    "failed",
                    {
                        "outcome": "no_match",
                        "ok": False,
                        "detail": "No control in the bound window matches the description.",
                        "chosen": None,
                        "candidates": [],
                        "inspected": 8,
                    },
                )
            ],
        )
        out = self._banner(data)
        self.assertIn("Inspection refused", out["banner"]["text"])
        self.assertIn("nothing was activated", out["banner"]["text"])
        self.assertIn("No Match", out["banner"]["text"])
        self.assertIn("No control in the bound window matches", out["banner"]["text"])
        self.assertEqual(out["summary"], "Discovery completed: no match. Nothing was activated.")
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])

    def test_discovery_ambiguity_is_a_refusal_with_its_detail(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_discover")],
            [
                self._result(
                    "a1",
                    "failed",
                    {
                        "outcome": "ambiguous",
                        "ok": False,
                        "detail": "2 controls match equally well ('Duplicate A', 'Duplicate B'); a caller must choose one. Nothing was selected.",
                        "chosen": None,
                        "candidates": [{"element": {"name": "Duplicate A"}}, {"element": {"name": "Duplicate B"}}],
                        "inspected": 9,
                    },
                )
            ],
        )
        out = self._banner(data)
        self.assertIn("Inspection refused", out["banner"]["text"])
        self.assertIn("nothing was activated", out["banner"]["text"])
        self.assertIn("Ambiguous:", out["banner"]["text"])
        self.assertIn("Nothing was selected", out["banner"]["text"])
        self.assertEqual(out["summary"], "Discovery completed: ambiguous. Nothing was activated.")

    # ── 6. zero-action workflow ─────────────────────────────

    def test_zero_action_workflow_never_claims_completion(self) -> None:
        data = self._payload([], [])
        out = self._banner(data)
        self.assertIn("Approved", out["banner"]["text"])
        self.assertIn("nothing was dispatched", out["banner"]["text"])
        self.assertEqual(out["summary"], "No action was dispatched.")
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])
        self.assertNotIn("Completed successfully", out["banner"]["text"])

    # ── 7. banner/summary agreement ─────────────────────────

    def test_summary_and_banner_agree_on_the_same_counts(self) -> None:
        cases = [
            ([self._action("a1", "uia_toggle")], [self._result("a1", "completed")], "1/1"),
            (
                [self._action("a1", "uia_toggle"), self._action("a2", "uia_toggle")],
                [self._result("a1", "completed"), self._result("a2", "failed")],
                "1/2",
            ),
            (
                [self._action("a1", "uia_toggle"), self._action("a2", "uia_toggle")],
                [self._result("a1", "failed"), self._result("a2", "failed")],
                "0/2",
            ),
        ]
        for actions, results, expected in cases:
            with self.subTest(expected=expected):
                out = self._banner(self._payload(actions, results))
                completed = sum(1 for item in results if item["status"] == "completed")
                self.assertIn(f"{completed}/{len(results)}", out["summary"])
                self.assertIn(expected, out["summary"])
                # The banner sentence about counts must agree with the summary.
                if completed and completed < len(results):
                    self.assertIn(
                        f"{completed} of {len(results)} action(s) completed",
                        out["banner"]["text"],
                    )

    # ── 8. plan stage unchanged ─────────────────────────────

    def test_an_answered_browser_search_keeps_the_servers_composed_summary(self) -> None:
        """A successful run's summary can BE the answer; the banner still decides.

        A browser search composes its answer into the server summary ("Top 6 web
        results: …"), so replacing that line with the generic count silently
        deleted the answer from the panel.
        """
        data = self._payload(
            [self._action("a1", "browser_navigate"), self._action("a2", "browser_extract")],
            [self._result("a1", "completed"), self._result("a2", "completed")],
            summary="Top 6 web results: quantum computing - Wikipedia; What is quantum computing? - IBM",
        )
        out = self._banner(data)
        self.assertEqual(out["summary"], data["summary"], "the composed answer must survive")
        self.assertIn("Completed successfully", out["banner"]["text"])
        self.assertNotIn(self.OLD_CLAIM, out["banner"]["text"])

    def test_discovery_ignores_a_server_summary_that_sounds_like_an_action(self) -> None:
        """The server words a discovery as "Executed 1/1 …"; the page must not."""
        data = self._payload(
            [self._action("a1", "uia_discover")],
            [
                self._result(
                    "a1",
                    "completed",
                    {
                        "outcome": "unique_match",
                        "ok": True,
                        "detail": "One control matches: 'Include subfolders' (CheckBox).",
                        "chosen": {"element": {"name": "Include subfolders", "control_type": "CheckBox"}},
                    },
                )
            ],
            summary="Executed 1/1 action(s) successfully.",
        )
        out = self._banner(data)
        self.assertEqual(out["summary"], "Discovery completed: unique match. Nothing was activated.")
        self.assertIn("nothing was activated", out["banner"]["text"].lower())

    def test_plan_stage_still_asks_for_approval(self) -> None:
        data = self._payload(
            [self._action("a1", "uia_discover")],
            [],
            approved=False,
            summary="Planned: Find 'Include subfolders' (CheckBox) - inspection only; no input is sent",
        )
        out = self._banner(data)
        self.assertIn("Approval needed", out["banner"]["text"])
        self.assertEqual(out["summary"], data["summary"], "the plan summary is untouched")
        self.assertTrue(
            any("Approve And Run" == text for text in out["raw"]["buttons"]),
            "a tokened plan still offers execution",
        )


class ActivityEventScopingDomTests(unittest.TestCase):
    """SSE routing pins for the companion (defect B).

    The activity channel is app-wide, so a CLI run, another tab or an out-of-band
    API call also reaches this page. Feed such a frame to the companion and the
    face pins \"WORKING / Running action 1/1\" forever, because nothing on this
    page can ever complete that run. These tests drive the real render-utils.js
    with a fake EventSource and a recording NovaCompanion: only a frame this
    page's own run owns may set progress, and app-wide completion still notifies.
    """

    NODE = shutil.which("node")

    def _run(self) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        shim = RenderGeneralAiPageDomTests.SHIM.format()
        driver = r'''
var companion = [];
var steps = [];
// apiKey() reads byId('tokenInput'); the shim has no getElementById, and the
// throw would make connectActivitySource swallow the constructor call.
document.getElementById = function () { return null; };
var window = {
  NovaCompanion: {
    onProgress: function (data) { companion.push("progress:" + (data && data.detail)); },
    onCompleted: function (family) { companion.push("completed:" + family); },
  },
};
// FakeEventSource is built OUTSIDE this eval and passed in as the EventSource
// parameter (see the source assembly below): Node 24 declares EventSource as a
// lexical global, which no globalThis assignment can shadow.

appendLiveStep = function (targetId, text) { steps.push([targetId, text]); };
connectActivitySource();
connectActivitySource();
connectActivitySource(); // extra calls must neither stack listeners nor open a second source
const src = FakeEventSource.last;

function fire(type, payload) {
  (src.handlers[type] || []).forEach(function (fn) {
    fn({ type: type, data: JSON.stringify(payload) });
  });
}

const out = {
  progressListeners: (src.handlers["command.progress"] || []).length,
  sources: FakeEventSource.constructed,
};

// 1. A run this page does not own: no companion WORKING, no live step.
fire("command.progress", { detail: "Running action 1/1: Locate btnDuplicate", correlation_id: "run-remote" });
out.unrelated = { companion: companion.slice(), steps: steps.slice() };

// 2. This page's own run: both the step and the companion update.
registerActivitySlot("run-local", "command", "jarvisOutput");
fire("command.progress", { detail: "Running action 1/1: Locate Include subfolders", correlation_id: "run-local" });
out.local = { companion: companion.slice(), steps: steps.slice() };

// 3. A late frame for a run that already finished is ignored.
finishActivitySlot("run-local");
fire("command.progress", { detail: "late frame for a finished run", correlation_id: "run-local" });
out.afterRelease = { companion: companion.slice(), steps: steps.slice() };

// 4. Two open runs: an older run's frame never lands on the newer one.
registerActivitySlot("run-old", "command", "jarvisOutput");
registerActivitySlot("run-new", "command", "jarvisOutput2");
fire("command.progress", { detail: "old run step", correlation_id: "run-old" });
fire("command.progress", { detail: "new run step", correlation_id: "run-new" });
out.twoRuns = { companion: companion.slice(), steps: steps.slice() };

// 5. Completion stays app-wide: it is a notice, not an active operation.
fire("command.completed", { detail: "done", correlation_id: "run-remote" });
out.completed = companion.slice();

// 6. Reconnecting must not resurrect a stale WORKING state.
if (typeof src.onerror === "function") src.onerror({});
finishActivitySlot("run-old");
finishActivitySlot("run-new");
fire("command.progress", { detail: "replayed stale step", correlation_id: "run-old" });
out.reconnected = { companion: companion.slice(), steps: steps.slice(), transportUrl: src.url };

// 7. A finished run's late frame must not be adopted by another open run.
registerActivitySlot("run-live", "command", "jarvisOutput3");
finishActivitySlot("run-done");
fire("command.progress", { detail: "late frame while another run is open", correlation_id: "run-done" });
out.notAdopted = { companion: companion.slice(), steps: steps.slice() };

console.log(JSON.stringify(out));
'''
        # Node 24 installs EventSource as a LEXICAL global, so setting it on
        # globalThis changes nothing and connectActivitySource would build the
        # real undici client. Passing it as an IIFE parameter is the only way to
        # shadow it, and one eval keeps the shim's consts and the scripts'
        # function declarations in the same scope (the harness rule).
        source = (
            "const fs = require('fs');"
            "function FakeEventSource(url) { this.url = url; this.handlers = {}; FakeEventSource.last = this; FakeEventSource.constructed = (FakeEventSource.constructed || 0) + 1; }"
            "FakeEventSource.prototype.addEventListener = function (type, fn) {"
            " (this.handlers[type] = this.handlers[type] || []).push(fn); };"
            "(function (EventSource) {"
            + shim
            + "eval(fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/render-utils.js','utf8') + '\\n'"
            " + " + json.dumps(driver) + ");"
            "})(FakeEventSource);"
        )
        proc = subprocess.run([self.NODE, "-e", source], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"render-utils crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_only_the_pages_own_run_sets_companion_progress(self) -> None:
        out = self._run()
        self.assertEqual(out["unrelated"]["companion"], [], "another client's frame must not set WORKING")
        self.assertEqual(out["unrelated"]["steps"], [], "nor may it append a live step")
        self.assertEqual(out["local"]["companion"], ["progress:Running action 1/1: Locate Include subfolders"])
        self.assertEqual(out["local"]["steps"], [["jarvisOutput", "Running action 1/1: Locate Include subfolders"]])

    def test_a_finished_run_cannot_be_revived_by_a_late_frame(self) -> None:
        out = self._run()
        self.assertEqual(out["afterRelease"], out["local"], "a released run takes no more frames")

    def test_two_open_runs_never_cross_talk(self) -> None:
        out = self._run()
        self.assertEqual(
            out["twoRuns"]["steps"][-2:],
            [["jarvisOutput", "old run step"], ["jarvisOutput2", "new run step"]],
            "each frame lands on the slot of the run that sent it",
        )
        self.assertEqual(out["twoRuns"]["companion"][-2:], ["progress:old run step", "progress:new run step"])

    def test_app_wide_completion_still_notifies(self) -> None:
        out = self._run()
        self.assertEqual(out["completed"][-1], "completed:command", "completion stays a global notice")

    def test_reconnection_does_not_restore_a_stale_working_state(self) -> None:
        out = self._run()
        self.assertEqual(out["reconnected"]["companion"], out["completed"])
        self.assertEqual(out["reconnected"]["steps"], out["twoRuns"]["steps"],
                         "no replayed frame appends a step after reconnecting")
        self.assertEqual(out["reconnected"]["transportUrl"], "/events/stream")

    def test_the_channel_is_subscribed_once(self) -> None:
        out = self._run()
        self.assertEqual(out["sources"], 1, "three connects must open one EventSource")
        # Two listeners by design: onActivityEvent (the run-scoped router) and
        # onOrbActivityEvent (the Thinking Orbs adapter), both on this channel.
        self.assertEqual(out["progressListeners"], 2, "connectActivitySource must not stack listeners")

    def test_a_finished_run_cannot_be_adopted_by_another_open_run(self) -> None:
        """The ordering rule: the response closes the run, matching frames included."""
        out = self._run()
        late = "late frame while another run is open"
        self.assertNotIn(["jarvisOutput3", late], out["notAdopted"]["steps"])
        self.assertNotIn(f"progress:{late}", out["notAdopted"]["companion"])
        self.assertEqual(out["notAdopted"]["steps"], out["reconnected"]["steps"])

    def test_source_guards_companion_progress_behind_the_slot(self) -> None:
        source = (Path("src/novacontrol/web/static/js/render-utils.js")).read_text(encoding="utf-8")
        block = source[source.index("function onActivityEvent(event)"):source.index("// Show one live line")]
        self.assertLess(
            block.index("if (!slot) return;"),
            block.index("window.NovaCompanion.onProgress(data)"),
            "the companion call must sit behind the run-slot guard",
        )


class CompanionFaceIdleDomTests(unittest.TestCase):
    """The companion face must stop describing work once the work is over.

    The face is driven both by this page's runs and by the app-wide activity
    adapter. An adapter frame that arrived just before a run's result used to set
    "Executing / Running action 1/1: ..." and nothing could ever clear it: the
    idle view was ignored, and the finished run cannot report again. These tests
    drive the real companion.js and require the idle view to clear exactly the
    working faces, while a gate, an error and a live listen survive it.
    """

    NODE = shutil.which("node")

    def _trace(self, prelude: str) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        shim = RenderGeneralAiPageDomTests.SHIM.format()
        driver = prelude + (
            "\nconsole.log(JSON.stringify({ state: companionRuntime.state, detail: companionRuntime.detail }));\n"
        )
        # window/localStorage must exist BEFORE companion.js loads: it publishes
        # window.NovaCompanion at load time, and `var window` in the driver would
        # only be assigned after the scripts had already run.
        prelude_js = (
            "var window = {};\n"
            "var localStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };\n"
            "var sessionStorage = localStorage;\n"
        )
        source = (
            "const fs = require('fs');"
            + shim
            + "eval(" + json.dumps(prelude_js) + " + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/dom.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/state.js','utf8') + '\\n'"
            " + fs.readFileSync('src/novacontrol/web/static/js/companion.js','utf8') + '\\n' + "
            + json.dumps(driver)
            + ");"
        )
        proc = subprocess.run([self.NODE, "-e", source], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"companion.js crashed under the shim: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_an_idle_view_clears_a_stale_executing_face(self) -> None:
        out = self._trace(
            'window.NovaCompanion.onActivity({ state: "working", description: "Running action 1/1: Locate chkInclude" });\n'
            'const during = companionRuntime.state;\n'
            'window.NovaCompanion.onActivity({ state: "idle" });\n'
            'if (during !== "executing") throw new Error("expected executing, got " + during);'
        )
        self.assertEqual(out["state"], "idle")
        self.assertEqual(out["detail"], "")

    def test_an_idle_view_does_not_clear_a_gate_or_a_live_listen(self) -> None:
        waiting = self._trace(
            'window.NovaCompanion.setState("waiting_for_approval", "Waiting for your approval");\n'
            'window.NovaCompanion.onActivity({ state: "idle" });'
        )
        self.assertEqual(waiting["state"], "waiting_for_approval", "an approval gate is not work in progress")
        # The adapter never reports "listening"; the voice layer owns that face.
        listening = self._trace(
            'window.NovaCompanion.setState("listening", "Listening");\n'
            'window.NovaCompanion.onActivity({ state: "idle" });'
        )
        self.assertEqual(listening["state"], "listening", "a live microphone outlives an idle view")

    def test_an_idle_view_waits_for_a_local_run_that_is_still_in_flight(self) -> None:
        out = self._trace(
            'window.NovaCompanion.onRunStart("command", "Working");\n'
            'window.NovaCompanion.onActivity({ state: "idle" });'
        )
        self.assertEqual(out["state"], "executing", "this page is still working")


class ActivitySupersedeDomTests(unittest.TestCase):
    """A plan's waiting activity must not outlive the execution of that plan.

    `runResult(waiting)` is a real stop, so the activity stays non-terminal. Once
    the operator approves and runs the same command, a newer activity of the same
    family starts; if the older waiting one is left open it outlives the newer
    result (terminal activities fade, waiting ones do not) and the view falls back
    to a plan that no longer exists - the companion then says "Waiting for
    approval" after a refusal. These tests drive the real activity-state.js.
    """

    NODE = shutil.which("node")

    def _run(self, prelude: str) -> dict:
        if self.NODE is None:
            self.skipTest("node is not installed")
        driver = (
            "var api = window.NovaActivity;\n"
            "var out = {};\n"
            + prelude
            + "\nconsole.log(JSON.stringify(out));\nprocess.exit(0);\n"
        )
        prelude_js = (
            "var window = {};\n"
            "var document = { hidden: false, addEventListener: function () {}, removeEventListener: function () {},"
            " querySelectorAll: function () { return []; } };\n"
        )
        script = (
            "const fs = require('fs');"
            + "eval(" + json.dumps(prelude_js) + " + '\\n'"
            + " + fs.readFileSync('src/novacontrol/web/static/js/activity-state.js','utf8') + '\\n' + "
            + json.dumps(driver)
            + ");"
        )
        proc = subprocess.run([self.NODE, "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, f"activity-state.js crashed: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_an_execution_closes_its_plans_waiting_activity(self) -> None:
        out = self._run(
            'api.runStart("command", { correlationId: "run-plan" });\n'
            'api.runResult("command", { waiting: true });\n'
            'out.afterPlan = api.getState("main").state;\n'
            'api.runStart("command", { correlationId: "run-exec" });\n'
            'out.afterStart = api.getState("main").state;\n'
            'var waitingLeft = api.snapshot().filter(function (e) { return !e.terminal && e.state === "waiting"; });\n'
            'out.waitingLeft = waitingLeft.length;\n'
            'api.runResult("command", {});\n'
            'out.afterResult = api.getState("main").state;\n'
        )
        self.assertEqual(out["afterPlan"], "waiting", "a plan awaiting approval is a real stop")
        self.assertEqual(out["waitingLeft"], 0, "the executed plan's gate is closed, not left open")
        self.assertIn(out["afterStart"], ("working", "executing"))
        self.assertEqual(out["afterResult"], "completed")

    def test_a_plan_left_unexecuted_keeps_its_gate(self) -> None:
        out = self._run(
            'api.runStart("command", { correlationId: "run-plan" });\n'
            'api.runResult("command", { waiting: true });\n'
            'out.state = api.getState("main").state;\n'
        )
        self.assertEqual(out["state"], "waiting", "nothing superseded it, so the gate stands")

    def test_an_unrelated_family_survives_the_supersede(self) -> None:
        out = self._run(
            'api.runStart("explore", { correlationId: "run-explore" });\n'
            'api.runStart("command", { correlationId: "run-a" });\n'
            'api.runResult("command", { waiting: true });\n'
            'api.runStart("command", { correlationId: "run-b" });\n'
            'var explore = api.snapshot().filter(function (e) { return e.id === "run-explore"; })[0];\n'
            'out.exploreOpen = Boolean(explore) && !explore.terminal;\n'
        )
        self.assertTrue(out["exploreOpen"], "only the same family is superseded")
