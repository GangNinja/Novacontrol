# NovaMarket — persisted five-day forecast evaluation procedure

Prepared: **2026-12-05**  
Models: RELIANCE XGBoost and AARTIIND LightGBM, both **research-only / not
promoted**.  
Current status: **PENDING — no realised outcome is claimed.**

## 1. Correction: the target is 2026-12-11, not 2026-12-09

An earlier acceptance note assumed the persisted five-day forecasts targeted
**2026-12-09**. The persisted records themselves say otherwise. All three
gradient forecasts carry:

```text
target_at = 2026-12-11T10:00:00+00:00
```

The evaluation therefore resolves the target from each stored record, not from a
report assumption. No outcome before 2026-12-11 is valid, and no outcome is
reported merely because a later date has arrived.

## 2. Exact persisted forecasts

| Forecast id | Instrument | Model | Generated (UTC) | Target (UTC) | Reference | Predicted | 80% interval |
|---|---|---|---|---|---:|---:|---|
| `gbf_c741c58f7860dc591a12` | `XNSE:RELIANCE` | xgboost `pi06-gb-1.0-xgboost-dbdf6d1a7c158298` | 2026-12-05T10:51:52Z | **2026-12-11T10:00:00Z** | 1,349.10 | 1,325.11 | 1,264.74 – 1,336.76 |
| `gbf_46fd7a5022c1c8ed55f6` | `XNSE:AARTIIND` | lightgbm `pi06-gb-1.0-lightgbm-d058503d43db3990` | 2026-12-05T10:59:29Z | **2026-12-11T10:00:00Z** | 445.80 | 459.95 | 433.97 – 473.43 |
| `gbf_837dfd53ccbba85cbb05` | `XNSE:AARTIIND` | lightgbm `pi06-gb-1.0-lightgbm-d058503d43db3990` | 2026-12-05T11:29:15Z | **2026-12-11T10:00:00Z** | 445.80 | 459.95 | 433.97 – 473.43 |

The two AARTIIND rows are distinct stored forecast ids generated 30 minutes
apart; they are not one row counted twice. The later row is the post-persistence-
fix generation. Both are valid records and both are evaluated.

Reference prices are the model's own `reference_price` from the 2026-12-02
completed daily bar. They are not live quotes.

## 3. Evaluation method

The evaluator is `scripts/evaluate_persisted_forecasts.py` (read-only SQLite).

### 3.1 Observation selection

1. Read `target_at` from the persisted row; compare it with the payload's
   `target_at`. A mismatch is `INVALID_TARGET_MISMATCH` and is not scored.
2. Convert the target to the instrument's exchange timezone (`Asia/Kolkata` for
   NSE/BSE).
3. Select the **completed daily bar whose session date in that timezone equals the
   target date**.
4. Refuse partial bars and bars whose quality is `invalid`/`rejected`.
5. **Never substitute a later bar.** If the target-session bar is absent, the
   result is `PENDING_OBSERVATION` inside the grace window or
   `MISSING_OBSERVATION` after it. A later session would be look-ahead and is
   forbidden.

The daily bar's `observed_at` is the session start (09:15 IST); its `close` is the
session close. Matching the **local session date** is therefore correct even
though the target instant is 15:30 IST. The evaluator does not require
`observed_at >= target_at`, which would incorrectly skip the target session.

### 3.2 Metrics

When an eligible bar exists:

- realized price = the bar's close;
- realized return = realized / reference − 1;
- absolute error = |predicted − realized|;
- percentage error = absolute error / realized;
- interval covered = lower ≤ realized ≤ upper;
- declared direction vs realized direction, using the model's
  `neutral_band_pct` (0.5% in the persisted config); a declared `uncertain`
  direction is **not scored** as right or wrong;
- baseline reference = the instrument's best baseline MAE from
  `model-training-summary.json` (ARIMA: RELIANCE 33.4842, AARTIIND 20.3636);
- error / baseline MAE ratio.

A single outcome versus a test-window MAE is a **spot check**, not a statistical
comparison. The evaluator labels it that way and never promotes a model.

### 3.3 Status vocabulary

