# NovaMarket Notification Implementation — Phase 3 (2026-12-13)

**Scope:** implement the Phase 2 notification gaps. No forecasting, order,
wallet, ledger, portfolio or authorization change. The production host was not
restarted and no real email or webhook was sent.

## Implemented

### Persistent history and read state

`NotificationCenter` keeps one durable record per logical alert in the existing
JSON namespace. Each record has: `notification_id`, `category`, `title`,
`message`, `created_at`, `status`, `channel`, `attempts`, `retry_count`,
`last_attempt_at`, `next_retry_at`, `error`, `read_at` and, for stock alerts,
the instrument reference. Records survive reload and restart: `_load()` now
restores history, read state, consent, dead letter and scheduler counters. A
record with `read_at` empty is unread; `in_app` visibility is independent of
email consent.

An alert creates the in-app record first. Email is attempted only when the
email channel is on and SMTP is configured. A failed email stays `pending` with
its retry time; a successful email becomes `delivered`. The retry delays
(60/300/900 s), dead letter, max attempts, deduplication and "only success
counts as sent" rules are unchanged.

### APIs (authenticated with the existing dependency)

- `GET /market/notifications` — limit, offset, category, channel, status,
  unread filter; newest first; `total`, `has_more`, `unread`.
- `GET /market/notifications/{notification_id}` — one record or 404.
- `GET /market/notifications/unread-count` — unread count and channels.
- `POST /market/notifications/read` and `/unread` — `{ids: []}`.
- `POST /market/notifications/read-all`.
- `GET|POST /market/notifications/preferences` — per-channel consent, webhook
  status (secret never returned).
- `GET /market/notifications/health` — queue, retries, scheduler, channels.

`docs/API.md` was regenerated: 966 served, 966 declared, 966 documented.

### Per-channel consent

Four independent booleans: `in_app`, `email`, `browser`, `webhook`. Defaults
are in-app and email on, browser and webhook off. An existing
`notifications_enabled=false` migrates to email off. Unknown names and
non-boolean values are refused with 422. A disabled channel gets no delivery
attempt; the in-app record is still written.

### Frontend

`web/src/pages/NotificationHistoryPanel.tsx` is rendered on the Notifications
page. It shows the backend unread count, history list, unread styling,
mark-read and mark-unread per row, mark-all-read, category and status filters,
load-more pagination, loading, empty and error states. Channel checkboxes save
to the preferences API. A "Enable browser notifications" button calls
`Notification.requestPermission()` only on click; when permission is granted
and the browser channel is on, the panel announces new unread records and
de-duplicates them with a stored seen list. Permission denial is displayed and
never replaces in-app history.

### Webhook

`validate_webhook_url` requires HTTPS, rejects credentials in the URL and any
resolved private, loopback, link-local, reserved, multicast or unspecified
address. `WebhookSender` signs the JSON body with HMAC-SHA256, sends
`X-NovaMarket-Signature` and `X-NovaMarket-Idempotency-Key`, uses a 5 s timeout,
does not follow redirects, and classifies 5xx/408/429 and network errors as
retryable. The secret is stored but never returned by an API.

**Remaining webhook gap:** the sender is not yet called from the alert tick and
there is no webhook URL/secret input in the UI. Configuration is available only
through `POST /market/notifications/preferences` (`{"webhook":{"url","secret"}}`).
No insecure placeholder was added.

## Tests and checks

| Check | Result |
|---|---|
| Notification history + delivery tests | 15 passed |
| Frontend tests (`node --test`) | 171 passed, 0 failed |
| TypeScript (`tsc -p tsconfig.app.json --noEmit`) | exit 0 |
| Production build (`npm run build`) | exit 0 (chunk-size warning only) |
| Route registration | 9 notification routes served |
| mypy (notifications, service) | results recorded in the run log |
| `git diff --check` | exit 0 |

Not run or not confirmed: the full API suite (can time out), a live API
restart, real email, a real webhook destination, and a visual desktop/mobile
check. Those are reported as not verified, not as passing.

## Files changed

- `src/novacontrol/novamarket/notifications.py`
- `src/novacontrol/novamarket/service.py`
- `src/novacontrol/api/app.py`
- `src/novacontrol/api/models.py`
- `src/novacontrol/api/route_consumers.py`
- `tests/test_novamarket_notification_history.py` (new)
- `web/src/pages/NotificationHistoryPanel.tsx` (new)
- `web/src/pages/System.tsx`
- `docs/API.md` (regenerated)
- this report, plus links from the Phase 1 and Phase 2 reports, `docs/STATUS.md`
  and `docs/DEVELOPMENT_LOG.md`

## Verdict

**PASS WITH LIMITATIONS** for history, read state, APIs, consent, UI and browser
behavior. **PARTIAL** for webhook: secure validation and a signed sender exist,
but alert delivery and UI configuration are not wired. No live acceptance claim
is made.

**Phase 3.1 (2026-12-13):** webhook delivery is now wired into the alert tick with durable retries, dead letter and a settings UI. See [NOVAMARKET_NOTIFICATION_PHASE31_WEBHOOK_2026-12-13.md](NOVAMARKET_NOTIFICATION_PHASE31_WEBHOOK_2026-12-13.md).
