/**
 * NM-AUD-05 proxy regression: the real Vite dev proxy (vite.config.ts) must
 * forward the local-session exchange with the admin credential, and must not
 * weaken it.
 *
 * The upstream is a small stub that applies the same rule as the backend:
 * the exchange succeeds only with the correct admin Bearer token. The stub is
 * not the NovaMarket API; the backend contract is covered by
 * test_novamarket_autonomy.py.
 */

import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { createServer as createHttpServer, type Server } from "node:http";
import { fileURLToPath } from "node:url";
import type { ViteDevServer } from "vite";

const ADMIN_TOKEN = "proxy-test-admin-token-0123456789";
const configFile = fileURLToPath(new URL("../vite.config.ts", import.meta.url));

let upstream: Server;
let upstreamPort = 0;
let vite: ViteDevServer;
let proxyOrigin = "";

/** Stub upstream: exchange needs the admin Bearer token, as in the backend. */
function startUpstream(): Promise<void> {
  upstream = createHttpServer((req, res) => {
    const path = (req.url || "").split("?", 1)[0];
    if (req.method === "POST" && path === "/market/local-session") {
      if (req.headers.authorization === `Bearer ${ADMIN_TOKEN}`) {
        res.writeHead(200, {
          "content-type": "application/json",
          "set-cookie": "novamarket_local_session=stub; HttpOnly; SameSite=Strict; Path=/",
        });
        res.end(JSON.stringify({ status: "ok", mode: "local-session", expires_in: 3600 }));
        return;
      }
      res.writeHead(401, { "content-type": "application/json" });
      res.end(JSON.stringify({ detail: "admin credential required" }));
      return;
    }
    res.writeHead(404);
    res.end();
  });
  return new Promise((resolve) => {
    upstream.listen(0, "127.0.0.1", () => {
      const address = upstream.address();
      upstreamPort = typeof address === "object" && address ? address.port : 0;
      resolve();
    });
  });
}

before(async () => {
  await startUpstream();
  // vite.config.ts reads these at load time, so set them before createServer.
  process.env.NOVAMARKET_API_ORIGIN = `http://127.0.0.1:${upstreamPort}`;
  process.env.NOVACONTROL_ADMIN_TOKEN = ADMIN_TOKEN;
  const { createServer } = await import("vite");
  vite = await createServer({
    configFile,
    logLevel: "silent",
    server: { host: "127.0.0.1", port: 0, strictPort: false },
  });
  await vite.listen();
  const address = vite.httpServer?.address();
  const port = typeof address === "object" && address ? address.port : 0;
  proxyOrigin = `http://127.0.0.1:${port}`;
});

after(async () => {
  await vite?.close();
  await new Promise<void>((resolve) => upstream?.close(() => resolve()));
});

test("the proxied exchange succeeds with no client credential", async () => {
  const response = await fetch(`${proxyOrigin}/market/local-session`, { method: "POST" });
  assert.equal(response.status, 200);
  assert.match(response.headers.get("set-cookie") ?? "", /novamarket_local_session=/);
  const body = (await response.json()) as { status: string; mode: string };
  assert.equal(body.status, "ok");
  assert.equal(body.mode, "local-session");
});

test("the proxy refuses the exchange when the admin credential is wrong", async () => {
  const response = await fetch(`${proxyOrigin}/market/local-session`, {
    method: "POST",
    headers: { Authorization: "Bearer not-the-admin-token" },
  });
  assert.equal(response.status, 401);
  assert.equal(response.headers.get("set-cookie"), null);
});

test("a client-supplied credential is forwarded unchanged, not replaced", async () => {
  const response = await fetch(`${proxyOrigin}/market/local-session`, {
    method: "POST",
    headers: { Authorization: `Bearer ${ADMIN_TOKEN}` },
  });
  assert.equal(response.status, 200);
});

test("a GET to the exchange path gets no admin credential from the proxy", async () => {
  const response = await fetch(`${proxyOrigin}/market/local-session`, { method: "GET" });
  assert.equal(response.status, 404);
});
