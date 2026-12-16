/**
 * Extra 1 remediation — companion functionality tests.
 *
 * These exercise the production modules (model, activity, conversation, voice)
 * exactly as they ship, plus source-level invariants for the store and the React
 * surface where a DOM is not required. Nothing is mocked at the module level:
 * the voice adapter receives a fake browser scope, which is the same shape the
 * real `window` has.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  COMPANION_STATES,
  COMPANION_STATE_ORDER,
  canTransition,
  reduceCompanion,
  successIsEarned,
} from "../src/companion/model.ts";
import {
  NOVA_PROMPTS,
  answerNova,
  buildCompanionContext,
  type CompanionActivity,
} from "../src/companion/conversation.ts";
import {
  OPERATION_STATUS_LABELS,
  dedupeTimeline,
  groupTimeline,
  interruptTimeline,
  mergeDiscoveryCycles,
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

const overview = {
  generated_at: new Date().toISOString(),
  status: {
    lifecycle: "running",
    health: { state: "ok", reasons: [] as string[] },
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
    autonomy: { mode: "autonomous", runtime_state: "running", lease: { valid: true } },
    forecasting: { models: { active: 1 }, metrics: { forecasts: 8, pending: 8 } },
    activity: { events: 26 },
  },
  audit: { records: 981 },
};

function activity(overrides: Partial<CompanionActivity> = {}): CompanionActivity {
  return {
    state: "idle",
    label: "Idle",
    detail: "",
    inFlight: 0,
    liveChannel: "open",
    cancellable: false,
    latest: null,
    recent: [],
    approvalPending: null,
    voice: {
      input: "available",
      output: "available",
      detail: "Browser speech recognition and synthesis are available.",
      listening: false,
      speaking: false,
      repliesEnabled: false,
    },
    ...overrides,
  };
}

function context(overrides: Partial<CompanionActivity> = {}) {
  return buildCompanionContext({ page: "dashboard", path: "dashboard" }, overview, {
    activity: activity(overrides),
  });
}

function step(
  operationId: string,
  at: number,
  status: TimelineStep["status"],
  overrides: Partial<TimelineStep> = {},
): TimelineStep {
  return {
    id: `${operationId}-${at}-${status}`,
    operationId,
    operationLabel: operationId,
    at,
    label: "Step",
    detail: "detail",
    status,
    tone: "info",
    kind: "request",
    ...overrides,
  };
}

/* ── Nine states and the SPEAKING contract ─────────────────────────────── */

test("SPEAKING is a real ninth state with its own expression and motion", () => {
  assert.ok(COMPANION_STATE_ORDER.includes("speaking"));
  assert.ok(COMPANION_STATE_ORDER.indexOf("speaking") > COMPANION_STATE_ORDER.indexOf("executing"));
  assert.ok(COMPANION_STATE_ORDER.indexOf("speaking") < COMPANION_STATE_ORDER.indexOf("success"));
  const speaking = COMPANION_STATES.speaking;
  assert.equal(speaking.label, "Speaking");
  assert.equal(speaking.motion, "voice");
  assert.equal(speaking.expression.mouth, "talk");
  assert.ok(speaking.description.length > 20);
  const otherMouths = COMPANION_STATE_ORDER.filter((state) => state !== "speaking").map(
    (state) => COMPANION_STATES[state].expression.mouth,
  );
  assert.ok(otherMouths.every((mouth) => mouth !== undefined));
});

test("speaking is never a shortcut to success", () => {
  assert.equal(canTransition("speaking", "success"), false);
  assert.equal(successIsEarned("speaking", { type: "voice.end", state: "success", verified: true }), false);
  const refused = reduceCompanion({ state: "speaking" }, { type: "voice.end", state: "success", verified: true });
  assert.equal(refused.accepted, false);
  assert.equal(refused.state, "speaking");
});

test("the browser starting an utterance is a genuine entry into SPEAKING", () => {
  const entered = reduceCompanion({ state: "idle" }, { type: "voice.speak", state: "speaking", detail: "Reading the answer" });
  assert.equal(entered.accepted, true);
  assert.equal(entered.state, "speaking");
  const back = reduceCompanion({ state: "speaking" }, { type: "voice.end", state: "idle" });
  assert.equal(back.accepted, true);
  assert.equal(back.state, "idle");
});

