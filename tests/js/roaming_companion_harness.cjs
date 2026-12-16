/*
 * Deterministic regression harness for the NovaControl roaming companion.
 *
 * It evaluates the shipped `companion-avatar.js` in a Node VM against a small
 * DOM shim, then drives the real pointer handlers, lifecycle API and placement
 * engine. No network, timers or browser are involved: every fixture is local
 * and labelled. Run it directly or through tests/test_extra1_roaming.py.
 *
 *   node tests/js/roaming_companion_harness.cjs
 */

"use strict";

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const ROOT = path.resolve(__dirname, "../..");
const SOURCE = fs.readFileSync(
  path.join(ROOT, "src/novacontrol/web/static/js/companion-avatar.js"),
  "utf8",
);

function rect(x, y, w, h) {
  return { x, y, left: x, top: y, width: w, height: h, right: x + w, bottom: y + h };
}

function overlap(a, b) {
  const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return w > 0 && h > 0 ? w * h : 0;
}

class El {
  constructor(world, id, tagName) {
    this.world = world;
    this.id = id || "";
    this.tagName = tagName || "DIV";
    this.className = "";
    this.dataset = {};
    this.style = {};
    this.attrs = {};
    this.textContent = "";
    this.value = "";
    this.files = [];
    this.hidden = false;
    this.disabled = false;
    this.focused = false;
    this.children = [];
    this.childNodes = [];
    this.parent = null;
    this.handlers = {};
    this._rect = rect(0, 0, 0, 0);
    this._inFloat = false;
    this._computed = { visibility: "visible", display: "block", opacity: "1" };
    this.classList = {
      _set: new Set(),
      add: (...names) => names.forEach((n) => this.classList._set.add(n)),
      remove: (...names) => names.forEach((n) => this.classList._set.delete(n)),
      contains: (n) => this.classList._set.has(n),
      toggle: (n, force) => {
        const on = force === undefined ? !this.classList._set.has(n) : Boolean(force);
        if (on) this.classList._set.add(n);
        else this.classList._set.delete(n);
        return on;
      },
    };
  }

  get firstChild() {
    return this.children[0] || null;
  }

  get offsetWidth() {
    return this._rect.width;
  }

  get offsetHeight() {
    return this._rect.height;
  }

  appendChild(child) {
    child.parent = this;
    this.children.push(child);
    this.childNodes.push(child);
    return child;
  }

  removeChild(child) {
    const index = this.children.indexOf(child);
    if (index >= 0) this.children.splice(index, 1);
    const nodeIndex = this.childNodes.indexOf(child);
    if (nodeIndex >= 0) this.childNodes.splice(nodeIndex, 1);
    child.parent = null;
    return child;
  }

  addEventListener(type, fn) {
    (this.handlers[type] = this.handlers[type] || []).push(fn);
  }

  removeEventListener(type, fn) {
    const list = this.handlers[type] || [];
    const index = list.indexOf(fn);
    if (index >= 0) list.splice(index, 1);
  }

  dispatch(type, event) {
    const payload = Object.assign({ type, target: this }, event || {});
    (this.handlers[type] || []).slice().forEach((fn) => fn(payload));
    return payload;
  }

  click() {
    return this.dispatch("click", { button: 0, clientX: 0, clientY: 0 });
  }

  setPointerCapture() {}
  releasePointerCapture() {}
  focus() {
    this.focused = true;
    this.world.focused = this.id;
  }

  setAttribute(name, value) {
    this.attrs[name] = String(value);
  }

  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : undefined;
  }

  getBoundingClientRect() {
    return this._rect;
  }

  contains(other) {
    let node = other;
    while (node) {
      if (node === this) return true;
      node = node.parent;
    }
    return false;
  }

  closest(selector) {
    if (String(selector).includes("#novaFloat")) return this._inFloat ? this.world.float : null;
    if (String(selector).includes("#novaAvatarFloatMount")) {
      return this === this.world.mount || this.world.mount.contains(this) ? this.world.mount : null;
    }
    return null;
  }

  matches() {
    return false;
  }

  querySelector() {
    return null;
  }

  querySelectorAll() {
    return [];
  }
}

