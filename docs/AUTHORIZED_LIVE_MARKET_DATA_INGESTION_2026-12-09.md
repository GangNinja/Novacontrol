# NovaMarket — Authorized One-Time Live Market-Data Ingestion

**Date:** 2026-12-09
**Scope:** One bounded, data-only Yahoo ingestion cycle over the configured NSE/BSE daily-bar universe in `.runtime/nvm-final`.
**Branch / HEAD:** `feature/novamarket` / `f742379` (worktree only; no commit, push or deploy)
**API:** `127.0.0.1:8035`, PID 29648, `.runtime/nvm-final/launcher.py`
**UI:** `127.0.0.1:5175`, PID 32188
**Database:** `.runtime/nvm-final/data/novamarket.sqlite3`
**Final verdict:** **PARTIAL — data and ranking acceptance PASS at 20/20; process compliance is PARTIAL because two non-collection events advanced the cycle counter and an existing portfolio-management scheduler wrote advisory records. No financial balance, holding, order, fill, ledger or capital value changed.**

## 1. Result summary

| Item | Result |
|---|---|
| Full-universe cycles executed | **1** (trigger `authorized-live-ingestion-2026-12-09`) |
| Instruments requested | **151** |
| Instruments succeeded / skipped / unavailable / failed | **149 / 2 / 0 / 0** |
| Provider attempts / failures | **282 / 0** |
| Bars inserted / duplicates / rejected | **719 / 30,808 / 0** |
| Quotes inserted / duplicates / rejected | **131 / 2 / 0** |
| Instruments | **4,949** before and after |
| Bars | **40,178 → 40,897** |
| Observations | **4,267 → 4,398** |
| Fresh ranking-eligible companies | **101** |
| Fresh ranking-eligible listings | **127** |
| Combined Top 20 / Bottom 20 | **20 / 20** |
| Top/Bottom overlap | **0** |
| Excluded companies / listings | **1 / 1** (`XNSE:ACCEPT`, synthetic fixture) |
| Financial balances and holdings | **unchanged** |
| Ingestion enabled / running after the run | **false / false** |

The two skipped instruments were:

- `XNSE:ABB` — no quote or bar was needed; its latest daily bar was already stored.
- `XNSE:ACCEPT` — synthetic fixture; skipped before provider routing. It was not mapped to Yahoo and was not promoted.

## 2. Preflight

| Check | Observed |
|---|---|
| Branch / HEAD | `feature/novamarket` / `f742379` |
| Worktree entries | 168; 76 modified, 92 untracked, 0 deleted |
| API identity | PID 29648, `python.exe .runtime/nvm-final/launcher.py` |
| UI identity | PID 32188, Vite on `127.0.0.1:5175` |
| Active store | `.runtime/nvm-final/data/novamarket.sqlite3` |
| Provider | Yahoo only |
| Ingestion config | `enabled=false`, `running=false`, `poll_seconds=3600`, `intervals=["1d"]`, `include_bars=true`, `include_quotes=true`, `run_when_closed=true`, `allow_partial_bars=false`, `max_concurrency=2` |
| Configured universe | `[]` |
| Effective tracked universe | **151** daily-bar series (`universe_source="tracked_daily_bars"`) |
| Freshness gate | `daily_stale_sessions=5`; unchanged |
| Market state | NSE/BSE closed; current time 20:24 IST, after the 15:30 IST close |
| Baseline cycle counter | **15** |
| Baseline bars / observations / instruments | **40,178 / 4,267 / 4,949** |
| Baseline ranking | **3 Top / 3 Bottom**, 101 considered, 98 excluded, 127 listings, 4 eligible listings, snapshot `2026-12-04T03:45:00+00:00`, overlap 3 |

The API status reported the active store path above. The launcher constructs the app with `data_dir=.runtime/nvm-final/data`, so the target was the intended live database, not a fixture or development copy.

### Preflight cycle already present

At `2026-12-09T14:45:31Z`, before the baseline snapshot, opening the Market page triggered a one-instrument `session-ui` refresh for `XNSE:ABB`. It made **1 provider attempt**, inserted **0 bars**, and returned **250 duplicate bars**. It did not change the ranking or financial state. It is recorded because it advanced the cycle counter from 14 to 15. No second full-universe request was sent.

