# NovaMarket Forecasting Phase 6 — Historical Data Integrity and Forecasting Foundation

Date: 2026-12-15

**Verdict: PARTIAL — the rebuilt historical data foundation passes its integrity,
calendar, corporate-action, label, leakage, reproducibility and regression
checks, but the point-in-time universe is incomplete, the holdout is reused
(not untouched), cash dividends are not adjusted, and no accuracy target is met.
No model is deployed.**

Evidence directory: `tmp/forecast_phase6_data_foundation/`.
No production forecasting, strategy, trading, order, wallet, portfolio, ledger
or authorization code/path was modified. Phase 5 evidence was not modified.
No commit, push, deployment or paid data service was used.

## 1. Phase 5 baseline

Phase 5 (`docs/NOVAMARKET_AUTONOMOUS_FORECASTING_IMPROVEMENT_2026-12-14.md`,
evidence `tmp/forecast_autonomous_improvement/`) ended **OPEN / FAIL**:

- Dataset: 150 raw Yahoo instruments, 147 clean, 124 modeled; 54 features;
  1, 3 and 5-session horizons; dataset SHA-256
  `8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f`.
- Selected holdout accuracy / macro F1: `regime_trend_lgbm` 0.4020 / 0.3681
  (1 session), `qda` 0.4005 / 0.3240 (3 sessions), `lgbm_balanced_price`
  0.4095 / 0.3266 (5 sessions). All failed the >70% accuracy and 90/90
  per-class precision/recall gates.
- Evaluation had 100% coverage and reconciled confusion matrices, but the
  holdout was up-skewed relative to a down-skewed validation period.
- Data defects: unadjusted Yahoo prices; `XBOM:TECHM`, `XNSE:TECHM` and
  `XNSE:TRENT` excluded for split/bonus-like jumps; 0 corporate-action rows;
  125 bars on the 2026-01-01 holiday; unverified calendar including a
  2026-01-15 pseudo-session; missing 2026-11-08 special session; short BSE
  histories; current-listing survivorship; no fundamentals or usable news
  history.
- Drift: 14 selected features had PSI > 0.2 at 1 and 3 sessions; only 4 of the
  24 selected price features exceeded 0.2 at 5 sessions.
- Phase 5 added `forecasting/evaluation.py` (preserved unchanged in Phase 6)
  with a reconciled three-class/abstention population, per-class
  precision/recall on the full population, a separate directional 2x2
  population, date-block bootstrap intervals and consistency checks.

## 2. Confirmed root causes

| Root cause | Phase 5 evidence | Phase 6 correction |
|---|---|---|
| Unadjusted prices across split/bonus boundaries | Excluded TECHM/TRENT instead of adjusting; 0 corporate-action rows | 11 verified actions found and back-adjusted; raw prices preserved; residual adjusted jumps ≥35% = 0 |
| Unverified calendar | 125 bars on 2026-01-01; 2026-01-15 pseudo-session; missing 2026-11-08 | Official NSE/BSE calendar; 275 sessions; 2026-01-01 present, 2026-01-15 absent, 2026-11-08 present |
| Incomplete official history | 124 modeled instruments; BSE short histories; Yahoo misdated/conflicting TECHM/TRENT prices | Official bhavcopy for all 150 instruments, 275 sessions, 41,093 bars; 26 newly modeled instruments; Yahoo prices not used |
| Row-shift labels | Target chosen by row position; holiday/missing-bar boundaries could compare wrong dates | Exact verified target session via calendar service; missing targets dropped, not shifted; zero label-audit errors |
| Holdout reuse | Phase 5 holdout scored; no later data beyond 2026-12-09 | Same boundary dates reused; explicitly labelled reused, not untouched; no new untouched period exists |
| Genuine regime shift mixed with data defects | 14 PSI flags; validation down-skew, holdout up-skew | Each flagged feature audited; 13/14 (and 17/19 overall) genuine regime-sensitive drift; 2 data-quality affected; no leakage; none removed |

## 3. Data-source provenance

- **Primary price/volume source:** official NSE and BSE daily bhavcopy
  (`source_bhavcopy/`, `bhavcopy_fetch_manifest.json`). All weekdays from
  2025-10-29 to 2026-12-09 plus the 2026-11-08 special Sunday were requested:
  292 dates per exchange. 275 sessions were valid on both exchanges; 17
  non-session weekdays (NSE answered with a previous `DATE1` file; BSE
  returned non-CSV HTML) were rejected. Each valid file records URL, HTTP
  status, bytes, SHA-256, retrieval time and validated date. Fetch-manifest
  SHA-256: `9b453cccbefc38c184532041d04e2942b156b45d741b1711f425e7fdc232dbd5`.
- **Parsed raw panel:** `official_bars_raw.csv.gz` (SHA-256
  `82bef2298fb505b7b08a863e33a0a8c7493c3071352b8dd28b2850f45a298b61`),
  41,093 rows: XNSE 27,618 rows / 101 instruments; XBOM 13,475 rows / 49
  instruments. No bars before listing, no missing sessions after
  listing/window start, no duplicates, no zero-volume rows, no numeric
  violations. Two NSE instruments start after the window began:
  `XNSE:BHARATCOAL` (219 rows from 2026-01-19) and `XNSE:CMPDI` (173 rows
  from 2026-03-30); both match official NSE listing dates.
