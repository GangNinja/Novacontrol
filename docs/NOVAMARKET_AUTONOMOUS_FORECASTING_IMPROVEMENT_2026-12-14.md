# NovaMarket Autonomous Forecasting Improvement — Phase 5 (2026-12-14/15)

**Result: FAIL — no model passed the acceptance gates. The campaign remains OPEN
and no model was deployed.**

The best locked-holdout accuracy was **40.95%** (5-session horizon), against a
required **> 70%**. Per-class precision and recall are far below **90%** on every
horizon. Only the auxiliary gates (TP ≥ 90, TN ≥ 90, coverage ≥ 80%, and
confusion-matrix reconciliation) pass. A separate up/down binary diagnostic
reached **52.9–56.7%**, also far below the target.

All Phase 5 artifacts are in `tmp/forecast_autonomous_improvement/`; the report
is written after the one-shot holdout evaluation and no model, threshold or
feature was changed after that evaluation.

## 1. Mandate, scope and boundaries

- Paper-only research. No order, fill, wallet, ledger, portfolio, position,
  authorization, execution, or autonomous-trading behavior was created or
  changed.
- No production service was restarted, no model was deployed, and the UI was
  not changed.
- No paid data, external message, notification change, or 18-bug campaign
  change was made.
- No commit, push, or deploy was performed.
- `trend_sma` in the learning/backtest layer was not changed.
- The holdout was scored once for selection. The first final-evaluation pass
  crashed on a reporting-only permutation-importance index bug after short and
  medium were scored. The bug was fixed, the same locked selections and
  thresholds were rerun, and short/medium scores were unchanged (40.20% and
  40.05%). No tuning on holdout occurred. This disclosure is part of the
  integrity record.

## 2. Evaluation reconciliation (Phase 4 defect fix)

Phase 4 mixed two populations: the 3-class confusion matrix included sideways
and low-confidence calls, while TP/TN and directional accuracy used only
confident up/down calls. The counts therefore did not reconcile.

Phase 5 adds `src/novacontrol/novamarket/forecasting/evaluation.py` with one
definition for all reports:

- Classes are `up`, `down`, `sideways`; predictions can also be `abstain`.
- The confusion matrix is 3 × 4 (actual rows, predicted columns). Its total must
  equal `N`.
- `accuracy = sum(diagonal) / N`. Abstentions count as incorrect.
- `coverage = 1 - abstentions / N`.
- Per-class precision = correct class / predicted class; recall = correct class /
  support of that class. Macro and weighted averages use the support of each
  class; micro precision = correct / covered, micro recall = accuracy.
- Directional metrics are a single 2 × 2 subpopulation: TP = actual up/predicted
  up, TN = actual down/predicted down, FP = actual down/predicted up, FN = actual
  up/predicted down. Sideways outcomes or predictions are outside this
  subpopulation; directional coverage = `(TP+TN+FP+FN) / N`.
- Brier score, log loss, expected calibration error (ECE), reliability bins and
  date-block bootstrap intervals use the same rows. Bootstrap resamples whole
  origin dates (300 rounds), not individual rows.
- Consistency checks assert matrix total, accuracy reconstruction, abstention
  count, directional count and coverage. On the holdout all checks are true for
  all three horizons.

Tests:

- `tests/test_forecast_evaluation_phase5.py`: **8 passed**.
- Existing forecasting suite plus the new metrics tests:
  **89 passed, 35 subtests passed**.
- Dataset contract tests in `tmp/forecast_autonomous_improvement/test_dataset.py`:
  **6 passed**.
- `mypy --follow-imports=skip` on `evaluation.py`: **clean**.
- `git diff --check`: **exit 0**.

**Arithmetic implication.** If every class recall is at least 90%, overall
accuracy is at least 90% (because accuracy is the support-weighted average of
the three recalls). Because abstentions count as errors, coverage must also be
at least 90%. The stated 70% accuracy and 80% coverage floors are therefore
weaker than the per-class 90/90 requirement; the 90/90 target is the binding
constraint.

## 3. Historical data quality audit

The audit is in `tmp/forecast_autonomous_improvement/data_audit.json`.

| Item | Finding |
|---|---|
| Store | `.runtime/nvm-final/data/novamarket.sqlite3` |
| Provider daily bars | 34,639 rows; 150 instruments; 275 sessions; 2025-10-29 to 2026-12-09 |
| Instrument catalog | 4,949 equities; 150 with daily bars; all current listings |
| Clean verse modeled | 147 clean instruments; 124 modeled after 60-bar warmup |
| Raw bars hash | `b0cc37ca4512896a72b972f04a449403474c68de7e59403053c66509976fd6e0` |
| Dataset hash | `8e3f6636bb0a168056617ef92ab52e52f841f35c4efdea98bfbbf596baad441f` |
| Feature matrix hash | `cdef5d291fd1620ca0807720db60436081bab804ae917eb2e9a085b9a0bcebbd` |

Findings:

- **Unadjusted prices.** There is no adjusted-close column and
  `dataset_corporate_actions` has 0 rows. Split/bonus-like raw jumps exist:
  XBOM:TECHM `2026-11-05` (about 2×) and `2026-11-06` (about 0.5×), XNSE:TECHM
  `2026-11-05` (about 0.51×), and XNSE:TRENT `2026-01-01` (about 0.67×). These
  instruments were excluded rather than hand-adjusted: **XBOM:TECHM,
  XNSE:TECHM, XNSE:TRENT**.
