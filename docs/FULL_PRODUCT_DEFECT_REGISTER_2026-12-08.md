# NovaMarket Full-Product Defect Register — 2026-12-08

**Scope:** the current `feature/novamarket` worktree, UI 5175 and API 8035.
**Rule used:** an entry is a **software defect** only where the product’s own code or copy is wrong. Missing provider data is recorded as a **data limitation**, not disguised as a code defect. Audit-burst 429s are recorded separately because they were caused by this audit’s request rate.

## Summary

| Status | Count | IDs |
|---|---:|---|
| Fixed and verified | 11 | FD-02, FD-03, FD-04, FD-05, FD-06, FD-07, FD-10, FD-11, FD-12, FD-13, FD-15 |
| Open confirmed defects | 2 | FD-08 (wallet surface fixed; global visual pass open), FD-09 |
| Data-blocked acceptance criterion | 1 | FD-01 |
| Accepted / retained | 1 | FD-14 |
| **Total register entries** | **15** | |

No critical defect was found. No defect involved an order, fill, wallet transfer, ledger post, approval, broker call, or trading authorization.

## Register

### FD-01 — Top 20 / Bottom 20 cannot fill either list (known blocker, data-limited)

| Field | Value |
|---|---|
| Severity | **High acceptance blocker** |
| Area | Markets / Top 20 / Bottom 20 (`rankings`) |
| Status | **Open — external data prerequisite; not classified as a software defect** |
| Evidence | `api-market_universe_status.json`: `latest_ranking_at=2026-12-08T08:40:29Z`, `market_data_at=2026-12-04T03:45:00Z`, `top=3`, `bottom=3`, `eligible=3`, `companies=101`, `excluded_companies=98`, `excluded_listings=123`, `eligible_listings=4`. Both sides report `slots_unavailable=17`, reason “17 of 20 slots had no eligible company; only 3 eligible companies were available”, and every exclusion is `STALE_DATA` with “newest bar 2026-12-02T03:45:00+00:00 is older than 5 days”. `api-market_status.json` shows `ingestion.enabled=false`. |
| User impact | The page’s core promise — a Top 20 and Bottom 20 — is unavailable. It honestly shows 3/20 and an exclusion register rather than fabricating 17 companies. |
| Cause | The stored bar set is older than the 5-day freshness gate for 98 of 101 companies, and scheduled ingestion is disabled. This is a data recency/configuration prerequisite, not a ranking calculation error. |
| What would fix it | Restore an enabled, working provider ingestion path and obtain fresh closed bars for the covered universe, then re-run/read the ranking snapshot. |
| Verification | Live UI/API state on 2026-12-08; no ranking refresh or ingestion was triggered by this audit. |

### FD-02 — Portfolio header claimed “current marks” while the only holding was fixture-priced and stale

| Field | Value |
|---|---|
| Severity | **Medium** (financial presentation) |
| Area | Portfolio / Day Trading (`portfolios/short`) |
| Status | **Fixed** |
| Evidence | `api-portfolio-pf_31198029410129e5f227-holdings.json`: `XNSE:ACCEPT`, `stale=true`, `fixture_priced=true`, `priced_at=2026-11-20T09:03:45Z`, `price_from=quote`; provenance note says priced from fixture data. Before the fix the page header said “Valued at current marks”. |
| User impact | The book value **₹19,998.62** includes a ₹2,000.30 fixture mark. “Current marks” implied a live valuation and could make the P&L look more current than it is. |
| Cause | The meta line checked only `valuation.total_value != null`; it ignored `valuation.stale_positions` and the fixture provenance. |
| Fix | The meta line now says **“Some marks are stale or fixture-priced”** when `stale_positions > 0`; the existing holdings badge and provenance note remain. |
| Verification | `post-fix-check.json`: header meta exactly “Some marks are stale or fixture-priced”; `post-fix-portfolio.png` shows it live. `npm run build` passed. |

### FD-03 — A small negative portfolio return rendered as green **+0.00%**

