"""Controlled bridge for official NSE/BSE bars.

The persistent host stores official exchange bars in its own per-exchange
SQLite files.  The API ranking and decision stores do not read those files
directly.  This module is the explicit, auditable path between them:

* it reads only known official providers from the source store;
* it copies only instruments and daily bars that those providers own;
* it reuses the source bar id, so identity and provenance are not rewritten;
* it never overwrites a conflict; ``MarketDataStore.append_bars`` records it;
* it writes an append-only JSON ledger with counts and ids.

There is no automatic import at application start.  The operator runs the CLI
(or calls the service seam) with ``--apply`` only after reviewing a dry run.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from novacontrol.novamarket.marketdata.calendar import ExchangeCalendar, calendar_by_mic
from novacontrol.novamarket.marketdata.models import (
    DataInterval,
    DataQuality,
    Freshness,
    Instrument,
    OhlcvBar,
)
from novacontrol.novamarket.marketdata.store import MarketDataStore

OFFICIAL_PROVIDERS = frozenset(
    {"nse_bhavcopy", "bse_bhavcopy", "nse_official", "bse_official"}
)
_OFFICIAL_EXCHANGES = {"XNSE": "XNSE", "XBOM": "XBOM"}


class OfficialBridgeError(RuntimeError):
    """The source is not a valid, official, same-exchange bar store."""


def _aware(value: object) -> datetime:
    text = str(value or "").strip()
    if not text:
        raise OfficialBridgeError("an official bar has no observed_at timestamp")
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise OfficialBridgeError(
            f"official bar timestamp {text!r} has no timezone"
        )
    return parsed.astimezone(UTC)


def _session_check(bar: OhlcvBar, calendar: ExchangeCalendar) -> date:
    """Return the bar's exchange session date, or refuse a non-session bar."""

    if not calendar.coverage(bar.observed_at):
        raise OfficialBridgeError(
            f"holiday coverage for {bar.observed_at.year} is not verified "
            f"for {calendar.mic}; bar {bar.bar_id} is refused"
        )
    session = calendar.local(bar.observed_at).date()
    if not calendar.is_trading_day(session):
        reason = calendar.holiday_name(session) or "weekend"
        raise OfficialBridgeError(
            f"bar {bar.bar_id} falls on {session.isoformat()}, "
            f"not a {calendar.mic} trading session ({reason})"
        )
    return session


def _missing_sessions(
    sessions: Sequence[date], calendar: ExchangeCalendar
) -> list[str]:
    """Trading sessions with no stored bar, up to the last completed session."""

    if not sessions:
        return []
    present = set(sessions)
    missing: list[str] = []
    cursor = min(sessions)
    while cursor <= max(sessions):
        if calendar.is_trading_day(cursor) and cursor not in present:
            missing.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return missing


def _json(text: object, default: Any) -> Any:
    try:
        return json.loads(str(text)) if text else default
    except (TypeError, ValueError):
        return default


def _bar(row: Mapping[str, Any]) -> OhlcvBar:
    return OhlcvBar(
        bar_id=str(row["bar_id"]),
        instrument_id=str(row["instrument_id"]),
        provider=str(row["provider"]).strip().lower(),
        interval=DataInterval(str(row["interval"])),
        open=Decimal(str(row["open"])),
        high=Decimal(str(row["high"])),
        low=Decimal(str(row["low"])),
        close=Decimal(str(row["close"])),
        volume=None if row.get("volume") in (None, "") else Decimal(str(row["volume"])),
        currency=str(row.get("currency") or "INR"),
        observed_at=_aware(row.get("observed_at")),
        retrieved_at=_aware(row.get("retrieved_at")),
        source_timezone=str(row.get("source_timezone") or "UTC"),
        quality=DataQuality(str(row.get("quality") or "valid")),
        freshness=Freshness(str(row.get("freshness") or "unknown")),
        partial=bool(row.get("partial")),
        reasons=tuple(str(item) for item in _json(row.get("reasons_json"), [])),
        provider_metadata=_json(row.get("provider_metadata_json"), {}),
        raw=_json(row.get("raw_json"), {}),
    )


