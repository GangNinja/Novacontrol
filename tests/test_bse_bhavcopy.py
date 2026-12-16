"""Official BSE bhavcopy parsing and resumable import tests (offline)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from novacontrol.novamarket.marketdata.bse_bhavcopy import (
    BseBhavcopyUnavailable,
    bse_bhavcopy_url,
    import_bse_bhavcopy,
    parse_bse_bhavcopy,
)
from novacontrol.novamarket.marketdata.models import Instrument
from novacontrol.novamarket.marketdata.store import MarketDataStore

HEADER = (
    "TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,"
    "XpryDt,FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,"
    "LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,"
    "ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,"
    "Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4\n"
)


def bhavcopy(day: str, *, close: str = "1140.65") -> str:
    return HEADER + (
        f"{day},{day},CM,BSE,STK,500003,INE208C01025,AEGISLOG,A,,,,,"
        f"AEGIS LOGISTICS LTD.,1163.00,1174.65,1127.00,{close},1140.00,"
        "1187.95,,1141.08,,,79921,91363294.00,3428,F1,1,,,,,\n"
        f"{day},{day},CM,BSE,STK,500002,INE117A01022,ABB,A,,,,,"
        "ABB INDIA LIMITED,6510.00,6774.00,6431.00,6774.00,6774.00,"
        "6640.10,,6774.00,,,28168,185307125.00,4355,F1,1,,,,,\n"
        f"{day},{day},CM,BSE,STK,500004,INE000000000,NOTREG,A,,,,,"
        "UNREGISTERED LTD.,10.00,11.00,9.00,10.00,10.00,9.50,,10.00,,,100,1.00,1,F1,1,,,,,\n"
    )


class TestBseParse:
    def test_stock_rows_are_parsed(self) -> None:
        rows = parse_bse_bhavcopy(bhavcopy("2026-11-06"), expected_date=date(2026, 11, 6))
        assert len(rows) == 3
        reliance = next(row for row in rows if row.symbol == "AEGISLOG")
        assert reliance.close == Decimal("1140.65")
        assert reliance.volume == 79921
        assert reliance.observed_at == datetime(2026, 11, 6, 10, 0, tzinfo=UTC)

    def test_url_uses_official_filename(self) -> None:
        assert bse_bhavcopy_url(date(2026, 11, 6)).endswith(
            "BhavCopy_BSE_CM_0_0_0_20261106_F_0000.CSV"
        )

    def test_invalid_session_date_is_refused(self) -> None:
        bad = bhavcopy("2026-11-06").replace("2026-11-06", "2026-13-40", 1)
        with pytest.raises(ValueError, match="invalid TradDt"):
            parse_bse_bhavcopy(bad)

    def test_invalid_ohlc_is_rejected(self) -> None:
        bad = bhavcopy("2026-11-06").replace(
            "1163.00,1174.65,1127.00,1140.65", "1163.00,1100.00,1127.00,1140.65"
        )
        rows = parse_bse_bhavcopy(bad, expected_date=date(2026, 11, 6))
        assert all(row.symbol != "AEGISLOG" for row in rows)

    def test_missing_required_column_is_refused(self) -> None:
        bad = HEADER.replace("ClsPric,", "")
        with pytest.raises(ValueError, match="lacks column"):
            parse_bse_bhavcopy(bad + "\n")


class TestBseImport:
    def setup_method(self) -> None:
        self.temp = TemporaryDirectory()
        self.store = MarketDataStore(Path(self.temp.name) / "market.sqlite3")
        self.store.upsert_instrument(
            Instrument.create(
                symbol="AEGISLOG",
                name="Aegis Logistics",
                exchange="BSE",
                mic="XBOM",
                currency="INR",
                timezone="Asia/Kolkata",
                provider_symbols={"yahoo": "AEGISLOG.BO"},
            )
        )

    def teardown_method(self) -> None:
        self.store.close()
        self.temp.cleanup()

    def _fetch(self, day: date) -> str:
        return bhavcopy(day.isoformat())

    def test_imports_only_registered_bse_symbols_and_resumes(self) -> None:
        checkpoint = Path(self.temp.name) / "checkpoint.json"
        first = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 5),
            end=date(2026, 11, 6),
            checkpoint_path=checkpoint,
            fetch=self._fetch,
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        assert first["ok"]
        assert first["inserted"] == 2
        assert first["registered_instruments"] == 1
        assert self.store.bar_inventory(min_bars=1)["items"][0]["bar_count"] == 2
        second = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 5),
            end=date(2026, 11, 6),
            checkpoint_path=checkpoint,
            fetch=self._fetch,
        )
        assert second["sessions_processed_this_run"] == 0
        assert second["inserted"] == 0

    def test_a_repeated_official_session_is_idempotent_and_not_duplicated(self) -> None:
        first = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=self._fetch,
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        second = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=self._fetch,
        )
        assert first["inserted"] == 1
        assert second["inserted"] == 0
        assert second["duplicate"] == 1
        assert len(self.store.bars("XBOM:AEGISLOG", interval="1d", limit=10).items) == 1

    def test_sub_paisa_price_noise_is_a_duplicate_not_a_conflict(self) -> None:
        import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=self._fetch,
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        noisy = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=lambda day: self._fetch(day).replace(
                "1174.65", "1174.650001"
            ),
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        assert noisy["inserted"] == 0
        assert noisy["duplicate"] == 1
        assert noisy["conflict"] == 0
        assert len(self.store.bars("XBOM:AEGISLOG", interval="1d", limit=10).items) == 1

    def test_conflicting_official_values_are_skipped_not_overwritten(self) -> None:
        import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=lambda day: bhavcopy(day.isoformat(), close="1140.65"),
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        conflict = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=lambda day: bhavcopy(day.isoformat(), close="1141.00"),
            clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC),
        )
        assert conflict["inserted"] == 0
        assert conflict["conflict"] == 1
        bars = self.store.bars("XBOM:AEGISLOG", interval="1d", limit=10).items
        assert len(bars) == 1
        assert bars[0].close == Decimal("1140.65")

    def test_an_unregistered_symbol_is_not_imported(self) -> None:
        result = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 6),
            end=date(2026, 11, 6),
            fetch=self._fetch,
        )
        assert result["registered_instruments"] == 1
        assert result["inserted"] == 1
        assert self.store.bars("XBOM:NOTREG", interval="1d", limit=10).total == 0

    def test_reliance_2026_07_08_official_bar_imports_for_registered_xbom(self) -> None:
        header_and_row = HEADER + (
            "2026-07-08,2026-07-08,CM,BSE,STK,500325,INE002A01018,RELIANCE,A,,,,,"
            "RELIANCE INDUSTRIES LTD.,1299.60,1303.20,1271.80,1276.00,1276.00,"
            "1306.65,,1277.00,,,839392,1075270554.00,23110,F1,1,,,,,\n"
        )
        with TemporaryDirectory() as temp:
            store = MarketDataStore(Path(temp) / "xbom.sqlite3")
            try:
                store.upsert_instrument(
                    Instrument.create(
                        symbol="RELIANCE",
                        name="Reliance Industries Ltd",
                        exchange="BSE",
                        mic="XBOM",
                        currency="INR",
                        timezone="Asia/Kolkata",
                        provider_symbols={"yahoo": "RELIANCE.BO"},
                    )
                )
                checkpoint = Path(temp) / "checkpoint.json"
                result = import_bse_bhavcopy(
                    store,
                    start=date(2026, 7, 8),
                    end=date(2026, 7, 8),
                    checkpoint_path=checkpoint,
                    fetch=lambda day: header_and_row,
                    clock=lambda: datetime(2026, 7, 9, 12, tzinfo=UTC),
                )
                assert result["ok"]
                assert result["inserted"] == 1
                bars = store.bars("XBOM:RELIANCE", interval="1d", limit=10).items
                assert len(bars) == 1
                assert bars[0].open == Decimal("1299.60")
                assert bars[0].high == Decimal("1303.20")
                assert bars[0].low == Decimal("1271.80")
                assert bars[0].close == Decimal("1276.00")
                assert bars[0].volume == 839392
                assert bars[0].observed_at == datetime(2026, 7, 8, 10, 0, tzinfo=UTC)
                assert "2026-07-08" in json.loads(checkpoint.read_text())["completed_dates"]
            finally:
                store.close()

    def test_missing_session_is_reported_not_synthesised(self) -> None:
        def fetch(day: date) -> str:
            if day == date(2026, 11, 5):
                raise BseBhavcopyUnavailable("holiday")
            return self._fetch(day)

        result = import_bse_bhavcopy(
            self.store,
            start=date(2026, 11, 5),
            end=date(2026, 11, 6),
            fetch=fetch,
        )
        assert not result["ok"]
        assert result["inserted"] == 1
        assert result["errors"][0]["date"] == "2026-11-05"
        assert self.store.bar_inventory(min_bars=1)["items"][0]["bar_count"] == 1
