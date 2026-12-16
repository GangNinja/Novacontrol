/* ── Extra 2 — Atrium: an interactive isometric infrastructure twin ─────
 *
 * The Atrium is a real navigation surface, not an illustration. The scene is
 * drawn as one SVG: a lit isometric plate, eleven extruded facilities with a
 * silhouette that follows what each workspace actually does, and the nine
 * documented pipelines with a direction arrow.
 *
 * Facility states are read from the application itself:
 *   /status            runtime, brain, phone bridge, vision, modules, tasks
 *   /novaforge/status  mission readiness and the active session
 * A failed read is reported as ERROR for metered facilities and UNKNOWN for
 * the rest; nothing is filled in with a plausible-looking default. Objects
 * without a metered field say what they open and report UNKNOWN, never an
 * invented "ok".
 *
 * Pipelines animate ONLY while the application's own activity adapter
 * (window.NovaActivity) reports a matching real event source and state. Flows
 * with no activity event stream stay static and the detail panel says why.
 *
 * Every facility and pipeline is keyboard reachable (Tab, Enter/Space to
 * select, arrows to move, Escape to clear) and the detail panel is the only
 * place that navigates, through the sidebar's own nav click.
 */

const ISO_STAGE_W = 1200;
const ISO_STAGE_H = 760;
const ISO_POLL_MS = 20000;
const ISO_FETCH_TIMEOUT_MS = 8000;

/* The only facility states this map may report. UNKNOWN means "the server did
 * not report a field for this workspace", never "probably fine". */
const ISO_FACILITY_STATES = ["ONLINE", "IDLE", "BUSY", "DEGRADED", "OFFLINE", "ERROR", "UNKNOWN"];

/* ONE table: the real workspace each object opens, the bespoke isometric
 * structure that draws it, its position on the 1200×760 plate, and the
 * component, endpoints and dependencies behind it. `live` is true only when a
 * facility state below has a real application field behind it. */
const ISO_OBJECTS = [
  {
    key: "core", label: "Command Center", art: "tower", target: "homePanel", x: 600, y: 402, scale: 1.6,
    blurb: "runtime",
    component: "Command surface · /status",
    purpose: "Previews an action first, runs only the approved command, then renders the result it actually returned.",
    endpoints: ["/command/plan", "/command/execute", "/status"],
    dependsOn: ["system"],
    activityScopes: ["main"],
    live: true
  },
  {
    key: "chat", label: "Chat", art: "pod", target: "chatPanel", x: 300, y: 232,
    blurb: "brain",
    component: "Chat surface · /ask",
    purpose: "Sends one message to the brain and renders the route, intent, summary and data the envelope carries.",
    endpoints: ["/ask", "/models/routing"],
    dependsOn: ["explore"],
    activityScopes: ["main"],
    live: true
  },
  {
    key: "explore", label: "Explore", art: "dish", target: "explorePanel", x: 600, y: 122,
    blurb: "research desk",
    component: "Research desk · /explore",
    purpose: "Runs live web research and reports each search, source read and synthesis step on the activity channel.",
    endpoints: ["/explore", "/explore/trending"],
    dependsOn: [],
    activityScopes: ["explore"],
    live: false
  },
  {
    key: "jarvis", label: "J.A.R.V.I.S", art: "handset", target: "jarvisPanel", x: 900, y: 232,
    blurb: "devices",
    component: "Phone bridge · /phone/status",
    purpose: "Pairs a phone, plans one step and executes it through the bridge; the server reports pairing and state.",
    endpoints: ["/phone/status", "/phone/plan", "/phone/execute"],
    dependsOn: ["core"],
    activityScopes: ["task"],
    live: true
  },
  {
    key: "vision", label: "Vision", art: "lens", target: "visionPanel", x: 900, y: 516,
    blurb: "screen reading",
    component: "Screen vision · /vision/status",
    purpose: "Reads a screen region and proposes a click that only the approved executor may perform.",
    endpoints: ["/vision/status", "/vision/describe", "/vision/click"],
    dependsOn: ["core"],
    activityScopes: ["task"],
    live: true
  },
  {
    key: "novaforge", label: "NovaForge", art: "furnace", target: "novaforgePanel", x: 124, y: 346,
    blurb: "missions",
    component: "Mission control · /novaforge/status",
    purpose: "Runs at most one guarded mission session against an already-open window; readiness and capture are server-reported.",
    endpoints: ["/novaforge/status", "/novaforge/sessions", "/novaforge/observation/frame"],
    dependsOn: ["system"],
    activityScopes: ["task"],
    live: true
  },
  {
    key: "build", label: "Build", art: "workstation", target: "buildPanel", x: 300, y: 516,
    blurb: "code",
    component: "Build surface · model routing",
    purpose: "Scaffolds code with the configured coding model; with no model configured it says scaffold only.",
    endpoints: ["/models/routing/route", "/models/routing/complete"],
    dependsOn: ["chat"],
    activityScopes: ["main"],
    live: true
  },
  {
    key: "learn", label: "Learn", art: "archive", target: "learnPanel", x: 600, y: 620,
    blurb: "knowledge & training",
    component: "Learning loop · /learning/status",
    purpose: "Runs a learning objective, records its evidence and reports the outcome it actually reached.",
    endpoints: ["/learning/status", "/learning/objectives", "/learning/evidence"],
    dependsOn: ["system"],
    activityScopes: ["task"],
    live: false
  },
  {
    key: "system", label: "System", art: "racks", target: "systemPanel", x: 810, y: 688,
    blurb: "modules & tasks",
    component: "Module registry · /status",
    purpose: "Lists the modules this runtime loaded and the tracked tasks they own.",
    endpoints: ["/status", "/tasks"],
    dependsOn: [],
    activityScopes: ["task"],
    live: true
  },
  {
    key: "settings", label: "Settings", art: "vault", target: "settingsPanel", x: 1080, y: 566,
    blurb: "preferences",
    component: "Preferences · /settings",
    purpose: "Stores the runtime defaults every workspace reads on load.",
    endpoints: ["/settings"],
    dependsOn: [],
    activityScopes: [],
    live: false
  },
  {
    key: "cli", label: "CLI", art: "terminal", target: "cliPanel", x: 1080, y: 226,
    blurb: "raw responses",
    component: "Raw response viewer · /ask",
    purpose: "Shows the raw response envelope when a rendered surface hides a field you need.",
    endpoints: ["/ask"],
    dependsOn: ["chat"],
    activityScopes: ["main"],
    live: false
  },
];

/* The nine real flows between those workspaces. `sources` and `states` are
 * NovaActivity's own vocabulary: a flow animates only while a view for one of
 * its scopes reports one of its sources AND one of its states. An empty
 * `sources` list means the application publishes no activity event for that
 * flow — the line stays static and the detail panel says why. */
const ISO_PIPELINES = [
  {
    key: "ask", label: "ask", from: "chat", to: "core", bend: 30,
    detail: "POST /ask returns the route, intent and summary the Command Center renders as its recent result.",
    endpoints: ["/ask", "/events/stream"],
    scopes: ["main"],
    sources: ["local", "intent", "decision", "plan", "context", "task"],
    states: ["thinking", "searching", "planning", "composing", "solving"],
  },
  {
    key: "research", label: "research", from: "explore", to: "chat", bend: -34,
    detail: "Explore streams each research step; the report it produces lands in the conversation.",
    endpoints: ["/explore", "/events/stream"],
    scopes: ["explore"],
    sources: ["explore"],
    states: ["thinking", "searching", "solving", "composing", "recovering"],
  },
  {
    key: "command", label: "command", from: "core", to: "system", bend: 30,
    detail: "An approved command is planned, executed and registered as a tracked task the System panel lists.",
    endpoints: ["/command/plan", "/command/execute", "/tasks"],
    scopes: ["task"],
    sources: ["command"],
    states: ["planning", "working", "waiting", "solving"],
  },
  {
    key: "verify", label: "verify", from: "system", to: "core", bend: -34,
    detail: "Tool, verification and recovery frames from a task run report back into the result the Command Center shows.",
    endpoints: ["/tasks", "/events/stream"],
    scopes: ["task"],
    sources: ["tool", "verification", "recovery", "task"],
    states: ["working", "solving", "recovering", "error"],
  },
  {
    key: "learning", label: "learning", from: "learn", to: "system", bend: 26,
    detail: "A learning objective records evidence when it finishes; the task view keeps the run's record.",
    endpoints: ["/learning/objectives/{id}/run", "/learning/evidence"],
    scopes: ["task"],
    sources: ["learn", "goal"],
    states: ["working", "solving", "completed"],
  },
  {
    key: "forge", label: "forge", from: "novaforge", to: "system", bend: -26,
    detail: "NovaForge session and capture state is polled from the server. No activity event stream exists for it, so this line stays static.",
    endpoints: ["/novaforge/status", "/novaforge/sessions"],
    scopes: [],
    sources: [],
    states: [],
  },
  {
    key: "vision", label: "vision", from: "vision", to: "core", bend: 34,
    detail: "Vision reports its provider and OCR state; a described click routes through the approved executor. It publishes no activity event, so this line stays static.",
    endpoints: ["/vision/status", "/vision/describe", "/vision/click"],
    scopes: [],
    sources: [],
    states: [],
  },
  {
    key: "phone", label: "phone", from: "jarvis", to: "core", bend: -34,
    detail: "The phone bridge reports pairing and executes one approved step. It publishes no activity event, so this line stays static.",
    endpoints: ["/phone/status", "/phone/plan", "/phone/execute"],
    scopes: [],
    sources: [],
    states: [],
  },
  {
    key: "models", label: "models", from: "build", to: "chat", bend: 38,
    detail: "Build and Chat call the same routed model and policy; the configuration is read from the server rather than streamed, so this line stays static.",
    endpoints: ["/models/routing/route", "/models/routing/complete", "/models/routing/policy"],
    scopes: [],
    sources: [],
    states: [],
  },
];

