/**
 * Workspace-aware placement for the NovaMarket roaming companion.
 *
 * The pet is one visual unit: the character plus its speech bubble. A position
 * is legal when that unit sits inside the usable viewport region and overlaps
 * none of the desk's real content rectangles (charts, tables, orders, risk,
 * controls, copy). The search returns the nearest clean spot to the requested
 * anchor, so a manual pick is kept while it is safe and moved only when the
 * layout makes it obstructive.
 */

export type Rect = { left: number; top: number; right: number; bottom: number };
export type Pos = { x: number; y: number };
export type Unit = { avatarW: number; avatarH: number; bubbleW: number; bubbleH: number; gap: number };

export type Placement = {
  x: number;
  y: number;
  bubbleX: number;
  overlap: number;
  blocked: boolean;
  bubbleBelow: boolean;
  bubbleHidden: boolean;
};

const CONTROL_SELECTOR = "button, a[href], input, select, textarea, table, canvas, form, img, dialog[open], [role='dialog']";

const NAMED_OBSTACLES = [
  CONTROL_SELECTOR,
  "[aria-modal='true']",
  // Metric cards are data surfaces, not decoration.  Their glyphs are found by
  // the text pass below, but the empty area of a card is still the card and
  // must never host the companion.
  ".metric",
  ".mini-stat",
  ".stat-card",
  "[class*='metric-card']",
  "[data-metric]",
  "[class*='chart']", "[class*='Chart']",
  "[class*='table']", "[class*='Table']",
  "[class*='position']", "[class*='Position']",
  "[class*='order']", "[class*='Order']",
  "[class*='portfolio']", "[class*='Portfolio']",
  "[class*='risk']", "[class*='Risk']",
  "[class*='ticker']", "[class*='Ticker']",
  ".banner", "[class*='banner']",
  "svg",
].join(",");

// Point probes intentionally omit text containers.  Their glyph rects are
// already scored as obstacles; treating the full-width h1/p box as blocking
// made every empty corner beside a heading look occupied and forced the
// companion into a control or off the screen.
const BLOCKING_SELECTOR = [
  "button", "a", "input", "select", "textarea", "table", "canvas", "form",
  "dialog", "[role='dialog']", "img", "svg",
  "[class*='chart']", "[class*='table']",
].join(",");

const OWN_TEXT_EXCLUDED = new Set(["SCRIPT", "STYLE", "PATH"]);

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

/** Viewport minus the docked sidebar and the top bar. */
export function safeRegion(): Rect {
  const margin = 12;
  let left = margin;
  const sidebar = document.querySelector<HTMLElement>("aside.sidebar, .sidebar");
  if (sidebar) {
    const rect = sidebar.getBoundingClientRect();
    const style = window.getComputedStyle(sidebar);
    if (rect.width > 80 && rect.left <= 8 && rect.right > 40 && style.visibility !== "hidden") {
      left = Math.max(left, rect.right + margin);
    }
  }
  let top = 72 + margin;
  const topbar = document.querySelector<HTMLElement>(".topbar, header");
  if (topbar) {
    const rect = topbar.getBoundingClientRect();
    if (rect.height > 20 && rect.top <= 8) top = Math.max(top, rect.bottom + margin);
  }
  return { left, top, right: window.innerWidth - margin, bottom: window.innerHeight - margin };
}

/** Character + bubble as one collision box (bubble may sit above or below). */
export function measureUnit(avatar: HTMLElement | null, bubble: HTMLElement | null, fallback: number): Unit {
  const avatarW = avatar?.offsetWidth || fallback;
  const avatarH = avatar?.offsetHeight || fallback;
  const text = bubble ? (bubble.textContent || "").trim() : "";
  const bubbleW = text ? Math.min(196, window.innerWidth - 28) : 0;
  const bubbleH = text ? Math.min(Math.max(bubble?.offsetHeight || 56, 40), 120) : 0;
  return { avatarW, avatarH, bubbleW, bubbleH, gap: text ? 6 : 0 };
}

