"""Extra 1 — the animated companion, pinned against the real module.

``CompanionRuntimeTests`` runs the actual ``static/js/companion.js`` in Node
against a minimal DOM shim and drives it the way the application does: through
``run()``'s start/result/error hooks, the live activity frames, the voice
callbacks and the workspace drawer. It pins the properties that make the
companion honest:

* all twelve states exist, and each one is entered from a real event;
* a payload that executed nothing, only part of it, or none of its
  verification is reported as UNCERTAIN, never SUCCESS;
* a failure and an approval gate hold until this tab acts;
* a run that never ran is never called successful, and an aborted run is
  CANCELLED rather than an error;
* the drawer shows the real timeline, context and selected Atrium facility;
* pausing stops the animation loop without freezing the state, and an Avatar
  Lab definition is either accepted with its fields applied or refused with a
  reason.

``CompanionAssetTests`` pins the wiring in the served page: the stage, every id
the module touches, the drawer markup, and the one classification seam in
``render-utils.js`` that decides the outcome.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

STATIC = Path("src/novacontrol/web/static")

# The DOM shim + driver, evaluated in ONE scope with companion.js so `const`
# shim bindings and the module's own top-level functions share it. Everything
# the module touches is provided; nothing it does reaches outside this harness.
_HARNESS = r"""
const fs = require('fs');
const els = new Map();
let rafActive = 0;
let rafCancels = 0;
let nextRaf = 1;
const listeners = [];

function makeEl(id) {
  const el = {
    id,
    tagName: 'DIV',
    className: '',
    attrs: {},
    dataset: {},
    style: {
      _v: {},
      setProperty(name, value) { this._v[name] = String(value); },
      removeProperty(name) { delete this._v[name]; },
      getPropertyValue(name) { return this._v[name] || ''; },
    },
    textContent: '',
    title: '',
    value: '',
    files: [],
    children: [],
    focused: false,
    hidden: false,
    disabled: false,
    handlers: {},
    classList: {
      _s: new Set(),
      add(...c) { c.forEach((name) => this._s.add(name)); },
      remove(...c) { c.forEach((name) => this._s.delete(name)); },
      contains(c) { return this._s.has(c); },
      toggle(c, force) {
        const on = force === undefined ? !this._s.has(c) : Boolean(force);
        if (on) this._s.add(c); else this._s.delete(c);
        return on;
      },
    },
    appendChild(child) { this.children.push(child); child.parent = this; return child; },
    get firstChild() { return this.children[0] || null; },
    removeChild(child) {
      const i = this.children.indexOf(child);
      if (i >= 0) this.children.splice(i, 1);
      return child;
    },
    setAttribute(n, v) { this.attrs[n] = String(v); },
    getAttribute(n) { return this.attrs[n]; },
    addEventListener(ev, fn) { (this.handlers[ev] = this.handlers[ev] || []).push(fn); },
    removeEventListener(ev, fn) {
      const list = this.handlers[ev] || [];
      const i = list.indexOf(fn);
      if (i >= 0) list.splice(i, 1);
    },
    clicks: 0,
    click() { this.clicks += 1; (this.handlers.click || []).forEach((fn) => fn({})); },
    focus() { this.focused = true; },
  };
  return el;
}

function byId(id) {
  if (!els.has(id)) els.set(id, makeEl(id));
  return els.get(id);
}

['companionStage', 'companionCore', 'novaAvatarStageMount',
 'novaAvatarStageFloatMount', 'companionName', 'companionState',
 'companionDetail', 'companionPauseButton', 'companionSpeakButton',
 'companionAvatarButton', 'companionAvatarInput', 'companionDetailsButton',
 'companionPanel', 'companionPanelTitle', 'companionPanelClose',
 'companionPanelState', 'companionPanelElapsed', 'companionPanelDetail',
 'companionPanelTransport', 'companionPanelChat', 'companionExplainAtrium',
 'companionContext', 'companionTimeline', 'companionChatLog', 'companionSuggestions',
 'companionChatForm', 'companionChatInput', 'companionSendButton', 'companionMicButton',
 'companionThinking', 'chatInput'].forEach(byId);

// The core is CSS/SVG; the shim exposes the stage palette and the core click.
const PARTS = {};
const chatNav = makeEl('chatNav');

const document = {
  hidden: false,
  getElementById: (id) => (els.has(id) ? els.get(id) : null),
  querySelector: (sel) => (String(sel).indexOf('chatPanel') >= 0 ? chatNav : null),
  querySelectorAll: (sel) => {
    const text = String(sel);
    return [];
  },
  createElement: (tag) => makeEl(tag),
  addEventListener: (ev, fn) => { listeners.push({ event: ev, fn }); },
  removeEventListener: (ev, fn) => {
    const i = listeners.findIndex((l) => l.event === ev && l.fn === fn);
    if (i >= 0) listeners.splice(i, 1);
  },
};

const store = {};
const localStorage = {
  getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
  setItem: (k, v) => { store[k] = String(v); },
  removeItem: (k) => { delete store[k]; },
};
const session = {};
const sessionStorage = {
  getItem: (k) => (Object.prototype.hasOwnProperty.call(session, k) ? session[k] : null),
  setItem: (k, v) => { session[k] = String(v); },
  removeItem: (k) => { delete session[k]; },
};

const window = {
  matchMedia: (q) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }),
};

const requestAnimationFrame = () => { rafActive += 1; return nextRaf++; };
const cancelAnimationFrame = () => { rafActive = Math.max(0, rafActive - 1); rafCancels += 1; };
// The panel's one-second render tick is a real interval in the browser; here it
// is recorded so the harness cannot be kept alive by a timer it never clears.
const timers = { started: 0, cleared: 0, last: null };
const setInterval = (fn) => { timers.started += 1; timers.last = fn; return timers.started; };
const clearInterval = () => { timers.cleared += 1; timers.last = null; };

