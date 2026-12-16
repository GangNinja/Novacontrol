# Wallet and Portfolio Final Closure Audit — 2026-12-11

**Scope:** NovaMarket paper environment. Read-only audit of the 2026-12-10
evidence. No funding, withdrawal, transfer, portfolio or wallet creation,
balance change, ledger change, capital move, authorization, ingestion, schedule
replay, host restart or frontend restart was performed.

## 1. Overall verdict

**NOT CLOSED — PARTIAL. Closure FAILS on visual acceptance.**

The historical provenance, closed-wallet governance, financial-integrity and
regression evidence pass. The four 390×844 screenshots do not pass visual
acceptance. The wallet screenshot shows an empty “No primary wallet” state,
not the three active books. The swing screenshot shows Dashboard navigation
under the Portfolio page. The table horizontal-scroll requirement has no
screenshot evidence.

The 2026-12-10 report's 390 px PASS is therefore withdrawn. Its claim that the
wallet screenshot shows three active books is contradicted by the PNG itself.
This audit supersedes that visual section. It does not rewrite the earlier
report.

**Addendum — 2026-12-11:** the wallet and swing defects recorded below are now
fixed in source and re-captured. The original findings are preserved. See §10
for the new evidence. Overall closure still requires operator acceptance and the
real-session evidence.

**Addendum — 2026-12-12:** the final live visual acceptance is PASS. All five
390×844 scenarios and the table scroll passed on the live host on 8035 through
the live frontend on 5175, with the financial tables, 21 wallets and 54 ledger
entries unchanged. See §11. Overall closure is still not declared: only the
real-session acceptance remains blocked.

| Area | Status | Basis |
|---|---|---|
| Task 1 — 390 px visual acceptance | **FAIL** | Wallet empty state; swing wrong navigation; table containment not shown |
| Task 2 — historical provenance | **PASS** | One synthetic reference, closed test book only; real release transaction exists; future code fixed |
| Task 3 — closed-wallet governance | **PASS** | Zero balance; role and owner exclude it from funding; closed book hidden |
| Task 4 — real-session acceptance plan | **PASS (plan only)** | Checklist below; no authorization or session created |
| Task 5 — regression evidence | **PASS** | Prior Python evidence reviewed; Node and mypy rerun read-only; diff check clean |
| Financial state modified by this audit | **NO** | Read-only database connections; snapshot comparison clean |
| Commit, push or deployment | **NONE** | None performed |

## 2. Screenshot-by-screenshot visual assessment

I opened the four PNG files at their native size. Their IHDR dimensions are all
390×844. I also opened the full-page captures to inspect the charts. I did not
accept a screenshot because of its dimensions or `scrollWidth` value alone.

| Screenshot | What the image actually shows | Result |
|---|---|---|
| `wallet-390x844.png` | “No primary wallet”, “— ledger accounts”, “Create primary wallet”, and the internal-accounts help card. No wallet balance, no active books, no 3-book list. | **FAIL** |
| `portfolios-short-390x844.png` | Correct Portfolio tabs. One active “Core short-term book”. Book value `₹ 0.00`, return `-100.00%`, cash `₹ 0.00`. Correct heading and controls. Full page has one snapshot and no area trend. | **PASS** |
| `portfolios-swing-390x844.png` | One active “Swing” book. Book value `₹ 10,00,000.00`, return `0.00%`, cash `₹ 10,00,000.00`. Full page has 3 snapshots. But the header shows Dashboard tabs: “Overview / Atrium / Market Overview”. | **FAIL — navigation** |
| `portfolios-long-390x844.png` | Correct Portfolio tabs. One active “long term” book. Book value `₹ 20,000.00`, return `0.00%`, cash `₹ 20,000.00`. Full page has one snapshot and no area trend. | **PASS** |

### Criterion results

