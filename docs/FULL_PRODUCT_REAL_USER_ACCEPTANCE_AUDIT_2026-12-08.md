# NovaMarket — Full-Product Real-User Acceptance Audit

**Date:** 2026-12-08
**Branch / HEAD:** `feature/novamarket` / `f742379`
**UI:** `http://127.0.0.1:5175` (Vite development server)
**API:** `http://127.0.0.1:8035`
**Scope:** the complete NovaMarket product surface in this worktree — 9 workspaces, 44 navigable pages, their read-only workflows, financial presentation, authentication and data boundaries.
**Mode:** evidence-led acceptance audit. This was **not** an automated-test sign-off, and endpoint 200s alone were not treated as acceptance.

## Verdict

# PARTIAL

NovaMarket is broadly navigable, honest about delayed data, and its read-only financial totals reconcile across the dashboard, portfolio pages and API. The authentication boundary is real, the repaired pages load, and no critical or financial-safety defect was found.

Full acceptance is **not** justified because:

1. The central **Top 20 / Bottom 20** promise still renders **3 top and 3 bottom** companies. The cause is data freshness — 98 of 101 companies have no bar inside the 5-day gate — and ingestion is disabled. The UI discloses this rather than fabricating the missing 17 slots, but the user-visible outcome remains incomplete.
2. Two confirmed presentation defects remain open: the mobile Nova companion covers metric-card surfaces on 19 routes, and “eligible” means different things on the desk pages and in rankings.
3. The worktree’s paper-order, wallet, book, autonomy and other mutation workflows were **not exercised**, by design, because there is no isolated disposable environment and the audit prohibited financial writes.
4. The portfolio value includes a stale fixture-priced holding. Disclosure is now correct, but the underlying market data is still not live.

The verdict is therefore **PARTIAL**, not PASS WITH LIMITATIONS: the product still misses a stated functional requirement, even though most read surfaces behave correctly.

## What was tested

### Surface coverage

- **9 workspaces / 44 page routes**, inventoried from `web/src/nav.ts`.
- **44 desktop page loads** at 1440×900 and **44 mobile page loads** at 390×844 — 88 route renders, with 88 screenshots.
- All 44 routes eventually rendered their expected shell on both viewports. Six desktop pages initially showed 429s because the audit itself exceeded the 120-request/60-second limiter; all six loaded cleanly on a normal recheck. No route was missing or mis-dispatched.
- Desktop and mobile screenshots, DOM text, controls, tables, network status, console messages and overflow measurements are under the evidence directory.

### Read-only workflows exercised

- Market board: Gainers, Losers, All stocks, `RELIANCE` search, empty search, Reset, Next, Next, Previous.
- Manual Trading: search and pick `XNSE:RELIANCE`; Preview remained unused.
- Watchlists: new-list modal, empty-name validation, named state, Cancel.
- Portfolio: New book modal, funding-wallet options, Cancel.
- OrderBlock: nonsense search and Clear filters.
- TradingWatch: Replay Play and Pause.
- Auth: sign-out, protected-request 401, reload persistence, sign-in with the active server credential.
- All page navigation and workspace tabs through the two route sweeps.

**Interactive feature count:** 44 route-level features were rendered/tested; **8 distinct interaction families** were exercised beyond passive rendering. This is not a claim that every button on all 44 pages was clicked.

### Read-only API and financial reconciliation

56 authenticated API payloads were captured and compared with the UI. Key results:

- Portfolio value **₹11,39,998.62** equals the sum of all seven portfolio valuations.
- Portfolio cash **₹11,37,998.32**, invested **₹2,000.30**, P&L **−₹1.35**, backend return **−0.00**. The dashboard’s displayed return is now `0.00%` in a neutral tone, not a green `+0.00%`.
- One short-term book holds `XNSE:ACCEPT`, 14.9589 units at a **fixture-priced, stale** mark of ₹133.72 dated 2026-11-20. Its value is included; the page now explicitly says “Some marks are stale or fixture-priced.”
- The wallet headline **₹99,91,82,001.68** is an **unconsolidated non-portfolio** total. All wallets sum to ₹1,00,03,20,000.00; portfolio wallets account for ₹11,37,998.32; the paper clearing wallet accounts for ₹99,90,02,001.68. The page now says “non-portfolio” and explains the clearing-wallet inclusion. Portfolio cash is never added to it.
- Wallet ledger entries reconcile to the displayed balances for the checked acceptance, operator and clearing wallets.
- Market catalogue: **4,949 listings / 2,476 unique stocks**; **104 stocks / 154 listings** have a stored quote; **2,372 stocks** have none. Advance/decline is 86/18, average move +4.06%, index snapshot 2026-11-05. Every row carries its own quote timestamp and freshness label.
- Rankings: **3 top / 3 bottom / 3 eligible / 98 excluded companies / 123 excluded listings**, all exclusions `STALE_DATA`; 17 of 20 slots unavailable on each side. Ingestion is configured off.
- OrderBlock and TradingWatch: 127 analysed with validated bars, 150 instruments with bars, complete scan; “eligible” there means enough closed bars, not the ranking freshness gate.

