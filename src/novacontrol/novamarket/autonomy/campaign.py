"""The one C7 campaign host: exchange stores, orchestrators and runtimes.

Extracted from ``scripts/c7_session_orchestrator.py`` so the persistent host and
the CLI both drive the *same* hooks and the same orchestrator.  Nothing here is a
second scheduler or a second runtime manager.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sqlite3
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from datetime import time as clock_time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from novacontrol.novamarket.autonomy.authorization import (
    AuthorizationGrant,
    AuthorizationScope,
    build_scope,
    fingerprint,
    parse_time,
    verify_authorization,
)
from novacontrol.novamarket.autonomy.market_status import MarketState
from novacontrol.novamarket.autonomy.models import (
    BROKER_CONNECTED,
    LIVE_TRADING,
    PAPER_ONLY,
)
from novacontrol.novamarket.autonomy.orchestrator import (
    AuthorizationOutcome,
    OrchestratorHooks,
    SessionOrchestrator,
    StageOutcome,
)
from novacontrol.novamarket.autonomy.preparation import build_preparation_report
from novacontrol.novamarket.autonomy.store import AutonomyStore
from novacontrol.novamarket.marketdata.models import (
    AssetClass,
    Instrument,
)
from novacontrol.novamarket.marketdata.providers.base import (
    UrllibTransport,
)
from novacontrol.novamarket.marketdata.providers.yahoo import (
    YahooAdapter,
)
from novacontrol.novamarket.paper_runtime import execution_scope_fingerprint
from novacontrol.novamarket.preflight import (
    QuoteProbe,
    ReadinessStage,
    StoreSnapshot,
    evaluate_c7_readiness,
    read_store_snapshot,
)

#: A host can be offline across one or more published sessions.  A bounded
#: lookback lets the next successful run request the missed official files
#: instead of importing only the current date and silently leaving a hole.
OFFICIAL_INGEST_LOOKBACK_DAYS = 30


def _parse_store(value: str) -> tuple[str, Path]:
    mic, _, path = str(value).partition("=")
    mic = mic.strip().upper()
    if not mic or not path.strip():
        raise argparse.ArgumentTypeError("--store expects MIC=PATH")
    target = Path(path.strip())
    if not target.exists():
        raise argparse.ArgumentTypeError(f"store does not exist: {target}")
    return mic, target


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


def _selected_portfolios(snapshot: StoreSnapshot) -> tuple[str, ...]:
    raw = snapshot.autonomy_config.get("portfolio_ids") or ()
    return tuple(str(item) for item in raw if str(item).strip())


def _scope(snapshot: StoreSnapshot) -> AuthorizationScope:
    """The environment's own configuration, as an authorization scope."""

    portfolios = _selected_portfolios(snapshot)
    instrument_ids = tuple(str(row.get("instrument_id") or "") for row in snapshot.instruments)
    strategies = tuple(
        {
            "strategy_id": row.get("strategy_id"),
            "version": row.get("version"),
            "payload": row.get("payload"),
        }
        for row in snapshot.strategies
    )
    risk = dict(snapshot.risk_policies.get("short_term") or {})
    return build_scope(
        exchanges=(snapshot.mic,),
        portfolios={snapshot.mic: portfolios},
        instruments=instrument_ids,
        strategy_fingerprint=fingerprint({"strategies": list(strategies)}),
        risk_fingerprint=fingerprint({"short_term": risk}),
        execution_fingerprint=execution_scope_fingerprint(),
    )


def _empty_quotes(snapshots: list[StoreSnapshot]) -> dict[str, QuoteProbe]:
    return {
        snapshot.mic: QuoteProbe(
            exchange=snapshot.exchange,
            provider="yahoo",
            provider_symbol="",
            ok=False,
            error="deferred: a live quote is a market-open check",
        )
        for snapshot in snapshots
    }


