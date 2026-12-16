/* ── Nova companion — Bible Strong Avatar Lab official runtime ───────────
 *
 * The character users see is the avatar exported from
 * https://avatars.bible-strong.app/ (a `<name>.avatar.json`), rendered by the
 * official MIT-licensed runtime `@bible-strong/avatar-web`, which is served
 * unmodified from /static/vendor/bible-strong/. Nothing here draws a character:
 * this module only
 *
 *   1. loads the exported definition (or a file the operator imports),
 *   2. hands it to the official renderer, and
 *   3. maps real NovaControl events onto the runtime's own state catalogue.
 *
 * The Studio itself is AGPL-3.0; the runtime packages are MIT. No Studio code
 * is copied, and the Studio is not embedded. Only an avatar file authored in
 * the Studio is read — that file is the operator's data.
 *
 * Runtime surface used (from the package README, 1.3.0):
 *   createAvatar(target, { character, state, size, lookAt, followPointer,
 *                          ariaLabel, className, onStateChange })
 *   controller.setState / setFace / poke / setLookAt / pause / resume /
 *              setFollowPointer / getState / destroy
 *
 * Unsupported states are mapped to the closest legitimate state and listed in
 * NOVA_REQUIRED_EVENTS below; nothing claims a capability the catalogue lacks.
 */