class OfficialBarBridge:
    """Copy official bars into the authoritative API store, never overwrite."""

    def __init__(
        self,
        target: MarketDataStore,
        *,
        ledger_path: str | Path | None = None,
        clock: Any | None = None,
    ) -> None:
        self.target = target
        self._clock = clock or (lambda: datetime.now(UTC))
        self.ledger_path = Path(
            ledger_path
            if ledger_path is not None
            else Path(str(target.path)).with_name("official_bridge_ledger.json")
        )

    # -- read ---------------------------------------------------------------
    def _source_connection(self, source_path: str | Path) -> sqlite3.Connection:
        path = Path(source_path)
        if not path.is_file():
            raise OfficialBridgeError(f"official source does not exist: {path}")
        connection = sqlite3.connect(
            f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30.0
        )
        connection.row_factory = sqlite3.Row
        return connection

    def read_source(self, source_path: str | Path, exchange: str) -> dict[str, Any]:
        canonical = str(exchange or "").strip().upper()
        if canonical not in _OFFICIAL_EXCHANGES:
            raise OfficialBridgeError(
                f"unsupported official exchange {exchange!r}; expected XNSE or XBOM"
            )
        with closing(self._source_connection(source_path)) as connection:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            for required in ("market_bars", "market_instruments"):
                if required not in tables:
                    raise OfficialBridgeError(
                        f"official source {source_path} has no {required} table"
                    )
            bars = [
                dict(row)
                for row in connection.execute(
                    "SELECT * FROM market_bars WHERE provider IN ("
                    + ",".join("?" for _ in OFFICIAL_PROVIDERS)
                    + ") AND interval = '1d' ORDER BY observed_at",
                    tuple(sorted(OFFICIAL_PROVIDERS)),
                )
            ]
            instruments: dict[str, dict[str, Any]] = {}
            for bar in bars:
                instrument_id = str(bar["instrument_id"])
                if not instrument_id.startswith(canonical + ":"):
                    raise OfficialBridgeError(
                        f"bar {bar['bar_id']} names {instrument_id}, not {canonical}"
                    )
                if instrument_id in instruments:
                    continue
                row = connection.execute(
                    "SELECT * FROM market_instruments WHERE instrument_id = ?",
                    (instrument_id,),
                ).fetchone()
                if row is not None:
                    instruments[instrument_id] = dict(row)
        if not bars:
            return {
                "source": str(source_path),
                "exchange": canonical,
                "bars": [],
                "instruments": {},
                "provider": "",
            }
        providers = {str(bar["provider"]).strip().lower() for bar in bars}
        if len(providers) != 1 or not providers <= OFFICIAL_PROVIDERS:
            raise OfficialBridgeError(
                f"official source mixes providers {sorted(providers)}; refusing"
            )
        return {
            "source": str(source_path),
            "exchange": canonical,
            "bars": bars,
            "instruments": instruments,
            "provider": next(iter(providers)),
        }

    def preview(self, sources: Mapping[str, str | Path]) -> dict[str, Any]:
        selected: list[dict[str, Any]] = []
        for exchange, path in sources.items():
            body = self.read_source(path, exchange)
            selected.append(
                {
                    "source": body["source"],
                    "exchange": body["exchange"],
                    "provider": body["provider"],
                    "bars": len(body["bars"]),
                    "instruments": sorted(body["instruments"]),
                }
            )
        return {
            "ok": True,
            "apply": False,
            "sources": selected,
            "financial_mutation": False,
        }

    # -- write --------------------------------------------------------------
    def _ensure_instrument(self, body: Mapping[str, Any], provider: str) -> bool:
        instrument_id = str(body["instrument_id"])
        if self.target.get_instrument(instrument_id) is not None:
            return False
        mic, symbol = instrument_id.split(":", 1)
        provider_symbols = _json(body.get("provider_symbols_json"), {})
        if not isinstance(provider_symbols, dict) or not provider_symbols:
            provider_symbols = {provider: symbol}
        instrument = Instrument.create(
            symbol=symbol,
            name=str(body.get("name") or symbol),
            exchange=str(body.get("exchange") or mic),
            mic=mic,
            currency=str(body.get("currency") or "INR"),
            timezone=str(body.get("timezone") or "Asia/Kolkata"),
            provider_symbols={
                str(key): str(value) for key, value in provider_symbols.items()
            },
            metadata={
                "official_bridge": True,
                "source_record": str(body.get("instrument_id") or ""),
            },
        )
        self.target.upsert_instrument(instrument)
        return True

    def apply(self, sources: Mapping[str, str | Path]) -> dict[str, Any]:
        scanned = 0
        created_instruments = 0
        inserted = 0
        duplicates = 0
        conflicts: list[dict[str, str]] = []
        skipped: list[dict[str, str]] = []
        bar_ids: list[str] = []
        missing_sessions: dict[str, list[str]] = {}
        for exchange, path in sources.items():
            body = self.read_source(path, exchange)
            provider = str(body["provider"])
            instrument_rows = body["instruments"]
            for row in instrument_rows.values():
                if self._ensure_instrument(row, provider):
                    created_instruments += 1
            calendar = calendar_by_mic(body["exchange"])
            if calendar is None:
                raise OfficialBridgeError(
                    f"no verified session calendar exists for {body['exchange']}"
                )
            bars: list[OhlcvBar] = []
            sessions: list[date] = []
            for row in body["bars"]:
                scanned += 1
                try:
                    bar = _bar(row)
                    sessions.append(_session_check(bar, calendar))
                except Exception as exc:  # noqa: BLE001 - one bad row is reported
                    skipped.append(
                        {"bar_id": str(row.get("bar_id") or ""), "reason": str(exc)}
                    )
                    continue
                bars.append(bar)
            missing_sessions[body["exchange"]] = _missing_sessions(sessions, calendar)
            if not bars:
                continue
            results = self.target.append_bars(bars)
            for result in results:
                if result.inserted:
                    inserted += 1
                elif result.duplicate:
                    duplicates += 1
                elif result.conflict:
                    conflicts.append(result.to_dict())
                bar_ids.append(result.record_id)
        ledger = {
            "at": self._clock().astimezone(UTC).isoformat(),
            "target": str(self.target.path),
            "sources": {
                str(exchange): str(path) for exchange, path in sources.items()
            },
            "scanned": scanned,
            "created_instruments": created_instruments,
            "inserted": inserted,
            "duplicates": duplicates,
            "conflicts": conflicts,
            "skipped": skipped,
            "missing_sessions": missing_sessions,
            "bar_ids": bar_ids,
            "financial_mutation": False,
            "orders_possible": False,
        }
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with self.ledger_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(ledger, sort_keys=True) + "\n")
        return {"ok": True, "apply": True, **ledger}


def _parse_sources(values: Sequence[str]) -> dict[str, str]:
    sources: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise OfficialBridgeError(
                f"source {value!r} must use EXCHANGE=PATH (for example XNSE=...)"
            )
        exchange, path = value.split("=", 1)
        sources[exchange.strip().upper()] = path.strip()
    if not sources:
        raise OfficialBridgeError("at least one --source is required")
    return sources


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Preview or apply the official NSE/BSE bar bridge."
    )
    parser.add_argument("--source", action="append", default=[], metavar="EX=PDB")
    parser.add_argument("--target", required=True, help="authoritative API market DB")
    parser.add_argument("--ledger", default="", help="append-only ledger path")
    parser.add_argument(
        "--apply", action="store_true", help="write; without it this is a dry run"
    )
    args = parser.parse_args(argv)
    sources = _parse_sources(args.source)
    target = MarketDataStore(args.target)
    try:
        bridge = OfficialBarBridge(
            target, ledger_path=args.ledger or None
        )
        result = bridge.apply(sources) if args.apply else bridge.preview(sources)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except OfficialBridgeError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    finally:
        target.close()


if __name__ == "__main__":  # pragma: no cover - operator CLI
    raise SystemExit(main())
