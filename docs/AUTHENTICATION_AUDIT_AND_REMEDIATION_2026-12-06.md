# Local Authentication Audit and Remediation — 2026-12-06

## 1. Initial repository and runtime state

- Repository root: `C:/Users/NARASIMHA/OneDrive/Desktop/NovaControl`
- Root worktree: `main`, HEAD `f62b8e2`; **63 tracked files modified** and many
  untracked evidence/report files already present before this task.
- Nested NovaMarket worktree: `feature/novamarket`, HEAD `f742379`; **46 tracked
  files modified** plus untracked Stage C/Extra/Universe/Service work. Those
  changes were preserved; nothing was reset, stashed, cleaned, committed,
  pushed or deployed.
- No listener existed on 5173 or 8011 at audit start. Active listeners were the
  concurrent Group 1/other work on **8022**, **8003**, **5174** and **5175**.
  They were left untouched. The isolated audit stack used **18011** (API) and
  **15173** (Vite).
- `novamarket/tmp` contained only the existing 102 KB
  `host_pipeline_evidence/` directory before this task.

## 2. Historical defect matrix

| # | Historical item | Verdict before | Verdict now | Evidence / remaining behavior |
|---|---|---|---|---|
| 1 | Startup identity and stale-stack guard | PARTIALLY FIXED | **FIXED** | `GET /health` now returns `service`, `api_version`, `build`, `instance_id`, `started_at`, backend `origin`, and non-secret `auth` metadata. The UI verifies this contract, shows a “Wrong backend connected” banner, and retries explicitly. Vite now proxies `/health`; before this task it served SPA HTML. |
| 2 | Real logout and server-side revocation | PARTIALLY FIXED | **FIXED** | `DELETE /market/local-session` revokes the hashed server token, clears the HttpOnly cookie with `Max-Age=0`, and returns `revoked`. Sign-out clears sessionStorage, local state and both sign-in dialogs. `localStorage["novamarket.localSignedOut"]` is a non-secret marker, not a key. Reload stays signed out; a deliberate exchange creates a new session. |
| 3 | Restrict Vite admin-key injection | OPEN | **FIXED** | `vite.config.ts` injects `Authorization` only for `POST /market/local-session`; no `X-Autonomy-Operator-Token` injection remains. A cookie-less `/market/status` through the proxy returns 401, proving ordinary requests no longer receive the admin key. |
| 4 | Immediate pasted-key exchange | PARTIALLY FIXED | **FIXED** | Loopback Settings/AuthDialog exchange the pasted key immediately, clear the input and sessionStorage on success, and keep only the HttpOnly cookie. Remote/non-loopback still uses the tab-scoped bearer contract. Invalid replacement keys do not destroy an existing valid session. |
| 5 | Consistent launcher/backend credential discovery | PARTIALLY FIXED | **FIXED** | `NOVACONTROL_ADMIN_TOKEN_FILE` is the explicit file contract; no implicit search and no fail-open. `start.ps1` exports the path, Vite reads the same path, and `/health` reports `admin_credential_source` (`environment`/`file`) without the value or path. Launcher output no longer falsely says “API authentication is OFF” when an admin key is active. |
| 6 | Consolidate nested/top-level auth | OPEN | **PARTIALLY FIXED / DEFERRED** | The two applications remain separate entry points with distinct cookies. This is not an auth conflict for the NovaMarket launcher, and a broad refactor was explicitly not justified. Their contracts now agree on loopback-only exchange, cookie-only steady state, admin-as-local-operator and explicit logout. Full consolidation remains a future architectural decision. |
| 7 | Session renewal and safe 401 recovery | OPEN | **FIXED** | The browser renews before expiry (20% of TTL, capped at 60s, minimum 5s). On a 401 it refreshes backend identity, exchanges once, and replays **only a GET**. POST/PUT/PATCH/DELETE are never replayed, so financial or state-changing requests cannot duplicate effects. |
| 8 | Auth regression tests and origin hardening | PARTIALLY FIXED | **FIXED for remediated scope** | Added tests for identity metadata, logout/revocation/re-mint, cross-site writes, WebSocket acceptance/rejection, token-file discovery, header suppression, GET-only replay and identity validation. `Sec-Fetch-Site: cross-site` is refused by the origin guard. |

### Additional defects found during the audit

1. **WebSocket authorization bypass (P0/P1).** `/ws/events` accepted every
   client because the HTTP auth middleware does not cover WebSocket
   handshakes. It now authenticates before `accept()`, accepts the loopback
   local-session cookie or a bearer/admin credential only, refuses anonymous
   handshakes with close code `1008`, and rejects remote cookie use.
