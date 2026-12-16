/**
 * NovaMarket's only backend access point.
 *
 * The browser never talks to the database and never derives financial values.
 * Every number rendered by the UI comes from one of these responses.
 */

import {
  authHeadersFor,
  isNovaMarketIdentity,
  sessionDeadlines,
  shouldRetryAfter401,
} from "./authPolicy";

export type Json = any;

const TOKEN_KEY = "novamarket.apiToken";
const configuredBase = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
export const API_BASE = configuredBase;

// The local Vite dev proxy supplies the loopback admin credential.  The token
// never reaches the browser bundle, so tabs do not prompt for it.
export const LOCAL_LOOPBACK =
  ["127.0.0.1", "localhost", "[::1]"].includes(window.location.hostname);
export const LOCAL_ADMIN_PROXY = import.meta.env.DEV && LOCAL_LOOPBACK;

// The loopback bootstrap exchanges the proxy's admin credential (or a token the
// operator pasted in Settings) for an opaque HttpOnly cookie.  Only the cookie
// reaches page code after that exchange; the admin key stays in the server or
// in this tab's sessionStorage, never in HTML or localStorage.
const LOCAL_SESSION_PATH = "/market/local-session";
const SIGNED_OUT_KEY = "novamarket.localSignedOut";
let localSessionActive = false;
let localSessionExpiresAt = 0;
let localSessionRefreshAt = 0;
let localSessionRetryAfter = 0;
let localSessionPromise: Promise<boolean> | null = null;

function localSessionIsValid(): boolean {
  return localSessionActive && Date.now() < localSessionExpiresAt;
}

function localSessionIsFresh(): boolean {
  return localSessionIsValid() && Date.now() < localSessionRefreshAt;
}

function applyLocalSession(seconds: number): void {
  const deadlines = sessionDeadlines(seconds);
  localSessionActive = true;
  localSessionExpiresAt = deadlines.expiresAt;
  localSessionRefreshAt = deadlines.refreshAt;
  localSessionRetryAfter = 0;
  clearLocalSignedOut();
}

function invalidateLocalSession(): void {
  localSessionActive = false;
  localSessionExpiresAt = 0;
  localSessionRefreshAt = 0;
  localSessionRetryAfter = 0;
}

export function isLocalSignedOut(): boolean {
  try {
    return window.localStorage.getItem(SIGNED_OUT_KEY) === "1";
  } catch {
    return false;
  }
}

function markLocalSignedOut(): void {
  try {
    window.localStorage.setItem(SIGNED_OUT_KEY, "1");
  } catch {
    /* storage can be unavailable in hardened browsers */
  }
}

function clearLocalSignedOut(): void {
  try {
    window.localStorage.removeItem(SIGNED_OUT_KEY);
  } catch {
    /* storage can be unavailable in hardened browsers */
  }
}

export type BackendIdentity = {
  status: string;
  service?: string;
  api_version?: string;
  build?: string;
  instance_id?: string;
  started_at?: string;
  origin?: string;
  ui_version?: string;
  auth?: {
    mode?: string;
    api_token_configured?: boolean;
    admin_configured?: boolean;
    operator_configured?: boolean;
    operator_authorization_configured?: boolean;
    admin_credential_source?: string | null;
    credential_source?: string;
    local_session_valid?: boolean;
    local_session_expires_in?: number | null;
    operator_authorized?: boolean;
  };
};

export type BackendMismatch = {
  reason: "unreachable" | "wrong-service" | "invalid-response";
  origin: string;
  detail: string;
};

let backendIdentity: BackendIdentity | null = null;
let backendIdentityPromise: Promise<BackendIdentity | null> | null = null;
let backendMismatch: BackendMismatch | null = null;

export function getBackendIdentity(): BackendIdentity | null {
  return backendIdentity;
}

export function getBackendMismatch(): BackendMismatch | null {
  return backendMismatch;
}

/**
 * Prove which backend this page reached before treating it as connected.
 *
 * A Vite proxy responding is not enough: the same port can be a stale stack or
 * the separate NovaControl application.  Only a NovaMarket identity payload is
 * accepted, and the result is published for the shell to show if it is wrong.
 */
