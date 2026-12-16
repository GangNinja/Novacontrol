# Monday opening forecast — 2026-12-14 (NSE and BSE Reliance)

Status: **Weekend reference only. Not a trading decision. No order, intent or allocation was made from it.**

Generated: 2026-12-12 18:00 UTC cutoff (Saturday). Run at 2026-12-12 (weekend).
Evidence: `novamarket/tmp/monday_opening_forecast_2026-12-14/forecast_evidence.json`
Run script: `novamarket/tmp/monday_opening_forecast_2026-12-14/run_forecast.py`

## 1. What the method actually forecasts

The existing `ForecastEngine` (`nm06-forecast-1.0`) forecasts a **close-to-close return** for the next session. It has **no opening-price model**. The opening figure below is therefore a **derived reference** (last close × predicted close-to-close return). It is not an opening-price prediction and must not be scored as one.

Primary model: `random_walk` (the engine default; no validated selection stored for these instruments). Method: empirical 1-session returns, zero drift.

## 2. Data used (isolated copies, not production)

| Item | XNSE:RELIANCE | XBOM:RELIANCE |
|---|---|---|
| Last valid session | 2026-12-11 | 2026-12-11 |
| Last official close | 1284.70 (nse_bhavcopy, valid) | 1282.20 (bse_bhavcopy, valid) |
| Last open / high / low | 1274.00 / 1291.00 / 1269.00 | 1277.75 / 1291.30 / 1268.85 |
| Daily rows (raw) | 263 | 222 |
| Usable sessions in engine | 259 (2025-11-25 → 2026-12-11) | 210 (2026-02-02 → 2026-12-11) |
| Providers | yahoo 258, nse_bhavcopy 5 | bse_bhavcopy 204, yahoo 18 |
| Duplicate sessions | 4, all conflicting (Yahoo vs bhavcopy) | 12, all conflicting |
| Missing weekdays | 15 (mostly exchange holidays) | 15 |
| Input hash before run (sha256) | 591c1534fde6… | acc79c7c66ab… |

Duplicate handling: the engine keeps one close per session; the official bhavcopy row wins over Yahoo. The 12 BSE duplicates were not checked one by one for value agreement in this run. Yahoo rows are marked stale in the quality column.

Corporate actions: not checked in this run. Treat close-based adjustment as unverified.

Sufficiency: both datasets exceed the engine's minimum (80 usable bars). Sufficient for the reference model. Not sufficient to claim an opening price.

Note: XBOM has no 2026-12-10 session; XNSE has one. Cross-exchange comparison is on prices only. Do not mix the two.

## 3. Forecast — close-based next session (target 2026-12-14)

| | XNSE:RELIANCE | XBOM:RELIANCE |
|---|---|---|
| Predicted return | −0.028 % | −0.060 % |
| Reference close (predicted) | 1284.34 | 1281.44 |
| Range (10th–90th pct) | 1262.26 – 1305.48 | 1259.73 – 1303.85 |
| Gap vs last close (₹) | −0.36 | −0.76 |
| Gap vs last close (%) | −0.03 % | −0.06 % |
| P(up > 0.5 %) | 0.287 | 0.292 |
| P(down < −0.5 %) | 0.353 | 0.383 |
| P(sideways) | 0.360 | 0.325 |
| Scenario | Neutral (sideways is most likely) | Neutral (sideways is most likely) |
| Uncertainty | medium (width 3.4 %) | medium (width 3.4 %) |
| Regime label | trending_down | trending_down |
| Probability status | uncalibrated | uncalibrated |

Confidence: **low to medium.** The range is wide (about ±1.7 %). Probabilities are not calibrated (policy: report only). The 60-day trend is down (RSI about 28–29, 20-day SMA gap −5 %). The predicted drift is near zero, so the model gives no directional edge.

## 4. Opening-price expectation

Derived only. Not a model output. The engine has no open-price model, so the opening expectation is the close-based reference above. Expect the actual opening to differ from this reference by the normal overnight gap. The historical gap distribution was not measured in this run.

## 5. Limitations

- No opening-price model exists in this build. This is a close-based reference.
- Forecast is uncalibrated.
- Snapshot taken on the weekend. The target-date defect is fixed (see Section 7). The weekend cutoff gives Monday, so the values are unchanged. Holidays are not modeled.
- Data are from isolated copies. Production was not read for forecasting.
- Yahoo rows are stale-quality. Four XNSE and twelve XBOM duplicated sessions are conflicting.
- No news, events or corporate-action check.
- Forecast is separate from trading. No intent, order or allocation exists.

## 6. Comparison procedure (Monday)

Follow `docs/NM_MONDAY_LIVE_ACCEPTANCE_PLAN_2026-12-14.md`, Part 8. Do not revise this forecast after the open. Store any revision separately.

## 7. Target-date fix (FC-TGT)

- Defect: `ForecastEngine._target_at` added one calendar day before counting sessions. A weekday pre-open cutoff skipped that day. Example: cutoff Mon 2026-12-14 03:00 UTC gave Tuesday.
- Fix: the target is the close of the first exchange session not yet closed at the cutoff. A weekday before the close counts today. Regression test `test_weekday_pre_open_cutoff_targets_that_days_session` fails before the fix and passes after.
- Effect on the weekend snapshot: none. The Saturday cutoff still targets Monday 18:00 UTC, and the forecast was not rerun.
- Not changed: the separate `_target_at` in the statistical service.

## 8. Immutable snapshot

Forecast ids from the final weekend run (isolated copies, not production; created 2026-12-12 18:00 UTC):
- XNSE:RELIANCE `fc_f59335c3c39d8f25464d` (digest `2109fb9e898c90053308fdbbe1fc72da`)
- XBOM:RELIANCE `fc_8f0a00d28dc8cfbc06e7` (digest `b2788004d7530360e25e21b8849c7e3f`)

The full records are in `forecast_evidence.json`. Earlier runs at 2026-12-14 03:00 UTC were superseded and are not used.

Status: **NOT VERIFIED against Monday's official open.** Scoring is pending.
