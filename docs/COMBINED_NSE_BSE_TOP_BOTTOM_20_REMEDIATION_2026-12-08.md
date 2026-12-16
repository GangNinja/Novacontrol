# Combined NSE + BSE Top 20 / Bottom 20 Remediation

**Date:** 8 December 2026 (work performed 7–8 December 2026)
**Scope:** NovaMarket ranked universe only
**Branch / HEAD:** `feature/novamarket` / `f742379`
**Verdict:** PASS for the ranking defect; runtime coverage is PARTIAL because only three companies had a bar inside the five-day freshness gate at verification time. No rows were padded or fabricated.

## 1. Original defect and root cause

The reported symptom was "Top 20 from NSE, Bottom 20 from BSE". The frontend did not
mix exchanges: it selected one exchange tab at a time and rendered that exchange's
Top and Bottom lists. The backend had no combined path at all:

- `rank_exchange(rows, exchange=...)` filtered every row to a single MIC before
  scoring.
- `rank_all()` returned two independent `RankingResult` objects.
- `UniverseService` persisted separate `NSE` and `BSE` ranking runs and universe
  snapshots.
- `/market/universe/rankings` returned only `rankings.NSE` and `rankings.BSE`.
- `Rankings.tsx` defaulted to `NSE` and labelled the cards `${exchange} Top 20`
  and `${exchange} Bottom 20`.

There was no shared company universe, no cross-exchange deduplication, no shared
snapshot identifier and no combined response contract. The defect was therefore
architectural, not a UI toggle. Adding a tab that mixed two independently generated
lists would still have compared different universes and different snapshots.

## 2. Previous exchange-specific behaviour (preserved)

The existing endpoints and lists remain available for compatibility:

- `GET /market/universe/rankings` still returns `rankings.NSE` and `rankings.BSE`
  with their original `top`, `bottom`, `excluded`, `methodology`, `slot_report`
  and `run_id` fields.
- `POST /market/universe/refresh` still recalculates both exchange-specific
  rankings and persists their runs.
- The per-exchange threshold (±20 by default) and slot shortfall reporting are
  unchanged.
- `GET /market/universe` still returns `exchanges` with NSE and BSE members.

The new combined result is additive (`combined`), so existing consumers do not
have to change.

## 3. Combined universe implementation

`rank_combined()` in `novamarket/universe/ranking.py` consumes the **same rows**,
the **same scoring clock**, the **same `score_row()` function**, the same bar-age
gate and the same exclusions as `rank_exchange()`. It does not create a second
scoring engine or a second market-data source.

`UniverseService.refresh()` now:

1. takes one workbench snapshot of stored daily bars;
2. calls `rank_all()` for the legacy exchange lists;
3. calls `rank_combined()` on the same rows and clock;
4. persists the combined ranking under exchange `COMBINED`;
5. persists one combined company-universe snapshot under `COMBINED`.

`GET /market/universe/rankings` now adds:

```
combined: {
  exchange: "COMBINED",
  generated_at, market_data_at,
  methodology, ranking_metric, ranking_period, snapshot_policy,
  considered, eligible,
  coverage: {...},
  top: [...], bottom: [...], excluded: [...],
  slot_report: {...}
}
```

Each combined entry carries the selected listing plus both listing records:

```
company_key, company_name, symbol, exchange/selected_exchange,
instrument_id, score, price, change_pct, market_data_at,
nse: {instrument_id, exchange, symbol, name, price, as_of, eligible, selected},
bse: {instrument_id, exchange, symbol, name, price, as_of, eligible, selected},
listings: [...],
identity_source, source_selection
```

`GET /market/universe/status` adds `combined` counts, and
`GET /market/universe` adds a `combined` universe block with every deduplicated
company and its NSE/BSE listings. Each member carries `eligible` and
`eligibility`; `company_count` is the full universe (101 live) and
`eligible_company_count` is the ranked subset (3 live).

## 4. Deduplication methodology

Identity is conservative and deterministic:

1. **Explicit identity first:** `isin`, `company_id`, `issuer_id` or a declared
   `company_key` in the instrument row or its metadata. Two different symbols
   merge only through one of these authoritative ids.
2. **Symbol + normalised legal name:** the same exchange symbol and the same
   normalised company name. Normalisation lower-cases, strips punctuation and
   trailing legal suffixes (`Limited`, `Ltd`, `PLC`, `Inc`, `Corp`, `Company`,
   `LLP`, `Private`, `Pvt`). It does **not** strip DVR/preference/renewal markers.
3. **No identity evidence:** the instrument id alone. Such rows are never merged
   across exchanges.

Different symbols with only a similar name are not merged. Different share
classes with the same company name but different symbols remain separate. Current
instrument metadata has no ISIN/company id, so live dual-listed companies are
matched by exact symbol + normalised name; the explicit-id path is exercised by
regression tests.

The selected listing is chosen **before scoring** by data quality, never by score:

1. newest eligible bar;
2. deeper closed-bar history;
3. better freshness label;
4. NSE as the primary listing when quality is equal;
5. instrument id as the final deterministic tie-break.