| Criterion | Result |
|---|---|
| Wallet shows three active books | **FAIL** — the wallet image shows no primary wallet and no books |
| Each portfolio route shows one active book | **PASS** — Core short-term, Swing and long term are each correct |
| Balances and currency formatting readable | **PASS** only on the three portfolio images; **not shown** on the wallet image |
| No overlapping or clipped critical controls | **FAIL as evidence** — the wallet image presents a “Create primary wallet” action while the database has an active primary wallet |
| Chart readable, no false single-point trend | **PASS** — short and long have one point and no area fill; swing has three equal snapshots and a flat series |
| Horizontal scrolling contained in data-table cards | **NOT VERIFIED** — no data table is visible in the four images |
| No page-level horizontal overflow | **No right-edge clipping is visible**; dimensions are 390×844. This does not repair the failed content and navigation |
| Visual hierarchy and navigation usable | **FAIL** — swing navigation is wrong; wallet is in an empty state |

The wallet capture summary also contains “No primary wallet”, so the image is
not a rendering artifact of the inspection. The page was captured before its
data was ready, or after a failed load. The exact cause is not proved. The
screenshot is still invalid as acceptance evidence.

The swing page content and navigation disagree. The URL was
`#/portfolios/swing`, and the content was the Swing book, but the tabs were the
Dashboard tabs. This can be transient during a client-side route change, but
the saved image cannot prove a correct final state. A fresh hard-load capture
is required.

The previous report says the 390 wallet image shows “3 active books”. That is
false. Its 390 PASS must not be used for closure.

## 3. Historical transaction provenance

The test book is `pf_fef01a167945734d37f4`, status `closed`. Its funding wallet
is `wal_fe93…`, and its book wallet is `pfw_fef01a167945734d37f4`.

| Item | Current value |
|---|---|
| Funding capital row | `txn_33bd76a28aaf4103947d029d9d4db28f` |
| Release capital row | `pf-release-pf_fef01a167945734d37f4` (synthetic) |
| Actual release transaction | `txn_c63f86b1839d4df98d718032c9540dad` |
| Release idempotency key | `pf-release-pf_fef01a167945734d37f4` |
| Release amount | `1000.00` |
| Release ledger | Book debit `1000.00`; primary credit `1000.00` |

Read-only queries found:

- 11 `portfolio_capital` rows in total.
- Exactly **one** synthetic `pf-release-…` capital reference.
- That row belongs only to the closed test book.
- **No active or live portfolio uses the synthetic reference.**
- The actual release transaction exists and has matching debit and credit
  ledger entries.
- The test book's funding row uses the real funding transaction.
- All other capital moves use `txn_…` transaction IDs.

The current close path captures the transfer result and writes
`release_transaction or f"pf-release-{portfolio_id}"` to the capital row. The
regression test checks that a new close stores the real `txn_…` ID. This is the
correct future behavior.

**No historical transaction needs to be rewritten.** The money movement and
ledger are complete and balanced. The synthetic value is a metadata reference
in one closed test row, not a false transaction. A metadata correction would
need a separate, explicitly authorized migration; this audit did not perform
one.

The historical ₹20,000 long-term funding remains `txn_f7a10917e380465b907cd70f0f44b216`,
with matching ledger entries. It was not changed.

## 4. Closed-wallet governance

The closed test book wallet `pfw_fef01a167945734d37f4`:

| Check | Result |
|---|---|
| Balance | `0.00` |
| Status | `active` |
| Owner | `novamarket:portfolio` |
| Derived role | `portfolio_book` |
| Derived `funding_eligible` | `false` |
| Available funding path | None |
| Normal wallet/portfolio view | Excluded because the parent book is `closed` |
| Direct funding-source selection | Excluded by owner, role and eligibility checks |

The active status does not make the wallet a funding source. The checks are
layered:

1. `fundingSources()` accepts only `funding_eligible` wallets with role
   `primary_operator` or `user`.
2. `purpose=funding` excludes owners beginning `novamarket`, `acceptance` and
   `stage-c`.
3. Portfolio creation rejects a wallet whose `funding_eligible` value is false.
4. Normal portfolio lists and the wallet summary drop `status=closed`.

The captured normal overview has three books and does not contain the test
book. The API and UI layers therefore agree. The active wallet status is an
audit-label decision, not an available funding path. This audit did not change
it.

## 5. Real-session acceptance prerequisites

