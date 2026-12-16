/**
 * NOVA's single session store.
 *
 * Sources: the API client's observed request lifecycle, NovaMarket's live SSE
 * events, the overview snapshot, the operator's focus on NOVA's own composer,
 * the browser's speech APIs, and the companion's own real operations (the
 * discovery cycle). Background polls are deliberately excluded by api.ts.
 * There is no heartbeat that invents activity, no random expression and no
 * persisted "running" state after a reload: a step that was running when the
 * page unloaded is restored as cancelled.
 */

import { API_BASE, apiGet, apiPost, onApiActivity } from "../api";
import {
  COMPANION_STATES,
  SUCCESS_HOLD_MS,
  domainEventBelongsTo,
  endpointLabel,
  isWriteMethod,
  reduceCompanion,
  signalForApi,
  stageForPath,
  signalForDomainEvent,
  signalForSnapshot,
  snapshotMayApply,
  successIsEarned,
  type CompanionSignal,
  type CompanionStage,
  type CompanionState,
} from "./model";
import {
  dedupeTimeline,
  groupTimeline,
  interruptTimeline,
  mergeDiscoveryCycles,
  statusTone,
  type OperationGroup,
  type OperationKind,
  type OperationStatus,
  type TimelineStep,
} from "./activity";
import { detectVoiceCapability } from "./voice";
import {
  answerNova,
  type CompanionActivity,
  type CompanionContext,
  type NovaAction,
  type NovaFact,
  type NovaReply,
} from "./conversation";

export type ConversationMessage = {
  id: string;
  role: "operator" | "nova";
  text: string;
  at: number;
  source?: string;
  facts?: NovaFact[];
  action?: NovaAction;
  tone?: "info" | "ok" | "warn" | "bad";
  /** A real request is in flight; the final text replaces this one. */
  pending?: boolean;
};

export type CompanionVoiceState = {
  input: string;
  output: string;
  detail: string;
  listening: boolean;
  speaking: boolean;
  repliesEnabled: boolean;
};

export type CompanionSnapshot = {
  state: CompanionState;
  label: string;
  detail: string;
  stage: CompanionStage;
  at: number;
  entries: TimelineStep[];
  operations: OperationGroup[];
  conversation: ConversationMessage[];
  lastError: { detail: string; at: number } | null;
  lastVerified: { detail: string; at: number } | null;
  pendingApproval: { detail: string; at: number; operationId: string } | null;
  voice: CompanionVoiceState;
  cancellable: boolean;
  inFlight: number;
  operatorFocused: boolean;
  rejectedTransitions: number;
  liveChannel: "connecting" | "open" | "unavailable" | "off";
  startedAt: number;
};

const HISTORY_LIMIT = 60;
const CONVERSATION_LIMIT = 30;
const CONVERSATION_KEY = "novamarket.novaConversation";
const TIMELINE_KEY = "novamarket.novaTimeline";
const VOICE_KEY = "novamarket.novaVoiceReplies";

const EVENT_TYPES = [
  "novamarket.data.ingested",
  "novamarket.data.available",
  "novamarket.data.stale",
  "novamarket.data.unavailable",
  "novamarket.data.freshness_changed",
  "novamarket.forecast.created",
  "novamarket.forecast.completed",
  "novamarket.forecast.generated",
  "novamarket.forecast.evaluated",
  "novamarket.forecast.model.trained",
  "novamarket.forecast.model.validated",
  "novamarket.forecast.model.activated",
  "novamarket.forecast.model.degraded",
  "novamarket.prediction.lifecycle.created",
  "novamarket.prediction.forecast.generated",
  "novamarket.prediction.forecast.confirmed",
  "novamarket.prediction.forecast.evaluated",
  "novamarket.prediction.decision.evidence_ready",
  "novamarket.prediction.abstained",
  "novamarket.policy.degraded",
  "novamarket.regime.detected",
  "novamarket.regime.transitioned",
  "novamarket.portfolio.valuation.updated",
  "novamarket.portfolio.rebalance.proposed",
  "novamarket.portfolio.rebalance.completed",
  "novamarket.agent.cycle.completed",
  "novamarket.research.run.completed",
  "novamarket.optimization.recommendation.created",
  "novamarket.market_event.discovered",
] as const;

