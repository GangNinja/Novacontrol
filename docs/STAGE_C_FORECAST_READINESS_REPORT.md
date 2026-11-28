# NovaMarket — Stage C Forecast Readiness Report

Date: 2026-11-27. Paper-only. No broker order, live execution or model promotion
was performed by this work; nothing here closes Stage C.

## 1. What "ready" means here

A forecast is **ready for the decision path** only when all four are true:

1. a real model artifact exists whose training history is genuine and at or above
   `ForecastPolicy.min_training_bars` (140 daily bars);
2. the model is registered in the NM-06 lifecycle and one model is `active` for
   that horizon;
3. PI-12 can **select** it for the decision horizon label (`1d/3d/5d/30d/90d`);
4. a stored forecast for that horizon reaches the risk bridge without being
   filtered out by a vocabulary mismatch.

## 2. SC-R08-01 — horizon vocabulary — FIXED

The NM-06 `Horizon` values and PI-12's decision labels are different
vocabularies. Before the fix, a stored `one_week` forecast could never satisfy
`models(horizon="5d")`, so even a trained model was invisible to the decision
path.

One canonical map now lives in `novamarket/decision/forecast.py`
(`HORIZON_CANONICAL` + `canonical_horizon`):

| Decision label | NM-06 horizon |
|---|---|
| `5d` | `one_week` |
| `3d` | `few_sessions` |
| `30d` | `one_month` |
| `90d` | `three_months` |

- `RISK_HORIZON_MAP["5d"]` is `one_week` (it pointed at `few_sessions`).
- The PI-12 model lookup queries the store **unfiltered** and then filters
  canonically; a store-level filter on the wrong vocabulary returned nothing.
- The risk bridge resolves both the interval form (`5d`) and the label form
  (`one_week`), while intraday horizons remain excluded.
- `1d` remains the un-mapped decision label; it is not an NM-06 horizon and is
  never invented.

## 3. NSE — READY and proven end to end

| Item | Value |
|---|---|
| Exchange / instrument | XNSE / `XNSE:RELIANCE` |
| Genuine daily bars | **248** (≥ 140 minimum, unchanged) |
| Training result | `TRAINED`; selected model **`bootstrap`**, state `active` |
| Registered models (horizon `one_week`) | `bootstrap` active, `ewma` validated, `historical_mean` validated, `random_walk` validated, `drift` experimental, `zero_return` experimental |
| Generated forecast | `fc_42d151e421dd9f79a566`, horizon `one_week` |
| `PI-12.models(horizon="5d")` | returns **all 6** models |
| Bridge horizons | `["one_week"]` |
| Stored forecast horizons | `["one_week"]` |

This is the first end-to-end proof in Stage C that a real NSE model, its stored
forecast and the PI-12/risk-bridge consumers agree on one horizon. Evidence:
`tmp/stage_c_remediation_evidence/r08_train_xnse.json`.

Limits that remain honest:

- `validity` on the generated forecast is `null` — no matured outcome window was
  observed in this session, so no forecast accuracy is claimed.
- Six candidate models were registered; five are not `active`. That is the
  lifecycle working, not a failure.
- No calibration or promotion decision is implied by this report.

## 4. BSE — READY and proven end to end (history extended, minimum unchanged)

### 4.1 What the 140-bar requirement means

`train()` gates on `len(closes) < min_training_bars` (140), but the series is one
observation per exchange session (the training reader now applies the
one-close-per-session policy; duplicate provider rows are **not** observations).
Training also needs ≥5 chronological walk-forward origins after the 70/30 split.
For the 5-session `one_week` horizon that means:

```
origins = floor((sessions - 5 - 140) / 5) + 1
validation_origins = max(1, int(origins * 0.7))   # must be >= 5
```

161 sessions → 4 origins → 2 validation → refused (observed).
180 sessions → 8 origins → 5 validation → minimum that can train.
200 sessions → 12 origins → 8 validation → trained (observed).

So the exact requirement is **≥140 independent candles and ≥180 sessions for
`one_week`**. Neither number was lowered.

### 4.2 History acquired (official BSE only)

| Run | Range | Sessions | Inserted | Conflict | Rejected | Refused (older schema) |
|---|---|---|---|---|---|---|
| 1 | 2026-04-01 … 06-30 | 60 | 60 | 0 | 0 | 5 |
| 2 | 2026-02-01 … 03-31 | 39 | 39 | 0 | 0 | 3 |