function overlaps(a: Rect, b: Rect): number {
  const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return w > 0 && h > 0 ? w * h : 0;
}

function boxesFor(x: number, y: number, unit: Unit, region: Rect) {
  const avatar: Rect = { left: x, top: y, right: x + unit.avatarW, bottom: y + unit.avatarH };
  let bubble: Rect | null = null;
  if (unit.bubbleW) {
    const bx = clamp(x + unit.avatarW / 2 - unit.bubbleW / 2, region.left, region.right - unit.bubbleW);
    let by = y - unit.bubbleH - unit.gap;
    if (by < region.top) by = y + unit.avatarH + unit.gap;
    bubble = { left: bx, top: by, right: bx + unit.bubbleW, bottom: by + unit.bubbleH };
  }
  return { avatar, bubble };
}

function obstacleRects(region: Rect, skip: HTMLElement | null): Rect[] {
  if (typeof document === "undefined") return [];
  const root = document.querySelector<HTMLElement>(".app-main") || document.body;
  const regionArea = Math.max(1, (region.right - region.left) * (region.bottom - region.top));
  const out: Rect[] = [];
  const seen = new Set<Element>();

  const add = (el: Element, textOnly = false) => {
    if (seen.has(el) || out.length >= 1200) return;
    if (el.closest(".nova-presence, .nova-workspace, .nova-scrim")) return;
    if (skip && (el === skip || skip.contains(el))) return;
    // Cull off-screen elements before they can consume the obstacle budget.
    // Dense views can easily hold more than 400 surfaces and copy runs; when
    // the list filled up first, text further down the scrolled viewport was
    // never measured and a fixed avatar could clip its last line.
    const elementBox = el.getBoundingClientRect();
    if (
      elementBox.right <= region.left ||
      elementBox.left >= region.right ||
      elementBox.bottom <= region.top ||
      elementBox.top >= region.bottom
    ) {
      return;
    }
    let rect = elementBox;
    if (textOnly) {
      try {
        const range = document.createRange();
        range.selectNodeContents(el);
        const text = range.getBoundingClientRect();
        if (text.width > 1 && text.height > 1) {
          // Keep a small clear margin around glyphs: text can reflow a few
          // pixels after data arrives without turning into an overlap.
          rect = { left: text.left - 6, top: text.top - 4, right: text.right + 6, bottom: text.bottom + 4 } as DOMRect;
        }
      } catch {
        /* keep the element box */
      }
    }
    // Small controls and one-character data badges are still real content.
    // The old 16x10 filter dropped them before collision scoring; the avatar
    // could then clip a 12px move indicator or a single digit.
    if (rect.width < 2 || rect.height < 2) return;
    if (rect.right <= region.left || rect.left >= region.right) return;
    if (rect.bottom <= region.top || rect.top >= region.bottom) return;
    const isDialog = el.matches("dialog, [role='dialog'], [aria-modal='true']");
    // A table that fills the viewport is still a data surface.  Dropping it
    // as a "large container" lets the fixed avatar sit on top of its rows,
    // so a few structural surfaces are never ignored for their size.
    const isDataSurface = el.matches("table, canvas, .table-wrap");
    if (
      !isDialog &&
      !isDataSurface &&
      rect.width * rect.height > regionArea * 0.5
    ) {
      return;
    }
    const style = window.getComputedStyle(el);
    if (style.visibility === "hidden" || style.display === "none" || Number(style.opacity) === 0) return;
    seen.add(el);
    // A few pixels of clearance keep a transition or a one-pixel layout
    // rounding from leaving the avatar on a button edge.
    const pad = el.matches("button, a[href], input, select, textarea") ? 4 : 0;
    out.push({
      left: rect.left - pad,
      top: rect.top - pad,
      right: rect.right + pad,
      bottom: rect.bottom + pad,
    });
  };

  root.querySelectorAll(NAMED_OBSTACLES).forEach((el) => add(el));

  const nodes = root.querySelectorAll("*");
  for (let i = 0; i < nodes.length && out.length < 1200; i += 1) {
    const el = nodes[i];
    if (seen.has(el) || OWN_TEXT_EXCLUDED.has(el.tagName)) continue;
    let ownText = false;
    for (let c = 0; c < el.childNodes.length; c += 1) {
      const node = el.childNodes[c];
      if (node.nodeType === 3 && (node.textContent || "").trim().length > 0) {
        ownText = true;
        break;
      }
    }
    if (!ownText) continue;
    add(el, true);
  }
  return out;
}

