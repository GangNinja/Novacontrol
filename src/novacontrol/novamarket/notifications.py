"""Operator email notifications for the NovaMarket runtime.

Two kinds of message leave this module, and only two:

* a **session alert** five to thirty minutes before the verified NSE/BSE open or
  close (default ten);
* a **position alert** when a held stock's unrealised move crosses the
  operator's configured profit or loss threshold.

The email transport is SMTP. Credentials come from the server environment; the
configuration stores only the recipient and the thresholds. A missing SMTP
configuration is reported as ``smtp_configured: false`` and no message is
pretended to have been sent.

The monitor is deliberately ordinary: no trade is sent, no broker is contacted,
and the paper-only boundary is restated in every message.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import json
import os
import smtplib
import socket
import ssl
import time
import http.client
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr
from pathlib import Path
from typing import Any

from novacontrol.novamarket.marketdata.calendar import (
    SessionState,
    calendar_by_mic,
)
from novacontrol.novamarket.marketdata.session_schedule import plan_market_refresh

#: Cross-tick retry policy. The SMTP sender already retries a temporary
#: failure three times in one attempt; these delays decide when the next tick
#: may try again. After the last attempt the alert becomes permanently failed
#: and is moved to the dead-letter map. It is never silently marked as sent.
_MAX_DELIVERY_ATTEMPTS = 4
_RETRY_DELAYS_SECONDS = (60, 300, 900)
_RECORD_LIMIT = 500
_DEFAULT_CHANNELS = {"in_app": True, "email": True, "browser": False, "webhook": False}
_DEFAULT_WEBHOOK_CATEGORIES = ("market_session", "position")
_WEBHOOK_CATEGORIES = {"market_session", "position", "test"}
_WEBHOOK_MAX_ATTEMPTS = 4

_SMTP_ENV = {
    "host": "NOVAMARKET_SMTP_HOST",
    "port": "NOVAMARKET_SMTP_PORT",
    "username": "NOVAMARKET_SMTP_USER",
    "password": "NOVAMARKET_SMTP_PASSWORD",
    "sender": "NOVAMARKET_SMTP_FROM",
    "tls": "NOVAMARKET_SMTP_TLS",
}


@dataclass(frozen=True, slots=True)
class EmailTransportConfig:
    host: str = ""
    port: int = 587
    username: str = ""
    password: str = ""
    sender: str = ""
    use_tls: bool = True

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] | None = None) -> EmailTransportConfig:
        values = os.environ if environ is None else environ
        port_text = str(values.get(_SMTP_ENV["port"], "587") or "587").strip()
        try:
            port = int(port_text)
        except ValueError:
            port = 587
        tls_text = str(values.get(_SMTP_ENV["tls"], "true") or "true").strip().lower()
        return cls(
            host=str(values.get(_SMTP_ENV["host"], "") or "").strip(),
            port=port,
            username=str(values.get(_SMTP_ENV["username"], "") or "").strip(),
            password=str(values.get(_SMTP_ENV["password"], "") or ""),
            sender=str(values.get(_SMTP_ENV["sender"], "") or "").strip(),
            use_tls=tls_text not in {"0", "false", "no", "off"},
        )

    @property
    def configured(self) -> bool:
        return bool(self.host and self.sender)

    def describe(self) -> str:
        if not self.configured:
            return (
                "SMTP is not configured. Set NOVAMARKET_SMTP_HOST and "
                "NOVAMARKET_SMTP_FROM (plus user/password if required)."
            )
        return f"{self.host}:{self.port} as {self.sender}"

    def diagnostics(self) -> dict[str, Any]:
        """Report whether each field is present without revealing its value."""

        problems: list[str] = []
        if not self.host:
            problems.append("NOVAMARKET_SMTP_HOST is not set")
        if not self.sender:
            problems.append("NOVAMARKET_SMTP_FROM is not set")
        if bool(self.username) != bool(self.password):
            problems.append("SMTP username and password must be configured together")
        if not 1 <= self.port <= 65535:
            problems.append("NOVAMARKET_SMTP_PORT is outside 1-65535")
        if self.port == 465:
            tls_mode = "implicit_tls"
        elif self.use_tls:
            tls_mode = "starttls"
        else:
            tls_mode = "none"
        return {
            "configured": self.configured,
            "valid": self.configured and not problems,
            "host_configured": bool(self.host),
            "port": self.port,
            "username_configured": bool(self.username),
            "password_configured": bool(self.password),
            "sender_configured": bool(self.sender),
            "tls_mode": tls_mode,
            "problems": problems,
        }


class SmtpEmailSender:
    """Small synchronous SMTP sender, called from a worker thread.

    The return value is evidence, not a delivery claim: ``accepted`` means the
    SMTP server accepted the message for delivery, while ``message_id`` and the
    final SMTP response make the handoff auditable.  Only a receipt in an inbox
    can establish actual delivery.
    """

    def __init__(
        self,
        config: EmailTransportConfig | None = None,
        *,
        max_attempts: int = 3,
        backoff_seconds: float = 0.5,
    ) -> None:
        self.config = config or EmailTransportConfig.from_environment()
        self._max_attempts = max(1, int(max_attempts))
        self._backoff_seconds = max(0.0, float(backoff_seconds))

    @property
    def configured(self) -> bool:
        return self.config.configured

    def describe(self) -> str:
        return self.config.describe()

    def diagnostics(self) -> dict[str, Any]:
        return self.config.diagnostics()

    def _failure(
        self,
        exc: BaseException,
        *,
        attempts: int,
        retryable: bool,
        message_id: str = "",
        code: int | None = None,
        response: bytes | str = b"",
    ) -> dict[str, Any]:
        """Return sanitized failure evidence; never include the password."""

        if code is None and isinstance(exc, smtplib.SMTPResponseException):
            code = int(exc.smtp_code)
        text = response or (
            exc.smtp_error if isinstance(exc, smtplib.SMTPResponseException) else b""
        )
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        text = " ".join(str(text).split())[:500]
        return {
            "ok": False,
            "accepted": False,
            "detail": f"{type(exc).__name__} after {attempts} attempt(s)",
            "error_type": type(exc).__name__,
            "smtp_code": code,
            "smtp_response": text,
            "message_id": message_id,
            "attempts": attempts,
            "retryable": retryable,
            "sent_at": None,
        }

    def _send_once(self, recipient: str, message: EmailMessage) -> dict[str, Any]:
        """One SMTP transaction, with the server's final response captured."""

        from_address = parseaddr(self.config.sender)[1] or self.config.sender
        client: smtplib.SMTP
        if self.config.port == 465:
            client = smtplib.SMTP_SSL(
                self.config.host,
                self.config.port,
                timeout=20,
                context=ssl.create_default_context(),
            )
        else:
            client = smtplib.SMTP(self.config.host, self.config.port, timeout=20)
        try:
            client.ehlo()
            if self.config.use_tls and self.config.port != 465:
                client.starttls(context=ssl.create_default_context())
                client.ehlo()
            if self.config.username:
                client.login(self.config.username, self.config.password)
            # MAIL FROM/RCPT TO are envelope probes, not a sent message.  The
            # DATA response is the server's acceptance of the message.
            code, response = client.mail(from_address)
            if code != 250:
                raise smtplib.SMTPResponseException(code, response)
            code, response = client.rcpt(recipient)
            if code not in {250, 251}:
                raise smtplib.SMTPResponseException(code, response)
            code, response = client.data(message.as_bytes())
            if code != 250:
                raise smtplib.SMTPResponseException(code, response)
        finally:
            try:
                client.quit()
            except Exception:  # noqa: BLE001 - closing must not mask the result
                try:
                    client.close()
                except Exception:
                    pass
        return {
            "ok": True,
            "accepted": True,
            "detail": (
                f"SMTP server accepted the message for {recipient}; "
                "inbox delivery is not confirmed"
            ),
            "smtp_code": code,
            "smtp_response": response.decode("utf-8", "replace")[:500],
            "message_id": str(message["Message-ID"]),
            "attempts": 0,
            "sent_at": datetime.now(UTC).isoformat(),
        }

    def send(self, recipient: str, subject: str, body: str) -> dict[str, Any]:
        if not self.configured:
            return {
                "ok": False,
                "accepted": False,
                "detail": self.config.describe(),
                "sent_at": None,
                "attempts": 0,
            }
        if not recipient or "@" not in recipient:
            return {
                "ok": False,
                "accepted": False,
                "detail": "a notification email is required",
                "sent_at": None,
                "attempts": 0,
            }
        message = EmailMessage()
        message["From"] = self.config.sender
        message["To"] = recipient
        message["Subject"] = subject
        sender_domain = parseaddr(self.config.sender)[1].rsplit("@", 1)[-1] or None
        message["Message-ID"] = make_msgid(domain=sender_domain)
        message.set_content(body)
        message_id = str(message["Message-ID"])
        last_error: BaseException | None = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                result = self._send_once(recipient, message)
                result["attempts"] = attempt
                return result
            except Exception as exc:  # noqa: BLE001 - delivery failure is reported
                last_error = exc
                if isinstance(exc, smtplib.SMTPResponseException):
                    # Authentication and permanent 5xx rejections must not be
                    # retried.  A 4xx response is a temporary server failure.
                    retryable = 400 <= int(exc.smtp_code) < 500
                else:
                    retryable = isinstance(
                        exc,
                        (
                            smtplib.SMTPServerDisconnected,
                            smtplib.SMTPConnectError,
                            TimeoutError,
                            ConnectionError,
                        ),
                    ) or (
                        isinstance(exc, OSError)
                        and not isinstance(exc, smtplib.SMTPException)
                    )
                if not retryable or attempt >= self._max_attempts:
                    return self._failure(
                        exc,
                        attempts=attempt,
                        retryable=retryable,
                        message_id=message_id,
                    )
                if self._backoff_seconds:
                    time.sleep(self._backoff_seconds * (2 ** (attempt - 1)))
        assert last_error is not None
        return self._failure(
            last_error,
            attempts=self._max_attempts,
            retryable=False,
            message_id=message_id,
        )


