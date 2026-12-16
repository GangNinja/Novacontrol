# NovaMarket Remediation Addendum — 2026-12-07

> **Provenance note.** This addendum was originally meant to be appended to
> `docs/NOVAMARKET_FULL_REAL_USER_ACCEPTANCE_2026-12-06.md`. During the append, that
> untracked report file was accidentally replaced instead of extended, and no git revision
> or local backup exists. The report's final sections survived in the terminal output and
> are preserved verbatim in Appendix A. Sections 1–7 of the 2026-12-06 report could not be
> recovered from disk. OneDrive version history (right-click the file in File Explorer →
> Version history, if the desktop client has it enabled) is the only remaining recovery
> path. Nothing in this addendum is reconstructed report text.

This addendum is dated **2026-12-07** and supersedes only the statements it explicitly
contradicts. All work here was done on the existing uncommitted `feature/novamarket`
worktree; nothing was committed, pushed, deployed or deleted.

## 1. Backend activation

The live NovaMarket API was restarted so the verified fixes serve real traffic again.

| Item | Value |
|---|---|
| UI | `http://127.0.0.1:5175` |
| Live API | `http://127.0.0.1:8035` |
| Live database | `.runtime/nvm-final/data/novamarket.sqlite3` |
| Live instance | `e84802e1c3e3482f91414c33b2f04e2a`, started `2026-12-07T14:31:48Z` |
| Disposable UI / API | `http://127.0.0.1:5185` / `http://127.0.0.1:8045` |
| Disposable database | `.runtime/nvm-acceptance/data/novamarket.sqlite3` |

Process identity and the database file were preserved across the restarts. Listeners were
stopped by PID, not by process-name pattern; no unrelated service was touched.

## 2. Defects fixed in this pass

1. **Instrument catalogue search returned HTTP 500 on live.** The manual-trading catalogue
   called `market_instruments(limit=5000)`, above the store's 1,000-row ceiling. The
   catalogue callable now receives the user's `query` and searches server-side with
   `limit=1000`:
   - `GET /market/manual/instruments?query=RELIANCE&exchange=NSE&limit=25` returns
     `XNSE:RELCHEMQ`, `XNSE:RELIANCE`, `XNSE:RIIL`, `XNSE:RPOWER`.
   - `INFY` search also returns results.
2. **Advanced panels rendered raw JSON and `[object Object]`.** `StructuredData` in
   `web/src/components/ui.tsx` now renders readable records, nested sections and key/value
   grids; depth-3+ nesting is an expandable `<details>`. Raw JSON remains only inside
   `<details class="technical-details">`.
3. **Instrument selector was capped and unscalable.** `InstrumentPicker` now performs
   server-side search with exchange/type filters, paging, explicit empty/error states and
   unique instrument identifiers instead of a fixed option list.
4. **Misleading PM capital reason.** A new live cycle
   `pmc_0d2aaf2394fca967ce5675ab` at `2026-12-07T14:30:22Z` records `deployable_inr=18000`,
   `proposed_deployment_inr=0` and the reason
   “no eligible opportunity meets the trade minimum and evidence rules”. The historical
   cycle keeps its old text, which is correct for an immutable record.
5. **Responsive layout.**
   - Workspace tabs now wrap instead of living in a hidden horizontal scroller, so every
     tab is reachable at tablet and phone widths without an invisible swipe.
   - `.key-value` rows allow long identifiers and hashes to wrap, removing a 25 px
     horizontal page overflow on Prediction Intelligence at 390 px.
   - The page entrance animation is opacity-only. The previous transform made `.page` a
     containing block, which placed fixed modals outside the viewport; the mobile
     “Create a day trading book” modal now measures 366×533 at `left=12, top=168` inside a
     390×844 viewport.

## 3. Workflow verification matrix

Executed through the API against the disposable stack, reading results back from the API
and the disposable SQLite database. No real money, broker, live wallet or live order was
touched.

| Workflow | Result | Evidence |
|---|---|---|
| Create wallet | **PASS** | `200`; wallet persisted |
| Deposit validation | **PASS** | `0`, `-5.00`, `1.005` → `422`; `125.00` → `200`, balance `125.00` |
| Risk alert acknowledge | **PASS** | alert `ralert_e2ea72aec3d08e51` → `200`; absent from open list |
| Strategy evaluate | **PASS** | strategy `strat_8557b2f1578ddebe` → `200`; signal generated |
| Portfolio-management review | **PASS** | `completed_with_warnings`; deployable `15998.46`; proposed `0`; corrected reason |
| Rebalance proposal | **PASS (no trade)** | `200`; “no candidate passed the horizon's selection gates” |
| Risk assessment | **PASS** | oversized buy rejected for `max_position_weight`, `max_sector_weight`, `max_invested_fraction`, `min_cash_fraction`, `max_turnover`; small buy honestly rejected for 413.7 h stale market data |
| Backtest create + start | **PASS (zero signals)** | `bt_6e0ed50c1c11ebbab03099ca`; `completed`; 61 bars, 1 instrument, repro hash `050d9622…c1d076`; 0 signals/orders/trades; metrics available |
| Backtest validate | **PASS** | `ok:true` |
| Manual order preview | **NOT TESTED** | correctly blocked `422 EXCHANGE_CLOSED` — NSE closed Sunday |
| Order submit / fill / cancel / duplicate | **NOT TESTED** | blocked by the same closed session; no synthetic bypass used |
| Approval-gated financial execution | **NOT TESTED** | requires an operator-authorized real action; not executed |
| Service start / stop | **NOT TESTED** | host-level control intentionally not exercised |
| Risk-alert create / modify | **NOT TESTED** | no create/modify route exists; only acknowledge/resolve were available |

