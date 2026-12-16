# NovaMarket — operator acceptance closure

Date: **2026-12-05**  
Branch: `feature/novamarket` at `f742379` (uncommitted working tree)  
Runtime: isolated API `127.0.0.1:8035`, Vite `127.0.0.1:5174` (2026-12-05 run;
the acceptance UI for 2026-12-06 is **5175** — see Addendum), store
`.runtime/nvm-final/data`  
Mode: **simulated paper trading only**; no broker, no real money, no cash moved.

**Final verdict: CONDITIONALLY ACCEPTED.** The engineering closure passes. Two
mandatory operator/session gates remain open: a live browser manual paper fill
during an actual NSE/BSE session, and explicit operator approval of the wallet
classifications and per-book allocation.

## 1. Wallet classification decision sheet

A read-only generator now produces the evidence-backed operator sheet:

- `docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`
- `docs/evidence/novamarket_wallet/classification/wallet-classification.json`
- Tool: `scripts/wallet_classification_report.py` (SQLite `mode=ro` +
  `PRAGMA query_only=ON`; no write statement).

The ledger reconciles: **18 wallets** (17 non-system + 1 issuance), **21
transactions**, **42 entries**, signed sum **INR 0.00**. Every wallet balance
equals its own ledger sum; every transaction sums to zero.

### 1.1 The eight books

| # | Portfolio | Name | Cash | Invested | Total | Classification |
|---:|---|---|---:|---:|---:|---|
| 1 | `pf_769a851683bb48ff494a` | Core short-term book | 20,000.00 | 0.00 | 20,000.00 | **OPERATOR_PAPER_CAPITAL** |
| 2 | `pf_ea97744c11f62f833a27` | Acceptance book | 20,000.00 | 0.00 | 20,000.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 3 | `pf_f31d9ae6928598ab66ac` | Acceptance book | 20,000.00 | 0.00 | 20,000.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 4 | `pf_ccc0cebaba1a2a1b0d24` | Acceptance book | 20,000.00 | 0.00 | 20,000.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 5 | `pf_bb52b018cfa98070a8f0` | Acceptance book | 20,000.00 | 0.00 | 20,000.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 6 | `pf_62653c668cad904846d4` | Acceptance book | 20,000.00 | 0.00 | 20,000.00 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 7 | `pf_31198029410129e5f227` | Acceptance book | 17,998.32 | 2,000.90 | 19,999.22 | **ACCEPTANCE_FIXTURE_UNCLASSIFIED** |
| 8 | `pf_dfd5930e0cf2f0b3d67b` | Swing | 1,000,000.00 | 0.00 | 1,000,000.00 | **PAPER_CLEARING_ALLOCATION_AUTHORITY_UNCONFIRMED** |

Portfolio cash is **INR 1,137,998.32**; invested at the last stored price is
**INR 2,000.90**; total is **INR 1,139,999.22**. The only change versus initial
capital is the `XNSE:ACCEPT` book: **−INR 0.78**, a mark-to-market on the stale
synthetic position.

The sheet's §2.2 shows **available vs reserved capital**: all eight books have
INR 0.00 active NM-10 cash reservations, so engine-available cash equals book
cash (INR 1,137,998.32). That is availability inside each book, not a withdrawal
right: only the Core book's INR 20,000 is verified operator paper capital. §2.3
proposes `RETAIN_IN_CURRENT_BOOK` for Core, `NO_ALLOCATION_UNTIL_CLASSIFIED` for
the six acceptance books, and `HOLD_IN_CURRENT_BOOK_PENDING_AUTHORITY` for Swing;
**every proposal is `applied=false`**.

### 1.2 Verified facts

- The Core book was funded **INR 20,000** from the `operator` wallet, whose
  history records a INR 50,000 desk deposit, the book funding, and a INR 30,000
  residual withdrawal. It is operator paper capital, not real cash.
- The six `Acceptance book` portfolios were created in a rapid sequence on
  2026-11-04; each is funded INR 20,000 from a wallet owned by `acceptance`.
