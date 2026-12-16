# NovaMarket — Stage C Acceptance Readiness Checklist

Date: 2026-11-27, updated 2026-11-28. **C1 and C2 are now closed; C7 is prepared
and not executed.** No live session, proposal, order or fill has been produced.
Ticking every box below authorizes nothing; the operator must still authorize
the C7 session itself.

Scope: Indian exchanges only (XNSE, XBOM). NYSE remains deferred and untouched.

## Closeout status (2026-11-28)

| Criterion | Status | Evidence |
|---|---|---|
| C1 | **PASS** | Operator Option A; `drun_bc6d29c70a787e8f` → `sig_cdf6474bdccdb5c0` → `deval_d0009632fe4e21c1`; independent SMA recomputation (fast 1373.70 > slow 1365.41, no fresh cross); measured/fresh, no error, zero downstream records |
| C2 | **PASS** | 200 independent BSE candles; `ewma` active; `fc_33a91daf96df1338b64f` consumed by PI-12; production strategy evaluation `sig_cfa30a7fc98cfad0` (measured HOLD) supersedes the 27 Nov `insufficient_history` block |
| C3–C6 | **PASS** | unchanged; C3 re-verified 250/250 + 1000/1000 on both current stores |
| C7 | **NOT VERIFIED** | no 3/9 SMA crossover on 2026-11-26; market closed; none forced |

Evidence: `docs/STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md`,
`tmp/stage_c_remediation_evidence/{c1_genuine_hold,c2_bse_strategy_run,c2_bse_decision_run}.json`,
`tmp/stage_c_remediation_evidence/c3_20m_recheck_{xnse,xbom}.json`.

## 0. Non-negotiable invariants for the run

- [ ] Paper-only. No broker adapter, no order placement, no live execution.
- [ ] NM-08 risk limits and NM-10 paper execution are unmodified.
- [ ] Fail-closed behaviour is kept: insufficient history → no decision, never a
      synthetic bar, never a borrowed NSE price for BSE.
- [ ] 14-close SMA minimum and the 80-bar/140-bar training minimums are
      unchanged.
- [ ] Only the isolated acceptance stores are written. The normal user financial
      store and user configuration are never opened.
- [ ] No commit, push, deploy, reset, clean or stash as part of acceptance.
- [ ] Any ambiguous outcome is reported as ambiguous, never rounded up to PASS.

## 1. Engineering preconditions (all met)

- [ ] R-01 interval-scoped decision context (`5m` short_term, `1d` otherwise;
      newest-first, chronological, deduplicated, ≥21 complete bars or none).
- [ ] R-02 schema v5 `autonomy_control_events` with actor, sequence, refusals and
      transactional mode changes.
- [ ] R-03 one-close-per-session policy, official bhavcopy preferred, conflicts
      recorded and never overwritten.
- [ ] R-04 BSE daily history present (108 rows across 101 sessions, 2026-07-01 … 11-26).
- [ ] R-05 20m independently corroborated: 1000/1000 5m components and 250/250
      independent recomputes on both exchanges.
- [ ] R-06 20m grid anchored on the exchange session open.
- [ ] R-07 one transaction per provider page (696 ms → 31 ms peak loop lag).
- [ ] SC-R08-01 canonical horizon map; **both** NSE and BSE forecasts selectable by PI-12 (see `STAGE_C_C1_C2_C7_FINAL_EVIDENCE.md` §2).
- [ ] 35 focused Stage C tests green; per-file suite matrix recorded in
      `STAGE_C_FINAL_TEST_REPORT.md`.
- [ ] Independent-recompute verifier tests green.
- [ ] API reference in sync (936 routes); `PRAGMA integrity_check` = ok on both
      isolated stores.

## 2. Data preconditions to re-check immediately before the run

Run read-only; do not repair anything silently.

- [ ] XNSE store: daily bars > 14, latest completed session is the previous
      trading day, `PRAGMA integrity_check` = ok.
- [ ] XBOM store: 200 independent daily candles (207 rows, one per session),
      latest official bhavcopy is the previous trading day,
      `PRAGMA integrity_check` = ok, 0 OHLCV violations.
