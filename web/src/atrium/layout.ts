/**
 * NovaMarket Atrium — isometric infrastructure model.
 *
 * Import-free by design: the geometry, the facility identity, the dependency
 * graph and the status mappings are executable (and tested) without React, a
 * DOM or a network.
 *
 * The map is a miniature operational city. Every building is a real subsystem,
 * every pipeline is a real dependency, every light is a real state read from
 * `/market/overview`, and every building opens the workspace it represents.
 *
 * Geometry is true isometric projection: a grid point (x, y, z) becomes
 * screen (x - y, (x + y) / 2 - z) with a 2:1 vertical ratio. Boxes therefore
 * have a real top face, a real +x face and a real +y face, with different
 * shading — not a stack of flat rectangles.
 */

/* ── Projection ───────────────────────────────────────────────────────── */

export type Point = { x: number; y: number };

/** Screen units per grid unit along each axis (2:1 isometric). */
export const ISO = { ax: 53, ay: 26.5 } as const;

export type SceneMode = "wide" | "tall";

/** Raw isometric projection of a grid point, before scene scaling. */
export function project(gx: number, gy: number, gz = 0): Point {
  return {
    x: (gx - gy) * ISO.ax,
    y: (gx + gy) * ISO.ay - gz,
  };
}

/* ── Facility identity ────────────────────────────────────────────────── */

export type FacilityId =
  | "ingest"
  | "validate"
  | "forecast"
  | "risk"
  | "portfolio"
  | "paper"
  | "autonomy"
  | "audit";

/** The architectural archetype drawn for a facility. */
export type BuildKind = "station" | "plant" | "tower" | "gate" | "vault" | "factory" | "control" | "archive";

export type Facility = {
  id: FacilityId;
  label: string;
  /** Two-word role, used on the building plate. */
  role: string;
  description: string;
  target: string;
  kind: BuildKind;
  /** Designed screen anchor (base centre) per scene mode. */
  anchor: Record<SceneMode, Point>;
  /** Footprint in grid units. */
  width: number;
  depth: number;
  /** Building height in screen units. */
  height: number;
  /** Plinth elevation in screen units (the architectural hierarchy). */
  lift: number;
  /** Accent token name from the stylesheet. */
  accent: "cyan" | "mint" | "blue" | "gold" | "rose";
  feed: FeedId;
};

export type FeedId = "ingest" | "validate" | "forecast" | "risk" | "portfolio" | "paper" | "autonomy" | "audit";

/**
 * Eight facilities, eight different buildings. `kind` and `role` are pinned by
 * tests: no two facilities may share an archetype or a role.
 */
export const ATRIUM_NODES: Facility[] = [
  {
    id: "ingest",
    label: "NSE / BSE Feed",
    role: "Ingestion",
    description: "Market-data ingestion station. Exchange session, stored instruments and observation counts.",
    target: "market",
    kind: "station",
    anchor: { wide: { x: 118, y: 214 }, tall: { x: 168, y: 172 } },
    width: 1.42,
    depth: 1.32,
    height: 50,
    lift: 0,
    accent: "blue",
    feed: "ingest",
  },
  {
    id: "validate",
    label: "Data Validation",
    role: "Quality control",
    description: "Integrity and freshness checks over every stored bar, price and event.",
    target: "health",
    kind: "plant",
    anchor: { wide: { x: 292, y: 528 }, tall: { x: 458, y: 264 } },
    width: 1.4,
    depth: 1.16,
    height: 46,
    lift: 0,
    accent: "mint",
    feed: "validate",
  },
  {
    id: "forecast",
    label: "Forecast Engine",
    role: "Model inference",
    description: "Model catalogue, inference and calibration. Forecasts are advisory, never instructions.",
    target: "predictionintel",
    kind: "tower",
    anchor: { wide: { x: 468, y: 234 }, tall: { x: 168, y: 442 } },
    width: 1.02,
    depth: 1.02,
    height: 108,
    lift: 26,
    accent: "cyan",
    feed: "forecast",
  },
  {
    id: "risk",
    label: "Risk Gate",
    role: "Risk control",
    description: "NM-08 policy gate: exposure limits, assessment outcomes and open risk alerts.",
    target: "risk",
    kind: "gate",
    anchor: { wide: { x: 642, y: 522 }, tall: { x: 458, y: 524 } },
    width: 1.5,
    depth: 1.02,
    height: 40,
    lift: 18,
    accent: "gold",
    feed: "risk",
  },
  {
    id: "portfolio",
    label: "Portfolio Books",
    role: "Capital books",
    description: "The three horizon books, their positions and their valuations.",
    target: "portfolios/short",
    kind: "vault",
    anchor: { wide: { x: 818, y: 214 }, tall: { x: 168, y: 680 } },
    width: 1.52,
    depth: 1.4,
    height: 48,
    lift: 0,
    accent: "mint",
    feed: "portfolio",
  },
  {
    id: "paper",
    label: "Paper Lifecycle",
    role: "Order processing",
    description: "NM-10 paper orders, fills and reconciliation. No live broker is connected.",
    target: "paper",
    kind: "factory",
    anchor: { wide: { x: 992, y: 528 }, tall: { x: 458, y: 772 } },
    width: 1.4,
    depth: 1.26,
    height: 44,
    lift: 0,
    accent: "cyan",
    feed: "paper",
  },
  {
    id: "audit",
    label: "Audit Trail",
    role: "Records",
    description: "Append-only audit rows and published activity. The evidence behind every decision.",
    target: "activity",
    kind: "archive",
    anchor: { wide: { x: 1116, y: 214 }, tall: { x: 168, y: 928 } },
    width: 1.66,
    depth: 1.06,
    height: 40,
    lift: 0,
    accent: "blue",
    feed: "audit",
  },
  {
    id: "autonomy",
    label: "Autonomy Loop",
    role: "Operations control",
    description: "The governed autonomy loop: runtime state, lease and the decisions it proposes to the gate.",
    target: "autonomy",
    kind: "control",
    anchor: { wide: { x: 642, y: 710 }, tall: { x: 458, y: 1002 } },
    width: 1.36,
    depth: 1.36,
    height: 40,
    lift: 10,
    accent: "rose",
    feed: "autonomy",
  },
];

