# NM-AUD-03 — Decision pipeline idle; UI shows "Decision Completed"

**Verdict:** PASS (fresh path in controlled clock; live API for restart, persistence, staleness and UI)

## Root cause
The decision pipeline did not run on fresh data, and the UI showed `Decision Completed` without data behind it.

## Fix
- The fresh cycle completes and records a decision.
- Stale data is labelled stale.
- Execution gate still refuses. No order path was opened.

## Evidence
- `tmp/nm_acceptance/nm03_fresh.py`, `tmp/nm_acceptance/fresh_path_evidence.json`.
- Cycle `mon_6bd615a7130b4fa582bf41ac8a05f7c9` completed.
- Decision `drun_7a5137ccec2ca014` completed with 0 signals. Blocked by `technical_context_insufficient bars=0 required=21`.
- Execution refused. Financial counts unchanged.
- Tests: `test_novamarket_at03.py` 31 passed; bridge calendar tests 8 passed.

## Honest limits
- The success path ran in a controlled-clock harness, because the live clock is outside trading hours.
- The Service page `last decision` uses the host pipeline `last_run` (2026-11-26 XNSE, 2026-11-27 XBOM). It is an older real run, shown as an age, not as the latest decision.
