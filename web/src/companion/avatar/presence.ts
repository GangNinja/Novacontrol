/**
 * NovaMarket — Nova's mapping onto the Bible Strong catalogues.
 *
 * The avatar is the character exported from Bible Strong Avatar Lab
 * (`nova.avatar.json`, identical to NovaControl's copy) drawn by the official
 * `@bible-strong/avatar-react` renderer. Nothing here draws a character: this
 * module only decides which published state NovaMarket's REAL companion state
 * corresponds to, and which real destination Nova looks towards.
 *
 * Where the catalogue has no identical state the closest legitimate one is
 * used and `exact` is false, so the integration never claims a capability the
 * runtime does not publish.
 */

import type { CompanionSnapshot } from "../store";

/** A published catalogue state, plus the optional held face and gesture. */
export type AvatarLook = {
  state: string;
  face?: string;
  gesture?: "nod" | "bounce" | "spin";
};

/**
 * The nine NovaMarket companion states plus the three situations this
 * integration adds: an approval gate, a warning, and an unavailable desk.
 */
export const NOVA_MARKET_STATE: Record<string, AvatarLook> = {
  idle: { state: "idle" },
  listening: { state: "listening" },
  thinking: { state: "thinking" },
  analyzing: { state: "searching", face: "inspecting" },
  executing: { state: "working" },
  speaking: { state: "streaming" },
  success: { state: "happy", gesture: "nod" },
  uncertainty: { state: "confused", face: "confused" },
  error: { state: "failed", face: "sad" },
  approval: { state: "waiting", face: "calm" },
  warning: { state: "suspicious" },
  offline: { state: "sleeping" },
};

export type RequiredEvent = {
  event: string;
  appState: string;
  runtimeState: string;
  face?: string;
  exact: boolean;
  note?: string;
};

/** What the brief asks for, and what the published catalogue really offers. */
export const REQUIRED_EVENTS: RequiredEvent[] = [
  { event: "Idle", appState: "idle", runtimeState: "idle", exact: true },
  { event: "User request submitted", appState: "thinking", runtimeState: "thinking", exact: true },
  {
    event: "Research or inspection",
    appState: "analyzing",
    runtimeState: "searching",
    face: "inspecting",
    exact: true,
  },
  { event: "Operator speaking", appState: "listening", runtimeState: "listening", exact: true },
  {
    event: "Companion response",
    appState: "speaking",
    runtimeState: "streaming",
    exact: false,
    note: "The catalogue has no `speaking` state; `streaming` is its delivery state.",
  },
  { event: "Successful operation", appState: "success", runtimeState: "happy", exact: true },
  {
    event: "Important success",
    appState: "success (celebrate)",
    runtimeState: "excited",
    exact: true,
    note: "Available for milestones; the desk's own success state uses `happy`.",
  },
  { event: "Ambiguous request", appState: "uncertainty", runtimeState: "confused", exact: true },
  {
    event: "Warning",
    appState: "warning",
    runtimeState: "suspicious",
    exact: false,
    note: "There is no `concerned` state; `suspicious` is the closest reaction.",
  },
  { event: "Failed operation", appState: "error", runtimeState: "failed", face: "sad", exact: true },
  {
    event: "Desk unavailable",
    appState: "offline",
    runtimeState: "sleeping",
    exact: false,
    note: "There is no offline state; `sleeping` is the dormant one.",
  },
];

/**
 * The look for one real snapshot. Order matters: a gate or a lost link is more
 * current than the state behind it.
 */
export function avatarFor(snapshot: CompanionSnapshot): AvatarLook {
  if (snapshot.pendingApproval) return NOVA_MARKET_STATE.approval;
  if (snapshot.state === "error") return NOVA_MARKET_STATE.error;
  if (snapshot.state === "idle" && snapshot.liveChannel === "unavailable") {
    return NOVA_MARKET_STATE.offline;
  }
  return NOVA_MARKET_STATE[snapshot.state] || NOVA_MARKET_STATE.idle;
}

/** The real, currently rendered destinations. Never a hardcoded page list. */
export type ExploreTarget = {
  id: string;
  label: string;
  element: HTMLElement | null;
  active: boolean;
};

export function exploreTargets(doc: Document | null = typeof document === "undefined" ? null : document): ExploreTarget[] {
  if (!doc) return [];
  const buttons = Array.from(doc.querySelectorAll<HTMLElement>("[data-nav-id]"));
  return buttons.map((element) => ({
    id: element.dataset.navId || "",
    label: (element.textContent || "").replace(/\s+/g, " ").trim(),
    element,
    active: element.classList.contains("nav-item-active"),
  })).filter((target) => target.id);
}

/** A point to look at, in the runtime's `[right, up]` from -1 to 1. */
export function lookAtPoint(
  target: HTMLElement | null,
  anchor: HTMLElement | null,
): [number, number] | null {
  if (!target || !anchor || typeof window === "undefined") return null;
  const box = target.getBoundingClientRect();
  const home = anchor.getBoundingClientRect();
  if (!box.width && !box.height) return null;
  const clamp = (value: number) => Math.min(1, Math.max(-1, value));
  const x = (box.left + box.width / 2 - (home.left + home.width / 2)) / Math.max(1, window.innerWidth / 2);
  const y = (home.top + home.height / 2 - (box.top + box.height / 2)) / Math.max(1, window.innerHeight / 2);
  return [Number(clamp(x).toFixed(3)), Number(clamp(y).toFixed(3))];
}