| Field | Value |
|---|---|
| Severity | **Medium** (financial presentation) |
| Area | Dashboard / return cards and horizon rows |
| Status | **Fixed** |
| Evidence | `api-market_overview.json`: `portfolio_return_pct=-0.00` (derived from P&L −1.35 / 1,139,998.62). The dashboard before the fix showed **+0.00%** with the positive/green class because `Delta` used `number >= 0`. |
| User impact | A loss was painted with a positive sign and positive tone. The raw value is tiny, but the sign/tone contradicts the underlying P&L and the API. |
| Cause | `Delta` decided sign before rounding and treated `-0` as non-negative; `pct` had the same negative-zero prefix issue. |
| Fix | Round to the displayed precision, then classify: positive → `+`, negative → `−`, zero → neutral `0.00%` with no arrow. Also normalized `pct`, `pctUnsigned` and `signTone`. |
| Verification | `post-fix-check.json`: hero text **“0.00% weighted return across 8 books”**, `deltaClass="delta muted"`; `post-fix-dashboard.png` live. Build passed. |

### FD-04 — Six funding-wallet options had identical labels

| Field | Value |
|---|---|
| Severity | **Medium** (financial workflow / wrong-account risk) |
| Area | Portfolio / Day Trading → New book |
| Status | **Fixed** |
| Evidence | The pre-fix modal listed six options reading “Acceptance book · ₹20,000.00” and one “Core short-term book · ₹20,000.00” with no wallet identifier. They are different wallet IDs. |
| User impact | An operator could fund a new book from the wrong wallet because the picker gave no way to distinguish the rows. |
| Cause | The option label used `wallet.label || wallet.owner` plus balance only. |
| Fix | Each option now includes `shortId(wallet.wallet_id, 8)`, e.g. `Acceptance book (short_term) · pfw_ea97… · ₹20,000.00`. |
| Verification | `post-fix-check.json`: wallet options are all distinguishable by ID; no book was created. Build passed. |
| 2026-12-09 update | The funding picker now uses `purpose=funding`; acceptance books and their six identical labels are no longer options at all. The live list contains one primary operator wallet. A portfolio-book source is rejected with `422` before the book wallet is created. |

### FD-05 — Wallet aggregate copy claimed it included every non-system wallet

| Field | Value |
|---|---|
| Severity | **Low** (financial copy accuracy) |
| Area | Dashboard / NovaCoin wallets |
| Status | **Fixed** |
| Evidence | `api-market_overview.json`: `wallet_balance_inr=999,182,001.68`; all wallets sum to `1,000,320,000.00`; portfolio wallets total `1,137,998.32`. The aggregate therefore **excludes portfolio wallets** but includes the paper clearing wallet `999,002,001.68`. The old copy said “every active non-system wallet”, which is untrue because portfolio wallets are also `system:false`. |
| User impact | A reader could believe portfolio cash was included in the 999M headline, or that the total represented one spendable account. |
| Cause | Backend semantic is a non-portfolio aggregate; UI copy described “non-system”. |
| Fix | Renamed the subtitle to **“Unconsolidated non-portfolio total”** and explained that it includes active wallets outside portfolio books, including paper clearing, while portfolio cash is separate. |
| Verification | `post-fix-dashboard.png`; `post-fix-check.json` wallet subtitle/note. No financial value changed. |

### FD-06 — Adaptive Intelligence overflowed the 390 px mobile viewport

| Field | Value |
|---|---|
| Severity | **Medium** (mobile layout) |
| Area | Strategies & Automation / Adaptive Intelligence |
| Status | **Fixed** |
| Evidence | Before: `innerWidth=390`, `scrollWidth=405`; the `label.toggle-label` containing “Record even when the window is in-sample…” had `white-space: nowrap`, right edge 405 px. All other 43 routes measured 390/390. |
| User impact | The page produced a 15 px horizontal scroll and a visually clipped control label on a phone. |
| Cause | Global `.toggle-label { white-space: nowrap; }` did not allow the long reassessment label to wrap. |
| Fix | `.toggle-label` now allows wrapping (`white-space: normal`, `max-width: 100%`, `overflow-wrap: anywhere`) with a flex-start checkbox alignment. |
| Verification | `post-fix-check.json`: `scrollWidth=390`, `overflow=0`, label width 358 inside parent 360; `post-fix-adaptive-mobile.png`. Build passed. |

### FD-07 — Companion request label exposed a URL-encoded instrument id

| Field | Value |
|---|---|
| Severity | **Low** (copy / readability) |
| Area | Global Nova companion |
| Status | **Fixed** |
| Evidence | Dashboard screenshot `post-fix-check.png`/`post-fix-dashboard.png` showed a bubble reading “Reading quote **XBOM%3AASIANPAINT**”. `endpointLabel` split the request path and never decoded percent escapes. |
| User impact | The companion showed an internal URL encoding instead of a readable instrument identifier. No state or control was affected. |
| Cause | `endpointLabel` in `web/src/companion/model.ts` used the raw path tail. |
| Fix | Decode the tail with `decodeURIComponent` inside a guarded block before replacing separators. |
| Verification | `npm run build` passed. The bubble is transient and was not reliably re-captured after the change; the source-level decode is the verification, not a screenshot. |

