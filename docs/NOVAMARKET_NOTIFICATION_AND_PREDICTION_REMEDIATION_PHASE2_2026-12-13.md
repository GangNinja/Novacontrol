# NovaMarket Notification and Prediction Remediation — Phase 2 (2026-12-13)

**Scope:** notification completion and forecasting improvement only. No order,
wallet, portfolio, ledger, authorization or live-data change. The production
host was not restarted and no email, browser or webhook message was sent.

**Overall: PARTIAL.** The forecasting experiment ran and the result is
reported; it does not improve accuracy. The notification history UI, unread
count, per-channel consent, browser channel and webhook channel were **not
implemented** in this phase. They are listed as FAIL below, not hidden.

---

## 1. Notification track

### 1.1 What Phase 1 already delivered

Durable per-alert records, only-success-is-delivered, cross-tick retry with
60/300/900 s backoff, permanent-failure and dead-letter state, queue counters
and `last_tick_at` in `/market/status`, plus six delivery tests. See
`NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_2026-12-13.md`.

### 1.2 Audit result for the Phase 2 items

| Required item | State | Evidence |
|---|---|---|
| Durable delivery records | Implemented (Phase 1) | 6 tests |
| Retry, backoff, dead letter | Implemented (Phase 1) | 6 tests |
| History endpoint | **Missing** | only `/market/notifications/test` exists |
| Unread count / read state | **Missing** | no read field in a record |
| Mark read / mark all read | **Missing** | no route, no store field |
| Per-channel consent | **Missing** | one global `notifications_enabled` |
| Browser notifications | **Missing** | no Notification API use |
| Webhook channel | **Missing** | no adapter, no SSRF guard |
| Notification history UI | **Missing** | Notifications page shows risk/learning alerts only |

The Notifications page (`web/src/pages/System.tsx`) is a signal inbox for risk,
learning and activity records. It is not fed by the email notification store and
has no unread state.

### 1.3 Real email delivery

SMTP is configured and valid on the live host (`smtp_configured: true`,
`valid: true`, STARTTLS on port 587). No message was sent: the operator has not
approved an exact recipient and message, and the live host still runs the
pre-Phase-1 notification code because it was not restarted.

Prepared action (not executed):

- Recipient: the address already stored in NovaMarket Settings.
- Subject: "NovaMarket test notification".
- Body: the existing paper-only test text (no trade, no order).
- Verification after approval: inbox receipt, `queue.delivered = 1`,
  `sent_keys` increment, `last_sent_at` set, message id and attempts recorded.

### 1.4 Notification tests and checks

- `tests/test_novamarket_notification_delivery.py`: 6 passed.
- `tests/test_novamarket_forecasting.py`: 81 passed, 35 subtests.
- Combined: **87 passed, 35 subtests**.
- mypy on `notifications.py`: clean.
- Frontend: 171 tests passed, TypeScript exit 0.
- Full `tests/test_novamarket_api.py` exceeded the 295 s tool timeout; it is
  **not** reported as passed.

## 2. Forecasting track

### 2.1 Baseline preserved

`tmp/forecast_accuracy_2026-12-13/forecast-holdout-results.json` holds the
Phase 1 baseline: 126 instruments, 34,027 daily closes, 2025-10-29 to
2026-12-09, 0.5% threshold, chronological walk-forward, last 30% untouched.

| Horizon | Baseline model | Holdout n | Accuracy |
|---|---|---|---|
| next_session | random_walk | 4,982 | 36.69% |
| few_sessions | drift | 1,631 | 42.12% |
| one_week | drift | 1,004 | 40.94% |

No existing estimator was changed. The eight live forecast records still have
zero resolved outcomes and are not used as accuracy evidence.

### 2.2 Root cause of the accuracy failure

- The engine's `drift` and `ewma` estimators usually assign almost all
  probability mass to `up` or `down`; the holdout matrices show **zero**
  `sideways` predictions for both, even though ~15–25% of outcomes are neutral.
- `random_walk` spreads probability from the empirical distribution but ends
  near chance.
- The 0.5% threshold is applied consistently to labels and probabilities, so
  the failure is not a label/alignment bug; it is weak directional signal.
- Accuracy is far below 70% even before any UI claim: the estimator set has no
  volume or cross-sectional information.

### 2.3 Feature experiment

One experimental candidate was trained and scored once on a chronological,
purged holdout. It is **not** deployed and no engine code changed.

- Features (13): 1/5/20-day return, 20-day volatility, RSI-14, MACD histogram,
  relative volume (5/20), volume spike, volume volatility, relative momentum
  against the cross-sectional market return (5/20), and market return (5/20).
