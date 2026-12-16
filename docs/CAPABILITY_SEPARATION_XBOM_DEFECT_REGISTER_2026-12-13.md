# Capability Separation and XBOM Defect Register — 2026-12-13

Updated 2026-12-15 after the isolated data repair, production drift
investigation, isolated monitoring acceptance and Phase E checks; updated again
2026-12-15 with the production readiness closure results. This register
is separate from the remediation report and from the NM-AUD-01–18 campaign,
notification and forecasting workstreams. Status values:

- **Closed** — fixed and covered by a passing test or verified evidence.
- **Closed in isolated copy** — fixed and verified only in the prepared copy;
  production still needs a separately approved action.
- **Open** — not fixed.
- **Accepted limitation** — understood and recorded; not a code defect.

| ID | Severity | Status | Defect | Evidence and resolution |
| --- | --- | --- | --- | --- |
| NM-CAP-001 | Critical | Closed | A missing authorization callback could fall through to `orders_possible=true`. | AT-04 tests require a refusal for missing, failed and invalid callbacks. No execution route bypasses the gate. |
| NM-CAP-002 | High | Closed | `runtime_actions` coupled monitoring and official ingestion. | Three independent flags, all default `false`; eight-combination matrix passes. |
| NM-CAP-003 | High | Closed | Unknown capability keys, wrong versions or string booleans could be accepted. | Config loader fails closed; tests cover unknown keys/version and non-booleans. |
| NM-XBOM-001 | Critical | Closed in isolated copy | 2026-12-10 daily bar was absent. | Official BSE bar imported into the isolated copy; scoped window is `COMPLETE` (`evidence/scoped_window_2026-12-07_11.json`). Production remains unchanged. |
| NM-XBOM-002 | High | Closed in isolated copy | 2026-12-08 had only a Yahoo row; the official row was never requested. | Official BSE row appended beside Yahoo in the isolated copy. Production remains unchanged. |
| NM-XBOM-003 | High | Closed | Host imported only the current `trading_date`, so missed sessions were never retried. | `OFFICIAL_INGEST_LOOKBACK_DAYS = 30`; bounded 30-session request; test asserts the range. Still gated by `ingest_actions`. |
| NM-XBOM-004 | Critical | **Closed in isolated copy** | Full XBOM history lacked 2026-07-08. | Official `sources/BSE_20260708.csv` (SHA `d7beca1c3e72bb22075c00ea381a72fe01b6bd46620f6a5e452b8ce07df00b1a`) verified as BSE cash-market RELIANCE, ISIN `INE002A01018`, code `500325`, series `A`, trade date 2026-07-08; OHLC `1299.60 / 1303.20 / 1271.80 / 1276.00`, volume `839392`. Imported into isolated XBOM only (`inserted=1`, `evidence/historical_repair_apply.json`): 225 bars / 212 sessions. Repeat apply was idempotent (`import_result=null`, no insert; `evidence/historical_repair_repeat_apply.json`). Full-history check now `missing_sessions=[]` with `daily_bar_completeness.XBOM` PASS (`evidence/full_history.json`). Production XBOM unchanged. |
| NM-XBOM-005 | Critical | **Closed in isolated copy** | Yahoo and BSE OHLC disagree on 2026-11-13 and 2026-11-23. | Official BSE files verified: `BSE_20261113.csv` SHA `3151fc64585f9071603ca55373017d60ad05a243e77ab62fc69df2d01ec8dda9`, RELIANCE OHLC `1337.00 / 1351.00 / 1324.05 / 1339.60`, volume `1553535`; `BSE_20261123.csv` SHA `91f39965091fd2469c4c681af15fc8f2915fa7710feb13bc90c9cee31fd00480`, OHLC `1377.60 / 1389.95 / 1347.50 / 1352.50`, volume `558137`. Every original Yahoo and BSE row is preserved. Two append-only `market_corrections` records of kind `daily_bar_conflict_review` record source files, hashes, official/candidate identities and values. Deterministic `one_close_per_session` selects the official BSE row; preflight lists the dates as verified-resolved and unresolved is `[]` (`evidence/full_history.json`). Repeat apply skipped both reviews (`skipped=2`). Production rows remain untouched. |
| NM-XBOM-006 | High | Closed | Preflight loaded empty OHLC from `sqlite3.Row` because `in` tests values, not keys, hiding November conflicts. | Loader uses `row.keys()`; new C7 test stores equal close but different open and requires a conflict. Covered by focused XBOM/capability evidence (`evidence/phase_e_focused_xbom_capability.txt`: 111 passed, 13 subtests). |
| NM-XBOM-007 | High | Closed | Official importer compared exact OHLC, so a sub-paisa Yahoo tail was recorded as a conflict instead of a duplicate. | Importer uses the one-paisa `bar_values_match`; volume stays exact. New BSE test passes. 2026-12-08 diagnostics are an identical duplicate. |
| NM-XBOM-008 | High | Closed | 2026-12-09 duplicate handling was ambiguous and could be read as a conflict. | Deterministic identity and official preference; Yahoo and BSE are retained; diagnostics separate identical duplicates from conflicts. |
| NM-XBOM-009 | High | Closed | Preflight had no verified-evidence gate for a reviewed conflict; a verified official resolution could not be distinguished from an unverified attempt to silence a conflict. | `preflight.py` loads `conflict_reviews` from `market_corrections` (`CONFLICT_REVIEW_RECORD_KIND = "daily_bar_conflict_review"` in `dedupe.py`) and accepts a conflict only when the review names an official provider, carries `source_file` and a 64-hex lowercase `source_sha256`, matches the stored official `bar_id`/record identity and values, identifies the disagreeing candidate row, and the deterministic effective reader chooses that official row. Missing or malformed review evidence leaves the conflict unresolved/failing. Regression tests cover accepted official review and rejected unverified conflict; focused suite passes. |
| NM-TEST-001 | Medium | Closed | API route-contract expected set omitted the existing notification routes. | Eight notification paths added to the expected set; all 66 API tests pass in three node batches (22/22/22; `evidence/phase_e_api_batches/summary.tsv`). |
| NM-TEST-002 | Medium | Closed | Gateway test instrument used only the `fixture` provider mapping, which the engine correctly skips as synthetic. | Test declares an explicit ordinary `nse` mapping; gateway tests pass in the NovaMarket batches. |
| NM-TEST-003 | Low | Closed | Web-absence test expected `signTone(0)` to be `positive`, but the current contract returns `muted` for no direction. | Assertion corrected; the measured zero still must render `0.00` and `0`. |
| NM-UI-001 | Medium | Closed | `Portfolios.tsx` rendered `num(valuation.stale_positions)` under a guard on a different field. | Absent stale count now shows “Stale-mark status not reported”; PI-20 page scan passes. |
| NM-ENV-001 | Low | **Closed — root cause identified, reproduced and mitigated** | The production host-service DB hash moved (`f7d8f407...` -> `8eec4754...`) and its WAL was checkpointed while a pre-existing live launcher was running. | **2026-12-15 resolution:** root cause is `GET /market/service/status` -> `host.api.status_payload` -> `supervisor.service_status`, which opened `HostStore` read-write (checkpointing/deleting WAL on close) and then read-only `Campaign` over sorted XNSE then XBOM (SHM read-mark mtime updates). Production timeline `2026-12-14T22:07:37 IST`: service `.433`, XNSE `-shm` `.458`, XBOM `-shm` `.495`; isolated APIs were active around 22:06 and launchers were fixed at 22:09:34/39. Raw-copy reproduction (`tmp/production_readiness_2026-12-15/evidence/drift_reproduction.json`) confirmed legacy path changes service main/WAL and sorted SHM, while read-only fix leaves service main/WAL unchanged. `HostStore(read_only=True)` (`mode=ro`, `PRAGMA query_only=ON`, no init writes) is used by `service_status`; missing DB returns stopped without creating files. Regression `test_status_does_not_checkpoint_a_wal_store` passes (host 27 passed). Earlier `f7d8...` baseline was a `PRAGMA journal_mode=DELETE` conversion artifact (`prepare.py:92`), not pre-drift production bytes. Exact HTTP caller/PID was unlogged (`access_log=False`) and is recorded as a caveat. Schema/rows remained identical; production hashes unchanged. |
| NM-ACCEPT-001 | Low | **Accepted limitation (market-open NOT VERIFIED)** | Isolated Phase D ran after the 15:30 IST market close on 2026-12-15. | Phase D results preserved (`evidence/monitoring_acceptance.json`: `ok=true`, 29/29 checks true; deferred `OUTSIDE_TRADING_SESSION` at `phase=session_check`; live discovery not exercised). **2026-12-15 update:** fresh isolated environment `tmp/market_open_acceptance_2026-12-16/` prepared with all isolation/precondition checks true, ports 8036/5176 free, capabilities `runtime_actions=false / monitoring_actions=true / ingest_actions=false`, zero orders/fills/intents/authorizations, automatic cleanup in driver `finally`; no process started and no clock simulated. Next eligible session: 2026-12-16 09:15–15:30 IST. Run `tmp/market_open_acceptance_2026-12-16/run_at_market_open.py` during the session; a deferred cycle is not a pass. |
| NM-XBOM-010 | High | **Open — production repair NOT AUTHORIZED** | Production XBOM history still lacks 2026-07-08 and 2026-12-10 and has unresolved 2026-11-13 / 2026-11-23 conflicts. | `production_vs_accepted_comparison.json` records production 2,058 bars (204 BSE + 18 Yahoo), 1 correction, missing 2026-07-08/2026-12-10 and unresolved 2026-11-13/2026-11-23. Production zero-write dry-run (`production_dry_run_report.json`) unchanged with expected after hash `ecc4a694...`, 2,061 bars, 3 corrections, 225 bars/212 sessions. Isolated package tests A/B passed, repeat apply no-op, rollback restored raw baseline, package output equals accepted repair, financial tables unchanged. `tmp/production_readiness_2026-12-15/package/PRE_EXECUTION_CHECKLIST.md` holds the exact operator procedure. Production files remain unchanged; explicit separate approval is required before production apply/rollback. |