Only the selected listing's price, volume and analytics are scored. NSE and BSE
prices/volumes are never blended, averaged or summed.

## 5. Ranking metric and period

- **Metric:** the existing `uni-1` composite score (100-point weighted sum of
  directional 25, momentum 20, trend 10, volume 10, RSI 10, order block 10,
  VWAP 5, risk/reward 5, change 5).
- **Period:** the latest stored closed daily bar (1d), with 20-bar VWAP/volume/RSI
  context.
- **Ordering:** Top descending by score, Bottom ascending by score.
- **Tie-break:** `company_key` ascending, so repeated requests against the same
  snapshot return the same order.
- **Threshold:** the combined lists intentionally do not apply the per-exchange
  ±20 directional threshold. They return up to 20 by relative order, then report
  any shortfall. With fewer than 40 eligible companies, Top and Bottom may contain
  the same company; this is disclosed by `coverage.top_bottom_overlap` and a UI
  banner. The per-exchange legacy lists still apply their threshold.

## 6. Data freshness and snapshot policy

Both lists are built from one `CombinedRankingResult`:

- `market_data_at` is the newest selected bar in the snapshot.
- `coverage.snapshot_mixed` is true when selected companies do not share one bar
  timestamp; `oldest_selected_bar`, `newest_selected_bar` and
  `max_snapshot_lag_seconds` expose the lag.
- A bar older than five calendar days is excluded (`STALE_DATA`).
- A future bar beyond five minutes is excluded (`FUTURE_DATA_TIMESTAMP`).
- Missing/non-positive price, incomplete identity, unsupported exchange,
  insufficient history, unavailable data and missing analytics are excluded with
  their explicit code.
- Missing or stale data is never scored as zero.
- Both lists use the same eligible set, the same snapshot and the same exclusions.

## 7. API and UI changes

### API

- `GET /market/universe/rankings`: additive `combined` object; legacy `rankings`
  keys unchanged.
- `GET /market/universe/status`: additive `combined` summary.
- `GET /market/universe`: additive `combined` company universe.
- `POST /market/universe/refresh`: persists one combined ranking and universe from
  the same snapshot; returns `combined` and `combined_universe`.
- No new route was added. `docs/API.md` was regenerated and is in sync at 956
  routes; regeneration also documented previously served-but-missing local
  session, service, manual and valuation rows. Those rows are unrelated to the
  ranking change.

### UI

`Rankings.tsx` no longer has exchange tabs for the ranked lists. It renders:

- one `Combined Top 20` and one `Combined Bottom 20` card;
- company name, display symbol and both NSE/BSE listing badges;
- the selected scoring source;
- price, change, bar timestamp, sector and score explanation;
- methodology `uni-1-combined`, ranking metric, period and snapshot;
- combined-eligible, dual-listed, selected-source, snapshot and overlap metrics;
- explicit loading, empty, not-generated, partial-coverage, mixed-snapshot,
  overlap, short-list and error states;
- an exchange-coverage table and the combined exclusion list.

The "Additional monitored universe" search now searches both NSE and BSE. The
existing design system and responsive card/grid classes are preserved; no other
NovaMarket screen was redesigned.

## 8. Tests executed and actual results

| Check | Result |
| --- | --- |
| `pytest tests/test_novamarket_universe.py -q` | **55 passed** |
| `pytest tests/test_api_reference_sync.py -q` | **9 passed, 1,912 subtests passed** |
| `pytest tests/test_novamarket_workbench_ui.py -q` | **23 passed** |
| `pytest tests/test_novamarket_api.py -q -k "universe or market_route or route"` | **4 passed, 342 subtests passed** |
| Full `tests/test_novamarket_api.py -q` | **66 passed, 352 subtests passed** (257 s) |
| `python -m mypy src/novacontrol/novamarket/universe src/novacontrol/api/app.py` | **no issues found in 5 source files** |
| `npm run build` (`tsc -b && vite build`) | **passed** |
| `python scripts/generate_api_reference.py --check` | **in sync, 956 routes** |

New regression coverage in `tests/test_novamarket_universe.py` (17 requested cases
plus the explicit-id, issuer-id/share-class, same-symbol/different-name and
fully-stale variants):

1. Top includes eligible NSE and BSE instruments.
2. Bottom includes eligible NSE and BSE instruments.
3. Both lists share one universe, metric, period and snapshot policy.
4. A dual-listed company appears once and keeps both identifiers.
5. Different symbols deduplicate through an explicit company id.
6. Same-name DVR/share classes are not merged.
7. Missing identity is not guessed.
8. Stale listing excluded while a fresh listing keeps the company.
9. Missing and invalid prices are excluded.
10. Descending Top / ascending Bottom.
11. Ties are deterministic across repeated runs.
12. Metric/period fields are identical for both lists.
13. Snapshot timestamps are consistent.
14. Fewer than 20 is reported honestly with slot reasons.
15. Legacy NSE/BSE response keys remain present.
16. UI contract tests pin the combined payload, no exchange tabs/titles, both
    NSE/BSE badges, selected source, visible metric/period/snapshot disclosure,
    and partial/mixed/overlap states.
