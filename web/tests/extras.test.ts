/**
 * NovaMarket extras — unit tests for the two pure models.
 *
 * Run with Node's built-in runner (no new dependency):
 *
 *   node --test tests/
 *
 * The modules under test import nothing, so they are executed exactly as they
 * ship. React surfaces are not exercised here; they are covered by the type
 * check and the production build.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  COMPANION_STATES,
  COMPANION_STATE_ORDER,
  COMPANION_TRANSITIONS,
  SNAPSHOT_STALE_MS,
  canTransition,
  domainEventBelongsTo,
  reduceCompanion,
  signalForApi,
  signalForDomainEvent,
  signalForSnapshot,
  snapshotMayApply,
  successIsEarned,
  stageForPath,
  endpointLabel,
  isAnalysisPath,
  isWriteMethod,
  type CompanionState,
} from "../src/companion/model.ts";

import {
  NOVA_PROMPTS,
  answerNova,
  attentionBriefing,
  briefingForContext,
  buildCompanionContext,
  contextFacts,
  type CompanionActivity,
} from "../src/companion/conversation.ts";

import {
  OPERATION_STATUS_LABELS,
  dedupeTimeline,
  groupTimeline,
  interruptTimeline,
  mergeDiscoveryCycles,
  statusTone,
  summarizeTimeline,
  type TimelineStep,
} from "../src/companion/activity.ts";

import {
  describeVoiceError,
  detectVoiceCapability,
  makeCancelableSpeech,
  speakText,
  startVoiceInput,
} from "../src/companion/voice.ts";

import {
  ATRIUM_CANVAS,
  ATRIUM_LINKS,
  ATRIUM_NODES,
  atriumBadge,
  atriumBadges,
  buildScene,
  edgeIsActive,
  facilityDependencies,
  facilityMetrics,
  facilityStatus,
  facilityWarnings,
  labelAlign,
  labelPosition,
  project,
  sceneSummary,
  snapshotAgeMs,
  type Feeds,
} from "../src/atrium/layout.ts";

const ALL_STATES = COMPANION_STATE_ORDER;

const companionOverview = {
  generated_at: new Date().toISOString(),
  status: {
    lifecycle: "running",
    health: { state: "ok", reasons: [] as string[], detail: "" },
    market_session: { state: "weekend", label: "NSE/BSE WEEKEND — CLOSED" },
    paused: false,
    risk: {
      metrics: {
        open_alerts: 2,
        decisions: 88,
        by_outcome: { insufficient_data: 73 },
        alerts_by_status: { "open:critical": 1, "open:high": 1 },
      },
    },
    portfolio: { portfolios: 7, open_positions: 1 },
    execution: { paper_only: true, counts: { orders: 1, fills: 1, inflight_pending: 0 } },
    autonomy: {
      mode: "autonomous",
      runtime_state: "running",
      lease: { valid: true },
      operator_authorized: false,
      operator_authorization_configured: true,
    },
    forecasting: { models: { active: 1 }, metrics: { forecasts: 8, pending: 8 }, last_error: "" },
    activity: { events: 26 },
  },
  audit: { records: 981 },
};

/* ── Companion: the eight states ───────────────────────────────────────── */

test("the companion defines exactly the nine required states", () => {
  assert.deepEqual(ALL_STATES, [
    "idle",
    "listening",
    "thinking",
    "analyzing",
    "executing",
    "speaking",
    "success",
    "uncertainty",
    "error",
  ]);
  assert.equal(Object.keys(COMPANION_STATES).length, 9);
});

test("every state has a label, an expression and an accessibility description", () => {
  for (const state of ALL_STATES) {
    const spec = COMPANION_STATES[state];
    assert.ok(spec.label.length > 1, `${state} needs a label`);
    assert.ok(spec.description.length > 20, `${state} needs a real description`);
    assert.ok(["idle", "live", "busy", "ok", "uncertain", "bad"].includes(spec.tone), `${state} tone`);
    assert.equal(typeof spec.expression.eyeOpen, "number");
    assert.equal(typeof spec.expression.mouth, "string");
  }
  const labels = new Set(ALL_STATES.map((state) => COMPANION_STATES[state].label));
  assert.equal(labels.size, 9, "every state reads differently");
});

test("the visual states are distinguishable, not eight copies of one face", () => {
  const signatures = new Set(
    ALL_STATES.map((state) => {
      const e = COMPANION_STATES[state].expression;
      return `${e.eyeOpen}|${e.gazeX}|${e.gazeY}|${e.brow}|${e.mouth}`;
    }),
  );
  assert.equal(signatures.size, 9);
});

/* ── Companion: transitions ────────────────────────────────────────────── */

test("every declared transition is accepted and every other one is refused", () => {
  for (const from of ALL_STATES) {
    for (const to of ALL_STATES) {
      const declared = from === to || COMPANION_TRANSITIONS[from].includes(to);
      assert.equal(canTransition(from, to), declared, `${from} → ${to}`);
    }
  }
});

test("success is never reachable from a state with no work in flight", () => {
  assert.equal(canTransition("idle", "success"), false);
  assert.equal(canTransition("listening", "success"), false);
  assert.equal(canTransition("error", "success"), false);
  for (const state of ["thinking", "analyzing", "executing"] as CompanionState[]) {
    assert.equal(canTransition(state, "success"), true, `${state} → success`);
  }
});

test("an illegal transition is refused and the previous state is preserved", () => {
  const result = reduceCompanion({ state: "idle", detail: "nothing running" }, {
    type: "domain.event",
    state: "success",
    detail: "fabricated",
  });
  assert.equal(result.accepted, false);
  assert.equal(result.state, "idle");
  assert.equal(result.detail, "nothing running");
  assert.match(result.reason || "", /not an allowed transition/);
});

test("an unknown state name is refused rather than adopted", () => {
  const result = reduceCompanion({ state: "thinking" }, { type: "x", state: "dancing" as CompanionState });
  assert.equal(result.accepted, false);
  assert.equal(result.state, "thinking");
  assert.match(result.reason || "", /unknown state/);
});

test("a same-state step is accepted because it carries a newer detail", () => {
  const result = reduceCompanion({ state: "executing", detail: "opening order" }, {
    type: "request.start",
    state: "executing",
    detail: "sending fill",
  });
  assert.equal(result.accepted, true);
  assert.equal(result.detail, "sending fill");
});

test("event ordering: a full pipeline is accepted in order and out of order it is not", () => {
  const ordered: CompanionState[] = ["thinking", "analyzing", "executing", "success", "idle"];
  let current = { state: "idle" as CompanionState, detail: "", stage: "idle" as const };
  for (const state of ordered) {
    const step = reduceCompanion(current, { type: "test", state, detail: state, verified: true });
    assert.equal(step.accepted, true, `expected ${current.state} → ${state} to be legal`);
    current = { state: step.state, detail: step.detail, stage: step.stage };
  }
  // A late success signal cannot jump straight back from idle.
  const late = reduceCompanion(current, { type: "test", state: "success" });
  assert.equal(late.accepted, false);
});

test("successIsEarned refuses a success that follows nothing", () => {
  const signal = { type: "domain.event", state: "success" as CompanionState, verified: true };
  assert.equal(successIsEarned("idle", signal), false);
  assert.equal(successIsEarned("error", signal), false);
  assert.equal(successIsEarned("executing", signal), true);
  assert.equal(successIsEarned("uncertainty", signal), true);
  // Non-success signals are unaffected by this guard.
  assert.equal(successIsEarned("idle", { type: "x", state: "thinking" }), true);
});

/* ── Companion: HTTP lifecycle ─────────────────────────────────────────── */