- **Duplicates and conflicts.** Two instruments have same-date duplicate rows.
  XBOM:TECHM has one conflicting duplicate on `2026-11-05` with closes 910.53
  and 1,821.05; that instrument is excluded. XBOM:ADANIENT has one identical
  duplicate on `2026-11-09`; it was collapsed (1 duplicate row dropped).
- **Calendar.** 275 sessions, 0 weekend rows. Bars exist on the 2026-01-01
  holiday (125 rows) and no bars on 2026-01-26, 2026-05-01, 2026-08-15 or
  2026-10-02. All instruments share a synthetic-looking weekday grid and no
  exchange calendar is stored with the bars. Calendar verification:
  **UNVERIFIED**.
- **OHLC and volume.** 0 OHLC violations. 95 zero-volume rows.
- **Quality codes.** stale 33,581; suspect 361; warning 8; valid 689. These
  codes describe retrieval freshness, not price integrity, so they are not a
  corporate-action adjustment.
- **Missing sessions.** Gap between adjacent sessions: min 0, median 4, max 256.
  The maximum corresponds to short-history instruments.
- **Survivorship.** The 150 daily-bar instruments are current NSE/BSE listings.
  Delisted instruments are absent; the universe is not point-in-time.
- **Fundamentals.** No fundamentals table or valuation history.
- **News and events.** 2,138 market events, but the first is `2026-11-04`.
  That is after all training and validation origins, so no news history can
  train or validate a model.
- **Intraday.** 5,229 one-minute bars across 7 instruments and 14 dates. This
  is insufficient for daily intraday features over the evaluation history.
- **Sector and volatility data.** No sector index or VIX-like series is stored.

**Verdict:** primary results are conditional on an unadjusted, roughly one-year,
current-universe sample with an unverified calendar. The sample is not
production-grade for corporate-action-sensitive labels.

## 4. Dataset, features and data expansion

The Phase 5 dataset applies, in order: raw-row checks, conflict exclusion,
identical-duplicate collapse, `target_date > origin_date`, 60-bar warmup and
60-bar minimum history. It uses 54 features in four groups:

- **Price (24):** `ret1`, `ret3`, `ret5`, `ret10`, `ret20`, `ret60`, `vol5`,
  `vol20`, `vol60`, `atr14_pct`, `rsi14`, `macd_norm`, `sma5_dist`,
  `sma20_dist`, `sma60_dist`, `sma20_slope5`, `sma60_slope20`, `bb_pos20`,
  `dd60`, `up_from_low60`, `up_frac20`, `autocorr1_20`, `skew20`, `kurt20`.
- **Microstructure (11):** `gap`, `gap5`, `gap20`, `body`, `range1`, `range5`,
  `range20`, `close_pos`, `volume_ratio5`, `volume_z20`,
  `log_volume_change`.
- **Market (17):** `mkt_ret1`, `mkt_ret5`, `mkt_ret20`, `rel_ret1`, `rel_ret5`,
  `rel_ret20`, `beta60`, `breadth_sma20`, `breadth_up`, `ad_ratio`,
  `dispersion`, `mkt_vol20`, `mkt_drawdown60`, `mkt_trend`, `cs_rank_ret5`,
  `cs_rank_ret20`, `cs_rank_vol20`.
- **Calendar (2):** `dow_mon`, `dow_fri`.

This expands Phase 4 (15 features, 200-bar warmup) with open/high/low gap,
range and close-position features, breadth, dispersion, market drawdown and
regime variables, cross-sectional ranks, beta and relative returns. The smaller
warmup raises usable rows to **25,840 / 25,592 / 25,344** for the 1 / 3 / 5
session horizons.

Feature-group ablation (fold mean macro F1; all LGBM balanced variants):

| Variant | 1 session | 3 sessions | 5 sessions |
|---|---:|---:|---:|
| price only | 0.3419 | **0.3547** | 0.3425 |
| micro only | 0.3369 | 0.3360 | 0.3335 |
| market only | 0.3268 | 0.3186 | 0.3320 |
| all except volume (51 features) | 0.3382 | 0.3296 | 0.3441 |
| compact (17 selected features) | **0.3592** | 0.3259 | **0.3509** |

No group is consistently necessary. Removing volume does not hurt; price-only
is best for 3 sessions, while compact subset is best for 1 and 5 sessions.

Data that could not be used legitimately: adjusted prices, split/dividend
history, fundamentals, historical news, full-history intraday bars, sector
indices, VIX-like volatility and order flow. No paid source was purchased.

## 5. Chronological validation and locked holdout

Design:

1. Split by **origin date** into 70% development, 15% validation and 15% locked
   holdout.
2. Purge by **target date**: no development target may reach the validation
   start, and no validation target may reach the holdout start.
3. Within development, run 4 expanding-window walk-forward folds. Scalers,
   weights and models are fitted only on each fold's training slice.
4. Rank all candidates by mean walk-forward fold macro F1. Tune class
   multipliers (grid 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0 per class, 343
   combinations) for the top 5 per horizon on validation and choose the
   candidate with the highest validation macro F1 subject to coverage ≥ 0.8.
5. Refit the selected candidate on development + validation, then score the
   holdout once. No holdout-driven candidate, feature or threshold change.
6. Report 95% date-block bootstrap intervals (300 whole-date rounds).

Split windows and samples:

