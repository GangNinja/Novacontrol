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

## C7 full-session attempt — 2026-11-30 pre-market / early-session

| Item | Result |
|---|---|
| Baseline | `feature/novamarket` @ `f7423795`; pre-existing changes preserved |
| Calendar | NSE/BSE scheduled 09:15–15:30 IST; `pre_open` at 09:06; calendar coverage verified |
| Preflight | `ready=true`; 20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN / 2 WARN |
| Provider | Yahoo returned valid INR responses for XNSE `.NS` and XBOM `.BO` |
| Quote freshness | NSE fresh (age 4.057 sec); BSE stale (65.33 h; NM-08 limit 24 h) |
| Runtime / lease | Both stopped, empty owner/lease, auto-start disabled; no acquisition/renewal run |
| Runtime portfolio configuration | `portfolio_ids=[]` in both isolated stores; startup readiness incomplete |
| Operator authorization | Not requested/granted; mandatory readiness gates failed |
| Runtime, monitoring, ingestion, cycle, risk/execution, lifecycle | Not run |
| Database state | Integrity `ok`; hashes unchanged; 0 orders/fills/positions; four historical ledger entries per DB |
| C7 | **BLOCKED — BSE quote stale and runtime portfolios not selected** |
| Stage C | **OPEN**; Stage D not started |

Full evidence: `docs/STAGE_C_C7_FULL_SESSION_ACCEPTANCE_2026_11_30.md` and `tmp/stage_c_c7_full_session_2026_11_30/`.

## C7 blocker remediation — 2026-11-30

| ID | Criterion | Confirmed root cause | Evidence | Affected files | Remediation | Tests required | Priority | Status |
|---|---|---|---|---|---|---|---|---|
| R-11 | C7 quote freshness (XBOM) | Yahoo `.BO` is a 900 s delayed feed and the 09:20:03 IST probe ran 5 min after the open, so no Monday BSE print existed yet and the newest observation was Friday's 15:59:58 IST close (65.33 h) | `tmp/stage_c_c7_blocker_remediation_2026_11_30/probe_bse_quote.json`; `.BO` returned 09:20:42 IST at 09:35 and 09:44:07 IST at 09:59 (900.46 s) | none (provider behaviour, mapping verified correct) | Read-only re-probe confirms the mapping and the delay; the gate now refuses an earlier-session print while the market is open and accepts a real quote only within the provider's declared delay + grace; NM-08's 24 h ceiling unchanged | Fresh/stale quote, previous-session-while-open, provider failure, delay policy | P0 | **RESOLVED — no fresh feed defect; timing explained, fresh quote verified** |
| R-12 | C7 portfolio configuration | `autonomy_config` was seeded with `portfolio_ids='[]'` and had **no mutation door**, so the intended book was never selected; the decision pipeline silently falls back to every active portfolio | `portfolio_selection.json`; one active INR 100,000 paper portfolio per store | `autonomy/store.py` (`set_portfolio_ids`), `autonomy/portfolio_config.py` | Validated selection door (stopped/unleased only, no blank/duplicate ids, only the three columns touched); both stores set to their own exchange's portfolio with byte-identical backups and checksums | Apply/preserve/refuse; closed/unfunded/wrong-currency; unknown id; leased runtime | P0 | **FIXED — both environments configured** |
| R-13 | C7 readiness gate | `ready = not overall_blockers`, and blockers were appended only for a missing daily session; NOT RUN/WARN were advisory and `portfolio_ids` was never checked | Historical `ready=true` with 20/0/0/3 NOT RUN/2 WARN (`pre_market_c7_preflight.json`) | `autonomy/readiness.py`, `novamarket/preflight.py`, `scripts/c7_preflight.py` (new) | Fail-closed aggregator over explicit mandatory prerequisites; unknown status → BLOCKED; missing required check → BLOCKED; every unmet item named; historical 20/3/2 fixture now yields `ready=false` | PASS/WARN/NOT RUN/BLOCKED/FAIL matrix, mandatory vs optional, justification rule, missing-required, duplicates, 20/3/2 fixture, per-exchange C7 cases | P0 | **FIXED AND VERIFIED** (34 tests) |

## C7 full-day campaign — 2026-12-01 scheduling gate

- Common session selected: 2026-12-01 (NSE + BSE calendars open 09:15–15:30 IST).
- Revalidation at 10:29:53 IST on 2026-11-30: 34 mandatory PASS, no blockers; quote evidence applied only to the 2026-11-30 open session.
- Campaign status: **BLOCKED before operator authorization**. Current preflight makes mandatory calendar and quote checks fail/block before the open, but campaign authorization must precede 09:15 for full-session coverage.
- No runtime, lease, cycle, order, fill, position, official-bar import, or Stage D action was performed. C7 remains NOT VERIFIED; Stage C OPEN.
- Evidence: `tmp/stage_c_c7_full_day_acceptance_2026_12_01/README.md` and `preflight_revalidation_2026_11_30.json`.

