"""Focused tests for the live NSE/BSE universe and notification runtime."""

from __future__ import annotations

import asyncio
import json
import smtplib
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest import mock
from zoneinfo import ZoneInfo

from novacontrol.novamarket.config import NovaMarketConfig
from novacontrol.novamarket.marketdata.models import Instrument
from novacontrol.novamarket.marketdata.universe import (
    build_indian_universe,
    parse_nse_equity_csv,
)
from novacontrol.novamarket.notifications import (
    EmailTransportConfig,
    NotificationCenter,
    SmtpEmailSender,
    market_session_snapshot,
)

NSE_SAMPLE = """SYMBOL,NAME OF COMPANY,SERIES,DATE OF LISTING,PAID UP VALUE,MARKET LOT,ISIN NUMBER,FACE VALUE
RELIANCE,Reliance Industries Limited,EQ,29-NOV-1995,10,250,INE002A01018,10
M&M,Mahindra & Mahindra Limited,EQ,29-NOV-1995,5,700,INE101A01026,5
INFY,Infosys Limited,BE,08-FEB-1995,5,400,INE009A01021,5
"""


class UniverseReaderTests(unittest.TestCase):
    def test_nse_parser_keeps_only_active_equity_rows_and_allows_ampersand(self) -> None:
        rows = parse_nse_equity_csv(NSE_SAMPLE)
        self.assertEqual([row.symbol for row in rows], ["RELIANCE", "M&M"])
        self.assertEqual(rows[1].provider_symbol, "M&M.NS")
        instrument = Instrument.create(
            symbol="M&M",
            name="Mahindra & Mahindra Limited",
            exchange="NSE",
            mic="XNSE",
            currency="INR",
            timezone="Asia/Kolkata",
            provider_symbols={"yahoo": "M&M.NS"},
        )
        self.assertEqual(instrument.instrument_id, "XNSE:M&M")

    def test_bse_cross_listings_are_built_when_the_bse_catalogue_is_unavailable(self) -> None:
        plan = build_indian_universe(nse_text=NSE_SAMPLE, bse_text="[]")
        self.assertEqual(plan.nse_count, 2)
        self.assertEqual(plan.bse_count, 2)
        self.assertEqual(
            {(row.mic, row.symbol) for row in plan.members},
            {
                ("XNSE", "RELIANCE"),
                ("XNSE", "M&M"),
                ("XBOM", "RELIANCE"),
                ("XBOM", "M&M"),
            },
        )
        self.assertIn("BSE catalogue unavailable", plan.errors[0])
        self.assertIn("cross-listings", plan.coverage)


class SessionSnapshotTests(unittest.TestCase):
    def test_the_snapshot_names_the_exchange_and_the_session(self) -> None:
        moment = datetime(2026, 11, 4, 9, 6, tzinfo=ZoneInfo("Asia/Kolkata"))
        snapshot = market_session_snapshot(moment)
        self.assertEqual(snapshot["exchange"], "NSE/BSE")
        self.assertEqual(snapshot["state"], "pre_open")
        self.assertEqual(snapshot["label"], "NSE/BSE STOCK MARKET: PRE-OPEN")
        self.assertTrue(str(snapshot["next_open"]).startswith("2026-11-04T09:15:00"))


class FakeSender:
    configured = True

    def __init__(self) -> None:
        self.messages: list[tuple[str, str, str]] = []

    def describe(self) -> str:
        return "fake SMTP"

    def send(self, recipient: str, subject: str, body: str) -> dict[str, object]:
        self.messages.append((recipient, subject, body))
        return {"ok": True, "detail": "delivered", "sent_at": "2026-11-04T03:36:00+00:00"}


class FakeService:
    state = SimpleNamespace(value="running")

    def __init__(self, config: NovaMarketConfig) -> None:
        self.config = config

    def portfolios_list(self, *, limit: int = 50) -> dict[str, object]:
        return {"portfolios": [{"portfolio_id": "pf-1"}]}

    def portfolio_detail(self, portfolio_id: str) -> dict[str, object]:
        self.assertion = portfolio_id
        return {
            "holdings": [
                {
                    "instrument_id": "XNSE:RELIANCE",
                    "average_cost": "100.00",
                    "last_price": "110.00",
                    "stale": False,
                }
            ]
        }


class NotificationRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_pre_open_and_profit_threshold_send_real_messages(self) -> None:
        sender = FakeSender()
        config = NovaMarketConfig(
            notification_email="ops@example.test",
            profit_alert_pct=5.0,
            loss_alert_pct=3.0,
            alert_lead_minutes=10,
        )
        center = NotificationCenter(
            FakeService(config),
            sender=sender,
            clock=lambda: datetime(2026, 11, 4, 9, 6, tzinfo=ZoneInfo("Asia/Kolkata")),
        )
        result = await center.tick()
        self.assertTrue(result["ok"])
        subjects = [message[1] for message in sender.messages]
        self.assertEqual(len(subjects), 2)
        self.assertTrue(any("opens in" in subject for subject in subjects))
        self.assertTrue(any("profit alert" in subject for subject in subjects))
        self.assertTrue(all(message[0] == "ops@example.test" for message in sender.messages))

    async def test_pause_skips_without_sending(self) -> None:
        sender = FakeSender()
        center = NotificationCenter(
            FakeService(
                NovaMarketConfig(
                    notification_email="ops@example.test",
                    paused=True,
                )
            ),
            sender=sender,
        )
        result = await center.tick()
        self.assertEqual(result["skipped"], "runtime paused")
        self.assertEqual(sender.messages, [])

    async def test_successful_alert_keys_are_not_sent_twice(self) -> None:
        sender = FakeSender()
        clock = lambda: datetime(2026, 11, 4, 9, 6, tzinfo=ZoneInfo("Asia/Kolkata"))
        center = NotificationCenter(
            FakeService(
                NovaMarketConfig(
                    notification_email="ops@example.test",
                    profit_alert_pct=5.0,
                    loss_alert_pct=3.0,
                    alert_lead_minutes=10,
                )
            ),
            sender=sender,
            clock=clock,
        )
        first = await center.tick()
        self.assertEqual(len(first["sent"]), 2)
        # Advance past the 30-second monitor throttle but keep the same
        # session/position keys: the already-sent ledger must suppress repeats.
        center._clock = lambda: datetime(2026, 11, 4, 9, 7, tzinfo=ZoneInfo("Asia/Kolkata"))
        second = await center.tick()
        self.assertEqual(second["sent"], [])
        self.assertEqual(len(sender.messages), 2)

    def test_email_transport_reads_the_server_environment(self) -> None:
        config = EmailTransportConfig.from_environment(
            {
                "NOVAMARKET_SMTP_HOST": "smtp.example.test",
                "NOVAMARKET_SMTP_PORT": "465",
                "NOVAMARKET_SMTP_FROM": "desk@example.test",
                "NOVAMARKET_SMTP_TLS": "false",
            }
        )
        self.assertTrue(config.configured)
        self.assertEqual(config.port, 465)
        self.assertFalse(config.use_tls)
        diagnostics = config.diagnostics()
        self.assertTrue(diagnostics["valid"])
        self.assertEqual(diagnostics["tls_mode"], "implicit_tls")
        self.assertNotIn("desk@example.test", str(diagnostics))

    def test_email_diagnostics_reports_missing_fields_without_values(self) -> None:
        config = EmailTransportConfig.from_environment(
            {
                "NOVAMARKET_SMTP_HOST": "smtp.example.test",
                "NOVAMARKET_SMTP_USER": "user@example.test",
            }
        )
        diagnostics = config.diagnostics()
        self.assertFalse(diagnostics["valid"])
        self.assertFalse(diagnostics["password_configured"])
        self.assertIn("SMTP username and password must be configured together", diagnostics["problems"])
        self.assertNotIn("user@example.test", str(diagnostics))


class FakeSmtpClient:
    """A deterministic SMTP transaction used only by notification tests."""

    def __init__(
        self,
        *,
        mail_code: int = 250,
        rcpt_code: int = 250,
        data_code: int = 250,
        login_error: Exception | None = None,
        data_error: Exception | None = None,
    ) -> None:
        self.mail_code = mail_code
        self.rcpt_code = rcpt_code
        self.data_code = data_code
        self.login_error = login_error
        self.data_error = data_error
        self.payload = b""
        self.calls: list[str] = []

    def ehlo(self) -> tuple[int, bytes]:
        self.calls.append("ehlo")
        return 250, b"2.0.0 hello"

    def starttls(self, *, context: object | None = None) -> tuple[int, bytes]:
        self.calls.append("starttls")
        return 220, b"2.0.0 ready"

    def login(self, username: str, password: str) -> tuple[int, bytes]:
        self.calls.append("login")
        if self.login_error is not None:
            raise self.login_error
        return 235, b"2.7.0 authenticated"

    def mail(self, sender: str) -> tuple[int, bytes]:
        self.calls.append("mail")
        return self.mail_code, b"2.1.0 sender accepted"

    def rcpt(self, recipient: str) -> tuple[int, bytes]:
        self.calls.append("rcpt")
        return self.rcpt_code, b"2.1.5 recipient accepted"

    def data(self, payload: bytes) -> tuple[int, bytes]:
        self.calls.append("data")
        if self.data_error is not None:
            raise self.data_error
        self.payload = payload
        return self.data_code, b"2.0.0 queued as test-queue-id"

    def quit(self) -> tuple[int, bytes]:
        self.calls.append("quit")
        return 221, b"2.0.0 bye"

    def close(self) -> None:
        self.calls.append("close")