(function () {
  "use strict";

  const RUNTIME_PACKAGE = "@bible-strong/avatar-web";
  const CORE_PACKAGE = "@bible-strong/avatar-core";
  const DEFINITION_URL = "/static/companion/nova.avatar.json";
  const DEFINITION_KEY = "novacontrol.companion.avatarFile";
  const PREFS_KEY = "novacontrol.companion.avatarPrefs";

  /* ── The mapping table ────────────────────────────────────────────────
   *
   * NovaControl's companion states (the twelve in companion.js) plus the
   * `excited` and `offline` cases this integration adds. `state` is the name
   * the official catalogue publishes; `face` is one of its nine faces, held
   * over whatever plays; `gesture` is one of nod / bounce / spin.
   */
  const NOVA_STATE_MAP = Object.freeze({
    idle: { state: "idle" },
    listening: { state: "listening" },
    thinking: { state: "thinking" },
    analyzing: { state: "searching", face: "inspecting" },
    planning: { state: "thinking", face: "inspecting" },
    waiting_for_approval: { state: "waiting", face: "calm" },
    executing: { state: "working" },
    speaking: { state: "streaming" },
    success: { state: "happy", gesture: "nod" },
    excited: { state: "excited", gesture: "bounce" },
    uncertainty: { state: "confused", face: "confused" },
    warning: { state: "suspicious" },
    error: { state: "failed", face: "sad" },
    cancelled: { state: "blocked" },
    offline: { state: "sleeping" },
    inspecting: { state: "reading", face: "inspecting" },
  });

  /* The three faces the runtime accepts as a held expression, for reference. */
  const NOVA_FACES = Object.freeze([
    "neutral", "happy", "surprised", "sad", "sleepy", "squinted", "calm", "inspecting", "confused",
  ]);

  /* Every application event the brief requires, with what it actually maps to.
   * `exact` is false where the catalogue has no identical state: the row says
   * what is used instead and why. */
  const NOVA_REQUIRED_EVENTS = Object.freeze([
    { event: "Idle", appState: "idle", runtimeState: "idle", exact: true },
    { event: "User request submitted", appState: "thinking", runtimeState: "thinking", exact: true },
    { event: "Research or inspection", appState: "analyzing", runtimeState: "searching", face: "inspecting", exact: true },
    { event: "User speaking", appState: "listening", runtimeState: "listening", exact: true },
    {
      event: "Companion response",
      appState: "speaking",
      runtimeState: "streaming",
      exact: false,
      note: "The catalogue has no `speaking` state. `streaming` is its delivery state.",
    },
    { event: "Successful operation", appState: "success", runtimeState: "happy", exact: true },
    { event: "Important success", appState: "excited", runtimeState: "excited", exact: true },
    { event: "Ambiguous request", appState: "uncertainty", runtimeState: "confused", exact: true },
    {
      event: "Warning",
      appState: "warning",
      runtimeState: "suspicious",
      exact: false,
      note: "There is no `concerned` state; `suspicious` is the closest reaction.",
    },
    { event: "Failed operation", appState: "error", runtimeState: "failed", face: "sad", exact: true },
    {
      event: "Application unavailable",
      appState: "offline",
      runtimeState: "sleeping",
      exact: false,
      note: "There is no offline state; `sleeping` is the dormant one.",
    },
  ]);

  /* Both slots stay in the workspace gutter on the right: the left edge of a
   * desktop viewport is the sidebar's navigation, and the companion must never
   * sit over a destination. */
  const FREQUENCY_CHOICES = [8000, 15000, 30000, 60000];

  const state = {
    module: null,
    modulePromise: null,
    core: null,
    corePromise: null,
    definition: null,
    definitionText: "",
    definitionSource: "",
    definitionError: null,
    mounts: new Map(),
    appState: "idle",
    detail: "",
    explorer: { index: 0, timer: null, lastMessage: "" },
    prefs: {
      visible: true,
      autoExplore: true,
      paused: false,
      frequencyMs: 15000,
      autoPosition: true,
      manual: false,
      pos: null,
    },
    drag: null,
    suppressClick: false,
    reducedMotion: false,
    mounted: false,
    bound: false,
    observers: [],
  };

  class NovaAvatarError extends Error {
    constructor(code, message, cause) {
      super(message);
      this.name = "NovaAvatarError";
      this.code = code;
      this.cause = cause;
    }
  }

  /* ── Small helpers ───────────────────────────────────────────────────── */

  function byId(id) {
    return typeof document === "undefined" ? null : document.getElementById(id);
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function prefersReducedMotion() {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    try {
      return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    } catch (_) {
      return false;
    }
  }

  function readPrefs() {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (!raw) return;
      const stored = JSON.parse(raw);
      if (!stored || typeof stored !== "object") return;
      if (typeof stored.visible === "boolean") state.prefs.visible = stored.visible;
      if (typeof stored.autoExplore === "boolean") state.prefs.autoExplore = stored.autoExplore;
      if (typeof stored.paused === "boolean") state.prefs.paused = stored.paused;
      if (FREQUENCY_CHOICES.includes(Number(stored.frequencyMs))) state.prefs.frequencyMs = Number(stored.frequencyMs);
      if (typeof stored.autoPosition === "boolean") state.prefs.autoPosition = stored.autoPosition;
      if (typeof stored.manual === "boolean") state.prefs.manual = stored.manual;
      if (stored.pos && Number.isFinite(Number(stored.pos.x)) && Number.isFinite(Number(stored.pos.y))) {
        state.prefs.pos = { x: Number(stored.pos.x), y: Number(stored.pos.y) };
      }
    } catch (_) {
      /* unreadable preferences fall back to the defaults above */
    }
  }

  function writePrefs() {
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(state.prefs));
    } catch (_) {
      /* storage unavailable: the choice still applies to this page */
    }
  }

  /* ── The definition ──────────────────────────────────────────────────
   *
   * Two sources, in order: a file the operator imported (persisted), then the
   * exported file served beside the app. A missing file is reported as missing
   * — never replaced by a stand-in character.
   */

  function storedDefinition() {
    let raw = "";
    try {
      raw = localStorage.getItem(DEFINITION_KEY) || "";
    } catch (_) {
      return null;
    }
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : null;
    } catch (_) {
      try {
        localStorage.removeItem(DEFINITION_KEY);
      } catch (__) {
        /* nothing to clear */
      }
      return null;
    }
  }

  async function loadCore() {
    if (state.core) return state.core;
    if (!state.corePromise) {
      state.corePromise = import(/* webpackIgnore: true */ CORE_PACKAGE)
        .then((mod) => {
          state.core = mod;
          return mod;
        })
        .catch((error) => {
          state.corePromise = null;
          throw error;
        });
    }
    return state.corePromise;
  }

  async function loadRuntime() {
    if (state.module) return state.module;
    if (!state.modulePromise) {
      state.modulePromise = import(/* webpackIgnore: true */ RUNTIME_PACKAGE)
        .then((mod) => {
          state.module = mod;
          return mod;
        })
        .catch((error) => {
          state.modulePromise = null;
          throw new NovaAvatarError(
            "runtime",
            `The avatar runtime (${RUNTIME_PACKAGE}) did not load: ${error && error.message ? error.message : error}`,
            error,
          );
        });
    }
    return state.modulePromise;
  }

  /* The one place a definition is accepted. Validation is the runtime's own
   * `readCharacter`, so a file is refused with the exact JSON pointer whose
   * fault it is instead of a guess made here. */
  async function acceptDefinition(candidate, source) {
    if (!candidate || typeof candidate !== "object") {
      throw new NovaAvatarError("invalid", "The file is not an avatar definition.");
    }
    let core = null;
    try {
      core = await loadCore();
    } catch (error) {
      throw new NovaAvatarError(
        "runtime",
        `The avatar core (${CORE_PACKAGE}) did not load: ${error && error.message ? error.message : error}`,
      );
    }
    if (core && typeof core.readCharacter === "function") {
      const read = core.readCharacter(candidate);
      if (!read || read.ok !== true) {
        const first = read && Array.isArray(read.errors) && read.errors[0];
        const where = first && first.path ? ` at ${first.path || "/"}` : "";
        const what = first && first.message ? first.message : "the file did not validate";
        throw new NovaAvatarError("invalid", `The avatar file is not valid${where}: ${what}`);
      }
    }
    state.definition = candidate;
    state.definitionSource = source;
    state.definitionError = null;
    return candidate;
  }

  async function ensureDefinition(force) {
    if (state.definition && !force) return state.definition;
    const stored = storedDefinition();
    if (stored) {
      try {
        return await acceptDefinition(stored, "imported");
      } catch (error) {
        // A stored file that no longer validates must not stick, but the
        // exported file may still be usable.
        state.definitionError = error;
        try {
          localStorage.removeItem(DEFINITION_KEY);
        } catch (_) {
          /* nothing to clear */
        }
      }
    }
    let response;
    try {
      response = await fetch(DEFINITION_URL, { cache: "no-store", headers: { Accept: "application/json" } });
    } catch (error) {
      throw new NovaAvatarError(
        "offline",
        `The avatar file could not be read from ${DEFINITION_URL} (${error && error.message ? error.message : error}).`,
        error,
      );
    }
    if (response.status === 404) {
      throw new NovaAvatarError(
        "missing",
        `No exported avatar at ${DEFINITION_URL}. Export Nova from Bible Strong Avatar Lab and place the file there.`,
      );
    }
    if (!response.ok) {
      throw new NovaAvatarError("offline", `${DEFINITION_URL} answered ${response.status}.`);
    }
    let json = null;
    try {
      json = await response.json();
    } catch (error) {
      throw new NovaAvatarError("invalid", `${DEFINITION_URL} is not valid JSON.`, error);
    }
    return acceptDefinition(json, "export");
  }

  /* ── Mounts ──────────────────────────────────────────────────────────── */

  function controllerOf(name) {
    const entry = state.mounts.get(name);
    return entry ? entry.controller : null;
  }

  function setMountStatus(node, tone, text) {
    if (!node) return;
    node.dataset.tone = tone;
    if (tone === "ready") {
      node.textContent = "";
      node.hidden = true;
      return;
    }
    node.hidden = false;
    node.textContent = text;
  }

  function renderUnavailable(name, error) {
    const entry = state.mounts.get(name);
    const host = entry ? entry.host : null;
    const mount = host || byId("novaAvatarFloatMount");
    if (mount) {
      mount.dataset.avatarState = "unavailable";
      mount.dataset.avatarCode = error && error.code ? error.code : "invalid";
      mount.setAttribute(
        "aria-label",
        error && error.code === "missing"
          ? "Nova's exported avatar file is not installed"
          : "Nova's avatar could not be loaded",
      );
    }
    const status = byId("novaFloatStatus");
    setMountStatus(status, "error", error && error.message ? error.message : "The avatar could not be loaded.");
    const float = byId("novaFloat");
    if (float) float.dataset.avatarState = "unavailable";
    const reset = byId("novaAvatarClear");
    if (reset) reset.hidden = state.definitionSource !== "imported";
  }

  async function mountAvatar(name, host, options) {
    const settings = options || {};
    if (!host) return null;
    destroyAvatar(name);
    let definition;
    try {
      definition = await ensureDefinition(settings.force);
    } catch (error) {
      const failure = error instanceof NovaAvatarError
        ? error
        : new NovaAvatarError("invalid", String(error && error.message ? error.message : error));
      state.definitionError = failure;
      state.mounts.set(name, { controller: null, host, failed: failure });
      renderUnavailable(name, failure);
      return null;
    }
    let runtime;
    try {
      runtime = await loadRuntime();
    } catch (error) {
      const failure = error instanceof NovaAvatarError
        ? error
        : new NovaAvatarError("runtime", String(error && error.message ? error.message : error));
      state.mounts.set(name, { controller: null, host, failed: failure });
      renderUnavailable(name, failure);
      return null;
    }
    const mapping = NOVA_STATE_MAP[settings.state || state.appState] || NOVA_STATE_MAP.idle;
    // The host may already hold a mounted span from an earlier failed attempt.
    while (host.firstChild) host.removeChild(host.firstChild);
    let controller = null;
    try {
      controller = runtime.createAvatar(host, {
        character: definition,
        state: mapping.state,
        size: settings.size || 168,
        className: "nova-avatar-canvas",
        ariaLabel: settings.ariaLabel || "Nova, the Bible Strong avatar companion",
        onStateChange: (next) => {
          const entry = state.mounts.get(name);
          if (entry) entry.runtimeState = next;
        },
      });
    } catch (error) {
      const failure = new NovaAvatarError(
        "invalid",
        `The official renderer refused this avatar file: ${error && error.message ? error.message : error}`,
        error,
      );
      const entry = state.mounts.get(name);
      if (entry) entry.failed = failure;
      renderUnavailable(name, failure);
      const status = byId("novaFloatStatus");
      setMountStatus(status, "error", failure.message);
      return null;
    }
    const entry = {
      controller,
      host,
      size: settings.size || 168,
      appState: settings.state || state.appState,
      runtimeState: mapping.state,
    };
    state.mounts.set(name, entry);
    host.dataset.avatarState = "ready";
    delete host.dataset.avatarCode;
    host.setAttribute("aria-label", "");
    if (mapping.face) controller.setFace(mapping.face);
    if (name === "float") controller.setLookAt([0, 0]);
    const status = byId("novaFloatStatus");
    setMountStatus(status, "ready", "");
    const float = byId("novaFloat");
    if (float) float.dataset.avatarState = "ready";
    const reset = byId("novaAvatarClear");
    if (reset) reset.hidden = state.definitionSource !== "imported";
    return controller;
  }

  function destroyAvatar(name) {
    const entry = state.mounts.get(name);
    if (!entry) return false;
    if (entry.controller && typeof entry.controller.destroy === "function") {
      try {
        entry.controller.destroy();
      } catch (_) {
        /* the renderer is already gone */
      }
    }
    state.mounts.delete(name);
    return true;
  }

  function destroyAll() {
    Array.from(state.mounts.keys()).forEach(destroyAvatar);
    stopExplorer();
    state.observers.forEach((observer) => {
      try {
        observer.disconnect();
      } catch (_) {
        /* already disconnected */
      }
    });
    state.observers = [];
    state.drag = null;
    state.suppressClick = false;
    const float = byId("novaFloat");
    if (float) delete float.dataset.dragging;
    state.mounted = false;
  }

  /* ── Application state → runtime state ───────────────────────────────── */

  function describeState(name) {
    const mapping = NOVA_STATE_MAP[name] || NOVA_STATE_MAP.idle;
    return {
      appState: name,
      runtimeState: mapping.state,
      face: mapping.face || null,
      gesture: mapping.gesture || null,
      exact: Boolean(
        NOVA_REQUIRED_EVENTS.some((row) => row.appState === name && row.exact) || mapping.exact,
      ),
    };
  }

  /* Called by companion.js on every real state change. One entry point, so a
   * new application state cannot silently keep the avatar on an old one. */
  function onAppState(name, detail) {
    const next = NOVA_STATE_MAP[name] ? name : "idle";
    const previous = state.appState;
    state.appState = next;
    state.detail = typeof detail === "string" ? detail : "";
    const mapping = NOVA_STATE_MAP[next];
    state.mounts.forEach((entry) => {
      if (!entry.controller) return;
      const accepted = entry.controller.setState(mapping.state);
      if (accepted === false) {
        // The runtime refused the name: say so rather than showing a stale pose.
        renderUnavailable("float", new NovaAvatarError(
          "invalid",
          `The avatar runtime does not know the state "${mapping.state}".`,
        ));
        return;
      }
      entry.appState = next;
      entry.runtimeState = mapping.state;
      if (mapping.face) entry.controller.setFace(mapping.face);
      if (mapping.gesture && previous !== next) entry.controller.poke(mapping.gesture, 1);
    });
    const chip = byId("novaFloatState");
    if (chip) {
      chip.textContent = mapping.state;
      chip.dataset.state = next;
    }
    if (state.detail && next !== "idle") say(state.detail);
  }

  /* ── Speech bubble ───────────────────────────────────────────────────── */

  let bubbleTimer = null;

  function say(text, options) {
    const bubble = byId("novaBubble");
    const message = String(text || "").trim();
    if (!bubble || !message) return false;
    bubble.hidden = false;
    bubble.textContent = message;
    state.explorer.lastMessage = message;
    // The bubble is part of the collision unit: make room for it now.
    schedulePlace(60);
    if (bubbleTimer) clearTimeout(bubbleTimer);
    const hold = options && Number(options.holdMs) ? Number(options.holdMs) : 9000;
    bubbleTimer = setTimeout(() => {
      bubble.hidden = true;
      bubbleTimer = null;
    }, hold);
    return true;
  }

  /* ── Read-only exploration ───────────────────────────────────────────
   *
   * Exploration reads the workspace's own navigation registry and DOM. It
   * never navigates, clicks, submits, approves or changes a setting, so an
   * explored destination is never opened or acted on. The avatar turns its
   * head towards a real element and moves between checked dock positions;
   * the message quotes only text and counts that exist in the page.
   */

  function destinations() {
    if (typeof document === "undefined") return [];
    const buttons = Array.from(document.querySelectorAll(".sidebar-nav .nav-item[data-panel], nav .nav-item[data-panel]"));
    return buttons.map((button) => {
      const id = button.getAttribute("data-panel");
      // The visible text carries the decorative icon glyph; the button's own
      // accessible name is the destination, so that is what Nova says.
      const raw = button.getAttribute("aria-label") || button.textContent || "";
      const label = raw.replace(/[\u25A0-\u25FF\u2190-\u21FF\u2B00-\u2BFF]/g, " ").replace(/\s+/g, " ").trim();
      const panel = id ? document.getElementById(id) : null;
      return {
        id,
        label: label || id || "destination",
        element: button,
        panel,
        open: Boolean(panel && panel.classList.contains("active")),
      };
    }).filter((entry) => entry.id);
  }

  function panelFacts(destination) {
    const panel = destination.panel;
    if (!panel) return [];
    const facts = [];
    const heading = panel.querySelector("h2, h3, h4");
    if (heading && heading.textContent) {
      facts.push(heading.textContent.replace(/\s+/g, " ").trim());
    }
    const cards = panel.querySelectorAll(":scope > article, :scope > .surface").length;
    if (cards) facts.push(`${cards} section${cards === 1 ? "" : "s"} on screen`);
    const pills = Array.from(panel.querySelectorAll(".pill, .badge, .ribbon-state"))
      .map((node) => (node.textContent || "").replace(/\s+/g, " ").trim())
      .filter((text) => text && text.length <= 48);
    if (pills.length) facts.push(`state: ${pills.slice(0, 2).join(", ")}`);
    return facts;
  }

  function describeDestination(destination) {
    if (!destination.open) {
      return `${destination.label} — a real destination in this workspace. I have not opened it; nothing was changed.`;
    }
    const facts = panelFacts(destination);
    if (!facts.length) return `${destination.label} is open. It reports no sections I can read.`;
    return `${destination.label} — ${facts.join(" · ")}`;
  }

  function lookAtElement(target) {
    const controller = controllerOf("float");
    if (!controller || !target || typeof target.getBoundingClientRect !== "function") return false;
    const host = byId("novaAvatarFloatMount");
    if (!host) return false;
    const anchor = target.getBoundingClientRect();
    const avatar = host.getBoundingClientRect();
    if (!anchor.width && !anchor.height) return false;
    const dx = (anchor.left + anchor.width / 2) - (avatar.left + avatar.width / 2);
    const dy = (avatar.top + avatar.height / 2) - (anchor.top + anchor.height / 2);
    const point = [
      Number(clamp(dx / Math.max(1, window.innerWidth / 2), -1, 1).toFixed(3)),
      Number(clamp(dy / Math.max(1, window.innerHeight / 2), -1, 1).toFixed(3)),
    ];
    controller.setLookAt(point);
    return point;
  }

  /* The character's size, kept inside the brief's bands: ~90-120 px on a
   * desktop, ~70-90 on a smaller laptop, ~55-70 on a phone. */
  function avatarSize() {
    if (typeof window === "undefined") return 120;
    if (window.innerWidth < 720) return 78;
    if (window.innerWidth < 1180) return 100;
    return 120;
  }

  /* ── Workspace-aware placement ────────────────────────────────────────
   *
   * The companion is treated as ONE unit: the character plus its speech
   * bubble. A position is legal when the unit sits inside the usable region
   * (viewport minus chrome) and overlaps none of the real content rectangles.
   * The search prefers the spot nearest the desired anchor, so a manual pick
   * that is still safe is never taken away, while an obstructing one moves to
   * the closest empty area. */

    const CONTROL_SELECTOR = "button, a[href], input, select, textarea, table, canvas, form, img, dialog[open], [role='dialog']";

  const NAMED_OBSTACLE_SELECTOR = [
    CONTROL_SELECTOR,
    // Named surfaces whose meaning is not in their text nodes
    ".iso-detail", ".iso-map", ".iso-stage", ".chat-stream", ".timeline", ".toast", ".modal",
    "#companionPanel", "#commandPalette",
    ".chart", ".table-wrap", ".orders", ".portfolio", ".risk",
  ].join(",");

  const BLOCKING_SELECTOR = "button, a, input, select, textarea, table, canvas, form, dialog, [role='dialog'], .iso-detail, p, h1, h2, h3, h4, li, img, .chart, .table-wrap";

  /* The usable area: viewport minus the fixed sidebar and the header. */
  function safeRegion() {
    const margin = 12;
    let left = margin;
    const sidebar = typeof document !== "undefined" ? document.querySelector("aside.sidebar") : null;
    if (sidebar) {
      const rect = sidebar.getBoundingClientRect();
      // Docked on the left edge (desktop); an off-canvas mobile drawer has
      // right <= 0 and must not shrink the region.
      if (rect.width > 80 && rect.left <= 8 && rect.right > 40) left = Math.max(left, rect.right + margin);
    }
    return {
      left,
      right: window.innerWidth - margin,
      top: 72 + margin,
      bottom: window.innerHeight - margin,
    };
  }

  /* Character + bubble as one collision box (bubble may sit above or below). */
  function unitBox() {
    const float = byId("novaFloat");
    const avatarW = float ? float.offsetWidth || avatarSize() : avatarSize();
    const avatarH = float ? float.offsetHeight || avatarSize() : avatarSize();
    const bubble = byId("novaBubble");
    const text = bubble && !bubble.hidden ? (bubble.textContent || "").trim() : "";
    const bubbleW = text ? Math.min(196, window.innerWidth - 28) : 0;
    const bubbleH = text ? Math.min(Math.max(bubble.offsetHeight || 56, 40), 120) : 0;
    return { avatarW, avatarH, bubbleW, bubbleH, gap: text ? 6 : 0 };
  }

  function obstacleRects(region) {
    if (typeof document === "undefined") return [];
    // The dashboard puts some content sections outside <main> (the telemetry
    // strip lives in the workspace header), so the whole page is measured and
    // the region filters keep the sidebar/off-screen chrome out.
    const root = document.body;
    const out = [];
    const regionArea = Math.max(1, (region.right - region.left) * (region.bottom - region.top));
    const seen = new Set();
    const add = (el, textOnly) => {
      if (seen.has(el) || out.length >= 400) return;
      if (el.closest("#novaFloat") || el.closest("#novaAvatarFloatMount")) return;
      let rect = el.getBoundingClientRect();
      if (textOnly) {
        // A block div stretches to its container, but the text inside it is
        // usually much narrower. Measure the painted glyph box, not the block.
        try {
          const range = document.createRange();
          range.selectNodeContents(el);
          const text = range.getBoundingClientRect();
          if (text.width > 1 && text.height > 1) rect = text;
        } catch (_) { /* keep the element box */ }
      }
      if (rect.width < 16 || rect.height < 10) return;
      if (rect.right <= region.left || rect.left >= region.right) return;
      if (rect.bottom <= region.top || rect.top >= region.bottom) return;
      // A wrapper covering half the workspace is layout, not content; its own
      // children are measured individually. Dialogs are the exception: a
      // full-screen modal must block every candidate, not be skipped.
      const isDialog = el.matches("dialog, [role='dialog'], .command-palette, #commandPalette");
      if (!isDialog && rect.width * rect.height > regionArea * 0.5) return;
      const style = getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none" || Number(style.opacity) === 0) return;
      seen.add(el);
      out.push({ left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom });
    };
    // Controls and named data surfaces are obstacles as a whole.
    const named = root.querySelectorAll(NAMED_OBSTACLE_SELECTOR);
    for (let i = 0; i < named.length; i += 1) add(named[i]);
    // Text-bearing leaves are content too, even when they are plain div/span
    // (metric values, eyebrow labels, console output).
    const nodes = root.querySelectorAll("*");
    for (let i = 0; i < nodes.length && out.length < 400; i += 1) {
      const el = nodes[i];
      if (seen.has(el) || el.closest("#novaFloat")) continue;
      const tag = el.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "SVG" || tag === "PATH") continue;
      let ownText = false;
      const children = el.childNodes;
      for (let c = 0; c < children.length; c += 1) {
        if (children[c].nodeType === 3 && children[c].textContent.trim().length > 1) { ownText = true; break; }
      }
      if (!ownText) continue;
      add(el, true);
    }
    return out;
  }

  function overlapArea(a, b) {
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return w > 0 && h > 0 ? w * h : 0;
  }

  function boxesFor(x, y, unit, region) {
    const avatar = { left: x, top: y, right: x + unit.avatarW, bottom: y + unit.avatarH };
    let bubble = null;
    if (unit.bubbleW) {
      const bx = clamp(x + unit.avatarW / 2 - unit.bubbleW / 2, region.left, region.right - unit.bubbleW);
      let by = y - unit.bubbleH - unit.gap;
      if (by < region.top) by = y + unit.avatarH + unit.gap;
      bubble = { left: bx, top: by, right: bx + unit.bubbleW, bottom: by + unit.bubbleH };
    }
    return { avatar, bubble };
  }

  function scoreCandidate(x, y, unit, obstacles, region, target) {
    const boxes = boxesFor(x, y, unit, region);
    let overlap = 0;
    for (let i = 0; i < obstacles.length; i += 1) {
      overlap += overlapArea(boxes.avatar, obstacles[i]);
      if (boxes.bubble) overlap += overlapArea(boxes.bubble, obstacles[i]);
    }
    if (boxes.bubble && (boxes.bubble.top < region.top || boxes.bubble.bottom > region.bottom)) overlap += 5000;
    const dx = x - target.x;
    const dy = y - target.y;
    return { x, y, overlap, boxes, distance: Math.sqrt(dx * dx + dy * dy) };
  }

  /* Rectangle checks can miss transformed or pseudo-element content; the
   * winner is verified against the pixels actually painted there. */
  function probeClear(candidate, unit, region) {
    if (typeof document === "undefined" || typeof document.elementFromPoint !== "function") return true;
    const float = byId("novaFloat");
    const points = [
      [candidate.x + unit.avatarW / 2, candidate.y + unit.avatarH / 2],
      [candidate.x + 10, candidate.y + 10],
      [candidate.x + unit.avatarW - 10, candidate.y + unit.avatarH - 10],
    ];
    if (candidate.boxes.bubble) {
      points.push([
        (candidate.boxes.bubble.left + candidate.boxes.bubble.right) / 2,
        (candidate.boxes.bubble.top + candidate.boxes.bubble.bottom) / 2,
      ]);
    }
    for (let i = 0; i < points.length; i += 1) {
      const x = points[i][0];
      const y = points[i][1];
      if (x < region.left || x > region.right || y < region.top || y > region.bottom) return false;
      const under = document.elementFromPoint(x, y);
      if (!under) continue;
      if (float && (under === float || float.contains(under))) continue;
      // The star-field canvas is wallpaper, not content.
      if (under.id === "bgCanvas" || (under.closest && under.closest("#bgCanvas"))) continue;
      const blocking = under.closest ? under.closest(BLOCKING_SELECTOR) : null;
      if (blocking && !(float && float.contains(blocking))) return false;
    }
    return true;
  }

  function applyPosition(x, y, options) {
    const float = byId("novaFloat");
    if (!float) return false;
    // The first placement must not fly in from the CSS default corner; after
    // that, moves animate so the companion glides instead of teleporting.
    const first = !float.dataset.positioned;
    if (first) float.style.transition = "none";
    float.style.left = `${Math.round(x)}px`;
    float.style.top = `${Math.round(y)}px`;
    float.style.right = "auto";
    float.style.bottom = "auto";
    float.dataset.dock = "free";
    float.dataset.positioned = "true";
    // The bubble is part of the unit, so it gets an explicit horizontal anchor
    // instead of a CSS centre that can run off a narrow viewport.
    const bubble = byId("novaBubble");
    if (bubble && !bubble.hidden && (bubble.textContent || "").trim()) {
      const unit = unitBox();
      const region = safeRegion();
      const boxes = boxesFor(Math.round(x), Math.round(y), unit, region);
      if (boxes.bubble) {
        bubble.style.left = `${Math.round(boxes.bubble.left - x)}px`;
        bubble.style.transform = "none";
      }
    }
    state.prefs.pos = { x: Math.round(x), y: Math.round(y) };
    if (first && typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => { float.style.transition = ""; });
    }
    if (!(options && options.persist === false)) writePrefs();
    return true;
  }

  function cornerAnchor(region, unit, corner) {
    return {
      x: corner === "bl" || corner === "tl" ? region.left : region.right - unit.avatarW,
      y: corner === "tl" || corner === "tr" ? region.top : region.bottom - unit.avatarH,
    };
  }

  function placeCompanion(options) {
    const settings = options || {};
    const float = byId("novaFloat");
    if (!float || typeof window === "undefined") return null;
    if (!state.prefs.visible) return null;
    if (state.drag && state.drag.active) return null;
    // A full-screen modal owns the workspace: no placement can be non-
    // obstructive, so the companion steps out until it closes (and the layout
    // observers put it back). This holds even with manual positioning.
    const modal = document.querySelector("#commandPalette:not([hidden]), dialog[open], [role='dialog'][aria-modal='true']");
    if (modal) {
      const mr = modal.getBoundingClientRect();
      if (mr.width * mr.height > window.innerWidth * window.innerHeight * 0.45) {
        float.dataset.blocked = "true";
        return { blocked: true, reason: "modal" };
      }
    }
    const region = safeRegion();
    const unit = unitBox();
    if (region.right - region.left < unit.avatarW || region.bottom - region.top < unit.avatarH) {
      float.dataset.blocked = "true";
      return { blocked: true, reason: "no-room" };
    }
    const current = (settings.anchor && Number.isFinite(settings.anchor.x) ? settings.anchor : state.prefs.pos)
      || cornerAnchor(region, unit, "br");

    if (!state.prefs.autoPosition) {
      const x = clamp(current.x, region.left, region.right - unit.avatarW);
      const y = clamp(current.y, region.top, region.bottom - unit.avatarH);
      float.dataset.bubble = unit.bubbleH && y - unit.bubbleH - unit.gap >= region.top ? "above" : "below";
      applyPosition(x, y, { persist: false });
      float.dataset.blocked = "false";
      return { x, y, mode: "manual", overlap: 0 };
    }

    const target = {
      x: clamp(current.x, region.left, region.right - unit.avatarW),
      y: clamp(current.y, region.top, region.bottom - unit.avatarH),
    };
    const obstacles = obstacleRects(region);
    const scored = [];
    const step = Math.max(28, Math.round(unit.avatarW / 3));
    for (let y = region.top; y <= region.bottom - unit.avatarH; y += step) {
      for (let x = region.left; x <= region.right - unit.avatarW; x += step) {
        scored.push(scoreCandidate(x, y, unit, obstacles, region, target));
      }
    }
    ["br", "bl", "tr", "tl"].forEach((corner) => {
      const anchor = cornerAnchor(region, unit, corner);
      scored.push(scoreCandidate(anchor.x, anchor.y, unit, obstacles, region, target));
    });
    scored.push(scoreCandidate(target.x, target.y, unit, obstacles, region, target));
    scored.sort((a, b) => (a.overlap - b.overlap) || (a.distance - b.distance));

    const roomy = scored.filter((c) => c.overlap === 0);
    let chosen = roomy.length ? roomy[0] : null;
    if (chosen && !probeClear(chosen, unit, region)) {
      chosen = roomy.find((c) => probeClear(c, unit, region)) || null;
    }
    if (!chosen) {
      // No clean spot: keep the least-obstructive one only if it is mostly
      // clear, otherwise step off the screen rather than cover content.
      const least = scored[0];
      const limit = unit.avatarW * unit.avatarH * 0.18;
      if (least && least.overlap <= limit && probeClear(least, unit, region)) chosen = least;
    }
    if (!chosen) {
      // Park it in the least important corner but keep the box un-stretched
      // (left+top with right/bottom left at their defaults would stretch it).
      applyPosition(region.right - unit.avatarW, region.bottom - unit.avatarH, { persist: false });
      float.dataset.blocked = "true";
      return { blocked: true };
    }
    float.dataset.blocked = "false";
    float.dataset.bubble = unit.bubbleH && chosen.y - unit.bubbleH - unit.gap >= region.top ? "above" : "below";
    const moved = Math.abs((state.prefs.pos ? state.prefs.pos.x : -1) - chosen.x) > 1
      || Math.abs((state.prefs.pos ? state.prefs.pos.y : -1) - chosen.y) > 1;
    applyPosition(chosen.x, chosen.y);
    return { x: chosen.x, y: chosen.y, overlap: chosen.overlap, mode: "auto", moved };
  }

  function settlePlacement() {
    // Content often reflows just after a drag, resize or panel swap (status
    // text arrives, a table fills). Two follow-up measurements catch that
    // without running a continuous loop.
    schedulePlace(300);
    setTimeout(() => {
      if (state.prefs.visible && !(state.drag && state.drag.active)) placeCompanion();
    }, 1200);
    setTimeout(() => {
      if (state.prefs.visible && !(state.drag && state.drag.active)) placeCompanion();
    }, 2600);
  }

  let placeTimer = null;
  let placeQueued = false;
  function schedulePlace(delay) {
    if (typeof window === "undefined") return;
    // Throttle with a trailing run: a burst of mutations never starves the
    // final layout, and a late childList change still gets measured.
    if (placeTimer !== null) {
      placeQueued = true;
      return;
    }
    placeTimer = setTimeout(() => {
      placeTimer = null;
      placeCompanion();
      if (placeQueued) {
        placeQueued = false;
        schedulePlace(120);
      }
    }, typeof delay === "number" ? delay : 220);
  }

  /* Kept for the explorers/controls that used to talk in dock slots. */
  function applyDock(slot, options) {
    const region = safeRegion();
    const unit = unitBox();
    const corner = ["br", "bl", "tr", "tl"].includes(slot) ? slot : "br";
    const anchor = cornerAnchor(region, unit, corner);
    return placeCompanion({ anchor, persist: !(options && options.persist === false) });
  }

  /* ── Dragging ────────────────────────────────────────────────────────── */

  function startDrag(event) {
    if (event.button !== undefined && event.button !== 0) return;
    const float = byId("novaFloat");
    if (!float) return;
    // A new gesture supersedes any suppression left by an earlier drag. Touch
    // releases outside the character produce no click at all, so a one-shot
    // flag cleared only by a click would swallow the next genuine tap.
    state.suppressClick = false;
    const rect = float.getBoundingClientRect();
    state.drag = {
      active: true,
      id: event.pointerId,
      dx: event.clientX - rect.left,
      dy: event.clientY - rect.top,
      startX: event.clientX,
      startY: event.clientY,
      moved: false,
    };
    float.dataset.dragging = "true";
    stopExplorer();
    try { event.currentTarget.setPointerCapture(event.pointerId); } catch (_) { /* older pointer impl */ }
    if (typeof event.preventDefault === "function") event.preventDefault();
  }

  function moveDrag(event) {
    const drag = state.drag;
    if (!drag || !drag.active || event.pointerId !== drag.id) return;
    const float = byId("novaFloat");
    if (!float) return;
    const region = safeRegion();
    const w = float.offsetWidth || avatarSize();
    const h = float.offsetHeight || avatarSize();
    if (Math.abs(event.clientX - drag.startX) + Math.abs(event.clientY - drag.startY) > 4) drag.moved = true;
    const x = clamp(event.clientX - drag.dx, region.left, region.right - w);
    const y = clamp(event.clientY - drag.dy, region.top, region.bottom - h);
    float.style.left = `${Math.round(x)}px`;
    float.style.top = `${Math.round(y)}px`;
  }

  function endDrag(event) {
    const drag = state.drag;
    if (!drag || !drag.active) return;
    if (event && drag.id !== undefined && event.pointerId !== drag.id) return;
    state.drag = null;
    const float = byId("novaFloat");
    if (!float) return;
    delete float.dataset.dragging;
    if (!drag.moved) return;
    state.suppressClick = true;
    const rect = float.getBoundingClientRect();
    const anchor = { x: rect.left, y: rect.top };
    state.prefs.pos = { x: Math.round(rect.left), y: Math.round(rect.top) };
    state.prefs.manual = true;
    writePrefs();
    placeCompanion({ anchor });
    settlePlacement();
    syncExplorer();
  }

  function exploreStep() {
    if (!state.mounted || !state.prefs.visible || state.prefs.paused || !state.prefs.autoExplore) return null;
    if (typeof document !== "undefined" && document.hidden) return null;
    const list = destinations();
    if (!list.length) return null;
    const destination = list[state.explorer.index % list.length];
    state.explorer.index += 1;
    const message = describeDestination(destination);
    say(message);
    lookAtElement(destination.element);
    // Nova drifts to a different free area now and then, but the placement
    // engine still owns the decision: an exploring step never covers content.
    if (state.prefs.autoPosition && state.explorer.index % 3 === 0) {
      const region = safeRegion();
      const unit = unitBox();
      const order = ["bl", "tr", "br", "tl"];
      const corner = order[state.explorer.index % order.length];
      placeCompanion({ anchor: cornerAnchor(region, unit, corner) });
    } else if (state.prefs.visible) {
      schedulePlace(120);
    }
    const chip = byId("novaExploreWhere");
    if (chip) chip.textContent = destination.label;
    return { id: destination.id, label: destination.label, message };
  }

  function exploreAllowed() {
    return state.reducedMotion ? false : state.prefs.autoExplore && !state.prefs.paused && state.prefs.visible;
  }

  function stopExplorer() {
    if (state.explorer.timer !== null) {
      clearInterval(state.explorer.timer);
      state.explorer.timer = null;
    }
  }

  function startExplorer() {
    stopExplorer();
    if (!exploreAllowed()) return false;
    state.explorer.timer = setInterval(exploreStep, Math.max(2000, state.prefs.frequencyMs));
    return true;
  }

  function syncExplorer() {
    if (exploreAllowed()) {
      startExplorer();
      return true;
    }
    stopExplorer();
    return false;
  }

  /* ── Controls ────────────────────────────────────────────────────────── */

  function syncControls() {
    const toggle = byId("novaFloatToggle");
    if (toggle) {
      toggle.setAttribute("aria-pressed", state.prefs.visible ? "true" : "false");
      toggle.textContent = state.prefs.visible ? "Hide" : "Show";
    }
    const auto = byId("novaExploreToggle");
    if (auto) auto.setAttribute("aria-pressed", state.prefs.autoExplore ? "true" : "false");
    const pause = byId("novaExplorePause");
    if (pause) {
      pause.setAttribute("aria-pressed", state.prefs.paused ? "true" : "false");
      pause.textContent = state.prefs.paused ? "Resume" : "Pause";
    }
    const frequency = byId("novaExploreFrequency");
    if (frequency) frequency.value = String(state.prefs.frequencyMs);
    const panelToggle = byId("roamVisibilityToggle");
    if (panelToggle) {
      panelToggle.setAttribute("aria-pressed", state.prefs.visible ? "true" : "false");
      panelToggle.textContent = state.prefs.visible ? "Hide companion" : "Show companion";
    }
    const panelAuto = byId("roamAutoPositionToggle");
    if (panelAuto) panelAuto.setAttribute("aria-pressed", state.prefs.autoPosition ? "true" : "false");
    const panelExplore = byId("roamAutoExploreToggle");
    if (panelExplore) panelExplore.setAttribute("aria-pressed", state.prefs.autoExplore ? "true" : "false");
    const roamStatus = byId("roamStatus");
    if (roamStatus) {
      roamStatus.textContent = state.prefs.visible
        ? (state.prefs.autoPosition ? "visible · auto position" : "visible · manual position")
        : "hidden";
    }
    const float = byId("novaFloat");
    // Not `hidden`: a hidden companion would leave no control to bring it
    // back. The collapsed state keeps one visible button.
    if (float) float.dataset.visible = state.prefs.visible ? "true" : "false";
    const reducedNote = byId("novaExploreNote");
    if (reducedNote) {
      reducedNote.hidden = !state.reducedMotion;
      reducedNote.textContent = state.reducedMotion
        ? "Reduced motion is on for this device, so exploration stays off and the avatar holds one settled pose."
        : "";
    }
    const stage = byId("companionStage");
    if (stage) stage.dataset.avatarRuntime = "bible-strong";
  }

  function setVisible(visible) {
    state.prefs.visible = Boolean(visible);
    writePrefs();
    syncControls();
    if (state.prefs.visible) {
      mountAvatar("float", byId("novaAvatarFloatMount"), { size: avatarSize(), state: state.appState })
        .then(() => {
          // Restore the saved spot when it is still safe; otherwise the
          // placement engine finds the nearest empty area.
          placeCompanion({ anchor: state.prefs.pos || undefined });
          settlePlacement();
          syncExplorer();
        });
    } else {
      destroyAvatar("float");
      stopExplorer();
    }
    return state.prefs.visible;
  }

  function setAutoExplore(on) {
    state.prefs.autoExplore = Boolean(on);
    if (state.prefs.autoExplore) state.prefs.paused = false;
    writePrefs();
    syncControls();
    syncExplorer();
    return state.prefs.autoExplore;
  }

  function setPaused(paused) {
    state.prefs.paused = Boolean(paused);
    if (!state.prefs.paused) state.prefs.autoExplore = true;
    writePrefs();
    syncControls();
    syncExplorer();
    return state.prefs.paused;
  }

  function setFrequency(ms) {
    const value = Number(ms);
    if (!FREQUENCY_CHOICES.includes(value)) return state.prefs.frequencyMs;
    state.prefs.frequencyMs = value;
    writePrefs();
    syncExplorer();
    return value;
  }

  function resetPosition() {
    state.explorer.index = 0;
    state.prefs.pos = null;
    state.prefs.manual = false;
    state.prefs.autoPosition = true;
    writePrefs();
    syncControls();
    const controller = controllerOf("float");
    if (controller) controller.setLookAt([0, 0]);
    const chip = byId("novaExploreWhere");
    if (chip) chip.textContent = "";
    return placeCompanion();
  }

  function setAutoPosition(on) {
    state.prefs.autoPosition = Boolean(on);
    writePrefs();
    syncControls();
    if (state.prefs.autoPosition) {
      placeCompanion();
    } else if (state.prefs.pos) {
      const region = safeRegion();
      const unit = unitBox();
      applyPosition(
        clamp(state.prefs.pos.x, region.left, region.right - unit.avatarW),
        clamp(state.prefs.pos.y, region.top, region.bottom - unit.avatarH),
        { persist: false },
      );
    }
    return state.prefs.autoPosition;
  }

  async function importFile(file) {
    if (!file) return { ok: false, reason: "no file" };
    let text = "";
    try {
      text = await file.text();
    } catch (error) {
      const failure = new NovaAvatarError("invalid", "The file could not be read.", error);
      renderUnavailable("float", failure);
      return { ok: false, reason: failure.message };
    }
    let json = null;
    try {
      json = JSON.parse(text);
    } catch (error) {
      const failure = new NovaAvatarError("invalid", "That file is not valid JSON.");
      renderUnavailable("float", failure);
      return { ok: false, reason: failure.message };
    }
    try {
      await acceptDefinition(json, "imported");
    } catch (error) {
      renderUnavailable("float", error);
      return { ok: false, reason: error.message };
    }
    try {
      localStorage.setItem(DEFINITION_KEY, JSON.stringify(json));
    } catch (_) {
      /* the avatar still renders for this page */
    }
    state.definitionText = text;
    await mountAvatar("float", byId("novaAvatarFloatMount"), { size: avatarSize(), state: state.appState, force: true });
    say("Avatar loaded from your file.");
    return { ok: true, name: (json && json.name) || "Nova", source: "imported" };
  }

  async function clearImported() {
    try {
      localStorage.removeItem(DEFINITION_KEY);
    } catch (_) {
      /* nothing to clear */
    }
    state.definition = null;
    state.definitionSource = "";
    await mountAvatar("float", byId("novaAvatarFloatMount"), { size: avatarSize(), state: state.appState, force: true });
    return true;
  }

  /* ── Wiring ──────────────────────────────────────────────────────────── */

  function bind(id, event, handler) {
    const node = byId(id);
    if (!node) return false;
    node.addEventListener(event, handler);
    return true;
  }

  function ensureObservers() {
    if (state.observers.length) return;
    if (typeof ResizeObserver !== "undefined" && typeof document !== "undefined") {
      try {
        const observer = new ResizeObserver(() => settlePlacement());
        observer.observe(document.documentElement);
        // Content blocks grow and shrink as data arrives (telemetry, console
        // output, the inspector). Watching them is cheaper and more reliable
        // than reacting to every text tick on the page.
        const blocks = document.querySelectorAll("main section, main article, .telemetry, .command-console, .iso-detail, #companionPanel");
        for (let i = 0; i < blocks.length; i += 1) observer.observe(blocks[i]);
        state.observers.push(observer);
      } catch (_) {
        /* the observer is a refinement, not the only clamp */
      }
    }
    if (typeof MutationObserver !== "undefined" && typeof document !== "undefined") {
      try {
        const observer = new MutationObserver((records) => {
          for (let i = 0; i < records.length; i += 1) {
            const target = records[i].target;
            if (target && target.closest && target.closest("#novaFloat")) continue;
            schedulePlace(320);
            return;
          }
        });
        observer.observe(document.body, {
          attributes: true,
          attributeFilter: ["hidden", "class", "style", "open"],
          childList: true,
          subtree: true,
        });
        state.observers.push(observer);
      } catch (_) {
        /* placement still runs on resize and exploration */
      }
    }
  }

  function bindControls() {
    if (state.bound) return;
    state.bound = true;
    bind("novaFloatToggle", "click", () => setVisible(!state.prefs.visible));
    bind("novaExploreToggle", "click", () => setAutoExplore(!state.prefs.autoExplore));
    bind("novaExplorePause", "click", () => setPaused(!state.prefs.paused));
    bind("novaExploreFrequency", "change", (event) => setFrequency(event.target && event.target.value));
    bind("novaResetPosition", "click", () => resetPosition());
    /* Companion Workspace controls: the roaming instance only. The sidebar
     * companion has its own controls and is never touched by these. */
    bind("roamVisibilityToggle", "click", () => setVisible(!state.prefs.visible));
    bind("roamAutoPositionToggle", "click", () => setAutoPosition(!state.prefs.autoPosition));
    bind("roamAutoExploreToggle", "click", () => setAutoExplore(!state.prefs.autoExplore));
    bind("roamResetPosition", "click", () => resetPosition());
    /* Both buttons open the same conversation; "Talk" then puts the caret
     * where a user expects to type, instead of on the panel's close button. */
    function openConversation() {
      if (!window.NovaCompanion || typeof window.NovaCompanion.openPanel !== "function") return;
      window.NovaCompanion.openPanel();
      const input = byId("companionChatInput");
      if (input && typeof input.focus === "function") input.focus();
    }
    bind("novaFloatTalk", "click", openConversation);
    bind("novaFloatPanel", "click", openConversation);
    // Clicking the character itself connects to the same conversation; a drag
    // that ends on the character must not be read as a click.
    bind("novaAvatarFloatMount", "click", () => {
      if (state.suppressClick) {
        state.suppressClick = false;
        return;
      }
      openConversation();
    });
    const dragHandle = byId("novaAvatarFloatMount");
    if (dragHandle && typeof dragHandle.addEventListener === "function") {
      dragHandle.style.touchAction = "none";
      dragHandle.addEventListener("pointerdown", startDrag);
      dragHandle.addEventListener("pointermove", moveDrag);
      dragHandle.addEventListener("pointerup", endDrag);
      dragHandle.addEventListener("pointercancel", endDrag);
      dragHandle.addEventListener("lostpointercapture", endDrag);
    }
    bind("novaAvatarFile", "click", () => {
      const input = byId("novaAvatarFileInput");
      if (input) input.click();
    });
    bind("novaAvatarFileInput", "change", async (event) => {
      const input = event.target;
      const file = input && input.files && input.files[0];
      await importFile(file);
      if (input) input.value = "";
    });
    bind("novaAvatarClear", "click", () => clearImported());
    bind("novaFloatClose", "click", () => setVisible(false));

    // companion.js owns the click on the original #companionFace, so opening the
    // conversation does not depend on this renderer having loaded.

    // The exported file can also be dropped straight onto the avatar.
    const drop = byId("novaFloatAvatar");
    if (drop) {
      drop.addEventListener("dragover", (event) => {
        event.preventDefault();
        drop.dataset.drag = "over";
      });
      drop.addEventListener("dragleave", () => { delete drop.dataset.drag; });
      drop.addEventListener("drop", async (event) => {
        event.preventDefault();
        delete drop.dataset.drag;
        const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
        await importFile(file);
      });
    }

    if (typeof window !== "undefined") {
      let mountedSize = avatarSize();
      const reclamp = () => settlePlacement();
      window.addEventListener("resize", () => {
        const next = avatarSize();
        if (next !== mountedSize) {
          mountedSize = next;
          mountAvatar("float", byId("novaAvatarFloatMount"), {
            size: next,
            state: state.appState,
            force: true,
          });
        }
        reclamp();
      });
      // The workspace can change size without a window resize (a panel opening,
      // a scrollbar, the inspector appearing): keep the pet inside its region.
      ensureObservers();
      window.addEventListener("pagehide", () => destroyAll());
      document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
          state.mounts.forEach((entry) => {
            if (entry.controller && typeof entry.controller.pause === "function") entry.controller.pause();
          });
          stopExplorer();
        } else {
          state.mounts.forEach((entry) => {
            if (entry.controller && typeof entry.controller.resume === "function") entry.controller.resume();
          });
          syncExplorer();
        }
      });
      if (window.matchMedia) {
        try {
          const query = window.matchMedia("(prefers-reduced-motion: reduce)");
          const apply = () => {
            state.reducedMotion = query.matches;
            state.mounts.forEach((entry) => {
              if (!entry.controller) return;
              if (state.reducedMotion) entry.controller.pause();
              else entry.controller.resume();
            });
            if (state.reducedMotion) stopExplorer();
            else syncExplorer();
            syncControls();
          };
          apply();
          if (typeof query.addEventListener === "function") query.addEventListener("change", apply);
          else if (typeof query.addListener === "function") query.addListener(apply);
        } catch (_) {
          /* no media query support: motion stays as configured */
        }
      }
    }
  }

  async function mount() {
    if (typeof document === "undefined") return null;
    if (state.mounted) return api;
    state.reducedMotion = prefersReducedMotion();
    readPrefs();
    // The stored preference is not rewritten when the device asks for reduced
    // motion: exploreAllowed() gates the running loop, so exploration can
    // resume if the preference later returns to normal.
    bindControls();
    syncControls();
    state.mounted = true;
    // Only the floating companion is the Bible Strong avatar. The sidebar
    // card keeps its original in-house character, painted by companion.js.
    // The workspace changes as the operator works; re-measure only then, and
    // never during a drag.
    ensureObservers();
    if (state.prefs.visible) {
      await mountAvatar("float", byId("novaAvatarFloatMount"), { size: avatarSize(), state: state.appState });
      placeCompanion({ anchor: state.prefs.pos || undefined });
      settlePlacement();
      syncExplorer();
    }
    return api;
  }

  const api = {
    mount,
    unmount: destroyAll,
    importFile,
    clearImported,
    onAppState,
    setState: (name) => onAppState(name, ""),
    state: () => state.appState,
    describeState,
    say,
    exploreStep,
    destinations,
    setVisible,
    setAutoExplore,
    setPaused,
    setFrequency,
    setAutoPosition,
    placeCompanion,
    resetPosition,
    startExplorer,
    stopExplorer,
    lookAtElement,
    prefs: () => ({ ...state.prefs }),
    definition: () => ({
      loaded: Boolean(state.definition),
      source: state.definitionSource,
      name: state.definition && state.definition.name ? state.definition.name : "",
      error: state.definitionError ? state.definitionError.message : "",
    }),
    mounts: () => Array.from(state.mounts.keys()),
    mapping: NOVA_STATE_MAP,
    requiredEvents: NOVA_REQUIRED_EVENTS,
    faces: NOVA_FACES,
    runtimePackage: RUNTIME_PACKAGE,
    corePackage: CORE_PACKAGE,
    definitionUrl: DEFINITION_URL,
  };

  if (typeof window !== "undefined") {
    window.NovaAvatarLab = api;
    // This is a deferred classic script: the markup above is already parsed, so
    // the mounts can be created straight away. A failure is reported inside the
    // stage/float by mount() itself, never by throwing into the page.
    const boot = () => {
      api.mount().catch(() => { /* mount() renders its own honest failure */ });
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot, { once: true });
    else boot();
  }
})();