const isoRuntime = {
  panel: null,
  active: false,
  built: false,
  bound: false,
  poll: null,
  refreshing: false,
  selected: "",
  selectedPipeline: "",
  status: null,
  novaforge: null,
  statusError: "",
  novaforgeError: "",
  buttons: {},
  flows: {},
  activity: {},
  activityUnsubscribe: null,
};

/* ── Small, defensive readers ───────────────────────────────────────────
 * A status surface must never throw because one optional subsystem is absent,
 * and it must never turn "not reported" into a zero. */

function isoApp(status) {
  return status && typeof status === "object" && status.app && typeof status.app === "object" ? status.app : null;
}

function isoText(value, fallback) {
  return typeof value === "string" && value.trim() ? value.trim() : fallback;
}

function isoCount(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function isoHumanize(value) {
  return isoText(value, "unknown").replace(/_/g, " ");
}

function isoErrorText(error) {
  if (!error) return "unknown error";
  if (error.name === "AbortError") return "request timed out";
  return String(error.message || error);
}

function isoUnavailable(text) {
  return { text: text || "status unavailable", tone: "warn", state: "UNKNOWN", live: true };
}

/* The facility state behind a badge. Only reported fields move a facility off
 * UNKNOWN; a status read that failed is ERROR for metered workspaces and
 * UNKNOWN for the ones with no metered field at all. */
function isoFacilityState(object, status, novaforge, options = {}) {
  if (options.error) return object.live ? "ERROR" : "UNKNOWN";
  const app = isoApp(status);
  switch (object.key) {
    case "core": {
      if (!app || typeof app.runtime_started !== "boolean") return "UNKNOWN";
      return app.runtime_started ? "ONLINE" : "OFFLINE";
    }
    case "chat": {
      if (!app || !app.brain || typeof app.brain !== "object") return "UNKNOWN";
      const brain = app.brain;
      const mode = isoText(brain.effective_mode, isoText(brain.mode, ""));
      if (brain.model_configured === true) return "ONLINE";
      if (mode === "scratch") return "ONLINE";
      return mode ? "DEGRADED" : "UNKNOWN";
    }
    case "jarvis": {
      if (!app || !app.phone_bridge || typeof app.phone_bridge !== "object") return "UNKNOWN";
      const bridge = app.phone_bridge;
      const devices = Array.isArray(bridge.devices) ? bridge.devices.length : null;
      if (devices !== null && devices > 0) return "ONLINE";
      if (bridge.state === "no_device") return "IDLE";
      if (bridge.available === true) return "ONLINE";
      return "OFFLINE";
    }
    case "vision": {
      if (!app || !app.vision_pipeline || typeof app.vision_pipeline !== "object") return "UNKNOWN";
      const pipeline = app.vision_pipeline;
      const provider = pipeline.provider || {};
      const ocr = pipeline.ocr || {};
      if (provider.available === true) return "ONLINE";
      if (ocr.available === true) return "DEGRADED";
      return "OFFLINE";
    }
    case "novaforge": {
      if (options.novaforgeError) return "ERROR";
      if (!novaforge || !novaforge.status || typeof novaforge.status !== "object") return "UNKNOWN";
      const forge = novaforge.status;
      if (isoText(forge.active_session, "")) return "BUSY";
      if (forge.capture_supported === true) return "ONLINE";
      if (forge.capture_supported === false) return "DEGRADED";
      return "UNKNOWN";
    }
    case "build": {
      if (!app || !app.brain || typeof app.brain !== "object") return "UNKNOWN";
      return app.brain.model_configured === true ? "ONLINE" : "IDLE";
    }
    case "system": {
      if (!app || !Array.isArray(app.modules)) return "UNKNOWN";
      return "ONLINE";
    }
    default:
      return "UNKNOWN";
  }
}

/* One badge per object, derived only from fields the application reported.
 * This is pure so the phase tests can drive it with real payload shapes. */
function isoBadge(object, status, novaforge, options = {}) {
  const state = isoFacilityState(object, status, novaforge, options);
  if (options.error) {
    return object.live
      ? { text: "status unavailable", tone: "error", state, live: true }
      : { text: object.blurb, tone: "idle", state, live: false };
  }
  const app = isoApp(status);
  switch (object.key) {
    case "core": {
      if (!app || typeof app.runtime_started !== "boolean") return isoUnavailable("runtime state unavailable");
      const modules = Array.isArray(app.modules) ? app.modules.length : null;
      return {
        text: app.runtime_started
          ? `runtime online${modules === null ? "" : ` · ${modules} modules`}`
          : "runtime stopped",
        tone: app.runtime_started ? "ok" : "warn",
        state,
        live: true,
      };
    }
    case "chat": {
      if (!app || !app.brain || typeof app.brain !== "object") return isoUnavailable("brain unavailable");
      const brain = app.brain;
      const mode = isoText(brain.effective_mode, isoText(brain.mode, "unknown"));
      const configured = brain.model_configured === true;
      return {
        text: configured
          ? `${mode} brain`
          : mode === "scratch"
            ? "scratch brain · no model"
            : `${mode} brain · no model`,
        tone: configured || mode === "scratch" ? "ok" : "warn",
        state,
        live: true,
      };
    }
    case "jarvis": {
      if (!app || !app.phone_bridge || typeof app.phone_bridge !== "object") return isoUnavailable("bridge unavailable");
      const bridge = app.phone_bridge;
      const devices = Array.isArray(bridge.devices) ? bridge.devices.length : null;
      let text;
      if (devices !== null && devices > 0) {
        text = `${isoHumanize(bridge.state)} · ${devices} device${devices === 1 ? "" : "s"}`;
      } else if (bridge.state === "no_device") {
        text = "no device paired";
      } else {
        text = isoHumanize(bridge.state);
      }
      return { text, tone: bridge.available === true ? "ok" : "warn", state, live: true };
    }
    case "vision": {
      if (!app || !app.vision_pipeline || typeof app.vision_pipeline !== "object") return isoUnavailable("vision unavailable");
      const pipeline = app.vision_pipeline;
      const provider = pipeline.provider || {};
      const ocr = pipeline.ocr || {};
      if (provider.available === true) {
        return { text: `vision · ${isoText(provider.name, "provider")}`, tone: "ok", state, live: true };
      }
      if (ocr.available === true) return { text: "OCR only", tone: "warn", state, live: true };
      return { text: "vision unavailable", tone: "warn", state, live: true };
    }
    case "novaforge": {
      if (options.novaforgeError) return { text: "status unavailable", tone: "error", state, live: true };
      if (!novaforge || !novaforge.status || typeof novaforge.status !== "object") {
        return isoUnavailable("status unavailable");
      }
      const forge = novaforge.status;
      if (isoText(forge.active_session, "")) return { text: "mission running", tone: "ok", state, live: true };
      if (forge.capture_supported === true) return { text: "ready · capture", tone: "ok", state, live: true };
      if (forge.capture_supported === false) return { text: "capture unavailable", tone: "warn", state, live: true };
      return isoUnavailable("status unavailable");
    }
    case "build": {
      if (!app || !app.brain || typeof app.brain !== "object") return isoUnavailable("model state unavailable");
      const brain = app.brain;
      if (brain.model_configured === true) {
        return {
          text: `coding model · ${isoText(brain.model, isoText(brain.provider, "model"))}`,
          tone: "ok",
          state,
          live: true,
        };
      }
      return { text: "scaffold only", tone: "warn", state, live: true };
    }
    case "system": {
      if (!app || !Array.isArray(app.modules)) return isoUnavailable("state unavailable");
      const tasks = isoCount(app.tracked_tasks);
      return {
        text: `${app.modules.length} modules${tasks === null ? "" : ` · ${tasks} tasks`}`,
        tone: "ok",
        state,
        live: true,
      };
    }
    default:
      // No live field backs this object, so it states what it opens.
      return { text: object.blurb, tone: "idle", state, live: false };
  }
}

/* ── Isometric drawing kit ─────────────────────────────────────────────── */

const ISO_COS = 0.866;

function isoSvg(tag, className) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  if (className) node.setAttribute("class", className);
  return node;
}

function isoPoint(u, v, z) {
  return { x: (u - v) * ISO_COS, y: (u + v) * 0.5 - (z || 0) };
}

function isoPts(points) {
  return points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
}

function isoPoly(points, className) {
  const node = isoSvg("polygon", className);
  node.setAttribute("points", isoPts(points));
  return node;
}

function isoLine(a, b, className) {
  const node = isoSvg("line", className);
  node.setAttribute("x1", a.x.toFixed(1));
  node.setAttribute("y1", a.y.toFixed(1));
  node.setAttribute("x2", b.x.toFixed(1));
  node.setAttribute("y2", b.y.toFixed(1));
  return node;
}

/* One extruded volume. `x`/`y` are its back corner on the ground plane, `z`
 * its base height, `w`/`d` its footprint and `h` its height. The three visible
 * faces get their own class so lighting stays consistent across every
 * building. */