### FD-08 — Mobile companion sits on metric-card surfaces on 19 routes

| Field | Value |
|---|---|
| Severity | **Medium** (visual obstruction) |
| Area | Global Nova companion, mobile 390×844 |
| Status | **Fixed for the wallet/funding surface; global visual pass open** |
| Evidence | `companion-mobile.json`: 23 routes show the companion; **19** have intersections with `.metric` cards, including Financial Research, Multi-Agent, Manual Trading, Paper, Strategies, Risk, Analytics, Optimization, Ledger, Autonomy, Shadow, Learning, Adaptive, RL Research, Rewards, RL Training, Event Intelligence, Service and Health. No button/input/text/heading hit was detected in that capture, but the avatar visibly covers numeric card areas (e.g. `post-fix-adaptive-mobile.png` still shows it over the Drift Events card). |
| User impact | Values remain readable around the avatar in most captures, but the companion partially obscures financial/status cards on a phone. It is a presentation defect, not a control interception or data error. |
| Cause | The placement obstacle set includes charts/tables/controls/portfolio/risk/ticker surfaces, but not the generic `.metric` card class; the scored placement can therefore accept a spot inside a card’s non-text area. |
| Possible fix | Add metric/article surfaces to `NAMED_OBSTACLES`, then verify that the companion either finds a clean spot or hides rather than covering a value card. |
| 2026-12-09 update | `@media (max-width: 760px) { .nova-presence { display: none; } }` hides the floating pet on phone widths; the sidebar companion dock remains available. Desktop is unchanged. Verified on the wallet page at 390 CSS (`display:none`, `scrollWidth=381`, no horizontal overflow). The other 18 affected routes were not visually re-swept, so the global defect is not closed. |
| Verification | Wallet-page geometry and computed style; global 19-route geometry not re-run. |

### FD-09 — “Eligible” means two different things on the desk pages and rankings

| Field | Value |
|---|---|
| Severity | **Medium** (cross-feature semantics / possible misreading) |
| Area | OrderBlock, TradingWatch vs Top 20 / Bottom 20 |
| Status | **Open** |
| Evidence | `api-orderblock.json` and `api-tradingwatch.json`: `coverage.eligible=127`, `instruments_with_bars=150`, `minimum_closed_bars=30`, `analysed=127`, “All eligible instruments with a validated stored OHLCV series were processed.” Rankings: `eligible=3` and 98 `STALE_DATA` exclusions under the 5-day gate. |
| User impact | A reader moving from “127 eligible” on a desk to “3 eligible” in rankings can reasonably think the product contradicts itself. The two counters are scoped differently: enough closed bars for structure analysis vs fresh enough for ranking. |
| Cause | The shared word “eligible” is used without a freshness qualifier on the desk pages. |
| Recommended fix | Label the desk counter “with validated closed-bar history” (or equivalent) and reserve “eligible” for the ranking freshness gate; keep the API field as-is until a coordinated contract change. |
| Verification | Live payloads and page labels; no label change made. |

### FD-10 — Auth recovery hint pointed at a stale token file

| Field | Value |
|---|---|
| Severity | **Low** (setup/recovery guidance) |
| Area | Global auth dialog / local loopback sign-in |
| Status | **Fixed** (copy) |
| Evidence | After sign-out, the dialog’s Connect with the checked-out `.runtime/admin-token` produced “The local admin key was refused…” while the running server accepted the active `.env` `NOVACONTROL_ADMIN_TOKEN` and returned 200. The old toast explicitly said to check `.runtime/admin-token`, which was not the active credential source. |
| User impact | An operator following the error hint could not sign back in, even though the auth boundary and server token were healthy. |
| Cause | Hard-coded file path in the failure message; this environment was launched with a different configured token. |
| Fix | The toast now says to check the running API’s configured admin token (`NOVACONTROL_ADMIN_TOKEN` or its token file) and the API target. |
| Verification | `auth-signin-env.json`: active-token sign-in returned 200, dialog closed, `API connected`, `localSignedOut=null`; no credential value is stored in evidence. Build passed. |

## Explicitly not counted as defects