export function verifyBackendIdentity(force = false): Promise<BackendIdentity | null> {
  if (backendIdentity && !force) return Promise.resolve(backendIdentity);
  if (backendIdentityPromise && !force) return backendIdentityPromise;
  backendIdentityPromise = (async () => {
    try {
      const response = await fetch(endpoint("/health"), {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        signal: AbortSignal.timeout(5_000),
      });
      const body = await response.json().catch(() => null);
      const origin = String(body?.origin || window.location.origin);
      if (!response.ok) {
        backendMismatch = {
          reason: "invalid-response",
          origin,
          detail: `The API health check returned HTTP ${response.status}.`,
        };
      } else if (!isNovaMarketIdentity(body)) {
        backendMismatch = {
          reason: "wrong-service",
          origin,
          detail: "The API target is not a current NovaMarket backend. It may be a stale server, an old build or NovaControl on another port.",
        };
      } else {
        backendIdentity = body as BackendIdentity;
        backendMismatch = null;
        window.dispatchEvent(new CustomEvent("novamarket:backend-identity", { detail: body }));
        return backendIdentity;
      }
    } catch {
      backendMismatch = {
        reason: "unreachable",
        origin: window.location.origin,
        detail: "The NovaMarket API did not answer its health check.",
      };
    }
    backendIdentity = null;
    window.dispatchEvent(
      new CustomEvent("novamarket:backend-mismatch", { detail: backendMismatch }),
    );
    return null;
  })().finally(() => {
    backendIdentityPromise = null;
  });
  return backendIdentityPromise;
}

async function mintLocalSession(): Promise<boolean> {
  if (!LOCAL_LOOPBACK || isLocalSignedOut()) return false;
  const identity = await verifyBackendIdentity();
  if (!identity) {
    localSessionRetryAfter = Date.now() + 5_000;
    return false;
  }
  const token = getToken();
  const attempts = token ? [{}, { Authorization: `Bearer ${token}` }] : [{}];
  for (const extra of attempts) {
    try {
      const response = await fetch(endpoint(LOCAL_SESSION_PATH), {
        method: "POST",
        headers: { Accept: "application/json", ...extra },
        credentials: "same-origin",
        signal: AbortSignal.timeout(5_000),
      });
      if (!response.ok) continue;
      const body = await response.json().catch(() => null);
      // A static file server can answer POST with its HTML index; only accept
      // the backend's explicit exchange response as proof of a session.
      if (body?.status !== "ok" || body?.mode !== "local-session") continue;
      applyLocalSession(Number(body?.expires_in));
      // Once the cookie exists, a pasted admin key must not remain in this tab.
      setToken("");
      return true;
    } catch {
      /* Try the next credential source; requests still fall back to bearer. */
    }
  }
  if (!localSessionIsValid()) {
    localSessionActive = false;
    localSessionExpiresAt = 0;
    localSessionRefreshAt = 0;
  }
  // Do not retry an unavailable bootstrap for every request on the page.
  localSessionRetryAfter = Date.now() + 5_000;
  return false;
}

/**
 * Ensure the loopback tab has its short-lived local session cookie.
 *
 * Concurrent callers share one exchange. A successful session is re-used and
 * renewed before its advertised expiry, so this adds no per-request traffic.
 */
export function ensureLocalSession(): Promise<boolean> {
  if (!LOCAL_LOOPBACK || isLocalSignedOut()) return Promise.resolve(false);
  if (localSessionIsFresh()) return Promise.resolve(true);
  if (localSessionRetryAfter > Date.now()) return Promise.resolve(false);
  if (!localSessionPromise) {
    localSessionPromise = mintLocalSession().finally(() => {
      localSessionPromise = null;
    });
  }
  return localSessionPromise;
}

export function hasLocalSession(): boolean {
  return localSessionIsValid();
}

/**
 * Exchange a pasted admin key without retaining it in browser storage.
 *
 * Loopback: the key is used only for this request and the HttpOnly cookie is
 * the result.  Non-loopback: the existing bearer-token contract is unchanged.
 */
