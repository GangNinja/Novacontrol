"""Operate the autonomous session orchestrator for the isolated C7 environments.

This is the application-lifecycle owner for the daily paper-session schedule of
the acceptance stores.  ``serve`` owns one existing AT-01 runtime per exchange,
renews its lease and drives the orchestrator tick every 60 seconds; ``tick`` is
a preparation-only pass that never starts a runtime.

Nothing here places an order.  Orders, fills, cash, positions and ledger rows
remain owned by NM-10 and the accepted accounting stores, and only after NM-08
approves a proposal produced by the existing decision pipeline.

Examples::

    PYTHONPATH=src python scripts/c7_session_orchestrator.py plan \
        --store XNSE=tmp/stage_c_v2_2026_11_27/xnse/data/novamarket.sqlite3 \
        --store XBOM=tmp/stage_c_v2_2026_11_27/xbom/data/novamarket.sqlite3

    PYTHONPATH=src python scripts/c7_session_orchestrator.py serve \
        --store XNSE=... --store XBOM=... --enable-runtime-actions
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from novacontrol.novamarket.autonomy.campaign import (  # noqa: E402
    Campaign,
    _parse_store,
)


def _serve(campaign: Campaign, *, interval: float) -> int:
    """Run the persistent host over the same campaign (one locked process).

    The script keeps its diagnostic commands, but ``serve`` is no longer a
    separate loop: it delegates to the same durable host the operating system
    supervises, so lifecycle state, recovery, controls and the single-instance
    lock are identical from either entry point.
    """

    from novacontrol.novamarket.host.config import HostConfig
    from novacontrol.novamarket.host.supervisor import HostService

    data_dir = Path(campaign.paths[campaign.mics[0]]).parent / "host"
    config = HostConfig(
        path=data_dir / "service.json",
        root=ROOT,
        python=Path(sys.executable),
        stores=tuple((mic, campaign.paths[mic]) for mic in campaign.mics),
        data_dir=data_dir,
        interval_seconds=max(5, int(interval)),
        runtime_actions=campaign._enable_runtime_actions,
    )
    result = HostService(config, campaign=campaign, clock=campaign._pinned_now).run(
        install_signals=True
    )
    print(json.dumps(result, default=str), flush=True)
    return int(result.get("exit_code") or 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "status",
            "plan",
            "tick",
            "serve",
            "authorize",
            "revoke",
            "notice",
        ],
    )
    parser.add_argument("--store", action="append", required=True, type=_parse_store)
    parser.add_argument("--now", default="", help="pinned ISO-8601 tz-aware clock")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--enable-runtime-actions", action="store_true")
    parser.add_argument("--interval", type=float, default=60.0)
    parser.add_argument("--operator", default="operator")
    parser.add_argument("--reason", default="")
    parser.add_argument("--actor", default="novamarket-orchestrator")
    parser.add_argument("--expires-days", type=int, default=30)
    parser.add_argument("--authorization-id", default="")
    parser.add_argument("--exchange", default="")
    parser.add_argument("--date", default="")
    parser.add_argument("--kind", default="SPECIAL_SESSION")
    parser.add_argument("--source", default="")
    parser.add_argument("--open", default="")
    parser.add_argument("--close", default="")
    args = parser.parse_args(argv)

    pinned = datetime.fromisoformat(args.now) if args.now else None
    if pinned is not None and pinned.tzinfo is None:
        print("--now must be timezone-aware", file=sys.stderr)
        return 3
    campaign = Campaign(
        args.store,
        enable_runtime_actions=args.enable_runtime_actions,
        clock=pinned,
        read_only=args.command in ("status", "plan"),
    )
    try:
        if args.command == "serve":
            return _serve(campaign, interval=max(5.0, args.interval))
        if args.command == "authorize":
            result = campaign.authorize(
                operator=args.operator,
                reason=args.reason or "recurring paper-only session authorization",
                expires_days=args.expires_days,
                actor=args.actor,
            )
        elif args.command == "revoke":
            result = campaign.revoke(
                authorization_id=args.authorization_id,
                reason=args.reason or "operator revocation",
                actor=args.actor,
            )
        elif args.command == "notice":
            if not args.exchange or not args.date or not args.source:
                print("notice requires --exchange, --date and --source", file=sys.stderr)
                return 3
            result = campaign.add_notice(
                exchange=args.exchange,
                day=date.fromisoformat(args.date),
                kind=args.kind,
                source=args.source,
                reason=args.reason,
                opens_at=args.open,
                closes_at=args.close,
            )
        elif args.command == "status":
            result = campaign.status()
        elif args.command == "plan":
            result = campaign.plan()
        else:
            result = campaign.tick()
        text = json.dumps(result, indent=2, default=str)
        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(text, encoding="utf-8")
        print(text)
        return 0 if result.get("ok", False) else 2
    finally:
        campaign.close()


if __name__ == "__main__":
    raise SystemExit(main())