test("a read is planning while in flight and settles silently on success", () => {
  const start = signalForApi({ phase: "start", method: "GET", path: "/market/overview" });
  assert.equal(start?.state, "thinking");
  // A 200 on a poll is not a completed task, so it emits no signal at all.
  assert.equal(signalForApi({ phase: "ok", method: "GET", path: "/market/overview" }), null);
});

test("an accepted write is a verified success and a refused write is an error", () => {
  const write = signalForApi({ phase: "start", method: "POST", path: "/market/autonomy/pause" });
  assert.equal(write?.state, "executing");

  const ok = signalForApi({ phase: "ok", method: "POST", path: "/market/autonomy/pause", status: 200 });
  assert.equal(ok?.state, "success");
  assert.equal(ok?.verified, true);

  const bad = signalForApi({ phase: "error", method: "POST", path: "/market/autonomy/pause", status: 500, message: "backend exploded" });
  assert.equal(bad?.state, "error");
  assert.equal(bad?.operationStatus, "failed");
  assert.match(bad?.detail || "", /500|backend exploded/);
});

test("a write refused for authorization waits for approval instead of claiming failure", () => {
  const waiting = signalForApi({
    phase: "error",
    method: "POST",
    path: "/market/autonomy/pause",
    status: 403,
    message: "operator token required",
  });
  assert.equal(waiting?.state, "uncertainty");
  assert.equal(waiting?.operationStatus, "waiting");
  assert.match(waiting?.detail || "", /Approval required/);
  // A read that is merely unauthenticated is not an approval gate.
  const readRefused = signalForApi({ phase: "error", method: "GET", path: "/market/overview", status: 403, message: "no token" });
  assert.equal(readRefused?.state, "error");
  assert.equal(readRefused?.operationStatus, "failed");
});

test("analysis writes enter ANALYZING, ordinary writes remain EXECUTING", () => {
  for (const path of [
    "/market/discovery/cycle",
    "/market/forecasts",
    "/market/adaptive/regime/analyze",
    "/market/forecast-intelligence/analyze",
  ]) {
    assert.equal(isAnalysisPath(path), true, path);
    assert.equal(signalForApi({ phase: "start", method: "POST", path })?.state, "analyzing", path);
  }
  for (const path of ["/market/watchlists", "/market/autonomy/pause", "/market/watchlists/wl_1/members"]) {
    assert.equal(isAnalysisPath(path), false, path);
    assert.equal(signalForApi({ phase: "start", method: "POST", path })?.state, "executing", path);
  }
});

test("a confirmed write names the backend record, and only a confirmed write gets an id", () => {
  const start = signalForApi({ phase: "start", method: "POST", path: "/market/watchlists" });
  assert.doesNotMatch(start?.detail || "", /wl_/);
  const ok = signalForApi({
    phase: "ok",
    method: "POST",
    path: "/market/watchlists",
    status: 200,
    recordId: "wl_real_123",
  });
  assert.equal(ok?.state, "success");
  assert.equal(ok?.verified, true);
  assert.match(ok?.detail || "", /watchlists/);
  assert.match(ok?.detail || "", /wl_real_123/);
  const read = signalForApi({ phase: "ok", method: "GET", path: "/market/overview", status: 200, recordId: "ignored" });
  assert.equal(read, null, "a read must never become a completed task");
});

test("the live-channel session handshake is transport, not a completed task", () => {
  for (const phase of ["start", "ok", "error"] as const) {
    assert.equal(
      signalForApi({ phase, method: "POST", path: "/events/session", status: phase === "error" ? 503 : 200 }),
      null,
      `${phase} on /events/session must not change the companion`,
    );
  }
});

test("a transport failure with no status is still an honest error", () => {
  const signal = signalForApi({ phase: "error", method: "GET", path: "/market/overview" });
  assert.equal(signal?.state, "error");
  assert.match(signal?.detail || "", /did not answer/);
});

test("write detection covers the mutating verbs only", () => {
  assert.equal(isWriteMethod("POST"), true);
  assert.equal(isWriteMethod("patch"), true);
  assert.equal(isWriteMethod("DELETE"), true);
  assert.equal(isWriteMethod("GET"), false);
  assert.equal(isWriteMethod("HEAD"), false);
});

test("endpoint mapping keeps the map honest about what a path touches", () => {
  assert.equal(stageForPath("/market/data/quote/XNSE:TCS"), "data");
  assert.equal(stageForPath("/market/forecasts/status"), "forecast");
  assert.equal(stageForPath("/market/risk/alerts"), "risk");
  assert.equal(stageForPath("/market/paper/orders"), "execute");
  assert.equal(stageForPath("/market/audit"), "audit");
  assert.equal(endpointLabel("/market/risk/alerts?status=open&limit=50"), "risk alerts");
});

/* ── Companion: NovaMarket domain events ───────────────────────────────── */

test("market-data events map to the documented states", () => {
  assert.equal(signalForDomainEvent("novamarket.data.stale")?.state, "uncertainty");
  assert.equal(signalForDomainEvent("novamarket.data.unavailable")?.state, "error");
  assert.equal(signalForDomainEvent("novamarket.data.available")?.state, "success");
  assert.equal(signalForDomainEvent("novamarket.data.ingested")?.state, "executing");
});

test("forecast events map to analyzing and success, never a fabricated idle success", () => {
  assert.equal(signalForDomainEvent("novamarket.forecast.created")?.state, "analyzing");
  assert.equal(signalForDomainEvent("novamarket.forecast.generated")?.state, "analyzing");
  assert.equal(signalForDomainEvent("novamarket.forecast.completed")?.state, "success");
  assert.equal(signalForDomainEvent("novamarket.prediction.abstained")?.state, "uncertainty");
});

test("a remote event is correlated to the active operation's desk stage", () => {
  assert.equal(domainEventBelongsTo("novamarket.forecast.completed", "forecast"), true);
  assert.equal(domainEventBelongsTo("novamarket.discovery.cycle", "forecast"), false, "unmapped events do not belong to a task");
  assert.equal(domainEventBelongsTo("novamarket.data.ingested", "forecast"), false);
  assert.equal(domainEventBelongsTo("novamarket.data.ingested", "data"), true);
  assert.equal(domainEventBelongsTo("novamarket.paper.order.created", "execute"), true);
  assert.equal(domainEventBelongsTo("novamarket.paper.order.created", "plan"), false);
});

test("the event store ignores unrelated and duplicate live frames", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /const activeWrite = \[\.\.\.observedOperations\]\.reverse\(\)\.find/);
  assert.match(source, /if \(activeWrite && !domainEventBelongsTo\(type, activeWrite\.stage\)\) return/);
  assert.match(source, /eventKey === lastDomainKey && eventAt - lastDomainAt < 1_500/);
  assert.match(source, /const activeWrite = \[\.\.\.observedOperations\]\.reverse\(\)\.find\(\(operation\) => operation\.write\)/);
  assert.match(source, /if \(activeWrite && signal\.state === "success"\) return/);
});

test("any live event cannot dismiss a confirmed task during its hold", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /if \(state === "success"\) \{[\s\S]*?label: "Live event"[\s\S]*?return;/);
});