function isoBox(parent, opts) {
  const { x = 0, y = 0, z = 0, w = 20, d = 20, h = 20, className = "" } = opts;
  const top = [
    isoPoint(x, y, z + h),
    isoPoint(x + w, y, z + h),
    isoPoint(x + w, y + d, z + h),
    isoPoint(x, y + d, z + h),
  ];
  const right = [
    isoPoint(x + w, y, z + h),
    isoPoint(x + w, y + d, z + h),
    isoPoint(x + w, y + d, z),
    isoPoint(x + w, y, z),
  ];
  const front = [
    isoPoint(x, y + d, z + h),
    isoPoint(x + w, y + d, z + h),
    isoPoint(x + w, y + d, z),
    isoPoint(x, y + d, z),
  ];
  const group = isoSvg("g", `iso-vol ${className}`.trim());
  group.appendChild(isoPoly(right, "iso-face iso-face--right"));
  group.appendChild(isoPoly(front, "iso-face iso-face--front"));
  group.appendChild(isoPoly(top, "iso-face iso-face--top"));
  parent.appendChild(group);
  return group;
}

function isoFace(parent, points, className) {
  const node = isoPoly(points, `iso-face ${className}`);
  parent.appendChild(node);
  return node;
}

/* The small platform every facility stands on. Kept consistent so the plate
 * reads as one engineered surface rather than loose icons. */
function isoPlatform(parent, size, accentClass) {
  const half = size / 2;
  const plate = isoSvg("g", `iso-platform ${accentClass || ""}`.trim());
  isoFace(plate, [
    isoPoint(-half, -half, 7),
    isoPoint(half, -half, 7),
    isoPoint(half, half, 7),
    isoPoint(-half, half, 7),
  ], "iso-face--plate-top");
  isoFace(plate, [
    isoPoint(half, -half, 7),
    isoPoint(half, half, 7),
    isoPoint(half, half, 0),
    isoPoint(half, -half, 0),
  ], "iso-face--plate-side");
  isoFace(plate, [
    isoPoint(-half, half, 7),
    isoPoint(half, half, 7),
    isoPoint(half, half, 0),
    isoPoint(-half, half, 0),
  ], "iso-face--plate-front");
  const edge = isoSvg("polygon", "iso-platform-edge");
  edge.setAttribute("points", isoPts([
    isoPoint(-half, -half, 7),
    isoPoint(half, -half, 7),
    isoPoint(half, half, 7),
    isoPoint(-half, half, 7),
  ]));
  plate.appendChild(edge);
  parent.appendChild(plate);
  return plate;
}

function isoGlow(parent, at, radius, className) {
  const node = isoSvg("circle", className || "iso-art-glow");
  node.setAttribute("cx", at.x.toFixed(1));
  node.setAttribute("cy", at.y.toFixed(1));
  node.setAttribute("r", String(radius));
  parent.appendChild(node);
  return node;
}

function isoLabelLines(parent, lines, at) {
  lines.forEach((line, index) => {
    const node = isoSvg("line", "iso-art-detail");
    node.setAttribute("x1", (at.x + line.x).toFixed(1));
    node.setAttribute("y1", (at.y + line.y).toFixed(1));
    node.setAttribute("x2", (at.x + line.x + line.w).toFixed(1));
    node.setAttribute("y2", (at.y + line.y).toFixed(1));
    parent.appendChild(node);
  });
}

/* ── The eleven bespoke structures ─────────────────────────────────────
 * Each `art` name maps to a silhouette chosen from what the workspace does:
 * a command tower, a conversation pod, a research dish, a handset, a camera
 * lens, a forge, a workstation, an archive, racks, a vault and a terminal. */
