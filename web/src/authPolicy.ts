/**
 * Pure authentication decisions shared by the browser client and its tests.
 *
 * Keeping these rules out of the fetch wrapper makes them executable under
 * Node's built-in test runner without a DOM.  They contain no credentials.
 */

export type SessionDeadlines = {
  expiresAt: number;
  refreshAt: number;
  renewWindowMs: number;
};

/** A response is only this product when it carries the current identity contract. */
export function isNovaMarketIdentity(body: any): boolean {
  return Boolean(
    body &&
      body.service === "novamarket" &&
      body.instance_id &&
      body.build &&
      body.auth &&
      typeof body.auth.local_session_valid === "boolean",
  );
}

/** The cookie is the steady-state credential; a pasted token is only a gap-filler. */
export function authHeadersFor(
  token: string,
  localSession: boolean,
  operatorToken?: string,
): Record<string, string> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token && !localSession) headers.Authorization = `Bearer ${token}`;
  if (operatorToken?.trim()) {
    headers["X-Autonomy-Operator-Token"] = operatorToken.trim();
  }
  return headers;
}

/**
 * A 401 may be retried only for a GET whose local session just became stale.
 * Writes are never replayed: the server may already have committed the effect.
 */
export function shouldRetryAfter401(args: {
  status: number;
  method: string;
  hadLocalSession: boolean;
  alreadyRetried: boolean;
  signedOut: boolean;
}): boolean {
  return (
    args.status === 401 &&
    args.method.toUpperCase() === "GET" &&
    args.hadLocalSession &&
    !args.alreadyRetried &&
    !args.signedOut
  );
}

/** Renew shortly before expiry, never on every request. */
export function sessionDeadlines(ttlSeconds: number, now = Date.now()): SessionDeadlines {
  const ttl = Number.isFinite(ttlSeconds) && ttlSeconds > 0 ? ttlSeconds : 3_600;
  const renewWindowMs = Math.min(60, Math.max(5, ttl * 0.2)) * 1_000;
  const expiresAt = now + ttl * 1_000;
  return { expiresAt, refreshAt: expiresAt - renewWindowMs, renewWindowMs };
}
