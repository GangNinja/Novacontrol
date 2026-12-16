/**
 * NOVA's operation timeline.
 *
 * An operation is one real piece of work the browser observed or the operator
 * started (an API request, a discovery cycle, a live event, the event-stream
 * link). Every step carries the operation it belongs to, so two concurrent
 * requests never share a row and a late event cannot rewrite another task's
 * status.
 *
 * This module is import-free apart from a type, so it is executable in Node
 * exactly as it ships. It never invents a step: callers append only what an
 * event, a response or an operator action actually said.
 */

import type { CompanionOperationStatus } from "./model";

export type OperationStatus = CompanionOperationStatus;
export type OperationKind = "request" | "discovery" | "event" | "link" | "operator" | "voice";

export type TimelineStep = {
  id: string;
  operationId: string;
  /** The operation's human name, carried by its first step. */
  operationLabel?: string;
  at: number;
  label: string;
  detail: string;
  status: OperationStatus;
  tone: "info" | "ok" | "warn" | "bad";
  kind: OperationKind;
  recordId?: string;
};

export type OperationGroup = {
  id: string;
  kind: OperationKind;
  label: string;
  status: OperationStatus;
  startedAt: number;
  endedAt: number | null;
  steps: TimelineStep[];
  recordId?: string;
};

export const OPERATION_STATUS_LABELS: Record<OperationStatus, string> = {
  running: "Running",
  waiting: "Waiting for approval",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

export function isActiveStatus(status: OperationStatus): boolean {
  return status === "running" || status === "waiting";
}

export function statusTone(status: OperationStatus): TimelineStep["tone"] {
  if (status === "completed") return "ok";
  if (status === "failed") return "bad";
  if (status === "waiting" || status === "cancelled") return "warn";
  return "info";
}

/**
 * Group newest-first steps by operation, newest operation first.
 *
 * The group's status is the newest step's status: a completed cycle stays
 * completed, a refusal stays waiting, and an aborted request stays cancelled.
 */
export function groupTimeline(steps: TimelineStep[], limit = 12): OperationGroup[] {
  const groups = new Map<string, OperationGroup>();
  for (const step of steps) {
    if (!step || typeof step.operationId !== "string" || !step.operationId) continue;
    const existing = groups.get(step.operationId);
    if (!existing) {
      groups.set(step.operationId, {
        id: step.operationId,
        kind: step.kind,
        label: step.operationLabel || step.label,
        status: step.status,
        startedAt: step.at,
        endedAt: isActiveStatus(step.status) ? null : step.at,
        steps: [step],
        recordId: step.recordId,
      });
      continue;
    }
    existing.steps.push(step);
    if (!existing.recordId && step.recordId) existing.recordId = step.recordId;
    if (step.at < existing.startedAt) existing.startedAt = step.at;
    if (!isActiveStatus(existing.status)) continue;
    existing.status = step.status;
    if (!isActiveStatus(step.status)) existing.endedAt = step.at;
  }
  return [...groups.values()].slice(0, limit);
}

/**
 * A duplicated frame (an SSE reconnect replaying its buffer, a re-render that
 * appends the same settlement) must not create a second row.
 */
export function dedupeTimeline(steps: TimelineStep[], windowMs = 1_500): TimelineStep[] {
  const seen = new Set<string>();
  return steps.filter((step) => {
    const key = `${step.operationId}|${step.status}|${step.label}|${step.detail}`;
    const bucket = Math.floor(step.at / Math.max(1, windowMs));
    const scoped = `${key}|${bucket}`;
    if (seen.has(scoped)) return false;
    seen.add(scoped);
    return true;
  });
}

/**
 * A step persisted as "running" cannot still be running after a reload: the
 * page that owned it is gone. It becomes an honest cancellation, not a fake
 * resumption and not a fabricated completion.
 */
export function interruptTimeline(
  steps: TimelineStep[],
  detail = "Interrupted by a page reload before a result arrived.",
): TimelineStep[] {
  return steps.map((step) =>
    step.status === "running" || step.status === "waiting"
      ? {
          ...step,
          status: "cancelled",
          tone: "warn",
          detail: step.status === "waiting" ? `${step.detail} (not confirmed before reload)` : detail,
        }
      : step,
  );
}

/**
 * Merge discovery cycles the backend recorded with the client timeline. The
 * server's cycle id is the identity, so a reload that reconciles history adds
 * only cycles this tab has not already recorded.
 */
export function mergeDiscoveryCycles(
  steps: TimelineStep[],
  cycles: unknown,
  now = Date.now(),
): TimelineStep[] {
  const rows = Array.isArray(cycles) ? cycles : [];
  const known = new Set(steps.map((step) => step.recordId).filter(Boolean) as string[]);
  const additions: TimelineStep[] = [];
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    const cycle = row as Record<string, any>;
    const id = typeof cycle.cycle_id === "string" ? cycle.cycle_id.trim() : "";
    if (!id || known.has(id)) continue;
    known.add(id);
    const rawStatus = String(cycle.status || "").toLowerCase();
    const status: OperationStatus = /fail|error/.test(rawStatus)
      ? "failed"
      : /cancel/.test(rawStatus)
        ? "cancelled"
        : /run|start|progress|pending/.test(rawStatus)
          ? "running"
          : "completed";
    const at = Date.parse(String(cycle.finished_at || cycle.started_at || ""));
    const candidates = typeof cycle.candidates === "number" ? cycle.candidates : null;
    additions.push({
      id: `cycle-${id}`,
      operationId: `discovery-${id}`,
      operationLabel: "NM-05 discovery cycle",
      at: Number.isFinite(at) ? at : now,
      label: "Discovery cycle",
      detail: `${status === "completed" ? "Recorded by the backend" : status}${
        candidates === null ? "" : ` · ${candidates} candidate${candidates === 1 ? "" : "s"}`
      } · ${id}`,
      status,
      tone: statusTone(status),
      kind: "discovery",
      recordId: id,
    });
  }
  if (!additions.length) return steps;
  return [...steps, ...additions].sort((a, b) => b.at - a.at);
}

export type TimelineSummary = {
  total: number;
  running: number;
  waiting: number;
  completed: number;
  failed: number;
  cancelled: number;
};

export function summarizeTimeline(groups: OperationGroup[]): TimelineSummary {
  const summary: TimelineSummary = {
    total: groups.length,
    running: 0,
    waiting: 0,
    completed: 0,
    failed: 0,
    cancelled: 0,
  };
  for (const group of groups) summary[group.status] += 1;
  return summary;
}
