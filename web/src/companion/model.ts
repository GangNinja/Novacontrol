/**
 * NovaMarket companion — the state model.
 *
 * This module is deliberately free of any import: it is the part of the
 * companion that can be executed and tested without a DOM, a browser or the
 * network. The React surface and the event store consume it; they do not
 * re-derive a state.
 *
 * The rule that matters most: a state is entered only from something the
 * application actually did. There is no interval here, no "thinking" pulse and
 * no random expression. `success` is refused unless work was in flight, which
 * is what stops a completed poll from being reported as a completed task.
 */

export type CompanionState =
  | "idle"
  | "listening"
  | "thinking"
  | "analyzing"
  | "executing"
  | "speaking"
  | "success"
  | "uncertainty"
  | "error";

/** The five truthful states one timeline operation can be in. */
export type CompanionOperationStatus = "running" | "waiting" | "completed" | "failed" | "cancelled";

export const COMPANION_STATE_ORDER: CompanionState[] = [
  "idle",
  "listening",
  "thinking",
  "analyzing",
  "executing",
  "speaking",
  "success",
  "uncertainty",
  "error",
];

export type CompanionStateSpec = {
  label: string;
  /** Visual tone token used by the stylesheet. */
  tone: "idle" | "live" | "busy" | "ok" | "uncertain" | "bad";
  /** Eye openness, gaze offset, head tilt and mouth shape. SVG user units. */
  expression: {
    eyeOpen: number;
    gazeX: number;
    gazeY: number;
    brow: number;
    mouth: string;
    tilt: number;
  };
  /** The restrained ambient layer; state changes select a motion, not a random loop. */
  motion: "rest" | "attend" | "reason" | "scan" | "operate" | "voice" | "settle" | "hesitate" | "fault";
  /** Entry, exit and recovery contract shown in the workspace and tested here. */
  behavior: {
    entry: string;
    exit: string;
    recovery: string;
    /** Set only for a completed-notification state that should not linger. */
    holdMs?: number;
  };
  /** Read out by assistive technology; never decorative text. */
  description: string;
};

/** A completed operation is a notification, not a permanent mode. */
export const SUCCESS_HOLD_MS = 6_500;

/** The desk pipeline, in order, for the workspace's stage rail. */
export const COMPANION_STAGE_ORDER: CompanionStage[] = [
  "input",
  "plan",
  "data",
  "forecast",
  "risk",
  "execute",
  "audit",
];

export const COMPANION_STAGE_LABELS: Record<CompanionStage, string> = {
  idle: "No stage",
  input: "Operator input",
  plan: "Planning",
  data: "Market data",
  forecast: "Forecasting",
  risk: "Risk gate",
  execute: "Paper execution",
  audit: "Audit",
};