No authorization, session, order or data was created. The plan is for a future
operator-authorized NSE/BSE paper session.

### 5.1 Required authorization and exact scope

The operator must grant one recurring, paper-only authorization for each
exchange store. The host command is:

```text
python -m novacontrol.novamarket.host authorize \
  --config <host-config> \
  --operator <named-operator> \
  --reason "<written acceptance scope>" \
  --expires-days <days>
```

Do not run this command in this audit. It creates two grants, one for `XNSE`
and one for `XBOM`, with IDs `<grant>_XNSE` and `<grant>_XBOM`.

The grant scope must contain exactly:

| Field | Required content |
|---|---|
| `exchanges` | `XNSE` for the NSE grant; `XBOM` for the BSE grant |
| `portfolios` | Only the paper book(s) selected for the test, per exchange. Do not include acceptance books |
| `instruments` | Only the selected liquid test instrument(s) |
| `strategy_fingerprint` | Fingerprint of the exact strategy configuration |
| `risk_fingerprint` | Fingerprint of the exact short-term risk policy |
| `execution_fingerprint` | Fingerprint of the exact paper-execution configuration |

Grant flags must be `recurring=true`, `paper_only=true`,
`live_trading=false`, `broker_connected=false`. The grant must be effective
before the session and must expire after it. A material scope change, missing
grant, expired grant, revoked grant, wrong exchange, extra portfolio or
fingerprint mismatch must block activation.

Record both grant IDs, the full scope JSON, the scope fingerprints, the
operator name, `effective_from` and `expires_at` as evidence.

### 5.2 Session-readiness checks

Before activation, verify from a read-only status view:

- Host service is healthy and the runtime lease is valid.
- The autonomy runtime is in the intended mode, with no stale active cycle.
- The exchange calendar is verified for the trading date.
- Session state is `open`, `session_eligible` is true and the phase is correct.
- Each exchange returns authorization code `VALID`, not `MISSING`, `EXPIRED`,
  `REVOKED` or `SCOPE_MISMATCH`.
- No deferred session event remains for the current day.
- The UI reports an open market and a connected API.

### 5.3 Official data freshness

- Check the data status and provider status before any decision cycle.
- Confirm the latest official NSE and BSE bars are for the current trading
  date.
- Check source, ingestion time and provenance. Reject stale, future, duplicate
  or synthetic rows.
- Confirm the synthetic fixture `XNSE:ACCEPT` is not used.
- Confirm the selected instrument has an official bar and quote source for the
  current session.
- Do not enable a new ingestion channel or replay a past schedule.

### 5.4 Wallet and portfolio baseline

Take a read-only snapshot immediately before the test:

- 19 financial table counts and hashes.
- All wallet balances and statuses. Current baseline: primary `0.00`,
  clearing `2,001.68`, test book wallet `0.00`.
- Ledger: 54 entries, signed sum `0.00`.
- Normal portfolios: 3 active books. The closed test book is absent.
- Authorization rows and session rows: currently 0.
- Run the reconciliation check and require `ok=true`, no issues.

### 5.5 Safe paper-only test

- Use an existing funded, in-scope paper book, or a dedicated test book only
  after separate operator approval. Do not use the acceptance books, clearing,
  issuance or the closed test book as a funding source.
- Do not deposit, withdraw or transfer capital during the session test.
- Use one liquid instrument and one small paper order within the authorized
  amount. No leverage. No real broker call.
- Run one controlled session cycle. Do not replay a schedule.
- Stop on any authorization, lease, data-freshness or reconciliation failure.
- Keep the closed test book, orphan and acceptance records untouched.

### 5.6 Post-test comparison

- Compare the ledger entry count and hash with the baseline.
- Every new ledger movement must be explained by the paper order or fill.
- Recompute every wallet balance and require the same total capital.
- Run reconciliation again; require `ok=true`.
- Confirm no new funding, withdrawal or external transfer exists.
- Confirm no new orphan wallet exists.
- Confirm the closed test book and its historical references are unchanged.

### 5.7 PASS evidence

A real-session PASS requires all of these:

