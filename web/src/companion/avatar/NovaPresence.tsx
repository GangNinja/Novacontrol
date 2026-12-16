/**
 * The visible Nova in NovaMarket: the exported Bible Strong character, on
 * screen without opening the companion tab.
 *
 * Exploration is READ-ONLY. It reads the desk's own rendered navigation and the
 * companion's real snapshot, turns the head towards a real element and says
 * what that snapshot actually reports. It never navigates, clicks, submits, or
 * touches an order, a position or a setting.
 *
 * Placement is workspace-aware: the pet (plus its bubble) is measured against
 * the desk's real content rectangles, can be dragged anywhere, and persists its
 * position, visibility and auto-positioning choice. The left Companion
 * Workspace owns the same preferences through presencePrefs.ts.
 */

import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import { getCompanionSnapshot, subscribeCompanion } from "../store";
import { NovaAvatar } from "./NovaAvatar";
import { exploreTargets, lookAtPoint, type ExploreTarget } from "./presence";
import {
  PRESENCE_FREQUENCIES,
  readPresencePrefs,
  patchPresencePrefs,
  subscribePresencePrefs,
  writePresencePrefs,
  type PresencePrefs,
  type PresencePos,
} from "./presencePrefs";
import { clamp, measureUnit, placePresence, safeRegion } from "./placement";
import { createClickGate } from "./presenceGesture";

function presenceSize() {
  if (typeof window === "undefined") return 120;
  if (window.innerWidth < 720) return 78;
  if (window.innerWidth < 1360) return 100;
  return 120;
}

function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReduced(query.matches);
    apply();
    query.addEventListener("change", apply);
    return () => query.removeEventListener("change", apply);
  }, []);
  return reduced;
}

type DragState = {
  id: number;
  dx: number;
  dy: number;
  startX: number;
  startY: number;
  moved: boolean;
};

type Placed = {
  x: number;
  y: number;
  bubbleX: number;
  blocked: boolean;
  bubbleBelow: boolean;
  bubbleHidden: boolean;
  placed: boolean;
};

const UNPLACED: Placed = { x: 0, y: 0, bubbleX: 0, blocked: false, bubbleBelow: false, bubbleHidden: false, placed: false };