| Horizon | Train origins | Validation origins | Holdout origins | Train / val / holdout rows |
|---|---|---|---|---:|
| 1 session | 2026-01-23 to 2026-08-31 | 2026-09-02 to 2026-10-16 | 2026-10-21 to 2026-12-08 | 17,656 / 3,844 / 4,092 |
| 3 sessions | 2026-01-23 to 2026-08-26 | 2026-09-01 to 2026-10-13 | 2026-10-19 to 2026-12-04 | 17,284 / 3,596 / 3,968 |
| 5 sessions | 2026-01-23 to 2026-08-21 | 2026-08-31 to 2026-10-07 | 2026-10-15 to 2026-12-02 | 16,912 / 3,224 / 3,968 |

Label definition: future close return over `h` sessions; `> +0.5%` is up,
`< -0.5%` is down, otherwise sideways.

Validation-to-holdout label shift (up / down / sideways shares):

| Horizon | Validation | Holdout |
|---|---|---|
| 1 session | 30.9% / 43.1% / 25.9% | 41.5% / 34.6% / 24.0% |
| 3 sessions | 30.7% / 53.1% / 16.2% | 51.2% / 34.1% / 14.7% |
| 5 sessions | 26.2% / 62.5% / 11.3% | 54.7% / 35.2% / 10.0% |

The validation window was strongly down-skewed, especially at 5 sessions;
the holdout was strongly up-skewed. This is a material regime shift, not a
minor sample fluctuation.

**Important limitation:** the holdout is the final 15% of available origin dates
(2026-10-15/21 to 2026-12-02/08). It overlaps the Phase 4 holdout period because
both use the same stored history; it is locked within Phase 5 but is not a new
future window. A genuinely untouched future holdout requires new data collected
after this campaign.

## 6. Experiment ledger, rounds and checkpointing

The persistent ledger has **76 candidate-horizon entries**, all with status
`screened` and no errors: 28 in round 1, 15 in round 2, 15 in round 3 and 18 in
round 4; 26 / 25 / 25 entries for short / medium / long. Each entry records the
candidate, fold metrics, validation metrics, decision, timing, and the dataset
hash. `campaign_state.json` holds the running best, `selection.json` holds the
locked choice, and `final_eval.lock` prevents a second holdout read.

"Accepted" below means a new best fold candidate, not an acceptance-gate pass.
Short accepted 7 of 26, medium 5 of 25, long 7 of 25; 19 accepted in total and
57 rejected as inferior. The first dataset-v1 run was archived in
`archive_dataset_v1/` after the duplicate/conflict audit; dataset v2 is the
only dataset used for the final ledger and holdout.

Rounds and hypotheses:

- **Round 1 — model families:** logistic regression, random forest, extra trees,
  LightGBM, XGBoost, MLP and soft-voting ensembles, with and without balanced
  class weights. Best round-1 fold macro F1: short 0.3501 (MLP), medium 0.3344
  (ensemble), long 0.3435 (LGBM balanced).
- **Round 2 — feature ablation:** price, micro, market, price+micro+market
  without volume, and compact subsets. Results are in section 4.
- **Round 3 — specialization:** multistage models, market-volatility regimes,
  trend regimes, balanced ensembles, and shallow or compact LGBM variants.
  None produced a final selected candidate that beat the validation winner.
  `ensemble_balanced` uses the same hard-coded balanced members as `ensemble`,
  so its validation score is identical; that variant was not a distinct test.
- **Round 4 — weak-class targeting:** one-vs-rest LGBM/logistic, LDA, QDA,
  KNN, and focal-loss LGBM to improve sideway and minority recall. QDA won
  validation at 3 sessions; the other variants did not survive selection.

Not completed or not supported:

- CatBoost was not installed; no paid install was made.
- RBF SVM was too slow on this dataset and was replaced with calibrated linear
  SVC in the archived v1 exploration; linear SVC was weak.
- Histogram gradient boosting was dropped from the final round because fits took
  minutes even with one thread.
- Deep sequence models were not justified: 25k rows per horizon and one year of
  daily bars give too little independent temporal signal, and no GPU was used.
- One `focal_lgbm` long entry records 60,003 seconds because the machine or
  process was suspended between 2026-12-14T18:28 and 2026-12-15T11:08; it
  completed with fold macro F1 0.329. This is a timing artifact, not a fit.

Selected candidates (validation choice, with 95% date-block intervals in the
next section):

| Horizon | Selected | Fold macro F1 | Validation tuned macro F1 | Validation accuracy | Prior weights (up/down/sideways) |
|---|---|---:|---:|---:|---|
| 1 session | `regime_trend_lgbm` | 0.3654 | 0.4159 | 0.4383 | 1.25 / 2.0 / 1.5 |
| 3 sessions | `qda` | 0.3419 | 0.3962 | 0.4555 | 1.25 / 2.0 / 0.75 |
| 5 sessions | `lgbm_balanced_price` | 0.3425 | 0.3425 | 0.4346 | 1.0 / 1.25 / 1.0 |

At 3 sessions the top fold candidate was `lgbm_balanced_price` (0.3547), but
validation selected `qda` (0.3419 fold, 0.3962 validation tuned). At 5 sessions
`lgbm_balanced_compact` had the best fold score (0.3509) but only 0.2673
validation tuned; `lgbm_balanced_price` was selected at 0.3425. This is
selection on validation only and is recorded in `selection.json`.

Validation baselines (accuracy): majority 0.431 / 0.307 / 0.262; persistence
0.342 / 0.421 / 0.459; SMA-20 direction 0.369 / 0.436 / 0.488 for 1 / 3 / 5
sessions. The selected models' validation accuracies were 0.438 / 0.456 /
0.435, so they were already only marginally above simple baselines before the
holdout.

