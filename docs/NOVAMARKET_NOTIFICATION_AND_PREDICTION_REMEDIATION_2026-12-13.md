# NovaMarket Notification and Prediction Remediation — 2026-12-13

**Scope:** the paper-only NovaMarket desk. No broker, real-money order, transfer,
authorization or live market-data change was made. No external email was sent.

**Final verdict: PARTIAL.** Notification delivery reliability is repaired and
tested, but the email channel has not been observed delivering a real message
(no approved send), and the forecast accuracy target is not met: the best
holdout directional accuracy is **42.1%**, not 70%.

---

## 1. Initial audit findings

### 1.1 Notification lifecycle as found

| Stage | Implementation | Finding |
|---|---|---|
| Alert generation | `NotificationCenter.tick` every runtime tick; session alerts from the verified calendar, position alerts from portfolio holdings | Present |
| Condition evaluation | Open/close within `alert_lead_minutes`; profit/loss threshold against average cost | Present |
| Notification creation | In-memory subject/body per key | Present |
| Persistence | One JSON namespace (`<namespace>.notifications`) with `sent` map, `last_error`, `last_delivery` | Present but lossy |
| Queue | None: sends happen inline during the tick | Missing |
| Scheduler | The NovaMarket runtime task calls `tick`; a 30 s throttle | Present, no health record |
| Delivery adapter | `SmtpEmailSender` (SMTP/STARTTLS/SSL, sender, Message-ID, final SMTP response) | Present |
| Retry | Three attempts inside one `send` with 0.5 s/1 s backoff, only for temporary errors | Present inside one tick |
| Duplicate prevention | Key in the `sent` map | Broken for failures (see N1) |
| Delivery status | `sent` entry with `ok`, `accepted`, `attempts`, SMTP code, message id | Present, but a failure looked "sent" |
| History | Last 100 `sent` entries, no states | Partial |
| Frontend | Settings shows transport health, recipient, thresholds, test button. System panel shows a signal inbox of risk/learning alerts | No email delivery history or queue |
| Preferences / consent | `notifications_enabled`, recipient, thresholds; runtime pause | Present; no per-channel consent record |
| Diagnostics | Sanitized SMTP diagnostics (no secret values) | Present |

### 1.2 Channels

- **Email:** implemented. Live status: SMTP configured with STARTTLS and valid
  credentials (`smtp_configured: true`, `valid: true`). It has **not** delivered
  a live message in this campaign; no approved recipient send was made.
- **In-app:** the System panel's "Signal inbox" shows risk and learning alerts.
  It is **not** a delivery channel for the email notification records, and it
  has no unread counter tied to them.
- **Browser notifications:** not implemented. No service worker or Notification
  API use exists.
- **Webhook/Slack/other:** not implemented.

### 1.3 Live observations (read-only)

`GET /market/status` at 2026-12-13 showed:

- `smtp_configured: true`, `smtp_diagnostics.valid: true`, STARTTLS on port 587;
- `sent_keys: 4` — four keys recorded, including failed attempts (defect N1);
- `last_error` still said "SMTP is not configured" while the transport was
  valid — a stale error from an earlier configuration state;
- no `last_tick_at`, no queue counters — that host process was started before
  this repair, so it runs the old code. It was not restarted (Part D).

## 2. Defect register

