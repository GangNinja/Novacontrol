import { useCallback, useEffect, useId, useMemo, useRef, useState, type CSSProperties } from "react";
import { ArrowUpRight, ChevronDown, Minus, Plus, RefreshCw, RotateCcw } from "lucide-react";
import { useDocumentTitle, useMediaQuery, navigate } from "../hooks";
import { useMarketOverview } from "../marketOverview";
import { timeAgo } from "../lib";
import "./atrium.css";
import {
  ATRIUM_LINKS,
  ATRIUM_NODES,
  atriumBadges,
  ISO,
  buildScene,
  edgeIsActive,
  facilityDependencies,
  facilityMetrics,
  facilityWarnings,
  labelAlign,
  labelPosition,
  sceneSummary,
  screenBox,
  snapshotAgeMs,
  type Edge,
  type Facility,
  type FacilityId,
  type Feeds,
  type PlacedEdge,
  type PlacedFacility,
  type Point,
  type Scene,
} from "./layout";

/* ── Small geometry helpers for the architectural details ─────────────── */

const lerp = (a: Point, b: Point, t: number): Point => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
const points = (list: Point[]): string => list.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
const roofCentre = (f: PlacedFacility): Point => {
  const { a, b, c, d } = f.roof;
  return { x: (a.x + b.x + c.x + d.x) / 4, y: (a.y + b.y + c.y + d.y) / 4 };
};
const baseCentre = (f: PlacedFacility): Point => {
  const { a, b, c, d } = f.base;
  return { x: (a.x + b.x + c.x + d.x) / 4, y: (a.y + b.y + c.y + d.y) / 4 };
};
const edgeOf = (id: string): Edge => ATRIUM_LINKS.find((link) => `${link.from}-${link.to}` === id) ?? ATRIUM_LINKS[0];

/* ── Architectural signatures ─────────────────────────────────────────── */

/** One extra isometric volume: an annex, a cabin, a crown, a pylon, a crate. */
function Mass({ c, w, d, h, lift = 0 }: { c: Point; w: number; d: number; h: number; lift?: number }) {
  const box = screenBox(c, w, d, h, lift);
  return (
    <g className="a-mass">
      <polygon className="a-face a-mass-left" points={box.left} />
      <polygon className="a-face a-mass-right" points={box.right} />
      <polygon className="a-face a-mass-top" points={box.top} />
    </g>
  );
}

/**
 * Each facility gets a different building: different massing, different roof
 * line, different detail and a different accent. Nothing here carries text —
 * at phone widths SVG text is illegible, so all type lives in the HTML layer.
 * Nothing protrudes more than ~26px above the roof, which is what keeps the
 * label clearance in `layout.ts` honest.
 */