## 7. Locked holdout results

### 7.1 Overall metrics

| Horizon | Selected | Accuracy | Balanced accuracy | Macro F1 | Macro P / R | Weighted P / R / F1 | Micro P / R / F1 | Coverage | Abstain |
|---|---|---:|---:|---:|---|---|---|---:|---:|
| 1 session | `regime_trend_lgbm` | **0.4020** | 0.3926 | 0.3681 | 0.4088 / 0.3926 | 0.4280 / 0.4020 / 0.3788 | 0.4020 / 0.4020 / 0.4020 | 1.0000 | 0 |
| 3 sessions | `qda` | **0.4005** | 0.3641 | 0.3240 | 0.3780 / 0.3641 | 0.4518 / 0.4005 / 0.3705 | 0.4005 / 0.4005 / 0.4005 | 1.0000 | 0 |
| 5 sessions | `lgbm_balanced_price` | **0.4095** | 0.3341 | 0.3266 | 0.3494 / 0.3495 | 0.4575 / 0.4095 / 0.4025 | 0.4095 / 0.4095 / 0.4095 | 1.0000 | 0 |

All three models predict a class for every row; there are no abstentions in the
primary evaluation. Accuracy still fails by about 30 percentage points.

### 7.2 Per-class precision and recall

| Horizon | Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---:|---:|---:|---:|---:|
| 1 session | up | 0.5329 | 0.2628 | 0.3520 | 1,697 | 837 |
| 1 session | down | 0.3846 | 0.6947 | 0.4951 | 1,415 | 2,556 |
| 1 session | sideways | 0.3090 | 0.2204 | 0.2573 | 980 | 699 |
| 3 sessions | up | 0.5895 | 0.2657 | 0.3664 | 2,032 | 916 |
| 3 sessions | down | 0.3603 | 0.7356 | 0.4837 | 1,354 | 2,764 |
| 3 sessions | sideways | 0.1840 | 0.0911 | 0.1218 | 582 | 288 |
| 5 sessions | up | 0.5784 | 0.3260 | 0.4170 | 2,172 | 1,224 |
| 5 sessions | down | 0.3719 | 0.6295 | 0.4676 | 1,398 | 2,366 |
| 5 sessions | sideways | 0.0979 | 0.0930 | 0.0954 | 398 | 378 |

Best per-class precision is 0.5895 (3-session up); best recall is 0.7356
(3-session down). Every class is below 0.90 on both metrics. Sideways recall is
9.1–22.0%.

### 7.3 Confusion matrices (actual rows × predicted columns)

Columns: `up`, `down`, `sideways`, `abstain`.

| Horizon | Actual | up | down | sideways | abstain |
|---|---|---:|---:|---:|---:|
| 1 session | up | 446 | 959 | 292 | 0 |
| 1 session | down | 241 | 983 | 191 | 0 |
| 1 session | sideways | 150 | 614 | 216 | 0 |
| 3 sessions | up | 540 | 1,338 | 154 | 0 |
| 3 sessions | down | 277 | 996 | 81 | 0 |
| 3 sessions | sideways | 99 | 430 | 53 | 0 |
| 5 sessions | up | 708 | 1,239 | 225 | 0 |
| 5 sessions | down | 402 | 880 | 116 | 0 |
| 5 sessions | sideways | 114 | 247 | 37 | 0 |

Matrix totals: 4,092 / 3,968 / 3,968 and all equal their sample counts. The
most common error is actual up predicted down (959 / 1,338 / 1,239 rows); the
models over-predict down in every horizon.

### 7.4 Directional TP/TN/FP/FN

| Horizon | n | TP | TN | FP | FN | Accuracy | Precision | Recall | Specificity | Directional coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 session | 2,629 | 446 | 983 | 241 | 959 | 0.5436 | 0.6492 | 0.3174 | 0.8031 | 0.6425 |
| 3 sessions | 3,151 | 540 | 996 | 277 | 1,338 | 0.4875 | 0.6610 | 0.2875 | 0.7824 | 0.7941 |
| 5 sessions | 3,229 | 708 | 880 | 402 | 1,239 | 0.4918 | 0.6378 | 0.3636 | 0.6864 | 0.8138 |

TP and TN exceed 90 on every horizon, but only because each holdout has about
4,000 rows and the models make many calls. These counts do not show skill.

### 7.5 Confidence intervals (95%, whole-date bootstrap, 300 rounds)

| Horizon | Accuracy | Macro F1 | Recall up | Recall down | Recall sideways |
|---|---|---|---|---|---|
| 1 session | 0.3489–0.4484 | 0.3155–0.4116 | 0.1403–0.3865 | 0.5713–0.8047 | 0.1385–0.2994 |
| 3 sessions | 0.3637–0.4427 | 0.2875–0.3539 | 0.1746–0.3362 | 0.6246–0.8257 | 0.0572–0.1332 |
| 5 sessions | 0.3879–0.4341 | 0.3081–0.3438 | 0.2936–0.3572 | 0.5725–0.6767 | 0.0598–0.1338 |

The upper accuracy bound is 44.84%; the lower recall bound for up and sideways
reaches 0.057. No interval is close to the target.

### 7.6 Baselines on the holdout