- [ ] No duplicate session close in either store (`dedupe` report empty).
- [ ] `2026-11-27` (or the run date) has a published bhavcopy **after** the
      close; if not, the session is intraday and C7 cannot be evaluated.
- [ ] Exchange calendar says the run date is a trading day and shows any early
      close.
- [ ] XNSE selected model still `active`; its stored `one_week` forecast still
      retrievable by id (`fc_42d151e421dd9f79a566`).
- [ ] XBOM selected model `ewma` still `active`; forecast
      `fc_33a91daf96df1338b64f` still retrievable; `models("5d")` still returns
      all six models.

## 3. Pre-run captures (immutable evidence)

- [ ] SHA-256 of `novamarket.sqlite3` (+ `-wal`, `-shm`) for both isolated
      stores, written to `tmp/stage_c_remediation_evidence/acceptance_<date>/`.
- [ ] Row counts per interval per exchange.
- [ ] `PRAGMA integrity_check` output text.
- [ ] Git worktree state (`git status --porcelain`) captured, not changed.

## 4. Sequence (after-close only)

1. [ ] Start each runtime on its own isolated store and port; `auto_start=false`.
2. [ ] Verify `GET /status` reports the expected store, portfolio and strategy,
       and `model_configured` honestly.
3. [ ] Capture the close (official bhavcopy preferred for XBOM).
4. [ ] Run **one** decision evaluation per exchange; record the full context
       (bars used, interval, strategy signal, forecast id if any, risk bridge).
5. [ ] If a non-HOLD actionable signal appears, follow the paper path only:
       proposal → NM-08 risk assessment → NM-10 paper execution. Record every
       refusal verbatim.
6. [ ] Exercise pause → resume → stop through the API; read back the control
       event chain and confirm actor, sequence and no-op/refusal rows.
7. [ ] Restart one runtime and confirm lease/restart recovery (C6 regression).
8. [ ] Stop both runtimes; confirm no listener remains on the acceptance ports.
9. [ ] Post-run SHA-256, row counts and integrity check.

## 5. Evidence required per criterion

| Criterion | Evidence that must exist before it can be marked PASS |
|---|---|
| C1 | Complete NSE decision record: bars + interval, strategy evaluation, signal, decision, non-actionable reason or proposal; operator's interpretation (R-09 A or B) recorded — **satisfied under Option A** |
| C2 | Same for XBOM on genuine BSE data; forecast leg present (`ewma` active, `fc_33a91daf96df1338b64f`, bridge `one_week`) — **satisfied: measured decision evaluation on 200 candles** |
| C3 | 20m verifier output re-run after the session; interval scoping still correct |
| C4 | Official bhavcopy provenance for the session; no synthesised bar |
| C5 | Control-event chain for pause/resume/stop incl. actor and refusals |
| C6 | Restart/lease recovery evidence from the run |
| C7 | A naturally eligible paper trade observed end to end, or an explicit statement that the market produced none — never manufactured |

## 6. Abort criteria

Stop and report, do not work around, if any of these occur:

- [ ] Store integrity check fails, or a store path resolves outside the isolated
      acceptance directories.
- [ ] A bar, price or fill would have to be synthesised to continue.
- [ ] The only way to get a signal is to change a threshold, strategy or the
      interpretation of "actionable".
- [ ] A control transition succeeds without an audit event, or an audit event
      exists without its transition.
- [ ] Any code path attempts a broker or live order.
- [ ] The run date has no published close.

## 7. Sign-off (operator)

| Decision | Needed for | State |
|---|---|---|
| R-09 C1 interpretation A (correctness) or B (actionable trade) | C1 | **DECIDED — OPTION A (2026-11-28)**; C1 PASS |
| C3 criterion confirmation (independent 5m) | C3 | **CONFIRMED — 1000/1000 and 250/250 on both stores** |
| BSE forecast scope (wait for sessions / lower minimum / exclude leg) | C2 | **RESOLVED** — 99 official sessions added, `ewma` trained on 200 candles, minimum unchanged; C2 PASS |
| Authorization to run the C7 after-close session | C7 | **NOT GRANTED** (next window 2026-11-30 09:15 IST) |
| Authorization to start Stage D | Stage D | **NOT GRANTED** |

**Readiness verdict:** C1–C6 are closed on recorded evidence. C7 is the only
open criterion and needs a genuine crossover during an authorized eligible
session; this checklist advances nothing by itself.

