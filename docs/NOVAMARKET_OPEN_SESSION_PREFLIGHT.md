# NovaMarket — open-session paper-trading preflight and runbook

Prepared: **2026-12-06** (Sunday; NSE/BSE closed)  
Next scheduled session: **Monday 2026-12-07**, continuous session **09:15–15:30 IST**  
Environment: isolated API `http://127.0.0.1:8035`, Vite `http://127.0.0.1:5175`,
store `.runtime/nvm-final/data`. Ports 8022 and 5173 belong to other sessions and
are not touched.  
Mode: **paper only**; `paper_only=true`, `live_trading=false`,
`broker_connected=false`.

**Verdict of this preparation: PREFLIGHT PASS FOR THE NEXT SESSION; ORDER
EXECUTION BLOCKED PENDING OPERATOR APPROVAL.**

The official calendars list 2026-12-07 as a scheduled trading day. The
application currently reports `weekend`/closed. No order was previewed,
confirmed, submitted or cancelled. No cash, wallet, order, fill, reservation or
ledger row was written.

### 0. This runbook is now a fallback, not the daily trigger

The authoritative host performs the normal premarket workflow automatically through `Campaign` and the existing `SessionOrchestrator` / `HostPipeline`. It wakes at **09:00 IST** on a calendar-verified trading day, classifies the exchange, refreshes the configured universe through the existing NM-02 provider path, runs fail-closed C7 readiness, and prepares NM-09/NM-08 proposals for operator review. Activation remains at **09:30 IST** and still requires a valid recurring authorization, runtime lease and market-open observation. Close is at **15:30 IST**; reconciliation and the bounded end-of-day ingest follow.

The automated result is one of `READY`, `READY_WITH_WARNINGS`, `MARKET_CLOSED`, `WAITING_FOR_DATA`, `BLOCKED` or `FAILED`. It is visible on the Service page's **Autonomous preparation** card and in the exchange `preparation` payload. A warning is never shown as a pass, and the card labels the evidence **automated**, never **operator-approved**. Preparation submits no orders and does not create an approval.

The manual command in §2 remains useful for an independent operator check, a forced diagnostic, or when the host is intentionally stopped. Do not run it merely because the clock passed 09:00 if the host is already preparing the session; inspect the Service page first.

## 1. Official exchange calendar — 2026-12-07

| Item | Result |
|---|---|
| Date | **Monday, 2026-12-07** |
| NSE equity calendar | **No holiday listed.** NSE circular **172/2025** (`NSE/CMTR/71775`, published 2025-12-12) lists 15 weekday holidays in 2026; the last is **25 December** (Christmas). |
| BSE equity calendar | **No holiday listed.** BSE's official 2026 equity/equity-derivative list contains 16 weekday holidays (including 15-Jan-2026 MCGM election day); **25 December** is the only December holiday. |
| Result | **`SCHEDULED_TRADING_DAY`** |
| Market hours (IST) | Pre-open **09:00–09:15**; continuous **09:15–15:30**; closing session **15:40–16:00**. BSE regular equity hours align at 09:15–15:30. |
| Recommended execution window | **09:20–15:10 IST** — after the opening auction settles, and before the closing session. |

Sources:

- NSE: <https://nsearchives.nseindia.com/content/circulars/CMTR71775.pdf>
- BSE: <https://www.bseindia.com/static/markets/marketinfo/listholi>
- NSE market timings: <https://www.nseindia.com/market-data/market-timings>

**Scheduled is not open.** The exchange can issue a separate closure or special
session circular. The live gate must independently report `market_state=open`
with fresh or delayed quotes before any preview. See
`docs/evidence/novamarket_paper_trading/exchange-calendar-2026-12-07.json`.

## 2. Preflight result — 2026-12-06

Command:

```bash
PYTHONPATH=src python scripts/open_session_preflight.py \
  --session-date 2026-12-07 \
  --reconcile \
  --output docs/evidence/novamarket_paper_trading/preflight-2026-12-06.json
```