- Each acceptance funding wallet received a INR 50,000 deposit with **no
  description, reference or idempotency key**, funded one INR 20,000 book, and
  retains INR 30,000. Six wallets × INR 30,000 = **INR 180,000**.
- The `pfw_market_clearing` wallet's only deposit is recorded as **“NM-10 paper
  market-maker liquidity”** for INR 1,000,000,000; it holds
  **INR 999,002,001.68** after transferring INR 1,000,000 to Swing and receiving
  INR 2,001.68 from the ACCEPT fill. It is simulated fill liquidity, not trader
  cash.
- The Swing book was funded INR 1,000,000 from clearing with the portfolio
  reference and description “fund Swing”.
- The `XNSE:ACCEPT` position is 14.9589 units at average cost INR 133.81, last
  priced INR 133.76 on 2026-11-20 (15 days old); market value INR 2,000.90
  against a INR 2,001.68 cost basis, so the book is −INR 0.78 versus its INR
  20,000 initial capital. The instrument's provider mapping is
  `{"fixture": "ACCEPT"}`, so it is a synthetic acceptance instrument.

### 1.3 What is explicitly unclassified

| Code | Amount (INR) | Why it is not spendable |
|---|---:|---|
| `ACCEPTANCE_BOOK_CASH` | 117,998.32 | Six books named Acceptance book; ownership and purpose are not established by an operator record. |
| `ACCEPTANCE_FUNDING_RESIDUAL` | 180,000.00 | Six acceptance wallets with unrecorded deposit sources. |
| `FIXTURE_POSITION_VALUE` | 2,000.90 | Stale synthetic `XNSE:ACCEPT` position; not a market-realizable price. |
| `CLEARING_ALLOCATION_TO_SWING` | 1,000,000.00 | Transfer is recorded; operator authority for the allocation is not. |

These amounts are deliberately **not summed into an available-cash figure**. The
issuance account is −INR 1,000,320,000.00, exactly the negative of all non-system
balances, which is the ledger's zero-sum design.

The sheet labels inference as inference: the acceptance books are **likely**
fixtures, but “likely” is not an approval and no allocation is applied.

## 2. Operator decisions still required

The generated sheet contains **16 unapproved decision rows**. Its §2.2 also
records available-versus-reserved capital and its §2.3 records a proposed
disposition per book; neither section applies anything:

1. Six rows: confirm the six `Acceptance book` portfolios as test fixtures and
   state whether to archive them and where their cash goes.
2. Six rows: confirm each `acceptance` funding wallet as a fixture and approve
   its disposition (closing requires a zero balance, so a paper transfer or
   withdrawal must be approved first).
3. One row: confirm the Core short-term book remains operator paper capital.
4. One row: approve or reject the INR 1,000,000 clearing-to-Swing allocation.
5. One row: confirm `pfw_market_clearing` remains system-only paper liquidity.
6. One row: confirm `XNSE:ACCEPT` is synthetic and decide the stale fixture
   position's disposition without forcing a sale.

Each row needs an operator name, role, date/time, scope and authorization
reference. No row has been approved. **Live cash consolidation remains BLOCKED.**
A general “clean up the wallets” instruction is not a per-book allocation.

## 3. Live session verification

The preflight ran on **Saturday 2026-12-05**:

```bash
PYTHONPATH=src python scripts/open_session_preflight.py \
  --output docs/evidence/novamarket_paper_trading/preflight-2026-12-05.json
```

Result: **`READY_MARKET_CLOSED`**, exit 0 — **13 PASS, 2 WARN, 0 FAIL, 0
blocking**.

Verified:

- API health `ok`; NovaMarket running/enabled/operational.
- Execution **paper-only**: `paper_only=true`, `live_trading=false`,
  `broker_connected=false`.
- All 8 portfolios `is_simulated=true`, `executes_orders=false`.
- Market-data store `ok`, 4,815 instruments, 3,920 observations, 37,906 bars.
- Yahoo provider 1/1 enabled provider healthy on a live probe.
- Wallet reconciliation `ok`, ledger sum INR 0.00.
- Risk policies loaded (`short_term`, `medium_term`, `long_term`, `aggregate`);
  no active overrides.
