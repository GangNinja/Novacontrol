# Stage C — REL-01 27 November 2026 Data-Completeness Remediation

**Date:** 2026-11-28
**Result:** **PASS** — the genuine completed 2026-11-27 session is present in
both isolated acceptance stores, with official provenance and verified integrity.
**Scope:** India NSE/XNSE and BSE/XBOM, paper-only. No broker, no real money, no
synthetic rows, no threshold changes.

## 1. Baseline

| Item | Value |
|---|---|
| Branch / HEAD | `feature/novamarket` / `d5a4780` |
| NSE acceptance store | `tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3` |
| BSE acceptance store | `tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3` |
| NSE before | 248 sessions, newest 2026-11-26, sha256 `68c75f86c613c1245d1e2b9942b1c8389bb89e79a4ad93d0eb6027e9efb37704` |
| BSE before | 200 sessions, newest 2026-11-26, sha256 `4734330a43892ffd9ec772d9630d1ec2b6dc88b02d0cdbf7803ac46adb141c2f` |

Both stores were independently measured again before the import; the audit
baseline was unchanged.

## 2. Official sources and preservation

The existing production importers were used unchanged (`fetch_nse_bhavcopy`,
`fetch_bse_bhavcopy`), so provenance, exchange mapping, date checks, series
filtering and rejection rules are the reviewed production rules rather than a
new download path.

| Exchange | Official URL | Preserved payload | Bytes | SHA-256 | Rows |
|---|---|---|---:|---|---:|
| NSE | `https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_27112026.csv` | `tmp/stage_c_rel01_2026_11_28/source/nse_bhavdata_full_2026-11-27.csv` | 407,144 | `34bceee372e7153792b5f717b216654d46afa9b75abce097c3f38c3e648e0a41` | 2,963 |
| BSE | `https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_20261127_F_0000.CSV` | `tmp/stage_c_rel01_2026_11_28/source/bse_bhavcopy_2026-11-27.csv` | 875,420 | `d57f379521f50b92302104b275f8b286608c681de7b7055cce620d3ea123d6f2` | 5,093 |

Both preserved payloads parse with the production parsers and `expected_date`
set to 2026-11-27. The payload is the decoded official response; raw wire bytes
were not retained, so the checksum is of the preserved payload. Full evidence:
`tmp/stage_c_rel01_2026_11_28/source_provenance.json`.

## 3. Row-level verification

| Field | NSE RELIANCE (EQ) | Stored XNSE bar | BSE RELIANCE (A) | Stored XBOM bar |
|---|---:|---:|---:|---:|
| Open | 1393.80 | 1393.80 | 1395.05 | 1395.05 |
| High | 1398.00 | 1398.00 | 1398.00 | 1398.00 |
| Low | 1373.10 | 1373.10 | 1373.10 | 1373.10 |
| Close | 1382.60 | 1382.60 | 1380.00 | 1380.00 |
| Volume | 12,173,225 | 12,173,225 | 779,370 | 779,370 |

`matches_acceptance=true` for both exchanges. The stored observation instant is
`2026-11-27T10:00:00+00:00`, i.e. the official 15:30 IST close; currency INR,
`partial=0`, `quality=valid`.

Pre-import checks: exchange and symbol mapping matched registered instruments;
the trade date matched the requested session; OHLCV was internally consistent;
the provider row was unique; 2026-11-27 is a completed session per
`ExchangeCalendar.last_completed_session(now=2026-11-28 12:00 IST)`; no partial
or unverified row was accepted.

## 4. Import commands and checkpoints

```bash
PYTHONPATH=src ../.venv/Scripts/python.exe scripts/import_nse_bhavcopy.py \
  --database tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3 \
  --checkpoint tmp/stage_c_rel01_2026_11_28/nse_1127_checkpoint.json \
  --start 2026-11-27 --end 2026-11-27 --max-sessions 1

PYTHONPATH=src ../.venv/Scripts/python.exe scripts/import_bse_bhavcopy.py \
  --database tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3 \
  --checkpoint tmp/stage_c_rel01_2026_11_28/bse_1127_checkpoint.json \
  --start 2026-11-27 --end 2026-11-27 --max-sessions 1
```

| Checkpoint | inserted | duplicate | conflict | rejected | completed |
|---|---:|---:|---:|---:|---|
| NSE `nse_1127_checkpoint.json` | 1 | 0 | 0 | 0 | 2026-11-27 |
| BSE `bse_1127_checkpoint.json` | 1 | 0 | 0 | 0 | 2026-11-27 |

## 5. After-state

| Item | NSE / XNSE | BSE / XBOM |
|---|---|---|
| Sessions | **249** | **201** |
| Bars (`1d`) | 249 | 208 |
| Newest session | 2026-11-27 | 2026-11-27 |
| Newest close | 1382.60 | 1380.00 |
| Provider | `nse_bhavcopy` | `bse_bhavcopy` |
| Duplicate keys | 0 | 0 |
| OHLCV violations | 0 | 0 |
| `PRAGMA integrity_check` | `ok` | `ok` |
| New sha256 | `5a24b07a6b2fd80814e6d489c7009dd211b94dafa41445c18907a4aa1426ea74` | `8f4b2fc174d7b1498dcdef0e3cbee21a675d3c9d8973c1448af1379bb93e7c7c` |

BSE's 208 bars over 201 sessions are seven legitimate sessions with two distinct
provider rows (distinct provider keys), not duplicate sessions. The decision
guard dedupes by local session before assessing completeness; no row was deleted
or rewritten.

No synthetic row was inserted: the provider values are the official row values,
and the source payloads are preserved with checksums. No table was edited
directly.

## 6. Verification and limitations

- Sessions, timestamps, duplicate keys, OHLCV, currency, partial flags, quality
  and integrity were checked independently with read-only SQL after the import.
- `tmp/stage_c_rel01_2026_11_28/rel01_sma_and_evidence.json` records the
  post-import 3/9 recomputation and completeness verdict.
- Limitation: preservation happened immediately after the import, not before
  it; it is the same official URL and it matches the stored rows field for
  field. If the exchange later replaces an archive, the preserved checksum
  remains the evidence of what was fetched at this time.
- 2026-11-27 is a genuine **HOLD** on both exchanges; this report does not claim
  a signal or a lifecycle.