const toasts = [];
function showToast(message) { toasts.push(String(message)); }
let speakCalls = 0;
function speakLast() { speakCalls += 1; }
const state = { lastText: 'A real answer the companion can read aloud.' };

// A previous session's operation must be restored and rendered truthfully.
session['novacontrol.companion.timeline'] = JSON.stringify([{
  id: 'op-seeded',
  state: 'completed',
  label: 'Research report',
  description: 'The report was recorded before the reload.',
  status: 'completed',
  terminal: true,
  startedAt: Date.now() - 5000,
  updatedAt: Date.now() - 5000,
}]);

eval(fs.readFileSync('src/novacontrol/web/static/js/companion.js', 'utf8'));

// The page's own helpers, replaced with deterministic stand-ins: the point is
// the conversation path, not the markdown renderer or the HTTP layer.
function extractAnswerText(data, fallback) {
  if (data && data.answer && typeof data.answer.text === 'string') return data.answer.text;
  return fallback;
}
function renderMd(text) {
  const node = document.createElement('div');
  node.textContent = String(text);
  return node;
}
async function requestJson(path, options = {}) {
  if (path === '/system/health') {
    return { status: 'ok', cpu_percent: 12.5, memory_percent: 41.2, modules: 6, tasks: 3, uptime: '13h 35m' };
  }
  const request = options && options.request ? String(options.request) : '';
  if (/what can you do/i.test(request)) {
    return { route: 'chat', answer: { text: 'I answer through /ask, read the activity channel, and read /system/health.' } };
  }
  return { route: 'chat', answer: { text: 'The result of 2+2 is 4.' } };
}

(async () => {
const C = window.NovaCompanion;
const out = {};
const stageMotion = () => byId('companionStage').dataset.motion;
const label = () => byId('companionState').textContent;
const tone = () => byId('companionState').dataset.tone;
const stageState = () => byId('companionStage').dataset.state;
const corePrimary = () => byId('companionStage').style.getPropertyValue('--core-primary');
const coreSecondary = () => byId('companionStage').style.getPropertyValue('--core-secondary');
const pauseHandlers = () => (byId('companionPauseButton').handlers.click || []).length;
const textOf = (node) => {
  if (!node) return '';
  let text = String(node.textContent || '');
  (node.children || []).forEach((child) => { text += ' ' + textOf(child); });
  return text.trim();
};
const keydown = (node, key) => {
  (node.handlers.keydown || []).forEach((fn) => fn({ key, preventDefault() {} }));
};
const fireDocument = (event) => {
  listeners.filter((l) => l.event === event).forEach((l) => l.fn({ type: event }));
};

out.modulePresent = Boolean(C);
if (!C) { console.log(JSON.stringify(out)); process.exit(0); }

out.exports = {
  states: Object.keys(C.states),
  transitions: Object.keys(C.transitions),
  idleToThinking: C.canTransition('idle', 'thinking'),
  successToSuccess: C.canTransition('success', 'success'),
  idleToSpeaking: C.canTransition('idle', 'speaking'),
};

C.mount();
out.afterMount = {
  state: C.state(),
  label: label(),
  stage: stageState(),
  tone: tone(),
  corePrimary: corePrimary(),
  rafActive,
  pauseHandlers: pauseHandlers(),
  motion: stageMotion(),
  name: byId('companionName').textContent,
};

C.onRunStart('chat', 'Thinking through your question...');
out.thinking = { state: C.state(), label: label(), tone: tone(), stage: stageState(), detail: byId('companionDetail').textContent };

// NovaActivity's research steps are analysis; a plan step is planning; a
// plain tool step is execution.
C.onProgress({ step: 'searching', detail: 'Searching the web' });
out.progressSearch = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onProgress({ step: 'planning', detail: 'Planning the answer' });
out.progressPlan = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onProgress({ detail: 'Running a tool' });
out.progressTool = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };

C.onRunResult('chat');
out.success = { state: C.state(), label: label(), tone: tone(), detail: byId('companionDetail').textContent };

C.onRunError('the request failed');
out.error = { state: C.state(), label: label(), tone: tone(), detail: byId('companionDetail').textContent };

// Error must hold: neither an unrelated voice end nor another client's
// completed work may clear this tab's real failure.
C.onListeningEnd();
C.onCompleted('explore');
out.errorHolds = C.state();

// An aborted request is a cancellation, not a failure.
C.onRunError('AbortError: the operation was aborted');
out.aborted = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };

// The activity channel is app-wide: another client's completion must not settle
// the face while this tab still has a run in flight.
C.onRunStart('explore', 'Researching');
out.appWideWhileLocalRun = { local: C.state() };
C.onCompleted('explore');
out.appWideWhileLocalRun.afterAppWide = C.state();
C.onRunResult('explore');
out.appWideWhileLocalRun.afterLocalResult = C.state();
C.onCompleted('explore');
out.appWideAlone = C.state();

// A plan that came back needing approval is a real stop, not a completion.
C.onRunStart('command', 'Planning the command');
C.onRunResult('command', { waiting: true, waitingDetail: 'Waiting for a phone bridge — approval is not the missing step' });
out.waitingForApproval = { state: C.state(), label: label(), tone: tone(), detail: byId('companionDetail').textContent };
// Another client's completed research cannot take down THIS tab's approval gate.
C.onCompleted('explore');
out.waitingAcrossAppWide = C.state();
C.onRunStart('command', 'Running the approved command');
out.waitingClearedByNewWork = C.state();
C.onRunResult('command');