- Audit 5,000 records, 0 write failures, `degraded=false`.
- Both NSE instruments return from the manual instrument search.

Warnings, both expected/real:

- **Session closed**: `market_state=weekend`; last completed session
  2026-12-04. Manual paper orders require an open session.
- **AARTIIND quote stale**: stored quote 443.3 from 2026-11-05T09:59:56Z, while
  the manual instrument reference is 445.80 from the 2026-12-02 daily bar. It is
  not a fillable current quote and must be re-checked Monday.

`--require-open` was tested and correctly returned exit 1 with
`blocking=["session.state"]`. No order was previewed, confirmed or submitted.

## 4. Paper-trading browser E2E results

**Not performed in this closure.** NSE/BSE was closed on 2026-12-05, so a live
browser manual fill/cancel/portfolio observation could not be made legitimately.

What is evidenced instead:

- The preserved closed-market browser attempt returned HTTP **422
  `EXCHANGE_CLOSED`** with no order, fill, reservation or ledger mutation.
- The automated manual lifecycle test drives the real `ManualTradingService`
  through preview, confirmation/fingerprint, NM-08 risk, the real
  `ExecutionEngine`, cash reservation, simulated fill, portfolio position and
  double-entry ledger. A confirmed BUY fills once; an identical replay returns
  the same order with no second fill.
- The manual/execution/portfolio suite is **108 passed** (final run 2026-12-05).

The live browser fill is therefore **PENDING**, not passed. The preflight and
runbook are ready for the next actual session.

## 5. Order, fill and cancellation evidence

- Existing store: **1 order, 1 fill**, both **autonomous**, not manual:
  `ord_46536bb02776c7dc7d460017`, `fill_186536a047ac79d8bdf7fcd9`,
  `XNSE:ACCEPT`, 14.9589 units at INR 133.76, gross INR 2,000.90, fees
  INR 0.78. It is not presented as manual acceptance evidence.
- New orders/fills/cancellations in this closure: **0**.
- Automated coverage includes a filled manual order, duplicate replay,
  rejected proposal, stale data, limit/stop waiting, partial fill,
  cancellation/reservation release, expiry, reconciliation and restart recovery
  of an in-flight fill.
- A live manual fill and a live pending-order cancellation remain unverified
  until the next open session.

No fill was forced, no market price was fabricated, and no test order was
submitted to make the report look complete.

## 6. Portfolio and wallet reconciliation

- 18 wallets (including issuance), 21 transactions, 42 ledger entries.
- Ledger-wide signed sum **INR 0.00**; every wallet balance equals its own ledger
  sum; every transaction balances; no duplicate fill ids.
- API `/market/wallet/status` last reconciliation: `ok=true`,
  `integrity_status=ok`, `wallets_checked=18`, `ledger_sum=0.00`,
  `difference=0.00`.
- Portfolio cash **INR 1,137,998.32** + invested **INR 2,000.90** = total
  **INR 1,139,999.22**; realized P&L 0.00; one stale position disclosed.
- Non-system wallets total **INR 1,000,320,000.00**, of which
  **INR 999,182,001.68** is external to portfolio books (clearing plus
  acceptance residuals) and **INR 1,137,998.32** is book cash. The issuance
  wallet is **−INR 1,000,320,000.00**.
- The classification/preflight/evaluation tools opened the store read-only. The
  counts and ledger sum were unchanged after all runs (18/21/42, 0 paise), and
  the API's own reconciliation remains `ok`.

## 7. Forecast evaluation status

**PENDING for all three persisted forecasts.** No realized outcome is claimed.

Exact persisted records (target read from each row):

