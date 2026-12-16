/* ── Animated Companion (Extra 1) ──────────────────────────────
 *
 * The stationary companion is NOVA: a split-shell obsidian sentinel whose
 * optical glow, gyros and energy circulation are a function of what NovaControl
 * is ACTUALLY doing. There is no timer that pretends work is happening: every state below
 * is entered from a real application event —
 *
 *   run() start / success / failure          (render-utils.js, every action)
 *   live explore.progress / command.progress  (the /events/stream channel)
 *   command.completed / explore.completed     (the same channel)
 *   SpeechRecognition onstart / onend         (voice.js, real mic acquisition)
 *   SpeechSynthesisUtterance onstart / onend  (voice.js, real speech output)
 *   document visibilitychange                 (the real "tab is inactive" event:
 *                                              sleep while hidden and nothing is
 *                                              running, wake on the way back)
 *
 * Ambient motion is presentation only and never changes the state label.
 * When that motion is paused, or the OS asks for reduced motion, the core still
 * reflects real state — it simply stops moving. All animation is CSS, so this
 * module runs no animation-frame loop.
 *
 * ── Resource note ────────────────────────────────────────────
 * Bible Strong Avatar Lab is AGPL-3.0-only and cannot be linked into this
 * proprietary build. No Avatar Lab code or asset is copied or loaded here.
 * Instead the lab's own EXPORT format remains the integration seam: an
 * `.avatar.json` can still be imported below, and its name and body/eye colours
 * recolour the core palette. See docs/EXTRA1_COMPANION_ACCEPTANCE_REPORT.md.
 */

const COMPANION_STATE_KEY = "novacontrol.companion.motion";
const COMPANION_AVATAR_KEY = "novacontrol.companion.avatar";

/* The Avatar Lab export schema this renderer understands. Its definition owns
 * a body surface, colours, expressions and animations; we consume the subset
 * we can render faithfully and say so when a field is ignored. */
const COMPANION_AVATAR_SCHEMA = "bible-strong/avatar-definition";

/* ── State table ───────────────────────────────────────────────
 *
 * ONE table: the label the reader sees, the optical mode the sentinel shows,
 * and the tone the stage paints. Adding a state is a row here, never a branch
 * in three functions.
 */
const COMPANION_STATES = {
  idle: { label: "Idle", expression: "neutral", tone: "idle" },
  listening: { label: "Listening", expression: "listening", tone: "live" },
  thinking: { label: "Thinking", expression: "thinking", tone: "busy" },
  analyzing: { label: "Analyzing", expression: "analyzing", tone: "busy" },
  planning: { label: "Planning", expression: "planning", tone: "busy" },
  waiting_for_approval: { label: "Waiting for approval", expression: "waiting", tone: "busy" },
  executing: { label: "Executing", expression: "working", tone: "busy" },
  speaking: { label: "Speaking", expression: "speaking", tone: "live" },
  success: { label: "Success", expression: "pleased", tone: "success" },
  uncertainty: { label: "Uncertain", expression: "uncertain", tone: "warn" },
  error: { label: "Error", expression: "error", tone: "error" },
  cancelled: { label: "Cancelled", expression: "cancelled", tone: "warn" },
  sleeping: { label: "Sleeping", expression: "dormant", tone: "idle" },
};

/* The transition contract, kept in ONE place so a new state cannot be added
 * without saying how it is entered and left. The runtime follows it but does
 * not drop an out-of-order SSE frame on the floor: the server is the authority
 * on what happened, and the table is the documented shape of a normal run. */
const COMPANION_TRANSITIONS = {
  idle: ["listening", "thinking", "analyzing", "planning", "executing", "waiting_for_approval", "uncertainty", "error", "cancelled", "sleeping"],
  listening: ["thinking", "idle", "error", "cancelled"],
  thinking: ["analyzing", "planning", "executing", "waiting_for_approval", "success", "uncertainty", "error", "cancelled", "idle"],
  analyzing: ["planning", "executing", "waiting_for_approval", "success", "uncertainty", "error", "cancelled", "idle"],
  planning: ["waiting_for_approval", "executing", "success", "uncertainty", "error", "cancelled", "idle"],
  waiting_for_approval: ["planning", "executing", "success", "uncertainty", "error", "cancelled", "idle"],
  executing: ["analyzing", "planning", "waiting_for_approval", "success", "uncertainty", "error", "cancelled", "idle"],
  speaking: ["thinking", "executing", "success", "error", "cancelled", "idle"],
  success: ["thinking", "analyzing", "planning", "executing", "waiting_for_approval", "listening", "error", "cancelled", "idle", "sleeping"],
  uncertainty: ["thinking", "analyzing", "planning", "executing", "waiting_for_approval", "error", "cancelled", "idle", "sleeping"],
  error: ["thinking", "analyzing", "planning", "executing", "waiting_for_approval", "listening", "cancelled", "idle", "sleeping"],
  cancelled: ["thinking", "analyzing", "planning", "executing", "waiting_for_approval", "error", "idle", "sleeping"],
  sleeping: ["listening", "thinking", "analyzing", "planning", "executing", "waiting_for_approval", "uncertainty", "error", "cancelled", "idle"],
};

/* NovaActivity's vocabulary (the ONE app-wide activity adapter) mapped onto
 * the companion's twelve states. `searching` is analysis, never "working";
 * `working`/`connecting`/`solving`/`recovering`/`composing` are execution. */
// Faces that describe work in progress. Only these may be cleared by an
// app-wide idle view; a gate, an error or a held listen is not "work".
const COMPANION_WORKING_STATES = ["thinking", "planning", "analyzing", "executing"];

const COMPANION_ACTIVITY_STATES = {
  listening: "listening",
  thinking: "thinking",
  searching: "analyzing",
  planning: "planning",
  connecting: "executing",
  working: "executing",
  solving: "executing",
  recovering: "executing",
  composing: "executing",
  waiting: "waiting_for_approval",
  completed: "success",
  cancelled: "cancelled",
  error: "error",
  unknown: "uncertainty",
};

/* Geometry the renderer owns. An imported avatar may change the eye scale,
 * spacing and angle within safe bounds; it can never move the face off canvas. */
const COMPANION_GEOMETRY = {
  cx: 80,
  eyeY: 79,
  mouthY: 108,
  eyeBaseRx: 8.2,
  eyeBaseRy: 4.2,
  eyeSpacing: 34,
  baseWidth: 34,
  baseHeight: 36,
};

const COMPANION_DEFAULT_AVATAR = {
  name: "NOVA",
  body: "#7c5cff",
  eyes: "#62f4ff",
  eyeScaleX: 1,
  eyeScaleY: 1,
  eyeSpacing: 1,
  eyeAngle: 0,
  source: "built-in",
};

/* How long the face keeps SUCCESS after a real success before settling back
 * to idle. This is presentation of an event that already happened — it never
 * starts on its own and never claims new work. */
const COMPANION_SUCCESS_DWELL_MS = 4200;
const COMPANION_TIMELINE_KEY = "novacontrol.companion.timeline";
const COMPANION_TIMELINE_LIMIT = 24;
const COMPANION_CHAT_KEY = "novacontrol.companion.chat";

/* A plain-language presence word under the character. It is derived from the
 * same state as the chip, never from a separate timer. */
const COMPANION_MOODS = {
  idle: "Present",
  listening: "Listening to you",
  thinking: "Thinking",
  analyzing: "Reading sources",
  planning: "Planning",
  waiting_for_approval: "Waiting on you",
  executing: "Running",
  speaking: "Speaking",
  success: "Done",
  uncertainty: "Not sure yet",
  error: "Needs help",
  cancelled: "Stopped",
  sleeping: "Dormant",
};