test("speaking can follow an answer but cannot fabricate work", () => {
  for (const from of ["thinking", "analyzing", "executing", "success", "uncertainty", "error"] as const) {
    assert.equal(canTransition(from, "speaking"), true, `${from} → speaking`);
  }
  assert.equal(canTransition("speaking", "executing"), true, "a spoken acknowledgement may precede real work");
});

/* ── Activity timeline: grouping, statuses, restarts ───────────────────── */

test("two concurrent operations never share a row or a status", () => {
  const now = 1_000;
  const steps: TimelineStep[] = [
    step("req-a", now + 2, "running", { label: "Reading risk alerts", detail: "GET risk alerts" }),
    step("discovery-b", now + 1, "running", { label: "Analyzing", detail: "Running the NM-05 discovery cycle" }),
    step("req-a", now, "running", { label: "Thinking", detail: "Reading risk alerts" }),
  ];
  const groups = groupTimeline(steps);
  assert.equal(groups.length, 2);
  assert.equal(groups[0].id, "req-a");
  assert.equal(groups[1].id, "discovery-b");
  assert.equal(groups[0].status, "running");
  assert.equal(groups[0].steps.length, 2);
});

test("a completed or failed operation keeps its truthful final status", () => {
  const now = 2_000;
  const groups = groupTimeline([
    step("discovery", now + 5, "completed", { recordId: "cyc_1" }),
    step("discovery", now, "running"),
    step("other", now + 1, "failed"),
  ]);
  assert.equal(groups[0].id, "discovery");
  assert.equal(groups[0].status, "completed");
  assert.equal(groups[0].recordId, "cyc_1");
  assert.equal(groups[0].endedAt, now + 5);
  assert.equal(groups[1].status, "failed");
});

test("a replayed frame is deduplicated, a genuinely later one is kept", () => {
  const now = 5_000;
  const first = step("req", now, "completed", { detail: "200 · 4 ms" });
  const replay = { ...first, id: "copy" };
  assert.equal(dedupeTimeline([replay, first]).length, 1);
  const later = step("req", now + 5_000, "completed", { detail: "200 · 4 ms" });
  assert.equal(dedupeTimeline([later, first]).length, 2);
});

test("a step persisted as running becomes cancelled after a reload", () => {
  const restored = interruptTimeline([
    step("a", 1, "running"),
    step("b", 2, "waiting", { detail: "Approval required" }),
    step("c", 3, "completed"),
  ]);
  assert.equal(restored[0].status, "cancelled");
  assert.equal(restored[1].status, "cancelled");
  assert.match(restored[1].detail, /not confirmed before reload/);
  assert.equal(restored[2].status, "completed");
});

test("backend discovery cycles are merged once, by their real cycle id", () => {
  const existing = [step("discovery-cyc_1", 10, "completed", { recordId: "cyc_1" })];
  const cycles = [
    { cycle_id: "cyc_1", status: "completed", candidates: 4, started_at: "2026-11-30T09:00:00Z" },
    { cycle_id: "cyc_2", status: "failed", started_at: "2026-11-30T09:05:00Z" },
    { cycle_id: "cyc_3", status: "completed", candidates: 1, finished_at: "2026-11-30T09:10:00Z" },
  ];
  const merged = mergeDiscoveryCycles(existing, cycles);
  assert.equal(merged.length, 3);
  assert.equal(merged.filter((row) => row.recordId === "cyc_1").length, 1, "no duplicate cycle");
  const again = mergeDiscoveryCycles(merged, cycles);
  assert.equal(again.length, 3, "reconciliation is idempotent");
  assert.ok(merged.some((row) => row.recordId === "cyc_2" && row.status === "failed"));
});

test("the summary counts every operation status and the labels are complete", () => {
  const groups = groupTimeline([
    step("a", 5, "running"),
    step("b", 4, "waiting"),
    step("c", 3, "completed"),
    step("d", 2, "failed"),
    step("e", 1, "cancelled"),
  ]);
  const summary = summarizeTimeline(groups);
  assert.equal(summary.total, 5);
  assert.equal(summary.running, 1);
  assert.equal(summary.waiting, 1);
  assert.equal(summary.completed, 1);
  assert.equal(summary.failed, 1);
  assert.equal(summary.cancelled, 1);
  for (const status of ["running", "waiting", "completed", "failed", "cancelled"] as const) {
    assert.ok(OPERATION_STATUS_LABELS[status].length > 3);
  }
});