function isoArtFor(key) {
  switch (key) {
    case "core": {
      return (g) => {
        isoBox(g, { x: -22, y: -22, z: 7, w: 44, d: 44, h: 11, className: "iso-vol--plinth" });
        isoBox(g, { x: -16, y: -16, z: 18, w: 32, d: 32, h: 54, className: "iso-vol--shell" });
        isoBox(g, { x: -10, y: -10, z: 72, w: 20, d: 20, h: 26, className: "iso-vol--shell" });
        const crown = isoPoint(0, 0, 100);
        const ring = isoSvg("ellipse", "iso-core-ring");
        ring.setAttribute("cx", crown.x.toFixed(1));
        ring.setAttribute("cy", crown.y.toFixed(1));
        ring.setAttribute("rx", "21");
        ring.setAttribute("ry", "8");
        g.appendChild(ring);
        const ring2 = isoSvg("ellipse", "iso-core-ring iso-core-ring--b");
        ring2.setAttribute("cx", crown.x.toFixed(1));
        ring2.setAttribute("cy", crown.y.toFixed(1));
        ring2.setAttribute("rx", "13");
        ring2.setAttribute("ry", "5");
        g.appendChild(ring2);
        isoGlow(g, isoPoint(0, 0, 112), 12, "iso-core-beacon");
        const beacon = isoSvg("circle", "iso-core-dot");
        beacon.setAttribute("cx", crown.x.toFixed(1));
        beacon.setAttribute("cy", (crown.y - 12).toFixed(1));
        beacon.setAttribute("r", "2.6");
        g.appendChild(beacon);
        isoLabelLines(g, [
          { x: -12, y: 0, w: 7 },
          { x: -12, y: 6, w: 10 },
          { x: -12, y: 12, w: 5 },
        ], isoPoint(0, -15.5, 42));
        return g;
      };
    }
    case "chat": {
      return (g) => {
        isoBox(g, { x: -22, y: -18, z: 7, w: 44, d: 36, h: 26, className: "iso-vol--shell" });
        isoBox(g, { x: -16, y: -12, z: 33, w: 32, d: 24, h: 8, className: "iso-vol--deck" });
        const dome = isoSvg("ellipse", "iso-pod-dome");
        const at = isoPoint(0, 0, 41);
        dome.setAttribute("cx", at.x.toFixed(1));
        dome.setAttribute("cy", at.y.toFixed(1));
        dome.setAttribute("rx", "15");
        dome.setAttribute("ry", "6.5");
        g.appendChild(dome);
        const mast = isoLine(isoPoint(0, 0, 44), isoPoint(0, 0, 66), "iso-antenna");
        g.appendChild(mast);
        isoGlow(g, isoPoint(0, 0, 66), 6, "iso-antenna-tip");
        const bubbleA = isoSvg("rect", "iso-chat-bubble");
        bubbleA.setAttribute("x", "16");
        bubbleA.setAttribute("y", "-64");
        bubbleA.setAttribute("width", "20");
        bubbleA.setAttribute("height", "11");
        bubbleA.setAttribute("rx", "5");
        g.appendChild(bubbleA);
        const bubbleB = isoSvg("rect", "iso-chat-bubble iso-chat-bubble--b");
        bubbleB.setAttribute("x", "24");
        bubbleB.setAttribute("y", "-50");
        bubbleB.setAttribute("width", "14");
        bubbleB.setAttribute("height", "9");
        bubbleB.setAttribute("rx", "4.5");
        g.appendChild(bubbleB);
        const screen = isoPoint(0, 18.5, 24);
        isoGlow(g, screen, 9, "iso-screen-glow");
        return g;
      };
    }
    case "explore": {
      return (g) => {
        isoBox(g, { x: -13, y: -13, z: 7, w: 26, d: 26, h: 14, className: "iso-vol--plinth" });
        isoBox(g, { x: -5, y: -5, z: 21, w: 10, d: 10, h: 16, className: "iso-vol--shell" });
        const dishGroup = isoSvg("g", "iso-dish");
        const at = isoPoint(0, 0, 40);
        dishGroup.setAttribute("transform", `translate(${at.x.toFixed(1)} ${at.y.toFixed(1)}) rotate(-26)`);
        const dish = isoSvg("ellipse", "iso-dish-face");
        dish.setAttribute("cx", "0");
        dish.setAttribute("cy", "0");
        dish.setAttribute("rx", "27");
        dish.setAttribute("ry", "10.5");
        dishGroup.appendChild(dish);
        const inner = isoSvg("ellipse", "iso-dish-inner");
        inner.setAttribute("cx", "0");
        inner.setAttribute("cy", "0");
        inner.setAttribute("rx", "18");
        inner.setAttribute("ry", "6.5");
        dishGroup.appendChild(inner);
        const feed = isoSvg("line", "iso-dish-feed");
        feed.setAttribute("x1", "0");
        feed.setAttribute("y1", "0");
        feed.setAttribute("x2", "0");
        feed.setAttribute("y2", "-16");
        dishGroup.appendChild(feed);
        const feedTip = isoSvg("circle", "iso-dish-tip");
        feedTip.setAttribute("cx", "0");
        feedTip.setAttribute("cy", "-17");
        feedTip.setAttribute("r", "2.4");
        dishGroup.appendChild(feedTip);
        g.appendChild(dishGroup);
        isoGlow(g, at, 22, "iso-dish-glow");
        return g;
      };
    }
    case "jarvis": {
      return (g) => {
        isoBox(g, { x: -14, y: -12, z: 7, w: 28, d: 24, h: 6, className: "iso-vol--plinth" });
        isoBox(g, { x: -8, y: -3, z: 13, w: 16, d: 6, h: 52, className: "iso-vol--shell iso-vol--handset" });
        const screen = isoSvg("polygon", "iso-handset-screen");
        screen.setAttribute("points", isoPts([
          isoPoint(-5.4, 3.2, 58),
          isoPoint(5.4, 3.2, 58),
          isoPoint(5.4, 3.2, 22),
          isoPoint(-5.4, 3.2, 22),
        ]));
        g.appendChild(screen);
        [0, 1, 2].forEach((index) => {
          const arc = isoSvg("path", "iso-signal");
          arc.setAttribute("d", `M ${30 + index * 7} ${-58 + index * 3} q ${10 + index * 4} ${6 + index * 2} 0 ${12 + index * 4}`);
          g.appendChild(arc);
        });
        isoGlow(g, isoPoint(0, 0, 70), 8, "iso-signal-glow");
        return g;
      };
    }
    case "vision": {
      return (g) => {
        isoBox(g, { x: -18, y: -16, z: 7, w: 36, d: 32, h: 18, className: "iso-vol--shell" });
        const at = isoPoint(0, 16, 18);
        const barrel = isoSvg("ellipse", "iso-lens-barrel");
        barrel.setAttribute("cx", at.x.toFixed(1));
        barrel.setAttribute("cy", at.y.toFixed(1));
        barrel.setAttribute("rx", "15");
        barrel.setAttribute("ry", "15");
        g.appendChild(barrel);
        const iris = isoSvg("circle", "iso-lens-iris");
        iris.setAttribute("cx", at.x.toFixed(1));
        iris.setAttribute("cy", at.y.toFixed(1));
        iris.setAttribute("r", "8.5");
        g.appendChild(iris);
        const pupil = isoSvg("circle", "iso-lens-pupil");
        pupil.setAttribute("cx", at.x.toFixed(1));
        pupil.setAttribute("cy", at.y.toFixed(1));
        pupil.setAttribute("r", "3.4");
        g.appendChild(pupil);
        const shine = isoSvg("circle", "iso-lens-shine");
        shine.setAttribute("cx", (at.x - 3).toFixed(1));
        shine.setAttribute("cy", (at.y - 3).toFixed(1));
        shine.setAttribute("r", "1.5");
        g.appendChild(shine);
        isoGlow(g, at, 20, "iso-lens-glow");
        isoBox(g, { x: -12, y: -12, z: 25, w: 24, d: 18, h: 6, className: "iso-vol--deck" });
        return g;
      };
    }
    case "novaforge": {
      return (g) => {
        isoBox(g, { x: -22, y: -18, z: 7, w: 44, d: 34, h: 26, className: "iso-vol--shell" });
        isoBox(g, { x: -16, y: -10, z: 33, w: 15, d: 13, h: 30, className: "iso-vol--chimney" });
        isoBox(g, { x: 2, y: -13, z: 33, w: 15, d: 13, h: 18, className: "iso-vol--shell" });
        const mouth = isoSvg("polygon", "iso-forge-mouth");
        mouth.setAttribute("points", isoPts([
          isoPoint(-12, 16.1, 24),
          isoPoint(0, 16.1, 24),
          isoPoint(0, 16.1, 12),
          isoPoint(-12, 16.1, 12),
        ]));
        g.appendChild(mouth);
        isoGlow(g, isoPoint(-6, 16, 18), 13, "iso-forge-glow");
        const vent = isoSvg("ellipse", "iso-forge-vent");
        const ventAt = isoPoint(-8.5, -10, 63);
        vent.setAttribute("cx", ventAt.x.toFixed(1));
        vent.setAttribute("cy", ventAt.y.toFixed(1));
        vent.setAttribute("rx", "8");
        vent.setAttribute("ry", "3");
        g.appendChild(vent);
        return g;
      };
    }
    case "build": {
      return (g) => {
        isoBox(g, { x: -24, y: -16, z: 7, w: 48, d: 32, h: 5, className: "iso-vol--deck" });
        const screen = isoSvg("polygon", "iso-screen");
        screen.setAttribute("points", isoPts([
          isoPoint(-20, -14, 10),
          isoPoint(20, -14, 10),
          isoPoint(20, -14, 48),
          isoPoint(-20, -14, 48),
        ]));
        g.appendChild(screen);
        const back = isoSvg("polygon", "iso-screen-back");
        back.setAttribute("points", isoPts([
          isoPoint(-20, -14, 48),
          isoPoint(20, -14, 48),
          isoPoint(20, -14, 10),
          isoPoint(-20, -14, 10),
        ]));
        g.appendChild(back);
        isoLabelLines(g, [
          { x: -14, y: -2, w: 16 },
          { x: -14, y: -8, w: 22 },
          { x: -14, y: -14, w: 12 },
        ], isoPoint(0, -13.6, 42));
        isoGlow(g, isoPoint(0, -13.6, 30), 18, "iso-screen-glow");
        return g;
      };
    }
    case "learn": {
      return (g) => {
        isoBox(g, { x: -19, y: -15, z: 7, w: 38, d: 30, h: 4, className: "iso-vol--deck" });
        isoBox(g, { x: -16, y: -13, z: 11, w: 32, d: 24, h: 6, className: "iso-vol--book" });
        isoBox(g, { x: -14, y: -11, z: 17, w: 28, d: 20, h: 5, className: "iso-vol--book iso-vol--book-b" });
        isoBox(g, { x: -11, y: -9, z: 22, w: 22, d: 15, h: 5, className: "iso-vol--book iso-vol--book-c" });
        const pageAt = isoPoint(0, 0, 38);
        const page = isoSvg("polygon", "iso-page");
        page.setAttribute("points", isoPts([
          { x: pageAt.x - 13, y: pageAt.y },
          { x: pageAt.x, y: pageAt.y + 5 },
          { x: pageAt.x + 13, y: pageAt.y },
          { x: pageAt.x, y: pageAt.y - 5 },
        ]));
        g.appendChild(page);
        isoGlow(g, pageAt, 14, "iso-page-glow");
        return g;
      };
    }
    case "system": {
      return (g) => {
        isoBox(g, { x: -26, y: -16, z: 7, w: 52, d: 32, h: 4, className: "iso-vol--deck" });
        [-17, 0, 17].forEach((offset, index) => {
          isoBox(g, { x: offset - 7, y: -11, z: 11, w: 14, d: 22, h: 34 + index * 4, className: "iso-vol--rack" });
          const led = isoSvg("circle", "iso-rack-led");
          const at = isoPoint(offset, 11.2, 30 + index * 4);
          led.setAttribute("cx", at.x.toFixed(1));
          led.setAttribute("cy", at.y.toFixed(1));
          led.setAttribute("r", "1.6");
          g.appendChild(led);
        });
        isoGlow(g, isoPoint(0, 0, 34), 24, "iso-rack-glow");
        return g;
      };
    }
    case "settings": {
      return (g) => {
        isoBox(g, { x: -22, y: -18, z: 7, w: 44, d: 34, h: 30, className: "iso-vol--shell" });
        isoBox(g, { x: -18, y: -14, z: 37, w: 36, d: 27, h: 5, className: "iso-vol--deck" });
        const at = isoPoint(0, 16, 20);
        const door = isoSvg("circle", "iso-vault-door");
        door.setAttribute("cx", at.x.toFixed(1));
        door.setAttribute("cy", at.y.toFixed(1));
        door.setAttribute("r", "11");
        g.appendChild(door);
        const hub = isoSvg("circle", "iso-vault-hub");
        hub.setAttribute("cx", at.x.toFixed(1));
        hub.setAttribute("cy", at.y.toFixed(1));
        hub.setAttribute("r", "3");
        g.appendChild(hub);
        [0, 45, 90, 135].forEach((angle) => {
          const rad = (angle * Math.PI) / 180;
          const spoke = isoSvg("line", "iso-vault-spoke");
          spoke.setAttribute("x1", at.x.toFixed(1));
          spoke.setAttribute("y1", at.y.toFixed(1));
          spoke.setAttribute("x2", (at.x + Math.cos(rad) * 9).toFixed(1));
          spoke.setAttribute("y2", (at.y + Math.sin(rad) * 9).toFixed(1));
          g.appendChild(spoke);
        });
        return g;
      };
    }
    default: {
      return (g) => {
        isoBox(g, { x: -12, y: -10, z: 7, w: 24, d: 20, h: 5, className: "iso-vol--deck" });
        isoBox(g, { x: -6, y: 8, z: 12, w: 12, d: 3, h: 8, className: "iso-vol--plinth" });
        isoBox(g, { x: -19, y: -6, z: 20, w: 38, d: 4, h: 26, className: "iso-vol--shell" });
        isoLabelLines(g, [
          { x: -13, y: -6, w: 18 },
          { x: -13, y: -12, w: 12 },
        ], isoPoint(0, 6, 40));
        isoGlow(g, isoPoint(0, 6, 32), 15, "iso-screen-glow");
        return g;
      };
    }
  };
}

function isoBuildArt(object) {
  const group = isoSvg("g", "iso-art-body");
  isoArtFor(object.key)(group);
  return group;
}

/* ── Scene ───────────────────────────────────────────────────────────── */

function isoCurve(from, to, bend) {
  const a = { x: from.x, y: from.y - 58 };
  const b = { x: to.x, y: to.y - 58 };
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length = Math.hypot(dx, dy) || 1;
  const mx = (a.x + b.x) / 2 + (-dy / length) * bend;
  const my = (a.y + b.y) / 2 + (dx / length) * bend;
  return {
    path: `M ${a.x.toFixed(1)} ${a.y.toFixed(1)} Q ${mx.toFixed(1)} ${my.toFixed(1)} ${b.x.toFixed(1)} ${b.y.toFixed(1)}`,
    labelX: (a.x + 2 * mx + b.x) / 4,
    labelY: (a.y + 2 * my + b.y) / 4,
  };
}

function isoObjectByKey(key) {
  return ISO_OBJECTS.find((object) => object.key === key) || null;
}

function isoPipelineByKey(key) {
  return ISO_PIPELINES.find((pipeline) => pipeline.key === key) || null;
}