function Detail({ facility }: { facility: PlacedFacility }) {
  const top = roofCentre(facility);
  const base = baseCentre(facility);
  const height = facility.dims.height;
  const accent = `var(--a-${facility.accent})`;
  const shift = (u: number, v: number): Point => ({ x: base.x + (u - v) * ISO.ax, y: base.y + (u + v) * ISO.ay });
  const rightMid = lerp(lerp(facility.base.b, facility.base.c, 0.5), lerp(facility.roof.b, facility.roof.c, 0.5), 0.5);
  const leftMid = lerp(lerp(facility.base.c, facility.base.d, 0.5), lerp(facility.roof.c, facility.roof.d, 0.5), 0.5);

  switch (facility.kind) {
    case "station": {
      // Ingestion: a low hall with a signals cabin and a short mast.
      const cabin = shift(0.16, -0.18);
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={cabin} w={0.6} d={0.48} h={18} lift={height} />
          <line x1={top.x} y1={top.y} x2={top.x} y2={top.y - 24} stroke={accent} strokeWidth={1.5} opacity={0.8} />
          <circle cx={top.x} cy={top.y - 26} r={2.4} fill={accent} className="atrium-beacon" />
          <ellipse cx={lerp(facility.roof.a, facility.roof.d, 0.3).x} cy={lerp(facility.roof.a, facility.roof.d, 0.3).y - 5} rx={8} ry={3.4} fill="rgba(6,18,30,0.92)" stroke={accent} strokeWidth={1} transform={`rotate(-22 ${lerp(facility.roof.a, facility.roof.d, 0.3).x} ${lerp(facility.roof.a, facility.roof.d, 0.3).y - 5})`} />
          <polygon points={points([lerp(facility.base.b, facility.base.c, 0.16), lerp(facility.base.b, facility.base.c, 0.46), lerp(facility.roof.b, facility.roof.c, 0.46), lerp(facility.roof.b, facility.roof.c, 0.16)])} fill="rgba(4,12,20,0.5)" stroke={accent} strokeOpacity={0.32} strokeWidth={0.8} />
        </g>
      );
    }
    case "plant":
      // Validation: sawtooth shop floor, two scrubber stacks, an outfeed line.
      return (
        <g className="atrium-detail" pointerEvents="none">
          {[0.28, 0.52, 0.76].map((t, index) => {
            const p0 = lerp(facility.roof.a, facility.roof.b, t - 0.1);
            const p1 = lerp(facility.roof.a, facility.roof.b, t + 0.1);
            return <polygon key={index} points={points([p0, p1, { x: (p0.x + p1.x) / 2, y: Math.min(p0.y, p1.y) - 9 }])} fill="rgba(11,31,47,0.96)" stroke={accent} strokeOpacity={0.4} strokeWidth={0.9} />;
          })}
          <Mass c={shift(-0.34, -0.22)} w={0.18} d={0.18} h={24} lift={height} />
          <Mass c={shift(0.3, -0.26)} w={0.16} d={0.16} h={18} lift={height} />
          <line x1={rightMid.x} y1={rightMid.y + 6} x2={rightMid.x + 22} y2={rightMid.y + 16} stroke={accent} strokeWidth={1.5} opacity={0.45} />
          <circle cx={rightMid.x + 22} cy={rightMid.y + 16} r={2} fill={accent} opacity={0.85} />
        </g>
      );
    case "tower":
      // Forecast: a tall shaft, a crown volume, a spire and model bays.
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={shift(0, 0)} w={0.62} d={0.62} h={18} lift={height} />
          <line x1={top.x} y1={top.y - 18} x2={top.x} y2={top.y - 26} stroke={accent} strokeWidth={1.5} />
          <circle cx={top.x} cy={top.y - 27} r={2.2} fill={accent} className="atrium-beacon" />
          {[0.22, 0.46, 0.7].map((t, index) => {
            const p = lerp(facility.roof.a, facility.roof.d, t);
            return <line key={index} x1={p.x} y1={p.y + 4} x2={leftMid.x + (p.x - leftMid.x) * 0.16} y2={p.y + 10} stroke={accent} strokeOpacity={0.3} strokeWidth={1.1} />;
          })}
        </g>
      );
    case "gate": {
      // Risk: a checkpoint — two pylons, a lintel, a barrier across the road.
      const left = shift(-0.52, 0.34);
      const right = shift(0.52, 0.34);
      const leftTop = { x: left.x, y: left.y - 52 };
      const rightTop = { x: right.x, y: right.y - 52 };
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={left} w={0.16} d={0.16} h={52} />
          <Mass c={right} w={0.16} d={0.16} h={52} />
          <line x1={leftTop.x} y1={leftTop.y} x2={rightTop.x} y2={rightTop.y} stroke="rgba(8,20,32,0.95)" strokeWidth={5} strokeLinecap="round" />
          <line x1={leftTop.x} y1={leftTop.y} x2={rightTop.x} y2={rightTop.y} stroke={accent} strokeWidth={1.6} strokeOpacity={0.7} />
          <line x1={base.x - 6} y1={base.y + 4} x2={base.x + 32} y2={base.y - 8} stroke={accent} strokeWidth={2.2} strokeOpacity={0.5} strokeDasharray="6 4" />
          <line x1={base.x - 6} y1={base.y + 4} x2={base.x - 6} y2={base.y - 14} stroke="rgba(8,20,32,0.95)" strokeWidth={3.4} strokeLinecap="round" />
        </g>
      );
    }
    case "vault":
      // Portfolio books: a heavy low vault with a roof deck and a real door.
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={shift(0, 0)} w={0.94} d={0.82} h={14} lift={height} />
          <circle cx={rightMid.x} cy={rightMid.y} r={14} fill="rgba(6,20,32,0.96)" stroke={accent} strokeOpacity={0.6} strokeWidth={1.5} />
          <circle cx={rightMid.x} cy={rightMid.y} r={9} fill="none" stroke={accent} strokeOpacity={0.4} strokeWidth={1} />
          <line x1={rightMid.x} y1={rightMid.y - 5} x2={rightMid.x} y2={rightMid.y + 5} stroke={accent} strokeWidth={2.6} strokeOpacity={0.9} strokeLinecap="round" />
          <line x1={lerp(leftMid, rightMid, 0.12).x} y1={lerp(leftMid, rightMid, 0.12).y + 3} x2={lerp(leftMid, rightMid, 0.12).x + 6} y2={lerp(leftMid, rightMid, 0.12).y + 5} stroke={accent} strokeOpacity={0.3} strokeWidth={1.1} />
        </g>
      );
    case "factory":
      // Paper lifecycle: a pitched-roof plant with a stack and outbound crates.
      return (
        <g className="atrium-detail" pointerEvents="none">
          <polygon points={points([lerp(facility.roof.a, facility.roof.d, 0.5), lerp(facility.roof.b, facility.roof.c, 0.5), { x: top.x, y: top.y - 18 }])} fill="rgba(13,36,54,0.96)" stroke={accent} strokeOpacity={0.42} strokeWidth={0.9} />
          <Mass c={shift(-0.36, -0.24)} w={0.15} d={0.15} h={24} lift={height} />
          <Mass c={shift(0.62, 0.42)} w={0.22} d={0.2} h={10} />
          <Mass c={shift(0.66, 0.5)} w={0.2} d={0.18} h={16} />
          <line x1={lerp(facility.base.b, facility.base.c, 0.3).x} y1={lerp(facility.base.b, facility.base.c, 0.3).y} x2={lerp(facility.base.b, facility.base.c, 0.3).x + 10} y2={lerp(facility.base.b, facility.base.c, 0.3).y + 6} stroke={accent} strokeOpacity={0.45} strokeWidth={1.4} />
        </g>
      );
    case "control":
      // Autonomy: a rotunda under a dome, on a ring deck, with a dish.
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={shift(0, 0)} w={0.86} d={0.86} h={14} lift={height} />
          <path d={`M ${top.x - 17} ${top.y - 14} A 17 15 0 0 1 ${top.x + 17} ${top.y - 14} Z`} fill="rgba(14,40,60,0.96)" stroke={accent} strokeOpacity={0.6} strokeWidth={1.1} />
          <circle cx={top.x} cy={top.y - 24} r={2.2} fill={accent} className="atrium-beacon" />
          <line x1={facility.roof.b.x} y1={facility.roof.b.y - 8} x2={facility.roof.b.x + 10} y2={facility.roof.b.y - 22} stroke={accent} strokeWidth={1.6} />
          <ellipse cx={facility.roof.b.x + 10} cy={facility.roof.b.y - 24} rx={7} ry={3.2} fill="rgba(6,18,30,0.92)" stroke={accent} strokeWidth={1} transform={`rotate(-24 ${facility.roof.b.x + 10} ${facility.roof.b.y - 24})`} />
          <ellipse cx={base.x} cy={base.y + 3} rx={40} ry={18} fill="none" stroke={accent} strokeOpacity={0.24} strokeWidth={1} strokeDasharray="3 6" />
        </g>
      );
    case "archive":
      // Audit: a long record hall with stacked slabs and fins.
      return (
        <g className="atrium-detail" pointerEvents="none">
          <Mass c={shift(0, 0)} w={1.0} d={0.7} h={10} lift={height} />
          <Mass c={shift(-0.22, -0.06)} w={0.44} d={0.44} h={18} lift={height + 10} />
          {[0.3, 0.5, 0.7].map((t, index) => {
            const p = lerp(facility.roof.a, facility.roof.b, t);
            return <line key={index} x1={p.x} y1={p.y - 4} x2={p.x} y2={p.y + 10} stroke={accent} strokeOpacity={0.45} strokeWidth={1.6} />;
          })}
          <path d={`M ${facility.base.c.x} ${facility.base.c.y - 10} L ${facility.roof.c.x} ${facility.roof.c.y - 2}`} stroke={accent} strokeOpacity={0.35} strokeWidth={2} />
          <line x1={leftMid.x - 2} y1={leftMid.y} x2={leftMid.x + 18} y2={leftMid.y + 9} stroke={accent} strokeOpacity={0.26} strokeWidth={1.1} strokeDasharray="4 4" />
        </g>
      );
    default:
      return null;
  }
}