| ID | Severity | Root cause | Module | Reproduction | Fix | Regression test | Evidence |
|---|---|---|---|---|---|---|---|
| N1 | **High** | `_record` wrote every attempt into `sent`, including failures; `_already_sent` then suppressed the retry | `novamarket/notifications.py` | Make the sender fail once, tick twice: the alert is never retried | Only a successful delivery writes `sent`; failures create a `pending` record | `test_temporary_failure_is_not_marked_sent_and_retries` | test output; 6 passed |
| N2 | **High** | No cross-tick retry state or backoff; a failed send produced no future attempt | same | Fail the send, advance the clock, tick: no second attempt | Bounded backoff 60/300/900 s across ticks, max 4 attempts | `test_temporary_failure_is_not_marked_sent_and_retries`, `test_attempts_exhaust_into_permanent_failure` | 6 passed |
| N3 | Medium | No dead-letter or permanent-failure state; a bad recipient or auth rejection vanished after one tick | same | Sender returns a non-retryable failure | `permanently_failed` record plus `dead_letter` map; no further retries | `test_permanent_rejection_moves_to_dead_letter` | 6 passed |
| N4 | Medium | Scheduler health not recorded or exposed | same | Inspect `/market/status` | `last_tick_at`, `consecutive_failures`, `queue` counts and `dead_letter_count` in `status()` | covered by the delivery tests | status shape |
| N5 | Low | A stale `last_error` survives after SMTP becomes valid | same | `last_error` said "SMTP is not configured" while diagnostics were valid | The error now clears on a successful delivery; it is not cleared merely by a config change | covered by success test (`last_error` reset) | live status before fix |
| N6 | Medium | No notification history, queue or delivery state in the UI | `web/src/pages/System.tsx` | Open Settings | **Open** — only transport health and the signal inbox exist | none | code inspection |
| N7 | Low | No per-channel consent record; enabling email is a single global flag | `novamarket/config.py` | — | **Open** — recipient is operator-entered and stored; no separate consent field | none | code inspection |
| N8 | Low | Live host still runs the pre-fix notification code | runtime | Inspect `/market/status` | Requires an operator restart; not done in this campaign | — | status shows no queue fields |

## 3. Root causes

- The delivery result was conflated with the attempt: a failed SMTP transaction
  still produced a `sent` entry, which is the dedupe key. This is the one defect
  that caused silent alert loss.
- The module had no record state machine, so "try again later" and "give up"
  had nowhere to live.
- Scheduler health was not part of the status contract.

## 4. Code changes

`novamarket/src/novacontrol/novamarket/notifications.py` only:

- Durable per-key records: `status` (`pending|delivered|failed|permanently_failed`),
  `attempts`, `created_at`, `last_attempt_at`, `next_retry_at`, `delivered_at`,
  sanitized error, SMTP code/response, message id. Records are capped at 200.
- Only a delivered send writes the legacy `sent` key; legacy `sent` entries are
  migrated to `delivered` records only when they say `ok`.
- Cross-tick retries: 4 attempts, delays 60/300/900 s, only for retryable errors.
  Non-retryable errors and the last attempt become `permanently_failed` with a
  dead-letter entry.
- `status()` now reports `queue` (`pending`, `delivered`, `failed`,
  `permanently_failed`, `due`, `next_retry_at`), `last_tick_at`,
  `consecutive_failures`, `dead_letter_count` and the latest 20 records.
- `tick()` records its health and separates `sent`, `skipped` and `failed`.
- Test sends are recorded as `failed` (never retried automatically).

No second notification engine, queue table or scheduler was added. No secrets
are logged: the sender already redacts the password, and the new error text is
the sender's sanitized detail.

## 5. Tests and results

- `tests/test_novamarket_notification_delivery.py` (new): 6 tests — success and
  no duplicate, temporary failure retried after backoff, early tick blocked,
  permanent rejection to dead letter, attempt exhaustion, restart recovery and
  delivered state preserved, test-send failure recorded as failed.
- `tests/test_novamarket_forecasting.py`: unchanged and passing.
- Combined run: **87 passed, 35 subtests passed**.
- `mypy novamarket/notifications.py`: clean.
- Frontend: 171 tests pass; TypeScript check exit 0 (no frontend source change).

Channel results:

