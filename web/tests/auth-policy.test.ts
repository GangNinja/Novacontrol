/**
 * Authentication policy regressions that do not need a browser.
 *
 * Run with: node --test tests/auth-policy.test.ts
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  authHeadersFor,
  isNovaMarketIdentity,
  sessionDeadlines,
  shouldRetryAfter401,
} from "../src/authPolicy.ts";

test("a local session suppresses a stale pasted bearer token", () => {
  const headers = authHeadersFor("stale-admin-key", true);
  assert.equal(headers.Authorization, undefined);
  assert.equal(headers.Accept, "application/json");
});

test("a bearer token is sent only when there is no local session", () => {
  assert.equal(authHeadersFor("api-token", false).Authorization, "Bearer api-token");
  assert.equal(authHeadersFor("", false).Authorization, undefined);
});

test("the explicit operator header is preserved only when supplied", () => {
  assert.equal(
    authHeadersFor("", true, "  operator  ")["X-Autonomy-Operator-Token"],
    "operator",
  );
  assert.equal(authHeadersFor("", true)["X-Autonomy-Operator-Token"], undefined);
});

test("only an eligible GET is replayed after a 401", () => {
  const base = {
    status: 401,
    method: "GET",
    hadLocalSession: true,
    alreadyRetried: false,
    signedOut: false,
  };
  assert.equal(shouldRetryAfter401(base), true);
  assert.equal(shouldRetryAfter401({ ...base, method: "POST" }), false);
  assert.equal(shouldRetryAfter401({ ...base, method: "DELETE" }), false);
  assert.equal(shouldRetryAfter401({ ...base, status: 403 }), false);
  assert.equal(shouldRetryAfter401({ ...base, hadLocalSession: false }), false);
  assert.equal(shouldRetryAfter401({ ...base, alreadyRetried: true }), false);
  assert.equal(shouldRetryAfter401({ ...base, signedOut: true }), false);
});

test("renewal happens before expiry but not on every request", () => {
  const now = 1_000_000;
  const hour = sessionDeadlines(3_600, now);
  assert.equal(hour.expiresAt, now + 3_600_000);
  assert.ok(hour.refreshAt < hour.expiresAt);
  assert.ok(hour.refreshAt > now);

  const short = sessionDeadlines(10, now);
  assert.ok(short.renewWindowMs >= 5_000);
  assert.ok(short.refreshAt < short.expiresAt);
});

test("only a current NovaMarket identity payload is accepted", () => {
  const current = {
    service: "novamarket",
    instance_id: "abc",
    build: "rev",
    auth: { local_session_valid: false },
  };
  assert.equal(isNovaMarketIdentity(current), true);
  assert.equal(isNovaMarketIdentity({ status: "ok", ui_version: "x" }), false);
  assert.equal(isNovaMarketIdentity({ ...current, service: "novacontrol" }), false);
  assert.equal(isNovaMarketIdentity({ ...current, instance_id: undefined }), false);
  assert.equal(isNovaMarketIdentity({ ...current, auth: {} }), false);
});

test("the Vite proxy injects the admin key only for the session exchange", () => {
  const source = readFileSync(new URL("../vite.config.ts", import.meta.url), "utf8");
  assert.ok(source.includes('path !== "/market/local-session"'));
  assert.ok(!source.includes("X-Autonomy-Operator-Token"));
});
