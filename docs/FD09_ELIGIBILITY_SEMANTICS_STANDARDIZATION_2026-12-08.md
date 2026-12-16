# FD-09 — Eligibility semantics standardization

**Date:** 8 December 2026
**Branch:** `feature/novamarket`
**Baseline HEAD:** `f742379`
**Status:** **PASS** for the tested market-data populations

## Problem

The desk used “eligible” for instruments with enough validated closed bars, while
Rankings used “eligible” for companies that pass the five-day freshness gate.
Market and mover counts added a third and fourth population: unique quoted
stocks and exchange listing observations. The numbers were correct but the shared
word made them look interchangeable.

## Standard terms

The UI now reserves **eligible** for the fresh ranking population. Other
populations carry their own qualifier.

| Term | Meaning | Canonical API population |
|---|---|---|
| **Validated historical listings** | Exchange listings with valid stored closed-bar history and at least the desk's minimum closed bars. This does **not** imply freshness. | `orderblock.coverage.eligible` / `tradingwatch.coverage.eligible`; `analysed` and `scanned` count the processed subset. `instruments_with_bars` is the larger stored-bar inventory. |
| **Fresh ranking-eligible companies** | Unique, deduplicated companies that pass the five-day freshness gate and are usable by Top/Bottom rankings. | `rankings.combined.coverage.fresh_ranking_eligible_companies`; compatibility alias `eligible_companies`; top-level `combined.eligible`. `considered_companies` / `combined.considered` is the denominator. |
| **Fresh eligible listings** | Exchange listing observations inside the ranking universe that have a fresh eligible bar. | `rankings.combined.coverage.fresh_ranking_eligible_listings`; alias `eligible_listings`. |
| **Quoted stocks** | Unique company/stock entities with a stored quote in the market snapshot. | `/market/screener` `summary.quoted_stocks`; compatibility alias `summary.quotes_available`. |
| **Quoted listings** | Exchange-specific listing observations with a stored quote. A dual-listed company can contribute two. | `summary.quoted_listings`; alias `summary.quotes_available_listings`. |
| **Gainers / losers** | Mover rows. Stock totals deduplicate companies; listing totals keep exchange observations. | `gainers_stocks`, `losers_stocks`, `gainers_listings`, `losers_listings` (legacy `gainers` / `losers` remain company counts). |

No existing field was renamed. New explicit fields are additive and the legacy
fields keep their previous values.

## API to UI mapping

Captured against the live read-only API at `2026-12-09T14:22:09Z`; numbers are
point-in-time and remain bound to the API at render time.

| Feature | API value | Rendered label / value |
|---|---|---|
| Market | `quoted_stocks=105`, `stocks=2476` | `QUOTED STOCKS` **105 / 2476** |
| Market | `quoted_listings=155`, `listings=4949` | `QUOTED LISTINGS` **155 / 4949** |
| Market | `gainers_stocks=84`, `gainers_listings=125` | **84** companies, **125 listings** |
| Market | `losers_stocks=21`, `losers_listings=30` | **21** companies, **30 listings** |
| Market | `quotes_missing=2371` | “2371 stocks without a stored quote” |
| Rankings | `considered=101`, `fresh_ranking_eligible_companies=3` | “**3** fresh ranking-eligible companies · **101** companies considered” |
| Rankings | `fresh_ranking_eligible_listings=4`, `listing_observations=127` | “**4** fresh eligible listings” / “127 listing observations” |
| Rankings | `excluded_companies=98`, `excluded_listings=123` | “98 companies had no fresh ranking-eligible listing … (123 listing observations)” |
| Rankings | Top/Bottom `selected=3`, `requested=20` | “**3** of 20 ranked entries”; 17 slots unavailable with the fresh reason |
| OrderBlock | `eligible=128`, `analysed=128` | “128 analysed of 128 validated historical listings” |
| TradingWatch | `eligible=128`, `scanned=128`, `instruments_with_bars=151` | “128 / 128 validated historical listings · 151 with stored bars” |

The normalized slot reason is:
“17 of 20 slots had no fresh ranking-eligible company; only 3 fresh
ranking-eligible companies were available.”