/* ── Façade and site detail ───────────────────────────────────────────── */

function facadePoint(lowA: Point, lowB: Point, highA: Point, highB: Point, u: number, v: number): Point {
  return lerp(lerp(lowA, lowB, u), lerp(highA, highB, u), v);
}

/**
 * Floor bands, mullions, lit windows and a roof edge on the two visible faces.
 * These are geometry, not data: they never change with a measurement and carry
 * no text. They exist so the boxes read as buildings rather than flat blocks.
 */
function Facade({ facility }: { facility: PlacedFacility }) {
  const { base, roof } = facility;
  const faces = [
    { key: "right", lowA: base.b, lowB: base.c, highA: roof.b, highB: roof.c, floors: [0.26, 0.5, 0.74] },
    { key: "left", lowA: base.c, lowB: base.d, highA: roof.c, highB: roof.d, floors: [0.38, 0.64] },
  ];
  return (
    <g className="atrium-facade" pointerEvents="none" aria-hidden="true">
      <polygon className="a-roof-edge" points={points([roof.a, roof.b, roof.c, roof.d])} fill="none" />
      {faces.map((face) => (
        <g key={face.key} data-face={face.key}>
          {face.floors.map((v) => {
            const from = facadePoint(face.lowA, face.lowB, face.highA, face.highB, 0, v);
            const to = facadePoint(face.lowA, face.lowB, face.highA, face.highB, 1, v);
            return <line key={`floor-${v}`} className="a-facade-line" x1={from.x} y1={from.y} x2={to.x} y2={to.y} />;
          })}
          {[0.28, 0.5, 0.72].map((u) => {
            const from = facadePoint(face.lowA, face.lowB, face.highA, face.highB, u, 0);
            const to = facadePoint(face.lowA, face.lowB, face.highA, face.highB, u, 1);
            return <line key={`mullion-${u}`} className="a-facade-mullion" x1={from.x} y1={from.y} x2={to.x} y2={to.y} />;
          })}
          {face.key === "right" &&
            [[0.37, 0.35], [0.6, 0.35], [0.37, 0.62], [0.6, 0.62]].map(([u, v]) => {
              const quad = [
                facadePoint(face.lowA, face.lowB, face.highA, face.highB, u - 0.045, v - 0.05),
                facadePoint(face.lowA, face.lowB, face.highA, face.highB, u + 0.045, v - 0.05),
                facadePoint(face.lowA, face.lowB, face.highA, face.highB, u + 0.045, v + 0.05),
                facadePoint(face.lowA, face.lowB, face.highA, face.highB, u - 0.045, v + 0.05),
              ];
              return <polygon key={`window-${u}-${v}`} className="a-window" points={points(quad)} />;
            })}
        </g>
      ))}
    </g>
  );
}

/**
 * The site around a building: a lit apron, a service tree or two, a bollard
 * and a small equipment crate. Deterministic and purely architectural; the
 * number of trees says nothing about the facility's state.
 */