| Channel | Result |
|---|---|
| Email delivery adapter | **PASS (mocked)** — retry, dedupe, recovery and dead letter verified with a fake sender |
| Email live delivery | **NOT VERIFIED** — SMTP is configured but no approved real send was made |
| In-app (signal inbox) | **PASS (existing behaviour)** — it is a separate alert surface, not email history |
| Browser notifications | **NOT IMPLEMENTED** |
| Webhook / Slack | **NOT IMPLEMENTED** |

## 6. Baseline forecasting metrics

The current implementation is **not** `trend_sma`. It is the NM-06 probabilistic
engine: several statistical estimators (`zero_return`, `random_walk`,
`historical_mean`, `drift`, `ewma`, `bootstrap`), features from closes (returns,
volatility, RSI/MACD-style indicators, regime), and chronological walk-forward
validation. No tree model, no neural network and no ensemble selection beyond
choosing the best validated estimator.

Evaluation target, fixed before the run:

- Positive: actual return > +0.5% over the horizon.
- Negative: actual return < −0.5%.
- Neutral: between the two.
- Horizons: `next_session` (1), `few_sessions` (3), `one_week` (5) sessions.
- Selection: highest validation accuracy, `random_walk` on a tie.
- Holdout: the last 30% of chronological walk-forward origins per instrument,
  never used for selection.

| Horizon | Selected model | Holdout n | 3-class accuracy | Balanced accuracy |
|---|---|---|---|---|
| next_session | random_walk | 4,982 | **36.69%** | 35.39% |
| few_sessions | drift | 1,631 | **42.12%** | 32.77% |
| one_week | drift | 1,004 | **40.94%** | 29.72% |

The engine's stored live forecasts have **8 records and 0 evaluated outcomes**,
so a live actual-versus-predicted comparison is impossible. The metrics above
come from a fresh chronological replay of stored daily bars, not from those 8.

## 7. Improved forecasting metrics

No model change was made. The campaign did not find a candidate that beats the
baseline, and adding complexity without an out-of-sample gain would violate the
mission. Therefore the improved metrics are **the same as the baseline**, and
the 70% target is **not achieved**.

| Criterion | Required | Actual | Result |
|---|---|---|---|
| Overall directional accuracy | ≥ 70% | 36.69 / 42.12 / 40.94% | **FAIL** |
| True positives | ≥ 90 | 579 / 397 / 263 | counts met, accuracy not |
| True negatives | ≥ 90 | 984 / 290 / 148 | counts met, accuracy not |
| Independent holdout | required | pooled across 126 instruments with heavy date overlap | **NOT MET** |

Because accuracy is far below target, the TP/TN counts do **not** establish the
required performance. Many observations share the same market dates, so they
are not independent draws; the campaign does not claim the 90/90 requirement.

## 8. Confusion matrices (holdout, selected model)

`next_session` — random_walk (n=4,982):

| actual \ predicted | up | down | sideways |
|---|---|---|---|
| up | 579 | 1064 | 359 |
| down | 532 | 984 | 274 |
| sideways | 351 | 574 | 265 |

`few_sessions` — drift (n=1,631):

| actual \ predicted | up | down | sideways |
|---|---|---|---|
| up | 397 | 412 | 0 |
| down | 299 | 290 | 0 |
| sideways | 128 | 105 | 0 |

`one_week` — drift (n=1,004):

| actual \ predicted | up | down | sideways |
|---|---|---|---|
| up | 263 | 298 | 0 |
| down | 202 | 148 | 0 |
| sideways | 53 | 40 | 0 |

Binary view (up vs down only; sideways predictions count as abstention):

| Horizon | TP | TN | FP | FN | Precision (up) | Recall (up) | Specificity | F1 (up) | Coverage |
|---|---|---|---|---|---|---|---|---|---|
| next_session | 579 | 984 | 532 | 1064 | 52.1% | 35.2% | 64.9% | 42.1% | 63.4% |
| few_sessions | 397 | 290 | 299 | 412 | 57.0% | 49.1% | 49.2% | 52.8% | 85.7% |
| one_week | 263 | 148 | 202 | 298 | 56.6% | 46.9% | 42.3% | 51.3% | 90.7% |

