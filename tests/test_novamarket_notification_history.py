"""Notification history, read state, channel consent and webhook safety."""

from __future__ import annotations

import asyncio
import unittest
from types import SimpleNamespace

from novacontrol.novamarket.notifications import (
    NotificationCenter,
    validate_webhook_url,
)
from test_novamarket_notification_delivery import (
    Clock,
    FakeSender,
    FakeStore,
    START,
    failure,
    make_service,
)


class HistoryTests(unittest.TestCase):
    def build(self, sender=None, store=None, clock=None, channels=None):
        service = make_service()
        center = NotificationCenter(
            service,
            sender=sender or FakeSender(),
            store=store or FakeStore(),
            namespace="history",
            clock=clock or Clock(START),
        )
        if channels:
            center.update_channels(channels)
        return center

    def test_in_app_history_exists_without_email_consent(self) -> None:
        sender = FakeSender()
        center = self.build(sender=sender, channels={"email": False})
        result = asyncio.run(center.tick())
        self.assertTrue(result["ok"])
        self.assertEqual(sender.calls, [], "email consent off must suppress SMTP")
        history = center.history()
        self.assertEqual(history["total"], 1)
        record = history["notifications"][0]
        self.assertEqual(record["category"], "position")
        self.assertEqual(record["channel"], "in_app")
        self.assertEqual(history["unread"], 1)

    def test_read_and_unread_transitions_persist(self) -> None:
        store = FakeStore()
        center = self.build(store=store)
        asyncio.run(center.tick())
        notification_id = center.history()["notifications"][0]["notification_id"]

        read = center.mark_read([notification_id])
        self.assertEqual(read["updated"], 1)
        self.assertEqual(center.unread_count(), 0)

        reloaded = NotificationCenter(
            make_service(), sender=FakeSender(), store=store, namespace="history", clock=Clock(START)
        )
        self.assertEqual(reloaded.unread_count(), 0, "read state must survive reload")

        unread = reloaded.mark_unread([notification_id])
        self.assertEqual(unread["updated"], 1)
        self.assertEqual(reloaded.unread_count(), 1)

        all_read = reloaded.mark_all_read()
        self.assertEqual(all_read["updated"], 1)
        self.assertEqual(reloaded.unread_count(), 0)

    def test_filters_and_pagination(self) -> None:
        center = self.build()
        center._in_app("position:a", "A", "first")
        center._in_app("position:b", "B", "second")
        center._in_app("session:open:2026-12-14", "C", "third")
        page = center.history(limit=2, offset=0)
        self.assertEqual(page["total"], 3)
        self.assertEqual(len(page["notifications"]), 2)
        self.assertTrue(page["has_more"])
        second = center.history(limit=2, offset=2)
        self.assertEqual(len(second["notifications"]), 1)
        self.assertFalse(second["has_more"])
        only_session = center.history(category="market_session")
        self.assertEqual(only_session["total"], 1)
        self.assertEqual(center.history(unread_only=True)["total"], 3)
        center.mark_read([page["notifications"][0]["notification_id"]])
        self.assertEqual(center.history(unread_only=True)["total"], 2)

    def test_duplicate_tick_creates_one_record(self) -> None:
        center = self.build(channels={"email": False})
        asyncio.run(center.tick())
        clock = center._clock
        clock.advance(120)
        asyncio.run(center.tick())
        self.assertEqual(center.history()["total"], 1)

    def test_email_delivery_still_records_one_notification(self) -> None:
        sender = FakeSender()
        center = self.build(sender=sender, channels={"email": True})
        asyncio.run(center.tick())
        self.assertEqual(len(sender.calls), 1)
        record = center.history()["notifications"][0]
        self.assertEqual(record["status"], "delivered")
        self.assertEqual(record["notification_id"], record["key"])

    def test_failed_email_keeps_history_and_pending_state(self) -> None:
        sender = FakeSender([failure(retryable=True)])
        center = self.build(sender=sender, channels={"email": True})
        asyncio.run(center.tick())
        record = center.history()["notifications"][0]
        self.assertEqual(record["status"], "pending")
        self.assertEqual(record["attempts"], 1)
        self.assertTrue(record["next_retry_at"])
        self.assertEqual(center.history()["unread"], 1, "a pending alert is still unread")

    def test_channel_validation(self) -> None:
        center = self.build()
        with self.assertRaises(ValueError):
            center.update_channels({"sms": True})
        with self.assertRaises(ValueError):
            center.update_channels({"email": "yes"})
        channels = center.update_channels({"browser": True})
        self.assertTrue(channels["browser"])
        self.assertTrue(channels["in_app"])

    def test_webhook_url_refuses_unsafe_targets(self) -> None:
        for url in (
            "http://example.com/hook",
            "https://127.0.0.1/hook",
            "https://localhost/hook",
            "https://10.0.0.5/hook",
            "https://user:pass@example.com/hook",
            "https://[::1]/hook",
        ):
            self.assertTrue(validate_webhook_url(url, resolver=lambda *_: [(None, None, None, None, ("127.0.0.1", 0))]), url)
        public = validate_webhook_url(
            "https://example.com/hook",
            resolver=lambda *_: [(None, None, None, None, ("93.184.216.34", 0))],
        )
        self.assertEqual(public, "")

    def test_webhook_secret_is_never_returned(self) -> None:
        center = self.build()
        status = center.set_webhook("https://example.com/hook", "topsecret")
        self.assertTrue(status["configured"])
        self.assertTrue(status["secret_set"])
        self.assertNotIn("topsecret", str(status))
        self.assertNotIn("topsecret", str(center.status()))


if __name__ == "__main__":
    unittest.main()