// Success is gated by what the run actually produced.
C.onRunStart('command');
C.onRunResult('command', { executed: false });
out.notExecuted = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onRunStart('command');
C.onRunResult('command', { partial: true, partialDetail: 'Partially completed — some steps did not run' });
out.partial = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onRunStart('command');
C.onRunResult('command', { verified: false, verifyDetail: 'Finished without verification' });
out.unverified = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onRunStart('command');
C.onRunResult('command', { failed: true, errorDetail: 'The command failed' });
out.failed = { state: C.state(), label: label(), detail: byId('companionDetail').textContent };
C.onRunStart('command');
C.onRunResult('command', { cancelled: true });
out.cancelledResult = { state: C.state(), label: label() };

// Every NovaActivity state maps onto one of the twelve.
C.onRunStart('chat');
C.onActivity({ state: 'searching', description: 'Reading the sources that were found.' });
out.activity = { analyzing: C.state() };
C.onActivity({ state: 'planning', description: 'Building a plan.' });
out.activity.planning = C.state();
C.onActivity({ state: 'working', description: 'Running a tool.' });
out.activity.executing = C.state();
C.onActivity({ state: 'waiting', description: 'The plan needs approval.' });
out.activity.waiting = C.state();
C.onActivity({ state: 'cancelled', description: 'The task was cancelled.' });
out.activity.cancelled = C.state();
C.onActivity({ state: 'unknown', description: 'No update arrived.' });
out.activity.uncertainty = C.state();
C.onActivity({ state: 'error', description: 'A tool failed.' });
out.activity.error = C.state();
C.onRunResult('chat');
// An app-wide completion maps to success when no local run is in flight.
C.setState('thinking');
C.onActivity({ state: 'completed', description: 'The task completed.' });
out.activity.success = C.state();

// Pausing stops the animation loop but never the state.
C.setPaused(true);
out.paused = {
  isPaused: C.isPaused(),
  rafActive,
  motion: stageMotion(),
  panelMotion: byId('companionPanel').dataset.motion,
  stored: localStorage.getItem('novacontrol.companion.motion'),
  pressed: byId('companionPauseButton').getAttribute('aria-pressed'),
};
C.onListening();
out.listeningWhilePaused = {
  state: C.state(),
  label: label(),
  tone: tone(),
  panelMotion: byId('companionPanel').dataset.motion,
};
// The app-wide channel belongs to every client; a live local microphone must
// win over another client's work and completion.
C.onProgress({ detail: 'Another client researching' });
C.onCompleted('explore');
out.listeningWhilePaused.appWideProgressHeld = C.state();
out.listeningWhilePaused.detail = byId('companionDetail').textContent;
C.onListeningEnd();
out.listeningEnd = C.state();
// A run that is still in flight keeps the face working when dictation ends.
C.onRunStart('explore', 'Researching');
C.onListening();
C.onListeningEnd();
out.listeningEndDuringRun = { state: C.state(), label: label() };
C.onRunResult('explore');
C.onSpeechStart();
out.speaking = C.state();
C.onProgress({ detail: 'Another client researching' });
C.onCompleted('explore');
out.speakingHolds = C.state();
C.onSpeechEnd();
out.speechEnd = C.state();

C.setPaused(false);
out.resumed = { isPaused: C.isPaused(), rafActive, motion: stageMotion(), panelMotion: byId('companionPanel').dataset.motion };

// ── Workspace drawer ───────────────────────────────────────────
out.drawer = { opened: C.openPanel(), hidden: byId('companionPanel').hidden };
out.drawer.expanded = byId('companionDetailsButton').getAttribute('aria-expanded');
out.drawer.timeline = byId('companionTimeline').children.length;
out.drawer.timelineText = textOf(byId('companionTimeline'));
out.drawer.stateLabel = byId('companionPanelState').textContent;
out.drawer.contextText = textOf(byId('companionContext'));
out.drawer.transport = byId('companionPanelTransport').dataset.state;
out.drawer.timelineEntries = C.timeline().length;

// The companion never invents an Atrium selection: without one it says so.
out.drawer.explainWithoutAtrium = { result: C.explainAtrium(), toasts: toasts.slice(-1) };

// With a real selection (the Atrium module's own door) it shows that state.
window.NovaAtrium = {
  selection: () => ({
    key: 'chat',
    label: 'Chat',
    state: 'ONLINE',
    detail: 'Chat surface · /ask',
  }),
};
out.drawer.explainWithAtrium = { result: C.explainAtrium() };
out.drawer.contextWithAtrium = textOf(byId('companionContext'));

keydown(byId('companionPanel'), 'Escape');
out.drawer.escapeClosed = byId('companionPanel').hidden;

byId('companionDetailsButton').click();
out.drawer.toggleOpened = byId('companionPanel').hidden;
byId('companionDetailsButton').click();
out.drawer.toggleClosed = byId('companionPanel').hidden;

// Opening Chat from the drawer navigates through the real nav element.
byId('companionPanelChat').click();
out.drawer.chatClicks = chatNav.clicks;
out.drawer.chatFocused = byId('chatInput').focused;
out.drawer.panelClosed = byId('companionPanel').hidden;

// Import seam: a real Avatar Lab export drives colours and eye geometry.
// Motion is paused so the measured eye opening is the imported geometry, not
// the ambient blink that runs alongside it.
C.setPaused(true);
const definition = {
  schema: 'bible-strong/avatar-definition',
  schemaVersion: 1,
  name: 'Ava',
  colors: { body: '#ff0055', eyes: '#00ff88' },
  expressions: {
    neutral: {
      eyes: {
        left: { width: 5, height: 6, angle: 10 },
        right: { width: 5, height: 6, angle: 10 },
        spacing: 30,
      },
    },
  },
  animations: { wave: { steps: [{ expression: 'neutral', holdMs: 400 }] } },
};
const applied = C.applyAvatarDefinition(definition);
out.import = {
  ok: applied.ok,
  name: applied.name,
  ignored: applied.ignored,
  corePrimary: corePrimary(),
  coreSecondary: coreSecondary(),
  nameLabel: byId('companionName').textContent,
  source: byId('companionStage').dataset.avatarSource,
  stored: Boolean(localStorage.getItem('novacontrol.companion.avatar')),
  avatar: C.avatar(),
};