| Forecast | Instrument | Model | Target (UTC) | Status |
|---|---|---|---|---|
| `gbf_c741c58f7860dc591a12` | `XNSE:RELIANCE` | XGBoost | **2026-12-11T10:00:00Z** | `PENDING_TARGET_NOT_REACHED` |
| `gbf_46fd7a5022c1c8ed55f6` | `XNSE:AARTIIND` | LightGBM | **2026-12-11T10:00:00Z** | `PENDING_TARGET_NOT_REACHED` |
| `gbf_837dfd53ccbba85cbb05` | `XNSE:AARTIIND` | LightGBM | **2026-12-11T10:00:00Z** | `PENDING_TARGET_NOT_REACHED` |

Correction: an earlier note assumed a **2026-12-09** target. The persisted
records say **2026-12-11**; the evaluation procedure now resolves the target from
the record and rejects a mismatch. Do not evaluate before 2026-12-11T10:00Z.

The evaluator selects only the completed daily bar whose session date in
`Asia/Kolkata` equals the target date; it never substitutes a later bar, never
uses a partial bar, and reports `MISSING_OBSERVATION` instead of a fabricated
outcome. It was exercised on a past-dated record to prove the `EVALUATED` path.

Both models remain **research-only / not promoted**:

| Instrument | Test MAE | Best baseline MAE | Direction | 80% coverage | Gate |
|---|---:|---:|---:|---:|---|
| RELIANCE XGBoost | 52.8895 | 33.4842 (ARIMA) | 7.41% | 29.63% | fail / provisional |
| AARTIIND LightGBM | 26.0995 | 20.3636 (ARIMA) | 0.00% | 46.43% | fail / provisional |

A single live outcome cannot promote a model. No forecast carries trading
authority.

## 8. Regression and build results

New closure tooling:

| Check | Result |
|---|---|
| `ruff check` on all three new scripts | **clean** |
| `mypy` on all three new scripts | **clean** |
| `scripts/wallet_classification_report.py` real-store run | exit 0, integrity ok |
| `scripts/open_session_preflight.py` real-API run | exit 0, `READY_MARKET_CLOSED` |
| `scripts/open_session_preflight.py --require-open` | exit 1, session blocked (expected) |
| `scripts/evaluate_persisted_forecasts.py` real-store run | exit 0, 3 PENDING |
| `cd web && npm run build` | **passed, 11.46 s**, existing chunk-size warning |

No application code was changed in this closure, so the final focused suites from
2026-12-05 remain the latest evidence for the unchanged runtime:

| Suite | Result |
|---|---|
| Prediction suite (8 files) | **279 passed, 49 warnings, 49 subtests**, 217.23 s |
| Manual/execution/portfolio (`test_novamarket_universe`, `test_novamarket_execution`, `test_novamarket_portfolio`) | **108 passed, 43 warnings**, 43.63 s |
| Wallet + wallet migration | **83 passed, 22 subtests**, 62.83 s |
| API (`test_novamarket_api`) | **66 passed, 385 warnings, 351 subtests**, 323.65 s |
| Market data | **62 passed, 2 skipped, 7 subtests**, 93.75 s |
| Audit | **28 passed, 4 subtests** |

The full repository-wide suite was **not** rerun; this closure changed only
scripts, docs and evidence, and the focused suites above cover the changed
surfaces. No test was skipped or weakened.

## 9. Files changed

New tools:

- `scripts/wallet_classification_report.py`
- `scripts/open_session_preflight.py`
- `scripts/evaluate_persisted_forecasts.py`

New canonical documents:

- `docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`
- `docs/NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`
- `docs/NOVAMARKET_FORECAST_EVALUATION_PROCEDURE.md`
- `docs/NOVAMARKET_OPERATOR_ACCEPTANCE_CLOSURE.md` (this report)

New evidence:

- `docs/evidence/novamarket_wallet/classification/wallet-classification.json`
- `docs/evidence/novamarket_wallet/classification/README.md`
- `docs/evidence/novamarket_paper_trading/preflight-2026-12-05.json`
- `docs/evidence/novamarket_predictions/forecast-evaluation-2026-12-05.json`
- `docs/NOVAMARKET_FORECAST_EVALUATION.md` (generated status report)

Updated documents:

- `docs/STATUS.md`
- `docs/DEVELOPMENT_LOG.md` (uncommitted closure entry)
- `docs/NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md` (§19)
- `docs/NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md` (§13)
- `docs/NOVAMARKET_PRODUCT_WIDE_BUG_REGISTER.md` (Dec 9 → Dec 11 correction)
- `docs/evidence/novamarket_wallet/README.md`
- `docs/evidence/novamarket_paper_trading/README.md`
- `docs/evidence/novamarket_predictions/README.md`

No application source, test, dependency or configuration file was changed in
this closure. All of the above are uncommitted working-tree changes.

## 10. Evidence locations

- Wallet classification: `docs/evidence/novamarket_wallet/classification/`
  (JSON) and `docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md`.
- Wallet ledger/reconciliation: `docs/evidence/novamarket_wallet/reconciliation.json`.
- Wallet migration verification: `docs/evidence/novamarket_wallet/migration-verification.json`.
- Paper-trading preflight: `docs/evidence/novamarket_paper_trading/preflight-2026-12-05.json`.
- Closed-market refusal: `docs/evidence/novamarket_paper_trading/manual-closed-market-refusal.png`
  and `manual-closed-market.json`.
- Manual lifecycle: `docs/evidence/novamarket_paper_trading/README.md` plus the
  real-store integration tests.
- Forecasts: `docs/evidence/novamarket_predictions/forecast-evaluation-2026-12-05.json`,
  `persisted-forecasts.json`, `model-training-summary.json`, and
  `docs/NOVAMARKET_FORECAST_EVALUATION.md`.
- SMTP (preserved, no new email): `docs/evidence/novamarket-smtp-2026-12-04/`.

## 11. Remaining limitations

1. **Live browser fill/cancel**: requires an actual open NSE/BSE session. The
   engineering path and the closed-market refusal are verified; the live browser
   observation is not.
2. **Wallet classification/allocation**: 16 decision rows are unapproved. The
   acceptance books and their funding wallets are explicitly **UNCLASSIFIED**;
   the Swing clearing allocation's authority is unconfirmed. No cash moved.
3. **Models**: both fail the promotion gate and remain research-only. The live
   five-day outcomes are PENDING until 2026-12-11 (and a completed bar exists).
4. **Data staleness**: the AARTIIND quote is from 2026-11-05; the `XNSE:ACCEPT`
   position is marked at 2026-11-20. Neither is treated as a current price.
5. **Verification scope**: the full repository-wide test suite was not rerun in
   this closure; focused suites plus the production build are the evidence. The
   app was not clicked through in a browser in this closure, and no screenshot
   was captured.
6. **Paper only**: every balance in this report is simulated ledger money. No
   real-money order, broker connection, transfer or consolidation exists.

## 12. Git and service preservation status

- Branch `feature/novamarket`, HEAD `f742379`.
- **0 staged files**; no commit, push, reset, clean, stash, revert or deploy.
- All pre-existing uncommitted work is preserved; the new files are untracked or
  documentation modifications only.
- Services preserved without restart:
  - API `127.0.0.1:8035` — PID **11672**
  - Vite `127.0.0.1:5174` — PID **6356**
  - Other session API `127.0.0.1:8022` — PID **5188**
  - Other session UI `127.0.0.1:5173` — PID **19972**
- No service was stopped, and no port was rebound. The read-only tools did not
  write to the store; the wallet counts and ledger sum were unchanged after all
  runs.

## 13. Final acceptance verdict

**CONDITIONALLY ACCEPTED.**

The engineering criteria pass with real persisted data:

- prediction generation, persistence and the historical API/UI path;
- the automated manual paper-trading lifecycle through the real risk, execution,
  portfolio and ledger stores;
- wallet reconciliation with a zero-sum ledger and no mismatch;
- audit durability and restart recovery;
- the read-only preflight, classification sheet and forecast evaluator.

The verdict is not **FULLY ACCEPTED** because:

