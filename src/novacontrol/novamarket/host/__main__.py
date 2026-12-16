"""Command line for the persistent NovaMarket host service."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from novacontrol.envloader import load_dotenv
from novacontrol.novamarket.autonomy.campaign import Campaign
from novacontrol.novamarket.host.config import HostConfig, HostConfigError
from novacontrol.novamarket.host.os_service import (
    PrivilegeRequired,
    ServiceInstallError,
    install_service,
    set_autostart,
    uninstall_service,
)
from novacontrol.novamarket.host.supervisor import (
    HostService,
    restart_service,
    service_status,
    spawn_service,
    start_service,
    stop_service,
    wait_for_status,
)


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, default=str), flush=True)


def _init(args: argparse.Namespace) -> dict[str, Any]:
    stores: list[tuple[str, Path]] = []
    for raw in args.store or ():
        mic, _, path = str(raw).partition("=")
        if not mic or not path:
            raise HostConfigError("--store expects MIC=PATH")
        stores.append((mic.strip().upper(), Path(path).expanduser().resolve()))
    if not stores:
        raise HostConfigError("at least one --store MIC=PATH is required")
    target = Path(args.config).expanduser().resolve()
    root = Path(args.root).expanduser().resolve() if args.root else target.parents[1]
    data_dir = (
        Path(args.data_dir).expanduser().resolve()
        if args.data_dir
        else target.parent / "service"
    )
    python = (
        Path(args.python).expanduser().resolve() if args.python else Path(sys.executable)
    )
    config = HostConfig(
        path=target,
        root=root,
        python=python,
        stores=tuple(stores),
        data_dir=data_dir,
        interval_seconds=int(args.interval),
        runtime_actions=bool(args.runtime_actions) and not args.no_runtime_actions,
        monitoring_actions=bool(args.monitoring_actions),
        ingest_actions=bool(args.ingest_actions),
        task_name=args.task_name,
        startup=args.startup,
    )
    written = config.write()
    return {"ok": True, "config": str(written), "values": config.to_dict()}


def _service_from(args: argparse.Namespace) -> HostConfig:
    return HostConfig.load(args.config)


def _authorize(args: argparse.Namespace) -> dict[str, Any]:
    config = _service_from(args)
    campaign = Campaign(
        list(config.stores),
        enable_runtime_actions=False,
        read_only=False,
    )
    try:
        return dict(
            campaign.authorize(
                operator=args.operator,
                reason=args.reason or "recurring paper-only session authorization",
                expires_days=int(args.expires_days),
                actor=args.actor,
            )
        )
    finally:
        campaign.close()


def _revoke(args: argparse.Namespace) -> dict[str, Any]:
    config = _service_from(args)
    campaign = Campaign(list(config.stores), enable_runtime_actions=False)
    try:
        return dict(
            campaign.revoke(
                authorization_id=args.authorization_id,
                reason=args.reason or "operator revocation",
                actor=args.actor,
            )
        )
    finally:
        campaign.close()


def _logs(args: argparse.Namespace) -> dict[str, Any]:
    config = _service_from(args)
    if not config.log_path.exists():
        return {"ok": True, "lines": [], "path": str(config.log_path)}
    lines = config.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return {
        "ok": True,
        "path": str(config.log_path),
        "lines": lines[-max(1, int(args.lines)) :],
    }


def main(argv: list[str] | None = None) -> int:
    # The API factory loads .env, but the detached host is a separate process.
    # Without this call SMTP and other configured integrations were absent
    # from host-side notifications even though the API could see them.
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)

    init = subs.add_parser("init", help="write a host configuration (no secrets)")
    init.add_argument("--config", default="data/service.json")
    init.add_argument("--store", action="append", required=True)
    init.add_argument("--root", default="")
    init.add_argument("--data-dir", default="")
    init.add_argument("--python", default="")
    init.add_argument("--interval", type=int, default=15)
    init.add_argument(
        "--runtime-actions",
        action="store_true",
        help="enable autonomous paper execution (default: disabled)",
    )
    init.add_argument(
        "--monitoring-actions",
        action="store_true",
        help="enable monitoring lifecycle and cycles (default: disabled)",
    )
    init.add_argument(
        "--ingest-actions",
        action="store_true",
        help="enable official bhavcopy ingestion (default: disabled)",
    )
    init.add_argument("--no-runtime-actions", action="store_true", help=argparse.SUPPRESS)
    init.add_argument("--task-name", default="NovaMarket Orchestrator")
    init.add_argument("--startup", choices=["logon", "boot"], default="logon")

    run = subs.add_parser("run", help="run the persistent host in this process")
    run.add_argument("--config", required=True)
    run.add_argument("--max-ticks", type=int, default=0)

    for name in ("status", "start", "stop", "restart", "install", "uninstall", "enable", "disable"):
        sub = subs.add_parser(name)
        sub.add_argument("--config", required=True)
    subs.choices["install"].add_argument("--startup", choices=["logon", "boot"], default=None)
    subs.choices["install"].add_argument("--no-start", action="store_true")

    logs = subs.add_parser("logs")
    logs.add_argument("--config", required=True)
    logs.add_argument("--lines", type=int, default=50)

    auth = subs.add_parser("authorize")
    auth.add_argument("--config", required=True)
    auth.add_argument("--operator", required=True)
    auth.add_argument("--reason", required=True)
    auth.add_argument("--expires-days", type=int, default=30)
    auth.add_argument("--actor", default="novamarket-host-cli")

    revoke = subs.add_parser("revoke")
    revoke.add_argument("--config", required=True)
    revoke.add_argument("--authorization-id", required=True)
    revoke.add_argument("--reason", required=True)
    revoke.add_argument("--actor", default="novamarket-host-cli")

    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            _print(_init(args))
            return 0
        config = _service_from(args)
        # A Windows scheduled task can start with an unrelated working
        # directory.  Resolve .env from the configured repository root as well,
        # so host notifications see the same environment as the API.
        load_dotenv(start=config.root)
        if args.command == "run":
            result = HostService(config).run(
                max_ticks=(args.max_ticks or None)
            )
            if result.get("restart"):
                spawn_service(config)
                result["spawned"] = True
            _print(result)
            return int(result.get("exit_code") or 0)
        if args.command == "status":
            _print(service_status(config).to_dict())
            return 0
        if args.command == "logs":
            _print(_logs(args))
            return 0
        if args.command == "authorize":
            _print(_authorize(args))
            return 0
        if args.command == "revoke":
            _print(_revoke(args))
            return 0
        if args.command == "install":
            _print(install_service(config, startup=args.startup))
            if not args.no_start:
                pid = spawn_service(config)
                _print({"started": True, "pid": pid, "status": wait_for_status(config)})
            return 0
        if args.command == "uninstall":
            _print(uninstall_service(config))
            return 0
        if args.command in ("enable", "disable"):
            _print(
                set_autostart(
                    config,
                    enabled=args.command == "enable",
                    actor="novamarket-host-cli",
                )
            )
            return 0
        if args.command == "start":
            result = start_service(config)
            _print(result)
            return 0 if result.get("ok") else 2
        if args.command in ("stop", "restart"):
            service = stop_service if args.command == "stop" else restart_service
            result = service(
                config,
                actor="novamarket-host-cli",
                reason=f"operator {args.command}",
            )
            _print(result)
            return 0 if result.get("ok") else 2
        parser.error(f"unknown command {args.command}")
        return 3
    except HostConfigError as exc:
        _print({"ok": False, "error": str(exc)})
        return 3
    except PrivilegeRequired as exc:
        _print({"ok": False, "privilege_required": True, "error": str(exc), "command": exc.command})
        return 4
    except ServiceInstallError as exc:
        _print({"ok": False, "error": str(exc)})
        return 5


if __name__ == "__main__":
    raise SystemExit(main())