- Model: histogram gradient boosting, depth 3, 200 iterations, seed 7.
- Split: development rows before a 70% date cutoff; the last 30% is the
  holdout, starting one horizon after the cutoff (purge/embargo).
- Holdout rows never enter training; features use only closes and volumes at or
  before the origin.

Results (`tmp/forecast_accuracy_2026-12-13/phase2-experiment.json`):

| Horizon | Train n | Holdout n | Accuracy | Balanced accuracy | TP | TN | FP | FN |
|---|---|---|---|---|---|---|---|---|
| next_session | 5,933 | 5,250 | **35.05%** | 33.04% | 922 | 686 | 806 | 744 |
| few_sessions | 5,808 | 4,500 | **40.76%** | 32.64% | 1,222 | 598 | 1,156 | 698 |
| one_week | 5,558 | 4,000 | **41.10%** | 31.51% | 926 | 714 | 928 | 910 |

The candidate does **not** beat the baseline in any horizon and does not reach
70%. TP and TN counts exceed 90 only because the holdout is large and pooled
across 126 instruments with overlapping dates; they are not independent
observations and are not claimed as the required 90/90.

### 2.4 Leakage and independence audit

- Chronological only; no random split.
- Purge of one horizon at the train/holdout boundary.
- Features computed from data at or before each origin; no future close, no
  future volume, no label-derived feature.
- Market-relative features are same-day cross-sectional means, available at the
  close; they are not future data.
- Independence is **not** satisfied: instruments share dates and the country
  market factor, so the pooled holdout overstates effective sample size.

### 2.5 What would be needed next

The experiment says volume and market-relative features alone do not fix the
signal. A justified next step is a per-instrument holdout with non-overlapping
observation dates, plus either (a) a regime-conditional model with a neutral
class objective, or (b) abstention on low-confidence rows. Neither was run
because it would be tuning on this holdout, which the campaign forbids.

## 3. Files changed in Phase 2

- `docs/NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_PHASE2_2026-12-13.md`
  (this report).
- `tmp/forecast_accuracy_2026-12-13/experiment_phase2.py` and
  `phase2-experiment.json` (evidence only, no production code).
- No production source file changed in Phase 2. Phase 1 changes stand.

## 4. Verdicts

### Notifications

| Area | Verdict |
|---|---|
| Backend reliability | **PASS** — Phase 1 fix and 6 tests |
| Email live delivery | **NOT VERIFIED** — no approved send |
| In-app history | **FAIL** — not implemented |
| Unread count | **FAIL** — not implemented |
| Per-channel consent | **FAIL** — one global flag only |
| Browser notifications | **FAIL** — not implemented |
| Webhook notifications | **FAIL** — not implemented |
| Desktop/mobile UI | **NOT VERIFIED** — no UI change |
| Regression | **PASS WITH LIMITATIONS** — 171 frontend, 87 Python, mypy; API suite timed out |

### Forecasting

| Area | Verdict |
|---|---|
| Baseline reproduction | **PASS** — same data and method |
| Root-cause investigation | **PASS** — sideways collapse and weak signal identified |
| Feature experiments | **PARTIAL** — one candidate, no improvement |
| Leakage audit | **PASS** — chronological, purged, no future features |
| Independent evaluation | **FAIL** — dates overlap across instruments |
| Accuracy target (70%) | **FAIL** — 35.1 / 40.8 / 41.1% |
| TP/TN target (90/90) | **FAIL** — counts exist but not independent; accuracy fails |
| Live outcome tracking | **NOT VERIFIED** — 0 resolved outcomes |
| Forecast UI | **NOT VERIFIED** — no UI change |

## 5. Operator actions

1. Approve the exact test email (recipient, subject, body above), then restart
   the API with `docs/LIVE_STACK_START.md` so the Phase 1 delivery code is live.
2. Decide whether notification history, unread state, consent, browser and
   webhook channels are in scope for the next phase; they are not built.
3. For forecasting, approve a separate per-instrument experiment before any
   model change. Do not tune on the current holdout.

## 6. Final verdict

**PARTIAL.** Notification reliability is repaired and tested but not completed
to the Phase 2 scope. Forecasting was measured honestly and the target is not
met; the experimental candidate is not deployed.

**Phase 3 (2026-12-13):** the notification gaps listed above are implemented. See [NOVAMARKET_NOTIFICATION_IMPLEMENTATION_PHASE3_2026-12-13.md](NOVAMARKET_NOTIFICATION_IMPLEMENTATION_PHASE3_2026-12-13.md). The forecasting result is unchanged.
