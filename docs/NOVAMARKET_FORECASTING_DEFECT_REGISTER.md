# NovaMarket Forecasting Defect Register

**Created:** 2026-12-15 (Phase 7)  
**Scope:** historical forecasting data foundation and evaluation integrity.  
**Status legend:** OPEN, PARTIAL, BLOCKED, RESOLVED, MONITORING, FAIL.

| ID | Issue | Severity | Evidence | Remediation | Acceptance criteria | Verdict |
|---|---|---|---|---|---|---|
| NM-FD-01 | No evaluable untouched holdout | High | `holdout_manifest_v7.json`: reserved 2026-12-10, status `NOT_YET_EVALUABLE`, 0 verified panel sessions; Phase 6 holdout reused and not evaluated | Keep the frozen panel; ingest later verified sessions only for a future untouched evaluation; never use the holdout for selection | At least 6 verified sessions after 2026-12-09 for the 5-session horizon; holdout scored once after model freeze; contamination guard passes | **BLOCKED** |
| NM-FD-02 | Point-in-time universe incomplete | High | `universe_history_v7.json`: 150 modeled current listings; 416 official delisted metadata records with no price history; 0 delisted in window; BSE delisted/suspended API HTTP 403; no structured suspension records; `is_point_in_time_complete=false` | Add official delisted/suspended/resumed records and price history where available; keep metadata-only records separate from modeled bars | Complete official delisted/suspended/symbol history with price coverage for the evaluation window; no survivorship bias | **PARTIAL** |
| NM-FD-03 | BSE listing dates unknown in bulk | Medium | 49 modeled BSE records have `listing_date_status=unknown`; eligibility bounded by first observed official session; BSE scrip master does not provide reliable original listing dates | Obtain official BSE listing dates per scrip or a verified bulk master | Official listing date for every modeled BSE listing | **PARTIAL** |
| NM-FD-04 | Dividend revision/cancellation chain unavailable | Medium | NSE corporate-action table has no clean revision/cancellation chain; BSE corporate-action API HTTP 403; conflict/duplicate handling implemented and tested | Add an official revision/cancellation register and reconcile successive filings | Every applied dividend has verified ex-date, amount and revision status | **PARTIAL** |
| NM-FD-05 | Nine modeled instruments have no dividend row | Low | 141/150 instruments have verified dividend actions; 9 have no official NSE dividend row in the window | Confirm no omitted dividend from official filings; do not fabricate a row | All 150 instruments reconciled against official dividend records | **BOUNDED** |
| NM-FD-06 | Fundamentals and point-in-time news unavailable | Medium | `fundamentals_news_feasibility_v7.json`: integration disabled; no free bulk point-in-time fundamentals/news archive with original and update timestamps; paid products excluded | Use a licensed or official archive with original/restatement/update timestamps and an as-of read | Point-in-time fundamentals/news panel with leakage audit and provenance | **DISABLED** |
| NM-FD-07 | `atr14_pct` and `ret60` drift flags | Medium | `feature_quality_report_v7.json`: Phase 5 flags were caused by unadjusted action jumps; raw differences all explained by verified actions; recomputation and prefix invariance pass; residual drift genuine | Keep adjusted official series; retain features; monitor drift | Independent recomputation, raw-versus-adjusted explanation, prefix invariance and regression tests pass | **RESOLVED / MONITORING** |
| NM-FD-08 | Forecasting performance targets unmet | High | `baseline_results_v7.json`: validation best accuracy 0.4290 (1), 0.4745 (3), 0.5392 (5); no model meets 70% accuracy or strict 90/90; selected 5-session SIDEWAYS precision/recall 0.0 | Do not tune on holdout; improve features/models only after a valid untouched holdout exists | Untouched holdout meets 70% accuracy and strict 90/90 at full coverage | **FAIL** |
| NM-FD-09 | No dedicated forecasting defect register existed | Low | Phase 6 report noted the absence; this register created in Phase 7 | Maintain this register for future forecasting phases | Register updated with each phase | **RESOLVED** |

## Notes

- Phase 6 evidence remains preserved; Phase 7 does not overwrite it.
- No production forecasting, trading, portfolio, wallet, ledger or authorization changes were made.
- The register is a research artifact and is uncommitted.