## Residual limitations and operational follow-ups

No open code or isolated-data defect remains in this workstream. The following
items are retained explicitly and are not claimed closed:

1. **Production XBOM data is not repaired (open; NOT AUTHORIZED).** The
   remediation package is prepared and validated on fresh isolated copies, and
   the production dry-run is zero-write; production XBOM/XNSE files remain
   unchanged. Production apply/rollback requires explicit approval and a
   separately approved host stop/start procedure (see `PRE_EXECUTION_CHECKLIST.md`).
2. **Production service DB drift attribution (closed at mechanism level).** Root
   cause identified as the status read path opening `HostStore` read-write and
   then read-only `Campaign`; reproduced on a raw copy and mitigated with
   `HostStore(read_only=True)`. Schema and rows were identical; production hashes
   unchanged. Exact HTTP caller/PID was not logged (`access_log=False`), recorded
   as a caveat.
3. **Market-open discovery was not observed (NOT VERIFIED).** Phase D 29/29
   remains preserved as an after-close deferred cycle. A fresh isolated
   environment is prepared at `tmp/market_open_acceptance_2026-12-16/` for the
   next eligible session (2026-12-16 09:15–15:30 IST); no clock was simulated.
4. **Full-repository baseline static checks have unrelated pre-existing
   failures.** Targeted mypy on the changed modules passes; full `mypy src`
   reports one pre-existing error in the separate forecasting workstream
   (`forecasting/data_foundation/corporate_actions.py:74`); full
   `ruff check src tests` reports 3,864 pre-existing findings outside the
   changed files. Changed-module Ruff and focused checks pass.