## 3. Exact ingestion command

```text
POST http://127.0.0.1:8035/market/data/ingest
Content-Type: application/json
Authorization: Bearer <redacted>

{"trigger":"authorized-live-ingestion-2026-12-09"}
```

No `instrument_ids` were supplied, so the service used the effective 151-series tracked universe. No `intervals` were supplied, so the configured `["1d"]` interval was used. No retry was made. The request returned HTTP **200**.

The cycle ran from `2026-12-09T14:55:37.922104+00:00` to `2026-12-09T15:01:32.790457+00:00` (354.9 seconds).

## 4. Provider and validation result

| Measure | Value |
|---|---:|
| Instruments requested | 151 |
| Succeeded | 149 |
| Skipped | 2 |
| Unavailable | 0 |
| Failed | 0 |
| Provider attempts | 282 |
| Provider failures | 0 |
| Bars inserted | 719 |
| Bars duplicate | 30,808 |
| Bars rejected | 0 |
| Quotes inserted | 131 |
| Quotes duplicate | 2 |
| Quotes rejected | 0 |
| Conflicts | 0 |
| Errors | 0 |

New bar quality labels were **288 valid**, **426 stale** and **5 warning**. “Stale” here is the per-bar age label for historical sessions in the 250-bar window; it is not an invalid record. The selected ranking snapshot uses the newest closed bar, `2026-12-09T03:45:00+00:00`.

Independent database checks on the 719 new rows:

| Check | Result |
|---|---:|
| New rows with `created_at` inside the cycle window | **719** |
| New daily rows / distinct instruments | **719 / 149** |
| New rows from Yahoo | **719** |
| New invalid or partial rows | **0** |
| New future-dated rows | **0** |
| New unmapped instruments | **0** |
| New currency mismatches | **0** |
| New timezone mismatches | **0** |
| Duplicate bar IDs in the whole store | **0** |
| Invalid OHLCV in the whole store | **0** |

The 30,808 duplicate bars were not inserted. This is the existing canonical-identity and idempotency behavior. No second cycle was run to test idempotency again.

## 5. Database after ingestion

| Table | Before | After | Delta |
|---|---:|---:|---:|
| `market_instruments` | 4,949 | 4,949 | 0 |
| `market_bars` | 40,178 | 40,897 | **+719** |
| `market_observations` | 4,267 | 4,398 | **+131** |
| Daily bars | 35,011 | 35,730 | **+719** |
| Daily-bar instruments | 151 | 151 | 0 |

The store remains append-only. No table was truncated, recreated, migrated or replaced.

## 6. Ranking reconciliation

The supported reconciliation path was used:

```text
POST /market/universe/refresh
{}
```

It returned HTTP 200. The UI `Recalculate` button was also clicked once; it calls the same endpoint and returned the toast “Combined rankings recalculated from stored closed bars.” It did not call `/market/data/ingest`.

| Measure | Before | After |
|---|---:|---:|
| Combined companies considered | 101 | **102** |
| Fresh ranking-eligible companies | 3 | **101** |
| Fresh ranking-eligible listings | 4 | **127** |
| Listing observations | 127 | **128** |
| Excluded companies | 98 | **1** |
| Excluded listings | 123 | **1** |
| Top rows | 3 | **20** |
| Bottom rows | 3 | **20** |
| Snapshot | 2026-12-04 | **2026-12-09T03:45:00+00:00** |
| Snapshot mixed | false | **false** |
| Top/Bottom overlap | 3 | **0** |
| Dual-listed companies | 26 | **26** |
| Selected source | 3 NSE / 0 BSE | **101 NSE / 0 BSE** |

The one exclusion is the synthetic fixture `XNSE:ACCEPT`:

```text
STALE_DATA: newest bar 2026-11-20T09:00:00+00:00 is older than 5 days
```

It remains visible in the exclusion register. No placeholder row was inserted.

### Top 20

`HCLTECH, ETERNAL, BANKINDIA, BIOCON, TCS, BDL, HINDUNILVR, INFY, ANANDRATHI, BSE, ANGELONE, 360ONE, ACUTAAS, GLENMARK, FORTIS, JSWSTEEL, APOLLOHOSP, AFFLE, BEML, EICHERMOT`