| Horizon | Baseline | Accuracy | Macro F1 | Directional accuracy |
|---|---|---:|---:|---:|
| 1 session | majority | 0.3458 | 0.1713 | 0.4547 |
| 1 session | always sideways | 0.2395 | 0.1288 | n/a |
| 1 session | persistence | 0.3678 | 0.2771 | 0.4836 |
| 1 session | SMA-20 direction | 0.3790 | 0.3142 | 0.5097 |
| 3 sessions | majority | 0.3412 | 0.1696 | 0.3999 |
| 3 sessions | always sideways | 0.1467 | 0.0853 | n/a |
| 3 sessions | persistence | 0.4458 | 0.3171 | 0.5224 |
| 3 sessions | SMA-20 direction | 0.4262 | 0.3215 | 0.5283 |
| 5 sessions | majority | 0.3523 | 0.1737 | 0.3916 |
| 5 sessions | always sideways | 0.1003 | 0.0608 | n/a |
| 5 sessions | persistence | 0.4632 | 0.3200 | 0.5148 |
| 5 sessions | SMA-20 direction | 0.4433 | 0.3258 | 0.5243 |

The selected 1-session model beats the holdout SMA-20 baseline on accuracy
(40.20% vs 37.90%) and macro F1 (0.368 vs 0.314). At 3 and 5 sessions the
selected models have lower accuracy than both persistence and SMA-20 and only
marginally different macro F1 (3 sessions 0.324 vs 0.322 SMA; 5 sessions 0.327
vs 0.326 SMA). Across horizons, no learned model shows a reliable gain over the
simple baselines.

### 7.7 Calibration

Temperature was fitted on validation with a train-only model; main holdout
predictions use validation-tuned class priors, not the temperature scalar.

| Horizon | Brier before / after | Log loss before / after | ECE before / after | Temperature |
|---|---|---|---|---:|
| 1 session | 0.6768 / 0.6588 | 1.1186 / 1.0872 | 0.0874 / 0.0208 | 2.75 |
| 3 sessions | 0.7380 / 0.6607 | 1.3217 / 1.0969 | 0.1898 / 0.0543 | 3.00 |
| 5 sessions | 0.6447 / 0.6506 | 1.0634 / 1.0743 | 0.0409 / 0.0478 | 3.00 |

Calibration improves Brier, log loss and ECE for 1 and 3 sessions, but the
temperature for 3 and 5 sessions hits the upper bound of 3.0, and the 5-session
Brier, log loss and ECE all worsen slightly. Reliability diagrams:
`reliability_short_1_session.png`, `reliability_medium_3_sessions.png`,
`reliability_long_5_sessions.png`.

### 7.8 Confidence and abstention bands

| Horizon | Threshold | Coverage | Accuracy on full population | Accuracy on covered rows |
|---|---|---:|---:|---:|
| 1 session | ≥ 0.55 | 0.2053 | 0.0929 | 0.4524 |
| 1 session | ≥ 0.75 | 0.0210 | 0.0083 | 0.3953 |
| 3 sessions | ≥ 0.55 | 0.5280 | 0.2303 | 0.4363 |
| 3 sessions | ≥ 0.75 | 0.1489 | 0.0824 | 0.5533 |
| 5 sessions | ≥ 0.55 | 0.1106 | 0.0575 | 0.5194 |
| 5 sessions | ≥ 0.75 | 0.0055 | 0.0020 | 0.3636 |

Higher confidence does not isolate correct calls. At 0.55, covered-row accuracy
is only 43.6–51.9% and full-population accuracy falls to 5.8–23.0% because
coverage drops below the stated 80% floor. At 0.50 coverage is 32.1% / 68.0% /
21.2% and full-population accuracy is 14.2% / 28.3% / 10.6%. Abstention cannot
rescue the target.

### 7.9 Binary directional diagnostic

A separate balanced LightGBM (400 trees, 31 leaves, learning rate 0.03) was
trained on development + validation rows that are up or down only, with sideways
rows removed, and scored on the up/down holdout rows. This tests whether
removing the sideways class helps; it was not used to select the deployed
candidate.

| Horizon | Population | TP | TN | FP | FN | Accuracy | Precision up | Recall up | Specificity | 95% CI (accuracy) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 session | 3,112 | 612 | 1,081 | 334 | 1,085 | 0.5440 | 0.6469 | 0.3606 | 0.7640 | 0.4878–0.5982 |
| 3 sessions | 3,386 | 1,166 | 753 | 601 | 866 | 0.5667 | 0.6599 | 0.5738 | 0.5561 | 0.5168–0.6163 |
| 5 sessions | 3,570 | 1,169 | 719 | 679 | 1,003 | 0.5289 | 0.6326 | 0.5382 | 0.5143 | 0.5053–0.5502 |

The binary diagnostic does not approach 70% accuracy or 90% per-class
precision/recall.

### 7.10 Feature importance and drift

Permutation importance on validation (train-only model, mean macro-F1 drop over
3 shuffles; small values indicate weak dependence):

| Horizon | Top features (mean macro-F1 drop) |
|---|---|
| 1 session | `breadth_sma20` 0.0351, `dow_fri` 0.0341, `mkt_trend` 0.0089, `mkt_drawdown60` 0.0070, `close_pos` 0.0055 |
| 3 sessions | `mkt_ret1` 0.0258, `ret1` 0.0120, `mkt_drawdown60` 0.0111, `rel_ret1` 0.0072, `breadth_sma20` 0.0062 |
| 5 sessions | `vol60` 0.0108, `ret3` 0.0088, `sma60_slope20` 0.0064, `atr14_pct` 0.0048, `ret1` 0.0046 |

Feature drift between development + validation and holdout (population stability
index, PSI):