/** ONE table: label, expression and accessibility description per state. */
export const COMPANION_STATES: Record<CompanionState, CompanionStateSpec> = {
  idle: {
    label: "Idle",
    tone: "idle",
    expression: { eyeOpen: 1, gazeX: 0, gazeY: 0, brow: 0, mouth: "rest", tilt: 0 },
    motion: "rest",
    behavior: {
      entry: "No observed request is in flight and no unresolved alert is held.",
      exit: "Operator focus, a real request, a domain event or an unhealthy snapshot.",
      recovery: "The next real signal moves the state; returning to idle requires no timer.",
    },
    description: "NovaMarket is idle. Nothing is being ingested, forecast or executed.",
  },
  listening: {
    label: "Listening",
    tone: "live",
    expression: { eyeOpen: 1.14, gazeX: 0, gazeY: -1.2, brow: -2.4, mouth: "small", tilt: -1.5 },
    motion: "attend",
    behavior: {
      entry: "The operator focuses the NOVA command composer; no request has been submitted.",
      exit: "Composer blur, a submitted request or the workspace closing.",
      recovery: "Blur returns to idle, or to thinking while an observed request is still in flight.",
    },
    description: "Listening for an operator instruction. Nothing has been submitted yet.",
  },
  thinking: {
    label: "Thinking",
    tone: "busy",
    expression: { eyeOpen: 0.84, gazeX: 2.6, gazeY: -3.2, brow: -3.6, mouth: "flat", tilt: 2.5 },
    motion: "reason",
    behavior: {
      entry: "An observed read or planning request has started and no result exists yet.",
      exit: "The request settles, fails, or the observed request count reaches zero.",
      recovery: "A failed request becomes error; a settled read returns to idle without claiming success.",
    },
    description: "Planning or reading: a request is in flight and no result exists yet.",
  },
  analyzing: {
    label: "Analyzing",
    tone: "busy",
    expression: { eyeOpen: 0.9, gazeX: -2.2, gazeY: -1.4, brow: -3, mouth: "focus", tilt: -2 },
    motion: "scan",
    behavior: {
      entry: "A real forecast, validation or regime event is being processed.",
      exit: "The analysis event completes or fails.",
      recovery: "Completion can become verified success; a degraded model becomes uncertainty.",
    },
    description: "Validating data or producing a forecast. Results are advisory, not trades.",
  },
  executing: {
    label: "Executing",
    tone: "busy",
    expression: { eyeOpen: 0.78, gazeX: -2.4, gazeY: 1.6, brow: 1.4, mouth: "focus", tilt: 1.5 },
    motion: "operate",
    behavior: {
      entry: "The operator starts an observed mutation that the backend accepted.",
      exit: "The mutation is confirmed, refused or fails.",
      recovery: "An accepted write becomes verified success; a refusal becomes error.",
    },
    description: "Running a committed operation such as an ingestion pass or a paper order.",
  },
  speaking: {
    label: "Speaking",
    tone: "live",
    expression: { eyeOpen: 1.04, gazeX: 0.6, gazeY: -0.6, brow: -2.1, mouth: "talk", tilt: -0.9 },
    motion: "voice",
    behavior: {
      entry: "The browser's speech-synthesis voice reported that it started an utterance.",
      exit: "The utterance ends, is cancelled, or the operator disables voice replies.",
      recovery: "Returns to idle (or listening) when synthesis reports its real end event; no timer invents speech.",
    },
    description: "Reading the answer aloud through the browser's own speech voice.",
  },
  success: {
    label: "Success",
    tone: "ok",
    expression: { eyeOpen: 1.06, gazeX: 0, gazeY: 0, brow: -1.8, mouth: "talk", tilt: -1 },
    motion: "settle",
    behavior: {
      entry: "A write the backend accepted was confirmed with a 2xx response.",
      exit: "A new observed operation starts, the operator dismisses it, or the notification hold ends.",
      recovery: "Returns to idle after the notification hold; never appears without a verified write.",
      holdMs: SUCCESS_HOLD_MS,
    },
    description: "The last operation completed and was confirmed by the backend.",
  },
  uncertainty: {
    label: "Uncertainty",
    tone: "uncertain",
    expression: { eyeOpen: 0.92, gazeX: 1.8, gazeY: 0.4, brow: -0.6, mouth: "small", tilt: 4 },
    motion: "hesitate",
    behavior: {
      entry: "A snapshot or event reports stale data, degraded health, abstention or operator pause.",
      exit: "A newer snapshot or event resolves the condition, or new work starts.",
      recovery: "New work is allowed; a healthy snapshot may return to idle but cannot erase error.",
    },
    description:
      "Evidence is insufficient, data is stale or a model degraded. This is a limitation, not a failure.",
  },
  error: {
    label: "Error",
    tone: "bad",
    expression: { eyeOpen: 0.7, gazeX: 0, gazeY: 1.8, brow: 4.4, mouth: "sad", tilt: -3 },
    motion: "fault",
    behavior: {
      entry: "A request, link or backend event reports a genuine failure.",
      exit: "The operator dismisses it, a new observed operation starts, or the failed link recovers.",
      recovery: "Held until acknowledgement; a healthy poll cannot silently erase it.",
    },
    description: "The last operation failed. The failure is held until new work starts.",
  },
};

