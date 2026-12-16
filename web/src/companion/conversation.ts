/**
 * NOVA's grounded conversation layer.
 *
 * This is deliberately not a second language model and it does not invent a
 * "thought" stream. It answers from the same `/market/overview` snapshot the
 * rest of the desk renders, names the fields it used, and says "not reported"
 * when the backend has not sent a value. It can navigate to a real workspace;
 * it cannot place an order, change a limit or make a financial decision.
 */

export type CompanionRoute = {
  page: string;
  section?: string;
  path?: string;
  title?: string;
};

export type LiveLinkState = "live" | "stale" | "loading" | "offline";

export type CompanionScope = {
  key: "dashboard" | "market" | "atrium" | "risk" | "portfolio" | "autonomy" | "forecast" | "paper" | "audit" | "health" | "intelligence" | "system";
  label: string;
  description: string;
  target: string;
};

export type CompanionContext = {
  route: CompanionRoute;
  scope: CompanionScope;
  live: LiveLinkState;
  liveDetail: string;
  snapshotAt: string | null;
  ageMs: number | null;
  lifecycle: string | null;
  session: { state: string | null; label: string | null } | null;
  health: { state: string | null; detail: string | null; reasons: string[] } | null;
  paused: boolean | null;
  risk: {
    openAlerts: number | null;
    critical: number | null;
    high: number | null;
    decisions: number | null;
    insufficient: number | null;
  } | null;
  portfolio: { books: number | null; positions: number | null } | null;
  paper: { orders: number | null; fills: number | null; inFlight: number | null; paperOnly: boolean | null } | null;
  autonomy: {
    mode: string | null;
    runtime: string | null;
    leaseValid: boolean | null;
    operatorAuthorized: boolean | null;
    authorizationConfigured: boolean | null;
  } | null;
  forecast: {
    active: number | null;
    forecasts: number | null;
    pending: number | null;
    lastError: string | null;
  } | null;
  audit: { records: number | null; events: number | null } | null;
  /** Live operation state from the workspace; null when none was supplied. */
  activity: CompanionActivity | null;
};

export type NovaFact = { label: string; value: string; missing?: boolean };
export type NovaAction = { label: string; route: string };
/** A real operation the workspace can start. Nothing here is simulated. */
export type NovaRun = { kind: "discovery" };
export type NovaReply = {
  text: string;
  source: string;
  facts: NovaFact[];
  action?: NovaAction;
  run?: NovaRun;
  tone: "info" | "ok" | "warn" | "bad";
};

/**
 * The live operation/voice state the workspace owns, passed into the reply
 * engine so "what are you doing?" answers from the real timeline rather than
 * from a canned sentence. It is deliberately a plain shape: conversation.ts
 * must not import the store.
 */
export type CompanionActivity = {
  state: string;
  label: string;
  detail: string;
  inFlight: number;
  liveChannel: string;
  cancellable: boolean;
  latest: { label: string; detail: string; status: string; at: number } | null;
  recent: Array<{ label: string; detail: string; status: string; at: number }>;
  approvalPending: { detail: string; at: number } | null;
  voice: { input: string; output: string; detail: string; listening: boolean; speaking: boolean; repliesEnabled: boolean };
};

export const NOVA_PROMPTS: Array<{ label: string; question: string }> = [
  { label: "What are you doing?", question: "What are you doing right now?" },
  { label: "Brief this workspace", question: "Brief this workspace from the live snapshot." },
  { label: "What needs attention?", question: "What needs attention right now?" },
  { label: "Latest operation", question: "Explain the latest operation." },
  { label: "Run discovery", question: "Run discovery." },
  { label: "Check the risk gate", question: "What does the risk gate report?" },
  { label: "Open risk management", question: "Open risk management." },
];