export type EdgeKind = "data" | "control";

export type Edge = {
  from: FacilityId;
  to: FacilityId;
  label: string;
  kind: EdgeKind;
};

/**
 * The real dependency graph. Data flows down the pipeline; control flows from
 * the autonomy loop to the gate and back from the books it supervises.
 */
export const ATRIUM_LINKS: Edge[] = [
  { from: "ingest", to: "validate", label: "observations", kind: "data" },
  { from: "validate", to: "forecast", label: "validated bars", kind: "data" },
  { from: "forecast", to: "risk", label: "forecast eval", kind: "data" },
  { from: "risk", to: "portfolio", label: "sized intent", kind: "data" },
  { from: "portfolio", to: "paper", label: "paper order", kind: "data" },
  { from: "paper", to: "audit", label: "fills", kind: "data" },
  { from: "risk", to: "audit", label: "decisions", kind: "data" },
  { from: "autonomy", to: "risk", label: "proposals", kind: "control" },
  { from: "portfolio", to: "autonomy", label: "exposure", kind: "control" },
];

/* ── Scene geometry ───────────────────────────────────────────────────── */

export type Face = { points: string; shade: "top" | "right" | "left" };

export type PlacedFacility = {
  id: FacilityId;
  label: string;
  role: string;
  kind: BuildKind;
  accent: Facility["accent"];
  target: string;
  /** Building silhouette faces, painted back-to-front. */
  faces: Face[];
  /** The plinth the building stands on. */
  plinth: Face[];
  /** Roof corners (at, bt, ct, dt) and base corners, projected. */
  roof: { a: Point; b: Point; c: Point; d: Point };
  base: { a: Point; b: Point; c: Point; d: Point };
  /** Footprint in projected units, for architectural detail placement. */
  dims: { width: number; depth: number; height: number };
  /** Detail anchor points for the component's architectural drawing. */
  anchors: {
    apex: Point;
    front: Point;
    left: Point;
    right: Point;
    centre: Point;
    /** Where the building plate/label is pinned. */
    label: Point;
  };
  bbox: { minX: number; minY: number; maxX: number; maxY: number };
};

export type PlacedEdge = {
  id: string;
  from: FacilityId;
  to: FacilityId;
  label: string;
  kind: EdgeKind;
  path: string;
  arrow: { x: number; y: number; angle: number };
  mid: Point;
  /** A clear point for the connection label, or null when every candidate collides. */
  labelAt: Point | null;
};

export type Scene = {
  mode: SceneMode;
  canvas: { width: number; height: number };
  facilities: PlacedFacility[];
  edges: PlacedEdge[];
};

const CANVAS: Record<SceneMode, { width: number; height: number }> = {
  wide: { width: 1240, height: 800 },
  tall: { width: 620, height: 1100 },
};

/**
 * The wide city is shifted down inside its canvas so the top row's label chips
 * have room above their roofs. Without it the tallest building's chip pokes out
 * of the map card at laptop widths (measured at 1440, 1366, 1024 and 768).
 */
const WIDE_LABEL_HEADROOM = 44;

/**
 * The tall city needs the same protection top and sides. A 390 px map is
 * 326 px wide, so a 132 px label chip centred on a 74%-wide anchor overhangs
 * the SVG by about 1.5 px. The NSE label was 7 px above the top edge because
 * its roof anchor inherited the wide headroom rule only. Shift the tall scene
 * down and keep label anchors inside a phone-safe horizontal band.
 */
const TALL_LABEL_HEADROOM = 32;
const TALL_LABEL_SIDE_MARGIN = 150;

/** Backwards-compatible canvas of the wide scene. */
export const ATRIUM_CANVAS = CANVAS.wide;

const PLINTH = 0.34; // grid-unit margin around each building
const PLINTH_HEIGHT = 10;
const PAD = 46;

/**
 * A pipeline is a conduit with one rounded shoulder: horizontal run, then the
 * vertical drop into the receiving building. It is deterministic and always
 * ends exactly on the receiving facility's base centre, so the arrowhead is
 * honest about direction.
 */
export function elbowRoute(start: Point, end: Point): { path: string; angle: number; mid: Point } {
  const dx = end.x - start.x;
  const dy = end.y - start.y;
  const rounded = (value: number) => value.toFixed(1);
  if (Math.abs(dy) < 10) {
    return {
      path: `M ${rounded(start.x)} ${rounded(start.y)} L ${rounded(end.x)} ${rounded(end.y)}`,
      angle: dx < 0 ? 180 : 0,
      mid: { x: (start.x + end.x) / 2, y: start.y },
    };
  }
  if (Math.abs(dx) < 10) {
    return {
      path: `M ${rounded(start.x)} ${rounded(start.y)} L ${rounded(end.x)} ${rounded(end.y)}`,
      angle: dy < 0 ? -90 : 90,
      mid: { x: start.x, y: (start.y + end.y) / 2 },
    };
  }
  const sx = Math.sign(dx);
  const sy = Math.sign(dy);
  const radius = Math.min(30, Math.abs(dx) / 2, Math.abs(dy) / 2);
  const shoulderIn = { x: end.x - sx * radius, y: start.y };
  const shoulderOut = { x: end.x, y: start.y + sy * radius };
  return {
    path: `M ${rounded(start.x)} ${rounded(start.y)} L ${rounded(shoulderIn.x)} ${rounded(shoulderIn.y)} Q ${rounded(end.x)} ${rounded(start.y)} ${rounded(shoulderOut.x)} ${rounded(shoulderOut.y)} L ${rounded(end.x)} ${rounded(end.y)}`,
    angle: sy < 0 ? -90 : 90,
    mid: { x: end.x, y: (shoulderOut.y + end.y) / 2 },
  };
}

function quad(points: Point[]): string {
  return points.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
}