test("reads cannot erase a confirmed task during its hold", () => {
  // A 200 on a read emits no state at all, so it can never become a success…
  assert.equal(signalForApi({ phase: "ok", method: "GET", path: "/market/overview", status: 200 }), null);
  // …and the store's read path must not touch a success hold that is still
  // showing a confirmed write.
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /if \(state === "success" && \(!write \|\| background\)\) return/);
  assert.match(source, /background && observedOperations\.some\(\(operation\) => operation\.write\)\) return/);
  assert.match(source, /if \(state === "success" && \(!isWriteMethod\(activity\.method\) \|\| isBackgroundWrite\(activity\.path\)\)\) return/);
  assert.match(
    source,
    /activity\.phase === "ok" &&\s*!write &&\s*inFlight === 0 &&\s*\(state === "thinking" \|\| state === "analyzing"\)/,
  );
  assert.doesNotMatch(source, /state !== "success" \|\| inFlight > 0/);
});

test("the event source is reference-counted and reconnects with one stream", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /if \(stream \|\| retryTimer\) return/);
  assert.match(source, /refCount \+= 1/);
  assert.match(source, /if \(refCount === 1\)/);
  assert.match(source, /stream\?\.close\(\)/);
  assert.match(source, /new EventSource\(`\$\{API_BASE\}\/events\/stream`\)/);
});

test("insufficient evidence and degraded models are uncertainty, never error", () => {
  for (const type of [
    "novamarket.prediction.abstained",
    "novamarket.forecast.model.degraded",
    "novamarket.policy.degraded",
    "novamarket.data.stale",
  ]) {
    const signal = signalForDomainEvent(type);
    assert.equal(signal?.state, "uncertainty", type);
  }
});

test("a HOLD decision is never represented as an error", () => {
  for (const type of ["novamarket.decision.hold.recorded", "novamarket.prediction.decision.hold"]) {
    const signal = signalForDomainEvent(type);
    assert.notEqual(signal?.state, "error", `${type} must not be an error`);
  }
});

test("failures are matched before successes, whatever else the type contains", () => {
  // "unavailable" also contains no success word, but this guards the ordering
  // for types that carry both families, e.g. model.validation.completed with a
  // trailing status the backend adds later.
  assert.equal(signalForDomainEvent("novamarket.data.unavailable")?.state, "error");
  assert.equal(signalForDomainEvent("novamarket.forecast.completed")?.state, "success");
  assert.equal(signalForDomainEvent("novamarket.unknown.thing"), null);
});

/* ── Companion: status snapshots ───────────────────────────────────────── */

test("a healthy snapshot changes nothing and a closed session is not a fault", () => {
  assert.equal(signalForSnapshot({ status: { health: { state: "ok" }, market_session: { state: "closed" } } }), null);
  assert.equal(signalForSnapshot(null), null);
  assert.equal(signalForSnapshot({}), null);
});

test("degraded health, stale data and a pause are uncertainty", () => {
  assert.equal(signalForSnapshot({ status: { health: { state: "degraded" } } })?.state, "uncertainty");
  assert.equal(signalForSnapshot({ status: { paused: true } })?.state, "uncertainty");
  assert.equal(
    signalForSnapshot({ status: { health: { state: "ok" }, data_freshness: { state: "stale" } } })?.state,
    "uncertainty",
  );
});

test("an unhealthy snapshot is an error with the backend's own detail", () => {
  const signal = signalForSnapshot({ status: { health: { state: "unhealthy", detail: "provider down" } } });
  assert.equal(signal?.state, "error");
  assert.equal(signal?.detail, "provider down");
});

test("a snapshot may not overwrite work in flight or a reported failure", () => {
  assert.equal(snapshotMayApply("idle"), true);
  assert.equal(snapshotMayApply("uncertainty"), true);
  assert.equal(snapshotMayApply("thinking"), false);
  assert.equal(snapshotMayApply("executing"), false);
  assert.equal(snapshotMayApply("error"), false);
});

test("restart recovery: no persisted state means the first reduction starts at idle", () => {
  const first = reduceCompanion(null, { type: "operator.focus", state: "listening" });
  assert.equal(first.accepted, true);
  const rejected = reduceCompanion(null, { type: "restore", state: "success", verified: true });
  assert.equal(rejected.accepted, false, "a restored success is refused: nothing ran in this session");
  assert.equal(rejected.state, "idle");
});

/* ── NOVA: behaviour, context and grounded conversation ─────────────────── */

test("every NOVA state declares an entry, exit and recovery contract, and success has a hold", () => {
  for (const state of ALL_STATES) {
    const spec = COMPANION_STATES[state];
    assert.ok(spec.behavior.entry.length > 20, `${state} entry`);
    assert.ok(spec.behavior.exit.length > 20, `${state} exit`);
    assert.ok(spec.behavior.recovery.length > 20, `${state} recovery`);
    assert.ok(spec.motion.length > 2, `${state} motion`);
  }
  assert.equal(COMPANION_STATES.success.behavior.holdMs, 6500);
  assert.equal(COMPANION_STATES.error.behavior.holdMs, undefined, "an error is acknowledged, not timed away");
});

