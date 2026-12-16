# Monday live acceptance plan — 2026-12-14

Status: **PLAN ONLY. Not approved. Do not start without explicit operator approval.**

## Preconditions (must all be true before the open)

1. Operator approval recorded for the Monday session.
2. Isolated host and API configured with: `monitoring_actions=true`, `runtime_actions=false`, `ingest_actions=false`.
3. NSE and BSE authorization missing (no authorization created).
4. Financial execution and broker integration disabled.
5. Dedicated isolated DB, data directory and locks (not production paths).
6. Weekend forecast snapshot present and unchanged: `docs/MONDAY_OPENING_FORECAST_2026-12-14.md` (XNSE `fc_f59335c3c39d8f25464d`, XBOM `fc_8f0a00d28dc8cfbc06e7`). Input hashes recorded.
7. FC-TGT fixed: a weekday pre-open cutoff targets that day's session. The Monday forecast target is the weekend snapshot as written (Monday 18:00Z), so it is unchanged.
8. Production DB hashes recorded before the session and checked after.

## Part A — Host-driven monitoring (NM-AUD-01, NM-AUD-02)

- Start the isolated host (`python -m novacontrol.novamarket.host run --config tmp/nm_host_daily_2026-12-12/host_isolated.json`, `PYTHONPATH=src`). Run in background; check logs.
- Record cycle ids, start times, durations, lease owner, renewals.
- Confirm no duplicate monitoring cycles after a restart.
- Confirm PM scheduler owner is the isolated API process. Confirm takeover after an API restart.
- Confirm catch-up idempotency keys are unique.

## Part B — Stale decision protection (NM-AUD-03)

- Check that a decision older than its window shows "Decision Not Current" and "Cycle Stale" as appropriate.
- Confirm no intent or order is created after rejection (query both isolated stores).
- Check the Service page on desktop and mobile widths. Record what was seen.

## Part C — Official bars (NM-AUD-04)

- Isolated check only. No production import.
- Verify duplicate and conflicting handling against the isolated copy.
- Repeat an import attempt and confirm idempotency.

## Part D — Forecast comparison (Monday, after the official open)

Capture the first valid official opening price per exchange. Match by exchange and symbol.

| Item | Rule |
|---|---|
| Source | Official NSE or BSE bhavcopy / feed. Record name, URL, fetch time. |
| Timestamp | First valid session open. Record the UTC and IST times. |
| Absolute error | \|actual open − expected reference\| in ₹ |
| Percentage error | absolute error ÷ actual open × 100 |
| Directional accuracy | sign of (actual open − last close) vs predicted return sign. Note: the forecast is close-based, so score this as a reference, not an open prediction. |
| Gap error | (actual open − last close) − (predicted reference − last close) |
| Inside range | yes/no against 10th–90th percentile band |

Rules:

- Do not revise the weekend forecast after the open. Store any revision separately.
- If official opening data is unavailable for an exchange, report **NOT VERIFIED** for that exchange.
- Do not mix NSE and BSE prices.

## Verdict rules

For each audit (NM-AUD-01 to 04) report separately:

- Implementation verification (code and focused tests).
- Isolated acceptance (isolated run).
- Live production acceptance (Monday).

Use only PASS, PASS WITH LIMITATIONS, PARTIAL, BLOCKED, FAIL, or NOT VERIFIED.

## After the session

- Check production DB hashes match the recorded pre-session hashes.
- Stop the isolated host and API. Record stop time.
- Write results in a new dated document. Do not edit the weekend forecast.