const companionRuntime = {
  mounted: false,
  state: "idle",
  detail: "",
  // How many run() calls this page has in flight. The activity channel is
  // app-wide, so another client's completion must never settle the face while
  // this tab is still working on something.
  activeRuns: 0,
  paused: false,
  avatar: { ...COMPANION_DEFAULT_AVATAR },
  reducedMotion: false,
  // Set only while the sentinel is asleep because the tab is inactive. It holds
  // the state to restore on the way back, and is null for a state set by hand.
  autoSleep: null,
  dwellTimer: null,
  bindings: [],
  motionQuery: null,
  onVisibility: null,
  onMotionChange: null,
  activityUnsubscribe: null,
  timeline: [],
  panelOpen: false,
  tick: null,
  chat: [],
  chatBusy: false,
};

/* ── Core palette ───────────────────────────────────────────── */

/* The core is drawn from the page's SVG and animated by CSS; this module only
 * carries a real state and, when the Avatar import supplies colours, applies
 * those colours to both stationary instances. No frame loop is started. */
function companionPaint() {
  const runtime = companionRuntime;
  if (!runtime.mounted) return;
  [byId("companionStage"), byId("companionPanel")].forEach((node) => {
    if (!node || !node.style || typeof node.style.setProperty !== "function") return;
    if (runtime.avatar.source === "avatar-lab") {
      node.style.setProperty("--core-primary", runtime.avatar.eyes);
      node.style.setProperty("--core-secondary", runtime.avatar.body);
    } else {
      node.style.removeProperty("--core-primary");
      node.style.removeProperty("--core-secondary");
    }
  });
}

/* ── State ───────────────────────────────────────────────────── */

function companionSetState(name, detail) {
  if (!COMPANION_STATES[name]) name = "idle";
  const runtime = companionRuntime;
  // Any real state supersedes an inactive-tab sleep: the work that produced it
  // is what the sentinel must show when the reader comes back.
  if (name !== "sleeping") runtime.autoSleep = null;
  runtime.state = name;
  runtime.detail = typeof detail === "string" ? detail : "";
  if (runtime.dwellTimer) {
    clearTimeout(runtime.dwellTimer);
    runtime.dwellTimer = null;
  }
  if (!runtime.mounted) return;

  const row = COMPANION_STATES[name];
  const stage = byId("companionStage");
  if (stage) stage.dataset.state = name;
  // The Bible Strong runtime follows the same state. It is a presentation of
  // the state above, never a second source of truth.
  if (typeof window !== "undefined" && window.NovaAvatarLab && typeof window.NovaAvatarLab.onAppState === "function") {
    try {
      window.NovaAvatarLab.onAppState(name, runtime.detail);
    } catch (_) { /* the character must never break the state machine */ }
  }
  const chip = byId("companionState");
  if (chip) {
    chip.textContent = row.label;
    chip.dataset.state = name;
    chip.dataset.tone = row.tone;
  }
  const core = byId("companionCore");
  if (core) core.setAttribute("aria-label", `NOVA, obsidian sentinel — ${row.label.toLowerCase()} — open Chat`);
  const detailNode = byId("companionDetail");
  if (detailNode) detailNode.textContent = runtime.detail;
  const mood = byId("companionMood");
  if (mood) mood.textContent = COMPANION_MOODS[name] || "Present";
  const panel = byId("companionPanel");
  if (panel) panel.dataset.state = name;
  // A state change repaints the palette immediately even when motion is
  // paused: the state is real, so the core must show it.
  companionPaint();
}

function companionReturnToIdle(delayMs) {
  if (companionRuntime.dwellTimer) clearTimeout(companionRuntime.dwellTimer);
  companionRuntime.dwellTimer = setTimeout(() => {
    companionRuntime.dwellTimer = null;
    companionSetState("idle");
  }, Math.max(0, delayMs));
}

/* ── Real application events ───────────────────────────────────
 *
 * These are called by the modules that already own the work. None of them
 * invents a transition the application did not cause.
 */

/* A run() started: chat is a question being thought about, every other action
 * family is the machine doing something. */
function companionOnRunStart(type, detail) {
  companionRuntime.activeRuns += 1;
  const thinking = type === "chat";
  companionSetState(thinking ? "thinking" : "executing", detail || "");
}

function companionFinishRun() {
  companionRuntime.activeRuns = Math.max(0, companionRuntime.activeRuns - 1);
  return companionRuntime.activeRuns;
}

/* States that belong to THIS client and therefore must not be overwritten by
 * an app-wide frame from another client. The approval gate matters most: a plan
 * this tab is showing as "waiting" cannot be relabelled by someone else's
 * progress, and a live microphone or utterance is more current than remote work.
 */
function companionLocalStateHolds() {
  return ["waiting_for_approval", "listening", "speaking"].includes(companionRuntime.state);
}

/* One live step from the SSE activity channel, for this run or any other
 * client's — the channel is app-wide. */
function companionOnProgress(data) {
  if (companionLocalStateHolds()) return;
  const step = data && (data.detail || data.step || data.message);
  const kind = data && typeof data.step === "string" ? data.step : "";
  // A research step is analysis; a planned/executing action is execution.
  const next = ["planning"].includes(kind)
    ? "planning"
    : ["searching", "sources_found", "searching_videos", "videos_found", "synthesizing"].includes(kind)
      ? "analyzing"
      : "executing";
  companionSetState(next, typeof step === "string" ? step : "");
}

/* A run finished successfully.
 *
 * A plan that came back NEEDING approval is not "done": the companion holds
 * the waiting state, with no dwell, until the user acts or new work starts.
 * That is the real gate (waiting_for_approval / waiting_for_phone_bridge), not
 * a guess from the request finishing. */
function companionOnRunResult(type, options = {}) {
  if (companionFinishRun() > 0) return; // another local run is still working
  if (options && options.waiting) {
    // A plan awaiting approval is a REAL stop. The detail names which gate it
    // is: the approval gateway, or a phone bridge that is not paired.
    companionSetState(
      "waiting_for_approval",
      options.waitingDetail || "Waiting for your approval"
    );
    return;
  }
  if (options && options.cancelled) {
    companionSetState("cancelled", options.cancelledDetail || "Cancelled before it finished");
    return;
  }
  if (options && options.failed) {
    companionSetState("error", options.errorDetail || `${type} failed`);
    return;
  }
  // Never call a run successful when the payload says nothing ran, only part
  // of it ran, or its own verification did not pass. That is exactly the
  // "All planned actions completed" lie this state machine exists to prevent.
  if (options && options.executed === false) {
    companionSetState("uncertainty", "No action was executed — nothing changed");
    return;
  }
  if (options && options.partial) {
    companionSetState("uncertainty", options.partialDetail || "Partially completed — some steps did not run");
    return;
  }
  if (options && options.verified === false) {
    companionSetState("uncertainty", options.verifyDetail || "Finished without verification");
    return;
  }
  companionSetState("success", type === "chat" ? "Answer ready" : `${type} complete`);
  companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS);
}

/* A run failed. The face holds the failure until the next real activity; an
 * error that silently fades is how a broken run looks like a healthy one. */
function companionOnRunError(message) {
  companionFinishRun();
  const text = typeof message === "string" ? message : "";
  if (/abort|cancel/i.test(text)) {
    companionSetState("cancelled", text || "Cancelled");
    return;
  }
  companionSetState("error", text);
}