C.setPaused(false);
out.rejectNotObject = C.avatarFromDefinition([]);
out.rejectWrongSchema = C.avatarFromDefinition({ schema: 'something/else' });
out.rejectBadColour = C.avatarFromDefinition({ schema: 'bible-strong/avatar-definition', colors: { body: 'red' } });
out.rejectVersion = C.avatarFromDefinition({ schema: 'bible-strong/avatar-definition', schemaVersion: 9 });

// Re-mounting must not stack listeners or leave a second loop running.
const beforeRemount = { pause: pauseHandlers(), rafActive };
C.mount();
out.remount = {
  before: beforeRemount,
  after: { pause: pauseHandlers(), rafActive },
  restoredPalette: corePrimary(),
  restoredName: byId('companionName').textContent,
};

C.unmount();
out.unmounted = { pause: pauseHandlers(), rafActive, panelHidden: byId('companionPanel').hidden };

// The core is a real control: clicking it opens Chat and focuses the input.
C.mount();
const chatBeforeCore = chatNav.clicks;
byId('companionCore').click();
out.coreClick = { delta: chatNav.clicks - chatBeforeCore, focused: byId('chatInput').focused };

// The Speak control calls the real speech path.
byId('companionSpeakButton').click();
out.speak = { calls: speakCalls };

// Pause control toggles through the UI, not just the API.
byId('companionPauseButton').click();
out.pauseToggle = { paused: C.isPaused(), toasts: toasts.length };

// ── Inactive tab: sleep and wake from the real lifecycle ───────
// Motion is OFF here on purpose: the preference must survive sleep.
document.hidden = true;
fireDocument('visibilitychange');
out.inactive = {
  slept: {
    state: C.state(),
    label: label(),
    tone: tone(),
    stage: stageState(),
    detail: byId('companionDetail').textContent,
    motion: stageMotion(),
    panelMotion: byId('companionPanel').dataset.motion,
  },
};
fireDocument('visibilitychange'); // a duplicated hidden event
out.inactive.duplicate = C.state();
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.woke = C.state();

// A run in flight outranks sleep, and its real result is what comes back.
C.onRunStart('explore', 'Researching while the tab is in the background');
document.hidden = true;
fireDocument('visibilitychange');
out.inactive.workOutranks = { state: C.state(), label: label() };
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.afterWorkVisible = C.state();
C.onRunResult('explore');
out.inactive.afterResult = C.state();

// Sleep remembers what it slept from instead of inventing an idle.
document.hidden = true;
fireDocument('visibilitychange');
out.inactive.sleptFromSuccess = C.state();
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.restoredSuccess = C.state();

// A live microphone is never put to sleep.
C.onListening();
document.hidden = true;
fireDocument('visibilitychange');
out.inactive.listeningHeld = C.state();
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.listeningAfterVisible = C.state();
C.onListeningEnd();

// An unresolved failure survives a hidden tab.
C.onRunError('the command failed');
document.hidden = true;
fireDocument('visibilitychange');
out.inactive.sleptFromError = C.state();
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.restoredError = C.state();

// ── Conversation over the real /ask seam ──────────────────────
const asked = await C.ask('what is 2+2');
const afterAsk = C.chat().slice();
out.conversation = {
  asked,
  turns: afterAsk.map((turn) => ({ role: turn.role, text: turn.text, meta: turn.meta })),
  state: C.state(),
  stateLabel: byId('companionState').textContent,
  panelState: byId('companionPanelState').textContent,
  logCount: byId('companionChatLog').children.length,
  logText: textOf(byId('companionChatLog')),
  suggestions: byId('companionSuggestions').children.map((node) => node.textContent),
  sendLabel: byId('companionSendButton').textContent,
  inputDisabled: byId('companionChatInput').disabled,
};

const healthOk = await C.healthAnswer();
out.health = {
  ok: healthOk === undefined ? true : healthOk,
  text: textOf(byId('companionChatLog')),
  turns: C.chat().slice(-2).map((turn) => turn.text),
  state: C.state(),
};

window.NovaAtrium = {
  selection: () => ({
    key: 'chat',
    label: 'Chat',
    state: 'ONLINE',
    text: 'scratch brain · no model',
    detail: 'Chat surface · /ask',
    component: 'Chat brain',
    endpoints: ['/ask'],
    dependsOn: ['Explore'],
    pipelines: ['ask'],
    activity: 'main · idle',
    target: 'chatPanel',
  }),
  summary: () => ({
    total: 11,
    counts: { ONLINE: 4, IDLE: 2, BUSY: 0, DEGRADED: 1, OFFLINE: 0, ERROR: 0, UNKNOWN: 4 },
    attention: [{ key: 'vision', label: 'Vision', state: 'DEGRADED', text: 'OCR only' }],
    pipelinesLive: 0,
  }),
};
const facilityExplained = C.explainAtrium();
out.facility = {
  explained: facilityExplained,
  turns: C.chat().slice(-2).map((turn) => ({ role: turn.role, text: turn.text, meta: turn.meta })),
  context: textOf(byId('companionContext')),
};

const attentionOk = C.attentionAnswer();
out.attention = {
  ok: attentionOk === undefined ? true : attentionOk,
  turns: C.chat().slice(-2).map((turn) => turn.text),
};

const submitted = C.submitTranscript('summarise the map');
await new Promise((resolve) => setTimeout(resolve, 20));
out.voiceTranscript = {
  submitted: submitted === true || Boolean(submitted && submitted.role === undefined),
  turns: C.chat().slice(-2).map((turn) => turn.role),
  last: C.chat().slice(-1)[0] && C.chat().slice(-1)[0].text,
};