const SCOPES: Record<string, CompanionScope> = {
  dashboard: {
    key: "dashboard",
    label: "Dashboard",
    description: "The desk-wide operating summary.",
    target: "dashboard",
  },
  market: {
    key: "market",
    label: "Market overview",
    description: "Market session, instruments and data freshness.",
    target: "market",
  },
  atrium: {
    key: "atrium",
    label: "Atrium",
    description: "The infrastructure map and its dependency chain.",
    target: "atrium",
  },
  risk: {
    key: "risk",
    label: "Risk control",
    description: "Open alerts and the independent risk gate.",
    target: "risk",
  },
  riskintelligence: {
    key: "risk",
    label: "Risk intelligence",
    description: "Concentration, exposure and stress evidence.",
    target: "riskintelligence",
  },
  portfolios: {
    key: "portfolio",
    label: "Portfolio books",
    description: "The paper portfolio books and their open positions.",
    target: "portfolios/short",
  },
  portfoliomanagement: {
    key: "portfolio",
    label: "Portfolio management",
    description: "Portfolio positions and rebalancing decisions.",
    target: "portfoliomanagement",
  },
  autonomy: {
    key: "autonomy",
    label: "Autonomy loop",
    description: "The autonomy runtime, lease and operator gate.",
    target: "autonomy",
  },
  forecasts: {
    key: "forecast",
    label: "Forecast engine",
    description: "Forecast cycles, models and calibration evidence.",
    target: "forecasts",
  },
  predictionintel: {
    key: "forecast",
    label: "Prediction intelligence",
    description: "Forecast evidence, regimes and model uncertainty.",
    target: "predictionintel",
  },
  paper: {
    key: "paper",
    label: "Paper lifecycle",
    description: "Paper orders, fills and reconciliation.",
    target: "paper",
  },
  activity: {
    key: "audit",
    label: "Activity and audit",
    description: "The append-only activity trail.",
    target: "activity",
  },
  health: {
    key: "health",
    label: "System health",
    description: "Dependency health and backend readiness.",
    target: "health",
  },
  multiagent: {
    key: "intelligence",
    label: "Multi-agent intelligence",
    description: "Agent cycles, evidence and disagreement.",
    target: "multiagent",
  },
  settings: {
    key: "system",
    label: "Settings",
    description: "Local session and API configuration.",
    target: "settings",
  },
};

/** A stable, human scope for every route, without importing React or nav data. */
export function scopeForPage(page: string): CompanionScope {
  const scope = SCOPES[page];
  if (scope) return scope;
  if (/risk/i.test(page)) return SCOPES.risk;
  if (/portfolio/i.test(page)) return SCOPES.portfolios;
  if (/forecast|prediction|evaluation|adaptive/.test(page)) return SCOPES.forecasts;
  if (/paper|backtest|trade|strategy/.test(page)) return SCOPES.paper;
  if (/audit|activity|learning/.test(page)) return SCOPES.activity;
  if (/health|system/.test(page)) return SCOPES.health;
  return {
    key: "intelligence",
    label: "NovaMarket desk",
    description: "An intelligence workspace in the NovaMarket desk.",
    target: "dashboard",
  };
}

function finiteNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const number = typeof value === "number" ? value : Number(value);
  return Number.isFinite(number) ? number : null;
}

function boolOrNull(value: unknown): boolean | null {
  return typeof value === "boolean" ? value : null;
}

function textOrNull(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  const text = String(value).trim();
  return text ? text : null;
}

function objectOrNull(value: unknown): Record<string, any> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, any>) : null;
}

function ageOf(overview: any): number | null {
  const generated = overview?.generated_at;
  if (!generated) return null;
  const at = new Date(String(generated)).getTime();
  return Number.isFinite(at) ? Math.max(0, Date.now() - at) : null;
}