2. **`WebSocket` annotation was not globally importable.** FastAPI therefore
   resolved the handshake parameter as a query field. The connection is now a
   real WebSocket route; the previously hidden defect surfaced in the new test.
3. **Vite did not proxy `/health`.** The identity handshake would have read the
   SPA shell as JSON. `/health` is now proxied; the isolated live check returns
   the backend identity JSON.
4. **Missing `Vary`/CSRF metadata coverage.** Existing origin checks were
   strengthened with `Sec-Fetch-Site`; no remote trust was broadened.

## 3. Changes implemented

### Backend

- `novamarket/src/novacontrol/api/auth.py`
  - `NOVACONTROL_ADMIN_TOKEN_FILE` discovery with `admin_token_source` metadata.
  - `LocalSessionTokens.expires_in()` for non-secret session-expiry reporting.
- `novamarket/src/novacontrol/api/app.py`
  - Enriched public `/health` identity/auth handshake.
  - `DELETE /market/local-session` logout/revocation and matching cookie clear.
  - WebSocket handshake authentication for `/ws/events`.
  - Top-level `WebSocket`/`WebSocketDisconnect` imports so FastAPI resolves the
    route signature.
- `novamarket/src/novacontrol/api/middleware.py`
  - Refuses `Sec-Fetch-Site: cross-site` state-changing requests even when the
    Origin header is absent or unhelpful.
- `novamarket/src/novacontrol/api/models.py`,
  `route_consumers.py`, `docs/API.md`
  - Registered the `DELETE /market/local-session` contract and regenerated
    reference metadata.

### Frontend

- `novamarket/web/vite.config.ts`
  - Admin key injected only into the exchange request; `/health` proxy added;
    explicit credential file path supported.
- `novamarket/web/src/authPolicy.ts` (new)
  - Pure header, identity-validation, renewal and GET-only retry policy.
- `novamarket/web/src/api.ts`
  - Identity handshake, stale/wrong-target detection, automatic bootstrap with
    file/proxy credential, immediate pasted-key exchange, real sign-out,
    sign-out persistence, pre-expiry renewal and one safe GET replay.
- `novamarket/web/src/App.tsx`
  - Global wrong-backend banner and retry; loopback AuthDialog exchanges and
    clears the key; explicit Sign out control.
- `novamarket/web/src/pages/System.tsx`
  - Settings shows backend origin, build, instance, credential source, session
    expiry; loopback Save exchanges immediately; sign-out uses the server.
- `novamarket/start.ps1`
  - Exports the admin token file path and one `NOVAMARKET_BUILD_ID`; reports the
    loopback admin session instead of the misleading “authentication OFF” line.

### Tests and docs

- `novamarket/tests/test_novamarket_autonomy.py`
- `novamarket/tests/test_security_remediation.py`
- `novamarket/web/tests/auth-policy.test.ts` (new)
- `novamarket/docs/API_GUIDE.md`
- `novamarket/docs/CONFIGURATION.md`
- `novamarket/docs/STATUS.md` (dated auth section)
- This report.

## 4. Verification

### Focused backend

- `tests/test_novamarket_autonomy.py` + `tests/test_security_remediation.py` —
  **52 passed** in 78.86s in the final combined run, including the loopback
  exchange/logout/SSE/WebSocket tests and the token-file test.
- `tests/test_novamarket_api.py::NovaMarketRouteContractTests` and
  `tests/test_web_api.py::CommandExecutionApiTests` — **20 passed, 377
  subtests passed**.
- `python -m py_compile` on all changed backend modules — exit 0.
- `scripts/generate_api_reference.py --check` — in sync, **956 routes**.

### Focused frontend

- `npm run build` — exit 0.
- `node --test tests/auth-policy.test.ts` — all tests passed.
- TypeScript production build included the new identity/exchange code.

### Isolated live runtime

API `http://127.0.0.1:18011`, Vite `http://127.0.0.1:15173`, using the
persisted `.runtime/admin-token` through `NOVACONTROL_ADMIN_TOKEN_FILE`:

- `/health` through the Vite proxy returned `service=novamarket`,
  `origin=http://127.0.0.1:18011`, admin source `file`.
- `POST /market/local-session` with **no browser credential** returned 200 and
  set `novamarket_local_session` with `HttpOnly`, `SameSite=strict`,
  `Max-Age=3600`, `Path=/`.
- Cookie-only `/market/status`, `/market/autonomy/status` and
  `POST /events/session` all returned 200.