/* ── Grounded conversation: operation and voice awareness ──────────────── */

test("a running operation is reported from the live timeline, with its real detail", () => {
  const reply = answerNova(
    "What are you doing?",
    context({
      state: "analyzing",
      label: "Analyzing",
      detail: "Running the NM-05 discovery cycle",
      inFlight: 2,
      cancellable: true,
      latest: { label: "NM-05 discovery cycle", detail: "Running", status: "running", at: Date.now() },
    }),
  );
  assert.match(reply.text, /analyzing/i);
  assert.match(reply.text, /NM-05 discovery cycle/);
  assert.match(reply.text, /2 requests in flight/);
  assert.match(reply.text, /cancel/i);
  assert.equal(reply.tone, "info");
});

test("an idle companion quotes the latest real operation instead of inventing work", () => {
  const at = Date.now() - 60_000;
  const reply = answerNova(
    "Check the current task status.",
    context({
      latest: { label: "POST discovery cycle", detail: "200 · 120 ms", status: "completed", at },
    }),
  );
  assert.match(reply.text, /No request is in flight now/);
  assert.match(reply.text, /POST discovery cycle/);
  assert.match(reply.text, /completed/);
  assert.equal(reply.tone, "ok");
});

test("a pending approval is stated as waiting, never as a completed action", () => {
  const reply = answerNova(
    "Check the current task status.",
    context({ approvalPending: { detail: "operator token required", at: Date.now() } }),
  );
  assert.equal(reply.tone, "warn");
  assert.match(reply.text, /waiting on operator authorization/i);
  assert.match(reply.text, /operator token required/);
  assert.match(reply.text, /Nothing was executed/);
});

test("the latest operation is explained from its recorded status and time", () => {
  const at = Date.now() - 30_000;
  const reply = answerNova(
    "Explain the latest operation.",
    context({
      latest: { label: "NM-05 discovery cycle", detail: "Discovery failed · backend timeout", status: "failed", at },
      recent: [{ label: "GET overview", detail: "200", status: "completed", at: at - 10_000 }],
    }),
  );
  assert.match(reply.text, /latest operation is “NM-05 discovery cycle”/);
  assert.match(reply.text, /failed/);
  assert.match(reply.text, /backend timeout/);
  assert.equal(reply.tone, "bad");
  assert.equal(reply.action?.route, "activity");
});

test("“Run discovery” requests the real discovery action, not a canned claim", () => {
  const reply = answerNova("Run discovery.", context());
  assert.equal(reply.run?.kind, "discovery");
  assert.match(reply.text, /real NM-05 discovery cycle/);
  assert.match(reply.text, /cannot place an order/i);
  assert.equal(reply.facts.length, 0);
  assert.equal(reply.action, undefined);
  // It must not be mistaken for navigation or a data answer.
  assert.equal(answerNova("Open discovery", context()).run, undefined);
});

test("voice capability is reported honestly, including when it is absent", () => {
  const unavailable = answerNova(
    "Can you speak?",
    context({
      voice: {
        input: "unsupported",
        output: "unsupported",
        detail: "This browser does not expose the Web Speech APIs. Text interaction remains fully functional.",
        listening: false,
        speaking: false,
        repliesEnabled: false,
      },
    }),
  );
  assert.match(unavailable.text, /does not expose the Web Speech APIs/);
  assert.match(unavailable.text, /typing works/i);
  assert.equal(unavailable.tone, "warn");

  const available = answerNova("Can you speak?", context());
  assert.match(available.text, /speech input is available/i);
  assert.equal(available.tone, "info");
});

test("the prompt rail exposes the new real capabilities", () => {
  assert.ok(NOVA_PROMPTS.some((prompt) => prompt.label === "What are you doing?"));
  assert.ok(NOVA_PROMPTS.some((prompt) => prompt.label === "Latest operation"));
  assert.ok(NOVA_PROMPTS.some((prompt) => prompt.label === "Run discovery"));
});

/* ── Web Speech adapter ───────────────────────────────────────────────── */