| Observation | Why it is not a defect |
|---|---|
| 23 HTTP 429 responses during the 44-route desktop sweep; five pages showed “Too many requests” | Caused by the audit’s rapid burst against a 120-request/60-second limiter. Each affected page loaded cleanly after a normal wait; the UI showed a retry state, not fabricated data. Stress behavior is recorded in the coverage document. |
| Duplicate React key console error seen during early probes | It was not reproducible in a fresh console trace (`console-trace.mjs` found no duplicate-key event on Autonomy, Service, Activity or Dashboard). No source-level cause was proven, so it is not entered as a product defect. |
| Market shows BSE and NSE rows for the same company | Canonical listing-level board; 4,949 listings / 2,476 unique symbols. Index membership and exchange are explicit. |
| Index snapshot 2026-11-05 while some quotes are 2026-12-08 | Explicitly labelled reference/quote timestamps; delayed/stored data is disclosed. This is an external data limitation, not a hidden synthesis. |
| Long-Term portfolio empty; forecasts/prediction workspace empty by default | Legitimate empty states for a book or instrument that has not been created/selected. |
| “Missing inputs remain null.” in OrderBlock copy | Intentional contract sentence, not a leaked null value. |

## Addendum — FD-08 / FD-09 remediation (2026-12-08)

The original FD-08 and FD-09 rows above are preserved as the audit record. Their
current status after this remediation is:

| Defect | Previous status | Addendum status | Closure evidence |
|---|---|---|---|
| FD-08 — mobile companion covers metric cards | Open | **Fixed / PASS** | Zero protected intersections on all 19 routes at 390×844, 360×800 and 375×812; all 44 routes at 390×844 and 1440×900; representative 768/1280/1440; no invisible hitboxes. `mobile-390-all44.json`, `desktop-1440-all44.json`, `mobile-360.json`, `mobile-375.json`, `tablet-768.json`, `desktop-1280.json`, `desktop-1440.json`. |
| FD-09 — “eligible” describes different populations | Open | **Fixed / PASS** | Explicit labels and additive API fields; live API/UI reconciliation at 2026-12-09T14:22:09Z; 76 Python and 27 Node focused tests passed; build passed. `fd09-ui-api-final.json`, `eligibility-semantics.test.ts`. |

Additional FD-08 findings fixed under the same defect: `.mini-stat` cards on
`discovery`; hidden SVG hit targets; bubble-only no-fit cycles; dynamic text
updates; obstacle-list exhaustion; single-character data text; small 2×2 controls
and badges. The original
audit’s 98 stale companies and disabled ingestion remain unchanged. Full-product
acceptance is still not claimed.

Details: `docs/FD08_MOBILE_COMPANION_OVERLAP_REMEDIATION_2026-12-08.md`,
`docs/FD09_ELIGIBILITY_SEMANTICS_STANDARDIZATION_2026-12-08.md`,
`docs/NOVAMARKET_FD08_FD09_VERIFICATION_MATRIX_2026-12-08.md`.

## Addendum — persistent host closure (2026-12-09)

### FD-11 — Service preparation rail overlapped at 390 px

| Field | Value |
|---|---|
| Severity | **Low–Medium** (readability; no control hit) |
| Area | Service page, Autonomous preparation card, 390 px |
| Status | **Fixed / PASS** |
| Evidence | Before: main column `w=150, scrollWidth=191`; the `daily_bar_completeness.XBOM` token painted under the right-hand `rail-meta` column. After `overflow-wrap: anywhere` on `.rail-main > .muted` and `.rail-meta .muted`: `150/150`, page `scrollWidth=390`, no overlap in the full-page capture. Desktop geometry unchanged. |
| User impact | The readiness reason was partly unreadable on a phone; no button, input or data value was hidden. |
| Cause | A long unbreakable readiness key overflowed its flex item. `min-width: 0` allowed the box to shrink but did not break the token. |
| Fix | `web/src/pages.css` — two `overflow-wrap: anywhere` declarations. |
| Verification | `service-mobile-before-overlap.png` / `service-mobile-after-overlap.png`; CDP geometry probes; frontend build passed. |

### FD-12 — Host activation was coupled to the official ingest