/** Build the page/context model the workspace and the reply engine share. */
export function buildCompanionContext(
  route: CompanionRoute,
  overview: any,
  options: {
    loading?: boolean;
    failed?: boolean;
    ageMs?: number | null;
    error?: string | null;
    activity?: CompanionActivity | null;
  } = {},
): CompanionContext {
  const scope = scopeForPage(route.page);
  const status = objectOrNull(overview?.status) || {};
  const healthSource = objectOrNull(status.health);
  const sessionSource = objectOrNull(status.market_session);
  const riskMetrics = objectOrNull(status.risk?.metrics);
  const riskOutcomes = objectOrNull(riskMetrics?.by_outcome);
  const riskAlerts = objectOrNull(riskMetrics?.alerts_by_status);
  const portfolio = objectOrNull(status.portfolio);
  const execution = objectOrNull(status.execution);
  const executionCounts = objectOrNull(execution?.counts);
  const autonomy = objectOrNull(status.autonomy);
  const forecast = objectOrNull(status.forecasting);
  const forecastModels = objectOrNull(forecast?.models);
  const forecastMetrics = objectOrNull(forecast?.metrics);
  const audit = objectOrNull(overview?.audit);
  const activity = objectOrNull(status.activity);
  const ageMs = options.ageMs ?? ageOf(overview);
  const failed = Boolean(options.failed);
  const loading = Boolean(options.loading);
  const hasSnapshot = Boolean(overview && typeof overview === "object");

  let live: LiveLinkState = "live";
  let liveDetail = "The live overview snapshot is available.";
  if (failed && !hasSnapshot) {
    live = "offline";
    liveDetail = options.error || "The NovaMarket backend did not answer.";
  } else if (loading && !hasSnapshot) {
    live = "loading";
    liveDetail = "The first live overview snapshot is still loading.";
  } else if (ageMs !== null && ageMs > 5 * 60_000) {
    live = "stale";
    liveDetail = `The latest overview snapshot is ${Math.round(ageMs / 60_000)} minutes old.`;
  } else if (failed && hasSnapshot) {
    live = "stale";
    liveDetail = options.error || "The latest refresh failed; this is the last snapshot.";
  }

  const reasons = Array.isArray(healthSource?.reasons)
    ? healthSource.reasons.filter((reason: unknown) => typeof reason === "string")
    : [];

  return {
    route,
    scope,
    live,
    liveDetail,
    snapshotAt: textOrNull(overview?.generated_at),
    ageMs,
    lifecycle: textOrNull(status.lifecycle),
    session: sessionSource
      ? { state: textOrNull(sessionSource.state), label: textOrNull(sessionSource.label) }
      : null,
    health: healthSource
      ? {
          state: textOrNull(healthSource.state),
          detail: textOrNull(healthSource.detail),
          reasons,
        }
      : null,
    paused: boolOrNull(status.paused),
    risk: riskMetrics
      ? {
          openAlerts: finiteNumber(riskMetrics.open_alerts),
          critical: finiteNumber(riskAlerts?.["open:critical"]),
          high: finiteNumber(riskAlerts?.["open:high"]),
          decisions: finiteNumber(riskMetrics.decisions),
          insufficient: finiteNumber(riskOutcomes?.insufficient_data),
        }
      : null,
    portfolio: portfolio
      ? { books: finiteNumber(portfolio.portfolios), positions: finiteNumber(portfolio.open_positions) }
      : null,
    paper: execution
      ? {
          orders: finiteNumber(executionCounts?.orders),
          fills: finiteNumber(executionCounts?.fills),
          inFlight: finiteNumber(executionCounts?.inflight_pending),
          paperOnly: boolOrNull(execution.paper_only),
        }
      : null,
    autonomy: autonomy
      ? {
          mode: textOrNull(autonomy.mode),
          runtime: textOrNull(autonomy.runtime_state),
          leaseValid: boolOrNull(autonomy.lease?.valid),
          operatorAuthorized: boolOrNull(autonomy.operator_authorized),
          authorizationConfigured: boolOrNull(autonomy.operator_authorization_configured),
        }
      : null,
    forecast: forecast
      ? {
          active: finiteNumber(forecastModels?.active),
          forecasts: finiteNumber(forecastMetrics?.forecasts),
          pending: finiteNumber(forecastMetrics?.pending),
          lastError: textOrNull(forecast.last_error),
        }
      : null,
    audit: audit || activity
      ? { records: finiteNumber(audit?.records), events: finiteNumber(activity?.events) }
      : null,
    activity: options.activity || null,
  };
}

export function displayValue(value: number | string | boolean | null | undefined): string {
  if (value === null || value === undefined || value === "") return "not reported";
  if (typeof value === "boolean") return value ? "yes" : "no";
  return String(value);
}

function fact(label: string, value: number | string | boolean | null | undefined): NovaFact {
  const missing = value === null || value === undefined || value === "";
  return { label, value: missing ? "not reported" : displayValue(value), missing };
}

/** The page-specific evidence strip. Never fills a missing field with zero. */
export function contextFacts(context: CompanionContext): NovaFact[] {
  if (context.live === "offline") {
    return [{ label: "Live link", value: "unavailable", missing: true }];
  }
  if (context.live === "loading") {
    return [{ label: "Live link", value: "reading…", missing: true }];
  }

  const shared = [
    fact("Health", context.health?.state),
    context.paused === true ? fact("Desk", "paused by operator") : null,
  ].filter(Boolean) as NovaFact[];

  switch (context.scope.key) {
    case "risk":
      return [
        fact("Open alerts", context.risk?.openAlerts),
        fact("Critical", context.risk?.critical),
        fact("High", context.risk?.high),
        ...shared,
      ];
    case "portfolio":
      return [
        fact("Books", context.portfolio?.books),
        fact("Open positions", context.portfolio?.positions),
        fact("Paper fills", context.paper?.fills),
        ...shared,
      ];
    case "autonomy":
      return [
        fact("Mode", context.autonomy?.mode),
        fact("Runtime", context.autonomy?.runtime),
        fact("Lease", context.autonomy?.leaseValid),
        fact("Operator gate", context.autonomy?.authorizationConfigured),
      ];
    case "forecast":
      return [
        fact("Active models", context.forecast?.active),
        fact("Forecasts", context.forecast?.forecasts),
        fact("Pending", context.forecast?.pending),
        fact("Model error", context.forecast?.lastError || null),
      ];
    case "paper":
      return [
        fact("Orders", context.paper?.orders),
        fact("Fills", context.paper?.fills),
        fact("In flight", context.paper?.inFlight),
        fact("Paper only", context.paper?.paperOnly),
      ];
    case "audit":
      return [
        fact("Audit rows", context.audit?.records),
        fact("Activity events", context.audit?.events),
        ...shared,
      ];
    case "health":
      return [
        fact("Health", context.health?.state),
        fact("Reason", context.health?.reasons.join(" · ") || context.health?.detail || null),
        fact("Lifecycle", context.lifecycle),
        fact("Live link", context.live),
      ];
    case "market":
      return [
        fact("Session", context.session?.label || context.session?.state),
        fact("Health", context.health?.state),
        fact("Open alerts", context.risk?.openAlerts),
        fact("Paper orders", context.paper?.orders),
      ];
    case "atrium":
      return [
        fact("Session", context.session?.label || context.session?.state),
        fact("Health", context.health?.state),
        fact("Open alerts", context.risk?.openAlerts),
        fact("Dependencies", "9 configured"),
      ];
    default:
      return [
        fact("Lifecycle", context.lifecycle),
        fact("Session", context.session?.label || context.session?.state),
        fact("Health", context.health?.state),
        fact("Open alerts", context.risk?.openAlerts),
      ];
  }
}