function Site({ facility }: { facility: PlacedFacility }) {
  const base = baseCentre(facility);
  const w = facility.dims.width;
  const accent = `var(--a-${facility.accent})`;
  const pad = screenBox(base, facility.dims.width / ISO.ax + 0.72, facility.dims.depth / ISO.ax + 0.72, 0);
  const tree = (dx: number, dy: number, scale: number) => (
    <g className="a-tree" transform={`translate(${(base.x + dx).toFixed(1)} ${(base.y + dy).toFixed(1)}) scale(${scale})`}>
      <line className="a-tree-trunk" x1="0" y1="0" x2="0" y2="-11" />
      <ellipse className="a-tree-crown" cx="0" cy="-14" rx="5" ry="6.5" />
      <ellipse className="a-tree-crown" cx="0" cy="-9" rx="3.8" ry="4.6" />
    </g>
  );
  return (
    <g className="atrium-site" pointerEvents="none" aria-hidden="true">
      <polygon className="a-site-pad" points={pad.top} fill={accent} />
      <ellipse className="a-site-ring" cx={base.x} cy={base.y + 3} rx={w * 0.72} ry={w * 0.3} stroke={accent} />
      {tree(-w * 0.62, w * 0.18, 0.9)}
      {tree(w * 0.65, w * 0.24, 0.78)}
      {tree(w * 0.52, -w * 0.2, 0.62)}
      <line className="a-site-pole" x1={base.x - w * 0.74} y1={base.y - 1} x2={base.x - w * 0.74} y2={base.y - 15} stroke={accent} />
      <circle className="a-site-lamp" cx={base.x - w * 0.74} cy={base.y - 16} r="1.9" fill={accent} />
      <Mass c={{ x: base.x + w * 0.38, y: base.y + w * 0.5 }} w={0.22} d={0.18} h={7} />
    </g>
  );
}

/* ── The map ──────────────────────────────────────────────────────────── */