- 1 session: **14** selected features have PSI > 0.2; worst are `mkt_vol20`
  4.12, `mkt_trend` 2.84, `mkt_ret20` 1.86, `mkt_ret5` 1.57,
  `mkt_drawdown60` 1.46.
- 3 sessions: **14** selected features have PSI > 0.2; worst are `mkt_vol20`
  5.33, `mkt_ret5` 2.75, `ad_ratio` 2.36, `mkt_ret20` 1.97, `mkt_trend` 1.87.
- 5 sessions: **4** selected features have PSI > 0.2; worst are
  `sma60_slope20` 0.58, `vol20` 0.24, `atr14_pct` 0.23, `ret60` 0.22,
  `rsi14` 0.15.

The short and medium models are trained on market-regime features that moved
far outside their training distribution. This is consistent with the validation
down-skew and holdout up-skew.

### 7.11 Monthly holdout accuracy

| Horizon | Month | Samples | Accuracy | Directional accuracy | Coverage |
|---|---|---:|---:|---:|---:|
| 1 session | 2026-10 | 992 | 0.3206 | 0.4633 | 1.0 |
| 1 session | 2026-11 | 2,356 | 0.4351 | 0.5593 | 1.0 |
| 1 session | 2026-12 | 744 | 0.4059 | 0.5689 | 1.0 |
| 3 sessions | 2026-10 | 1,116 | 0.3970 | 0.5054 | 1.0 |
| 3 sessions | 2026-11 | 2,356 | 0.4100 | 0.4901 | 1.0 |
| 3 sessions | 2026-12 | 496 | 0.3629 | 0.4369 | 1.0 |
| 5 sessions | 2026-10 | 1,364 | 0.4069 | 0.4968 | 1.0 |
| 5 sessions | 2026-11 | 2,356 | 0.4143 | 0.4912 | 1.0 |
| 5 sessions | 2026-12 | 248 | 0.3790 | 0.4700 | 1.0 |

No month is close to the target; accuracy ranges from 32.1% to 43.5%.

### 7.12 Acceptance gates

| Horizon | Accuracy > 70% | Per-class P ≥ 90% | Per-class R ≥ 90% | TP ≥ 90 | TN ≥ 90 | Coverage ≥ 80% | Confusion reconciles | Passed |
|---|---|---|---|---|---|---|---|---|
| 1 session | **False** | **False** | **False** | True | True | True | True | **False** |
| 3 sessions | **False** | **False** | **False** | True | True | True | True | **False** |
| 5 sessions | **False** | **False** | **False** | True | True | True | True | **False** |

`all_acceptance_passed = false`. Deployment object in `final-results.json`:
`{"deployed": false, "reason": "acceptance criteria not met on the locked holdout", "ui_changed": false}`.

## 8. Diagnosis and failed hypotheses

1. **No out-of-sample edge.** The best fold macro F1 was 0.3654 (1 session);
   selected holdout accuracies were 40.0–41.0%. Models are close to the
   majority/persistence/SMA band and lose on accuracy to persistence/SMA at 3
   and 5 sessions. This is not a tuning gap; it is the absence of a stable
   predictive signal in the current features.
2. **Severe class trade-off.** Every selected model over-predicts down. In the
   holdout, predicted down counts were 2,556 / 2,764 / 2,366 against actual
   down supports of 1,415 / 1,354 / 1,398. Down recall is 0.63–0.74, but up
   recall is 0.26–0.33 and sideways recall is 0.09–0.22. Balanced weights and
   validation-tuned multipliers did not fix the problem; they trade one class
   for another.
3. **Regime shift and drift.** Validation had 43–62% down labels; holdout had
   35% down and 41–55% up. Short and medium selected features have 14 PSI > 0.2
   values each, with market volatility and trend features moving by 2–5 PSI
   units. Prior weights tuned on a down-heavy validation window amplify the
   wrong class on the holdout.
4. **Calibration and confidence do not create accuracy.** Temperature scaling
   improves ECE for 1 and 3 sessions but not enough to change the ranking, and
   the 5-session calibration is worse after scaling. Confidence thresholds cut
   coverage faster than they raise accuracy; covered accuracy never reaches
   60%, and full-population accuracy collapses when coverage is reduced.
5. **Binary task is also weak.** Removing sideways does not help: the separate
   up/down LightGBM reaches 52.9–56.7%, with up recall 0.36–0.57. Sideways is
   not the only obstacle.
6. **Feature ablation has no consistent winner.** Market-only features are
   weakest at 1 and 3 sessions; price-only is best at 3 sessions; volume removal
   does not hurt; compact subsets win at 1 and 5 sessions. Feature importance is
   small (largest mean macro-F1 drop 0.035), so no feature family carries a
   dominant, stable signal.
7. **Failed model families and hypotheses:** logistic regression, RF, extra
   trees, XGBoost, MLP, balanced ensembles, multistage models, volatility and
   trend regimes, shallow/compact LGBM, one-vs-rest variants, LDA, KNN,
   focal-loss LGBM, linear SVM, class weights, class-prior multipliers,
   confidence abstention and temperature calibration. QDA won validation at 3
   sessions but still failed the holdout. None met acceptance.

## 9. Why the target cannot be met with this dataset

- **Mathematical constraint.** Per-class recall ≥ 90% on all three classes
  requires overall accuracy ≥ 90%, and because abstentions count as errors it
  also requires coverage ≥ 90%. The 70% accuracy and 80% coverage listed
  conditions are not sufficient; the target as written is a ~90% accurate,
  3-class, 1–5 session directional model.