test("workspace context is derived from the real route and snapshot fields", () => {
  const context = buildCompanionContext({ page: "risk", path: "risk", title: "Risk Management" }, companionOverview);
  assert.equal(context.scope.key, "risk");
  assert.equal(context.live, "live");
  assert.equal(context.risk?.openAlerts, 2);
  assert.equal(context.risk?.critical, 1);
  assert.equal(context.health?.state, "ok");
  assert.equal(context.session?.state, "weekend");
  assert.equal(context.portfolio?.books, 7);
  assert.equal(context.paper?.inFlight, 0);
  assert.equal(context.autonomy?.leaseValid, true);
  assert.equal(context.audit?.records, 981);
  assert.equal(context.ageMs !== null && context.ageMs < 5000, true);
  // The console receives aggregates only, never a holding row or account identifier.
  const serialized = JSON.stringify(context);
  assert.ok(!/holding|account_id|positions\s*:\s*\[/i.test(serialized));
});

test("the attention check quotes the live alert mix and the prompt rail is real questions", () => {
  const context = buildCompanionContext({ page: "dashboard", path: "dashboard" }, companionOverview);
  const attention = attentionBriefing(context);
  assert.match(attention.text, /1 critical risk alert/);
  assert.equal(attention.tone, "bad", "a critical alert is not a soft warning");
  assert.match(attention.source, /Live \/market\/overview/);
  assert.ok(NOVA_PROMPTS.length >= 4);
  assert.ok(NOVA_PROMPTS.every((prompt) => prompt.label.length > 0 && prompt.question.length > 0));
  assert.ok(NOVA_PROMPTS.some((prompt) => prompt.label === "Check the risk gate"));
});

test("a grounded risk answer quotes the live fields and names its source", () => {
  const context = buildCompanionContext({ page: "risk", path: "risk" }, companionOverview);
  const reply = answerNova("What does the risk gate report?", context);
  assert.match(reply.text, /2 open risk alerts/);
  assert.match(reply.text, /1 critical/);
  assert.match(reply.text, /88 risk decisions/);
  assert.match(reply.source, /Live \/market\/overview/);
  assert.ok(reply.facts.some((fact) => fact.label === "Open alerts" && fact.value === "2"));
});

test("an offline console refuses to invent a status or a number", () => {
  const context = buildCompanionContext(
    { page: "risk", path: "risk" },
    null,
    { failed: true, error: "Cannot reach the NovaMarket backend." },
  );
  assert.equal(context.live, "offline");
  const reply = answerNova("What is the risk gate reporting?", context);
  assert.match(reply.text, /cannot answer that truthfully/i);
  assert.equal(reply.facts.length, 0);
  assert.ok(!/\d+ open risk/.test(reply.text));
  assert.equal(answerNova("What needs attention?", context).tone, "bad");
});

test("a missing risk field reads as not reported, never as zero or healthy", () => {
  const partial = structuredClone(companionOverview);
  delete (partial.status.risk.metrics as any).open_alerts;
  const context = buildCompanionContext({ page: "risk", path: "risk" }, partial);
  assert.equal(context.risk?.openAlerts, null);
  const reply = answerNova("Check risk", context);
  assert.match(reply.text, /not reported/i);
  assert.ok(!/0 open risk alerts/i.test(reply.text));
  const facts = contextFacts(context);
  assert.ok(facts.some((fact) => fact.label === "Open alerts" && fact.missing));
});

test("a stale snapshot is labelled with its age in answers and the briefing", () => {
  const stale = structuredClone(companionOverview);
  stale.generated_at = new Date(Date.now() - 11 * 60_000).toISOString();
  const context = buildCompanionContext({ page: "dashboard", path: "dashboard" }, stale);
  assert.equal(context.live, "stale");
  assert.match(context.liveDetail, /11 minutes old/);
  const reply = briefingForContext(context);
  assert.match(reply.text, /11 minutes old/);
  assert.equal(reply.tone, "warn");
});

test("an old overview is UNCERTAINTY even when health still reads ok", () => {
  assert.equal(signalForSnapshot(companionOverview), null, "a fresh healthy snapshot is not a state change");
  const old = {
    ...companionOverview,
    generated_at: new Date(Date.now() - SNAPSHOT_STALE_MS - 5_000).toISOString(),
  };
  const signal = signalForSnapshot(old);
  assert.equal(signal?.state, "uncertainty");
  assert.match(signal?.detail || "", /minutes old/);
  assert.equal(signalForSnapshot({ ...old, generated_at: "not-a-date" }), null, "a missing age is not invented");
});

test("navigation answers use the desk's real route table and never auto-navigate", () => {
  const context = buildCompanionContext({ page: "dashboard", path: "dashboard" }, companionOverview);
  const reply = answerNova("Open risk management.", context);
  assert.equal(reply.action?.route, "risk");
  assert.match(reply.text, /navigation/i);
  assert.equal(reply.facts.length, 0);
  assert.equal(answerNova("Open a place that does not exist", context).action, undefined);
});

test("an unsupported question falls through to a transparent capability reply", () => {
  const context = buildCompanionContext({ page: "dashboard", path: "dashboard" }, companionOverview);
  const reply = answerNova("Should I buy Reliance tomorrow?", context);
  assert.match(reply.text, /do not have a grounded answer|will not infer/i);
  assert.equal(reply.action, undefined);
  assert.ok(!/buy|sell/i.test(reply.text), "the fallback never recommends a trade");
});

test("the companion offers a real, bounded safe task with no order path", () => {
  const store = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  const source = readFileSync(new URL("../src/companion/Companion.tsx", import.meta.url), "utf8");
  assert.match(store, /apiPost<any>\(\s*"\/market\/discovery\/cycle",\s*\{ force: true \}/);
  assert.match(store, /observe: false/, "the discovery operation records its own timeline, not a duplicate request");
  assert.match(store, /operationStatus: "completed"/);
  assert.match(source, /Run the NM-05 discovery cycle/);
  assert.match(source, /It cannot place an order, change risk or alter autonomy/);
  assert.match(source, /role="status"/);
});

test("the NOVA console has one shared overview source, not a second poll", () => {
  const app = readFileSync(new URL("../src/App.tsx", import.meta.url), "utf8");
  const atrium = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const companion = readFileSync(new URL("../src/companion/Companion.tsx", import.meta.url), "utf8");
  assert.match(app, /MarketOverviewProvider/);
  assert.match(atrium, /useMarketOverview\(\)/);
  assert.match(companion, /useMarketOverview\(\)/);
  assert.ok(!atrium.includes('useApi<any>("/market/overview"'), "Atrium must consume the shared overview");
  assert.ok(!companion.includes('useApi<any>("/market/overview"'), "NOVA must consume the shared overview");
  assert.match(companion, /agents\.data/);
});

test("the workspace is a labelled modal log with a focus trap and reduced-motion rules", () => {
  const source = readFileSync(new URL("../src/companion/Companion.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/extras.css", import.meta.url), "utf8");
  assert.match(source, /role="dialog"/);
  assert.match(source, /aria-modal="true"/);
  assert.match(source, /aria-labelledby="nova-workspace-title"/);
  assert.match(source, /role="log"/);
  assert.match(source, /aria-live="polite"/);
  assert.match(source, /event\.key !== "Tab"/);
  assert.match(source, /transcript\.scrollTop = snapshot\.conversation\.length === 0 \? 0 : transcript\.scrollHeight/);
  assert.match(source, /previousFocus\.current\?\.focus\(\)/);
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)/);
  assert.match(css, /animation: none !important/);
});

/* ── Atrium: facilities, navigation and dependency graph ───────────────── */

test("the map has the eight required facilities with unique ids, roles and archetypes", () => {
  assert.equal(ATRIUM_NODES.length, 8);
  assert.equal(new Set(ATRIUM_NODES.map((node) => node.id)).size, 8);
  assert.equal(new Set(ATRIUM_NODES.map((node) => node.role)).size, 8, "every facility has its own role");
  assert.equal(new Set(ATRIUM_NODES.map((node) => node.kind)).size, 8, "every facility has its own building archetype");
  assert.equal(new Set(ATRIUM_NODES.map((node) => node.label)).size, 8);
  for (const node of ATRIUM_NODES) {
    assert.ok(node.label.length > 2, `${node.id} label`);
    assert.ok(node.description.length > 30, `${node.id} description`);
    assert.ok(node.width > 0 && node.depth > 0 && node.height > 0, `${node.id} needs a real volume`);
  }
});

test("every node opens a route that exists in the desk's own routing table", () => {
  const navSource = readFileSync(new URL("../src/nav.ts", import.meta.url), "utf8");
  const appSource = readFileSync(new URL("../src/App.tsx", import.meta.url), "utf8");
  const titles = new Set(
    Array.from(navSource.matchAll(/^\s{2}"?([a-z0-9/]+)"?:/gm)).map((match) => match[1]),
  );
  const cases = new Set(Array.from(appSource.matchAll(/case "([a-z0-9/]+)":/g)).map((match) => match[1]));
  for (const node of ATRIUM_NODES) {
    assert.ok(titles.has(node.target), `${node.id} target "${node.target}" is not in ROUTE_TITLES`);
    const page = node.target.split("/")[0];
    assert.ok(cases.has(page), `${node.id} target page "${page}" has no case in App.tsx`);
  }
});

test("links only reference real nodes, are labelled and form a connected pipeline", () => {
  const ids = new Set(ATRIUM_NODES.map((node) => node.id));
  for (const link of ATRIUM_LINKS) {
    assert.ok(ids.has(link.from), `unknown source ${link.from}`);
    assert.ok(ids.has(link.to), `unknown target ${link.to}`);
    assert.ok(link.label.length > 2, "a dependency states what flows");
    assert.notEqual(link.from, link.to);
    assert.ok(["data", "control"].includes(link.kind));
  }
  const reached = new Set<string>(["ingest"]);
  let changed = true;
  while (changed) {
    changed = false;
    for (const link of ATRIUM_LINKS) {
      if (reached.has(link.from) && !reached.has(link.to)) {
        reached.add(link.to);
        changed = true;
      }
    }
  }
  assert.equal(reached.size, ATRIUM_NODES.length, "every facility is reachable from ingestion");
  assert.equal(ATRIUM_LINKS.length, 9, "the nine dependencies are preserved");
});