function createWorld(options) {
  const settings = options || {};
  const store = settings.store || {};
  const width0 = settings.width || 1440;
  const height0 = settings.height || 900;
  const timers = { timeouts: new Map(), intervals: new Map(), next: 1 };
  const observers = [];
  const windowListeners = {};
  const documentListeners = {};
  const world = {
    width: width0,
    height: height0,
    store,
    timers,
    observers,
    windowListeners,
    documentListeners,
    nodes: [],
    panelOpen: false,
    focused: "",
    avatarSize() {
      if (world.width < 720) return 78;
      if (world.width < 1180) return 100;
      return 120;
    },
    activeIntervals() {
      return world.timers.intervals.size;
    },
    activeObservers() {
      return world.observers.filter((observer) => !observer.disconnected);
    },
    resize(width, height) {
      world.width = width;
      world.height = height;
      window.innerWidth = width;
      window.innerHeight = height;
      (windowListeners.resize || []).slice().forEach((fn) => fn({ type: "resize" }));
    },
  };

  const media = {
    matches: Boolean(settings.reduced),
    media: "(prefers-reduced-motion: reduce)",
    listeners: [],
    addEventListener(type, fn) {
      if (type === "change") media.listeners.push(fn);
    },
    removeEventListener(type, fn) {
      const index = media.listeners.indexOf(fn);
      if (index >= 0) media.listeners.splice(index, 1);
    },
    addListener(fn) {
      media.listeners.push(fn);
    },
    removeListener(fn) {
      const index = media.listeners.indexOf(fn);
      if (index >= 0) media.listeners.splice(index, 1);
    },
    set(matches) {
      media.matches = Boolean(matches);
      media.listeners.slice().forEach((fn) => fn({ matches: media.matches }));
    },
  };
  world.media = media;

  const ids = new Map();
  const byId = (id) => {
    if (!ids.has(id)) ids.set(id, new El(world, id));
    return ids.get(id);
  };
  // The served page contains these; the shim must too, because syncControls
  // only writes controls it can find by id.
  [
    "novaFloatState", "novaFloatClose", "novaFloatStatus", "novaFloatTalk", "novaFloatPanel",
    "novaFloatToggle", "novaExploreWhere", "novaExploreToggle", "novaExplorePause",
    "novaExploreFrequency", "novaResetPosition", "novaAvatarFile", "novaAvatarClear",
    "novaExploreNote", "novaAvatarFileInput", "companionStage", "companionChatInput",
    "roamVisibilityToggle", "roamAutoPositionToggle", "roamAutoExploreToggle", "roamResetPosition",
  ].forEach(byId);
  world.byId = byId;

  const float = byId("novaFloat");
  const mount = byId("novaAvatarFloatMount");
  const avatar = byId("novaFloatAvatar");
  const bubble = byId("novaBubble");
  world.float = float;
  world.mount = mount;
  world.bubble = bubble;
  [float, mount, avatar].forEach((el) => {
    el._inFloat = true;
  });
  float.appendChild(avatar);
  avatar.appendChild(mount);

  // The float is sized by the same bands as the shipped CSS.
  Object.defineProperty(float, "offsetWidth", { get: () => world.avatarSize() });
  Object.defineProperty(float, "offsetHeight", { get: () => world.avatarSize() });
  Object.defineProperty(mount, "offsetWidth", { get: () => world.avatarSize() });
  Object.defineProperty(mount, "offsetHeight", { get: () => world.avatarSize() });
  float.getBoundingClientRect = () => {
    const size = world.avatarSize();
    const x = Number.isFinite(parseFloat(float.style.left)) ? parseFloat(float.style.left) : world.width - size - 18;
    const y = Number.isFinite(parseFloat(float.style.top)) ? parseFloat(float.style.top) : world.height - size - 18;
    float._rect = rect(Math.round(x), Math.round(y), size, size);
    return float._rect;
  };
  mount.getBoundingClientRect = () => float.getBoundingClientRect();
  avatar.getBoundingClientRect = () => float.getBoundingClientRect();
  bubble._rect = rect(0, 0, 196, 56);
  bubble.hidden = true;

  const body = new El(world, "body", "BODY");
  const documentElement = new El(world, "html", "HTML");
  body.querySelectorAll = (selector) => {
    if (String(selector) === "*") return world.nodes.slice();
    return [];
  };

  const document = {
    readyState: "loading",
    hidden: false,
    body,
    documentElement,
    getElementById: (id) => (ids.has(id) ? ids.get(id) : null),
    querySelector: (selector) => {
      const text = String(selector);
      if (text === "aside.sidebar") return world.sidebar || null;
      if (text.includes("#commandPalette") || text.includes("dialog[open]")) return null;
      return null;
    },
    querySelectorAll: () => [],
    createRange: () => {
      let node = null;
      return {
        selectNodeContents(el) {
          node = el;
        },
        getBoundingClientRect() {
          return (node && (node._textRect || node._rect)) || rect(0, 0, 0, 0);
        },
      };
    },
    elementFromPoint: () => null,
    addEventListener(type, fn) {
      (documentListeners[type] = documentListeners[type] || []).push(fn);
    },
    removeEventListener(type, fn) {
      const list = documentListeners[type] || [];
      const index = list.indexOf(fn);
      if (index >= 0) list.splice(index, 1);
    },
  };

  function resetTimer(id, repeat) {
    if (repeat) timers.intervals.delete(id);
    else timers.timeouts.delete(id);
  }
  const setTimeoutStub = (fn) => {
    const id = timers.next++;
    timers.timeouts.set(id, fn);
    return id;
  };
  const setIntervalStub = (fn) => {
    const id = timers.next++;
    timers.intervals.set(id, fn);
    return id;
  };

  const window = {
    innerWidth: width0,
    innerHeight: height0,
    matchMedia: (query) =>
      String(query).includes("prefers-reduced-motion") ? media : { matches: false, media: query, addEventListener() {}, removeEventListener() {} },
    addEventListener(type, fn) {
      (windowListeners[type] = windowListeners[type] || []).push(fn);
    },
    removeEventListener(type, fn) {
      const list = windowListeners[type] || [];
      const index = list.indexOf(fn);
      if (index >= 0) list.splice(index, 1);
    },
    setTimeout: setTimeoutStub,
    clearTimeout: (id) => resetTimer(id, false),
    setInterval: setIntervalStub,
    clearInterval: (id) => resetTimer(id, true),
    requestAnimationFrame: () => timers.next++,
    cancelAnimationFrame: () => {},
    NovaCompanion: {
      openPanel() {
        world.panelOpen = true;
      },
    },
  };

  class FakeObserver {
    constructor(callback) {
      this.callback = callback;
      this.disconnected = false;
      this.observed = [];
      observers.push(this);
    }
    observe(el) {
      this.observed.push(el);
    }
    disconnect() {
      this.disconnected = true;
    }
  }

  const sandbox = {
    window,
    document,
    localStorage: {
      getItem: (key) => (Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null),
      setItem: (key, value) => {
        store[key] = String(value);
      },
      removeItem: (key) => {
        delete store[key];
      },
    },
    sessionStorage: {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
    },
    fetch: () => Promise.reject(new Error("harness: no network")),
    getComputedStyle: (el) => el._computed || { visibility: "visible", display: "block", opacity: "1" },
    requestAnimationFrame: window.requestAnimationFrame,
    cancelAnimationFrame: window.cancelAnimationFrame,
    setTimeout: setTimeoutStub,
    clearTimeout: window.clearTimeout,
    setInterval: setIntervalStub,
    clearInterval: window.clearInterval,
    ResizeObserver: FakeObserver,
    MutationObserver: FakeObserver,
    console,
  };
  sandbox.globalThis = sandbox;
  sandbox.self = sandbox;

  world.sandbox = sandbox;
  world.window = window;
  world.document = document;
  world.media = media;
  world.addObstacle = (box, label) => {
    const el = new El(world, "", "DIV");
    el.className = label || "fixture";
    el._rect = rect(box.left, box.top, box.width, box.height);
    el._textRect = el._rect;
    el.childNodes = [{ nodeType: 3, textContent: label || "fixture text" }];
    world.nodes.push(el);
    return el;
  };
  return world;
}