- **Corporate-action discovery:** Yahoo events were fetched only to nominate
  candidates; no Yahoo price is used. Every applied action was verified from
  official exchange circulars/notices or company filings recorded in
  `corporate_actions_verified.json` (see Section 4).
- **Universe:** current NSE equity list retrieved 2026-12-15
  (`source_official/NSE_EQUITY_L_2026-12-15.csv`) provides the 101 NSE
  listing dates. BSE listing dates were unavailable (BSE API HTTP 403), so
  the 49 BSE listing dates are explicitly bounded by their first observed
  official session (2025-10-29). No delisted master, historical suspension
  records or historical symbol-change records were available without paid
  data.
- **Not available / excluded:** point-in-time fundamentals, point-in-time
  news history (market events only from 2026-11-04) and full-history intraday
  data. No paid APIs were used.

## 4. Corporate-action treatment

**Convention:** backward split/bonus adjustment. For every bar strictly before
a verified ex-date, prices are divided by the verified factor and volume is
multiplied by the factor; bars on/after the ex-date are unchanged. Raw OHLCV
and provenance stay on the raw row; adjusted values are separate. Cash
dividends are **not** adjusted; this is a consistent price-return convention
and a documented limitation. Unverified actions are refused by default and
never applied.

All 11 verified actions passed official ex-date gap verification
(`all_actions_supported_by_official_price_gap = true`):

| Instrument | Action | Ex-date | Factor |
|---|---|---|---:|
| `XNSE:BEML` | Split 2:1 | 2025-11-03 | 2.0 |
| `XNSE:CAMS` | Split 5:1 | 2025-12-05 | 5.0 |
| `XNSE:KOTAKBANK` | Split 5:1 | 2026-01-14 | 5.0 |
| `XBOM:KOTAKBANK` | Split 5:1 | 2026-01-14 | 5.0 |
| `XNSE:ANGELONE` | Split 10:1 | 2026-02-26 | 10.0 |
| `XNSE:ANANDRATHI` | Bonus 1:1 | 2026-06-03 | 2.0 |
| `XNSE:TRENT` | Bonus 1:2 | 2026-06-04 | 1.5 |
| `XBOM:TRENT` | Bonus 1:2 | 2026-06-04 | 1.5 |
| `XNSE:BRIGADE` | Bonus 1:3 | 2026-06-17 | 4/3 |
| `XNSE:TECHM` | Bonus 1:1 | 2026-11-30 | 2.0 |
| `XBOM:TECHM` | Bonus 1:1 | 2026-11-30 | 2.0 |

Raw jump audit at the 15% threshold found 24 jumps: 11 coincide with verified
ex-dates (all directionally consistent) and 13 remain as genuine market moves
with no verified action, e.g. `XNSE:APLAPOLLO` -21.29% on 2026-11-23 (Tata
Steel/AP Apollo transaction reaction, verified non-action). After adjustment,
0 residual close/open discontinuities reach 35%. The new
`data_foundation.corporate_actions` module also rejects invalid factors,
duplicates, same-key conflicts and unverified adjustments in tests.

## 5. Point-in-time universe coverage

`universe_manifest.json` and `data_foundation.universe`:

- Snapshot date 2026-12-09: **150 current listings** (101 XNSE, 49 XBOM),
  **0 delisted**, 0 suspended, 0 unknown status.
- Listing-date quality: **101 official** (NSE master), **0 inferred**,
  **49 unknown** BSE dates bounded by first observed official session.
- Eligibility: 148 instruments on 2025-10-29 (the two later NSE listings are
  ineligible before their official dates); 150 on 2026-12-09; **0 lookahead
  violations** across 41,093 bar observations. No instrument appears before
  its listing date or after a delisting date.
- Coverage flags: `current_snapshot_only = true`, `survivorship_bias = true`,
  `suspension_history_complete = false`, `symbol_history_complete = false`,
  **`is_point_in_time_complete = false`**.
- Limitations: delisted instruments from the period are absent; 49 BSE
  listing dates are bounded, not proven; historical suspensions and symbol
  changes are unavailable. The reusable module supports delisting periods,
  suspension periods, symbol histories and a complete-universe flag when the
  source data exists; tests cover pre-listing, delisting, suspension,
  rename identity, bounded unknown listings and lookahead detection.
- This bounded universe is the main reason the phase verdict is **PARTIAL**
  rather than PASS: the limitation is explicit and tested, not resolved.

## 6. Calendar completeness

The new reusable `data_foundation.calendar_service` covers 2025-2026 NSE and
BSE equity sessions, with explicit refusal outside coverage. Sources: NSE
circulars NSE/CMTR/65587 (2025 holidays), NSE/CMTR/71775 (2026 holidays),
NSE/CMTR/72260 (15-Jan-2026 closure), NSE/CMTR/76941 and BSE notice
20261019-9 (2026-11-08 Muhurat special session), BSE 2025/2026 published
holiday lists, and a per-session official bhavcopy `DATE1`/`TradDt`
cross-check. Exchange-local dates use Asia/Kolkata.

Audit result (`calendar_audit.json`):

- Expected and observed sessions: **275 each**, identical for NSE and BSE;
  `calendar_matches_official_sessions = true`.