export function NovaPresence() {
  const snapshot = useSyncExternalStore(subscribeCompanion, getCompanionSnapshot);
  const reduced = useReducedMotion();
  const [prefs, setPrefs] = useState<PresencePrefs>(() => readPresencePrefs());
  const [bubble, setBubble] = useState("");
  const [where, setWhere] = useState("");
  const [lookAt, setLookAt] = useState<[number, number] | null>(null);
  const [avatarSize, setAvatarSize] = useState(() => presenceSize());
  const [placed, setPlaced] = useState<Placed>(UNPLACED);
  const [dragging, setDragging] = useState(false);
  const rootRef = useRef<HTMLElement | null>(null);
  const bubbleRef = useRef<HTMLParagraphElement | null>(null);
  const posRef = useRef<PresencePos | null>(prefs.pos);
  const dragRef = useRef<DragState | null>(null);
  const clickGateRef = useRef(createClickGate());
  const indexRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const bubbleTimer = useRef<number | null>(null);

  // The workspace and the pet both edit the same stored preferences.
  useEffect(() => {
    const sync = () => setPrefs(readPresencePrefs());
    const unsubscribe = subscribePresencePrefs(sync);
    const onStorage = (event: StorageEvent) => {
      if (event.key && event.key !== "novamarket.novaAvatar.prefs") return;
      sync();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      unsubscribe();
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  useEffect(() => {
    posRef.current = prefs.pos;
  }, [prefs.pos]);

  // The pet stays inside the same size bands as NovaControl's, and reflows
  // when the window does.
  useEffect(() => {
    const onResize = () => setAvatarSize(presenceSize());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const say = useCallback((text: string) => {
    if (!text) return;
    setBubble(text);
    if (bubbleTimer.current !== null) window.clearTimeout(bubbleTimer.current);
    bubbleTimer.current = window.setTimeout(() => {
      setBubble("");
      bubbleTimer.current = null;
    }, 9000);
  }, []);

  /**
   * Measure the real layout and put the pet in the nearest free region. Reads
   * the latest stored preferences so a workspace toggle is honoured even when
   * this component has not re-rendered yet.
   */
  const place = useCallback(() => {
    const root = rootRef.current;
    if (!root || dragRef.current) return;
    const current = readPresencePrefs();
    if (!current.visible) return;
    const unit = measureUnit(root, bubbleRef.current, avatarSize);
    const region = safeRegion();
    const anchor = posRef.current ?? {
      x: region.right - unit.avatarW,
      y: region.bottom - unit.avatarH,
    };
    const result = placePresence({
      region,
      unit,
      anchor,
      auto: current.autoPosition,
      skip: root,
    });
    setPlaced({
      x: result.x,
      y: result.y,
      bubbleX: result.bubbleX,
      blocked: result.blocked,
      bubbleBelow: result.bubbleBelow,
      bubbleHidden: result.bubbleHidden,
      placed: true,
    });
    if (!result.blocked) {
      posRef.current = { x: result.x, y: result.y };
      writePresencePrefs({ ...current, pos: { x: result.x, y: result.y } }, { silent: true });
    }
  }, [avatarSize]);

  // Placement runs on show, on size changes, when a bubble appears, and when
  // the operator flips auto positioning.
  useEffect(() => {
    if (!prefs.visible) return;
    const run = () => place();
    const first = window.setTimeout(run, 40);
    // Status text and panels settle a beat after mount; two follow-up measures
    // catch that reflow without running a measurement loop.
    const settleA = window.setTimeout(run, 700);
    const settleB = window.setTimeout(run, 1800);
    const settleC = window.setTimeout(run, 3200);
    return () => {
      window.clearTimeout(first);
      window.clearTimeout(settleA);
      window.clearTimeout(settleB);
      window.clearTimeout(settleC);
    };
  }, [place, prefs.visible, prefs.autoPosition, bubble]);

  // Layout observation: sizes and panel swaps, throttled with a trailing run.
  useEffect(() => {
    if (!prefs.visible || typeof window === "undefined") return;
    let timer: number | null = null;
    let queued = false;
    const run = () => {
      timer = null;
      place();
      if (queued) {
        queued = false;
        schedule();
      }
    };
    const schedule = () => {
      if (timer !== null) {
        queued = true;
        return;
      }
      timer = window.setTimeout(run, 320);
    };
    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(schedule);
      observer.observe(document.documentElement);
      document
        .querySelectorAll(".app-main, .app-main section, .app-main article, .topbar")
        .forEach((element) => observer?.observe(element));
    }
    let mutations: MutationObserver | null = null;
    if (typeof MutationObserver !== "undefined") {
      mutations = new MutationObserver((records) => {
        for (const record of records) {
          const target = record.target as Element | null;
          if (target && target.closest && target.closest(".nova-presence")) continue;
          schedule();
          return;
        }
      });
      mutations.observe(document.body, {
        childList: true,
        characterData: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["hidden", "class", "style"],
      });
    }
    window.addEventListener("resize", schedule);
    // A fixed companion does not move with the page.  Re-measure after the
    // operator scrolls, otherwise the avatar keeps a position that was clear
    // at the top of the document and covers a table further down.
    window.addEventListener("scroll", schedule, { passive: true });
    return () => {
      if (timer !== null) window.clearTimeout(timer);
      observer?.disconnect();
      mutations?.disconnect();
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", schedule);
    };
  }, [place, prefs.visible]);

  const running = prefs.visible && !prefs.paused && prefs.autoExplore && !reduced && !dragging;

  /** One exploration step over real destinations and the real snapshot. */
  const step = useCallback(() => {
    if (typeof document === "undefined" || document.hidden) return;
    const targets = exploreTargets();
    if (!targets.length) return;
    const target: ExploreTarget = targets[indexRef.current % targets.length];
    indexRef.current += 1;
    setWhere(target.label);
    setLookAt(lookAtPoint(target.element, rootRef.current));
    const detail = snapshot.state === "error" ? snapshot.lastError?.detail : snapshot.detail;
    const message = target.active
      ? `${target.label} — ${detail || "the desk reports no detail for this view"}`
      : `${target.label} — a real destination in this desk. I have not opened it; nothing was changed.`;
    say(message);
  }, [say, snapshot.detail, snapshot.lastError, snapshot.state]);

  useEffect(() => {
    if (!running) return;
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = window.setInterval(step, Math.max(2000, prefs.frequencyMs));
    return () => {
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      timerRef.current = null;
    };
  }, [running, prefs.frequencyMs, step]);

  useEffect(() => () => {
    if (bubbleTimer.current !== null) window.clearTimeout(bubbleTimer.current);
  }, []);

  // Real activity frames become bubble text; nothing is invented.
  useEffect(() => {
    if (snapshot.state === "idle" || !snapshot.detail) return;
    say(snapshot.detail);
  }, [snapshot.state, snapshot.detail, say]);

  const patch = useCallback((next: Partial<PresencePrefs>) => {
    const value = patchPresencePrefs(next);
    setPrefs(value);
  }, []);

  const openConversation = () => {
    window.dispatchEvent(new CustomEvent("novamarket:nova-open"));
  };

  const toggle = (key: "visible" | "autoExplore" | "paused" | "autoPosition") => {
    if (key === "visible" && prefs.visible) {
      setBubble("");
      if (bubbleTimer.current !== null) window.clearTimeout(bubbleTimer.current);
      bubbleTimer.current = null;
    }
    const current = readPresencePrefs();
    const next = { ...current, [key]: !current[key] };
    if (key === "autoExplore" && next.autoExplore) next.paused = false;
    if (key === "paused" && !next.paused) next.autoExplore = true;
    patch(next);
  };

  const resetPosition = () => {
    indexRef.current = 0;
    setLookAt([0, 0]);
    setWhere("");
    posRef.current = null;
    patchPresencePrefs({ pos: null, manual: false, autoPosition: true });
    setPrefs(readPresencePrefs());
    window.requestAnimationFrame(() => place());
  };

  /* ── Dragging ─────────────────────────────────────────────────────────── */

  const startDrag = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (event.button !== undefined && event.button !== 0) return;
    const root = rootRef.current;
    if (!root) return;
    // Touch releases outside the character produce no click, so only the
    // click belonging to this gesture may be suppressed.
    clickGateRef.current.pointerDown();
    const rect = root.getBoundingClientRect();
    dragRef.current = {
      id: event.pointerId,
      dx: event.clientX - rect.left,
      dy: event.clientY - rect.top,
      startX: event.clientX,
      startY: event.clientY,
      moved: false,
    };
    setDragging(true);
    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      /* older pointer implementation */
    }
    event.preventDefault();
  };

  const moveDrag = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    const root = rootRef.current;
    if (!drag || !root || event.pointerId !== drag.id) return;
    const region = safeRegion();
    const width = root.offsetWidth || avatarSize;
    const height = root.offsetHeight || avatarSize;
    if (Math.abs(event.clientX - drag.startX) + Math.abs(event.clientY - drag.startY) > 4) drag.moved = true;
    root.style.left = `${Math.round(clamp(event.clientX - drag.dx, region.left, region.right - width))}px`;
    root.style.top = `${Math.round(clamp(event.clientY - drag.dy, region.top, region.bottom - height))}px`;
  };

  const endDrag = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (!drag) return;
    if (event && drag.id !== undefined && event.pointerId !== drag.id) return;
    dragRef.current = null;
    setDragging(false);
    const root = rootRef.current;
    if (!root || !drag.moved) return;
    clickGateRef.current.dragEnded(true);
    const rect = root.getBoundingClientRect();
    const pos = { x: Math.round(rect.left), y: Math.round(rect.top) };
    posRef.current = pos;
    setPlaced((current) => ({ ...current, x: pos.x, y: pos.y }));
    // The drop is the operator's choice. With auto positioning off it is kept
    // exactly (only clamped); with auto on, a spot over content is moved to the
    // nearest clean one.
    writePresencePrefs({ ...readPresencePrefs(), manual: true, pos }, { silent: true });
    window.setTimeout(() => place(), 0);
  };

  const label = useMemo(() => {
    if (snapshot.state === "error") return "Nova — an operation failed";
    if (snapshot.pendingApproval) return "Nova — waiting for your approval";
    return "Nova, the Bible Strong avatar companion";
  }, [snapshot.state, snapshot.pendingApproval]);

  if (!prefs.visible) return null;

  const style = placed.placed
    ? {
        left: `${placed.x}px`,
        top: `${placed.y}px`,
        right: "auto",
        bottom: "auto",
        visibility: placed.blocked ? ("hidden" as const) : ("visible" as const),
      }
    : { visibility: "hidden" as const };

  return (
    <aside
      ref={rootRef}
      className="nova-presence"
      style={style}
      data-visible="true"
      data-placed={placed.placed ? "true" : "false"}
      data-dragging={dragging ? "true" : "false"}
      data-blocked={placed.blocked ? "true" : "false"}
      data-bubble={placed.bubbleBelow ? "below" : "above"}
      data-bubble-hidden={placed.bubbleHidden ? "true" : "false"}
      data-state={snapshot.state}
      aria-label="Nova companion"
      aria-hidden={placed.blocked ? "true" : undefined}
    >
      {bubble && !placed.bubbleHidden && (
        <p
          className="nova-presence-bubble"
          role="status"
          aria-live="polite"
          ref={bubbleRef}
          style={placed.placed ? { left: `${placed.bubbleX - placed.x}px`, transform: "none" } : undefined}
        >
          {bubble}
        </p>
      )}
      <div className="nova-presence-tools">
        <div className="nova-presence-head">
          <span className="nova-presence-name">Nova</span>
          <span className="nova-presence-state">{snapshot.state}</span>
          <button
            type="button"
            className="nova-presence-close"
            onClick={() => toggle("visible")}
            aria-label="Hide the visible avatar"
          >
            ×
          </button>
        </div>
        <div className="nova-presence-actions">
          <button type="button" className="nova-presence-btn nova-presence-btn--primary" onClick={openConversation}>
            Talk
          </button>
          <button type="button" className="nova-presence-btn" onClick={() => toggle("visible")} aria-pressed={prefs.visible}>
            Hide
          </button>
        </div>
        <details className="nova-presence-settings">
          <summary>Companion controls</summary>
          <p className="nova-presence-where">Exploring: {where || "—"}</p>
          <button
            type="button"
            className="nova-presence-btn"
            onClick={() => toggle("autoPosition")}
            aria-pressed={prefs.autoPosition}
          >
            Auto position
          </button>
          <button
            type="button"
            className="nova-presence-btn"
            onClick={() => toggle("autoExplore")}
            aria-pressed={prefs.autoExplore}
          >
            Auto-explore
          </button>
          <button
            type="button"
            className="nova-presence-btn"
            onClick={() => toggle("paused")}
            aria-pressed={prefs.paused}
          >
            {prefs.paused ? "Resume" : "Pause"}
          </button>
          <label className="nova-presence-field">
            Every
            <select
              value={prefs.frequencyMs}
              onChange={(event) => patch({ frequencyMs: Number(event.target.value) })}
              aria-label="Exploration frequency"
            >
              {PRESENCE_FREQUENCIES.map((ms) => (
                <option key={ms} value={ms}>
                  {ms / 1000} s
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="nova-presence-btn" onClick={resetPosition}>
            Reset position
          </button>
          {reduced && (
            <p className="nova-presence-note">
              Reduced motion is on for this device, so exploration stays off and the avatar holds one settled pose.
            </p>
          )}
          <p className="nova-presence-note">
            Drag Nova anywhere to place it yourself. Exploration reads the page only; Nova never opens a destination,
            clicks, submits, approves, orders or changes a setting.
          </p>
        </details>
      </div>
      <div
        className="nova-presence-body"
        onPointerDown={startDrag}
        onPointerMove={moveDrag}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
        onLostPointerCapture={endDrag}
        onClick={() => {
          if (clickGateRef.current.consumeClick()) return;
          openConversation();
        }}
      >
        <NovaAvatar
          snapshot={snapshot}
          size={avatarSize}
          lookAt={reduced ? null : lookAt}
          paused={reduced}
          label={label}
        />
      </div>
    </aside>
  );
}