function loadApi(world) {
  vm.runInNewContext(SOURCE, world.sandbox, { filename: "companion-avatar.js" });
  const api = world.sandbox.window.NovaAvatarLab;
  if (!api) throw new Error("companion-avatar.js did not publish window.NovaAvatarLab");
  world.api = api;
  return api;
}

const sleep = () => new Promise((resolve) => setImmediate(resolve));

function center(world) {
  const r = world.float.getBoundingClientRect();
  return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
}

function pointer(world, type, x, y, id) {
  const event = {
    type,
    pointerId: id || 1,
    clientX: x,
    clientY: y,
    button: 0,
    buttons: type === "pointerup" ? 0 : 1,
    currentTarget: world.mount,
    preventDefault() {
      this.defaultPrevented = true;
    },
  };
  world.mount.dispatch(type, event);
  return event;
}

function tap(world) {
  const point = center(world);
  pointer(world, "pointerdown", point.x, point.y);
  pointer(world, "pointerup", point.x, point.y);
  world.mount.dispatch("click", { button: 0, clientX: point.x, clientY: point.y });
}

function drag(world, tx, ty, steps) {
  const point = center(world);
  pointer(world, "pointerdown", point.x, point.y);
  const count = steps || 6;
  for (let i = 1; i <= count; i += 1) {
    pointer(world, "pointermove", point.x + ((tx - point.x) * i) / count, point.y + ((ty - point.y) * i) / count);
  }
  pointer(world, "pointerup", tx, ty);
}

