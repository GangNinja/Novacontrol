/*
 * Permanent browser regression: NovaControl roaming companion touch flow.
 *
 * Requires the app on :8022 and Chrome with CDP on :9222:
 *
 *   node tests/browser/roaming-touch-regression.mjs
 *
 * Environment: NC_URL, CDP_URL, EVIDENCE_DIR (optional screenshots).
 * This is browser-emulated touch (CDP Input.dispatchTouchEvent), not a
 * physical device. It exits non-zero if any assertion fails.
 */

import fs from "node:fs";
import http from "node:http";
import path from "node:path";

const NC_URL = process.env.NC_URL || "http://127.0.0.1:8022/";
const CDP_URL = process.env.CDP_URL || "http://127.0.0.1:9222";
const EVIDENCE = process.env.EVIDENCE_DIR || "";
const PREFS_KEY = "novacontrol.companion.avatarPrefs";
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const getJSON = (url) =>
  new Promise((resolve, reject) =>
    http
      .get(url, (response) => {
        let body = "";
        response.on("data", (chunk) => (body += chunk));
        response.on("end", () => {
          try {
            resolve(JSON.parse(body));
          } catch (error) {
            reject(error);
          }
        });
      })
      .on("error", reject),
  );

const targets = await getJSON(`${CDP_URL}/json`);
const page = targets.find((target) => target.type === "page");
if (!page) throw new Error("no CDP page target");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve) => (ws.onopen = resolve));
let seq = 0;
const pending = new Map();
ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id && pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
};
const send = (method, params = {}) =>
  new Promise((resolve) => {
    const id = ++seq;
    pending.set(id, resolve);
    ws.send(JSON.stringify({ id, method, params }));
  });
const evaluate = async (expression) => {
  const result = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
    userGesture: true,
  });
  if (result.result?.exceptionDetails) {
    throw new Error(JSON.stringify(result.result.exceptionDetails).slice(0, 700));
  }
  return result.result?.result?.value ?? null;
};

const results = [];
function check(name, pass, detail) {
  results.push({ name, pass: Boolean(pass), detail });
  console.log(`${pass ? "PASS" : "FAIL"}  ${name}  ${JSON.stringify(detail)}`);
}

async function shot(name) {
  if (!EVIDENCE) return;
  fs.mkdirSync(EVIDENCE, { recursive: true });
  const capture = await send("Page.captureScreenshot", { format: "png" });
  if (capture.result?.data) {
    fs.writeFileSync(path.join(EVIDENCE, `${name}.png`), Buffer.from(capture.result.data, "base64"));
  }
}

async function ready(selector, extra = 2200) {
  for (let i = 0; i < 40; i += 1) {
    if (await evaluate(`Boolean(document.querySelector(${JSON.stringify(selector)}))`)) break;
    await sleep(250);
  }
  await sleep(extra);
}

async function rect(selector) {
  return evaluate(`(() => {
    const el = document.querySelector(${JSON.stringify(selector)});
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) };
  })()`);
}

async function center(selector) {
  return evaluate(`(() => {
    const el = document.querySelector(${JSON.stringify(selector)});
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  })()`);
}

const panelOpen = () => evaluate("!document.getElementById('companionPanel').hidden");
const inputFocused = () => evaluate("document.activeElement ? document.activeElement.id === 'companionChatInput' : false");

async function touchStart(x, y) {
  await send("Input.dispatchTouchEvent", {
    type: "touchStart",
    touchPoints: [{ x, y, id: 1, radiusX: 2, radiusY: 2, force: 1 }],
  });
}
async function touchMove(x, y) {
  await send("Input.dispatchTouchEvent", {
    type: "touchMove",
    touchPoints: [{ x, y, id: 1, radiusX: 2, radiusY: 2, force: 1 }],
  });
}
async function touchEnd() {
  await send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
}
async function tap(selector = "#novaAvatarFloatMount") {
  const point = await center(selector);
  if (!point) return false;
  await touchStart(point.x, point.y);
  await sleep(80);
  await touchEnd();
  await sleep(700);
  return true;
}
async function drag(selector, tx, ty, steps = 12) {
  const point = await center(selector);
  if (!point) return false;
  await touchStart(point.x, point.y);
  for (let i = 1; i <= steps; i += 1) {
    await touchMove(point.x + ((tx - point.x) * i) / steps, point.y + ((ty - point.y) * i) / steps);
    await sleep(22);
  }
  await touchEnd();
  await sleep(900);
  return true;
}
async function closePanel() {
  await evaluate("document.getElementById('companionPanelClose')?.click(); true");
  await sleep(500);
}

await send("Performance.enable");
await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
await send("Emulation.setEmulatedMedia", {
  features: [{ name: "prefers-reduced-motion", value: "no-preference" }],
});

async function resetAt(width, height) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 720 });
  await send("Page.navigate", { url: NC_URL });
  await ready("#novaAvatarFloatMount", 2600);
  await evaluate(`localStorage.removeItem(${JSON.stringify(PREFS_KEY)}); true`);
  await send("Page.reload");
  await ready("#novaAvatarFloatMount", 2600);
  await evaluate("window.NovaAvatarLab.setAutoExplore(false); window.NovaAvatarLab.setAutoPosition(false); true");
  await sleep(400);
}