- **Empirical ceiling.** Across 76 experiments, best holdout accuracy was
  40.95%; the binary diagnostic was at most 56.7%; confidence filtering never
  produced 90% precision at useful coverage; no candidate beat simple baselines
  consistently across horizons.
- **Data ceiling.** The stored history is about one year of daily bars, with no
  adjusted-close/corporate-action adjustment, no point-in-time universe, no
  fundamentals, no news history before 2026-11-04, only 14 dates of one-minute
  bars, no sector or VIX series, and an unverified holiday calendar. Excluding
  three split/bonus-affected instruments removes some contamination but does not
  create the missing signal.
- **Required new data.** To make a credible attempt, collect multi-year split-
  and dividend-adjusted daily bars, point-in-time index membership including
  delisted names, a verified exchange calendar, fundamentals with publication
  dates, timestamped historical news/events, full-history intraday bars and
  order-flow or liquidity data, sector indices and a volatility index. The
  source must be licensed or otherwise legitimate; no paid data was used here.
- **Target review.** Even with richer data, 90% per-class precision and recall
  on 1–5 session equity direction is far beyond the typical predictability of
  daily returns. The acceptance target should be reviewed before more compute
  is spent, or the task should be redefined (for example, a calibrated
  probability threshold with a realistic precision floor, a longer horizon, or
  a relative-ranking task). The target was not lowered silently.

## 10. Outcome tracking and production state

- Production forecast records are immutable; outcomes are stored separately in
  `forecast_outcomes` and resolved only after target date plus grace; a resolved
  outcome never rewrites a forecast. Existing forecasting tests cover this
  (81 tests + 35 subtests; the combined run with the new metrics tests is 89
  passed + 35 subtests).
- Read-only store check at the end of the campaign: **8 `forecast_records`**,
  **0 `forecast_outcomes`**, **11 `forecast_performance` rows**. No outcome was
  manufactured, no live forecast was resolved or edited, and no live accuracy
  claim is made from these records.
- No production model, policy, threshold, API route, UI label or strategy was
  changed. No production restart, deployment, order, wallet, ledger, portfolio,
  authorization or notification change occurred.

## 11. Continuous learning, monitoring and rollback (not deployed)

Implemented for evaluation only:

- Whole-date bootstrap intervals and monthly slices expose instability over
  time.
- PSI drift monitoring between the fitted reference window and the holdout is
  reported per feature; thresholds above 0.2 are flagged. A production monitor
  would need an alert policy and a retraining protocol, neither of which is
  enabled here.
- Model/candidate provenance is recorded by candidate ID, prior weights,
  dataset hash, feature-matrix hash and model fingerprint. The ledger and
  `selection.json` are the version registry for this campaign.
- Rollback is not armed because no model was deployed. Any future deployment
  must keep the prior production model untouched, require acceptance-gate
  evidence on a new locked holdout, and preserve a tested rollback path.

## 12. Resource management

- All folds, candidate fits and the final refit used one thread
  (`n_jobs=1`/`OMP_NUM_THREADS=1`) to avoid the multi-thread slowdown seen on
  this machine.
- 76 ledgers were run with a resumable JSONL ledger and checkpoint state; an
  interrupted run resumes rather than repeating finished entries.
- No GPU, no paid compute, no paid data. One long timing value (60,003 s) is a
  machine-suspension artifact, not compute.
- The lock file prevents a second holdout evaluation.

## 13. Artifacts and reproduction

Directory `tmp/forecast_autonomous_improvement/`:

- `data.py`, `models.py`, `campaign.py`, `final_eval.py`, `summarize.py`,
  `test_dataset.py`.
- `dataset.npz`, `dataset_meta.json`, `data_audit.json`.
- `experiments.jsonl` (76 entries), `campaign_state.json`, `selection.json`.
- `final-results.json`, `final_eval.lock`.
- `campaign_tables.md`, `reliability_short_1_session.png`,
  `reliability_medium_3_sessions.png`, `reliability_long_5_sessions.png`.
- `archive_dataset_v1/` (superseded dataset-v1 ledger, preserved).

Evaluation module and tests:

- `src/novacontrol/novamarket/forecasting/evaluation.py`.
- `tests/test_forecast_evaluation_phase5.py`.

Model fingerprints in `final-results.json`:

- 1 session: `ea71539e27bfc3fc5ed0573928822f23130150267aa62e0dc5569c1666f4646b`
- 3 sessions: `0ba1822cdff5269f6e46bdb399a150faecbca7d6225ba7bf8ea9cddd778f54a4`
- 5 sessions: `ae6df3075c939eebe0b9bcdea455f07095d8338f226a6176dfd31efd5ddd5653`

Reproduction from `novamarket/`:

```bash
PYTHONPATH=src python tmp/forecast_autonomous_improvement/data.py
PYTHONPATH=src python tmp/forecast_autonomous_improvement/campaign.py --round round1 --round round2 --round round3 --round round4
PYTHONPATH=src python tmp/forecast_autonomous_improvement/campaign.py --round select
PYTHONPATH=src python tmp/forecast_autonomous_improvement/final_eval.py
(cd tmp/forecast_autonomous_improvement && python summarize.py)
PYTHONPATH=src python -m pytest tests/test_forecast_evaluation_phase5.py tests/test_novamarket_forecasting.py -q
(cd tmp/forecast_autonomous_improvement && PYTHONPATH=../../src python -m pytest test_dataset.py -q)
```

`final_eval.py` refuses a second read while `final_eval.lock` exists. To
reproduce from scratch, use a copy of the artifacts and remove the lock only
after confirming no previous holdout result is being reused.