## Implementation

| Area | File | Change |
|---|---|---|
| Market API | `src/novacontrol/novamarket/marketdata/screener.py` | Add `quoted_stocks`, `quoted_listings`, and stock/listing mover fields while retaining legacy totals. |
| Ranking API | `src/novacontrol/novamarket/universe/ranking.py` | Add `fresh_ranking_eligible_companies`, `considered_companies`, `fresh_ranking_eligible_listings`, `listing_observations`; qualify slot reason wording. |
| Read reconciliation | `src/novacontrol/novamarket/universe/service.py` | Project aliases through reconciliation and normalize older stored slot-reason copy on read. No stored calculation was changed. |
| Market UI | `web/src/pages/MarketOverview.tsx` | Separate **Quoted stocks** and **Quoted listings**; mover buttons name both stocks and listings; listing rows explicitly described. |
| Rankings UI | `web/src/pages/Rankings.tsx` | **Fresh ranking-eligible companies**, **fresh ranking-eligible listing**, **Fresh eligible listings**; contextual text distinguishes validated historical listings and explains the 5-day exclusion. |
| Desk UI | `web/src/pages/OrderBlock.tsx`, `web/src/pages/TradingWatch.tsx` | Every desk coverage line now says **validated historical listings**. |
| Shared styling | `web/src/pages.css` | Population-unit styling only. |
| Contract tests | `web/tests/eligibility-semantics.test.ts` | Labels bind to the explicit API fields; no hardcoded counts. |
| API tests | `tests/test_market_screener.py`, `tests/test_novamarket_universe.py` | Quoted stock/listing counts, mover aliases, deduplicated company totals, listing observations, excluded listings, normalized reason. |

## Required semantic behavior

1. A historical listing count is never labelled fresh ranking-eligible.
2. A fresh company count is never labelled a historical listing count.
3. Dual-listed companies count once in company totals and separately in listing
   observations. The captured universe is 101 companies from 127 listings, with
   26 dual-listed, 75 NSE-only and 0 BSE-only.
4. Market and Gainers keep separate company and listing totals.
5. Top and Bottom use the same fresh company universe and each list is unique.
6. All displayed values come from the API fields above; no count is hardcoded.
7. Stale warnings remain visible. Rankings shows `STALE_DATA · 98`, the
   123-listing exclusion and the five-day gate explanation.
8. Partial coverage remains understandable: 3 of 20 selected with 17 explicit
   unavailable slots, plus the 98-company exclusion register.
9. Empty and error states were preserved; no stale warning was hidden.

## Verification

- `tests/test_market_screener.py tests/test_novamarket_universe.py` — **76 passed**.
- `web/tests/presence-regression.test.ts web/tests/eligibility-semantics.test.ts web/tests/rankings-health.test.ts` — **27 passed**.
- `npm run build` (`tsc -b && vite build`) — **passed**.
- Live API/UI capture: `fd09-ui-api-final.json`, `fd09-capture.mjs`.
- Rendered text checks: Market, Rankings, OrderBlock and TradingWatch at 1440×900
  on the authenticated local session.
- Full 44-route desktop and mobile passes loaded these pages with no companion
  intersections and no page error states.

## Limitations

- The ranking shortfall remains a data limitation: 98 companies have only
  2026-12-02 bars and fail the five-day gate. That is why Top and Bottom each
  return 3 of 20. Ingestion remains disabled and no stale bar was relabelled.
- Market mover counts vary with the quote snapshot. The values above are the
  captured snapshot, not constants.
- Other uses of “eligible” in the product (models, evidence, signals,
  opportunities) describe their own local populations and are qualified in
  context. No unqualified market-data eligibility label remains.
- This does not mark NovaMarket fully accepted. The 98 stale companies and
  untested financial write workflows remain separate limitations.

## Safety

No financial state changed. No ingestion was enabled. No order, approval, broker,
wallet, portfolio or ledger operation ran. No commit, push, deploy or migration
was made. No NovaControl, Explore, Group 1 or Group 2 file was modified.