async def _probe_quotes(
    snapshots: list[StoreSnapshot], adapter: YahooAdapter
) -> dict[str, QuoteProbe]:
    probes: dict[str, QuoteProbe] = {}
    for snapshot in snapshots:
        instrument = _instrument(snapshot)
        symbol = instrument.provider_symbol("yahoo") if instrument else ""
        if instrument is None or not symbol:
            probes[snapshot.mic] = QuoteProbe(
                exchange=snapshot.exchange,
                provider="yahoo",
                provider_symbol=symbol,
                ok=False,
                error="no Yahoo provider mapping is stored for this instrument",
            )
            continue
        try:
            retrieved = datetime.now(UTC)
            quote = await adapter.fetch_quote(instrument)
            probes[snapshot.mic] = QuoteProbe(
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
        except Exception as exc:  # noqa: BLE001 - a provider failure is reported
            probes[snapshot.mic] = QuoteProbe(
                exchange=snapshot.exchange,
                provider="yahoo",
                provider_symbol=symbol,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )
    return probes


def _stage_report(
    snapshot: StoreSnapshot,
    *,
    now: datetime,
    stage: ReadinessStage,
    quotes: dict[str, QuoteProbe],
) -> StageOutcome:
    report = evaluate_c7_readiness(
        [snapshot], quotes, now=now, stage=stage
    )
    return StageOutcome.from_report(report, stage=stage.value)


class Campaign:
    """One C7 campaign: the stores, their orchestrators and their runtimes."""

    def __init__(
        self,
        stores: list[tuple[str, Path]],
        *,
        enable_runtime_actions: bool = False,
        enable_monitoring_actions: bool = False,
        enable_ingest_actions: bool = False,
        clock: datetime | None = None,
        read_only: bool = False,
        autonomous_ingest_since: datetime | None = None,
        premarket_preparer: Callable[[str, datetime, str], Mapping[str, Any]] | None = None,
        market_data_transport: Any | None = None,
    ) -> None:
        self.paths = dict(stores)
        self._read_only = bool(read_only)
        self._autonomous_ingest_since = (
            autonomous_ingest_since.astimezone(UTC)
            if autonomous_ingest_since is not None
            else None
        )
        self._premarket_preparer = premarket_preparer
        self._market_data_transport = market_data_transport
        self.mics = [mic for mic, _ in stores]
        self._stores: dict[str, AutonomyStore] = {}
        self._runtimes: dict[str, Any] = {}
        self._adapter = YahooAdapter(transport=UrllibTransport(timeout_seconds=20))
        self._enable_runtime_actions = bool(enable_runtime_actions)
        self._enable_monitoring_actions = bool(enable_monitoring_actions)
        self._enable_ingest_actions = bool(enable_ingest_actions)
        self._pinned_now = clock
        self._orchestrators: dict[str, SessionOrchestrator] = {}
        #: The one existing monitor/decision/execution pipeline per exchange.
        #: It is opened only by the orchestrator's start hook; a read-only
        #: campaign never opens an engine or a store writer.
        self._pipelines: dict[str, Any] = {}
        self._event_loop: asyncio.AbstractEventLoop | None = None
        for mic, path in stores:
            store = AutonomyStore(path, read_only=self._read_only)
            self._stores[mic] = store
            self._orchestrators[mic] = SessionOrchestrator(
                store,
                exchanges=[mic],
                hooks=self._hooks(mic),
                clock=self._clock,
            )

    # -- lifecycle -----------------------------------------------------------

    def _clock(self) -> datetime:
        return self._pinned_now or datetime.now(UTC)

    def _run_async(self, awaitable: Any) -> Any:
        """Run one pipeline coroutine on the host's single event loop.

        A persistent loop is required: the existing pipeline owns asyncio
        locks, and a fresh loop per tick would bind those locks to a dead loop
        after the first cycle.  The host itself stays synchronous, so a caller
        that is already inside an event loop is refused rather than nested.
        """

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            with contextlib.suppress(Exception):
                awaitable.close()
            raise RuntimeError(
                "the authoritative host pipeline cannot run inside an active event loop"
            )
        loop = self._event_loop
        if loop is None or loop.is_closed():
            loop = asyncio.new_event_loop()
            self._event_loop = loop
        return loop.run_until_complete(awaitable)

    def _ensure_runtime(self, mic: str) -> Any:
        """Open the one runtime object for this exchange without starting it."""

        runtime = self._runtimes.get(mic)
        if runtime is not None and not bool(getattr(runtime, "closed", False)):
            return runtime
        from novacontrol.novamarket.autonomy.runtime import AutonomyRuntime

        runtime = AutonomyRuntime(self.paths[mic], clock=self._clock)
        self._runtimes[mic] = runtime
        return runtime

    def _pipeline(self, mic: str, runtime: Any = None) -> Any:
        """The exchange's existing pipeline, prepared over the host runtime."""

        pipeline = self._pipelines.get(mic)
        if pipeline is not None:
            return pipeline
        owner = runtime if runtime is not None else self._runtimes.get(mic)
        if owner is None:
            raise RuntimeError(
                f"no host-owned runtime exists for {mic}; the pipeline cannot start"
            )
        from novacontrol.novamarket.host.pipeline import HostPipeline

        pipeline = HostPipeline(
            mic,
            self.paths[mic],
            owner,
            clock=self._clock,
            transport=self._market_data_transport,
        )
        self._pipelines[mic] = pipeline
        return pipeline

    def close(self) -> None:
        for pipeline in list(self._pipelines.values()):
            with contextlib.suppress(Exception):
                self._run_async(pipeline.close())
        self._pipelines.clear()
        for runtime in self._runtimes.values():
            with contextlib.suppress(Exception):
                runtime.close()
        self._runtimes.clear()
        for store in self._stores.values():
            with contextlib.suppress(Exception):
                store.close()
        loop = self._event_loop
        self._event_loop = None
        if loop is not None:
            with contextlib.suppress(Exception):
                loop.run_until_complete(loop.shutdown_asyncgens())
            with contextlib.suppress(Exception):
                loop.close()

    def shutdown(self, *, reason: str = "service shutdown") -> dict[str, Any]:
        """Stop every orchestrator-owned runtime without disabling auto-start.

        A graceful host shutdown stops new decisions, releases the AT-01 lease
        and leaves the durable auto-start policy untouched so the next boot can
        start again.  It never places or cancels an order.
        """

        stopped: dict[str, Any] = {}
        for mic in self.mics:
            pipeline = self._pipelines.pop(mic, None)
            if pipeline is not None:
                try:
                    self._run_async(pipeline.close())
                except Exception as exc:  # noqa: BLE001 - a failed detach is reported
                    stopped[mic] = {
                        "stopped": False,
                        "error": f"pipeline close failed: {type(exc).__name__}: {exc}",
                    }
            runtime = self._runtimes.pop(mic, None)
            if runtime is None:
                stopped.setdefault(
                    mic, {"stopped": False, "reason": "no orchestrator-owned runtime"}
                )
                continue
            try:
                status = runtime.stop(
                    reason=reason, disable_autostart=False, actor="novamarket-host"
                )
                stopped[mic] = {"stopped": True, "mode": status.get("mode")}
            except Exception as exc:  # noqa: BLE001 - a failed stop is reported
                stopped[mic] = {"stopped": False, "error": f"{type(exc).__name__}: {exc}"}
            finally:
                with contextlib.suppress(Exception):
                    runtime.close()
        return stopped

    def recover(self) -> dict[str, Any]:
        """Close abandoned runtime leases without resuming autonomous mode."""

        from novacontrol.novamarket.autonomy.runtime import AutonomyRuntime

        recovered: dict[str, Any] = {}
        for mic, path in self.paths.items():
            runtime: Any = None
            try:
                runtime = AutonomyRuntime(path)
                recovered[mic] = runtime.recover()
            except Exception as exc:  # noqa: BLE001 - reported, never raised
                recovered[mic] = {"error": f"{type(exc).__name__}: {exc}"}
            finally:
                if runtime is not None:
                    with contextlib.suppress(Exception):
                        runtime.close()
        return recovered

    def session_events_for_mirror(self, *, limit: int = 200) -> list[dict[str, Any]]:
        """Return the newest session-journal rows of every exchange, for the host mirror."""

        rows: list[dict[str, Any]] = []
        for mic in self.mics:
            rows.extend(self._stores[mic].session_events(exchange=mic, limit=limit))
        return rows

    def session_states(self, *, limit: int = 20) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for mic in self.mics:
            rows.extend(self._stores[mic].session_states(limit=limit))
        return rows

    def recent_actions(self, mic: str, *, limit: int = 10) -> list[dict[str, Any]]:
        return self._stores[mic].session_actions(exchange=mic, limit=limit)

    def authorizations(self, *, limit: int = 20) -> dict[str, list[dict[str, Any]]]:
        return {
            mic: [grant.to_dict() for grant in self._stores[mic].authorizations(limit=limit)]
            for mic in self.mics
        }

    def exchange_plans(self) -> list[dict[str, Any]]:
        moment = self._clock()
        plans: list[dict[str, Any]] = []
        for mic in self.mics:
            plans.extend(
                row.to_dict() for row in self._orchestrators[mic].plan(moment)
            )
        return plans

    def next_operation(self) -> dict[str, Any]:
        """The earliest persisted or planned next operation across exchanges."""

        moment = self._clock()
        candidates: list[tuple[datetime, dict[str, Any]]] = []
        for mic in self.mics:
            state = self._stores[mic].session_state(mic, moment.astimezone(
                ZoneInfo("Asia/Kolkata")
            ).date()) or {}
            when = parse_time(state.get("next_action_at"))
            if when is not None:
                candidates.append(
                    (
                        when,
                        {
                            "exchange": mic,
                            "action": state.get("next_action") or "",
                            "at": when.isoformat(),
                            "source": "persisted_session",
                        },
                    )
                )
            for plan in self._orchestrators[mic].plan(moment):
                when = parse_time(plan.next_action_at)
                if when is not None:
                    candidates.append(
                        (
                            when,
                            {
                                "exchange": mic,
                                "action": plan.action,
                                "at": when.isoformat(),
                                "source": "plan",
                            },
                        )
                    )
        if not candidates:
            return {"action": "", "at": "", "exchange": "", "source": ""}
        return min(candidates, key=lambda item: item[0])[1]

    # -- hooks ---------------------------------------------------------------

    def _hooks(self, mic: str) -> OrchestratorHooks:
        def snapshot() -> StoreSnapshot:
            return read_store_snapshot(self.paths[mic], mic=mic)

        def premarket(_exchange: str, moment: datetime) -> StageOutcome:
            from novacontrol.novamarket.autonomy.preparation import (
                PreparationVerdict,
            )

            market = self._orchestrators[mic].classify(mic, moment)
            refresh = self._premarket_step(
                mic,
                moment,
                market.trading_date,
                "premarket_refresh",
                lambda: self._premarket_refresh_once(mic),
            )
            current = snapshot()
            stage = _stage_report(
                current,
                now=moment,
                stage=ReadinessStage.PREMARKET,
                quotes=_empty_quotes([current]),
            )
            preliminary = build_preparation_report(
                exchange=mic,
                trading_date=market.trading_date,
                market=market.to_dict(),
                readiness=stage.detail,
                refresh=refresh,
                generated_at=moment,
            )
            proposals: dict[str, Any] = {}
            evaluation_error = ""
            if stage.ready and preliminary.verdict in (
                PreparationVerdict.READY,
                PreparationVerdict.READY_WITH_WARNINGS,
            ):
                try:
                    proposals = self._premarket_step(
                        mic,
                        moment,
                        market.trading_date,
                        "premarket_proposals",
                        lambda: self._premarket_evaluate_once(mic),
                    )
                except Exception as exc:  # noqa: BLE001 - preparation reports it
                    evaluation_error = f"{type(exc).__name__}: {exc}"
            report = build_preparation_report(
                exchange=mic,
                trading_date=market.trading_date,
                market=market.to_dict(),
                readiness=stage.detail,
                refresh=refresh,
                proposals=proposals,
                generated_at=moment,
                error=evaluation_error,
            )
            ready = report.verdict.allows_activation and stage.ready
            blocking = () if ready else tuple(report.reasons or stage.blocking)
            detail = {
                **dict(stage.detail),
                "verdict": report.verdict.value,
                "preparation": report.to_dict(),
            }
            return StageOutcome(
                stage="premarket",
                ready=ready,
                blocking=blocking,
                detail=detail,
                deferred=stage.deferred,
                counts=stage.counts,
                retryable=report.retryable,
            )

        def market_open(_exchange: str, moment: datetime) -> StageOutcome:
            current = snapshot()
            quotes = asyncio.run(_probe_quotes([current], self._adapter))
            return _stage_report(
                current,
                now=moment,
                stage=ReadinessStage.MARKET_OPEN,
                quotes=quotes,
            )

        def authorization(_exchange: str, moment: datetime) -> AuthorizationOutcome:
            current = snapshot()
            scope = _scope(current)
            grant = self._stores[mic].active_authorization(moment)
            check = verify_authorization(
                grant,
                exchange=mic,
                required_fingerprint=scope.digest(),
                now=moment,
                portfolio_ids=_selected_portfolios(current),
            )
            return AuthorizationOutcome.from_check(check)

        def runtime_status(_exchange: str) -> dict[str, Any]:
            return self._runtime_row(mic, self._clock())

        def _start_runtime(mode: str) -> dict[str, Any]:
            if mode == "monitoring":
                if not self._enable_monitoring_actions:
                    raise RuntimeError(
                        "monitoring start is disabled by monitoring_actions=false"
                    )
            elif mode == "autonomous":
                if not self._enable_runtime_actions:
                    raise RuntimeError(
                        "autonomous runtime start is disabled by runtime_actions=false"
                    )
                # Defense in depth: every caller, not only the orchestrator,
                # must present an exact-scope grant before autonomous start.
                try:
                    check = authorization(mic, self._clock())
                except Exception as exc:  # noqa: BLE001 - unreadable grant fails closed
                    raise RuntimeError(
                        "autonomous runtime start cannot verify authorization: "
                        f"{type(exc).__name__}: {exc}"
                    ) from exc
                if not check.allowed:
                    raise RuntimeError(
                        "autonomous runtime start requires a valid scoped "
                        f"authorization: {check.code}: {check.reason}"
                    )
            else:
                raise RuntimeError(f"unsupported runtime start mode: {mode!r}")
            runtime = self._ensure_runtime(mic)
            status = runtime.start(
                mode,
                reason=(
                    "autonomous session orchestrator activation"
                    if mode == "autonomous"
                    else "monitoring session orchestrator activation"
                ),
                acknowledge_paper_only=(mode == "autonomous"),
                actor="novamarket-orchestrator",
            )
            if str(status.get("mode") or "") != mode:
                raise RuntimeError(
                    f"the runtime reported {status.get('mode')!r} after a {mode!r} start"
                )
            # The accepted monitor → decision → execution pipeline is opened
            # over this same runtime.  A preparation failure fails activation
            # closed instead of leaving an idle lease that looks healthy.
            pipeline = self._pipeline(mic, runtime)
            pipeline.set_authorization(
                lambda: bool(authorization(mic, self._clock()).allowed)
            )
            try:
                prepared = self._run_async(pipeline.prepare())
            except Exception:
                self._pipelines.pop(mic, None)
                self._runtimes.pop(mic, None)
                with contextlib.suppress(Exception):
                    runtime.stop(
                        reason="pipeline preparation failed",
                        disable_autostart=True,
                        actor="novamarket-host",
                    )
                with contextlib.suppress(Exception):
                    runtime.close()
                raise
            return {
                "mode": status.get("mode"),
                "runtime_state": status.get("runtime_state"),
                "owner_id": status.get("owner_id"),
                "lease": status.get("lease"),
                "pipeline": prepared,
            }

        def start(_exchange: str, moment: datetime) -> dict[str, Any]:
            return _start_runtime("autonomous")

        def start_monitoring(_exchange: str, moment: datetime) -> dict[str, Any]:
            return _start_runtime("monitoring")

        def stop(_exchange: str, moment: datetime, reason: str) -> dict[str, Any]:
            pipeline = self._pipelines.pop(mic, None)
            if pipeline is not None:
                with contextlib.suppress(Exception):
                    self._run_async(pipeline.close())
            runtime = self._runtimes.pop(mic, None)
            if runtime is None:
                return {"stopped": False, "reason": "no orchestrator-owned runtime"}
            try:
                status = runtime.stop(
                    reason=reason, disable_autostart=True, actor="novamarket-orchestrator"
                )
                return {"stopped": True, "status": status.get("mode")}
            finally:
                runtime.close()

        def cycle(_exchange: str, moment: datetime) -> dict[str, Any]:
            pipeline = self._pipelines.get(mic)
            if pipeline is None:
                return {
                    "ok": False,
                    "executed": False,
                    "status": "refused",
                    "reason_code": "PIPELINE_NOT_PREPARED",
                    "reason": "the host pipeline was not prepared for this session",
                    "errors": ["the host pipeline was not prepared for this session"],
                }
            return dict(self._run_async(pipeline.cycle()) or {})

        def reconcile(_exchange: str, moment: datetime) -> dict[str, Any]:
            row = self._runtime_row(mic, moment)
            counts = self._counts(mic)
            active_cycle = row.get("active_cycle_id")
            return {
                "ok": not active_cycle and row.get("mode") in ("disabled", ""),
                "runtime": row,
                "counts": counts,
                "active_cycle": active_cycle,
                "orders": counts.get("execution_orders", 0),
                "fills": counts.get("execution_fills", 0),
                "positions": counts.get("portfolio_positions", 0),
            }

        def ingest(_exchange: str, moment: datetime) -> dict[str, Any]:
            """Import official data only for a window this process observed.

            A host that starts after the 18:00 IST publication window on a
            trading day has missed the scheduled step.  Its close is a
            catch-up, not a live post-close action, so it records a deferred
            decision and waits for explicit operator approval instead of
            calling the exchange provider.
            """

            if self._autonomous_ingest_since is not None:
                market = self._orchestrators[mic].classify(mic, moment)
                if market.state is MarketState.CLOSED:
                    try:
                        trading_date = date.fromisoformat(market.trading_date)
                    except ValueError:
                        trading_date = None
                    if trading_date is not None:
                        window = datetime.combine(
                            trading_date,
                            clock_time(18, 0),
                            tzinfo=ZoneInfo("Asia/Kolkata"),
                        )
                        if self._autonomous_ingest_since > window:
                            body = {
                                "status": "deferred_operator",
                                "outcome": "deferred_operator",
                                "attempts": 0,
                                "source": mic,
                                "trade_date": trading_date.isoformat(),
                                "reason": (
                                    "the host started after the 18:00 IST ingest "
                                    "window; a catch-up official import needs "
                                    "explicit operator approval"
                                ),
                                "host_started_at": self._autonomous_ingest_since.isoformat(),
                                "window_at": window.astimezone(UTC).isoformat(),
                            }
                            key = f"{mic}:{trading_date.isoformat()}:ingest_official"
                            existing = self._stores[mic].session_action(key)
                            if existing is None:
                                self._record_ingest(
                                    mic,
                                    trading_date,
                                    moment,
                                    "deferred_operator",
                                    body,
                                )
                            return body
            return self._ingest(mic, moment)

        monitoring_enabled = self._enable_monitoring_actions and not self._read_only
        execution_enabled = self._enable_runtime_actions and not self._read_only
        return OrchestratorHooks(
            # Pre-market and market-open readiness are monitoring stages.  A
            # host with monitoring disabled must not probe providers or build
            # proposals merely because a session opened.
            premarket=premarket if monitoring_enabled else None,
            market_open=market_open if monitoring_enabled else None,
            authorization=authorization,
            start=start if execution_enabled else None,
            start_monitoring=start_monitoring if monitoring_enabled else None,
            stop=stop if (execution_enabled or monitoring_enabled) else None,
            runtime_status=runtime_status,
            cycle=cycle if (execution_enabled or monitoring_enabled) else None,
            reconcile=(
                reconcile if (execution_enabled or monitoring_enabled) else None
            ),
            ingest=(
                ingest
                if self._enable_ingest_actions and not self._read_only
                else None
            ),
        )

    def _premarket_refresh_once(self, mic: str) -> dict[str, Any]:
        if self._premarket_preparer is not None:
            return dict(self._premarket_preparer(mic, self._clock(), "refresh"))
        pipeline = self._pipeline(mic, self._ensure_runtime(mic))
        return dict(self._run_async(pipeline.premarket_refresh()) or {})

    def _premarket_evaluate_once(self, mic: str) -> dict[str, Any]:
        if self._premarket_preparer is not None:
            return dict(self._premarket_preparer(mic, self._clock(), "evaluate"))
        pipeline = self._pipeline(mic, self._ensure_runtime(mic))
        return dict(self._run_async(pipeline.premarket_evaluate()) or {})

    def _premarket_step(
        self,
        mic: str,
        moment: datetime,
        trading_date: str,
        action: str,
        runner: Callable[[], Mapping[str, Any]],
    ) -> dict[str, Any]:
        """Claim one durable premarket step; retry only after a bounded delay."""

        key = f"{mic}:{trading_date}:{action}"
        store = self._stores[mic]
        existing = store.session_action(key)
        attempt = int((existing or {}).get("detail", {}).get("attempt") or 0)
        if existing is not None:
            outcome = str(existing.get("outcome") or "")
            detail = dict(existing.get("detail") or {})
            last = parse_time(existing.get("occurred_at"))
            if outcome in {"passed", "skipped"}:
                return {**detail, "status": detail.get("status") or outcome, "cached": True}
            if last is not None:
                age = (moment - last).total_seconds()
                if outcome == "running" and age < 300:
                    return {
                        **detail,
                        "status": "running",
                        "cached": True,
                        "reason": "a pre-market step is already in progress",
                    }
                if outcome in {"failed", "running"} and age < 300:
                    return {
                        **detail,
                        "status": "backoff",
                        "cached": True,
                        "retry_after_seconds": round(300 - age, 1),
                    }
        retry_before = (
            moment - timedelta(seconds=300)
            if existing is not None
            and str(existing.get("outcome") or "") in {"failed", "running"}
            else None
        )
        claimed = store.claim_session_action(
            action_key=key,
            exchange=mic,
            trading_date=trading_date,
            action=action,
            outcome="running",
            occurred_at=moment,
            detail={"attempt": attempt + 1, "claimed_at": moment.isoformat()},
            retry_before=retry_before,
        )
        if not claimed:
            return {
                "status": "running",
                "cached": True,
                "reason": "another orchestration attempt owns this pre-market step",
            }
        try:
            body = dict(runner() or {})
        except Exception as exc:  # noqa: BLE001 - recorded and reported by the stage
            message = f"{type(exc).__name__}: {exc}"
            detail = {"attempt": attempt + 1, "status": "failed", "errors": [message]}
            store.update_session_action(
                action_key=key, outcome="failed", occurred_at=moment, detail=detail
            )
            return {**detail, "error": message}
        status = str(body.get("status") or "completed")
        outcome = (
            "passed"
            if status in {"completed", "partial"}
            else "skipped"
            if status in {"skipped", "no_instruments"}
            else "failed"
        )
        detail = {**body, "attempt": attempt + 1, "status": status}
        store.update_session_action(
            action_key=key, outcome=outcome, occurred_at=moment, detail=detail
        )
        return detail

    def _ingest(self, mic: str, moment: datetime) -> dict[str, Any]:
        """One official end-of-day import, claimed per exchange and session.

        The official file is imported through the existing validated bhavcopy
        pipeline.  No bar is synthesised, a retrieval timestamp never replaces
        the exchange's own timestamp, and a failed attempt is bounded and
        recorded rather than retried forever.
        """

        if not self._enable_ingest_actions:
            return {
                "status": "disabled",
                "outcome": "disabled",
                "attempts": 0,
                "source": mic,
                "reason": (
                    "official ingestion is disabled by ingest_actions=false; "
                    "no file was downloaded and no bar was written"
                ),
            }

        from novacontrol.novamarket.marketdata.store import MarketDataStore

        market = self._orchestrators[mic].classify(mic, moment)
        raw_date = market.trading_date
        trading_date = (
            raw_date
            if isinstance(raw_date, date)
            else date.fromisoformat(str(raw_date))
        )
        if market.state is not MarketState.CLOSED:
            return {
                "status": "not_applicable",
                "reason": f"the exchange is {market.state.value.lower()}, not closed",
            }
        local = moment.astimezone(ZoneInfo("Asia/Kolkata"))
        if local.time() < clock_time(18, 0):
            return {
                "status": "deferred",
                "reason": "official files publish after 18:00 IST",
                "retry_after": datetime.combine(
                    trading_date, clock_time(18, 0), tzinfo=ZoneInfo("Asia/Kolkata")
                ).isoformat(),
            }
        key = f"{mic}:{trading_date.isoformat()}:ingest_official"
        existing = self._stores[mic].session_action(key)
        attempts = int((existing or {}).get("detail", {}).get("attempts") or 0)
        if existing is not None and str(existing.get("outcome")) == "passed":
            return {"status": "already_completed", "detail": existing.get("detail", {})}
        if attempts >= 3:
            return {
                "status": "failed",
                "reason": "the bounded official-ingest attempts are exhausted",
                "attempts": attempts,
            }
        last = parse_time((existing or {}).get("occurred_at"))
        if existing is not None and last is not None and (moment - last) < timedelta(minutes=15):
            return {
                "status": "backoff",
                "reason": "waiting before the next bounded official-ingest attempt",
                "attempts": attempts,
            }
        store = MarketDataStore(self.paths[mic])
        attempt = attempts + 1
        # The checkpoint skips sessions already completed, so a normal daily
        # run still prices only the missing files.  This is the catch-up path
        # for a host that was offline on an earlier publication day.
        backfill_start = trading_date - timedelta(days=OFFICIAL_INGEST_LOOKBACK_DAYS)
        detail: dict[str, Any] = {
            "attempts": attempt,
            "source": mic,
            "trade_date": trading_date.isoformat(),
            "requested_range": {
                "start": backfill_start.isoformat(),
                "end": trading_date.isoformat(),
            },
        }
        try:
            if mic == "XNSE":
                from novacontrol.novamarket.marketdata.nse_bhavcopy import (
                    import_nse_bhavcopy,
                )

                result = import_nse_bhavcopy(
                    store,
                    start=backfill_start,
                    end=trading_date,
                    checkpoint_path=Path(self.paths[mic]).parent
                    / "official_ingest_checkpoint.json",
                    max_sessions=OFFICIAL_INGEST_LOOKBACK_DAYS,
                    clock=lambda: moment,
                )
            elif mic == "XBOM":
                from novacontrol.novamarket.marketdata.bse_bhavcopy import (
                    import_bse_bhavcopy,
                )

                result = import_bse_bhavcopy(
                    store,
                    start=backfill_start,
                    end=trading_date,
                    checkpoint_path=Path(self.paths[mic]).parent
                    / "official_ingest_checkpoint.json",
                    max_sessions=OFFICIAL_INGEST_LOOKBACK_DAYS,
                    clock=lambda: moment,
                )
            else:
                return {"status": "not_applicable", "reason": f"no official source for {mic}"}
        except Exception as exc:  # noqa: BLE001 - a provider failure is reported
            detail["error"] = f"{type(exc).__name__}: {exc}"
            detail["outcome"] = "failed"
            self._record_ingest(mic, trading_date, moment, "failed", detail)
            return {"status": "failed", **detail}
        finally:
            with contextlib.suppress(Exception):
                store.close()
        sessions = list(result.get("sessions") or ())
        errors = list(result.get("errors") or ())
        completed = trading_date.isoformat() in {
            str(row.get("date")) for row in sessions
        }
        detail.update(
            {
                "sessions": sessions,
                "errors": errors,
                "inserted": int(result.get("inserted") or 0),
                "duplicate": int(result.get("duplicate") or 0),
                "conflict": int(result.get("conflict") or 0),
                "rejected": int(result.get("rejected") or 0),
            }
        )
        outcome = "passed" if completed and not errors else "failed"
        detail["outcome"] = outcome
        self._record_ingest(mic, trading_date, moment, outcome, detail)
        return {"status": outcome, **detail}

    def _record_ingest(
        self,
        mic: str,
        trading_date: date,
        moment: datetime,
        outcome: str,
        detail: dict[str, Any],
    ) -> None:
        if not self._enable_ingest_actions:
            return
        key = f"{mic}:{trading_date.isoformat()}:ingest_official"
        with contextlib.suppress(Exception):
            self._stores[mic].record_session_action(
                action_key=key,
                exchange=mic,
                trading_date=trading_date.isoformat(),
                action="ingest_official",
                outcome=outcome,
                occurred_at=moment,
                detail=detail,
            )
            self._stores[mic].update_session_action(
                action_key=key,
                outcome=outcome,
                occurred_at=moment,
                detail=detail,
            )

    def _runtime_row(self, mic: str, moment: datetime) -> dict[str, Any]:
        row = self._stores[mic].connection.execute(
            "SELECT mode, desired_mode, runtime_state, owner_id, lease_token, "
            "lease_expires_at, active_cycle_id FROM autonomy_runtime WHERE id = 1"
        ).fetchone()
        if row is None:
            return {"available": False}
        body = dict(row)
        expires = parse_time(body.get("lease_expires_at"))
        body["lease"] = {
            "held": bool(body.get("lease_token")),
            "valid": bool(body.get("lease_token")) and expires is not None and expires > moment,
            "owner": body.get("owner_id", ""),
            "expires_at": body.get("lease_expires_at"),
        }
        body["available"] = True
        return body

    def _counts(self, mic: str) -> dict[str, int]:
        conn = self._stores[mic].connection
        counts: dict[str, int] = {}
        for table in ("execution_orders", "execution_fills", "portfolio_positions"):
            try:
                counts[table] = int(
                    (conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone() or [0])[0]
                )
            except sqlite3.Error:
                counts[table] = -1
        return counts

    # -- operations ----------------------------------------------------------

    def status(self) -> dict[str, Any]:
        return {
            "ok": True,
            "now": self._clock().isoformat(),
            "paper_only": PAPER_ONLY,
            "live_trading": LIVE_TRADING,
            "broker_connected": BROKER_CONNECTED,
            "runtime_actions_enabled": self._enable_runtime_actions,
            "monitoring_actions_enabled": self._enable_monitoring_actions,
            "ingest_actions_enabled": self._enable_ingest_actions,
            "capabilities": {
                "autonomous_execution": self._enable_runtime_actions,
                "monitoring_lifecycle": self._enable_monitoring_actions,
                "monitoring_cycles": self._enable_monitoring_actions,
                "official_ingestion": self._enable_ingest_actions,
            },
            "exchanges": [
                self._orchestrators[mic].status(self._clock()) for mic in self.mics
            ],
            "authorizations": {
                mic: [grant.to_dict() for grant in self._stores[mic].authorizations(limit=20)]
                for mic in self.mics
            },
        }

    def plan(self) -> dict[str, Any]:
        plans: list[dict[str, Any]] = []
        for mic in self.mics:
            plans.extend(
                row.to_dict()
                for row in self._orchestrators[mic].plan(self._clock())
            )
        return {"ok": True, "now": self._clock().isoformat(), "plans": plans}

    def tick(self) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for mic in self.mics:
            # Exchanges are independent: an unexpected failure in one tick is
            # reported as that exchange's failed cycle, never as a reason to
            # skip the other exchange on the same pass.
            try:
                body = self._orchestrators[mic].tick(self._clock()).to_dict()
            except Exception as exc:  # noqa: BLE001 - one exchange must not stop the host
                message = f"{type(exc).__name__}: {exc}"
                results.append(
                    {
                        "ok": False,
                        "exchange": mic,
                        "exchanges": [],
                        "actions": [],
                        "cycle": {
                            "exchange": mic,
                            "action": "cycle",
                            "outcome": "failed",
                            "executed": False,
                            "errors": [message],
                        },
                    }
                )
                continue
            body.setdefault("exchange", mic)
            body["cycle"] = next(
                (
                    action
                    for action in body.get("actions", ())
                    if action.get("action") == "cycle"
                ),
                None,
            )
            results.append(body)
        return {"ok": all(row["ok"] for row in results), "results": results}

    def heartbeat(self) -> dict[str, Any]:
        """Renew only runtimes that can hold a lease.

        A monitoring/autonomous runtime that was stopped and has no lease is
        expected to return false; journaling that every tick hides a real lease
        loss.  A runtime with a lease, or an active mode, still reports a
        failure so the supervisor can record the transition.
        """

        renewed: dict[str, bool] = {}
        for mic, runtime in self._runtimes.items():
            try:
                snapshot = dict(runtime.status() or {})
                lease = snapshot.get("lease")
                lease = dict(lease) if isinstance(lease, Mapping) else {}
                if (
                    str(snapshot.get("mode") or "disabled") == "disabled"
                    and not bool(lease.get("held"))
                ):
                    continue
                renewed[mic] = bool(runtime.heartbeat())
            except Exception:  # noqa: BLE001 - a lease failure is reported by status
                renewed[mic] = False
        return renewed

    def authorize(
        self,
        *,
        operator: str,
        reason: str,
        expires_days: int,
        actor: str,
    ) -> dict[str, Any]:
        now = self._clock()
        grants: dict[str, Any] = {}
        combined = []
        for mic in self.mics:
            snapshot = read_store_snapshot(self.paths[mic], mic=mic)
            combined.append(_scope(snapshot))
        grant_id = f"auth_{fingerprint({'scopes': [scope.to_dict() for scope in combined]})[:16]}"
        for mic, scope in zip(self.mics, combined, strict=True):
            grant = AuthorizationGrant(
                authorization_id=f"{grant_id}_{mic}",
                scope=scope,
                granted_by=operator,
                granted_at=now,
                effective_from=now,
                expires_at=now + timedelta(days=max(1, expires_days)),
                reason=reason,
                recurring=True,
                paper_only=True,
                live_trading=False,
                broker_connected=False,
            )
            grants[mic] = self._stores[mic].grant_authorization(grant, now=now)
        return {
            "ok": True,
            "granted_at": now.isoformat(),
            "operator": operator,
            "expires_at": (now + timedelta(days=max(1, expires_days))).isoformat(),
            "grants": grants,
            "audit": "one append-only grant event per exchange store",
        }

    def revoke(self, *, authorization_id: str, reason: str, actor: str) -> dict[str, Any]:
        now = self._clock()
        revoked: dict[str, Any] = {}
        for mic in self.mics:
            store = self._stores[mic]
            identifier = authorization_id
            if store.authorization(identifier) is None:
                identifier = f"{authorization_id}_{mic}"
            if store.authorization(identifier) is None:
                continue
            revoked[mic] = store.revoke_authorization(
                identifier, now=now, reason=reason, actor=actor
            )
        if not revoked:
            raise SystemExit(f"no authorization matched {authorization_id!r}")
        return {"ok": True, "revoked": revoked}

    def add_notice(
        self,
        *,
        exchange: str,
        day: date,
        kind: str,
        source: str,
        reason: str,
        opens_at: str,
        closes_at: str,
    ) -> dict[str, Any]:
        from novacontrol.novamarket.autonomy.market_status import SessionNotice

        notice = SessionNotice(
            notice_id=f"notice_{exchange.lower()}_{day.isoformat()}_{kind.lower()}",
            exchange=exchange,
            trading_date=day,
            kind=kind,
            source=source,
            observed_at=self._clock(),
            reason=reason,
            opens_at=opens_at,
            closes_at=closes_at,
        )
        return self._stores[exchange].save_session_notice(notice)