/**
 * Allowed transitions. A same-state move is always allowed because it carries a
 * new detail (a later step of the same work), not a new state.
 *
 * `success` is reachable only from work that was actually in flight (or from
 * uncertainty, which is a verified recovery). It is NOT reachable from idle:
 * that is the fabricated-success guard.
 */
export const COMPANION_TRANSITIONS: Record<CompanionState, CompanionState[]> = {
  idle: ["listening", "thinking", "analyzing", "executing", "speaking", "uncertainty", "error"],
  listening: ["idle", "thinking", "analyzing", "executing", "speaking", "uncertainty", "error"],
  thinking: ["idle", "analyzing", "executing", "speaking", "success", "uncertainty", "error"],
  analyzing: ["idle", "thinking", "executing", "speaking", "success", "uncertainty", "error"],
  executing: ["idle", "thinking", "analyzing", "speaking", "success", "uncertainty", "error"],
  speaking: ["idle", "listening", "thinking", "analyzing", "executing", "uncertainty", "error"],
  success: ["idle", "listening", "thinking", "analyzing", "executing", "speaking", "uncertainty", "error"],
  uncertainty: ["idle", "listening", "thinking", "analyzing", "executing", "speaking", "success", "error"],
  error: ["idle", "listening", "thinking", "analyzing", "executing", "speaking", "uncertainty"],
};

export function canTransition(from: CompanionState, to: CompanionState): boolean {
  if (from === to) return true;
  const allowed = COMPANION_TRANSITIONS[from];
  return Array.isArray(allowed) && allowed.includes(to);
}

/** The pipeline stage a signal belongs to, shown in the workspace. */
export type CompanionStage = "idle" | "input" | "plan" | "data" | "forecast" | "risk" | "execute" | "audit";

export type CompanionSignal = {
  /** Canonical signal name, e.g. "request.start" or "domain.event". */
  type: string;
  state: CompanionState;
  detail?: string;
  stage?: CompanionStage;
  /** True when this signal confirms an operation the backend accepted. */
  verified?: boolean;
  at?: number;
  /** The timeline operation this signal belongs to, when there is one. */
  operationId?: string;
  /** The operation's human name, attached to its first timeline step. */
  operationLabel?: string;
  /** The operation's real status; never inferred from the face's state. */
  operationStatus?: CompanionOperationStatus;
  /** The backend record that identifies a completed operation. */
  recordId?: string;
};

export type CompanionReduction = {
  state: CompanionState;
  detail: string;
  stage: CompanionStage;
  accepted: boolean;
  reason?: string;
  at: number;
};

/**
 * Apply one signal to a state. An illegal transition is refused and reported;
 * the caller keeps the previous state rather than overwriting it.
 */
export function reduceCompanion(
  current: { state: CompanionState; detail?: string; stage?: CompanionStage } | null,
  signal: CompanionSignal,
): CompanionReduction {
  const previous = current && current.state ? current.state : "idle";
  const at = typeof signal.at === "number" ? signal.at : Date.now();
  if (!COMPANION_STATES[signal.state]) {
    return {
      state: previous,
      detail: current?.detail || "",
      stage: current?.stage || "idle",
      accepted: false,
      reason: `unknown state "${String(signal.state)}"`,
      at,
    };
  }
  if (!canTransition(previous, signal.state)) {
    return {
      state: previous,
      detail: current?.detail || "",
      stage: current?.stage || "idle",
      accepted: false,
      reason: `${previous} → ${signal.state} is not an allowed transition`,
      at,
    };
  }
  return {
    state: signal.state,
    detail: typeof signal.detail === "string" ? signal.detail : "",
    stage: signal.stage || current?.stage || "idle",
    accepted: true,
    at,
  };
}

/* ── HTTP activity → state ──────────────────────────────────────────────
 *
 * Only the request lifecycle the API client really reports is used. A read is
 * planning (thinking) while it is in flight and settles silently on success: a
 * successful poll is not a completed task. A write that the backend accepted is
 * a verified success. A refusal or a transport failure is a real error.
 */