test("the data pipeline runs feed → validate → forecast → gate → books → paper → audit", () => {
  const chain = ATRIUM_LINKS.filter((link) => link.kind === "data").map((link) => `${link.from}>${link.to}`);
  for (const step of ["ingest>validate", "validate>forecast", "forecast>risk", "risk>portfolio", "portfolio>paper", "paper>audit"]) {
    assert.ok(chain.includes(step), `missing pipeline step ${step}`);
  }
});

test("control edges connect the autonomy loop to the gate and the books", () => {
  const control = ATRIUM_LINKS.filter((link) => link.kind === "control");
  assert.equal(control.length, 2);
  assert.ok(control.some((link) => link.from === "autonomy" && link.to === "risk"));
  assert.ok(control.some((link) => link.from === "portfolio" && link.to === "autonomy"));
});

/* ── Atrium: isometric geometry ────────────────────────────────────────── */

test("the projection is deterministic and inverts its own anchors", () => {
  const a = project(2, 5, 40);
  const b = project(2, 5, 40);
  assert.deepEqual(a, b);
  // Raising a point moves it up the screen and nowhere else.
  assert.equal(project(2, 5, 50).y, a.y - 10);
  assert.equal(project(2, 5, 50).x, a.x);
});

test("every building in both layouts is a real box: roof, two lit faces, a plinth", () => {
  for (const mode of ["wide", "tall"] as const) {
    const scene = buildScene(mode);
    assert.equal(scene.facilities.length, 8);
    for (const facility of scene.facilities) {
      assert.equal(facility.faces.length, 3, `${facility.id} faces`);
      assert.deepEqual(
        facility.faces.map((face) => face.shade).sort(),
        ["left", "right", "top"],
        `${facility.id} must have three differently-shaded faces`,
      );
      for (const face of facility.faces) {
        assert.equal(face.points.split(" ").length, 4, `${facility.id} ${face.shade} is a quad`);
        assert.ok(!/NaN|Infinity/.test(face.points));
      }
      assert.equal(facility.plinth.length, 3, `${facility.id} plinth`);
      assert.ok(facility.dims.height > 0 && facility.dims.width > 0);
      assert.notDeepEqual(facility.roof.a, facility.roof.c, `${facility.id} roof has area`);
    }
  }
});

test("every facility and label stays inside the canvas, and no two overlap", () => {
  for (const mode of ["wide", "tall"] as const) {
    const scene = buildScene(mode);
    for (const facility of scene.facilities) {
      const b = facility.bbox;
      assert.ok(b.minX >= 0 && b.minY >= 0, `${mode}/${facility.id} starts inside the canvas`);
      assert.ok(b.maxX <= scene.canvas.width && b.maxY <= scene.canvas.height, `${mode}/${facility.id} ends inside the canvas`);
      const label = labelPosition(facility, scene);
      assert.match(label.left, /^\d+(\.\d+)?%$/);
      assert.match(label.top, /^\d+(\.\d+)?%$/);
      assert.ok(parseFloat(label.left) > 3 && parseFloat(label.left) < 97, `${facility.id} label is not on the edge`);
    }
    for (let i = 0; i < scene.facilities.length; i += 1) {
      for (let j = i + 1; j < scene.facilities.length; j += 1) {
        const a = scene.facilities[i].bbox;
        const b = scene.facilities[j].bbox;
        const overlapX = Math.min(a.maxX, b.maxX) - Math.max(a.minX, b.minX);
        const overlapY = Math.min(a.maxY, b.maxY) - Math.max(a.minY, b.minY);
        assert.ok(overlapX <= 0 || overlapY <= 0, `${mode}: ${scene.facilities[i].id} overlaps ${scene.facilities[j].id}`);
      }
    }
  }
});

test("the two layouts really differ, so a phone does not get the desktop city", () => {
  const wide = buildScene("wide");
  const tall = buildScene("tall");
  assert.ok(wide.canvas.width > tall.canvas.width);
  assert.ok(tall.canvas.height > wide.canvas.height);
  const wideOrder = wide.facilities.map((facility) => Math.round(facility.anchors.centre.y));
  const tallOrder = tall.facilities.map((facility) => Math.round(facility.anchors.centre.y));
  assert.notDeepEqual(wideOrder, tallOrder);
});

test("labels grow away from the map edge instead of being clipped", () => {
  const scene = buildScene("wide");
  const audit = scene.facilities.find((facility) => facility.id === "audit")!;
  const middle = scene.facilities.find((facility) => facility.id === "forecast")!;
  assert.equal(labelAlign(audit, scene), "end");
  assert.equal(labelAlign(middle, scene), "center");
});

test("every pipeline leaves its source and lands exactly on its target", () => {
  for (const mode of ["wide", "tall"] as const) {
    const scene = buildScene(mode);
    assert.equal(scene.edges.length, 9);
    for (const edge of scene.edges) {
      assert.ok(!/NaN|Infinity/.test(edge.path), `${edge.id} path`);
      assert.ok(edge.path.startsWith("M "));
      assert.ok(Number.isFinite(edge.arrow.x) && Number.isFinite(edge.arrow.y));
      assert.ok(Number.isFinite(edge.arrow.angle));
      const target = scene.facilities.find((facility) => facility.id === edge.to)!;
      assert.ok(Math.abs(target.anchors.centre.x - edge.arrow.x) < 0.6, `${edge.id} lands on its target`);
    }
  }
});

test("connection labels never sit on a building or on each other", () => {
  for (const mode of ["wide", "tall"] as const) {
    const scene = buildScene(mode);
    const placed = scene.edges.filter((edge) => edge.labelAt);
    assert.ok(placed.length >= 5, `${mode}: too few labels placed`);
    const boxes = placed.map((edge) => ({
      id: edge.id,
      minX: edge.labelAt!.x - 39,
      maxX: edge.labelAt!.x + 39,
      minY: edge.labelAt!.y - 8,
      maxY: edge.labelAt!.y + 8,
    }));
    for (const box of boxes) {
      for (const facility of scene.facilities) {
        const b = facility.bbox;
        assert.ok(
          box.maxX <= b.minX || box.minX >= b.maxX || box.maxY <= b.minY || box.minY >= b.maxY,
          `${mode}: label ${box.id} sits on ${facility.id}`,
        );
      }
    }
    for (let i = 0; i < boxes.length; i += 1) {
      for (let j = i + 1; j < boxes.length; j += 1) {
        const a = boxes[i];
        const b = boxes[j];
        assert.ok(
          a.maxX <= b.minX || a.minX >= b.maxX || a.maxY <= b.minY || a.minY >= b.maxY,
          `${mode}: labels ${a.id} and ${b.id} collide`,
        );
      }
    }
  }
});

/* ── Atrium: badge honesty against the real payload shape ──────────────── */

