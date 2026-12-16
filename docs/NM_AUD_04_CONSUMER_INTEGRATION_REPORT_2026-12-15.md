# NM-AUD-04 — Official bridge bars not seen by consumers

**Verdict:** PASS (isolated copy)

## Root cause
The 209 official bridge bars were not in the store the API reads, so consumers got `STALE_DATA`.

## Fix
- Bars imported into the isolated API store. This is the same file the isolated API uses.
- Re-import is idempotent.

## Evidence
- `tmp/nm_api_isolated/prepare_api_store.py`, `tmp/nm_api_isolated/api_store_evidence.json`.
- `tmp/nm_api_isolated/consumer_trace.json`.
- `market_bars` 37906 → 38115.
- Re-import: 209 duplicates, 0 conflicts.

## Results
- 8001 XNSE close 1284.70 on 2026-12-11, eligible in rankings. XBOM 1282.2.
- Baseline 8002 returns `STALE_DATA`.

## Tests
- `test_novamarket_official_bridge.py` and bridge tests pass (group 2: 416 passed).
- `ruff check` on the bridge test passes.

## Not verified
- The production API store was not changed. Its hash is recorded in the final acceptance report.
