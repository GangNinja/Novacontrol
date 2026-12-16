"""Independent durable scheduler for PI-21 advisory reviews.

The scanner is deliberately small.  It owns one durable lease in the PM store,
runs on the API event loop after the runtime starts, and calls the same
``PortfolioManagementService`` that the manual routes use.  It is not hosted by
the autonomy lease: a degraded AT-01 lease does not disable PM, and an API
restart resumes the cadence from persisted state and replays at most three
missed hourly slots.  It never submits an order, transfers cash or changes a
portfolio.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from typing import Any
from uuid import uuid4

DEFAULT_CHECK_INTERVAL_SECONDS = 30
DEFAULT_LEASE_SECONDS = 180


class PortfolioManagementScheduler:
    def __init__(
        self,
        service: Any,
        *,
        clock: Any | None = None,
        check_interval_seconds: int = DEFAULT_CHECK_INTERVAL_SECONDS,
        lease_seconds: int = DEFAULT_LEASE_SECONDS,
    ) -> None:
        self.service = service
        self._clock = clock or (lambda: datetime.now().astimezone())
        self.check_interval_seconds = max(5, int(check_interval_seconds))
        self.lease_seconds = max(30, int(lease_seconds))
        self.owner_id = f"pm-scheduler-{os.getpid()}-{uuid4().hex[:10]}"
        self.token = ""
        self.running = False
        self.waiting_for_lease = False
        self.error = ""
        self.last_result: dict[str, Any] = {}
        self.catchup_results: list[dict[str, Any]] = []
        self._stop = False

    def status(self) -> dict[str, Any]:
        durable = {}
        try:
            durable = self.service.scheduler_lease_state()
        except Exception as exc:  # noqa: BLE001 - status must stay readable
            self.error = f"lease state: {type(exc).__name__}: {exc}"
        return {
            "ok": not bool(self.error),
            "running": self.running,
            "waiting_for_lease": self.waiting_for_lease,
            "owner_id": self.owner_id,
            "lease_seconds": self.lease_seconds,
            "check_interval_seconds": self.check_interval_seconds,
            "lease": durable,
            "last_result": self.last_result,
            "catchup_count": len(self.catchup_results),
            "error": self.error,
        }

    def stop(self) -> None:
        self._stop = True

    async def _acquire(self) -> str:
        """Wait for the durable lease instead of exiting on a live owner.

        A restart while another process still owns the lease must not disable
        scheduling forever.  The task waits, then takes over only after the
        owner's lease expires.  It never executes a review without the lease.
        """

        while not self._stop:
            token = str(
                self.service.acquire_scheduler_lease(
                    self.owner_id, lease_seconds=self.lease_seconds
                )
                or ""
            )
            if token:
                self.waiting_for_lease = False
                return token
            self.waiting_for_lease = True
            self.error = "another PM scheduler owns the durable lease"
            await asyncio.sleep(self.check_interval_seconds)
        return ""

    async def run(self) -> None:
        self._stop = False
        self.running = False
        self.waiting_for_lease = True
        token = ""
        try:
            token = await self._acquire()
            if not token:
                return
            self.token = token
            self.running = True
            self.error = ""
            try:
                self.catchup_results = await self.service.catch_up(max_cycles=3)
            except Exception as exc:  # noqa: BLE001 - report, keep the cadence
                self.error = f"catch-up: {type(exc).__name__}: {exc}"
            while not self._stop:
                await asyncio.sleep(self.check_interval_seconds)
                if self._stop:
                    break
                if not self.service.renew_scheduler_lease(
                    self.owner_id, token, lease_seconds=self.lease_seconds
                ):
                    # A stopped process cannot renew.  Stop using the old
                    # token and wait for expiry before taking it over.
                    self.running = False
                    self.token = ""
                    token = await self._acquire()
                    if not token:
                        break
                    self.token = token
                    self.running = True
                interval = int(
                    getattr(self.service, "_scheduled_interval_seconds", 3600)
                )
                slot = f"cadence:{int(self._clock().timestamp() // max(60, interval))}"
                try:
                    result = await self.service.maybe_run(
                        scheduler_lease_valid=True, slot=slot
                    )
                except Exception as exc:  # noqa: BLE001 - the scheduler must survive
                    self.error = f"tick: {type(exc).__name__}: {exc}"
                    continue
                self.last_result = dict(result)
                status = str(result.get("status") or "")
                if status in {"failed", "refused"}:
                    self.error = str(
                        result.get("error")
                        or result.get("reason")
                        or "a scheduled review did not complete"
                    )
                else:
                    self.error = ""
        finally:
            self.running = False
            self.waiting_for_lease = False
            if token:
                try:
                    self.service.release_scheduler_lease(self.owner_id, token)
                except Exception:  # noqa: BLE001 - shutdown must finish
                    pass
            self.token = ""