const realOverview = {
  generated_at: "2026-11-28T16:22:39.890118+00:00",
  status: {
    lifecycle: "running",
    operational: true,
    health: { state: "ok", healthy: true, reasons: [], checked_at: "2026-11-28T16:22:36Z" },
    dependencies: Array.from({ length: 9 }, (_, index) => ({ name: `dep_${index}`, available: true })),
    market_session: {
      state: "weekend",
      label: "NSE/BSE WEEKEND — CLOSED",
      timezone: "Asia/Kolkata",
      next_open: "2026-11-30T09:15:00+05:30",
      refresh: { phase: "hourly", live: false },
    },
    market_data: { store: { instruments: 4815, observations: 2675, bars: 34391, ok: true }, enabled_providers: ["coingecko", "yahoo"] },
    forecasting: {
      initialised: true,
      model_catalog_version: "nm06-models-1.0",
      models: { active: 1, experimental: 3, validated: 2 },
      metrics: { forecasts: 8, pending: 8, evaluated: 0, training_runs: 8 },
      last_error: "",
    },
    risk: {
      policy_version: "nm08-risk-1.0",
      metrics: {
        decisions: 88,
        open_alerts: 2,
        by_outcome: { approved: 14, insufficient_data: 73, rejected: 1 },
        alerts_by_status: { "open:critical": 1, "open:high": 1 },
      },
      last_error: "",
    },
    portfolio: { portfolios: 7, open_positions: 1, valuations: 13, by_status: { active: 7 } },
    execution: {
      paper_only: true,
      live_trading: false,
      counts: { orders: 1, fills: 1, inflight_pending: 0, reconciliations: 0 },
      last_error: "",
    },
    autonomy: {
      available: true,
      mode: "autonomous",
      runtime_state: "running",
      active_cycle: null,
      lease: { valid: true, held: true },
      operator_authorized: false,
      last_reason: "application start",
      last_error: "",
    },
    activity: { events: 26, last_event: "novamarket.market_event.updated" },
    runtime: { task_running: true, last_tick: "2026-11-28T16:22:23Z", paused: false },
    statistics: { persist_failures: 0 },
  },
  summary: { portfolios: 7, portfolio_value_inr: "139999.22", paper_orders: 1, paper_fills: 1 },
  portfolios: { count: 7, rows: [{ name: "Core short-term book" }] },
  audit: { available: true, records: 981, last_error: "" },
};

const liveFeeds: Feeds = { overview: realOverview, ageMs: 2000 };

test("each facility badge maps to the field the backend really returns", () => {
  const badges = atriumBadges(liveFeeds);
  assert.equal(badges.ingest.text, "Weekend · closed");
  assert.equal(badges.ingest.state, "closed");
  assert.equal(badges.validate.text, "Healthy · 9/9 deps");
  assert.equal(badges.forecast.text, "1 active · 8 forecasts");
  assert.equal(badges.risk.text, "2 open alerts · 1 critical");
  assert.equal(badges.risk.tone, "bad");
  assert.equal(badges.portfolio.text, "7 books · 1 position");
  assert.equal(badges.paper.text, "1 order · 1 fill");
  assert.equal(badges.autonomy.text, "Running · lease held");
  assert.equal(badges.audit.text, "981 rows · 26 events");
  for (const badge of Object.values(badges)) assert.equal(badge.live, true);
});

test("a closed exchange is idle, never a fault", () => {
  const badges = atriumBadges(liveFeeds);
  assert.equal(badges.ingest.tone, "idle");
  assert.equal(badges.ingest.state, "closed");
  assert.notEqual(badges.ingest.tone, "bad");
  assert.match(badges.ingest.reason, /not an ingestion fault/i);
});

test("an open session on a slow refresh is degraded, an open live session is operational", () => {
  const slow = structuredClone(realOverview);
  slow.status.market_session = { state: "open", refresh: { live: false, phase: "hourly" } } as any;
  assert.equal(atriumBadge(ATRIUM_NODES[0], { overview: slow }).tone, "warn");

  const live = structuredClone(realOverview);
  live.status.market_session = { state: "open", refresh: { live: true, phase: "live" } } as any;
  const badge = atriumBadge(ATRIUM_NODES[0], { overview: live });
  assert.equal(badge.tone, "ok");
  assert.match(badge.text, /Live/);
});

test("a failed request says no live link on every facility and invents nothing", () => {
  const badges = atriumBadges({ failed: true });
  for (const badge of Object.values(badges)) {
    assert.equal(badge.text, "No live link");
    assert.equal(badge.tone, "idle");
    assert.equal(badge.state, "unavailable");
    assert.equal(badge.live, false);
    assert.ok(!/\d/.test(badge.text), "a failed feed must not show a number");
  }
});

test("an empty status response never turns into a healthy or zero reading", () => {
  const badges = atriumBadges({ overview: { status: {} } });
  assert.equal(badges.ingest.text, "Session not reported");
  assert.equal(badges.forecast.text, "No model status");
  assert.equal(badges.risk.text, "Alert count not reported");
  assert.equal(badges.portfolio.text, "Book count not reported");
  assert.equal(badges.audit.text, "Trail count not reported");
  for (const badge of Object.values(badges)) assert.notEqual(badge.tone, "ok");
});

test("a stale snapshot is downgraded, even when the fields themselves are healthy", () => {
  const stale = atriumBadges({ overview: realOverview, ageMs: 12 * 60_000 });
  assert.equal(stale.validate.tone, "warn");
  assert.equal(stale.validate.state, "degraded");
  assert.match(stale.validate.reason, /12 minutes old/);
  assert.equal(snapshotAgeMs({ generated_at: new Date(Date.now() - 90_000).toISOString() }, Date.now())! >= 89_000, true);
  assert.equal(snapshotAgeMs({}), null);
});

test("paper in flight is processing, and the paper path stays paper-only", () => {
  const inFlight = structuredClone(realOverview);
  inFlight.status.execution.counts.inflight_pending = 3;
  const badge = facilityStatus(ATRIUM_NODES.find((node) => node.id === "paper")!, { overview: inFlight });
  assert.equal(badge.state, "processing");
  assert.match(badge.text, /Processing 3 orders/);
  assert.match(atriumBadge(ATRIUM_NODES.find((node) => node.id === "paper")!, liveFeeds).text, /1 order/);
});

test("a paused autonomy loop, an invalid lease and a lease-held loop read differently", () => {
  const paused = structuredClone(realOverview);
  paused.status.autonomy.mode = "paused";
  paused.status.autonomy.runtime_state = "paused";
  assert.equal(atriumBadge(ATRIUM_NODES.find((node) => node.id === "autonomy")!, { overview: paused }).text, "Paused");

  const noLease = structuredClone(realOverview);
  noLease.status.autonomy.lease = { valid: false, held: false } as any;
  assert.equal(atriumBadge(ATRIUM_NODES.find((node) => node.id === "autonomy")!, { overview: noLease }).tone, "warn");
});

test("a blocked forecast engine or gate reports the backend's own error text", () => {
  const broken = structuredClone(realOverview);
  broken.status.forecasting.last_error = "model artefact missing";
  assert.equal(atriumBadge(ATRIUM_NODES.find((node) => node.id === "forecast")!, { overview: broken }).text, "Model error");
  const gate = structuredClone(realOverview);
  gate.status.risk.last_error = "policy store unavailable";
  const badge = atriumBadge(ATRIUM_NODES.find((node) => node.id === "risk")!, { overview: gate });
  assert.equal(badge.tone, "bad");
  assert.match(badge.text, /Gate error/);
});

test("counts read in the singular when there is one of them", () => {
  assert.match(atriumBadge(ATRIUM_NODES.find((node) => node.id === "portfolio")!, liveFeeds).text, /7 books · 1 position/);
  const single = structuredClone(realOverview);
  single.status.risk.metrics.open_alerts = 1;
  single.status.risk.metrics.alerts_by_status = { "open:high": 1 } as any;
  assert.match(atriumBadge(ATRIUM_NODES.find((node) => node.id === "risk")!, { overview: single }).text, /^1 open alert · 1 high/);
});

test("the summary strip quotes the same snapshot as the map", () => {
  const summary = sceneSummary(liveFeeds);
  assert.deepEqual(summary.map((row) => row.value), ["Running", "Weekend — closed", "2 open alerts", "1 order · 1 fill"]);
  const failed = sceneSummary({ failed: true });
  for (const row of failed) {
    assert.equal(row.missing, true);
    assert.match(row.value, /no live link|not reported/);
  }
  // A first request in flight is pending, not an outage.
  const pending = sceneSummary({ awaiting: true });
  assert.ok(pending.every((row) => row.value === "reading…" && row.missing === false));
  assert.deepEqual(sceneSummary({ overview: { status: {} } }).map((row) => row.value), [
    "unknown",
    "not reported",
    "not reported",
    "not reported",
  ]);
});

