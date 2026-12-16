# NovaMarket Forecasting Phase 4 (2026-12-13)

**Result: the 70% / 90 TP / 90 TN target was not achieved.** The best honest
holdout was 52.4% on the one-session binary task. No model was deployed. All
artifacts are in `tmp/forecast_phase4_2026-12-13/`.

## 1. Existing architecture

- `forecasting/estimators.py` produces the NM-06 probability rows
  (`random_walk`, `historical_mean`, `drift`, `ewma`).
- `forecasting/validation.py` walks origins forward, selects one estimator per
  horizon on validation data, and reports 3-class and binary metrics.
- `ForecastPolicy` owns the horizons, threshold, minimum history and
  thresholds for suspension.
- `forecasting/store.py` keeps immutable forecast records and a separate
  `forecast_outcomes` table with `pending/evaluated/unresolved` status.
- `forecasting/engine.py` creates forecasts from closes before the origin and
  resolves an outcome only after the target date plus the grace period. A
  recorded outcome never rewrites the forecast.
- `trend_sma` is a trading hypothesis in the learning/backtest layer, not a
  forecasting estimator. I did not change it.
- The UI reads forecast records and outcomes from the API; no accuracy claim
  was added.

## 2. Label and leakage audit

- Origin is close `i`; target is close `i + horizon`. Checks in the new
  pipeline assert `target_day > origin_day` and use no bar after `i`.
- Label: future return `close[i+h]/close[i] - 1`; `> +0.5%` up, `< -0.5%`
  down, else sideways. This matches the preserved Phase 1 definition.
- Prices are the stored Yahoo closes. The store does not carry an
  adjustment/corporate-action flag, so splits/dividends are **not** verified.
  This remains a data-quality defect.
- Missing sessions: only rows present in the store are used; the horizon counts
  trading rows, not calendar days.
- Flat moves are labelled sideways; the model was not allowed to drop them.

## 3. Evaluation framework

`tmp/forecast_phase4_2026-12-13/experiment.py`:

- 125 instruments, 33,808 daily bars, 2025-10-29 to 2026-12-09,
  SHA-256 `823e8362…ceb76`.
- Split by **origin date**: 70% development, 15% validation, 15% holdout.
- Purge by **target date**: no training target reaches the validation start and
  no validation target reaches the holdout start.
- No random split. Scaling is fitted inside each training pipeline only.
- One holdout scoring per horizon. Validation chooses the model.
- Selection now requires validation directional coverage ≥ 0.5; if no model
  meets it, all models are eligible and the limitation is reported.
- Uncertainty: date-block bootstrap, 300 rounds, resampling whole dates so
  same-day correlated stocks are not counted as independent.
- Abstention: a directional call needs predicted class `up/down` and maximum
  probability ≥ 0.55. Coverage and abstention are always reported.

**TP/TN definition:** among confident directional calls, `up` is positive.
TP = actual up / predicted up; TN = actual down / predicted down; FP = actual
down / predicted up; FN = actual up / predicted down.

## 4. Features

15 features, all computed at or before the origin: 1/5/20-session return,
20-session volatility, RSI-14, normalized MACD histogram, distance from SMA-20,
SMA-20 slope, 5/20 volume ratio, volume spike, volume coefficient of variation,
market 5/20 return, and stock-minus-market 5/20 return.

Hypotheses: momentum and trend should persist at multi-session horizons;
volume expansion should confirm moves; market-relative features should remove
the common index factor.

## 5. Results per horizon

Holdout: 1,375 / 1,000 / 750 rows. 3-class accuracy includes sideways.

| Horizon | Selected | 3-class acc. | Balanced acc. | Directional acc. | Coverage | Abstain | TP | TN | FP | FN | 95% CI (directional) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 session | random forest | 38.18% | 35.9% | — (no calls ≥0.55) | 0% | 100% | 0 | 0 | 0 | 0 | — |
| 3 sessions | hist. gradient boosting | 42.30% | 33.55% | 45.15% | 64.9% | 35.1% | 202 | 91 | 90 | 163 | 35.5–55.8% |
| 5 sessions | logistic regression | 46.93% | 28.85% | 47.00% | 99.9% | 0.1% | 10 | 342 | 298 | 2 | 41.4–51.0% |

Confusion matrices (actual rows × predicted):

- 1 session: up 54/468/1, down 36/471/0, sideways 24/321/0.
- 3 sessions: up 262/165/4, down 237/161/6, sideways 99/66/0.
- 5 sessions: up 10/298/0, down 2/342/0, sideways 0/98/0.

Only the 3-session model has both TP and TN ≥ 90, but its accuracy is 45.15%,
so it does not meet the target. The 5-session model has TN = 342 but TP = 10.
The 1-session model made no confident directional call on the holdout.

## 6. Baselines (holdout, directional)