type Raw = {
  id: FacilityId;
  corners: { a: Point; b: Point; c: Point; d: Point; at: Point; bt: Point; ct: Point; dt: Point };
  plinthLow: Point[];
  plinthHigh: Point[];
  bbox: { minX: number; minY: number; maxX: number; maxY: number };
  labelAnchor: Point;
};

function place(facility: Facility, mode: SceneMode): Raw {
  const anchor = facility.anchor[mode];
  const headroom = mode === "wide" ? WIDE_LABEL_HEADROOM : TALL_LABEL_HEADROOM;
  const anchorY = anchor.y + headroom;
  const w = facility.width;
  const d = facility.depth;
  const h = facility.height;
  const lift = facility.lift;
  // The anchor is a designed screen point; invert it to grid space so the
  // footprint is still a real isometric box of w × d grid units.
  const gx = (anchor.x / ISO.ax + anchorY / ISO.ay) / 2;
  const gy = (anchorY / ISO.ay - anchor.x / ISO.ax) / 2;
  const x0 = gx - w / 2;
  const x1 = gx + w / 2;
  const y0 = gy - d / 2;
  const y1 = gy + d / 2;

  // Top-face corners at the building's roof.
  const at = project(x0, y0, lift + h);
  const bt = project(x1, y0, lift + h);
  const ct = project(x1, y1, lift + h);
  const dt = project(x0, y1, lift + h);
  // Base corners on the plinth.
  const a = project(x0, y0, lift);
  const b = project(x1, y0, lift);
  const c = project(x1, y1, lift);
  const dpt = project(x0, y1, lift);

  const px0 = x0 - PLINTH / 2;
  const px1 = x1 + PLINTH / 2;
  const py0 = y0 - PLINTH / 2;
  const py1 = y1 + PLINTH / 2;
  const plinthHigh = [
    project(px0, py0, lift),
    project(px1, py0, lift),
    project(px1, py1, lift),
    project(px0, py1, lift),
  ];
  const plinthLow = [
    project(px0, py0, lift - PLINTH_HEIGHT),
    project(px1, py0, lift - PLINTH_HEIGHT),
    project(px1, py1, lift - PLINTH_HEIGHT),
    project(px0, py1, lift - PLINTH_HEIGHT),
  ];

  const all = [at, bt, ct, dt, a, b, c, dpt, ...plinthLow, ...plinthHigh];
  const bbox = {
    minX: Math.min(...all.map((point) => point.x)),
    maxX: Math.max(...all.map((point) => point.x)),
    minY: Math.min(...all.map((point) => point.y)),
    maxY: Math.max(...all.map((point) => point.y)),
  };

  // Leave real clearance for the label chip above the tallest roof edge. In
  // the tall layout, clamp the horizontal anchor so a full-width phone chip
  // cannot grow past the SVG edge while keeping the chip centred on its roof.
  const labelX = (bt.x + ct.x) / 2;
  const labelY = Math.min(at.y, bt.y) - 30;
  const tallMax = CANVAS.tall.width - TALL_LABEL_SIDE_MARGIN;
  return {
    id: facility.id,
    corners: { a, b, c, d: dpt, at, bt, ct, dt },
    plinthLow,
    plinthHigh,
    bbox,
    labelAnchor: {
      x: mode === "tall" ? Math.min(Math.max(labelX, TALL_LABEL_SIDE_MARGIN), tallMax) : labelX,
      y: labelY,
    },
  };
}

/**
 * Build a complete scene: place every facility, normalize the drawing to the
 * canvas, then lay the pipelines over the final coordinates.
 *
 * Normalization is deterministic (same input → same output) and the result is
 * guaranteed to sit inside the canvas with padding; the tests assert both.
 */
export function buildScene(mode: SceneMode = "wide"): Scene {
  const canvas = CANVAS[mode];
  const raws = ATRIUM_NODES.map((facility) => ({ facility, raw: place(facility, mode) }));

  // Anchors are designed inside the canvas, so the drawing is never rescaled:
  // a facility's size on screen is exactly its architectural size.
  const tx = (point: Point): Point => point;
  const tq = (points: Point[]): string => quad(points.map(tx));

  const facilities: PlacedFacility[] = raws.map(({ facility, raw }) => {
    const { a, b, c, d, at, bt, ct, dt } = raw.corners;
    const faces: Face[] = [
      // Left face (y = y1): darkest.
      { shade: "left", points: tq([d, c, ct, dt]) },
      // Right face (x = x1): mid tone.
      { shade: "right", points: tq([b, c, ct, bt]) },
      // Roof: lightest.
      { shade: "top", points: tq([at, bt, ct, dt]) },
    ];
    const plinthFaces: Face[] = [
      { shade: "left", points: tq([raw.plinthLow[3], raw.plinthLow[2], raw.plinthHigh[2], raw.plinthHigh[3]]) },
      { shade: "right", points: tq([raw.plinthLow[1], raw.plinthLow[2], raw.plinthHigh[2], raw.plinthHigh[1]]) },
      { shade: "top", points: tq(raw.plinthHigh) },
    ];
    const box = {
      minX: Math.min(...[raw.bbox.minX, raw.labelAnchor.x - 70]),
      maxX: Math.max(...[raw.bbox.maxX, raw.labelAnchor.x + 70]),
      minY: Math.min(raw.bbox.minY, raw.labelAnchor.y - 16),
      maxY: raw.bbox.maxY,
    };
    return {
      id: facility.id,
      label: facility.label,
      role: facility.role,
      kind: facility.kind,
      accent: facility.accent,
      target: facility.target,
      faces,
      plinth: plinthFaces,
      roof: { a: tx(at), b: tx(bt), c: tx(ct), d: tx(dt) },
      base: { a: tx(a), b: tx(b), c: tx(c), d: tx(d) },
      dims: {
        width: Math.abs(b.x - a.x),
        depth: Math.abs(c.x - b.x),
        height: facility.height,
      },
      anchors: {
        apex: tx(at),
        front: tx({ x: (b.x + c.x) / 2, y: (b.y + c.y) / 2 }),
        left: tx({ x: (c.x + d.x) / 2, y: (c.y + d.y) / 2 }),
        right: tx({ x: (b.x + c.x) / 2, y: (b.y + c.y) / 2 }),
        centre: tx({ x: (a.x + c.x) / 2, y: (a.y + c.y) / 2 }),
        label: tx(raw.labelAnchor),
      },
      bbox: box,
    };
  });

  const byId = new Map(facilities.map((facility) => [facility.id, facility]));

  const edges: PlacedEdge[] = ATRIUM_LINKS.map((edge) => {
    const start = byId.get(edge.from)!.anchors.centre;
    const end = byId.get(edge.to)!.anchors.centre;
    const route = elbowRoute(start, end);
    return {
      id: `${edge.from}-${edge.to}`,
      from: edge.from,
      to: edge.to,
      label: edge.label,
      kind: edge.kind,
      path: route.path,
      arrow: { x: end.x, y: end.y, angle: route.angle },
      mid: route.mid,
      labelAt: null,
    };
  });

  placeEdgeLabels(edges, facilities, canvas);
  return { mode, canvas, facilities, edges };
}