The `drift` and `ewma` estimators rarely choose `sideways`, so their balanced
accuracy is low even when raw accuracy is ~41%.

## 9. Dataset and model provenance

- Store: `.runtime/nvm-final/data/novamarket.sqlite3` (read-only).
- Bars: provider `yahoo`, interval `1d`, 126 instruments with ≥ 200 sessions,
  34,027 closes.
- Sessions: 2025-10-29 to 2026-12-09.
- Threshold: 0.5% (default policy, not tuned).
- Min training: 140 bars; origin step: the horizon; validation 70% / test 30%.
- Dataset SHA-256 and per-horizon metrics:
  `tmp/forecast_accuracy_2026-12-13/forecast-holdout-results.json`.
- Evaluation script: `tmp/forecast_accuracy_2026-12-13/evaluate_holdout.py`.
- Model version: `nm06-models-1.0`, feature set `nm06-features-1.0`,
  methodology `nm06-forecast-1.0`.

Data-integrity notes: bars are de-duplicated by session (last close wins), no
candle was filled or invented, and features use only closes before each origin.
The fixture-provider series (`XNSE:ACCEPT`) was excluded by the provider filter
and the 200-bar filter.

## 10. Remaining limitations

1. No live email has been delivered; SMTP acceptance is mocked.
2. The in-app surface does not show email delivery history, queue state or
   unread counts (N6).
3. No per-channel consent record (N7).
4. Browser and webhook channels do not exist.
5. The live host runs the pre-fix notification code until it is restarted (N8).
6. Forecast accuracy is far below 70%; the stored live forecasts have no
   outcomes, so live accuracy is currently unmeasurable.
7. Holdout observations are pooled across instruments with overlapping dates;
   effective sample size is smaller than the raw count.
8. The engine's `drift`/`ewma` models almost never select `sideways`, which
   weakens balanced accuracy.

## 11. Exact operator actions required

1. Restart the API with `docs/LIVE_STACK_START.md` to load the notification fix.
2. Approve one test email to the configured recipient, then confirm the inbox
   receipt and check `GET /market/status` for `queue.delivered` and
   `last_sent_at`. No send was made in this campaign.
3. Decide whether the UI must show delivery history and unread state before
   closure (N6).
4. For forecasting, approve a separate experiment with additional features
   (volume, market-relative returns) and a per-instrument holdout before any
   model change. Do not tune on the current holdout.
5. To make a live 90 TP / 90 TN claim, first collect at least 90 independent
   evaluated outcomes per class from live forecasts.

## 12. Final verdict

**PARTIAL.**

- Notification delivery reliability: repaired in source, covered by 6 new tests,
  no lost or duplicated delivery under the tested scenarios. Email live delivery
  is **not verified**.
- Forecasting: audited, evaluated on a chronological holdout, and **the 70%
  accuracy target is not met** (36.7–42.1%). The 90 TP / 90 TN requirement is
  not claimed because the observations are pooled and not independent.

Per the campaign rules, PASS or PASS WITH LIMITATIONS is not possible while the
forecast target is unmet.

**Phase 2 (2026-12-13):** the forecasting feature experiment and its verdicts are in [NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_PHASE2_2026-12-13.md](NOVAMARKET_NOTIFICATION_AND_PREDICTION_REMEDIATION_PHASE2_2026-12-13.md). It found no accuracy gain over the baseline; the notification history, consent, browser and webhook work remains unbuilt.

**Phase 3 (2026-12-13):** implementation is in [NOVAMARKET_NOTIFICATION_IMPLEMENTATION_PHASE3_2026-12-13.md](NOVAMARKET_NOTIFICATION_IMPLEMENTATION_PHASE3_2026-12-13.md). History, read state, consent, APIs and UI are built; the webhook sender exists but is not wired to alert delivery.
