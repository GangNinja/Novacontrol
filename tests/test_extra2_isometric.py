"""Extra 2 — the Atrium, pinned against the real module.

``AtriumRuntimeTests`` runs the actual ``static/js/isometric.js`` in Node
against a minimal SVG-capable DOM shim and drives it the way the page does:
building the scene, selecting facilities and pipelines, opening workspaces,
reading the same ``/status`` and ``/novaforge/status`` payload shapes the
server really returns, and feeding the application's own activity adapter so
pipeline animation can be checked.

It pins the properties that make the map a workspace rather than an
illustration:

* all eleven facilities are real buttons drawn as extruded SVG structures;
  selecting one fills the detail panel and only its "Open workspace" action
  performs the sidebar nav click;
* every facility state comes from a reported field, and an absent field says
  UNKNOWN instead of inventing a number;
* a failed status read marks metered facilities ERROR and unmetered ones
  UNKNOWN (never a false "ok");
* the nine documented pipelines join real workspaces, and a flow animates only
  while NovaActivity reports a matching real source and state;
* a pipeline is selectable in its own right and the detail panel reports its
  direction, endpoints and whether it is live, idle or static;
* the summary the companion reads is derived from the same badges;
* the status poll stops when the Atrium is left and pauses while hidden.

``AtriumAssetTests`` pins the served page and the module's own tables: the
panel and detail markup, every object target, the pipeline table against the
object table, and the fact that every facility has its own drawing.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

STATIC = Path("src/novacontrol/web/static")
MODULE = STATIC / "js" / "isometric.js"
MID = "\N{MIDDLE DOT}"

# The DOM shim + driver, evaluated in ONE scope with activity-state.js and
# isometric.js so the module's top-level functions and the shim share bindings.
# Everything the module touches is provided; nothing it does reaches the
# network.
_HARNESS = r"""
const fs = require('fs');

const els = new Map();
const docListeners = [];
const navClicks = {};
const toasts = [];
const fetchCalls = [];
const failures = new Set();
const intervals = { created: 0, cleared: 0, last: null };
const routes = {
  '/status': {
    app: {
      runtime_started: true,
      modules: ['core', 'brain'],
      tracked_tasks: 4,
      brain: { mode: 'scratch', effective_mode: 'scratch', model_configured: false, model: '', provider: 'scratch' },
      phone_bridge: { available: false, state: 'no_device', devices: [] },
      vision_pipeline: { provider: { available: false }, ocr: { available: true } },
    },
  },
  '/novaforge/status': { status: { active_session: null, capture_supported: true } },
};

function makeEl(tag) {
  const el = {
    tagName: String(tag).toUpperCase(),
    id: '',
    children: [],
    attrs: {},
    dataset: {},
    handlers: {},
    classList: {
      _s: new Set(),
      add(...names) { names.forEach((n) => this._s.add(n)); },
      remove(...names) { names.forEach((n) => this._s.delete(n)); },
      contains(name) { return this._s.has(name); },
      toggle(name, force) {
        const on = force === undefined ? !this._s.has(name) : Boolean(force);
        if (on) this._s.add(name); else this._s.delete(name);
        return on;
      },
    },
    style: { _p: {}, setProperty(name, value) { this._p[name] = String(value); } },
    _text: '',
    title: '',
    type: '',
    value: '',
    disabled: false,
    hidden: false,
    clicks: 0,
    scrollLeft: 0,
    scrollWidth: 0,
    clientWidth: 0,
    _rect: null,
    getBoundingClientRect() {
      if (this._rect) return this._rect;
      const width = Number(this.scrollWidth) || 0;
      return { left: 0, top: 0, right: width, bottom: 0, width, height: 0, x: 0, y: 0 };
    },
    scrollTo(options = {}) {
      const max = Math.max(0, this.scrollWidth - this.clientWidth);
      this.scrollLeft = Math.max(0, Math.min(max, Number(options.left) || 0));
    },
    appendChild(child) { this.children.push(child); child.parent = this; return child; },
    removeChild(child) {
      const i = this.children.indexOf(child);
      if (i >= 0) this.children.splice(i, 1);
      child.parent = null;
      return child;
    },
    setAttribute(name, value) {
      this.attrs[name] = String(value);
      if (name === 'id') this.id = String(value);
      if (name.startsWith('data-')) {
        const key = name.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
        this.dataset[key] = String(value);
      }
    },
    getAttribute(name) { return this.attrs[name]; },
    addEventListener(event, fn) { (this.handlers[event] = this.handlers[event] || []).push(fn); },
    removeEventListener(event, fn) {
      const list = this.handlers[event] || [];
      const i = list.indexOf(fn);
      if (i >= 0) list.splice(i, 1);
    },
    focus() { this.focused = true; document.activeElement = this; },
    click() {
      this.clicks += 1;
      const handlers = [...(this.handlers.click || [])];
      handlers.forEach((fn) => fn({
        target: this,
        stopPropagation() { this.stopped = true; },
        preventDefault() {},
      }));
    },
    querySelector(selector) {
      if (String(selector) === 'title') return findTag(this, 'title');
      return null;
    },
  };
  Object.defineProperty(el, 'firstChild', { get() { return this.children[0] || null; } });
  Object.defineProperty(el, 'textContent', {
    get() {
      if (this._text) return this._text;
      return this.children.map((child) => child.textContent).join('');
    },
    set(value) {
      this._text = String(value);
      this.children.length = 0;
    },
  });
  return el;
}

function findTag(node, tag) {
  if (String(node.tagName).toLowerCase() === tag) return node;
  for (const child of node.children || []) {
    const hit = findTag(child, tag);
    if (hit) return hit;
  }
  return null;
}

function findById(node, id) {
  if (node.id === id) return node;
  for (const child of node.children || []) {
    const hit = findById(child, id);
    if (hit) return hit;
  }
  return null;
}

function byId(id) {
  if (!els.has(id)) {
    const node = makeEl(id.endsWith('Panel') ? 'section' : 'div');
    node.id = id;
    els.set(id, node);
  }
  return els.get(id);
}

