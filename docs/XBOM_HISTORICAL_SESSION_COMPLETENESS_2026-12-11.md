# XBOM Historical Session Completeness — 2026-12-11

## Verdict

**The newest-bar-only defect is fixed in source. The 2026-12-10 XBOM data gap
remains and was not repaired.**

> **Update 2026-12-14:** The isolated copy has the official 2026-12-08 and
> 2026-12-10 BSE bars; the 7–11 December window is complete there. The source
> XBOM store is unchanged. Full history still fails on missing 2026-07-08 and
> OHLC conflicts on 2026-11-13/23. See
> `docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md` and the separate
> defect register.

The old check compared only the newest stored session with the exchange's last
completed session. A newer import could therefore hide an older hole. The new
check walks every expected trading session in the stored window using the
official exchange calendar.

A deterministic fixture with XBOM data for 2026-12-09 and 2026-12-11 now reports
**2026-12-10 missing**, even though the newest bar is the last completed session.

No official file was imported, no schedule was replayed and no bar was repaired
or synthesised.

## 1. Defect

Previous behaviour:

```text
if newest_stored_session == last_completed_session: complete
else: missing_session
```

Consequence on XBOM:

| Session | Stored rows before remediation |
| --- | ---: |
| 2026-12-08 | 1 |
| 2026-12-09 | 2 (Yahoo and BSE observations) |
| 2026-12-10 | **0** |
| 2026-12-11 | 1 (BSE bhavcopy) |

With the 2026-12-11 bar present, the newest-session comparison could pass while
2026-12-10 was absent. The premarket retry on 2026-12-11 had earlier failed with
"the newest stored daily bar is not the exchange's last completed session"; after
the newer import that message would no longer expose the older hole.

## 2. Implementation

### 2.1 Typed sequence result

Implementation: `src/novacontrol/novamarket/marketdata/completeness.py`.

`DailyBarCompleteness` now carries:

- `missing_sessions`: every expected exchange session with no stored bar.
- `holiday_sessions`: weekday exchange holidays skipped in the window.
- `duplicate_sessions`: local sessions with more than one bar timestamp.
- `session_sequence_checked`: true when the calendar walk ran.
- Existing `expected_session`, `newest_bar_session`, `bar_count`, `status`,
  `calendar_verified` and `reasons`.

`to_dict()` exposes the lists and the checked flag, so decision evaluations and
readiness evidence retain the detail.

### 2.2 Algorithm

`assess_daily_bar_completeness(instrument, bar_sessions, now, calendar)`:

1. Resolve the official `ExchangeCalendar` for the instrument.
2. Fail closed if the calendar is unavailable or holiday coverage is unverified.
3. Resolve the last completed session with `last_completed_session(now)`.
4. Reject invalid timestamps before any sequence comparison.
5. Detect duplicate local sessions and return `DUPLICATE_SESSION`.
6. Reject a bar later than the last completed session, including an incomplete
   current candle while the market is open.
7. Walk from the oldest stored session (bounded to 366 days) to the last
   completed session:
   - `calendar.is_trading_day(day)` and day absent → add to `missing_sessions`;
   - non-trading day with `calendar.holiday_name(day)` → add to
     `holiday_sessions`;
   - weekends are skipped and are not missing data.
8. If any expected session is missing, return `MISSING_SESSION` even when the
   newest stored bar equals the last completed session.
9. Only after the sequence has no holes return `COMPLETE`.

The window starts at the oldest stored bar, not at a fixed date. A series that
has always been shorter is not accused of missing years of history. A series
with 367+ days is bounded to the most recent 366 days to keep the calendar walk
deterministic; the result still states that the sequence check ran.

### 2.3 Preflight evidence and provider conflicts

Implementation: `src/novacontrol/novamarket/preflight.py`.

The C7 daily-bar requirement now adds:

- `missing_sessions` and `missing_session_count`;
- `holiday_sessions_skipped`;
- `provider_conflicts`;
- `same_provider_duplicates`;
- `session_sequence_checked`.

The mandatory `daily_bar_completeness.<MIC>` check fails when:

- an expected session is missing, even if the newest bar is current; or
- two records for one session disagree:
  - one provider has two different closes for the session; or
  - two providers record different closes for the session.

Two providers that agree are retained as a provenance warning, not a false
conflict. The existing duplicate-session provenance warning remains.

