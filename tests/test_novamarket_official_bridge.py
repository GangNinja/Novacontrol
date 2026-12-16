"""NM-AUD-04: official bars reach the authoritative store through one bridge."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from novacontrol.novamarket.marketdata import (
    DataInterval,
    DataQuality,
    Freshness,
    Instrument,
    MarketDataStore,
    OhlcvBar,
)
from novacontrol.novamarket.marketdata.official_bridge import (
    OfficialBarBridge,
    OfficialBridgeError,
)

NOW = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)


def _instrument(symbol: str = "RELIANCE", *, exchange: str = "XNSE") -> Instrument:
    return Instrument.create(
        symbol=symbol,
        name=f"{symbol} Ltd",
        exchange=exchange,
        mic="XNSE" if exchange == "XNSE" else "XBOM",
        currency="INR",
        timezone="Asia/Kolkata",
        provider_symbols={"nse_bhavcopy" if exchange == "XNSE" else "bse_bhavcopy": symbol},
    )


def _bar(
    instrument: Instrument,
    *,
    bar_id: str = "bar_rel_20261209",
    close: str = "2500.00",
    provider: str = "nse_bhavcopy",
) -> OhlcvBar:
    return OhlcvBar(
        bar_id=bar_id,
        instrument_id=instrument.instrument_id,
        provider=provider,
        interval=DataInterval.DAY_1,
        open=Decimal("2450.00"),
        high=Decimal("2525.00"),
        low=Decimal("2440.00"),
        close=Decimal(close),
        volume=Decimal("100000"),
        currency="INR",
        observed_at=NOW,
        retrieved_at=NOW,
        source_timezone="Asia/Kolkata",
        quality=DataQuality.VALID,
        freshness=Freshness.UNKNOWN,
        partial=False,
        reasons=("official bhavcopy",),
        provider_metadata={"source": "NSE bhavcopy"},
        raw={"CLOSE": close},
    )


class OfficialBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source_path = self.root / "source.sqlite3"
        self.target_path = self.root / "target.sqlite3"
        self.ledger = self.root / "ledger.jsonl"
        source = MarketDataStore(self.source_path)
        try:
            source.upsert_instrument(_instrument())
            source.append_bar(_bar(_instrument()))
        finally:
            source.close()
        self.target = MarketDataStore(self.target_path)
        self.bridge = OfficialBarBridge(
            self.target, ledger_path=self.ledger, clock=lambda: NOW
        )

    def tearDown(self) -> None:
        self.target.close()
        self.temp.cleanup()

    def test_preview_does_not_write(self) -> None:
        preview = self.bridge.preview({"XNSE": self.source_path})
        self.assertFalse(preview["apply"])
        self.assertEqual(preview["sources"][0]["bars"], 1)
        self.assertIsNone(self.target.get_instrument("XNSE:RELIANCE"))
        self.assertEqual(
            self.target.bars("XNSE:RELIANCE", provider="nse_bhavcopy").total, 0
        )

    def test_apply_preserves_identity_provenance_and_target_visibility(self) -> None:
        result = self.bridge.apply({"XNSE": self.source_path})
        self.assertTrue(result["apply"])
        self.assertEqual(result["inserted"], 1)
        self.assertEqual(result["conflicts"], [])
        self.assertFalse(result["financial_mutation"])
        self.assertIsNotNone(self.target.get_instrument("XNSE:RELIANCE"))
        page = self.target.bars(
            "XNSE:RELIANCE", provider="nse_bhavcopy", interval="1d"
        )
        self.assertEqual(page.total, 1)
        self.assertEqual(page.items[0].bar_id, "bar_rel_20261209")
        self.assertEqual(page.items[0].close, Decimal("2500.00"))
        self.assertEqual(page.items[0].reasons, ("official bhavcopy",))
        ledger = [json.loads(line) for line in self.ledger.read_text().splitlines()]
        self.assertEqual(len(ledger), 1)
        self.assertEqual(ledger[0]["bar_ids"], ["bar_rel_20261209"])

    def test_reapply_is_a_duplicate_not_a_second_row(self) -> None:
        self.bridge.apply({"XNSE": self.source_path})
        again = self.bridge.apply({"XNSE": self.source_path})
        self.assertEqual(again["inserted"], 0)
        self.assertEqual(again["duplicates"], 1)
        page = self.target.bars("XNSE:RELIANCE", provider="nse_bhavcopy")
        self.assertEqual(page.total, 1)
        self.assertEqual(len(self.ledger.read_text().splitlines()), 2)

    def test_a_changed_bar_is_a_conflict_and_never_overwrites(self) -> None:
        conflict_source = self.root / "conflict.sqlite3"
        store = MarketDataStore(conflict_source)
        try:
            store.upsert_instrument(_instrument())
            store.append_bar(_bar(_instrument(), close="2600.00"))
        finally:
            store.close()
        self.bridge.apply({"XNSE": self.source_path})
        result = self.bridge.apply({"XNSE": conflict_source})
        self.assertEqual(result["inserted"], 0)
        self.assertEqual(len(result["conflicts"]), 1)
        page = self.target.bars("XNSE:RELIANCE", provider="nse_bhavcopy")
        self.assertEqual(page.total, 1)
        self.assertEqual(page.items[0].close, Decimal("2500.00"))

    def test_non_official_or_wrong_exchange_sources_are_refused(self) -> None:
        fixture_path = self.root / "fixture.sqlite3"
        store = MarketDataStore(fixture_path)
        try:
            instrument = _instrument()
            store.upsert_instrument(instrument)
            store.append_bar(_bar(instrument, provider="fixture"))
        finally:
            store.close()
        self.assertEqual(
            self.bridge.preview({"XNSE": fixture_path})["sources"][0]["bars"], 0
        )
        wrong = self.root / "wrong.sqlite3"
        store = MarketDataStore(wrong)
        try:
            store.upsert_instrument(_instrument("RELIANCE", exchange="XBOM"))
            store.append_bar(
                _bar(_instrument("RELIANCE", exchange="XBOM"), provider="bse_bhavcopy")
            )
        finally:
            store.close()
        with self.assertRaises(OfficialBridgeError):
            self.bridge.preview({"XNSE": wrong})

    def test_invalid_timestamp_or_ohlcv_rows_are_skipped_never_inserted(self) -> None:
        import sqlite3

        cases = {
            "naive_timestamp": ("UPDATE market_bars SET observed_at = '2026-12-09T10:00:00'", None),
            "missing_timestamp": ("UPDATE market_bars SET observed_at = ''", None),
            "bad_close": ("UPDATE market_bars SET close = 'not-a-number'", None),
        }
        for name, (sql, _) in cases.items():
            with self.subTest(case=name):
                bad_source = self.root / f"bad_{name}.sqlite3"
                bad_source.write_bytes(self.source_path.read_bytes())
                connection = sqlite3.connect(bad_source)
                try:
                    connection.execute(sql)
                    connection.commit()
                finally:
                    connection.close()
                target = MarketDataStore(self.root / f"target_{name}.sqlite3")
                try:
                    bridge = OfficialBarBridge(
                        target, ledger_path=self.root / f"ledger_{name}.jsonl", clock=lambda: NOW
                    )
                    result = bridge.apply({"XNSE": bad_source})
                    self.assertEqual(result["inserted"], 0)
                    self.assertEqual(len(result["skipped"]), 1)
                    self.assertEqual(
                        target.bars("XNSE:RELIANCE", provider="nse_bhavcopy").total, 0
                    )
                finally:
                    target.close()

    def test_weekend_and_holiday_bars_are_refused_by_the_session_calendar(self) -> None:
        import sqlite3

        # 2026-12-12 is a Saturday; 2026-01-15 is a published NSE holiday.
        cases = {
            "weekend": "2026-12-12T10:00:00+00:00",
            "holiday": "2026-01-15T10:00:00+00:00",
        }
        for name, stamp in cases.items():
            with self.subTest(case=name):
                bad_source = self.root / f"calendar_{name}.sqlite3"
                bad_source.write_bytes(self.source_path.read_bytes())
                connection = sqlite3.connect(bad_source)
                try:
                    connection.execute(
                        "UPDATE market_bars SET observed_at = ?", (stamp,)
                    )
                    connection.commit()
                finally:
                    connection.close()
                target = MarketDataStore(self.root / f"calendar_target_{name}.sqlite3")
                try:
                    bridge = OfficialBarBridge(
                        target,
                        ledger_path=self.root / f"calendar_ledger_{name}.jsonl",
                        clock=lambda: NOW,
                    )
                    result = bridge.apply({"XNSE": bad_source})
                    self.assertEqual(result["inserted"], 0)
                    self.assertEqual(len(result["skipped"]), 1)
                    self.assertIn("trading session", result["skipped"][0]["reason"])
                    self.assertEqual(
                        target.bars("XNSE:RELIANCE", provider="nse_bhavcopy").total, 0
                    )
                finally:
                    target.close()

    def test_missing_trading_sessions_are_reported_not_filled(self) -> None:
        # Bars on 2026-12-09 and 2026-12-11 leave Thursday 2026-12-10 without a
        # bar.  The bridge must report that session and must not invent it.
        import sqlite3

        gap_source = self.root / "gap_source.sqlite3"
        gap_source.write_bytes(self.source_path.read_bytes())
        connection = sqlite3.connect(gap_source)
        try:
            connection.execute(
                "INSERT INTO market_bars (bar_id, instrument_id, provider, interval, "
                "open, high, low, close, volume, currency, observed_at, retrieved_at, "
                "source_timezone, quality, freshness, partial, reasons_json, "
                "provider_metadata_json, raw_json, created_at) "
                "SELECT bar_id || '_1211', instrument_id, provider, interval, open, "
                "high, low, close, volume, currency, '2026-12-11T10:00:00+00:00', "
                "retrieved_at, source_timezone, quality, freshness, partial, "
                "reasons_json, provider_metadata_json, raw_json, created_at "
                "FROM market_bars"
            )
            connection.commit()
        finally:
            connection.close()
        target = MarketDataStore(self.root / "gap_target.sqlite3")
        try:
            bridge = OfficialBarBridge(
                target, ledger_path=self.root / "gap_ledger.jsonl", clock=lambda: NOW
            )
            result = bridge.apply({"XNSE": gap_source})
            self.assertEqual(result["missing_sessions"]["XNSE"], ["2026-12-10"])
            self.assertEqual(result["inserted"], 2)
            self.assertEqual(
                target.bars("XNSE:RELIANCE", provider="nse_bhavcopy").total, 2
            )
        finally:
            target.close()


if __name__ == "__main__":
    unittest.main()