1. A live browser manual fill/cancel/portfolio update has not been observed
   during an open NSE/BSE session. The 2026-12-05 attempt was correctly refused
   with `EXCHANGE_CLOSED`; the Monday session is the next legitimate window.
2. The operator has not approved the wallet classifications or per-book
   allocations. Six acceptance books, six acceptance funding wallets, the Swing
   clearing allocation and the synthetic position remain unclassified/unconfirmed.
3. The models fail their promotion gate and have no matured live outcome; they
   are research-only.
4. The five-day forecast target is 2026-12-11, so the evaluation is legitimately
   PENDING. No outcome was fabricated.

None of these is an unresolved critical/high engineering defect, and none is a
reason to weaken a control. They are external/session and operator gates. Closing
them — a real open-session browser run and a signed per-book decision — would
move the verdict to **FULLY ACCEPTED**. Until then, this report does not claim it.

## Addendum — 2026-12-06 next-session preparation

This addendum does not change the 13 numbered sections or the verdict.

- **Official calendar:** NSE circular 172/2025 (`NSE/CMTR/71775`) and BSE's
official 2026 equity list both show **Monday 2026-12-07** as a scheduled trading
day with no holiday. Continuous session **09:15–15:30 IST**; recommended
execution window **09:20–15:10 IST**. Scheduled is not open; the live state was
still `weekend` during this Sunday preparation.
- **Preflight:** `READY_MARKET_CLOSED`, **18 PASS / 3 WARN / 0 FAIL**, execution
readiness **`BLOCKED_PENDING_OPERATOR_APPROVAL`**. The three warnings are the
closed session, the 16 unapproved wallet decisions and the missing per-order
approval. `--require-open` correctly returns `BLOCKED` with `session.state` and
`operator.approval`.
- **Freshness:** RELIANCE is **1,341.60** at 2026-12-04T09:58:41Z
(`closed_market`). AARTIIND was refreshed through the authorised Yahoo path from
the stale **443.30** (2026-11-05) to **449.00** at 2026-12-04T09:59:59Z. The
synthetic ACCEPT position remains stale (sheet 133.76/2026-11-20; a live holdings
read re-marked it to 133.72 on 2026-12-06). Neither is a live Monday price.
- **Scenario:** Core book `pf_769a851683bb48ff494a`, BUY 1 `XNSE:RELIANCE` market,
preview fingerprint **`prev_d23e7f0c2297feaa36f4`**, maximum notional
**INR 1,500.00**, estimated fees 0.52 and cash after ~18,657.88 at the reference.
The cancellation scenario is a separate limit BUY 1 at **1,274.50**.
- **Approvals:** Core retention is still `approved=false`; all **16/16** wallet
decisions are unapproved and every proposal is `applied=false`;
`operator-approval.json` is absent. No cash moved, no consolidation was applied,
and no order was previewed, submitted or cancelled.
- **Market data:** the authorised refresh inserted **1 quote and 4 bars**, with 0
provider failures. Financial counts are unchanged: 18 wallets, 21 transactions,
42 ledger entries, 1 order, 1 fill, ledger sum 0.00.
- **Checks:** `ruff` and `mypy` are clean on the preflight; the manual fill and
idempotent-replay tests are **2 passed**. The per-order gate was exercised with
a temporary fully matching file (`READY_FOR_OPEN_SESSION`, 19 PASS/2 WARN) and
with mismatched/over-cap/forbidden-action files (`BLOCKED`); no approval file
remains.
- **Services:** the prior isolated 8035/5174 processes were no longer listening
after the host restart. This preparation started the isolated API on 8035 and a
correctly proxied acceptance Vite on **5175**
(`NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035`) against the same store. The older
5174 instance still targets the default 8011 and is **not evidence-valid**; it
was left untouched. The existing 8022 and 8003 processes were untouched and no
process was terminated.
- **Verdict:** **CONDITIONALLY ACCEPTED, unchanged.** The runbook, exact approval
statement, browser evidence procedure and cancellation scenario are in
`docs/NOVAMARKET_OPEN_SESSION_PREFLIGHT.md`.