export type ApiPhase = "start" | "ok" | "error";

export function isWriteMethod(method: string): boolean {
  const verb = String(method || "GET").toUpperCase();
  return verb === "POST" || verb === "PUT" || verb === "PATCH" || verb === "DELETE";
}

/** The area of the desk a path touches, used for the workspace stage. */
export function stageForPath(path: string): CompanionStage {
  const value = String(path || "");
  if (/\/market\/data|\/market\/ingest|\/market\/screener|\/instrument/.test(value)) return "data";
  if (/\/forecast|\/prediction|\/intelligence|\/discovery|\/adaptive/.test(value)) return "forecast";
  if (/\/risk|\/learning/.test(value)) return "risk";
  if (/\/paper|\/execution|\/backtest|\/portfolio.*\/(order|trade)/.test(value)) return "execute";
  if (/\/audit|\/activity|\/events/.test(value)) return "audit";
  if (/\/autonomy/.test(value)) return "plan";
  return "plan";
}

/** A short, human label for an endpoint, never a raw query string. */
export function endpointLabel(path: string): string {
  const base = String(path || "").split("?")[0].replace(/^\/+/, "");
  const parts = base.split("/").filter(Boolean);
  if (!parts.length) return "request";
  const tail = parts.slice(-2).join(" ");
  let readable = tail;
  try {
    readable = decodeURIComponent(tail);
  } catch {
    // Keep the unescaped tail if a backend path contains a malformed escape.
  }
  return readable.replace(/[-_]+/g, " ");
}

/**
 * A write that asks the desk to analyse or infer is ANALYZING, not EXECUTING.
 * Discovery and forecast work do not place orders; labelling them as execution
 * made the companion's activity description wrong. Ordinary writes (watchlists,
 * autonomy controls) stay EXECUTING.
 */
export function isAnalysisPath(path: string): boolean {
  const value = String(path || "").toLowerCase();
  return /\/market\/(discovery\/cycle|forecasts?\b|adaptive\/|forecast-intelligence\/)/.test(value);
}

export function signalForApi(activity: {
  phase: ApiPhase;
  method?: string;
  path?: string;
  status?: number;
  message?: string;
  /** A backend-returned record id, displayed only after a confirmed write. */
  recordId?: string;
  at?: number;
}): CompanionSignal | null {
  const method = String(activity.method || "GET").toUpperCase();
  const path = String(activity.path || "");
  // Opening the live channel is transport, not desk work: a 200 here must not
  // appear as a completed operation. The channel has its own status field.
  if (path.startsWith("/events/session")) return null;
  const write = isWriteMethod(method);
  const stage = stageForPath(path);
  const label = endpointLabel(path);
  const at = activity.at;

  if (activity.phase === "start") {
    const analysis = write && isAnalysisPath(path);
    return {
      type: "request.start",
      state: write ? (analysis ? "analyzing" : "executing") : "thinking",
      detail: write ? `${analysis ? "Analyzing" : "Running"} ${label}` : `Reading ${label}`,
      stage,
      operationStatus: "running",
      at,
    };
  }
  if (activity.phase === "ok") {
    if (!write) return null; // a read settling is not a delivered task
    return {
      type: "request.ok",
      state: "success",
      detail: `Confirmed: ${label}${typeof activity.recordId === "string" && activity.recordId ? ` · ${activity.recordId}` : ""}`,
      stage: "audit",
      verified: true,
      operationStatus: "completed",
      recordId: activity.recordId,
      at,
    };
  }
  const status = typeof activity.status === "number" ? activity.status : 0;
  const reason = activity.message || (status ? `HTTP ${status}` : "the backend did not answer");
  // A write refused for authorization is waiting on a human decision, not a
  // failure the operator caused. It stays visible until acknowledged.
  if (write && status === 403) {
    return {
      type: "request.approval",
      state: "uncertainty",
      detail: `Approval required — ${reason}`,
      stage,
      operationStatus: "waiting",
      at,
    };
  }
  // Any other refusal is a genuine failure to report, not a silent retry.
  return {
    type: "request.error",
    state: "error",
    detail: `${label} failed — ${reason}`,
    stage,
    operationStatus: "failed",
    at,
  };
}