export function sourceFor(context: CompanionContext): string {
  if (context.live === "offline") return "Live overview unavailable";
  if (context.live === "loading") return "Waiting for the first live overview snapshot";
  const age = context.ageMs === null ? "timestamp not reported" : context.ageMs < 60_000 ? "under a minute old" : `${Math.round(context.ageMs / 60_000)} min old`;
  return `Live /market/overview · ${age}`;
}

function staleNote(context: CompanionContext): string {
  if (context.live !== "stale") return "";
  return ` ${context.liveDetail}`;
}

function pageSentence(context: CompanionContext): string {
  switch (context.scope.key) {
    case "risk":
      return context.risk
        ? `The snapshot reports ${displayValue(context.risk.openAlerts)} open alerts, with ${displayValue(context.risk.critical)} marked critical.`
        : "The backend has not reported a risk metrics block, so I cannot quote alert counts.";
    case "portfolio":
      return context.portfolio
        ? `The snapshot reports ${displayValue(context.portfolio.books)} portfolio books and ${displayValue(context.portfolio.positions)} open positions.`
        : "The backend has not reported the portfolio counts.";
    case "autonomy":
      return context.autonomy
        ? `Autonomy is reported as ${displayValue(context.autonomy.mode)} with runtime ${displayValue(context.autonomy.runtime)}.`
        : "The backend has not reported autonomy state.";
    case "forecast":
      return context.forecast
        ? `The forecast engine reports ${displayValue(context.forecast.active)} active models and ${displayValue(context.forecast.forecasts)} forecast records. Forecasts are advisory; they are not orders.`
        : "The backend has not reported forecast state.";
    case "paper":
      return context.paper
        ? `The paper lifecycle reports ${displayValue(context.paper.orders)} orders, ${displayValue(context.paper.fills)} fills and ${displayValue(context.paper.inFlight)} in flight.`
        : "The backend has not reported paper execution counts.";
    case "audit":
      return context.audit
        ? `The audit trail reports ${displayValue(context.audit.records)} rows and ${displayValue(context.audit.events)} activity events.`
        : "The backend has not reported the audit counts.";
    case "health":
      return context.health
        ? `Subsystem health is ${displayValue(context.health.state)}${context.health.reasons.length ? `: ${context.health.reasons.join("; ")}` : "."}`
        : "The backend has not reported subsystem health.";
    case "market":
      return context.session
        ? `The exchange session reads ${displayValue(context.session.label || context.session.state)}.`
        : "The backend has not reported the exchange session.";
    case "atrium":
      return "The map has eight facilities and nine configured dependencies. The values on its labels come from the same overview snapshot.";
    default:
      return context.health
        ? `The desk health is ${displayValue(context.health.state)} and the exchange session is ${displayValue(context.session?.label || context.session?.state)}.`
        : "The backend has not reported the desk health block.";
  }
}

function reply(text: string, context: CompanionContext, tone: NovaReply["tone"] = "info", facts?: NovaFact[], action?: NovaAction): NovaReply {
  const note = staleNote(context);
  // A sentence that already names the snapshot age must not repeat it.
  const textWithNote = note && !/minutes? old/i.test(text) ? `${text}${note}` : text;
  return {
    text: textWithNote,
    source: sourceFor(context),
    facts: facts ?? contextFacts(context),
    tone,
    action,
  };
}

export function attentionBriefing(context: CompanionContext): NovaReply {
  return attentionReply(context);
}

export function briefingForContext(context: CompanionContext): NovaReply {
  if (context.live === "offline") {
    return reply(
      "I do not have a live desk snapshot, so I will not invent a status. The map and navigation still work; measurements are unavailable.",
      context,
      "bad",
      [],
      { label: "Open system health", route: "health" },
    );
  }
  if (context.live === "loading") {
    return reply("I am waiting for the first live overview snapshot. I will not display a guessed status.", context, "info", []);
  }
  const tone: NovaReply["tone"] =
    context.health?.state && /failed|unhealthy|offline|error/i.test(context.health.state)
      ? "bad"
      : context.live === "stale" || context.paused
        ? "warn"
        : "ok";
  return reply(`${pageSentence(context)}`, context, tone);
}

