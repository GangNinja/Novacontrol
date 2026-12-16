# NovaMarket Product-Wide Audit — 2026-12-02T08:41:17Z

This directory anchors the audit run. The authoritative deliverables remain in
`docs/` because the brief names their paths:

- [Master bug register](../../NOVAMARKET_PRODUCT_WIDE_BUG_REGISTER.md)
- [Remediation report](../../NOVAMARKET_PRODUCT_WIDE_REMEDIATION_REPORT.md)
- [Wallet consolidation report](../../NOVAMARKET_WALLET_CONSOLIDATION_REPORT.md)
- [Navigation restructure](../../NOVAMARKET_NAVIGATION_RESTRUCTURE.md)
- [End-to-end acceptance report](../../NOVAMARKET_END_TO_END_ACCEPTANCE_REPORT.md)
- [Prior host autonomous cycle report](../../AUTHORITATIVE_HOST_AUTONOMOUS_CYCLE_REPORT.md)

## Snapshot at audit start

- Repository: `novamarket`
- Branch: `feature/novamarket`
- HEAD: `f742379`
- Pre-existing uncommitted/untracked work preserved.
- No listeners on 8000/8001/8002/5173/5174/5175.
- Main store: `data/novamarket.sqlite3`.
- 18 wallets, 21 wallet transactions, 42 ledger entries, 8 portfolios.
- `uni_ranking_runs = 2`, `uni_ranking_entries = 0`.
- Latest NSE ranking: 101 considered, 0 eligible, 101 stale.
- Latest BSE ranking: 25 considered, 1 eligible, 24 stale.

## Outcome

**Partial remediation; product not accepted.** See the acceptance report for the
24-workflow matrix and the exact open/blocked items.