Evidence: `.runtime/nvm-acceptance/workflow-evidence.json`,
`.runtime/nvm-acceptance/backtest-run-evidence.json`,
`.runtime/nvm-acceptance/risk-rebalance-evidence.json`.

## 4. Responsive verification

DOM measurements were taken after resizing and reloading, because the browser panel freezes
CSS transitions during screenshots. Measurements, not screenshot crops, are the evidence
for fit; screenshots were captured for the visual record.

| Width | Page | Document client / scroll width | Result |
|---|---|---|---|
| 1440 | Manual Trading, Prediction Intelligence | no horizontal overflow | PASS |
| 1280 | Manual Trading, Forecasts | no horizontal overflow | PASS |
| 768 | Prediction Intelligence, Dashboard | `759 / 759` | PASS; tabs wrap to two rows, topbar fits |
| 390 | Dashboard | `381 / 381` | PASS |
| 390 | Portfolios | `381 / 381` | PASS; book switcher and wide tables scroll intentionally |
| 390 | Prediction Intelligence | `381 / 381` | PASS after the key/value wrap fix |

Screenshots in `docs/evidence/novamarket-final-acceptance-2026-12-06/`:

- `manualtrading-mobile-390-before.png` (before tab wrapping)
- `manualtrading-mobile-390-after.png`
- `dashboard-mobile-390.png`
- `portfolio-create-modal-mobile-390.png`
- `forecast-instrument-picker-laptop.png`
- `prediction-regimes-structured-laptop.png`
- `manualtrading-laptop-1440.png`, `portfolios-laptop-1440.png`,
  `prediction-intel-laptop-1440.png`

Screenshot surface size in the desktop panel can differ from the emulated CSS viewport, so
the tables above use `documentElement.clientWidth/scrollWidth`, not image pixel widths.

## 5. Regression, type and build checks

Run after all edits, on 2026-12-07:

| Command | Result |
|---|---|
| `pytest tests/test_novamarket_pi21.py tests/test_novamarket_workbench_scan.py tests/test_novamarket_workbench_ui.py tests/test_novamarket_portfolio.py tests/test_stage_c_remediation.py tests/test_novamarket_universe.py tests/test_novamarket_risk.py tests/test_novamarket_backtesting.py -q` | **347 passed**, 4 subtests, 85 warnings |
| `python scripts/generate_api_reference.py --check` | **PASS** — 956 routes in sync |
| `python -m mypy src` | **PASS** — 754 files |
| `python -m mypy src --platform win32` | **PASS** — 754 files |
| `python -m py_compile` on changed backend modules | **PASS** |
| `cd web && npm run build` | **PASS** — 11.50 s, 1,817 modules, 1,486.21 kB / 399.47 kB gzip |

One stale assertion in `tests/test_novamarket_workbench_ui.py` expected the old
“Trading desks” navigation group label, while the shipped navigation is the workspace model
with a “Markets” group. The assertion was updated to the current label; the route, title and
shared-selection assertions were kept unchanged. No production behavior was changed to make
a test pass.

## 6. Financial reconciliation after testing

Compared with `.runtime/nvm-final/final-remediation-after-tests.json`:

| Metric | Baseline | After all work |
|---|---|---|
| Wallets | 18 | 18, all balances identical |
| Ledger entries | 42 | 42 |
| Signed ledger sum | 0 | 0 |
| Positions | 1 | 1, identical identity fields |
| Portfolios | 8 | 8 |
| Orders / fills | 1 / 1 | 1 / 1, same ids and status |
| Portfolio valuations | 16 | 16 |

`financial_identity_same: true`. The only earlier differences were scheduler-written
valuation/cycle rows and a SQLite file hash, not a financial mutation. Snapshot:
`.runtime/nvm-final/final-remediation-last.json`.

## 7. Remaining limitations and revised verdict

**PASS WITH LIMITATIONS** (unchanged).

Newly closed from the original limitations list: the live backend now serves the fixes,
advanced panels no longer dump raw JSON, instrument selection is no longer capped, and a
responsive pass with screenshots now exists.

Still open:

1. No order submit/fill/cancel/duplicate path was exercised; the market was closed and the
   preview correctly refused with `EXCHANGE_CLOSED`.
2. No approval-gated financial execution or service start/stop was run.
3. Write workflows were verified through the API and database, not by typing into every
   corresponding form. The forms were inspected and their read/render paths were exercised.