function pressAndCancel(world, tx, ty) {
  const point = center(world);
  pointer(world, "pointerdown", point.x, point.y);
  pointer(world, "pointermove", tx, ty);
  pointer(world, "pointercancel", tx, ty);
}

function safe(world) {
  const margin = 12;
  const top = 72 + margin;
  return { left: margin, top, right: world.width - margin, bottom: world.height - margin };
}

function unitOf(world) {
  const bubble = world.bubble;
  const text = bubble && !bubble.hidden ? String(bubble.textContent || "").trim() : "";
  return {
    avatarW: world.avatarSize(),
    avatarH: world.avatarSize(),
    bubbleW: text ? Math.min(196, world.width - 28) : 0,
    bubbleH: text ? 56 : 0,
    gap: text ? 6 : 0,
  };
}

function boxesAt(world, x, y) {
  const unit = unitOf(world);
  const region = safe(world);
  const avatar = rect(x, y, unit.avatarW, unit.avatarH);
  let bubble = null;
  if (unit.bubbleW) {
    const bx = Math.min(Math.max(x + unit.avatarW / 2 - unit.bubbleW / 2, region.left), region.right - unit.bubbleW);
    let by = y - unit.bubbleH - unit.gap;
    if (by < region.top) by = y + unit.avatarH + unit.gap;
    bubble = rect(bx, by, unit.bubbleW, unit.bubbleH);
  }
  return { avatar, bubble, unit, region };
}

function totalOverlap(world, x, y, boxes) {
  const unitBoxes = boxesAt(world, x, y);
  return world.nodes.reduce(
    (sum, el) => sum + overlap(unitBoxes.avatar, el._rect) + (unitBoxes.bubble ? overlap(unitBoxes.bubble, el._rect) : 0),
    0,
  );
}

const scenarios = {};