## Autonomous session orchestrator — 2026-11-30

| ID | Criterion | Confirmed root cause | Evidence | Affected files | Remediation | Tests required | Priority | Status |
|---|---|---|---|---|---|---|---|---|
| R-14 | Market-status-first daily operation | No daily authority classified an exchange before prechecks; the app auto-started the AT-01 runtime without consulting the calendar, and there was no explicit special/emergency/halt state machine | `tmp/stage_c_autonomous_session_orchestrator/README.md`; holiday dry run | `autonomy/market_status.py`, `autonomy/orchestrator.py` (new) | Ten explicit states with permitted actions and legal transitions; calendar + sourced notices; closed days run no precheck/quote/lease/runtime/cycle | Weekday/weekend/both holidays, per-exchange holiday, special/Muhurat, changed timings, emergency, halt, unavailable calendar, conflicting notices, transitions | P0 | **IMPLEMENTED — unit verified; real session NOT VERIFIED** |
| R-15 | Preflight timing conflict | The single full gate required `calendar_coverage` and live quote PASS, which is impossible before 09:15, so a full-session authorization before the open could never pass | `tmp/stage_c_c7_full_day_acceptance_2026_12_01/`; this campaign's 09:05 dry run | `novamarket/preflight.py` | Staged readiness A–E; market-open checks explicitly DEFERRED (`NOT RUN`, optional, `deferred_to=market_open`) at stages A–C and mandatory at D/E; full gate unchanged | Stage B before open, Stage D at open, deferred rows named, full gate still blocks, stale/future/missing/wrong-mapping quotes | P0 | **RESOLVED — Stage B PASSes at 09:05 on both real environments** |
| R-16 | Recurring paper-only operator authorization | Only a transient `operator_authorized` flag/env token existed; no persistent, scoped, revocable grant survived restarts or binding to configuration | `autonomy/authorization.py`; store audit tables | `autonomy/authorization.py`, `autonomy/store.py` | Durable grant over exchanges/portfolios/instruments + strategy/risk/execution fingerprints; recurring and paper-only enforced at construction; missing/expired/revoked/scope-change blocks; grant/revoke audited | Missing, valid, expired, not-yet-effective, revoked, scope change, exchange, portfolio, live/broker refusal, audit | P0 | **IMPLEMENTED — unit verified; no operator grant exists yet** |

## Autonomous ranked universe and manual paper trading — 2026-11-30

| ID | Criterion | Root cause | Evidence | Affected files | Remediation | Tests | Priority | Status |
|---|---|---|---|---|---|---|---|---|
| R-17 | Exchange-specific Top 20 / Bottom 20 | No ranking existed; OrderBlock/TradingWatch produced boards but nothing persisted an eligible, explained universe, and Bottom 20 had no analytic definition | `tmp/novamarket_platform_acceptance/ranking_refresh.json` | `novamarket/universe/{ranking,store,service}.py` (new) | Nine weighted components over stored closed bars, eligibility before scoring, no padding, per-exchange isolation, run history | 19 ranking/universe tests | P0 | **IMPLEMENTED — live run produced NSE top RELIANCE +62.2; full-market coverage NOT VERIFIED (1 loaded instrument)** |
| R-18 | Additional user-selected universe | No selection store, no duplicate rule, no combined universe | `ranking_refresh.json`; unit tests | `novamarket/universe/service.py` | Durable selections merge into one exchange universe; a ranked instrument gains `USER_SELECTED` without a second row; removal keeps automatic membership | dedupe, outside-ranking, removal, persistence, mismatch | P0 | **IMPLEMENTED — unit verified** |
| R-19 | Manual paper trading | The only order door required a pre-existing approved proposal; no manual intent, attribution or confirmation | `manual_preview_risk_blocked.json` | `novamarket/manual.py` (new), `execution/engine.py`, `service.py`, API | Manual intent is normalised, previewed with real fees and NM-08 risk, confirmed by the operator, then submitted as a `man_` proposal through the same NM-10 executor; orders carry `source=MANUAL` | 12 manual tests | P0 | **PARTIAL — preview and risk rejection verified live; no reconciled fill (NM-08 refused for a neutral forecast)** |
| R-20 | Autonomous engine scoped to the universe | AT-02 monitoring read the whole configured universe | `ranking_refresh.json` | `service.py` (`_autonomy_universe`) | Monitoring's `universe` seam now returns persisted ranking members plus selections, falling back to configuration before any ranking exists | unit + regression | P0 | **IMPLEMENTED — not exercised in a live session** |