## 14. Verdict

**FAIL — the acceptance target was not met.** All three horizons fail accuracy
and per-class precision/recall; only TP/TN counts, coverage and consistency
reconciliation pass. The best holdout accuracy is 40.95% and the best macro F1
is 0.3681.

**The campaign remains OPEN.** No production deployment, no UI accuracy claim,
no financial action, no commit, and no push. The next useful step is new,
legitimate, adjusted, point-in-time data and a review of the 90/90 per-class
target; more experiments on this dataset are not expected to close the gap.

## Appendix A — Candidate designs and hyperparameters

Every estimator uses `random_state=7`. Scale-sensitive families wrap a
`StandardScaler` inside the training pipeline. LightGBM and XGBoost use
`n_jobs=1`; RF, ET and KNN use `n_jobs=2`. "Balanced" means inverse-frequency
sample weights normalized to mean 1 (`N / (3 * class_count)`); for logistic,
RF and ET it also maps to the library's balanced class-weight option. No
exhaustive hyperparameter grid was run; settings are fixed defaults plus the
overrides listed here.

| IDs | Design | Key settings |
|---|---|---|
| `logistic`, `logistic_balanced` | Standardised linear model | `LogisticRegression(C=0.3, penalty="l2", solver="lbfgs", max_iter=3000)`; balanced uses `class_weight="balanced"` |
| `rf`, `rf_balanced` | Random forest | 350 trees, `max_depth=8`, `min_samples_leaf=25`, `max_features="sqrt"`; balanced uses `class_weight="balanced_subsample"`; unweighted `rf` was screened only on the 1-session horizon |
| `et_balanced` | Extra trees | 400 trees, `max_depth=12`, `min_samples_leaf=10`, `max_features="sqrt"`, `class_weight="balanced"` |
| `lgbm`, `lgbm_balanced` | Leaf-wise boosting | 250 trees, `num_leaves=31`, `max_depth=-1`, learning rate 0.03, subsample 0.85, colsample 0.85, `min_child_samples=40`, `reg_lambda=1.0` |
| `lgbm_shallow` | Shallow boosting | 500 trees, `num_leaves=15`, learning rate 0.02, `min_child_samples=60` |
| `xgb_balanced` | Regularised boosting | 250 trees, `max_depth=4`, learning rate 0.03, subsample 0.85, colsample 0.85, `reg_lambda=1.0`, `min_child_weight=5`, `tree_method="hist"` |
| `mlp` | Small neural network | `StandardScaler` + `MLPClassifier(hidden_layer_sizes=(64, 32), alpha=1e-3, batch_size=512, learning_rate_init=1e-3, max_iter=250, early_stopping=True, n_iter_no_change=12, validation_fraction=0.1)` |
| `ensemble`, `ensemble_balanced` | Soft voting | Mean probability of balanced logistic (`C=0.3`), balanced LGBM (350 trees, 31 leaves) and balanced ET (350 trees, depth 10); the round-3 ID uses the same members |
| `svm` | Linear margin (archived v1 only) | `StandardScaler` + `CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", max_iter=5000), cv=3)` |
| `lda` | Shared-covariance discriminant | `StandardScaler` + `LinearDiscriminantAnalysis()` |
| `qda` | Class-specific covariance discriminant | `StandardScaler` + `QuadraticDiscriminantAnalysis(reg_param=0.05)` |
| `knn_compact` | Local neighbours | `StandardScaler` + `KNeighborsClassifier(n_neighbors=75, weights="distance")` on 17 compact features |
| `ovr_lgbm` | One-vs-rest boosting | Three balanced binary LGBMs (300 trees, 15 leaves, `min_child_samples=40`); normalised class probabilities |
| `ovr_logistic` | One-vs-rest linear | Three balanced binary logistic models (`C=0.3`); normalised class probabilities |
| `focal_lgbm` | Focal-weighted boosting | Base balanced LGBM (250 trees, 31 leaves); per-row weight `(1 - p_true)^2 * balanced_weight`; final LGBM (300 trees, 25 leaves) |
| `multistage_lgbm` | Two-stage decomposition | Balanced LGBM move-vs-sideways (250 trees, 15 leaves), then balanced LGBM up-vs-down on non-sideways rows (250 trees, 15 leaves); multiply and renormalise |
| `regime_trend_lgbm` | Trend-regime experts | Split on `mkt_ret20` (column 37) > 0; per-regime balanced LGBM (350 trees, 15 leaves, `min_child_samples=30`); fall back to one all-data LGBM if any regime has < 400 rows |
| `regime_vol_lgbm` | Volatility-regime experts | Split on `vol20` (column 7) tertiles; same per-regime LGBM |

Feature groups used by round 2: price 24, micro 11, market 17, all except
volume 51 (54 minus `volume_ratio5`, `volume_z20`, `log_volume_change`), and
compact 17 (`ret1`, `ret5`, `ret20`, `vol20`, `rsi14`, `macd_norm`,
`sma20_dist`, `gap`, `range1`, `close_pos`, `volume_ratio5`, `mkt_ret5`,
`mkt_ret20`, `rel_ret20`, `breadth_sma20`, `cs_rank_ret5`, `beta60`).

Class-prior multipliers are selected on validation over the 7 × 7 × 7 grid of
(up, down, sideways) values in {0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0}, maximizing
validation macro F1; the selected candidate must have validation coverage
≥ 0.8. Temperature scaling is fitted on validation log loss only and is
reported as a calibration diagnostic.
