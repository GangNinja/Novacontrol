/**
 * One store for the roaming NovaMarket companion: visibility, exploration and
 * placement. The floating pet and the Companion Workspace both read it, so a
 * toggle in either place is the same choice, persisted across reloads.
 */

export type PresencePos = { x: number; y: number };

export type PresencePrefs = {
  visible: boolean;
  autoExplore: boolean;
  paused: boolean;
  frequencyMs: number;
  autoPosition: boolean;
  manual: boolean;
  pos: PresencePos | null;
};

export const PRESENCE_PREFS_KEY = "novamarket.novaAvatar.prefs";
export const PRESENCE_PREFS_EVENT = "novamarket:nova-avatar-prefs";
export const PRESENCE_FREQUENCIES = [8000, 15000, 30000, 60000];

export const DEFAULT_PRESENCE_PREFS: PresencePrefs = {
  visible: true,
  autoExplore: true,
  paused: false,
  frequencyMs: 15000,
  autoPosition: true,
  manual: false,
  pos: null,
};

export function readPresencePrefs(): PresencePrefs {
  if (typeof window === "undefined") return { ...DEFAULT_PRESENCE_PREFS };
  try {
    const raw = window.localStorage.getItem(PRESENCE_PREFS_KEY);
    if (!raw) return { ...DEFAULT_PRESENCE_PREFS };
    const stored = JSON.parse(raw) as Partial<PresencePrefs>;
    const pos = stored.pos;
    return {
      visible: typeof stored.visible === "boolean" ? stored.visible : DEFAULT_PRESENCE_PREFS.visible,
      autoExplore: typeof stored.autoExplore === "boolean" ? stored.autoExplore : DEFAULT_PRESENCE_PREFS.autoExplore,
      paused: typeof stored.paused === "boolean" ? stored.paused : DEFAULT_PRESENCE_PREFS.paused,
      frequencyMs: PRESENCE_FREQUENCIES.includes(Number(stored.frequencyMs))
        ? Number(stored.frequencyMs)
        : DEFAULT_PRESENCE_PREFS.frequencyMs,
      autoPosition: typeof stored.autoPosition === "boolean" ? stored.autoPosition : DEFAULT_PRESENCE_PREFS.autoPosition,
      manual: typeof stored.manual === "boolean" ? stored.manual : DEFAULT_PRESENCE_PREFS.manual,
      pos:
        pos && Number.isFinite(Number(pos.x)) && Number.isFinite(Number(pos.y))
          ? { x: Number(pos.x), y: Number(pos.y) }
          : null,
    };
  } catch {
    return { ...DEFAULT_PRESENCE_PREFS };
  }
}

/**
 * Persist the preferences. Position-only writes pass silent so a drag does not
 * re-render every subscriber on each measured placement.
 */
export function writePresencePrefs(prefs: PresencePrefs, options?: { silent?: boolean }) {
  try {
    window.localStorage.setItem(PRESENCE_PREFS_KEY, JSON.stringify(prefs));
  } catch {
    /* storage unavailable: the choice still applies to this page */
  }
  if (!options?.silent) {
    window.dispatchEvent(new CustomEvent(PRESENCE_PREFS_EVENT));
  }
}

export function patchPresencePrefs(patch: Partial<PresencePrefs>): PresencePrefs {
  const next = { ...readPresencePrefs(), ...patch };
  writePresencePrefs(next);
  return next;
}

export function subscribePresencePrefs(listener: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  window.addEventListener(PRESENCE_PREFS_EVENT, listener);
  return () => window.removeEventListener(PRESENCE_PREFS_EVENT, listener);
}
