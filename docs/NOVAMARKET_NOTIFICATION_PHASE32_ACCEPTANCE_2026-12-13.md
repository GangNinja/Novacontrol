# NovaMarket Notification Phase 3.2 — Acceptance (2026-12-13)

Isolated API, isolated data directory, local Vite. No production process, real
email or real webhook destination was touched.

## HTTP API restart

- API: `create_app(data_dir="tmp/notification_phase32/data")`, port 8037,
  bearer token from `NOVACONTROL_ADMIN_TOKEN` (the existing auth path).
- Server PIDs: before **17768**, after restart **21192**, after the mark-read
  restart **14928**. Each old process was stopped and the port returned `000`
  before the next start.

Authenticated requests before and after restart:

| Check | Result |
|---|---|
| History total | 31 → 31 |
| Notification ids | identical list |
| Read/unread states | identical |
| Unread count | 30 → 30 |
| Channels | `in_app/email/browser/webhook = true/false/true/true` unchanged |
| Webhook categories | `market_session, position` unchanged |
| Pending webhook | same id, 0 attempts, same `next_retry_at` |
| Duplicate records | none |
| Secret in any response | absent |

After restart, `POST /market/notifications/read` for
`position:ACCEPT29:2026-12-13` returned `{"updated":1,"unread":29}`. A third
process start returned unread 29 with that record still read. Unauthenticated
`GET /market/notifications` returned **401**.

Evidence: `tmp/notification_phase32/before.json`, `after.json`,
`after-read.json`, `after-read-restart.json`.

## UI acceptance

Browser: agent-browser 0.45.0, Vite on 5174, API 8037.

Desktop 1440×900:
- Notifications page opened; 29 unread from the API; list loaded (31 items).
- Mark read → 28 unread and persisted after reload; mark unread → 1 unread after
  the final check.
- "Mark all read" → 0 unread, backend unread 0.
- Market-session filter → empty state; Positions filter → rows.
- Load more (25 → 31) revealed "Acceptance alert 01".
- Channel settings loaded (in-app/browser/webhook on, email off).
- Webhook endpoint and masked secret loaded; save with `http://` showed
  "the webhook URL must use https"; an unresolvable host showed "the webhook
  host does not resolve"; `https://example.com/novamarket` with a new secret
  saved, showed "Saved. The secret is stored and is never returned again.",
  and reload showed the masked state.
- No secret appeared in page text or in `/market/notifications` output.

Mobile 390×844:
- Same history, unread badge, filters, read actions and webhook settings.
- `scrollWidth == clientWidth == 390`; `scrollX == 0`; no horizontal overflow.
- Endpoint and secret fields were narrowed and clipped before the fix; after
  the fix the endpoint input measures 358 px and the secret field is full width.
- Controls remained visible and usable; no overlapping content.

Screenshots: `tmp/notification_phase32/shots/desktop-1440.png`,
`desktop-final.png`, `desktop-settings-final.png`, `mobile-final-history.png`,
`mobile-settings.png`.

## Defects fixed

1. The page description still said "no unread count is invented". Replaced with
   the saved-history/unread wording.
2. Webhook endpoint and secret inputs were inline and narrow; long URLs clipped
   on mobile. They are now stacked full-width fields (max 520 px).
3. Acceptance harness used the wrong state namespace
   (`novamarket_notifications` instead of `novamarket.notifications`), which
   showed an empty history. Corrected before recording evidence.

## Regression

- `pytest` notification history + delivery + webhook: **25 passed**.
- Frontend tests: **171 passed**.
- `tsc`: exit 0. `npm run build`: exit 0.
- mypy on the two changed modules: clean. `git diff --check`: exit 0.

## Not performed

No production restart, no real email, no real webhook call, no commit/push.
The webhook save only validates the URL and stores the secret; it sends nothing.