## Confirmed findings

The full evidence and fix details are in [FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md](FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md). Summary:

| ID | Severity | Finding | Status |
|---|---|---|---|
| FD-01 | High acceptance blocker | Top/Bottom 3/20 each; 98 stale companies; ingestion off | Data-blocked (not a software defect) |
| FD-02 | Medium | “Valued at current marks” while the only holding was fixture-priced/stale | Fixed and live-verified |
| FD-03 | Medium | Negative return shown as green +0.00% | Fixed and live-verified |
| FD-04 | Medium | Six funding-wallet options had identical labels | Fixed and live-verified |
| FD-05 | Low | Wallet copy claimed every non-system wallet was included; portfolio wallets were excluded | Fixed and live-verified |
| FD-06 | Medium | Adaptive Intelligence 390→405 px mobile overflow from a nowrap toggle label | Fixed and live-verified |
| FD-07 | Low | Companion bubble exposed `XBOM%3AASIANPAINT` URL encoding | Fixed; build-verified, bubble transient |
| FD-08 | Medium | Mobile companion intersects metric cards on 19 routes | Open |
| FD-09 | Medium | “Eligible” = 127 on desk pages vs 3 in rankings, without a freshness qualifier | Open |
| FD-10 | Low | Auth failure hint pointed at a stale `.runtime/admin-token` instead of the active API token source | Fixed; sign-in live-verified |

**Impact distribution:** 0 critical; 1 high (data/acceptance); 6 medium; 3 low. Seven entries were fixed in this pass; two remain open; the high item requires fresh market data.

### Cross-feature inconsistencies

1. **Ranking eligibility vs desk coverage.** OrderBlock/TradingWatch say “127 eligible” because 127 instruments have enough validated closed bars. Rankings says “3 eligible” because only 3 companies pass the 5-day freshness gate. Both are internally true, but the shared word is misleading without a qualifier.
2. **Unique stocks vs listings.** Market shows “104 / 2476 quoted stocks” but the board has 154 quoted listings; Gainers shows “86” unique stocks but the filter’s page count is 129 listings. BSE and NSE are separate listings by design, but the counters use different units.
3. **Wallet total vs wallet set.** The dashboard excludes portfolio wallets from its headline while including the paper clearing wallet. The copy now states this correctly; the numbers themselves were not changed.
4. **Return sign vs tone.** The API’s `-0.00` is a real tiny loss; the UI previously added a positive sign and green class. This is fixed.

## Known Top 20 / Bottom 20 defect — verified, not fixed

This is the known issue carried into the audit, not a new software regression.

- Current status payload: `top=3`, `bottom=3`, `eligible=3`, `companies=101`, `excluded_companies=98`, `excluded_listings=123`, `eligible_listings=4`.
- Both slot reports: **17 of 20 slots had no eligible company; only 3 eligible companies were available**.
- Every exclusion is `STALE_DATA`: “newest bar 2026-12-02T03:45:00+00:00 is older than 5 days”.
- `market_data_at=2026-12-04T03:45:00Z`; `latest_ranking_at=2026-12-08T08:40:29Z`.
- `ingestion.enabled=false` and the provider refresh is configured off.

The ranking code is doing the right thing with the data it has: it returns three genuine rows and exposes 98 exclusions and the shortfall. **The missing 17 rows per side cannot be manufactured in the UI.** Restoring an enabled ingestion path and obtaining fresh closed bars is the prerequisite; no ranking weights or filters should be weakened to fill slots.

## Fixes applied in this pass

The fix group is deliberately small and confined to confirmed display/validation defects:

| File | Change |
|---|---|
| `web/src/components/ui.tsx` | `Delta` rounds before sign classification; zero is neutral and unsigned |
| `web/src/lib.ts` | Negative-zero normalization in `pct`, `pctUnsigned` and `signTone` |
| `web/src/pages/Dashboard.tsx` | Wallet subtitle/note now says non-portfolio and names the clearing-wallet inclusion |
| `web/src/pages/Portfolios.tsx` | Stale/fixture mark disclosure; 8-character wallet IDs in funding options |
| `web/src/styles.css` | `.toggle-label` wraps instead of overflowing mobile cards |
| `web/src/companion/model.ts` | Decode URL-escaped request labels before display |
| `web/src/App.tsx` | Auth failure hint names the running API’s configured token source |