function readStorage(storage: "localStorage" | "sessionStorage", key: string): any {
  try {
    if (typeof window === "undefined") return null;
    const raw = window[storage].getItem(key);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function writeStorage(storage: "localStorage" | "sessionStorage", key: string, value: unknown): void {
  try {
    if (typeof window === "undefined") return;
    if (value === null || value === undefined) window[storage].removeItem(key);
    else window[storage].setItem(key, JSON.stringify(value));
  } catch {
    /* storage can be disabled; history is a convenience, never a dependency */
  }
}

function isTimelineStep(value: any): value is TimelineStep {
  return (
    value &&
    typeof value === "object" &&
    typeof value.id === "string" &&
    typeof value.operationId === "string" &&
    typeof value.label === "string" &&
    typeof value.detail === "string" &&
    typeof value.at === "number" &&
    ["running", "waiting", "completed", "failed", "cancelled"].includes(value.status)
  );
}

function loadTimeline(): TimelineStep[] {
  const raw = readStorage("sessionStorage", TIMELINE_KEY);
  if (!Array.isArray(raw)) return [];
  const rows = raw.filter(isTimelineStep).slice(0, HISTORY_LIMIT);
  return dedupeTimeline(interruptTimeline(rows));
}

function loadConversation(): ConversationMessage[] {
  const raw = readStorage("localStorage", CONVERSATION_KEY);
  if (!Array.isArray(raw)) return [];
  return raw
    .filter(
      (row: any) =>
        row &&
        typeof row.id === "string" &&
        (row.role === "operator" || row.role === "nova") &&
        typeof row.text === "string" &&
        typeof row.at === "number",
    )
    .slice(-CONVERSATION_LIMIT)
    .map((row: ConversationMessage) => ({ ...row, pending: false }));
}

function loadVoicePreference(): boolean {
  const raw = readStorage("localStorage", VOICE_KEY);
  return raw === true;
}

let state: CompanionState = "idle";
let detail = "";
let stage: CompanionStage = "idle";
let at = Date.now();
let entries: TimelineStep[] = loadTimeline();
let conversation: ConversationMessage[] = loadConversation();
let lastError: { detail: string; at: number } | null = null;
let lastVerified: { detail: string; at: number } | null = null;
let pendingApproval: { detail: string; at: number; operationId: string } | null = null;
let inFlight = 0;
let operatorFocused = false;
let rejectedTransitions = 0;
let liveChannel: CompanionSnapshot["liveChannel"] = "off";
let startedAt = 0;
let operationSeq = 0;

let voiceCapability = detectVoiceCapability();
let voiceNote: string | null = null;
let voiceListening = false;
let voiceSpeaking = false;
let voiceReplies = loadVoicePreference();

let cached: CompanionSnapshot | null = null;
const listeners = new Set<() => void>();

let refCount = 0;
let teardown: Array<() => void> = [];
let stream: EventSource | null = null;
let retryTimer: ReturnType<typeof setTimeout> | null = null;
let successTimer: ReturnType<typeof setTimeout> | null = null;
let linkDown = false;
let linkErrorAt = 0;
/** A snapshot signal that arrived while observed work was in flight. */
let pendingSnapshot: CompanionSignal | null = null;

/** The observed requests behind the in-flight count, used for correlation. */
type ObservedOperation = {
  method: string;
  path: string;
  stage: CompanionStage;
  write: boolean;
  startedAt: number;
  operationId: string;
};
let observedOperations: ObservedOperation[] = [];
let lastDomainKey = "";
let lastDomainAt = 0;
/** The stage of the companion's own operation, while one is really running. */
let activeCompanionStage: CompanionStage | null = null;

/** Real cancellers registered by a companion operation (the discovery cycle). */
const cancellers = new Map<string, () => void>();
/** The human name of an operation, attached to its timeline steps. */
const operationLabels = new Map<string, string>();
let discoveryController: AbortController | null = null;

function newOperationId(prefix: string): string {
  operationSeq += 1;
  return `${prefix}-${Date.now().toString(36)}-${operationSeq}`;
}

/** Automatic ingestion is desk background work, not the operator's task. */
function isBackgroundWrite(path: string): boolean {
  return String(path || "").startsWith("/market/data/ingest");
}

function buildVoice(): CompanionVoiceState {
  return {
    input: voiceCapability.input,
    output: voiceCapability.output,
    detail: voiceNote || voiceCapability.detail,
    listening: voiceListening,
    speaking: voiceSpeaking,
    repliesEnabled: voiceReplies,
  };
}

function build(): CompanionSnapshot {
  return {
    state,
    label: COMPANION_STATES[state].label,
    detail,
    stage,
    at,
    entries,
    operations: groupTimeline(entries),
    conversation,
    lastError,
    lastVerified,
    pendingApproval,
    voice: buildVoice(),
    cancellable: cancellers.size > 0,
    inFlight,
    operatorFocused,
    rejectedTransitions,
    liveChannel,
    startedAt,
  };
}

function snapshot(): CompanionSnapshot {
  if (!cached) cached = build();
  return cached;
}

function notify(): void {
  cached = build();
  listeners.forEach((listener) => {
    try {
      listener();
    } catch {
      /* one broken subscriber must not stop the others */
    }
  });
}

export function subscribeCompanion(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function getCompanionSnapshot(): CompanionSnapshot {
  return snapshot();
}

/** The activity shape the reply engine reads; it never imports the store. */
export function companionActivity(snapshot: CompanionSnapshot = getCompanionSnapshot()): CompanionActivity {
  const latest = snapshot.operations[0]
    ? {
        label: snapshot.operations[0].label,
        detail: snapshot.operations[0].steps[0]?.detail || "",
        status: snapshot.operations[0].status,
        at: snapshot.operations[0].steps[0]?.at || snapshot.operations[0].startedAt,
      }
    : null;
  return {
    state: snapshot.state,
    label: snapshot.label,
    detail: snapshot.detail,
    inFlight: snapshot.inFlight,
    liveChannel: snapshot.liveChannel,
    cancellable: snapshot.cancellable,
    latest,
    recent: snapshot.operations.slice(1, 4).map((group) => ({
      label: group.label,
      detail: group.steps[0]?.detail || "",
      status: group.status,
      at: group.steps[0]?.at || group.startedAt,
    })),
    approvalPending: snapshot.pendingApproval,
    voice: {
      input: snapshot.voice.input,
      output: snapshot.voice.output,
      detail: snapshot.voice.detail,
      listening: snapshot.voice.listening,
      speaking: snapshot.voice.speaking,
      repliesEnabled: snapshot.voice.repliesEnabled,
    },
  };
}

function clearSuccessTimer(): void {
  if (successTimer) clearTimeout(successTimer);
  successTimer = null;
}

function scheduleSuccessSettle(): void {
  clearSuccessTimer();
  successTimer = setTimeout(() => {
    successTimer = null;
    // Reads may still be settling after a write; they must not erase the
    // confirmed task before the operator has had the full hold. A companion
    // operation that is still running also owns the face until it settles.
    if (state !== "success" || cancellers.size > 0) return;
    state = "idle";
    detail = "";
    stage = "idle";
    at = Date.now();
    notify();
    applyPendingSnapshot();
  }, SUCCESS_HOLD_MS);
}

function saveTimeline(): void {
  writeStorage("sessionStorage", TIMELINE_KEY, entries.slice(0, HISTORY_LIMIT));
}

function saveConversation(): void {
  writeStorage("localStorage", CONVERSATION_KEY, conversation.slice(-CONVERSATION_LIMIT));
}

export type EntryInput = {
  at?: number;
  operationId?: string;
  operationLabel?: string;
  kind?: OperationKind;
  label: string;
  detail: string;
  tone?: TimelineStep["tone"];
  status?: OperationStatus;
  recordId?: string;
};

export function recordEntry(entry: EntryInput): void {
  const status: OperationStatus = entry.status || "completed";
  const row: TimelineStep = {
    id: `${entry.operationId || "session"}-${entry.at || Date.now()}-${entries.length}`,
    operationId: entry.operationId || "session",
    operationLabel: entry.operationLabel || (entry.operationId ? operationLabels.get(entry.operationId) : undefined),
    at: entry.at || Date.now(),
    label: entry.label,
    detail: entry.detail,
    status,
    tone: entry.tone || statusTone(status),
    kind: entry.kind || "request",
    recordId: entry.recordId,
  };
  entries = dedupeTimeline([row, ...entries]).slice(0, HISTORY_LIMIT);
  saveTimeline();
}

/**
 * The ONE door every source uses. Refuses anything the transition table does
 * not allow and counts it, so a fabricated success never reaches the surface.
 */
export function dispatchCompanion(signal: CompanionSignal | null): boolean {
  if (!signal) return false;
  if (!successIsEarned(state, signal)) {
    // A remote confirmation that arrives while no observed work ran here is
    // ignored. It is a fact about the backend, but it is not this session's
    // completed task and must not turn the face into a verified success.
    if (signal.type === "domain.event") {
      if (state === "success" && inFlight === 0) {
        const idle = reduceCompanion({ state, detail, stage }, { type: "request.settled", state: "idle", detail: "", stage: "idle" });
        if (idle.accepted) {
          state = idle.state;
          detail = idle.detail;
          stage = idle.stage;
          at = idle.at;
          notify();
        }
      }
      return false;
    }
    rejectedTransitions += 1;
    return false;
  }
  if (signal.state === "success" && !signal.verified) {
    rejectedTransitions += 1;
    return false;
  }
  const next = reduceCompanion({ state, detail, stage }, signal);
  if (!next.accepted) {
    rejectedTransitions += 1;
    return false;
  }

  clearSuccessTimer();
  state = next.state;
  detail = next.detail;
  stage = next.stage;
  at = next.at;

  if (next.detail) {
    const kind: OperationKind =
      signal.type === "domain.event"
        ? "event"
        : signal.type === "request.start" || signal.type === "request.ok" || signal.type === "request.error"
          ? "request"
          : signal.type === "operator.focus" || signal.type === "operator.blur"
            ? "operator"
            : signal.type.startsWith("link.")
              ? "link"
              : signal.type.startsWith("voice.")
                ? "voice"
                : "request";
    const operationId =
      signal.operationId ||
      (signal.type === "domain.event" ? "live-events" : signal.type.startsWith("voice.") ? "voice" : "workspace");
    const status: OperationStatus =
      signal.operationStatus ||
      (next.state === "success" ? "completed" : next.state === "error" ? "failed" : "completed");
    recordEntry({
      operationId,
      operationLabel: signal.operationLabel || (signal.type === "domain.event" ? "Live events" : signal.operationId ? undefined : "Workspace"),
      kind,
      label: COMPANION_STATES[next.state].label,
      detail: next.detail,
      tone: signal.operationStatus ? statusTone(status) : next.state === "error" ? "bad" : next.state === "uncertainty" ? "warn" : next.state === "success" ? "ok" : "info",
      status,
      recordId: signal.recordId,
      at: next.at,
    });
  }
  if (next.state === "error") lastError = { detail: next.detail || "Operation failed", at: next.at };
  if (next.state === "success") {
    lastVerified = { detail: next.detail || "Operation confirmed", at: next.at };
    pendingApproval = null;
    scheduleSuccessSettle();
  }
  if (status_of_signal(signal) === "waiting") {
    pendingApproval = {
      detail: (next.detail || "Approval required").replace(/^Approval required\s*—\s*/, ""),
      at: next.at,
      operationId: signal.operationId || "",
    };
  }
  notify();
  applyPendingSnapshot();
  return true;
}

function status_of_signal(signal: CompanionSignal): OperationStatus | null {
  return signal.operationStatus || null;
}

/**
 * Status signals are not allowed to interrupt work in flight. They wait for the
 * first state that can carry them instead of being dropped, so a stale snapshot
 * that landed during initial load still becomes UNCERTAINTY once the reads settle.
 */
function applyPendingSnapshot(): void {
  if (!pendingSnapshot || !snapshotMayApply(state)) return;
  const signal = pendingSnapshot;
  pendingSnapshot = null;
  dispatchCompanion(signal);
}

/** Acknowledge a held failure. This is an operator action, not a silent poll. */
export function dismissCompanionError(): boolean {
  if (state !== "error") return false;
  clearSuccessTimer();
  state = "idle";
  detail = "";
  stage = "idle";
  at = Date.now();
  lastError = null;
  notify();
  applyPendingSnapshot();
  return true;
}

/** Acknowledge a waiting-for-approval operation without pretending it ran. */
export function dismissCompanionApproval(): boolean {
  if (!pendingApproval) return false;
  pendingApproval = null;
  if (state === "uncertainty") {
    clearSuccessTimer();
    state = "idle";
    detail = "";
    stage = "idle";
    at = Date.now();
    applyPendingSnapshot();
  }
  notify();
  return true;
}

/** Market status read by the desk; never clears a reported failure. */
export function noteOverview(overview: any): void {
  noteLinkRecovered();
  const signal = signalForSnapshot(overview);
  if (!signal) {
    pendingSnapshot = null;
    // A healthy snapshot can clear an uncertainty that came from an older one,
    // but it must never clear an error or a completed-task notification.
    if (state === "uncertainty") {
      dispatchCompanion({ type: "snapshot.ok", state: "idle", detail: "", stage: "idle" });
    }
    return;
  }
  if (!snapshotMayApply(state)) {
    pendingSnapshot = signal;
    return;
  }
  pendingSnapshot = null;
  dispatchCompanion(signal);
}

/** The overview request failed. This is a real link failure, held until recovery. */
export function noteLinkFailure(message?: string): void {
  linkDown = true;
  const text = message?.trim() || "The NovaMarket backend did not answer.";
  const detailText = `Live desk link unavailable — ${text}`;
  if (state === "error" && lastError?.detail === detailText) return;
  const accepted = dispatchCompanion({ type: "link.error", state: "error", detail: detailText, stage: "data" });
  if (accepted) linkErrorAt = lastError?.at || Date.now();
}

/** A real snapshot arrived again. A link-caused error clears itself; no fake success. */
export function noteLinkRecovered(): void {
  if (!linkDown) return;
  linkDown = false;
  if (state === "error" && lastError?.at === linkErrorAt) {
    const next = reduceCompanion({ state, detail, stage }, { type: "link.recovered", state: "idle", detail: "", stage: "idle" });
    if (next.accepted) {
      clearSuccessTimer();
      state = next.state;
      detail = next.detail;
      stage = next.stage;
      at = next.at;
      lastError = null;
      notify();
      applyPendingSnapshot();
    }
  }
}

/**
 * Only NOVA's own composer or microphone calls this. A global focus listener
 * would make the companion appear to listen while the operator types in an
 * unrelated filter.
 */
export function noteOperatorFocus(focused: boolean): void {
  operatorFocused = focused;
  if (focused) {
    if (state === "idle" || state === "success" || state === "uncertainty") {
      dispatchCompanion({
        type: "operator.focus",
        state: "listening",
        detail: "Waiting for an operator instruction",
        stage: "input",
      });
    }
    return;
  }
  if (state !== "listening" || voiceListening) return;
  dispatchCompanion({
    type: "operator.blur",
    state: inFlight > 0 ? "thinking" : "idle",
    detail: inFlight > 0 ? "A request is still in flight" : "",
    stage: inFlight > 0 ? "plan" : "idle",
  });
  applyPendingSnapshot();
}

/* ── Voice ─────────────────────────────────────────────────────────────
 *
 * Every transition here is driven by a real browser event: the recogniser's
 * start, the synthesiser's start/end. Nothing pulses on a timer.
 */

export function noteVoiceListening(listening: boolean, note?: string): void {
  voiceListening = listening;
  if (note) voiceNote = note;
  if (listening) {
    dispatchCompanion({
      type: "voice.listen",
      state: "listening",
      detail: "Listening through the browser microphone — speech is transcribed by the browser",
      stage: "input",
    });
  } else if (state === "listening") {
    dispatchCompanion({
      type: "voice.stop",
      state: inFlight > 0 ? "thinking" : "idle",
      detail: inFlight > 0 ? "A request is still in flight" : "",
      stage: inFlight > 0 ? "plan" : "idle",
    });
  }
  notify();
}

export function noteVoiceError(note: string): void {
  voiceListening = false;
  voiceNote = note;
  notify();
}

export function noteSpeechStart(text: string): void {
  voiceSpeaking = true;
  dispatchCompanion({
    type: "voice.speak",
    state: "speaking",
    detail: text.length > 120 ? `${text.slice(0, 117)}…` : text,
    stage: "audit",
  });
  notify();
}

export function noteSpeechEnd(): void {
  voiceSpeaking = false;
  if (state === "speaking") {
    dispatchCompanion({
      type: "voice.end",
      state: inFlight > 0 ? "thinking" : voiceListening || operatorFocused ? "listening" : "idle",
      detail: inFlight > 0 ? "A request is still in flight" : voiceListening || operatorFocused ? "Waiting for an operator instruction" : "",
      stage: inFlight > 0 ? "plan" : voiceListening || operatorFocused ? "input" : "idle",
    });
  }
  notify();
}

export function setVoiceReplies(enabled: boolean): void {
  voiceReplies = Boolean(enabled);
  writeStorage("localStorage", VOICE_KEY, voiceReplies);
  notify();
}

/* ── Conversation ─────────────────────────────────────────────────────── */

function appendConversation(message: Omit<ConversationMessage, "id" | "at"> & { at?: number }): string {
  const now = Date.now();
  const id = `${message.role}-${now}-${conversation.length}`;
  conversation = [...conversation, { ...message, id, at: message.at || now }].slice(-CONVERSATION_LIMIT);
  saveConversation();
  return id;
}

export function updateConversationMessage(id: string, patch: Partial<ConversationMessage>): void {
  conversation = conversation.map((message) => (message.id === id ? { ...message, ...patch } : message));
  saveConversation();
  notify();
}

/** Append one real operator turn and the grounded answer to it. */
export function askNova(question: string, context: CompanionContext): NovaReply | null {
  const text = String(question || "").trim();
  if (!text) return null;
  const reply = answerNova(text, context);
  appendConversation({ role: "operator", text });
  if (!reply.run) {
    appendConversation({
      role: "nova",
      text: reply.text,
      source: reply.source,
      facts: reply.facts,
      action: reply.action,
      tone: reply.tone,
    });
  }
  notify();
  return reply;
}

export function clearConversation(): void {
  conversation = [];
  saveConversation();
  notify();
}

export function dismissCompanionErrorEntry(): void {
  dismissCompanionError();
}

/* ── Real companion operations ────────────────────────────────────────── */

export type CompanionRunResult = { ok: boolean; cancelled?: boolean; note: string };

/**
 * Run one real NM-05 discovery cycle and record it as this session's operation.
 * There is no order, risk or autonomy path here: the endpoint only scores the
 * configured universe. A refusal for authorization becomes a WAITING step,
 * not an error and never a success.
 */
export async function runCompanionDiscovery(): Promise<CompanionRunResult> {
  if (discoveryController) return { ok: false, note: "A discovery cycle is already running in this workspace." };
  const controller = new AbortController();
  discoveryController = controller;
  const operationId = newOperationId("discovery");
  operationLabels.set(operationId, "NM-05 discovery cycle");
  activeCompanionStage = "forecast";
  cancellers.set(operationId, () => controller.abort());

  dispatchCompanion({
    type: "operation.start",
    state: "analyzing",
    detail: "Running the NM-05 discovery cycle",
    stage: "forecast",
    operationId,
    operationStatus: "running",
  });
  const pendingId = appendConversation({
    role: "nova",
    text: "Running the NM-05 discovery cycle against the configured universe…",
    source: "POST /market/discovery/cycle",
    tone: "info",
    pending: true,
  });
  notify();

  try {
    const result = await apiPost<any>(
      "/market/discovery/cycle",
      { force: true },
      controller.signal,
      { timeoutMs: 120_000, observe: false },
    );
    const cycleId = typeof result?.cycle_id === "string" ? result.cycle_id : "";
    const candidates = typeof result?.candidates === "number" ? result.candidates : null;
    const status = String(result?.status || "completed");
    const detail = `Discovery ${status}${candidates === null ? "" : ` · ${candidates} candidate${candidates === 1 ? "" : "s"}`}${
      cycleId ? ` · ${cycleId}` : ""
    }`;
    const facts: NovaFact[] = [
      { label: "Status", value: status },
      { label: "Candidates", value: candidates === null ? "not reported" : String(candidates), missing: candidates === null },
      { label: "Cycle", value: cycleId || "not reported", missing: !cycleId },
    ];
    dispatchCompanion({
      type: "request.ok",
      state: "success",
      detail: `Confirmed: ${detail}`,
      stage: "audit",
      verified: true,
      operationId,
      operationStatus: "completed",
      recordId: cycleId || undefined,
    });
    updateConversationMessage(pendingId, {
      text:
        candidates === null
          ? `The discovery cycle returned ${status}. The engine did not report a candidate count, so I am not inventing one.${cycleId ? ` Cycle ${cycleId}.` : ""}`
          : `Discovery ${status}: ${candidates} candidate${candidates === 1 ? "" : "s"} scored.${cycleId ? ` Cycle ${cycleId}.` : ""} It is a research pass only — no order was placed.`,
      facts,
      source: "NM-05 discovery · POST /market/discovery/cycle",
      tone: "ok",
      pending: false,
    });
    cancellers.delete(operationId);
    notify();
    return { ok: true, note: detail };
  } catch (error: any) {
    if (error?.name === "AbortError") {
      recordEntry({
        operationId,
        operationLabel: "NM-05 discovery cycle",
        kind: "discovery",
        label: "Cancelled",
        detail: "Cancelled by the operator before a result arrived; the engine may still finish the cycle it started.",
        status: "cancelled",
        tone: "warn",
      });
      dispatchCompanion({
        type: "operation.cancel",
        state: "idle",
        detail: "",
        stage: "idle",
        operationId,
        operationStatus: "cancelled",
      });
      updateConversationMessage(pendingId, {
        text: "I stopped waiting for the discovery cycle at your request. The backend may still finish the cycle it had already started; this client operation is recorded as cancelled, not completed.",
        source: "POST /market/discovery/cycle",
        tone: "warn",
        pending: false,
      });
      cancellers.delete(operationId);
      notify();
      return { ok: false, cancelled: true, note: "Cancelled before a result arrived." };
    }
    const status = typeof error?.status === "number" ? error.status : 0;
    const reason = error?.detail || error?.message || "The discovery cycle was refused.";
    if (status === 403) {
      pendingApproval = { detail: reason, at: Date.now(), operationId };
      dispatchCompanion({
        type: "request.approval",
        state: "uncertainty",
        detail: `Approval required — ${reason}`,
        stage: "forecast",
        operationId,
        operationStatus: "waiting",
      });
      updateConversationMessage(pendingId, {
        text: `The discovery cycle is waiting on operator authorization: ${reason} Nothing was executed.`,
        source: "POST /market/discovery/cycle",
        tone: "warn",
        pending: false,
      });
      cancellers.delete(operationId);
      notify();
      return { ok: false, note: reason };
    }
    dispatchCompanion({
      type: "request.error",
      state: "error",
      detail: `Discovery failed — ${reason}`,
      stage: "forecast",
      operationId,
      operationStatus: "failed",
    });
    updateConversationMessage(pendingId, {
      text: `The discovery cycle failed: ${reason}`,
      source: "POST /market/discovery/cycle",
      tone: "bad",
      pending: false,
    });
    cancellers.delete(operationId);
    notify();
    return { ok: false, note: reason };
  } finally {
    discoveryController = null;
    activeCompanionStage = null;
    cancellers.delete(operationId);
    notify();
  }
}

function decoratedDetail(payload: any, fallback: string): string {
  return payload && typeof payload === "object" && typeof payload.detail === "string" ? payload.detail : fallback;
}

/** Cancel the companion's own in-flight work (client-side abort, reported as such). */
export function cancelCompanionWork(): boolean {
  if (!cancellers.size) return false;
  for (const cancel of [...cancellers.values()]) {
    try {
      cancel();
    } catch {
      /* a canceller that fails must not block the others */
    }
  }
  recordEntry({
    operationId: "operator",
    operationLabel: "Operator controls",
    kind: "operator",
    label: "Cancellation requested",
    detail: "The operator cancelled the in-flight companion request.",
    status: "cancelled",
    tone: "warn",
  });
  notify();
  return true;
}

/* ── Live channel ─────────────────────────────────────────────────────── */

function connectLiveChannel(): void {
  if (stream || retryTimer) return;
  liveChannel = "connecting";
  notify();
  void (async () => {
    try {
      await apiPost("/events/session", {}, undefined, { timeoutMs: 5_000 });
      if (refCount === 0) return;
      stream = new EventSource(`${API_BASE}/events/stream`);
      stream.onopen = () => {
        liveChannel = "open";
        notify();
      };
      stream.onerror = () => {
        stream?.close();
        stream = null;
        liveChannel = "unavailable";
        notify();
        recordEntry({
          operationId: "live-channel",
          operationLabel: "Event stream",
          kind: "link",
          label: "Live channel",
          detail: "The event stream is unavailable; NOVA follows observed request activity only.",
          tone: "warn",
          status: "failed",
        });
        notify();
        if (retryTimer) clearTimeout(retryTimer);
        retryTimer = setTimeout(() => {
          retryTimer = null;
          connectLiveChannel();
        }, 15_000);
      };
      EVENT_TYPES.forEach((type) =>
        stream?.addEventListener(type, (event: MessageEvent) => {
          let payload: any = null;
          try {
            payload = event.data ? JSON.parse(event.data) : null;
          } catch {
            payload = null;
          }
          const signal = signalForDomainEvent(type, Date.now());
          if (!signal) return;

          // A duplicated SSE frame must not create a second timeline row or
          // replay a state. The backend correlation id (or record id) is the
          // event's own identity; no client id is invented here.
          const eventIdentity =
            payload?.correlation_id || payload?.forecast_id || payload?.cycle_id || payload?.decision_id || "";
          const eventKey = `${type}:${eventIdentity}`;
          const eventAt = Date.now();
          if (eventKey === lastDomainKey && eventAt - lastDomainAt < 1_500) return;
          lastDomainKey = eventKey;
          lastDomainAt = eventAt;

          // While one observed write is running, ignore remote events from a
          // different stage. They are real, but they are not this task.
          const activeWrite = [...observedOperations].reverse().find((operation) => operation.write);
          if (activeWrite && !domainEventBelongsTo(type, activeWrite.stage)) return;
          // While our own write is running, only its observed response may
          // confirm success. A same-stage background event is still a real
          // desk fact, but it is not this task's completion.
          if (activeWrite && signal.state === "success") return;
          // The companion's own operation has the same rule: a background
          // event from another desk stage must not steal its state or declare
          // it complete. The event is still recorded as a live fact.
          if (activeCompanionStage && !domainEventBelongsTo(type, activeCompanionStage)) {
            recordEntry({
              operationId: "live-events",
              operationLabel: "Live events",
              kind: "event",
              label: "Live event",
              detail: decoratedDetail(payload, signal.detail),
              status: "completed",
              tone: "info",
            });
            notify();
            return;
          }

          // A live event is a fact, not a new operation. While the operator is
          // reading a confirmed task, every event — including a background
          // ingest failure or a neutral market event — is recorded in the
          // timeline but cannot replace the confirmation until its hold ends.
          // New work enters through observed request activity, never a frame.
          if (state === "success") {
            recordEntry({
              operationId: "live-events",
              operationLabel: "Live events",
              kind: "event",
              label: "Live event",
              detail: decoratedDetail(payload, signal.detail),
              status: "completed",
              tone: "info",
            });
            notify();
            return;
          }

          const decorated =
            payload && typeof payload === "object" && typeof payload.detail === "string"
              ? { ...signal, detail: payload.detail }
              : signal;
          dispatchCompanion({ ...decorated, operationId: "live-events" });
        }),
      );
    } catch {
      liveChannel = "unavailable";
      notify();
    }
  })();
}

/**
 * Reconcile the client timeline with the discovery cycles the backend actually
 * recorded. This runs once per mount, is read-only, and uses the cycle id as
 * identity, so a reload cannot duplicate a row the tab already has.
 */
async function reconcileDiscoveryHistory(): Promise<void> {
  try {
    const body = await apiGet<any>("/market/discovery/status", undefined, undefined, { observe: false });
    const merged = mergeDiscoveryCycles(entries, body?.recent_cycles);
    if (merged !== entries) {
      entries = merged.slice(0, HISTORY_LIMIT);
      saveTimeline();
      notify();
    }
  } catch {
    /* offline: the timeline keeps the records this tab really observed */
  }
}

/**
 * Start the sources. Idempotent and reference-counted: mounting the companion
 * twice cannot leave two streams or two listener sets behind.
 */
export function startCompanionSources(): () => void {
  refCount += 1;
  if (refCount === 1) {
    startedAt = Date.now();
    voiceCapability = detectVoiceCapability();
    const offApi = onApiActivity((activity) => {
      if (activity.phase === "start") {
        inFlight += 1;
        const operationId = newOperationId("req");
        operationLabels.set(operationId, `${String(activity.method || "GET").toUpperCase()} ${endpointLabel(activity.path)}`);
        observedOperations.push({
          method: activity.method,
          path: activity.path,
          stage: stageForPath(activity.path),
          write: isWriteMethod(activity.method),
          startedAt: activity.at,
          operationId,
        });
        // The automatic refresh after a write is not new desk work; neither a
        // read nor a background ingestion may replace the confirmed task
        // while its hold is showing.
        if (state === "success" && (!isWriteMethod(activity.method) || isBackgroundWrite(activity.path))) return;
        dispatchCompanion({
          ...signalForApi(activity),
          operationId,
          operationLabel: `${String(activity.method || "GET").toUpperCase()} ${endpointLabel(activity.path)}`,
        });
        return;
      }
      inFlight = Math.max(0, inFlight - 1);
      let index = -1;
      for (let cursor = observedOperations.length - 1; cursor >= 0; cursor -= 1) {
        const operation = observedOperations[cursor];
        if (operation.method === activity.method && operation.path === activity.path) {
          index = cursor;
          break;
        }
      }
      const observed = index >= 0 ? observedOperations.splice(index, 1)[0] : null;
      const write = isWriteMethod(activity.method);
      const background = isBackgroundWrite(activity.path);
      // A confirmed task owns its hold. Reads triggered by the write (the
      // list refresh after a rename) and automatic ingestion must not turn
      // SUCCESS into THINKING or steal the operator's confirmation.
      if (state === "success" && (!write || background)) return;
      if (background && observedOperations.some((operation) => operation.write)) return;
      if (
        activity.phase === "ok" &&
        !write &&
        inFlight === 0 &&
        (state === "thinking" || state === "analyzing")
      ) {
        const target = operatorFocused ? "listening" : "idle";
        dispatchCompanion({
          type: "request.settled",
          state: target,
          detail: target === "listening" ? "Waiting for an operator instruction" : "",
          stage: target === "listening" ? "input" : "idle",
          at: activity.at,
        });
      }
      const signal = signalForApi(activity);
      if (signal) {
        dispatchCompanion({ ...signal, operationId: observed?.operationId });
        return;
      }
      // A read that settled emits no state, but its timeline row must not stay
      // "running": record its real completion against the same operation.
      if (observed) {
        const duration = Math.max(0, activity.at - observed.startedAt);
        recordEntry({
          operationId: observed.operationId,
          operationLabel: `${observed.method.toUpperCase()} ${endpointLabel(observed.path)}`,
          kind: "request",
          label: "Request completed",
          detail: `${activity.status ?? 200} · ${duration} ms`,
          status: "completed",
          tone: "ok",
          at: activity.at,
        });
        notify();
      }
    });
    connectLiveChannel();
    void reconcileDiscoveryHistory();
    teardown = [
      offApi,
      () => {
        if (retryTimer) clearTimeout(retryTimer);
        retryTimer = null;
        stream?.close();
        stream = null;
        liveChannel = "off";
        clearSuccessTimer();
      },
    ];
    notify();
  }
  let released = false;
  return () => {
    if (released) return;
    released = true;
    refCount = Math.max(0, refCount - 1);
    if (refCount > 0) return;
    teardown.forEach((fn) => {
      try {
        fn();
      } catch {
        /* a source that cannot clean itself must not block teardown */
      }
    });
    teardown = [];
    cancellationReset();
    clearSuccessTimer();
    state = "idle";
    detail = "";
    stage = "idle";
    inFlight = 0;
    operatorFocused = false;
    voiceListening = false;
    voiceSpeaking = false;
    lastError = null;
    lastVerified = null;
    pendingApproval = null;
    rejectedTransitions = 0;
    liveChannel = "off";
    startedAt = 0;
    linkDown = false;
    linkErrorAt = 0;
    pendingSnapshot = null;
    observedOperations = [];
    lastDomainKey = "";
    lastDomainAt = 0;
    notify();
  };
}

function cancellationReset(): void {
  cancellers.clear();
  discoveryController = null;
  operationLabels.clear();
}

/** Test/diagnostic door; the UI never resets the companion directly. */
export function resetCompanion(): void {
  clearSuccessTimer();
  cancellationReset();
  state = "idle";
  detail = "";
  stage = "idle";
  at = Date.now();
  inFlight = 0;
  operatorFocused = false;
  entries = [];
  conversation = [];
  lastError = null;
  lastVerified = null;
  pendingApproval = null;
  rejectedTransitions = 0;
  liveChannel = "off";
  startedAt = 0;
  linkDown = false;
  linkErrorAt = 0;
  pendingSnapshot = null;
  observedOperations = [];
  lastDomainKey = "";
  lastDomainAt = 0;
  voiceListening = false;
  voiceSpeaking = false;
  voiceNote = null;
  activeCompanionStage = null;
  operationLabels.clear();
  writeStorage("sessionStorage", TIMELINE_KEY, null);
  writeStorage("localStorage", CONVERSATION_KEY, null);
  notify();
}