async function gestureScenario() {
  const checks = [];
  const check = (name, pass, detail) => checks.push({ name, pass: Boolean(pass), detail });
  const world = createWorld({ width: 1440, height: 900 });
  const api = loadApi(world);
  await api.mount();
  api.setAutoExplore(false);
  api.setAutoPosition(false);
  api.placeCompanion({ anchor: { x: 1000, y: 500 } });

  const start = world.float.getBoundingClientRect();
  check("mount places a visible 120 px companion", start.width === 120 && world.float.dataset.visible === "true", { rect: start });

  world.panelOpen = false;
  tap(world);
  check("tap opens the conversation", world.panelOpen === true, { panelOpen: world.panelOpen });

  // The original failing sequence: a drag whose release produces no click,
  // followed by the next genuine tap. The tap must still open the conversation.
  world.panelOpen = false;
  const beforeDrag = world.float.getBoundingClientRect();
  drag(world, 900, 620);
  const afterDrag = world.float.getBoundingClientRect();
  check(
    "drag moves the companion and clears its dragging state",
    Math.abs(afterDrag.left - beforeDrag.left) + Math.abs(afterDrag.top - beforeDrag.top) > 40 &&
      world.float.dataset.dragging === undefined,
    { before: beforeDrag, after: afterDrag, dragging: world.float.dataset.dragging },
  );
  check("drag alone does not open the conversation", world.panelOpen === false, { panelOpen: world.panelOpen });

  tap(world);
  check("the first tap after a click-less drag opens the conversation", world.panelOpen === true, {
    panelOpen: world.panelOpen,
  });

  // A click that does follow the drag (mouse drag) is still suppressed.
  world.panelOpen = false;
  drag(world, 800, 560);
  world.mount.dispatch("click", { button: 0, clientX: 860, clientY: 620 });
  check("a click that follows the drag is suppressed", world.panelOpen === false, { panelOpen: world.panelOpen });
  tap(world);
  check("the tap after a suppressed click opens the conversation", world.panelOpen === true, {
    panelOpen: world.panelOpen,
  });

  // An interrupted gesture leaves no stuck drag and no suppression.
  world.panelOpen = false;
  pressAndCancel(world, 700, 500);
  check("pointercancel clears the dragging state", world.float.dataset.dragging === undefined, {
    dragging: world.float.dataset.dragging,
  });
  tap(world);
  check("a tap after pointercancel opens the conversation", world.panelOpen === true, { panelOpen: world.panelOpen });

  // Boundary clamping.
  drag(world, 4000, 3000);
  const clamped = world.float.getBoundingClientRect();
  const region = safe(world);
  check(
    "drag clamps inside the usable region",
    clamped.right <= region.right + 1 && clamped.bottom <= region.bottom + 1,
    { rect: clamped, region },
  );

  // Narrow viewport: same gestures, 78 px band, region keeps the pet inside.
  world.resize(390, 780);
  api.placeCompanion();
  const narrow = world.float.getBoundingClientRect();
  check("390 px resize clamps the companion to the viewport", narrow.width === 78 && narrow.right <= world.width - 11, {
    rect: narrow,
    width: world.width,
  });
  world.panelOpen = false;
  drag(world, 300, 620);
  const narrowDrag = world.float.getBoundingClientRect();
  check("390 px drag moves and stays inside the viewport", narrowDrag.right <= world.width - 11 && narrowDrag.bottom <= 779, {
    rect: narrowDrag,
  });
  tap(world);
  check("390 px tap after a drag opens the conversation", world.panelOpen === true, { panelOpen: world.panelOpen });

  // Responsive round trip back to a laptop width.
  world.resize(1100, 760);
  api.placeCompanion({ anchor: { x: 700, y: 500 } });
  const laptop = world.float.getBoundingClientRect();
  check("1100 px resize restores the 100 px band", laptop.width === 100 && laptop.left >= 11, { rect: laptop });

  scenarios.gesture = { pass: checks.every((c) => c.pass), checks };
}

async function reducedMotionScenario() {
  const checks = [];
  const check = (name, pass, detail) => checks.push({ name, pass: Boolean(pass), detail });

  // Booting with the preference already reduced must not rewrite the stored
  // auto-explore choice, so normal motion can restart exploration later.
  const world = createWorld({ width: 1440, height: 900, reduced: true });
  const api = loadApi(world);
  await api.mount();
  check("reduced-motion boot keeps autoExplore enabled", api.prefs().autoExplore === true, api.prefs());
  check("reduced-motion boot starts no exploration timer", world.activeIntervals() === 0, {
    intervals: world.activeIntervals(),
  });
  check("reduced-motion boot shows the settled-pose note", world.byId("novaExploreNote").hidden === false, {
    text: world.byId("novaExploreNote").textContent,
  });

  world.media.set(false);
  check("returning to normal motion restarts exactly one exploration timer", world.activeIntervals() === 1, {
    intervals: world.activeIntervals(),
  });
  check("returning to normal motion clears the note", world.byId("novaExploreNote").hidden === true, {
    text: world.byId("novaExploreNote").textContent,
  });

  world.media.set(true);
  check("entering reduced motion stops the exploration timer", world.activeIntervals() === 0, {
    intervals: world.activeIntervals(),
  });
  world.media.set(false);
  check("a second normal-motion transition does not stack timers", world.activeIntervals() === 1, {
    intervals: world.activeIntervals(),
  });

  // The same live transition from a normal-motion boot.
  const world2 = createWorld({ width: 1440, height: 900, reduced: false });
  const api2 = loadApi(world2);
  await api2.mount();
  api2.setAutoExplore(true);
  const normalTimers = world2.activeIntervals();
  world2.media.set(true);
  const reducedTimers = world2.activeIntervals();
  world2.media.set(false);
  check(
    "live reduced/normal round trip stops and resumes one timer",
    normalTimers === 1 && reducedTimers === 0 && world2.activeIntervals() === 1,
    { normalTimers, reducedTimers, restored: world2.activeIntervals() },
  );

  scenarios.reducedMotion = { pass: checks.every((c) => c.pass), checks };
}

