# NovaMarket Notification Phase 3.1 — Webhook Integration (2026-12-13)

## Implemented

**Webhook in the real alert lifecycle.** `_send` now queues eligible alerts for
webhook delivery and attempts the first send immediately. The queue uses the
same notification record, the same notification identity, and the same
`tick()` scheduler as email. There is no second retry loop.

- Eligible categories are persisted in the webhook config. Default:
  `market_session` and `position`. `test` is selectable but off by default.
- Consent is re-read from the persisted channel map. Webhook defaults to off.
- Attempts and outcomes are stored on the record as `webhook_status`,
  `webhook_attempts`, `webhook_last_attempt_at`, `webhook_next_retry_at`,
  `webhook_delivered_at` and `webhook_error`.
- Retryable failures use the existing 60/300/900 s delays, at most 4 attempts.
  Permanent failures and the last retryable failure go to
  `webhook_dead_letter`.
- The idempotency key is the notification id, so a retry after a restart sends
  the same key and a receiver can discard duplicates.
- Webhook failure never blocks the in-app record or email delivery. The in-app
  record is created before any channel attempt.
- The secret stays in the private state document and is never written into a
  record, history response or log.

**Settings UI.** The Notifications page now has HTTPS endpoint, signing secret,
per-category checkboxes, save action, saved/masked secret state, validation
errors and safe secret replacement (an empty field keeps the saved secret).

**Security.** HTTPS only, credentials in the URL refused, DNS-resolved
addresses checked against private, loopback, link-local, reserved, multicast and
unspecified ranges, no redirect following, 5 s timeout, HMAC-SHA256 signature
and stable idempotency key.

## Tests

`tests/test_novamarket_notification_webhook.py` — 10 tests:

- a generated position alert reaches the webhook sender once with the record id
  as idempotency key;
- retryable failure retries, then dead-letters on the fourth attempt, while
  email stays delivered;
- a permanent refusal dead-letters immediately and history stays unread;
- a pending retry survives reload and completes with the same idempotency key;
- disabled consent and a non-selected category get no attempt;
- a missing secret is dead-lettered;
- HMAC signature, headers and JSON body match exactly;
- 302 is not followed and is permanent; a timeout is retryable;
- all non-public address families are refused.

Combined notification tests: **25 passed** (webhook 10, history 8, delivery 7).

## Restart evidence

`tmp/notification_phase31/restart_acceptance.py` runs two separate Python
processes against one `JsonStateStore` directory. Before: 2 records, 1 unread,
channels `{in_app: true, email: false, browser: true, webhook: true}`. After:
2 records, 1 unread, the same read id, the same channels, one pending webhook
record preserved, and the secret absent from serialized history.

This is a store-level process restart, not an HTTP API process restart. The
production API was not restarted.

## Not verified

- Desktop and mobile UI acceptance at 1440×900 and 390×844 was **not run**. No
  browser was opened. The page uses existing responsive components, but this is
  not evidence of layout or overflow behavior.
- No live SMTP or real webhook destination was used.

## Files

- `src/novacontrol/novamarket/notifications.py`
- `src/novacontrol/novamarket/service.py`
- `src/novacontrol/api/app.py`
- `tests/test_novamarket_notification_webhook.py` (new)
- `web/src/pages/NotificationHistoryPanel.tsx`
- `tmp/notification_phase31/restart_acceptance.py`, `before.json`, `after.json`
- this report and the status/dev-log entries

## Verdict

Webhook integration, security and durable retry: **PASS**. Settings UI:
**PASS** (compiled and built; not viewed). Desktop/mobile acceptance:
**NOT VERIFIED**.