function fireDocument(event) {
  docListeners.filter((l) => l.event === event.type).forEach((l) => l.fn(event));
}

const PANELS = [
  'homePanel', 'atriumPanel', 'chatPanel', 'explorePanel', 'routingPanel',
  'jarvisPanel', 'visionPanel', 'novaforgePanel', 'buildPanel', 'learnPanel',
  'systemPanel', 'settingsPanel', 'cliPanel',
];
PANELS.forEach((panel) => byId(panel));
byId('homePanel').classList.add('active');

const navs = new Map();
PANELS.forEach((panel) => {
  const nav = makeEl('button');
  nav.dataset.panel = panel;
  nav.closest = (selector) => (selector === '.nav-item' || selector === '.iso-canvas' ? (selector === '.nav-item' ? nav : null) : null);
  nav.click = () => {
    navClicks[panel] = (navClicks[panel] || 0) + 1;
    PANELS.forEach((id) => byId(id).classList.remove('active'));
    byId(panel).classList.add('active');
    fireDocument({ type: 'click', target: nav });
  };
  navs.set(panel, nav);
});

const scene = byId('isoScene');
const isoScroll = byId('isoScroll');
byId('isoMap');
byId('isoPanHint');
byId('isoStatusSource');
byId('isoRefreshButton');
byId('tokenInput');
byId('isoLiveStrip');
['isoDetail', 'isoDetailKind', 'isoDetailTitle', 'isoDetailState', 'isoDetailPurpose',
 'isoDetailComponent', 'isoDetailActivity', 'isoDetailRecent', 'isoDetailEndpoints',
 'isoDetailDepends', 'isoDetailPipelines', 'isoDetailOpen', 'isoDetailAsk',
 'isoDetailClose'].forEach(byId);

function findFacility(key) {
  return findById(scene, `isoState-${key}`) ? facilityGroup(key) : null;
}

function facilityGroup(key) {
  const nodes = [];
  (function walk(node) {
    if (node.dataset && node.dataset.isoKey === key) nodes.push(node);
    (node.children || []).forEach(walk);
  })(scene);
  return nodes[0] || null;
}

function facilityGroups() {
  const nodes = [];
  (function walk(node) {
    if (node.dataset && node.dataset.isoKey) nodes.push(node);
    (node.children || []).forEach(walk);
  })(scene);
  return nodes;
}

function flowGroups() {
  const nodes = [];
  (function walk(node) {
    if (node.dataset && node.dataset.pipeline) nodes.push(node);
    (node.children || []).forEach(walk);
  })(scene);
  return nodes;
}

function canvas() {
  const nodes = [];
  (function walk(node) {
    if (String(node.tagName).toLowerCase() === 'svg') nodes.push(node);
    (node.children || []).forEach(walk);
  })(scene);
  return nodes[0] || null;
}

const document = {
  hidden: false,
  getElementById: (id) => (els.has(id) ? els.get(id) : findById(scene, id)),
  createElement: (tag) => makeEl(tag),
  createElementNS: (_ns, tag) => makeEl(tag),
  createTextNode: (text) => {
    const node = makeEl('#text');
    node.textContent = String(text);
    return node;
  },
  addEventListener: (event, fn) => { docListeners.push({ event, fn }); },
  removeEventListener: (event, fn) => {
    const i = docListeners.findIndex((l) => l.event === event && l.fn === fn);
    if (i >= 0) docListeners.splice(i, 1);
  },
  querySelector(selector) {
    const sel = String(selector);
    const match = sel.match(/^\.nav-item\[data-panel="(.+)"\]$/);
    if (match) return navs.get(match[1]) || null;
    return null;
  },
  querySelectorAll() { return []; },
};

const window = {};
function showToast(message) { toasts.push(String(message)); }
const setInterval = (fn) => { intervals.created += 1; intervals.last = fn; return intervals.created; };
const clearInterval = () => { intervals.cleared += 1; intervals.last = null; };