// ── Desktop: the original failing sequence ───────────────────────────────
await resetAt(1440, 900);
await evaluate("window.NovaAvatarLab.placeCompanion({ anchor: { x: 600, y: 400 } }); true");
await sleep(500);
const desktopPet = await rect("#novaAvatarFloatMount");
check("desktop companion is the 120 px band", desktopPet && desktopPet.w === 120, desktopPet);

await tap();
check("desktop tap opens the conversation", await panelOpen(), { panelOpen: await panelOpen() });
check("desktop tap focuses the chat input", await inputFocused(), { active: await evaluate("document.activeElement?.id || ''") });
await closePanel();
check("the conversation closes", (await panelOpen()) === false, { panelOpen: await panelOpen() });

// A drag releases outside the element in many touch browsers: no click follows.
const beforeDrag = await rect("#novaAvatarFloatMount");
await drag("#novaAvatarFloatMount", 900, 620);
const afterDrag = await rect("#novaAvatarFloatMount");
check(
  "desktop drag moves the companion and leaves no dragging state",
  afterDrag &&
    Math.abs(afterDrag.x - beforeDrag.x) + Math.abs(afterDrag.y - beforeDrag.y) > 40 &&
    (await evaluate("document.getElementById('novaFloat').dataset.dragging || ''")) === "",
  { before: beforeDrag, after: afterDrag },
);
check("desktop drag does not open the conversation", (await panelOpen()) === false, { panelOpen: await panelOpen() });
await shot("22-touch-drag-no-panel");

await tap();
check("the first tap after a click-less drag opens the conversation", await panelOpen(), {
  panelOpen: await panelOpen(),
});
await closePanel();

// Release far outside the viewport, the exact end state of the original audit.
await drag("#novaAvatarFloatMount", 3000, 2200);
check("an off-screen release clamps at the boundary", (await rect("#novaAvatarFloatMount")).right <= 1428, {
  rect: await rect("#novaAvatarFloatMount"),
});
await tap();
check("the tap after an off-screen release opens the conversation", await panelOpen(), {
  panelOpen: await panelOpen(),
});
await closePanel();

// ── 390 px: the previously failing combined sequence ─────────────────────
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 780, deviceScaleFactor: 1, mobile: true });
await sleep(1400);
await evaluate("window.NovaAvatarLab.setAutoPosition(false); window.NovaAvatarLab.placeCompanion({ anchor: { x: 260, y: 560 } }); true");
await sleep(700);
const mobilePet = await rect("#novaAvatarFloatMount");
check("390 px companion is the 78 px band", mobilePet && mobilePet.w === 78, mobilePet);

await tap();
check("390 px tap opens the conversation", await panelOpen(), { panelOpen: await panelOpen() });
await closePanel();
await drag("#novaAvatarFloatMount", 300, 640);
const mobileAfterDrag = await rect("#novaAvatarFloatMount");
check("390 px drag moves and stays inside the viewport", mobileAfterDrag && mobileAfterDrag.right <= 378 && mobileAfterDrag.bottom <= 768, {
  rect: mobileAfterDrag,
});
check("390 px drag does not open the conversation", (await panelOpen()) === false, { panelOpen: await panelOpen() });
await tap();
check("390 px tap after a drag opens the conversation", await panelOpen(), { panelOpen: await panelOpen() });
await shot("23-touch-390-drag-tap");
await closePanel();

// ── Reload and workspace navigation ──────────────────────────────────────
await send("Page.reload");
await ready("#novaAvatarFloatMount", 2600);
const afterReload = await rect("#novaAvatarFloatMount");
check("reload keeps the companion visible in the 78 px band", afterReload && afterReload.w === 78, afterReload);
await tap();
check("tap after a reload opens the conversation", await panelOpen(), { panelOpen: await panelOpen() });
await closePanel();

await evaluate("document.querySelector('[data-panel=\"atriumPanel\"]').click(); true");
await sleep(1200);
await evaluate("window.NovaAvatarLab.placeCompanion({ anchor: { x: 260, y: 520 } }); true");
await sleep(700);
await tap();
check("tap works after workspace navigation to the Atrium", await panelOpen(), { panelOpen: await panelOpen() });
await closePanel();

// ── 1180 px responsive round trip ────────────────────────────────────────
await send("Emulation.setDeviceMetricsOverride", { width: 1180, height: 760, deviceScaleFactor: 1, mobile: false });
await sleep(1400);
await evaluate("window.NovaAvatarLab.setAutoPosition(false); window.NovaAvatarLab.placeCompanion({ anchor: { x: 700, y: 500 } }); true");
await sleep(600);
const laptopPet = await rect("#novaAvatarFloatMount");
check("1180 px renders the 120 px band", laptopPet && laptopPet.w === 120, laptopPet);
await tap();
check("tap works after the 1180 px resize", await panelOpen(), { panelOpen: await panelOpen() });
await closePanel();

const summary = {
  method: "CDP Input.dispatchTouchEvent with Emulation.setTouchEmulationEnabled; browser-emulated, not a physical device",
  timestamp: new Date().toISOString(),
  url: NC_URL,
  results,
  pass: results.every((result) => result.pass),
  failed: results.filter((result) => !result.pass).map((result) => result.name),
};
fs.writeFileSync(
  EVIDENCE ? path.join(EVIDENCE, "touch-browser-regression.json") : "tmp/roaming-touch-regression.json",
  JSON.stringify(summary, null, 2),
);
console.log("\nSUMMARY", JSON.stringify({ total: results.length, failed: summary.failed }, null, 2));
ws.close();
process.exit(summary.pass ? 0 : 1);