No repair path exists in this module. It reads the store and reports facts.

## 3. Test evidence

Implementation test file:
`tests/test_novamarket_daily_bar_completeness.py`.

New deterministic tests:

- `test_an_older_hole_is_not_hidden_by_the_newest_bar`
  - bars 2026-11-25 and 2026-11-27, no 2026-11-26;
  - newest equals expected 2026-11-27;
  - result: `MISSING_SESSION`, `missing_sessions=["2026-11-26"]`.
- `test_xbom_missing_2026_12_10_is_detected`
  - BSE/XBOM instrument;
  - bars 2026-12-09 and 2026-12-11;
  - as of 2026-12-11 18:00 IST;
  - result: `MISSING_SESSION`, expected 2026-12-11,
    `missing_sessions=["2026-12-10"]`.
- `test_holiday_in_the_window_is_not_called_missing`
  - 2026-11-24 is the published Gurpurb holiday;
  - 2026-11-25, 26 and 27 are present;
  - result: `COMPLETE`, holiday 2026-11-24 recorded, not missing.

Readiness tests in `tests/test_c7_readiness.py`:

- an older missing session blocks the mandatory bar check while the newest bar
  exists;
- disagreeing provider closes for one session block the bar check and appear in
  `provider_conflicts`.

Existing tests retained:

- latest completed session present → `COMPLETE`;
- latest completed session absent → `MISSING_SESSION`;
- weekend and exchange holiday are not missing data;
- current-session partial candle refused;
- duplicate session refused;
- unknown exchange and unverified calendar fail closed;
- invalid timestamp fails closed;
- no bars fails closed;
- timezone boundary uses the exchange-local date;
- a second provider for one session is not silently treated as a duplicate
  decision input by the decision pipeline.

Focused test result:

- `tests/test_novamarket_daily_bar_completeness.py`: **24 passed**.
- `tests/test_c7_readiness.py`: **36 passed**.
- Combined: **60 passed in 5.62 s**.

No live XBOM read was run after this change.

## 4. Current XBOM data state

Read-only audit facts from 2026-12-11:

- 2026-12-08: one daily bar.
- 2026-12-09: two observations (Yahoo and BSE).
- 2026-12-10: **no daily bar**.
- 2026-12-11: one BSE bhavcopy daily bar.
- `premarket_ready=0` for 2026-12-11 because no premarket check ran after the
  latest import.

The source change can now expose both the missing 2026-12-10 session and a
2026-12-09 provider disagreement if the two closes differ. It does not decide
which provider is correct.

Required operator action for a future XBOM acceptance:

1. Obtain the official BSE bhavcopy for 2026-12-10.
2. Import it through the approved official ingestion path in an approved
   window, or explicitly accept XNSE-only acceptance.
3. Re-run the readiness check and verify the sequence has no missing session
   and no unresolved provider conflict.
4. Do not delete the Yahoo row merely to silence the duplicate warning.

No import was performed in this task.

## 5. Limitations

- Calendar coverage is explicit per year. The 2026 NSE/BSE list is verified;
  outside 2026 the check fails closed rather than extrapolating holidays.
- The sequence window is the stored history, bounded to 366 days. It does not
  claim completeness before the first stored bar.
- `DUPLICATE_SESSION` remains a hard refusal when the same session maps to
  multiple timestamps in the decision input. The decision pipeline deduplicates
  by local session before the guard; the preflight audits duplicates separately.
- Provider conflict detection compares stored close strings. It does not fetch
  a third source or repair a disputed row.
- No automatic backfill, replay or synthetic bar was added.
- The live XBOM store was not modified, so the 2026-12-10 gap remains.

## 6. Exact acceptance criteria

1. A series whose newest bar is the last completed session but which lacks an
   earlier expected trading session returns `MISSING_SESSION`.
2. A series with every expected session between its oldest bar and the last
   completed session returns `COMPLETE`.
3. A published weekday holiday in that window appears in
   `holiday_sessions` and not in `missing_sessions`.
4. Weekends never appear as missing.
5. Duplicate same-provider rows are detected.
6. Two providers with different closes are reported as a provider conflict.
7. XBOM fixtures for 2026-12-09 and 2026-12-11 report 2026-12-10 missing.
8. No import or repair is triggered by a completeness evaluation.
9. XBOM is not called complete until the 2026-12-10 official bar is imported
   through an approved path and the readiness check passes.