- Health with the cookie reported `local_session_valid=true`,
  `local_session_expires_in≈3598`, `credential_source=local-session`,
  `operator_authorized=true`.
- Cookie-less `/market/status` through the proxy returned **401**, proving the
  Vite proxy no longer injects the admin key into ordinary requests.
- `DELETE /market/local-session` returned 200 / `revoked=true`, cleared the
  cookie, and the next status request returned 401. A deliberate new exchange
  returned 200 and restored access.
- Cross-site mutation (`Origin: https://hostile.example`,
  `Sec-Fetch-Site: cross-site`) returned 403.
- Browser at `#/autonomy`: **API connected**, operator **Verified**, **Controls
  Enabled**, no wrong-backend banner and no auth-required banner.
- Browser state before sign-out: `document.cookie` empty, sessionStorage token
  absent, localStorage contained no admin key.
- Browser sign-out: session revoked, `localSignedOut=1`, API key button returned,
  Connect dialog appeared. Reload did **not** recreate a session.
- **Actual 8011/5173 launcher check — deferred on 2026-12-06.** Both ports were
  free, but `start.ps1 --dry-run --api-port 8011 --web-port 5173` selected
  **8022** (active NovaControl) and **5174** (active NovaMarket UI) instead, and
  reported that it would enable NovaMarket on 8022. Those are protected
  concurrent services, so no real launcher run was attempted. The dry-run used
  reads only and changed no service.
- Not performed live: clicking a financial/state-changing control; a deliberate
  browser key re-entry (the admin key was not exposed to the tool transcript).
  Backend re-mint and UI code paths were tested separately.

## 5. Security boundary

- Local session cookie is random (32-byte URL-safe token), hashed at rest,
  HttpOnly, `SameSite=Strict`, `Path=/`, `Secure` on HTTPS, bounded store, TTL.
- Minting and cookie authentication require both a loopback socket peer and a
  loopback `Host`.
- Remote clients cannot mint or use the local cookie. Remote access still
  requires the configured bearer/operator credentials.
- Logout revokes the token server-side and clears the cookie.
- No admin key is written to HTML, localStorage, ordinary request headers,
  cookies or response bodies. The non-secret sign-out marker lives in
  localStorage.
- State-changing requests are not replayed on 401; cross-site writes are
  refused.
- Risk controls, approvals, paper-only execution and explicit confirmations were
  not changed. No financial operation was performed.

## 6. Temporary files and retained evidence

Created only `novamarket/tmp/auth-audit-2026-12-06/` for this task. The three
short-lived session-credential artifacts (`cookies.txt`, `mint.headers`,
`logout.headers`; **1,495 bytes**) were deleted after verification because they
contained a browser session token. The non-secret `api.log`, `web.log` and
`pytest-final.log` are retained with this report for inspection (**116 KB**
allocated). Temporary response bodies and the build
log in the system temp folder were also removed. **9 KB allocated** was
reclaimed from the task directory (the three credential files plus filesystem
slack); the temporary system-folder files were removed too. The pre-existing `novamarket/tmp/host_pipeline_evidence/`
(26 KB on disk) was untouched. No historical evidence directory was deleted
by this task.

## 7. Remaining limitations

- **P3 consolidation is deferred.** NovaControl and NovaMarket still own separate
  local-session cookies. They agree on behavior but are not one implementation;
  a large refactor was intentionally avoided.
- The **full repository suite** was not run. Focused auth, autonomy, route
  contract, web API and frontend checks passed.
- The **actual 8011/5173 launcher stack remains unverified**. On 2026-12-06 the
  ports were free, but the launcher's default scan selected active 8022/5174 and
  would have attempted to enable NovaMarket on 8022; running it would have
  touched protected concurrent services. The isolated 18011/15173 stack is the
  live evidence instead.
- Live browser verification did not perform a deliberate new key entry or any
  state-changing financial action.
- Startup build identity uses `NOVAMARKET_BUILD_ID` (launcher sets the short Git
  revision); a manually launched backend without that variable reports `dev`.

## Final acceptance verdict

**ACCEPTED for the local authentication scope, with the deferred consolidation
noted.** The loopback admin key can be exchanged automatically for a local
session and that session authorizes ordinary REST, autonomy/operator controls,
SSE session minting and WebSocket handshakes without a separate operator token.
The admin key is not exposed in browser storage or ordinary requests, sign-out
is real and durable across reload, stale/wrong backend targets are identifiable,
and remote authentication remains fail-closed.