async function fetch(path, options = {}) {
  fetchCalls.push({ path: String(path), headers: options.headers || {} });
  if (failures.has(path)) throw new Error(`${path} blocked`);
  return { ok: true, status: 200, json: async () => routes[path] };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

(async () => {
  eval(fs.readFileSync('src/novacontrol/web/static/js/state.js', 'utf8'));
  eval(fs.readFileSync('src/novacontrol/web/static/js/activity-state.js', 'utf8'));
  eval(fs.readFileSync('src/novacontrol/web/static/js/isometric.js', 'utf8'));

  const A = window.NovaAtrium;
  const N = window.NovaActivity;
  const out = { modulePresent: Boolean(A), activityPresent: Boolean(N) };
  if (!A) { console.log(JSON.stringify(out)); return; }

  const byKey = Object.fromEntries(A.objects.map((object) => [object.key, object]));
  A.renderStatus(routes['/status'], routes['/novaforge/status']);
  const setup = A.setup();
  out.setup = {
    returnedPanel: setup === byId('atriumPanel'),
    active: A.isActive(),
    built: A.debug().built,
    objects: A.objects.length,
    pipelines: A.pipelines.length,
    facilities: facilityGroups().length,
    flows: flowGroups().length,
    canvas: Boolean(canvas()),
    arts: facilityGroups().map((node) => {
      const art = [];
      (function walk(child) {
        if (child.attrs && String(child.attrs.class || '').includes('iso-art--')) art.push(child.attrs.class);
        (child.children || []).forEach(walk);
      })(node);
      return art[0] || '';
    }),
    triangles: (() => {
      let count = 0;
      (function walk(node) {
        if (String(node.tagName).toLowerCase() === 'polygon') count += 1;
        (node.children || []).forEach(walk);
      })(canvas());
      return count;
    })(),
  };

  // Selecting a facility fills the detail panel; it does NOT navigate.
  const chatButton = facilityGroup('chat');
  chatButton.click();
  const chatSelection = A.selection();
  out.selection = {
    selection: chatSelection,
    title: byId('isoDetailTitle').textContent,
    kind: byId('isoDetailKind').textContent,
    state: byId('isoDetailState').textContent,
    stateAttr: byId('isoDetailState').dataset.state,
    purpose: byId('isoDetailPurpose').textContent,
    component: byId('isoDetailComponent').textContent,
    endpoints: byId('isoDetailEndpoints').textContent,
    depends: byId('isoDetailDepends').textContent,
    pipeButtons: byId('isoDetailPipelines').children.map((node) => node.textContent),
    activity: byId('isoDetailActivity').textContent,
    recent: byId('isoDetailRecent').textContent,
    pressed: chatButton.attrs['aria-pressed'],
    selectedClass: chatButton.classList.contains('is-selected'),
    navClicks: navClicks['chatPanel'] || 0,
    openDisabled: byId('isoDetailOpen').disabled,
    openText: byId('isoDetailOpen').textContent,
  };

  byId('isoDetailOpen').click();
  out.open = {
    navClicks: navClicks['chatPanel'] || 0,
    panelActive: byId('chatPanel').classList.contains('active'),
    stillSelected: A.debug().selected,
  };

  const cleared = A.clear();
  out.clear = {
    cleared,
    selection: A.selection(),
    title: byId('isoDetailTitle').textContent,
    pressed: chatButton.attrs['aria-pressed'],
    selectedClass: chatButton.classList.contains('is-selected'),
    openDisabled: byId('isoDetailOpen').disabled,
  };

  // Escape clears; arrow keys move the selection across the real positions.
  chatButton.click();
  (scene.handlers.keydown || []).forEach((fn) => fn({ key: 'ArrowRight', preventDefault() {} }));
  out.keyboard = { afterRight: A.debug().selected, focus: (facilityGroup(A.debug().selected) || {}).focused };
  (scene.handlers.keydown || []).forEach((fn) => fn({ key: 'Escape', preventDefault() {} }));
  out.escape = { selected: A.debug().selected, title: byId('isoDetailTitle').textContent };

  // Tab can reach a facility before it is selected; arrows then move from focus.
  facilityGroup('core').focus();
  (scene.handlers.keydown || []).forEach((fn) => fn({ key: 'ArrowRight', preventDefault() {} }));
  out.keyboardFromFocus = { selected: A.debug().selected, focus: (facilityGroup(A.debug().selected) || {}).focused };
  A.clear();

  out.selectUnknown = { result: A.select('not-a-facility'), selected: A.debug().selected };
  out.unknown = { result: A.navigate('notAPanel'), toasts: toasts.slice() };

  // Pipelines are first-class selectable objects.
  const askFlow = flowGroups().find((node) => node.dataset.pipeline === 'ask');
  const navBeforePipeline = navClicks['chatPanel'] || 0;
  askFlow.click();
  out.pipeline = {
    selected: A.debug().selectedPipeline,
    facility: A.debug().selected,
    title: byId('isoDetailTitle').textContent,
    kind: byId('isoDetailKind').textContent,
    state: byId('isoDetailState').textContent,
    purpose: byId('isoDetailPurpose').textContent,
    component: byId('isoDetailComponent').textContent,
    endpoints: byId('isoDetailEndpoints').textContent,
    navClicks: (navClicks['chatPanel'] || 0) - navBeforePipeline,
    openText: byId('isoDetailOpen').textContent,
    askDisabled: byId('isoDetailAsk').disabled,
    selectedClass: askFlow.classList.contains('is-selected'),
    details: A.pipelineSelection(),
  };
  byId('isoDetailOpen').click();
  out.pipelineOpen = { navClicks: (navClicks['chatPanel'] || 0) - navBeforePipeline - out.pipeline.navClicks, sourcePanel: byId('chatPanel').classList.contains('active') };

  // The companion door is honest when the companion module is absent.
  A.select('chat');
  out.askCompanion = { result: A.askCompanion(), toasts: toasts.slice(-1) };
  A.clear();

  // Live facility states: only reported fields become text or state.
  const badge = (key, status, forge, options = {}) => A.badge(byKey[key], status, forge, options);
  const realStatus = routes['/status'];
  out.badges = {
    core: badge('core', realStatus),
    coreStopped: badge('core', { app: { runtime_started: false, modules: [] } }),
    coreMissing: badge('core', { app: {} }),
    chatScratch: badge('chat', realStatus),
    chatLlm: badge('chat', { app: { brain: { effective_mode: 'llm', model_configured: true } } }),
    jarvisNone: badge('jarvis', realStatus),
    jarvisTwo: badge('jarvis', { app: { phone_bridge: { available: true, state: 'paired', devices: [{ id: 'a' }, { id: 'b' }] } } }),
    visionOcr: badge('vision', realStatus),
    visionNone: badge('vision', { app: { vision_pipeline: { provider: { available: false }, ocr: { available: false } } } }),
    forgeSession: badge('novaforge', null, { status: { active_session: 'session-1', capture_supported: true } }),
    forgeCapture: badge('novaforge', null, { status: { active_session: null, capture_supported: true } }),
    forgeNoCapture: badge('novaforge', null, { status: { active_session: null, capture_supported: false } }),
    forgeDown: badge('novaforge', null, null, { novaforgeError: 'blocked' }),
    buildScaffold: badge('build', realStatus),
    buildModel: badge('build', { app: { brain: { model_configured: true, model: 'qwen2.5', provider: 'ollama' } } }),
    system: badge('system', realStatus),
    systemMissing: badge('system', { app: { tracked_tasks: 2 } }),
    explore: badge('explore', realStatus),
    errorLive: badge('core', null, null, { error: 'blocked' }),
    errorIdle: badge('learn', null, null, { error: 'blocked' }),
  };

  A.renderStatus(realStatus, routes['/novaforge/status']);
  out.rendered = {};
  A.objects.forEach((object) => {
    const node = document.getElementById(`isoState-${object.key}`);
    const group = facilityGroup(object.key);
    out.rendered[object.key] = {
      text: node.textContent, tone: node.dataset.tone, state: node.dataset.state, live: node.dataset.live,
      groupState: group.attrs['data-state'],
    };
  });
  out.summary = A.summary();
  out.liveStrip = byId('isoLiveStrip').children.map((node) => node.textContent);

  // A live refresh reads both endpoints and forwards the bearer token.
  byId('tokenInput').value = 'tok-extra2';
  fetchCalls.length = 0;
  await A.refresh();
  out.refresh = {
    calls: fetchCalls.map((call) => call.path),
    auth: fetchCalls.map((call) => call.headers.Authorization || ''),
    source: byId('isoStatusSource').textContent,
    sourceClass: byId('isoStatusSource').className,
    core: document.getElementById('isoState-core').textContent,
    coreState: document.getElementById('isoState-core').dataset.state,
    novaforge: document.getElementById('isoState-novaforge').textContent,
  };

  failures.add('/novaforge/status');
  await A.refresh();
  out.forgeFailure = {
    core: document.getElementById('isoState-core').textContent,
    novaforge: document.getElementById('isoState-novaforge').textContent,
    state: document.getElementById('isoState-novaforge').dataset.state,
    tone: document.getElementById('isoState-novaforge').dataset.tone,
    sourceClass: byId('isoStatusSource').className,
  };
  failures.delete('/novaforge/status');

  failures.add('/status');
  await A.refresh();
  out.statusFailure = {
    core: document.getElementById('isoState-core').textContent,
    tone: document.getElementById('isoState-core').dataset.tone,
    state: document.getElementById('isoState-core').dataset.state,
    live: document.getElementById('isoState-core').dataset.live,
    learn: document.getElementById('isoState-learn').textContent,
    learnState: document.getElementById('isoState-learn').dataset.state,
    learnLive: document.getElementById('isoState-learn').dataset.live,
    source: byId('isoStatusSource').textContent,
    sourceClass: byId('isoStatusSource').className,
    strip: byId('isoLiveStrip').children.map((node) => node.textContent),
  };
  failures.delete('/status');
  await A.refresh();

  out.activation = { before: A.debug(), pollsBefore: { created: intervals.created, cleared: intervals.cleared } };
  A.activate();
  await sleep(120);
  out.activation.after = A.debug();
  out.activation.polls = { created: intervals.created, cleared: intervals.cleared };

  // Pipelines: nine documented flows; a flow animates only from a matching
  // real activity source and state, never from a timer.
  N.reset();
  out.flows = { idle: A.debug().flows };
  N.runStart('chat');
  out.flows.chatRun = A.debug().flows;
  chatButton.click();
  out.flows.detail = {
    pipes: byId('isoDetailPipelines').children.map((node) => ({ label: node.textContent, live: node.dataset.live })),
    activity: byId('isoDetailActivity').textContent,
    related: flowGroups().filter((node) => node.dataset.related === 'true').map((node) => node.dataset.pipeline),
    active: flowGroups().filter((node) => node.dataset.active === 'true').map((node) => node.dataset.pipeline),
  };
  A.clear();
  N.runResult('chat');
  out.flows.chatDone = A.debug().flows;
  N.ingest('explore.progress', { step: 'searching', detail: 'searching sources', correlation_id: 'corp-1' });
  out.flows.research = A.debug().flows;
  N.ingest('explore.completed', { detail: 'report ready', correlation_id: 'corp-1' });
  out.flows.researchDone = A.debug().flows;
  N.ingest('command.progress', { detail: 'running action', correlation_id: 'corp-2' });
  out.flows.command = A.debug().flows;
  N.ingest('tool.started', { tool: 'filesystem.read', correlation_id: 'corp-3' });
  out.flows.verify = A.debug().flows;
  N.reset();
  out.flows.reset = A.debug().flows;

  // Poll pause: hidden tabs do not fetch, becoming visible refreshes again.
  document.hidden = true;
  fetchCalls.length = 0;
  await A.refresh();
  out.hidden = { calls: fetchCalls.length };
  document.hidden = false;
  fetchCalls.length = 0;
  fireDocument({ type: 'visibilitychange' });
  await sleep(60);
  out.visible = { calls: fetchCalls.length };

  out.deactivated = { ok: A.deactivate(), debug: A.debug(), polls: { created: intervals.created, cleared: intervals.cleared } };

  const listenerCounts = () => ({
    click: docListeners.filter((l) => l.event === 'click').length,
    visibility: docListeners.filter((l) => l.event === 'visibilitychange').length,
    refresh: (byId('isoRefreshButton').handlers.click || []).length,
    open: (byId('isoDetailOpen').handlers.click || []).length,
    ask: (byId('isoDetailAsk').handlers.click || []).length,
    clear: (byId('isoDetailClose').handlers.click || []).length,
  });
  const beforeSetupAgain = listenerCounts();
  const subscribersBefore = N.diagnostics().subscribers;
  A.setup();
  out.listeners = {
    before: beforeSetupAgain,
    after: listenerCounts(),
    subscribersBefore,
    subscribersAfter: N.diagnostics().subscribers,
  };

  byId('atriumPanel').classList.add('active');
  A.setup();
  out.restore = { active: A.isActive(), built: A.debug().built };
  A.deactivate();

  // Narrow viewport: the map keeps its readable scale and pans. The overflow
  // state drives the edge fade/hint, and selecting an off-screen facility pans
  // it into view instead of selecting something the reader cannot see.
  isoScroll.scrollWidth = 900;
  isoScroll.clientWidth = 360;
  isoScroll.scrollLeft = 0;
  isoScroll._rect = { left: 0, right: 360, top: 0, bottom: 0, width: 360, height: 0, x: 0, y: 0 };
  facilityGroup('settings')._rect = { left: 700, right: 780, top: 0, bottom: 0, width: 80, height: 0, x: 700, y: 0 };
  facilityGroup('core')._rect = { left: 60, right: 140, top: 0, bottom: 0, width: 80, height: 0, x: 60, y: 0 };
  out.reach = { start: A.syncOverflow(), hintHidden: byId('isoPanHint').hidden };
  A.select('settings');
  out.reach.afterSelect = { scrollLeft: isoScroll.scrollLeft, selected: A.debug().selected };
  isoScroll.scrollLeft = 540;
  out.reach.atEnd = A.syncOverflow();
  isoScroll.scrollWidth = 360;
  out.reach.fits = { state: A.syncOverflow(), hintHidden: byId('isoPanHint').hidden };
  isoScroll.scrollWidth = 900;
  isoScroll.scrollLeft = 0;
  out.reach.alreadyVisible = A.reveal('core');

  out.debug = A.debug();
  console.log(JSON.stringify(out));
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
"""


class AtriumRuntimeTests(unittest.TestCase):
    """Drive the real isometric.js through the page's own seams."""

    NODE = shutil.which("node")

    @classmethod
    def setUpClass(cls) -> None:
        if cls.NODE is None:
            raise unittest.SkipTest("node is not installed")
        proc = subprocess.run(
            [cls.NODE, "-e", _HARNESS],
            capture_output=True,
            timeout=120,
        )
        stderr = proc.stderr.decode("utf-8", "replace")
        if proc.returncode != 0:
            raise AssertionError(f"atrium harness failed:\n{stderr}")
        cls.raw = proc.stdout.decode("utf-8", "replace")

    def _out(self) -> dict:
        try:
            return json.loads(self.raw)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"harness produced no JSON: {self.raw!r}") from exc

    def test_module_is_exposed_and_builds_one_isometric_scene(self) -> None:
        out = self._out()
        self.assertTrue(out.get("modulePresent"), "isometric.js did not publish window.NovaAtrium")
        self.assertTrue(out.get("activityPresent"))
        setup = out["setup"]
        self.assertTrue(setup["returnedPanel"])
        self.assertTrue(setup["built"])
        self.assertTrue(setup["canvas"], "the Atrium must render as one SVG scene")
        self.assertEqual(setup["objects"], 11)
        self.assertEqual(setup["facilities"], 11)
        self.assertEqual(setup["pipelines"], 9, "the map must document its nine real pipelines")
        self.assertEqual(setup["flows"], 9, "every pipeline needs a drawn flow")
        self.assertEqual(len(set(setup["arts"])), 11, "two facilities share one drawing")
        self.assertGreater(setup["triangles"], 80, "the facilities are not extruded volumes")

    def test_selecting_a_facility_fills_the_detail_panel_without_navigating(self) -> None:
        selection = self._out()["selection"]
        detail = selection["selection"]
        self.assertIsNotNone(detail)
        self.assertEqual(detail["key"], "chat")
        self.assertEqual(detail["target"], "chatPanel")
        self.assertEqual(detail["state"], "ONLINE", "a scratch brain is a working brain, not a failure")
        self.assertEqual(selection["title"], "Chat")
        self.assertEqual(selection["kind"], "Selected facility")
        self.assertEqual(selection["state"], "ONLINE")
        self.assertEqual(selection["stateAttr"], "ONLINE")
        self.assertIn("/ask", selection["endpoints"])
        self.assertIn("Explore", selection["depends"])
        self.assertTrue(any("ask" in label for label in selection["pipeButtons"]))
        self.assertIn("main", selection["activity"])
        self.assertEqual(selection["pressed"], "true")
        self.assertTrue(selection["selectedClass"])
        self.assertEqual(selection["navClicks"], 0, "a click must select, not navigate")
        self.assertFalse(selection["openDisabled"])
        self.assertEqual(selection["openText"], "Open workspace")

    def test_open_workspace_performs_the_sidebar_nav_click(self) -> None:
        opened = self._out()["open"]
        self.assertEqual(opened["navClicks"], 1)
        self.assertTrue(opened["panelActive"])
        self.assertEqual(opened["stillSelected"], "chat", "the selection survives opening the workspace")

    def test_clearing_escape_and_arrow_keys(self) -> None:
        out = self._out()
        clear = out["clear"]
        self.assertTrue(clear["cleared"])
        self.assertIsNone(clear["selection"])
        self.assertEqual(clear["title"], "Nothing selected")
        self.assertEqual(clear["pressed"], "false")
        self.assertFalse(clear["selectedClass"])
        self.assertTrue(clear["openDisabled"])
        self.assertEqual(out["keyboard"]["afterRight"], "explore", "ArrowRight did not move to the next facility east")
        self.assertTrue(out["keyboard"]["focus"], "keyboard movement must move focus with the selection")
        self.assertEqual(out["escape"]["selected"], "")
        self.assertEqual(out["escape"]["title"], "Nothing selected")
        self.assertEqual(
            out["keyboardFromFocus"]["selected"], "vision",
            "an arrow press from a focused facility did not move the selection",
        )
        self.assertTrue(out["keyboardFromFocus"]["focus"])
        self.assertFalse(out["selectUnknown"]["result"])
        self.assertEqual(out["selectUnknown"]["selected"], "")

    def test_an_unknown_target_is_refused_with_feedback(self) -> None:
        unknown = self._out()["unknown"]
        self.assertFalse(unknown["result"])
        self.assertEqual(len(unknown["toasts"]), 1)
        self.assertIn("not available", unknown["toasts"][0])

    def test_a_pipeline_is_selectable_and_reports_its_real_direction(self) -> None:
        out = self._out()
        pipeline = out["pipeline"]
        self.assertEqual(pipeline["selected"], "ask")
        self.assertEqual(pipeline["facility"], "")
        self.assertEqual(pipeline["title"], "ask pipeline")
        self.assertEqual(pipeline["kind"], "Selected pipeline")
        self.assertIn(pipeline["state"], {"IDLE", "ACTIVE", "STATIC"})
        self.assertIn("Chat", pipeline["component"])
        self.assertIn("Command Center", pipeline["component"])
        self.assertIn("/ask", pipeline["endpoints"])
        self.assertTrue(pipeline["selectedClass"])
        self.assertEqual(pipeline["openText"], "Open source workspace")
        self.assertTrue(pipeline["askDisabled"], "a pipeline has no facility for Nova to describe")
        self.assertEqual(pipeline["navClicks"], 0)
        self.assertEqual(pipeline["details"]["key"], "ask")
        self.assertTrue(pipeline["details"]["endpoints"])
        self.assertEqual(out["pipelineOpen"]["navClicks"], 1, "Open source must navigate to the source")
        self.assertTrue(out["pipelineOpen"]["sourcePanel"])

    def test_a_narrow_map_advertises_panning_and_reveals_selection(self) -> None:
        reach = self._out()["reach"]
        self.assertEqual(reach["start"], "start")
        self.assertFalse(reach["hintHidden"], "the pan hint must be visible while the map overflows")
        self.assertEqual(reach["afterSelect"]["selected"], "settings")
        self.assertEqual(
            reach["afterSelect"]["scrollLeft"], 444,
            "selecting an off-screen facility did not pan it into view",
        )
        self.assertEqual(reach["atEnd"], "end")
        self.assertEqual(reach["fits"], {"state": "none", "hintHidden": True})
        self.assertFalse(
            reach["alreadyVisible"],
            "an already visible facility must not move the map",
        )

    def test_the_companion_door_is_honest_when_absent(self) -> None:
        out = self._out()
        self.assertFalse(out["askCompanion"]["result"])
        self.assertIn("companion", out["askCompanion"]["toasts"][0])

    def test_every_badge_comes_from_a_reported_field(self) -> None:
        badges = self._out()["badges"]
        self.assertEqual(badges["core"]["text"], f"runtime online {MID} 2 modules")
        self.assertEqual(badges["core"]["tone"], "ok")
        self.assertEqual(badges["core"]["state"], "ONLINE")
        self.assertEqual(badges["coreStopped"]["text"], "runtime stopped")
        self.assertEqual(badges["coreStopped"]["state"], "OFFLINE")
        self.assertEqual(badges["coreMissing"]["text"], "runtime state unavailable")
        self.assertEqual(badges["coreMissing"]["state"], "UNKNOWN")
        self.assertEqual(badges["chatScratch"]["text"], f"scratch brain {MID} no model")
        self.assertEqual(badges["chatScratch"]["state"], "ONLINE")
        self.assertEqual(badges["chatLlm"]["text"], "llm brain")
        self.assertEqual(badges["jarvisNone"]["text"], "no device paired")
        self.assertEqual(badges["jarvisNone"]["state"], "IDLE")
        self.assertEqual(badges["jarvisTwo"]["text"], f"paired {MID} 2 devices")
        self.assertEqual(badges["jarvisTwo"]["state"], "ONLINE")
        self.assertEqual(badges["visionOcr"]["text"], "OCR only")
        self.assertEqual(badges["visionOcr"]["state"], "DEGRADED")
        self.assertEqual(badges["visionNone"]["text"], "vision unavailable")
        self.assertEqual(badges["visionNone"]["state"], "OFFLINE")
        self.assertEqual(badges["forgeSession"]["text"], "mission running")
        self.assertEqual(badges["forgeSession"]["state"], "BUSY")
        self.assertEqual(badges["forgeCapture"]["text"], f"ready {MID} capture")
        self.assertEqual(badges["forgeCapture"]["state"], "ONLINE")
        self.assertEqual(badges["forgeNoCapture"]["state"], "DEGRADED")
        self.assertEqual(badges["forgeDown"]["text"], "status unavailable")
        self.assertEqual(badges["forgeDown"]["tone"], "error")
        self.assertEqual(badges["forgeDown"]["state"], "ERROR")
        self.assertEqual(badges["buildScaffold"]["text"], "scaffold only")
        self.assertEqual(badges["buildScaffold"]["state"], "IDLE")
        self.assertEqual(badges["buildModel"]["text"], f"coding model {MID} qwen2.5")
        self.assertEqual(badges["system"]["text"], f"2 modules {MID} 4 tasks")
        self.assertEqual(badges["systemMissing"]["text"], "state unavailable")
        self.assertEqual(badges["explore"]["text"], "research desk")
        self.assertEqual(badges["explore"]["state"], "UNKNOWN", "an unmetered workspace must not claim a state")
        self.assertFalse(badges["explore"]["live"])
        self.assertEqual(badges["errorLive"]["text"], "status unavailable")
        self.assertEqual(badges["errorLive"]["state"], "ERROR")
        self.assertEqual(badges["errorIdle"]["text"], "knowledge & training")
        self.assertEqual(badges["errorIdle"]["state"], "UNKNOWN")
        self.assertFalse(badges["errorIdle"]["live"])

    def test_render_status_reaches_each_scene_node_and_the_summary(self) -> None:
        out = self._out()
        rendered = out["rendered"]
        self.assertEqual(rendered["core"]["text"], f"runtime online {MID} 2 modules")
        self.assertEqual(rendered["core"]["tone"], "ok")
        self.assertEqual(rendered["core"]["state"], "ONLINE")
        self.assertEqual(rendered["core"]["groupState"], "ONLINE")
        self.assertEqual(rendered["system"]["text"], f"2 modules {MID} 4 tasks")
        self.assertEqual(rendered["system"]["live"], "true")
        self.assertEqual(rendered["explore"]["text"], "research desk")
        self.assertEqual(rendered["explore"]["state"], "UNKNOWN")
        self.assertEqual(rendered["explore"]["live"], "false")
        summary = out["summary"]
        self.assertEqual(summary["total"], 11)
        self.assertEqual(summary["counts"]["ONLINE"], 4)
        self.assertEqual(summary["attention"][0]["key"], "vision")
        self.assertEqual(summary["attention"][0]["state"], "DEGRADED")
        self.assertTrue(any("unknown" in chip for chip in out["liveStrip"]))
        self.assertTrue(any("pipelines live" in chip for chip in out["liveStrip"]))

    def test_refresh_reads_both_endpoints_with_the_page_token(self) -> None:
        refresh = self._out()["refresh"]
        self.assertEqual(refresh["calls"], ["/status", "/novaforge/status"])
        self.assertEqual(refresh["auth"], ["Bearer tok-extra2", "Bearer tok-extra2"])
        self.assertTrue(refresh["source"].startswith("live "), refresh["source"])
        self.assertIn(MID, refresh["source"])
        self.assertEqual(refresh["sourceClass"], "pill ok")
        self.assertEqual(refresh["coreState"], "ONLINE")
        self.assertEqual(refresh["novaforge"], f"ready {MID} capture")

    def test_a_failed_novaforge_read_does_not_hide_the_rest(self) -> None:
        failure = self._out()["forgeFailure"]
        self.assertEqual(failure["core"], f"runtime online {MID} 2 modules")
        self.assertEqual(failure["novaforge"], "status unavailable")
        self.assertEqual(failure["state"], "ERROR")
        self.assertEqual(failure["tone"], "error")
        self.assertEqual(failure["sourceClass"], "pill warn")

    def test_a_total_status_failure_is_stated_and_never_faked(self) -> None:
        failure = self._out()["statusFailure"]
        self.assertEqual(failure["core"], "status unavailable")
        self.assertEqual(failure["tone"], "error")
        self.assertEqual(failure["state"], "ERROR")
        self.assertEqual(failure["live"], "true")
        self.assertEqual(failure["learn"], "knowledge & training")
        self.assertEqual(failure["learnState"], "UNKNOWN")
        self.assertEqual(failure["learnLive"], "false")
        self.assertIn("status unavailable", failure["source"])
        self.assertIn("navigation still works", failure["source"])
        self.assertEqual(failure["sourceClass"], "pill error")
        self.assertIn("error7", failure["strip"], "the strip hid seven failed reads")
        self.assertIn("offline0", failure["strip"], "a failed read was reported as offline")
        self.assertIn("unknown4", failure["strip"])

    def test_activation_starts_exactly_one_poll(self) -> None:
        activation = self._out()["activation"]
        self.assertFalse(activation["before"]["active"])
        self.assertTrue(activation["after"]["active"])
        self.assertTrue(activation["after"]["polling"])
        self.assertEqual(
            activation["polls"]["created"] - activation["pollsBefore"]["created"],
            1,
            "activation must start exactly one status poll",
        )

    def test_pipelines_animate_only_from_real_activity(self) -> None:
        flows = self._out()["flows"]
        self.assertEqual(flows["idle"], [], "a flow moved with no real activity behind it")
        self.assertEqual(flows["chatRun"], ["ask"])
        self.assertEqual(flows["chatDone"], [], "a completed run is not still flowing")
        self.assertEqual(flows["research"], ["research"])
        self.assertEqual(flows["researchDone"], [], "a finished explore run is not still flowing")
        self.assertEqual(flows["command"], ["command"])
        self.assertEqual(flows["verify"], ["verify"])
        self.assertEqual(flows["reset"], [])
        detail = flows["detail"]
        self.assertEqual(detail["active"], ["ask"])
        self.assertTrue(any(pipe["label"].startswith("ask") and pipe["live"] == "true" for pipe in detail["pipes"]))
        self.assertTrue(any("research" in pipe["label"] and pipe["live"] == "false" for pipe in detail["pipes"]))
        self.assertEqual(
            sorted(detail["related"]),
            ["ask", "models", "research"],
            "the selected facility's own flows are marked",
        )
        self.assertIn("main", detail["activity"])

    def test_hidden_tabs_do_not_poll_and_becoming_visible_refreshes(self) -> None:
        out = self._out()
        self.assertEqual(out["hidden"]["calls"], 0, "a hidden tab kept fetching status")
        self.assertEqual(out["visible"]["calls"], 2, "becoming visible did not refresh")

    def test_leaving_stops_the_poll(self) -> None:
        deactivated = self._out()["deactivated"]
        self.assertTrue(deactivated["ok"])
        self.assertFalse(deactivated["debug"]["active"])
        self.assertFalse(deactivated["debug"]["polling"])
        self.assertEqual(deactivated["polls"]["cleared"], 1)

    def test_setup_is_idempotent_and_restores_the_saved_panel(self) -> None:
        out = self._out()
        self.assertEqual(
            out["listeners"]["before"],
            {"click": 1, "visibility": 1, "refresh": 1, "open": 1, "ask": 1, "clear": 1},
        )
        self.assertEqual(out["listeners"]["after"], out["listeners"]["before"])
        self.assertEqual(out["listeners"]["subscribersBefore"], 1)
        self.assertEqual(out["listeners"]["subscribersAfter"], 1, "a second setup stacked an activity subscription")
        self.assertTrue(out["restore"]["active"], "a restored Atrium panel did not activate")
        self.assertTrue(out["restore"]["built"])


class AtriumAssetTests(unittest.TestCase):
    """The page and the module's own tables must agree."""

    def setUp(self) -> None:
        self.index = (STATIC / "index.html").read_text(encoding="utf-8")
        self.module = MODULE.read_text(encoding="utf-8")

    def _rows(self) -> list[tuple[str, str, str, str, bool]]:
        pattern = re.compile(
            r'\{\s*key: "([a-z]+)", label: "([^"]+)", art: "([a-z]+)", target: "([A-Za-z]+)", '
            r".*?live: (true|false)\s*\}",
            re.DOTALL,
        )
        return [
            (key, label, art, target, live == "true")
            for key, label, art, target, live in pattern.findall(self.module)
        ]

    def _pipelines(self) -> list[tuple[str, str, str, str, str]]:
        pattern = re.compile(
            r'\{\s*key: "([a-z]+)", label: "([a-z]+)", from: "([a-z]+)", to: "([a-z]+)", bend: (-?\d+),',
            re.DOTALL,
        )
        return pattern.findall(self.module)

    def test_index_ships_the_atrium_scene_detail_and_live_strip(self) -> None:
        for marker in (
            'id="atriumPanel"',
            'data-panel="atriumPanel"',
            'id="isoScene"',
            'id="isoLiveStrip"',
            'id="isoStatusSource"',
            'id="isoRefreshButton"',
            'id="isoDetail"',
            'id="isoDetailKind"',
            'id="isoDetailTitle"',
            'id="isoDetailState"',
            'id="isoDetailPurpose"',
            'id="isoDetailComponent"',
            'id="isoDetailActivity"',
            'id="isoDetailRecent"',
            'id="isoDetailEndpoints"',
            'id="isoDetailDepends"',
            'id="isoDetailPipelines"',
            'id="isoDetailOpen"',
            'id="isoDetailAsk"',
            'id="isoDetailClose"',
            "/static/js/isometric.js?v=__NC_ASSET_VERSION__",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.index)
        self.assertNotIn("Hairline", self.index, "the scene draws its own structures now")

    def test_every_object_target_is_a_real_workspace(self) -> None:
        rows = self._rows()
        self.assertEqual(len(rows), 11, f"the object table changed shape: {rows}")
        targets = [target for _, _, _, target, _ in rows]
        self.assertEqual(len(set(targets)), 11, "two objects open the same workspace")
        arts = [art for _, _, art, _, _ in rows]
        self.assertEqual(len(set(arts)), 11, "two facilities share one drawing")
        for key, label, _art, target, _live in rows:
            with self.subTest(object=key):
                self.assertIn(f'id="{target}"', self.index, f"{key} opens a panel the page does not define")
                self.assertIn(f'data-panel="{target}"', self.index, f"{key} opens a panel with no nav item")
                self.assertTrue(label, f"{key} has no accessible label")

    def test_the_nine_pipelines_join_real_workspaces(self) -> None:
        rows = self._pipelines()
        self.assertEqual(len(rows), 9, f"the pipeline table changed shape: {rows}")
        keys = {row[0] for row in self._rows()}
        pairs = set()
        for key, _label, source, target, _bend in rows:
            with self.subTest(pipeline=key):
                self.assertIn(source, keys, f"{key} starts at a facility the map does not have")
                self.assertIn(target, keys, f"{key} ends at a facility the map does not have")
                self.assertNotEqual(source, target, f"{key} is drawn from a facility to itself")
                pairs.add((source, target))
        self.assertEqual(len(pairs), 9, "two pipelines are drawn in the same direction between the same workspaces")

    def test_the_module_keeps_its_independent_badge_and_flow_tables(self) -> None:
        self.assertIn('const ISO_FACILITY_STATES = ["ONLINE", "IDLE", "BUSY", "DEGRADED", "OFFLINE", "ERROR", "UNKNOWN"]', self.module)
        self.assertIn("function isoFacilityState(", self.module)
        self.assertIn("function isoBadge(", self.module)
        self.assertIn("function isoFlowActive(", self.module)
        self.assertIn("function isoSummary(", self.module)
        self.assertNotIn("NovaMarket", self.module)

    def test_the_application_initializes_the_atrium_before_restoring_the_panel(self) -> None:
        app = (STATIC / "app.js").read_text(encoding="utf-8")
        self.assertIn("setupAtrium();", app)
        self.assertLess(app.index("setupAtrium();"), app.index("restoreActivePanel();"))

    def test_the_map_advertises_horizontal_reachability(self) -> None:
        for marker in (
            'id="isoMap"',
            'id="isoScroll"',
            'id="isoPanHint"',
            'class="iso-fade iso-fade--left"',
            'class="iso-fade iso-fade--right"',
            'data-overflow="none"',
            "all 11 facilities",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.index)
        self.assertLess(
            self.index.index('id="isoPanHint"'),
            self.index.index('class="iso-viewport"'),
            "the pan hint must precede the map or it falls below a phone's first screen",
        )
        css = (STATIC / "styles.css").read_text(encoding="utf-8")
        self.assertIn('.iso-map[data-overflow="start"] .iso-fade--right', css)
        self.assertIn(".iso-pan-hint", css)

    def test_reduced_motion_stops_the_ambient_scene_animation(self) -> None:
        """prefers-reduced-motion must name the classes the scene really uses.

        The earlier block listed .iso-beacon/.iso-ember/.iso-ring, none of which
        any element carries, so the selected ring and the core/beacon/forge/LED
        loops kept animating for a reader who asked for less motion.
        """
        css = re.sub(r"/\*.*?\*/", "", (STATIC / "styles.css").read_text(encoding="utf-8"), flags=re.S)
        start = css.rfind("@media (prefers-reduced-motion: reduce)", 0, css.index(".iso-rack-led"))
        block = css[start:css.index("}", css.index("animation: none", start)) + 1]
        for cls in (
            ".iso-flow.is-active .iso-flow-path",
            ".iso-object.is-selected .iso-select-ring",
            ".iso-core-ring",
            ".iso-core-beacon",
            ".iso-antenna-tip",
            ".iso-forge-glow",
            ".iso-rack-led",
        ):
            with self.subTest(selector=cls):
                self.assertIn(cls, block)
        for ghost in (".iso-beacon", ".iso-ember", ".iso-ring"):
            with self.subTest(dead_selector=ghost):
                self.assertNotIn(ghost, block)

    def test_the_map_is_keyboard_reachable_and_opens_from_the_detail_panel(self) -> None:
        self.assertIn('role="group"', self.index)
        self.assertIn("Interactive NovaControl infrastructure map", self.index)
        self.assertIn('aria-live="polite"', self.index)
        self.assertIn('group.setAttribute("role", "button")', self.module)
        self.assertIn('group.setAttribute("tabindex", "0")', self.module)
        self.assertIn('group.setAttribute("aria-pressed", "false")', self.module)
        self.assertIn("isoOnSceneKeydown", self.module)
        self.assertIn('event.key === "Escape"', self.module)
        self.assertIn('ArrowLeft', self.module)
        self.assertIn('open.addEventListener("click", isoOpenSelection);', self.module)
        self.assertIn("isoSelectPipeline", self.module)


if __name__ == "__main__":
    unittest.main()