| Field | Value |
|---|---|
| Severity | **Medium — operational safety** (an activation after the ingest window would have called the exchange provider) |
| Area | Persistent host startup, `Campaign` ingest hook |
| Status | **Fixed / Verified** |
| Evidence | A host start at 21:13 IST on 2026-12-09 recorded `deferred_operator` for XNSE and XBOM with `attempts: 0`, `host_started_at` and `window_at`; no provider was called; XNSE bars stayed 2,108 and XBOM 2,054; no 2026-12-09 bar exists. Four regressions passed. |
| Cause | `Campaign._hooks` passed `_ingest` directly, so `_close_and_reconcile` could not distinguish a scheduled post-close import from a catch-up activation after 18:00. |
| Fix | `autonomous_ingest_since` on `Campaign`; `HostService` passes its start time; the hook computes the 18:00 IST window and records `deferred_operator` without calling `_ingest` when the start was after it. `deferred_operator` is in the non-event skip set. |
| User impact | None in normal operation. It prevents an unintended official-data fetch during activation. |
| Verification | `tests/test_novamarket_host.py` 26 passed, focused 119 passed, mypy clean, build passed; live journal and store evidence in `tmp/combined_host_activation_and_session_acceptance_2026-12-09/`. |

### FD-13 — Consolidated total double-counted internal book funding

| Field | Value |
|---|---|
| Severity | **Medium** (misleading financial aggregate) |
| Area | NovaCoin Wallet / total paper capital and allocation by horizon |
| Status | **Fixed / Verified** |
| Evidence | The live overview summed each book's `initial_capital`: Core ₹20,000 + long-term ₹20,000 + Swing ₹10,00,000 = ₹10,40,000. Core had already transferred its ₹20,000 to long-term and held ₹0. The same ₹20,000 was counted twice. |
| User impact | The page overstated allocated and total capital by ₹20,000 and overstated operator-funded book capital from ₹20,000 to ₹40,000. |
| Cause | `wallet_overview` accumulated `bucket["allocated"]` (initial capital) instead of current book value. |
| Fix | `allocated_capital` now sums current `value`; initial capital remains a per-book/row label. The UI provenance cards also sum current value. |
| Verification | Live `api-wallet-overview-final.json`: `operator_capital=20000.00`, `operator_allocated_capital=20000.00`, `clearing_funded_capital=1000000.00`, `total_paper_capital=1020000.00`; desktop shows the same split. |

### FD-14 — Historical orphan portfolio wallet preserved

| Field | Value |
|---|---|
| Severity | **Low** (data hygiene; historical) |
| Area | Wallet store |
| Status | **Accepted / retained; deletion blocked** |
| Evidence | `pfw_ea1d3e0018166d579b38` exists with ₹0.00 and no linked active portfolio. |
| User impact | None while it is excluded from normal funding. It would be wrong to silently delete a ledger account. |
| Cause | An earlier failed portfolio creation created the book wallet before the source balance was checked. |
| Fix | The create order is reversed: balance and source eligibility are checked before the book wallet exists, so no new orphan is possible. The historical row is preserved. |
| Verification | Regression `test_insufficient_funding_leaves_no_new_wallet_or_portfolio`; live orphan still present at ₹0.00. Deletion requires explicit approval. |

### FD-15 — Acceptance/test books appeared in normal portfolio lists and summary

| Field | Value |
|---|---|
| Severity | **Medium** (normal-view contamination / misleading capital) |
| Area | Portfolio pages, Portfolio Management selector, workspace portfolio summary |
| Status | **Fixed / Verified** |
| Evidence | The live short-term page showed six `Acceptance book` rows beside the Core book; `/market/overview` reported 9 books and ₹11,39,998.62, including the six acceptance books. Their funding wallets have role `acceptance`. |
| User impact | A normal operator could read test books as real allocations and see an inflated portfolio count/value. |
| Cause | `portfolios_list` returned every book and the UI had no persisted test flag; the workspace summary summed all of them. |
| Fix | `portfolios_list` now adds `funding_role` and `is_test` from the persisted funding-wallet role (not the book name). Normal portfolio pages filter `is_test`; `_portfolio_summary` excludes those rows. The raw API keeps them with `is_test=true` for diagnostics. |
| Verification | Live `/market/overview` now reports 3 books and `1020000.00`; `/market/portfolios?horizon=short_term` returns six rows with `is_test=true` and Core with `is_test=false`; the short-term UI shows 1 book. |

### Remaining operational boundary (not a product defect)

The host is running safely. The 2026-12-09 NSE/BSE official bhavcopy import is
**not executed**; the exact operation is listed in
`docs/COMBINED_HOST_ACTIVATION_AND_SESSION_ACCEPTANCE_2026-12-09.md` §4 and needs
explicit operator approval. XBOM preparation remains `WAITING_FOR_DATA`. The
first real 2026-12-10 session is **PENDING**; both authorizations remain
`MISSING`, so activation is expected to fail closed. No completion marker was
fabricated.
