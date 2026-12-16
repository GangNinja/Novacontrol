# NovaMarket Forecasting — Phase 7: Evaluation Integrity and Point-in-Time Data Completion

**Date:** 2026-12-15  
**Status:** **PARTIAL** — data-integrity workstreams implemented and tested; untouched holdout is blocked, point-in-time universe remains incomplete, and forecasting performance is **FAIL**.  
**Scope:** research and data-foundation work only. No deployment, production changes, paid services, commit or push.

## 1. Executive summary

Phase 7 builds on the preserved Phase 6 dataset and evidence. It adds:

- a versioned untouched-holdout reservation and contamination guard;
- versioned point-in-time universe records with official NSE delisted and symbol-change metadata;
- verified official NSE cash-dividend adjustment for the modeled instruments;
- a focused investigation of `atr14_pct` and `ret60`;
- a documented feasibility decision for fundamentals and point-in-time news;
- a fresh validation-only evaluation of the 12 fixed baselines with separate three-class and binary UP/DOWN metrics.

The Phase 7 dataset is a separate version (`dataset_v7.npz`). Phase 5 and Phase 6 evidence are preserved unchanged. The overall verdict is **PARTIAL** because the untouched holdout is not yet evaluable and the point-in-time universe is not complete. Forecasting performance remains **FAIL**: no model meets the 70% accuracy or strict 90/90 targets.

## 2. Phase 6 baseline and scope

Phase 6 rebuilt the official NSE/BSE bhavcopy panel:

- 275 verified sessions, 150 instruments, 41,093 bars, 2025-10-29 to 2026-12-09;
- 54 leakage-safe features, 11 verified split/bonus actions, seven quality checks passed;
- exact-calendar labels and target-date-purged chronological splits passed;
- Phase 5 holdout boundaries were reused, not untouched;
- cash dividends were not adjusted;
- best Phase 6 holdout accuracies were 41.94% (1 session), 51.60% (3 sessions), 55.41% (5 sessions); no model met the targets.

Phase 6 report: `docs/NOVAMARKET_FORECASTING_PHASE6_DATA_FOUNDATION_2026-12-15.md`. Phase 6 dataset file SHA-256 remains `fbe32f629ace5950e036afee79168e1079b7de147cd35f12d136baaa3902bc67`; Phase 5 dataset SHA-256 remains `8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f`.

## 3. Workstream A — genuine untouched holdout

**Gate A: BLOCKED (infrastructure PASS; no untouched holdout is evaluable).**

- The verified Phase 7 price panel ends on **2026-12-09**. Phase 6 holdout boundaries were already scored in Phase 5/6; Phase 7 marks them as reused and does not evaluate them.
- A new holdout is reserved from **2026-12-10**. Its status is **NOT_YET_EVALUABLE** because the frozen verified panel contains 0 sessions after 2026-12-09. The 5-session horizon needs at least 6 sessions (5 target sessions plus one origin).
- Official NSE and BSE bhavcopy files for 2026-12-10, 2026-12-11, 2026-12-14 and 2026-12-15 were probed and are valid (8 exchange-session files). They are **not** included in the frozen Phase 7 panel and were **not** scored. They are reserved for a future untouched evaluation.
- The split manifest records exact development boundaries, Phase 6 holdout reuse, the reserved start, minimum session counts, dataset hash and feature-name hash. Manifest SHA-256: `2e07106b83538c36b0b3684d320abad61f135ec9136b6ca2b9c19859e17fc2d4`.
- `SplitManifest.assert_holdout_untouched` rejects any evaluated date inside the new reserved window or the reused Phase 6 holdout window. Tests cover this guard.
- No model selection, hyperparameter tuning, feature selection, threshold selection or strategy selection used the new holdout.

## 4. Workstream B — point-in-time universe reconstruction

**Gate B: PARTIAL.**

Official sources retrieved and hashed:

| Source | Result | Use |
|---|---|---|
| NSE `EQUITY_L.csv` | HTTP 200 | 101 official NSE listing dates and ISINs |
| NSE `delisted.xlsx` | HTTP 200 | 416 official delisted records with delisting dates |
| NSE `symbolchange.csv` | HTTP 200 | 1,080 valid symbol-change records |
| NSE corporate actions API | HTTP 200 | 2,286 rows; 178 rows for modeled symbols |
| BSE `scrip.zip` | HTTP 200 | 49 modeled BSE symbols present; all active in the snapshot |
| BSE JSON API (active/delisted/suspended/corporate actions) | HTTP 403 | unavailable; recorded as a limitation |