function isoBuildDefs(svg) {
  const defs = isoSvg("defs");
  const glow = isoSvg("filter", "iso-glow-filter");
  glow.setAttribute("id", "isoGlow");
  glow.setAttribute("x", "-60%");
  glow.setAttribute("y", "-60%");
  glow.setAttribute("width", "220%");
  glow.setAttribute("height", "220%");
  const blur = isoSvg("feGaussianBlur");
  blur.setAttribute("stdDeviation", "3.2");
  blur.setAttribute("result", "blur");
  glow.appendChild(blur);
  const merge = isoSvg("feMerge");
  ["blur", "SourceGraphic"].forEach((input) => {
    const node = isoSvg("feMergeNode");
    node.setAttribute("in", input);
    merge.appendChild(node);
  });
  glow.appendChild(merge);
  defs.appendChild(glow);

  const arrow = isoSvg("marker", "iso-arrow");
  arrow.setAttribute("id", "isoArrow");
  arrow.setAttribute("viewBox", "0 0 10 10");
  arrow.setAttribute("refX", "7");
  arrow.setAttribute("refY", "5");
  arrow.setAttribute("markerWidth", "5");
  arrow.setAttribute("markerHeight", "5");
  arrow.setAttribute("orient", "auto-start-reverse");
  const arrowPath = isoSvg("path", "iso-arrow-path");
  arrowPath.setAttribute("d", "M 0 0 L 10 5 L 0 10 z");
  arrow.appendChild(arrowPath);
  defs.appendChild(arrow);

  const clip = isoSvg("clipPath", "");
  clip.setAttribute("id", "isoPlateClip");
  const clipPoly = isoSvg("polygon");
  clipPoly.setAttribute("points", isoPts([
    { x: 600, y: 26 }, { x: 1168, y: 380 }, { x: 600, y: 734 }, { x: 32, y: 380 },
  ]));
  clip.appendChild(clipPoly);
  defs.appendChild(clip);
  svg.appendChild(defs);
}

function isoBuildGround(svg) {
  const group = isoSvg("g", "iso-ground");
  group.appendChild(isoPoly([
    { x: 600, y: 26 }, { x: 1168, y: 380 }, { x: 600, y: 734 }, { x: 32, y: 380 },
  ], "iso-plate"));
  group.appendChild(isoPoly([
    { x: 600, y: 66 }, { x: 1108, y: 380 }, { x: 600, y: 694 }, { x: 92, y: 380 },
  ], "iso-plate-inner"));

  const grid = isoSvg("g", "iso-grid");
  grid.setAttribute("clip-path", "url(#isoPlateClip)");
  for (let i = -420; i <= 420; i += 52) {
    const a = isoPoint(i, -420, 0);
    const b = isoPoint(i, 420, 0);
    grid.appendChild(isoLine(a, b, "iso-grid-line"));
    const c = isoPoint(-420, i, 0);
    const d = isoPoint(420, i, 0);
    grid.appendChild(isoLine(c, d, "iso-grid-line"));
  }
  group.appendChild(grid);

  // Concentric rings around the core, echoing the shared runtime.
  [86, 150, 222].forEach((radius) => {
    const ring = isoSvg("ellipse", "iso-plate-ring");
    ring.setAttribute("cx", "600");
    ring.setAttribute("cy", "372");
    ring.setAttribute("rx", String(radius));
    ring.setAttribute("ry", String(radius * 0.5));
    group.appendChild(ring);
  });

  const edge = isoSvg("polygon", "iso-plate-edge");
  edge.setAttribute("points", isoPts([
    { x: 600, y: 26 }, { x: 1168, y: 380 }, { x: 600, y: 734 }, { x: 32, y: 380 },
  ]));
  group.appendChild(edge);
  svg.appendChild(group);
}

function isoBuildFacility(object) {
  const group = isoSvg("g", object.key === "core" ? "iso-object iso-object-core" : "iso-object");
  group.setAttribute("transform", `translate(${object.x} ${object.y})`);
  group.setAttribute("data-iso-key", object.key);
  group.setAttribute("data-iso-target", object.target);
  group.setAttribute("data-state", "UNKNOWN");
  group.setAttribute("role", "button");
  group.setAttribute("tabindex", "0");
  group.setAttribute("aria-label", `Open ${object.label}`);
  group.setAttribute("aria-pressed", "false");
  group.setAttribute("aria-describedby", `isoState-${object.key}`);

  const scale = object.scale || 1.42;
  const artGroup = isoSvg("g", `iso-building iso-art iso-art--${object.key}`);
  artGroup.setAttribute("transform", `scale(${scale})`);
  const pool = isoSvg("ellipse", "iso-light-pool");
  pool.setAttribute("cx", "0");
  pool.setAttribute("cy", "4");
  pool.setAttribute("rx", String(object.key === "core" ? 58 : 44));
  pool.setAttribute("ry", String(object.key === "core" ? 22 : 17));
  artGroup.appendChild(pool);
  const shadow = isoSvg("ellipse", "iso-shadow");
  shadow.setAttribute("cx", "0");
  shadow.setAttribute("cy", "10");
  shadow.setAttribute("rx", "34");
  shadow.setAttribute("ry", "12");
  artGroup.appendChild(shadow);
  isoPlatform(artGroup, object.key === "core" ? 70 : 58);
  artGroup.appendChild(isoBuildArt(object));
  group.appendChild(artGroup);

  const ring = isoSvg("ellipse", "iso-select-ring");
  ring.setAttribute("cx", "0");
  ring.setAttribute("cy", "6");
  ring.setAttribute("rx", String(object.key === "core" ? 78 : 58));
  ring.setAttribute("ry", String(object.key === "core" ? 30 : 22));
  group.appendChild(ring);

  const label = isoSvg("text", "iso-label");
  label.setAttribute("x", "0");
  label.setAttribute("y", String(object.key === "core" ? 66 : 56));
  label.setAttribute("text-anchor", "middle");
  label.textContent = object.label;
  group.appendChild(label);

  const state = isoSvg("text", "iso-state");
  state.id = `isoState-${object.key}`;
  state.setAttribute("x", "0");
  state.setAttribute("y", String(object.key === "core" ? 84 : 72));
  state.setAttribute("text-anchor", "middle");
  state.setAttribute("data-tone", "idle");
  state.setAttribute("data-state", "UNKNOWN");
  state.setAttribute("data-live", object.live ? "true" : "false");
  state.textContent = object.blurb;
  group.appendChild(state);

  const title = isoSvg("title");
  title.textContent = `${object.label} — ${object.blurb}`;
  group.appendChild(title);

  group.addEventListener("click", (event) => {
    if (event && typeof event.stopPropagation === "function") event.stopPropagation();
    isoSelect(object.key);
  });
  group.addEventListener("keydown", (event) => {
    if (!event) return;
    if (event.key === "Enter" || event.key === " " || event.key === "Spacebar") {
      if (typeof event.preventDefault === "function") event.preventDefault();
      isoSelect(object.key);
    }
  });
  return group;
}

function isoBuildPipeline(pipeline, svg) {
  const from = isoObjectByKey(pipeline.from);
  const to = isoObjectByKey(pipeline.to);
  if (!from || !to) return null;
  const curve = isoCurve(from, to, pipeline.bend || 0);
  const group = isoSvg("g", "iso-flow");
  group.setAttribute("data-pipeline", pipeline.key);
  group.setAttribute("data-from", pipeline.from);
  group.setAttribute("data-to", pipeline.to);
  group.setAttribute("data-active", "false");
  group.setAttribute("role", "button");
  group.setAttribute("tabindex", "0");
  group.setAttribute("aria-label", `${pipeline.label} pipeline, ${from.label} to ${to.label}`);
  const hit = isoSvg("path", "iso-flow-hit");
  hit.setAttribute("d", curve.path);
  const path = isoSvg("path", "iso-flow-path");
  path.setAttribute("d", curve.path);
  path.setAttribute("marker-end", "url(#isoArrow)");
  const labelBg = isoSvg("rect", "iso-flow-label-bg");
  const width = Math.max(34, pipeline.label.length * 6.4 + 14);
  labelBg.setAttribute("x", (curve.labelX - width / 2).toFixed(1));
  labelBg.setAttribute("y", (curve.labelY - 9).toFixed(1));
  labelBg.setAttribute("width", width.toFixed(1));
  labelBg.setAttribute("height", "16");
  labelBg.setAttribute("rx", "8");
  const label = isoSvg("text", "iso-flow-label");
  label.setAttribute("x", curve.labelX.toFixed(1));
  label.setAttribute("y", (curve.labelY + 3.4).toFixed(1));
  label.setAttribute("text-anchor", "middle");
  label.textContent = pipeline.label;
  group.appendChild(hit);
  group.appendChild(path);
  group.appendChild(labelBg);
  group.appendChild(label);
  group.addEventListener("click", (event) => {
    if (event && typeof event.stopPropagation === "function") event.stopPropagation();
    isoSelectPipeline(pipeline.key);
  });
  group.addEventListener("keydown", (event) => {
    if (event && (event.key === "Enter" || event.key === " " || event.key === "Spacebar")) {
      if (typeof event.preventDefault === "function") event.preventDefault();
      isoSelectPipeline(pipeline.key);
    }
  });
  svg.appendChild(group);
  return group;
}