function attentionReply(context: CompanionContext): NovaReply {
  const findings: string[] = [];
  const critical = context.risk?.critical;
  const open = context.risk?.openAlerts;
  if (critical !== null && critical > 0) {
    findings.push(`${critical} critical risk alert${critical === 1 ? "" : "s"}`);
  } else if (open !== null && open > 0) {
    findings.push(`${open} open risk alert${open === 1 ? "" : "s"}`);
  }
  if (context.health?.state && /failed|unhealthy|offline|error|degraded/i.test(context.health.state)) {
    findings.push(`health is ${context.health.state}`);
  }
  if (context.paused === true) findings.push("the desk is paused by the operator");
  if (context.autonomy?.leaseValid === false) findings.push("the autonomy lease is not valid");
  if (context.forecast?.lastError) findings.push(`the forecast engine reports an error`);
  if (context.paper?.inFlight !== null && (context.paper?.inFlight ?? 0) > 0) {
    findings.push(`${context.paper?.inFlight} paper order${context.paper?.inFlight === 1 ? "" : "s"} in flight`);
  }
  if (context.live === "stale") findings.push(context.liveDetail.replace(/^The /, ""));

  if (!findings.length) {
    const unknowns = [
      open === null ? "open alerts" : null,
      context.health?.state ? null : "health",
      context.paper?.inFlight === null ? "the paper in-flight count" : null,
    ].filter(Boolean);
    if (unknowns.length) {
      return reply(
        `I do not have ${unknowns.join(" or ")}, so I cannot say nothing needs attention. The fields that are reported show no unresolved condition.`,
        context,
        "info",
        undefined,
        { label: "Open system health", route: "health" },
      );
    }
    return reply("No open risk alerts, unhealthy subsystem, invalid autonomy lease or in-flight paper order is reported in this snapshot.", context, "ok");
  }
  return reply(
    `The live snapshot shows ${findings.join("; ")}. Start with the first item, because later status fields can be downstream of it.`,
    context,
    findings.some((finding) => /critical|unhealthy|error|failed/i.test(finding)) ? "bad" : "warn",
    undefined,
    { label: "Open risk management", route: "risk" },
  );
}

function riskReply(context: CompanionContext): NovaReply {
  if (!context.risk) {
    return reply("The risk metrics block is absent from this snapshot. I will not estimate alert counts.", context, "warn");
  }
  const open = context.risk.openAlerts;
  const critical = context.risk.critical;
  const high = context.risk.high;
  const decisions = context.risk.decisions;
  const insufficient = context.risk.insufficient;
  const countText =
    open === null
      ? "The backend has not reported the open-alert count."
      : open === 0
        ? "No open risk alerts are reported."
        : `${open} open risk alert${open === 1 ? "" : "s"} are reported${critical === null ? "" : `, including ${critical} critical`}${high === null ? "" : ` and ${high} high`}.`;
  const decisionText =
    decisions === null
      ? "The decision count is not reported."
      : `${decisions} risk decisions are recorded${insufficient === null ? "" : `, ${insufficient} for insufficient data`}.`;
  return reply(`${countText} ${decisionText} The gate remains independent; this console cannot approve or size a trade.`, context, critical && critical > 0 ? "bad" : open && open > 0 ? "warn" : "ok");
}

function portfolioReply(context: CompanionContext): NovaReply {
  if (!context.portfolio) {
    return reply("The portfolio block is absent, so I cannot quote book or position counts.", context, "warn");
  }
  return reply(
    `The snapshot reports ${displayValue(context.portfolio.books)} portfolio books and ${displayValue(context.portfolio.positions)} open positions. I expose aggregate counts here, not individual holdings or account identifiers.`,
    context,
    "info",
    undefined,
    { label: "Open portfolio books", route: "portfolios/short" },
  );
}

function autonomyReply(context: CompanionContext): NovaReply {
  if (!context.autonomy) {
    return reply("The autonomy block is absent, so I cannot quote its mode or lease.", context, "warn");
  }
  const gate =
    context.autonomy.authorizationConfigured === false
      ? "Operator controls are not configured on this backend."
      : context.autonomy.operatorAuthorized === false
        ? "This session is not operator-authorized for runtime controls."
        : context.autonomy.operatorAuthorized === true
          ? "Operator authorization is present."
          : "Operator authorization was not reported.";
  return reply(
    `Autonomy is reported as ${displayValue(context.autonomy.mode)} with runtime ${displayValue(context.autonomy.runtime)}. The lease is ${context.autonomy.leaseValid === null ? "not reported" : context.autonomy.leaseValid ? "valid" : "not valid"}. ${gate}`,
    context,
    context.paused ? "warn" : "info",
    undefined,
    { label: "Open autonomy", route: "autonomy" },
  );
}