// A page opened in a background tab never sees a transition event, so its
// first visibility read has to put it to sleep on its own.
C.unmount();
document.hidden = true;
C.mount();
out.inactive.openedHidden = C.state();
document.hidden = false;
fireDocument('visibilitychange');
out.inactive.openedHiddenWoke = C.state();

out.tick = { started: timers.started, cleared: timers.cleared };
console.log(JSON.stringify(out));
process.exit(0);
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""


class CompanionRuntimeTests(unittest.TestCase):
    """Drive the real companion.js through the events the app really emits."""

    NODE = shutil.which("node")

    @classmethod
    def setUpClass(cls) -> None:
        if cls.NODE is None:
            raise unittest.SkipTest("node is not installed")
        proc = subprocess.run(  # type: ignore[list-item]
            [cls.NODE, "-e", _HARNESS],
            capture_output=True,
            timeout=120,
        )
        # Node writes UTF-8; decoding with the Windows locale would turn an em
        # dash into mojibake and fail every exact-text compare.
        stderr = proc.stderr.decode("utf-8", "replace")
        if proc.returncode != 0:
            raise AssertionError(f"companion harness failed:\n{stderr}")
        cls.raw = proc.stdout.decode("utf-8", "replace")

    def _out(self) -> dict:
        try:
            return json.loads(self.raw)
        except json.JSONDecodeError as exc:  # a missing console.log reads as this
            raise AssertionError(f"harness produced no JSON: {self.raw!r}") from exc

    def test_module_is_exposed_on_window(self) -> None:
        self.assertTrue(
            self._out().get("modulePresent"), "companion.js did not publish window.NovaCompanion"
        )

    def test_the_declared_states_and_their_transitions_are_declared(self) -> None:
        exports = self._out()["exports"]
        self.assertEqual(
            exports["states"],
            [
                "idle",
                "listening",
                "thinking",
                "analyzing",
                "planning",
                "waiting_for_approval",
                "executing",
                "speaking",
                "success",
                "uncertainty",
                "error",
                "cancelled",
                "sleeping",
            ],
        )
        self.assertEqual(exports["transitions"], exports["states"])
        self.assertTrue(exports["idleToThinking"])
        self.assertTrue(exports["successToSuccess"])
        self.assertFalse(exports["idleToSpeaking"], "idle cannot jump straight to speaking")

    def test_mount_starts_idle_with_css_motion(self) -> None:
        after = self._out()["afterMount"]
        self.assertEqual(after["state"], "idle")
        self.assertEqual(after["label"], "Idle")
        self.assertEqual(after["stage"], "idle")
        self.assertEqual(after["tone"], "idle")
        self.assertEqual(after["rafActive"], 0, "the core must not start a JS animation loop")
        self.assertEqual(after["motion"], "on")
        self.assertEqual(after["name"], "NOVA")

    def test_a_real_chat_run_moves_the_companion_through_thinking(self) -> None:
        out = self._out()
        self.assertEqual(out["thinking"]["state"], "thinking")
        self.assertEqual(out["thinking"]["label"], "Thinking")
        self.assertEqual(out["thinking"]["tone"], "busy")
        self.assertEqual(out["thinking"]["stage"], "thinking")

    def test_live_progress_states_come_from_the_real_step(self) -> None:
        out = self._out()
        self.assertEqual(out["progressSearch"]["state"], "analyzing")
        self.assertEqual(out["progressSearch"]["label"], "Analyzing")
        self.assertEqual(out["progressSearch"]["detail"], "Searching the web")
        self.assertEqual(out["progressPlan"]["state"], "planning")
        self.assertEqual(out["progressPlan"]["detail"], "Planning the answer")
        self.assertEqual(out["progressTool"]["state"], "executing")
        self.assertEqual(out["progressTool"]["detail"], "Running a tool")

    def test_a_finished_run_is_success_until_it_settles(self) -> None:
        success = self._out()["success"]
        self.assertEqual(success["state"], "success")
        self.assertEqual(success["label"], "Success")
        self.assertEqual(success["tone"], "success")
        self.assertIn("Answer ready", success["detail"])

    def test_outcomes_are_gated_by_what_the_run_really_produced(self) -> None:
        out = self._out()
        self.assertEqual(out["notExecuted"]["state"], "uncertainty")
        self.assertEqual(
            out["notExecuted"]["detail"],
            "No action was executed " + chr(0x2014) + " nothing changed",
        )
        self.assertEqual(out["partial"]["state"], "uncertainty")
        self.assertIn("Partially completed", out["partial"]["detail"])
        self.assertEqual(out["unverified"]["state"], "uncertainty")
        self.assertEqual(out["unverified"]["detail"], "Finished without verification")
        self.assertEqual(out["failed"]["state"], "error")
        self.assertEqual(out["failed"]["detail"], "The command failed")
        self.assertEqual(out["cancelledResult"]["state"], "cancelled")

    def test_a_failed_run_is_recorded_and_not_silently_cleared(self) -> None:
        out = self._out()
        self.assertEqual(out["error"]["state"], "error")
        self.assertEqual(out["error"]["label"], "Error")
        self.assertEqual(out["error"]["tone"], "error")
        self.assertEqual(out["error"]["detail"], "the request failed")
        self.assertEqual(out["errorHolds"], "error", "an unrelated event cleared a real failure")
        self.assertEqual(out["aborted"]["state"], "cancelled", "an aborted request is not an error")
        self.assertEqual(out["aborted"]["label"], "Cancelled")

    def test_an_app_wide_completion_cannot_settle_a_tab_that_is_still_working(self) -> None:
        out = self._out()["appWideWhileLocalRun"]
        self.assertEqual(out["local"], "executing")
        self.assertEqual(
            out["afterAppWide"], "executing", "another client's completion settled this tab"
        )
        self.assertEqual(out["afterLocalResult"], "success")
        self.assertEqual(self._out()["appWideAlone"], "success")

    def test_a_plan_awaiting_approval_holds_the_waiting_state(self) -> None:
        waiting = self._out()["waitingForApproval"]
        self.assertEqual(waiting["state"], "waiting_for_approval")
        self.assertEqual(waiting["label"], "Waiting for approval")
        self.assertEqual(waiting["tone"], "busy")
        self.assertIn("Waiting for a phone bridge", waiting["detail"])
        self.assertEqual(self._out()["waitingAcrossAppWide"], "waiting_for_approval")
        self.assertEqual(self._out()["waitingClearedByNewWork"], "executing")

    def test_every_activity_state_maps_onto_a_companion_state(self) -> None:
        activity = self._out()["activity"]
        self.assertEqual(activity["analyzing"], "analyzing")
        self.assertEqual(activity["planning"], "planning")
        self.assertEqual(activity["executing"], "executing")
        self.assertEqual(activity["waiting"], "waiting_for_approval")
        self.assertEqual(activity["cancelled"], "cancelled")
        self.assertEqual(activity["uncertainty"], "uncertainty")
        self.assertEqual(activity["error"], "error")
        self.assertEqual(activity["success"], "success")

    def test_pausing_stops_the_loop_but_not_the_state(self) -> None:
        out = self._out()
        paused = out["paused"]
        self.assertTrue(paused["isPaused"])
        self.assertEqual(paused["rafActive"], 0, "CSS motion must not start a JS loop")
        self.assertEqual(paused["motion"], "paused")
        self.assertEqual(paused["panelMotion"], "paused")
        self.assertEqual(paused["pressed"], "true")
        self.assertEqual(paused["stored"], "paused")
        self.assertEqual(out["listeningWhilePaused"]["state"], "listening")
        self.assertEqual(out["listeningWhilePaused"]["label"], "Listening")
        self.assertEqual(out["listeningWhilePaused"]["tone"], "live")

    def test_voice_listening_and_speaking_are_distinct_states(self) -> None:
        out = self._out()
        self.assertEqual(out["listeningEnd"], "idle")
        self.assertEqual(out["speaking"], "speaking")
        self.assertEqual(out["speechEnd"], "idle")

    def test_app_wide_frames_do_not_stomp_a_live_voice_state(self) -> None:
        out = self._out()
        self.assertEqual(out["listeningWhilePaused"]["appWideProgressHeld"], "listening")
        self.assertEqual(
            out["listeningWhilePaused"]["detail"],
            "",
            "a remote step overwrote the live voice state's detail",
        )
        self.assertEqual(out["speakingHolds"], "speaking")

    def test_ending_dictation_restores_outstanding_work(self) -> None:
        out = self._out()["listeningEndDuringRun"]
        self.assertEqual(out["state"], "executing")
        self.assertEqual(out["label"], "Executing")

    def test_resuming_restores_css_motion(self) -> None:
        resumed = self._out()["resumed"]
        self.assertFalse(resumed["isPaused"])
        self.assertEqual(resumed["rafActive"], 0, "the core must not start a JS animation loop")
        self.assertEqual(resumed["motion"], "on")
        self.assertEqual(resumed["panelMotion"], "on")

    def test_an_inactive_tab_puts_the_sentinel_to_sleep_and_wakes_it(self) -> None:
        inactive = self._out()["inactive"]
        self.assertEqual(inactive["slept"]["state"], "sleeping")
        self.assertEqual(inactive["slept"]["label"], "Sleeping")
        self.assertEqual(inactive["slept"]["tone"], "idle")
        self.assertEqual(inactive["slept"]["stage"], "sleeping")
        self.assertIn("background", inactive["slept"]["detail"])
        # Motion OFF is the reader's choice for the character, not a property of
        # the state: sleeping must not switch the paused layers back on.
        self.assertEqual(inactive["slept"]["motion"], "paused")
        self.assertEqual(inactive["slept"]["panelMotion"], "paused")
        self.assertEqual(
            inactive["duplicate"], "sleeping", "a repeated hidden event restarted the state"
        )
        self.assertEqual(inactive["woke"], "idle", "coming back to the tab did not wake the sentinel")

    def test_work_outranks_sleep_and_real_states_survive_it(self) -> None:
        inactive = self._out()["inactive"]
        self.assertEqual(inactive["workOutranks"]["state"], "executing")
        self.assertEqual(inactive["workOutranks"]["label"], "Executing")
        self.assertEqual(inactive["afterWorkVisible"], "executing")
        self.assertEqual(inactive["afterResult"], "success")
        self.assertEqual(inactive["sleptFromSuccess"], "sleeping")
        self.assertEqual(
            inactive["restoredSuccess"], "success", "waking dropped the state it slept from"
        )
        self.assertEqual(inactive["listeningHeld"], "listening", "a live microphone was put to sleep")
        self.assertEqual(inactive["listeningAfterVisible"], "listening")
        self.assertEqual(inactive["sleptFromError"], "sleeping")
        self.assertEqual(inactive["restoredError"], "error", "a real failure was lost to sleep")
        self.assertEqual(
            inactive["openedHidden"], "sleeping", "a tab opened in the background woke up on screen"
        )
        self.assertEqual(inactive["openedHiddenWoke"], "idle")

    def test_the_drawer_shows_the_real_timeline_and_context(self) -> None:
        drawer = self._out()["drawer"]
        self.assertTrue(drawer["opened"])
        self.assertFalse(drawer["hidden"])
        self.assertEqual(drawer["expanded"], "true")
        self.assertEqual(drawer["stateLabel"], "Idle")
        self.assertGreaterEqual(drawer["timeline"], 1, "the restored operation never rendered")
        self.assertIn("Research report", drawer["timelineText"])
        self.assertIn("No Atrium facility is selected", drawer["contextText"])
        self.assertEqual(drawer["transport"], "unknown")
        self.assertGreaterEqual(drawer["timelineEntries"], 1)
        self.assertFalse(drawer["explainWithoutAtrium"]["result"])
        self.assertIn("Atrium", drawer["explainWithoutAtrium"]["toasts"][0])
        self.assertTrue(drawer["explainWithAtrium"]["result"])
        self.assertIn("Atrium", drawer["contextWithAtrium"])
        self.assertIn("Chat", drawer["contextWithAtrium"])
        self.assertIn("ONLINE", drawer["contextWithAtrium"])
        self.assertTrue(drawer["escapeClosed"], "Escape did not close the drawer")
        self.assertFalse(drawer["toggleOpened"])
        self.assertTrue(drawer["toggleClosed"])
        self.assertEqual(drawer["chatClicks"], 1)
        self.assertTrue(drawer["chatFocused"])
        self.assertTrue(drawer["panelClosed"])

    def test_avatar_lab_definition_drives_the_core_palette(self) -> None:
        imported = self._out()["import"]
        self.assertTrue(imported["ok"])
        self.assertEqual(imported["name"], "Ava")
        self.assertEqual(imported["corePrimary"], "#00ff88")
        self.assertEqual(imported["coreSecondary"], "#ff0055")
        self.assertEqual(imported["nameLabel"], "Ava")
        self.assertEqual(imported["source"], "avatar-lab")
        self.assertTrue(imported["stored"], "an imported avatar must survive a reload")
        self.assertEqual(imported["ignored"], ["animations"])
        self.assertEqual(imported["avatar"]["eyeSpacing"], 0.882)
        self.assertEqual(imported["avatar"]["eyeAngle"], 10)

    def test_a_foreign_file_is_refused_with_a_reason(self) -> None:
        out = self._out()
        self.assertFalse(out["rejectNotObject"]["ok"])
        self.assertIn("JSON object", out["rejectNotObject"]["reason"])
        self.assertFalse(out["rejectWrongSchema"]["ok"])
        self.assertIn("bible-strong/avatar-definition", out["rejectWrongSchema"]["reason"])
        self.assertFalse(out["rejectBadColour"]["ok"])
        self.assertIn("colors.body", out["rejectBadColour"]["reason"])
        self.assertFalse(out["rejectVersion"]["ok"])
        self.assertIn("schema version", out["rejectVersion"]["reason"])

    def test_remount_does_not_stack_listeners_or_loops(self) -> None:
        remount = self._out()["remount"]
        self.assertEqual(remount["before"]["pause"], 1)
        self.assertEqual(remount["after"]["pause"], 1, "a second mount stacked click listeners")
        self.assertEqual(remount["after"]["rafActive"], 0, "CSS motion must not start a JS loop")
        self.assertEqual(remount["restoredPalette"], "#00ff88", "the stored avatar palette was not restored")
        self.assertEqual(remount["restoredName"], "Ava")

    def test_unmount_releases_everything(self) -> None:
        unmounted = self._out()["unmounted"]
        self.assertEqual(unmounted["pause"], 0)
        self.assertEqual(unmounted["rafActive"], 0)
        self.assertTrue(unmounted["panelHidden"])

    def test_the_core_opens_chat_and_speak_uses_the_real_speech_path(self) -> None:
        out = self._out()
        self.assertEqual(
            out["coreClick"]["delta"], 1, "clicking the core did not open the Chat panel"
        )
        self.assertTrue(
            out["coreClick"]["focused"], "clicking the core did not focus the chat input"
        )
        self.assertEqual(out["speak"]["calls"], 1, "the Speak control did not reach speakLast()")

    def test_a_typed_question_uses_the_real_ask_path(self) -> None:
        conversation = self._out()["conversation"]
        self.assertTrue(conversation["asked"])
        roles = [turn["role"] for turn in conversation["turns"]]
        self.assertIn("user", roles)
        self.assertIn("assistant", roles)
        answer = [turn for turn in conversation["turns"] if turn["text"].startswith("The result of 2+2")][0]
        self.assertEqual(answer["role"], "assistant")
        self.assertEqual(answer["meta"], "chat", "the answer must name the route that produced it")
        self.assertEqual(conversation["state"], "success")
        self.assertEqual(conversation["stateLabel"], "Success")
        self.assertGreaterEqual(conversation["logCount"], 4, "the answer never rendered into the log")
        self.assertIn("The result of 2+2 is 4.", conversation["logText"])
        self.assertEqual(conversation["sendLabel"], "Send", "the send button stayed disabled")
        self.assertFalse(conversation["inputDisabled"], "the input stayed disabled after the answer")
        self.assertIn("What needs attention?", conversation["suggestions"])

    def test_health_is_read_from_the_endpoint_not_invented(self) -> None:
        health = self._out()["health"]
        self.assertIn("System health, read now from the server", health["text"])
        self.assertIn("CPU:** 12.5", health["text"])
        self.assertIn("Modules:** 6", health["text"])
        self.assertEqual(health["turns"][0], "Summarize the current system health.")
        self.assertIn("system/health", health["text"])

    def test_explaining_a_facility_uses_the_atrium_selection_in_the_conversation(self) -> None:
        facility = self._out()["facility"]
        self.assertTrue(facility["explained"])
        self.assertEqual(facility["turns"][0]["role"], "user")
        self.assertEqual(facility["turns"][0]["text"], "Explain Chat.")
        brief = facility["turns"][1]["text"]
        self.assertIn("**Chat** is ONLINE", brief)
        self.assertIn("**Endpoints:** /ask", brief)
        self.assertIn("**Depends on:** Explore", brief)
        self.assertIn("**Pipelines:** ask", brief)
        self.assertEqual(facility["turns"][1]["meta"], "atrium · live state")
        self.assertIn("Atrium · Chat", facility["context"])
        self.assertIn("ONLINE", facility["context"])

    def test_attention_comes_from_the_atrium_summary(self) -> None:
        attention = self._out()["attention"]
        self.assertIn("What needs attention right now?", attention["turns"][0])
        self.assertIn("1 of 11 facilities need a look", attention["turns"][1])
        self.assertIn("**Vision — DEGRADED:** OCR only", attention["turns"][1])

    def test_a_voice_transcript_goes_through_the_same_conversation(self) -> None:
        transcript = self._out()["voiceTranscript"]
        self.assertTrue(transcript["submitted"])
        self.assertEqual(transcript["turns"], ["user", "assistant"])
        self.assertIn("The result of 2+2 is 4.", transcript["last"])

    def test_the_pause_control_toggles_through_the_ui(self) -> None:
        out = self._out()
        self.assertTrue(
            out["pauseToggle"]["paused"], "the Motion button did not pause the companion"
        )
        self.assertGreaterEqual(out["pauseToggle"]["toasts"], 1)


