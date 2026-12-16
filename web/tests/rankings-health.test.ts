/**
 * Rankings health UI regression tests.
 *
 * These run with Node's built-in runner (`node --test tests/`) and exercise the
 * same pure module the React page imports.  A small source assertion keeps the
 * component wired to that module rather than re-implementing the copy inline.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  coverageText,
  feedDescription,
  feedTitle,
  feedTone,
  knownUnsupportedText,
  lastCycleText,
  latestOperationText,
  slotShortfallText,
} from "../src/pages/rankingsHealth.ts";

test("disabled is never presented as an unavailable infrastructure failure", () => {
  const feed = {
    state: "disabled",
    lifecycle: "disabled",
    universe_size: 150,
    universe_source: "configured",
    last_success_at: "2026-12-03T10:00:00Z",
  };
  assert.equal(feedTitle(feed), "Daily-bar feed disabled");
  assert.equal(feedTone(feed.state), "warn");
  assert.match(feedDescription(feed), /deliberately disabled/);
  assert.match(feedDescription(feed), /not an infrastructure failure/);
  assert.doesNotMatch(feedDescription(feed), /not open/);
  assert.match(coverageText(feed), /Universe 150 \(configured\)/);
  assert.doesNotMatch(lastCycleText(feed), /No completed ingestion cycle yet\./);
});

test("a starting feed with no cycle says so and never reuses provider timestamps", () => {
  const feed = {
    state: "starting",
    universe_size: 150,
    universe_source: "configured",
    last_attempt_at: "",
    last_success_at: "",
    provider_probe_at: "2026-12-04T02:00:00Z",
    provider_last_success_at: "2026-12-04T01:59:00Z",
  };
  assert.match(feedDescription(feed), /No completed ingestion cycle yet\./);
  assert.match(lastCycleText(feed), /No completed ingestion cycle yet\./);
  assert.match(lastCycleText(feed), /No cycle attempt recorded/);
  assert.doesNotMatch(lastCycleText(feed), /2026-12-04T01:59:00Z/);
});

test("starting after a restart preserves the previous completed cycle as history", () => {
  const feed = {
    state: "starting",
    universe_size: 150,
    last_success_at: "2026-12-03T10:00:00Z",
    last_attempt_at: "2026-12-03T10:00:00Z",
    attempt_in_progress: true,
  };
  assert.match(feedDescription(feed), /last completed cycle is preserved/);
  const rendered = lastCycleText(feed, (value) => value);
  assert.match(rendered, /Cycle in progress since 2026-12-03T10:00:00Z/);
  assert.match(rendered, /last completed cycle 2026-12-03T10:00:00Z/);
});

test("a configured-off worker is stopped, while lifecycle disable is disabled", () => {
  const configuredOff = {
    state: "stopped",
    lifecycle: "running",
    enabled: false,
    running: false,
  };
  assert.equal(feedTitle(configuredOff), "Daily-bar feed stopped");
  assert.match(feedDescription(configuredOff), /configured off/);

  const lifecycleOff = {
    state: "disabled",
    lifecycle: "disabled",
    enabled: true,
    running: false,
  };
  assert.equal(feedTitle(lifecycleOff), "Daily-bar feed disabled");
  assert.match(feedDescription(lifecycleOff), /deliberately disabled/);
});

test("coverage shows requested, succeeded, skipped, unavailable and provider failures", () => {
  const feed = {
    state: "degraded",
    universe_size: 150,
    universe_source: "configured",
    instruments_requested: 150,
    instruments_succeeded: 95,
    instruments_skipped: 54,
    instruments_unavailable: 1,
    instruments_failed: 0,
    instruments_accounted: 150,
    bars_inserted: 0,
    bars_duplicate: 31278,
    bars_rejected: 0,
    provider_failures: 0,
    coverage: { reconciles: true, requested: 150, accounted: 150 },
  };
  const rendered = coverageText(feed);
  assert.match(rendered, /requested 150/);
  assert.match(rendered, /succeeded 95/);
  assert.match(rendered, /skipped 54/);
  assert.match(rendered, /unavailable 1/);
  assert.match(rendered, /failed 0/);
  assert.match(rendered, /duplicates 31278/);
  assert.match(rendered, /provider failures 0/);
  assert.doesNotMatch(rendered, /does not reconcile/);
  assert.equal(95 + 54 + 1, 150);
});

test("known unsupported symbols stay visible and are not provider failures", () => {
  const rendered = knownUnsupportedText({
    known_unsupported: [
      {
        instrument_id: "XNSE:ACCEPT",
        reason: "no provider supported it",
      },
    ],
    provider_failures: 0,
  });
  assert.match(rendered, /XNSE:ACCEPT/);
  assert.match(rendered, /no provider supported it/);
  assert.match(rendered, /not counted as provider failures/);
});

test("slot shortfalls are explained for partially populated lists", () => {
  const nseBottom = slotShortfallText({
    requested: 20,
    selected: 18,
    slots_unavailable: 2,
    reason: "2 of 20 slots had no eligible instrument at or beyond the 20-point bottom threshold",
  });
  assert.match(nseBottom, /Showing 18 of 20 ranked entries/);
  assert.match(nseBottom, /2 of 20/);

  const bseTop = slotShortfallText({
    requested: 20,
    selected: 16,
    slots_unavailable: 4,
    reason: "4 of 20 slots had no eligible instrument at or beyond the 20-point top threshold",
  });
  assert.match(bseTop, /Showing 16 of 20 ranked entries/);
  assert.match(bseTop, /4 of 20/);

  const bseBottom = slotShortfallText({
    requested: 20,
    selected: 2,
    slots_unavailable: 18,
    reason: "18 of 20 slots had no eligible instrument at or beyond the 20-point bottom threshold",
  });
  assert.match(bseBottom, /Showing 2 of 20 ranked entries/);
  assert.match(bseBottom, /18 of 20/);

  assert.equal(slotShortfallText({ requested: 20, selected: 20, slots_unavailable: 0 }), "");
  assert.equal(slotShortfallText(null), "");
});

test("a later fixture skip never replaces the full-universe banner", () => {
  const full = {
    operation_id: "full-1",
    operation_type: "full_universe",
    operation_status: "completed",
    full_universe: true,
    universe_size: 151,
    universe_source: "configured",
    instruments_requested: 151,
    instruments_succeeded: 149,
    instruments_skipped: 2,
    instruments_accounted: 151,
    bars_inserted: 719,
    bars_duplicate: 30808,
    bars_rejected: 0,
    provider_failures: 0,
    finished_at: "2026-12-09T15:01:32Z",
    coverage: { reconciles: true },
  };
  const skipped = {
    operation_id: "fixture-2",
    operation_type: "fixture_only",
    operation_status: "skipped",
    instruments_requested: 1,
    instruments_skipped: 1,
    provider_failures: 0,
    finished_at: "2026-12-09T15:06:49Z",
  };
  const feed = {
    state: "healthy",
    universe_size: 151,
    universe_source: "configured",
    last_success_at: "2026-12-09T15:06:49Z",
    last_full_cycle: full,
    last_full_success: full,
    last_operation: skipped,
    instruments_requested: 1,
    instruments_skipped: 1,
  };
  const coverage = coverageText(feed);
  assert.match(coverage, /Universe 151 \(configured\)/);
  assert.match(coverage, /requested 151/);
  assert.match(coverage, /succeeded 149/);
  assert.match(coverage, /skipped 2/);
  assert.match(coverage, /bars inserted 719/);
  assert.doesNotMatch(coverage, /requested 1 ·/);
  const cycle = lastCycleText(feed, (value) => value);
  assert.match(cycle, /last full-universe cycle 2026-12-09T15:01:32Z/);
  assert.doesNotMatch(cycle, /15:06:49Z/);
  const latest = latestOperationText(feed, (value) => value);
  assert.match(latest, /Latest operation: fixture_only \(skipped\)/);
  assert.match(latest, /requested 1/);
});

test("a session-UI refresh is shown separately and cannot replace full coverage", () => {
  const full = {
    operation_id: "full-1",
    operation_type: "full_universe",
    operation_status: "completed",
    universe_size: 151,
    instruments_requested: 151,
    instruments_succeeded: 149,
    instruments_skipped: 2,
    instruments_accounted: 151,
    finished_at: "2026-12-09T15:01:32Z",
  };
  const session = {
    operation_id: "session-2",
    operation_type: "session_ui",
    operation_status: "completed",
    instruments_requested: 1,
    instruments_succeeded: 1,
    finished_at: "2026-12-09T15:10:00Z",
  };
  const feed = {
    universe_size: 151,
    last_full_cycle: full,
    last_full_success: full,
    last_operation: session,
    instruments_requested: 1,
    instruments_succeeded: 1,
  };
  assert.match(coverageText(feed), /requested 151/);
  assert.match(lastCycleText(feed, (value) => value), /last full-universe cycle/);
  assert.match(latestOperationText(feed, (value) => value), /session_ui/);
  assert.match(latestOperationText(feed, (value) => value), /requested 1/);
});

test("multiple full cycles show the latest, while a failed full attempt keeps the last success", () => {
  const first = {
    operation_id: "full-1",
    operation_type: "full_universe",
    operation_status: "completed",
    universe_size: 151,
    instruments_requested: 151,
    instruments_succeeded: 149,
    instruments_skipped: 2,
    instruments_accounted: 151,
    finished_at: "2026-12-09T15:01:32Z",
  };
  const second = {
    ...first,
    operation_id: "full-2",
    finished_at: "2026-12-09T16:01:32Z",
    instruments_succeeded: 150,
    instruments_skipped: 1,
  };
  const latestFeed = {
    last_full_cycle: second,
    last_full_success: second,
    last_operation: second,
  };
  assert.match(lastCycleText(latestFeed, (value) => value), /16:01:32Z/);
  assert.equal(latestOperationText(latestFeed), "");

  const failed = {
    ...first,
    operation_id: "full-3",
    operation_status: "failed",
    cycle_ok: false,
    finished_at: "2026-12-09T17:01:32Z",
    instruments_succeeded: 0,
    instruments_unavailable: 151,
    provider_failures: 1,
  };
  const failedFeed = {
    last_full_cycle: failed,
    last_full_success: first,
    last_operation: failed,
    instruments_requested: 151,
    instruments_unavailable: 151,
  };
  assert.match(coverageText(failedFeed), /succeeded 149/);
  assert.match(lastCycleText(failedFeed, (value) => value), /15:01:32Z/);
  assert.match(latestOperationText(failedFeed, (value) => value), /full_universe \(failed\)/);
});

test("the Rankings page uses the shared formatter on non-empty lists", () => {
  const source = readFileSync(new URL("../src/pages/Rankings.tsx", import.meta.url), "utf8");
  assert.match(source, /slotShortfallText\(slot\.top\)/);
  assert.match(source, /slotShortfallText\(slot\.bottom\)/);
  assert.match(source, /knownUnsupportedText\(feed\)/);
  assert.match(source, /coverageText\(feed\)/);
  assert.match(source, /lastCycleText\(feed, timeAgo\)/);
  assert.match(source, /latestOperationText\(feed, timeAgo\)/);
  assert.match(source, /feedState !== "healthy" \|\| unsupported/);
});
