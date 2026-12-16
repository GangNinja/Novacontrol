# NM-07 — Portfolio Accounting

All money is `Decimal` quantised to one paisa. Positions hold a quantity, an
average cost and a last price; valuations are snapshots taken from timestamped
NM-02 observations; realized and unrealized P&L are reported separately.

## Cost basis and realized P&L

- A buy adds `quantity × price` to cost basis and updates the average cost.
- A sell removes the sold quantity at the stored average cost and records
  `(price - average_cost) × quantity` as realized P&L on the position and on the
  portfolio record.
- Selling the whole position closes it (`closed_at` set) and publishes
  `position.removed`.
- Unrealized P&L is `market_value - cost_basis` for every open position.

## Valuation

`value_portfolio(record, positions, cash, history_totals=…)` returns:

| Field | Meaning |
| --- | --- |
| `cash` | live wallet balance |
| `invested` | sum of position market values (cost basis when unpriced) |
| `total_value` | cash + invested |
| `realized_pnl` | booked on the portfolio record |
| `unrealized_pnl` | market value minus cost basis |
| `total_pnl` | realized + unrealized |
| `return_pct` | `(total - initial_capital) / initial_capital × 100` |
| `drawdown_pct` | `(total - peak) / peak × 100`, peak from stored snapshots |
| `cash_weight` | cash / total |
| `priced_positions` / `stale_positions` / `holdings` | counts |

Drawdown uses the append-only valuation history, so it cannot be improved by
rewriting a past snapshot.

## Stale prices

A position whose `priced_at` is older than `max_price_age_hours` (72h by default)
is counted as stale and flagged in every holding row. The last known price is
still used for the book value — the alternative, pretending the position is
worth cost, would be worse — but the valuation and the API say plainly that it
is stale. Missing prices never fabricate a value: an unpriced position is valued
at cost and counted as stale.

## Append-only records

- `portfolio_valuations` and `portfolio_decisions` carry SQLite triggers that
  reject `UPDATE` and `DELETE`. History is the audit trail.
- `portfolio_position_history` records every buy, sell and close with quantity,
  price, notional, realized amount and reference.
- `portfolio_capital` records each funding and release with the ledger
  transaction id.

## Reconciliation

`reconcile(portfolio_id)` compares:

- capital funded and released (capital moves),
- realized P&L in the book (positions),
- realized P&L in the ledger (clearing account),

and reports any discrepancy instead of adjusting it away. `GET /market/wallet/
reconcile` performs the same check across every wallet.

## Initial capital versus current book value — 2026-12-09

`initial_capital` is the amount recorded when the book is created. It is not a
safe aggregate: a book can transfer part of its cash to another book, so
summing initial capital counts the same money twice. The wallet overview's
`allocated_capital` therefore sums each book's current `value` (cash plus
invested); the per-book `initial_capital` remains available for provenance.

Live example: Core began with ₹20,000, transferred it to the long-term book and
now has ₹0. Core's initial capital is ₹20,000 and the long-term book's is
₹20,000, but the normal portfolio value is ₹10,20,000 (Swing ₹10,00,000 plus
long-term ₹20,000), not ₹10,40,000. The overview separates **operator capital**
₹20,000 (primary cash plus operator-funded book value) from
**clearing-funded paper capital** ₹10,00,000; total paper capital is the
reporting sum, not operator cash. Books whose persisted funding wallet has role
`acceptance`, `service_environment` or `system` are marked `is_test` and are
excluded from the normal summary and normal portfolio lists.

## Closed-book lifecycle — 2026-12-10

Closing a book is terminal. Any positions are sold to the clearing account, the
remaining cash is transferred back to the persisted funding wallet under the
idempotency key `pf-release-<portfolio_id>`, and the book status becomes
`closed`. The capital-release record now stores the actual wallet transaction
ID, not the idempotency key. A regression test pins that provenance.

A closed book is history, not an active allocation. `wallet_overview()` and the
normal portfolio lists exclude closed books; `GET /market/portfolio` still
returns them with `status=closed` and the capital moves for audit. The book
wallet normally ends at `0.00`. Do not reopen, merge, delete or re-point a
closed book without explicit operator authorization and a verified migration
plan.

## Fees, taxes and FX

`fee_bps` is zero and no tax or FX model exists in NM-07, so returns are gross
and single-currency. The fields exist so a later phase can add costs without
changing the shape of a valuation or a proposal.