| Horizon | Majority | Persistence | SMA-20 | Best model |
|---|---|---|---|---|
| 1 session | 34.2% | 35.3% | **41.5%** | no call |
| 3 sessions | 37.4% | 41.9% | **45.6%** | 45.2% |
| 5 sessions | 43.2% | 39.5% | **48.8%** | 47.0% |

A simple SMA direction matches or beats every learned model. The learned models
do not show a reliable gain over the baseline.

Preserved NM-06 holdout (Phase 1, different split): 36.7% / 42.1% / 40.9%
3-class for 1/3/5 sessions. The new numbers are in the same low range.

## 7. Validation model comparison

Validation 3-class / directional / coverage:

- 1 session: logistic 36.9/37.5/3.2%, HGB 33.5/41.6/31.4%, RF 35.4/45.9/21.4%.
- 3 sessions: logistic 36.6/36.9/97.1%, HGB 41.1/42.7/72.6%, RF 40.9/40.7/40.5%.
- 5 sessions: logistic 42.4/42.2/99.4%, HGB 40.0/38.5/52.3%, RF 45.9/37.2/6.9%.

## 8. Ablation and importance

- 1 session: price-only 34.7%, volume-only 33.8%, market-only 36.6%.
- 3 sessions: price-only 39.4%, volume-only 35.0%, market-only **42.0%**.
- 5 sessions: price-only 41.9%, volume-only 38.6%, market-only 40.0%.

Removing volume does not hurt; the market-only feature group is strongest at 3
sessions. Top permutation importances were MACD, relative 20-day return, SMA
distance, RSI and volume spike, with small magnitudes (≤0.033).

## 9. Binary diagnostic

A zero-threshold up/down task with gradient boosting, same split:

| Horizon | Accuracy | Coverage | TP | TN |
|---|---|---|---|---|
| 1 session | **52.38%** | 67.6% | 319 | 166 |
| 3 sessions | 49.14% | 87.7% | 274 | 156 |
| 5 sessions | 46.99% | 97.7% | 283 | 60 |

Even with sideways removed, accuracy is at or near chance. This is the clearest
evidence that the missing target is signal, not threshold formatting.

## 10. Confidence calibration

Medium-horizon confidence bands: 45.2% at ≥0.55, 44.4% at ≥0.65, 43.2% at
≥0.75, 39.4% at ≥0.85. Accuracy falls as confidence rises. The probabilities
are not usable for abstention; ECE was 0.127 / 0.206 / 0.161. No confidence
gate can be used to claim 70%.

## 11. Root causes

1. Daily and weekly direction on this universe is close to a martingale. A 70%
   hit rate needs an edge that these price/volume features do not contain.
2. `drift`/`ewma` collapse to one direction (sideways recall 0–13%), and the
   probed classifiers also almost never predict sideways.
3. The 0.5% threshold makes sideways a real class (20–25%), so 3-class accuracy
   is capped below binary accuracy.
4. Pooled dates overstated the earlier sample. Date-block CIs are wide (for
   example 35.5–55.8% at 3 sessions).
5. Volume features add no measurable value; market-relative features help at
   3 sessions but not enough.
6. Prices are not verified for corporate-action adjustment.

## 12. Outcome tracking

The engine and store already implement the lifecycle: immutable forecasts,
separate outcome table, resolution only after the target plus grace period, and
unresolved records kept apart. `tests/test_novamarket_forecasting.py` passes
**81 tests + 35 subtests**. The live store has 8 forecast records and 0 resolved
outcomes; no live resolution was forced, and no accuracy is claimed from them.

## 13. Files and artifacts

- `tmp/forecast_phase4_2026-12-13/experiment.py` (framework and candidates)
- `tmp/forecast_phase4_2026-12-13/binary_diagnostic.py`
- `phase4-results.json`, `binary-results.json`
- this report, `docs/STATUS.md`, `docs/DEVELOPMENT_LOG.md`

No production model, strategy, wallet, ledger, portfolio or authorization file
was changed. No candidate was deployed.

## 14. Verdict

| Requirement | Result |
|---|---|
| 70% accuracy, untouched holdout | **FAIL** — best 52.4% (1-session binary) |
| ≥90 TP and ≥90 TN per horizon | **FAIL** — only 3-session TP/TN counts pass, at 45% accuracy |
| Baselines preserved and compared | PASS |
| Date-grouped, purged, chronological evaluation | PASS |
| Leakage audit | PASS on pipeline checks; corporate-action adjustment **unverified** |
| Confidence intervals and coverage | PASS |
| Outcome lifecycle tests | PASS (81 tests) |

The target is not met. The measured evidence says the current data and feature
set do not support a 70% directional claim, and the honest next step is new
information (fundamentals, news, intraday/open data, or adjusted prices), not
more tuning on this holdout.