function companionOnCompleted(family) {
  // Another client's job finishing does not mean THIS tab is done: while a
  // local run is in flight the companion keeps showing that work, and the
  // local run reports its own completion when it really ends.
  if (companionRuntime.activeRuns > 0) return;
  // Nor can a remote success clear a local state: the approval gate stays up
  // until this tab acts, a live microphone/utterance is still the current
  // state, and this tab's failure is not repaired by another tab's completion.
  if (companionLocalStateHolds() || companionRuntime.state === "error" || companionRuntime.state === "cancelled") return;
  companionSetState("success", `${family} complete`);
  companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS);
}

/* One real activity frame from NovaActivity (the app-wide adapter fed by
 * /events/stream). This is what adds ANALYZING, PLANNING, EXECUTING,
 * WAITING_FOR_APPROVAL, SUCCESS, CANCELLED and UNCERTAINTY from genuine
 * backend events instead of guessing from a request finishing. */
function companionOnActivity(view) {
  if (!view || typeof view !== "object") return;
  if (view.state === "idle") {
    // The adapter reports idle only when NOTHING is running anywhere. A frame it
    // emitted a moment before a run's result used to leave this face saying
    // "Executing / Running action 1/1: …" forever, because an idle view was
    // never allowed to clear it and the run itself could not run again. Nothing
    // local is running (checked), so the honest answer is idle.
    if (companionRuntime.activeRuns > 0) return;
    if (!COMPANION_WORKING_STATES.includes(companionRuntime.state)) return;
    companionSetState("idle");
    return;
  }
  if (view.state === "listening") return;
  if (companionRuntime.state === "listening" || companionRuntime.state === "speaking") return;
  const next = COMPANION_ACTIVITY_STATES[view.state];
  if (!next) return;
  // A local approval gate is not cleared by somebody else's progress.
  if (
    companionRuntime.state === "waiting_for_approval" &&
    view.state !== "waiting" &&
    view.state !== "error" &&
    view.state !== "cancelled"
  ) {
    return;
  }
  const detail = typeof view.description === "string" && view.description
    ? view.description
    : typeof view.label === "string" ? view.label : "";
  if (next === "success") {
    if (companionRuntime.activeRuns > 0) return; // this tab is still working
    if (companionRuntime.state === "error" || companionRuntime.state === "cancelled") return;
    if (companionRuntime.state === "success") return; // do not restart the dwell
    companionSetState("success", detail);
    companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS);
    return;
  }
  companionSetState(next, detail);
}

/* Server-reported cancellation (task.cancelled / transport loss) and an
 * honest uncertainty signal (a status that could not be read, a payload that
 * verified nothing). Both hold until the next real activity. */
function companionOnCancelled(detail) {
  companionFinishRun();
  companionSetState("cancelled", typeof detail === "string" ? detail : "Cancelled");
}

function companionOnUncertainty(detail) {
  companionSetState("uncertainty", typeof detail === "string" ? detail : "State could not be verified");
}

function companionOnListening() {
  companionSetState("listening");
}

function companionOnListeningEnd() {
  if (companionRuntime.state !== "listening") return;
  // Dictation can end while a run is still in flight; returning to idle would
  // claim the work stopped when it did not.
  if (companionRuntime.activeRuns > 0) {
    companionSetState("executing", "Working");
    return;
  }
  companionSetState("idle");
}

function companionOnSpeechStart() {
  companionSetState("speaking");
}

function companionOnSpeechEnd() {
  if (companionRuntime.state !== "speaking") return;
  if (companionRuntime.activeRuns > 0) {
    companionSetState("executing", "Working");
    return;
  }
  companionSetState("idle");
}

/* ── Inactive tab ──────────────────────────────────────────────
 *
 * `visibilitychange` is the browser event the page already receives when the
 * reader switches away, minimises the window or locks the machine — the one
 * reliable "this application is inactive" signal, so sleep is driven by it and
 * not by a timer. Sleep is deliberately narrow:
 *
 *   • a run in flight, a live microphone, a spoken answer or an approval gate
 *     outranks sleep, so a hidden tab that is still working keeps working;
 *   • a duplicate hidden event changes nothing, so a browser that fires twice
 *     cannot restart the scene or fight another transition;
 *   • the state it slept from is restored on the way back, so an error or a
 *     success is not replaced by a fabricated idle;
 *   • any real state event clears the sleep, so work that starts or finishes
 *     while the tab is hidden wins over the remembered one;
 *   • Motion OFF and reduced motion are untouched: sleep is a state, and the
 *     paused CSS layers stay paused.
 */

const COMPANION_SLEEP_EXEMPT_STATES = ["listening", "speaking", "waiting_for_approval"];

function companionCanSleep() {
  if (companionRuntime.activeRuns > 0) return false;
  if (companionRuntime.state === "sleeping") return false;
  if (COMPANION_WORKING_STATES.includes(companionRuntime.state)) return false;
  return !COMPANION_SLEEP_EXEMPT_STATES.includes(companionRuntime.state);
}

function companionSleepForInactiveTab() {
  if (!companionRuntime.mounted) return false;
  if (companionRuntime.autoSleep) return false; // a duplicate hidden event
  if (!companionCanSleep()) return false;
  companionRuntime.autoSleep = { from: companionRuntime.state };
  companionSetState("sleeping", "Resting while this tab is in the background");
  return true;
}

function companionWakeFromInactiveTab() {
  const slept = companionRuntime.autoSleep;
  if (!slept) return false;
  companionRuntime.autoSleep = null;
  if (companionRuntime.activeRuns > 0) {
    // Work started while the tab was away: show that, not the state it slept in.
    companionSetState("executing", "Working");
    return true;
  }
  companionSetState(slept.from || "idle");
  return true;
}

/* Reconcile the sentinel with the page's real visibility. `visibilitychange`
 * is the primary signal; `pageshow` and a window `focus` are the existing
 * lifecycle events that also deliver a visibility change to hosts which set the
 * flag without dispatching the event (an embedded browser panel that hides the
 * view). None of them is a timer, and each is idempotent because sleep/wake
 * refuse to run twice. */
function companionOnVisibilityChange() {
  if (typeof document === "undefined") return;
  if (document.hidden) companionSleepForInactiveTab();
  else companionWakeFromInactiveTab();
}

/* ── Companion conversation ─────────────────────────────────────────────
 *
 * The workspace talks through the SAME brain as Chat (`POST /ask`) and
 * renders the real payload, not a mock. Where an answer can be derived from
 * application state (the selected Atrium facility, the health endpoint, the
 * live facility badges) Nova answers from that state directly and says which
 * fields it read. Nothing here invents a backend result.
 */

function companionChatRestore() {
  let raw = "";
  try { raw = sessionStorage.getItem(COMPANION_CHAT_KEY) || ""; } catch (_) { return; }
  if (!raw) return;
  try {
    const stored = JSON.parse(raw);
    if (!Array.isArray(stored)) return;
    companionRuntime.chat = stored
      .filter((turn) => turn && typeof turn.text === "string" && turn.text.trim())
      .slice(-20)
      .map((turn) => ({
        role: turn.role === "user" ? "user" : "assistant",
        text: turn.text,
        meta: typeof turn.meta === "string" ? turn.meta : "",
        at: Number(turn.at) || Date.now(),
      }));
  } catch (_) {
    try { sessionStorage.removeItem(COMPANION_CHAT_KEY); } catch (__) { /* storage unavailable */ }
  }
}

function companionChatPersist() {
  try {
    sessionStorage.setItem(COMPANION_CHAT_KEY, JSON.stringify(companionRuntime.chat.slice(-20)));
  } catch (_) { /* storage unavailable: the open panel still shows this thread */ }
}

