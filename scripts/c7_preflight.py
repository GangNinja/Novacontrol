"""C7 pre-session readiness gate: fail-closed, read-only, no runtime.

It reads both isolated paper environments, obtains a REAL provider quote for
each exchange, and evaluates every mandatory prerequisite through
``novacontrol.novamarket.autonomy.readiness``. Nothing is started, no lease is
taken, no cycle runs and no portfolio or ledger row is written.

Usage::

    PYTHONPATH=src python scripts/c7_preflight.py \
        --store XNSE=tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3 \
        --store XBOM=tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3 \
        --output tmp/stage_c_c7_blocker_remediation_2026_11_30/preflight_after.json

Exit code 0 means every mandatory prerequisite PASSed. Any unresolved mandatory
condition exits 2 with the reason named.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from novacontrol.novamarket.marketdata.models import (  # noqa: E402
    AssetClass,
    Instrument,
)
from novacontrol.novamarket.marketdata.providers.base import (  # noqa: E402
    UrllibTransport,
)
from novacontrol.novamarket.marketdata.providers.yahoo import (  # noqa: E402
    YahooAdapter,
)
from novacontrol.novamarket.preflight import (  # noqa: E402
    QuoteProbe,
    StoreSnapshot,
    evaluate_c7_readiness,
    read_store_snapshot,
)


def _parse_store(value: str) -> tuple[str, Path]:
    mic, _, path = str(value).partition("=")
    mic = mic.strip().upper()
    if not mic or not path.strip():
        raise argparse.ArgumentTypeError("--store expects MIC=PATH")
    return mic, Path(path.strip())


def _instrument(snapshot: StoreSnapshot) -> Instrument | None:
    if len(snapshot.instruments) != 1:
        return None
    row = dict(snapshot.instruments[0])
    try:
        symbols = json.loads(str(row.get("provider_symbols_json") or "{}"))
    except ValueError:
        symbols = {}
    return Instrument.create(
        symbol=str(row.get("symbol") or ""),
        exchange=str(row.get("exchange") or snapshot.exchange),
        mic=str(row.get("mic") or snapshot.mic),
        currency=str(row.get("currency") or "INR"),
        timezone=str(row.get("timezone") or "Asia/Kolkata"),
        asset_class=AssetClass.EQUITY,
        provider_symbols={
            str(key): str(value)
            for key, value in (symbols or {}).items()
            if isinstance(value, str)
        },
    )


async def _probe(snapshot: StoreSnapshot, adapter: YahooAdapter) -> QuoteProbe:
    instrument = _instrument(snapshot)
    symbol = instrument.provider_symbol("yahoo") if instrument else ""
    if instrument is None or not symbol:
        return QuoteProbe(
            exchange=snapshot.exchange,
            provider="yahoo",
            provider_symbol=symbol,
            ok=False,
            error="no Yahoo provider mapping is stored for this instrument",
        )
    try:
        retrieved = datetime.now(UTC)
        quote = await adapter.fetch_quote(instrument)
        return QuoteProbe(
            exchange=snapshot.exchange,
            provider="yahoo",
            provider_symbol=symbol,
            ok=True,
            price=str(quote.price),
            currency=quote.currency,
            observed_at=quote.observed_at,
            retrieved_at=retrieved,
            source_timezone=quote.source_timezone,
            provider_delay_seconds=int(
                adapter.capabilities.typical_delay_seconds or 0
            ),
            metadata=dict(quote.provider_metadata),
        )
    except Exception as exc:  # noqa: BLE001 - a provider failure is reported, not hidden
        return QuoteProbe(
            exchange=snapshot.exchange,
            provider="yahoo",
            provider_symbol=symbol,
            ok=False,
            error=f"{type(exc).__name__}: {exc}",
        )


async def _quotes(
    snapshots: list[StoreSnapshot], *, probe: bool
) -> dict[str, QuoteProbe]:
    if not probe:
        return {
            snapshot.mic: QuoteProbe(
                exchange=snapshot.exchange,
                provider="yahoo",
                provider_symbol="",
                ok=False,
                error="quote probing was disabled for this run",
            )
            for snapshot in snapshots
        }
    adapter = YahooAdapter(transport=UrllibTransport(timeout_seconds=20))
    return {
        snapshot.mic: await _probe(snapshot, adapter) for snapshot in snapshots
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", action="append", required=True, type=_parse_store)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--now",
        default="",
        help="evaluation instant (ISO-8601, tz-aware); defaults to the real clock",
    )
    parser.add_argument(
        "--no-quote-probe",
        dest="probe",
        action="store_false",
        help="do not make a provider call (quote checks then BLOCK readiness)",
    )
    parser.set_defaults(probe=True)
    args = parser.parse_args(argv)

    now = datetime.fromisoformat(args.now) if args.now else datetime.now(UTC)
    if now.tzinfo is None:
        print("--now must be timezone-aware", file=sys.stderr)
        return 3

    snapshots = [read_store_snapshot(path, mic=mic) for mic, path in args.store]
    quotes = asyncio.run(_quotes(snapshots, probe=args.probe))
    report = evaluate_c7_readiness(snapshots, quotes, now=now)

    payload: dict[str, Any] = {
        "generated_at": report.generated_at,
        "evaluated_at": now.isoformat(),
        "stores": [snapshot.path for snapshot in snapshots],
        "report": report.to_dict(),
        "quotes": {mic: quote.to_dict() for mic, quote in quotes.items()},
        "snapshots": [snapshot.to_dict() for snapshot in snapshots],
    }
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(payload, indent=2, default=str), encoding="utf-8"
        )

    print(
        json.dumps(
            {
                "ready": report.ready,
                "counts": dict(report.counts),
                "blocking": list(report.blocking),
                "unmet": [dict(row) for row in report.unmet],
            },
            indent=2,
            default=str,
        )
    )
    return 0 if report.ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