- Two valid authorization IDs with exact scope and fingerprints.
- Calendar and session evidence for both exchanges.
- Official-data provenance for the selected instruments.
- Session, cycle, decision and paper-order/fill IDs.
- Before/after table hashes, wallet balances and ledger entries.
- A clean reconciliation report.
- A complete before/after financial comparison with no unexplained change.
- Operator visual sign-off on current, data-ready screenshots.
- A written statement that no live or broker-connected action occurred.

## 6. Regression evidence

| Check | Evidence and result | Rerun in this audit? |
|---|---|---|
| Python API, wallet and portfolio tests | Prior log: **207 passed, 375 subtests passed**, exit 0, 11 min 18 s | **No** — these tests create and move temporary financial records. Existing evidence reviewed only |
| Portfolio tests | Prior log: **63 passed**, exit 0 | **No** — same reason |
| Node wallet and ranking tests | **18 passed**, exit 0, 437 ms | **Yes** — read-only source checks |
| Mypy wallet, portfolio and service | No issues, exit 0 | **Yes** — read-only type check |
| Frontend build | Prior run: **PASS**, exit 0. `web/dist/index.html` is dated 2026-12-10 23:05, later than the final frontend source at 22:42 | **No** — the build writes `web/dist`; existing evidence reviewed |
| `git diff --check` | Exit 0, no whitespace errors | **Yes** — read-only |

The prior Python and build evidence is the 2026-12-10 acceptance run. This
audit did not repeat financial-mutation tests or rebuild the frontend. The
regression result is PASS for the evidence reviewed, not a new full-suite run.

## 7. Remaining defects and severity

| Severity | Defect | Impact |
|---|---|---|
| **Critical** | 390 wallet screenshot shows “No primary wallet” and no books | No valid wallet visual acceptance; also presents a “Create primary wallet” action while a primary exists |
| **High** | 390 swing screenshot shows Dashboard tabs, not Portfolio tabs | Navigation acceptance fails; a transient render is possible but unproved |
| **High** | No 390 screenshot shows table horizontal scrolling | The contained-table requirement is unverified |
| **Medium** | Closed test row uses a synthetic release reference | Audit traceability is weaker; money and ledger are correct; no rewrite done |
| **Low** | Closed test wallet remains `status=active` at zero | Not funding-eligible and hidden; status is a separate lifecycle decision |
| **Blocked** | No NSE/BSE authorization; market closed; last cycle `OUTSIDE_TRADING_SESSION` | Real-session acceptance cannot run |
| **Medium** | Prior report incorrectly says 390 wallet shows 3 books | The prior 390 PASS is withdrawn; use this audit |

There is no evidence of a balance, ledger, capital or transaction error. The
defects are visual evidence, navigation, audit metadata and external
authorization.

## 8. Exact operator actions required for closure

1. Re-capture the wallet at exact 390×844 after the data has loaded. It must
   show the active primary wallet and the three normal books. It must not show
   “No primary wallet” or the create-primary action.
2. Re-capture `#/portfolios/swing` after a full reload. Confirm the Portfolio
   tabs. If the Dashboard tabs remain, record a navigation defect and fix it
   before sign-off.
3. Capture the visible book/transaction table and demonstrate horizontal
   scrolling inside its card. Confirm no page-level overflow.
4. Review the three correct portfolio screenshots again after the re-capture.
   Accept or reject them in writing.
5. Decide whether the closed test row's synthetic release reference needs a
   metadata-only correction. If yes, authorize a separate migration. Do not
   alter the transaction or ledger as part of this closure.
6. Decide whether the closed book wallet should stay `active` for audit. Do not
   change it without an approved lifecycle change.
7. For a future real session, grant the two exact-scope authorizations and run
   the checklist in §5. Do not start with a blanket grant.
8. Sign the final closure only after the fresh screenshots, the real-session
   evidence and the post-test reconciliation all pass.

## 9. No financial or runtime state modified

- Every database query used SQLite `mode=ro`. No `INSERT`, `UPDATE`, `DELETE`
  or schema change was run against the live database.
- No API mutation was called. No funding, withdrawal, transfer, portfolio or
  wallet was created. No balance, ledger entry, capital move or decision was
  changed.