function IsoMap({
  scene,
  statuses,
  feeds,
  selected,
  hovered,
  onHover,
  onSelect,
  onOpen,
  reducedMotion,
  zoom,
}: {
  scene: Scene;
  statuses: Record<FacilityId, { text: string; tone: string; state: string; live: boolean; reason: string }>;
  feeds: Feeds;
  selected: FacilityId | null;
  hovered: FacilityId | null;
  onHover: (id: FacilityId | null) => void;
  onSelect: (id: FacilityId | null) => void;
  onOpen: (id: FacilityId) => void;
  reducedMotion: boolean;
  zoom: number;
}) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const grid = useMemo(() => {
    const lines: Array<[Point, Point]> = [];
    const { width, height } = scene.canvas;
    const span = Math.max(width, height);
    const step = scene.mode === "wide" ? 74 : 62;
    for (let i = -span; i <= span; i += step) {
      lines.push([
        { x: width / 2 + i, y: height / 2 - i / 2 - span / 2 },
        { x: width / 2 + i, y: height / 2 - i / 2 + span / 2 },
      ]);
      lines.push([
        { x: width / 2 + i, y: height / 2 + i / 2 - span / 2 },
        { x: width / 2 + i, y: height / 2 + i / 2 + span / 2 },
      ]);
    }
    return lines;
  }, [scene]);

  const highlighted = hovered ?? selected;
  const mapRef = useRef<HTMLDivElement>(null);

  // Zoom enlarges the scene inside a scrolling map, so a building that moves
  // past the edge can still be reached instead of becoming invisible.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.scrollLeft = (map.scrollWidth - map.clientWidth) / 2;
    map.scrollTop = (map.scrollHeight - map.clientHeight) / 2;
  }, [zoom]);

  return (
    <div className="atrium2-map" ref={mapRef} data-mode={scene.mode} data-zoom={zoom} style={{ "--zoom": zoom } as CSSProperties}>
      <div className="atrium2-scene">
        <svg
          className="atrium2-svg"
          viewBox={`0 0 ${scene.canvas.width} ${scene.canvas.height}`}
          preserveAspectRatio="xMidYMid meet"
          role="group"
          aria-label="Isometric map of the NovaMarket infrastructure. Eight facilities and nine dependencies."
        >
          <defs>
            <radialGradient id={`${uid}-glow`} cx="50%" cy="48%" r="58%">
              <stop offset="0%" stopColor="rgba(85,214,194,0.16)" />
              <stop offset="55%" stopColor="rgba(40,92,140,0.10)" />
              <stop offset="100%" stopColor="rgba(3,10,18,0)" />
            </radialGradient>
            <linearGradient id={`${uid}-floor`} x1="0" y1="0" x2="0.6" y2="1">
              <stop offset="0%" stopColor="#0b1a2a" />
              <stop offset="100%" stopColor="#050d17" />
            </linearGradient>
            <marker id={`${uid}-arrow`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor" />
            </marker>
            <clipPath id={`${uid}-clip`}>
              <rect x="0" y="0" width={scene.canvas.width} height={scene.canvas.height} rx="18" />
            </clipPath>
          </defs>

          <g clipPath={`url(#${uid}-clip)`}>
            <rect x="0" y="0" width={scene.canvas.width} height={scene.canvas.height} fill="url(#${uid}-glow)" />
            <g className="atrium2-floor">
              <polygon
                id="atrium-floor"
                points={points([
                  { x: scene.canvas.width / 2, y: 34 },
                  { x: scene.canvas.width + 120, y: 34 + (scene.canvas.width / 2) * 0.5 },
                  { x: scene.canvas.width / 2, y: 34 + scene.canvas.width * 0.5 },
                  { x: -120, y: 34 + (scene.canvas.width / 2) * 0.5 },
                ])}
                fill={`url(#${uid}-floor)`}
                stroke="rgba(120,170,210,0.10)"
              />
              {grid.map((line, index) => (
                <line key={index} x1={line[0].x} y1={line[0].y} x2={line[1].x} y2={line[1].y} stroke="rgba(110,160,200,0.055)" strokeWidth="1" />
              ))}
              {[0.94, 0.88, 0.82].map((scale, index) => {
                const cx = scene.canvas.width / 2;
                const cy = 34 + scene.canvas.height / 2;
                const corners = [
                  { x: cx, y: 34 },
                  { x: scene.canvas.width + 120, y: 34 + (scene.canvas.width / 2) * 0.5 },
                  { x: cx, y: 34 + scene.canvas.width * 0.5 },
                  { x: -120, y: 34 + (scene.canvas.width / 2) * 0.5 },
                ].map((point) => ({ x: cx + (point.x - cx) * scale, y: cy + (point.y - cy) * scale }));
                return <polygon key={`contour-${index}`} className="a-ground-contour" points={points(corners)} />;
              })}
              <path
                className="a-ground-spine"
                d={`M 34 ${scene.canvas.height - 54} L ${scene.canvas.width / 2} ${scene.canvas.height - 20} L ${scene.canvas.width - 34} ${scene.canvas.height - 54}`}
              />
            </g>

            {/* Pipelines sit under the buildings: they are infrastructure, not decoration. */}
            <g className="atrium2-pipes">
              {scene.edges.map((edge) => {
                const link = edgeOf(edge.id);
                const active = !reducedMotion && edgeIsActive(link, feeds);
                const dim = highlighted !== null && highlighted !== edge.from && highlighted !== edge.to;
                const end = edge.arrow;
                const rad = (end.angle * Math.PI) / 180;
                const arrowAt = { x: end.x - Math.cos(rad) * 16, y: end.y - Math.sin(rad) * 16 };
                return (
                  <g
                    key={edge.id}
                    className="atrium2-pipe"
                    data-kind={edge.kind}
                    data-active={active ? "true" : "false"}
                    data-dim={dim ? "true" : "false"}
                  >
                    <path className="a-halo" d={edge.path} />
                    <path className="a-line" d={edge.path} markerEnd={`url(#${uid}-arrow)`} />
                    {active && <path className="a-flow" d={edge.path} />}
                    <circle className="a-port" cx={edge.path.startsWith("M ") ? Number(edge.path.split(" ")[1]) : 0} cy={edge.path.startsWith("M ") ? Number(edge.path.split(" ")[2]) : 0} r="3.2" />
                    <polygon className="a-head" points="0,0 -9,-4.5 -9,4.5" transform={`translate(${arrowAt.x.toFixed(1)},${arrowAt.y.toFixed(1)}) rotate(${end.angle.toFixed(0)})`} />
                  </g>
                );
              })}
            </g>

            {scene.facilities.map((facility) => {
              const status = statuses[facility.id];
              const isSelected = selected === facility.id;
              const isHovered = hovered === facility.id;
              const dim = highlighted !== null && highlighted !== facility.id && !scene.edges.some((edge) => (edge.from === highlighted || edge.to === highlighted) && (edge.from === facility.id || edge.to === facility.id));
              return (
                <g
                  key={facility.id}
                  className={`atrium2-facility ${isSelected ? "is-selected" : ""} ${isHovered ? "is-hovered" : ""}`}
                  data-accent={facility.accent}
                  data-tone={status.tone}
                  data-state={status.state}
                  data-dim={dim ? "true" : "false"}
                  tabIndex={0}
                  role="button"
                  aria-pressed={isSelected}
                  aria-label={`${facility.label}. ${status.text}. Select for details, Enter to open the workspace.`}
                  onMouseEnter={() => onHover(facility.id)}
                  onMouseLeave={() => onHover(null)}
                  onFocus={(event) => {
                    onHover(facility.id);
                    // Keyboard focus previews the facility; a pointer's focus must
                    // not pre-select it, or the click that follows would open the
                    // workspace instead of showing the panel.
                    if (event.currentTarget.matches(":focus-visible")) onSelect(facility.id);
                  }}
                  onBlur={() => onHover(null)}
                  onClick={() => (isSelected ? onOpen(facility.id) : onSelect(facility.id))}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onOpen(facility.id);
                    }
                    if (event.key === "Escape") onSelect(null);
                  }}
                >
                  <Site facility={facility} />
                  <ellipse
                    className="a-shadow"
                    cx={baseCentre(facility).x + 12}
                    cy={baseCentre(facility).y + 12}
                    rx={facility.dims.width * 0.62 + 16}
                    ry={facility.dims.width * 0.26 + 7}
                  />
                  {facility.plinth.map((face, index) => (
                    <polygon key={`p${index}`} className={`a-face a-plinth-${face.shade}`} points={face.points} />
                  ))}
                  {facility.faces.map((face, index) => (
                    <polygon key={`f${index}`} className={`a-face a-${face.shade}`} points={face.points} />
                  ))}
                  <Facade facility={facility} />
                  <Detail facility={facility} />
                  <circle className="a-status" cx={facility.anchors.centre.x} cy={facility.roof.a.y - 2} r="3.6" data-tone={status.tone} />
                  {isSelected && (
                    <polygon
                      className="a-selection"
                      points={points([
                        { x: facility.anchors.centre.x, y: facility.bbox.minY - 2 },
                        { x: facility.bbox.maxX + 4, y: facility.anchors.centre.y },
                        { x: facility.anchors.centre.x, y: facility.bbox.maxY + 4 },
                        { x: facility.bbox.minX - 4, y: facility.anchors.centre.y },
                      ])}
                    />
                  )}
                  {/* Hit area: the whole building footprint, comfortable on touch. */}
                  <rect
                    className="a-hit"
                    x={facility.bbox.minX}
                    y={facility.bbox.minY}
                    width={Math.max(48, Math.min(200, facility.bbox.maxX - facility.bbox.minX))}
                    height={Math.max(48, facility.bbox.maxY - facility.bbox.minY)}
                    rx={10}
                  />
                </g>
              );
            })}
          </g>
        </svg>

        <div className="atrium2-labels">
          {scene.facilities.map((facility) => {
            const status = statuses[facility.id];
            const position = labelPosition(facility, scene);
            return (
              <span
                key={facility.id}
                aria-hidden="true"
                className={`atrium2-label ${selected === facility.id ? "is-selected" : ""}`}
                data-tone={status.tone}
                data-accent={facility.accent}
                data-align={labelAlign(facility, scene)}
                style={{ ["--lx" as string]: position.left, ["--ly" as string]: position.top }}
              >
                <span className="atrium2-label-head">
                  <span className="atrium2-label-dot" data-tone={status.tone} />
                  <span className="atrium2-label-name">{facility.label}</span>
                </span>
                <span className="atrium2-label-status">{status.text}</span>
              </span>
            );
          })}
        </div>

      </div>
    </div>
  );
}