Result: **`READY_MARKET_CLOSED`**, exit 0 — **18 PASS, 3 WARN, 0 FAIL, 0
blocking**.

Execution readiness: **`BLOCKED_PENDING_OPERATOR_APPROVAL`**. The market-data,
paper-mode, risk, ledger, audit and calendar gates pass. The order itself is not
authorised.

| Check | Status | Evidence |
|---|---|---|
| API health | PASS | `/health` `status=ok` |
| NovaMarket lifecycle | PASS | running, enabled, operational, mode `observe` |
| Paper-only execution | PASS | `paper_only=true`, `live_trading=false`, `broker_connected=false`, 1 existing order |
| Portfolios simulated | PASS | 8/8 `is_simulated=true`, `executes_orders=false` |
| Market-data store | PASS | 4,815 instruments, 3,921 observations, 37,910 bars, append-only |
| Provider health | PASS | 1/1 enabled provider healthy (`yahoo`, live probe) |
| Fee schedule | PASS | `nm10-exec-v1`, simulated Indian cash-equity schedule |
| Wallet ledger | PASS | 17 non-system wallets, 21 transactions, 42 entries, ledger sum 0.00, difference 0.00 |
| Risk policies | PASS | `nm08-risk-1.0`; short/medium/long/aggregate loaded; 0 overrides |
| Audit log | PASS | 5,000 records, 0 write failures, `degraded=false` |
| Instrument `XNSE:RELIANCE` | PASS | manual search returns NSE RELIANCE |
| Instrument `XNSE:AARTIIND` | PASS | manual search returns NSE AARTIIND |
| Quote `XNSE:RELIANCE` | PASS | 1,341.60 INR, observed 2026-12-04T09:58:41Z, `closed_market`, usable |
| Quote `XNSE:AARTIIND` | PASS | 449.00 INR, observed 2026-12-04T09:59:59Z, `closed_market`, refreshed from stale |
| NSE/BSE calendar | PASS | 2026-12-07 is a `SCHEDULED_TRADING_DAY`: NSE circular 172/2025 and BSE's 2026 equity list show no holiday; continuous 09:15–15:30 IST |
| NSE/BSE live session | **WARN** | `market_state=weekend`; no live session at preparation time |
| ACCEPT synthetic mark | PASS | fixture-priced, stale 2026-11-20, `ACCEPTANCE_FIXTURE_UNCLASSIFIED` |
| Wallet classifications | **WARN** | 16 decision rows, **16 unapproved**, proposals applied: none |
| Core book classification | PASS | `OPERATOR_PAPER_CAPITAL`; retention decision **not** approved |
| Per-order approval | **WARN** | no `operator-approval.json`; preview/submit blocked |

The three warnings are deliberate: the market is closed now, the 16 wallet
decisions remain unsigned, and the one-order approval has not been given. They
are not hidden or converted to PASS.

### 2.1 Fail-closed proof

The same gate was run with `--require-open`:

```bash
PYTHONPATH=src python scripts/open_session_preflight.py \
  --session-date 2026-12-07 --reconcile --require-open \
  --output docs/evidence/novamarket_paper_trading/preflight-2026-12-06-require-open.json
```

Result: **`BLOCKED`**, exit 1 — 18 PASS, **2 FAIL**, 1 WARN.  
Blocking checks: **`session.state`** (weekend) and **`operator.approval`**
(no signed approval). This is the intended behavior, not a defect.

Positive-path check: a temporary local approval matching every field (portfolio,
instrument, side, quantity, type, fingerprint, session, cap, actions, Core
retention, operator role and ISO timestamp) returned **`READY_FOR_OPEN_SESSION`**
(19 PASS, 2 WARN). A mismatched/over-cap/forbidden-action file was rejected with
the exact reasons. Both temporary files were deleted; no approval file remains.

### 2.2 Safety boundary

- The preflight uses **GET** requests and one **non-mutating** control call,
  `POST /market/wallet/reconcile`. The wallet store's `reconcile()` docstring
  states that it repairs nothing; it reads every wallet and the zero-sum ledger
  and stores the report in the API process. No ledger row is written.