function isoBuildScene() {
  const scene = document.getElementById("isoScene");
  if (!scene) return false;
  if (scene.dataset.isoBuilt === "true") return true;
  scene.dataset.isoBuilt = "true";
  while (scene.firstChild) scene.removeChild(scene.firstChild);

  const svg = isoSvg("svg", "iso-canvas");
  svg.setAttribute("viewBox", `0 0 ${ISO_STAGE_W} ${ISO_STAGE_H}`);
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  isoBuildDefs(svg);
  isoBuildGround(svg);

  const linkLayer = isoSvg("g", "iso-links");
  svg.appendChild(linkLayer);
  ISO_PIPELINES.forEach((pipeline) => {
    const node = isoBuildPipeline(pipeline, linkLayer);
    if (node) isoRuntime.flows[pipeline.key] = node;
  });

  ISO_OBJECTS.forEach((object) => {
    const node = isoBuildFacility(object);
    svg.appendChild(node);
    isoRuntime.buttons[object.key] = node;
  });

  scene.appendChild(svg);
  isoRuntime.built = true;
  isoRenderFlows();
  isoRenderDetail();
  return true;
}

/* ── Narrow-viewport reachability ──────────────────────────────────────
 * The map keeps a readable scale instead of shrinking every label into
 * noise, so a narrow screen pans sideways. These helpers make that a real
 * interaction: the edge fade and hint say the scene continues, and a selected
 * facility is panned into view instead of being selected off-screen. */

function isoScrollHost() {
  return document.getElementById("isoScroll");
}

function isoOverflowState() {
  const scroll = isoScrollHost();
  if (!scroll) return "none";
  const max = Number(scroll.scrollWidth || 0) - Number(scroll.clientWidth || 0);
  const left = Number(scroll.scrollLeft || 0);
  if (max <= 2) return "none";
  if (left <= 1) return "start";
  if (left >= max - 1) return "end";
  return "middle";
}

function isoRenderOverflow() {
  const state = isoOverflowState();
  const map = document.getElementById("isoMap");
  if (map && map.dataset) map.dataset.overflow = state;
  const hint = document.getElementById("isoPanHint");
  if (hint) hint.hidden = state === "none";
  return state;
}

/* Pan the map (never the page) so the chosen facility is inside the visible
 * slice. Silent no-op when the whole map already fits. */
function isoReveal(key) {
  const scroll = isoScrollHost();
  const node = isoRuntime.buttons[key];
  if (!scroll || !node || typeof node.getBoundingClientRect !== "function") return false;
  if (typeof scroll.getBoundingClientRect !== "function") return false;
  const rect = node.getBoundingClientRect();
  const box = scroll.getBoundingClientRect();
  if (!rect || !box || !rect.width || !box.width) return false;
  const max = Math.max(0, Number(scroll.scrollWidth || 0) - Number(scroll.clientWidth || 0));
  if (!max) return false;
  const pad = 24;
  let delta = 0;
  if (rect.left < box.left + pad) delta = rect.left - box.left - pad;
  else if (rect.right > box.right - pad) delta = rect.right - box.right + pad;
  if (!delta) return false;
  const current = Number(scroll.scrollLeft || 0);
  const target = Math.max(0, Math.min(max, current + delta));
  if (target === current) return false;
  const reduced = typeof window !== "undefined" && typeof window.matchMedia === "function"
    && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (typeof scroll.scrollTo === "function") {
    try {
      scroll.scrollTo({ left: target, behavior: reduced ? "auto" : "smooth" });
    } catch (_) {
      scroll.scrollLeft = target;
    }
  } else {
    scroll.scrollLeft = target;
  }
  isoRenderOverflow();
  return true;
}

/* ── Selection and the detail panel ──────────────────────────────────── */

function isoNavFor(target) {
  return document.querySelector(`.nav-item[data-panel="${target}"]`);
}

/* Every object's action is the SAME nav click the sidebar performs. */
function isoNavigate(target) {
  const nav = isoNavFor(target);
  if (!nav) {
    if (typeof showToast === "function") {
      showToast("That workspace is not available in this build.");
    }
    return false;
  }
  nav.click();
  return true;
}

function isoStatusNode(key) {
  return document.getElementById(`isoState-${key}`);
}

function isoActivityView(scope) {
  const stored = isoRuntime.activity[scope];
  if (stored) return stored;
  if (window.NovaActivity && typeof window.NovaActivity.getState === "function") {
    try {
      return window.NovaActivity.getState(scope);
    } catch (_) { /* an adapter that cannot answer is reported as unavailable */ }
  }
  return null;
}

function isoActivityText(object) {
  if (!Array.isArray(object.activityScopes) || !object.activityScopes.length) {
    return "No activity feed for this workspace.";
  }
  const rows = object.activityScopes.map((scope) => {
    const view = isoActivityView(scope);
    if (!view) return `${scope} · activity unavailable`;
    const state = isoText(view.state, "unknown");
    return `${scope} · ${state}`;
  });
  return rows.join(" · ");
}

function isoObjectPipelines(key) {
  return ISO_PIPELINES.filter((pipeline) => pipeline.from === key || pipeline.to === key);
}

function isoFlowActive(pipeline) {
  if (!Array.isArray(pipeline.sources) || !pipeline.sources.length) return false;
  return pipeline.scopes.some((scope) => {
    const view = isoActivityView(scope);
    if (!view) return false;
    if (!pipeline.states.includes(view.state)) return false;
    return pipeline.sources.includes(view.source);
  });
}

function isoRenderFlows() {
  if (!isoRuntime.built) return 0;
  const selected = isoRuntime.selected;
  const selectedPipeline = isoRuntime.selectedPipeline;
  let active = 0;
  ISO_PIPELINES.forEach((pipeline) => {
    const node = isoRuntime.flows[pipeline.key];
    if (!node) return;
    const flowing = isoFlowActive(pipeline);
    const related = Boolean(selected) && (pipeline.from === selected || pipeline.to === selected);
    const focused = selectedPipeline === pipeline.key;
    if (flowing) active += 1;
    node.dataset.active = flowing ? "true" : "false";
    node.dataset.related = related ? "true" : "false";
    node.dataset.selected = focused ? "true" : "false";
    node.classList.toggle("is-active", flowing);
    node.classList.toggle("is-related", related);
    node.classList.toggle("is-selected", focused);
  });
  return active;
}

function isoSelection() {
  const object = isoObjectByKey(isoRuntime.selected);
  if (!object) return null;
  const badge = isoBadge(object, isoRuntime.status, isoRuntime.novaforge, {
    error: isoRuntime.statusError,
    novaforgeError: isoRuntime.novaforgeError,
  });
  return {
    key: object.key,
    label: object.label,
    target: object.target,
    state: badge.state,
    text: badge.text,
    detail: object.purpose,
    component: object.component,
    endpoints: object.endpoints.slice(),
    dependsOn: object.dependsOn.map((key) => (isoObjectByKey(key) || { label: key }).label),
    pipelines: isoObjectPipelines(object.key).map((pipeline) => pipeline.label),
    activity: isoActivityText(object),
  };
}

function isoPipelineSelection() {
  const pipeline = isoPipelineByKey(isoRuntime.selectedPipeline);
  if (!pipeline) return null;
  const from = isoObjectByKey(pipeline.from);
  const to = isoObjectByKey(pipeline.to);
  const active = isoFlowActive(pipeline);
  return {
    key: pipeline.key,
    label: `${pipeline.label} pipeline`,
    state: active ? "ACTIVE" : pipeline.sources.length ? "IDLE" : "STATIC",
    text: active
      ? "A matching activity event is live right now."
      : pipeline.sources.length
        ? "Registered and ready; no matching activity event right now."
        : "No activity event stream exists for this pipeline.",
    detail: pipeline.detail,
    component: `${from ? from.label : pipeline.from} → ${to ? to.label : pipeline.to}`,
    endpoints: pipeline.endpoints.slice(),
    dependsOn: [from ? from.label : pipeline.from, to ? to.label : pipeline.to],
    activity: active ? "animating now" : "static",
    target: from ? from.target : "",
  };
}

function isoSetDetailText(id, text) {
  const node = document.getElementById(id);
  if (node) node.textContent = text;
}

function isoSetDetailDisabled(id, disabled) {
  const node = document.getElementById(id);
  if (node) node.disabled = Boolean(disabled);
}

function isoRenderPipelinesList(selectedKey) {
  const host = document.getElementById("isoDetailPipelines");
  if (!host) return;
  while (host.firstChild) host.removeChild(host.firstChild);
  const object = isoObjectByKey(isoRuntime.selected);
  const pipelines = object ? isoObjectPipelines(object.key) : ISO_PIPELINES;
  if (!pipelines.length) {
    host.textContent = "No pipeline joins this workspace";
    return;
  }
  pipelines.forEach((pipeline) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "iso-pipe-chip";
    button.dataset.pipeline = pipeline.key;
    if (pipeline.key === selectedKey) button.dataset.selected = "true";
    const live = isoFlowActive(pipeline);
    button.dataset.live = live ? "true" : "false";
    button.textContent = `${pipeline.label} · ${live ? "live" : pipeline.sources.length ? "idle" : "static"}`;
    button.addEventListener("click", () => isoSelectPipeline(pipeline.key));
    host.appendChild(button);
  });
}