/* ── NovaMarket domain events → state ───────────────────────────────────
 *
 * These are the event types the backend actually publishes on /events/stream
 * (see PredictionIntelligence.tsx and the workspace listeners). ONE ordered
 * table, first match wins. Adding an event family is a row here.
 */

export type DomainEventRule = {
  /** Substring of the event type, matched case-insensitively. */
  match: string;
  state: CompanionState | null;
  detail: string;
  stage: CompanionStage;
};

export const DOMAIN_EVENT_RULES: DomainEventRule[] = [
  // Failures first: a ".failed"/".unavailable" type must not fall into a
  // success row because it also contains "completed"/"available".
  { match: "unavailable", state: "error", detail: "A data source is unavailable", stage: "data" },
  { match: "failed", state: "error", detail: "An operation failed", stage: "plan" },
  { match: "rejected", state: "error", detail: "The backend refused the operation", stage: "plan" },
  { match: "violated", state: "error", detail: "A risk limit was violated", stage: "risk" },
  { match: "data.stale", state: "uncertainty", detail: "Market data is stale — quotes are not live", stage: "data" },
  { match: "freshness_changed", state: "uncertainty", detail: "Market-data freshness changed", stage: "data" },
  { match: "degraded", state: "uncertainty", detail: "A model or policy degraded", stage: "forecast" },
  { match: "abstained", state: "uncertainty", detail: "Evidence was insufficient — no forecast was issued", stage: "forecast" },
  { match: "regime.transitioned", state: "analyzing", detail: "Market regime is being re-assessed", stage: "forecast" },
  { match: "regime.detected", state: "analyzing", detail: "Market regime recorded", stage: "forecast" },
  { match: "data.available", state: "success", detail: "Market data is available again", stage: "data" },
  { match: "data.ingest", state: "executing", detail: "Ingesting market data", stage: "data" },
  { match: "data.refresh", state: "executing", detail: "Refreshing market data", stage: "data" },
  { match: "forecast.created", state: "analyzing", detail: "A forecast cycle was created", stage: "forecast" },
  { match: "forecast.generated", state: "analyzing", detail: "Generating forecasts", stage: "forecast" },
  { match: "forecast.completed", state: "success", detail: "Forecast cycle completed", stage: "forecast" },
  { match: "forecast.evaluated", state: "success", detail: "Forecasts evaluated against outcomes", stage: "forecast" },
  { match: "model.trained", state: "thinking", detail: "Training a forecast model", stage: "forecast" },
  { match: "model.validated", state: "success", detail: "Model validated", stage: "forecast" },
  { match: "model.activated", state: "success", detail: "Model activated", stage: "forecast" },
  { match: "evidence_ready", state: "analyzing", detail: "Decision evidence is being assembled", stage: "forecast" },
  { match: "paper.order", state: "executing", detail: "Processing a paper order", stage: "execute" },
  { match: "execution", state: "executing", detail: "Executing a paper order", stage: "execute" },
  { match: "valuation.updated", state: null, detail: "Portfolio valuation updated", stage: "audit" },
  { match: "rebalance.proposed", state: "analyzing", detail: "A rebalance was proposed", stage: "forecast" },
  { match: "rebalance.completed", state: "success", detail: "Rebalance completed", stage: "execute" },
  { match: "agent.cycle.completed", state: "success", detail: "Agent cycle completed", stage: "forecast" },
  { match: "research.run.completed", state: "success", detail: "Research run completed", stage: "forecast" },
  { match: "optimization.recommendation", state: "success", detail: "An allocation recommendation was recorded", stage: "forecast" },
  { match: "risk", state: "uncertainty", detail: "A risk alert needs review", stage: "risk" },
  { match: "market_event", state: null, detail: "A market event was recorded", stage: "audit" },
  { match: "portfolio", state: null, detail: "Portfolio record updated", stage: "audit" },
];