test("voice capability distinguishes input, output and absence", () => {
  assert.deepEqual(detectVoiceCapability(null).input, "unsupported");
  assert.equal(detectVoiceCapability(null).output, "unsupported");
  const both = detectVoiceCapability({
    SpeechRecognition: function Recognition() {},
    speechSynthesis: {},
    SpeechSynthesisUtterance: function Utterance() {},
  });
  assert.equal(both.input, "available");
  assert.equal(both.output, "available");
  const inputOnly = detectVoiceCapability({ webkitSpeechRecognition: function Recognition() {} });
  assert.equal(inputOnly.input, "available");
  assert.equal(inputOnly.output, "unsupported");
  assert.match(inputOnly.detail, /no speech output/i);
});

test("voice errors are explained in plain language", () => {
  assert.match(describeVoiceError("not-allowed"), /Microphone access was denied/);
  assert.match(describeVoiceError("audio-capture"), /No microphone/);
  assert.match(describeVoiceError("network"), /could not be reached/);
  assert.match(describeVoiceError("weird"), /weird/);
});

test("speech input reports unsupported instead of pretending to listen", () => {
  let reported = "";
  const handle = startVoiceInput({
    scope: {},
    onError: (code, detail) => {
      reported = `${code}: ${detail}`;
    },
  });
  assert.equal(handle, null);
  assert.match(reported, /unsupported/);
});

test("a real recognition session reports interim and final transcripts", () => {
  const transcripts: string[] = [];
  const interims: string[] = [];
  let started = 0;
  let ended = 0;

  class FakeRecognition {
    static last: any;
    lang = "";
    interimResults = false;
    continuous = false;
    maxAlternatives = 1;
    onstart: (() => void) | null = null;
    onresult: ((event: any) => void) | null = null;
    onerror: ((event: any) => void) | null = null;
    onend: (() => void) | null = null;
    started = false;
    stopped = false;
    constructor() {
      FakeRecognition.last = this;
    }
    start() {
      this.started = true;
      this.onstart?.();
    }
    stop() {
      this.stopped = true;
      this.onend?.();
    }
  }

  const handle = startVoiceInput({
    scope: { SpeechRecognition: FakeRecognition },
    onStart: () => {
      started += 1;
    },
    onInterim: (text) => interims.push(text),
    onTranscript: (text) => transcripts.push(text),
    onEnd: () => {
      ended += 1;
    },
  });
  assert.ok(handle);
  const recognition = FakeRecognition.last;
  assert.equal(recognition.started, true);
  assert.equal(started, 1);
  recognition.onresult({
    resultIndex: 0,
    results: [
      { 0: { transcript: "run " }, isFinal: false },
      { 0: { transcript: "discovery" }, isFinal: true },
    ],
  });
  assert.deepEqual(interims, ["run"]);
  assert.deepEqual(transcripts, ["discovery"]);
  handle?.stop();
  assert.equal(recognition.stopped, true);
  assert.equal(ended, 1);
});

test("speech output only reports success when the synthesiser really accepts it", () => {
  let error = "";
  assert.equal(speakText("hello", { scope: {}, onError: (detail) => (error = detail) }), false);
  assert.match(error, /Web Speech/);

  const calls: string[] = [];
  class FakeUtterance {
    text: string;
    lang = "";
    rate = 1;
    pitch = 1;
    onstart: (() => void) | null = null;
    onend: (() => void) | null = null;
    onerror: ((event: any) => void) | null = null;
    constructor(text: string) {
      this.text = text;
    }
  }
  let started = 0;
  let ended = 0;
  const scope = {
    SpeechSynthesisUtterance: FakeUtterance,
    speechSynthesis: {
      cancel: () => calls.push("cancel"),
      speak: (utterance: any) => {
        calls.push("speak");
        utterance.onstart?.();
        utterance.onend?.();
      },
    },
  };
  assert.equal(
    speakText("hello", {
      scope,
      onStart: () => {
        started += 1;
      },
      onEnd: () => {
        ended += 1;
      },
    }),
    true,
  );
  assert.deepEqual(calls, ["cancel", "speak"]);
  assert.equal(started, 1);
  assert.equal(ended, 1);
});