17. The original "NSE-only Top / BSE-only Bottom" case is explicitly rejected.

The complete API file also passed in a background run; its log and exit code are
recorded in `.runtime/api-tests.log` and `.runtime/api-tests.exit` (`0`). That
full run predates the final read-path, identity-class and UI-disclosure edits;
after them the 55 universe tests, 23 UI contract tests, 4 focused API route
tests and mypy were re-run and passed. The frontend build was also re-run and
passed. A later full API rerun against the final tree completed 50 tests with no
failure shown but exceeded the five-minute verification window and was stopped;
the complete earlier run and the final focused route run are the full-suite
evidence, not an unobserved pass.

## 9. Runtime verification and snapshot timestamp

Running instance: API `http://127.0.0.1:8035`, UI `http://127.0.0.1:5175`.

`POST /market/universe/refresh` returned HTTP 200 with:

- combined exchange `COMBINED`;
- generated at `2026-12-08T08:40:29.249731+00:00`;
- snapshot `market_data_at = 2026-12-04T03:45:00+00:00`;
- 101 deduplicated companies: 101 NSE listings + 26 BSE listings;
- 26 dual-listed companies, 0 BSE-only, 75 NSE-only;
- the combined universe block contains all 101 companies (3 eligible, 98 marked
  excluded with their reason), not only the ranked 3;
- 3 eligible companies; 98 companies excluded, all `STALE_DATA`;
- Top 3 / Bottom 3, 17 unavailable slots per list, both lists from the same
  combined result; `coverage.top_bottom_overlap = 3` because fewer than 40
  companies were eligible;
- selected source `{"NSE": 3}`; ADANIENT carries both NSE and BSE listing records.

`GET /market/universe` reads the persisted combined universe back from storage
(0.26 s in the live check) instead of re-analysing every stored bar on a page
load; the ranking response and this universe block therefore describe the same
snapshot.

The browser showed both combined rails, the visible metric/period/snapshot
block, company names, display symbols, NSE/BSE badges, selected source and the
overlap banner. A deliberately failed `Recalculate` request (fetch forced to
reject, then restored) produced the visible error toast "Cannot reach the
NovaMarket backend. Check the API origin and that the service is running." The
page was reloaded successfully afterwards. The initial loading skeleton was not
captured because the stored response returned before a stable observation; the
loading and empty branches are implemented but were not visually exercised.

Why only three: at 8 December 2026, 122 of the 127 analysed instruments have a
2 December bar, which is older than the established five-day freshness gate. Only
four instruments have a 4 December bar and three of those pass every eligibility
check. The old exchange rankings are short for the same reason (NSE top 0 / bottom
2; BSE top 0 / bottom 0). No stale bar was re-labelled as fresh, no price was
fabricated and the market was not forced open.

The UI was loaded at `#/rankings` and inspected in the Local browser. It showed
the combined heading, `uni-1-combined`, 3 eligible companies, 101 considered,
98 excluded, 26 dual-listed, both NSE/BSE badges on ADANIENT, combined Top 3 and
Bottom 3 cards, the identical shortfall reason on both, and the stale-data
exclusion table. It did **not** show exchange-specific list titles.

An offline replay of the previously captured 2 December stored snapshot at that
snapshot's own clock produced 101 considered companies, 97 eligible, 20/20
combined lists, zero Top/Bottom overlap, five dual-listed companies in Top and
six in Bottom. It confirms the selection logic when enough fresh rows exist. That
replay uses stored records, not synthetic quotes; the live instance correctly
refuses to use them now because they are outside the freshness gate. All selected
sources in that replay were NSE because every BSE row had equal freshness/quality
and no BSE-only company was present; the BSE listing records are still attached
to the dual-listed entries.

## 10. Known limitations

- The live instrument master has no ISIN/company id. Current dual-listed matching
  is exact symbol + normalised legal name. Different-symbol same-company matching
  is supported only when explicit identity metadata is present.
- BSE has no unique eligible company in the current snapshot; every eligible BSE
  symbol is also an NSE listing. The combined universe therefore selects NSE as
  the source when quality is equal. This is disclosed in `selected_sources` and
  is not forced or hidden.
- Only three companies pass the five-day gate in the latest stored snapshot. The
  combined lists are 3/3 and overlap; both facts are disclosed. A ranking refresh
  does not ingest new market data.
- The combined lists intentionally omit the ±20 threshold. This makes them a
  relative Top/Bottom of the eligible universe, not an absolute strength filter.
- The full `test_novamarket_api.py` suite completed after the first draft and
  passed: 66 tests, 352 subtests, exit 0.

## 11. Financial safety

This change only ranks and displays stored market data. It did not:

- submit, modify, cancel or fill an order;
- create a trade approval or grant trading authorization;
- change a wallet, capital balance, position, portfolio or ledger entry;
- trigger broker execution;
- modify any unrelated financial record.

The existing paper-trading and authorization boundaries are unchanged.
