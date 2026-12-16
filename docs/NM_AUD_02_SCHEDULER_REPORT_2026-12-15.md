# NM-AUD-02 — Scheduler restart and catch-up

**Verdict:** PASS (isolated copy)

## Root cause
Portfolio management depended on the API runtime and the autonomy lease. A restart could re-run or drop a catch-up cycle.

## Fix
Scheduler restart is idempotent. A catch-up cycle is created once and deferred outside the trading session.

## Evidence
- `tmp/nm_acceptance/nm02_scheduler.py`
- `tmp/nm_acceptance/scheduler/*.json` (compare files all PASS)
- `tmp/nm_acceptance/host_run.log` (starting, ready, stopping, stopped)

## Results
- Stop, restart and second restart.
- Exactly one catch-up cycle, deferred by `OUTSIDE_TRADING_SESSION`.
- Second restart created no new cycle.
- Lease owner changed correctly.
- Financial counts identical: wallets 18, ledger 42, positions 1, history 1, orders 1, fills 1, authorization 0, intents 0.

## Not verified
- Behaviour during live trading hours was not run.