- Safety counters: **0 orders previewed, 0 orders submitted, 0 ledger rows
  written, 0 risk policies changed, 0 financial mutations**.
- Financial counts before and after the preparation: **18 wallets, 21
  transactions, 42 ledger entries, 1 order, 1 fill, 1 position**. Signed ledger
  sum **0 paise**; no active reservation.
- The only market-data INSERT was the authorised quote refresh in §3. It
  inserted one AARTIIND quote observation and four bars. Starting the API also
  wrote routine audit entries and ran one unavailable ACCEPT ingestion attempt
  (0 quotes, 0 bars). Neither touched money.
- The prior isolated 8035/5174 processes were no longer listening after the host
  restart. This preparation started the isolated API on 8035 and a correctly
  proxied acceptance Vite on **5175**
  (`NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035`) against the same
  `.runtime/nvm-final/data` store. The older 5174 instance was left untouched;
  it still targets the default 8011 and is **not evidence-valid**. Ports 8022,
  8003 and 5173 were left untouched, and no existing process was terminated.

## 3. Data freshness gate

| Item | Observed state | Decision |
|---|---|---|
| `XNSE:RELIANCE` | **1,341.60 INR**, observed **2026-12-04T09:58:41Z**, provider `yahoo`, `closed_market`, usable. It is the last completed session's price, not a live quote. | Usable as a reference, **not** as a Monday live price. Re-check at the open. |
| `XNSE:AARTIIND` | Was stale at **443.30 INR** from **2026-11-05T09:59:56Z**. Refreshed to **449.00 INR**, observed **2026-12-04T09:59:59Z**, quality `valid`, `closed_market`. | Stale condition cleared for the completed session; still not a live Monday quote. |
| `XNSE:ACCEPT` | 14.9589 units, average cost 133.81, last price **133.76** in the 2026-12-05 decision sheet, priced **2026-11-20T09:04Z** (15+ days), `price_is_stale=true`, fixture-priced, classification `ACCEPTANCE_FIXTURE_UNCLASSIFIED`. | **Not a price basis** for the RELIANCE order. No sale, write-off or repricing. |
| Provider health | `yahoo` enabled, healthy on a live probe; `alpha-vantage` and `coingecko` disabled. | PASS |
| Instrument eligibility | Both NSE instruments return from the manual search with exchange, symbol and price. `trading_status` is `unknown` outside a session, so eligibility is not a session-open claim. | PASS |
| Session state | Application `weekend`; official calendar `SCHEDULED_TRADING_DAY` for 2026-12-07. | Both must agree before preview. |

### 3.1 Authorised refresh performed

```http
POST /market/data/ingest
{
  "instrument_ids": ["XNSE:RELIANCE", "XNSE:AARTIIND"],
  "intervals": ["1d"],
  "include_quotes": true,
  "force_quotes": true,
  "trigger": "operator-preflight-2026-12-06"
}
```

Report: **2 requested, 2 succeeded, 0 unavailable, 0 failed; 1 quote inserted
(AARTIIND), 1 quote duplicate (RELIANCE), 4 bars inserted, 492 bar duplicates,
0 rejected, 0 conflicts, 0 provider failures**. This is market data only. No
order, cash or ledger row was created.

### 3.2 ACCEPT mark disclosure

A live `GET /market/portfolios/pf_31198029410129e5f227/holdings` on 2026-12-06
re-marked the synthetic position from **133.76 to 133.72** using the existing
stored fixture bar. That moved the book's invested value from 2,000.90 to
**2,000.30** and its total from 19,999.22 to **19,998.62**. It is a valuation
mark only: **no cash, order, reservation or ledger entry changed**. The
2026-12-05 decision sheet remains the dated snapshot; it is not rewritten to
look current, and the position is not sold or repriced by this preparation.

### 3.3 Gate rule

**Do not preview an order unless all of the following are true:**