/**
 * Put each connection label where it does not sit on a building or on another
 * label. Candidates walk the horizontal run first (the conductor's clear span),
 * then the drop. If every candidate collides, the label is omitted rather than
 * drawn on top of architecture — the dependency panel still names it.
 */
export function placeEdgeLabels(edges: PlacedEdge[], facilities: PlacedFacility[], canvas: { width: number; height: number }): void {
  const LABEL_W = 78;
  const LABEL_H = 16;
  const obstacles = facilities.map((facility) => ({
    minX: facility.bbox.minX - 6,
    maxX: facility.bbox.maxX + 6,
    minY: facility.bbox.minY - 6,
    maxY: facility.bbox.maxY + 6,
  }));
  const placed: Array<{ minX: number; maxX: number; minY: number; maxY: number }> = [];
  const hits = (box: { minX: number; maxX: number; minY: number; maxY: number }) =>
    obstacles.concat(placed).some((other) => box.minX < other.maxX && box.maxX > other.minX && box.minY < other.maxY && box.maxY > other.minY);

  edges.forEach((edge) => {
    const box = (x: number, y: number) => ({ minX: x - LABEL_W / 2, maxX: x + LABEL_W / 2, minY: y - LABEL_H / 2, maxY: y + LABEL_H / 2 });
    const start = { x: Number(edge.path.split(" ")[1]), y: Number(edge.path.split(" ")[2]) };
    const candidates: Point[] = [
      edge.mid,
      { x: (start.x + edge.mid.x) / 2, y: start.y },
      { x: edge.arrow.x, y: (edge.mid.y + edge.arrow.y) / 2 },
      { x: (start.x + edge.arrow.x) / 2, y: (start.y + edge.arrow.y) / 2 },
    ];
    const inside = (point: Point) => point.x - LABEL_W / 2 >= 2 && point.x + LABEL_W / 2 <= canvas.width - 2 && point.y - LABEL_H / 2 >= 2 && point.y + LABEL_H / 2 <= canvas.height - 2;
    const chosen = candidates.find((point) => inside(point) && !hits(box(point.x, point.y)));
    edge.labelAt = chosen ?? null;
    if (chosen) placed.push(box(chosen.x, chosen.y));
  });
}

/**
 * An arbitrary isometric box drawn at a screen anchor. Used for architectural
 * massing (setbacks, cabins, stacks, pylons) so each facility has a silhouette
 * of its own rather than a decal on an identical slab.
 */
export function screenBox(
  centre: Point,
  width: number,
  depth: number,
  height: number,
  lift = 0,
): { top: string; right: string; left: string; roof: { a: Point; b: Point; c: Point; d: Point }; base: { a: Point; b: Point; c: Point; d: Point } } {
  const corner = (u: number, v: number, z: number): Point => ({
    x: centre.x + (u - v) * ISO.ax,
    y: centre.y + (u + v) * ISO.ay - z,
  });
  const hw = width / 2;
  const hd = depth / 2;
  const a = corner(-hw, -hd, height + lift);
  const b = corner(hw, -hd, height + lift);
  const c = corner(hw, hd, height + lift);
  const d = corner(-hw, hd, height + lift);
  const ab = corner(-hw, -hd, lift);
  const bb = corner(hw, -hd, lift);
  const cb = corner(hw, hd, lift);
  const db = corner(-hw, hd, lift);
  return {
    top: quad([a, b, c, d]),
    right: quad([b, c, cb, bb]),
    left: quad([c, d, db, cb]),
    roof: { a, b, c, d },
    base: { a: ab, b: bb, c: cb, d: db },
  };
}

/**
 * Which way a label should grow from its anchor so it stays inside the map.
 * A chip near the right edge grows leftwards; near the left edge, rightwards.
 */
export function labelAlign(facility: PlacedFacility, scene: Scene): "start" | "center" | "end" {
  const ratio = facility.anchors.label.x / scene.canvas.width;
  if (ratio > 0.82) return "end";
  if (ratio < 0.12) return "start";
  return "center";
}

/** Percentage position for the HTML label layer, from the scene's own anchor. */
export function labelPosition(facility: PlacedFacility, scene: Scene): { left: string; top: string } {
  return {
    left: `${((facility.anchors.label.x / scene.canvas.width) * 100).toFixed(2)}%`,
    top: `${((facility.anchors.label.y / scene.canvas.height) * 100).toFixed(2)}%`,
  };
}

/* ── Status mapping ─────────────────────────────────────────────────────
 *
 * Every badge is derived from a field `/market/overview` really returns (see
 * docs/EXTRA2_ATRIUM_VISUAL_REDESIGN_REPORT.md for the field table). The five
 * failure kinds are kept distinct:
 *
 *   request failed   → `link: "failed"`, neutral tone, one page-level banner
 *   field absent     → text says which measurement is missing
 *   stale data       → tone warn, with the age
 *   exchange closed  → idle, never a fault
 *   explicitly down  → bad, with the backend's own reason
 */