- 2026-11-08 Sunday Muhurat special session **present**;
  2026-01-01 **present**; 2026-01-15 **absent** (Phase 5 pseudo-session
  removed).
- 17 requested weekdays were non-sessions and rejected; all are holidays in
  the window. No missing or unexpected sessions, no duplicates after listing,
  no instrument-calendar mapping errors across the parsed panel.
- Origin-target dates use verified sessions; a 1-session target from
  2026-11-06 is 2026-11-08, and from 2026-01-14 is 2026-01-16.

## 7. Feature drift investigation

Phase 5 PSI flags were reproduced exactly with the same 10-bin PSI definition
(reference = train+validation, current = holdout): **14 features > 0.2 at 1
session and the same 14 at 3 sessions**; the 5-session `price` subset had
**4** (`sma60_slope20`, `atr14_pct`, `ret60`, `vol20`). The union is 15
principal features: the 14 short/medium flags plus `ret60`.

After the rebuild, holdout PSI exceeds 0.2 for 16 / 15 / 14 features at 1 / 3
/ 5 sessions (19-feature union, including four technical features newly above
0.2: `ret20`, `rsi14`, `sma20_dist`, `sma20_slope5`). Classifications
(`feature_drift_report.json`, `feature_drift_tables.md`):

| Feature | Group | Phase 5 PSI (1 / 3 / 5) | Phase 6 PSI (1 / 3 / 5) | Classification |
|---|---|---|---|---|
| `mkt_vol20` | market | 4.118 / 5.333 / — | 5.232 / 5.451 / 5.540 | Genuine regime-sensitive drift |
| `mkt_trend` | market | 2.837 / 1.867 / — | 1.696 / 1.808 / 1.641 | Genuine regime-sensitive drift |
| `mkt_ret20` | market | 1.856 / 1.973 / — | 3.203 / 2.187 / 2.069 | Genuine regime-sensitive drift |
| `mkt_ret5` | market | 1.570 / 2.752 / — | 1.505 / 1.648 / 1.644 | Genuine regime-sensitive drift |
| `mkt_drawdown60` | market | 1.455 / 1.613 / — | 0.448 / 0.395 / 0.442 | Genuine regime-sensitive drift |
| `ad_ratio` | market | 1.334 / 2.356 / — | 1.675 / 1.799 / 1.608 | Genuine regime-sensitive drift |
| `breadth_up` | market | 1.288 / 1.381 / — | 1.484 / 1.533 / 1.608 | Genuine regime-sensitive drift |
| `sma60_slope20` | price | 0.477 / 0.524 / 0.579 | 0.399 / 0.454 / 0.525 | Genuine regime-sensitive drift |
| `dispersion` | market | 0.442 / 0.499 / — | 0.395 / 0.385 / 1.487 | Genuine regime-sensitive drift |
| `breadth_sma20` | market | 0.397 / 0.348 / — | 0.816 / 1.885 / 1.676 | Genuine regime-sensitive drift |
| `mkt_ret1` | market | 0.344 / 0.318 / — | 1.565 / 1.586 / 0.344 | Genuine regime-sensitive drift |
| `range20` | micro | 0.268 / 0.260 / — | 0.214 / 0.214 / 0.201 | Genuine regime-sensitive drift |
| `atr14_pct` | price | 0.222 / 0.227 / 0.226 | 0.171 / 0.169 / 0.168 | Data-quality affected |
| `vol20` | price | 0.204 / 0.219 / 0.239 | 0.172 / 0.184 / 0.205 | Genuine regime-sensitive drift |
| `ret60` | price | — / — / 0.216 | 0.087 / 0.119 / 0.158 | Data-quality affected |

