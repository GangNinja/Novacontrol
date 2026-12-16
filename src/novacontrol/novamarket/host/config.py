"""Host-service configuration: paths and policy, never credentials."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXCHANGES = ("XNSE", "XBOM")

#: Every key a host configuration may contain.  An unknown key is refused:
#: a typo such as ``runtime_action`` must never look like an enabled capability.
CONFIG_KEYS = frozenset(
    {
        "version",
        "root",
        "python",
        "stores",
        "data_dir",
        "interval_seconds",
        "runtime_actions",
        "monitoring_actions",
        "ingest_actions",
        "task_name",
        "startup",
    }
)


class HostConfigError(ValueError):
    """The host configuration is malformed or points at a missing store."""


@dataclass(frozen=True, slots=True)
class HostConfig:
    """One durable host configuration, loaded from a private JSON file.

    The three capabilities are independent and default to disabled.  A
    configuration that omits them does not inherit a permissive legacy
    default, and no capability implies another one.
    """

    path: Path
    root: Path
    python: Path
    stores: tuple[tuple[str, Path], ...]
    data_dir: Path
    interval_seconds: int = 15
    #: Permission for autonomous paper execution; never implies monitoring.
    runtime_actions: bool = False
    #: Permission for the monitoring lifecycle, cycles and pre-market analysis.
    monitoring_actions: bool = False
    #: Permission for official end-of-day bhavcopy ingestion.
    ingest_actions: bool = False
    task_name: str = "NovaMarket Orchestrator"
    startup: str = "logon"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "service.sqlite3"

    @property
    def lock_path(self) -> Path:
        return self.data_dir / "service.lock"

    @property
    def log_path(self) -> Path:
        return self.data_dir / "service.log"

    @property
    def launcher_path(self) -> Path:
        return self.data_dir / "run-service.cmd"

    def stores_by_mic(self) -> dict[str, Path]:
        return dict(self.stores)

    def effective_capabilities(self) -> dict[str, bool]:
        """The capability states this configuration actually grants.

        These are raw configuration permissions, not a claim that the runtime
        lease or an authorization grant is valid.
        """

        return {
            "autonomous_execution": self.runtime_actions,
            "monitoring_lifecycle": self.monitoring_actions,
            "monitoring_cycles": self.monitoring_actions,
            "official_ingestion": self.ingest_actions,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "root": str(self.root),
            "python": str(self.python),
            "stores": {mic: str(path) for mic, path in self.stores},
            "data_dir": str(self.data_dir),
            "interval_seconds": self.interval_seconds,
            "runtime_actions": self.runtime_actions,
            "monitoring_actions": self.monitoring_actions,
            "ingest_actions": self.ingest_actions,
            "task_name": self.task_name,
            "startup": self.startup,
        }

    @classmethod
    def load(cls, path: str | Path) -> HostConfig:
        target = Path(path).expanduser().resolve()
        if not target.exists():
            raise HostConfigError(
                f"host configuration does not exist: {target}; create it with "
                "'python -m novacontrol.novamarket.host init'"
            )
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HostConfigError(f"host configuration is unreadable: {exc}") from exc
        if not isinstance(payload, Mapping):
            raise HostConfigError("host configuration must be a JSON object")
        unknown = sorted(str(key) for key in payload if str(key) not in CONFIG_KEYS)
        if unknown:
            raise HostConfigError(
                "host configuration has unknown key(s): "
                + ", ".join(unknown)
                + "; capabilities must be named runtime_actions, "
                "monitoring_actions and ingest_actions"
            )
        version = payload.get("version", 1)
        if isinstance(version, bool) or not isinstance(version, int) or version != 1:
            raise HostConfigError("host configuration version must be 1")
        raw_stores = payload.get("stores")
        if not isinstance(raw_stores, Mapping) or not raw_stores:
            raise HostConfigError("host configuration needs a 'stores' object")
        stores: list[tuple[str, Path]] = []
        seen: set[str] = set()
        for raw_mic, raw_path in raw_stores.items():
            mic = str(raw_mic).strip().upper()
            if mic not in EXCHANGES:
                raise HostConfigError(f"unsupported exchange in stores: {raw_mic!r}")
            if mic in seen:
                raise HostConfigError(f"duplicate exchange in stores: {mic}")
            seen.add(mic)
            stored = Path(str(raw_path)).expanduser()
            if not stored.is_absolute():
                stored = (target.parent / stored).resolve()
            if not stored.exists():
                raise HostConfigError(f"the {mic} store does not exist: {stored}")
            stores.append((mic, stored))
        order = {mic: index for index, mic in enumerate(EXCHANGES)}
        stores.sort(key=lambda item: order.get(item[0], len(order)))
        root = Path(str(payload.get("root") or target.parent)).expanduser()
        if not root.is_absolute():
            root = (target.parent / root).resolve()
        data_dir = Path(str(payload.get("data_dir") or (target.parent / "service")))
        if not data_dir.is_absolute():
            data_dir = (target.parent / data_dir).resolve()
        python = Path(str(payload.get("python") or sys.executable)).expanduser()
        if not python.is_absolute():
            python = (root / python).resolve()
        if not python.exists():
            raise HostConfigError(f"the configured Python interpreter does not exist: {python}")
        interval = _bounded_int(
            payload.get("interval_seconds"),
            name="interval_seconds",
            default=15,
        )
        if not 5 <= interval <= 3600:
            raise HostConfigError("interval_seconds must be between 5 and 3600")
        startup = str(payload.get("startup") or "logon").strip().lower()
        if startup not in ("logon", "boot"):
            raise HostConfigError("startup must be 'logon' or 'boot'")
        return cls(
            path=target,
            root=root,
            python=python,
            stores=tuple(stores),
            data_dir=data_dir,
            interval_seconds=interval,
            runtime_actions=_boolean(payload, "runtime_actions"),
            monitoring_actions=_boolean(payload, "monitoring_actions"),
            ingest_actions=_boolean(payload, "ingest_actions"),
            task_name=str(payload.get("task_name") or "NovaMarket Orchestrator"),
            startup=startup,
        )

    def write(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(self.to_dict(), indent=2, sort_keys=True),
            encoding="utf-8",
        )
        temporary.replace(self.path)
        return self.path


def _boolean(payload: Mapping[str, Any], name: str) -> bool:
    """Read a capability as a real JSON boolean; absent means disabled."""

    if name not in payload:
        return False
    value = payload[name]
    if not isinstance(value, bool):
        raise HostConfigError(
            f"{name} must be a JSON boolean (true or false), not {type(value).__name__}"
        )
    return value


def _bounded_int(value: Any, *, name: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise HostConfigError(f"{name} must be an integer")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise HostConfigError(f"{name} must be an integer") from exc


__all__ = ["CONFIG_KEYS", "EXCHANGES", "HostConfig", "HostConfigError"]