function probeClear(candidate: { x: number; y: number; boxes: ReturnType<typeof boxesFor> }, unit: Unit, region: Rect, skip: HTMLElement | null): boolean {
  if (typeof document === "undefined" || typeof document.elementFromPoint !== "function") return true;
  const points: Array<[number, number]> = [
    [candidate.x + unit.avatarW / 2, candidate.y + unit.avatarH / 2],
    [candidate.x + 10, candidate.y + 10],
    [candidate.x + unit.avatarW - 10, candidate.y + unit.avatarH - 10],
  ];
  if (candidate.boxes.bubble) {
    points.push([
      (candidate.boxes.bubble.left + candidate.boxes.bubble.right) / 2,
      (candidate.boxes.bubble.top + candidate.boxes.bubble.bottom) / 2,
    ]);
  }
  for (const [x, y] of points) {
    if (x < region.left || x > region.right || y < region.top || y > region.bottom) return false;
    const under = document.elementFromPoint(x, y);
    if (!under) continue;
    if (skip && (under === skip || skip.contains(under))) continue;
    if (under.id === "bgCanvas" || under.closest("#bgCanvas")) continue;
    const blocking = under.closest(BLOCKING_SELECTOR);
    if (blocking && !(skip && skip.contains(blocking))) return false;
  }
  return true;
}

function scored(x: number, y: number, unit: Unit, obstacles: Rect[], region: Rect, target: Pos) {
  const boxes = boxesFor(x, y, unit, region);
  let overlap = 0;
  for (const obstacle of obstacles) {
    overlap += overlaps(boxes.avatar, obstacle);
    if (boxes.bubble) overlap += overlaps(boxes.bubble, obstacle);
  }
  if (boxes.bubble && (boxes.bubble.top < region.top || boxes.bubble.bottom > region.bottom)) overlap += 5000;
  return { x, y, boxes, overlap, distance: Math.hypot(x - target.x, y - target.y) };
}

