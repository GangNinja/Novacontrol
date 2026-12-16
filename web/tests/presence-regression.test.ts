/** Deterministic regression tests for the NovaMarket presence gesture gate and placement. */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { createClickGate } from "../src/companion/avatar/presenceGesture.ts";
import { placePresence, type Placement, type Rect } from "../src/companion/avatar/placement.ts";

const extrasCss = readFileSync(new URL("../src/extras.css", import.meta.url), "utf8");

test("a hidden companion cannot leave an invisible hit target", () => {
  assert.match(
    extrasCss,
    /\.nova-presence\[data-blocked="true"\][\s\S]*pointer-events: none !important/,
  );
  assert.match(
    extrasCss,
    /\.nova-presence\[data-placed="false"\][\s\S]*pointer-events: none !important/,
  );
  assert.match(extrasCss, /body:has\(dialog\[open\]\) \.nova-presence \* \{ pointer-events: none/);
});

function clickGateScenario() {
  const gate = createClickGate();
  return gate;
}

test("a plain tap is not suppressed", () => {
  const gate = clickGateScenario();
  gate.pointerDown();
  assert.equal(gate.consumeClick(), false);
});

test("the click that ends a drag is suppressed exactly once", () => {
  const gate = clickGateScenario();
  gate.pointerDown();
  gate.dragEnded(true);
  assert.equal(gate.consumeClick(), true);
  gate.pointerDown();
  assert.equal(gate.consumeClick(), false);
});

test("a drag whose release produces no click does not swallow the next tap", () => {
  const gate = clickGateScenario();
  gate.pointerDown();
  gate.dragEnded(true);
  // Touch release outside the character: no click is dispatched at all.
  gate.pointerDown();
  assert.equal(gate.consumeClick(), false, "the next genuine tap must open the conversation");
});

test("a sub-threshold movement stays a tap", () => {
  const gate = clickGateScenario();
  gate.pointerDown();
  gate.dragEnded(false);
  assert.equal(gate.consumeClick(), false);
});

test("pointer cancellation does not leave a suppression behind", () => {
  const gate = clickGateScenario();
  gate.pointerDown();
  gate.dragEnded(true);
  gate.pointerDown();
  gate.dragEnded(false);
  assert.equal(gate.consumeClick(), false);
});

/* ── Placement ──────────────────────────────────────────────────────────── */

type FakeElement = {
  tagName: string;
  childNodes: Array<{ nodeType: number; textContent: string }>;
  getBoundingClientRect: () => Rect;
  closest: () => null;
  matches: () => boolean;
  querySelectorAll: () => FakeElement[];
};

function fakeElement(box: Rect): FakeElement {
  return {
    tagName: "DIV",
    childNodes: [{ nodeType: 3, textContent: "fixture text" }],
    getBoundingClientRect: () => box,
    closest: () => null,
    matches: () => false,
    querySelectorAll: () => [],
  };
}

const region = { left: 12, top: 84, right: 1428, bottom: 888 };
const unit = { avatarW: 120, avatarH: 120, bubbleW: 196, bubbleH: 56, gap: 6 };

function withFixture(boxes: Rect[], run: () => void) {
  const elements = boxes.map(fakeElement);
  const body = {
    querySelectorAll: (selector: string) => (selector === "*" ? elements : elements),
  };
  const originalWindow = (globalThis as { window?: unknown }).window;
  const originalDocument = (globalThis as { document?: unknown }).document;
  (globalThis as { window: unknown }).window = {
    innerWidth: 1440,
    innerHeight: 900,
    getComputedStyle: () => ({ visibility: "visible", display: "block", opacity: "1" }),
  };
  (globalThis as { document: unknown }).document = {
    body,
    querySelector: (selector: string) => {
      if (selector.includes(".app-main")) return body;
      return null;
    },
    createRange: () => {
      let node: FakeElement | null = null;
      return {
        selectNodeContents: (element: FakeElement) => {
          node = element;
        },
        getBoundingClientRect: () => (node ? node.getBoundingClientRect() : { left: 0, top: 0, right: 0, bottom: 0 }),
      };
    },
    elementFromPoint: () => null,
  };
  try {
    run();
  } finally {
    (globalThis as { window?: unknown }).window = originalWindow;
    (globalThis as { document?: unknown }).document = originalDocument;
  }
}

function overlap(a: Rect, b: Rect): number {
  const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return width > 0 && height > 0 ? width * height : 0;
}

const chart = { left: 980, top: 540, right: 1428, bottom: 840 };
const legend = { left: 1000, top: 500, right: 1180, bottom: 528 };
const table = { left: 700, top: 620, right: 960, bottom: 800 };

test("auto placement avoids populated chart, legend and table surfaces", () => {
  withFixture([chart, legend, table], () => {
    const result = placePresence({ region, unit, anchor: { x: 1308, y: 768 }, auto: true, skip: null });
    const avatar = { left: result.x, top: result.y, right: result.x + unit.avatarW, bottom: result.y + unit.avatarH };
    const bubbleTop = result.bubbleBelow ? result.y + unit.avatarH + unit.gap : result.y - unit.bubbleH - unit.gap;
    const bubble = { left: result.bubbleX, top: bubbleTop, right: result.bubbleX + unit.bubbleW, bottom: bubbleTop + unit.bubbleH };
    assert.equal(result.blocked, false);
    assert.equal(result.overlap, 0);
    for (const surface of [chart, legend, table]) {
      assert.equal(overlap(avatar, surface), 0);
      assert.equal(overlap(bubble, surface), 0);
    }
    assert.ok(bubble.top >= region.top && bubble.bottom <= region.bottom);
  });
});

test("an empty metric or mini-stat card is a surface, not free space", () => {
  // Regression for FD-08: metric cards used to be protected only by their text
  // glyphs.  The empty right-hand part of a card looked clear, so the avatar
  // could sit on the card even though the card itself is data-bearing content.
  const metric = {
    left: 292,
    top: 640,
    right: 378,
    bottom: 760,
  };
  const mobileRegion = { left: 12, top: 72, right: 378, bottom: 832 };
  const mobileUnit = { avatarW: 78, avatarH: 78, bubbleW: 0, bubbleH: 0, gap: 0 };
  const makeElement = (box: Rect, marker: string) => ({
    tagName: "DIV",
    childNodes: [] as Array<{ nodeType: number; textContent: string }>,
    getBoundingClientRect: () => box,
    closest: () => null,
    matches: (selector: string) => selector.includes(marker),
    querySelectorAll: () => [],
  });
  const element = makeElement(metric, ".metric");
  const miniStat = makeElement({ left: 12, top: 500, right: 378, bottom: 596 }, ".mini-stat");
  const body = {
    querySelectorAll: (selector: string) =>
      selector === "*"
        ? []
        : selector.includes(".mini-stat") || selector.includes(".metric")
          ? [element, miniStat]
          : [],
  };
  const originalWindow = (globalThis as { window?: unknown }).window;
  const originalDocument = (globalThis as { document?: unknown }).document;
  (globalThis as { window: unknown }).window = {
    innerWidth: 390,
    innerHeight: 844,
    getComputedStyle: () => ({ visibility: "visible", display: "block", opacity: "1" }),
  };
  (globalThis as { document: unknown }).document = {
    body,
    querySelector: (selector: string) => (selector.includes(".app-main") ? body : null),
    createRange: () => ({
      selectNodeContents: () => undefined,
      getBoundingClientRect: () => ({ left: 0, top: 0, right: 0, bottom: 0 }),
    }),
    elementFromPoint: () => null,
  };
  try {
    const result = placePresence({
      region: mobileRegion,
      unit: mobileUnit,
      anchor: { x: 292, y: 640 },
      auto: true,
      skip: null,
    });
    assert.equal(result.blocked, false, "there is free space elsewhere in the viewport");
    const avatar = {
      left: result.x,
      top: result.y,
      right: result.x + mobileUnit.avatarW,
      bottom: result.y + mobileUnit.avatarH,
    };
    assert.equal(overlap(avatar, metric), 0, "the avatar must not cover a metric card");
    assert.equal(
      overlap(avatar, { left: 12, top: 500, right: 378, bottom: 596 }),
      0,
      "the avatar must not cover a mini-stat card",
    );
  } finally {
    (globalThis as { window?: unknown }).window = originalWindow;
    (globalThis as { document?: unknown }).document = originalDocument;
  }
});

test("auto placement is deterministic", () => {
  withFixture([chart], () => {
    const first = placePresence({ region, unit, anchor: { x: 1308, y: 768 }, auto: true, skip: null });
    const second = placePresence({ region, unit, anchor: { x: 1308, y: 768 }, auto: true, skip: null });
    assert.deepEqual(second, first);
  });
});

test("a bubble that cannot fit is hidden while the avatar keeps a safe spot", () => {
  withFixture([], () => {
    const narrow = { left: 12, top: 84, right: 100, bottom: 284 };
    const mobileUnit = { avatarW: 78, avatarH: 78, bubbleW: 196, bubbleH: 56, gap: 6 };
    const result = placePresence({
      region: narrow,
      unit: mobileUnit,
      anchor: { x: 12, y: 84 },
      auto: true,
      skip: null,
    });
    assert.equal(result.blocked, false, "the avatar itself still fits");
    assert.equal(result.bubbleHidden, true);
    assert.ok(result.y + mobileUnit.avatarH <= narrow.bottom);
  });
});

test("a manual position is preserved when it is clear", () => {
  withFixture([chart], () => {
    const result: Placement = placePresence({ region, unit, anchor: { x: 120, y: 220 }, auto: false, skip: null });
    assert.equal(result.x, 120);
    assert.equal(result.y, 220);
    assert.equal(result.blocked, false);
  });
});

test("a manual position is moved off a table instead of covering it", () => {
  withFixture([table], () => {
    const result: Placement = placePresence({ region, unit, anchor: { x: 720, y: 650 }, auto: false, skip: null });
    const avatar = { left: result.x, top: result.y, right: result.x + unit.avatarW, bottom: result.y + unit.avatarH };
    assert.equal(result.blocked, false);
    assert.equal(overlap(avatar, table), 0);
  });
});

test("an auto-placed companion hides when a table fills the viewport", () => {
  const largeTable = { left: region.left, top: region.top, right: region.right, bottom: region.bottom };
  withFixture([largeTable], () => {
    const result = placePresence({ region, unit, anchor: { x: 1308, y: 768 }, auto: true, skip: null });
    assert.equal(result.blocked, true);
  });
});

test("a region too small for the companion reports the documented blocked fallback", () => {
  withFixture([], () => {
    const result = placePresence({
      region: { left: 12, top: 84, right: 100, bottom: 160 },
      unit,
      anchor: null,
      auto: true,
      skip: null,
    });
    assert.equal(result.blocked, true);
  });
});