export type Tone = "ok" | "warn" | "bad" | "idle";

export type FacilityStatus = {
  /** Short badge on the building plate. */
  text: string;
  tone: Tone;
  /** One of the enumerated states the design document requires. */
  state:
    | "operational"
    | "running"
    | "processing"
    | "idle"
    | "paused"
    | "blocked"
    | "degraded"
    | "closed"
    | "unavailable"
    | "error";
  live: boolean;
  /** Why the badge says what it says. */
  reason: string;
};

export type Feeds = {
  overview?: any;
  /** True when the overview request failed. */
  failed?: boolean;
  /** True while the very first snapshot is still in flight. */
  awaiting?: boolean;
  /** ms since the snapshot was generated. */
  ageMs?: number;
};

function txt(value: unknown): string {
  return typeof value === "string" && value.trim() ? value.trim() : "";
}

function isNum(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function human(value: unknown): string {
  return txt(value).replace(/[_-]+/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

const NO_LINK: FacilityStatus = {
  text: "No live link",
  tone: "idle",
  state: "unavailable",
  live: false,
  reason: "The status request failed, so no measurement is shown for this facility.",
};

/** First load: nothing has failed yet, so do not claim a failure. */
const READING: FacilityStatus = {
  text: "Reading…",
  tone: "idle",
  state: "processing",
  live: false,
  reason: "The first snapshot is still in flight; nothing is shown until it arrives.",
};

function statusOf(overview: any): any {
  return overview && typeof overview === "object" && overview.status && typeof overview.status === "object"
    ? overview.status
    : null;
}

/** Staleness: the snapshot carries its own timestamp; 5 minutes is the desk's poll. */
export function snapshotAgeMs(overview: any, now = Date.now()): number | null {
  const generated = txt(overview?.generated_at);
  if (!generated) return null;
  const parsed = Date.parse(generated);
  return Number.isFinite(parsed) ? Math.max(0, now - parsed) : null;
}

function computeStatus(facility: Facility, feeds: Feeds): FacilityStatus {
  if (feeds.failed) return NO_LINK;
  const status = statusOf(feeds.overview);
  if (!status) return feeds.awaiting ? READING : NO_LINK;

  switch (facility.id) {
    case "ingest": {
      const session = status.market_session || {};
      const store = status.market_data?.store || {};
      const state = txt(session.state);
      if (!state) {
        return { text: "Session not reported", tone: "idle", state: "unavailable", live: true, reason: "The backend did not report an exchange session state." };
      }
      const closed = ["closed", "weekend", "holiday"].includes(state);
      const live = session.refresh?.live === true;
      const instruments = isNum(store.instruments) ? `${store.instruments.toLocaleString("en-IN")} instruments` : "";
      if (closed) {
        return {
          text: `${human(state)} · closed`,
          tone: "idle",
          state: "closed",
          live: true,
          reason: `${txt(session.label) || "The exchange is closed"}. A closed exchange is not an ingestion fault.`,
        };
      }
      if (!live) {
        return { text: `Open · ${human(session.refresh?.phase) || "polling"}`, tone: "warn", state: "degraded", live: true, reason: txt(session.refresh?.reason) || "The session is open but the feed is on a slow refresh." };
      }
      return { text: `Live · ${instruments || "session open"}`.replace(" ·  ", " · "), tone: "ok", state: "operational", live: true, reason: "The session is open and the feed reports live refresh." };
    }

    case "validate": {
      const health = status.health || {};
      const dependencies = Array.isArray(status.dependencies) ? status.dependencies : [];
      const available = dependencies.filter((dep: any) => dep?.available === true).length;
      const store = status.market_data?.store || {};
      const failures = isNum(status.statistics?.persist_failures) ? status.statistics.persist_failures : null;
      const state = txt(health.state).toLowerCase();
      if (!state) {
        return { text: "Health not reported", tone: "idle", state: "unavailable", live: true, reason: "The backend did not report a health state." };
      }
      const degraded = !["ok", "healthy"].includes(state) || store.ok === false;
      const tone: Tone = degraded ? "warn" : failures ? "warn" : "ok";
      const reasons = Array.isArray(health.reasons) && health.reasons.length ? ` — ${health.reasons[0]}` : "";
      return {
        text: degraded ? human(state) : `Healthy · ${available}/${dependencies.length || 0} deps`,
        tone,
        state: degraded ? "degraded" : "operational",
        live: true,
        reason: `${human(state)}${reasons}${failures ? ` · ${plural(failures, "persistence failure")}` : ""}`,
      };
    }

    case "forecast": {
      const forecasting = status.forecasting || {};
      const models = forecasting.models || {};
      const metrics = forecasting.metrics || {};
      if (txt(forecasting.last_error)) {
        return { text: "Model error", tone: "bad", state: "error", live: true, reason: txt(forecasting.last_error) };
      }
      if (forecasting.initialised === false) {
        return { text: "Not initialised", tone: "warn", state: "idle", live: true, reason: "The forecast engine has not been initialised." };
      }
      const active = isNum(models.active) ? models.active : null;
      const pending = isNum(metrics.pending) ? metrics.pending : null;
      const forecasts = isNum(metrics.forecasts) ? metrics.forecasts : null;
      if (active === null && forecasts === null) {
        return { text: "No model status", tone: "idle", state: "unavailable", live: true, reason: "The forecast catalogue was not included in the status response." };
      }
      const parts = [
        active === null ? "" : `${active} active`,
        forecasts === null ? "" : `${plural(forecasts, "forecast")}`,
      ].filter(Boolean);
      return {
        text: parts.join(" · ") || "No models",
        tone: active ? "ok" : "warn",
        state: active ? "operational" : "idle",
        live: true,
        reason: pending === null ? "Model catalogue read from the status snapshot." : `${plural(pending, "forecast")} awaiting evaluation.`,
      };
    }

    case "risk": {
      const risk = status.risk || {};
      const metrics = risk.metrics || {};
      if (txt(risk.last_error)) {
        return { text: "Gate error", tone: "bad", state: "error", live: true, reason: txt(risk.last_error) };
      }
      const open = isNum(metrics.open_alerts) ? metrics.open_alerts : null;
      if (open === null) {
        return { text: "Alert count not reported", tone: "idle", state: "unavailable", live: true, reason: "The risk metrics block did not include open alerts." };
      }
      const byStatus = metrics.alerts_by_status && typeof metrics.alerts_by_status === "object" ? metrics.alerts_by_status : {};
      const critical = Number(byStatus["open:critical"] || 0);
      const high = Number(byStatus["open:high"] || 0);
      if (open === 0) {
        return { text: "No open alerts", tone: "ok", state: "operational", live: true, reason: "The risk gate reports no open alerts." };
      }
      const severe = critical + high;
      return {
        text: `${plural(open, "open alert")}${severe ? ` · ${critical ? `${critical} critical` : `${high} high`}` : ""}`,
        tone: critical ? "bad" : "warn",
        state: critical ? "blocked" : "degraded",
        live: true,
        reason: "Open risk alerts are listed in Risk Management; the map does not reclassify them.",
      };
    }

    case "portfolio": {
      const portfolio = status.portfolio || {};
      const books = isNum(portfolio.portfolios) ? portfolio.portfolios : isNum(feeds.overview?.summary?.portfolios) ? feeds.overview.summary.portfolios : null;
      if (books === null) {
        return { text: "Book count not reported", tone: "idle", state: "unavailable", live: true, reason: "The portfolio block did not include a book count." };
      }
      if (books === 0) {
        return { text: "No funded book", tone: "idle", state: "idle", live: true, reason: "No portfolio has been funded yet." };
      }
      const positions = isNum(portfolio.open_positions) ? plural(portfolio.open_positions, "position") : "";
      return {
        text: `${plural(books, "book")}${positions ? ` · ${positions}` : ""}`,
        tone: "ok",
        state: "operational",
        live: true,
        reason: "Book and position counts come from the portfolio service.",
      };
    }

    case "paper": {
      const execution = status.execution || {};
      const counts = execution.counts || {};
      const orders = isNum(counts.orders) ? counts.orders : null;
      const fills = isNum(counts.fills) ? counts.fills : null;
      if (orders === null && fills === null) {
        return { text: "No paper activity reported", tone: "idle", state: "unavailable", live: true, reason: "The execution status did not include order or fill counts." };
      }
      const inflight = isNum(counts.inflight_pending) ? counts.inflight_pending : 0;
      if (inflight > 0) {
        return { text: `Processing ${plural(inflight, "order")}`, tone: "warn", state: "processing", live: true, reason: "The execution service reports orders in flight." };
      }
      if (txt(execution.last_error)) {
        return { text: "Execution error", tone: "bad", state: "error", live: true, reason: txt(execution.last_error) };
      }
      return {
        text: `${plural(orders ?? 0, "order")} · ${plural(fills ?? 0, "fill")}`,
        tone: "ok",
        state: "operational",
        live: true,
        reason: execution.paper_only ? "Paper only; no live broker is connected." : "Execution status reported a non-paper configuration.",
      };
    }

    case "autonomy": {
      const autonomy = status.autonomy || {};
      if (autonomy.available === false) {
        return { text: "Not available", tone: "idle", state: "unavailable", live: true, reason: "The autonomy runtime is not available in this configuration." };
      }
      const mode = txt(autonomy.mode).toLowerCase();
      const runtime = txt(autonomy.runtime_state).toLowerCase();
      if (mode === "paused" || runtime === "paused") {
        return { text: "Paused", tone: "warn", state: "paused", live: true, reason: txt(autonomy.last_reason) || "The autonomy loop is paused by the operator." };
      }
      if (txt(autonomy.last_error)) {
        return { text: "Loop error", tone: "bad", state: "error", live: true, reason: txt(autonomy.last_error) };
      }
      const leaseValid = autonomy.lease?.valid === true;
      const cycle = txt(autonomy.active_cycle);
      if (cycle) {
        return { text: "Running a cycle", tone: "warn", state: "running", live: true, reason: `Active cycle ${cycle}.` };
      }
      return {
        text: `${human(runtime) || "Unknown"}${leaseValid ? " · lease held" : ""}`,
        tone: leaseValid ? "ok" : "warn",
        state: leaseValid ? "operational" : "degraded",
        live: true,
        reason: leaseValid ? "The runtime holds a valid lease and is idle between cycles." : "The runtime does not hold a valid lease.",
      };
    }

    case "audit": {
      const audit = feeds.overview?.audit || {};
      const activity = status.activity || {};
      if (audit.available === false) {
        return { text: "Sink unavailable", tone: "warn", state: "unavailable", live: true, reason: txt(audit.last_error) || "The audit logger is not attached." };
      }
      const records = isNum(audit.records) ? audit.records : null;
      const events = isNum(activity.events) ? activity.events : null;
      if (records === null && events === null) {
        return { text: "Trail count not reported", tone: "idle", state: "unavailable", live: true, reason: "The audit block did not include a record count." };
      }
      return {
        text: `${records === null ? "audit" : records.toLocaleString("en-IN")} rows · ${events === null ? "activity" : plural(events, "event")}`,
        tone: "ok",
        state: "operational",
        live: true,
        reason: `Last published event: ${txt(activity.last_event) || "none recorded"}.`,
      };
    }

    default:
      return { text: "Not mapped", tone: "idle", state: "unavailable", live: false, reason: "No status field is mapped for this facility." };
  }
}

/**
 * Facility status, with one cross-cutting rule: a snapshot older than five
 * minutes cannot report anything as healthy. The measurement is real, but it
 * is not current, and the badge says so instead of looking live.
 */
export function facilityStatus(facility: Facility, feeds: Feeds): FacilityStatus {
  const base = computeStatus(facility, feeds);
  const age = feeds.ageMs;
  if (typeof age === "number" && age > 5 * 60_000 && base.tone === "ok") {
    return {
      ...base,
      tone: "warn",
      state: "degraded",
      reason: `The snapshot is ${Math.max(1, Math.round(age / 60_000))} minutes old. ${base.reason}`,
    };
  }
  return base;
}

/** Backwards-compatible badge shape (text/tone/live). */
export function atriumBadge(facility: Facility, feeds: Feeds): { text: string; tone: Tone; live: boolean } {
  const status = facilityStatus(facility, feeds);
  return { text: status.text, tone: status.tone, live: status.live };
}

export function atriumBadges(feeds: Feeds): Record<FacilityId, FacilityStatus> {
  const result = {} as Record<FacilityId, FacilityStatus>;
  ATRIUM_NODES.forEach((facility) => {
    result[facility.id] = facilityStatus(facility, feeds);
  });
  return result;
}

/* ── Measurements for the information panel ───────────────────────────── */

export type Measurement = { label: string; value: string; missing?: boolean };

/** Only fields the backend returned. A missing field is named, not zeroed. */
export function facilityMetrics(facility: Facility, feeds: Feeds): Measurement[] {
  const status = statusOf(feeds.overview) || {};
  const rows: Measurement[] = [];
  const add = (label: string, value: unknown, format?: (value: any) => string) => {
    if (value === null || value === undefined || value === "") {
      rows.push({ label, value: "not reported", missing: true });
      return;
    }
    rows.push({ label, value: format ? format(value) : String(value) });
  };
  const count = (value: unknown) => (isNum(value) ? value.toLocaleString("en-IN") : String(value));

  switch (facility.id) {
    case "ingest": {
      const session = status.market_session || {};
      const store = status.market_data?.store || {};
      add("Session", txt(session.label) || txt(session.state));
      add("Timezone", session.timezone);
      add("Next open", session.next_open, (value) => new Date(String(value)).toLocaleString());
      add("Instruments", store.instruments, count);
      add("Observations", store.observations, count);
      add("Stored bars", store.bars, count);
      add("Providers", Array.isArray(status.market_data?.enabled_providers) ? status.market_data.enabled_providers.length : null);
      break;
    }
    case "validate": {
      const health = status.health || {};
      const store = status.market_data?.store || {};
      const deps = Array.isArray(status.dependencies) ? status.dependencies : [];
      add("Health", human(health.state));
      add("Checked at", health.checked_at, (value) => new Date(String(value)).toLocaleTimeString());
      add("Dependencies available", deps.length ? `${deps.filter((dep: any) => dep?.available).length}/${deps.length}` : null);
      add("Store integrity", store.ok === true ? "intact" : store.ok === false ? "reported failing" : null);
      add("Store error", txt(store.last_error) || null);
      add("Persistence failures", status.statistics?.persist_failures, count);
      break;
    }
    case "forecast": {
      const forecasting = status.forecasting || {};
      const metrics = forecasting.metrics || {};
      const models = forecasting.models || {};
      add("Catalogue", forecasting.model_catalog_version);
      add("Active models", models.active, count);
      add("Validated", models.validated, count);
      add("Experimental", models.experimental, count);
      add("Forecasts", metrics.forecasts, count);
      add("Pending evaluation", metrics.pending, count);
      add("Training runs", metrics.training_runs, count);
      break;
    }
    case "risk": {
      const risk = status.risk || {};
      const metrics = risk.metrics || {};
      add("Policy version", risk.policy_version);
      add("Decisions", metrics.decisions, count);
      add("Open alerts", metrics.open_alerts, count);
      add("Approved", metrics.by_outcome?.approved, count);
      add("Insufficient data", metrics.by_outcome?.insufficient_data, count);
      add("Rejected", metrics.by_outcome?.rejected, count);
      break;
    }
    case "portfolio": {
      const portfolio = status.portfolio || {};
      const books = Array.isArray(feeds.overview?.portfolios?.rows) ? feeds.overview.portfolios.rows : [];
      const value = feeds.overview?.summary?.portfolio_value_inr;
      add("Books", portfolio.portfolios, count);
      add("Open positions", portfolio.open_positions, count);
      add("Valuations", portfolio.valuations, count);
      add("Portfolio value", isNum(Number(value)) || value ? `₹${Number(value).toLocaleString("en-IN")}` : null);
      add("Largest book", books.length ? books[0].name || books[0].portfolio_id : null);
      break;
    }
    case "paper": {
      const execution = status.execution || {};
      const counts = execution.counts || {};
      add("Orders", counts.orders, count);
      add("Fills", counts.fills, count);
      add("In flight", counts.inflight_pending, count);
      add("Reconciliations", counts.reconciliations, count);
      add("Mode", execution.paper_only ? "paper only" : "not paper-only");
      add("Last error", txt(execution.last_error) || null);
      break;
    }
    case "autonomy": {
      const autonomy = status.autonomy || {};
      add("Mode", human(autonomy.mode));
      add("Runtime", human(autonomy.runtime_state));
      add("Lease valid", autonomy.lease?.valid === true ? "yes" : autonomy.lease?.valid === false ? "no" : null);
      add("Lease owner", txt(autonomy.owner_id));
      add("Started", autonomy.started_at, (value) => new Date(String(value)).toLocaleString());
      add("Last reason", txt(autonomy.last_reason));
      add("Operator authorized", autonomy.operator_authorized === true ? "yes" : autonomy.operator_authorized === false ? "no" : null);
      break;
    }
    case "audit": {
      const audit = feeds.overview?.audit || {};
      const activity = status.activity || {};
      const runtime = status.runtime || {};
      add("Audit records", audit.records, count);
      add("Published events", activity.events, count);
      add("Last event", txt(activity.last_event) || null);
      add("Last tick", runtime.last_tick, (value) => new Date(String(value)).toLocaleString());
      add("Retention", audit.retention?.retention_days ? `${audit.retention.retention_days} days` : null);
      add("Sink", txt(audit.sink));
      break;
    }
    default:
      break;
  }
  // Before the first snapshot lands, a measurement has not been *missed*; it
  // has not been asked yet. Saying "not reported" here would be a false alarm.
  if (feeds.awaiting) return rows.map((row) => ({ label: row.label, value: "reading…", missing: false }));
  return rows;
}

/** Warnings relevant to one facility, from the fields that carry reasons. */
export function facilityWarnings(facility: Facility, feeds: Feeds): string[] {
  const status = statusOf(feeds.overview) || {};
  const warnings: string[] = [];
  const push = (value: unknown) => {
    const text = txt(value);
    if (text) warnings.push(text);
  };
  switch (facility.id) {
    case "ingest":
      push(status.market_data?.last_error);
      if (status.market_session?.coverage === false) warnings.push("Holiday coverage is not verified for this session.");
      if (status.market_session?.holiday) warnings.push(`Holiday: ${status.market_session.holiday}`);
      break;
    case "validate":
      if (Array.isArray(status.health?.reasons)) status.health.reasons.forEach(push);
      push(status.market_data?.store?.last_error);
      break;
    case "forecast":
      push(status.forecasting?.last_error);
      push(status.forecasting?.ensemble?.error);
      break;
    case "risk":
      push(status.risk?.last_error);
      break;
    case "portfolio":
      push(status.portfolio?.last_error);
      break;
    case "paper":
      push(status.execution?.last_error);
      if (status.execution?.live_trading === true) warnings.push("The backend reports live trading as enabled.");
      break;
    case "autonomy":
      push(status.autonomy?.last_error);
      if (status.autonomy?.recovery_required === true) warnings.push("The autonomy runtime reports that recovery is required.");
      break;
    case "audit":
      push(feeds.overview?.audit?.last_error);
      break;
    default:
      break;
  }
  return warnings;
}

/** Incoming and outgoing dependencies, for the information panel. */
export function facilityDependencies(facility: Facility): {
  incoming: Array<{ id: FacilityId; label: string; kind: EdgeKind }>;
  outgoing: Array<{ id: FacilityId; label: string; kind: EdgeKind }>;
} {
  const labelOf = (id: FacilityId) => ATRIUM_NODES.find((node) => node.id === id)?.label || id;
  return {
    incoming: ATRIUM_LINKS.filter((edge) => edge.to === facility.id).map((edge) => ({ id: edge.from, label: labelOf(edge.from), kind: edge.kind })),
    outgoing: ATRIUM_LINKS.filter((edge) => edge.from === facility.id).map((edge) => ({ id: edge.to, label: labelOf(edge.to), kind: edge.kind })),
  };
}

/* ── Flow activity ──────────────────────────────────────────────────────
 *
 * A pipeline may only animate when the source subsystem is really working.
 * Everything else is static, so the map can never imply execution that is not
 * happening.
 */

export function edgeIsActive(edge: Edge, feeds: Feeds): boolean {
  if (feeds.failed) return false;
  const status = statusOf(feeds.overview);
  if (!status) return false;
  switch (edge.from) {
    case "ingest":
      return status.market_session?.refresh?.live === true && ["open", "pre_open"].includes(txt(status.market_session?.state));
    case "validate":
      return status.runtime?.task_running === true && status.health?.state !== "degraded";
    case "forecast":
      return isNum(status.forecasting?.metrics?.pending) ? status.forecasting.metrics.pending > 0 : false;
    case "risk":
      return isNum(status.risk?.metrics?.open_alerts) ? status.risk.metrics.open_alerts > 0 : false;
    case "portfolio":
      return isNum(status.portfolio?.open_positions) ? status.portfolio.open_positions > 0 && edge.kind === "control" : false;
    case "paper":
      return isNum(status.execution?.counts?.inflight_pending) ? status.execution.counts.inflight_pending > 0 : false;
    case "autonomy":
      return status.autonomy?.runtime_state === "running" && !txt(status.autonomy?.active_cycle);
    default:
      return false;
  }
}

/** Snapshot of the desk's headline state, for the page's summary strip. */
export function sceneSummary(feeds: Feeds): Measurement[] {
  const status = statusOf(feeds.overview);
  if (feeds.failed) {
    return [
      { label: "Service", value: "no live link", missing: true },
      { label: "Session", value: "not reported", missing: true },
      { label: "Risk", value: "not reported", missing: true },
      { label: "Paper", value: "not reported", missing: true },
    ];
  }
  // A request that has not settled is pending, not a failed link.
  if (feeds.awaiting && !status) {
    return [
      { label: "Service", value: "reading…", missing: false },
      { label: "Session", value: "reading…", missing: false },
      { label: "Risk", value: "reading…", missing: false },
      { label: "Paper", value: "reading…", missing: false },
    ];
  }
  if (!status) {
    return [
      { label: "Service", value: "no live link", missing: true },
      { label: "Session", value: "not reported", missing: true },
      { label: "Risk", value: "not reported", missing: true },
      { label: "Paper", value: "not reported", missing: true },
    ];
  }
  const session = status.market_session || {};
  return [
    { label: "Service", value: human(status.lifecycle) || "unknown" },
    {
      label: "Session",
      value: txt(session.label)
        ? txt(session.label)
            .replace(/^NSE\/BSE\s*/i, "")
            .toLowerCase()
            .replace(/^[a-z]/, (letter) => letter.toUpperCase())
        : "not reported",
    },
    {
      label: "Risk",
      value: isNum(status.risk?.metrics?.open_alerts) ? plural(status.risk.metrics.open_alerts, "open alert") : "not reported",
      missing: !isNum(status.risk?.metrics?.open_alerts),
    },
    {
      label: "Paper",
      value: isNum(status.execution?.counts?.orders) ? `${plural(status.execution.counts.orders, "order")} · ${plural(status.execution.counts.fills ?? 0, "fill")}` : "not reported",
      missing: !isNum(status.execution?.counts?.orders),
    },
  ];
}