export function placePresence(options: {
  region: Rect;
  unit: Unit;
  anchor: Pos | null;
  auto: boolean;
  skip: HTMLElement | null;
}): Placement {
  const { region, unit, auto, skip } = options;

  // A modal owns the screen: no position can be non-obstructive.
  const scrim = document.querySelector<HTMLElement>(".nova-scrim");
  if (scrim) {
    const rect = scrim.getBoundingClientRect();
    if (rect.width * rect.height > window.innerWidth * window.innerHeight * 0.45) {
      const x = region.right - unit.avatarW;
      return { x, y: region.bottom - unit.avatarH, bubbleX: x, overlap: 0, blocked: true, bubbleBelow: false, bubbleHidden: false };
    }
  }
  const modal = document.querySelector<HTMLElement>("[role='dialog'][aria-modal='true'], dialog[open]");
  if (modal) {
    const rect = modal.getBoundingClientRect();
    if (rect.width * rect.height > window.innerWidth * window.innerHeight * 0.45) {
      const x = region.right - unit.avatarW;
      return { x, y: region.bottom - unit.avatarH, bubbleX: x, overlap: 0, blocked: true, bubbleBelow: false, bubbleHidden: false };
    }
  }

  const fallbackAnchor = options.anchor || {
    x: region.right - unit.avatarW,
    y: region.bottom - unit.avatarH,
  };
  const target: Pos = {
    x: clamp(fallbackAnchor.x, region.left, region.right - unit.avatarW),
    y: clamp(fallbackAnchor.y, region.top, region.bottom - unit.avatarH),
  };

  if (region.right - region.left < unit.avatarW || region.bottom - region.top < unit.avatarH) {
    return { x: target.x, y: target.y, bubbleX: target.x, overlap: 0, blocked: true, bubbleBelow: false, bubbleHidden: false };
  }

  const bubbleBelow = Boolean(unit.bubbleW) && target.y - unit.bubbleH - unit.gap < region.top;
  const targetBoxes = boxesFor(target.x, target.y, unit, region);
  const obstacles = obstacleRects(region, skip);
  const targetCandidate = scored(target.x, target.y, unit, obstacles, region, target);

  // A manual position is kept exactly while it is safe.  It is moved only
  // when a reflow or scroll puts real content underneath it; the old code
  // returned it unconditionally, so a fixed avatar could cover a table after
  // the operator scrolled the page.
  if (
    !auto &&
    targetCandidate.overlap === 0 &&
    probeClear(targetCandidate, unit, region, skip)
  ) {
    return {
      x: target.x,
      y: target.y,
      bubbleX: targetBoxes.bubble ? targetBoxes.bubble.left : target.x,
      overlap: 0,
      blocked: false,
      bubbleBelow,
      bubbleHidden: false,
    };
  }

  const candidates = [];
  const step = Math.max(28, Math.round(unit.avatarW / 3));
  for (let y = region.top; y <= region.bottom - unit.avatarH; y += step) {
    for (let x = region.left; x <= region.right - unit.avatarW; x += step) {
      candidates.push(scored(x, y, unit, obstacles, region, target));
    }
  }
  const corners: Pos[] = [
    { x: region.left, y: region.top },
    { x: region.right - unit.avatarW, y: region.top },
    { x: region.left, y: region.bottom - unit.avatarH },
    { x: region.right - unit.avatarW, y: region.bottom - unit.avatarH },
  ];
  for (const corner of corners) candidates.push(scored(corner.x, corner.y, unit, obstacles, region, target));
  candidates.push(targetCandidate);
  candidates.sort((a, b) => a.overlap - b.overlap || a.distance - b.distance);

  const roomy = candidates.filter((candidate) => candidate.overlap === 0);
  let chosen = roomy.length ? roomy[0] : null;
  if (chosen && !probeClear(chosen, unit, region, skip)) {
    chosen = roomy.find((candidate) => probeClear(candidate, unit, region, skip)) || null;
  }
  // The avatar can be safe even when the wider speech bubble cannot.  Keep the
  // companion rather than hiding it: drop only the bubble, which is the part
  // without a legal location.  This also prevents a mobile page from cycling
  // visible/hidden every time a new bubble appears.
  let bubbleHidden = false;
  if (!chosen && unit.bubbleW) {
    const avatarOnly: Unit = { ...unit, bubbleW: 0, bubbleH: 0, gap: 0 };
    const noBubble = candidates
      .map((candidate) => scored(candidate.x, candidate.y, avatarOnly, obstacles, region, target))
      .sort((a, b) => a.overlap - b.overlap || a.distance - b.distance);
    const roomyNoBubble = noBubble.filter((candidate) => candidate.overlap === 0);
    const fallback = roomyNoBubble.find((candidate) => probeClear(candidate, avatarOnly, region, skip)) || null;
    if (fallback) {
      chosen = fallback;
      bubbleHidden = true;
    }
  }
  // If neither the full unit nor the avatar alone has a clear slot, hide the
  // companion.  A small "least overlap" fallback is still an obstruction on a
  // control or a data row.
  if (!chosen) {
    return { x: target.x, y: target.y, bubbleX: targetBoxes.bubble ? targetBoxes.bubble.left : target.x, overlap: 0, blocked: true, bubbleBelow, bubbleHidden: false };
  }
  return {
    x: chosen.x,
    y: chosen.y,
    bubbleX: chosen.boxes.bubble ? chosen.boxes.bubble.left : chosen.x,
    overlap: chosen.overlap,
    blocked: false,
    bubbleBelow: !bubbleHidden && Boolean(unit.bubbleW) && chosen.y - unit.bubbleH - unit.gap < region.top,
    bubbleHidden,
  };
}