Versioned universe history (`universe_history_v7.json`):

- 566 records: 150 modeled instruments plus 416 metadata-only official NSE delisted records;
- 0 official NSE delistings fall inside 2025-10-29 to 2026-12-09;
- 98 dual-listed records (49 NSE/BSE pairs sharing ISIN);
- 101 official listing dates; 49 BSE listing dates remain bounded by the first observed official session;
- 1,080 official symbol changes; 97 effective in the window; 0 affect a modeled symbol;
- 0 structured suspension/resumption records were available;
- 0 lookahead violations on the 41,093 modeled observations;
- `is_point_in_time_complete=false`, `price_universe_complete=false`, `survivorship_bias=true`.

The modeled price panel still contains current listings only. The 416 official delisted records have no price history in the panel. BSE delisted/suspended history and NSE suspension circulars were not available as clean structured data. The universe is therefore improved but not complete.

## 5. Workstream C — cash dividend adjustment

**Gate C: PASS (bounded).**

- Official NSE corporate actions gave 165 dividend rows for 94 modeled symbols. Expanding dual-listed records to the BSE listing produced 245 dividend records and 243 aggregates/actions after deduplication and same-ex-date component aggregation.
- 141 of 150 instruments have at least one verified dividend action; 9 instruments have no official dividend row in the window.
- `NESTLEIND` on 2026-07-10 has two official components (Rs 5 ordinary + Rs 2 special); they are aggregated to Rs 7 with both components retained in provenance.
- Factor: `previous_close / (previous_close - dividend_amount)`. Prices before the ex-date are divided by the factor; volume is unchanged. Raw bars are preserved.
- 11 split/bonus actions from Phase 6 were re-checked against the official NSE corporate-action table. Total verified actions: **254** (11 split/bonus + 243 cash dividends). All 254 pass the official ex-date price check.
- The append-only action ledger records review status and correction history; duplicate imports are idempotent, conflicting records are refused, and repeated adjustment runs are deterministic.
- Limitations: the official NSE table has no clean revision/cancellation chain; BSE corporate-action API returned HTTP 403, but all 49 BSE symbols are dual-listed and covered by the NSE records. Cash-dividend coverage is 141/150 instruments; the 9 without a row are documented, not fabricated.

## 6. Workstream D — feature-quality investigation

**Gate D: PASS.**

`atr14_pct` and `ret60` were investigated against raw and adjusted bars:

- `atr14_pct = mean(TrueRange, 14, min_periods=7) / close`; warm-up is 7 bars. `ret60 = close_t / close_{t-60} - 1`; warm-up is 60 bars. Both have zero missing values in the dataset after the 60-bar warm-up.
- Independent recomputation from adjusted bars passes for both features.
- Every raw-versus-adjusted difference falls inside a verified corporate-action lookback window (14 sessions for ATR, 60 sessions for `ret60`); unexplained changed rows = 0.
- Prefix invariance at 2026-09-30 passes for both features.
- Phase 7 PSI uses train versus validation only (holdout not used). Features over 0.2: 27 (1 session), 31 (3 sessions), 30 (5 sessions). These counts are not directly comparable to Phase 6 counts, which used train+validation versus holdout.
- Target PSI (train vs validation): `atr14_pct` 0.2438 / 0.3226 / 0.4393; `ret60` 0.2616 / 0.2184 / 0.1706 for 1/3/5 sessions.
- Final classification for both: **Genuine regime-sensitive drift**. The Phase 5 data-quality defect was corrected by the official adjusted series; no feature was removed for PSI.

## 7. Workstream E — fundamentals and point-in-time news feasibility

**Gate E: PASS (documented feasibility and limitations; integration disabled).**

- Official NSE and BSE financial-results pages expose filing timestamps and some revised timestamps, but there is no free bulk point-in-time archive with original and restated versions.
- NSE and BSE announcements provide primary disclosures with broadcast/dissemination timestamps, but there is no free authoritative historical news archive with original and update timestamps.
- Commercial archives and exchange corporate-data products are paid and excluded by the no-paid-services rule. NSE/BSE terms restrict automated harvesting.
- Integration is **DISABLED**; no fundamentals or news features were added. The report records source URLs, access limits, look-ahead requirements and future acceptance conditions.

## 8. Dataset rebuild and provenance

Phase 7 rebuilt the dataset from the preserved Phase 6 raw official bars with the verified dividend schedule:

- 41,093 raw/effective bars, 150 instruments, 275 sessions;
- 54 features unchanged; 31,943 / 31,643 / 31,343 labeled rows for 1/3/5 sessions;
- train/validation/holdout counts: 21,893/4,650/5,100 (1), 21,443/4,350/4,950 (3), 20,993/3,900/4,950 (5); purged 300/900/1,500; missing targets 150/450/750, all after 2026-12-09;
- all seven quality checks pass; 0 residual abnormal jumps ≥35%; 0 stale zero-volume rows; 0 duplicate conflicts;
- label audits pass with 0 errors; split audits pass; embargo 0 remains justified;
- dataset content SHA-256: `3764bafa5a4c033d7995c225db4ff9664026e54bbf38c1b57cc5984512a6562f`;
- dataset file SHA-256: `4803adfe5272de35299cd6b4b12afd376330243c838ecd2b9f3f51f983dad4ce`;
- two builder runs produced identical content and file hashes.

## 9. Evaluation methodology and baseline results

**Gate G: PASS for evaluation integrity; forecasting performance FAIL.**

All 12 fixed baselines were evaluated on the identical chronological train/validation splits. Models fit on train only. The untouched holdout was not evaluated; the reused Phase 6 holdout was not evaluated. Validation was used only to name a validation-selected model, never to tune hyperparameters.

Metrics include accuracy, balanced accuracy, per-class precision/recall/F1, macro and weighted precision/recall/F1, confusion matrix, binary UP/DOWN TP/TN/FP/FN, coverage, abstention, calibration (Brier/ECE where probabilities exist), date- and instrument-cluster bootstrap intervals, date/instrument grouped results, regime breakdown, per-instrument results and per-horizon results. Three-class and binary metrics are reported separately.

Selected validation results:

| Horizon | Selected model | Accuracy | Balanced accuracy | Macro F1 | Weighted P/R | Coverage | Binary TP/TN/FP/FN | Binary accuracy | Date CI | Instrument CI |
|---|---|---:|---:|---:|---|---:|---|---:|---|---|
| 1 session | `nm06_random_walk` | 0.3772 | 0.3545 | 0.3522 | 0.3679 / 0.3772 | 1.0 | 359/1037/485/721 | 0.5365 | 0.3540–0.4032 | 0.3626–0.3936 |
| 3 sessions | `persistence` | 0.3834 | 0.3140 | 0.3135 | 0.3757 / 0.3834 | 1.0 | 335/1217/655/824 | 0.5120 | 0.3455–0.4205 | 0.3692–0.4028 |
| 5 sessions | `nm06_ewma` | 0.5385 | 0.3334 | 0.3118 | 0.4594 / 0.5385 | 1.0 | 239/1861/587/755 | 0.6101 | 0.4917–0.5808 | 0.5102–0.5638 |

Best validation accuracy by horizon: majority 0.4290 (1), `nm06_drift` 0.4745 (3), `nm06_drift` 0.5392 (5). All models have coverage 1.0 and 0 abstentions. The 5-session selected model has 0.0 precision and recall for SIDEWAYS. No model meets 70% accuracy or strict 90/90 precision/recall; the forecasting performance verdict is **FAIL** for all horizons. Validation results are not a substitute for an untouched holdout.

## 10. Leakage and reproducibility

**Gate F: PASS.**

- Feature prefix invariance passes; raw-versus-adjusted differences are fully explained by verified actions; `adjust_bars_as_of` excludes future actions and bars.
- Labels use exact verified target sessions; missing targets are dropped, never shifted; label audits pass with 0 errors.
- Split audits pass; date groups never cross splits; target-date purge removes overlap; embargo 0 is justified.
- Dataset hashes are reproducible across two builder runs; source files have SHA-256 provenance; Phase 5 and Phase 6 evidence hashes are unchanged.

## 11. Tests and static checks

| Check | Result | Exit code |
|---|---|---:|
| New Phase 7 suite (`tests/test_forecast_phase7_evaluation_integrity.py`) | 14 passed | 0 |
| Focused batch (Phase 7 + Phase 6 foundation + Phase 5 evaluation + forecasting + daily-bar completeness + NSE/BSE bhavcopy + market session schedule) | 177 passed, 35 subtests passed | 0 |
| Focused mypy (`src/novacontrol/novamarket/forecasting/data_foundation`) | clean, 15 source files | 0 |
| Ruff (data-foundation package + Phase 7 test) | clean | 0 |
| `python -m compileall -q` (data-foundation package + Phase 7 test) | pass | 0 |
| `git diff --check` | pass (CRLF warnings only) | 0 |