async function lifecycleScenario() {
  const checks = [];
  const check = (name, pass, detail) => checks.push({ name, pass: Boolean(pass), detail });
  const store = {};
  const world = createWorld({ width: 1440, height: 900, store });
  const api = loadApi(world);
  await api.mount();
  api.setAutoExplore(false);
  api.setAutoPosition(false);
  // The pointer target is offset by the grab point (60 px), so 700/460 lands
  // the companion's top-left corner at 640/400.
  drag(world, 700, 460);
  const placed = api.prefs();
  check(
    "a drag stores the manual position and pin",
    placed.pos && Math.abs(placed.pos.x - 640) <= 2 && Math.abs(placed.pos.y - 400) <= 2 && placed.manual === true,
    placed,
  );

  const before = {
    resize: (world.windowListeners.resize || []).length,
    pagehide: (world.windowListeners.pagehide || []).length,
    visibility: (world.documentListeners.visibilitychange || []).length,
    observers: world.activeObservers().length,
  };
  api.unmount();
  check("unmount disconnects every observer", world.activeObservers().length === 0, before);
  check("unmount clears the exploration timer", world.activeIntervals() === 0, {
    intervals: world.activeIntervals(),
  });

  await api.mount();
  const after = {
    resize: (world.windowListeners.resize || []).length,
    pagehide: (world.windowListeners.pagehide || []).length,
    visibility: (world.documentListeners.visibilitychange || []).length,
    observers: world.activeObservers().length,
  };
  check("remount does not duplicate window or document listeners", JSON.stringify(before) === JSON.stringify(after), {
    before,
    after,
  });
  check(
    "remount restores the stored manual position",
    Math.abs(api.prefs().pos.x - 640) <= 2 && Math.abs(api.prefs().pos.y - 400) <= 2,
    api.prefs(),
  );

  api.setVisible(false);
  check(
    "hide persists the hidden preference",
    JSON.parse(store["novacontrol.companion.avatarPrefs"]).visible === false,
    JSON.parse(store["novacontrol.companion.avatarPrefs"]),
  );
  check("hide collapses the float control", world.float.dataset.visible === "false", world.float.dataset);
  api.unmount();
  await api.mount();
  check("a remount after hide stays hidden", api.prefs().visible === false && world.float.dataset.visible === "false", {
    prefs: api.prefs(),
  });

  api.setVisible(true);
  await sleep();
  await sleep();
  check("show after a hidden remount restores the companion", api.prefs().visible === true && world.float.dataset.visible === "true", {
    prefs: api.prefs(),
  });

  for (let i = 0; i < 5; i += 1) {
    api.setVisible(false);
    api.setVisible(true);
    await sleep();
  }
  const repeated = {
    resize: (world.windowListeners.resize || []).length,
    pagehide: (world.windowListeners.pagehide || []).length,
    visibility: (world.documentListeners.visibilitychange || []).length,
    observers: world.activeObservers().length,
  };
  check(
    "repeated hide/show does not leak listeners, observers or timers",
    JSON.stringify(repeated) === JSON.stringify(after) && world.activeIntervals() === 0,
    { after, repeated, intervals: world.activeIntervals() },
  );

  // Auto positioning is re-enabled by Reset; the stored manual pin is cleared.
  api.setAutoPosition(false);
  api.resetPosition();
  const reset = api.prefs();
  check(
    "reset position clears the pin and re-enables auto placement",
    reset.manual === false && reset.autoPosition === true && reset.pos !== null,
    reset,
  );

  // A fresh world sharing the same storage behaves like a reload.
  api.setVisible(false);
  const reloaded = createWorld({ width: 1440, height: 900, store });
  const api2 = loadApi(reloaded);
  await api2.mount();
  check("a reload keeps the companion hidden", api2.prefs().visible === false && reloaded.float.dataset.visible === "false", {
    prefs: api2.prefs(),
  });
  api2.setVisible(true);
  await sleep();
  check("a reload restores the stored position when shown", api2.prefs().pos !== null, api2.prefs());

  scenarios.lifecycle = { pass: checks.every((c) => c.pass), checks };
}