| Status | Meaning |
|---|---|
| `PENDING_TARGET_NOT_REACHED` | The evaluation instant is before `target_at`. No outcome exists. |
| `PENDING_OBSERVATION` | Target reached, but the completed target-session bar is not stored yet and the grace window is open. |
| `MISSING_OBSERVATION` | Target reached and the grace window expired without a usable bar. Do not fabricate a substitute. |
| `EVALUATED` | A completed target-session bar exists and the metrics were computed. |
| `STALE_NOT_EVALUATED` | The persisted forecast is marked stale; it is not scored. |
| `INVALID_LOOKAHEAD` | The forecast was not generated strictly before its target. |
| `INVALID_TARGET_MISMATCH` | Column and payload targets disagree. |
| `INVALID_PRICE` | Reference or realized price is non-positive. |

## 4. Current result — 2026-12-05

Command:

```bash
PYTHONPATH=src python scripts/evaluate_persisted_forecasts.py \
  --store .runtime/nvm-final/data/novamarket.sqlite3 \
  --baseline docs/evidence/novamarket_predictions/model-training-summary.json \
  --json-out docs/evidence/novamarket_predictions/forecast-evaluation-2026-12-05.json \
  --markdown-out docs/NOVAMARKET_FORECAST_EVALUATION.md
```

Result: **3/3 `PENDING_TARGET_NOT_REACHED`**, 0 evaluated, 0 missing, 0 invalid.
The target is 2026-12-11; the run date is 2026-12-05. No realised price, error or
accuracy is reported.

The evaluator was also exercised against a past-dated persisted forecast to
prove the `EVALUATED` path (one `XBOM:ADANIENT` 5d record, target 2026-11-30,
completed bar found). That is a tool-path test, not evidence for the three
RELIANCE/AARTIIND forecasts and not a promotion result.

## 5. When to re-run

Do not re-run for a realized outcome before **2026-12-11T10:00:00Z** (15:30 IST).
After that:

1. Confirm the 2026-12-11 NSE session actually completed and the daily bars are
   stored with `partial=0`, `quality=valid`.
2. Run the command above.
3. If a forecast is `PENDING_OBSERVATION`, wait; do not substitute the next
   session.
4. If it is `MISSING_OBSERVATION`, record the data gap and investigate the
   ingestion; do not report an outcome.
5. If it is `EVALUATED`, report the realized price, absolute error, interval
   coverage and direction result with the spot-check caveat.

The evaluator uses the real clock by default. `--now` exists only for tests and
dry runs; do not use a fabricated `--now` to produce an acceptance result.

## 6. Model promotion rule

The current models fail the project's promotion gate:

| Instrument | Model | Test MAE | Best baseline MAE | Direction accuracy | 80% interval coverage | Gate |
|---|---|---:|---:|---:|---:|---|
| RELIANCE | XGBoost | 52.8895 | 33.4842 (ARIMA) | 7.41% | 29.63% | not suitable / provisional |
| AARTIIND | LightGBM | 26.0995 | 20.3636 (ARIMA) | 0.00% | 46.43% | not suitable / provisional |

Coverage floors are 64.91% and 65.18% respectively. Both models are
`production_ready=false`, `promotion=not_promoted`, with no risk or execution
authority.

A live outcome can inform the next training/evaluation cycle, but **one outcome
cannot promote a model**. Promotion requires the full promotion gate over a
sufficient out-of-sample sample, plus explicit approval. This procedure never
promotes, never grants trading authority and never feeds a forecast into the
manual order path as an authorization.

## 7. Look-ahead and data-quality safeguards

- The forecast must be generated strictly before `target_at`; otherwise
  `INVALID_LOOKAHEAD`.
- Only the target session's completed daily bar is eligible; later bars are not
  substituted.
- Partial or invalid bars are not outcomes.
- `target_at` is read from the record, not hard-coded.
- The script never writes to `prediction_forecasts`, `market_bars`,
  `forecast_outcomes` or any other table.
- A missing observation is reported as missing, never as zero error or a win.

## 8. Evidence and reproduction

Evidence:

- `docs/evidence/novamarket_predictions/forecast-evaluation-2026-12-05.json` —
  exact ids, target, status, reason, no fabricated metrics.
- `docs/NOVAMARKET_FORECAST_EVALUATION.md` — human-readable status table.
- `docs/evidence/novamarket_predictions/model-training-summary.json` — training
  splits, test metrics and gate failures.
- `docs/evidence/novamarket_predictions/persisted-forecasts.json` — original
  persisted forecast evidence.

Checks:

```bash
python -m ruff check scripts/evaluate_persisted_forecasts.py
python -m mypy scripts/evaluate_persisted_forecasts.py
```

Both are clean. The evaluator ran against the read-only real store and changed no
row.