1. `market_state=open` from the live application;
2. both quote rows are `fresh` or `delayed` (not `stale`, not
   `closed_market` during the session);
3. the official calendar says `SCHEDULED_TRADING_DAY` for the session date;
4. the preflight has **0 FAIL / 0 blocking**;
5. the signed operator approval matches the exact preview fingerprint and
   session date.

## 4. Proposed acceptance scenario — exact

| Field | Proposed value |
|---|---|
| Portfolio | Core short-term book `pf_769a851683bb48ff494a` |
| Book cash | INR **20,000.00** (verified operator paper capital) |
| Instrument | `XNSE:RELIANCE` (NSE) |
| Side / quantity / type | **BUY 1 / market** |
| Reference used for arithmetic | INR **1,341.60** (2026-12-04 quote) |
| **Preview fingerprint** | **`prev_d23e7f0c2297feaa36f4`** |
| Maximum notional approved | INR **1,500.00** |
| Estimated notional at reference | INR **1,341.60** |
| Estimated fees at reference | **INR 0.52** (brokerage 0.40, exchange 0.04, SEBI 0.00, stamp 0.00, GST 0.08) |
| Net debit at reference | **INR 1,342.12** |
| Cash after a fill at reference, before slippage | **INR 18,657.88** |
| Short-term max position (25%) | INR 5,000.00 |
| Short-term min cash (10%) | INR 2,000.00 |
| Risk envelope precheck | `FITS_CURRENT_LIMITS` (informational only) |

The fingerprint is the app's own rule:

```text
prev_ + sha256("XNSE:RELIANCE|buy|market|1.0000|||pf_769a851683bb48ff494a")[:20]
= prev_d23e7f0c2297feaa36f4
```

It is independent of the price, so it remains the same when the Monday quote
changes. The preview must return exactly this `preview_id`; if it does not, stop
and re-approve.

Slippage is applied by the paper executor. At the previously observed ~0.045%
slippage, a fill near 1,342.20 would make the net debit about **1,342.72** and
cash about **18,657.28**. Do not exceed the **1,500.00** cap. The preview and the
actual fill are authoritative; the table is an estimate, not a promised price.

### 4.1 Paper-only and risk controls

- Execution status: `paper_only=true`, `live_trading=false`,
  `broker_connected=false`; 8/8 portfolios `is_simulated=true`,
  `executes_orders=false`.
- There is no broker adapter in the path. The order becomes an NM-09-style
  proposal, passes NM-08 risk and is filled by the NM-10 paper executor.
- Risk policies `short_term`, `medium_term`, `long_term` and `aggregate` are
  loaded; no override is active.
- The Core book's 20,000.00 supports 1 unit inside the 5,000.00 position limit
  and above the 2,000.00 minimum cash. The live NM-08 decision, not this
  arithmetic, is authoritative.

### 4.2 Duplicate protection and replay

The manual service derives the preview id from the instrument, side, order type,
quantity (4 dp), limit/trigger and portfolio. Submit requires `confirm=true` and
a matching `preview_id`; the idempotency key is the same preview id. Replaying
the identical confirmation returns the same order (`replayed=true`) and never a
second fill. The focused test
`test_repeating_the_confirmed_manual_order_replays_without_a_second_fill` passed
on 2026-12-06 together with the fill test (2 passed).

### 4.3 Expected before/after state

| Surface | Before | After a filled market order | If the order remains open |
|---|---:|---:|---:|
| Core book cash | 20,000.00 | ~18,657.88 at reference; lower with slippage | 20,000.00 debited by the reservation |
| Core book reserved | 0.00 | 0.00 | the exact submit reservation |
| Core positions | 0 | 1.0000 RELIANCE | 0 |
| Orders | 1 | 2 | 2 |
| Fills | 1 | 2 | 1 |
| Wallet transactions | 21 | 23 | 21 |
| Ledger entries | 42 | 46 | 42 |
| Active cash reservations | 0 | 0 | 1 |