Byte backups with SHA-256 were taken before each run
(`backup_xbom_pre_c2`, `backup_xbom_pre_c2b`). Eight sessions publish an older
BSE column set and were refused with an explicit column error — a documented
gap, never guessed or synthesised.

### 4.3 BSE result

| Item | Value |
|---|---|
| Exchange / instrument | XBOM / `XBOM:RELIANCE` |
| Rows (`1d`) | 207 |
| **Independent daily candles** | **200** (2026-02-02 … 2026-11-26) |
| Duplicate sessions / conflicting closes | 7 / 4 (never counted; official row wins) |
| Training | **TRAINED**; selected model **`ewma`**, state `active` |
| Registered models (`one_week`) | `ewma` active; `bootstrap`, `drift`, `historical_mean`, `random_walk` validated; `zero_return` experimental |
| Generated forecast | `fc_33a91daf96df1338b64f`, horizon `one_week`, model `ewma`, `validity = null` |
| `models(horizon="5d")` | **all 6** models |
| PI-12 `forecasts()` | 1 forecast returned |
| Persistence | retrieved by id: **true**; stored horizons `["one_week"]` |
| Bridge | horizons `["one_week"]` |
| Advisory-only | no mutating adapter method; orders 0→0, fills 0→0, ledger 4→4 |

Evidence: `tmp/stage_c_remediation_evidence/c2_train_xbom.json`,
`c2_sessions_before.json`, `c2_sessions_after2.json`, `c2_bse_source_probe.json`.

No synthetic bar was created, no NSE price was substituted, the two stores stay
isolated (`c3_c4_isolation.json`: no foreign instrument ids, 0 OHLCV violations,
integrity `ok`).

Consequence for C2: the BSE **forecast leg is ready and verified**; C2 itself
still needs an authorized decision run to record the BSE decision path.

## 5. Where the forecast sits in the paper decision flow

```
daily bars (experience store, deduped one-close-per-session)
        │
        ├── strategy (SMA 14)  ──► signal
        └── forecast context (5m short_term / 1d otherwise)
                                   │
                          NM-06 model registry
                                   │  canonical horizon
                          PI-12 models(horizon="5d")
                                   │
                          forecast_id ──► risk bridge ──► decision
                                                            │
                                            paper proposal / order (NM-08/NM-10)
```

Nothing in this chain places a broker order. NM-08 risk limits and NM-10 paper
execution are unchanged by this work.

## 6. Readiness verdict

| Exchange | Model | Selected | Stored forecast | PI-12 selectable | Ready for a decision run |
|---|---|---|---|---|---|
| NSE | yes | yes | yes | yes | **YES** (subject to R-09 interpretation) |
| BSE | yes | yes | yes | yes | **YES** — forecast leg verified and the production strategy now evaluates BSE data (measured HOLD on 200 candles) |

Stage C is **not** closed by this readiness. What is ready is the NSE forecast
plumbing plus one genuine stored forecast; no forecast outcome quality, no BSE
forecast and no live-session behaviour is claimed.

## 7. What remains for BSE

1. ~~An authorized decision run~~ — **done 2026-11-28**: the production strategy
   evaluated the 200 candles and produced a measured HOLD
   (`sig_cfa30a7fc98cfad0`, fast 1374.0000 > slow 1364.4056, no fresh cross),
   superseding the 27 November `insufficient_history` result.
2. Eight older-format sessions (`TRADDT`/`TCKRSYMB`/`OPRNPRIC` column set) are
   not imported. They are not needed for the requirement (200 ≥ 180) and were
   not guessed; supporting that schema would be a separate, tested change.
3. Any calibration/promotion of the selected `ewma` model remains an operator
   decision; nothing was promoted automatically and `validity` is null.

The remaining Stage C work is C7's natural lifecycle, not forecast readiness.

## Reliability audit note (2026-11-28)

The BSE advisory forecast path is unchanged and still verified: `ewma` active,
6 `one_week` models, `models("5d")` = 6, bridge `["one_week"]`, forecast
`fc_33a91daf96df1338b64f`, `forecast_authorizes_action=false`.

The forecast was trained through 2026-11-26. The 27 November session is missing
from the store (see the reliability audit). A retrain is **not required** for the
3/9 SMA decision path, which uses daily closes; after the official 27 November
import, a refreshed forecast is optional and remains advisory. No forecast may
authorize a BUY/SELL or paper order.