class SmtpSenderTests(unittest.TestCase):
    def _sender(self, **kwargs: object) -> SmtpEmailSender:
        config = EmailTransportConfig(
            host="smtp.example.test",
            port=587,
            username="sender@example.test",
            password="super-secret-password",
            sender="Desk <desk@example.test>",
            use_tls=True,
        )
        return SmtpEmailSender(
            config,
            max_attempts=int(kwargs.get("max_attempts", 3)),
            backoff_seconds=0.0,
        )

    def test_success_captures_message_id_and_server_response(self) -> None:
        client = FakeSmtpClient()
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", return_value=client):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertTrue(result["ok"])
        self.assertTrue(result["accepted"])
        self.assertEqual(result["smtp_code"], 250)
        self.assertIn("queued as test-queue-id", result["smtp_response"])
        self.assertTrue(result["message_id"].startswith("<"))
        self.assertEqual(result["attempts"], 1)
        self.assertIn(b"Message-ID: ", client.payload)
        self.assertNotIn("super-secret-password", json.dumps(result))

    def test_unconfigured_transport_returns_a_configuration_failure(self) -> None:
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP") as smtp:
            result = SmtpEmailSender(EmailTransportConfig()).send(
                "ops@example.test", "subject", "body"
            )
        self.assertFalse(result["ok"])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["attempts"], 0)
        smtp.assert_not_called()

    def test_connection_timeout_is_retried_then_succeeds(self) -> None:
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", side_effect=[TimeoutError("connect timeout"), FakeSmtpClient()]):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertTrue(result["ok"])
        self.assertEqual(result["attempts"], 2)

    def test_transient_disconnect_is_retried_then_succeeds(self) -> None:
        first = FakeSmtpClient(data_error=TimeoutError("temporary timeout"))
        second = FakeSmtpClient()
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", side_effect=[first, second]):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertTrue(result["ok"])
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(second.calls[-1], "quit")

    def test_temporary_451_is_retried_with_a_bound(self) -> None:
        clients = [FakeSmtpClient(data_code=451) for _ in range(3)]
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", side_effect=clients):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"], 3)
        self.assertEqual(result["smtp_code"], 451)

    def test_permanent_550_is_not_retried(self) -> None:
        client = FakeSmtpClient(data_code=550)
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", return_value=client):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["smtp_code"], 550)

    def test_authentication_failure_is_not_retried_or_leaked(self) -> None:
        client = FakeSmtpClient(
            login_error=smtplib.SMTPAuthenticationError(535, b"5.7.8 bad credentials")
        )
        with mock.patch("novacontrol.novamarket.notifications.smtplib.SMTP", return_value=client):
            result = self._sender().send("ops@example.test", "subject", "body")
        self.assertFalse(result["ok"])
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["smtp_code"], 535)
        self.assertNotIn("super-secret-password", json.dumps(result))

    def test_test_delivery_records_accepted_evidence(self) -> None:
        class EvidenceSender(FakeSender):
            def send(self, recipient: str, subject: str, body: str) -> dict[str, object]:
                return {
                    "ok": True,
                    "accepted": True,
                    "detail": "SMTP accepted; inbox not confirmed",
                    "message_id": "<test@example.test>",
                    "smtp_code": 250,
                    "smtp_response": "2.0.0 queued",
                    "attempts": 1,
                    "sent_at": "2026-11-04T03:36:00+00:00",
                }

        center = NotificationCenter(
            FakeService(NovaMarketConfig(notification_email="ops@example.test")),
            sender=EvidenceSender(),
        )
        result = asyncio.run(center.send_test())
        self.assertTrue(result["accepted"])
        status = center.status()
        self.assertEqual(status["last_delivery"]["message_id"], "<test@example.test>")
        self.assertEqual(status["last_delivery"]["smtp_code"], 250)
        self.assertNotIn("super-secret-password", json.dumps(status))


if __name__ == "__main__":
    unittest.main()
