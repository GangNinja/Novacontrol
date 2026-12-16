"""The persistent NovaMarket host service.

``serve`` used to be a foreground loop in a script.  This package makes the same
campaign durable: one process, one filesystem lock, an append-only lifecycle
journal, controls written to SQLite by the API, crash recovery and a native
operating-system supervisor.  It deliberately composes the existing
``Campaign``/``SessionOrchestrator``/``AutonomyStore`` stack rather than adding a
second scheduler.
"""

from novacontrol.novamarket.host.config import HostConfig, HostConfigError
from novacontrol.novamarket.host.store import HostStore
from novacontrol.novamarket.host.supervisor import HostService, ServiceStatus

__all__ = [
    "HostConfig",
    "HostConfigError",
    "HostService",
    "HostStore",
    "ServiceStatus",
]