Full repository suite was not rerun in one pass; no UI changes were made.

## 12. Acceptance gates

| Gate | Outcome | Evidence |
|---|---|---|
| A. Untouched holdout infrastructure | **BLOCKED** | Reserved 2026-12-10; `NOT_YET_EVALUABLE`; 0 verified panel sessions; 4 official dates probed but not scored; no holdout evaluation |
| B. Point-in-time universe | **PARTIAL** | 566 records; 416 official delisted metadata; 0 delisted in window; 98 dual-listed records; no delisted price history; BSE delisted/suspension API 403; `is_point_in_time_complete=false` |
| C. Dividend adjustments | **PASS (bounded)** | 243 verified dividend actions; 141/150 instruments; 254 total actions all price-checked; reproducible; revision/cancellation chain unavailable |
| D. Feature-quality investigation | **PASS** | `atr14_pct` and `ret60` traced; raw differences explained; recomputation and prefix checks pass; no feature removed |
| E. Fundamentals/news feasibility | **PASS** | Source feasibility and limitations documented; integration disabled; no paid credentials |
| F. Leakage and reproducibility | **PASS** | Prefix invariance, raw recomputation, label/split audits, two-run identical dataset hashes, Phase 5/6 hashes unchanged |
| G. Baseline evaluation | **PASS (integrity) / FAIL (performance)** | 12 baselines on validation only; full metrics and CIs; no model meets 70% or 90/90; holdout not evaluated |
| H. Regression and static checks | **PASS** | 14 new tests; 177 focused tests + 35 subtests; mypy, Ruff, compileall, `git diff --check` pass |

**Overall Phase 7 verdict: PARTIAL.** Gate A is blocked and Gate B is partial. Forecasting performance is FAIL.

## 13. Remaining limitations and defect register

The new forecasting defect register is `docs/NOVAMARKET_FORECASTING_DEFECT_REGISTER.md`. It records:

- no evaluable untouched holdout yet (BLOCKED);
- incomplete point-in-time universe, including no delisted price history and unavailable BSE delisted/suspension history (PARTIAL);
- 49 BSE listing dates bounded by first observed session (PARTIAL);
- no official dividend revision/cancellation chain (PARTIAL);
- 9 modeled instruments without a dividend row (bounded);
- fundamentals and point-in-time news unavailable (DISABLED);
- `atr14_pct`/`ret60` data-quality defect corrected; residual drift genuine (RESOLVED/MONITORING);
- forecasting performance targets unmet (FAIL);
- no dedicated forecasting defect register existed before Phase 7 (RESOLVED).

## 14. Final verdict and safety statement

**Phase 7 verdict: PARTIAL.** The data foundation is stronger and the evaluation is more honest: official dividends are adjusted, universe metadata is versioned, the untouched holdout is reserved and guarded, feature drift is explained, and baselines are evaluated with complete metrics on validation only. The required untouched holdout is not yet evaluable, the point-in-time universe is not complete, and no model meets the performance targets.

No production forecasting, strategy, trading, order, wallet, portfolio, ledger or authorization changes were made. No production database writes, migrations, restarts, paid services, credentials, external messages, commits, pushes or deployments were performed. All artifacts are experimental and uncommitted.

## Evidence inventory

Under `novamarket/tmp/forecast_phase7_evaluation_integrity/`:

- `source_fetch_manifest.json`, `source_official/`, `source_bhavcopy_new/`, `new_session_probe.json`;
- `corporate_actions_v7.json`, `dividend_records_v7.json`, `corporate_action_verification_v7.json`;
- `universe_history_v7.json`, `universe_coverage_v7.json`;
- `holdout_manifest_v7.json`;
- `dataset_v7.npz`, `dataset_meta_v7.json`, `data_quality_report_v7.json`, `label_audit_v7.json`, `official_bars_audit_v7.csv.gz`, `dataset_diff_v7.json`;
- `feature_quality_report_v7.json`, `feature_drift_report_v7.json`, `feature_quality_tables_v7.md`;
- `baseline_results_v7.json`, `baseline_metrics_v7.csv`, `baseline_by_instrument_v7.csv`, `baseline_tables_v7.md`;
- `fundamentals_news_feasibility_v7.json`;
- build/evaluation logs and scripts.