def validate_webhook_url(url: str, *, resolver: Any = socket.getaddrinfo) -> str:
    """Return an empty string when the URL is safe, else a refusal reason.

    HTTPS only, no credentials in the URL, and every resolved address must be
    public. This blocks loopback, private, link-local and reserved targets,
    including a hostname that resolves to one (DNS rebinding at send time is
    blocked again by resolving here immediately before the request).
    """

    parts = urlsplit(str(url or "").strip())
    if parts.scheme != "https":
        return "the webhook URL must use https"
    if parts.username or parts.password:
        return "credentials in the webhook URL are not allowed"
    host = parts.hostname
    if not host:
        return "the webhook URL has no host"
    try:
        infos = resolver(host, None)
    except OSError:
        return "the webhook host does not resolve"
    for info in infos:
        try:
            address = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        except ValueError:
            return "the webhook host resolved to an invalid address"
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            return f"the webhook address {address} is not routable"
    return ""


class WebhookSender:
    """Signed HTTPS webhook delivery with no redirects and a short timeout."""

    def __init__(
        self,
        *,
        resolver: Any = socket.getaddrinfo,
        timeout: float = 5.0,
        connection_factory: Any | None = None,
    ) -> None:
        self._resolver = resolver
        self._timeout = timeout
        self._connection_factory = connection_factory or http.client.HTTPSConnection

    def validate(self, url: str) -> str:
        return validate_webhook_url(url, resolver=self._resolver)

    def send(self, url: str, secret: str, payload: Mapping[str, Any], *, idempotency_key: str) -> dict[str, Any]:
        refusal = self.validate(url)
        if refusal:
            return {"ok": False, "retryable": False, "detail": refusal}
        parts = urlsplit(url)
        body = json.dumps(dict(payload), sort_keys=True).encode()
        signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        connection = self._connection_factory(str(parts.hostname or ""), parts.port or 443, timeout=self._timeout)
        try:
            connection.request(
                "POST",
                parts.path or "/",
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "NovaMarket-Webhook/1.0",
                    "X-NovaMarket-Signature": f"sha256={signature}",
                    "X-NovaMarket-Idempotency-Key": idempotency_key,
                },
            )
            response = connection.getresponse()
            text = response.read(500).decode("utf-8", "replace")
            if 200 <= response.status < 300:
                return {"ok": True, "retryable": False, "status": response.status, "detail": "webhook accepted"}
            return {
                "ok": False,
                "retryable": response.status >= 500 or response.status in {408, 429},
                "status": response.status,
                "detail": f"HTTP {response.status} {text}"[:300],
            }
        except (OSError, TimeoutError, http.client.HTTPException) as exc:
            return {"ok": False, "retryable": True, "status": None, "detail": f"{type(exc).__name__}: {exc}"[:300]}
        finally:
            connection.close()