function companionChatTimes() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function companionChatBubble(turn) {
  const article = document.createElement("article");
  article.className = `companion-msg companion-msg--${turn.role}`;
  article.dataset.role = turn.role;

  const mark = document.createElement("span");
  mark.className = "companion-msg-mark";
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = turn.role === "user" ? "You" : "N";

  const body = document.createElement("div");
  body.className = "companion-msg-body";
  const who = document.createElement("div");
  who.className = "companion-msg-who";
  who.appendChild(companionEl("strong", "", turn.role === "user" ? "You" : companionRuntime.avatar.name));
  who.appendChild(companionEl("time", "", companionChatTimes()));
  body.appendChild(who);

  const text = document.createElement("div");
  text.className = "companion-msg-text";
  if (turn.role === "assistant" && typeof renderMd === "function") {
    text.appendChild(renderMd(turn.text));
  } else {
    text.textContent = turn.text;
  }
  body.appendChild(text);
  if (turn.meta) {
    const meta = document.createElement("div");
    meta.className = "companion-msg-meta";
    meta.appendChild(companionEl("span", "companion-msg-pill", turn.meta));
    body.appendChild(meta);
  }
  article.appendChild(mark);
  article.appendChild(body);
  return article;
}

function companionChatScroll() {
  const log = byId("companionChatLog");
  if (log) log.scrollTop = log.scrollHeight;
}

function companionChatAdd(role, text, meta) {
  const turn = { role, text: String(text || "").trim(), meta: meta || "", at: Date.now() };
  if (!turn.text) return null;
  companionRuntime.chat.push(turn);
  if (companionRuntime.chat.length > 20) companionRuntime.chat = companionRuntime.chat.slice(-20);
  companionChatPersist();
  const log = byId("companionChatLog");
  if (log) {
    if (companionRuntime.chat.length === 1) companionClearNode(log);
    log.appendChild(companionChatBubble(turn));
    companionChatScroll();
  }
  return turn;
}

function companionChatThinking(label) {
  const log = byId("companionChatLog");
  if (!log) return null;
  const node = document.createElement("div");
  node.className = "companion-msg companion-msg--assistant companion-msg--thinking";
  node.id = "companionThinking";
  node.dataset.role = "assistant";
  const mark = document.createElement("span");
  mark.className = "companion-msg-mark";
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = "N";
  const body = document.createElement("div");
  body.className = "companion-msg-body";
  body.appendChild(companionEl("div", "companion-msg-who", companionRuntime.avatar.name));
  const wait = document.createElement("div");
  wait.className = "companion-thinking-line";
  wait.appendChild(companionEl("span", "companion-thinking-dots", ""));
  wait.appendChild(companionEl("span", "", label || "Thinking…"));
  body.appendChild(wait);
  node.appendChild(mark);
  node.appendChild(body);
  log.appendChild(node);
  companionChatScroll();
  return node;
}

function companionChatClearThinking() {
  const node = byId("companionThinking");
  if (node && node.parentNode) node.parentNode.removeChild(node);
}

function companionSetChatBusy(busy) {
  companionRuntime.chatBusy = Boolean(busy);
  const send = byId("companionSendButton");
  if (send) {
    send.disabled = companionRuntime.chatBusy;
    send.textContent = companionRuntime.chatBusy ? "Sending…" : "Send";
  }
  const input = byId("companionChatInput");
  if (input) input.disabled = companionRuntime.chatBusy;
}

function companionRenderSuggestions() {
  const host = byId("companionSuggestions");
  if (!host) return;
  companionClearNode(host);
  const selection = companionAtriumContext();
  const prompts = [];
  if (selection) {
    prompts.push({ label: `Explain ${selection.label || "this facility"}`, kind: "facility" });
  }
  prompts.push({ label: "System health", kind: "health" });
  prompts.push({ label: "What needs attention?", kind: "attention" });
  prompts.push({ label: "What can you do?", kind: "capability" });
  prompts.forEach((prompt) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "companion-suggestion";
    button.textContent = prompt.label;
    button.addEventListener("click", () => {
      if (prompt.kind === "facility") companionExplainFacility();
      else if (prompt.kind === "health") companionHealthAnswer();
      else if (prompt.kind === "attention") companionAttentionAnswer();
      else companionAsk("What can you do?");
    });
    host.appendChild(button);
  });
}

/* An answer built ONLY from the real selection the Atrium published. */
function companionFacilityBrief(selection) {
  if (!selection) return "";
  const lines = [];
  lines.push(`**${selection.label}** is ${String(selection.state || "UNKNOWN")} — ${selection.text || "no status text reported"}.`);
  if (selection.detail) lines.push(selection.detail);
  if (selection.component) lines.push(`**Component:** ${selection.component}`);
  if (Array.isArray(selection.endpoints) && selection.endpoints.length) {
    lines.push(`**Endpoints:** ${selection.endpoints.join(" · ")}`);
  }
  if (Array.isArray(selection.dependsOn)) {
    lines.push(`**Depends on:** ${selection.dependsOn.length ? selection.dependsOn.join(" · ") : "nothing else"}`);
  }
  if (Array.isArray(selection.pipelines) && selection.pipelines.length) {
    lines.push(`**Pipelines:** ${selection.pipelines.join(" · ")}`);
  }
  if (selection.activity) lines.push(`**Live activity:** ${selection.activity}`);
  lines.push("_State read from the Atrium's live status poll. Unknown stays unknown._");
  return lines.join("\n\n");
}

function companionExplainFacility() {
  const selection = companionAtriumContext();
  if (!selection) {
    companionChatAdd("assistant", "Select a facility in the Atrium first — then I can read its real component, endpoints, dependencies and live state.", "atrium");
    return false;
  }
  companionChatAdd("user", `Explain ${selection.label}.`);
  companionChatAdd("assistant", companionFacilityBrief(selection), "atrium · live state");
  return true;
}

async function companionHealthAnswer() {
  companionChatAdd("user", "Summarize the current system health.");
  const thinking = companionChatThinking("Reading /system/health…");
  companionSetChatBusy(true);
  try {
    const health = await requestJson("/system/health");
    companionChatClearThinking();
    const parts = [];
    const push = (label, key) => {
      const value = health && health[key];
      if (value === undefined || value === null || value === "") return;
      parts.push(`- **${label}:** ${typeof value === "object" ? JSON.stringify(value) : value}`);
    };
    push("Status", "status");
    push("CPU", "cpu_percent");
    push("Memory", "memory_percent");
    push("Disk", "disk_percent");
    push("Uptime", "uptime");
    push("Modules", "modules");
    push("Tasks", "tasks");
    if (!parts.length) {
      const keys = health && typeof health === "object" ? Object.keys(health).slice(0, 8) : [];
      keys.forEach((key) => {
        const value = health[key];
        if (["string", "number", "boolean"].includes(typeof value)) parts.push(`- **${key.replace(/_/g, " ")}:** ${value}`);
      });
    }
    companionChatAdd(
      "assistant",
      parts.length
        ? `System health, read now from the server:\n\n${parts.join("\n")}`
        : "The health endpoint answered, but it reported no scalar fields I can show. Nothing is fabricated here.",
      "system/health · live",
    );
    companionSetState("success", "Health read from the server");
    companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS);
  } catch (error) {
    companionChatClearThinking();
    companionChatAdd(
      "assistant",
      `I could not read /system/health: ${String(error && error.message ? error.message : error)}. I am not going to guess the system is healthy.`,
      "error",
    );
    companionSetState("error", "Health read failed");
  } finally {
    companionSetChatBusy(false);
    if (thinking) companionChatScroll();
  }
}

