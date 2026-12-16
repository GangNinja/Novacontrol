# NM-AUD-01 to NM-AUD-04 — weekend remediation and verification (2026-12-12/13)

## Scope and status

This report covers weekend preparation and isolated verification only. No
production database was changed, no production service was started, stopped or
restarted, no official data was imported, no authorization was created, and
nothing was committed, pushed or deployed. The Monday live session has **not**
been started and needs explicit approval.

## Preflight (read-only)

- Repository: `novamarket`, branch `feature/novamarket`, HEAD `f742379`.
- Worktree: 218 dirty entries, all uncommitted. Preserved. No reset, clean, stash or checkout.
- `git diff --check`: clean (exit 0).
- Production DB hashes unchanged: XNSE `be7f9b93724d…`, XBOM `e4452be8dd12…`.
- Isolated copies: `novamarket/tmp/nm_host_daily_2026-12-12/data/{xnse,xbom}/novamarket.sqlite3`. Row counts match production. Zero orders, fills, intents and authorizations.
- Isolated host config: `tmp/nm_host_daily_2026-12-12/host_isolated.json` (`runtime_actions=false`, `monitoring_actions=true`, `ingest_actions=false`).
- NSE/BSE authorization: none present in either store. Missing by design.
- Old config `tmp/autonomy_core_remediation_2026-12-10/service_acceptance_safe.json` shares the production data directory. Not isolated. Not used.

## Flag effects (read from code, before any launch)

- `runtime_actions`: autonomous start and execution.
- `monitoring_actions`: premarket, market_open and start_monitoring. Can run with runtime actions off.
- `ingest_actions`: official ingest.
- Missing keys default to False.
- The PM scheduler thread (`novacontrol-pm-scheduler`) starts inside the API process (`service.py:10987`), not in the host.

## Implementation verification (focused tests, run this session)

| Suite | Result |
|---|---|
| `tests/test_novamarket_autonomy_lease.py` + `tests/test_novamarket_forecasting.py` | 88 passed, 38 subtests |
| `tests/test_novamarket_autonomy.py` + `tests/test_novamarket_official_bridge.py` + `tests/test_autonomy_orchestrator.py` | 95 passed (127 warnings, FastAPI lifespan deprecation only) |

These suites cover the lease keeper, duplicate owner refusal, expiry recovery,
stale-cycle interruption, the official bridge, and the orchestrator. They pass.
They were not re-read line by line against every requirement of each audit
item, so this is evidence of the existing implementation, not a per-requirement audit.

## Defects

| ID | Finding | Status |
|---|---|---|
| UI-LBL (NM-AUD-03) | Stale labels in `web/src/pages/Service.tsx` | Fixed earlier (uncommitted). Shows "Cycle Stale" and "Decision Not Current". Not viewed in a browser this session. |
| FC-TGT (new) | `ForecastEngine._target_at` adds one calendar day before counting sessions. A Monday pre-open cutoff gives a Tuesday target. Reproduced in the forecast run (03:00 UTC Mon → target Tue 03:00 UTC). | **Fixed.** Rule: the target is the close of the first exchange session not yet closed at the cutoff; a weekday before the close counts today. Regression test `test_weekday_pre_open_cutoff_targets_that_days_session` added and passing (121 forecasting and statistical tests pass). The weekend snapshot (Saturday cutoff) keeps Monday 18:00Z, so forecast values are unchanged. Exchange holidays are still not modeled. |

No other verified defect was reproduced in this session.

## Per-audit verdicts

Verdicts are split: implementation (code and focused tests), isolated acceptance (isolated API/host/DB run), live production acceptance.

### NM-AUD-01 — monitoring lifecycle and lease

- Implementation: PASS (focused lease suite passes).
- Isolated acceptance: NOT RUN this session. Needs an isolated host run with cycles longer than the lease, a 12-hour gap and a restart.
- Live production: PASS WITH LIMITATIONS (2026-12-10; not re-verified).
- **Weekend verdict: PARTIAL.**

### NM-AUD-02 — PM scheduler

- Implementation: PASS for the focused autonomy and orchestrator suites.
- PM takeover: **NOT VERIFIED.** Needs an isolated API process and isolated host on the same isolated data. A host-only test cannot prove it. The API was not started, because the brief requires explicit approval before starting the isolated API.
- Live production: PASS WITH LIMITATIONS (2026-12-10; host-driven PM not run).
- **Weekend verdict: BLOCKED for PM takeover (needs approval to start the isolated API).**

### NM-AUD-03 — stale decision protection

- Implementation: PASS for the focused suites; UI label fix in place.
- Isolated acceptance: PARTIAL. `tests/test_novamarket_at03.py` passes (31 tests), including the stale-cycle refusal (`MONITORING_CYCLE_STALE`) and the one-run-per-cycle idempotency. On the isolated copies (`tmp/nm_aud03_stale_isolated/stale_check_evidence.json`), the latest completed monitoring cycle is 2026-11-27 for both XNSE and XBOM, so it is stale now. Both copies hold 0 execution intents and 0 execution orders. No decision was run on the copies, so no rejection count is recorded. API/UI agreement and the desktop and mobile view were NOT RUN; the Service page was not viewed.
- Live production: PASS WITH LIMITATIONS (2026-12-10).
- **Weekend verdict: PARTIAL.**

### NM-AUD-04 — official bar bridge

- Implementation: PASS for the official bridge suite.
- Isolated checks: PARTIAL. Script `tmp/nm_aud04_bridge_isolated/run_bridge_isolated.py` ran on a new target store under `tmp/` (copies only, no production). Dry run: 209 bars proposed (XNSE 5, XBOM 204). Apply 1: 209 inserted, 0 duplicates, 0 conflicts, 0 skipped, 2 instruments created. Apply 2 (repeat): 0 inserted, 209 duplicates, 0 conflicts, 0 instruments created (idempotent). Results: `tmp/nm_aud04_bridge_isolated/bridge_results.json`. Conflict and timestamp/session rejection were not forced in this run; the suite covers them in `tests/test_nse_bhavcopy.py` and the store tests.
- Live production: NOT VERIFIED (dry run only).
- **Weekend verdict: PARTIAL.**

## Monday forecast

See `docs/MONDAY_OPENING_FORECAST_2026-12-14.md`. The engine forecasts a
close-based next-session return. It has no opening-price model. The forecast is
uncalibrated and is a weekend reference only. Forecast IDs and digests are in that document.

## Open items before any live session

1. FC-TGT: fixed with a regression test (see defect table). Holiday calendar still open.
2. Approve an isolated API + host run for PM takeover (NM-AUD-02).
3. Run isolated stale and bridge checks (NM-AUD-03, NM-AUD-04), and view the Service page on desktop and mobile.
4. Run the full suite only if source changes are made.

No audit is closed by this report. Daily autonomy is **not** claimed.

---

> **Superseded (2026-12-15).** Replaced by `NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md` and `NM_AUD_01`–`NM_AUD_04` reports dated 2026-12-15. The verdicts in this 2026-12-13 report (PARTIAL) are historical and are kept unchanged above.