def _parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return datetime.min.replace(tzinfo=UTC)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def market_session_snapshot(moment: datetime | None = None) -> dict[str, Any]:
    """The NSE/BSE session, with the calendar's own reason for its answer."""
    now = moment or datetime.now(UTC)
    calendar = calendar_by_mic("XNSE")
    refresh = plan_market_refresh(now, calendar=calendar).to_dict()
    if calendar is None:
        return {
            "exchange": "NSE/BSE",
            "state": "unknown",
            "label": "NSE/BSE SESSION UNKNOWN",
            "as_of": now.isoformat(),
            "coverage": False,
            "detail": "no verified NSE/BSE calendar is installed",
            "refresh": refresh,
        }
    local = calendar.local(now)
    state = calendar.state(now)
    bounds = calendar.session_bounds(local.date())
    opening = calendar.next_session_open(now)
    closing = bounds[1] if bounds and bounds[1] > now else None
    labels = {
        SessionState.OPEN: "NSE/BSE MARKET OPEN",
        SessionState.PRE_OPEN: "NSE/BSE STOCK MARKET: PRE-OPEN",
        SessionState.CLOSED: "NSE/BSE MARKET CLOSED",
        SessionState.WEEKEND: "NSE/BSE WEEKEND — CLOSED",
        SessionState.HOLIDAY: "NSE/BSE HOLIDAY — CLOSED",
        SessionState.UNKNOWN: "NSE/BSE SESSION UNKNOWN",
        SessionState.CONTINUOUS: "NSE/BSE CONTINUOUS",
    }
    return {
        "exchange": "NSE/BSE",
        "state": state.value,
        "label": labels.get(state, "NSE/BSE SESSION UNKNOWN"),
        "as_of": now.isoformat(),
        "local_time": local.isoformat(),
        "timezone": calendar.timezone,
        "coverage": calendar.coverage(now),
        "holiday": calendar.holiday_name(local.date()),
        "next_open": opening.isoformat() if opening else None,
        "next_close": closing.isoformat() if closing else None,
        "sessions": [
            {
                "open": item.open_time.isoformat(timespec="minutes"),
                "close": item.close_time.isoformat(timespec="minutes"),
            }
            for item in calendar.sessions
        ],
        "refresh": refresh,
    }