No backend source was changed. No order, preview, fill, wallet, ledger, capital, holding, broker, approval or trading-authorization action was performed.

Verification:

- `cd web && npm run build` passed after the fix group. Existing Vite warnings remain: a ~1.5 MB JS chunk over the 500 kB advisory, and `api.ts` being both statically and dynamically imported.
- Adaptive mobile: 390/390, no overflow; label 358 px inside a 360 px parent.
- Dashboard: hero return `0.00%` with `delta muted`; screenshots captured.
- Portfolio: stale/fixture disclosure visible; wallet options include unique IDs.
- Auth: active server token returned 200, dialog closed, `API connected`.
- FD-07’s companion label change is build-verified; the transient bubble was not reliably re-captured, so that one is not claimed as visually observed.

## Financial safety

- No manual preview or submit was called; no order or fill was created.
- No wallet deposit, withdrawal, transfer, adjustment, reversal or reconciliation was called.
- No portfolio/book creation, funding, rebalance application or status change was called.
- No autonomy, shadow, discovery, forecast, training, evaluation, risk, event-ingestion, settings-save or service-control mutation was called.
- No ledger entry or capital/holding value was changed.
- The only state-changing calls made by the audit were local **auth session** creation/revocation for testing sign-in; these are not financial records and no token value is retained in evidence.
- The six previously rate-limited pages were reloaded read-only after the burst; no ingestion or ranking refresh was triggered.

## Limitations and untested areas

1. **No isolated disposable NovaMarket environment.** Valid order preview/submit, wallet transfers, book funding, rebalance application, autonomy controls, discovery, forecasts, training and evaluation were not exercised. Their UI render paths were inspected, but their mutations remain unverified.
2. **Top/Bottom is data-blocked.** No external provider data was fabricated or treated as a software defect.
3. **Companion overlap is open.** It was measured and captured, but not fixed because global placement behavior needs a visual pass.
4. **Eligibility terminology is open.** A label change would be a contract/copy decision for the desk pages; no backend contract was changed.
5. **No backend test suite or full historical regression suite was run.** The audit changed no backend code; only the web build was verified. Prior test-count claims in old reports remain prior claims, not re-verified here.
6. **Initial sweep had 429 bursts.** The six affected pages were rechecked successfully; their first-pass screenshots may show rate-limit states. This is an audit stress artifact, not a product route failure.
7. **The initial user-supplied “before” screenshot is not a workspace file**, so it could not be included in the evidence set.
8. **Auth token-file drift.** The checked-out `.runtime/admin-token` was stale relative to the running API; the active `.env` admin token authenticated successfully. The failure message was corrected, but the underlying launch configuration should be reconciled separately.

## Deliverables and evidence

- [Full-product coverage matrix](FULL_PRODUCT_ACCEPTANCE_COVERAGE_2026-12-08.md)
- [Defect register](FULL_PRODUCT_DEFECT_REGISTER_2026-12-08.md)
- Evidence base: `novamarket/tmp/full_product_real_user_acceptance_2026-12-08/`
  - `sweep-desktop.json`, `sweep-mobile.json`
  - `screens/desktop/` (44), `screens/mobile/` (44)
  - `probe2-*.json` (rechecks of the six rate-limited pages)
  - `api-*.json` (56 authenticated payloads)
  - `market-pagination.json` / `.png`, `safe-workflows.json`, `auth-scenario.json`, `auth-signin-env.json`
  - `post-fix-check.json`, `post-fix-*.png`
  - audit scripts (`sweep.mjs`, `probe.mjs`, `market-*.mjs`, `safe-workflows.mjs`, `auth-*.mjs`, `console-trace.mjs`)

**Repository state:** branch `feature/novamarket`, HEAD `f742379`. The worktree already contained extensive uncommitted changes (157 short-status entries at the end of the audit, including pre-existing edits across API, market-data, tests and UI). No reset, clean, stash, revert, commit, push or deployment was performed. The audit added/updated the three required documents, the evidence directory and the small UI fix group above; pre-existing changes were preserved.

## Final statement

NovaMarket’s **read-side product is substantially coherent**: navigation is complete, the API/UI numbers reconcile, delayed data is labelled, authentication is enforced, and the fixed pages now present stale/fixture valuation, zero returns and funding choices honestly. It is **not accepted in full** on 2026-12-08 because the Top/Bottom 20 requirement is still data-blocked at 3/20 per side, two medium presentation/semantics defects remain open, and the financial mutation workflows were intentionally not exercised without an isolated environment.