class CompanionAssetTests(unittest.TestCase):
    """The served page must carry the stage, its ids, and the module itself."""

    def setUp(self) -> None:
        self.index = (STATIC / "index.html").read_text(encoding="utf-8")
        self.module = (STATIC / "js" / "companion.js").read_text(encoding="utf-8")

    def test_index_ships_the_companion_stage_drawer_and_module(self) -> None:
        for marker in (
            'id="companionStage"',
            'id="companionDetailsButton"',
            'id="companionPanel"',
            'id="companionTimeline"',
            'id="companionContext"',
            'id="companionExplainAtrium"',
            "/static/js/companion.js?v=__NC_ASSET_VERSION__",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.index)

    def test_the_stationary_companion_is_an_abstract_obsidian_sentinel(self) -> None:
        for marker in (
            'class="companion-core-svg"',
            'class="companion-core-portrait"',
            'data-core-part="body"',
            'data-core-part="wings"',
            'data-core-part="optic"',
            'data-core-part="orbit"',
            'data-core-part="platform"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.index)
        for forbidden in ("companion-head", "companion-eye", "companion-mouth", "data-cp="):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.index)

    def test_every_id_the_module_touches_exists_in_the_page(self) -> None:
        ids = set(re.findall(r'byId\("(companion[A-Za-z]+)"\)', self.module))
        ids |= set(re.findall(r'companionSetAttr\("(companion[A-Za-z]+)"', self.module))
        self.assertGreaterEqual(len(ids), 12, "the module stopped addressing the stage it renders")
        # The thinking bubble is created by the module at send time, so it has
        # no static id in the page.
        ids.discard("companionThinking")
        missing = sorted(i for i in ids if f'id="{i}"' not in self.index)
        self.assertEqual(
            missing, [], f"companion.js addresses ids that index.html does not define: {missing}"
        )

    def test_the_conversation_states_where_it_is_kept(self) -> None:
        """sessionStorage is per-tab and survives a reload; say exactly that.

        The earlier evidence claimed a reload cleared the thread. The live
        probe showed 3 messages before and 3 after a reload, so the note would
        have been wrong to promise a reset it does not perform.
        """
        note = re.search(r'<p class="companion-chat-note">(.*?)</p>', self.index, re.DOTALL)
        self.assertIsNotNone(note, "the conversation carries no persistence note")
        text = re.sub(r"<[^>]+>", "", note.group(1))
        self.assertIn("stays in this tab", text)
        self.assertIn("survives a reload", text)
        self.assertIn("lost when the tab closes", text)
        self.assertNotIn("reload clears", text.lower())

    def test_the_companion_loads_no_external_asset_or_package(self) -> None:
        # No vendored Avatar Lab code and no remote runtime: the AGPL blocker is
        # avoided, not worked around. Only the export schema id is referenced.
        self.assertNotRegex(self.module, r"https?://")
        self.assertNotIn("@bible-strong/", self.module)
        self.assertIn('COMPANION_AVATAR_SCHEMA = "bible-strong/avatar-definition"', self.module)

    def test_the_companion_is_driven_by_real_events_not_a_state_timer(self) -> None:
        # There is exactly one dwell timer, and it only ends real success.
        self.assertEqual(self.module.count("setTimeout("), 1)
        self.assertIn("companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS)", self.module)
        self.assertIn(
            'companionSetState(thinking ? "thinking" : "executing", detail || "");', self.module
        )
        self.assertNotIn('companionSetState("working"', self.module)
        for event_hook in (
            "onRunStart",
            "onProgress",
            "onRunResult",
            "onRunError",
            "onActivity",
            "onCancelled",
            "onUncertainty",
        ):
            self.assertIn(event_hook, self.module)

    def test_the_application_calls_the_companion_from_the_real_pipelines(self) -> None:
        render_utils = (STATIC / "js" / "render-utils.js").read_text(encoding="utf-8")
        voice = (STATIC / "js" / "voice.js").read_text(encoding="utf-8")
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("function runOutcome(data)", render_utils)
        self.assertIn("window.NovaCompanion.onRunStart(type", render_utils)
        self.assertIn("const outcome = runOutcome(data);", render_utils)
        self.assertIn("window.NovaCompanion.onRunResult(type, outcome);", render_utils)
        self.assertIn("window.NovaCompanion.onRunError(", render_utils)
        self.assertIn("window.NovaCompanion.onProgress(data)", render_utils)
        self.assertIn("window.NovaCompanion.onListening()", voice)
        self.assertIn("window.NovaCompanion.onSpeechStart()", voice)
        self.assertIn("setupCompanion();", app)

    def test_the_activity_adapter_is_the_companion_s_operation_source(self) -> None:
        self.assertIn("window.NovaActivity.snapshot", self.module)
        self.assertIn("window.NovaActivity.subscribe", self.module)
        self.assertIn("novacontrol.companion.timeline", self.module)
        self.assertIn("window.NovaAtrium", self.module)


if __name__ == "__main__":
    unittest.main()