4. Risk-alert creation/modification has no endpoint and remains untested.
5. The backtest completed with zero signals in the selected window; the execution pipeline
   is verified, trade generation in that window is not.
6. Exports/pagination beyond the tested windows and the intermittent session-bootstrap 401
   environment issue remain as previously reported.
7. Screenshot captures can be cropped by the desktop panel surface; responsive conclusions
   rest on DOM measurements.

This remains a targeted remediation and verification pass, not a claim of unrestricted
production acceptance.

---

## Appendix A — surviving verbatim excerpt of the 2026-12-06 report

The following text is the exact tail of the original report recovered from terminal output.
It is preserved unchanged; any apparent mismatch with the rest of the working tree reflects
the state at the time it was written.

| Initial UI route render observed | ~1.2–2.5 s including data load |
| Production build | 9.81 s (final rerun) |
| Bundle | 1,481.51 kB JS / 397.59 kB gzip; Vite warns chunk >500 kB |
| Browser 401 burst during isolated bootstrap | intermittent; reload auto-recovered; curl session valid 2,608 s |

The 2.2-second OrderBlock scan is the slowest measured interactive read. No aggressive polling was introduced. The Vite dynamic/static import warning and large-chunk warning are build-quality issues, not acceptance failures.

---

## 8. Regression and build results

| Command | Result |
|---|---|
| `PYTHONPATH=src python -m pytest tests/test_novamarket_pi21.py -q` | **94 passed** |
| `PYTHONPATH=src python -m pytest tests/test_novamarket_workbench_scan.py tests/test_novamarket_portfolio.py -q` | **66 passed** |
| Earlier focused suite: `tests/test_stage_c_remediation.py -q` | **40 passed** |
| Focused portfolio stale test | **2 passed** |
| `cd web && npm run build` | **PASS** (`tsc -b && vite build`, 1,817 modules) |

New regression tests added during the campaign:

- duplicate daily sessions collapse to one chart candle (`test_novamarket_workbench_scan.py`);
- performance uses the same live marks as the book (`test_novamarket_portfolio.py`);
- no-capital vs no-opportunity retain-cash reason (`test_novamarket_pi21.py`).

Build warnings: dynamic-and-static import of `api.ts`; main chunk exceeds 500 kB. No TypeScript or Vite errors.

---

## 9. Limitations, untested functionality, and residual risk

1. **Live backend restart not performed.** D-03 (performance stale positions), D-05 (duplicate daily bars) and D-07 (capital reason) are verified by tests and the isolated backend, but the live 8035 process still serves pre-fix code. They will take effect only after an authorized restart.
2. **No end-to-end approved financial write** was completed. Preview, forms, approval boundaries and empty/error states were inspected, but no deposit, order, rebalance, risk alert resolution or service control was posted to live.
3. **Market is closed (Sunday 06 Dec 2026).** Manual preview correctly returned HTTP 422 “NSE is weekend; manual paper orders need an open session.” The preview card was therefore not exercised end-to-end.
4. **Fixture/synthetic pricing.** Several instruments are explicitly labelled fixture-priced. They were accepted as correctly labelled test data, not as live quotes.
5. **Raw diagnostic JSON remains** in several advanced panels (L-01).
6. **Instrument selector cap remains** at 201 options in several screens (L-02).
7. **Intermittent browser session bootstrap 401s** remain an environment reliability issue (L-03); authorization itself was not bypassed.
8. **No responsive/mobile visual pass and no screenshots** were captured in this campaign. Layout was inspected only at the running desktop viewport.
9. **Pagination and export controls** were not proven where the API returns a capped window (for example Events returns 200 of 1,575 with no paging control in the tested view).
10. **Notification dismiss/restore** was not available/exercised; filters and Open navigation were tested.
11. **Financial Research evidence is public Yahoo aggregate data**; empty corporate events, news, peers and valuation were correctly reported as unavailable rather than invented.
12. **Prediction Evaluation exposes only a 25-record sample** of a 30-record report. The metrics were consistent with the sample, but full per-record recomputation was not possible from that payload.

---

## 10. Final acceptance verdict

**PASS WITH LIMITATIONS.**

NovaMarket is usable and internally consistent across the browser, API and database for the tested read paths. The campaign verified 44/44 primary screens and 57 secondary tabs, reconciled market OHLC/last prices, portfolio valuation and P&L, wallet double-entry totals, strategy/risk/execution counts, and seven chart views. Eleven real defects were fixed, including three financial-integrity issues (duplicate daily sessions, stale performance marks, and misleading invested-value labelling), and the affected regression suites and production build pass.

It is **not** a full unrestricted acceptance because:

- three backend fixes are verified only on the isolated stack pending an authorized live restart;
- no approval-gated financial mutation or live service control was executed;
- three known limitations remain (raw diagnostic JSON, capped instrument selectors, intermittent browser session bootstrap);
- responsive visual testing, exports/pagination and some advanced write workflows were not tested.

No incorrect financial calculation, misleading market price or broken control was knowingly left in the tested read scope. The remaining risks are explicitly listed above rather than being counted as passes.