Ledger effect of a fill: **two balanced transactions** — gross value and fees —
and **four entries** — book wallet debit / clearing wallet credit for each. The
book wallet is debited by gross + fees; the clearing wallet is credited the same
amounts. No realized P&L is created by a buy. The position is recorded at the
actual fill price; mark-to-market is separate.

## 5. Authorization status — what is still missing

### 5.1 Core book

The Core short-term book is classified **`OPERATOR_PAPER_CAPITAL`** with
`verified_origin`: the funding wallet is owned by `operator`, its history records
a 50,000 desk deposit, the 20,000 book funding and a 30,000 residual withdrawal.
That is a verified recorded origin, **not** a signed retention approval. The
decision row `book:pf_769a851683bb48ff494a` has `approved=false`.

Under this acceptance runbook the Core book must not be used until the operator
signs that retention row. This is one of the two required approvals for the
order.

### 5.2 The 16 wallet decisions

The generated sheet still has **16 unapproved decisions**:

- 6 acceptance books (`pf_ea97744c11f62f833a27`,
  `pf_f31d9ae6928598ab66ac`, `pf_ccc0cebaba1a2a1b0d24`,
  `pf_bb52b018cfa98070a8f0`, `pf_62653c668cad904846d4`,
  `pf_31198029410129e5f227`);
- 6 acceptance funding wallets (`wal_022b4ec…`, `wal_0447b33…`,
  `wal_15d1d28…`, `wal_4db07d4…`, `wal_9a256f1…`, `wal_eee2ced…`);
- Core retention (`book:pf_769a851683bb48ff494a`);
- Swing allocation (`book:pf_dfd5930e0cf2f0b3d67b`);
- clearing liquidity (`wallet:pfw_market_clearing`);
- the synthetic `XNSE:ACCEPT` position.

Every proposed allocation is **`applied=false`**. No balance moved, no book was
archived or re-pointed, and the ACCEPT position was not sold. The 15 decisions
other than Core retention are **not** required to place this one small paper
order; they **are** required before any consolidation, allocation, archive,
sale, or reclassification. Consolidation remains **BLOCKED**.

## 6. Exact operator approval statement

The operator must approve this statement, with the named fields:

> I authorize ONE simulated paper order only: BUY 1 XNSE:RELIANCE, market,
> portfolio `pf_769a851683bb48ff494a` (Core short-term book), preview fingerprint
> `prev_d23e7f0c2297feaa36f4`, maximum notional INR 1,500.00, on the NSE session
> of 2026-12-07. I confirm the Core book remains operator paper capital. Scope:
> preview, submit this one order, observe the fill, and cancel only the
> separately approved limit order. No real money, broker, wallet transfer,
> consolidation, or allocation is authorized.

Record it in `docs/evidence/novamarket_paper_trading/operator-approval.json`
with:

```json
{
  "approved": true,
  "operator": "<name>",
  "operator_role": "<role>",
  "authorized_at": "<ISO-8601 timestamp with timezone>",
  "session_date": "2026-12-07",
  "portfolio_id": "pf_769a851683bb48ff494a",
  "instrument_id": "XNSE:RELIANCE",
  "side": "buy",
  "quantity": 1,
  "order_type": "market",
  "preview_id": "prev_d23e7f0c2297feaa36f4",
  "max_notional": 1500.0,
  "allowed_actions": ["preview", "submit_one_order", "cancel_separate_limit_order"],
  "authorization_reference": "<ticket/email/signature reference>",
  "core_book_retention_confirmed": true
}
```

The template is `operator-approval.template.json`; it is deliberately
`approved=false`. Do not edit the template to look approved. A general
instruction such as “test it” is **not** a per-order approval, and it does not
authorize the Core retention decision.

## 7. Browser evidence collection procedure

Preconditions:

1. The live gate returns **`READY`** with `--require-open` (open session, fresh
   or delayed quotes, calendar PASS, 0 FAIL/0 blocking).
2. `operator-approval.json` exists, validates against
   `prev_d23e7f0c2297feaa36f4`, and is covered by the operator's statement.