function companionAttentionAnswer() {
  companionChatAdd("user", "What needs attention right now?");
  if (!window.NovaAtrium || typeof window.NovaAtrium.summary !== "function") {
    companionChatAdd("assistant", "The Atrium is not available in this build, so I cannot report facility attention state.", "atrium unavailable");
    return;
  }
  let summary = null;
  try { summary = window.NovaAtrium.summary(); } catch (_) { summary = null; }
  if (!summary || !summary.total) {
    companionChatAdd("assistant", "The Atrium has not read a status yet. Open Atrium and let it poll, then ask again — I will not invent a health summary.", "atrium · no read yet");
    return;
  }
  const attention = Array.isArray(summary.attention) ? summary.attention : [];
  if (!attention.length) {
    companionChatAdd(
      "assistant",
      `All ${summary.total} facilities report a known, non-failing state (${summary.counts.ONLINE} online, ${summary.counts.IDLE} idle, ${summary.counts.UNKNOWN} unknown). Nothing needs attention from the current poll.`,
      "atrium · live poll",
    );
    return;
  }
  const rows = attention.map((item) => `- **${item.label} — ${item.state}:** ${item.text}`);
  companionChatAdd(
    "assistant",
    `From the Atrium's current status poll, ${attention.length} of ${summary.total} facilities need a look:\n\n${rows.join("\n")}`,
    "atrium · live poll",
  );
}

async function companionAsk(text) {
  const message = String(text || "").trim();
  if (!message || companionRuntime.chatBusy) return false;
  const input = byId("companionChatInput");
  if (input) input.value = "";
  companionChatAdd("user", message);
  companionChatThinking("Nova is thinking…");
  companionSetChatBusy(true);
  companionSetState("thinking", message.slice(0, 90));
  try {
    const data = await requestJson("/ask", { request: message });
    companionChatClearThinking();
    const answer = typeof extractAnswerText === "function"
      ? extractAnswerText(data, "The brain returned no answer text for this request.")
      : "The brain returned no answer text for this request.";
    const payload = data && data.data && typeof data.data === "object" ? data.data : data;
    const waiting = Boolean(payload && (payload.status === "waiting_for_approval" || payload.status === "waiting_for_phone_bridge" || payload.approval));
    const route = data && (data.route || data.intent) ? String(data.route || data.intent) : "answer";
    companionChatAdd(
      "assistant",
      waiting
        ? `${answer}\n\n_This plan needs your approval before anything runs. Open Chat to review and approve it._`
        : answer,
      waiting ? `${route} · awaiting approval` : route,
    );
    if (typeof state === "object" && state) {
      state.lastText = answer;
      state.lastQuery = message;
    }
    if (waiting) {
      companionSetState("waiting_for_approval", "A plan is waiting for your approval");
    } else {
      companionSetState("success", "Answer ready");
      companionReturnToIdle(COMPANION_SUCCESS_DWELL_MS);
    }
    return true;
  } catch (error) {
    companionChatClearThinking();
    const reason = String(error && error.message ? error.message : error);
    companionChatAdd("assistant", `That request failed: ${reason}. Nothing was executed.`, "error");
    companionSetState("error", reason);
    return false;
  } finally {
    companionSetChatBusy(false);
    companionChatScroll();
    const field = byId("companionChatInput");
    if (field && typeof field.focus === "function") field.focus();
  }
}

function companionChatSeed() {
  const log = byId("companionChatLog");
  if (!log) return;
  companionClearNode(log);
  if (!companionRuntime.chat.length) {
    companionRuntime.chat.push({
      role: "assistant",
      text: "I am NOVA. I read the same live activity channel the rest of NovaControl uses, and I answer through the same brain as Chat. Select a facility in the Atrium and ask me about it, or ask for system health.",
      meta: "presence",
      at: Date.now(),
    });
  }
  companionRuntime.chat.forEach((turn) => log.appendChild(companionChatBubble(turn)));
  companionRenderSuggestions();
  companionChatScroll();
}

/* ── Companion workspace: current operation, timeline, context ─────────── */

function companionTimelineEntries() {
  let live = [];
  if (window.NovaActivity && typeof window.NovaActivity.snapshot === "function") {
    live = window.NovaActivity.snapshot();
  }
  const seen = new Set(live.map((entry) => entry && entry.id));
  const restored = companionRuntime.timeline.filter((entry) => entry && !seen.has(entry.id));
  return live.concat(restored)
    .filter((entry) => entry && entry.state !== "idle")
    .sort((a, b) => (Number(b.startedAt) || 0) - (Number(a.startedAt) || 0))
    .slice(0, COMPANION_TIMELINE_LIMIT);
}

function companionRestoreTimeline() {
  let raw = "";
  try { raw = sessionStorage.getItem(COMPANION_TIMELINE_KEY) || ""; } catch (_) { return; }
  if (!raw) return;
  try {
    const stored = JSON.parse(raw);
    if (!Array.isArray(stored)) throw new Error("not a list");
    companionRuntime.timeline = stored
      .filter((entry) => entry && typeof entry === "object" && entry.id)
      .slice(0, COMPANION_TIMELINE_LIMIT)
      .map((entry) => (entry.terminal ? entry : {
        ...entry,
        state: "cancelled",
        label: "Interrupted",
        description: "The page was reloaded before this operation reported a result.",
        status: "cancelled",
        terminal: true,
      }));
  } catch (_) {
    try { sessionStorage.removeItem(COMPANION_TIMELINE_KEY); } catch (__) { /* storage unavailable */ }
  }
}

function companionPersistTimeline() {
  const entries = companionTimelineEntries();
  companionRuntime.timeline = entries.slice(0, COMPANION_TIMELINE_LIMIT);
  try {
    sessionStorage.setItem(COMPANION_TIMELINE_KEY, JSON.stringify(companionRuntime.timeline));
  } catch (_) { /* storage unavailable: the live store still holds this session */ }
  if (companionRuntime.panelOpen) companionRenderPanel();
}

