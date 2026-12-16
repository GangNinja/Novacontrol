"""Notification delivery reliability: retry, recovery, dead letter, duplicates.

These tests drive the real NotificationCenter with a fake sender and an
in-memory store. No SMTP server is contacted and no email leaves the machine.
"""

from __future__ import annotations

import asyncio
import json
import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from novacontrol.novamarket.notifications import NotificationCenter


class FakeStore:
    def __init__(self) -> None:
        self.data: dict[str, dict] = {}

    def read(self, namespace: str) -> dict:
        return json.loads(json.dumps(self.data.get(namespace) or {}))

    def write(self, namespace: str, payload: dict) -> None:
        self.data[namespace] = json.loads(json.dumps(payload))


class FakeSender:
    configured = True

    def __init__(self, results: list[dict] | None = None) -> None:
        self.results = list(results or [])
        self.calls: list[tuple[str, str, str]] = []

    def describe(self) -> str:
        return "fake SMTP"

    def diagnostics(self) -> dict:
        return {"configured": True, "valid": True, "problems": []}

    def send(self, recipient: str, subject: str, body: str) -> dict:
        self.calls.append((recipient, subject, body))
        if self.results:
            return dict(self.results.pop(0))
        return {
            "ok": True,
            "accepted": True,
            "detail": "accepted",
            "message_id": "<test@local>",
            "attempts": 1,
            "sent_at": "2026-12-13T00:00:00+00:00",
        }


def failure(retryable: bool) -> dict:
    return {
        "ok": False,
        "accepted": False,
        "detail": "ConnectionRefused after 3 attempt(s)",
        "error_type": "ConnectionError",
        "attempts": 3,
        "retryable": retryable,
        "sent_at": None,
    }


def make_service(price: str = "110") -> SimpleNamespace:
    return SimpleNamespace(
        config=SimpleNamespace(
            notifications_enabled=True,
            notification_email="ops@example.test",
            notify_market_open=False,
            notify_market_close=False,
            profit_alert_pct=5.0,
            loss_alert_pct=5.0,
            alert_lead_minutes=10,
            paused=False,
        ),
        state=SimpleNamespace(value="running"),
        portfolios_list=lambda limit=200: {"portfolios": [{"portfolio_id": "pf_test"}]},
        portfolio_detail=lambda portfolio_id: {
            "holdings": [
                {
                    "instrument_id": "XNSE:TEST",
                    "average_cost": "100",
                    "last_price": price,
                    "stale": False,
                }
            ]
        },
    )


class Clock:
    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int) -> None:
        self.now += timedelta(seconds=seconds)


START = datetime(2026, 12, 13, 9, 0, tzinfo=UTC)


def build(sender: FakeSender, store: FakeStore, clock: Clock) -> NotificationCenter:
    return NotificationCenter(
        make_service(),
        sender=sender,
        store=store,
        namespace="test.notifications",
        clock=clock,
    )


class DeliveryReliabilityTests(unittest.TestCase):
    def test_success_is_delivered_once_and_never_resent(self) -> None:
        sender, store, clock = FakeSender(), FakeStore(), Clock(START)
        center = build(sender, store, clock)

        first = asyncio.run(center.tick())
        self.assertTrue(first["ok"])
        self.assertEqual(len(first["sent"]), 1)
        self.assertEqual(len(sender.calls), 1)
        status = center.status()
        self.assertEqual(status["queue"]["delivered"], 1)
        self.assertEqual(status["sent_keys"], 1)

        clock.advance(120)
        second = asyncio.run(center.tick())
        self.assertEqual(second["sent"], [])
        self.assertEqual(len(sender.calls), 1)

    def test_temporary_failure_is_not_marked_sent_and_retries(self) -> None:
        sender = FakeSender([failure(retryable=True)])
        store, clock = FakeStore(), Clock(START)
        center = build(sender, store, clock)

        first = asyncio.run(center.tick())
        self.assertFalse(first["ok"])
        self.assertEqual(center.status()["sent_keys"], 0, "a failure must not count as sent")
        record = next(iter(center.status()["history"]))
        self.assertEqual(record["status"], "pending")
        self.assertTrue(record["next_retry_at"])

        # Past the 30 s tick throttle, but inside the 60 s retry backoff.
        clock.advance(31)
        early = asyncio.run(center.tick())
        self.assertEqual(len(sender.calls), 1)
        self.assertTrue(any(item.get("skipped") == "retry not due" for item in early["skipped"]))

        # After the backoff the same key is retried and delivered.
        clock.advance(120)
        second = asyncio.run(center.tick())
        self.assertTrue(second["ok"])
        self.assertEqual(len(sender.calls), 2)
        status = center.status()
        self.assertEqual(status["queue"]["delivered"], 1)
        self.assertEqual(status["sent_keys"], 1)

    def test_permanent_rejection_moves_to_dead_letter(self) -> None:
        sender = FakeSender([failure(retryable=False)])
        store, clock = FakeStore(), Clock(START)
        center = build(sender, store, clock)

        first = asyncio.run(center.tick())
        self.assertFalse(first["ok"])
        status = center.status()
        self.assertEqual(status["queue"]["permanently_failed"], 1)
        self.assertEqual(status["dead_letter_count"], 1)

        clock.advance(600)
        second = asyncio.run(center.tick())
        self.assertEqual(second["sent"], [])
        self.assertEqual(len(sender.calls), 1, "a permanent failure must not retry")

    def test_attempts_exhaust_into_permanent_failure(self) -> None:
        sender = FakeSender([failure(retryable=True) for _ in range(4)])
        store, clock = FakeStore(), Clock(START)
        center = build(sender, store, clock)

        for attempt in range(4):
            asyncio.run(center.tick())
            clock.advance(1000)
        status = center.status()
        self.assertEqual(len(sender.calls), 4)
        self.assertEqual(status["queue"]["permanently_failed"], 1)
        self.assertEqual(status["queue"]["pending"], 0)

        asyncio.run(center.tick())
        self.assertEqual(len(sender.calls), 4)

    def test_restart_keeps_pending_and_delivered_state(self) -> None:
        sender = FakeSender([failure(retryable=True)])
        store, clock = FakeStore(), Clock(START)
        first = build(sender, store, clock)
        asyncio.run(first.tick())
        self.assertEqual(first.status()["queue"]["pending"], 1)

        clock.advance(120)
        restarted = build(sender, store, clock)
        result = asyncio.run(restarted.tick())
        self.assertTrue(result["ok"])
        self.assertEqual(len(sender.calls), 2)

        again = build(FakeSender(), store, clock)
        clock.advance(120)
        result = asyncio.run(again.tick())
        self.assertEqual(result["sent"], [], "a delivered alert stays delivered after reload")
        self.assertEqual(again.status()["queue"]["delivered"], 1)

    def test_test_send_failure_is_failed_not_delivered(self) -> None:
        sender = FakeSender([failure(retryable=True)])
        store, clock = FakeStore(), Clock(START)
        center = build(sender, store, clock)

        result = asyncio.run(center.send_test())
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], "failed")
        self.assertEqual(center.status()["sent_keys"], 0)
        self.assertEqual(center.status()["queue"]["failed"], 1)


if __name__ == "__main__":
    unittest.main()