function forecastReply(context: CompanionContext): NovaReply {
  if (!context.forecast) {
    return reply("The forecasting block is absent, so I cannot quote model or forecast counts.", context, "warn");
  }
  const error = context.forecast.lastError
    ? ` The backend reports one model error: ${context.forecast.lastError}.`
    : "";
  return reply(
    `The forecast engine reports ${displayValue(context.forecast.active)} active models, ${displayValue(context.forecast.forecasts)} forecasts and ${displayValue(context.forecast.pending)} pending.${error} Forecasts are advisory evidence, never an order instruction.`,
    context,
    context.forecast.lastError ? "bad" : "info",
    undefined,
    { label: "Open forecast engine", route: "forecasts" },
  );
}

function paperReply(context: CompanionContext): NovaReply {
  if (!context.paper) {
    return reply("The paper execution block is absent, so I cannot quote order counts.", context, "warn");
  }
  const boundary =
    context.paper.paperOnly === true
      ? "The backend declares paper-only execution."
      : context.paper.paperOnly === false
        ? "The backend does not declare paper-only execution; treat that as a boundary warning."
        : "The paper-only boundary was not reported.";
  return reply(
    `The paper lifecycle reports ${displayValue(context.paper.orders)} orders, ${displayValue(context.paper.fills)} fills and ${displayValue(context.paper.inFlight)} in flight. ${boundary} This console has no order-entry path.`,
    context,
    context.paper.paperOnly === false ? "bad" : "info",
    undefined,
    { label: "Open paper trading", route: "paper" },
  );
}

function marketReply(context: CompanionContext): NovaReply {
  if (!context.session) {
    return reply("The exchange-session block is absent from this snapshot; I will not guess whether the market is open.", context, "warn");
  }
  const label = context.session.label || context.session.state || "not reported";
  const closed = /closed|weekend|holiday|pre_open/i.test(`${context.session.state || ""} ${label}`);
  return reply(
    `The session reads ${label}. ${closed ? "A closed exchange is a normal session state, not an ingestion fault." : "The backend's own session state is the only source used here."}`,
    context,
    "info",
    undefined,
    { label: "Open market overview", route: "market" },
  );
}

function auditReply(context: CompanionContext): NovaReply {
  if (!context.audit) {
    return reply("The audit block is absent, so I cannot quote its counts.", context, "warn");
  }
  return reply(
    `The audit trail reports ${displayValue(context.audit.records)} rows and ${displayValue(context.audit.events)} activity events. The activity timeline below is the real request and event log for this browser session, not a fabricated transcript.`,
    context,
    "info",
    undefined,
    { label: "Open activity and audit", route: "activity" },
  );
}

function healthReply(context: CompanionContext): NovaReply {
  if (!context.health) {
    return reply("The health block is absent; I will not call the system healthy.", context, "warn");
  }
  const reasons = context.health.reasons.length
    ? ` Reasons: ${context.health.reasons.join("; ")}.`
    : context.health.detail
      ? ` Detail: ${context.health.detail}.`
      : "";
  return reply(
    `Subsystem health is ${displayValue(context.health.state)}.${reasons} The live link is ${context.live}.`,
    context,
    /failed|unhealthy|offline|error/i.test(context.health.state || "") ? "bad" : /degraded|stale|warning/i.test(context.health.state || "") ? "warn" : "ok",
    undefined,
    { label: "Open system health", route: "health" },
  );
}

const NAV_ALIASES: Array<{ match: RegExp; route: string; label: string }> = [
  { match: /^(risk|risk management|risk control|risk gate)$/i, route: "risk", label: "Open risk management" },
  { match: /^(risk intelligence)$/i, route: "riskintelligence", label: "Open risk intelligence" },
  { match: /^(portfolio|portfolios|books|portfolio books|day trading portfolio)$/i, route: "portfolios/short", label: "Open portfolio books" },
  { match: /^(autonomy|autonomy loop)$/i, route: "autonomy", label: "Open autonomy" },
  { match: /^(forecast|forecasts|forecast engine)$/i, route: "forecasts", label: "Open forecast engine" },
  { match: /^(prediction intelligence|prediction intel)$/i, route: "predictionintel", label: "Open prediction intelligence" },
  { match: /^(paper|paper trading|paper lifecycle)$/i, route: "paper", label: "Open paper trading" },
  { match: /^(market|market overview|exchange|session)$/i, route: "market", label: "Open market overview" },
  { match: /^(atrium|map|infrastructure)$/i, route: "atrium", label: "Open atrium" },
  { match: /^(health|system health)$/i, route: "health", label: "Open system health" },
  { match: /^(activity|audit|activity and audit|audit trail)$/i, route: "activity", label: "Open activity and audit" },
  { match: /^(dashboard|home|overview)$/i, route: "dashboard", label: "Open dashboard" },
  { match: /^(settings|session|api)$/i, route: "settings", label: "Open settings" },
];