/* ── Atrium: measurements, dependencies and warnings ───────────────────── */

test("every facility exposes only measurements the payload contains", () => {
  for (const node of ATRIUM_NODES) {
    const rows = facilityMetrics(node, liveFeeds);
    assert.ok(rows.length >= 5, `${node.id} needs a real panel`);
    for (const row of rows) {
      assert.ok(row.label.length > 1);
      if (row.missing) assert.equal(row.value, "not reported");
      else assert.ok(row.value.length > 0 && !/undefined|null|NaN/.test(row.value), `${node.id}/${row.label}`);
    }
  }
  const risk = facilityMetrics(ATRIUM_NODES.find((node) => node.id === "risk")!, liveFeeds);
  assert.equal(risk.find((row) => row.label === "Open alerts")!.value, "2");
  assert.equal(risk.find((row) => row.label === "Insufficient data")!.value, "73");
});

test("a missing optional measurement is named as missing, never zeroed", () => {
  const partial = structuredClone(realOverview);
  delete (partial.status.execution as any).counts;
  const rows = facilityMetrics(ATRIUM_NODES.find((node) => node.id === "paper")!, { overview: partial });
  const orders = rows.find((row) => row.label === "Orders")!;
  assert.equal(orders.missing, true);
  assert.equal(orders.value, "not reported");
  assert.ok(!rows.some((row) => !row.missing && row.value === "0" && row.label === "Orders"));
});

test("the first load shows pending measurements, not missing ones", () => {
  const rows = facilityMetrics(ATRIUM_NODES.find((node) => node.id === "risk")!, { awaiting: true });
  assert.ok(rows.length > 0);
  for (const row of rows) {
    assert.equal(row.value, "reading…");
    assert.equal(row.missing, false);
  }
  // With a real snapshot, the same rows carry the payload's numbers again.
  const live = facilityMetrics(ATRIUM_NODES.find((node) => node.id === "risk")!, liveFeeds);
  assert.equal(live.find((row) => row.label === "Open alerts")!.value, "2");
});

test("the panel knows each facility's incoming and outgoing dependencies", () => {
  const gate = facilityDependencies(ATRIUM_NODES.find((node) => node.id === "risk")!);
  assert.deepEqual(gate.incoming.map((dep) => dep.id).sort(), ["autonomy", "forecast"]);
  assert.deepEqual(gate.outgoing.map((dep) => dep.id).sort(), ["audit", "portfolio"]);
  assert.ok(gate.incoming.some((dep) => dep.kind === "control"));
  const feed = facilityDependencies(ATRIUM_NODES.find((node) => node.id === "ingest")!);
  assert.deepEqual(feed.incoming, []);
});

test("warnings come from the backend's own reason fields", () => {
  const broken = structuredClone(realOverview);
  broken.status.health.reasons = ["bar store integrity check failed"];
  assert.deepEqual(facilityWarnings(ATRIUM_NODES.find((node) => node.id === "validate")!, { overview: broken }), [
    "bar store integrity check failed",
  ]);
  assert.deepEqual(facilityWarnings(ATRIUM_NODES.find((node) => node.id === "validate")!, liveFeeds), []);
});

/* ── Atrium: animation is driven by real state ─────────────────────────── */

test("a pipeline animates only while its source subsystem is really working", () => {
  const link = (from: string) => ATRIUM_LINKS.find((edge) => edge.from === from)!;
  // The exchange is closed, so ingestion is not flowing.
  assert.equal(edgeIsActive(link("ingest"), liveFeeds), false);
  assert.equal(edgeIsActive(link("validate"), liveFeeds), true, "the runtime tick is running");
  assert.equal(edgeIsActive(link("forecast"), liveFeeds), true, "8 forecasts are pending");
  assert.equal(edgeIsActive(link("paper"), liveFeeds), false, "nothing is in flight");

  const opened = structuredClone(realOverview);
  opened.status.market_session = { state: "open", refresh: { live: true } } as any;
  assert.equal(edgeIsActive(link("ingest"), { overview: opened }), true);

  const inFlight = structuredClone(realOverview);
  inFlight.status.execution.counts.inflight_pending = 2;
  assert.equal(edgeIsActive(link("paper"), { overview: inFlight }), true);

  assert.equal(edgeIsActive(link("ingest"), { failed: true }), false);
});

test("reduced motion is honoured in CSS, and flow elements are never rendered at rest", () => {
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)/);
  assert.match(css, /\.a-selection,[\s\S]*animation: none !important;/);
  assert.match(source, /reducedMotion/);
  assert.match(source, /!reducedMotion && edgeIsActive/);
});

/* ── Atrium: accessibility and interaction contract ────────────────────── */