/* ── The page ─────────────────────────────────────────────────────────── */

export function AtriumPage() {
  useDocumentTitle("Atrium");
  const overview = useMarketOverview();
  const tall = useMediaQuery("(max-width: 700px)");
  const reducedMotion = useMediaQuery("(prefers-reduced-motion: reduce)");
  const scene = useMemo(() => buildScene(tall ? "tall" : "wide"), [tall]);
  const [selected, setSelected] = useState<FacilityId | null>(null);
  const [hovered, setHovered] = useState<FacilityId | null>(null);
  const [zoom, setZoom] = useState(1);
  const [now, setNow] = useState(() => Date.now());
  // A failed link stays failed until a snapshot actually arrives, so a retry
  // in flight cannot disguise the outage as a fresh load.
  const [settled, setSettled] = useState(false);
  const [hadFailure, setHadFailure] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!overview.loading) setSettled(true);
  }, [overview.loading]);

  useEffect(() => {
    if (overview.data) setHadFailure(false);
    else if (overview.error) setHadFailure(true);
  }, [overview.data, overview.error]);

  const feeds = useMemo<Feeds>(() => {
    const data = overview.data ?? undefined;
    return {
      overview: data,
      failed: (hadFailure || Boolean(overview.error)) && !data,
      awaiting: !settled && !data,
      ageMs: data ? snapshotAgeMs(data, now) ?? undefined : undefined,
    };
  }, [overview.data, overview.error, now, settled, hadFailure]);

  const statuses = useMemo(() => atriumBadges(feeds), [feeds]);
  const summary = useMemo(() => sceneSummary(feeds), [feeds]);
  const loading = overview.loading && !overview.data;
  // The skeleton belongs to the first load only; during a retry after a failure
  // the map stays on screen instead of flashing back to a loading placeholder.
  const showSkeleton = loading && !settled;
  const stale = Boolean(overview.error && overview.data);
  const selectedNode: Facility | null = selected ? ATRIUM_NODES.find((node) => node.id === selected) ?? null : null;
  const metrics = selectedNode ? facilityMetrics(selectedNode, feeds) : [];
  const warnings = selectedNode ? facilityWarnings(selectedNode, feeds) : [];
  const dependencies = selectedNode ? facilityDependencies(selectedNode) : null;
  const openWorkspace = useCallback((id: FacilityId) => {
    const node = ATRIUM_NODES.find((item) => item.id === id);
    if (node) navigate(node.target);
  }, []);

  const dataAge = feeds.ageMs ?? null;
  const staleAge = dataAge !== null && dataAge > 5 * 60_000;
  const hoveredNode = hovered ? ATRIUM_NODES.find((node) => node.id === hovered) ?? null : null;
  const hoveredLinks = hovered ? ATRIUM_LINKS.filter((link) => link.from === hovered || link.to === hovered) : [];
  const labelFor = (id: FacilityId) => ATRIUM_NODES.find((node) => node.id === id)?.label || id;
  const headerTones = [statuses.validate.tone, overview.data?.status?.market_session?.state === "open" ? "ok" : "idle", statuses.risk.tone, statuses.paper.tone];

  return (
    <div className="atrium2">
      <header className="atrium2-head">
        <div className="atrium2-title">
          <span className="atrium2-eyebrow">Overview / Atrium</span>
          <h1>NovaMarket Infrastructure</h1>
          <p>An interactive map of the market intelligence and paper-trading system.</p>
        </div>
        <div className="atrium2-head-side">
          <dl className="atrium2-summary">
            {summary.map((item, index) => (
              <div key={item.label} data-missing={item.missing ? "true" : "false"} data-tone={headerTones[index] || "idle"}>
                <dt>
                  <i aria-hidden="true" />
                  {item.label}
                </dt>
                <dd>{item.value}</dd>
              </div>
            ))}
          </dl>
          <div className="atrium2-head-actions">
            <span className="atrium2-sync" data-warn={stale || staleAge ? "true" : "false"}>
              {loading ? "reading snapshot…" : dataAge !== null ? `snapshot ${timeAgo(overview.data?.generated_at)}` : overview.error ? "no snapshot" : "syncing"}
            </span>
            <button type="button" className="atrium2-icon" onClick={() => overview.refresh()} aria-label="Refresh the infrastructure snapshot">
              <RefreshCw size={14} className={overview.refreshing ? "spin" : undefined} />
            </button>
          </div>
        </div>
      </header>

      {(feeds.failed || stale) && (
        <div className="atrium2-banner" role="status">
          <div>
            <strong>{feeds.failed ? "Live link down." : "Showing the last snapshot."}</strong>{" "}
            {feeds.failed
              ? "The map keeps its structure and every building still opens its real workspace, but no measurement is shown."
              : `The latest refresh failed, so these values are ${dataAge !== null ? `${Math.round(dataAge / 1000)}s old` : "not current"}.`}
          </div>
          <span className="atrium2-banner-detail">{overview.error?.detail || "Unknown transport error"}</span>
        </div>
      )}

      <div className="atrium2-body">
        <section className="atrium2-mapcard" aria-busy={loading}>
          <div className="atrium2-toolbar">
            <div className="atrium2-legend">
              <span data-kind="data">Data flow</span>
              <span data-kind="control">Control</span>
              <span className="atrium2-count">
                {ATRIUM_NODES.length} facilities · {ATRIUM_LINKS.length} dependencies
              </span>
            </div>
            <div className="atrium2-zoom" role="group" aria-label="Map zoom">
              <button type="button" onClick={() => setZoom((value) => Math.max(0.75, Number((value - 0.15).toFixed(2))))} aria-label="Zoom out">
                <Minus size={13} />
              </button>
              <span aria-live="polite">{Math.round(zoom * 100)}%</span>
              <button type="button" onClick={() => setZoom((value) => Math.min(1.6, Number((value + 0.15).toFixed(2))))} aria-label="Zoom in">
                <Plus size={13} />
              </button>
              <button type="button" onClick={() => setZoom(1)} aria-label="Reset zoom">
                <RotateCcw size={13} />
              </button>
            </div>
          </div>

          {showSkeleton ? (
            <div className="atrium2-skeleton" aria-hidden="true">
              <span />
              <span />
              <span />
              <span />
            </div>
          ) : null}

          <IsoMap
            scene={scene}
            statuses={statuses}
            feeds={feeds}
            selected={selected}
            hovered={hovered}
            onHover={setHovered}
            onSelect={setSelected}
            onOpen={openWorkspace}
            reducedMotion={reducedMotion}
            zoom={zoom}
          />

          <div className={`atrium2-connect-strip ${hoveredNode ? "is-active" : ""}`} aria-live="polite" aria-atomic="true">
            <span className="atrium2-connect-kicker">{hoveredNode ? `${hoveredNode.label} connections` : "Dependency trace"}</span>
            <div className="atrium2-connect-links">
              {hoveredLinks.length === 0 ? (
                <span className="atrium2-connect-idle">
                  Hover a building to trace its incoming and outgoing pipelines; select it for the full panel.
                </span>
              ) : (
                hoveredLinks.map((link) => (
                  <span key={`${link.from}-${link.to}`} className="atrium2-connect-link" data-kind={link.kind}>
                    <b>{labelFor(link.from)}</b>
                    <em>{link.label}</em>
                    <span aria-hidden="true">→</span>
                    <b>{labelFor(link.to)}</b>
                  </span>
                ))
              )}
            </div>
          </div>

          <p className="atrium2-hint">
            {zoom > 1
              ? `Zoomed ${Math.round(zoom * 100)}%. Scroll or drag the map to reach every building; reset zoom is beside the percentage.`
              : "Elevation is architectural hierarchy, not importance: the model tower and the risk gate sit on raised plinths. A flow only animates while its source subsystem is really working."}
          </p>
        </section>

        <aside
          className="atrium2-panel"
          data-tone={selectedNode ? statuses[selectedNode.id].tone : "idle"}
          aria-label={selectedNode ? `${selectedNode.label} details` : "Facility details"}
        >
          {selectedNode ? (
            <>
              <div className="atrium2-panel-head">
                <div>
                  <span className="atrium2-panel-role">{selectedNode.role}</span>
                  <h2>{selectedNode.label}</h2>
                </div>
                <span className="atrium2-pill" data-tone={statuses[selectedNode.id].tone}>
                  {statuses[selectedNode.id].text}
                </span>
              </div>
              <p className="atrium2-panel-desc">{selectedNode.description}</p>
              <div className="atrium2-panel-reason" data-tone={statuses[selectedNode.id].tone}>
                <i aria-hidden="true" />
                <span>{statuses[selectedNode.id].reason}</span>
              </div>

              {warnings.length > 0 && (
                <ul className="atrium2-warnings">
                  {warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              )}

              <div className="atrium2-panel-label">
                <span>Live measurements</span>
                <small>{metrics.length} fields</small>
              </div>
              <dl className="atrium2-metrics">
                {metrics.map((row) => (
                  <div key={row.label} data-missing={row.missing ? "true" : "false"}>
                    <dt>{row.label}</dt>
                    <dd>{row.value}</dd>
                  </div>
                ))}
              </dl>

              {dependencies && (
                <>
                  <div className="atrium2-panel-label">
                    <span>Dependency flow</span>
                    <small>{dependencies.incoming.length} in · {dependencies.outgoing.length} out</small>
                  </div>
                  <div className="atrium2-deps">
                  <div>
                    <h3>Incoming</h3>
                    <ul>
                      {dependencies.incoming.length === 0 && <li className="atrium2-empty">Source facility</li>}
                      {dependencies.incoming.map((dep) => (
                        <li key={`in-${dep.id}`}>
                          <button type="button" onClick={() => setSelected(dep.id)}>
                            {dep.label}
                          </button>
                          <span data-kind={dep.kind}>{dep.kind}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <h3>Outgoing</h3>
                    <ul>
                      {dependencies.outgoing.length === 0 && <li className="atrium2-empty">Terminal facility</li>}
                      {dependencies.outgoing.map((dep) => (
                        <li key={`out-${dep.id}`}>
                          <button type="button" onClick={() => setSelected(dep.id)}>
                            {dep.label}
                          </button>
                          <span data-kind={dep.kind}>{dep.kind}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  </div>
                </>
              )}

              <div className="atrium2-panel-foot">
                <span className="atrium2-updated">
                  Snapshot {overview.data?.generated_at ? new Date(overview.data.generated_at).toLocaleTimeString() : "not available"}
                </span>
                <button type="button" className="atrium2-open" onClick={() => openWorkspace(selectedNode.id)}>
                  Open workspace <ArrowUpRight size={14} />
                </button>
              </div>
            </>
          ) : (
            <div className="atrium2-panel-empty">
              <div className="atrium2-panel-label">
                <span>Facility index</span>
                <small>{ATRIUM_NODES.length} systems</small>
              </div>
              <h2>Read the system, not a summary</h2>
              <p>Hover to trace dependencies. Select a building for the measurements it actually reports.</p>
              <div className="atrium2-index-summary" aria-label="Topology summary">
                <span><b>{ATRIUM_NODES.length}</b> facilities</span>
                <span><b>{ATRIUM_LINKS.length}</b> dependencies</span>
                <span><b>{ATRIUM_LINKS.filter((link) => link.kind === "data").length}</b> data</span>
                <span><b>{ATRIUM_LINKS.filter((link) => link.kind === "control").length}</b> control</span>
              </div>
              <ul className="atrium2-index">
                {ATRIUM_NODES.map((node) => (
                  <li key={node.id}>
                    <button type="button" onClick={() => setSelected(node.id)}>
                      <span className="atrium2-index-dot" data-tone={statuses[node.id].tone} />
                      <span className="atrium2-index-copy">
                        <b>{node.label}</b>
                        <small>{node.role}</small>
                      </span>
                      <span className="atrium2-index-status">{statuses[node.id].text}</span>
                      <span className="atrium2-index-arrow" aria-hidden="true">→</span>
                    </button>
                  </li>
                ))}
              </ul>
              <p className="atrium2-panel-note">
                Every status above is read from <code>/market/overview</code>; selecting a card never runs a facility.
              </p>
            </div>
          )}
        </aside>
      </div>

      <details className="atrium2-dependency">
        <summary>
          Dependency overview
          <span>
            {ATRIUM_LINKS.filter((link) => link.kind === "data").length} data ·{" "}
            {ATRIUM_LINKS.filter((link) => link.kind === "control").length} control <ChevronDown size={14} />
          </span>
        </summary>
        <div className="atrium2-dependency-grid">
          {(["data", "control"] as const).map((kind) => (
            <div key={kind}>
              <h3>{kind === "data" ? "Data movement" : "Control"}</h3>
              <ul>
                {ATRIUM_LINKS.filter((link) => link.kind === kind).map((link) => {
                  const from = ATRIUM_NODES.find((node) => node.id === link.from)!;
                  const to = ATRIUM_NODES.find((node) => node.id === link.to)!;
                  return (
                    <li key={`${link.from}-${link.to}-${link.label}`}>
                      <button type="button" onClick={() => setSelected(from.id)}>
                        {from.label}
                      </button>
                      <span className="atrium2-arrow" aria-hidden="true">
                        →
                      </span>
                      <button type="button" onClick={() => setSelected(to.id)}>
                        {to.label}
                      </button>
                      <em>{link.label}</em>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      </details>

      <p className="atrium2-footnote">
        Read from <code>/market/overview</code> on a 60-second poll; nothing on this page is computed or estimated. A
        missing field is labelled as missing, a closed exchange is shown as closed, and a failed request is stated once
        rather than repeated on every building.
      </p>
    </div>
  );
}