- No authorization or session was created.
- No host or frontend process was started or stopped. The running host and the
  existing frontend were left untouched.
- No market data was imported and no schedule was replayed.
- The orphan wallet and the historical ₹20,000 transfer were not changed.
- Financial table counts match `finance-after.json` exactly. All 21 wallet
  balances and statuses match. Ledger remains 54 entries with signed sum
  `0.00`. Authorization and session-state tables contain 0 rows.
- The only files added by this audit are this report and two read-only test
  logs in the existing evidence directory.
- No commit, push or deployment occurred. The dirty worktree is preserved.

## 10. Addendum — mobile visual remediation (2026-12-11)

This addendum adds verified evidence only. It does not change or withdraw any
finding above. The full record is
`docs/WALLET_PORTFOLIO_MOBILE_VISUAL_REMEDIATION_2026-12-11.md`.

### 10.1 Defects fixed

| Defect in §2 | Root cause | Fix | New result |
|---|---|---|---|
| 390 wallet shows "No primary wallet" and a create action | Capture raced the overview request; the page treated a missing payload as a confirmed empty backend | `walletOverviewState()`; create action only on the backend's `needs_primary`; explicit loading and unavailable states | **PASS** — primary wallet `wal_fe93…`, `₹ 0.00`, 20 ledger accounts, three books, no create action |
| 390 swing shows Dashboard tabs | `portfolios/swing` matched no nav id and `workspaceForPage()` fell back to Dashboard | Portfolio section aliases; the Portfolio workspace is used for every `portfolios` route | **PASS** — Portfolio tabs with Swing Trading active; breadcrumb "Swing Trading Portfolio" |
| Table scroll not shown | No screenshot had a visible table | Wallet "Portfolio books" table measured and captured | **PASS** — 6-column table, container 358/680, document stays 390 |

### 10.2 New screenshots

`tmp/wallet_portfolio_mobile_remediation_2026-12-11/`:

- `wallet-390x844.png` — PASS.
- `portfolios-short-390x844.png` — PASS.
- `portfolios-swing-390x844.png` — PASS.
- `portfolios-long-390x844.png` — PASS.
- `wallet-table-scrolled-390x844.png` — contained horizontal scroll.
- Measurements: `capture-390x844-summary.json`.

### 10.3 Table-scroll measurements

| Metric | Value |
|---|---|
| Viewport | 390×844 |
| Document `scrollWidth` before / after scroll | 390 / 390 |
| Table container client / scroll width | 358 / 680 |
| `overflow-x` | `auto` |
| `scrollLeft` start → end | 0 → 322 |
| First column reachable at start | BOOK at x=16 |
| Last column reachable at end | STATE at 285–374, container right edge 374 |

### 10.4 Regression

- All 7 Node frontend test files: **170 passed, 0 failed**.
- `tsc -p tsconfig.app.json --noEmit`: **exit 0**.
- `git diff --check`: **exit 0**.
- Live financial tables before/after capture: **18 unchanged**, 21 wallets and
  54 ledger entries identical.
- Python suites and the frontend build were not rerun; no Python source changed
  and the build would overwrite the live `web/dist`.

### 10.5 Revised status of §2

| Area | Was | Now |
|---|---|---|
| 390 px visual acceptance | FAIL | **PASS on the live host, 2026-12-12 — see §11** |
| Table containment | NOT VERIFIED | **PASS** |
| Overall closure | NOT CLOSED — PARTIAL | **Still not closed** — the operator must accept the new screenshots and the real session is still blocked |

The first capture used a controlled API on a consistent copy of the live
database run on the same source tree. The copy matched the live database for all
18 financial tables, 21 wallets and 54 ledger entries, and the live database was
verified unchanged after that capture.