## 8. What this checklist deliberately does not do

- It does not schedule or start a collector, runtime or session.
- It does not lower any minimum, relax any risk limit, or pre-approve a model.
- It does not decide R-09 or the BSE forecast scope (both are closed above on
the operator's decision and the recorded evidence).
- It does not claim C7 as PASS, and it does not manufacture a signal for it.

## Pre-session status - 2026-11-28 (independent reliability audit)

**C7 readiness: BLOCKED. Do not run the 2026-11-30 acceptance as a lifecycle run.**

- Both acceptance stores end at **2026-11-26**; **2026-11-27** was a completed
  session. Preflight: `ready=false` (16 PASS / 4 FAIL / 3 NOT RUN / 2 WARN).
- Remediation: ingest the official 27 November bhavcopy on both stores, then
  re-run `tmp/stage_c_reliability_audit/c7_preflight.py` and require
  `ready=true`. The import was proven on copies (249 NSE / 201 BSE sessions).
- Download/import is **not** authorized by the audit and was not applied.
- Even after the import, 27 November is **HOLD** on both exchanges, so Monday
  30 November is a **NO-SIGNAL** session. Record it as NO SIGNAL; do not force
  a trade and do not mark C7 PASS.
- The earliest possible entry after that is a genuine crossover on Monday's
  completed bar, evaluated after the close and executed on Tuesday.
- Full checklist and abort conditions: `STAGE_C_C7_PRESESSION_READINESS_REPORT.md`.

## Post-remediation status — 2026-11-28 (REL-01/02/03 applied)

The BLOCKED pre-session entry above is historical. Current state:

- Both acceptance stores contain the genuine completed **2026-11-27** session:
  NSE 249 sessions, BSE 201 sessions (208 provider bars). Integrity `ok`,
  duplicate keys 0, OHLCV violations 0. Official source checksums and row
  verification are in `STAGE_C_REL01_DATA_COMPLETENESS_REMEDIATION_REPORT.md`.
- `c7_preflight.py`: **`ready=true`**, 20 PASS / 0 FAIL / 0 BLOCKED / 3 NOT RUN /
  2 WARN, generated 2026-11-28T18:28:50Z. The three NOT RUN checks are live
  quote freshness, live provider availability and runtime lease; they must be
  re-checked at execution time and are not passes.
- The completed-bar guard is now in the decision path: a series missing the last
  completed exchange session is refused with a persisted NO_ACTION before the
  strategy runs (`STAGE_C_REL02_COMPLETED_BAR_GUARD_REPORT.md`).
- Evaluations now record the decision cycle date and evaluated bar session
  without changing the idempotency key (`STAGE_C_REL03_CYCLE_SESSION_BINDING_REPORT.md`).
- 27 November is **HOLD** on both exchanges; Monday 30 November is a
  **NO-SIGNAL** watch. Do not run it as a lifecycle, do not force a BUY, and do
  not mark C7 PASS. Explicit operator authorization is required before any C7
  lifecycle attempt.
- C7 natural lifecycle: **NOT VERIFIED**. Stage C: **OPEN**.

## C7 natural campaign — 2026-11-29

- Last completed session is **2026-11-27**; **2026-11-30 has not completed**, so
  there is no fresh bar for a new lifecycle.
- Both exchanges are **HOLD** on the genuine 27 November data (NSE 3/9
  1384.2333/1370.1778; BSE 1383.1667/1371.9222; prior bars also fast-above-slow).
- Preflight: **ready=true** (20/0/3/2) at 2026-11-28T18:51:45Z. Live provider,
  quote and lease remain **NOT RUN**, not PASS.
- No lifecycle was attempted; 0 orders, 0 fills, 0 proposals, 0 positions; ledger
  remains the four pre-existing 26 November funding entries.
- Operator authorization was not requested or granted, because the NO-SIGNAL
  gate stopped the campaign first.
- **C7: NOT VERIFIED — NO SIGNAL.** Stage C remains **OPEN**.
- Next condition: after the genuine 30 November close, ingest and verify the
  official bar, use a fresh cycle, re-run the preflight and live checks, and only
  then seek explicit authorization if a genuine BUY exists.

## C7 30 November reassessment — 2026-11-29

- 30 November is a valid trading day but had **not completed** at 00:31 IST.
- NSE returned no 30 November bhavcopy; BSE returned an HTML page that fails the
  bhavcopy parser. No 30 November data was imported.
- At 30 November close the guard reports **`missing_session`** for both
  exchanges (expected 2026-11-30, newest 2026-11-27).
- Preflight: **ready=true** (20/0/3/2) at 2026-11-28T19:02:26Z; live quote,
  provider and lease remain **NOT RUN**.
- No lifecycle was attempted; 0 orders, 0 fills, 0 proposals, 0 positions.
  Operator authorization was not requested or granted.
- **C7: BLOCKED — 30 NOVEMBER DATA UNAVAILABLE.** Stage C remains **OPEN**.
- Next condition: after the genuine 30 November close and official bhavcopy
  publication, ingest and verify both exchanges, re-run completeness/preflight
  and live checks, create a fresh cycle, then seek authorization only if a
  genuine BUY exists.

## C7 full-session attempt — 2026-11-30

- Production preflight: **ready=true** (20/0/0/3 NOT RUN/2 WARN), but the direct provider check found an NSE quote fresh at retrieval and a BSE quote last timestamped 27 November (**65.33 hours old**, beyond NM-08's 24-hour limit).
- Both acceptance runtimes remained stopped; leases were empty and `auto_start=false`. Both autonomy configs currently have `portfolio_ids=[]`, so intended portfolios are not selected.
- Startup authorization was not requested/granted. The campaign stopped before runtime startup. No market close, 30 November import, fresh cycle, current-day signal, risk/execution assessment, or lifecycle was claimed.
- Acceptance databases remain unchanged and pass integrity checks. No order/fill/position was created.
- **C7 BLOCKED; Stage C OPEN; Stage D not started.** Full evidence is in `docs/STAGE_C_C7_FULL_SESSION_ACCEPTANCE_2026_11_30.md` and `tmp/stage_c_c7_full_session_2026_11_30/`.

## C7 blocker remediation and readiness revalidation — 2026-11-30

Correction of the three blockers found by the 30 November C7 attempt. No runtime,
lease, cycle, order, fill, position, portfolio creation/funding or Stage D work.

| Blocker | Finding | State after remediation |
|---|---|---|
| BSE quote 65.33 h old | Not a mapping/cache defect: Yahoo `.BO` is a declared 900 s delayed feed and the probe ran 5 min after the open, before any Monday print existed. Re-probed: 09:20:42 IST at 09:35 and 09:44:07 IST at 09:59 (900.46 s) | Genuinely fresh quote verified inside the documented delay; NM-08's 24 h unchanged; closed markets and earlier-session prints are refused |
| `portfolio_ids=[]` in both stores | The field had no mutation door; the pipeline silently falls back to every active portfolio | Validated setter added; XNSE → `pf_7ab7772f077b63516f76`, XBOM → `pf_e0f549adee684a9f8a56`; backups + checksums recorded; capital unchanged |
| Preflight `ready=true` with 20 PASS / 3 NOT RUN / 2 WARN | `ready` depended only on missing daily sessions; NOT RUN/WARN were advisory and portfolio selection was never checked | Fail-closed gate over explicit mandatory prerequisites (`autonomy/readiness.py` + `novamarket/preflight.py`); the historical report now yields `ready=false` |

Revalidation at 09:59 IST with the session open: **34/34 mandatory PASS, 0
blocking, `ready=true`** (3 optional NOT RUN, 1 optional WARN). Both stores
`integrity=ok`; no runtime, owner, lease or active cycle; `auto_start=false`;
0 orders / 0 fills / 0 positions; four historical ledger entries per store.

Unchanged constraints for the campaign itself:

- The newest daily bar is still the last completed session (2026-11-27). A C7
  lifecycle needs the 30 November close ingested and verified first.
- A fresh session-bound cycle, a genuine actionable signal and explicit operator
  authorization remain required; this remediation authorises none of them.
- Yahoo remains delayed/unofficial, so a probe in the first ~15 minutes of a
  session cannot see a current BSE print.

Evidence: `tmp/stage_c_c7_blocker_remediation_2026_11_30/`.

## C7 full-day campaign scheduling gate — 2026-12-01

**BLOCKED before authorization.** The next common calendar session was selected, but the current preflight cannot report all mandatory checks PASS before 09:15 because its calendar and quote requirements require the exchange to be open. Do not start either runtime until the preflight timing contract is resolved without weakening fail-closed controls. No runtime was started; C7 remains NOT VERIFIED and Stage C remains OPEN. Evidence: `tmp/stage_c_c7_full_day_acceptance_2026_12_01/`.

## Staged readiness and autonomous scheduling — 2026-11-30

The 1 December scheduling gate is resolved as a *timing contract*: readiness is
now staged, so Stage B (pre-market) can pass before 09:15 without a live quote,
and Stage D (market open) re-includes the quote, timestamp, delay, freshness and
NM-08 checks as mandatory. A deferred check is reported as `NOT RUN` with
`deferred_to=market_open`; it is never passed and never prematurely failed. The
full `TRADING_ELIGIBILITY` gate is unchanged, including the historical
20 PASS / 3 NOT RUN / 2 WARN fixture blocking.

Dry run at 09:05 on copies of both acceptance stores: Stage B PASS, then
`awaiting_authorization`. At 11:00: both `OPEN`, premarket not replayed, still
`awaiting_authorization`. 24 November: `NON_TRADING_DAY`, no precheck.

Remaining acceptance gates are unchanged: an explicit operator grant, a real
session from open to close, a genuine signal (HOLD/NO_ACTION is valid), NM-08
approval, NM-10 paper execution, post-close official-bar ingestion and
reconciliation. Evidence: `tmp/stage_c_autonomous_session_orchestrator/`.

## Ranked universe and manual paper trading — 2026-11-30

The platform now has one exchange-specific ranked universe and one manual paper
ticket, both reusing the existing analytics and risk/execution engines.

- Ranking: eligibility before scoring; nine weighted, explained components over
  stored closed bars; Top and Bottom are independent per exchange; a short list
  reports its empty slots instead of padding; every run is persisted with its
  methodology version and market-data timestamp.
- Combined universe: automatic members plus operator selections, deduplicated
  by exchange instrument id; a ranked instrument selected again gains a second
  source label rather than a duplicate row; removing a selection never removes
  an automatic membership.
- Manual ticket: preview shows the reference price, quote time, session,
  portfolio, fees and NM-08 outcome; submission requires explicit confirmation
  and travels as a `man_` proposal through the same NM-10 executor. Orders are
  labelled MANUAL or AUTONOMOUS.
- AT-02 monitoring is scoped to the persisted universe once a ranking exists.

Live verification on a copy of the XNSE Stage C store: NSE top RELIANCE +62.2,
NSE bottom empty with an explicit 20-slot shortfall, BSE empty, one stored
statistical forecast, and a manual BUY refused by NM-08 because the forecast is
neutral (`forecast_unreliable`). **No fill, no autonomous cycle, no C7 evidence.**

Remaining gates are unchanged: a full exchange universe, a directional reliable
forecast (or an approved manual path that still satisfies NM-08), a real session
from open to close, post-close official ingestion and reconciliation, and
authorization. Stage C OPEN; C7 NOT VERIFIED; Stage D not started.

## Persistent service gate — 2026-11-30

- [x] One host, one OS lock; duplicate start refused (exit 3).
- [x] Per-user native supervision installed without admin and proven with
      `schtasks /Run`.
- [x] Status composes live PID/heartbeat; a dead process is not RUNNING.
- [x] Crash recovery reports `recovery_count=1` without replaying decisions.
- [x] Closed exchange produces no lease, cycle or order.
- [x] Official NSE/BSE daily bars ingested with provenance and idempotency.
- [x] Service page Start/Stop exercised live; server-side operator token is
      separate from the API bearer token.
- [ ] Automatic logon/boot survival after a real reboot.
- [ ] One live recurring paper-only grant and its revoke.
- [ ] A full authorized 09:00 premarket → 09:30 activation → intraday → 15:30
      close, post-close order handling and next-session preparation.

These unchecked items keep autonomy and C7 **NOT VERIFIED**. Evidence:
`tmp/novamarket_service_acceptance/`.
