import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig, type ProxyOptions } from "vite";
import react from "@vitejs/plugin-react";

// The local Vite proxy is the trusted local bootstrap surface.  It supplies the
// loopback-only admin credential ONLY to the session-exchange endpoint; every
// ordinary request then uses the HttpOnly local-session cookie.  The backend
// accepts the admin credential only from 127.0.0.1.  start.ps1 generates and
// persists a random per-installation token; reading the same explicit file here
// keeps manual `npm run dev` launches auto-unlocking too.  This value stays in
// the Node process and is never exposed through a VITE_ variable.
function persistedAdminToken(): string {
  const configuredPath = String(process.env.NOVACONTROL_ADMIN_TOKEN_FILE || "").trim();
  const path = configuredPath || fileURLToPath(new URL("../.runtime/admin-token", import.meta.url));
  if (!existsSync(path)) return "";
  try {
    return readFileSync(path, "utf8").trim();
  } catch {
    return "";
  }
}
const adminToken = (process.env.NOVACONTROL_ADMIN_TOKEN || persistedAdminToken()).trim();
const addAdminAuth: ProxyOptions["configure"] = (proxy) => {
  proxy.on("proxyReq", (proxyReq, req) => {
    const path = (req.url || "").split("?", 1)[0];
    // Only the exchange may see the admin credential.  The resulting cookie is
    // the steady-state credential for REST, SSE and WebSocket requests.
    if (req.method !== "POST" || path !== "/market/local-session") return;
    if (adminToken && !req.headers.authorization) {
      proxyReq.setHeader("Authorization", `Bearer ${adminToken}`);
    }
  });
};

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      // Public identity/liveness endpoint used by the stale-stack guard.
      "/health": {
        target: process.env.NOVAMARKET_API_ORIGIN || "http://127.0.0.1:8011",
        changeOrigin: true,
      },
      "/market": {
        target: process.env.NOVAMARKET_API_ORIGIN || "http://127.0.0.1:8011",
        changeOrigin: true,
        configure: addAdminAuth,
      },
      "/events": {
        target: process.env.NOVAMARKET_API_ORIGIN || "http://127.0.0.1:8011",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    target: "es2022",
  },
});
