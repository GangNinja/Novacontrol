# Stage C Remediation Matrix

Companion to `docs/STAGE_C_MASTER_REMEDIATION_REPORT.md`. The original diagnosis
(`docs/STAGE_C_DEFECT_DIAGNOSIS.md`) and the acceptance documents are unchanged.

| ID | Criterion | Confirmed root cause | Evidence | Affected files | Remediation | Tests required | Priority | Status |
|---|---|---|---|---|---|---|---|---|
| R-01 | C1, C2 (PI-12 context) | `_forecast_bars` read `limit=60, ascending=True`, no interval → oldest 60 rows across all intervals | NSE `last_close 1441.300048828125` = 2026-02-18 close; BSE `1337.300048828125` = 2026-11-11 20m close | `decision/pipeline.py` | Interval per horizon (5m short / 1d otherwise), newest-first, chronological, session/timestamp dedupe, ≥21 bars or fail closed | Scoping, ordering, newest close, duplicates, partial exclusion, insufficient history, unscoped adapter | P0 | FIXED AND VERIFIED |
| R-02 | C5 | Control calls only UPDATE the singleton runtime row; no actor, sequence or refused-attempt record | `autonomy/store.py:544` `save_control`; `audit.jsonl` control counts 0/0/0 | `autonomy/store.py`, `autonomy/runtime.py`, `service.py`, `api/app.py` | Schema v5 append-only `autonomy_control_events`; event in the same transaction as the transition; refusals/no-ops recorded without state change; operator principal as actor; shutdown split from stop | Applied chain, refusals, no-op, restart persistence, ordering, atomic rollback, v4→v5 migration, actor | P0 | FIXED AND VERIFIED |
| R-03 | C4, C3 | Unique key includes provider; daily readers did not dedupe by session | Both providers can hold one session; timestamps differ (03:45Z vs 10:00Z) | `marketdata/dedupe.py` (new), `bse_bhavcopy.py`, `strategies/engine.py`, `decision/pipeline.py` | Exchange-local session policy; official bhavcopy preferred; importer skips/append-with-conflict, never overwrites; readers dedupe | Matching session, conflicting values, new session, retry, official preference | P0 | FIXED AND VERIFIED |
| R-04 | C4 | Yahoo `.BO` supplied 8 sessions and omitted 26 Nov | 8 rows, one provider response, 24 Nov holiday | `marketdata/bse_bhavcopy.py` (existing path) | Official BSE import 2026-07-01…11-27 into isolated XBOM; 101 distinct sessions, 26 Nov present, backup taken | Independent read-only count, provenance, 26 Nov presence, integrity | P0 | FIXED (data) — C4 PASS |
| R-05 | C3 | 250 is a bar count per interval, so 5m covered ~3.3 sessions while 20m covers ~13.3 | Backfill XNSE 846 inserted / XBOM 835 inserted via `ingest_history`; **1000/1000 independent 5m components and 250/250 independent recomputes on both exchanges** | `scripts/stage_c_20m_verify.py`, `tmp/r05_backfill_5m.py` | Epoch→ISO normalisation, independent 5m persistence, independent recompute path, consumer contract | Verifier run on both stores; independent-recompute tests; R-01 interval tests | P1 | **PASS** |
| R-06 | C3 | 20m anchor = page minimum, so a 09:20 page shifts the grid | Page 09:20 → shifted 09:20 bucket; with session open → correct 09:35 bucket | `marketdata/providers/yahoo.py` | Anchor on `calendar_by_mic(...).sessions[0].open`; disclose `session_anchor`; page fallback only without a calendar | 09:15, 09:20, missing middle, incomplete tail, multi-session, holiday, metadata | P2 | FIXED AND VERIFIED |
| R-07 | C1, C2 (latency) | One synchronous SQLite commit per bar on the event loop | 500 bars: 696.07 ms peak lag / 500 commits vs 31.42 ms / 1 commit | `marketdata/store.py`, `marketdata/engine.py` | `append_bars` one transaction per provider page; `append_bar` delegates; page-level rollback | Insert/idempotency, conflict, rollback, empty page, benchmark | P2 | FIXED AND MEASURED |
| R-08 | C1, C2 (forecasts) | No registered models; NM-06 horizons (`one_week`) never match decision labels (`5d`) | NSE 248 candles → `bootstrap` active, `fc_42d151e421dd9f79a566`; BSE 200 independent candles → `ewma` active, `fc_33a91daf96df1338b64f`; `models("5d")` returns all 6 on both, bridge `["one_week"]` | `decision/forecast.py` | Single canonical map (`HORIZON_CANONICAL`/`canonical_horizon`), unfiltered-then-canonical lookup, risk bridge canonical both ways, intraday excluded; BSE history extended with 99 official sessions | Horizon compatibility, label-form bridge, train/select/generate on both exchanges, advisory-only, persistence | P1 | **SC-R08-01 FIXED; BOTH EXCHANGES TRAINED** |
| SC-C2-01 | C2 | The NM-06 training series counted duplicate sessions as independent observations (store key includes provider) | XBOM: 108 rows / 101 sessions, 7 duplicates, 4 conflicting closes | `forecasting/engine.py` | `_bars` applies the existing one-close-per-session policy (official bhavcopy wins, never row order) and refuses bars with no exchange session date | Provider-collision, duplicate-vs-minimum, no-session-date, 161-vs-180 windows, 200-session training | P1 | **FIXED AND VERIFIED** (5 tests) |
| R-09 | C1 | Acceptance ambiguity: legitimate HOLD vs required actionable trade | NSE HOLD is non-actionable by design (`pipeline.py:1753`, `:1838`); independent SMA recomputation confirms fast 1373.70 > slow 1365.41 with no fresh cross | none | **Operator selected Option A (2026-11-28)**: a genuine HOLD/NO_SIGNAL satisfies C1; a HOLD caused by missing/stale data, a broken strategy, an exception or an incomplete pipeline does not | Genuineness check (10/10), zero downstream records, error_code empty | P1 | **RESOLVED — OPTION A; C1 PASS** |
| R-10 | C2, C7 | Full-session procedure needs corrected paths and evidence | This report §11; `STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md` §4 | none | Checklist prepared; C2 decision path executed on a backup copy; no live session started | Authorized after-close run (next window 2026-11-30 09:15 IST) | P1 | PREPARED — C7 NOT RUN |