test("cancelling speech reports the interruption truthfully", () => {
  class FakeUtterance {
    lang = "";
    rate = 1;
    pitch = 1;
    onstart: (() => void) | null = null;
    onend: (() => void) | null = null;
    onerror: ((event: any) => void) | null = null;
    text: string;
    constructor(text: string) {
      this.text = text;
    }
  }
  let utterance: any = null;
  const scope = {
    SpeechSynthesisUtterance: FakeUtterance,
    speechSynthesis: {
      cancel: () => {},
      speak: (value: any) => {
        utterance = value;
      },
    },
  };
  let endedWith: boolean | null = null;
  const controller = makeCancelableSpeech(speakText, "hello", {
    scope,
    onEnd: (cancelled) => {
      endedWith = cancelled;
    },
  });
  assert.equal(controller.started, true);
  assert.equal(endedWith, null);
  controller.cancel();
  utterance.onend?.();
  assert.equal(endedWith, true);
});

/* ── Production store invariants (no DOM needed) ───────────────────────── */

test("conversation and timeline survive a reload through real storage keys", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /novamarket\.novaConversation/);
  assert.match(source, /novamarket\.novaTimeline/);
  assert.match(source, /novamarket\.novaVoiceReplies/);
  assert.match(source, /interruptTimeline\(rows\)/, "a running step is restored as cancelled");
  assert.match(source, /function saveConversation/);
});

test("only one discovery operation can run at a time and it can be cancelled", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /if \(discoveryController\) return/);
  assert.match(source, /new AbortController\(\)/);
  assert.match(source, /controller\.abort\(\)/);
  assert.match(source, /error\?\.name === "AbortError"/);
  assert.match(source, /export function cancelCompanionWork/);
  assert.match(source, /operationStatus: "cancelled"/);
});

test("an authorization refusal is recorded as waiting, with real approval detail", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /if \(status === 403\)/);
  assert.match(source, /pendingApproval = \{/);
  assert.match(source, /operationStatus: "waiting"/);
  assert.match(source, /Nothing was executed/);
});

test("voice states are driven by browser events, never a timer", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  assert.match(source, /export function noteSpeechStart/);
  assert.match(source, /export function noteSpeechEnd/);
  assert.match(source, /export function noteVoiceListening/);
  assert.match(source, /type: "voice\.speak"/);
  assert.doesNotMatch(source, /setInterval\([^)]*speaking/);
  assert.doesNotMatch(source, /setTimeout\([^)]*noteSpeechStart/);
});

test("sources are reference-counted and every listener is released", () => {
  const source = readFileSync(new URL("../src/companion/store.ts", import.meta.url), "utf8");
  const ui = readFileSync(new URL("../src/companion/Companion.tsx", import.meta.url), "utf8");
  assert.match(source, /refCount \+= 1/);
  assert.match(source, /if \(refCount === 1\)/);
  assert.match(source, /teardown\.forEach/);
  assert.match(source, /stream\?\.close\(\)/);
  assert.match(ui, /recognitionRef\.current\?\.stop\(\)/);
  assert.match(ui, /stopSpeaking\(\)/);
});

test("the workspace exposes voice, cancellation, a grouped timeline and clear confirmation", () => {
  const ui = readFileSync(new URL("../src/companion/Companion.tsx", import.meta.url), "utf8");
  const css = readFileSync(new URL("../src/extras.css", import.meta.url), "utf8");
  assert.match(ui, /onClick=\{toggleListening\}/);
  assert.match(ui, /aria-pressed=\{snapshot\.voice\.listening\}/);
  assert.match(ui, /onClick=\{toggleVoiceReplies\}/);
  assert.match(ui, /Cancel this request/);
  assert.match(ui, /Clear this conversation\?/);
  assert.match(ui, /snapshot\.operations\.map|snapshot\.operations\.slice/);
  assert.match(ui, /OPERATION_STATUS_LABELS\[group\.status\]/);
  assert.match(ui, /event\.key === "Enter" && !event\.shiftKey/);
  assert.match(ui, /nova-approval/);
  assert.match(css, /\.nova-character\[data-state="speaking"\]/);
  assert.match(css, /@keyframes nova-talk/);
  assert.match(css, /\.nova-status-chip\.status-waiting/);
  assert.match(css, /\.nova-composer-tools button/);
});