/** The state a published backend event implies, or null when it changes none. */
export function signalForDomainEvent(type: string, at?: number): CompanionSignal | null {
  const value = String(type || "").toLowerCase();
  if (!value) return null;
  const rule = DOMAIN_EVENT_RULES.find((row) => value.includes(row.match));
  if (!rule) return null;
  return {
    type: "domain.event",
    state: rule.state || "idle",
    detail: rule.detail,
    stage: rule.stage,
    verified: rule.state === "success",
    at,
  };
}

/**
 * A remote event belongs to the operation only when it touches the same desk
 * stage. A forecast completion must not turn an in-flight watchlist write into
 * a success; the event is real, but its activity is not this operation.
 */
export function domainEventBelongsTo(type: string, stage: CompanionStage): boolean {
  const signal = signalForDomainEvent(type);
  return Boolean(signal && signal.state !== null && signal.stage === stage);
}

/* ── Snapshot signals ──────────────────────────────────────────────────
 *
 * A read of NovaMarket's own status. Missing fields never become "healthy",
 * and a closed exchange session is normal, never an uncertainty.
 */

export const SNAPSHOT_STALE_MS = 120_000;

export function signalForSnapshot(overview: any, at?: number): CompanionSignal | null {
  if (!overview || typeof overview !== "object") return null;
  const status = overview.status && typeof overview.status === "object" ? overview.status : {};
  const health = status.health && typeof status.health === "object" ? status.health : null;
  const state = health ? String(health.state || "").toLowerCase() : "";
  if (["failed", "unhealthy", "offline", "error"].includes(state)) {
    return {
      type: "snapshot",
      state: "error",
      detail: health?.detail || "NovaMarket reports an unhealthy subsystem",
      stage: "data",
      at,
    };
  }
  if (["degraded", "stale", "warning", "partial"].includes(state)) {
    return {
      type: "snapshot",
      state: "uncertainty",
      detail: health?.detail || `Subsystem health is ${state}`,
      stage: "data",
      at,
    };
  }
  if (status.paused === true) {
    return { type: "snapshot", state: "uncertainty", detail: "Autonomy is paused by the operator", stage: "plan", at };
  }
  const freshness = status.data_freshness && typeof status.data_freshness === "object" ? status.data_freshness : null;
  if (freshness && ["stale", "partial"].includes(String(freshness.state || "").toLowerCase())) {
    return {
      type: "snapshot",
      state: "uncertainty",
      detail: freshness.detail || "Market data is stale",
      stage: "data",
      at,
    };
  }
  // The overview names its own generation time. A snapshot that old is stale
  // even while every health field still says "ok" — the desk must not look
  // current when it is not.
  const generated = Date.parse(String(overview.generated_at || ""));
  if (Number.isFinite(generated)) {
    const age = (at ?? Date.now()) - generated;
    if (age > SNAPSHOT_STALE_MS) {
      const minutes = Math.max(2, Math.round(age / 60_000));
      return {
        type: "snapshot",
        state: "uncertainty",
        detail: `The latest overview snapshot is ${minutes} minutes old`,
        stage: "data",
        at,
      };
    }
  }
  return null;
}

/**
 * Signals derived from a snapshot must never overwrite a state that belongs to
 * work in flight or to a real failure. `error` is deliberately excluded so a
 * poll cannot quietly erase a reported failure.
 */
export function snapshotMayApply(state: CompanionState): boolean {
  return state === "idle" || state === "uncertainty" || state === "success";
}

/** Success may only be presented after work that really ran. */
export function successIsEarned(previous: CompanionState, signal: CompanionSignal): boolean {
  if (signal.state !== "success") return true;
  return previous === "thinking" || previous === "analyzing" || previous === "executing" || previous === "uncertainty";
}