export async function signInWithAdminKey(key: string): Promise<boolean> {
  const credential = key.trim();
  if (!credential) return false;
  if (!LOCAL_LOOPBACK) {
    setToken(credential);
    return true;
  }
  const hadValidSession = localSessionIsValid();
  const wasSignedOut = isLocalSignedOut();
  clearLocalSignedOut();
  const identity = await verifyBackendIdentity(true);
  if (!identity) {
    if (hadValidSession) clearLocalSignedOut();
    else if (!wasSignedOut) markLocalSignedOut();
    return false;
  }
  try {
    const response = await fetch(endpoint(LOCAL_SESSION_PATH), {
      method: "POST",
      headers: { Accept: "application/json", Authorization: `Bearer ${credential}` },
      credentials: "same-origin",
      signal: AbortSignal.timeout(5_000),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok || body?.status !== "ok" || body?.mode !== "local-session") {
      // A bad replacement key must not destroy an already-working session.
      if (!hadValidSession) markLocalSignedOut();
      return false;
    }
    applyLocalSession(Number(body?.expires_in));
    setToken("");
    return true;
  } catch {
    if (!hadValidSession) markLocalSignedOut();
    return false;
  }
}

/** Revoke the server-side session and clear every client-side auth copy. */
export async function signOutLocalSession(): Promise<void> {
  try {
    await fetch(endpoint(LOCAL_SESSION_PATH), {
      method: "DELETE",
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      keepalive: true,
    });
  } catch {
    /* Clearing the client is still required if the backend is unavailable. */
  }
  invalidateLocalSession();
  setToken("");
  markLocalSignedOut();
}

export class ApiError extends Error {
  status: number;
  detail: string;
  body: Json;

  constructor(message: string, status: number, body: Json = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
    this.detail =
      typeof body?.detail === "string"
        ? body.detail
        : typeof body?.message === "string"
          ? body.message
          : message;
  }
}

/**
 * Request activity, published for the companion.
 *
 * One bounded listener set, fed only by the request this module really makes.
 * A subscriber may not throw into the caller's request path.
 */
export type ApiActivity = {
  phase: "start" | "ok" | "error";
  method: string;
  path: string;
  status?: number;
  message?: string;
  /** The backend's own record id for a completed write, when it supplied one. */
  recordId?: string;
  at: number;
};

/**
 * Pick the identity the backend actually returned. The companion uses this to
 * label a completed task by its real record, never by a client-invented id.
 */
function responseRecordId(body: Json): string | undefined {
  if (!body || typeof body !== "object") return undefined;
  for (const key of [
    "cycle_id",
    "forecast_id",
    "watchlist_id",
    "decision_id",
    "execution_id",
    "order_id",
    "run_id",
    "task_id",
    "id",
  ]) {
    const value = body[key];
    if (typeof value === "string" && value.trim()) return value.trim().slice(0, 96);
    if (typeof value === "number" && Number.isFinite(value)) return String(value);
  }
  return undefined;
}

const activityListeners = new Set<(activity: ApiActivity) => void>();

export function onApiActivity(listener: (activity: ApiActivity) => void): () => void {
  activityListeners.add(listener);
  return () => {
    activityListeners.delete(listener);
  };
}

function publishActivity(activity: ApiActivity): void {
  activityListeners.forEach((listener) => {
    try {
      listener(activity);
    } catch {
      /* observation must never break the request it observes */
    }
  });
}

export function getToken(): string {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setToken(token: string): void {
  try {
    if (token.trim()) window.sessionStorage.setItem(TOKEN_KEY, token.trim());
    else window.sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* session storage can be unavailable in hardened browsers */
  }
}

export function hasApiAccess(): boolean {
  // Do not call a loopback tab connected before its cookie exchange succeeded.
  return Boolean(getToken()) || hasLocalSession();
}

function endpoint(path: string, params?: Record<string, string | number | boolean | null | undefined>): string {
  const url = `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  if (!params) return url;
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    query.set(key, String(value));
  }
  const suffix = query.toString();
  return suffix ? `${url}?${suffix}` : url;
}

function describe(status: number, body: Json): string {
  if (typeof body?.detail === "string") return body.detail;
  if (body?.detail && typeof body.detail === "object" && typeof body.detail.message === "string") return body.detail.message;
  if (typeof body?.message === "string") return body.message;
  if (status === 401) return "Authentication is required. Add your API token in Settings.";
  if (status === 403) return "This action is not permitted.";
  if (status === 404) return "That record no longer exists.";
  if (status === 422) return "The backend rejected the request fields.";
  if (status === 429) return "Too many requests. Wait a moment and try again.";
  if (status >= 500) return "The NovaMarket backend could not complete the request.";
  return `Request failed (${status}).`;
}

async function request<T>(
  method: string,
  path: string,
  options: {
    params?: Record<string, string | number | boolean | null | undefined>;
    body?: Json;
    signal?: AbortSignal;
    timeoutMs?: number;
    operatorToken?: string;
    /** Background telemetry is real network work but not an operator task. */
    observe?: boolean;
  } = {},
): Promise<T> {
  await ensureLocalSession();

  const timeout = AbortSignal.timeout(options.timeoutMs ?? 25_000);
  const signal = options.signal
    ? AbortSignal.any([options.signal, timeout])
    : timeout;

  const observed = options.observe !== false;
  if (observed) publishActivity({ phase: "start", method, path, at: Date.now() });

  let response: Response | null = null;
  let retried = false;
  let usedLocalSession = false;
  while (true) {
    const token = getToken();
    const localSession = hasLocalSession();
    usedLocalSession = localSession;
    // The cookie is the stronger local credential. Omitting a stale pasted token
    // also stops it from overriding the working loopback identity.
    const headers = authHeadersFor(token, localSession, options.operatorToken);
    if (options.body !== undefined) headers["Content-Type"] = "application/json";

    try {
      response = await fetch(endpoint(path, options.params), {
        method,
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        signal,
        // Same-origin only: the SSE session endpoint must be allowed to set its
        // HttpOnly cookie, while a cross-origin API keeps its bearer-only model.
        credentials: "same-origin",
      });
    } catch (error: any) {
      if (error?.name === "AbortError") throw error;
      if (error?.name === "TimeoutError") {
        if (observed) publishActivity({ phase: "error", method, path, status: 0, message: "timed out", at: Date.now() });
        throw new ApiError("The NovaMarket backend did not answer in time.", 0);
      }
      if (observed) publishActivity({ phase: "error", method, path, status: 0, message: "unreachable", at: Date.now() });
      throw new ApiError(
        "Cannot reach the NovaMarket backend. Check the API origin and that the service is running.",
        0,
      );
    }

    // Only a GET may be replayed. A write might have reached the backend before
    // its session was rejected, so retrying it could duplicate a side effect.
    if (
      shouldRetryAfter401({
        status: response.status,
        method,
        hadLocalSession: localSession,
        alreadyRetried: retried,
        signedOut: isLocalSignedOut(),
      })
    ) {
      retried = true;
      invalidateLocalSession();
      // A restart replaces the in-memory session AND the instance identity.
      // Refresh both before one safe replay; a different target is surfaced as
      // a stale-stack error rather than silently authenticating to it.
      await verifyBackendIdentity(true);
      if (await ensureLocalSession()) continue;
    }
    break;
  }

  if (!response) {
    throw new ApiError("The NovaMarket backend did not answer.", 0);
  }
  const text = await response.text();
  let body: Json = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  if (!response.ok) {
    if (response.status === 401) {
      // A backend restart invalidates its in-memory sessions. Drop the stale
      // cookie state; the next deliberate request may exchange again unless
      // the user explicitly signed out.
      if (usedLocalSession) invalidateLocalSession();
      window.dispatchEvent(new CustomEvent("novamarket:unauthorized"));
    }
    if (observed) {
      publishActivity({
        phase: "error",
        method,
        path,
        status: response.status,
        message: describe(response.status, body),
        at: Date.now(),
      });
    }
    throw new ApiError(describe(response.status, body), response.status, body);
  }
  if (observed) {
    publishActivity({
      phase: "ok",
      method,
      path,
      status: response.status,
      recordId: responseRecordId(body),
      at: Date.now(),
    });
  }
  return body as T;
}

export function apiGet<T = Json>(
  path: string,
  params?: Record<string, string | number | boolean | null | undefined>,
  signal?: AbortSignal,
  options: { operatorToken?: string; observe?: boolean } = {},
): Promise<T> {
  return request<T>("GET", path, {
    params,
    signal,
    operatorToken: options.operatorToken,
    observe: options.observe,
  });
}

export function apiPost<T = Json>(
  path: string,
  body: Json = {},
  signal?: AbortSignal,
  options: { timeoutMs?: number; operatorToken?: string; observe?: boolean } = {},
): Promise<T> {
  return request<T>("POST", path, {
    body,
    signal,
    timeoutMs: options.timeoutMs,
    operatorToken: options.operatorToken,
    observe: options.observe,
  });
}

export function apiPut<T = Json>(
  path: string,
  body: Json = {},
  signal?: AbortSignal,
  options: { timeoutMs?: number; operatorToken?: string } = {},
): Promise<T> {
  return request<T>("PUT", path, {
    body,
    signal,
    timeoutMs: options.timeoutMs,
    operatorToken: options.operatorToken,
  });
}

export function apiDelete<T = Json>(
  path: string,
  signal?: AbortSignal,
  options: { operatorToken?: string } = {},
): Promise<T> {
  return request<T>("DELETE", path, { signal, operatorToken: options.operatorToken });
}

export function newIdempotencyKey(prefix = "web"): string {
  const random =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${random}`;
}