## Criterion status after remediation

| Criterion | Before | After | Reason |
|---|---|---|---|
| C1 — NSE decision path | PARTIAL | **PASS** | Option A applied: `drun_bc6d29c70a787e8f` → `sig_cdf6474bdccdb5c0` → `deval_d0009632fe4e21c1`, measured/fresh, explained, no error; independent SMA recomputation matches; zero proposals/orders (correct for a HOLD) |
| C2 — BSE decision path | PARTIAL | **PASS** | 200 independent candles, `ewma` active, `fc_33a91daf96df1338b64f` consumed by PI-12, and the production strategy now evaluates the BSE data (measured HOLD `sig_cfa30a7fc98cfad0`), superseding the 27 Nov `insufficient_history` block |
| C3 — Timeframes/intervals | PARTIAL | **PASS** | 20m independent 5m coverage 1000/1000 and 250/250 independent recomputes on both exchanges; anchor, ordering and interval scoping fixed |
| C4 — Indian daily bars | PARTIAL | **PASS** | 101 genuine BSE sessions incl. 26 Nov, official provenance, integrity ok |
| C5 — Pause/resume and audit | PARTIAL | **PASS** | Durable append-only control audit, actor, sequencing, restart persistence, atomic transitions |
| C6 — Restart and lease recovery | PASS | **PASS** | AT-01 suite re-run green |
| C7 — Natural lifecycle | NOT VERIFIED | **NOT VERIFIED** | No genuine actionable signal: no 3/9 SMA crossover on 2026-11-26, market closed (weekend), none forced |
| Stage C | OPEN | **OPEN** | C1–C6 PASS; C7 outstanding |
| Stage D | NOT STARTED | **NOT STARTED** | Gate not met |