(— = not in that horizon's Phase 5 selected feature subset.)

Evidence per feature:

- **Raw verification:** independently recomputed 19 features (the 15 principal
  plus the 4 newly flagged) directly from official OHLCV with separate pandas
  formulas; all passed, maximum absolute difference below 1e-7.
- **Leakage:** no formula uses labels, target prices or future bars; all 54
  features and causal market regimes passed real-data prefix invariance at
  cutoff 2026-09-30 (150 rows x 54 features, max abs difference 3.21e-7).
  Unit tests also rebuild features after perturbing all future bars and verify
  zero change in past rows. No leakage was found.
- **Corporate-action sensitivity:** verified adjustment changes raw feature
  values materially for some features (e.g., `ret60` up to 1.25 on 449 rows,
  `atr14_pct` up to 0.99 on 98 rows, `sma60_slope20` up to 0.81 on 544 rows,
  market context features on 448-12,612 rows with smaller amplitudes, while
  `range20` is scaling-invariant and changed on 0 rows). The drift analysis
  uses the corrected adjusted panel; the two data-quality-affected features
  (`atr14_pct`, `ret60`) flagged marginally in Phase 5 no longer exceed 0.2.
- **Regime and instrument stability:** market-context features remain far
  outside their development distribution within every observed holdout regime
  (e.g., `mkt_vol20` within-regime PSI > 4; `mkt_trend` > 2), confirming a
  genuine regime shift rather than only composition. Instrument-level
  standardized mean differences and within-instrument PSI are also large for
  trend/volatility features (`sma60_slope20` median SMD -0.86 at 1 session);
  `range20` remains borderline (PSI 0.20-0.21) and data fixes reduced but did
  not remove the shift. `vol20` is borderline (below 0.2 at 1/3 sessions after
  rebuild, 0.205 at 5; train-vs-validation PSI up to 0.43) and is classified
  as genuine regime-sensitive drift.
- **Missing values:** only `sma60_slope20` has pre-fill missing values (2,850
  rows, 8.88%, the 20-session warmup after the 60-bar minimum); it is filled
  0.0 by the preserved Phase 5 convention. No other feature has missing
  pre-fill values.
- **Decision:** no feature was removed solely because of PSI. All 54 features
  remain fixed for the baseline evaluation.

## 8. Label integrity

Labels use split/bonus-adjusted official closes, 1/3/5 verified sessions after
the origin, exact calendar target dates, and `up > +0.5%`, `down < -0.5%`,
`sideways` inside `[-0.5%, +0.5%]` inclusive. Missing targets are left
missing and never shifted:

- Label audits passed with **0 errors** for all rows: 31,943 short, 31,643
  medium, 31,343 long. Each row recomputes exact target session, return from
  origin/target closes, threshold label and session validity.
- Missing target rows dropped: **150 / 450 / 750** (only at the tail after
  2026-12-09; `target_session_bar_missing = 0` in all horizons).
- Splits (train / validation / holdout / purged / embargo): short
  21,893 / 4,650 / 5,100 / 300 / 0; medium 21,443 / 4,350 / 4,950 / 900 / 0;
  long 20,993 / 3,900 / 4,950 / 1,500 / 0. All split audits pass: date groups
  never cross splits, train targets are before the development cut,
  validation targets are before holdout start, every row is assigned once, and
  target-origin overlap across splits is zero.
- Split boundaries (retained from Phase 5): short development cut 2026-09-02,
  holdout start 2026-10-21; medium 2026-09-01 / 2026-10-19; long 2026-08-31 /
  2026-10-15. Holdout origin dates end 2026-12-08 / 12-04 / 12-02; all
  holdout targets exist through 2026-12-09.
- Label distributions (up / down / sideways): short train 7,901 / 8,042 /
  5,950, validation 1,435 / 2,000 / 1,215, holdout 2,089 / 1,716 / 1,295;
  medium train 9,120 / 9,084 / 3,239, validation 1,323 / 2,306 / 721, holdout
  2,554 / 1,635 / 761; long train 9,347 / 9,195 / 2,451, validation 992 /
  2,450 / 458, holdout 2,735 / 1,652 / 563. The holdout is up-skewed,
  especially at 3 and 5 sessions.
- `embargo_sessions = 0`: justified because every feature uses only bars at or
  before the origin (no labels as features) and target-date purge removes
  overlapping label windows. Same-date correlation is handled by date-cluster
  bootstrap and date-grouped reporting. Embargo support exists and is tested
  (leading validation/holdout sessions are moved to embargo when requested).

## 9. Dataset hashes and differences

| Item | Phase 5 | Phase 6 |
|---|---|---|
| Price source | Yahoo, unadjusted | Official NSE/BSE bhavcopy, split/bonus adjusted |
| Instruments modeled | 124 | 150 |
| Sessions | 265 (with pseudo/missing sessions) | 275 verified |
| Dataset content SHA-256 | — (file hash below) | `905e4cd99ea3ca190473e8f6627c4c3827e1f9fb2533f5a53ca1b131ef73d5f3` |
| Dataset file SHA-256 | `8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f` | `fbe32f629ace5950e036afee79168e1079b7de147cd35f12d136baaa3902bc67` |
| Rows: 1 / 3 / 5 sessions | 25,840 / 25,592 / 25,344 | 31,943 / 31,643 / 31,343 |
| Feature names / count | 54 | identical 54 (`feature_names_identical = true`) |

- Phase 6 canonical effective hash: `4acaadd72e9006e41cc3c6e1faca203e77fa548f32808014365dba26c15b2e84`;
  feature matrix SHA-256: `4f82c626f51a01da4fb7b60de94ec077827769b8c6e6182f81302e2092d5f11d`.
- Differences vs Phase 5 (`dataset_diff.json`): 26 added instruments
  (`XBOM:ASIANPAINT`, `BAJFINANCE`, `BEL`, `CIPLA`, `DRREDDY`, `GRASIM`,
  `HDFCBANK`, `HINDALCO`, `HINDUNILVR`, `ICICIBANK`, `INFY`, `ITC`,
  `KOTAKBANK`, `LT`, `M&M`, `NESTLEIND`, `ONGC`, `RELIANCE`, `SBIN`,
  `SUNPHARMA`, `TATASTEEL`, `TECHM`, `TITAN`, `TRENT`, plus `XNSE:TECHM`
  and `XNSE:TRENT`), 0 removed. Origin date added: 2026-11-08; origin date
  removed: 2026-01-23 (Phase 5 counted the 2026-01-15 pseudo-session in
  warmup, so its first warmup-complete origin moved from 2026-01-23 to
  2026-01-27). Target date added: 2026-11-08; target dates removed:
  2026-01-27 / 2026-01-29 / 2026-02-02.
- Reproducibility: the builder was run twice; both runs produced the same
  dataset content SHA-256 `905e4cd9...` and file SHA-256 `fbe32f62...`.
  Phase 5 dataset.npz SHA-256 remains `8e3f6636...`; Phase 5 evidence files
  were not modified.
- Phase 5 evidence remains at `tmp/forecast_autonomous_improvement/` (untouched).

## 10. Evaluation methodology

- **Data and splits:** the same validated Phase 6 dataset rows and
  chronological splits for all models. Classifiers fit on **train only** (no
  refit on validation). Validation is used only to name a
  validation-selected model by macro F1; holdout never selects or tunes.
  Hyperparameters are fixed, no tuning.
- **Holdout reuse:** Phase 5 already scored the same holdout date windows
  (short/medium/long boundaries above); data ends 2026-12-09 and no later data
  exists. This holdout is therefore **reused and not untouched**; results are
  retrospective and must not be described as a fresh out-of-sample test.
- **Leakage controls:** chronological origin-date splits; target-date purge
  (counts in Section 8); embargo supported (`embargo_sessions=0` justified
  above); exact calendar targets; no labels or target prices in features.
- **Metric source:** Phase 5 `forecasting/evaluation.py` is preserved
  unchanged and used for all point metrics: accuracy, balanced accuracy,
  per-class precision/recall/support/predicted/support, macro/micro/weighted
  averages, confusion matrix with abstentions, directional 2x2 TP/TN/FP/FN in
  its own up/down population, coverage, abstention, Brier/log-loss/ECE and
  reliability bins for probabilistic models, and consistency checks.
  Abstentions remain in the full-population denominator for accuracy and
  recall. All 36 model/split/horizon records have zero abstentions (coverage
  1.0) and reconciling confusion matrices.
- **90/90 implication:** documented in `ninety_ninety_summary`: recall per
  class counts abstentions as errors and overall accuracy is the
  support-weighted average of per-class recalls, so all-class recall ≥ 90%
  implies accuracy ≥ 90% (and requires ≥90% coverage). Research target:
  accuracy ≥ 70% on the full holdout population. Strict target: every class
  precision ≥ 90% and recall ≥ 90%. Neither target is claimed unless the
  evidence passes.
- **Uncertainty and grouping:** 95% percentile cluster bootstrap over whole
  dates and over whole instruments (200 rounds, seed 20261215); date-grouped
  and instrument-grouped accuracy summaries (min 5 rows/group); regime
  breakdown using causal market-regime labels (`up_low_vol`, `up_high_vol`,
  `down_low_vol`, `down_high_vol`, `unknown`; holdout has only up_low_vol,
  up_high_vol and down_high_vol with adequate rows).
- **Models (12):** majority (train most frequent class), persistence (repeat
  direction of last realized h-session return with ±0.5% thresholds), SMA-20
  (close vs 20-session SMA, exact equality sideways), logistic regression
  (`StandardScaler` + multinomial `LogisticRegression(max_iter=2000, C=1.0,
  random_state=42)`), random forest (`n_estimators=400, min_samples_leaf=20,
  max_features="sqrt", n_jobs=-1, random_state=42`), histogram gradient
  boosting (`max_iter=250, learning_rate=0.05, max_leaf_nodes=31,
  l2_regularization=1.0, random_state=42`), and all six existing NM-06
  estimators (`zero_return`, `random_walk`, `historical_mean`, `drift`,
  `ewma`, `bootstrap`) through `data_foundation.baselines.nm06_label` with
  `ForecastPolicy` defaults. Probabilistic NM-06 outputs use their class
  probabilities; `zero_return` has no probability distribution and uses its
  point return with the ±0.5% threshold.
- **No deployment:** all models are experimental evaluation objects only.

## 11. Model re-evaluation results

**Summary:** on the reused holdout, no model reaches 70% accuracy or strict
90/90 at any horizon. Holdout accuracy ranges 0.254-0.419 (short), 0.154-0.516
(medium), 0.114-0.554 (long). Majority is 0.336 / 0.516 / 0.553; the up-skewed
holdout makes long-horizon majority a strong accuracy baseline. The best
holdout accuracy is random forest 0.4194 (short), majority 0.516 (medium),
logistic regression 0.5541 (long); best holdout macro F1 is logistic 0.356
(short), persistence 0.3517 (medium), logistic 0.3432 (long). Coverage is
1.000 and abstentions are 0 everywhere.

### Holdout comparison (full population; fit on train only)

| Model | Acc | Bal acc | Macro F1 | Cov | Brier | ECE | Acc 95% CI date / instrument |
|---|---:|---:|---:|---:|---:|---:|---|
| **1 session** | | | | | | | |
| `majority` | 0.336 | 0.333 | 0.168 | 1.000 | n/a | n/a | 0.275-0.400 / 0.326-0.348 |
| `persistence` | 0.333 | 0.323 | 0.324 | 1.000 | n/a | n/a | 0.307-0.364 / 0.322-0.345 |
| `sma20` | 0.377 | 0.327 | 0.276 | 1.000 | n/a | n/a | 0.328-0.421 / 0.366-0.388 |
| `logistic_regression` | 0.409 | 0.370 | 0.356 | 1.000 | 0.666 | 0.058 | 0.360-0.452 / 0.399-0.420 |
| `random_forest` | 0.419 | 0.392 | 0.345 | 1.000 | 0.663 | 0.052 | 0.372-0.466 / 0.407-0.434 |
| `hist_gradient_boosting` | 0.372 | 0.362 | 0.343 | 1.000 | 0.713 | 0.139 | 0.334-0.419 / 0.361-0.384 |
| `nm06_zero_return` | 0.254 | 0.333 | 0.135 | 1.000 | n/a | n/a | 0.228-0.278 / 0.241-0.267 |
| `nm06_random_walk` | 0.361 | 0.359 | 0.344 | 1.000 | 0.662 | 0.031 | 0.336-0.390 / 0.350-0.375 |
| `nm06_historical_mean` | 0.361 | 0.359 | 0.344 | 1.000 | 0.662 | 0.031 | 0.336-0.390 / 0.350-0.375 |
| `nm06_drift` | 0.368 | 0.331 | 0.313 | 1.000 | 0.692 | 0.099 | 0.317-0.420 / 0.355-0.381 |
| `nm06_ewma` | 0.375 | 0.330 | 0.298 | 1.000 | 0.683 | 0.097 | 0.324-0.430 / 0.363-0.386 |
| `nm06_bootstrap` | 0.361 | 0.356 | 0.343 | 1.000 | 0.663 | 0.035 | 0.339-0.386 / 0.348-0.375 |
| **3 sessions** | | | | | | | |
| `majority` | 0.516 | 0.333 | 0.227 | 1.000 | n/a | n/a | 0.460-0.579 / 0.498-0.535 |
| `persistence` | 0.417 | 0.353 | 0.352 | 1.000 | n/a | n/a | 0.379-0.449 / 0.400-0.437 |
| `sma20` | 0.450 | 0.334 | 0.306 | 1.000 | n/a | n/a | 0.409-0.487 / 0.430-0.469 |
| `logistic_regression` | 0.511 | 0.361 | 0.323 | 1.000 | 0.604 | 0.064 | 0.460-0.565 / 0.497-0.528 |
| `random_forest` | 0.465 | 0.383 | 0.336 | 1.000 | 0.615 | 0.019 | 0.417-0.516 / 0.445-0.481 |
| `hist_gradient_boosting` | 0.421 | 0.355 | 0.314 | 1.000 | 0.663 | 0.122 | 0.385-0.464 / 0.403-0.436 |
| `nm06_zero_return` | 0.154 | 0.333 | 0.089 | 1.000 | n/a | n/a | 0.140-0.170 / 0.144-0.165 |
| `nm06_random_walk` | 0.398 | 0.343 | 0.285 | 1.000 | 0.632 | 0.070 | 0.366-0.435 / 0.381-0.424 |
| `nm06_historical_mean` | 0.398 | 0.343 | 0.285 | 1.000 | 0.632 | 0.070 | 0.366-0.435 / 0.381-0.424 |
| `nm06_drift` | 0.422 | 0.318 | 0.292 | 1.000 | 0.699 | 0.175 | 0.381-0.463 / 0.397-0.441 |
| `nm06_ewma` | 0.428 | 0.316 | 0.289 | 1.000 | 0.676 | 0.151 | 0.383-0.469 / 0.402-0.448 |
| `nm06_bootstrap` | 0.404 | 0.333 | 0.292 | 1.000 | 0.626 | 0.060 | 0.382-0.430 / 0.385-0.425 |
| **5 sessions** | | | | | | | |
| `majority` | 0.553 | 0.333 | 0.237 | 1.000 | n/a | n/a | 0.468-0.621 / 0.530-0.578 |
| `persistence` | 0.428 | 0.333 | 0.333 | 1.000 | n/a | n/a | 0.384-0.485 / 0.409-0.446 |
| `sma20` | 0.471 | 0.333 | 0.313 | 1.000 | n/a | n/a | 0.425-0.511 / 0.451-0.491 |
| `logistic_regression` | 0.554 | 0.371 | 0.343 | 1.000 | 0.586 | 0.097 | 0.472-0.620 / 0.537-0.572 |
| `random_forest` | 0.459 | 0.367 | 0.325 | 1.000 | 0.600 | 0.066 | 0.393-0.530 / 0.441-0.477 |
| `hist_gradient_boosting` | 0.436 | 0.357 | 0.310 | 1.000 | 0.679 | 0.184 | 0.388-0.485 / 0.421-0.453 |
| `nm06_zero_return` | 0.114 | 0.333 | 0.068 | 1.000 | n/a | n/a | 0.101-0.129 / 0.103-0.125 |
| `nm06_random_walk` | 0.409 | 0.328 | 0.290 | 1.000 | 0.621 | 0.082 | 0.382-0.438 / 0.383-0.442 |
| `nm06_historical_mean` | 0.409 | 0.328 | 0.290 | 1.000 | 0.621 | 0.082 | 0.382-0.438 / 0.383-0.442 |
| `nm06_drift` | 0.433 | 0.311 | 0.292 | 1.000 | 0.728 | 0.227 | 0.387-0.480 / 0.412-0.453 |
| `nm06_ewma` | 0.433 | 0.305 | 0.286 | 1.000 | 0.692 | 0.195 | 0.386-0.478 / 0.408-0.455 |
| `nm06_bootstrap` | 0.423 | 0.332 | 0.298 | 1.000 | 0.605 | 0.066 | 0.398-0.450 / 0.402-0.446 |

### Validation-selected models and detailed holdout evidence

Selection was by validation macro F1 only. On the holdout:

- **Short (1 session), `nm06_random_walk`** (validation macro F1 0.350):
  holdout accuracy 0.3606, balanced accuracy 0.3587, macro F1 0.3436,
  minimum class precision 0.3014, minimum class recall 0.2479, coverage 1.000,
  Brier 0.6622, ECE 0.0306. Per-class precision/recall: up 0.404/0.260, down
  0.362/0.568, sideways 0.301/0.248. Confusion matrix rows actual up/down/
  sideways, columns up/down/sideways/abstain: up [543, 1111, 435, 0], down
  [432, 975, 309, 0], sideways [370, 604, 321, 0]. Directional 2x2 (up/down
  only): n=3061, TP=543, TN=975, FP=432, FN=1111, accuracy 0.496. Date groups:
  34 evaluated, mean 0.361, median 0.350, min 0.227, max 0.540. Instrument
  groups: 150 evaluated, mean 0.361, median 0.353, min 0.118, max 0.618.
  Regime accuracy: up_low_vol 0.364 (1,950 rows), up_high_vol 0.357 (2,100),
  down_high_vol 0.363 (1,050). Best holdout accuracy is dense random forest
  0.4194; best holdout macro F1 is logistic 0.3560. No model reaches 70%.
- **Medium (3 sessions), `persistence`** (validation macro F1 0.309):
  holdout accuracy 0.4166, balanced accuracy 0.3528, macro F1 0.3517,
  minimum precision 0.1528, minimum recall 0.1472, coverage 1.000, Brier/ECE
  n/a (rule baseline). Per-class precision/recall: up 0.533/0.501, down
  0.369/0.410, sideways 0.153/0.147. Confusion matrix: up [1279, 884, 391, 0],
  down [734, 671, 230, 0], sideways [386, 263, 112, 0]. Directional 2x2:
  n=3568, TP=1279, TN=671, FP=734, FN=884, accuracy 0.547. Date groups: 33,
  mean 0.417, median 0.400, min 0.220, max 0.667. Instrument groups: 150,
  mean 0.417, median 0.394, min 0.152, max 0.697. Regime accuracy: up_low_vol
  0.343 (1,650), up_high_vol 0.468 (2,100), down_high_vol 0.427 (1,200).
  Majority accuracy is 0.516 (up-skew); no model reaches 70%.
- **Long (5 sessions), `nm06_ewma`** (validation macro F1 0.311):
  holdout accuracy 0.4327, balanced accuracy 0.3046, macro F1 0.2862,
  minimum precision 0.0000, minimum recall 0.0000, coverage 1.000,
  Brier 0.6922, ECE 0.1954. Per-class precision/recall: up 0.518/0.584, down
  0.292/0.330, sideways 0.000/0.000 (0 sideways predictions; support 563).
  Confusion matrix: up [1597, 1138, 0, 0], down [1107, 545, 0, 0], sideways
  [378, 185, 0, 0]. Directional 2x2: n=4387, TP=1597, TN=545, FP=1107,
  FN=1138, accuracy 0.488. Date groups: 33, mean 0.433, median 0.433, min
  0.167, max 0.640. Instrument groups: 150, mean 0.433, median 0.409, min
  0.030, max 0.788. Regime accuracy: up_low_vol 0.414 (1,350), up_high_vol
  0.482 (2,100), down_high_vol 0.380 (1,500). Best holdout accuracy is
  logistic regression 0.5541 (macro F1 0.3432); majority 0.5525. The
  validation-selected model trails both on accuracy; no model reaches 70%.

**Acceptance:** all 36 holdout model records fail `accuracy >= 0.70`; none
meets all-class precision/recall ≥ 90%; `any_model_meets_research_target =
false`, `any_model_meets_strict_target = false` for all horizons. The
90/90 recall requirement would imply ≥90% accuracy at full coverage; no model
is near that. Calibration metrics exist for probabilistic models, but low ECE
(e.g., RF 0.052 short) does not imply skill; the selected long model ECE 0.195
is poor. Failure to beat simple baselines consistently, the up-skewed holdout
and the regime shift remain unresolved.

## 12. Test results

- New regression suite
  `tests/test_forecast_data_foundation_phase6.py`: **25 passed** in 2.61 s
  (calendar, corporate actions, universe, quality/effective read, labels,
  leakage-safe features including future-bar perturbation, splits/embargo,
  evaluation helpers, baselines/NM-06 adapter, artifact hash/audit checks).
- Bounded focused run of new suite plus existing forecasting and relevant
  market-data tests (`test_forecast_evaluation_phase5.py`,
  `test_novamarket_forecasting.py`, `test_novamarket_daily_bar_completeness.py`,
  `test_nse_bhavcopy.py`, `test_bse_bhavcopy.py`,
  `test_market_session_schedule.py`): **163 passed, 35 subtests passed** in
  4.46 s, 0 failed, 0 skipped.
- `python -m mypy` on the new `data_foundation` package and preserved
  `forecasting/evaluation.py`: **Success: no issues found in 11 source files**.
- `python -m ruff check` on the new package and new test file: **All checks
  passed**.
- `python -m compileall` on the new package and test file: **exit 0**.
- `git diff --check`: **exit 0** (pre-existing CRLF warnings only).
- Dataset builder run twice: identical dataset content and file SHA-256.
  Phase 5 `dataset.npz` SHA-256 unchanged at `8e3f6636...`.
- Full `tests/` suite was not run in one pass; this phase ran the bounded
  suites listed above. No dedicated forecasting defect-register file exists
  in `docs/`; forecasting defects are tracked in the Phase 5 report and this
  report.

## 13. Remaining limitations

1. **Point-in-time universe is incomplete:** current-listing snapshot only;
   0 delisted instruments; 49 BSE listing dates unknown (bounded by first
   observed official session); no historical suspension or symbol-change
   records; survivorship bias remains. `is_point_in_time_complete = false`.
   Resolving requires historical constituents/delistings/suspensions, which
   are not available without paid data or a fuller exchange master.
2. **No untouched holdout:** the holdout window duplicates Phase 5's scored
   holdout boundaries; data ends 2026-12-09 and no later period exists. Every
   accuracy figure is retrospective. A genuine untouched test requires new
   post-2026-12-09 data or another independent period.
3. **Dividends not adjusted:** the dataset is price-return only for split/bonus
   actions; cash dividends are excluded, so total-return behavior is not
   measured.
4. **Fundamentals and news absent:** no point-in-time fundamentals and no
   usable news history before 2026-11-04; no claims are made about them.
5. **Market-regime drift and weak models:** the Oct-Dec holdout is up-skewed
   and market-context features have PSI up to 5.5; 13 of the 14 Phase 5
   flagged features (17 of 19 investigated overall) are genuine
   regime-sensitive drift and remain monitored. No feature was removed for
   PSI, so models still face the shift. No accuracy target is met; long
   `nm06_ewma` never predicts sideways on holdout.
6. **Data window and warmup:** only 275 sessions (2025-10-29 to 2026-12-09)
   and a 60-80-bar warmup; `sma60_slope20` has 2,850 NaN warmup rows (8.88%)
   filled 0.0 by the preserved convention, and the earliest origin is
   2026-01-27. Calendar coverage is only 2025-2026 and refuses extrapolation.
7. **Raw jumps and action discovery:** 13 raw jumps ≥15% are kept as genuine
   moves not explained by corporate actions (APLAPOLLO confirmed against news;
   the remaining circuit/earnings moves were not individually news-verified).
   No residual adjusted jump ≥35% remains.
8. **No dedicated forecasting defect register:** none exists to update; this
   report and `STATUS.md`/`DEVELOPMENT_LOG.md` record the open items.
9. **Scope:** experimental only; no deployment, no production modification, no
   commit or push.

## 14. Final verdict

**PARTIAL.**

Validated and passing: official-source data provenance; corporate-action
integrity (11/11 verified and gap-checked, no residual abnormal jumps);
calendar verification (275 sessions, special session included, pseudo-session
removed); data quality checks (all seven pass, 0 invalid/quarantined rows,
41,093/41,093 effective); exact-session label integrity (zero audit errors,
missing targets dropped not shifted); split purge and date grouping; feature
calculation (19 independent recomputations pass) and leakage checks (prefix
invariance plus future-perturbation test); deterministic reproducible dataset
hash; 12 fixed models re-evaluated on identical validated splits with full
metrics, CIs, grouping, regimes and calibration; 163 tests plus 35 subtests
pass; focused mypy/ruff/compileall pass; Phase 5 evidence untouched.

Not satisfied: the point-in-time universe remains incomplete (explicitly
bounded, not resolved); the holdout is reused, not untouched; cash dividends
are not adjusted; and no model reaches the research 70% accuracy target or the
strict 90/90 gate. The data foundation is trustworthy enough for the next
research phase but does not justify deploying or claiming forecasting skill.

## Evidence inventory

- `tmp/forecast_phase6_data_foundation/`:
  - provenance/fetch: `source_bhavcopy/`, `bhavcopy_fetch_manifest.json`,
    `official_bars_raw.csv.gz`, `official_raw_parse_report.json`,
    `source_official/NSE_EQUITY_L_2026-12-15.csv`,
    `yahoo_corporate_action_candidates.json`, `corporate_actions_verified.json`,
    `raw_price_jumps.json`, `calendar_audit.json`
  - foundation/build: `official_bars_audit.csv.gz`, `data_quality_report.json`,
    `label_audit.json`, `universe_manifest.json`, `dataset.npz`,
    `dataset_meta.json`, `dataset_diff.json`, `corporate_action_verification.json`,
    `baseline_manifest.json`, `baseline_phase5/`
  - analysis: `phase5_psi_reproduction.json`, `feature_drift_report.json`,
    `feature_drift_tables.md`, `baseline_results.json`, `baseline_metrics.csv`,
    `baseline_tables.md`, `baseline_eval.log`, `build_repro.log`
  - scripts: `fetch_official_bhavcopy.py`, `parse_official_bhavcopy.py`,
    `fetch_yahoo_events.py`, `make_baseline_manifest.py`, `build_dataset.py`,
    `investigate_features.py`, `run_baseline_eval.py`, `make_report_tables.py`
- Code: `src/novacontrol/novamarket/forecasting/data_foundation/` (new reusable
  package; calendar, corporate actions, universe, quality, labels, features,
  splits, evaluation helpers, baselines);
  `tests/test_forecast_data_foundation_phase6.py`.
- Updated docs: `docs/STATUS.md`, `docs/DEVELOPMENT_LOG.md`, and this report.