Scores descend from `80.6897` to `61.4338`.

### Bottom 20

`CHENNPETRO, TATASTEEL, ATGL, CONCOR, ADANIENT, CESC, BHARATCOAL, ASTRAL, APLAPOLLO, BAJAJ-AUTO, AARTIIND, ULTRACEMCO, BHARTIARTL, ONGC, CGCL, BAJAJFINSV, COCHINSHIP, DABUR, BANDHANBNK, SHRIRAMFIN`

Scores ascend from `-55.4022` to `-12.9404`.

### Ranking checks

- Top and Bottom use the same 101-company eligible universe and the same `2026-12-09T03:45:00+00:00` snapshot.
- Each panel has 20 unique company keys and 20 unique instrument IDs.
- No company appears twice within a panel.
- Cross-panel overlap is **0**, and the API reports `top_bottom_overlap=0`.
- Top is sorted descending; Bottom is sorted ascending.
- Dual-listed companies count once; 26 dual-listed companies are reported separately.
- Listing coverage is reported separately: 128 observations, 127 eligible listings, 1 excluded listing.
- The five-day gate is unchanged. The fixture is excluded, not promoted.
- `partial_coverage=true` is truthful because one fixture is excluded.

The per-exchange panels are not both 20/20: NSE has Top 20 / Bottom 17 and BSE has Top 15 / Bottom 4 because of the existing 20-point magnitude threshold. The combined NSE+BSE panels are **20/20**, which is the acceptance target.

## 7. API and UI verification

| Check | Result |
|---|---|
| `GET /health` | **200** |
| `GET /market/data/status` | **200** |
| `GET /market/universe/rankings` | **200** |
| `GET /market/universe/status` | **200** |
| `POST /market/data/ingest` | **200**, one request |
| `POST /market/universe/refresh` | **200** |
| Rankings at 1440×900 | **20 Top rows, 20 Bottom rows**, 0 horizontal overflow |
| Rankings at 390×844 | **20 Top rows, 20 Bottom rows**, 0 horizontal overflow |
| UI meta | `101 fresh ranking-eligible companies · 102 companies considered`, `Top 20/20 · Bottom 20/20` |
| UI Recalculate | Toast “Combined rankings recalculated from stored closed bars.” |
| UI last-cycle banner | **Misleading after the run** — it shows the later runtime fixture skip (`requested 1`, `inserted 0`), not the full 151-instrument cycle |

Screenshots:

- `ui-rankings-1440.png`
- `ui-rankings-390.png`
- `ui-rankings-top-1440.png`
- `ui-rankings-bottom-1440.png`
- `ui-rankings-top-390.png`

The banner issue is recorded as **MD-08** in the ingestion defect register. The data metrics and both panels are correct; the “last completed cycle” line is not the full cycle because the existing runtime loop ran a fixture-only skip at `15:06:49Z`.

## 8. Financial-state reconciliation

The main database financial tables were hashed before and after. All were **byte-identical**:

- `wallets`, `wallet_transactions`, `wallet_idempotency`, `wallet_meta`
- `ledger_entries`
- `portfolios`, `portfolio_positions`, `portfolio_position_history`, `portfolio_capital`, `portfolio_valuations`, `portfolio_decisions`, `portfolio_lifecycle`, `portfolio_meta`, `portfolio_proposals`
- `execution_orders`, `execution_order_transitions`, `execution_fills`, `execution_inflight_fills`

The separate `novamarket_portfolio_management.sqlite3` database changed:

| Table | Before | After | Meaning |
|---|---:|---:|---|
| `pm_cycles` | 44 | 45 | one scheduled advisory cycle |
| `pm_decisions` | 52 | 53 | one `retain_cash` decision |
| `pm_events` | 176 | 180 | four advisory audit events |
| `pm_snapshots` | 44 | 45 | one advisory snapshot |
| `pm_meta` | 5 | 5 | scheduler cursor/timestamp |
| `pm_positions` | 2 | 2 | unchanged |
| `pm_rebalances` | 11 | 11 | unchanged |

The new cycle is `pmc_8a003c56e9a63d12f4a7f210`, trigger `scheduled`, status `completed`, `advisory_only=true`. Its payload states:

```text
financial_mutation = false
capital.cash_mutation = false
cash.balance_modified = false
execution_outcome = "not_submitted"
order_submission = false
positions = []
rebalance.change_count = 0
```

No wallet balance, ledger entry, portfolio book, holding, order, fill, capital value or valuation changed. No rollback was attempted. The PM scheduler is an existing background service, not a process started for this ingestion.

## 9. Operational state after the run

| Item | State |
|---|---|
| Ingestion enabled | **false** |
| Ingestion worker running | **false** |
| Cycle in progress | **false** |
| Cycle counter | **17** (15 baseline + full cycle 16 + runtime fixture skip 17) |
| Last report | `runtime`, 1 instrument (`XNSE:ACCEPT`), 0 provider attempts, 0 bars |
| Provider | Yahoo only |
| Configured universe | `[]`; effective tracked universe 151 |
| Scheduled task | not activated |
| Temporary ingestion process | none; the one curl request ended |
| API | healthy, HTTP 200 |
| UI | running on 5175 |
| Commit / push / deploy / migration | none |

The full-cycle report is preserved in `ingest-response.json` and `summary.json`. The live status `last_report` was overwritten by the later runtime fixture skip; this is the MD-08 observability defect.

## 10. Deviations and limitations

1. **One full-universe cycle, but not one cycle-counter increment.** The authorized full cycle is cycle 16. The preflight Market page opened at 14:45:31Z and triggered a one-instrument `session-ui` refresh (cycle 15, 1 provider attempt, 0 inserted, 250 duplicates). The existing runtime loop then recorded a fixture-only skip at 15:06:49Z (cycle 17, 0 provider attempts, 0 bars). Neither was a second full-universe collection, but both advanced the counter. This is a process deviation.
2. **The UI last-cycle banner is misleading.** It shows the runtime fixture skip, not the full 151-instrument cycle. The ranking metrics and panels are correct. This is MD-08.
3. **The PM scheduler wrote advisory records.** No financial balance or holding changed; the payload explicitly says `financial_mutation=false`. The operation stopped after detection and did not roll back.
4. **Yahoo data is delayed/provider data, not licensed exchange real-time data.** The newest daily bar is `2026-12-09T03:45:00+00:00` (session open timestamp). It is the latest closed session available from Yahoo.
5. **Per-exchange panels are not both 20/20.** NSE Bottom has 17 and BSE Top/Bottom have 15/4 because of the 20-point magnitude threshold. The combined panels meet 20/20.
6. **One fixture remains excluded.** `XNSE:ACCEPT` has no real Yahoo mapping and was not promoted.
7. **No second ingestion cycle was run.** Idempotency is evidenced by 30,808 duplicate bars not inserted and 0 duplicate bar IDs, not by a second live cycle.

## 11. Evidence

Directory: `tmp/authorized_live_ingestion_2026-12-09/`

- `baseline_market_data_status.json`, `baseline_market_status.json`, `baseline_market_universe_rankings.json`
- `database-baseline.json`, `database-after.json`, `database-final.json`
- `ingest-response.json`, `ingest-http-code.txt`, `ingest-command.txt`
- `rankings-refresh.json`, `rankings-after.json`, `rankings-final.json`
- `status-after-ingest.json`, `status-cycle17.json`, `final_market_data_status.json`
- `financial-diff.json`, `summary.json`, `pm-latest-cycle.json`
- `ui-rankings-1440.png`, `ui-rankings-390.png`, `ui-rankings-top-1440.png`, `ui-rankings-bottom-1440.png`, `ui-rankings-top-390.png`
- `capture_state.py`, `verify-rankings-ui.mjs`, `capture-rankings-ui.mjs`

## 12. Final statement

The authorized data objective is met: **101 fresh ranking-eligible companies, 127 fresh ranking-eligible listings, 20 unique Top companies and 20 unique Bottom companies, with zero cross-panel overlap and no placeholder rows.** The five-day gate and financial balances were preserved.

The operation is **PARTIAL**, not a clean PASS, because the exact-one-cycle process condition was not met and the live last-cycle banner does not show the full cycle. No second full-universe ingestion, scheduler activation, continuous ingestion, trading, paid service, commit, push or deployment occurred.