function isoRenderDetail() {
  const pipeline = isoPipelineByKey(isoRuntime.selectedPipeline);
  const object = isoObjectByKey(isoRuntime.selected);

  if (pipeline) {
    isoSetDetailText("isoDetailKind", "Selected pipeline");
    isoSetDetailText("isoDetailTitle", `${pipeline.label} pipeline`);
    const chip = document.getElementById("isoDetailState");
    if (chip) {
      chip.textContent = isoFlowActive(pipeline) ? "ACTIVE" : pipeline.sources.length ? "IDLE" : "STATIC";
      chip.dataset.state = isoFlowActive(pipeline) ? "BUSY" : "UNKNOWN";
      chip.title = pipeline.sources.length ? "Live when a matching activity event arrives" : "No activity event stream exists";
    }
    isoSetDetailText("isoDetailPurpose", pipeline.detail);
    isoSetDetailText("isoDetailComponent", `${(isoObjectByKey(pipeline.from) || {}).label || pipeline.from} → ${(isoObjectByKey(pipeline.to) || {}).label || pipeline.to}`);
    isoSetDetailText("isoDetailActivity", isoFlowActive(pipeline) ? "Activity event flowing right now." : pipeline.sources.length ? "Waiting for a matching activity event." : "Static: this path has no event stream.");
    isoSetDetailText("isoDetailEndpoints", pipeline.endpoints.join(" · "));
    isoSetDetailText("isoDetailDepends", `Source · ${(isoObjectByKey(pipeline.from) || {}).label || pipeline.from} — destination · ${(isoObjectByKey(pipeline.to) || {}).label || pipeline.to}`);
    isoSetDetailText("isoDetailRecent", "");
    isoRenderPipelinesList(pipeline.key);
    isoSetDetailDisabled("isoDetailOpen", false);
    isoSetDetailDisabled("isoDetailAsk", true);
    isoSetDetailDisabled("isoDetailClose", false);
    const open = document.getElementById("isoDetailOpen");
    if (open) open.textContent = "Open source workspace";
    return;
  }

  const open = document.getElementById("isoDetailOpen");
  if (open) open.textContent = "Open workspace";
  isoSetDetailDisabled("isoDetailAsk", !object);
  isoRenderPipelinesList("");

  if (!object) {
    isoSetDetailText("isoDetailKind", "Selected facility");
    isoSetDetailText("isoDetailTitle", "Nothing selected");
    isoSetDetailText("isoDetailPurpose", "Select a facility or a pipeline on the map to read what backs it.");
    isoSetDetailText("isoDetailComponent", "—");
    isoSetDetailText("isoDetailActivity", "No facility selected.");
    isoSetDetailText("isoDetailEndpoints", "—");
    isoSetDetailText("isoDetailDepends", "—");
    isoSetDetailText("isoDetailRecent", "—");
    const state = document.getElementById("isoDetailState");
    if (state) {
      state.textContent = "UNKNOWN";
      state.dataset.state = "UNKNOWN";
    }
    isoSetDetailDisabled("isoDetailOpen", true);
    isoSetDetailDisabled("isoDetailAsk", true);
    isoSetDetailDisabled("isoDetailClose", true);
    return;
  }

  const badge = isoBadge(object, isoRuntime.status, isoRuntime.novaforge, {
    error: isoRuntime.statusError,
    novaforgeError: isoRuntime.novaforgeError,
  });
  isoSetDetailText("isoDetailKind", "Selected facility");
  isoSetDetailText("isoDetailTitle", object.label);
  const state = document.getElementById("isoDetailState");
  if (state) {
    state.textContent = badge.state;
    state.dataset.state = badge.state;
    state.title = badge.text;
  }
  isoSetDetailText("isoDetailPurpose", object.purpose);
  isoSetDetailText("isoDetailComponent", object.component);
  isoSetDetailText("isoDetailActivity", isoActivityText(object));
  isoSetDetailText("isoDetailEndpoints", object.endpoints.join(" · "));
  isoSetDetailText(
    "isoDetailDepends",
    object.dependsOn.length
      ? object.dependsOn.map((key) => (isoObjectByKey(key) || { label: key }).label).join(" · ")
      : "Nothing else"
  );
  const view = object.activityScopes && object.activityScopes.length ? isoActivityView(object.activityScopes[0]) : null;
  isoSetDetailText(
    "isoDetailRecent",
    view && view.description
      ? String(view.description)
      : object.live
        ? "No event yet in this session."
        : "This workspace publishes no activity event."
  );
  isoSetDetailDisabled("isoDetailOpen", false);
  isoSetDetailDisabled("isoDetailAsk", false);
  isoSetDetailDisabled("isoDetailClose", false);
}

function isoApplySelection() {
  ISO_OBJECTS.forEach((object) => {
    const node = isoRuntime.buttons[object.key];
    if (!node) return;
    const selected = isoRuntime.selected === object.key;
    node.classList.toggle("is-selected", selected);
    node.setAttribute("aria-pressed", selected ? "true" : "false");
  });
  const scene = document.getElementById("isoScene");
  if (scene) scene.dataset.hasSelection = isoRuntime.selected || isoRuntime.selectedPipeline ? "true" : "false";
  isoRenderFlows();
  isoRenderDetail();
}

/* Select one facility: this is what a click/keyboard activation on the map
 * does. It never navigates by itself; the detail panel owns that action. */
function isoSelect(key) {
  const object = isoObjectByKey(key);
  isoRuntime.selected = object ? object.key : "";
  if (object) isoRuntime.selectedPipeline = "";
  isoApplySelection();
  if (object) isoReveal(object.key);
  return Boolean(object);
}

function isoSelectPipeline(key) {
  const pipeline = isoPipelineByKey(key);
  isoRuntime.selectedPipeline = pipeline ? pipeline.key : "";
  if (pipeline) isoRuntime.selected = "";
  isoApplySelection();
  return Boolean(pipeline);
}

function isoClearSelection() {
  const had = Boolean(isoRuntime.selected || isoRuntime.selectedPipeline);
  isoRuntime.selected = "";
  isoRuntime.selectedPipeline = "";
  isoApplySelection();
  return had;
}

function isoOpenSelection() {
  const pipeline = isoPipelineByKey(isoRuntime.selectedPipeline);
  if (pipeline) {
    const source = isoObjectByKey(pipeline.from);
    return source ? isoNavigate(source.target) : false;
  }
  const object = isoObjectByKey(isoRuntime.selected);
  if (!object) return false;
  return isoNavigate(object.target);
}

function isoAskCompanion() {
  const selection = isoSelection();
  if (!selection) {
    if (typeof showToast === "function") showToast("Select a facility first.");
    return false;
  }
  if (window.NovaCompanion && typeof window.NovaCompanion.explainAtrium === "function") {
    const opened = window.NovaCompanion.explainAtrium();
    if (!opened && typeof showToast === "function") showToast("The companion could not read this selection.");
    return Boolean(opened);
  }
  if (typeof showToast === "function") showToast("The companion is not available in this build.");
  return false;
}

/* Arrow-key movement between facilities, using their real positions. */
function isoMoveSelection(key, dx, dy) {
  const current = isoObjectByKey(key);
  if (!current) return false;
  let best = null;
  let bestScore = Infinity;
  ISO_OBJECTS.forEach((object) => {
    if (object.key === current.key) return;
    const ox = object.x - current.x;
    const oy = object.y - current.y;
    const primary = ox * dx + oy * dy;
    if (primary <= 12) return;
    const lateral = Math.abs(ox * dy - oy * dx);
    const score = primary + lateral * 1.7;
    if (score < bestScore) {
      bestScore = score;
      best = object;
    }
  });
  if (!best) return false;
  isoSelect(best.key);
  const node = isoRuntime.buttons[best.key];
  if (node && typeof node.focus === "function") node.focus();
  return true;
}

function isoOnSceneKeydown(event) {
  if (!event) return;
  if (event.key === "Escape" && (isoRuntime.selected || isoRuntime.selectedPipeline)) {
    if (typeof event.preventDefault === "function") event.preventDefault();
    isoClearSelection();
    return;
  }
  const map = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
  const direction = map[event.key];
  // A keyboard user can Tab to a facility before selecting it, so arrows move
  // from whatever facility currently has focus as well as from the selection.
  const focused = document.activeElement && document.activeElement.dataset
    ? document.activeElement.dataset.isoKey || ""
    : "";
  const current = isoRuntime.selected || focused;
  if (direction && current) {
    if (typeof event.preventDefault === "function") event.preventDefault();
    isoMoveSelection(current, direction[0], direction[1]);
  }
}

function isoRenderStatus(status, novaforge, options = {}) {
  isoRuntime.status = status;
  isoRuntime.novaforge = novaforge;
  isoRuntime.statusError = options.error || "";
  isoRuntime.novaforgeError = options.novaforgeError || "";
  const counts = { ONLINE: 0, IDLE: 0, BUSY: 0, DEGRADED: 0, OFFLINE: 0, ERROR: 0, UNKNOWN: 0 };
  ISO_OBJECTS.forEach((object) => {
    const node = isoStatusNode(object.key);
    const badge = isoBadge(object, status, novaforge, options);
    counts[badge.state] = (counts[badge.state] || 0) + 1;
    if (!node) return;
    node.textContent = badge.text;
    node.setAttribute("data-tone", badge.tone);
    node.setAttribute("data-state", badge.state);
    node.setAttribute("data-live", badge.live ? "true" : "false");
    const group = isoRuntime.buttons[object.key];
    if (group) {
      group.setAttribute("data-state", badge.state);
      const hit = group.querySelector("title");
      if (hit) hit.textContent = `${object.label} — ${badge.text}`;
    }
  });
  isoRenderLiveStrip(counts);
  if (isoRuntime.selected || isoRuntime.selectedPipeline) isoRenderDetail();
}