3. The API is on 8035 and the acceptance Vite is on **5175**; no other session's
   server is disturbed.

Recommended evidence naming: `YYYYMMDD-HHMM-<step>.json|png` under
`docs/evidence/novamarket_paper_trading/session-2026-12-07/`. Sanitize tokens;
never save an API token or a raw credential in evidence.

| Step | Browser action | API evidence to save | Screenshot |
|---:|---|---|---|
| 0 | Open Manual Trading; record the baseline | `GET /market/portfolios/pf_769a851683bb48ff494a`, `/holdings`, `/market/execution/orders`, `/market/wallet/status`, `/audit` | `00-baseline.png` |
| 1 | NSE, search “RELIANCE”, select the NSE row | `GET /market/manual/instruments?query=RELIANCE&exchange=NSE` | `01-search.png` |
| 2 | Core book, BUY, quantity 1, order type Market | none | `02-ticket.png` |
| 3 | Click **Preview order** | Save the exact preview request body and response; confirm `preview_id`, quote timestamp, estimated value, fees, risk outcome and violations | `03-preview.png` |
| 4 | Tick the confirmation checkbox | Save the displayed confirmation text and the approval reference | `04-confirm.png` |
| 5 | Click **Submit manual paper order** | Save the response: `ok`, `order.order_id`, `order.status`, `fills`, `replayed` | `05-submitted.png` |
| 6 | Inspect the order and fill history | `GET /market/execution/orders/{order_id}`, `/fills`, `/history` | `06-order.png` |
| 7 | Inspect the Core portfolio | `GET /holdings`, `/valuation`; record cash, reserved, position, average cost, market value and P&L | `07-portfolio.png` |
| 8 | Reconcile the ledger | `POST /market/wallet/reconcile` (non-mutating), `GET /market/wallet/status`; record ledger sum, difference and the new transaction/entry ids | `08-wallet.png` |
| 9 | Duplicate confirmation check | Repeat the identical POST with the same `preview_id` + `idempotency_key`; expect the same order id, `replayed=true`, one fill only | `09-replay.png` |
| 10 | Audit | `GET /audit`; filter the preview, submit, fill and reconcile records with timestamps | `10-audit.png` |
| 11 | Fill path reconciled; open the **separately approved** limit order (BUY 1 at the live 5%-below limit) and submit | Save the separate preview/submit response, order id, `status=open`, and the exact reservation | `11-limit-open.png` |
| 12 | Cancel only that open order, with a reason | `POST /market/execution/orders/{order_id}/cancel`; save the response, final `status=cancelled`, released reservation and restored available cash | `12-cancelled.png` |
| 13 | Verify no fill and final audit | `GET /market/execution/orders/{order_id}`, `/fills`, `/market/wallet/status`, `/audit`; confirm the fill count is unchanged, active reservations are 0, and the audit shows cancel + release | `13-cancel-audit.png` |

Stop immediately, preserve state, and do not retry with a new idempotency key if
any of these occurs:

- `market_state` is not open, a quote becomes stale, or the calendar is closed;
- preview returns 422 (`EXCHANGE_CLOSED`, stale data, risk reject, insufficient
  funds, unknown portfolio, `PREVIEW_CHANGED`);
- risk is not approved, or the preview `preview_id` differs from
  `prev_d23e7f0c2297feaa36f4`;
- the approval file is missing, expired or does not match the session;
- the response after submit is an error, or status is not what the response
  says;
- wallet reconciliation is not `ok`, or the ledger does not sum to zero;
- audit reports a write failure or `degraded=true`.

Never force a fill, never bypass preview/fingerprint, never edit a ledger row,
and never submit a second order to “make it work”.

## 8. Cancellation scenario — separately approved

Only after the fill scenario is reconciled and only with a **separate** operator
approval that names the limit order. The market order approval's
`cancel_separate_limit_order` scope permits cancelling only that exact order.
At the live open, recompute the limit as 5% below the live reference and round
down to the INR 0.05 tick. If that differs from 1,274.50, the separate approval
must name the new price; never submit a limit at or above the live market.