test("facilities are focusable buttons with Enter/Space activation and a label", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(source, /tabIndex=\{0\}/);
  assert.match(source, /role="button"/);
  assert.match(source, /aria-label=\{`\$\{facility\.label\}/);
  assert.match(source, /aria-pressed=\{isSelected\}/);
  assert.match(source, /event\.key === "Enter" \|\| event\.key === " "/);
  assert.match(source, /event\.preventDefault\(\)/);
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(css, /:focus-visible \.a-hit/);
});

test("pointer focus does not pre-select, so one click reads the panel", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  // A mouse click focuses the group before it clicks it. If focus selected, the
  // click would see a selected facility and navigate away immediately.
  assert.match(source, /if \(event\.currentTarget\.matches\(":focus-visible"\)\) onSelect\(facility\.id\)/);
  assert.match(source, /onClick=\{\(\) => \(isSelected \? onOpen\(facility\.id\) : onSelect\(facility\.id\)\)\}/);
});

test("Escape clears the selection instead of doing nothing", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(source, /event\.key === "Escape"\) onSelect\(null\)/);
});

test("selection opens the panel, a second activation opens the real workspace", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(source, /isSelected \? onOpen\(facility\.id\) : onSelect\(facility\.id\)/);
  assert.match(source, /Open workspace/);
  assert.match(source, /navigate\(node\.target\)/);
  assert.match(source, /const openWorkspace = useCallback/);
});

test("the Atrium stays a visualisation: no order, broker or execution path", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const layout = readFileSync(new URL("../src/atrium/layout.ts", import.meta.url), "utf8");
  for (const forbidden of ["/market/orders", "placeOrder", "buy(", "sell(", "execute("]) {
    assert.ok(!source.includes(forbidden), `Atrium must not contain ${forbidden}`);
    assert.ok(!layout.includes(forbidden), `layout must not contain ${forbidden}`);
  }
  // The only statement about execution is the boundary itself.
  assert.match(layout, /No live broker is connected/);
  assert.match(layout, /paper orders/);
});

test("the site and façade layers are architectural detail, never measurements", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(source, /<Facade facility=\{facility\} \/>/);
  assert.match(source, /<Site facility=\{facility\} \/>/);
  assert.match(source, /className="atrium-facade" pointerEvents="none" aria-hidden="true"/);
  assert.match(source, /className="atrium-site" pointerEvents="none" aria-hidden="true"/);
  assert.match(css, /\.a-facade-mullion/);
  assert.match(css, /\.a-window/);
  assert.match(css, /\.a-site-pad/);
  assert.match(css, /\.a-tree-crown/);
  // Detail is static geometry: it has no state source and no numeric badge.
  const start = source.indexOf("function Facade");
  const end = source.indexOf("/* ── The map");
  const detail = source.slice(start, end);
  assert.ok(!/status\.|tone|metric/i.test(detail), "façade/site geometry must not read live status");
});

test("the hover trace names both ends of every real dependency", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(source, /const hoveredLinks = hovered \? ATRIUM_LINKS\.filter\(\(link\) => link\.from === hovered \|\| link\.to === hovered\) : \[\]/);
  assert.match(source, /<span key=\{`\$\{link\.from\}-\$\{link\.to\}`\} className="atrium2-connect-link" data-kind=\{link\.kind\}>/);
  assert.match(source, /<b>\{labelFor\(link\.from\)\}<\/b>/);
  assert.match(source, /<b>\{labelFor\(link\.to\)\}<\/b>/);
  assert.match(source, /aria-live="polite" aria-atomic="true"/);
  assert.match(css, /\.atrium2-connect-link\[data-kind="control"\]/);
  assert.equal(ATRIUM_LINKS.length, 9);
});

test("the facility index and selected panel share one live status source", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(source, /const statuses = useMemo\(\(\) => atriumBadges\(feeds\), \[feeds\]\)/);
  assert.match(source, /<span className="atrium2-index-status">\{statuses\[node\.id\]\.text\}<\/span>/);
  assert.match(source, /const metrics = selectedNode \? facilityMetrics\(selectedNode, feeds\) : \[\]/);
  assert.match(source, /data-tone=\{selectedNode \? statuses\[selectedNode\.id\]\.tone : "idle"\}/);
  assert.ok(!/sampleData|mock|Math\.random/.test(source), "the index never invents a status");
});

test("directional pipes keep an explicit arrowhead on every dependency", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const layout = readFileSync(new URL("../src/atrium/layout.ts", import.meta.url), "utf8");
  assert.match(source, /markerEnd=\{`url\(#\$\{uid\}-arrow\)`\}/);
  assert.match(source, /<polygon className="a-head"/);
  assert.match(layout, /arrow: \{ x: end\.x, y: end\.y, angle: route\.angle \}/);
  const scene = buildScene("wide");
  assert.equal(scene.edges.length, 9);
  assert.ok(scene.edges.every((edge) => Number.isFinite(edge.arrow.angle)));
});

test("the map is responsive: one breakpoint, two designed layouts", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(source, /useMediaQuery\("\(max-width: 700px\)"\)/);
  assert.match(source, /buildScene\(tall \? "tall" : "wide"\)/);
  assert.match(css, /aspect-ratio: 1240 \/ 800/);
  assert.match(css, /aspect-ratio: 620 \/ 1100/);
  assert.match(css, /@media \(max-width: 1180px\)/);
  assert.match(css, /@media \(max-width: 720px\)/);
  // A short laptop scrolls the page rather than hiding index cards in the panel.
  assert.match(css, /@media \(min-width: 1181px\) and \(max-height: 790px\)[\s\S]*max-height: none/);
});

test("a first load reads as pending, never as a failed link", () => {
  const node = ATRIUM_NODES[0];
  const pending = facilityStatus(node, { awaiting: true });
  assert.equal(pending.text, "Reading…");
  assert.equal(pending.state, "processing");
  assert.equal(pending.tone, "idle");
  // Once the request has actually failed, the wording changes and stays put.
  assert.equal(facilityStatus(node, { awaiting: true, failed: true }).text, "No live link");
  assert.equal(facilityStatus(node, {}).text, "No live link");
});

test("the skeleton belongs to the first load and cannot return during a retry", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  assert.match(source, /const showSkeleton = loading && !settled/);
  assert.match(source, /\{showSkeleton \? \(/);
  assert.match(source, /setHadFailure\(true\)/);
  assert.match(source, /failed: \(hadFailure \|\| Boolean\(overview\.error\)\) && !data/);
  assert.match(source, /awaiting: !settled && !data/);
});

test("the wide city reserves headroom above the top row's labels", () => {
  const scene = buildScene("wide");
  for (const facility of scene.facilities) {
    assert.ok(facility.anchors.label.y >= 80, `${facility.id} label clears the canvas top`);
    assert.ok(facility.anchors.label.y <= scene.canvas.height - 80, `${facility.id} label stays above the floor`);
  }
  assert.ok(scene.canvas.height > 760, "the wide canvas grew to make that room");
});

test("the tall city keeps every phone label inside the SVG, including the 390px edge", () => {
  const scene = buildScene("tall");
  for (const facility of scene.facilities) {
    assert.ok(facility.anchors.label.y >= 80, `${facility.id} label clears the tall top`);
    assert.ok(facility.anchors.label.x >= 140, `${facility.id} label clears the tall left edge`);
    assert.ok(facility.anchors.label.x <= scene.canvas.width - 140, `${facility.id} label clears the tall right edge`);
  }
  // Measured worst case at 390x844: map 326px, 32px-tall chip. The 320px
  // intermediate width is narrower (288px map), so pin both deterministically.
  for (const mapWidth of [326, 288]) {
    const scale = mapWidth / scene.canvas.width;
    const chipW = 132;
    const chipH = 32;
    for (const facility of scene.facilities) {
      const centre = facility.anchors.label.x * scale;
      const labelTop = facility.anchors.label.y * (mapWidth * (1100 / 620) / scene.canvas.height) - chipH - 5;
      assert.ok(centre - chipW / 2 >= 0, `${facility.id} left edge at ${mapWidth}px`);
      assert.ok(centre + chipW / 2 <= mapWidth, `${facility.id} right edge at ${mapWidth}px`);
      assert.ok(labelTop >= 0, `${facility.id} top edge at ${mapWidth}px`);
    }
  }
});

test("zoom enlarges a scrollable scene, so no facility becomes unreachable", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(source, /Math\.min\(1\.6,/);
  assert.match(source, /Math\.max\(0\.75,/);
  // The scene grows inside the map, and the map scrolls, instead of a transform
  // that would crop buildings with no way to reach them.
  assert.match(css, /width: calc\(100% \* var\(--zoom, 1\)\)/);
  assert.match(css, /height: calc\(100% \* var\(--zoom, 1\)\)/);
  assert.match(css, /overflow: auto;/);
  assert.match(source, /map\.scrollLeft = \(map\.scrollWidth - map\.clientWidth\) \/ 2/);
  assert.ok(!source.includes("scale(${zoom})"), "no crop-only zoom transform");
});

test("loading, failed and stale states have their own treatments", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/atrium/atrium.css", import.meta.url), "utf8");
  assert.match(source, /atrium2-skeleton/);
  assert.match(source, /atrium2-banner/);
  assert.match(source, /feeds\.failed \|\| stale/);
  assert.match(css, /@keyframes atrium-shimmer/);
});

test("the map never renders a measurement it did not read", () => {
  const source = readFileSync(new URL("../src/atrium/Atrium.tsx", import.meta.url), "utf8");
  // Every metric row in the panel comes from facilityMetrics(feeds).
  assert.match(source, /const metrics = selectedNode \? facilityMetrics\(selectedNode, feeds\) : \[\]/);
  assert.match(source, /data-missing=\{row\.missing/);
  assert.ok(!/Math\.random|mock|fixture|sampleData/.test(source), "no mock values in the UI");
});

test("the compatibility badge wrapper still reports text, tone and liveness", () => {
  const badge = atriumBadge(ATRIUM_NODES.find((node) => node.id === "audit")!, liveFeeds);
  assert.deepEqual(Object.keys(badge).sort(), ["live", "text", "tone"]);
  assert.equal(badge.live, true);
  assert.equal(ATRIUM_CANVAS.width, buildScene("wide").canvas.width);
});