## Reliability audit findings (2026-11-28)

| ID | Finding | Severity | Status | Control |
|---|---|---|---|---|
| REL-01 | 2026-11-27 completed session missing from both isolated stores | Blocking | Open | `c7_preflight.py` refuses; official import proven on copies |
| REL-02 | No session-completeness guard; price-age gate passes a stale bar series | High | Open (mitigated) | Preflight gate; Stage D `bars_current` check |
| REL-03 | Decision cycle is not date-bound to the evaluated bar session | Medium | Open | C7 must use a fresh cycle and record both dates |
| REL-04 | `HOLD` returned for a flat book when fast > slow | Low | Accepted | Non-actionable; do not change before C7 |
| REL-05 | Strategy 72h age vs short-term NM-08 24h age | Info | Documented | NM-08 is the sole execution authority |
| REL-06 | 2,573 ruff findings repo-wide | Low | Debt | mypy is the gate; no ruff gate configured |

## Post-remediation update — 2026-11-28

| Criterion | Before | After | Evidence |
|---|---|---|---|
| REL-01 — 27 November completeness | BLOCKING | **PASS** | Official NSE/BSE bhavcopy imported; 249/201 sessions; source sha256 `34bcee…`/`d57f37…`; 0 duplicates, 0 OHLCV violations, integrity `ok` |
| REL-02 — completed-bar guard | HIGH / mitigated only in preflight | **PASS (implementation + regression)** | Typed calendar guard before strategy evaluation; NO_ACTION persistence; 21 tests |
| REL-03 — cycle/bar session binding | OPEN | **PASS (implementation + regression)** | `cycle_trading_date`, `bar_session`, completeness payload on evaluations; key unchanged; 5 binding/idempotency tests |
| C7 preflight | NOT READY | **ready=true** | 20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN at 2026-11-28T18:28:50Z |
| C7 natural lifecycle | NOT VERIFIED | **NOT VERIFIED** | 27 Nov HOLD both exchanges; Monday NO SIGNAL; no lifecycle forced |
| Stage C | OPEN | **OPEN** | C1–C6 PASS; C7 outstanding |

## C7 natural lifecycle campaign — 2026-11-29

| Item | Result |
|---|---|
| Last completed session | **2026-11-27** (2026-11-30 not completed at campaign time) |
| NSE signal | **HOLD** — 3/9 SMA 1384.2333/1370.1778; no fresh crossover |
| BSE signal | **HOLD** — 3/9 SMA 1383.1667/1371.9222; no fresh crossover |
| C7 preflight | **ready=true**, 20 PASS / 0 FAIL / 3 NOT RUN / 2 WARN at 2026-11-28T18:51:45Z |
| Live provider / quote / lease | **NOT RUN** — not treated as PASS |
| Operator authorization | **Not requested / not granted** |
| Natural lifecycle | **Not attempted** |
| Orders / fills / proposals / positions | **0 / 0 / 0 / 0** |
| C7 classification | **NOT VERIFIED — NO SIGNAL** |
| Stage C | **OPEN** |

## C7 30 November reassessment — 2026-11-29

| Item | Result |
|---|---|
| 30 Nov session | Calendar-valid, but not completed at 00:31 IST; no bar exists |
| NSE official source | No bhavcopy (`BhavcopyUnavailable`) |
| BSE official source | HTML error response, not a bhavcopy (sha `d3871d4a…`) |
| Ingestion | **0 sessions / 0 bars inserted** |
| Completeness at 30 Nov close | **`missing_session`**, expected 2026-11-30, newest 2026-11-27 |
| C7 preflight | **ready=true**, 20/0/3/2 at 2026-11-28T19:02:26Z |
| Live provider / quote / lease | **NOT RUN** |
| Operator authorization | Not requested / not granted |
| Natural lifecycle | **Not attempted** |
| Orders / fills / proposals / positions | **0 / 0 / 0 / 0** |
| C7 classification | **BLOCKED — 30 NOVEMBER DATA UNAVAILABLE** |
| Stage C | **OPEN** |