## Closed-evidence index

| Evidence | Path |
| --- | --- |
| Capability and data tests | `novamarket/tests/test_monitoring_execution_ingestion_separation.py`, `test_novamarket_session_dedupe.py`, `test_c7_readiness.py`, `test_bse_bhavcopy.py` |
| Official BSE sources | `tmp/capability_xbom_acceptance_2026-12-13/sources/BSE_20260708.csv`, `BSE_20261113.csv`, `BSE_20261123.csv`, `BSE_20261208.csv`, `BSE_20261209.csv`, `BSE_20261210.csv` |
| Historical repair first apply / repeat | `.../evidence/historical_repair_apply.json`, `.../evidence/historical_repair_repeat_apply.json` |
| Full-history evidence | `.../evidence/full_history.json` |
| Scoped window 7–11 December | `.../evidence/scoped_window_2026-12-07_11.json` |
| Production drift investigation | `.../evidence/production_drift_investigation.json` |
| Isolation check | `.../evidence/isolation.json` |
| Isolated monitoring acceptance | `.../evidence/monitoring_acceptance.json` (archived failed/check-bug attempts also in `evidence/` and `backups/`) |
| Focused Phase E tests / API collection | `.../evidence/phase_e_focused_xbom_capability.txt`, `.../evidence/api_nodes.txt` |
| NovaMarket file batches | `.../evidence/phase_e_batches/`, `.../evidence/phase_e_api_batches/`, `.../evidence/phase_e_at_batches/`, `.../evidence/phase_e_single5_batches/` (summary in `.../evidence/phase_e_summary.json`) |
| Static/frontend checks | `.../evidence/phase_e_*` |
| Remediation report | `docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md` |
| Consolidated production readiness report | `docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md` |
| Drift reproduction and final hashes | `tmp/production_readiness_2026-12-15/evidence/drift_reproduction.json`, `production_hashes_final.json` |
| Production comparison and dry-run | `tmp/production_readiness_2026-12-15/evidence/production_vs_accepted_comparison.json`, `production_dry_run_report.json` |
| Remediation package validation | `tmp/production_readiness_2026-12-15/evidence/package_A_*.json`, `package_B_*.json`, `package_B_vs_accepted.json`, `backup_A/`, `backup_B/`; `tmp/production_readiness_2026-12-15/package/PRE_EXECUTION_CHECKLIST.md` |
| Market-open preparation | `tmp/production_readiness_2026-12-15/evidence/market_open_environment_preparation.json`; `tmp/market_open_acceptance_2026-12-16/` |
| Integrated regression and static checks | `tmp/production_readiness_2026-12-15/evidence/regression_*.txt`, `static_checks_final.txt` |

No production import, order, fill, wallet/ledger change, authorization grant,
production process start/stop/restart, commit, push or deployment was made.