function navigationReply(question: string): NovaReply | null {
  const match = question.match(/^(?:open|go to|show|take me to|navigate to)\s+(?:the\s+)?(.+?)[.!?]*$/i);
  if (!match) return null;
  const target = match[1].trim();
  const alias = NAV_ALIASES.find((item) => item.match.test(target));
  if (!alias) return null;
  return {
    text: `I can open ${target} for you. The action below uses the desk's own navigation, so browser history and permissions behave exactly as they do from the sidebar.`,
    source: "NovaMarket route table",
    facts: [],
    tone: "info",
    action: { label: alias.label, route: alias.route },
  };
}

const OPERATION_STATUS_TEXT: Record<string, string> = {
  running: "running",
  waiting: "waiting for approval",
  completed: "completed",
  failed: "failed",
  cancelled: "cancelled",
};

function operationStatusText(status: string): string {
  return OPERATION_STATUS_TEXT[status] || status || "unknown";
}

function clockText(at: number): string {
  try {
    return new Date(at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  } catch {
    return "time not reported";
  }
}

function currentOperationReply(context: CompanionContext): NovaReply {
  const activity = context.activity;
  if (!activity) {
    return reply(
      "I do not have the live operation record on this surface, so I will not guess whether something is running.",
      context,
      "info",
      [],
    );
  }
  if (activity.approvalPending) {
    return reply(
      `A request is waiting on operator authorization: ${activity.approvalPending.detail} Nothing was executed, and the timeline keeps it in the waiting state until it is acknowledged.`,
      context,
      "warn",
      [],
      { label: "Open autonomy", route: "autonomy" },
    );
  }
  if (activity.inFlight > 0) {
    const latest = activity.latest;
    const target = latest ? ` on “${latest.label}”` : "";
    const detail = activity.detail || latest?.detail || "";
    return reply(
      `I am ${activity.state}${target}. ${detail} ${activity.inFlight} request${
        activity.inFlight === 1 ? "" : "s"
      } in flight${activity.cancellable ? "; the current-operation panel can cancel it" : ""}.`,
      context,
      "info",
      [],
    );
  }
  const latest = activity.latest;
  if (latest) {
    return reply(
      `No request is in flight now. The latest operation is “${latest.label}” — ${operationStatusText(
        latest.status,
      )} at ${clockText(latest.at)}. ${latest.detail}`,
      context,
      latest.status === "failed" ? "bad" : latest.status === "cancelled" || latest.status === "waiting" ? "warn" : "ok",
      [],
    );
  }
  return reply(
    "No operation has been observed in this session yet, so there is nothing I can report as running or completed.",
    context,
    "info",
    [],
  );
}

function latestOperationReply(context: CompanionContext): NovaReply {
  const activity = context.activity;
  const latest = activity?.latest;
  if (!latest) {
    return reply(
      "The session timeline has no operation to explain yet. It records real requests, live events and discovery cycles only — nothing is invented to fill it.",
      context,
      "info",
      [],
    );
  }
  const earlier = activity && activity.recent.length > 1 ? ` Before that I recorded ${activity.recent.length - 1} other operation${activity.recent.length === 2 ? "" : "s"} in this session.` : "";
  return reply(
    `The latest operation is “${latest.label}” — ${operationStatusText(latest.status)} at ${clockText(latest.at)}. ${latest.detail}${earlier}`,
    context,
    latest.status === "failed" ? "bad" : latest.status === "cancelled" || latest.status === "waiting" ? "warn" : "ok",
    [],
    { label: "Open activity and audit", route: "activity" },
  );
}

function discoveryReply(): NovaReply {
  return {
    text: "I can run the real NM-05 discovery cycle now. It scores the configured universe and writes candidate evaluations; it cannot place an order, change a risk limit or alter autonomy. The cycle runs as a real backend request, so the timeline will record its id and the status the engine returns.",
    source: "NM-05 discovery engine · POST /market/discovery/cycle",
    facts: [],
    tone: "info",
    run: { kind: "discovery" },
  };
}

function voiceReply(context: CompanionContext): NovaReply {
  const voice = context.activity?.voice;
  if (!voice) {
    return reply(
      "Voice runs on this browser's own Web Speech APIs. I only enter SPEAKING when synthesis really starts, and I never show a transcript the browser did not produce.",
      context,
      "info",
      [],
    );
  }
  const ready = voice.input === "available" || voice.output === "available";
  return reply(
    `${voice.detail} Speech input is ${voice.input}; speech output is ${voice.output}. Voice replies are presently ${
      voice.repliesEnabled ? "on" : "off"
    }. Voice is optional — typing works exactly the same way when it is unavailable.`,
    context,
    ready ? "info" : "warn",
    [],
  );
}

/**
 * Answer a question from real state only.
 *
 * The matcher is intentionally small and ordered: a question that is not
 * grounded falls through to a transparent capability reply, never a confident
 * fabrication.
 */
export function answerNova(question: string, context: CompanionContext): NovaReply {
  const value = String(question || "").trim();
  if (!value) {
    return reply("Ask me about the live desk, a risk gate, a portfolio book, autonomy or the Atrium.", context);
  }

  const navigation = navigationReply(value);
  if (navigation) return navigation;

  if (/^(hi|hello|hey|namaste|good (morning|afternoon|evening))\b/i.test(value)) {
    return reply(
      `NOVA online. You are in ${context.scope.label}. I can read the current desk snapshot and take you to a real workspace, but I will not invent a status.`,
      context,
      "info",
      contextFacts(context),
    );
  }

  if (/\b(help|what can you do|commands|capabilities)\b/i.test(value)) {
    return reply(
      `I answer from NovaMarket's live overview and the real request/event log. I can brief a workspace, check risk, portfolio, autonomy, forecasts, paper execution, audit or health, and navigate to those screens. I do not have hidden reasoning to show, cannot place orders, and I will say "not reported" when the backend has not sent a value.`,
      context,
      "info",
      [],
    );
  }

  if (context.live === "offline") {
    return reply(
      `I cannot answer that truthfully because ${context.liveDetail} The navigation actions still work; measurements do not.`,
      context,
      "bad",
      [],
      { label: "Open system health", route: "health" },
    );
  }

  if (context.live === "loading") {
    return reply("The first live snapshot is still loading. I will not show a guessed answer before it arrives.", context, "info", []);
  }

  if (/^(?:please\s+)?(?:run|start|trigger|execute)\s+(?:a\s+|the\s+|an\s+)?(?:nm-?05\s+)?discovery(?:\s+cycle)?[.!?]*$/i.test(value)) {
    return discoveryReply();
  }

  if (/(?:^|\b)(what are you doing|what are you working on|what(?:'s| is) happening(?: right)? now|are you (?:busy|running)|(?:check|show|read) (?:the )?(?:current )?(?:task|operation) status|current (?:task|operation) status|task status)(?:\b|$)/i.test(value)) {
    return currentOperationReply(context);
  }

  if (/(?:^|\b)(?:explain|describe|summarize) (?:the )?(?:latest|last|previous|recent) (?:operation|task|request|action)|(?:^|\b)(?:latest|last|previous|recent) (?:operation|task|request|action)(?:\b|$)/i.test(value)) {
    return latestOperationReply(context);
  }

  if (/\b(voice|speak|speech|microphone|listening mode|read (?:it |that )?aloud)\b/i.test(value)) {
    return voiceReply(context);
  }

  if (/\b(attention|needs? attention|priority|priorities|problem|wrong|alert|alerts)\b/i.test(value)) {
    return attentionReply(context);
  }

  if (/\b(brief|summary|summarize|status|overview|what(?:'s| is) happening|current state|where am i|this workspace)\b/i.test(value)) {
    const briefing = briefingForContext(context);
    return { ...briefing, action: context.scope.target === context.route.page ? undefined : { label: `Open ${context.scope.label}`, route: context.scope.target } };
  }

  if (/\b(risk|gate|alert|exposure|limit)\b/i.test(value)) return riskReply(context);
  if (/\b(portfolio|books?|positions?|holdings?)\b/i.test(value)) return portfolioReply(context);
  if (/\b(autonomy|lease|paused|loop)\b/i.test(value)) return autonomyReply(context);
  if (/\b(forecast|model|prediction|regime|calibration)\b/i.test(value)) return forecastReply(context);
  if (/\b(paper|order|fill|execution|trade lifecycle)\b/i.test(value)) return paperReply(context);
  if (/\b(market|session|exchange|feed|data|nse|bse)\b/i.test(value)) return marketReply(context);
  if (/\b(audit|activity|events?|trail)\b/i.test(value)) return auditReply(context);
  if (/\b(health|dependency|dependencies|validat|error|failure)\b/i.test(value)) return healthReply(context);

  return reply(
    `I do not have a grounded answer for that phrasing. I can brief this workspace, check risk, portfolio, autonomy, forecasts, paper execution, audit or health, and navigate to a real screen. I will not infer a financial answer from an unsupported question.`,
    context,
    "info",
    [],
  );
}