After an operator request, the live frontend on 127.0.0.1:5175 was restarted and
the five screenshots were recaptured from the live host on 127.0.0.1:8035. The
live proxy exchange returned 200, every page reported a 390-wide document, and
the live database was unchanged across the capture (18 tables, 21 wallets, 54
ledger entries). Both live processes then exited at about 01:29, and a recapture
that ran at that moment overwrote the five live PNGs with browser error pages
(kept in `live/failed-after-review/`). The PASS was seen and is recorded in the
remediation report; the live PNG set must be captured again after the operator
starts the stack. The running host
accepts the `.env` admin token, not the value in `.runtime/admin-token`; the
restarted frontend uses the accepted value in its process environment only.
No token value is recorded.

## 11. Addendum — final live visual acceptance (2026-12-12)

This is the final live campaign. It supersedes §10.2/§10.3 as current evidence
and keeps all earlier findings.

Both services had stopped before this campaign (no listener on 8035 or 5175,
health checks `000`). They were started once each with their existing
configuration:

| Service | PID | Configuration | Health |
|---|---|---|---|
| API 8035 | 13580 | `.runtime/nvm-final/launcher.py`, `PYTHONPATH=src`, data dir `.runtime/nvm-final/data` | ok, instance `9a6a29ad…` |
| Vite 5175 | 17440 | `--host 127.0.0.1 --port 5175 --strictPort`, origin `http://127.0.0.1:8035` | 200; proxy exchange 200 |

No configuration, database path or credential changed. The autonomous host was
not started or stopped. No second instance started. The dirty worktree (218
entries, branch `feature/novamarket`, HEAD `f742379`) is preserved.

New evidence: `tmp/wallet_portfolio_final_live_acceptance_2026-12-12/` with the
five screenshots, `*-full.png` copies, `capture-390.log`,
`capture-390x844-summary.json`, `console-network.json`, `health-8035.json`,
`market-status.json`, `finance-before.json`, `finance-after.json`,
`ledger-balance.json` and `acceptance.json`. Every image was opened directly.

| Acceptance area | Verdict |
|---|---|
| Wallet overview | **PASS** — “Primary wallet”, 20 ledger accounts, ₹0.00, `wal_fe93…`, three books, no create action |
| Day Trading | **PASS** — short-term book, ₹0.00, -100.00%, correct tab |
| Swing Trading | **PASS** — Swing book, ₹10,00,000.00, Portfolio tabs, `#/portfolios/swing` |
| Long-Term | **PASS** — long term book, ₹20,000.00, correct tab |
| Horizontal table scrolling | **PASS** — 358/680 container, scroll 0→322, last column inside the card, page 390 wide |
| Frontend tests | **PASS** — 171 passed |
| TypeScript | **PASS** — exit 0 |
| Financial integrity | **PASS** — 18 tables unchanged, 21 wallets identical, 54 ledger entries, signed sum 0 |
| Overall visual acceptance | **PASS** |

Notes:

- The ready state was observed live. Loading, unavailable and stale-refresh
  states were not triggered live; that needs a failing API. They are covered by
  the state tests and the review in the remediation report §12.
- Console and network: zero HTTP responses at 400 or above, zero failed
  requests.
- No mutation API was called. No transaction, transfer, capital movement,
  decision, order, fill or position was created, and no portfolio was funded or
  closed.
- The earlier §10.3 loss of the first live PNG set stays recorded. This campaign
  provides a new live set and does not overwrite the first-pass evidence.

Overall closure is still not declared: the real-session acceptance remains
blocked by the missing NSE/BSE authorization and the closed market.

## Evidence

Screenshots:

- `tmp/wallet_portfolio_final_acceptance_2026-12-10/ui/wallet-390x844.png`
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/ui/portfolios-short-390x844.png`
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/ui/portfolios-swing-390x844.png`
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/ui/portfolios-long-390x844.png`
- Corresponding `*-full.png` files for chart inspection.

Read-only checks:

- `tmp/wallet_portfolio_final_acceptance_2026-12-10/final-tests.log` — prior
  Python result: 207 passed, 375 subtests passed.
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/final-node-tests-readonly.log`
  — rerun: 18 passed, exit 0.
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/final-mypy-readonly.log`
  — rerun: exit 0.
- `tmp/wallet_portfolio_final_acceptance_2026-12-10/finance-after.json` —
  financial baseline for the comparison.
- `git diff --check` — exit 0.