function isoRenderLiveStrip(counts) {
  const host = document.getElementById("isoLiveStrip");
  if (!host) return;
  while (host.firstChild) host.removeChild(host.firstChild);
  const activeFlows = ISO_PIPELINES.filter((pipeline) => isoFlowActive(pipeline)).length;
  const rows = [
    { label: "online", value: counts.ONLINE, tone: "ok" },
    { label: "idle", value: counts.IDLE, tone: "idle" },
    { label: "degraded", value: counts.DEGRADED, tone: "warn" },
    // A failed read is an error, not an offline facility: they stay separate
    // so the strip never hides a failure behind a different word.
    { label: "error", value: counts.ERROR, tone: "error" },
    { label: "offline", value: counts.OFFLINE, tone: "error" },
    { label: "unknown", value: counts.UNKNOWN, tone: "muted" },
    { label: "pipelines live", value: activeFlows, tone: activeFlows ? "ok" : "muted" },
  ];
  if (counts.BUSY) rows.splice(2, 0, { label: "busy", value: counts.BUSY, tone: "ok" });
  rows.forEach((row) => {
    const chip = document.createElement("span");
    chip.className = "iso-live-chip";
    chip.dataset.tone = row.tone;
    chip.appendChild(document.createTextNode(row.label));
    const value = document.createElement("strong");
    value.textContent = String(row.value);
    chip.appendChild(value);
    host.appendChild(chip);
  });
}

function isoSetSource(text, tone) {
  const source = document.getElementById("isoStatusSource");
  if (!source) return;
  source.textContent = text;
  source.className = tone === "error" ? "pill error" : tone === "warn" ? "pill warn" : tone === "ok" ? "pill ok" : "pill";
}

function isoRenderStatusError(error) {
  isoRenderStatus(null, null, { error: isoErrorText(error) });
  isoSetSource("status unavailable — navigation still works", "error");
}

/* Everything the companion needs for "what needs attention?", derived from
 * the SAME badges the map shows. No separate health store. */
function isoSummary() {
  const counts = { ONLINE: 0, IDLE: 0, BUSY: 0, DEGRADED: 0, OFFLINE: 0, ERROR: 0, UNKNOWN: 0 };
  const attention = [];
  ISO_OBJECTS.forEach((object) => {
    const badge = isoBadge(object, isoRuntime.status, isoRuntime.novaforge, {
      error: isoRuntime.statusError,
      novaforgeError: isoRuntime.novaforgeError,
    });
    counts[badge.state] = (counts[badge.state] || 0) + 1;
    if (["DEGRADED", "OFFLINE", "ERROR"].includes(badge.state)) {
      attention.push({ key: object.key, label: object.label, state: badge.state, text: badge.text });
    }
  });
  return {
    total: ISO_OBJECTS.length,
    counts,
    attention,
    read: Boolean(isoRuntime.status || isoRuntime.statusError),
    pipelinesLive: ISO_PIPELINES.filter((pipeline) => isoFlowActive(pipeline)).length,
  };
}

/* ── Live status ─────────────────────────────────────────────────────── */

async function isoFetchJson(path) {
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), ISO_FETCH_TIMEOUT_MS) : null;
  try {
    // ONE credential source (state.js apiKey): a key saved in Settings must
    // reach this poll too, not only the fields that still read #tokenInput.
    const token = typeof apiKey === "function" ? apiKey() : "";
    const headers = { Accept: "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(path, { headers, signal: controller ? controller.signal : undefined });
    if (!response.ok) throw new Error(`${path} returned HTTP ${response.status}`);
    return await response.json();
  } finally {
    if (timer) clearTimeout(timer);
  }
}

async function isoRefresh() {
  if (isoRuntime.refreshing) return;
  // A hidden tab needs no status: the poll is paused until it is visible again.
  if (typeof document !== "undefined" && document.hidden) return;
  isoRuntime.refreshing = true;
  isoSetSource("reading status…", "loading");
  try {
    const status = await isoFetchJson("/status");
    let novaforge = null;
    let novaforgeError = "";
    try {
      novaforge = await isoFetchJson("/novaforge/status");
    } catch (error) {
      novaforgeError = isoErrorText(error);
    }
    isoRenderStatus(status, novaforge, { novaforgeError });
    isoSetSource(
      `live · ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`,
      novaforgeError ? "warn" : "ok"
    );
  } catch (error) {
    isoRenderStatusError(error);
  } finally {
    isoRuntime.refreshing = false;
  }
}

/* ── Activation ──────────────────────────────────────────────────────── */

function isoActivate() {
  if (!isoRuntime.panel) return false;
  if (isoRuntime.active) return true;
  isoRuntime.active = true;
  isoBuildScene();
  if (isoRuntime.poll) clearInterval(isoRuntime.poll);
  isoRuntime.poll = setInterval(isoRefresh, ISO_POLL_MS);
  isoRefresh();
  isoRenderFlows();
  isoRenderOverflow();
  return true;
}

function isoDeactivate() {
  if (!isoRuntime.active) return false;
  isoRuntime.active = false;
  if (isoRuntime.poll) {
    clearInterval(isoRuntime.poll);
    isoRuntime.poll = null;
  }
  return true;
}

function isoOnDocumentClick(event) {
  const target = event && event.target;
  if (!target || typeof target.closest !== "function") return;
  const nav = target.closest(".nav-item");
  if (nav && nav.dataset) {
    if (nav.dataset.panel === "atriumPanel") isoActivate();
    else if (isoRuntime.active) isoDeactivate();
  }
  const svg = target.closest ? target.closest(".iso-canvas") : null;
  if (!svg && isoRuntime.active && !target.closest("#isoDetail")) {
    // Clicking empty space on the plate clears the selection; the panel itself
    // keeps its own controls usable.
    if (target.closest(".iso-stage")) isoClearSelection();
  }
}

/* Called once from app.js init. Idempotent: a re-run cannot bind twice. */
function setupAtrium() {
  const panel = document.getElementById("atriumPanel");
  if (!panel) return null;
  isoRuntime.panel = panel;
  isoBuildScene();
  if (!isoRuntime.bound) {
    isoRuntime.bound = true;
    const refresh = document.getElementById("isoRefreshButton");
    if (refresh) refresh.addEventListener("click", isoRefresh);
    const open = document.getElementById("isoDetailOpen");
    if (open) open.addEventListener("click", isoOpenSelection);
    const ask = document.getElementById("isoDetailAsk");
    if (ask) ask.addEventListener("click", isoAskCompanion);
    const clear = document.getElementById("isoDetailClose");
    if (clear) clear.addEventListener("click", isoClearSelection);
    const scene = document.getElementById("isoScene");
    if (scene) scene.addEventListener("keydown", isoOnSceneKeydown);
    const detail = document.getElementById("isoDetail");
    if (detail) detail.addEventListener("keydown", isoOnSceneKeydown);
    const scroll = isoScrollHost();
    if (scroll) scroll.addEventListener("scroll", isoRenderOverflow, { passive: true });
    if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
      window.addEventListener("resize", isoRenderOverflow);
    }
    document.addEventListener("click", isoOnDocumentClick);
    document.addEventListener("visibilitychange", () => {
      if (isoRuntime.active && !document.hidden) isoRefresh();
    });
  }
  // ONE subscription to the application's activity adapter: every real
  // intent/decision/plan/tool/task/explore/command frame decides which
  // documented pipeline is actually flowing right now.
  if (!isoRuntime.activityUnsubscribe && window.NovaActivity && typeof window.NovaActivity.subscribe === "function") {
    isoRuntime.activityUnsubscribe = window.NovaActivity.subscribe((scope, view) => {
      isoRuntime.activity[scope] = view;
      isoRenderFlows();
      isoRenderLiveStrip(isoSummaryCounts());
      if (isoRuntime.selected || isoRuntime.selectedPipeline) isoRenderDetail();
    });
  }
  // restoreActivePanel() may have opened this panel before init reached here.
  if (panel.classList.contains("active")) isoActivate();
  return panel;
}

function isoSummaryCounts() {
  const counts = { ONLINE: 0, IDLE: 0, BUSY: 0, DEGRADED: 0, OFFLINE: 0, ERROR: 0, UNKNOWN: 0 };
  ISO_OBJECTS.forEach((object) => {
    const badge = isoBadge(object, isoRuntime.status, isoRuntime.novaforge, {
      error: isoRuntime.statusError,
      novaforgeError: isoRuntime.novaforgeError,
    });
    counts[badge.state] = (counts[badge.state] || 0) + 1;
  });
  return counts;
}

function isoDebug() {
  return {
    active: isoRuntime.active,
    built: isoRuntime.built,
    polling: Boolean(isoRuntime.poll),
    objects: ISO_OBJECTS.length,
    pipelines: ISO_PIPELINES.length,
    selected: isoRuntime.selected,
    selectedPipeline: isoRuntime.selectedPipeline,
    flows: ISO_PIPELINES.filter((pipeline) => isoFlowActive(pipeline)).map((pipeline) => pipeline.key),
  };
}

/* ONE global door, like the companion: a module that failed to load leaves the
 * map usable, and the tests can drive the real scene without a browser. */
const NovaAtrium = {
  setup: setupAtrium,
  objects: ISO_OBJECTS,
  pipelines: ISO_PIPELINES,
  states: ISO_FACILITY_STATES,
  badge: isoBadge,
  facilityState: isoFacilityState,
  renderStatus: isoRenderStatus,
  renderStatusError: isoRenderStatusError,
  refresh: isoRefresh,
  syncOverflow: isoRenderOverflow,
  reveal: isoReveal,
  navigate: isoNavigate,
  select: isoSelect,
  selectPipeline: isoSelectPipeline,
  clear: isoClearSelection,
  selection: isoSelection,
  pipelineSelection: isoPipelineSelection,
  openSelection: isoOpenSelection,
  askCompanion: isoAskCompanion,
  renderDetail: isoRenderDetail,
  renderFlows: isoRenderFlows,
  flowActive: isoFlowActive,
  summary: isoSummary,
  activate: isoActivate,
  deactivate: isoDeactivate,
  isActive: () => isoRuntime.active,
  debug: isoDebug,
};

if (typeof window !== "undefined") window.NovaAtrium = NovaAtrium;