class NotificationCenter:
    """Evaluate the clock and the books, then send what crossed a threshold."""

    def __init__(
        self,
        service: Any,
        *,
        sender: Any | None = None,
        clock: Any | None = None,
        store: Any | None = None,
        namespace: str = "",
        webhook_sender: Any | None = None,
    ) -> None:
        self._service = service
        self._sender = sender or SmtpEmailSender()
        self._webhook_sender = webhook_sender or WebhookSender()
        self._clock = clock or (lambda: datetime.now(UTC))
        self._store = store
        self._namespace = namespace
        self._state = self._load()
        self._normalise()
        self._last_tick: datetime | None = None

    @property
    def sender(self) -> Any:
        return self._sender

    def _load(self) -> dict[str, Any]:
        if self._store is None or not self._namespace:
            return {
                "sent": {},
                "last_error": "",
                "last_sent_at": "",
                "last_delivery": {},
            }
        try:
            loaded = self._store.read(self._namespace)
        except Exception:  # noqa: BLE001 - a notification log must not fail boot
            return {
                "sent": {},
                "last_error": "",
                "last_sent_at": "",
                "last_delivery": {},
            }
        sent = loaded.get("sent")
        last_delivery = loaded.get("last_delivery")
        # Keep every persisted field: history, read state, consent, dead letter
        # and scheduler counters must survive a restart.
        state = dict(loaded)
        state["sent"] = dict(sent) if isinstance(sent, Mapping) else {}
        state["last_error"] = str(loaded.get("last_error") or "")
        state["last_sent_at"] = str(loaded.get("last_sent_at") or "")
        state["last_delivery"] = dict(last_delivery) if isinstance(last_delivery, Mapping) else {}
        return state

    def _normalise(self) -> None:
        """Upgrade older state: ``sent`` entries become delivered records.

        A key in ``sent`` used to mean "attempted", including failures. Only a
        successful delivery keeps that meaning now, so a legacy entry is
        trusted only when it says ``ok``.
        """

        records = self._state.get("records")
        if not isinstance(records, Mapping):
            records = {}
        migrated = {str(key): dict(value) for key, value in records.items() if isinstance(value, Mapping)}
        sent = self._state.get("sent")
        if isinstance(sent, Mapping):
            for key, evidence in sent.items():
                if key in migrated or not isinstance(evidence, Mapping):
                    continue
                if not evidence.get("ok"):
                    continue
                migrated[str(key)] = {
                    "key": str(key),
                    "kind": "legacy",
                    "status": "delivered",
                    "attempts": int(evidence.get("attempts") or 1),
                    "created_at": str(evidence.get("at") or ""),
                    "last_attempt_at": str(evidence.get("at") or ""),
                    "delivered_at": str(evidence.get("at") or ""),
                    "next_retry_at": "",
                    "recipient": str(evidence.get("recipient") or ""),
                    "subject": str(evidence.get("subject") or ""),
                    "detail": str(evidence.get("detail") or ""),
                }
        for key, record in migrated.items():
            record.setdefault("notification_id", key)
            record.setdefault("title", record.get("subject") or key)
            record.setdefault("message", "")
            record.setdefault("category", record.get("kind") or "alert")
            record.setdefault("channel", "in_app")
            record.setdefault("read_at", "")
            record.setdefault("retry_count", max(0, int(record.get("attempts") or 1) - 1))
        self._state["records"] = dict(list(migrated.items())[-_RECORD_LIMIT:])
        dead = self._state.get("dead_letter")
        self._state["dead_letter"] = dict(dead) if isinstance(dead, Mapping) else {}
        self._state.setdefault("last_tick_at", "")
        self._state.setdefault("consecutive_failures", 0)
        saved = self._state.get("channels")
        channels = dict(_DEFAULT_CHANNELS)
        if bool(getattr(self._config(), "notifications_enabled", True)) is False:
            channels["email"] = False
        if isinstance(saved, Mapping):
            for name in _DEFAULT_CHANNELS:
                if name in saved:
                    channels[name] = bool(saved[name])
        self._state["channels"] = channels
        webhook = self._state.get("webhook")
        webhook = dict(webhook) if isinstance(webhook, Mapping) else {}
        categories = webhook.get("categories")
        if not isinstance(categories, list) or not all(isinstance(item, str) for item in categories):
            categories = list(_DEFAULT_WEBHOOK_CATEGORIES)
        webhook["categories"] = [item for item in categories if item in _WEBHOOK_CATEGORIES]
        self._state["webhook"] = webhook
        self._state["next_notification"] = int(self._state.get("next_notification") or 1)

    def _save(self) -> None:
        if self._store is None or not self._namespace:
            return
        try:
            self._store.write(self._namespace, self._state)
        except Exception:  # noqa: BLE001 - delivery already happened
            pass

    def _config(self) -> Any:
        return self._service.config

    @property
    def configured(self) -> bool:
        return bool(getattr(self._sender, "configured", False))

    def status(self) -> dict[str, Any]:
        config = self._config()
        sent = self._state.get("sent") if isinstance(self._state.get("sent"), Mapping) else {}
        records: Mapping[str, Any] = (
            self._state["records"]
            if isinstance(self._state.get("records"), Mapping)
            else {}
        )
        counts = {"pending": 0, "delivered": 0, "failed": 0, "permanently_failed": 0}
        due = 0
        next_retry = ""
        now = self._clock()
        for record in records.values():
            if not isinstance(record, Mapping):
                continue
            state = str(record.get("status") or "pending")
            if state in counts:
                counts[state] += 1
            if state == "pending":
                retry_at = str(record.get("next_retry_at") or "")
                if not retry_at or _parse_time(retry_at) <= now:
                    due += 1
                elif not next_retry or retry_at < next_retry:
                    next_retry = retry_at
        history = sorted(
            (dict(record) for record in records.values() if isinstance(record, Mapping)),
            key=lambda item: str(item.get("last_attempt_at") or ""),
            reverse=True,
        )[:20]
        return {
            "enabled": bool(config.notifications_enabled),
            "email": config.notification_email,
            "smtp_configured": self.configured,
            "smtp": self._sender.describe(),
            "smtp_diagnostics": (
                self._sender.diagnostics()
                if callable(getattr(self._sender, "diagnostics", None))
                else {}
            ),
            "notify_market_open": bool(config.notify_market_open),
            "notify_market_close": bool(config.notify_market_close),
            "profit_alert_pct": config.profit_alert_pct,
            "loss_alert_pct": config.loss_alert_pct,
            "alert_lead_minutes": config.alert_lead_minutes,
            "paused": bool(config.paused),
            "last_sent_at": self._state.get("last_sent_at") or "",
            "last_error": self._state.get("last_error") or "",
            "last_delivery": dict(self._state.get("last_delivery") or {}),
            "sent_keys": len(sent) if isinstance(sent, Mapping) else 0,
            "last_tick_at": self._state.get("last_tick_at") or "",
            "consecutive_failures": int(self._state.get("consecutive_failures") or 0),
            "dead_letter_count": len(self._state.get("dead_letter") or {}),
            "queue": {**counts, "due": due, "next_retry_at": next_retry},
            "history": history,
            "unread": self.unread_count(),
            "channels": self.channels(),
            "webhook_configured": bool((self._state.get("webhook") or {}).get("url")),
            "webhook_queue": self._webhook_queue(),
        }

    def _webhook_queue(self) -> dict[str, int]:
        counts = {"pending": 0, "delivered": 0, "permanently_failed": 0}
        for record in (self._state.get("records") or {}).values():
            if not isinstance(record, Mapping):
                continue
            status = str(record.get("webhook_status") or "")
            if status in counts:
                counts[status] += 1
        counts["dead_letter"] = len(self._state.get("webhook_dead_letter") or {})
        return counts

    def _already_sent(self, key: str) -> bool:
        """True only for a successful email delivery, never for an attempt.

        An in-app record with the same key must not suppress the email channel;
        only the legacy ``sent`` map, written on SMTP acceptance, counts here.
        """

        sent = self._state.get("sent")
        return isinstance(sent, Mapping) and key in sent

    def _record_for(self, key: str) -> dict[str, Any]:
        records = self._state.get("records")
        record = records.get(key) if isinstance(records, Mapping) else None
        return dict(record) if isinstance(record, Mapping) else {}

    def _store_record(self, record: dict[str, Any]) -> None:
        records = dict(self._state.get("records") or {})
        records[str(record["key"])] = dict(record)
        self._state["records"] = dict(list(records.items())[-_RECORD_LIMIT:])

    def _evidence(self, result: Mapping[str, Any], *, recipient: str, subject: str, now: str) -> dict[str, Any]:
        return {
            "at": now,
            "recipient": recipient,
            "subject": subject,
            "ok": bool(result.get("ok")),
            "accepted": bool(result.get("accepted")),
            "detail": str(result.get("detail") or "")[:500],
            "message_id": str(result.get("message_id") or "")[:300],
            "smtp_code": result.get("smtp_code"),
            "smtp_response": str(result.get("smtp_response") or "")[:500],
            "attempts": int(result.get("attempts") or 0),
        }

    async def _deliver(
        self,
        key: str,
        *,
        kind: str,
        subject: str,
        body: str,
        retry: bool = True,
    ) -> dict[str, Any]:
        """One delivery attempt for a key, recorded durably before it returns.

        A temporary failure leaves the record ``pending`` with a bounded
        backoff, so the next tick tries again. A permanent rejection or the
        last attempt moves it to ``permanently_failed`` and the dead-letter
        map. Success is the only path that counts as delivered.
        """

        config = self._config()
        recipient = str(config.notification_email or "").strip()
        now_dt = self._clock()
        now = now_dt.isoformat()
        record = self._record_for(key)
        status = str(record.get("status") or "")
        if status == "delivered":
            return {"ok": True, "skipped": "already delivered", "key": key}
        if status == "permanently_failed":
            return {"ok": False, "skipped": "permanently failed", "key": key}
        retry_at = str(record.get("next_retry_at") or "")
        if retry and retry_at and _parse_time(retry_at) > now_dt:
            return {"ok": True, "skipped": "retry not due", "key": key, "next_retry_at": retry_at}
        attempts = int(record.get("attempts") or 0) + 1
        result = await asyncio.to_thread(self._sender.send, recipient, subject, body)
        ok = bool(result.get("ok"))
        retryable = bool(result.get("retryable")) and retry
        record.update(
            {
                "key": key,
                "kind": kind,
                "recipient": recipient,
                "subject": subject,
                "attempts": attempts,
                "created_at": record.get("created_at") or now,
                "last_attempt_at": now,
                "detail": str(result.get("detail") or "")[:500],
                "message_id": str(result.get("message_id") or "")[:300],
                "smtp_code": result.get("smtp_code"),
                "smtp_response": str(result.get("smtp_response") or "")[:500],
            }
        )
        if ok:
            record.update({"status": "delivered", "delivered_at": now, "next_retry_at": "", "error": ""})
            sent = dict(self._state.get("sent") or {})
            sent[key] = self._evidence(result, recipient=recipient, subject=subject, now=now)
            self._state["sent"] = dict(list(sent.items())[-100:])
            self._state["last_sent_at"] = now
            self._state["last_error"] = ""
            self._state["last_delivery"] = dict(sent[key])
            self._store_record(record)
            self._save()
            return {**dict(result), "status": "delivered", "key": key}

        if retryable and attempts < _MAX_DELIVERY_ATTEMPTS:
            delay = _RETRY_DELAYS_SECONDS[min(attempts - 1, len(_RETRY_DELAYS_SECONDS) - 1)]
            next_retry = (now_dt + timedelta(seconds=delay)).isoformat()
            record.update({"status": "pending", "next_retry_at": next_retry, "error": str(result.get("detail") or "delivery failed")[:500]})
            overall = "pending"
        else:
            overall = "permanently_failed" if retry else "failed"
            record.update({"status": overall, "next_retry_at": "", "error": str(result.get("detail") or "delivery failed")[:500]})
            if overall == "permanently_failed":
                dead = dict(self._state.get("dead_letter") or {})
                dead[key] = {
                    "key": key,
                    "kind": kind,
                    "attempts": attempts,
                    "failed_at": now,
                    "error": record["error"],
                }
                self._state["dead_letter"] = dict(list(dead.items())[-100:])
        self._store_record(record)
        self._state["last_delivery"] = {
            "at": now,
            "recipient": recipient,
            "subject": subject,
            "ok": False,
            "detail": record["error"],
            "attempts": attempts,
        }
        self._state["last_error"] = record["error"]
        self._save()
        return {**dict(result), "status": overall, "key": key, "next_retry_at": record.get("next_retry_at", "")}

    def set_webhook(self, url: str, secret: str = "", categories: list[str] | None = None) -> dict[str, Any]:
        url = str(url or "").strip()
        if url:
            refusal = self._webhook_sender.validate(url)
            if refusal:
                raise ValueError(refusal)
        current = dict(self._state.get("webhook") or {})
        if categories is not None:
            unknown = [item for item in categories if item not in _WEBHOOK_CATEGORIES]
            if unknown:
                raise ValueError(f"unknown webhook category: {', '.join(sorted(unknown))}")
            current["categories"] = list(dict.fromkeys(categories))
        current["url"] = url
        if secret:
            current["secret"] = str(secret)
        current.setdefault("categories", list(_DEFAULT_WEBHOOK_CATEGORIES))
        if not url:
            current["secret"] = ""
        self._state["webhook"] = current
        self._save()
        return self.webhook_status()

    def webhook_status(self) -> dict[str, Any]:
        webhook = self._state.get("webhook") or {}
        return {
            "configured": bool(webhook.get("url")),
            "url": str(webhook.get("url") or ""),
            "secret_set": bool(webhook.get("secret")),
            "categories": list(webhook.get("categories") or _DEFAULT_WEBHOOK_CATEGORIES),
        }

    async def send_test(self) -> dict[str, Any]:
        config = self._config()
        recipient = str(config.notification_email or "").strip()
        if not recipient:
            return {
                "ok": False,
                "detail": "Add a notification email in NovaMarket Settings first.",
                "sent_at": None,
            }
        if not self.configured:
            return {
                "ok": False,
                "detail": getattr(self._sender, "describe", lambda: "SMTP is not configured.")(),
                "sent_at": None,
            }
        subject = "NovaMarket test notification"
        body = (
            "This is a NovaMarket delivery test.\n\n"
            "The paper-only market desk will send NSE/BSE open/close alerts and "
            "per-stock profit/loss alerts to this address when the configured "
            "thresholds are crossed.\n\n"
            "No broker is connected and no real-money order is ever sent."
        )
        return await self._deliver(
            f"test:{self._clock().isoformat()}",
            kind="test",
            subject=subject,
            body=body,
            retry=False,
        )

    async def tick(self) -> dict[str, Any]:
        config = self._config()
        now = self._clock()
        if self._last_tick is not None and now - self._last_tick < timedelta(seconds=30):
            return {"ok": True, "skipped": "throttled"}
        self._last_tick = now
        if not config.notifications_enabled:
            return {"ok": True, "skipped": "notifications disabled"}
        if config.paused:
            return {"ok": True, "skipped": "runtime paused"}
        if self._service.state.value not in {"running", "degraded"}:
            return {"ok": True, "skipped": "subsystem not running"}

        results: list[dict[str, Any]] = []
        session = market_session_snapshot(now)
        results.extend(await self._session_alerts(session, now))
        results.extend(await self._position_alerts(now))
        webhook_results = await self._drain_webhooks(now)
        failures = [item for item in results if not item.get("ok")]
        failures.extend(item for item in webhook_results if not item.get("ok"))
        self._state["last_tick_at"] = now.isoformat()
        self._state["consecutive_failures"] = (
            int(self._state.get("consecutive_failures") or 0) + 1 if failures else 0
        )
        if failures:
            self._state["last_error"] = str(failures[-1].get("detail") or "delivery failed")[:500]
        self._save()
        return {
            "ok": not failures,
            "sent": [item for item in results if item.get("ok") and not item.get("skipped")],
            "skipped": [item for item in results if item.get("skipped")],
            "failed": failures,
            "last_tick_at": self._state["last_tick_at"],
            "consecutive_failures": self._state["consecutive_failures"],
        }

    def _in_app(self, key: str, title: str, message: str) -> None:
        """Create (or keep) one in-app record. In-app is independent of consent."""

        record = self._record_for(key)
        if record.get("notification_id"):
            return
        now = self._clock().isoformat()
        prefix = key.split(":", 1)[0]
        category = {"session": "market_session", "position": "position", "test": "test"}.get(prefix, "alert")
        record = {
            "key": key,
            "notification_id": key,
            "kind": category,
            "category": category,
            "title": title[:200],
            "message": message[:2000],
            "subject": title[:200],
            "channel": "in_app",
            "in_app": True,
            "status": "pending",
            "attempts": 0,
            "created_at": now,
            "last_attempt_at": "",
            "delivered_at": "",
            "next_retry_at": "",
            "read_at": "",
            "error": "",
            "recipient": "",
            "message_id": "",
            "smtp_code": None,
            "smtp_response": "",
            "detail": "shown in the NovaMarket notification history",
        }
        self._store_record(record)
        self._save()

    def channels(self) -> dict[str, bool]:
        channels = self._state.get("channels")
        result = dict(_DEFAULT_CHANNELS)
        if isinstance(channels, Mapping):
            for name in _DEFAULT_CHANNELS:
                if name in channels:
                    result[name] = bool(channels[name])
        return result

    def update_channels(self, payload: Mapping[str, Any]) -> dict[str, bool]:
        unknown = [name for name in payload if name not in _DEFAULT_CHANNELS]
        if unknown:
            raise ValueError(f"unknown notification channel: {', '.join(sorted(unknown))}")
        channels = self.channels()
        for name, value in payload.items():
            if not isinstance(value, bool):
                raise ValueError(f"channel {name} must be true or false")
            channels[name] = value
        self._state["channels"] = channels
        self._save()
        return channels

    def unread_count(self, *, category: str | None = None) -> int:
        total = 0
        for record in (self._state.get("records") or {}).values():
            if not isinstance(record, Mapping) or record.get("read_at"):
                continue
            if category and str(record.get("category") or "") != category:
                continue
            total += 1
        return total

    def history(
        self,
        *,
        limit: int = 25,
        offset: int = 0,
        category: str | None = None,
        channel: str | None = None,
        status: str | None = None,
        unread_only: bool = False,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 100))
        offset = max(0, int(offset))
        rows = []
        for record in (self._state.get("records") or {}).values():
            if not isinstance(record, Mapping):
                continue
            if category and str(record.get("category") or "") != category:
                continue
            if channel and str(record.get("channel") or "") != channel:
                continue
            if status and str(record.get("status") or "") != status:
                continue
            if unread_only and record.get("read_at"):
                continue
            rows.append(dict(record))
        rows.sort(key=lambda item: (str(item.get("created_at") or ""), str(item.get("notification_id") or "")), reverse=True)
        total = len(rows)
        page = rows[offset : offset + limit]
        return {
            "notifications": page,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(page) < total,
            "unread": self.unread_count(),
        }

    def get(self, notification_id: str) -> dict[str, Any] | None:
        record = self._record_for(notification_id)
        return dict(record) if record.get("notification_id") else None

    def mark_read(self, ids: list[str]) -> dict[str, Any]:
        now = self._clock().isoformat()
        changed = 0
        for notification_id in ids:
            record = self._record_for(notification_id)
            if record.get("notification_id") and not record.get("read_at"):
                record["read_at"] = now
                self._store_record(record)
                changed += 1
        self._save()
        return {"updated": changed, "unread": self.unread_count()}

    def mark_unread(self, ids: list[str]) -> dict[str, Any]:
        changed = 0
        for notification_id in ids:
            record = self._record_for(notification_id)
            if record.get("notification_id") and record.get("read_at"):
                record["read_at"] = ""
                self._store_record(record)
                changed += 1
        self._save()
        return {"updated": changed, "unread": self.unread_count()}

    def mark_all_read(self) -> dict[str, Any]:
        now = self._clock().isoformat()
        changed = 0
        for key, record in list((self._state.get("records") or {}).items()):
            if isinstance(record, Mapping) and not record.get("read_at"):
                updated = dict(record)
                updated["read_at"] = now
                self._store_record(updated)
                changed += 1
        self._save()
        return {"updated": changed, "unread": 0}

    def delivery_health(self) -> dict[str, Any]:
        status = self.status()
        return {
            "last_tick_at": status["last_tick_at"],
            "consecutive_failures": status["consecutive_failures"],
            "queue": status["queue"],
            "dead_letter_count": status["dead_letter_count"],
            "smtp_configured": status["smtp_configured"],
            "channels": self.channels(),
            "webhook_configured": bool((self._state.get("webhook") or {}).get("url")),
            "webhook_queue": self._webhook_queue(),
        }

    def _mark_in_app_only(self, key: str) -> None:
        """The record stays visible in history; no external channel will try."""

        record = self._record_for(key)
        if not record or record.get("status") in {"delivered", "permanently_failed", "failed"}:
            return
        record["status"] = "delivered"
        record["delivered_at"] = self._clock().isoformat()
        record["detail"] = "shown in the NovaMarket notification history"
        self._store_record(record)
        self._save()

    def _queue_webhook(self, key: str) -> None:
        """Mark an eligible record for webhook delivery, once per notification."""

        record = self._record_for(key)
        if not record or record.get("webhook_status"):
            return
        webhook = self._state.get("webhook") or {}
        if not self.channels().get("webhook", False) or not webhook.get("url"):
            return
        if str(record.get("category") or "") not in (webhook.get("categories") or []):
            return
        record.update(
            {
                "webhook_status": "pending",
                "webhook_attempts": 0,
                "webhook_next_retry_at": self._clock().isoformat(),
                "webhook_error": "",
                "webhook_delivered_at": "",
            }
        )
        self._store_record(record)
        self._save()

    async def _attempt_webhook(self, key: str) -> dict[str, Any]:
        record = self._record_for(key)
        if not record or record.get("webhook_status") != "pending":
            return {"ok": True, "skipped": "webhook not pending", "key": key}
        webhook = self._state.get("webhook") or {}
        url = str(webhook.get("url") or "")
        secret = str(webhook.get("secret") or "")
        attempts = int(record.get("webhook_attempts") or 0) + 1
        if not url or not secret:
            result = {"ok": False, "retryable": False, "detail": "webhook endpoint or secret is missing"}
        else:
            payload = {
                "notification_id": record.get("notification_id") or key,
                "category": record.get("category") or "alert",
                "title": record.get("title") or "",
                "message": record.get("message") or "",
                "created_at": record.get("created_at") or "",
                "status": record.get("status") or "",
            }
            result = await asyncio.to_thread(
                self._webhook_sender.send, url, secret, payload, idempotency_key=key
            )
        now = self._clock()
        record["webhook_attempts"] = attempts
        record["webhook_last_attempt_at"] = now.isoformat()
        if result.get("ok"):
            record.update(
                {
                    "webhook_status": "delivered",
                    "webhook_delivered_at": now.isoformat(),
                    "webhook_next_retry_at": "",
                    "webhook_error": "",
                }
            )
        elif result.get("retryable") and attempts < _WEBHOOK_MAX_ATTEMPTS:
            delay = _RETRY_DELAYS_SECONDS[min(attempts - 1, len(_RETRY_DELAYS_SECONDS) - 1)]
            record.update(
                {
                    "webhook_status": "pending",
                    "webhook_next_retry_at": (now + timedelta(seconds=delay)).isoformat(),
                    "webhook_error": str(result.get("detail") or "webhook delivery failed")[:500],
                }
            )
        else:
            record.update(
                {
                    "webhook_status": "permanently_failed",
                    "webhook_next_retry_at": "",
                    "webhook_error": str(result.get("detail") or "webhook delivery failed")[:500],
                }
            )
            dead = dict(self._state.get("webhook_dead_letter") or {})
            dead[key] = {
                "notification_id": key,
                "attempts": attempts,
                "failed_at": now.isoformat(),
                "error": record["webhook_error"],
            }
            self._state["webhook_dead_letter"] = dict(list(dead.items())[-100:])
        self._store_record(record)
        self._save()
        return {"ok": bool(result.get("ok")), "key": key, "webhook_status": record["webhook_status"]}

    async def _drain_webhooks(self, now: datetime) -> list[dict[str, Any]]:
        """Retry due webhook records from the same notification tick."""

        due: list[str] = []
        for key, record in (self._state.get("records") or {}).items():
            if not isinstance(record, Mapping) or record.get("webhook_status") != "pending":
                continue
            retry_at = str(record.get("webhook_next_retry_at") or "")
            if not retry_at or _parse_time(retry_at) <= now:
                due.append(str(key))
        results = []
        for key in due[:25]:
            results.append(await self._attempt_webhook(key))
        return results

    async def _send(self, key: str, subject: str, body: str) -> dict[str, Any]:
        self._in_app(key, subject, body)
        self._queue_webhook(key)
        if self.channels().get("webhook", False):
            await self._attempt_webhook(key)
        if not self.channels().get("email", True):
            self._mark_in_app_only(key)
            return {"ok": True, "skipped": "email channel disabled", "key": key}
        if not str(self._config().notification_email or "").strip() or not self.configured:
            self._mark_in_app_only(key)
            return {"ok": True, "skipped": "email not configured", "key": key}
        return await self._deliver(key, kind=str(self._record_for(key).get("category") or "alert"), subject=subject, body=body)

    async def _session_alerts(
        self, session: Mapping[str, Any], now: datetime
    ) -> list[dict[str, Any]]:
        config = self._config()
        lead = int(config.alert_lead_minutes)
        local_day = str(session.get("local_time") or now.isoformat())[:10]
        output: list[dict[str, Any]] = []

        if config.notify_market_open and session.get("next_open"):
            opening = datetime.fromisoformat(str(session["next_open"]))
            minutes = (opening - now.astimezone(opening.tzinfo)).total_seconds() / 60
            if 0 < minutes <= lead:
                key = f"session:open:{opening.date().isoformat()}"
                if not self._already_sent(key):
                    output.append(
                        await self._send(
                            key,
                            f"NovaMarket: NSE/BSE opens in {max(1, round(minutes))} min",
                            (
                                "The verified NSE/BSE session opens at "
                                f"{opening.isoformat()}.\n\n"
                                "NovaMarket is running and will keep monitoring the "
                                "paper workspace. This is a paper-only desk; no "
                                "broker is connected and no real-money order is sent."
                            ),
                        )
                    )

        if config.notify_market_close and session.get("next_close"):
            closing = datetime.fromisoformat(str(session["next_close"]))
            minutes = (closing - now.astimezone(closing.tzinfo)).total_seconds() / 60
            if 0 < minutes <= lead:
                key = f"session:close:{closing.date().isoformat()}"
                if not self._already_sent(key):
                    output.append(
                        await self._send(
                            key,
                            f"NovaMarket: NSE/BSE closes in {max(1, round(minutes))} min",
                            (
                                "The verified NSE/BSE session closes at "
                                f"{closing.isoformat()} on {local_day}.\n\n"
                                "NovaMarket will continue to hold the paper book and "
                                "send threshold alerts from the last validated prices. "
                                "No broker is connected and no real-money order is sent."
                            ),
                        )
                    )
        return output

    async def _position_alerts(self, now: datetime) -> list[dict[str, Any]]:
        config = self._config()
        day = now.astimezone(UTC).date().isoformat()
        try:
            listed = self._service.portfolios_list(limit=200)
        except Exception:  # noqa: BLE001 - an unopened book is not an alert
            return []
        output: list[dict[str, Any]] = []
        for row in listed.get("portfolios") or []:
            if not isinstance(row, Mapping):
                continue
            portfolio_id = str(row.get("portfolio_id") or "")
            if not portfolio_id:
                continue
            try:
                detail = self._service.portfolio_detail(portfolio_id)
            except Exception:  # noqa: BLE001 - one unreadable book is not all books
                continue
            for holding in detail.get("holdings") or []:
                if not isinstance(holding, Mapping) or holding.get("stale"):
                    continue
                instrument = str(holding.get("instrument_id") or "")
                if not instrument:
                    continue
                try:
                    average = Decimal(str(holding.get("average_cost") or "0"))
                    last = Decimal(str(holding.get("last_price") or "0"))
                except (InvalidOperation, ValueError):
                    continue
                if average <= 0 or last <= 0:
                    continue
                change = (last - average) / average * Decimal("100")
                direction = ""
                if change >= Decimal(str(config.profit_alert_pct)):
                    direction = "profit"
                elif change <= -Decimal(str(config.loss_alert_pct)):
                    direction = "loss"
                if not direction:
                    continue
                key = f"position:{portfolio_id}:{instrument}:{direction}:{day}"
                if self._already_sent(key):
                    continue
                signed = f"{change:+.2f}%"
                output.append(
                    await self._send(
                        key,
                        f"NovaMarket {direction} alert: {instrument} {signed}",
                        (
                            f"{instrument} in portfolio {portfolio_id} is {signed} "
                            f"against its average cost of ₹{average:.2f}; the last "
                            f"validated price is ₹{last:.2f}.\n\n"
                            f"Your configured {direction} threshold is "
                            f"{config.profit_alert_pct if direction == 'profit' else config.loss_alert_pct:.2f}%.\n\n"
                            "This is an observation from the paper workspace. No "
                            "broker is connected and no real-money order is sent."
                        ),
                    )
                )
        return output


__all__ = [
    "EmailTransportConfig",
    "NotificationCenter",
    "SmtpEmailSender",
    "market_session_snapshot",
]
