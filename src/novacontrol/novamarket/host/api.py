"""HTTP-facing helpers for the persistent host (configuration stays server-side)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from novacontrol.novamarket.autonomy.campaign import Campaign
from novacontrol.novamarket.host.config import HostConfig, HostConfigError
from novacontrol.novamarket.host.os_service import (
    PrivilegeRequired,
    ServiceInstallError,
    install_service,
    set_autostart,
)
from novacontrol.novamarket.host.supervisor import (
    restart_service,
    service_status,
    start_service,
    stop_service,
)


class ServiceNotConfigured(RuntimeError):
    """No host configuration exists; the UI must show setup, not RUNNING."""


class ServiceControlError(RuntimeError):
    """An operator control was refused; the reason is safe to display."""


def default_config_path() -> Path:
    raw = os.environ.get("NOVACONTROL_SERVICE_CONFIG", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return (Path.cwd() / "data" / "service.json").resolve()


def load_config() -> HostConfig:
    path = default_config_path()
    if not path.exists():
        raise ServiceNotConfigured(
            "no host configuration exists at "
            f"{path}; create one with 'python -m novacontrol.novamarket.host init'"
        )
    try:
        return HostConfig.load(path)
    except HostConfigError as exc:
        raise ServiceNotConfigured(str(exc)) from exc


def status_payload(*, include_autostart: bool = True) -> dict[str, Any]:
    try:
        config = load_config()
    except ServiceNotConfigured as exc:
        return {
            "ok": False,
            "configured": False,
            "reason": str(exc),
            "config_path": str(default_config_path()),
            "autostart": {"enabled": False, "mechanism": "not configured", "detail": ""},
            "service": {"effective_status": "not_configured"},
            "paper_only": True,
            "live_trading": False,
            "broker_connected": False,
        }
    payload = service_status(config, include_autostart=include_autostart).to_dict()
    payload["configured"] = True
    payload["config_path"] = str(config.path)
    return payload


def start(actor: str) -> dict[str, Any]:
    config = load_config()
    result = start_service(config)
    if not result.get("ok"):
        final = result.get("status", {}).get("service", {}).get(
            "effective_status", "unknown"
        )
        raise ServiceControlError(
            "the host process did not become ready; inspect "
            f"{config.log_path} (effective status: {final})"
        )
    return result


def stop(actor: str, reason: str = "operator stop") -> dict[str, Any]:
    return stop_service(load_config(), actor=actor, reason=reason)


def restart(actor: str, reason: str = "operator restart") -> dict[str, Any]:
    return restart_service(load_config(), actor=actor, reason=reason)


def autostart(enabled: bool, actor: str) -> dict[str, Any]:
    config = load_config()
    try:
        result = set_autostart(config, enabled=enabled, actor=actor)
    except ServiceInstallError as exc:
        raise ServiceControlError(str(exc)) from exc
    return {"ok": True, **result}


def install(startup: str | None, actor: str) -> dict[str, Any]:
    config = load_config()
    try:
        result = install_service(config, startup=startup)
    except PrivilegeRequired as exc:
        raise ServiceControlError(str(exc)) from exc
    except ServiceInstallError as exc:
        raise ServiceControlError(str(exc)) from exc
    result["actor"] = actor
    return {"ok": True, **result}


def logs(*, lines: int = 100) -> dict[str, Any]:
    config = load_config()
    if not config.log_path.exists():
        return {"ok": True, "path": str(config.log_path), "lines": []}
    content = config.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return {
        "ok": True,
        "path": str(config.log_path),
        "lines": content[-max(1, min(int(lines), 1000)) :],
    }


def revoke_authorization(
    *, authorization_id: str, reason: str, actor: str
) -> dict[str, Any]:
    config = load_config()
    campaign = Campaign(list(config.stores), enable_runtime_actions=False)
    try:
        return campaign.revoke(
            authorization_id=authorization_id,
            reason=reason or "operator revocation",
            actor=actor,
        )
    finally:
        campaign.close()


__all__ = [
    "ServiceControlError",
    "ServiceNotConfigured",
    "autostart",
    "default_config_path",
    "install",
    "load_config",
    "logs",
    "restart",
    "revoke_authorization",
    "start",
    "status_payload",
    "stop",
]
