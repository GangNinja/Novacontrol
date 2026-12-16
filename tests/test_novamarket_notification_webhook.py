"""Webhook delivery from real alerts, retries, dead letter and wire security."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import unittest
from unittest import mock

from novacontrol.novamarket.notifications import NotificationCenter, WebhookSender
from test_novamarket_notification_delivery import Clock, FakeSender, FakeStore, START, make_service

PUBLIC = "https://hooks.example.com/novamarket"


class FakeWebhook:
    def __init__(self, results=None):
        self.results = list(results or [])
        self.calls = []

    def validate(self, url):
        return "" if url.startswith("https://") else "the webhook URL must use https"

    def send(self, url, secret, payload, *, idempotency_key):
        self.calls.append({"url": url, "secret": secret, "payload": payload, "key": idempotency_key})
        if self.results:
            return self.results.pop(0)
        return {"ok": True, "retryable": False, "detail": "webhook accepted"}


class FakeConnection:
    def __init__(self, status=204, body=b"", error=None):
        self.status = status
        self.body = body
        self.error = error
        self.request_args = None
        self.closed = False

    def request(self, method, path, body=None, headers=None):
        self.request_args = {"method": method, "path": path, "body": body, "headers": dict(headers or {})}

    def getresponse(self):
        if self.error:
            raise self.error
        connection = self

        class Response:
            status = connection.status

            def read(self, _size):
                return connection.body

        return Response()

    def close(self):
        self.closed = True


class WebhookLifecycleTests(unittest.TestCase):
    def build(self, webhook=None, store=None, clock=None, email_sender=None):
        service = make_service()
        center = NotificationCenter(
            service,
            sender=email_sender or FakeSender(),
            store=store or FakeStore(),
            namespace="webhook",
            clock=clock or Clock(START),
            webhook_sender=webhook or FakeWebhook(),
        )
        center.update_channels({"webhook": True})
        center.set_webhook(PUBLIC, "signing-secret")
        return center

    def test_generated_alert_reaches_webhook_once(self) -> None:
        webhook = FakeWebhook()
        center = self.build(webhook=webhook)
        result = asyncio.run(center.tick())
        self.assertTrue(result["ok"])
        self.assertEqual(len(webhook.calls), 1, "one real alert must produce one webhook call")
        call = webhook.calls[0]
        self.assertEqual(call["url"], PUBLIC)
        self.assertEqual(call["key"], call["payload"]["notification_id"])
        self.assertEqual(call["payload"]["category"], "position")
        record = center.history()["notifications"][0]
        self.assertEqual(record["webhook_status"], "delivered")
        self.assertEqual(record["webhook_attempts"], 1)
        self.assertNotIn("signing-secret", str(record))

        clock = center._clock
        clock.advance(120)
        asyncio.run(center.tick())
        self.assertEqual(len(webhook.calls), 1, "a delivered webhook is never resent")

    def test_retry_then_dead_letter_and_email_stays_delivered(self) -> None:
        failure = {"ok": False, "retryable": True, "detail": "HTTP 503 busy"}
        webhook = FakeWebhook([failure, failure, failure, failure])
        center = self.build(webhook=webhook)
        asyncio.run(center.tick())
        record = center.history()["notifications"][0]
        self.assertEqual(record["webhook_status"], "pending")
        self.assertEqual(record["webhook_attempts"], 1)
        self.assertEqual(record["status"], "delivered", "webhook failure must not block email")

        for delay in (120, 400, 1000):
            center._clock.advance(delay)
            asyncio.run(center.tick())
        record = center.history()["notifications"][0]
        self.assertEqual(record["webhook_status"], "permanently_failed")
        self.assertEqual(record["webhook_attempts"], 4)
        self.assertEqual(center.status()["webhook_queue"]["dead_letter"], 1)
        self.assertEqual(center.status()["queue"]["delivered"], 1)

    def test_permanent_refusal_is_dead_lettered_immediately(self) -> None:
        webhook = FakeWebhook([{"ok": False, "retryable": False, "detail": "the webhook address 10.0.0.1 is not routable"}])
        center = self.build(webhook=webhook)
        asyncio.run(center.tick())
        record = center.history()["notifications"][0]
        self.assertEqual(record["webhook_status"], "permanently_failed")
        self.assertEqual(len(webhook.calls), 1)
        self.assertEqual(center.history()["unread"], 1, "in-app history is independent")

    def test_pending_retry_survives_reload(self) -> None:
        store = FakeStore()
        clock = Clock(START)
        first = self.build(store=store, clock=clock, webhook=FakeWebhook([{"ok": False, "retryable": True, "detail": "timeout"}]))
        asyncio.run(first.tick())
        self.assertEqual(first.history()["notifications"][0]["webhook_status"], "pending")
        notification_id = first.history()["notifications"][0]["notification_id"]

        retry = FakeWebhook()
        clock.advance(120)
        second = NotificationCenter(
            make_service(),
            sender=FakeSender(),
            store=store,
            namespace="webhook",
            clock=clock,
            webhook_sender=retry,
        )
        self.assertTrue(second.channels()["webhook"], "consent survives reload")
        asyncio.run(second.tick())
        self.assertEqual(len(retry.calls), 1)
        self.assertEqual(retry.calls[0]["key"], notification_id)
        record = second.history()["notifications"][0]
        self.assertEqual(record["webhook_attempts"], 2)
        self.assertEqual(record["webhook_status"], "delivered")

    def test_disabled_or_ineligible_webhook_gets_no_attempt(self) -> None:
        webhook = FakeWebhook()
        center = self.build(webhook=webhook)
        center.update_channels({"webhook": False})
        asyncio.run(center.tick())
        self.assertEqual(webhook.calls, [])

        allowed = FakeWebhook()
        center = self.build(webhook=allowed)
        center.set_webhook(PUBLIC, "signing-secret", ["market_session"])
        asyncio.run(center.tick())
        self.assertEqual(allowed.calls, [], "position alerts are not in the chosen categories")

    def test_webhook_without_secret_is_dead_lettered(self) -> None:
        center = self.build(webhook=FakeWebhook())
        center.set_webhook("", "")
        center.set_webhook(PUBLIC, "")
        asyncio.run(center.tick())
        record = center.history()["notifications"][0]
        self.assertEqual(record["webhook_status"], "permanently_failed")
        self.assertIn("secret is missing", record["webhook_error"])


class WebhookWireTests(unittest.TestCase):
    def test_signature_and_idempotency_headers(self) -> None:
        connection = FakeConnection()
        sender = WebhookSender(
            resolver=lambda *_: [(None, None, None, None, ("93.184.216.34", 0))],
            connection_factory=lambda *args, **kwargs: connection,
        )
        result = sender.send(PUBLIC, "top-secret", {"b": 2, "a": 1}, idempotency_key="position:RELIANCE:2026-12-13")
        self.assertTrue(result["ok"])
        body = json.dumps({"a": 1, "b": 2}, sort_keys=True).encode()
        expected = "sha256=" + hmac.new(b"top-secret", body, hashlib.sha256).hexdigest()
        headers = connection.request_args["headers"]
        self.assertEqual(headers["X-NovaMarket-Signature"], expected)
        self.assertEqual(headers["X-NovaMarket-Idempotency-Key"], "position:RELIANCE:2026-12-13")
        self.assertEqual(connection.request_args["body"], body)
        self.assertTrue(connection.closed)

    def test_redirect_is_not_followed(self) -> None:
        connection = FakeConnection(status=302, body=b"")
        sender = WebhookSender(
            resolver=lambda *_: [(None, None, None, None, ("93.184.216.34", 0))],
            connection_factory=lambda *args, **kwargs: connection,
        )
        result = sender.send(PUBLIC, "s", {}, idempotency_key="k")
        self.assertFalse(result["ok"])
        self.assertFalse(result["retryable"])
        self.assertEqual(result["status"], 302)

    def test_timeout_is_retryable(self) -> None:
        connection = FakeConnection(error=TimeoutError("timed out"))
        sender = WebhookSender(
            resolver=lambda *_: [(None, None, None, None, ("93.184.216.34", 0))],
            connection_factory=lambda *args, **kwargs: connection,
        )
        result = sender.send(PUBLIC, "s", {}, idempotency_key="k")
        self.assertFalse(result["ok"])
        self.assertTrue(result["retryable"])

    def test_ssrf_guards_cover_all_non_public_ranges(self) -> None:
        sender = WebhookSender()
        for address in ("10.1.2.3", "172.16.0.9", "192.168.1.5", "169.254.169.254", "240.0.0.1", "0.0.0.0", "::1", "fd00::1"):
            with mock.patch(
                "socket.getaddrinfo", return_value=[(None, None, None, None, (address, 0))]
            ):
                self.assertNotEqual(sender.validate(PUBLIC), "", address)


if __name__ == "__main__":
    unittest.main()