The separate approval must state:

> I authorize ONE simulated paper limit BUY 1 XNSE:RELIANCE at INR `<live
> 5%-below price>` in portfolio `pf_769a851683bb48ff494a` (Core short-term
> book) for the cancellation test only. No other order, transfer, consolidation,
> allocation, or wallet change is authorized.

| Field | Proposed value |
|---|---|
| Portfolio | Core short-term book |
| Instrument | `XNSE:RELIANCE` |
| Side / quantity / type | BUY 1 / **limit** |
| Limit price | **INR 1,274.50** at the 2026-12-04 reference (5% below 1,341.60, rounded down to the INR 0.05 tick); recompute and re-approve at the live open |
| Estimated notional | INR 1,274.50 |
| Estimated fees | ~INR 0.50 |
| Expected initial status | `open` (limit below the market) |
| Reservation | notional + fees as returned by submit; record the exact value |
| Cancel | `POST /market/execution/orders/{order_id}/cancel` with a reason |

Record the open order, the cancellation request, the final order status, the
released reservation and the restored available cash. Verify **no fill** was
created. If the limit order fills before cancellation, record the fill honestly
and do not describe it as a cancellation. Do not cancel a filled order merely to
manufacture a terminal result.

## 9. Monday runbook — only during a real session

### Step 0 — recheck the calendar

Confirm no separate NSE/BSE closure or special-session circular was issued after
2026-12-06. A weekday and the annual holiday list are necessary but not
sufficient.

### Step 1 — verify the isolated services

```bash
curl -s http://127.0.0.1:8035/health
start http://127.0.0.1:5175/#/manualtrading
```

Do not stop or restart ports 8022, 8003 or 5173, or the stale 5174 instance;
they belong to other sessions. If the 8035/5175 processes are not listening on
the session day, start them against the same store, and use the exact PID rather
than a process-name pattern:

```bash
# API (from novamarket/, with NOVACONTROL_ADMIN_TOKEN loaded from .env)
PYTHONPATH=src python .runtime/nvm-final/launcher.py
# Acceptance UI (from novamarket/web/, with the same token exported)
NOVAMARKET_API_ORIGIN=http://127.0.0.1:8035 npm run dev -- --port 5175 --strictPort
```

### Step 2 — run the open-session gate

```bash
PYTHONPATH=src python scripts/open_session_preflight.py \
  --session-date 2026-12-07 \
  --reconcile \
  --require-open \
  --instrument XNSE:RELIANCE \
  --instrument XNSE:AARTIIND \
  --output docs/evidence/novamarket_paper_trading/preflight-open-session.json
```

Required: **`overall=READY`**, `calendar_state=SCHEDULED_TRADING_DAY`,
`market_state=open`, **no FAIL, no blocking**, both quote rows `fresh` or
`delayed`, and `operator_approval_valid=true`. If the result is
`READY_MARKET_CLOSED` or `BLOCKED`, **stop**. Do not remove `--require-open` to
make it pass.

### Step 3 — record the approval

Create `operator-approval.json` from the signed statement in §6. Verify the
fingerprint, session date, maximum notional and Core retention confirmation.

### Step 4 — browser preview

1. Open **Manual Trading** at `http://127.0.0.1:5175/#/manualtrading`.
2. Search and select **RELIANCE** (NSE).
3. Select the **Core short-term book**.
4. Enter BUY, quantity **1**, order type **market**.
5. Click **Preview order**.
6. Record instrument, exchange, session, reference price and timestamp,
   estimated value, fees, available cash, risk decision, every risk finding and
   the `preview_id`.

If the preview returns anything other than `prev_d23e7f0c2297feaa36f4`, or risk
is not approved, stop and re-approve; do not submit.

### Step 5 — confirm and submit

Only if the preview is acceptable and the approval covers it:

1. Tick the confirmation checkbox.
2. Click **Submit manual paper order**.
3. Record the actual returned status (`filled`, `open`, `pending`, `rejected`,
   etc.) and the order id. Do not call an accepted order “filled” unless the
   response says so.

### Step 6 — verify the result

| Surface | What to record |
|---|---|
| Order | order id, status, requested/filled/remaining quantity, reference price |
| Fill | fill id, price, quantity, gross, fees, slippage, executed_at |
| Portfolio | holdings, average cost, cash, reserved, realized/unrealized P&L |
| Wallet | book wallet before/after, transaction ids, ledger entries |
| Reconciliation | `/market/wallet/reconcile` `ok=true`, ledger sum 0.00 |
| Audit | preview/submit/fill/cancel records with timestamps |

If the order remains `open` or `pending`, record that state; do not cancel it
merely to manufacture a terminal result.

### Step 7 — optional cancellation

Only with separate approval and after the fill scenario is reconciled. Follow
§8. If the limit order fills, record the fill; do not mislabel it.

### Step 8 — capture evidence

Save the files listed in §7 under
`docs/evidence/novamarket_paper_trading/session-2026-12-07/`, plus a short
`README.md` with the verdict, exact commands, timestamps and any deviation.

### Step 9 — stop conditions

Use the stop list in §7. In addition, stop if any wallet proposal has become
`applied=true` without a signed decision, or if the ledger no longer reconciles.

## 10. What remains unverified

- A real browser manual **fill** during an open NSE/BSE session.
- A real browser **pending limit order and cancellation**, and the reservation
  release.
- The resulting browser-visible holdings, cash and P&L update.
- Monday's live quotes and session state. The current quotes are the last
  completed session (2026-12-04), not Monday prices.
- The 16 wallet classifications. No consolidation or allocation is approved.
- The models remain research-only; the persisted 5-day forecasts target
  **2026-12-11T10:00Z**, not the session date, and are still pending.

## 11. Evidence

- `docs/evidence/novamarket_paper_trading/preflight-2026-12-06.json` — full
  preparation preflight, calendar, checks, quotes, classification, scenario,
  approval state and safety counters.
- `docs/evidence/novamarket_paper_trading/preflight-2026-12-06-require-open.json`
  — fail-closed `BLOCKED` proof (session + approval).
- `docs/evidence/novamarket_paper_trading/exchange-calendar-2026-12-07.json` —
  official calendar sources and session hours.
- `docs/evidence/novamarket_paper_trading/operator-approval.template.json` —
  unapproved template for the exact order.
- `docs/evidence/novamarket_paper_trading/preflight-2026-12-05.json` — prior
  Saturday baseline.
- `docs/evidence/novamarket_paper_trading/manual-closed-market-refusal.png` and
  `manual-closed-market.json` — preserved 422 `EXCHANGE_CLOSED` refusal.
- `docs/evidence/novamarket_paper_trading/README.md` — acceptance evidence log.
- `docs/NOVAMARKET_WALLET_CLASSIFICATION_DECISION_SHEET.md` and
  `docs/evidence/novamarket_wallet/classification/wallet-classification.json` —
  the dated 16-decision sheet and read-only ledger evidence.

## 12. Reproduction

```bash
# Preparation (safe while closed; exit 0 with READY_MARKET_CLOSED)
PYTHONPATH=src python scripts/open_session_preflight.py \
  --session-date 2026-12-07 --reconcile

# Live gate (exit 1 while closed or while approval is missing)
PYTHONPATH=src python scripts/open_session_preflight.py \
  --session-date 2026-12-07 --reconcile --require-open

# Checks used for this tool
python -m ruff check scripts/open_session_preflight.py
python -m mypy scripts/open_session_preflight.py
```

No application source, test, dependency or configuration file was changed for
this preparation. The only writes were the authorised market-data refresh (one
quote, four bars), evidence/runbook files, and the non-mutating reconciliation
report held in the API process. No order, cash, wallet, reservation or ledger
row was written; no commit, push, deploy, reset, clean, stash or revert was
performed.
