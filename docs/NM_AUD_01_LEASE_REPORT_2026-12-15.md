# NM-AUD-01 — Autonomy lease expires during monitoring cycles

**Verdict:** PASS (isolated copy)

## Root cause
The autonomy lease was not renewed during a long monitoring cycle, so it expired while the cycle ran.

## Fix
- Lease renewal runs on the cycle path and in the keeper thread. The lease duration was not raised.
- A forced `database is locked` error is retried and recovers.
- Runtime status now returns `heartbeat_at` (`autonomy/runtime.py`), so the reliability view shows the last heartbeat.

## Evidence
- `tmp/nm_acceptance/nm01_lease.py`, run twice, both PASS.
- `tmp/nm_acceptance/lease_evidence.json`, `tmp/nm_acceptance/nm01_lease.log`.
- Durable rows in `autonomy_control_events`.

## Results
- 75 s cycle, lease valid throughout.
- Delayed renewal recovered.
- Forced lock error, then recovery.
- Second owner refused.
- Takeover after 60.7 s; old owner fenced.
- Duplicate replay refused.
- Execution gate returns `AUTHORIZATION_UNAVAILABLE`.
- Clean restart reacquired the lease.

## Tests
- Lease unit tests: 15 passed.
- Autonomy baseline group: 399 passed (`tmp/nm_acceptance/pytest_baseline359_rerun.log`).

## Not verified
- The live clock is outside trading hours. This was run on the isolated copy only.
