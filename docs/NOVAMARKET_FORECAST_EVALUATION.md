# Persisted five-day forecast evaluation

Generated: **2026-12-05T12:20:46.192825+00:00**  
Store (read-only): `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl\novamarket\.runtime\nvm-final\data\novamarket.sqlite3`  
Method: completed daily bar whose session date in the instrument timezone equals the persisted target date; no later bar is substituted.

| Forecast | Instrument | Model | Target | Status | Realized | Abs error | Direction |
|---|---|---|---|---|---:|---:|---|
| `gbf_46fd7a5022c1c8ed55f6` | `XNSE:AARTIIND` | lightgbm | 2026-12-11T10:00:00+00:00 | **PENDING_TARGET_NOT_REACHED** | — | — | — |
| `gbf_837dfd53ccbba85cbb05` | `XNSE:AARTIIND` | lightgbm | 2026-12-11T10:00:00+00:00 | **PENDING_TARGET_NOT_REACHED** | — | — | — |
| `gbf_c741c58f7860dc591a12` | `XNSE:RELIANCE` | xgboost | 2026-12-11T10:00:00+00:00 | **PENDING_TARGET_NOT_REACHED** | — | — | — |

## Status and promotion

- PENDING: 3
- MISSING_OBSERVATION: 0
- EVALUATED: 0
- INVALID/STALE: 0

No model is promoted by this report. The RELIANCE XGBoost and AARTIIND LightGBM models remain **research-only**: their test interval coverage, directional accuracy and MAE did not pass the promotion gate. A single live outcome cannot change that.

## Forecast detail

### `gbf_46fd7a5022c1c8ed55f6` — PENDING_TARGET_NOT_REACHED

- Instrument: `XNSE:AARTIIND`
- Model: `lightgbm` / `pi06-gb-1.0-lightgbm-d058503d43db3990`
- Generated: 2026-12-05T10:59:29.755288+00:00
- Target: 2026-12-11T10:00:00+00:00
- Status reason: now 2026-12-05T12:20:46.192825+00:00 is before target 2026-12-11T10:00:00+00:00
- Production ready: False
- Promotion: not_promoted

### `gbf_837dfd53ccbba85cbb05` — PENDING_TARGET_NOT_REACHED

- Instrument: `XNSE:AARTIIND`
- Model: `lightgbm` / `pi06-gb-1.0-lightgbm-d058503d43db3990`
- Generated: 2026-12-05T11:29:15.297487+00:00
- Target: 2026-12-11T10:00:00+00:00
- Status reason: now 2026-12-05T12:20:46.192825+00:00 is before target 2026-12-11T10:00:00+00:00
- Production ready: False
- Promotion: not_promoted

### `gbf_c741c58f7860dc591a12` — PENDING_TARGET_NOT_REACHED

- Instrument: `XNSE:RELIANCE`
- Model: `xgboost` / `pi06-gb-1.0-xgboost-dbdf6d1a7c158298`
- Generated: 2026-12-05T10:51:52.199609+00:00
- Target: 2026-12-11T10:00:00+00:00
- Status reason: now 2026-12-05T12:20:46.192825+00:00 is before target 2026-12-11T10:00:00+00:00
- Production ready: False
- Promotion: not_promoted
