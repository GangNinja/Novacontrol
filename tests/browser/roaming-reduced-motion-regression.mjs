/*
 * Permanent browser regression: reduced-motion boot and restoration.
 *
 * Requires the app on :8022 and Chrome with CDP on :9222.
 *   node tests/browser/roaming-reduced-motion-regression.mjs
 * Environment: NC_URL, CDP_URL, EVIDENCE_DIR.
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

const page = (await getJSON(`${CDP_URL}/json`)).find((target) => target.type === "page");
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
  if (result.result?.exceptionDetails) throw new Error(JSON.stringify(result.result.exceptionDetails).slice(0, 700));
  return result.result?.result?.value ?? null;
};

const results = [];
const check = (name, pass, detail) => {
  results.push({ name, pass: Boolean(pass), detail });
  console.log(`${pass ? "PASS" : "FAIL"}  ${name}  ${JSON.stringify(detail)}`);
};

await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await send("Emulation.setEmulatedMedia", {
  features: [{ name: "prefers-reduced-motion", value: "reduce" }],
});
await send("Page.navigate", { url: NC_URL });
for (let i = 0; i < 40; i += 1) {
  if (await evaluate("Boolean(window.NovaAvatarLab)")) break;
  await sleep(250);
}
await sleep(1800);
await evaluate(`localStorage.removeItem(${JSON.stringify(PREFS_KEY)}); true`);
await send("Page.reload");
await sleep(3000);

const boot = await evaluate(`({
  matches: matchMedia('(prefers-reduced-motion: reduce)').matches,
  prefs: window.NovaAvatarLab.prefs(),
  note: document.getElementById('novaExploreNote').textContent,
  noteHidden: document.getElementById('novaExploreNote').hidden,
  where: document.getElementById('novaExploreWhere').textContent
})`);
check("boot under reduced motion is observed", boot.matches === true, boot.matches);
check("boot does not disable the stored autoExplore preference", boot.prefs.autoExplore === true, boot.prefs);
check("boot shows the settled-pose note", boot.noteHidden === false && boot.note.length > 0, boot);
check("boot starts no exploration step", (boot.where || "").trim() === "—" || (boot.where || "").trim() === "\u2014", boot.where);
check("the explorer refuses to start under reduced motion", (await evaluate("window.NovaAvatarLab.startExplorer()")) === false, {
  started: await evaluate("window.NovaAvatarLab.startExplorer()"),
});

await send("Emulation.setEmulatedMedia", {
  features: [{ name: "prefers-reduced-motion", value: "no-preference" }],
});
await sleep(900);
const restored = await evaluate(`({
  matches: matchMedia('(prefers-reduced-motion: reduce)').matches,
  prefs: window.NovaAvatarLab.prefs(),
  noteHidden: document.getElementById('novaExploreNote').hidden,
  where: document.getElementById('novaExploreWhere').textContent,
  started: window.NovaAvatarLab.startExplorer(),
  step: window.NovaAvatarLab.exploreStep()
})`);
check("returning to normal motion clears the note", restored.noteHidden === true && restored.matches === false, restored);
check(
  "returning to normal motion resumes exploration",
  restored.started === true && restored.step && typeof restored.step.label === "string" && restored.step.label.length > 0,
  restored,
);

if (EVIDENCE) {
  fs.mkdirSync(EVIDENCE, { recursive: true });
  const capture = await send("Page.captureScreenshot", { format: "png" });
  if (capture.result?.data) {
    fs.writeFileSync(path.join(EVIDENCE, "24-reduced-motion-restored.png"), Buffer.from(capture.result.data, "base64"));
  }
}

const summary = {
  method: "CDP Emulation.setEmulatedMedia prefers-reduced-motion; browser-emulated, not a physical device",
  timestamp: new Date().toISOString(),
  url: NC_URL,
  results,
  pass: results.every((result) => result.pass),
  failed: results.filter((result) => !result.pass).map((result) => result.name),
};
if (EVIDENCE) {
  fs.writeFileSync(path.join(EVIDENCE, "reduced-motion-browser.json"), JSON.stringify(summary, null, 2));
}
console.log("\nSUMMARY", JSON.stringify({ total: results.length, failed: summary.failed }, null, 2));
ws.close();
process.exit(summary.pass ? 0 : 1);
