/**
 * Pure presentation rules for the Rankings daily-bar health banner and the
 * short-list slot notes.
 *
 * Keeping these rules out of the React component lets Node pin the exact
 * wording (disabled is never called unavailable, coverage counts are shown,
 * and a partially populated list still explains its missing slots) without a
 * browser or a second renderer.
 */

export type FeedHealth = Record<string, any>;
export type SlotReport = Record<string, any>;

const count = (value: unknown, fallback = 0): number => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? Math.max(0, Math.trunc(parsed)) : fallback;
};

const text = (value: unknown, fallback = ""): string => {
  const rendered = String(value ?? "").trim();
  return rendered || fallback;
};

export function feedTone(state: unknown): "good" | "warn" | "bad" {
  const value = text(state);
  if (value === "healthy") return "good";
  if (value === "disabled" || value === "starting" || value === "stopped") return "warn";
  return "bad";
}

export function feedTitle(feed: FeedHealth): string {
  const state = text(feed?.state, "unknown");
  const label =
    state === "disabled"
      ? "disabled"
      : state === "unavailable"
        ? "unavailable"
        : state === "starting"
          ? "starting"
          : state === "stopped"
            ? "stopped"
            : state === "failing"
              ? "failed"
              : state;
  return `Daily-bar feed ${label}`;
}

export function feedDescription(feed: FeedHealth): string {
  const state = text(feed?.state);
  if (state === "disabled") {
    return "Universe ingestion is deliberately disabled. The configured universe, stored bars and last completed cycle are preserved; this is not an infrastructure failure.";
  }
  if (state === "unavailable") {
    return "Market-data infrastructure is not open. Enable or configure a provider and initialise NovaMarket before expecting new bars.";
  }
  if (state === "starting") {
    return text(feed?.last_success_at)
      ? "The ingestion worker is starting. The last completed cycle is preserved below; no cycle has completed since this process started."
      : "The ingestion worker is starting. No completed ingestion cycle yet.";
  }
  if (state === "stopped") {
    return feed?.enabled === false
      ? "Ingestion is configured off. The worker is stopped; stored bars remain history, not a live feed."
      : "Ingestion is enabled but the worker is not running. Stored bars remain history, not a live feed.";
  }
  if (state === "failing") {
    return "The last ingestion cycle failed. Review the provider and coverage details below.";
  }
  if (state === "degraded") {
    return "The last cycle completed with partial coverage. Known unsupported instruments are listed separately and are not provider failures.";
  }
  if (state === "healthy") {
    return "Every supported instrument in the configured universe was covered.";
  }
  return "No ingestion cycle has completed yet.";
}

/** The last completed full-universe cycle, never a later partial operation. */
export function fullCycle(feed: FeedHealth): FeedHealth | null {
  for (const candidate of [feed?.last_full_success, feed?.last_full_cycle]) {
    if (candidate && typeof candidate === "object" && Object.keys(candidate).length) {
      return candidate;
    }
  }
  return null;
}

export function coverageText(feed: FeedHealth): string {
  const source = fullCycle(feed) || feed;
  const universe = count(source?.universe_size);
  const sourceName = text(source?.universe_source, "unknown");
  const requested = count(source?.instruments_requested);
  const prefix = `Universe ${universe} (${sourceName})`;
  if (!requested) return `${prefix} · no cycle coverage recorded yet.`;
  const coverage = source?.coverage || {};
  const parts = [
    `requested ${requested}`,
    `succeeded ${count(source?.instruments_succeeded)}`,
    `skipped ${count(source?.instruments_skipped)}`,
    `unavailable ${count(source?.instruments_unavailable)}`,
    `failed ${count(source?.instruments_failed)}`,
    `bars inserted ${count(source?.bars_inserted)}`,
    `duplicates ${count(source?.bars_duplicate)}`,
    `rejected ${count(source?.bars_rejected)}`,
    `provider failures ${count(source?.provider_failures)}`,
  ];
  const accounted = count(source?.instruments_accounted);
  if (accounted && accounted !== requested) {
    parts.push(`accounted ${accounted} (does not reconcile)`);
  } else if (coverage.reconciles === false) {
    parts.push("counts do not reconcile");
  }
  return `${prefix} · ${parts.join(" · ")}.`;
}

export function knownUnsupportedText(feed: FeedHealth): string {
  const rows = Array.isArray(feed?.known_unsupported) ? feed.known_unsupported : [];
  if (!rows.length) return "";
  const rendered = rows
    .map((row: Record<string, any>) => {
      const instrument = text(row?.instrument_id, "unknown instrument");
      const reason = text(row?.reason);
      return reason ? `${instrument} (${reason})` : instrument;
    })
    .join(", ");
  const label = rows.length === 1 ? "instrument" : "instruments";
  return `${rows.length} known unsupported ${label}: ${rendered}. They remain in the configured universe and are excluded from ingestion coverage; they are not counted as provider failures.`;
}

export function lastCycleText(
  feed: FeedHealth,
  when: (value: string) => string = (value) => value,
): string {
  const full = fullCycle(feed);
  const source = full || feed;
  const finished = text(
    source?.finished_at || feed?.last_full_success_at || feed?.last_full_cycle_at || feed?.last_success_at,
  );
  const label = full ? "last full-universe cycle" : "last completed cycle";
  const success = finished
    ? `${label} ${when(finished)}`
    : "No completed ingestion cycle yet.";
  if (feed?.attempt_in_progress || feed?.cycle_in_progress) {
    const started = text(feed?.last_attempt_at);
    return `${started ? `Cycle in progress since ${when(started)}` : "Cycle in progress"} · ${success}.`;
  }
  return `${text(feed?.last_attempt_at) ? `Last attempt ${when(String(feed.last_attempt_at))}` : "No cycle attempt recorded"} · ${success}.`;
}

/** Show the latest operation separately when it is not the full cycle. */
export function latestOperationText(
  feed: FeedHealth,
  when: (value: string) => string = (value) => value,
): string {
  const latest = feed?.last_operation || feed?.last_report;
  if (!latest || typeof latest !== "object") return "";
  const full = fullCycle(feed);
  if (
    full &&
    latest.operation_id &&
    full.operation_id &&
    String(latest.operation_id) === String(full.operation_id)
  ) {
    return "";
  }
  const type = text(latest.operation_type || latest.trigger || "operation");
  const status = text(
    latest.operation_status || (latest.cycle_ok ? "completed" : "failed"),
  );
  const finished = text(latest.finished_at);
  const requested = count(latest.instruments_requested);
  return `Latest operation: ${type} (${status})${finished ? ` at ${when(finished)}` : ""}${requested ? ` · requested ${requested}` : ""}.`;
}

/**
 * The reason a ranking list is shorter than twenty must survive the list being
 * non-empty.  The backend already reports `slots_unavailable` and an enriched
 * `reason`; this formatter only makes the shortfall readable.
 */
export function slotShortfallText(slot: SlotReport | null | undefined): string {
  if (!slot) return "";
  const missing = count(slot.slots_unavailable);
  if (!missing) return "";
  const selected = count(slot.selected);
  const requested = count(slot.requested, 20);
  const reason = text(
    slot.reason,
    `${missing} of ${requested} slots are unavailable at the configured threshold.`,
  );
  return `Showing ${selected} of ${requested} ranked entries. ${reason}.`;
}