async function collisionScenario() {
  const checks = [];
  const check = (name, pass, detail) => checks.push({ name, pass: Boolean(pass), detail });

  // Labelled deterministic layout: a chart plot, legend, axis labels, a data
  // table and an interactive control. This is fixture coverage, not live data.
  const world = createWorld({ width: 1440, height: 900 });
  const obstacles = [
    { left: 980, top: 540, width: 448, height: 300, label: "fixture chart plot" },
    { left: 1000, top: 500, width: 180, height: 28, label: "fixture legend" },
    { left: 980, top: 850, width: 448, height: 24, label: "fixture axis labels" },
    { left: 700, top: 620, width: 260, height: 180, label: "fixture data table" },
    { left: 660, top: 560, width: 30, height: 24, label: "fixture chart control" },
  ];
  obstacles.forEach((box) => world.addObstacle(box, box.label));
  const api = loadApi(world);
  await api.mount();
  api.setAutoExplore(false);
  api.say("Collision fixture message");

  const result = api.placeCompanion({ anchor: { x: 1308, y: 768 } });
  const boxes = boxesAt(world, result.x, result.y);
  const obstacleOverlap = obstacles.reduce(
    (sum, box) => sum + overlap(boxes.avatar, box) + (boxes.bubble ? overlap(boxes.bubble, box) : 0),
    0,
  );
  check("auto placement avoids every fixture surface", result.overlap === 0 && obstacleOverlap === 0, {
    result,
    obstacleOverlap,
  });
  check(
    "the speech bubble is inside the region and unobstructed",
    Boolean(boxes.bubble) && boxes.bubble.top >= boxes.region.top && boxes.bubble.bottom <= boxes.region.bottom &&
      obstacles.every((box) => overlap(boxes.bubble, box) === 0),
    { bubble: boxes.bubble, region: boxes.region },
  );
  check("auto placement reports a legal, unblocked position", result.mode === "auto" && world.float.dataset.blocked === "false", {
    result,
    blocked: world.float.dataset.blocked,
  });

  const again = api.placeCompanion({ anchor: { x: 1308, y: 768 } });
  check("auto placement is deterministic and does not oscillate", again.x === result.x && again.y === result.y, {
    first: result,
    again,
  });

  api.setAutoPosition(false);
  const manual = api.placeCompanion({ anchor: { x: 120, y: 220 } });
  check("manual placement is preserved when it is not obstructive", manual.x === 120 && manual.y === 220, manual);
  check("manual placement reports its mode", manual.mode === "manual", manual);

  // No legal spot: tile the whole usable region with small content blocks.
  const packed = createWorld({ width: 390, height: 780 });
  const region = safe(packed);
  for (let y = region.top; y <= region.bottom - 40; y += 40) {
    for (let x = region.left; x <= region.right - 40; x += 40) {
      packed.addObstacle({ left: x, top: y, width: 40, height: 40 }, "fixture block");
    }
  }
  const api2 = loadApi(packed);
  await api2.mount();
  api2.setAutoExplore(false);
  const blocked = api2.placeCompanion({ anchor: { x: 700, y: 460 } });
  check("no legal position produces the documented blocked fallback", blocked.blocked === true && packed.float.dataset.blocked === "true", {
    result: blocked,
    blocked: packed.float.dataset.blocked,
  });

  scenarios.collision = { pass: checks.every((c) => c.pass), checks };
}

(async () => {
  await gestureScenario();
  await reducedMotionScenario();
  await lifecycleScenario();
  await collisionScenario();
  const out = {
    fixture: "deterministic DOM fixture; no live market data",
    scenarios,
    pass: Object.values(scenarios).every((scenario) => scenario.pass),
  };
  console.log(JSON.stringify(out, null, 2));
  process.exit(out.pass ? 0 : 1);
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(2);
});