function companionEl(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function companionClearNode(node) {
  if (!node) return;
  while (node.firstChild) node.removeChild(node.firstChild);
}

function companionAtriumContext() {
  if (!window.NovaAtrium || typeof window.NovaAtrium.selection !== "function") return null;
  try { return window.NovaAtrium.selection(); } catch (_) { return null; }
}

function companionConversationContext() {
  let turns = [];
  try {
    const raw = localStorage.getItem("novacontrol.chatHistory");
    const parsed = raw ? JSON.parse(raw) : null;
    if (Array.isArray(parsed)) turns = parsed;
  } catch (_) { /* unreadable history is reported as none, never invented */ }
  const clean = turns.filter((turn) => turn && typeof turn.text === "string" && turn.text.trim());
  return clean.slice(-2).map((turn) => ({
    role: turn.role === "assistant" ? "Nova" : "You",
    text: turn.text.trim().slice(0, 180),
  }));
}

function companionElapsedText(startedAt) {
  const started = Number(startedAt);
  if (!Number.isFinite(started) || started <= 0) return "";
  const seconds = Math.max(0, Math.round((Date.now() - started) / 1000));
  if (seconds < 60) return `${seconds}s`;
  return `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

function companionRenderPanel() {
  if (!companionRuntime.mounted) return;
  const row = COMPANION_STATES[companionRuntime.state] || COMPANION_STATES.idle;
  const stateNode = byId("companionPanelState");
  if (stateNode) {
    stateNode.textContent = row.label;
    stateNode.dataset.tone = row.tone;
  }
  const detailNode = byId("companionPanelDetail");
  if (detailNode) detailNode.textContent = companionRuntime.detail || "No operation detail reported.";

  let startedAt = 0;
  let transport = "";
  if (window.NovaActivity) {
    try {
      const main = window.NovaActivity.getState("main");
      if (main && main.startedAt) startedAt = main.startedAt;
      const diagnostics = window.NovaActivity.diagnostics ? window.NovaActivity.diagnostics() : null;
      if (diagnostics && diagnostics.transport) transport = diagnostics.transport;
    } catch (_) { /* the panel still shows the companion's own state */ }
  }
  const elapsed = byId("companionPanelElapsed");
  if (elapsed) elapsed.textContent = companionElapsedText(startedAt);
  const transportNode = byId("companionPanelTransport");
  if (transportNode) {
    transportNode.textContent = transport === "connected"
      ? "Live activity channel connected"
      : transport === "closed"
        ? "Live activity channel closed — timeline may be stale"
        : transport === "reconnecting"
          ? "Reconnecting to the live activity channel…"
          : "Activity channel state unknown";
    transportNode.dataset.state = transport || "unknown";
  }

  const context = byId("companionContext");
  if (context) {
    companionClearNode(context);
    const atrium = companionAtriumContext();
    if (atrium) {
      const card = companionEl("div", "companion-context-card");
      const cardHead = companionEl("div", "companion-context-head");
      cardHead.appendChild(companionEl("strong", "", `Atrium · ${atrium.label || atrium.key || "facility"}`));
      cardHead.appendChild(companionEl("span", "companion-context-state", atrium.state || "UNKNOWN"));
      card.appendChild(cardHead);
      card.appendChild(companionEl("p", "", atrium.detail || atrium.reason || "No facility detail reported."));
      const open = companionEl("button", "companion-context-open", "Open workspace");
      open.type = "button";
      open.addEventListener("click", () => {
        companionClosePanel();
        const target = atrium.target || "";
        if (target && window.NovaAtrium && typeof window.NovaAtrium.navigate === "function") {
          window.NovaAtrium.navigate(target);
        }
      });
      card.appendChild(open);
      context.appendChild(card);
    }
    const turns = companionConversationContext();
    if (turns.length) {
      turns.forEach((turn) => {
        const card = companionEl("div", "companion-context-turn");
        card.appendChild(companionEl("strong", "", turn.role));
        card.appendChild(companionEl("p", "", turn.text));
        context.appendChild(card);
      });
    }
    if (!atrium && !turns.length) {
      context.appendChild(companionEl("p", "companion-empty", "No Atrium facility is selected. Pick one on the map to pin its live state here."));
    }
  }

  const timeline = byId("companionTimeline");
  if (timeline) {
    companionClearNode(timeline);
    const entries = companionTimelineEntries();
    if (!entries.length) {
      const empty = companionEl("li", "companion-empty", "No operations in this tab yet.");
      timeline.appendChild(empty);
    } else {
      entries.forEach((entry) => {
        const item = companionEl("li", "companion-timeline-row");
        item.dataset.state = entry.state || "unknown";
        const head = companionEl("div", "companion-timeline-head");
        head.appendChild(companionEl("span", "companion-timeline-state", String(entry.state || "unknown").toUpperCase()));
        head.appendChild(companionEl("strong", "", entry.label || "Operation"));
        const when = Number(entry.updatedAt || entry.startedAt);
        head.appendChild(companionEl("time", "companion-timeline-time", Number.isFinite(when)
          ? new Date(when).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
          : ""));
        item.appendChild(head);
        if (entry.description) item.appendChild(companionEl("p", "companion-timeline-detail", entry.description));
        timeline.appendChild(item);
      });
    }
  }
}

function companionStartTick() {
  if (companionRuntime.tick !== null) return;
  companionRuntime.tick = setInterval(companionRenderPanel, 1000);
}

function companionStopTick() {
  if (companionRuntime.tick === null) return;
  clearInterval(companionRuntime.tick);
  companionRuntime.tick = null;
}

function companionOpenPanel() {
  const panel = byId("companionPanel");
  if (!panel) return false;
  panel.hidden = false;
  panel.dataset.state = companionRuntime.state;
  companionRuntime.panelOpen = true;
  const button = byId("companionDetailsButton");
  if (button) button.setAttribute("aria-expanded", "true");
  companionPersistTimeline();
  companionChatSeed();
  companionRenderPanel();
  companionStartTick();
  const close = byId("companionPanelClose");
  if (close && typeof close.focus === "function") close.focus();
  return true;
}

function companionClosePanel() {
  const panel = byId("companionPanel");
  if (!panel) return false;
  if (panel.hidden) return false;
  panel.hidden = true;
  companionRuntime.panelOpen = false;
  companionStopTick();
  const button = byId("companionDetailsButton");
  if (button) {
    button.setAttribute("aria-expanded", "false");
    if (typeof button.focus === "function") button.focus();
  }
  return true;
}

function companionExplainAtrium() {
  const selection = companionAtriumContext();
  if (!selection) {
    if (typeof showToast === "function") showToast("Open the Atrium and select a facility first.");
    return false;
  }
  companionOpenPanel();
  companionRenderPanel();
  // A real explanation, built from the selection the Atrium published — it
  // appears in the conversation instead of only pointing at a context card.
  companionExplainFacility();
  const log = byId("companionChatLog");
  if (log && typeof log.scrollIntoView === "function") log.scrollIntoView({ block: "nearest" });
  return true;
}

/* A final voice transcript from voice.js, routed into the same conversation
 * path as a typed message. */
function companionSubmitTranscript(text) {
  const message = String(text || "").trim();
  if (!message) return false;
  const field = byId("companionChatInput");
  if (field) field.value = message;
  return companionAsk(message);
}

/* ── Avatar Lab import ─────────────────────────────────────────
 *
 * The Avatar Lab exports a portable definition. We accept its declared schema,
 * never guess at an arbitrary JSON file, and report exactly which fields drove
 * the render and which were ignored — an import that silently drops half a
 * definition is a lie about what the companion looks like.
 */

function companionHex(value) {
  return typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value.trim()) ? value.trim() : "";
}

function companionNumber(value, min, max) {
  const number = typeof value === "number" ? value : Number.NaN;
  if (!Number.isFinite(number)) return null;
  if (number < min || number > max) return Number.isFinite(number) ? Math.min(max, Math.max(min, number)) : null;
  return number;
}

/* Build the render-ready avatar from an Avatar Lab definition. Pure: no DOM
 * access, so it is the one thing a test can drive directly. */
function companionAvatarFromDefinition(definition) {
  if (!definition || typeof definition !== "object" || Array.isArray(definition)) {
    return { ok: false, reason: "the file is not a JSON object." };
  }
  if (definition.schema !== COMPANION_AVATAR_SCHEMA) {
    return {
      ok: false,
      reason: `expected the Avatar Lab schema "${COMPANION_AVATAR_SCHEMA}", found ${JSON.stringify(definition.schema || "")}.`,
    };
  }
  if (definition.schemaVersion !== undefined && definition.schemaVersion !== 1) {
    return { ok: false, reason: `schema version ${String(definition.schemaVersion)} is not supported (expected 1).` };
  }

  const colors = definition.colors && typeof definition.colors === "object" ? definition.colors : {};
  const body = companionHex(colors.body);
  const eyes = companionHex(colors.eyes);
  if (colors.body !== undefined && !body) {
    return { ok: false, reason: "colors.body is not a #rrggbb colour." };
  }
  if (colors.eyes !== undefined && !eyes) {
    return { ok: false, reason: "colors.eyes is not a #rrggbb colour." };
  }

  const neutral = definition.expressions && definition.expressions.neutral;
  const eyeDef = neutral && neutral.eyes && typeof neutral.eyes === "object" ? neutral.eyes : {};
  const left = eyeDef.left && typeof eyeDef.left === "object" ? eyeDef.left : {};
  const right = eyeDef.right && typeof eyeDef.right === "object" ? eyeDef.right : {};

  const ignored = [];
  const geometry = COMPANION_GEOMETRY;
  const width = companionNumber(left.width ?? right.width, 0.05, 40);
  const height = companionNumber(left.height ?? right.height, 0.05, 40);
  const spacing = companionNumber(eyeDef.spacing, 1, 80);
  // The lab's eye units are its own scale, so an absolute comparison with this
  // viewBox is meaningless. Normalise against the eye's size RELATIVE to the
  // gap it sits in: that ratio is unit-free, so a wide-set or narrow-set avatar
  // keeps its proportions here without guessing a conversion factor.
  const baseRatioX = geometry.eyeBaseRx / geometry.eyeSpacing;
  const baseRatioY = geometry.eyeBaseRy / geometry.eyeSpacing;
  const clampScale = (value) => Number(Math.min(1.45, Math.max(0.65, value)).toFixed(3));
  const eyeScaleX = width === null || spacing === null
    ? 1
    : clampScale((width / spacing) / baseRatioX);
  const eyeScaleY = height === null || spacing === null
    ? 1
    : clampScale((height / spacing) / baseRatioY);
  const spacingScale = spacing === null ? 1 : Math.min(1.6, Math.max(0.7, spacing / geometry.eyeSpacing));
  const angle = companionNumber(left.angle ?? right.angle, -45, 45) || 0;

  if (Array.isArray(definition.animations) || (definition.animations && Object.keys(definition.animations).length)) {
    ignored.push("animations");
  }
  if (definition.body && definition.body.nodes && definition.body.nodes.length) {
    ignored.push("body.nodes");
  }

  const name = typeof definition.name === "string" && definition.name.trim() ? definition.name.trim().slice(0, 32) : "";

  return {
    ok: true,
    avatar: {
      name: name || COMPANION_DEFAULT_AVATAR.name,
      body: body || COMPANION_DEFAULT_AVATAR.body,
      eyes: eyes || COMPANION_DEFAULT_AVATAR.eyes,
      eyeScaleX,
      eyeScaleY,
      eyeSpacing: Number(spacingScale.toFixed(3)),
      eyeAngle: angle,
      source: "avatar-lab",
    },
    ignored,
  };
}

/* Apply an imported definition to the live companion. */
function companionApplyAvatarDefinition(definition, options = {}) {
  const result = companionAvatarFromDefinition(definition);
  if (!result.ok) return result;
  companionRuntime.avatar = { ...result.avatar };
  companionApplyAvatarName();
  companionPaint();
  if (options.persist !== false) {
    try {
      localStorage.setItem(COMPANION_AVATAR_KEY, JSON.stringify(definition));
    } catch (_) { /* storage unavailable: the import still applies this session */ }
  }
  return { ok: true, name: companionRuntime.avatar.name, ignored: result.ignored, source: "avatar-lab" };
}

function companionApplyAvatarName() {
  const node = byId("companionName");
  if (node) node.textContent = companionRuntime.avatar.name;
  const title = byId("companionPanelTitle");
  if (title) title.textContent = companionRuntime.avatar.name;
  const stage = byId("companionStage");
  if (stage) stage.dataset.avatarSource = companionRuntime.avatar.source;
}

function companionRestoreAvatar() {
  let raw = "";
  try { raw = localStorage.getItem(COMPANION_AVATAR_KEY) || ""; } catch (_) { return; }
  if (!raw) return;
  try {
    const definition = JSON.parse(raw);
    const result = companionAvatarFromDefinition(definition);
    if (result.ok) {
      companionRuntime.avatar = { ...result.avatar };
      return;
    }
    localStorage.removeItem(COMPANION_AVATAR_KEY); // a bad stored blob must not stick
  } catch (_) {
    try { localStorage.removeItem(COMPANION_AVATAR_KEY); } catch (_) { /* nothing to clear */ }
  }
}

async function companionImportFile(file) {
  // The sidebar companion keeps its own in-house character, so this control
  // reads a definition itself. The floating Bible Strong companion has a
  // separate loader that goes through the official runtime.
  if (!file) return;
  let text = "";
  try {
    text = await file.text();
  } catch (error) {
    showToast("Avatar not imported — the file could not be read.");
    return;
  }
  let definition = null;
  try {
    definition = JSON.parse(text);
  } catch (error) {
    showToast("Avatar not imported — the file is not valid JSON.");
    return;
  }
  const result = companionApplyAvatarDefinition(definition);
  if (!result.ok) {
    showToast(`Avatar not imported — ${result.reason}`);
    return;
  }
  const ignored = result.ignored && result.ignored.length ? ` (kept built-in ${result.ignored.join(", ")})` : "";
  showToast(`Companion now wearing ${result.name} from the Avatar Lab${ignored}.`);
}

/* ── Motion controls ─────────────────────────────────────────── */

function companionSetPaused(paused, options = {}) {
  companionRuntime.paused = Boolean(paused);
  const button = byId("companionPauseButton");
  if (button) {
    button.setAttribute("aria-pressed", companionRuntime.paused ? "true" : "false");
    button.textContent = companionRuntime.paused ? "Motion off" : "Motion on";
    button.title = companionRuntime.paused
      ? "Ambient motion is off. The core still follows real NovaControl activity."
      : "Pause the core's ambient motion (aura, orbits and particles).";
  }
  const stage = byId("companionStage");
  if (stage) stage.dataset.motion = companionRuntime.paused ? "paused" : "on";
  const panel = byId("companionPanel");
  if (panel) panel.dataset.motion = companionRuntime.paused ? "paused" : "on";
  if (options.persist !== false) {
    try {
      localStorage.setItem(COMPANION_STATE_KEY, companionRuntime.paused ? "paused" : "on");
    } catch (_) { /* storage unavailable */ }
  }
  companionPaint();
  return companionRuntime.paused;
}

function companionTogglePaused() {
  return companionSetPaused(!companionRuntime.paused);
}

/* ── Mount ───────────────────────────────────────────────────── */

function companionBind(node, event, handler) {
  if (!node) return;
  node.addEventListener(event, handler);
  companionRuntime.bindings.push({ node, event, handler });
}

function companionUnmount() {
  companionRuntime.bindings.forEach(({ node, event, handler }) => {
    node.removeEventListener(event, handler);
  });
  companionRuntime.bindings = [];
  if (companionRuntime.dwellTimer) {
    clearTimeout(companionRuntime.dwellTimer);
    companionRuntime.dwellTimer = null;
  }
  companionRuntime.activeRuns = 0;
  companionRuntime.autoSleep = null;
  if (typeof companionRuntime.activityUnsubscribe === "function") {
    companionRuntime.activityUnsubscribe();
    companionRuntime.activityUnsubscribe = null;
  }
  companionStopTick();
  companionRuntime.panelOpen = false;
  const panel = byId("companionPanel");
  if (panel) panel.hidden = true;
  if (companionRuntime.motionQuery && companionRuntime.onMotionChange) {
    const query = companionRuntime.motionQuery;
    if (typeof query.removeEventListener === "function") {
      query.removeEventListener("change", companionRuntime.onMotionChange);
    } else if (typeof query.removeListener === "function") {
      query.removeListener(companionRuntime.onMotionChange);
    }
    companionRuntime.onMotionChange = null;
  }
  companionRuntime.mounted = false;
}

function companionOpenChat() {
  companionClosePanel();
  const nav = document.querySelector('.nav-item[data-panel="chatPanel"]');
  if (nav) nav.click();
  const input = byId("chatInput");
  if (input && typeof input.focus === "function") input.focus();
}

function setupCompanion() {
  const stage = byId("companionStage");
  if (!stage) return null;
  // Mounting twice (a script re-run, or a future hot reload) must not leave two
  // loops and two sets of listeners behind.
  if (companionRuntime.mounted) companionUnmount();

  companionRuntime.motionQuery = window.matchMedia
    ? window.matchMedia("(prefers-reduced-motion: reduce)")
    : null;
  companionRuntime.reducedMotion = Boolean(companionRuntime.motionQuery && companionRuntime.motionQuery.matches);

  let storedMotion = "";
  try { storedMotion = localStorage.getItem(COMPANION_STATE_KEY) || ""; } catch (_) { /* storage unavailable */ }
  companionRuntime.paused = storedMotion === "paused";
  companionRestoreAvatar();
  companionRestoreTimeline();
  companionChatRestore();
  companionRuntime.mounted = true;
  companionApplyAvatarName();
  companionSetState("idle");

  companionBind(byId("companionPauseButton"), "click", () => {
    const paused = companionTogglePaused();
    showToast(paused ? "Companion motion paused — state still follows real activity" : "Companion motion resumed");
  });

  companionBind(byId("companionSpeakButton"), "click", () => {
    if (typeof speakLast !== "function") {
      showToast("Speech output is not available in this browser.");
      return;
    }
    if (!state.lastText) {
      showToast("Nothing to read yet — send a message first.");
      return;
    }
    speakLast();
  });

  const fileInput = byId("companionAvatarInput");
  companionBind(byId("companionAvatarButton"), "click", () => {
    if (fileInput && typeof fileInput.click === "function") fileInput.click();
  });
  companionBind(fileInput, "change", () => {
    const file = fileInput && fileInput.files ? fileInput.files[0] : null;
    if (file) companionImportFile(file);
    if (fileInput) fileInput.value = "";
  });

  // The core is a real control: clicking it opens the conversation even when
  // the ambient CSS motion is paused.
  companionBind(byId("companionCore"), "click", () => companionOpenChat());
  companionBind(byId("companionCore"), "keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      companionOpenChat();
    }
  });
  companionBind(byId("novaAvatarStageMount"), "keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      companionOpenPanel();
    }
  });

  companionBind(byId("companionTalkButton"), "click", () => {
    companionOpenPanel();
    const field = byId("companionChatInput");
    if (field && typeof field.focus === "function") field.focus();
  });

  companionBind(byId("companionChatForm"), "submit", (event) => {
    if (event && typeof event.preventDefault === "function") event.preventDefault();
    const field = byId("companionChatInput");
    const text = field ? String(field.value || "").trim() : "";
    if (text) companionAsk(text);
    else if (typeof showToast === "function") showToast("Type a message for Nova first.");
  });
  companionBind(byId("companionChatInput"), "keydown", (event) => {
    if (event && event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      const field = byId("companionChatInput");
      const text = field ? String(field.value || "").trim() : "";
      if (text) companionAsk(text);
    }
  });
  companionBind(byId("companionMicButton"), "click", () => {
    if (!state.recognition) {
      if (typeof showToast === "function") showToast("This browser does not expose microphone input to the page.");
      return;
    }
    if (typeof startVoice !== "function") {
      if (typeof showToast === "function") showToast("Voice input is not available in this build.");
      return;
    }
    startVoice("dictation", "companion");
  });

  companionBind(byId("companionDetailsButton"), "click", () => {
    if (companionRuntime.panelOpen) companionClosePanel();
    else companionOpenPanel();
  });
  companionBind(byId("companionPanelClose"), "click", () => companionClosePanel());
  companionBind(byId("companionPanelChat"), "click", () => companionOpenChat());
  companionBind(byId("companionExplainAtrium"), "click", () => {
    if (!companionExplainAtrium()) return;
    showToast("Reading the selected Atrium facility's real state");
  });
  companionBind(byId("companionPanel"), "keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      companionClosePanel();
    }
  });

  // The OS can flip reduced motion mid-session; the sentinel must follow it live.
  if (companionRuntime.motionQuery) {
    companionRuntime.onMotionChange = (event) => {
      companionRuntime.reducedMotion = Boolean(event.matches);
      companionPaint();
    };
    if (typeof companionRuntime.motionQuery.addEventListener === "function") {
      companionRuntime.motionQuery.addEventListener("change", companionRuntime.onMotionChange);
    } else if (typeof companionRuntime.motionQuery.addListener === "function") {
      companionRuntime.motionQuery.addListener(companionRuntime.onMotionChange);
    }
  }

  // The real tab lifecycle: sleep while inactive, wake on the way back.
  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    companionBind(document, "visibilitychange", companionOnVisibilityChange);
    // A page opened in a background tab never receives a transition event, so
    // its first visibility read is the only signal that it is already inactive.
    if (document.hidden) companionSleepForInactiveTab();
  }
  if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
    companionBind(window, "pageshow", companionOnVisibilityChange);
    companionBind(window, "focus", companionOnVisibilityChange);
  }

  // One subscription to the app-wide activity adapter: every real
  // intent/decision/plan/tool/task/explore/command frame updates the face and
  // the workspace timeline. Unsubscribed on unmount.
  if (window.NovaActivity && typeof window.NovaActivity.subscribe === "function") {
    companionRuntime.activityUnsubscribe = window.NovaActivity.subscribe((scope, view) => {
      if (scope !== "main") return;
      companionOnActivity(view);
      companionPersistTimeline();
      if (companionRuntime.panelOpen) companionRenderSuggestions();
    });
  }

  companionSetPaused(companionRuntime.paused, { persist: false });
  return stage;
}

/* ONE global door for the modules that already own the real work. */
const NovaCompanion = {
  setState: companionSetState,
  onRunStart: companionOnRunStart,
  onProgress: companionOnProgress,
  onActivity: companionOnActivity,
  onRunResult: companionOnRunResult,
  onRunError: companionOnRunError,
  onCompleted: companionOnCompleted,
  onCancelled: companionOnCancelled,
  onUncertainty: companionOnUncertainty,
  openPanel: companionOpenPanel,
  closePanel: companionClosePanel,
  explainAtrium: companionExplainAtrium,
  timeline: () => companionTimelineEntries(),
  ask: companionAsk,
  submitTranscript: companionSubmitTranscript,
  chat: () => companionRuntime.chat.slice(),
  explainFacility: companionExplainFacility,
  healthAnswer: companionHealthAnswer,
  attentionAnswer: companionAttentionAnswer,
  suggestions: companionRenderSuggestions,
  onListening: companionOnListening,
  onListeningEnd: companionOnListeningEnd,
  onSpeechStart: companionOnSpeechStart,
  onSpeechEnd: companionOnSpeechEnd,
  applyAvatarDefinition: companionApplyAvatarDefinition,
  avatarFromDefinition: companionAvatarFromDefinition,
  setPaused: companionSetPaused,
  togglePaused: companionTogglePaused,
  isPaused: () => companionRuntime.paused,
  state: () => companionRuntime.state,
  detail: () => companionRuntime.detail,
  avatar: () => ({ ...companionRuntime.avatar }),
  avatarSchema: COMPANION_AVATAR_SCHEMA,
  unmount: companionUnmount,
  mount: setupCompanion,
  states: COMPANION_STATES,
  transitions: COMPANION_TRANSITIONS,
  canTransition: (from, to) => from === to || Boolean(
    COMPANION_TRANSITIONS[from] && COMPANION_TRANSITIONS[from].includes(to)
  ),
};

// A top-level `const` is a global lexical binding, not a window property; the
// modules that call into the companion read `window.NovaCompanion` so a script
// that failed to load degrades to "no companion updates" instead of throwing
// a ReferenceError inside run().
if (typeof window !== "undefined") window.NovaCompanion = NovaCompanion;
