"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
import faulthandler
import hashlib
import json
import logging
import os
import sys
import time
from collections.abc import Mapping, MutableMapping
from datetime import date, datetime
from os import PathLike
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import Request

from novacontrol.api.auth import (
    LOCAL_SESSION_COOKIE,
    ApiTokenAuthenticator,
    AuthenticationResult,
    LocalSessionTokens,
)
from novacontrol.api.middleware import (
    RateLimitMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
)
from novacontrol.api.models import (
    ApiSurface,
    AskRequest,
    BrainDecideRequest,
    CommandPlanRequest,
    ExploreRequest_,
)
from novacontrol.application import NovaControlApplication
from novacontrol.business import (
    BusinessConflict,
    BusinessError,
    DuplicateOpportunity,
    OpportunityNotFound,
    ResearchUnavailable,
)
from novacontrol.core.events import Event
from novacontrol.customer import (
    CommunicationNotConfigured,
    ConsentRequired,
    CustomerBudgetExceeded,
    CustomerConflict,
    CustomerError,
    CustomerNotFound,
    CustomerRecordNotFound,
    CustomerValidationError,
    ProductNotLaunched,
)
from novacontrol.explore import ExploreRequest
from novacontrol.explore.trending import TrendingTopicsProvider
from novacontrol.finops import (
    FinOpsAuthorizationError,
    FinOpsBudgetExceeded,
    FinOpsConflict,
    FinOpsError,
    FinOpsRecordNotFound,
    FinOpsValidationError,
    PeriodClosed,
    VentureNotFound,
)
from novacontrol.novaforge import (
    AutonomyConflictError,
    BenchmarkConflictError,
    BenchmarkNotFoundError,
    BenchmarkValidationError,
    CoachError,
    CoachNotFoundError,
    EvaluationConflictError,
    EvaluationError,
    ExperimentConflictError,
    ExperimentError,
    ExperimentNotFoundError,
    GameNotFoundError,
    MissionValidationError,
    SessionConflictError,
    SessionTransitionError,
    TimelineQueryError,
)
from novacontrol.novaforge.knowledge import (
    KnowledgeEvidence,
    candidate_from_payload,
)
from novacontrol.optimization.models import PrivacyAction
from novacontrol.perception import DEFERRED_PHASES, PERCEPTION_SCHEMA_VERSION
from novacontrol.planning import PlanningEngine
from novacontrol.portfolio import (
    ApprovalRequired as PortfolioApprovalRequired,
)
from novacontrol.portfolio import (
    LifecycleGateError,
    PortfolioAuthorizationError,
    PortfolioConflict,
    PortfolioError,
    PortfolioNotFound,
    PortfolioRecordNotFound,
    PortfolioValidationError,
    PortfolioVentureNotFound,
)
from novacontrol.product import (
    ApprovalRequired,
    BudgetExceeded,
    OpportunityNotEligible,
    ProductConflict,
    ProductError,
    ProductNotFound,
    ProductValidationError,
    QualityGateError,
    WorkspaceError,
)
from novacontrol.release import ReleaseHardeningChecker, RuntimePackageBuilder, SystemHealthMonitor
from novacontrol.settings import ApprovalMode
from novacontrol.telemetry import SystemTelemetry

_ASSET_VERSION_MARKER = "__NC_ASSET_VERSION__"
# Visible UI build stamp in the sidebar footer; same content-derived version,
# shortened, so a stale cached page is instantly distinguishable from current UI.
_UI_VERSION_MARKER = "__NC_UI_VERSION__"
# Local-launch convenience: for a loopback page this non-secret flag is "1"
# (the page then relies on the HttpOnly local-session cookie and stores no key).
_LOCAL_SESSION_MARKER = "__NC_LOCAL_SESSION__"

# "Delete All Tasks" undo: wiped records held in memory behind one-shot tokens.
# Process-scoped (an undo cannot reach across a restart) and time-boxed; the
# token store is bounded by the expiry sweep on every undo look-up.
_TASK_UNDO_WINDOW_SECONDS = 30.0
_task_clear_snapshots: dict[str, dict[str, Any]] = {}


def _telemetry_sampler_enabled() -> bool:
    """Whether the slow-sensor sampler thread runs.

    Off by environment for test runs, which would otherwise spawn a probe
    process per app instance. The endpoint still works with it off: the cheap
    metrics are read live and the sampled ones report themselves unavailable.
    """
    disabled = os.environ.get("NOVACONTROL_DISABLE_TELEMETRY_SAMPLER", "").strip().lower()
    return disabled not in {"1", "true", "yes", "on"}


def _is_loopback_request(request: Any) -> bool:
    """True only for a genuinely local page (client AND Host are loopback).

    The Host check keeps a reverse proxy that forwards a public hostname from
    being treated as local, so a remote visitor never receives a local session.
    """
    client = getattr(request, "client", None)
    client_host = str(getattr(client, "host", "") or "").strip("[]").lower()
    if client_host not in {"127.0.0.1", "::1", "localhost"}:
        return False
    headers = getattr(request, "headers", {}) or {}
    host_header = str(headers.get("host") or "").strip()
    hostname = (urlsplit(f"//{host_header}").hostname or "").strip("[]").lower()
    return hostname in {"127.0.0.1", "::1", "localhost"}


def _static_asset_version(static_dir: Path) -> str:
    """Content-derived cache-bust version for every static asset.

    There is no build step — the files on disk are the product — so the version
    is a hash of the asset tree itself: any HTML/CSS/JS edit changes the token
    and rekeys every asset URL. That forces fresh fetches even for browsers with
    heuristic cache entries from before the no-store headers existed, without
    anyone hand-bumping a date token. Computed per request, so edits made while
    the server is running take effect on the next page load.
    """
    digest = hashlib.sha1()
    for path in sorted(static_dir.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(static_dir).as_posix().encode("utf-8"))
            digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def _never_cache_headers() -> dict[str, str]:
    """Headers that forbid storing HTML/CSS/JS, so UI edits show on the next load.

    This is a local dev-style app with no build step: the files on disk ARE the
    product, so every response must be non-storable. "no-cache" alone only forces
    revalidation and still allows heuristic reuse of entries cached before the
    header existed; "no-store" forbids caching the response at all, which is the
    only guarantee that a future request can never be served stale bytes.
    """
    return {
        "Cache-Control": "no-cache, no-store, max-age=0, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
    }


def _observation_batch(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """The observations one ``/world/observe`` body carries — one or many.

    Accepts a single observation, an ``observations`` list, or a ``perception`` /
    ``scene`` payload folded into one observation. The batch shape exists because
    a caller replaying a capture has several observations and should not need one
    round trip per frame.
    """
    many = payload.get("observations")
    if isinstance(many, list) and many:
        shared = {key: value for key, value in payload.items() if key != "observations"}
        merged: list[dict[str, Any]] = []
        for item in many:
            if isinstance(item, dict):
                merged.append({**shared, **item})
        return merged or [payload]
    return [payload]


def sse_frame(event: Event) -> str:
    """Serialize one bus event as an SSE frame with a correlation id.

    Correlation contract: every frame names its activity. Sources that track
    runs (explore/command progress) put the RUN-scoped id in the payload;
    everything else falls back to the event's own id, so a consumer can always
    group frames into activities.
    """
    payload = dict(event.payload)
    payload["event_type"] = event.type
    if event.correlation_id and "correlation_id" not in payload:
        payload["correlation_id"] = event.correlation_id
    return f"event: {event.type}\ndata: {json.dumps(payload, default=str)}\n\n"


def _csv(value: str) -> tuple[str, ...]:
    """A comma-separated query parameter as a tuple, with no empty entries.

    Query strings carry lists as text; parsing them in ONE place keeps every
    endpoint's idea of "a list of names" the same as the next one's.
    """
    return tuple(item.strip() for item in str(value or "").split(",") if item.strip())


def _routing_preview(nova: NovaControlApplication, text: str, intent: str) -> dict[str, Any]:
    """A small preview of what the user would actually see for a landing rung.

    Cheap and side-effect free by design: scratch answers run locally, plan
    outlines are deterministic, and the research "headline" uses the same
    offline overview generator the report would show — full research (sources,
    key points) is one click away in the Explore panel, never triggered here.
    """
    from novacontrol.brain.scratch import scratchable_intent
    from novacontrol.explore.sections import overview as overview_headline

    try:
        scratchable = scratchable_intent(text.lower())
        if scratchable:
            payload = nova.brain.scratch.answer(text, context=nova.status())
            return {"kind": "scratch", "text": str(payload.get("message", ""))[:400]}
        if intent == "explore":
            return {
                "kind": "explore",
                "headline": overview_headline(text, ())[:200],
                "note": "Running Explore adds sources, key points, and a detailed explanation.",
            }
        if intent == "plan":
            plan = PlanningEngine().create_plan(text)
            return {
                "kind": "plan",
                "outline": [step.title for step in plan.steps][:8],
                "needs_clarification": bool(getattr(plan, "needs_clarification", False)),
            }
        if intent in ("desktop_automation", "phone_control", "browser_automation"):
            device_plan = nova.plan_command(text)
            return {
                "kind": "plan",
                "outline": [str(a.get("type") or a.get("action") or "") for a in device_plan.get("workflow", {}).get("actions", [])][:8],
                "target": device_plan.get("target"),
                "summary": str(device_plan.get("summary", ""))[:200],
            }
        if intent == "chat":
            return {"kind": "info", "text": "Answered by the configured chat model."}
        return {"kind": "info", "text": f"Routed to {intent}. Open that panel to run it."}
    except Exception as exc:  # a broken preview must never break the trace
        return {"kind": "info", "text": f"Preview unavailable: {type(exc).__name__}"}


def create_app() -> Any:
    """Create the NovaControl API app."""
    with contextlib.suppress(Exception):  # pragma: no cover - stream may be closed
        faulthandler.enable(file=sys.stderr)
    _create_started = time.perf_counter()
    # Daily-updates provider for the Explore panel's topic suggestions: one
    # per app (cached + rotating), edition defaults to India.
    # Phase 14.3: headline topics come from outside the machine, so the pool
    # obeys the same allow_external_search control Explore does — behind the
    # policy's ONE decision rather than a second check of its own.
    trending = TrendingTopicsProvider(
        external_allowed=lambda: nova.privacy.allows(PrivacyAction.EXTERNAL_SEARCH)
    )
    try:
        from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
        from fastapi.middleware.gzip import GZipMiddleware
        from fastapi.responses import FileResponse, HTMLResponse
        from fastapi.staticfiles import StaticFiles
    except ModuleNotFoundError as exc:  # pragma: no cover - depends on optional install
        raise RuntimeError("FastAPI is not installed. Run `pip install -e .` first.") from exc

    def _required_field(payload: dict[str, Any], key: str = "run_id") -> str:
        """A field the handler cannot work without, or a 422 that names it.

        A missing required field is the caller's mistake, not a server fault:
        reading it with ``payload[key]`` raised a KeyError and answered 500 with
        a traceback naming an internal field. Every handler that needs a field
        to do anything now gets 422 + that field's name, which is the contract
        the rest of this API already uses (``/plan/run``, ``/audit/delete``).
        """
        # A key present with a JSON null is as absent as a missing one:
        # str(None) is "None", which would travel on as a real value.
        raw = payload.get(key)
        value = "" if raw is None else str(raw).strip()
        if not value:
            raise HTTPException(status_code=422, detail=f"{key} is required.")
        return value

    def _boolean_field(
        payload: Mapping[str, Any], key: str, *, default: bool = False
    ) -> bool:
        """A consent/control flag must be a real JSON boolean.

        Coercing with ``bool(value)`` treats the strings ``"false"`` and
        ``"no"``, and the number ``0``'s neighbours, as consent: a caller that
        sends ``"false"`` would approve a configuration restore. The boundary
        refuses non-booleans with a 422 instead of guessing what was meant.
        """
        raw = payload.get(key, default)
        if not isinstance(raw, bool):
            raise HTTPException(status_code=422, detail=f"{key} must be true or false.")
        return raw

    def _is_missing(result: dict[str, Any]) -> bool:
        """Whether a refusal is really a 404 (that thing does not exist)."""
        reason = str(result.get("reason", ""))
        return reason.startswith("no run ") or reason.startswith("no dataset version")

    def _training_refused(
        result: dict[str, Any], what: str, *, status_code: int = 409
    ) -> dict[str, Any]:
        """A refused training action is its own HTTP status, never a silent 200.

        The body the manager returns already names the reason ("a completed run
        cannot be cancelled", "approval requires a recorded passing evaluation"),
        and that reason is what the caller needs to read — so it is passed through
        as the detail rather than replaced with a generic message.
        """
        if not result.get("ok"):
            raise HTTPException(
                status_code=status_code,
                detail=str(result.get("reason", f"the {what} was refused")),
            )
        return result

    class NoCacheStaticFiles(StaticFiles):
        """Static files that are never cached, so UI edits appear on the next load."""

        def file_response(
            self,
            full_path: str | PathLike[str],
            stat_result: os.stat_result,
            scope: MutableMapping[str, Any],
            status_code: int = 200,
        ) -> Any:
            response = super().file_response(full_path, stat_result, scope, status_code)
            response.headers.update(_never_cache_headers())
            return response

    authenticator = ApiTokenAuthenticator(os.getenv("NOVACONTROL_API_TOKEN"))
    local_sessions = LocalSessionTokens()
    api_surface = ApiSurface.default()
    nova = NovaControlApplication(data_dir=Path("data"))
    # The self-management health check can report the real surface only when
    # this process actually serves it; an embedded application leaves this
    # unset and the check honestly reports SKIPPED.
    nova.api_surface = api_surface
    app = FastAPI(title="NovaControl", version="0.1.0")

    # Middleware (order matters: last added = first executed)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RateLimitMiddleware, max_requests=120, window_seconds=60.0)

    static_dir = Path(__file__).resolve().parents[1] / "web" / "static"
    if static_dir.exists():
        app.mount("/static", NoCacheStaticFiles(directory=static_dir), name="static")

    # Real system telemetry for the Command Center. The GPU/network/temperature
    # probe costs seconds, so a daemon thread samples it on a slow cadence and
    # /system/telemetry serves the cached reading — a poll never spawns anything.
    telemetry = SystemTelemetry(nova, background=_telemetry_sampler_enabled())

    @app.on_event("startup")
    async def start_telemetry() -> None:
        telemetry.start()

    @app.on_event("startup")
    async def startup() -> None:
        await nova.start()
        nova.api_server_started = True

    @app.on_event("shutdown")
    async def shutdown() -> None:
        telemetry.stop()
        await nova.stop()

    async def require_auth(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> str:
        result = authenticator.authenticate(authorization)
        # A loopback page authenticates with its short-lived HttpOnly session
        # cookie, so no key is ever stored in the page or in localStorage.
        if not result.authenticated and local_sessions.validate(
            request.cookies.get(LOCAL_SESSION_COOKIE)
        ):
            return "local-session"
        if not result.authenticated:
            raise HTTPException(status_code=401, detail=result.reason)
        return result.principal

    @app.get("/health")
    async def health() -> dict[str, str]:
        # The build id belongs to liveness, not decoration: the UI files on disk
        # ARE the product (no build step), so a long-lived page can be rendering
        # CSS/JS from before an edit — which is how an already-fixed layout bug
        # keeps being reported. The page compares its own stamp against this and
        # offers a reload, so "which build am I looking at" is never a mystery.
        return {"status": "ok", "ui_version": _static_asset_version(static_dir)}

    @app.get("/")
    async def web_app(request: Request) -> Any:
        # Never store index.html, and inject the content-derived asset version
        # into every script/link URL so edits rekey assets without a manual bump.
        html = (static_dir / "index.html").read_text(encoding="utf-8")
        version = _static_asset_version(static_dir)
        # The sidebar footer shows the same content-derived build id (shortened)
        # that /health reports, so a stale cached page is recognizable at a
        # glance and self-detecting: the page polls /health and says so.
        # Never hand-write a date token here — the hash is the stamp.
        # Loopback launches receive a short-lived local session as an HttpOnly
        # cookie; the admin key itself is never written into the page. ?forget=1
        # drops the cookie so an explicit "Clear key" really locks the page.
        forget = request.query_params.get("forget") == "1"
        issued = not forget and authenticator.enabled and _is_loopback_request(request)
        html = html.replace(_ASSET_VERSION_MARKER, version).replace(_UI_VERSION_MARKER, version[:8])
        html = html.replace(_LOCAL_SESSION_MARKER, "1" if issued else "")
        response = HTMLResponse(content=html, headers=_never_cache_headers())
        if forget:
            response.delete_cookie(LOCAL_SESSION_COOKIE, path="/")
        elif issued:
            response.set_cookie(
                LOCAL_SESSION_COOKIE,
                local_sessions.mint(),
                httponly=True,
                samesite="strict",
                path="/",
            )
        return response

    @app.get("/status")
    async def status() -> dict[str, Any]:
        return {
            "name": "NovaControl",
            "status": "ok",
            "api": api_surface.to_dict(),
            "auth_enabled": authenticator.enabled,
            "app": nova.status(),
        }

    @app.get("/system/health")
    async def system_health() -> dict[str, Any]:
        return SystemHealthMonitor(Path.cwd()).run(nova.status()).to_dict()

    @app.get("/system/telemetry")
    async def system_telemetry() -> dict[str, Any]:
        """Live machine metrics for the Command Center, all of them real.

        Cheap metrics (CPU, RAM, disk, battery, uptime) are read live on each
        request; the expensive ones come from the sampler thread's cache. Every
        metric carries `available` and, when false, the reason — the UI renders
        "Unavailable" rather than a plausible-looking number nobody measured.
        """
        return telemetry.payload()

    # ── Phase 34: trustworthy self-management ──────────────────────────
    #
    # Every control calls the real service. GETs read cached/stored state; the
    # health and diagnostics POSTs are the only routes that run the probes, so a
    # status poll never becomes a hidden diagnostic pass.

    def _self_management_exception(exc: Exception) -> HTTPException:
        if isinstance(exc, KeyError):
            return HTTPException(status_code=404, detail=str(exc).strip("'\""))
        if isinstance(exc, PermissionError):
            return HTTPException(status_code=403, detail=str(exc))
        return HTTPException(status_code=409, detail=str(exc))

    @app.get("/self-management")
    async def self_management(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management_status()

    @app.post("/self-management/health")
    async def self_management_health(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        only = payload.get("only")
        try:
            names = (
                tuple(str(item) for item in only if str(item).strip())
                if isinstance(only, list)
                else None
            )
            return await nova.self_management.health_check(only=names, explain=True)
        except KeyError as exc:
            raise _self_management_exception(exc) from exc

    @app.post("/self-management/diagnose")
    async def self_management_diagnose(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Run the roster without opening incidents; returns evidence + findings."""
        return await nova.self_management.health_check(explain=False)

    @app.get("/self-management/incidents")
    async def self_management_incidents(
        open_only: bool = False,
        component: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        rows = nova.self_management.incidents.list(
            open_only=open_only, component=component, limit=max(1, min(int(limit), 200))
        )
        return {
            "incidents": [row.to_dict() for row in rows],
            "report": nova.self_management.incidents.report(),
            "recurrence": list(nova.self_management.incidents.recurrence_groups()),
        }

    @app.get("/self-management/incidents/{incident_id}")
    async def self_management_incident(
        incident_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            incident = nova.self_management.incidents.get(incident_id)
        except KeyError as exc:
            raise _self_management_exception(exc) from exc
        return {
            "incident": incident.to_dict(),
            "recommendations": [
                dict(row) for row in nova.self_management.recovery.recommend(incident)
            ],
        }

    @app.post("/self-management/incidents/{incident_id}/investigate")
    async def self_management_investigate(
        incident_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.self_management.investigate(
                incident_id, use_agent=bool((payload or {}).get("agent", False))
            )
        except KeyError as exc:
            raise _self_management_exception(exc) from exc

    @app.post("/self-management/incidents/{incident_id}/recommend")
    async def self_management_recommend(
        incident_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.self_management.recommend(incident_id)
        except (KeyError, ValueError) as exc:
            raise _self_management_exception(exc) from exc

    @app.post("/self-management/incidents/{incident_id}/recover")
    async def self_management_recover(
        incident_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        action_id = str(payload.get("action_id", "")).strip()
        if not action_id:
            raise HTTPException(status_code=422, detail="action_id is required.")
        approved = _boolean_field(payload, "approved")
        try:
            return await nova.self_management.recover(
                incident_id, action_id, approved=approved, approved_by=principal
            )
        except (KeyError, PermissionError, ValueError) as exc:
            raise _self_management_exception(exc) from exc

    @app.post("/self-management/pause")
    async def self_management_pause(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.pause(reason=str(payload.get("reason", "")))

    @app.post("/self-management/resume")
    async def self_management_resume(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.resume()

    @app.post("/self-management/policy")
    async def self_management_policy(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.self_management.configure(
                mode=payload.get("mode"),
                paused=payload.get("paused") if isinstance(payload.get("paused"), bool) else None,
                max_actions_per_window=payload.get("max_actions_per_window")
                if isinstance(payload.get("max_actions_per_window"), int)
                else None,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/self-management/maintenance")
    async def self_management_maintenance(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.maintenance.status()

    @app.post("/self-management/maintenance/preview")
    async def self_management_maintenance_preview(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.maintenance_preview()

    @app.post("/self-management/maintenance/run")
    async def self_management_maintenance_run(
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.self_management.maintenance_run(
                approved=_boolean_field(payload, "approved"), approved_by=principal
            )
        except PermissionError as exc:
            raise _self_management_exception(exc) from exc

    @app.get("/self-management/configuration")
    async def self_management_configuration(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.configuration_report()

    @app.post("/self-management/configuration/snapshot")
    async def self_management_configuration_snapshot(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.self_management.snapshot_configuration(
            note=str(payload.get("note", ""))
        )

    @app.post("/self-management/configuration/restore")
    async def self_management_configuration_restore(
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        raw_version = payload.get("version")
        if not isinstance(raw_version, (int, str)) or isinstance(raw_version, bool):
            raise HTTPException(status_code=422, detail="version must be an integer.")
        try:
            version = int(raw_version)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="version must be an integer.") from exc
        try:
            return await nova.self_management.restore_configuration(
                version,
                approved=_boolean_field(payload, "approved"),
                approved_by=principal,
            )
        except (KeyError, PermissionError, ValueError) as exc:
            raise _self_management_exception(exc) from exc

    # ── Phase 35: business opportunity and validation engine ────────────
    #
    # These routes call the real service and its evidence rules. No route
    # executes an external experiment, purchase, advertisement or customer
    # contact; approvals only record an operator decision.

    def _business_exception(exc: Exception) -> HTTPException:
        if isinstance(exc, OpportunityNotFound):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, DuplicateOpportunity):
            return HTTPException(
                status_code=409,
                detail={"message": str(exc), "existing_id": exc.existing_id},
            )
        if isinstance(exc, ResearchUnavailable):
            return HTTPException(status_code=503, detail=str(exc))
        if isinstance(exc, BusinessConflict):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, BusinessError):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, PermissionError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, (TypeError, ValueError)):
            return HTTPException(status_code=422, detail=str(exc))
        return HTTPException(status_code=409, detail=str(exc))

    def _payload_mapping(payload: Mapping[str, Any], key: str) -> dict[str, Any] | None:
        raw = payload.get(key)
        if raw is None:
            return None
        if not isinstance(raw, Mapping):
            raise HTTPException(status_code=422, detail=f"{key} must be an object.")
        return dict(raw)

    @app.get("/business/status")
    async def business_status(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.business_opportunities.status()

    @app.get("/business/opportunities")
    async def business_opportunities(
        q: str = "",
        stage: str = "",
        industry: str = "",
        limit: int = 50,
        offset: int = 0,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.business_opportunities.list_opportunities(
            query=q, stage=stage, industry=industry, limit=limit, offset=offset
        )

    @app.post("/business/discovery/scan")
    async def business_discovery_scan(
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            limit = int(payload.get("limit", 5))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="limit must be an integer.") from exc
        try:
            return await nova.business_opportunities.scan_signals(
                query=str(payload.get("query", "")),
                signal_type=str(payload.get("signal_type", "market_trend")),
                limit=limit,
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities")
    async def business_discover(
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            tags = payload.get("tags")
            return nova.business_opportunities.discover(
                title=str(payload.get("title", "")),
                customer_problem=str(payload.get("customer_problem", "")),
                proposed_solution=str(payload.get("proposed_solution", "")),
                target_audience=str(payload.get("target_audience", "")),
                industry=str(payload.get("industry", "")),
                category=str(payload.get("category", "")),
                description=str(payload.get("description", "")),
                signal_type=str(payload.get("signal_type", "user_supplied")),
                source_title=str(payload.get("source_title", "")),
                source_url=str(payload.get("source_url", "")),
                source_reference=str(payload.get("source_reference", "")),
                source_publisher=str(payload.get("source_publisher", "")),
                source_excerpt=str(payload.get("source_excerpt", "")),
                tags=tuple(str(item) for item in tags) if isinstance(tags, list) else (),
                actor=principal,
            )
        except (BusinessError, ValueError) as exc:
            raise _business_exception(exc) from exc

    @app.get("/business/opportunities/compare")
    async def business_compare(
        ids: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        wanted = tuple(item.strip() for item in ids.split(",") if item.strip())
        try:
            return nova.business_opportunities.compare(wanted)
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.get("/business/opportunities/{opportunity_id}")
    async def business_opportunity(
        opportunity_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_opportunities.detail(opportunity_id)
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/research")
    async def business_research(
        opportunity_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.business_opportunities.research(
                opportunity_id, actor=principal
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/evidence")
    async def business_evidence(
        opportunity_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        raw_value = payload.get("value")
        if raw_value is not None and not isinstance(raw_value, Mapping):
            raise HTTPException(status_code=422, detail="value must be an object.")
        raw_supports = payload.get("supports")
        if raw_supports is not None and not isinstance(raw_supports, list):
            raise HTTPException(status_code=422, detail="supports must be a list.")
        try:
            confidence = float(payload.get("confidence", 0.5))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="confidence must be a number.") from exc
        try:
            return nova.business_opportunities.add_evidence(
                opportunity_id,
                kind=str(payload.get("kind", "other")),
                claim=str(payload.get("claim", "")),
                quality=str(payload.get("quality", "assumption")),
                source_title=str(payload.get("source_title", "")),
                source_url=str(payload.get("source_url", "")),
                source_reference=str(payload.get("source_reference", "")),
                source_type=str(payload.get("source_type", "")),
                source_excerpt=str(payload.get("source_excerpt", "")),
                source_publisher=str(payload.get("source_publisher", "")),
                retrieved_at=str(payload.get("retrieved_at", "")),
                supplied_by=str(payload.get("supplied_by", "")),
                confidence=confidence,
                value=dict(raw_value) if isinstance(raw_value, Mapping) else None,
                supports=tuple(str(item) for item in raw_supports)
                if isinstance(raw_supports, list)
                else (),
                notes=str(payload.get("notes", "")),
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/assess")
    async def business_assess(
        opportunity_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = dict(payload or {})
        financial = _payload_mapping(data, "financial_inputs")
        feasibility = _payload_mapping(data, "feasibility_inputs")
        assessment = _payload_mapping(data, "assessment_inputs")
        try:
            return await nova.business_opportunities.assess(
                opportunity_id,
                financial_inputs=financial,
                feasibility_inputs=feasibility,
                assessment_inputs=assessment,
                actor=principal,
            )
        except (BusinessError, ValueError) as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/experiments/plan")
    async def business_plan_experiments(
        opportunity_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.business_opportunities.plan_experiments(
                opportunity_id, actor=principal
            )
        except (BusinessError, ValueError) as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/evaluate")
    async def business_evaluate(
        opportunity_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.business_opportunities.evaluate(
                opportunity_id, actor=principal
            )
        except (BusinessError, ValueError) as exc:
            raise _business_exception(exc) from exc

    @app.post(
        "/business/opportunities/{opportunity_id}/experiments/{experiment_id}/approval"
    )
    async def business_experiment_approval(
        opportunity_id: str,
        experiment_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        approved = payload.get("approved")
        if not isinstance(approved, bool):
            raise HTTPException(status_code=422, detail="approved must be true or false.")
        try:
            return nova.business_opportunities.approve_experiment(
                opportunity_id,
                experiment_id,
                approved=approved,
                note=str(payload.get("note", "")),
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post(
        "/business/opportunities/{opportunity_id}/experiments/{experiment_id}/outcome"
    )
    async def business_experiment_outcome(
        opportunity_id: str,
        experiment_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        raw_result = payload.get("result")
        if raw_result is not None and not isinstance(raw_result, Mapping):
            raise HTTPException(status_code=422, detail="result must be an object.")
        try:
            return nova.business_opportunities.record_experiment_outcome(
                opportunity_id,
                experiment_id,
                outcome=str(payload.get("outcome", "")),
                result=dict(raw_result) if isinstance(raw_result, Mapping) else None,
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/pause")
    async def business_pause(
        opportunity_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_opportunities.pause(
                opportunity_id, reason=str(payload.get("reason", "")), actor=principal
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/resume")
    async def business_resume(
        opportunity_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_opportunities.resume(
                opportunity_id,
                reason=str((payload or {}).get("reason", "")),
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/reject")
    async def business_reject(
        opportunity_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_opportunities.reject(
                opportunity_id, reason=str(payload.get("reason", "")), actor=principal
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    @app.post("/business/opportunities/{opportunity_id}/archive")
    async def business_archive(
        opportunity_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_opportunities.archive(
                opportunity_id,
                reason=str((payload or {}).get("reason", "")),
                actor=principal,
            )
        except BusinessError as exc:
            raise _business_exception(exc) from exc

    # ── Phase 36: product development and launch pipeline ────────────────
    # The pipeline reads only stored Phase 35 reports. Approvals are explicit
    # authenticated human actions; no route deploys, publishes or commits.

    def _product_exception(exc: Exception) -> HTTPException:
        if isinstance(exc, ProductNotFound):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, ApprovalRequired):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, BudgetExceeded):
            return HTTPException(status_code=429, detail=str(exc))
        if isinstance(exc, QualityGateError):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, OpportunityNotEligible):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, WorkspaceError):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, ProductConflict):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, (ProductValidationError, ProductError)):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, PermissionError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, (TypeError, ValueError)):
            return HTTPException(status_code=422, detail=str(exc))
        return HTTPException(status_code=409, detail=str(exc))

    def _product_bool(payload: Mapping[str, Any], key: str) -> bool:
        raw = payload.get(key)
        if not isinstance(raw, bool):
            raise HTTPException(status_code=422, detail=f"{key} must be true or false.")
        return raw

    def _product_list(payload: Mapping[str, Any], key: str) -> list[str]:
        raw = payload.get(key)
        if raw is None:
            return []
        if isinstance(raw, str):
            return [row.strip() for row in raw.replace("\r", "").split("\n") if row.strip()]
        if isinstance(raw, (list, tuple)):
            return [str(row).strip() for row in raw if str(row).strip()]
        raise HTTPException(status_code=422, detail=f"{key} must be a list of strings.")

    def _product_inputs(payload: Mapping[str, Any]) -> dict[str, Any]:
        raw = payload.get("inputs")
        if raw is not None:
            if not isinstance(raw, Mapping):
                raise HTTPException(status_code=422, detail="inputs must be an object.")
            return dict(raw)
        return dict(payload)

    @app.get("/product/status")
    async def product_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.product_pipeline.status()

    @app.get("/product/projects")
    async def product_projects(
        q: str = "",
        state: str = "",
        limit: int = 50,
        offset: int = 0,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.product_pipeline.list_projects(
            query=q, state=state, limit=limit, offset=offset
        )

    @app.post("/product/projects")
    async def product_create(
        payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        raw_environment = payload.get("environment")
        if raw_environment is not None and not isinstance(raw_environment, Mapping):
            raise HTTPException(status_code=422, detail="environment must be an object.")
        raw_gates = payload.get("quality_gates")
        if raw_gates is not None and not isinstance(raw_gates, (list, tuple, str)):
            raise HTTPException(status_code=422, detail="quality_gates must be a list.")
        approved = payload.get("approved", False)
        if not isinstance(approved, bool):
            raise HTTPException(status_code=422, detail="approved must be true or false.")
        try:
            return await nova.product_pipeline.create_project(
                opportunity_id=str(payload.get("opportunity_id", "")),
                name=str(payload.get("name", "")),
                approved=approved,
                approval_note=str(payload.get("approval_note", "")),
                conditions_acknowledged=tuple(_product_list(payload, "conditions_acknowledged")),
                actor=principal,
                release_target=str(payload.get("release_target", "local")),
                repository=str(payload.get("repository", "")),
                environment=dict(raw_environment) if isinstance(raw_environment, Mapping) else None,
                quality_gates=raw_gates,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.get("/product/projects/{product_id}")
    async def product_detail(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.detail(product_id)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.get("/product/projects/{product_id}/history")
    async def product_history(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.history(product_id)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/prd")
    async def product_prd(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.generate_prd(
                product_id, _product_inputs(payload), actor=principal
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/prd/approval")
    async def product_prd_approval(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        version = payload.get("version")
        if version is not None and (isinstance(version, bool) or not isinstance(version, int)):
            raise HTTPException(status_code=422, detail="version must be an integer.")
        try:
            return nova.product_pipeline.approve_requirements(
                product_id,
                approved=_product_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
                version=version,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/architecture")
    async def product_architecture(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.generate_architecture(
                product_id, _product_inputs(payload), actor=principal
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/architecture/approval")
    async def product_architecture_approval(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.approve_architecture(
                product_id,
                approved=_product_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/plan")
    async def product_plan(
        product_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.create_plan(
                product_id, _product_inputs(payload or {}), actor=principal
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/plan/approval")
    async def product_plan_approval(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.approve_plan_record(
                product_id,
                approved=_product_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/development/start")
    async def product_start_development(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.start_development(product_id, actor=principal)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/run-ready")
    async def product_run_ready(
        product_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = dict(payload or {})
        try:
            limit = int(data.get("limit", 4))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="limit must be an integer.") from exc
        try:
            return await nova.product_pipeline.run_ready_tasks(
                product_id, limit=limit, actor=principal
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/{task_id}/run")
    async def product_run_task(
        product_id: str,
        task_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.product_pipeline.run_task(
                product_id, task_id, actor=principal
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/{task_id}/sensitive-approval")
    async def product_sensitive_task_approval(
        product_id: str,
        task_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.approve_sensitive_task(
                product_id,
                task_id,
                actor=principal,
                expires_at=str(payload.get("expires_at", "")),
                note=str(payload.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/{task_id}/sensitive-approval/revoke")
    async def product_sensitive_task_revocation(
        product_id: str,
        task_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = payload or {}
        try:
            return nova.product_pipeline.revoke_sensitive_task(
                product_id,
                task_id,
                actor=principal,
                approval_id=str(data.get("approval_id", "")),
                note=str(data.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/{task_id}/result")
    async def product_task_result(
        product_id: str,
        task_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        raw_files = payload.get("files")
        if raw_files is not None and not isinstance(raw_files, Mapping):
            raise HTTPException(status_code=422, detail="files must be an object.")
        try:
            return nova.product_pipeline.record_task_result(
                product_id,
                task_id,
                verified=_product_bool(payload, "verified"),
                summary=str(payload.get("summary", "")),
                evidence=tuple(_product_list(payload, "evidence")),
                files={str(key): str(value) for key, value in raw_files.items()}
                if isinstance(raw_files, Mapping)
                else None,
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tasks/{task_id}/retry")
    async def product_task_retry(
        product_id: str,
        task_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.retry_task(product_id, task_id, actor=principal)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/environment/validate")
    async def product_validate_environment(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return await nova.product_pipeline.validate_environment(
                product_id, actor=principal
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/workspace/files")
    async def product_write_file(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            overwrite = payload.get("overwrite", False)
            if not isinstance(overwrite, bool):
                raise HTTPException(status_code=422, detail="overwrite must be true or false.")
            return nova.product_pipeline.write_generated_file(
                product_id,
                path=_required_field(payload, "path"),
                content=str(payload.get("content", "")),
                expected_sha256=str(payload.get("expected_sha256", "")),
                overwrite=overwrite,
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/workspace/cleanup")
    async def product_cleanup_workspace(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.cleanup_workspace(
                product_id,
                approved=_product_bool(payload, "approved"),
                actor=principal,
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/build")
    async def product_build(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        raw_exit = payload.get("exit_code")
        if isinstance(raw_exit, bool) or not isinstance(raw_exit, (int, str)):
            raise HTTPException(status_code=422, detail="exit_code must be an integer.")
        try:
            exit_code = int(raw_exit)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="exit_code must be an integer.") from exc
        try:
            return nova.product_pipeline.record_build(
                product_id,
                command=_required_field(payload, "command"),
                exit_code=exit_code,
                output=str(payload.get("output", "")),
                validated=_product_bool(payload, "validated"),
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/tests")
    async def product_record_test(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.record_test(product_id, payload, actor=principal)
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/quality/run")
    async def product_run_quality(
        product_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = dict(payload or {})
        try:
            timeout = float(data.get("timeout_seconds", 180))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="timeout_seconds must be a number.") from exc
        try:
            return await nova.product_pipeline.run_quality_checks(
                product_id,
                gates=tuple(_product_list(data, "gates")),
                actor=principal,
                timeout_seconds=timeout,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/defects")
    async def product_open_defect(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.open_defect(product_id, payload, actor=principal)
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/defects/{defect_id}/resolve")
    async def product_resolve_defect(
        product_id: str,
        defect_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            verified = payload.get("verified", False)
            if not isinstance(verified, bool):
                raise HTTPException(status_code=422, detail="verified must be true or false.")
            return nova.product_pipeline.resolve_defect(
                product_id,
                defect_id,
                resolution=_required_field(payload, "resolution"),
                fix_task_id=str(payload.get("fix_task_id", "")),
                test_result_ids=tuple(_product_list(payload, "test_result_ids")),
                verified=verified,
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/defects/{defect_id}/reopen")
    async def product_reopen_defect(
        product_id: str,
        defect_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.reopen_defect(
                product_id,
                defect_id,
                reason=_required_field(payload, "reason"),
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/requirements/{requirement_id}/verify")
    async def product_verify_requirement(
        product_id: str,
        requirement_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.mark_requirement(
                product_id,
                requirement_id,
                passed=_product_bool(payload, "passed"),
                evidence=tuple(_product_list(payload, "evidence")),
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/corrective-tasks")
    async def product_corrective_tasks(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.create_corrective_tasks(
                product_id, actor=principal
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/release")
    async def product_release(
        product_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = _product_inputs(payload or {})
        operational = data.get("operational")
        if operational is not None and not isinstance(operational, Mapping):
            raise HTTPException(status_code=422, detail="operational must be an object.")
        if isinstance(operational, Mapping):
            data["operational"] = dict(operational)
        try:
            return nova.product_pipeline.prepare_release(
                product_id, data, actor=principal
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/release/approval")
    async def product_release_approval(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.approve_release(
                product_id,
                release_id=_required_field(payload, "release_id"),
                approved=_product_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/launch-readiness")
    async def product_launch_readiness(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.evaluate_launch(product_id, actor=principal)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/launch/approval")
    async def product_launch_approval(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.approve_launch(
                product_id,
                approved=_product_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/conditions/resolve")
    async def product_resolve_condition(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.resolve_condition(
                product_id,
                condition=_required_field(payload, "condition"),
                evidence=tuple(_product_list(payload, "evidence")),
                actor=principal,
            )
        except (ProductError, ValueError, TypeError) as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/cancel")
    async def product_cancel(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.cancel(
                product_id, reason=str(payload.get("reason", "")), actor=principal
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/resume")
    async def product_resume(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.resume(product_id, actor=principal)
        except ProductError as exc:
            raise _product_exception(exc) from exc

    @app.post("/product/projects/{product_id}/archive")
    async def product_archive(
        product_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.product_pipeline.archive(
                product_id,
                reason=str((payload or {}).get("reason", "")),
                actor=principal,
            )
        except ProductError as exc:
            raise _product_exception(exc) from exc

    # ── Phase 37: customer acquisition, sales and support ─────────────────
    # Every workspace belongs to one launch-authorized Phase 36 product. The
    # default communication sender is absent, so a send records not_configured
    # rather than claiming delivery.

    def _customer_exception(exc: Exception) -> HTTPException:
        if isinstance(exc, (CustomerNotFound, CustomerRecordNotFound)):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, ProductNotLaunched):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, CustomerBudgetExceeded):
            return HTTPException(status_code=429, detail=str(exc))
        if isinstance(exc, CommunicationNotConfigured):
            return HTTPException(status_code=503, detail=str(exc))
        if isinstance(exc, ConsentRequired):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, CustomerConflict):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, (CustomerValidationError, ValueError, TypeError)):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, CustomerError):
            return HTTPException(status_code=409, detail=str(exc))
        return HTTPException(status_code=500, detail=str(exc))

    def _customer_inputs(payload: Mapping[str, Any]) -> dict[str, Any]:
        raw = payload.get("inputs")
        if raw is not None:
            if not isinstance(raw, Mapping):
                raise HTTPException(status_code=422, detail="inputs must be an object.")
            return dict(raw)
        return dict(payload)

    def _customer_bool(payload: Mapping[str, Any], key: str) -> bool:
        raw = payload.get(key)
        if not isinstance(raw, bool):
            raise HTTPException(status_code=422, detail=f"{key} must be true or false.")
        return raw

    @app.get("/customer/status")
    async def customer_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.customer_growth.status()

    @app.get("/customer/workspaces")
    async def customer_workspaces(
        limit: int = 50,
        offset: int = 0,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.customer_growth.list_workspaces(limit=limit, offset=offset)

    @app.post("/customer/workspaces")
    async def customer_workspace_create(
        payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return await nova.customer_growth.create_workspace(
                str(payload.get("product_id", "")), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}")
    async def customer_workspace(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.detail(product_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/history")
    async def customer_workspace_history(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.history(product_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/refresh")
    async def customer_workspace_refresh(
        product_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return await nova.customer_growth.refresh_product(product_id, actor=principal)
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/analytics")
    async def customer_analytics(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.analytics(product_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/segments")
    async def customer_segment(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_segment(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/icps")
    async def customer_icp(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_icp(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/research")
    async def customer_research(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_research(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/customers")
    async def customer_customers(
        product_id: str, _principal: str = Depends(require_auth)
    ) -> list[dict[str, Any]]:
        try:
            return nova.customer_growth.list_customers(product_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/customers")
    async def customer_customer_create(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_customer(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/customers/{customer_id}")
    async def customer_customer_detail(
        product_id: str,
        customer_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.customer_detail(product_id, customer_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/customers/{customer_id}/consent")
    async def customer_customer_consent(
        product_id: str,
        customer_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.update_consent(
                product_id, "customer", customer_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/customers/{customer_id}/success")
    async def customer_customer_success(
        product_id: str,
        customer_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.refresh_success(
                product_id, customer_id, actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/customers/{customer_id}/churn")
    async def customer_customer_churn(
        product_id: str,
        customer_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.mark_customer_churned(
                product_id,
                customer_id,
                reason=str(payload.get("reason", "")),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/customers/{customer_id}/erasure")
    async def customer_customer_erasure(
        product_id: str,
        customer_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.erase_customer(
                product_id,
                customer_id,
                approved=_customer_bool(payload, "approved"),
                reason=str(payload.get("reason", "")),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/leads")
    async def customer_leads(
        product_id: str,
        status: str = "",
        _principal: str = Depends(require_auth),
    ) -> list[dict[str, Any]]:
        try:
            return nova.customer_growth.list_leads(product_id, status=status)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/leads")
    async def customer_lead_create(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_lead(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/leads/{lead_id}/consent")
    async def customer_lead_consent(
        product_id: str,
        lead_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.update_consent(
                product_id, "lead", lead_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/leads/{lead_id}/qualify")
    async def customer_lead_qualify(
        product_id: str,
        lead_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = dict(payload or {})
        raw = data.get("inputs", data)
        if not isinstance(raw, Mapping):
            raise HTTPException(status_code=422, detail="qualification inputs must be an object.")
        try:
            return nova.customer_growth.qualify(
                product_id, lead_id, inputs=dict(raw), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/leads/{lead_id}/status")
    async def customer_lead_status(
        product_id: str,
        lead_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.set_lead_status(
                product_id,
                lead_id,
                str(payload.get("status", "")),
                lost_reason=str(payload.get("lost_reason", "")),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/leads/{lead_id}/convert")
    async def customer_lead_convert(
        product_id: str,
        lead_id: str,
        payload: dict[str, Any] | None = None,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        data = dict(payload or {})
        raw = data.get("customer_inputs", data)
        if not isinstance(raw, Mapping):
            raise HTTPException(status_code=422, detail="customer_inputs must be an object.")
        try:
            return nova.customer_growth.convert_lead(
                product_id, lead_id, customer_inputs=dict(raw), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/sales/assist")
    async def customer_sales_assist(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.assist_sales(
                product_id,
                lead_id=str(payload.get("lead_id", "")),
                deal_id=str(payload.get("deal_id", "")),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/interactions")
    async def customer_interaction(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_interaction(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/deals")
    async def customer_deal_create(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.create_deal(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/deals/{deal_id}/stage")
    async def customer_deal_stage(
        product_id: str,
        deal_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.move_deal(
                product_id,
                deal_id,
                str(payload.get("stage", "")),
                lost_reason=str(payload.get("lost_reason", "")),
                realized_amount=payload.get("realized_amount"),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/deals/{deal_id}/proposals")
    async def customer_deal_proposal(
        product_id: str,
        deal_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_proposal(
                product_id, deal_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/deals/{deal_id}/decisions")
    async def customer_deal_decision(
        product_id: str,
        deal_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.record_decision(
                product_id, deal_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/policy")
    async def customer_policy(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.set_automation_policy(
                product_id,
                _customer_inputs(payload),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/communications")
    async def customer_communication_draft(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.draft_communication(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/communications/{communication_id}/approval")
    async def customer_communication_approval(
        product_id: str,
        communication_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.approve_communication(
                product_id,
                communication_id,
                approved=_customer_bool(payload, "approved"),
                actor=principal,
                note=str(payload.get("note", "")),
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/communications/{communication_id}/send")
    async def customer_communication_send(
        product_id: str,
        communication_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.send_communication(
                product_id, communication_id, actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/knowledge")
    async def customer_knowledge(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_knowledge(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/tickets")
    async def customer_tickets(
        product_id: str,
        status: str = "",
        _principal: str = Depends(require_auth),
    ) -> list[dict[str, Any]]:
        try:
            return nova.customer_growth.list_tickets(product_id, status=status)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/tickets")
    async def customer_ticket_create(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.create_ticket(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.get("/customer/workspaces/{product_id}/tickets/{ticket_id}")
    async def customer_ticket_detail(
        product_id: str,
        ticket_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.ticket_detail(product_id, ticket_id)
        except CustomerError as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/tickets/{ticket_id}/triage")
    async def customer_ticket_triage(
        product_id: str,
        ticket_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.triage_ticket(
                product_id, ticket_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/tickets/{ticket_id}/messages")
    async def customer_ticket_message(
        product_id: str,
        ticket_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_ticket_message(
                product_id, ticket_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/tickets/{ticket_id}/status")
    async def customer_ticket_status(
        product_id: str,
        ticket_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.transition_ticket(
                product_id,
                ticket_id,
                str(payload.get("status", "")),
                reason=str(payload.get("reason", "")),
                resolution=str(payload.get("resolution", "")),
                actor=principal,
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/tickets/{ticket_id}/assist")
    async def customer_ticket_assist(
        product_id: str,
        ticket_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.assist_ticket(
                product_id, ticket_id, actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/feedback")
    async def customer_feedback(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_feedback(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/onboarding")
    async def customer_onboarding_start(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.start_onboarding(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/onboarding/{onboarding_id}")
    async def customer_onboarding_update(
        product_id: str,
        onboarding_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.update_onboarding(
                product_id, onboarding_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    @app.post("/customer/workspaces/{product_id}/costs")
    async def customer_cost(
        product_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.customer_growth.add_acquisition_cost(
                product_id, _customer_inputs(payload), actor=principal
            )
        except (CustomerError, ValueError, TypeError) as exc:
            raise _customer_exception(exc) from exc

    # ── Phase 38: business operations and financial intelligence ───────────
    # Venture isolation, append-only double-entry journals, actual/estimated/
    # forecast separation and human approvals. No route moves money, purchases
    # anything, changes banking details or rewrites a finalized entry.

    def _finance_exception(exc: Exception) -> HTTPException:
        if isinstance(exc, (VentureNotFound, FinOpsRecordNotFound)):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, FinOpsAuthorizationError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(exc, FinOpsBudgetExceeded):
            return HTTPException(status_code=429, detail=str(exc))
        if isinstance(exc, (PeriodClosed, FinOpsConflict)):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, (FinOpsValidationError, ValueError, TypeError)):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, FinOpsError):
            return HTTPException(status_code=409, detail=str(exc))
        return HTTPException(status_code=500, detail=str(exc))

    def _finance_inputs(payload: Mapping[str, Any]) -> dict[str, Any]:
        raw = payload.get("inputs")
        if raw is not None:
            if not isinstance(raw, Mapping):
                raise HTTPException(status_code=422, detail="inputs must be an object.")
            return dict(raw)
        return dict(payload)

    def _finance_date(value: str, label: str) -> date:
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"{label} must be an ISO date.") from exc

    @app.get("/finance/status")
    async def finance_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.business_finance.status()

    @app.get("/finance/ventures")
    async def finance_ventures(
        limit: int = 50, offset: int = 0, status: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return nova.business_finance.list_ventures(limit=limit, offset=offset, status=status)

    @app.post("/finance/ventures")
    async def finance_venture_create(
        payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.create_venture(_finance_inputs(payload), actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}")
    async def finance_venture(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.detail(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/dashboard")
    async def finance_dashboard(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.dashboard(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/status")
    async def finance_venture_status(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.set_operating_status(
                venture_id, str(payload.get("status", "")), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/members")
    async def finance_member(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_member(venture_id, _finance_inputs(payload), actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/operations")
    async def finance_operations(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.operations(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/objectives")
    async def finance_objective(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_operational_objective(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/tasks")
    async def finance_task(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_operational_task(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/tasks/{task_id}")
    async def finance_task_update(
        venture_id: str,
        task_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.update_operational_task(
                venture_id, task_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/milestones")
    async def finance_milestone(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_milestone(venture_id, _finance_inputs(payload), actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/workflows")
    async def finance_workflow(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_workflow(venture_id, _finance_inputs(payload), actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/risks")
    async def finance_risk(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_operational_risk(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/revenue")
    async def finance_revenue_list(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"revenue": nova.business_finance.list_revenue(venture_id, actor=principal)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/revenue/summary")
    async def finance_revenue_summary(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.revenue_summary(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/revenue")
    async def finance_revenue_create(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_revenue(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/revenue/{revenue_id}/advance")
    async def finance_revenue_advance(
        venture_id: str,
        revenue_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.advance_revenue(
                venture_id, revenue_id, str(payload.get("stage", "")), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/revenue/{revenue_id}/refund")
    async def finance_revenue_refund(
        venture_id: str,
        revenue_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.refund_revenue(
                venture_id, revenue_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/expenses")
    async def finance_expenses(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"expenses": nova.business_finance.list_expenses(venture_id, actor=principal)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/expenses")
    async def finance_expense_create(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.add_expense(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/expenses/{expense_id}/approval")
    async def finance_expense_approval(
        venture_id: str,
        expense_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.approve_expense(
                venture_id, expense_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/expenses/{expense_id}/payment")
    async def finance_expense_payment(
        venture_id: str,
        expense_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.pay_expense(
                venture_id, expense_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/journal")
    async def finance_journal(
        venture_id: str, limit: int = 200, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.journal(venture_id, actor=principal, limit=limit)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/journal")
    async def finance_journal_post(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.post_journal(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/journal/{journal_id}/reverse")
    async def finance_journal_reverse(
        venture_id: str,
        journal_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.reverse_journal(
                venture_id, journal_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/reconciliations")
    async def finance_reconcile(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.reconcile(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/periods/close")
    async def finance_close_period(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.close_period(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/trial-balance")
    async def finance_trial_balance(
        venture_id: str, as_of: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.trial_balance(
                venture_id, actor=principal, as_of=_finance_date(as_of, "as_of") if as_of else None
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/statements/income")
    async def finance_income(
        venture_id: str, start: str = "", end: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.income_statement(
                venture_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/statements/balance-sheet")
    async def finance_balance_sheet(
        venture_id: str, as_of: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.balance_sheet(
                venture_id, actor=principal, as_of=_finance_date(as_of, "as_of") if as_of else None
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/statements/cash-flow")
    async def finance_cash_flow_statement(
        venture_id: str, start: str = "", end: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.cash_flow(
                venture_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/statements/comparison")
    async def finance_comparison(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.period_comparison(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/cash-flow")
    async def finance_cash_flow(
        venture_id: str, start: str = "", end: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return await finance_cash_flow_statement(venture_id, start, end, principal)

    @app.get("/finance/ventures/{venture_id}/working-capital")
    async def finance_working_capital(
        venture_id: str, as_of: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.working_capital(
                venture_id, actor=principal, as_of=_finance_date(as_of, "as_of") if as_of else None
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/profitability")
    async def finance_profitability(
        venture_id: str, start: str = "", end: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.profitability(
                venture_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/budgets")
    async def finance_budgets(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"budgets": nova.business_finance.list_budgets(venture_id, actor=principal)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/budgets")
    async def finance_budget_create(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.create_budget(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/budgets/{budget_id}/approval")
    async def finance_budget_approval(
        venture_id: str,
        budget_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.approve_budget(
                venture_id, budget_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/budgets/{budget_id}/revisions")
    async def finance_budget_revise(
        venture_id: str,
        budget_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.revise_budget(
                venture_id, budget_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/budgets/{budget_id}/report")
    async def finance_budget_report(
        venture_id: str, budget_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.budget_report(venture_id, budget_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/forecasts")
    async def finance_forecasts(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"forecasts": nova.business_finance.list_forecasts(venture_id, actor=principal)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/forecasts")
    async def finance_forecast_create(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.create_forecast(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/scenarios")
    async def finance_scenarios(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.scenario_analysis(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/alerts")
    async def finance_alerts(
        venture_id: str, status: str = "", principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"alerts": nova.business_finance.list_alerts(venture_id, actor=principal, status=status)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/health/refresh")
    async def finance_health_refresh(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.refresh_health(venture_id, actor=principal)
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/alerts/{alert_id}/resolve")
    async def finance_alert_resolve(
        venture_id: str,
        alert_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.resolve_alert(
                venture_id, alert_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.get("/finance/ventures/{venture_id}/reports")
    async def finance_reports(
        venture_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {"reports": nova.business_finance.list_reports(venture_id, actor=principal)}
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    @app.post("/finance/ventures/{venture_id}/reports")
    async def finance_report_create(
        venture_id: str, payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.business_finance.generate_management_report(
                venture_id, _finance_inputs(payload), actor=principal
            )
        except (FinOpsError, ValueError, TypeError) as exc:
            raise _finance_exception(exc) from exc

    # ── Phase 39: portfolio manager for multiple AI-run ventures ───────────
    # Portfolios reference Phase 38 ventures and read Phase 35–37 through their
    # own services. No route transfers funds, changes a budget, archives a
    # venture, publishes anything or applies an AI recommendation.

    def _portfolio_exception(exc: Exception) -> HTTPException:
        if isinstance(
            exc,
            (PortfolioNotFound, PortfolioVentureNotFound, PortfolioRecordNotFound),
        ):
            return HTTPException(status_code=404, detail=str(exc))
        if isinstance(exc, PortfolioAuthorizationError):
            return HTTPException(status_code=403, detail=str(exc))
        if isinstance(
            exc,
            (PortfolioApprovalRequired, LifecycleGateError, PortfolioConflict),
        ):
            return HTTPException(status_code=409, detail=str(exc))
        if isinstance(exc, (PortfolioValidationError, ValueError, TypeError)):
            return HTTPException(status_code=422, detail=str(exc))
        if isinstance(exc, PortfolioError):
            return HTTPException(status_code=409, detail=str(exc))
        return HTTPException(status_code=500, detail=str(exc))

    def _portfolio_inputs(payload: Mapping[str, Any]) -> dict[str, Any]:
        raw = payload.get("inputs")
        if raw is not None:
            if not isinstance(raw, Mapping):
                raise HTTPException(status_code=422, detail="inputs must be an object.")
            return dict(raw)
        return dict(payload)

    @app.get("/portfolio/status")
    async def portfolio_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.portfolio_manager.status()

    @app.get("/portfolios")
    async def portfolios(
        limit: int = 50, offset: int = 0, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return nova.portfolio_manager.list_portfolios(
            actor=principal, limit=limit, offset=offset
        )

    @app.post("/portfolios")
    async def portfolio_create(
        payload: dict[str, Any], principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.create_portfolio(
                _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}")
    async def portfolio_detail(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.detail(portfolio_id, actor=principal)
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.patch("/portfolios/{portfolio_id}")
    async def portfolio_update(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.update_portfolio(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/status")
    async def portfolio_status_change(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.set_status(
                portfolio_id,
                str(_portfolio_inputs(payload).get("status") or ""),
                approved=bool(payload.get("approved", False)),
                actor=principal,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/members")
    async def portfolio_member(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_member(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/fx-rates")
    async def portfolio_fx_rate(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_fx_rate(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/monitoring")
    async def portfolio_monitoring(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.set_monitoring(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/ventures")
    async def portfolio_ventures(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return {
                "portfolio_id": portfolio_id,
                "ventures": nova.portfolio_manager.list_ventures(
                    portfolio_id, actor=principal
                ),
            }
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/ventures")
    async def portfolio_venture_add(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_venture(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/ventures/{venture_id}")
    async def portfolio_venture_detail(
        portfolio_id: str,
        venture_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.venture_detail(
                portfolio_id,
                venture_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/ventures/{venture_id}/lifecycle/evidence")
    async def portfolio_lifecycle_evidence(
        portfolio_id: str,
        venture_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.lifecycle_evidence(
                portfolio_id, venture_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/ventures/{venture_id}/lifecycle")
    async def portfolio_lifecycle_transition(
        portfolio_id: str,
        venture_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            data = _portfolio_inputs(payload)
            return nova.portfolio_manager.transition_lifecycle(
                portfolio_id,
                venture_id,
                str(data.get("target") or data.get("lifecycle_status") or ""),
                reason=str(data.get("reason") or ""),
                approved=bool(data.get("approved", False)),
                actor=principal,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/analytics")
    async def portfolio_analytics(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.portfolio_analytics(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/comparison")
    async def portfolio_comparison(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.venture_comparison(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/evaluation-policies")
    async def portfolio_evaluation_policy(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.define_evaluation_policy(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/evaluations")
    async def portfolio_evaluate(
        portfolio_id: str,
        payload: dict[str, Any],
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.evaluate(
                portfolio_id,
                _portfolio_inputs(payload),
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/ranking")
    async def portfolio_ranking(
        portfolio_id: str,
        policy: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.ranking(
                portfolio_id, policy=policy, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/risks")
    async def portfolio_risks(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_risks(portfolio_id, actor=principal)
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/risks")
    async def portfolio_risk_record(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.record_risk(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/risks/assess")
    async def portfolio_risk_assess(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.assess_risks(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/risks/{risk_id}/resolve")
    async def portfolio_risk_resolve(
        portfolio_id: str,
        risk_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.resolve_risk(
                portfolio_id, risk_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/allocations")
    async def portfolio_allocations(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_allocations(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/allocations")
    async def portfolio_allocation_propose(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.propose_allocations(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/allocations/{batch_id}/decision")
    async def portfolio_allocation_decision(
        portfolio_id: str,
        batch_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.decide_allocation(
                portfolio_id, batch_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/resources")
    async def portfolio_resources(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            payload = nova.portfolio_manager.list_allocations(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc
        # Narrow the payload instead of returning it blindly: an unexpected shape
        # is an EMPTY answer here, never a stream of arbitrary values.
        resources = payload.get("resources") if isinstance(payload, dict) else None
        return resources if isinstance(resources, dict) else {}

    @app.post("/portfolios/{portfolio_id}/resources")
    async def portfolio_resource_add(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_resource(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/resources/{resource_id}/allocations")
    async def portfolio_resource_allocate(
        portfolio_id: str,
        resource_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.allocate_resource(
                portfolio_id, resource_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/scenarios")
    async def portfolio_scenarios(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_scenarios(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/scenarios")
    async def portfolio_scenario_simulate(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.simulate_scenario(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/recommendations")
    async def portfolio_recommendations(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_recommendations(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/recommendations")
    async def portfolio_recommendations_generate(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.generate_recommendations(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/decisions")
    async def portfolio_decisions(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_decisions(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/decisions")
    async def portfolio_decision_propose(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.propose_decision(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/decisions/{decision_id}/approval")
    async def portfolio_decision_approve(
        portfolio_id: str,
        decision_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.decide(
                portfolio_id, decision_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/coordination")
    async def portfolio_coordination(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.coordination(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/coordination/dependencies")
    async def portfolio_dependency_add(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_dependency(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/knowledge")
    async def portfolio_knowledge(
        portfolio_id: str,
        venture_id: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_knowledge(
                portfolio_id, actor=principal, venture_id=venture_id
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/knowledge")
    async def portfolio_knowledge_add(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.add_knowledge(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/knowledge/{knowledge_id}/promote")
    async def portfolio_knowledge_promote(
        portfolio_id: str,
        knowledge_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.promote_knowledge(
                portfolio_id, knowledge_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/alerts")
    async def portfolio_alerts(
        portfolio_id: str,
        status: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_alerts(
                portfolio_id, status=status, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/alerts/refresh")
    async def portfolio_alerts_refresh(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.refresh_alerts(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/alerts/{alert_id}/resolve")
    async def portfolio_alert_resolve(
        portfolio_id: str,
        alert_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.resolve_alert(
                portfolio_id, alert_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/reports")
    async def portfolio_reports(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.list_reports(
                portfolio_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.post("/portfolios/{portfolio_id}/reports")
    async def portfolio_report_create(
        portfolio_id: str,
        payload: dict[str, Any],
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.generate_report(
                portfolio_id, _portfolio_inputs(payload), actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/reports/{report_id}")
    async def portfolio_report(
        portfolio_id: str,
        report_id: str,
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.get_report(
                portfolio_id, report_id, actor=principal
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/dashboard")
    async def portfolio_dashboard(
        portfolio_id: str,
        start: str = "",
        end: str = "",
        principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.dashboard(
                portfolio_id,
                actor=principal,
                start=_finance_date(start, "start") if start else None,
                end=_finance_date(end, "end") if end else None,
            )
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/portfolios/{portfolio_id}/history")
    async def portfolio_history(
        portfolio_id: str, principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.portfolio_manager.history(portfolio_id, actor=principal)
        except (PortfolioError, ValueError, TypeError) as exc:
            raise _portfolio_exception(exc) from exc

    @app.get("/system/harden")
    async def system_harden() -> dict[str, Any]:
        return ReleaseHardeningChecker(Path.cwd()).run().to_dict()

    @app.get("/system/package")
    async def system_package() -> dict[str, Any]:
        return RuntimePackageBuilder(Path.cwd()).build().to_dict()

    @app.get("/settings")
    async def get_settings(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.settings.to_dict()

    @app.post("/settings")
    async def update_settings(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            retention_days = int(payload["audit_retention_days"]) if "audit_retention_days" in payload else None
            max_records = int(payload["audit_max_records"]) if "audit_max_records" in payload else None
            evaluation_retention_days = (
                int(payload["evaluation_retention_days"])
                if "evaluation_retention_days" in payload
                else None
            )
            evaluation_max_records = (
                int(payload["evaluation_max_records"])
                if "evaluation_max_records" in payload
                else None
            )
            training_max_checkpoints = (
                int(payload["training_max_checkpoints"])
                if "training_max_checkpoints" in payload
                else None
            )
            training_retention_days = (
                int(payload["training_retention_days"])
                if "training_retention_days" in payload
                else None
            )
            training_max_records = (
                int(payload["training_max_records"])
                if "training_max_records" in payload
                else None
            )
            preference_max_checkpoints = (
                int(payload["preference_max_checkpoints"])
                if "preference_max_checkpoints" in payload
                else None
            )
            preference_retention_days = (
                int(payload["preference_retention_days"])
                if "preference_retention_days" in payload
                else None
            )
            preference_max_records = (
                int(payload["preference_max_records"])
                if "preference_max_records" in payload
                else None
            )
            rlhf_max_checkpoints = (
                int(payload["rlhf_max_checkpoints"])
                if "rlhf_max_checkpoints" in payload
                else None
            )
            rlhf_retention_days = (
                int(payload["rlhf_retention_days"])
                if "rlhf_retention_days" in payload
                else None
            )
            rlhf_max_records = (
                int(payload["rlhf_max_records"])
                if "rlhf_max_records" in payload
                else None
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=422, detail="Retention must be a whole number."
            ) from exc
        settings = nova.settings.update(
            approval_mode=ApprovalMode(str(payload["approval_mode"])) if "approval_mode" in payload else None,
            detailed_explanations=bool(payload["detailed_explanations"])
            if "detailed_explanations" in payload
            else None,
            include_videos_in_explore=bool(payload["include_videos_in_explore"])
            if "include_videos_in_explore" in payload
            else None,
            auto_approve_run=bool(payload["auto_approve_run"])
            if "auto_approve_run" in payload
            else None,
            automation_enabled=bool(payload["automation_enabled"])
            if "automation_enabled" in payload
            else None,
            audit_retention_days=retention_days,
            audit_max_records=max_records,
            audit_redact_sensitive=bool(payload["audit_redact_sensitive"])
            if "audit_redact_sensitive" in payload
            else None,
            execution_mode=str(payload["execution_mode"]) if "execution_mode" in payload else None,
            privacy_allow_cloud=bool(payload["privacy_allow_cloud"])
            if "privacy_allow_cloud" in payload
            else None,
            privacy_allow_external_search=bool(payload["privacy_allow_external_search"])
            if "privacy_allow_external_search" in payload
            else None,
            privacy_allow_external_tools=bool(payload["privacy_allow_external_tools"])
            if "privacy_allow_external_tools" in payload
            else None,
            privacy_allow_telemetry=bool(payload["privacy_allow_telemetry"])
            if "privacy_allow_telemetry" in payload
            else None,
            privacy_allow_remote_model=bool(payload["privacy_allow_remote_model"])
            if "privacy_allow_remote_model" in payload
            else None,
            evaluation_enabled=bool(payload["evaluation_enabled"])
            if "evaluation_enabled" in payload
            else None,
            evaluation_retention_days=evaluation_retention_days,
            evaluation_max_records=evaluation_max_records,
            training_enabled=bool(payload["training_enabled"])
            if "training_enabled" in payload
            else None,
            training_dry_run=bool(payload["training_dry_run"])
            if "training_dry_run" in payload
            else None,
            training_max_checkpoints=training_max_checkpoints,
            training_retention_days=training_retention_days,
            training_max_records=training_max_records,
            preference_enabled=bool(payload["preference_enabled"])
            if "preference_enabled" in payload
            else None,
            preference_dry_run=bool(payload["preference_dry_run"])
            if "preference_dry_run" in payload
            else None,
            preference_max_checkpoints=preference_max_checkpoints,
            preference_retention_days=preference_retention_days,
            preference_max_records=preference_max_records,
            rlhf_enabled=bool(payload["rlhf_enabled"])
            if "rlhf_enabled" in payload
            else None,
            rlhf_dry_run=bool(payload["rlhf_dry_run"])
            if "rlhf_dry_run" in payload
            else None,
            rlhf_max_checkpoints=rlhf_max_checkpoints,
            rlhf_retention_days=rlhf_retention_days,
            rlhf_max_records=rlhf_max_records,
        )
        # The audit logger holds its own copy of the retention policy, so a changed
        # setting is re-applied here rather than waiting for the next restart.
        nova.apply_audit_settings()
        # Phase 14: the same round-trip re-derives the privacy policy from the
        # settings and re-points the ONE cloud switch, so a mode change is live.
        await nova.apply_privacy_settings()
        # Phase 15: and re-points the trajectory recorder at the operator's
        # switch, so "stop recording" takes effect on this request rather than
        # on the next restart.
        nova.apply_evaluation_settings()
        # Phase 16: and the training defaults (the dry-run switch, the
        # checkpoint cap), so "do not train on this machine" is live too.
        nova.apply_training_settings()
        # Phase 17: and the preference defaults — the same two switches, for the
        # DPO/ORPO subsystem, applied without waiting for a restart.
        nova.apply_preference_settings()
        # Phase 18: and the RLHF/RLAIF defaults — the same two switches, for the
        # feedback-as-reward subsystem, applied without waiting for a restart.
        nova.apply_rlhf_settings()
        nova.persist()
        return settings.to_dict()

    @app.post("/ask")
    async def ask(payload: AskRequest, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        response = await nova.handle_request(payload.request, image=payload.image)
        return response.to_dict()

    @app.post("/brain/mode")
    async def brain_mode(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Switch the chat brain: auto | llm | scratch (hot-swap, no restart).

        The setting persists server-side, so the choice survives reloads and
        restarts; the returned status is what the Chat panel's switch renders.
        """
        try:
            return nova.set_brain_mode(str(payload.get("mode", "")))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/brain/mode")
    async def brain_mode_get(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.brain_status()

    @app.get("/brain/cloud/presets")
    async def brain_cloud_presets(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Cloud LLM provider picker metadata (no secrets)."""
        return {"presets": nova.cloud_llm_presets()}

    @app.post("/brain/cloud")
    async def brain_cloud_set(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Install a cloud LLM (ChatGPT/Gemini/Groq/…) as the active brain.

        The API key is stored only on this machine (data/cloud_llm.json,
        gitignored) and is never returned by any endpoint — responses carry a
        redacted tail hint only.
        """
        try:
            return nova.set_cloud_llm(
                str(payload.get("provider", "")),
                str(payload.get("api_key", "")),
                model=str(payload.get("model", "")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/brain/cloud/clear")
    async def brain_cloud_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Remove the stored cloud LLM config and its API key."""
        return nova.clear_cloud_llm()

    @app.post("/brain/cloud/test")
    async def brain_cloud_test(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Ping a cloud provider with the pasted key BEFORE saving anything.

        One tiny completion through the exact provider construction the real
        connect would use. Nothing is persisted; the key is validated (or its
        rejection explained) and discarded.
        """
        try:
            return await nova.test_cloud_llm(
                str(payload.get("provider", "")),
                str(payload.get("api_key", "")),
                model=str(payload.get("model", "")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/brain/ollama/models")
    async def brain_ollama_models(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Models available on the local Ollama for the brain model picker.

        Always a fresh probe (models pulled after boot appear), never the
        boot-time snapshot. Awaited (not inline): the Ollama probe blocks a
        worker thread briefly; the event loop never stalls.
        """
        return await nova.local_models()

    @app.post("/brain/local/model")
    async def brain_local_model(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Pin the LOCAL brain to a specific Ollama model (hot swap, no restart).

        Empty model clears the pick (auto-pick returns). The choice persists
        locally and re-arms at boot; only the local provider is touched — a
        configured cloud LLM stays exactly where it is.
        """
        try:
            return nova.set_local_model(str(payload.get("model", "")))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/models/status")
    async def models_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What the model runtime holds right now, and the memory policy.

        The chat model and the vision model both compete for the same RAM on
        this machine, so the manager is exclusive by default: the panel asks
        here rather than each surface probing the runtime itself.
        """
        return await nova.model_status()

    @app.post("/models/load")
    async def models_load(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Load a model, unloading whatever must go first to make room."""
        try:
            return await nova.load_model(str(payload.get("model", "")))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/models/unload")
    async def models_unload(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Release one model, or every resident model when none is named."""
        return await nova.unload_model(str(payload.get("model", "")))

    # ── Phase 33: adaptive model and compute routing ─────────────────────
    # These are the management doors over the SAME model manager and running
    # providers. Selection is pure local reasoning; completion calls an already
    # configured provider and can therefore spend its quota, so both are
    # authenticated like every other model operation.
    @app.get("/models/routing")
    async def models_routing(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Providers, endpoints, health, preferences, policy and last route."""
        return nova.adaptive_model_status()

    @app.post("/models/routing/route")
    async def models_routing_route(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Select a model for one task and show the eligible/rejected reasons."""
        text = str(payload.get("text") or payload.get("request") or "").strip()
        if not text:
            raise HTTPException(status_code=422, detail="A 'text' or 'request' is required.")
        try:
            return nova.route_model(
                text,
                has_image=bool(payload.get("image") or payload.get("has_image")),
                local_only=bool(payload.get("local_only", False)),
                requires_tools=bool(payload.get("requires_tools", False)),
                requires_structured_output=bool(
                    payload.get("requires_structured_output", False)
                ),
                latency_sensitivity=str(payload.get("latency_sensitivity") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/models/routing/complete")
    async def models_routing_complete(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Execute one routed completion, recording attempts and fallbacks.

        This can call a paid provider the user has ALREADY configured. It never
        installs a provider, reads a key from the request or activates a service.
        """
        text = str(payload.get("text") or payload.get("request") or "").strip()
        if not text:
            raise HTTPException(status_code=422, detail="A 'text' or 'request' is required.")
        raw_timeout = payload.get("timeout_seconds")
        timeout: float | None = None
        if raw_timeout is not None:
            try:
                timeout = float(raw_timeout)
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=422, detail="timeout_seconds must be a number.") from exc
            if timeout <= 0 or timeout > 600:
                raise HTTPException(
                    status_code=422, detail="timeout_seconds must be between 0 and 600."
                )
        messages = payload.get("messages")
        return await nova.route_model_complete(
            text,
            messages=messages if isinstance(messages, list) else None,
            timeout_seconds=timeout,
            local_only=bool(payload.get("local_only", False)),
        )

    @app.post("/models/routing/config")
    async def models_routing_config(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Change real routing limits and preferences."""
        try:
            return nova.configure_model_routing(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/models/routing/providers")
    async def models_routing_provider(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Enable or disable one provider for automatic selection."""
        provider_id = str(payload.get("provider_id") or "").strip()
        if not provider_id:
            raise HTTPException(status_code=422, detail="provider_id is required.")
        if not isinstance(payload.get("enabled"), bool):
            raise HTTPException(status_code=422, detail="enabled must be true or false.")
        try:
            return nova.set_model_provider_enabled(provider_id, bool(payload["enabled"]))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/models/routing/history")
    async def models_routing_history(
        limit: int = 20, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Recent routing decisions and measured observations."""
        return {
            **nova.model_routing_history(limit),
            "observations": nova.model_router.observations(limit=limit),
        }

    @app.get("/models/routing/policy")
    async def models_routing_policy(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The learned-policy proposal and the evidence it would rest on."""
        return nova.model_routing_policy()

    @app.post("/models/routing/policy/activate")
    async def models_routing_policy_activate(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Activate a validated policy; the previous one is kept for rollback."""
        try:
            return nova.activate_model_routing_policy()
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/models/routing/policy/rollback")
    async def models_routing_policy_rollback(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Restore the policy that was active before the last activation."""
        try:
            return nova.rollback_model_routing_policy()
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/chat/clear")
    async def chat_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Wipe the conversation: server memory AND the shared transcript."""
        nova.brain.conversation.clear()
        transcript_dropped = nova.chat_transcript.clear()
        nova.persist()
        return {"status": "cleared", "conversation_turns": 0, "transcript_dropped": transcript_dropped}

    @app.get("/chat/history")
    async def chat_history_get(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The shared chat thread (server-persisted, same for every browser)."""
        return nova.chat_history()

    @app.post("/chat/history")
    async def chat_history_post(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Append one client turn to the shared thread, or (action=migrate)
        one-time import a browser's old localStorage thread. The import is
        idempotent per (role, text, at) so re-running it never duplicates."""
        if str(payload.get("action", "")) == "migrate":
            raw_turns = payload.get("turns")
            turns = [t for t in raw_turns if isinstance(t, dict)] if isinstance(raw_turns, list) else []
            return nova.import_chat_history(turns)
        return nova.record_chat_turn(
            str(payload.get("role", "")),
            str(payload.get("text", "")),
            route=str(payload.get("route", "")),
        )

    @app.get("/tasks")
    async def tasks_list(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Trimmed task views for the System panel's delete buttons.

        TaskRecord.to_dict() embeds the full `result` blob (a completed /ask
        stores a whole response in it), so the listing keeps only the fields the
        rows render — never the payload.
        """
        return {
            "tasks": [
                {
                    "id": task.id,
                    "title": task.title,
                    "kind": task.kind,
                    "status": task.status.value,
                    "created_at": task.created_at.isoformat(),
                }
                for task in nova.tasks.list()
            ]
        }

    @app.post("/tasks/delete")
    async def tasks_delete(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Delete one tracked task by id (404 when the id is unknown)."""
        task_id = str(payload.get("id", ""))
        try:
            deleted = nova.tasks.delete(task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown task id: {task_id}") from exc
        nova.persist()
        return {"status": "deleted", "id": deleted.id}

    @app.post("/tasks/clear")
    async def tasks_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Delete every tracked task record — undoable for a short window.

        The wiped records are held (in memory only) behind a one-shot undo
        token so a misclicked "Delete All" can be taken back. The snapshot
        dies with the token: after the window (or process exit) the wipe is
        permanent, exactly like before.
        """
        records = nova.tasks.clear_snapshot()
        nova.persist()
        if not records:
            return {"status": "cleared", "deleted": 0}
        token = uuid4().hex
        _task_clear_snapshots[token] = {
            "records": records,
            "expires": time.time() + _TASK_UNDO_WINDOW_SECONDS,
        }
        return {
            "status": "cleared",
            "deleted": len(records),
            "undo": {"token": token, "window_seconds": _TASK_UNDO_WINDOW_SECONDS},
        }

    @app.post("/tasks/clear/undo")
    async def tasks_clear_undo(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Undo a recent /tasks/clear by token (one-shot; unknown/expired → 409)."""
        token = str(payload.get("token", ""))
        snapshot = _task_clear_snapshots.pop(token, None)
        if snapshot is None or time.time() > float(snapshot["expires"]):
            _task_clear_snapshots.pop(token, None)  # expired leftover: sweep it
            raise HTTPException(status_code=409, detail="Undo window has closed.")
        restored = nova.tasks.restore(snapshot["records"])
        nova.persist()
        return {"status": "restored", "restored": restored}

    @app.post("/improve")
    async def improve(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.self_improvement.plan(_required_field(payload, "goal")).to_dict()

    @app.post("/improve/workflow")
    async def improve_workflow(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.improvement_workflow(_required_field(payload, "goal"))

    @app.post("/improve/preview")
    async def improve_preview(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.preview_improvement_workflow(_required_field(payload, "goal"))

    @app.post("/improve/approve")
    async def improve_approve(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.approve_improvement_workflow(
            _required_field(payload, "goal"),
            preview_id=str(payload.get("preview_id") or "") or None,
        )

    @app.post("/learn")
    async def learn(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.learning_cycle(
            _required_field(payload, "goal"),
            feedback=str(payload.get("feedback", "")),
        )

    @app.post("/knowledge/teach")
    async def knowledge_teach(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Teach: persist a typed fact as durable, recallable knowledge."""
        try:
            return await nova.teach_knowledge(_required_field(payload, "fact"))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/knowledge")
    async def knowledge_list(query: str = "", _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.list_knowledge(query)

    @app.post("/knowledge/recall")
    async def knowledge_recall(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.list_knowledge(str(payload.get("query", "")), limit=int(payload.get("limit", 20)))

    # ── Phase 32: personal knowledge ─────────────────────────────────
    # These routes are the user-control surface for the structured model. The
    # service already owns provenance, validity, privacy and history; these
    # handlers only translate HTTP input and refuse malformed requests.

    @app.get("/memory/personal/status")
    async def personal_knowledge_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.personal_status()

    @app.get("/memory/personal")
    async def personal_knowledge_search(
        query: str = "",
        project: str = "",
        entity: str = "",
        category: str = "",
        kind: str = "",
        limit: int = 10,
        include_unverified: bool = False,
        include_historical: bool = False,
        include_contradicted: bool = False,
        include_expired: bool = False,
        include_sensitive: bool = False,
        expand_relations: bool = True,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return await nova.personal_search(
            query,
            project=project,
            entity=entity,
            category=category,
            kind=kind,
            limit=max(1, min(int(limit), 100)),
            include_unverified=include_unverified,
            include_historical=include_historical,
            include_contradicted=include_contradicted,
            include_expired=include_expired,
            include_sensitive=include_sensitive,
            expand_relations=expand_relations,
        )

    @app.post("/memory/personal")
    async def personal_knowledge_remember(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        fields: dict[str, Any] = {}
        for key in (
            "subject",
            "predicate",
            "category",
            "kind",
            "source_type",
            "source",
            "project",
            "confidence",
            "privacy",
            "retention",
            "ttl_seconds",
            "metadata",
        ):
            if key in payload and payload[key] not in (None, ""):
                fields[key] = payload[key]
        for key in ("verified", "correction"):
            if key in payload:
                fields[key] = bool(payload[key])
        if isinstance(payload.get("entities"), list):
            fields["entities"] = [str(item) for item in payload["entities"]]
        if isinstance(payload.get("supersedes"), list):
            fields["supersedes"] = [str(item) for item in payload["supersedes"]]
        for key in ("valid_from", "valid_until"):
            raw = str(payload.get(key, "") or "").strip()
            if raw:
                try:
                    fields[key] = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail=f"{key} must be an ISO timestamp") from exc
        if isinstance(fields.get("metadata"), str):
            try:
                fields["metadata"] = json.loads(fields["metadata"])
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=422, detail="metadata must be a JSON object") from exc
        try:
            result = await nova.personal_remember(
                _required_field(payload, "content"), **fields
            )
            if result.get("action") == "conflict":
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": "a contradiction was detected; resolve it explicitly",
                        "result": result,
                    },
                )
            return result
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/memory/personal/export")
    async def personal_knowledge_export(
        include_sensitive: bool = False,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return await nova.personal_export(include_sensitive=include_sensitive)

    @app.post("/memory/personal/consolidate")
    async def personal_knowledge_consolidate(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return await nova.personal_consolidate()

    @app.post("/memory/personal/cleanup")
    async def personal_knowledge_cleanup(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return await nova.personal_cleanup()

    @app.post("/memory/personal/relations")
    async def personal_knowledge_relate(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return await nova.personal_relate(
                _required_field(payload, "source_id"),
                _required_field(payload, "predicate"),
                target_id=str(payload.get("target_id", "") or ""),
                target_label=str(payload.get("target_label", "") or ""),
                target_type=str(payload.get("target_type", "entity") or "entity"),
                confidence=float(payload.get("confidence", 0.6) or 0.6),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/memory/personal/{record_id}")
    async def personal_knowledge_inspect(
        record_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        result = await nova.personal_inspect(record_id)
        if not result.get("found"):
            raise HTTPException(status_code=404, detail="knowledge record not found")
        return result

    @app.post("/memory/personal/{record_id}/correct")
    async def personal_knowledge_correct(
        record_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.personal_correct(
                record_id,
                _required_field(payload, "content"),
                reason=str(payload.get("reason", "") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/memory/personal/{record_id}/delete")
    async def personal_knowledge_delete(
        record_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        result = await nova.personal_delete(
            record_id, reason=str((payload or {}).get("reason", "") or "")
        )
        if not result.get("deleted"):
            raise HTTPException(status_code=404, detail="knowledge record not found")
        return result

    @app.post("/memory/personal/{record_id}/resolve")
    async def personal_knowledge_resolve(
        record_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.personal_resolve(
                record_id,
                keep=_boolean_field(payload, "keep", default=True),
                reason=str(payload.get("reason", "") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/train")
    async def train(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.autonomous_learning_loop(
            _required_field(payload, "goal"),
            iterations=int(payload.get("iterations", 3)),
            feedback=str(payload.get("feedback", "")),
        )

    @app.post("/plan")
    async def plan(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Plan a goal: steps, tools, effects, dependencies and how each is checked.

        The planner is the application's own compiler (Phase 4), so a plan here
        and a plan the agent loop follows are the same plan. ``execute`` walks
        it; steps that change something still need confirmation, and this
        endpoint cannot grant it — use ``/plan/run`` to approve steps explicitly.
        """
        workflow_plan = nova.plan_for(_required_field(payload, "goal"))
        response: dict[str, Any] = {"plan": workflow_plan.to_dict()}
        if payload.get("execute"):
            workflow = await nova.workflow_executor.execute(workflow_plan)
            response["workflow"] = workflow.to_dict()
            response["state"] = workflow.state()
        return response

    @app.post("/plan/run")
    async def plan_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run a goal end to end through the agent loop, and say what was proven.

        ``approved`` names the steps this caller authorizes; nothing else may
        run a step that needs confirmation. The response carries the phase
        trace, the plan, the workflow and — deliberately — the steps that could
        NOT be verified.
        """
        goal = str(payload.get("goal", "")).strip()
        if not goal:
            raise HTTPException(status_code=422, detail="A goal is required.")
        approved = payload.get("approved") or ()
        if not isinstance(approved, list | tuple):
            raise HTTPException(status_code=422, detail="approved must be a list of step ids.")
        return await nova.run_plan(goal, approved=[str(step_id) for step_id in approved])

    @app.post("/plan/code")
    async def plan_code(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Code-aware planning: language-aware steps + a drafted code artifact.

        Uses the configured LLM when one is wired; otherwise returns the
        deterministic language-aware plan so the Build tab always plans real
        coding work.
        """
        try:
            return await nova.build_code_plan(
                _required_field(payload, "goal"), language=str(payload.get("language", "python"))
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/build/project")
    async def build_project(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Draft a small multi-file project with the coding agent.

        Uses the configured model when available; without one it falls back
        to a deterministic, sandbox-verified scaffold (mode still
        `code_project`, `generated_by` = "scaffold"). Returns the whole
        file map + agent trace.
        """
        try:
            return await nova.build_code_project(
                _required_field(payload, "goal"), language=str(payload.get("language", "python"))
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/build/artifacts")
    async def build_artifacts(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Saved workspace artifacts (newest first) for the Run list."""
        return nova.list_workspace_artifacts()

    @app.post("/build/run")
    async def build_run(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Re-execute a saved workspace artifact in the sandbox."""
        try:
            return await nova.run_saved_artifact(str(payload.get("filename", "")))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/build/save")
    async def build_save(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Save a drafted Build artifact to the workspace on disk.

        Closes the Build loop: draft (LLM or plan) → edit in the panel → save
        to build_workspace/<name> (gitignored). Returns the absolute path.
        """
        try:
            return nova.save_build_artifact(
                filename=str(payload.get("filename", "")),
                content=str(payload.get("content", "")),
                language=str(payload.get("language", "python")),
                goal=str(payload.get("goal", "")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/command/plan")
    async def command_plan(payload: CommandPlanRequest, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Plan a device command — or a catalog game launch, which is verified.

        A game phrase returns the library's plan (resolution, resource gate,
        approval token) instead of a desktop chain, because the library is the
        only path that verifies the process and window that actually appeared.
        """
        return await nova.plan_command_or_game(payload.command)

    @app.post("/command/execute")
    async def command_execute(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        token = str(payload.get("approval_token", "") or "") or None
        try:
            return await nova.execute_command(
                _required_field(payload, "command"), approval_token=token, correlation_id=str(payload.get("correlation_id", "") or "")
            )
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/desktop/plan")
    async def desktop_plan(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.plan_desktop_command(_required_field(payload, "command"))

    @app.post("/desktop/execute")
    async def desktop_execute(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        token = str(payload.get("approval_token", "") or "") or None
        try:
            return await nova.execute_desktop_command(
                _required_field(payload, "command"), approval_token=token, correlation_id=str(payload.get("correlation_id", "") or "")
            )
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/browser/plan")
    async def browser_plan(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Plan an approval-gated browser action (navigate / search + extract).

        Dedicated device endpoint — same contract as /desktop/plan: a plan with
        an approval token, so a browser phrase can never land on the desktop
        controller (and vice versa) regardless of intent classification.
        """
        return nova.plan_browser_command(_required_field(payload, "command"))

    @app.post("/browser/execute")
    async def browser_execute(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        token = str(payload.get("approval_token", "") or "") or None
        try:
            return await nova.execute_browser_command(
                _required_field(payload, "command"), approval_token=token, correlation_id=str(payload.get("correlation_id", "") or "")
            )
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.get("/phone/status")
    async def phone_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.phone.status().to_dict()

    # ── Vision tab + bug log ─────────────────────────────────────────
    @app.get("/vision/status")
    async def vision_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Vision capability report: model availability + open bug count."""
        return {
            "vision_model": nova.vision.has_vision_model,
            "vision_llm": nova.vision_llm_status(),
            "open_bugs": nova.bug_log.open_count(),
            "bugs_path": str(nova.bug_log.path),
        }

    @app.post("/vision/model")
    async def vision_model_set(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Install a multimodal vision model (hot swap, no restart).

        provider=ollama probes the local Ollama for a vision model (llava,
        llama3.2-vision, …); provider=openai|gemini|openrouter uses the same
        API-key shape as the chat cloud LLM. The key is stored only on this
        machine (data/novacontrol-state.json vision_llm namespace, gitignored)
        and never returned by any endpoint.
        """
        try:
            return nova.set_vision_llm(
                str(payload.get("provider", "")),
                str(payload.get("api_key", "")),
                model=str(payload.get("model", "")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/vision/model/clear")
    async def vision_model_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Remove the configured vision model; element location returns to OCR-only."""
        return nova.clear_vision_llm()

    @app.post("/vision/describe")
    async def vision_describe(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Capture the screen and describe it (vision model or window probe)."""
        return await nova.vision.describe_screen()

    @app.post("/vision/click")
    async def vision_click(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Vision-locate a labeled element on screen, click it, verify."""
        label = str(payload.get("label", "")).strip()
        if not label:
            raise HTTPException(status_code=422, detail="A 'label' is required.")
        try:
            return await nova.vision.guided_click(label)
        except ValueError as exc:
            # Command-shaped labels and empty plans are user-fixable errors.
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ── NovaForge: gaming workspace, session foundation, telemetry, Guardian ──
    # Every route here reads or drives the SESSION MANAGER, which is the only
    # source of session state. Nothing in this block decides anything about a
    # game: NF-02 observes one validated window and measures the run, and the
    # routes say that plainly rather than dressing an observation up as gameplay.
    @app.get("/novaforge/status")
    async def novaforge_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Readiness, the saved mission draft, and the active session if any."""
        manager = nova.novaforge
        active = manager.active()
        return {
            "status": manager.status().to_dict(),
            "mission": manager.saved_mission(),
            "active": manager.describe(active) if active is not None else None,
        }

    # ── NF-12: the game library (discovery + verified launch) ────────────
    # These are the user-facing doors to the NF-11 catalog and lifecycle
    # service. Discovery, resolution, the resource gate and the process/window
    # identity check all stay in that service; these handlers only shape the
    # request and map a refusal to its HTTP status.
    @app.get("/novaforge/library")
    async def novaforge_library(
        q: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Discovered games, launchability evidence and this process's own claim."""
        return await nova.game_library(q)

    @app.get("/novaforge/library/resolve")
    async def novaforge_library_resolve(
        name: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One name's catalog status, without preparing or launching anything."""
        return await nova.game_library_resolve(name)

    @app.post("/novaforge/library/launch")
    async def novaforge_library_launch(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Preview a launch, or execute the exact plan its token approved.

        Without a token this is READ-ONLY: it resolves the name, measures the
        resource gate and returns a plan. With the token that plan minted it
        starts the game and verifies the process and window.
        """
        command = str(payload.get("command") or payload.get("name") or "").strip()
        if not command:
            raise HTTPException(status_code=422, detail="A 'name' or 'command' is required.")
        token = str(payload.get("approval_token") or "").strip() or None
        try:
            if token:
                return await nova.execute_game_launch(command, approval_token=token)
            return await nova.plan_game_launch(command)
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/novaforge/library/close")
    async def novaforge_library_close(
        payload: dict[str, Any] | None = None, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Close the instance this process started, confirming that it exited."""
        try:
            return await nova.close_game_launch(
                launch_id=str((payload or {}).get("launch_id") or "")
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/library/attach")
    async def novaforge_library_attach(
        payload: dict[str, Any] | None = None, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Report a game that was already running; it is never closed here."""
        try:
            return await nova.attach_game(str((payload or {}).get("name") or ""))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/windows")
    async def novaforge_windows(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Open windows for the target picker.

        ``available=False`` is a real answer here: it means the OS probe could
        not read windows (or capture is unsupported), which is a different fact
        from "no windows are open".
        """
        return await nova.novaforge.windows()

    @app.get("/novaforge/mission")
    async def novaforge_mission(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.novaforge.saved_mission()

    @app.post("/novaforge/mission")
    async def novaforge_save_mission(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Persist the mission draft and report its field-level validation.

        A draft may be incomplete: saving one does not require it to be
        runnable, because losing what a person typed is worse than storing a
        blank objective. Starting a session is where validation is enforced.
        """
        return nova.novaforge.save_mission(payload)

    @app.post("/novaforge/validate")
    async def novaforge_validate(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate fields AND the live target window, starting nothing."""
        return await nova.novaforge.validate(payload)

    @app.get("/novaforge/sessions")
    async def novaforge_sessions(
        limit: int = 20, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Stored session history, newest first (bounded by ``limit``)."""
        sessions = nova.novaforge.history(limit=max(1, min(limit, 100)))
        return {"sessions": sessions, "count": len(sessions)}

    @app.post("/novaforge/sessions")
    async def novaforge_start(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate the mission and start its real observation session."""
        try:
            return await nova.novaforge.start(payload)
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SessionConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except SessionTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/novaforge/sessions/{session_id}")
    async def novaforge_session(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        record = nova.novaforge.get(session_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}")
        return nova.novaforge.describe(record)

    async def _novaforge_control(session_id: str, action: str) -> dict[str, Any]:
        """Drive one lifecycle move; a refused move is a 409, a missing id 404."""
        if action in {"pause", "stop", "cancel", "emergency-stop"}:
            # A running closed loop must not keep proposing actions against a
            # session that is being paused or closed underneath it.
            nova.cancel_novaforge_loop(session_id)
        try:
            if action == "pause":
                return await nova.novaforge.pause(session_id)
            if action == "resume":
                return await nova.novaforge.resume(session_id)
            if action == "cancel":
                return await nova.novaforge.cancel(session_id)
            if action == "emergency-stop":
                return await nova.novaforge.emergency_stop(session_id)
            return await nova.novaforge.stop(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SessionTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/pause")
    async def novaforge_pause(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return await _novaforge_control(session_id, "pause")

    @app.post("/novaforge/sessions/{session_id}/resume")
    async def novaforge_resume(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return await _novaforge_control(session_id, "resume")

    @app.post("/novaforge/sessions/{session_id}/stop")
    async def novaforge_stop(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        return await _novaforge_control(session_id, "stop")

    @app.post("/novaforge/sessions/{session_id}/cancel")
    async def novaforge_cancel(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Abort the loop now and release input; idempotent once terminal."""
        return await _novaforge_control(session_id, "cancel")

    @app.post("/novaforge/sessions/{session_id}/emergency-stop")
    async def novaforge_emergency_stop(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Guardian emergency stop: bounded abort, cleanup, confirmed outcome."""
        return await _novaforge_control(session_id, "emergency-stop")

    @app.get("/novaforge/capabilities")
    async def novaforge_capabilities(
        title: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """What this build can actually do, per capability, with the blocker named.

        Availability is a property of the machine and the wiring, not a request:
        a host without a capture worker reports no capture, and a build without
        an injector reports no action path, rather than claiming either because
        the class exists.

        ``observation_ladder`` reports the ten separate capabilities between a
        discovered title and an accepted observation, each decided from its own
        evidence. ``title`` names a catalog title to ask about; without one the
        ladder reports the observation actually bound to a target.
        """
        capabilities = nova.novaforge.capabilities()
        # The closed loop is composed by the APPLICATION around the manager, so
        # its capability is read from the application: a manager swapped at
        # runtime (a test seam, a rebuild) must not be able to hide a loop that
        # exists, or advertise one that does not.
        capabilities["decision_pipeline"] = nova._novaforge_loop_capability()
        # NF-09: visual interpretation has its own row, so a caller does not have
        # to dig into the loop's observation block to learn whether a model can
        # see, which one, and why not.
        capabilities["vision_interpretation"] = nova._novaforge_vision_capability()
        # NF-23: the observation ladder, so a caller never has to infer "a window
        # exists" from "a frame was written" (or either from a discovered title).
        capabilities["observation_ladder"] = await nova.novaforge.observation_ladder(title)
        return {"capabilities": capabilities, "policy": capabilities["action_policy"]}

    @app.get("/novaforge/trials")
    async def novaforge_trials(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Policy trial rows and aggregates recorded by this process (read-only).

        Every row is read from a finished loop's own result, and the aggregates
        come from the same evaluation module the acceptance script uses. A
        refused, failed or inconclusive run is kept: a history that only shows
        successes cannot be used to judge a policy.
        """
        return nova.novaforge_trial_history()

    # ── NovaForge NF-15: unified game observation ─────────────────────────
    # An observation is NOT a session: it binds one window, captures it on a
    # bounded schedule and publishes validated frames. It sends no input and
    # cannot plan, approve or execute anything. A target that is minimized,
    # hidden, gone or replaced pauses it — the routes below never resume by
    # themselves.

    @app.get("/novaforge/observation")
    async def novaforge_observation(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The observation pipeline's state, measurements and last records."""
        return nova.novaforge.observation_status()

    @app.post("/novaforge/observation/start")
    async def novaforge_observation_start(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Bind a target and start observing; a refusal names the reason.

        Body: ``title`` (or ``target_title``), optional ``game``, ``pid``,
        ``start_time``, ``process`` and ``interval`` (seconds; clamped to the
        observer's bounds). A pinned identity is verified before binding.
        """
        return await nova.novaforge.start_observation(payload)

    @app.post("/novaforge/observation/pause")
    async def novaforge_observation_pause(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Pause a user-requested observation; this pause is never auto-cleared."""
        return await nova.novaforge.pause_observation()

    @app.post("/novaforge/observation/resume")
    async def novaforge_observation_resume(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Resume a user pause after re-reading the pinned target."""
        return await nova.novaforge.resume_observation()

    @app.post("/novaforge/observation/stop")
    async def novaforge_observation_stop(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stop the observation schedule and clean up (idempotent)."""
        return await nova.novaforge.stop_observation()

    @app.post("/novaforge/observation/observe")
    async def novaforge_observation_observe(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Capture and validate one frame now; a concurrent read is ``busy``."""
        return await nova.novaforge.observe_frame_once()

    @app.get("/novaforge/observation/frame")
    async def novaforge_observation_frame(
        _principal: str = Depends(require_auth),
    ) -> Any:
        """Serve the newest VALIDATED observation frame (PNG).

        A rejected frame is deleted, so this can only answer with pixels that
        passed validation. No frame yet is a 404 — an empty image would look
        like a rendering bug instead of "nothing was observed".
        """
        path = nova.novaforge.observation_frame_path()
        if path is None or not path.is_file():
            raise HTTPException(
                status_code=404, detail="No validated observation frame is available."
            )
        return FileResponse(
            path,
            media_type="image/png",
            headers={
                **_never_cache_headers(),
                "Content-Disposition": "inline",
            },
        )

    # ── NovaForge NF-16: game state understanding ──────────────────────────
    # A state is a READING of one validated observation, not an understanding of
    # the game and not a plan. It never captures, clicks or acts: the frame it
    # reads comes from NF-15's observer, and every refusal names its reason.

    @app.get("/novaforge/state")
    async def novaforge_state(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The state reader's last reading, bounded history and measurements."""
        return nova.novaforge.state.status()

    @app.post("/novaforge/state/analyze")
    async def novaforge_state_analyze(
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Read one state from the newest validated observation.

        Body (optional): ``profile_id`` pins a perception profile by id; an
        omitted key leaves the automatic title match in charge. A stale frame,
        a missing frame, a superseded observation or a second concurrent reading
        is a refusal carrying ``reason_code`` — never a fabricated state.
        """
        body = payload or {}
        pinned = str(body.get("profile_id") or "").strip()
        outcome = await nova.novaforge.state.analyze(
            profile_id=(pinned if "profile_id" in body else None)
        )
        return outcome.to_dict()

    @app.post("/novaforge/state/reset")
    async def novaforge_state_reset(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Forget the comparison baseline; the bounded history is kept."""
        return nova.novaforge.state.reset()

    @app.get("/novaforge/state/profiles")
    async def novaforge_state_profiles(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The perception profiles this build ships, rejected ones included."""
        return nova.novaforge.state.profiles()

    # ── NovaForge NF-17: objective and progress understanding ──────────────
    # Objectives are derived from the states NF-16 produces; there is no separate
    # capture here and nothing is executed. Completion is only ever reported with
    # the evidence that established it, and a vanished objective stays unverified.

    @app.get("/novaforge/objectives")
    async def novaforge_objectives(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The current objective picture, bounded history and diagnostics."""
        return nova.novaforge.objective_state.status()

    @app.post("/novaforge/objectives/reset")
    async def novaforge_objectives_reset(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Forget the current objectives and ordering baseline; history is kept."""
        return nova.novaforge.objective_state.reset()

    @app.get("/novaforge/objectives/profiles")
    async def novaforge_objective_profiles(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The objective rules this build ships, rejected profiles included."""
        return nova.novaforge.objective_state.profiles()

    # ── NovaForge NF-18: game knowledge and memory ──────────────────────────
    # Knowledge is scoped to ONE game and every record names its evidence. This
    # surface only stores and retrieves beliefs: it plans nothing, sends nothing
    # and never turns a transient observation into a fact.

    @app.get("/novaforge/knowledge")
    async def novaforge_knowledge(
        game: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Knowledge status, per-game counts and the transient session memory."""
        return await nova.novaforge.knowledge_status(game=game.strip())

    @app.get("/novaforge/knowledge/records")
    async def novaforge_knowledge_records(
        game: str = "",
        category: str = "",
        status: str = "",
        q: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Records for one game; filters: `category`, `status`, `q`, `limit`."""
        if not game.strip():
            raise HTTPException(
                status_code=422,
                detail="game is required: knowledge is scoped to one game",
            )
        return await nova.novaforge.knowledge_records(
            game=game.strip(),
            category=category.strip() or None,
            status=status.strip() or None,
            query=q,
            limit=max(1, min(int(limit), 200)),
        )

    @app.post("/novaforge/knowledge")
    async def novaforge_record_knowledge(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Record one explicit, evidence-bearing knowledge candidate.

        A refused candidate is a 422 with the reason: an unparseable evidence
        reference or an unknown category must never be silently dropped, because
        the caller would then believe a claim was stored when it was not.
        """
        try:
            candidate = candidate_from_payload(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return await nova.novaforge.record_knowledge(candidate)

    @app.post("/novaforge/knowledge/{knowledge_id}/revalidate")
    async def novaforge_revalidate_knowledge(
        knowledge_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Re-check one stale/contradicted record with fresh evidence."""
        body = payload or {}
        rows = body.get("evidence") or []
        if not isinstance(rows, list):
            raise HTTPException(status_code=422, detail="evidence must be a list")
        evidence: list[KnowledgeEvidence] = []
        for index, row in enumerate(rows):
            parsed = KnowledgeEvidence.from_dict(row) if isinstance(row, dict) else None
            if parsed is None:
                raise HTTPException(
                    status_code=422,
                    detail=f"evidence[{index}] is invalid: it needs a known source, "
                    + "method and summary",
                )
            evidence.append(parsed)
        if not evidence:
            raise HTTPException(
                status_code=422,
                detail="evidence is required: revalidation needs a fresh observation",
            )
        return await nova.novaforge.revalidate_knowledge(
            knowledge_id, evidence, game=str(body.get("game") or "").strip()
        )

    @app.post("/novaforge/sessions/{session_id}/objective")
    async def novaforge_set_objective(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Attach a checkable objective to a live session (nothing is executed)."""
        try:
            return nova.novaforge.set_objective(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SessionTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/actions/plan")
    async def novaforge_plan_action(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate and digest-bind one gameplay action. Sends NOTHING.

        A denied plan is a 200 with `status: denied` and the Guardian's reason:
        the refusal is the answer the UI has to show, not an error to swallow.
        """
        try:
            return nova.novaforge.plan_action(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SessionTransitionError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/actions/execute")
    async def novaforge_execute_action(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Execute ONE digest-bound proposal, after revalidating target and policy."""
        try:
            return await nova.novaforge.execute_action(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/sessions/{session_id}/control")
    async def novaforge_control_status(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The NF-19 control interface's state, bounds, held inputs and last result."""
        try:
            return nova.novaforge.control_status(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/control")
    async def novaforge_control_execute(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run ONE typed, bounded input action; a refusal is a 200 with its code.

        Body: `kind` (`key_press`/`key_release`/`key_hold`/`mouse_move`/
        `mouse_press`/`mouse_release`/`mouse_hold`/`wait`/`focus`) plus the
        kind's own parameters (`key`, `button`, `x`, `y`, `duration_ms`,
        `deadline_ms`). Completion is the input operation's contract, never a
        verified effect --- except `focus`, whose worker re-reads the foreground
        window and refuses when the target did not arrive in front.
        """
        try:
            return await nova.novaforge.control_execute(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/control/cancel")
    async def novaforge_control_cancel(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask the in-flight control action to stop and release what it holds."""
        try:
            return await nova.novaforge.cancel_control_action(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/control/release")
    async def novaforge_control_release(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Release every input the control interface still holds (idempotent)."""
        try:
            return await nova.novaforge.release_control_inputs(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.get("/novaforge/sessions/{session_id}/plan")
    async def novaforge_plan_status(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The NF-20 planner's state: declared rules, current plan, bounds, gate.

        A plan awaiting approval is served WITH a freshly minted single-use
        approval token, so the review the operator sees and the approval they
        give refer to this plan even after a reload.
        """
        try:
            return nova.forge_plan_receipt(nova.novaforge.planning_status(session_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/plan")
    async def novaforge_plan_build(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build ONE bounded plan from the session's verified evidence; nothing is sent.

        A receipt carries `plan.status`: `awaiting_approval` means approval is
        still required (and the receipt carries the token that approval needs),
        `insufficient_information` / `no_action` mean no step could be justified,
        and every receipt carries `effect_verified: false`.
        """
        try:
            return nova.forge_plan_receipt(await nova.novaforge.plan_actions(session_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/plan/execute")
    async def novaforge_plan_execute(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Execute ONE approved plan, step by step, through the NF-19 control path.

        Body: `plan_id`, `approved: true` AND `approval_token` from the plan
        preview this approval refers to. Without the token nothing runs (403):
        the flag alone is a request, the token is the approval. A plan that needs
        no approval (or one that already ran) is unaffected, and a refusal is a
        result, not a 500.
        """
        try:
            return await nova.execute_forge_plan(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/plan/cancel")
    async def novaforge_plan_cancel(
        session_id: str, payload: dict[str, Any] | None = None, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Cancel the session's pending or running plan (idempotent)."""
        try:
            return await nova.novaforge.cancel_plan(
                session_id, str((payload or {}).get("plan_id") or "")
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/plan/replan")
    async def novaforge_plan_replan(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Regenerate a stopped plan from FRESH evidence, within its replan bound.

        Body: `plan_id`, optional `reason` from the declared trigger set. The
        previous plan is invalidated before the new one exists, so it can never
        be executed afterwards by an id that was still lying around, and the
        fresh plan is served with the approval token it needs.
        """
        try:
            return nova.forge_plan_receipt(
                await nova.novaforge.replan_actions(session_id, payload)
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ── NovaForge NF-21: outcome verification and bounded recovery ──────────
    # A verdict is read from a FRESH observation of the declared observable, never
    # from "the input operation completed". These routes can observe, invalidate a
    # plan, ask for a new plan, pause or stop a session — and they contain no path
    # that sends input, so no recovery here can repeat an action.

    @app.get("/novaforge/sessions/{session_id}/outcomes")
    async def novaforge_outcomes(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """NF-21 state: declared rules, the last verification, outcomes, bounds."""
        try:
            return nova.novaforge.verification_status(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/outcomes/verify")
    async def novaforge_outcomes_verify(
        session_id: str, payload: dict[str, Any] | None = None, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Verify a plan's dispatched steps against fresh readings.

        Body (optional): `plan_id` (the newest plan by default) and `max_steps`.
        Each step gets a contract from a declared rule or from verified knowledge
        that declares its own observable; a step neither covers is reported
        `not_verifiable`. Missing evidence is `outcome_unknown` — never a failure,
        and never a success.
        """
        try:
            return await nova.novaforge.verify_outcomes(session_id, payload or {})
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/outcomes/recover")
    async def novaforge_outcomes_recover(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Carry out ONE outcome's recorded recovery decision, within its bounds.

        Body: `outcome_id`, optionally `approve: true`. A side-effecting response
        (replan, pause, stop) is refused without that approval and names it; a
        fresh-observation response re-reads instead of repeating the action.
        """
        try:
            return await nova.novaforge.recover_outcome(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/outcomes/cancel")
    async def novaforge_outcomes_cancel(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask an in-flight verification to stop at its next checkpoint."""
        try:
            return await nova.novaforge.cancel_verification(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    # ── NovaForge NF-22: the first bounded autonomous gameplay session ─────
    # The supervisor behind these routes owns no window, captures no frame and
    # injects no input: each cycle observes, interprets, reads the objective,
    # plans, is approved, executes through NF-19, is verified by NF-21 and then
    # continues or stops inside its declared budgets. Approval is the OPERATOR's
    # (nothing here supplies one), and a run ends only at a terminal outcome — it
    # is never restarted by a route.

    @app.get("/novaforge/sessions/{session_id}/autonomy")
    async def novaforge_autonomy_status(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The run's phase, objective, plan, budgets, last verdict and bounds."""
        try:
            return nova.novaforge.autonomy_status(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/autonomy/start")
    async def novaforge_autonomy_start(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Begin ONE bounded autonomous run over a live session.

        Body: `approved: true` (the operator's own approval — the run sends input
        to a game), optional `note`, `task` and `limits` (each limit may be
        narrowed, never widened). Without the approval this answers
        `code: approval_required` and starts nothing.
        """
        body = dict(payload or {})
        try:
            return await nova.novaforge.start_autonomy(
                session_id,
                approved=body.get("approved") is True,
                note=str(body.get("note") or ""),
                task=str(body.get("task") or ""),
                limits=body.get("limits") if isinstance(body.get("limits"), dict) else None,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except AutonomyConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/autonomy/pause")
    async def novaforge_autonomy_pause(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Pause the run: the session pauses and the next cycle re-observes."""
        reason = str((payload or {}).get("reason") or "operator") if isinstance(payload, dict) else "operator"
        return await nova.novaforge.pause_autonomy(session_id, reason=reason)

    @app.post("/novaforge/sessions/{session_id}/autonomy/resume")
    async def novaforge_autonomy_resume(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resume a paused run. A run that ended is never restarted."""
        return await nova.novaforge.resume_autonomy(session_id)

    @app.post("/novaforge/sessions/{session_id}/autonomy/cancel")
    async def novaforge_autonomy_cancel(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Cancel the run before its next stage, then let it end cleanly."""
        reason = str((payload or {}).get("reason") or "operator") if isinstance(payload, dict) else "operator"
        return await nova.novaforge.cancel_autonomy(session_id, reason=reason)

    @app.post("/novaforge/sessions/{session_id}/autonomy/approve")
    async def novaforge_autonomy_approve(
        session_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Answer a run parked in WAITING_FOR_APPROVAL (the per-plan policy).

        Body: `approved: true|false`, optional `note`. One answer covers exactly
        one plan; the next plan parks again.
        """
        body = dict(payload or {})
        return await nova.novaforge.approve_autonomy_plan(
            session_id, approved=body.get("approved") is True, note=str(body.get("note") or "")
        )

    @app.get("/novaforge/autonomy/trace")
    async def novaforge_autonomy_trace(
        session_id: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The whole orchestration history: phases, evidence, plans and verdicts."""
        return nova.novaforge.autonomy_trace(session_id)

    @app.post("/novaforge/sessions/{session_id}/verify")
    async def novaforge_verify(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask the independent verifier for the objective's current verdict."""
        try:
            return await nova.novaforge.verify_objective(session_id, reason="api")
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.post("/novaforge/sessions/{session_id}/loop")
    async def novaforge_loop_run(
        session_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run the closed loop once: observe, decide, plan, execute, verify.

        Every action still travels the session's own plan/execute path, so a
        Guardian denial or a stopped session ends the run with that reason
        rather than being retried around.
        """
        try:
            return await nova.run_novaforge_loop(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SessionConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/novaforge/sessions/{session_id}/loop/cancel")
    async def novaforge_loop_cancel(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask a running closed loop to stop before its next action."""
        return nova.cancel_novaforge_loop(session_id)

    @app.post("/novaforge/sessions/{session_id}/vision/interpret")
    async def novaforge_vision_interpret(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Describe the target's current frame with the vision model (read-only).

        Returns the typed interpretation plus the measured evidence refs it sits
        beside. Nothing here can plan, approve or execute an action, and the
        answer never becomes an objective verdict.
        """
        try:
            return await nova.interpret_novaforge_frame(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except MissionValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/sessions/{session_id}/verification")
    async def novaforge_verification(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The verdict, its evidence references and what this session could check."""
        try:
            return nova.novaforge.verification_payload(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    @app.get("/novaforge/sessions/{session_id}/telemetry")
    async def novaforge_telemetry(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Measured telemetry and Guardian status for one session."""
        try:
            return nova.novaforge.telemetry_payload(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc

    def _novaforge_filters(value: str | None) -> list[str] | None:
        """A comma-separated filter parameter, or None when nothing was asked."""
        if not value:
            return None
        items = [item.strip() for item in value.split(",") if item.strip()]
        return items or None

    @app.get("/novaforge/sessions/{session_id}/timeline")
    async def novaforge_timeline(
        session_id: str,
        limit: int = 100,
        after_seq: int = 0,
        types: str | None = None,
        categories: str | None = None,
        sources: str | None = None,
        severities: str | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """One page of a session's evidence timeline. READ-ONLY.

        This route inspects persisted evidence only: it cannot start, resume,
        stop, or drive a session, and NF-03 has no input path. An unknown filter
        value is a 422 naming the allowed values rather than a silently empty
        page that looks like "nothing happened".
        """
        try:
            return nova.novaforge.timeline_payload(
                session_id,
                limit=limit,
                after_seq=after_seq,
                types=_novaforge_filters(types),
                categories=_novaforge_filters(categories),
                sources=_novaforge_filters(sources),
                severities=_novaforge_filters(severities),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"Unknown session: {session_id}") from exc
        except TimelineQueryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/sessions/{session_id}/timeline/{seq}")
    async def novaforge_timeline_event(
        session_id: str, seq: int, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One timeline event with its evidence resolved; read-only."""
        try:
            return nova.novaforge.timeline_event(session_id, seq)
        except KeyError as exc:
            raise HTTPException(
                status_code=404, detail=f"Unknown session or timeline event: {session_id} #{seq}"
            ) from exc

    @app.get("/novaforge/timeline/compare")
    async def novaforge_timeline_compare(
        left: str, right: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare two persisted sessions from their recorded evidence."""
        try:
            return nova.novaforge.compare_sessions(left, right)
        except KeyError as exc:
            missing = left if nova.novaforge.get(left) is None else right
            raise HTTPException(status_code=404, detail=f"Unknown session: {missing}") from exc

    @app.get("/novaforge/frames/{session_id}")
    async def novaforge_frame(
        session_id: str,
        seq: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> Any:
        """Serve one captured frame (PNG), never cached and never guessed.

        ``seq`` selects a recorded frame; without it the newest one is served.
        The path comes from the session record and is confined to the session's
        own frame directory by the manager, so this route cannot be used to read
        an arbitrary file. A missing frame is a 404, not an empty image: a broken
        image looks like a rendering bug, a 404 is the truth.
        """
        path = nova.novaforge.frame_path(session_id, seq=seq)
        if path is None or not path.is_file():
            raise HTTPException(status_code=404, detail="No such frame for this session.")
        return FileResponse(
            path,
            media_type="image/png",
            headers={
                **_never_cache_headers(),
                "Content-Disposition": "inline",
            },
        )

    # ── NovaForge NF-04: Forge Benchmark Lab ──────────────────────────────
    # A benchmark run is ONE real observation session plus a persisted result.
    # These routes never decide a success: the lab reads the session's own
    # telemetry and timeline, and a completed run says "data complete", never
    # "objective achieved".
    @app.get("/novaforge/benchmarks/scenarios")
    async def novaforge_benchmark_scenarios(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The scenario catalog, with supported/unsupported status and metrics."""
        return nova.novaforge_benchmarks.scenarios()

    @app.get("/novaforge/benchmarks/scenarios/{scenario_id}")
    async def novaforge_benchmark_scenario(
        scenario_id: str,
        version: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """One scenario's requirements, verifier availability and metric definitions."""
        try:
            return nova.novaforge_benchmarks.scenario(scenario_id, version)
        except BenchmarkNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/novaforge/benchmarks/preflight")
    async def novaforge_benchmark_preflight(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate a scenario, its budget and the live target window. Starts nothing."""
        return await nova.novaforge_benchmarks.preflight(payload)

    @app.get("/novaforge/benchmarks/runs")
    async def novaforge_benchmark_runs(
        limit: int = 20,
        scenario: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Persisted benchmark runs, newest first (every attempt is listed)."""
        return nova.novaforge_benchmarks.history(limit=limit, scenario_id=scenario)

    @app.post("/novaforge/benchmarks/runs")
    async def novaforge_benchmark_start(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate and start one bounded observation run."""
        try:
            return await nova.novaforge_benchmarks.start(payload)
        except BenchmarkValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except BenchmarkConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/novaforge/benchmarks/runs/{run_id}")
    async def novaforge_benchmark_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One benchmark run: configuration, metrics, evidence and limitations."""
        run = nova.novaforge_benchmarks.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Unknown benchmark run: {run_id}")
        return run

    @app.post("/novaforge/benchmarks/runs/{run_id}/cancel")
    async def novaforge_benchmark_cancel(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Abort the run's session through its stop path; idempotent once terminal."""
        try:
            return await nova.novaforge_benchmarks.cancel(run_id)
        except BenchmarkNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    def _benchmark_ids(value: str) -> list[str]:
        ids = [item.strip() for item in str(value or "").split(",") if item.strip()]
        # Bounded: a comparison is a reading of a few runs, not a bulk export.
        return list(dict.fromkeys(ids))[:10]

    @app.get("/novaforge/benchmarks/compare")
    async def novaforge_benchmark_compare(
        left: str,
        right: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Compare compatible runs; query params accept comma-separated run ids."""
        try:
            return nova.novaforge_benchmarks.compare(
                _benchmark_ids(left), _benchmark_ids(right)
            )
        except BenchmarkValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except BenchmarkNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/novaforge/benchmarks/aggregate")
    async def novaforge_benchmark_aggregate(
        scenario: str,
        version: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Per-scenario aggregates over eligible runs, with every exclusion counted."""
        try:
            return nova.novaforge_benchmarks.aggregate(scenario, version)
        except BenchmarkNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── NF-05: controlled game evaluation ───────────────────────────────
    @app.get("/novaforge/games")
    async def novaforge_games(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The game/environment compatibility registry and its honest counts."""
        return nova.novaforge_evaluations.games()

    @app.get("/novaforge/games/{game_id}")
    async def novaforge_game(
        game_id: str,
        version: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """One environment's compatibility, capabilities, scenarios and limitations."""
        try:
            return nova.novaforge_evaluations.game(game_id, version)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/novaforge/evaluations")
    async def novaforge_evaluations(
        limit: int = 20,
        game: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Every retained evaluation attempt, newest first, with its exclusion reason."""
        return nova.novaforge_evaluations.history(limit=limit, game_id=game)

    @app.get("/novaforge/evaluations/baseline")
    async def novaforge_evaluation_baseline(
        game: str,
        scenario: str = "observation-baseline",
        version: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The current baseline for one environment/scenario/version, or why none exists."""
        try:
            return nova.novaforge_evaluations.baseline(game, scenario, version)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/novaforge/evaluations/preflight")
    async def novaforge_evaluation_preflight(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Judge every readiness check against the live window. Starts nothing."""
        return await nova.novaforge_evaluations.preflight(payload)

    @app.post("/novaforge/evaluations")
    async def novaforge_evaluation_start(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Start one confirmed evaluation: observation-only, or an approved controlled plan."""
        try:
            return await nova.novaforge_evaluations.start(payload)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except EvaluationConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except EvaluationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except BenchmarkConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except BenchmarkValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/evaluations/{evaluation_id}")
    async def novaforge_evaluation(
        evaluation_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One evaluation: its readiness, benchmark run, baseline and current status."""
        record = nova.novaforge_evaluations.get(evaluation_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Unknown evaluation: {evaluation_id}")
        return record

    @app.post("/novaforge/evaluations/{evaluation_id}/cancel")
    async def novaforge_evaluation_cancel(
        evaluation_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Cancel through the benchmark/session stop path; idempotent once terminal."""
        try:
            return await nova.novaforge_evaluations.cancel(evaluation_id)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/novaforge/evaluations/{evaluation_id}/report")
    async def novaforge_evaluation_report(
        evaluation_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The per-game evaluation report, including missing evidence and limitations."""
        try:
            return nova.novaforge_evaluations.report(evaluation_id)
        except GameNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── NF-06: Forge Coach and controlled experiments ───────────────────
    @app.get("/novaforge/coach")
    async def novaforge_coach(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What the Coach can analyse, what it refuses, and how experiments run."""
        return nova.novaforge_coach.status()

    @app.post("/novaforge/coach/analyse")
    async def novaforge_coach_analyse(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Evidence-backed analysis of one recorded session or evaluation.

        READ ONLY: findings are recomputed from the records on every call, no
        record is modified, and a subject with no recorded evidence answers
        ``insufficient_evidence`` instead of a diagnosis.
        """
        try:
            return nova.novaforge_coach.analyse(
                session_id=str(payload.get("session_id") or ""),
                evaluation_id=str(payload.get("evaluation_id") or ""),
                limit=int(payload.get("limit") or 100),
            )
        except CoachNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except CoachError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/coach/recommendations")
    async def novaforge_coach_recommendations(
        limit: int = 50,
        status: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Persisted recommendation statuses (operator decisions), newest first."""
        try:
            return nova.novaforge_coach.recommendations(limit=limit, status=status)
        except CoachError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/coach/recommendations/{recommendation_id}")
    async def novaforge_coach_recommendation_status(
        recommendation_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Record an operator decision about one recommendation (it is not evidence)."""
        try:
            return nova.novaforge_coach.set_recommendation_status(
                recommendation_id,
                str(payload.get("status") or ""),
                note=str(payload.get("note") or ""),
            )
        except CoachNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except CoachError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/experiments")
    async def novaforge_experiments(
        limit: int = 20,
        status: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Retained experiments, newest first, with their proposal/approval state."""
        try:
            return nova.novaforge_experiments.history(limit=limit, status=status)
        except ExperimentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/experiments")
    async def novaforge_experiment_propose(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Propose an experiment from a recommendation, or from an explicit spec.

        Starts nothing. An unsupported spec is retained as ``blocked`` with its
        reasons, which is a decision record rather than an error page.
        """
        try:
            return nova.novaforge_experiments.propose(
                payload, coach=nova.novaforge_coach
            )
        except ExperimentNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ExperimentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except CoachNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except CoachError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/novaforge/experiments/{experiment_id}")
    async def novaforge_experiment(
        experiment_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One experiment: spec, approval, arms, results and history."""
        record = nova.novaforge_experiments.get(experiment_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Unknown experiment: {experiment_id}")
        return record

    @app.post("/novaforge/experiments/{experiment_id}/approve")
    async def novaforge_experiment_approve(
        experiment_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Bind an approval to THIS configuration (its digest is recorded)."""
        try:
            return await nova.novaforge_experiments.approve(
                experiment_id, note=str(payload.get("note") or "")
            )
        except ExperimentNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ExperimentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/experiments/{experiment_id}/reject")
    async def novaforge_experiment_reject(
        experiment_id: str,
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Reject a proposal; the rejection is retained with its note."""
        try:
            return await nova.novaforge_experiments.reject(
                experiment_id, note=str(payload.get("note") or "")
            )
        except ExperimentNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ExperimentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/experiments/{experiment_id}/run")
    async def novaforge_experiment_run(
        experiment_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run both arms through the evaluation lab; the arms run in the background."""
        try:
            return await nova.novaforge_experiments.run(experiment_id)
        except ExperimentNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ExperimentConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ExperimentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/novaforge/experiments/{experiment_id}/cancel")
    async def novaforge_experiment_cancel(
        experiment_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Cancel the experiment (idempotent once terminal)."""
        try:
            return await nova.novaforge_experiments.cancel(
                experiment_id, reason=str((payload or {}).get("reason") or "")
            )
        except ExperimentNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/novaforge/experiments/{experiment_id}/results")
    async def novaforge_experiment_results(
        experiment_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The comparison and verdict, or an explicit \"not available yet\"."""
        record = nova.novaforge_experiments.get(experiment_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"Unknown experiment: {experiment_id}")
        results = record.get("results")
        return {
            "version": record.get("version"),
            "experiment_id": experiment_id,
            "status": record.get("status"),
            "available": results is not None,
            "reason": ""
            if results is not None
            else "The experiment has not finished, so there is no result to compare yet.",
            "results": results,
        }

    # ── Phase 21: real-time perception and abstraction ────────────────
    @app.get("/perception/status")
    async def perception_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What the perception layer is wired to right now — and what it can do.

        Providers and their LIVE availability, the budgets in force, the
        tracker and temporal state, the telemetry counters, and the identity of
        the last scene. Deliberately no frame path, no text and no pixels: this
        is an operator surface, not a window into somebody's screen.
        """
        return nova.perception.status()

    @app.get("/perception/capabilities")
    async def perception_capabilities(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The capability classification, with availability probed live.

        Every row says what it IS (implemented / partially implemented /
        provider-dependent / unavailable / future) and whether it can run on
        THIS machine, so "no vision model is wired" is answered here rather
        than discovered from a request that quietly returned nothing.
        """
        rows = nova.perception.capabilities()
        return {
            "schema_version": PERCEPTION_SCHEMA_VERSION,
            "capabilities": rows,
            "count": len(rows),
            "deferred": list(DEFERRED_PHASES),
        }

    @app.post("/perception")
    async def perception_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Perceive an image, a frame sequence, the screen or a camera.

        READING ONLY: nothing here clicks, types, opens or runs anything — the
        approval gate stands in front of the action, not in front of the
        looking, and this endpoint never crosses it. An unreadable frame is a
        422 naming the problem; a refused deep path is a 200 whose status is
        PARTIAL or UNAVAILABLE and whose reason names the capability that could
        not answer.
        """
        source = str(payload.get("source", "") or "").strip()
        source_kind = str(payload.get("source_kind", "") or "image").strip().lower()
        if not source and source_kind not in {"screen", "camera"}:
            raise HTTPException(
                status_code=422,
                detail=(
                    "A 'source' is required (a path, or a ';'-separated frame list), "
                    "or set source_kind to 'screen' or 'camera'."
                ),
            )
        result = await nova.perception.perceive(payload)
        return result.to_dict()

    # ── Phase 22: world model, memory and state reasoning ────────────────
    @app.get("/world/status")
    async def world_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What the world model holds and can do, and what it refuses to claim.

        Versions, entity and relationship counts, the policies and retention in
        force, the open uncertainty, and the honest prediction posture (which is
        normally "no predictive model is wired"). Deliberately no attribute
        values, no observation bodies and no reasoning: this is an operator
        surface, not a window into what the system has seen.
        """
        return nova.world.status()

    @app.get("/world/state")
    async def world_state(
        entity_id: str = "", limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """A bounded, content-light view of the current state.

        Entity labels, statuses, boxes and confidences; relationships; and the
        open uncertainty. Attribute VALUES are not included — a caller that wants
        a value asks ``/world/query`` for it, which is where confidence, basis and
        evidence travel with it.
        """
        summary = nova.world.state_summary()
        if entity_id:
            summary["entities"] = [
                item for item in summary.get("entities", []) if item.get("entity_id") == entity_id
            ]
        bounded = max(1, min(200, int(limit or 50)))
        summary["entities"] = summary.get("entities", [])[:bounded]
        summary["relationships"] = summary.get("relationships", [])[:bounded]
        summary["requested_entity_id"] = entity_id
        return summary

    @app.post("/world/observe")
    async def world_observe(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ingest one observation and advance the world state (RECORDING only).

        Nothing here executes an action: this endpoint remembers what was
        reported and nothing else. An observation that carries nothing to record
        is a 422 naming the accepted shapes; one that is merely unreadable in part
        is a 200 whose status is ``partial`` and whose reason says what was
        unreadable.
        """
        shapes = {"entities", "facts", "observations", "perception", "scene"}
        if not shapes & set(payload):
            raise HTTPException(
                status_code=422,
                detail=(
                    "An observation needs 'entities' (a list of thing/id/label/bbox "
                    "records), 'facts', a Phase 21 'perception' result or a 'scene'. "
                    "Set 'complete' to true when the source covered the whole scope, "
                    "so absence can mean something."
                ),
            )
        reports: list[dict[str, Any]] = []
        for item in _observation_batch(payload):
            report = nova.world.observe(item)
            if report.status.value == "rejected":
                raise HTTPException(status_code=422, detail=report.reason)
            reports.append(report.to_dict())
        if len(reports) == 1:
            return {**reports[0], "batch": 1}
        return {
            "batch": len(reports),
            "version": nova.world.state().version,
            "state_id": nova.world.state().state_id,
            "reports": reports,
        }

    @app.post("/world/query")
    async def world_query(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Answer a bounded structured question about current or historical state.

        Kinds: entities, entity, entity_history, entity_seen, relationships,
        changes_since, state_at, uncertain, stale, evidence, diff. A question that
        is missing what it needs is a 422 naming the field; a historical question
        nothing retained covers is a 200 whose status is ``not_found`` and whose
        limitations say the current state was NOT substituted for that moment.
        """
        result = nova.world.query(payload)
        if result.status.value == "invalid":
            raise HTTPException(status_code=422, detail=result.reason)
        return result.to_dict()

    @app.post("/world/predict")
    async def world_predict(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask for a future state, and receive the honest answer.

        This build wires no predictive model, so the normal answer is
        ``model_unavailable``. When a rule projection is enabled the answer is
        ``predicted`` with ``rule_based: true`` and a limitation saying no model
        was involved. A prediction is NEVER fabricated to satisfy the call.
        """
        return nova.world.predict(payload).to_dict()

    # ── Phase 23: interactive learning and exploration ───────────────────
    @app.get("/learning/status")
    async def learning_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What interactive learning can do here, and what it refuses to claim.

        The environments and their live capability probe, the policy and ceilings in
        force, the learned rules, the metrics so far and the honest provider posture
        (normally "no predictive model is wired; a declared or learned rule is what
        makes an expectation possible"). This is an operator surface: it carries
        statuses, counts and references, never an observation body or a reasoning
        trace.
        """
        return nova.learning_status()

    @app.get("/learning/environments")
    async def learning_environments(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Every environment this build can experiment in, and what each exposes.

        Actions are DECLARED, so this is what a caller may plan against; the
        simulator flag says whether a result here is evidence about a simulator
        rather than about the real world.
        """
        return nova.learning_environments()

    @app.post("/learning/environments")
    async def learning_add_environment(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Register a deterministic SIMULATOR declared as data.

        'rules' maps an action name to the state patch it applies; 'hidden' names
        the actions whose real rule the learner is not told; 'candidates' declares
        the possible outcomes for an action, which is the space a hypothesis may be
        drawn from. A failed action, a slow one, a misleading value and an omitted
        key are all declarable, because those are the cases a learner must survive.
        Only simulators can be registered here: a real environment appears when a
        caller injects one in code, and it never acts without an executor, a
        permission layer and approval.
        """
        try:
            return nova.learning_register_environment(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/learning/objectives")
    async def learning_create_objective(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Create a bounded learning objective (a question, an environment, ceilings).

        Creating an objective runs NOTHING. A blank question, an unknown environment
        or a strategy this build does not have is a 422 naming the field.
        """
        try:
            return nova.learning_create_objective(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/learning/objectives")
    async def learning_objectives(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The objectives this session holds, and which are still open."""
        return nova.learning_objectives()

    @app.get("/learning/objectives/{objective_id}")
    async def learning_objective(
        objective_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One objective with everything recorded about it.

        The cycle's steps in order, every hypothesis with its evidence counts and
        version history, every experiment with its status and the reason it got it,
        every run with its prediction and its comparison, the evidence references
        (so a conclusion can be traced to the observations behind it), and the rules
        learned in this scope. 404 when the id is unknown.
        """
        try:
            return nova.learning_objective(objective_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/preview")
    async def learning_preview(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The candidate experiments, ranked, with the reason for every refusal.

        Nothing is executed: this is what WOULD happen, including which candidates
        the safety policy and the budget refuse and why.
        """
        body = payload or {}
        try:
            return nova.learning_preview(objective_id, strategy=str(body.get("strategy", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/run")
    async def learning_run(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Run the bounded cycle: observe, hypothesize, select, gate, act, compare, update.

        Body (all optional): {'approval': true} authorizes ONE real (non-simulator)
        experiment, {'max_experiments': n} lowers the cycle's own bound, and
        {'strategy': name} picks the selection strategy. Every ceiling and permission
        requirement is checked BEFORE an action, and a refused or interrupted
        experiment is never reported as a success.
        """
        body = payload or {}
        try:
            return await nova.learning_run(objective_id, body)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/approve")
    async def learning_approve(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Approve ONE real experiment for this objective. The approval is single use."""
        body = payload or {}
        try:
            return nova.learning_approve(objective_id, reason=str(body.get("reason", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/reject")
    async def learning_reject(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Refuse an objective; the refusal becomes the reason it stopped."""
        body = payload or {}
        try:
            return nova.learning_reject(objective_id, reason=str(body.get("reason", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/cancel")
    async def learning_cancel(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Ask the objective's cycle to stop at its next checkpoint."""
        body = payload or {}
        try:
            return nova.learning_cancel(objective_id, reason=str(body.get("reason", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/learning/objectives/{objective_id}/resumable")
    async def learning_resumable(
        objective_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Whether an interrupted objective may be resumed, and why not when it may not.

        Resuming is allowed only when the environment's state still matches what the
        interrupted run started from; anything else stays interrupted and needs a
        person, which is the honest answer for an action taken on the real world.
        """
        try:
            return nova.learning_resume_capability(objective_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/learning/objectives/{objective_id}/resume")
    async def learning_resume(
        objective_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Re-run an interrupted objective when the safety preconditions can be verified."""
        body = payload or {}
        try:
            return await nova.learning_resume(objective_id, body)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── Phase 27: continual learning and self-improvement ────────────────
    #
    # Read surfaces answer what evidence exists and what was learned from it;
    # write surfaces are the human doors (feedback, proposal review, rollback,
    # a benchmark run). Nothing here executes a task or edits code.

    @app.get("/continual/status")
    async def continual_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What continual learning holds and will never do, with restore report."""
        return nova.continual_status()

    @app.get("/continual/overview")
    async def continual_overview(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The phase's capability table, honest limits and live policy."""
        return nova.continual_overview()

    @app.get("/continual/experiences")
    async def continual_experiences(
        task_kind: str = "",
        outcome: str = "",
        limit: int = 50,
        offset: int = 0,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Recorded executions, newest first, filterable by kind and outcome."""
        return nova.continual_experiences(
            task_kind=task_kind, outcome=outcome, limit=limit, offset=offset
        )

    @app.get("/continual/experiences/{experience_id}")
    async def continual_experience(
        experience_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One execution record with its steps, verification and outcome reasons."""
        try:
            return nova.continual_experience(experience_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/continual/experiences/{experience_id}")
    async def continual_delete_experience(
        experience_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Forget one recorded execution; derived signals are recomputed."""
        try:
            return nova.continual_delete_experience(experience_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/continual/feedback")
    async def continual_feedback(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """A person's verdict on one execution; negative reclassifies it."""
        try:
            return nova.continual_feedback(payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/continual/signals")
    async def continual_signals(
        task_kind: str = "",
        direction: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Statements derived from evidence, with support and provenance."""
        return nova.continual_signals(task_kind=task_kind, direction=direction)

    @app.get("/continual/strategies")
    async def continual_strategies(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Every strategy version, its status, provenance and measured stats."""
        return nova.continual_strategies()

    @app.get("/continual/proposals")
    async def continual_proposals(
        status: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Strategy proposals, separated from validated and promoted work."""
        return nova.continual_proposals(status=status)

    @app.post("/continual/proposals")
    async def continual_propose(
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Propose a template from distinct verified successes (never invents one)."""
        return nova.continual_propose(payload or {})

    @app.post("/continual/proposals/{proposal_id}/validate")
    async def continual_validate(
        proposal_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate against executed evidence; a refusal lists every reason."""
        try:
            return nova.continual_validate(proposal_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/continual/proposals/{proposal_id}/promote")
    async def continual_promote(
        proposal_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Promote a VALIDATED proposal; keeps the version it replaced."""
        body = payload or {}
        try:
            return nova.continual_promote(proposal_id, reason=str(body.get("reason", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/continual/strategies/{strategy_id}/rollback")
    async def continual_rollback(
        strategy_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Restore the previous version of a strategy."""
        body = payload or {}
        try:
            return nova.continual_rollback(strategy_id, reason=str(body.get("reason", "")))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/continual/recommend")
    async def continual_recommend(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Advisory suggestion for a goal, with evidence ids and confidence."""
        try:
            return nova.continual_recommend(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/continual/benchmark")
    async def continual_benchmark(
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Run the isolated baseline → learn → compare benchmark."""
        return nova.continual_benchmark(payload or {})

    @app.get("/learning/metrics")
    async def learning_metrics(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What the experiments actually produced, inconclusive results included.

        A completed experiment is counted as completed; a hypothesis moves only when
        evidence moved it; agreement is over EVALUABLE predictions only, with the
        unevaluable count beside it; and a rate nobody measured is null rather than
        zero.
        """
        return nova.learning_metrics()

    @app.get("/learning/evidence/{evidence_id}")
    async def learning_evidence(
        evidence_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One evidence reference: what it supports or contradicts, and from where.

        This is the provenance door: an observation, an inference and a prediction
        are different kinds and are kept distinguishable, so a conclusion can be
        traced back to the experiments and observations behind it.
        """
        try:
            return nova.learning_evidence(evidence_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/learning/transfer")
    async def learning_transfer(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Check a learned rule against cases the caller held out.

        Body: {'rule_id': id, 'held_out': [{'action': ..., 'expected': {...}}, ...]}. The
        rule predicts each case and the agreements are counted, with the limitation
        stated plainly: this build cannot verify that the cases were held out, so the
        result is a check on the caller's cases and not a claim of generalization.
        """
        try:
            return nova.learning_transfer(payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # ── Phase 24: planning, reasoning and action policy ───────────────────
    @app.get("/planning/status")
    async def planning_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What goal-level planning can do here, and what it refuses to claim.

        The goals this session holds, how many were planned and how many runs
        verified, the replans spent, the ceilings a new goal inherits, the boot
        restore report, and the capability table with its LIVE availability —
        normally reporting explicitly that no world model means every grounded
        fact is an assertion. An operator surface: statuses, counts and
        references only, never a plan body or an observation.
        """
        return nova.goal_planning_status()

    @app.get("/planning/goals")
    async def planning_goals(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Every goal this session holds, and which of them have a selected plan."""
        return nova.goal_planning_goals()

    @app.post("/planning/goals")
    async def planning_create_goal(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Record a goal, decompose it into tasks, and produce CANDIDATE plans.

        Body: the ``request``, the ``tasks`` to run (each with an ``id`` and a
        ``title``), the ``success_conditions`` that define done, optional
        ``initial_state``, ``constraints``, ``exclusions``,
        ``required_permissions``, budget ceilings and ``correlation_id``.

        Creating and planning run NOTHING: the response is the grounding, the
        decomposition with its issues, every candidate with its comparison, the
        selected candidate, the per-step policy verdicts and the estimates with
        their basis. A missing or unmeasurable condition is reported as an issue
        rather than filled in, and a goal whose preconditions no state supports
        yields a refusal naming them. Execute it with POST
        /planning/goals/{goal_id}/run.
        """
        try:
            return nova.plan_goal(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/planning/goals/{goal_id}")
    async def planning_goal(
        goal_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One goal: its stated conditions and budget, the decomposition with every
        issue, the candidate plans with the comparison that ranked them, the
        selected plan, the last run with its revalidations and completion verdict,
        and the replan ceiling left. 404 when the id is unknown."""
        try:
            return nova.goal_planning_view(goal_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/planning/goals/{goal_id}/run")
    async def planning_run_goal(
        goal_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Execute the goal's SELECTED plan through the existing Phase 4 executor.

        Body (all optional): {'approved': [step_id, ...]} approves exactly those
        steps (a step the policy says needs a person and that was not approved is
        DENIED, not attempted), and {'keys': [fact, ...]} names the facts to read
        after the run for the completion check.

        Each step is re-checked against fresh state immediately before it runs; a
        step whose preconditions no longer hold is refused by the gate and never
        retried. The status is ``completed`` only when the goal's required success
        conditions were VERIFIED against an observation — the end of the steps is
        never completion, and an unobservable condition reports ``unknown``.
        """
        try:
            return await nova.execute_goal(goal_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/planning/goals/{goal_id}/reassess")
    async def planning_reassess_goal(
        goal_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Whether this goal should be replanned — and whether its ceiling is spent.

        A deviation alone is not a reason to replan. The decision names the
        deviations it saw, the replans already used and whether the goal's own
        ceiling is exhausted, so "try again" can never become an unbounded loop.
        """
        try:
            return nova.reassess_goal(goal_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/planning/goals/{goal_id}/cancel")
    async def planning_cancel_goal(
        goal_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Cancel a goal. Cancelling is not deleting: the record stays readable."""
        try:
            return nova.cancel_goal(goal_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── Phase 25: embodied sessions and controlled environments ──────────
    @app.get("/embodied/status")
    async def embodied_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What embodied sessions can do here, and what they refuse to claim.

        The allowlisted environments with their LIVE availability, the scenarios
        each offers, session counts, the ceilings in force, the input door's
        action and scope, the boot restore report and the capability table —
        including the honest absences (no real game or window adapter ships; a
        semantic reading needs a vision provider). An operator surface: statuses,
        counts and references only, never an observation body or a frame.
        """
        return nova.embodied_status()

    @app.get("/embodied/overview")
    async def embodied_overview(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The phase's own statement of what it ships and what it refuses to do.

        The loop it runs, the lifecycle vocabularies, the scenarios, the event
        types, the capabilities and the honesty flags — each flag a thing this
        build does NOT do (no real environment, no invented object identity, no
        acting on a stale reading, no retrying through a refusal).
        """
        return nova.embodied_overview()

    @app.get("/embodied/environments")
    async def embodied_environments(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The environments this build may drive, and the scenarios on offer.

        Each adapter reports its status, the actions and observations it
        answers for, and its capabilities with whether each was VERIFIED end to
        end — an adapter may declare a capability it has never run, and this is
        where the difference is visible.
        """
        return nova.embodied_environments()

    @app.get("/embodied/sessions")
    async def embodied_sessions(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Every embodied session this process holds, with its lifecycle state."""
        return nova.embodied_sessions()

    @app.post("/embodied/sessions")
    async def embodied_create_session(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Record a session. Runs NOTHING — creating is not starting.

        Body: an ``objective`` mapping (``request`` plus the
        ``success_conditions`` that define done, written as ``key=value``
        strings), an optional ``environment_id``, an optional ``scenario`` and an
        optional ``faults`` mapping. Budget ceilings are clamped by configuration
        and never raised above it, and an objective whose conditions cannot be
        checked is refused with 422 rather than run until its budget dies. Drive
        it with POST /embodied/sessions/{session_id}/run.
        """
        try:
            return nova.embodied_create_session(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/embodied/sessions/{session_id}")
    async def embodied_session(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One session: its objective, status and reason, the completion verdict
        with the conditions that were and were not observed, the bounded
        trajectory and the evaluation. 404 when the id is unknown."""
        try:
            return nova.embodied_view(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/embodied/sessions/{session_id}/run")
    async def embodied_run_session(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Drive one session's bounded loop: observe, decide through the goal
        planner, send an authorized input through the ONE door, verify the result
        from a fresh reading, recover or replan, then report the ending.

        Body (optional): {'max_actions': n} caps this run below the session's own
        budget. The status is ``completed`` only when every success condition was
        OBSERVED holding; a refusal, a stale reading and an exhausted budget are
        their own endings with their own reasons. A timed-out input is never
        blindly re-sent — the state is re-read first.
        """
        try:
            return await nova.embodied_run_session(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/embodied/sessions/{session_id}/pause")
    async def embodied_pause_session(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Pause a session. What it holds is released BEFORE the status moves, so
        a paused session is never holding an input."""
        try:
            return nova.embodied_pause_session(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/embodied/sessions/{session_id}/resume")
    async def embodied_resume_session(
        session_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resume a paused session — as NOT revalidated. The environment and the
        session must both be re-established before another input is sent, because
        a pause may have been long enough for the reading to be worthless."""
        try:
            return nova.embodied_resume_session(session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/embodied/sessions/{session_id}/cancel")
    async def embodied_cancel_session(
        session_id: str,
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Cancel a session. Cancelling is not deleting: the record stays readable,
        and whatever the session held is released first."""
        try:
            return nova.embodied_cancel_session(session_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── Phase 26: generalization, ARC-style reasoning and evaluation ─────
    # Every route here is a THIN door onto the application method of the same
    # name. Nothing on this surface trains anything, changes a weight or reports
    # a number the per-family metrics did not measure: a run's answer key is
    # never in a list, and a refused request says which rule refused it.
    @app.get("/generalization/status")
    async def generalization_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What this build can measure about its own generalization — and what it
        will not claim.

        The corpus and its split counts with the three-way leakage verdict, the
        six families with their success conditions and verifiers, the solver and
        baseline names, the transformation vocabulary, the search ceilings in
        force, the run counters, the provider posture, the boot restore report
        and the capability table with its honest states. No score appears here
        unless a run actually produced one.
        """
        return nova.generalization_status()

    @app.get("/generalization/overview")
    async def generalization_overview(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The phase's own statement of what it ships and what it refuses to do.

        The evaluation cycle it runs, the lifecycle vocabularies, the families,
        the operator library, the verifiers, the failure categories and the
        honesty flags — each flag a thing this build does NOT do (no general ARC
        solver, no hardcoded answers, no answer key during search, no single
        intelligence score, no training, no fabricated scores, no gameplay).
        """
        return nova.generalization_overview()

    @app.get("/generalization/families")
    async def generalization_families(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The task families, each with its own success condition and verifier.

        Deliberately a list rather than one blended score: the families are
        measured in different units, so per-family metrics are what a reader
        compares, and an aggregate would hide a family failing behind a mean.
        """
        return nova.generalization_families()

    @app.get("/generalization/operators")
    async def generalization_operators(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The transformation library the search may use, and its depth ceiling.

        Each operator is a pure function with no task id and no answer inside it.
        The search proposes parameters from the examples and believes nothing
        until EVERY example is reproduced exactly; anything the library cannot
        express is reported UNSUPPORTED rather than guessed at.
        """
        return nova.generalization_operators()

    @app.get("/generalization/tasks")
    async def generalization_tasks(
        family: str = "",
        split: str = "",
        difficulty: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The registered tasks matching a filter — WITHOUT their answer keys.

        A task list is a browsing surface, so the expected outputs are withheld
        and the single-task endpoint is where a key lives. 422 when the split or
        difficulty names something this build does not have.
        """
        try:
            return nova.generalization_tasks(
                {"family": family, "split": split, "difficulty": difficulty}
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/generalization/tasks/{task_id}")
    async def generalization_task(
        task_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One task, whole — request, success condition, verifier, split, examples
        and the expected output the evaluator holds. 404 when the id is unknown."""
        try:
            return nova.generalization_task(task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/splits")
    async def generalization_splits(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """How the corpus is split, with the leakage verdict attached.

        Three checks are reported separately because they fail differently: a
        task in both splits, a held-out answer already present in the fitting
        set, and an example flagged as already used while tuning. ``clean`` is
        ``None`` only when the check could not run — never when it merely found
        nothing.
        """
        return nova.generalization_splits()

    @app.post("/generalization/tasks")
    async def generalization_register_task(
        payload: dict[str, Any],
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Register one task on this process's corpus. Runs NOTHING — a task is a
        definition, not an evaluation.

        The body is the task itself: ``task_id``, ``kind``, ``split``,
        ``difficulty``, ``request``, ``success_condition``, ``examples``,
        ``test_input`` and ``expected_output``. Refused with 422, and the reason
        says which rule refused it: a missing success condition (a task nobody
        can verify), a missing answer key (a held-out task whose answer is
        unknown cannot be scored), a verifier this build does not implement, an

        unreadable grid, and an id already in use — a corpus that can be
        overwritten cannot be cited as evidence.

        Registration is in-memory for the life of the process; the RUNS are what
        persists. Drive it with POST /generalization/evaluate.
        """
        try:
            return nova.generalization_register_task(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/generalization/evaluate")
    async def generalization_evaluate(
        payload: dict[str, Any] | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Run one bounded evaluation over the SAME tasks for candidate and baseline.

        Body (all optional): ``family``, ``split`` (defaults to held-out),
        ``solver`` (default ``infer``), ``baseline`` (default ``identity``),
        ``seed``, ``task_ids``, ``max_tasks``, ``max_candidates``, ``max_depth``
        and ``max_seconds`` — each clamped by configuration, never raised above
        it. Returns the run: per-family metrics, classified failures, the frozen
        settings, the leakage verdict and a fingerprint over outcomes only.

        422 when the request names a solver, family or split this build does not
        have, when no task matches, or when the held-out split is NOT clean — a
        number measured over leaked examples is refused rather than reported.
        """
        try:
            return nova.generalization_evaluate(payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/generalization/runs")
    async def generalization_runs(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The stored runs as trimmed rows: lifecycle fields and counts only.

        The per-task results live on the single-run view — a list that embedded
        whole records would make the lightest surface the heaviest one, and a
        summary is all a list is for.
        """
        return nova.generalization_runs()

    @app.get("/generalization/runs/{run_id}")
    async def generalization_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One run, whole: settings, seed, per-family metrics, classified failures
        with their evidence, the recommendations those failures produced, and the
        per-task results. 404 when the id is unknown."""
        try:
            return nova.generalization_view(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/runs/{run_id}/export")
    async def generalization_export(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """A report payload for review: the run, the corpus and its splits, the
        operator library, the supported rules, the reproduce block (solver,
        baseline, seed, frozen settings, task ids) and the outcome fingerprint.

        It is data for a person to read. Nothing here schedules work, writes a
        dataset or promotes the candidate — the decision to act on a result stays
        outside the benchmark. 404 when the id is unknown.
        """
        try:
            return nova.generalization_export(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/compare")
    async def generalization_compare(
        baseline: str,
        candidate: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Two stored runs compared task by task, with neither record modified.

        ``regressed`` names the tasks solved before and unsolved now; a task only
        one run evaluated is reported as appeared/disappeared rather than counted
        as a movement, and differing seeds are called out because a movement could
        then come from the seed rather than from the change. 404 on an unknown id.
        """
        try:
            return nova.generalization_compare(baseline, candidate)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/failures")
    async def generalization_failures(
        run: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Classified failures, grouped by category — one run with ``?run=``, or
        every stored run without it.

        The categories separate the causes a solver's ending cannot: no rule
        found is not a rule that fit and missed, ambiguity is not failure, a
        defective transformation is not a wrong answer, and a broken evaluation
        SETUP is reported as itself rather than counted as a model miss. 404 for
        an unknown run id.
        """
        try:
            return nova.generalization_failures(run)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/recommendations")
    async def generalization_recommendations(
        run: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Structured, NON-EXECUTING improvement recommendations from real failures.

        One per recurring category, naming the tasks and families that produced it
        and the advice that belongs to it. Nothing is executed: no training run is
        started, no dataset is written and no model is touched. 404 for an unknown
        run id.
        """
        try:
            return nova.generalization_recommendations(run)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/generalization/game-eval/contracts")
    async def generalization_game_eval_contracts(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The nine evaluation contracts the post-Phase-26 game milestone will be
        measured on: objective completion, action efficiency, observation
        freshness, recovery success, constraint violations, time to completion,
        initial-condition spread, reproducibility and resource use.

        Definitions and their sources — an adapter over the Phase 25 session
        record, NOT a game, and no gameplay capability is claimed.
        """
        return nova.generalization_game_eval_contracts()

    @app.get("/generalization/game-eval")
    async def generalization_game_eval(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Those contracts measured over the embodied sessions this build actually
        ran, per environment and never pooled.

        Every row names the environment it summarised, so a simulated session is
        never presented as gameplay; a figure the records did not measure comes
        back ``null`` rather than as a zero; and with no sessions yet the report
        says so instead of returning an empty scorecard that reads as perfect.
        """
        return nova.generalization_game_eval()

    @app.get("/intelligence")
    async def intelligence_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Global Intelligence Layer health: interpretation telemetry (including
        per-layer latency, per-stage duration, request memory and routing and
        escalation counts), the self-improvement findings it produced, the
        capability registry, and the live confidence thresholds the routing
        policy is currently using.

        The MODEL half joins them here (Phase 7): the capability table with the
        provenance of every claim, the lifecycle policy in force, and what the
        manager has actually done — loads, evictions, refusals, switching
        latency. It runs in a worker thread and on ONE runtime-probe budget shared
        by the whole block (audit defect D4), because this endpoint is
        reachable from the UI and a status call must never stall the loop.
        """
        return {
            "telemetry": nova.intelligence.telemetry.to_dict(),
            "findings": nova.intelligence.telemetry.improvement_findings(),
            "capabilities": nova.intelligence.capabilities.to_dict(),
            "thresholds": nova.intelligence.thresholds.to_dict(),
            "models": await nova.intelligence_model_report(),
            "lexical": {"exemplars": nova.intelligence.lexical.size},
            # What the optional embedding layer is (a backend, an index size) and
            # how it has actually been used (cache hits), so "semantic matching"
            # is a measurable part of the status rather than a claim.
            "semantic": nova.intelligence.semantic.to_dict(),
        }

    @app.get("/capabilities")
    async def capability_inventory(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Every capability this installation has, and whether it can run now.

        The whole projection — declared verbs, tools projected from the
        catalogue, and the plan actions this application carries out — so "what
        can you do?" is answered from ONE place instead of three.
        """
        return nova.capabilities.to_dict(include_projected=True)

    @app.get("/capabilities/discover")
    async def capability_discovery(
        query: str = "",
        intent: str = "",
        category: str = "",
        tools: str = "",
        models: str = "",
        include_unavailable: bool = False,
        limit: int = 8,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Phase 9.3: what capabilities are available for this task?

        A RANKING with its evidence, never an execution: discovery says what
        could carry the work out and why, and an unavailable capability is
        reported with the reason (a missing model, a missing tool) rather than
        quietly left out unless the caller asks for it.
        """
        matches = nova.capabilities.discover(
            query,
            intent=intent or None,
            tools=_csv(tools),
            models=_csv(models),
            categories=_csv(category),
            include_unavailable=include_unavailable,
            limit=max(0, limit),
        )
        return {
            "query": query,
            "count": len(matches),
            "matches": [match.to_dict() for match in matches],
            "registry": nova.capabilities.report(),
        }

    @app.get("/bugs")
    async def list_bugs(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.bug_log.to_dict()

    @app.post("/bugs/{bug_id}/fix")
    async def fix_bug(bug_id: str, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        record = nova.bug_log.mark_fixed(bug_id)
        if record is None:
            raise HTTPException(status_code=404, detail="No such bug.")
        return record.to_dict()

    @app.post("/bugs/clear-fixed")
    async def clear_fixed_bugs(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return {"removed": nova.bug_log.clear_fixed()}

    @app.post("/phone/connect")
    async def phone_connect(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Run the phone bridge pairing flow (starts ADB, probes for devices).

        Read-only toward the device: the phone user still has to accept the RSA
        authorization prompt; this only makes the prompt appear.
        """
        return nova.phone.connect().to_dict()

    @app.post("/phone/plan")
    async def phone_plan(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.plan_phone_command(_required_field(payload, "command"))

    @app.post("/phone/execute")
    async def phone_execute(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        token = str(payload.get("approval_token", "") or "") or None
        try:
            return await nova.execute_phone_command(
                _required_field(payload, "command"), approval_token=token, correlation_id=str(payload.get("correlation_id", "") or "")
            )
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.post("/agent/run")
    async def agent_run(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Run the full agentic loop (interpret → plan → perceive → act → verify → recover)."""
        return await nova.run_agentic_task(_required_field(payload, "request"))

    @app.get("/agent/metrics")
    async def agent_metrics(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.agentic_metrics()

    @app.get("/agent/knowledge")
    async def agent_knowledge(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.agentic_knowledge()

    # ── Phase 29: universal computer and device operation ───────────────
    @app.get("/computer/status")
    async def computer_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Live devices, supported operations, supervisor and history state."""
        return await nova.computer_status()

    @app.get("/computer/devices")
    async def computer_devices(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The device/capability registry, including unsupported and unknown."""
        status = await nova.computer_status()
        devices = status.get("devices")
        return dict(devices) if isinstance(devices, dict) else {}

    @app.post("/computer/observe")
    async def computer_observe(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Read-only observation: screen, OCR/DOM elements, windows and devices."""
        return await nova.computer_observe(include_semantic=bool(payload.get("include_semantic", True)))

    @app.post("/computer/plan")
    async def computer_plan(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Plan a computer objective and mint its single-use approval token."""
        try:
            return await nova.plan_computer_task(_required_field(payload, "objective"))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/computer/run")
    async def computer_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Execute a planned computer objective with its server-minted token."""
        try:
            return await nova.execute_computer_task(
                _required_field(payload, "objective"),
                approval_token=_required_field(payload, "approval_token"),
                context=payload.get("context") if isinstance(payload.get("context"), dict) else {},
                correlation_id=str(payload.get("correlation_id", "") or ""),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/computer/stop")
    async def computer_stop(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Emergency stop: no next action, and held keys/buttons are released."""
        return await nova.stop_computer_task(str(payload.get("task_id", "") or ""))

    @app.get("/computer/history")
    async def computer_history(
        limit: int = 20,
        status: str = "",
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Redacted persisted operation history; no screenshots or secrets."""
        return nova.computer_history(limit=limit, status=status)

    @app.post("/computer/history/clear")
    async def computer_history_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.clear_computer_history()

    @app.post("/computer/reference")
    async def computer_reference(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resolve "Save button", "go back" or "continue" against observation/history."""
        ui_state = payload.get("ui_state")
        return nova.resolve_computer_reference(
            _required_field(payload, "text"),
            ui_state=ui_state if isinstance(ui_state, dict) else None,
        )

    # ── Phase 28: multi-agent collaboration ─────────────────────────────
    @app.get("/collaboration/status")
    async def collaboration_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Coordination policy, registered roles, task counts and restore report."""
        return nova.collaboration_status()

    @app.get("/collaboration/overview")
    async def collaboration_overview(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The phase's architecture, capabilities and honest limitations."""
        return nova.collaboration_overview()

    @app.post("/collaboration/plan")
    async def collaboration_plan(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Decide whether the objective benefits from collaboration, and how it splits."""
        context = payload.get("context")
        try:
            return nova.collaboration_plan(
                _required_field(payload, "objective"),
                context=context if isinstance(context, dict) else {},
                force=bool(payload.get("force", False)),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/collaboration/run")
    async def collaboration_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run a collaboration; completed and verified work is reported separately."""
        context = payload.get("context")
        try:
            return await nova.run_collaboration(
                _required_field(payload, "objective"),
                context=context if isinstance(context, dict) else {},
                authorize=bool(payload.get("authorize", False)),
                idempotency_key=str(payload.get("idempotency_key", "") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/collaboration/tasks")
    async def collaboration_tasks(
        status: str = "",
        limit: int = 20,
        offset: int = 0,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.collaboration_tasks(status=status, limit=limit, offset=offset)

    @app.get("/collaboration/tasks/{task_id}")
    async def collaboration_task(
        task_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.collaboration_task(task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/collaboration/tasks/{task_id}/cancel")
    async def collaboration_cancel(
        task_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.cancel_collaboration(task_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/collaboration/tasks/{task_id}/resume")
    async def collaboration_resume(
        task_id: str,
        authorize: bool = False,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return await nova.resume_collaboration(task_id, authorize=authorize)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    # ── Phase 13: scheduled automations and the audit trail ─────────────────
    #
    # Scheduling stores a request and its schedule; it runs nothing. Execution
    # still travels intent → decision → plan → permission → execution, whether a
    # run is due or asked for now, so these endpoints cannot become a second way
    # to make the machine act. The audit routes only read and bound the local
    # trail — they never reach a model or the network.

    def _automation_id(payload: dict[str, Any]) -> str:
        """The automation a task action targets, or a 422 that names the field.

        ``/automation`` reports each task under ``id`` and the actions used to
        demand ``automation_id``, so the obvious round trip — read the report,
        post the id back — was refused for using the name the report itself
        printed. Both spellings are accepted; ``automation_id`` wins when a body
        carries both.
        """
        automation_id = str(payload.get("automation_id") or payload.get("id") or "").strip()
        if not automation_id:
            raise HTTPException(status_code=422, detail="automation_id is required.")
        return automation_id

    @app.get("/automation")
    async def automation_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What is scheduled, what is armed, and when the next run happens."""
        return nova.automation_status()

    @app.post("/automation/schedule")
    async def automation_schedule(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Store a request plus the schedule its wording states.

        ``authorize`` is the caller saying it has approved the task; without it
        the automation is stored pending and stays disarmed until
        ``/automation/approve``, which is the only way it becomes runnable.
        """
        try:
            return nova.schedule_automation(
                _required_field(payload, "request"),
                name=str(payload.get("name", "")),
                authorize=bool(payload.get("authorize", False)),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/automation/approve")
    async def automation_approve(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.approve_automation(
                _automation_id(payload), by=str(payload.get("by", "operator"))
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/automation/cancel")
    async def automation_cancel(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.cancel_automation(_automation_id(payload))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/automation/enable")
    async def automation_enable(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.enable_automation(_automation_id(payload))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/automation/disable")
    async def automation_disable(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.disable_automation(_automation_id(payload))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/automation/run")
    async def automation_run(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Run one stored automation now — the same gate a due run passes."""
        try:
            return await nova.run_automation(_automation_id(payload))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/automation/run-due")
    async def automation_run_due(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Run everything that is due, exactly as the scheduler's own tick would."""
        return {"runs": await nova.run_due_automations()}

    # -- Phase 30: persistent objectives and personal operations --------------
    # Every control here reaches a real state change in the operations service;
    # none of them executes work directly. Running work is /objectives/run and
    # the background tick, and both pass the SAME permission gate.

    @app.get("/operations")
    async def operations_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.operations_status()

    @app.get("/objectives")
    async def objectives_list(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return {"objectives": nova.operations_objectives()}

    @app.post("/objectives")
    async def objectives_create(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.create_objective(
                _required_field(payload, "title"),
                _required_field(payload, "outcome"),
                kind=str(payload.get("kind", "personal")),
                autonomy=str(payload.get("autonomy", "approval")),
                priority=int(payload.get("priority", 50)),
                deadline=payload.get("deadline"),
                completion_criteria=payload.get("completion_criteria", ()),
                tags=payload.get("tags", ()),
                owner=str(payload.get("owner", "operator")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/objectives/update")
    async def objectives_update(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        if not objective_id:
            raise HTTPException(status_code=422, detail="objective_id is required.")
        changes = {
            key: value
            for key, value in payload.items()
            if key not in ("objective_id", "id")
        }
        try:
            return nova.update_objective(objective_id, **changes)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/objectives/delete")
    async def objectives_delete(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        if not objective_id:
            raise HTTPException(status_code=422, detail="objective_id is required.")
        try:
            return nova.delete_objective(objective_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/objectives/control")
    async def objectives_control(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        action = str(payload.get("action", "")).strip()
        if not objective_id or not action:
            raise HTTPException(
                status_code=422, detail="objective_id and action are required."
            )
        try:
            return nova.control_objective(
                objective_id,
                action,
                reason=str(payload.get("reason", "")),
                priority=(
                    int(payload["priority"])
                    if payload.get("priority") is not None
                    else None
                ),
                deadline=payload.get("deadline"),
                autonomy=str(payload.get("autonomy", "")),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/objectives/tasks")
    async def objectives_add_task(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        if not objective_id:
            raise HTTPException(status_code=422, detail="objective_id is required.")
        try:
            return nova.add_objective_task(
                objective_id,
                _required_field(payload, "title"),
                _required_field(payload, "instruction"),
                kind=str(payload.get("kind", "request")),
                priority=int(payload.get("priority", 50)),
                due_at=payload.get("due_at"),
                scheduled_for=payload.get("scheduled_for"),
                depends_on=payload.get("depends_on", ()),
                steps=payload.get("steps", ()),
                sensitive=bool(payload.get("sensitive", False)),
                approval_scope=str(payload.get("approval_scope", "")),
                agent=str(payload.get("agent", "")),
                recurrence=str(payload.get("recurrence", "")),
                metadata=payload.get("metadata") or None,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/objectives/milestones")
    async def objectives_add_milestone(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        if not objective_id:
            raise HTTPException(status_code=422, detail="objective_id is required.")
        try:
            return nova.add_objective_milestone(
                objective_id,
                _required_field(payload, "title"),
                task_ids=payload.get("task_ids", ()),
                due_at=payload.get("due_at"),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/objectives/run")
    async def objectives_run(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or payload.get("id") or "").strip()
        if not objective_id:
            raise HTTPException(status_code=422, detail="objective_id is required.")
        try:
            return await nova.run_objective(objective_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/objectives/tasks/decide")
    async def objectives_decide_task(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        objective_id = str(payload.get("objective_id") or "").strip()
        task_id = str(payload.get("task_id") or "").strip()
        action = str(payload.get("action", "")).strip()
        if not objective_id or not task_id or not action:
            raise HTTPException(
                status_code=422,
                detail="objective_id, task_id and action are required.",
            )
        try:
            return nova.decide_operation_task(
                objective_id,
                task_id,
                action,
                by=str(payload.get("by", "operator")),
                reason=str(payload.get("reason", "")),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.get("/operations/notifications")
    async def operations_notifications(
        unread: bool = False,
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        return nova.operations_notifications(unread_only=unread, limit=limit)

    @app.post("/operations/notifications/read")
    async def operations_notifications_read(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        if bool(payload.get("all", False)):
            return nova.acknowledge_all_operation_notifications()
        notification_id = str(payload.get("id", "")).strip()
        if not notification_id:
            raise HTTPException(status_code=422, detail="id is required.")
        try:
            return nova.acknowledge_operation_notification(notification_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/operations/notifications/clear")
    async def operations_notifications_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.clear_operation_notifications()

    @app.post("/operations/notifications/preferences")
    async def operations_notifications_preferences(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.configure_operation_notifications(
                enabled_kinds=payload.get("enabled_kinds"),
                dedupe_window_seconds=(
                    float(payload["dedupe_window_seconds"])
                    if payload.get("dedupe_window_seconds") is not None
                    else None
                ),
                muted=(
                    bool(payload["muted"])
                    if payload.get("muted") is not None
                    else None
                ),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/operations/tick")
    async def operations_tick(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return await nova.run_operations_tick()

    # -- Phase 31: transferable, general-purpose skills ----------------------–
    # Reading is open to any authenticated caller; every mutation reaches the
    # SAME SkillService, catalog and PermissionManager the objectives executor
    # uses. Nothing here executes a skill without its own permission gate, and
    # an adapted version is never silently promoted: it is executable for
    # evaluation but validation remains an explicit act.

    @app.get("/skills")
    async def skills_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.skills_status()

    @app.get("/skills/catalog")
    async def skills_catalog(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.skills_catalog()

    @app.get("/skills/search")
    async def skills_search(
        query: str,
        environment: str = "",
        include_incompatible: bool = False,
        limit: int = 8,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        if not query.strip():
            raise HTTPException(status_code=422, detail="query is required.")
        return await nova.retrieve_skills_with_context(
            query,
            environment=environment,
            limit=max(1, min(int(limit), 50)),
            include_incompatible=include_incompatible,
        )

    @app.get("/skills/evidence")
    async def skills_evidence(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return {
            "evidence": [
                row.to_dict() for row in nova.skill_service.evidence[-200:]
            ],
            "adaptation_failures": [
                dict(row) for row in nova.skill_service.adaptation_failures[-100:]
            ],
        }

    @app.get("/skills/{skill_id}")
    async def skills_detail(
        skill_id: str,
        version: int | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        try:
            return nova.skill_detail(skill_id, version)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/skills/acquire")
    async def skills_acquire(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.acquire_skill(
                _required_field(payload, "goal"),
                payload.get("observations", ()),
                name=str(payload.get("name", "")),
                description=str(payload.get("description", "")),
                category=str(payload.get("category", "")),
                demonstrated=bool(payload.get("demonstrated", False)),
                requested_by=str(payload.get("requested_by", "operator")),
                origin_agent=str(payload.get("origin_agent", "")),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/skills/validate")
    async def skills_validate(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            version = (
                int(payload["version"])
                if payload.get("version") is not None
                else None
            )
            return nova.validate_skill(
                _required_field(payload, "skill_id"), version
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/skills/adapt")
    async def skills_adapt(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.adapt_skill(
                _required_field(payload, "skill_id"),
                goal=_required_field(payload, "goal"),
                inputs=payload.get("inputs") or None,
                environment=str(payload.get("environment", "")),
                target_map=payload.get("target_map") or None,
                requested_by=str(payload.get("requested_by", "operator")),
                version=(
                    int(payload["version"])
                    if payload.get("version") is not None
                    else None
                ),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/skills/compose")
    async def skills_compose(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.compose_skills(
                _required_field(payload, "objective"),
                payload.get("skill_ids", ()),
                inputs_by_skill=payload.get("inputs_by_skill") or None,
                environment=str(payload.get("environment", "")),
                versions=payload.get("versions") or None,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/skills/compose/execute")
    async def skills_compose_execute(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run an ordered composition; each skill still passes its own gate."""
        if payload.get("approved"):
            raise HTTPException(
                status_code=403,
                detail=("A client-supplied approved flag is not authority. "
                        "Approve through the objective/task path."),
            )
        try:
            return await nova.execute_composed_skills(
                _required_field(payload, "objective"),
                payload.get("skill_ids", ()),
                inputs_by_skill=payload.get("inputs_by_skill") or None,
                environment=str(payload.get("environment", "")),
                approved=False,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/skills/execute")
    async def skills_execute(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        if payload.get("approved"):
            raise HTTPException(
                status_code=403,
                detail=("A client-supplied approved flag is not authority. "
                        "Approve through the objective/task path."),
            )
        try:
            return await nova.execute_skill(
                _required_field(payload, "skill_id"),
                inputs=payload.get("inputs") or None,
                goal=str(payload.get("goal", "")),
                approved=False,
                version=(
                    int(payload["version"])
                    if payload.get("version") is not None
                    else None
                ),
                environment=str(payload.get("environment", "")),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/skills/resume")
    async def skills_resume(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        if payload.get("approved"):
            raise HTTPException(
                status_code=403,
                detail=("A client-supplied approved flag is not authority. "
                        "Approve through the objective/task path."),
            )
        return await nova.resume_skill(
            _required_field(payload, "execution_id"),
            approved=False,
        )

    @app.post("/skills/promote")
    async def skills_promote(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            version = (
                int(payload["version"])
                if payload.get("version") is not None
                else None
            )
            return nova.promote_skill(
                _required_field(payload, "skill_id"), version
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @app.post("/skills/deprecate")
    async def skills_deprecate(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            version = (
                int(payload["version"])
                if payload.get("version") is not None
                else None
            )
            return nova.deprecate_skill(
                _required_field(payload, "skill_id"),
                reason=str(payload.get("reason", "")),
                version=version,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/skills/rollback")
    async def skills_rollback(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        try:
            return nova.rollback_skill(
                _required_field(payload, "skill_id"),
                int(payload["version"]),
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/audit")
    async def audit_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.audit_status()

    @app.get("/audit/entries")
    async def audit_entries(limit: int = 20, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        return {"entries": nova.audit_entries(limit)}

    @app.post("/audit/prune")
    async def audit_prune(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.audit_prune()

    @app.post("/audit/delete")
    async def audit_delete(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        record_id = str(payload.get("record_id", "")).strip()
        if not record_id:
            raise HTTPException(status_code=422, detail="record_id is required.")
        return nova.audit_delete(record_id)

    @app.post("/audit/clear")
    async def audit_clear(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return nova.audit_clear()

    @app.get("/privacy")
    async def privacy_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The execution mode, the controls, and every outbound decision."""
        return nova.privacy_status()

    @app.post("/privacy")
    async def privacy_update(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Change the execution mode and/or a control, and apply it live."""
        return await nova.apply_privacy_settings(
            execution_mode=str(payload["execution_mode"])
            if "execution_mode" in payload
            else None,
            allow_cloud=bool(payload["allow_cloud"]) if "allow_cloud" in payload else None,
            allow_external_search=bool(payload["allow_external_search"])
            if "allow_external_search" in payload
            else None,
            allow_external_tools=bool(payload["allow_external_tools"])
            if "allow_external_tools" in payload
            else None,
            allow_telemetry=bool(payload["allow_telemetry"])
            if "allow_telemetry" in payload
            else None,
            allow_remote_model=bool(payload["allow_remote_model"])
            if "allow_remote_model" in payload
            else None,
        )

    @app.get("/resources")
    async def resources_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The governor's reading of this machine, with the reasons behind it."""
        return nova.resource_status()

    @app.post("/cost/estimate")
    async def cost_estimate(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Estimate a request's cost — a hint for routing, never a gate."""
        request = str(payload.get("request", "")).strip()
        if not request:
            raise HTTPException(status_code=422, detail="request is required.")
        return nova.estimate_cost(request)

    @app.get("/diagnostics")
    async def diagnostics(
        only: str = "", _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Run the component roster (or a comma-separated subset)."""
        names = [part.strip() for part in only.split(",") if part.strip()]
        try:
            return await nova.diagnostics_report(only=names or None)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/benchmark")
    async def benchmark_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Stored measurements and the measured comparison, per category."""
        return nova.benchmark_status()

    @app.post("/benchmark")
    async def benchmark_run(payload: dict[str, Any], _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Measure a model on the given tasks through the live provider."""
        model = str(payload.get("model", "")).strip()
        tasks = payload.get("tasks")
        category = str(payload.get("category", "")).strip() or "general"
        if not model:
            raise HTTPException(status_code=422, detail="model is required.")
        if not isinstance(tasks, list) or not tasks:
            raise HTTPException(status_code=422, detail="tasks must be a non-empty list.")
        try:
            return await nova.benchmark_model(
                model, [str(task) for task in tasks], category=category
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Phase 15: the evaluation layer's inspection surface. Read-only by
    # construction — nothing here runs a model, quotes a prompt, or writes a
    # row: it reports what was recorded, how it was scored, and what the
    # weighted reward made of it (with every factor that produced it).
    @app.get("/evaluation/summary")
    async def evaluation_summary(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """What has been recorded, how it was scored, and what is held."""
        return nova.evaluation_summary()

    @app.get("/evaluation/trajectory/{trajectory_id}")
    async def evaluation_trajectory(
        trajectory_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One run: its trajectory, its nine-dimension evaluation and its reward."""
        try:
            return nova.evaluation_trajectory(trajectory_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/evaluation/metrics")
    async def evaluation_metrics(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Aggregate figures over everything stored (success, latency, reward…)."""
        return nova.evaluation_metrics()

    @app.get("/evaluation/rewards")
    async def evaluation_rewards(
        limit: int = 20,
        min_total: float | None = None,
        max_total: float | None = None,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored rewards, newest first, optionally filtered by total."""
        return nova.evaluation_rewards(limit=limit, min_total=min_total, max_total=max_total)

    # Phase 16: supervised fine-tuning. Building a dataset or a run is data
    # work — it writes one row and estimates a cost — while starting a run is
    # the one operation on this surface that can occupy the machine: it is
    # refusal-first (an UNSAFE estimate is refused unless the DEPLOYMENT allows
    # an override), a real (non-dry-run) configuration additionally needs
    # confirmation, and the work happens in a worker thread so the API keeps
    # answering (and pause/cancel stay reachable) while it trains.
    @app.get("/training/status")
    async def training_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Datasets, runs, models, and what this machine can train with."""
        return nova.training_status()

    @app.get("/training/summary")
    async def training_summary(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The same, plus the newest datasets, runs and models by name."""
        return nova.training_summary()

    @app.post("/training/estimate")
    async def estimate_training(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate a training configuration and estimate it; trains nothing."""
        return nova.estimate_training(payload)

    @app.get("/training/datasets")
    async def training_datasets(
        dataset_type: str = "",
        name: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored dataset versions, newest first, optionally filtered."""
        return nova.training_datasets(dataset_type=dataset_type, name=name, limit=limit)

    @app.post("/training/datasets")
    async def create_training_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build one immutable dataset version from the recorded trajectories."""
        name = str(payload.get("name", "")).strip()
        dataset_type = str(payload.get("dataset_type", "")).strip()
        if not name or not dataset_type:
            raise HTTPException(status_code=422, detail="name and dataset_type are required.")
        rules = payload.get("rules")
        split = payload.get("split")
        tags = payload.get("tags")
        result = nova.create_training_dataset(
            name,
            dataset_type,
            rules=rules if isinstance(rules, dict) else None,
            split=split if isinstance(split, dict) else None,
            version=str(payload.get("version", "")),
            description=str(payload.get("description", "")),
            tags=[str(tag) for tag in tags] if isinstance(tags, (list, tuple)) else (),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422, detail=str(result.get("reason", "the dataset could not be built"))
            )
        return result

    @app.post("/training/datasets/validate")
    async def validate_training_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Check a stored dataset: ids, split references, leakage, statistics."""
        # Both spellings are accepted on purpose: the path parameter is named
        # `dataset_version_id` while the config field is `dataset_version`, and
        # a caller should not have to guess which one a body wants.
        dataset_version = str(
            payload.get("dataset_version_id") or payload.get("dataset_version") or ""
        ).strip()
        if not dataset_version:
            raise HTTPException(
                status_code=422, detail="dataset_version_id is required (name@version)."
            )
        return nova.validate_training_dataset(dataset_version)

    @app.get("/training/datasets/{dataset_version_id}")
    async def training_dataset(
        dataset_version_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One dataset version: its examples, splits, rules and statistics."""
        try:
            return nova.training_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/training/runs")
    async def training_runs(
        status: str = "",
        model: str = "",
        dataset_version: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored training runs, newest first, optionally filtered."""
        return nova.training_runs(
            status=status, model=model, dataset_version=dataset_version, limit=limit
        )

    @app.post("/training/runs")
    async def create_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate a configuration, estimate it, and store a CREATED run."""
        model = str(payload.get("model", "")).strip()
        dataset_version = str(payload.get("dataset_version", "")).strip()
        if not model or not dataset_version:
            raise HTTPException(status_code=422, detail="model and dataset_version are required.")
        config = payload.get("config")
        result = nova.create_training_run(
            model,
            dataset_version,
            config=config if isinstance(config, dict) else None,
            name=str(payload.get("name", "")),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422, detail=str(result.get("reason", "the run could not be created"))
            )
        return result

    @app.post("/training/runs/start")
    async def start_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Start a run (dry-run by default) in a worker thread."""
        run_id = str(payload.get("run_id", "")).strip()
        if not run_id:
            raise HTTPException(status_code=422, detail="run_id is required.")
        result = await nova.start_training_run(
            run_id,
            override=bool(payload.get("override", False)),
            confirm=bool(payload.get("confirm", False)),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be started")),
            )
        return result

    @app.post("/training/runs/pause")
    async def pause_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask a live run to stop at its next step; it stays resumable."""
        return _training_refused(nova.pause_training_run(_required_field(payload)), "pause")

    @app.post("/training/runs/cancel")
    async def cancel_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """End a run: a live one at its next step, a stored one immediately."""
        return _training_refused(
            nova.cancel_training_run(_required_field(payload)), "cancellation"
        )

    @app.post("/training/runs/resume")
    async def resume_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Continue a paused/failed/cancelled run from a loadable checkpoint."""
        run_id = str(payload.get("run_id", "")).strip()
        if not run_id:
            raise HTTPException(status_code=422, detail="run_id is required.")
        result = await nova.resume_training_run(
            run_id, checkpoint_id=str(payload.get("checkpoint_id", ""))
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be resumed")),
            )
        return result

    @app.post("/training/runs/re-estimate")
    async def estimate_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Re-estimate a stored run against the machine as it is NOW."""
        return _training_refused(
            nova.estimate_training_run(_required_field(payload)), "estimate", status_code=404
        )

    @app.post("/training/runs/evaluate")
    async def evaluate_training_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare the base model against the candidate on the held-out split.

        Without two predictors there is nothing to measure, and the run is
        recorded as unevaluated — a model is never approved on its loss curve.
        """
        run_id = str(payload.get("run_id", "")).strip()
        if not run_id:
            raise HTTPException(status_code=422, detail="run_id is required.")
        split = str(payload.get("split", "test")).strip() or "test"
        tolerance = payload.get("tolerance")
        result = await nova.evaluate_training_run(
            run_id,
            split=split,
            tolerance=float(tolerance) if isinstance(tolerance, (int, float)) else None,
        )
        # A comparison that measured NOTHING is a refusal, not a pass: the run is
        # recorded as unevaluated and the caller gets a non-2xx, exactly as the
        # CLI exits non-zero. A comparison that ran (pass, regress, even
        # inconclusive) is a 200 with its verdict in the body.
        return _training_refused(result, "evaluation", status_code=404 if _is_missing(result) else 409)

    @app.get("/training/runs/{run_id}/checkpoints")
    async def training_checkpoints(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Every checkpoint of one run, with its kind, size and loadability."""
        return nova.training_checkpoints(run_id)

    @app.get("/training/runs/{run_id}")
    async def training_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One run: its configuration, status, losses, checkpoints and estimate."""
        try:
            return nova.training_run(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/training/evaluations")
    async def training_evaluations(
        limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Stored base-versus-candidate comparisons, newest first."""
        return nova.training_evaluations(limit=limit)

    @app.get("/training/models")
    async def training_models(
        status: str = "",
        base_model: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Trained adapters/models by status; EXPERIMENTAL until approved."""
        return nova.training_models(status=status, base_model=base_model, limit=limit)

    @app.get("/training/models/{model_id}")
    async def training_model(
        model_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One trained model: its adapter metadata and evaluation history."""
        try:
            return nova.training_model(model_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/training/models/approve")
    async def approve_training_model(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Approve from recorded evidence only — never from training loss."""
        result = nova.approve_training_model(
            _required_field(payload, "model_id"),
            approved_by=str(payload.get("approved_by", "")),
            note=str(payload.get("note", "")),
        )
        return _training_refused(result, "approval")

    @app.post("/training/models/promote")
    async def promote_training_model(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Make an APPROVED model the production one; explicit, never automatic."""
        result = nova.promote_training_model(
            _required_field(payload, "model_id"), note=str(payload.get("note", ""))
        )
        return _training_refused(result, "promotion")

    @app.post("/training/models/reject")
    async def reject_training_model(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Reject a candidate; a rejected model is never promoted by accident."""
        result = nova.reject_training_model(
            _required_field(payload, "model_id"), reason=str(payload.get("reason", ""))
        )
        return _training_refused(result, "rejection")

    @app.post("/training/models/deprecate")
    async def deprecate_training_model(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Retire a production or approved model without deleting its record."""
        result = nova.deprecate_training_model(
            _required_field(payload, "model_id"), reason=str(payload.get("reason", ""))
        )
        return _training_refused(result, "deprecation")

    @app.post("/training/models/rollback")
    async def rollback_training_model(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Return production to the model this one replaced."""
        result = nova.rollback_training_model(
            _required_field(payload, "model_id"), reason=str(payload.get("reason", ""))
        )
        return _training_refused(result, "rollback")

    # ── Phase 17: preference optimization (DPO / ORPO) ─────────────────────────
    #
    # The same conventions as the training surface above: a refusal is its own
    # HTTP status rather than a 200 with ok=false, a missing thing is a 404, and
    # a real run is never started by a read. The registry operations are NOT
    # restated here — a preference model is registered in the SAME registry, so
    # approving, promoting and rolling one back are the /training/models routes.

    @app.get("/preference/status")
    async def preference_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Pair datasets, runs, the review queue and what this machine can do."""
        return nova.preference_status()

    @app.get("/preference/summary")
    async def preference_summary(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The same, plus the newest datasets and runs by name."""
        return nova.preference_summary()

    @app.get("/preference/algorithms")
    async def preference_algorithms(
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The DPO and ORPO objectives, what each costs, and readiness here."""
        return nova.preference_algorithms()

    @app.post("/preference/estimate")
    async def estimate_preference(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate a preference configuration and price it; trains nothing."""
        return nova.estimate_preference(payload)

    @app.post("/preference/dry-run")
    async def dry_run_preference(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate the dataset, config, backend and output directory; start nothing."""
        config = payload.get("config")
        return nova.dry_run_preference(
            str(payload.get("model", "")),
            str(payload.get("dataset_version", payload.get("dataset_version_id", ""))),
            config=config if isinstance(config, dict) else None,
            algorithm=str(payload.get("algorithm", "")),
        )

    @app.get("/preference/datasets")
    async def preference_datasets(
        dataset_type: str = "",
        name: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored preference dataset versions, newest first."""
        return nova.preference_datasets(dataset_type=dataset_type, name=name, limit=limit)

    @app.post("/preference/datasets")
    async def create_preference_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build one immutable pair dataset version from what was recorded."""
        name = str(payload.get("name", "")).strip()
        dataset_type = str(payload.get("dataset_type", "")).strip()
        if not name or not dataset_type:
            raise HTTPException(status_code=422, detail="name and dataset_type are required.")
        rules = payload.get("rules")
        quality = payload.get("quality")
        split = payload.get("split")
        tags = payload.get("tags")
        queue = payload.get("queue_for_review")
        result = nova.create_preference_dataset(
            name,
            dataset_type,
            rules=rules if isinstance(rules, dict) else None,
            quality=quality if isinstance(quality, dict) else None,
            split=split if isinstance(split, dict) else None,
            version=str(payload.get("version", "")),
            description=str(payload.get("description", "")),
            tags=[str(tag) for tag in tags] if isinstance(tags, (list, tuple)) else (),
            queue_for_review=True if queue is None else bool(queue),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422,
                detail=str(result.get("reason", "the dataset could not be built")),
            )
        return result

    @app.post("/preference/datasets/validate")
    async def validate_preference_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Check a stored pair dataset: splits, leakage, provenance, quality."""
        dataset_version = str(
            payload.get("dataset_version_id", payload.get("dataset_version", ""))
        ).strip()
        if not dataset_version:
            raise HTTPException(
                status_code=422,
                detail="dataset_version_id is required (name@version).",
            )
        return nova.validate_preference_dataset(dataset_version)

    @app.get("/preference/datasets/{dataset_version_id}")
    async def preference_dataset(
        dataset_version_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One preference dataset version with its splits and statistics."""
        try:
            return nova.preference_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/preference/datasets/{dataset_version_id}/pairs/{preference_id}")
    async def preference_pair(
        dataset_version_id: str,
        preference_id: str,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """One pair: both candidates, the evidence, the outcomes, the split."""
        result = nova.preference_pair(dataset_version_id, preference_id)
        if not result.get("ok"):
            raise HTTPException(status_code=404, detail=str(result.get("reason", "no pair")))
        return result

    @app.get("/preference/reviews")
    async def preference_reviews(
        pending_only: bool = True,
        dataset_version: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The review queue, with both candidates and the evidence side by side."""
        return nova.preference_reviews(
            pending_only=pending_only, limit=limit, dataset_version=dataset_version
        )

    @app.get("/preference/reviews/{preference_id}")
    async def preference_review(
        preference_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One queued pair as a reviewer sees it."""
        try:
            return nova.preference_review(preference_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/preference/reviews/submit")
    async def submit_preference_pair(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Record a preference a person is asserting, as a reviewed pair."""
        dataset_type = str(payload.get("dataset_type", "")).strip()
        prompt = payload.get("prompt")
        chosen = payload.get("chosen")
        rejected = payload.get("rejected")
        if not dataset_type or not isinstance(prompt, dict):
            raise HTTPException(
                status_code=422, detail="dataset_type and prompt are required."
            )
        if not isinstance(chosen, dict) or not isinstance(rejected, dict):
            raise HTTPException(
                status_code=422, detail="chosen and rejected must both be objects."
            )
        context = payload.get("context")
        chosen_outcome = payload.get("chosen_outcome")
        rejected_outcome = payload.get("rejected_outcome")
        tags = payload.get("tags")
        result = nova.submit_preference_pair(
            dataset_type=dataset_type,
            prompt=prompt,
            chosen=chosen,
            rejected=rejected,
            context=context if isinstance(context, dict) else None,
            chosen_outcome=chosen_outcome if isinstance(chosen_outcome, dict) else None,
            rejected_outcome=(
                rejected_outcome if isinstance(rejected_outcome, dict) else None
            ),
            reviewer=str(payload.get("reviewer", "")),
            reason=str(payload.get("reason", "")),
            confidence=float(payload.get("confidence", 1.0) or 1.0),
            group_key=str(payload.get("group_key", "")),
            tags=[str(tag) for tag in tags] if isinstance(tags, (list, tuple)) else (),
            enqueue=bool(payload.get("enqueue", False)),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422, detail=str(result.get("reason", "the pair was refused"))
            )
        return result

    @app.post("/preference/reviews/decide")
    async def decide_preference_review(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Settle a queued pair: choose A, choose B, mark a tie, or reject it."""
        result = nova.decide_preference_review(
            _required_field(payload, "preference_id"),
            str(payload.get("decision", "")),
            reviewer=str(payload.get("reviewer", "")),
            reason=str(payload.get("reason", "")),
        )
        if not result.get("ok"):
            reason = str(result.get("reason", "the decision was refused"))
            raise HTTPException(
                status_code=404 if reason.startswith("no queued pair") else 422,
                detail=reason,
            )
        return result

    @app.get("/preference/runs")
    async def preference_runs(
        algorithm: str = "",
        status: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Preference runs, newest first, optionally filtered by objective."""
        return nova.preference_runs(algorithm=algorithm, status=status, limit=limit)

    @app.post("/preference/runs")
    async def create_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Create a DPO/ORPO run from a config; never starts it."""
        model = str(payload.get("model", "")).strip()
        dataset_version = str(
            payload.get("dataset_version", payload.get("dataset_version_id", ""))
        ).strip()
        config = payload.get("config")
        if not dataset_version:
            raise HTTPException(
                status_code=422,
                detail="dataset_version is required (name@version).",
            )
        result = nova.create_preference_run(
            model,
            dataset_version,
            config=config if isinstance(config, dict) else None,
            name=str(payload.get("name", "")),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422, detail=str(result.get("reason", "the run could not be created"))
            )
        return result

    @app.post("/preference/runs/start")
    async def start_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Start a preference run (dry-run by default) in a worker thread."""
        result = await nova.start_preference_run(
            _required_field(payload),
            override=bool(payload.get("override", False)),
            confirm=bool(payload.get("confirm", False)),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be started")),
            )
        return result

    @app.post("/preference/runs/pause")
    async def pause_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Pause a running preference run at its next step boundary."""
        return _training_refused(nova.pause_preference_run(_required_field(payload)), "pause")

    @app.post("/preference/runs/cancel")
    async def cancel_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """End a run: a live one at its next step, a stored one immediately."""
        return _training_refused(
            nova.cancel_preference_run(_required_field(payload)), "cancellation"
        )

    @app.post("/preference/runs/resume")
    async def resume_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resume an interrupted run from its newest valid checkpoint."""
        result = await nova.resume_preference_run(
            _required_field(payload), checkpoint_id=str(payload.get("checkpoint_id", ""))
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be resumed")),
            )
        return result

    @app.post("/preference/runs/re-estimate")
    async def estimate_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Re-price a stored run against the current machine reading."""
        return _training_refused(
            nova.estimate_preference_run(_required_field(payload)), "estimate", status_code=404
        )

    @app.post("/preference/runs/evaluate")
    async def evaluate_preference_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare base, SFT and candidate on the held-out pairs."""
        result = await nova.evaluate_preference_run(
            _required_field(payload),
            base=payload.get("base"),
            candidate=payload.get("candidate"),
            sft=payload.get("sft"),
            split=str(payload.get("split", "test")),
            tolerance=payload.get("tolerance"),
        )
        return _training_refused(
            result, "evaluation", status_code=404 if _is_missing(result) else 409
        )

    @app.post("/preference/compare")
    async def compare_preference_models(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare three models on a pair dataset, without needing a run."""
        dataset_version = str(
            payload.get("dataset_version", payload.get("dataset_version_id", ""))
        ).strip()
        base = payload.get("base")
        candidate = payload.get("candidate")
        if not dataset_version or base is None or candidate is None:
            raise HTTPException(
                status_code=422,
                detail="dataset_version, base and candidate are required.",
            )
        return nova.compare_preference_models(
            dataset_version,
            base=base,
            candidate=candidate,
            sft=payload.get("sft"),
            split=str(payload.get("split", "test")),
            tolerance=payload.get("tolerance"),
            algorithm=str(payload.get("algorithm", "")),
        )

    @app.get("/preference/runs/{run_id}/checkpoints")
    async def preference_checkpoints(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """A run's checkpoints with their validity and loadability."""
        return nova.preference_checkpoints(run_id)

    @app.get("/preference/runs/{run_id}")
    async def preference_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One preference run: algorithm, config, progress and checkpoints."""
        try:
            return nova.preference_run(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/preference/evaluations")
    async def preference_evaluations(
        limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Stored comparisons with their readings and regression checks."""
        return nova.preference_evaluations(limit=limit)

    @app.get("/preference/models")
    async def preference_models(
        status: str = "",
        algorithm: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Registered preference models — the same registry, filtered by objective."""
        return nova.preference_models(status=status, algorithm=algorithm, limit=limit)

    @app.get("/preference/models/{model_id}")
    async def preference_model(
        model_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One registered model, with the objective that produced it."""
        try:
            return nova.preference_model(model_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── Phase 18: RLHF / RLAIF (feedback-as-reward training) ────────────────
    # Same discipline as /preference: reads do not start anything; a refused
    # action is its own HTTP status; a missing thing is a 404; real runs need
    # explicit confirmation and an unsafe override. RLHF/RLAIF is OFF by
    # default and never starts a real optimizer automatically.

    @app.get("/rlhf/status")
    async def rlhf_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """RLHF / RLAIF state: enabled, mode, feedback, ratings, datasets, runs."""
        return nova.rlhf_status()

    @app.get("/rlhf/summary")
    async def rlhf_summary(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The same, plus the newest datasets and runs by name."""
        return nova.rlhf_summary()

    @app.get("/rlhf/algorithms")
    async def rlhf_algorithms(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The RL modes and policy optimizers, and what this machine can do."""
        return nova.rlhf_algorithms()

    @app.post("/rlhf/estimate")
    async def estimate_rlhf(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate an RL configuration and price it; trains nothing."""
        raw = payload.get("config")
        cfg = raw if isinstance(raw, dict) else {}
        return nova.estimate_rlhf(cfg)

    @app.post("/rlhf/dry-run")
    async def dry_run_rlhf(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate, price, plan and simulate an RL run; starts nothing."""
        cfg = payload.get("config") if isinstance(payload.get("config"), dict) else None
        return nova.dry_run_rlhf(
            model=str(payload.get("model", "")),
            dataset_version=str(payload.get("dataset_version", "")),
            config=cfg,
            mode=str(payload.get("mode", "")),
            algorithm=str(payload.get("algorithm", "")),
        )

    @app.post("/rlhf/pipeline")
    async def rlhf_pipeline(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build and report the RLHF/RLAIF pipeline plan; starts nothing."""
        cfg = payload.get("config") if isinstance(payload.get("config"), dict) else None
        return nova.rlhf_pipeline(
            config=cfg,
            dataset_version=str(payload.get("dataset_version", "")),
        )

    @app.get("/rlhf/feedback")
    async def rlhf_feedback(
        status: str = "",  # empty means every status; "pending" is not a status
        feedback_type: str = "",
        trajectory_id: str = "",
        pending_only: bool = True,
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """List human feedback rows (status / type / trajectory filters)."""
        return nova.rlhf_feedback(
            status=status,
            feedback_type=feedback_type,
            trajectory_id=trajectory_id,
            pending_only=pending_only,
            limit=limit,
        )

    @app.post("/rlhf/feedback")
    async def submit_rlhf_feedback(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Submit human feedback for a trajectory/action (never deletes)."""
        return nova.submit_rlhf_feedback(payload)

    @app.post("/rlhf/feedback/{feedback_id}/decide")
    async def decide_rlhf_feedback(
        feedback_id: str, payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Settle a held feedback row: accept keeps it usable, reject does not."""
        result = nova.decide_rlhf_feedback(
            feedback_id,
            str(payload.get("decision") or ""),
            reviewer=str(payload.get("reviewer") or ""),
            reason=str(payload.get("reason") or ""),
        )
        if not result.get("ok"):
            reason = str(result.get("reason", "the decision was refused"))
            raise HTTPException(
                status_code=404 if reason.startswith("no feedback") else 422,
                detail=reason,
            )
        return result

    @app.post("/rlhf/rate")
    async def rate_rlhf_subject(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Ask an evaluator for a structured rating of observable facts."""
        criteria = payload.get("criteria")
        return nova.rate_rlhf_subject(
            payload.get("subject") or {},
            evaluator=str(payload.get("evaluator") or "auto"),
            criteria=(
                [str(item) for item in criteria]
                if isinstance(criteria, (list, tuple))
                else ()
            ),
            save=bool(payload.get("save", True)),
        )

    @app.get("/rlhf/ratings")
    async def rlhf_ratings(
        trajectory_id: str = "",
        evaluator_id: str = "",
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored AI ratings, newest first, with the source breakdown."""
        return nova.rlhf_ratings(
            trajectory_id=trajectory_id, evaluator_id=evaluator_id, limit=limit
        )

    @app.get("/rlhf/disagreements")
    async def rlhf_disagreements(
        detect: bool = False,
        kind: str = "",
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Recorded human-vs-AI disagreements, optionally detecting new ones."""
        return nova.rlhf_disagreements(detect=detect, kind=kind, limit=limit)

    @app.get("/rlhf/datasets")
    async def rlhf_datasets(
        mode: str = "",
        name: str = "",
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Reward dataset versions, newest first, optionally by mode or name."""
        return nova.rlhf_datasets(mode=mode, name=name, limit=limit)

    @app.post("/rlhf/datasets")
    async def create_rlhf_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build one immutable reward dataset version from what was recorded."""
        name = str(payload.get("name") or "").strip()
        mode = str(payload.get("mode") or "").strip()
        if not name or not mode:
            raise HTTPException(
                status_code=422, detail="name and mode are required."
            )
        rules = payload.get("rules")
        split = payload.get("split")
        tags = payload.get("tags")
        result = nova.create_rlhf_dataset(
            name,
            mode=mode,
            rules=rules if isinstance(rules, dict) else None,
            split=split if isinstance(split, dict) else None,
            version=str(payload.get("version") or ""),
            description=str(payload.get("description") or ""),
            tags=[str(tag) for tag in tags]
            if isinstance(tags, (list, tuple))
            else (),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422,
                detail=str(
                    result.get("reason", "the reward dataset could not be built")
                ),
            )
        return result

    @app.get("/rlhf/datasets/{dataset_version_id}/validate")
    async def validate_rlhf_dataset(dataset_version_id: str, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.validate_rlhf_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/rlhf/datasets/{dataset_version_id}/held")
    async def rlhf_held(dataset_version_id: str, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        result = nova.rlhf_held(dataset_version_id)
        if not result.get("ok", True):
            detail = str(result.get("reason") or "no such dataset")
            raise HTTPException(status_code=404, detail=detail)
        return result

    @app.get("/rlhf/datasets/{dataset_version_id}")
    async def rlhf_dataset(dataset_version_id: str, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        try:
            return nova.rlhf_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/rlhf/runs")
    async def rlhf_runs(
        mode: str = "",
        status: str = "",
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """RLHF/RLAIF runs, newest first, optionally filtered by mode or status."""
        return nova.rlhf_runs(mode=mode, status=status, limit=limit)

    @app.post("/rlhf/runs")
    async def create_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate an RL configuration, audit its rewards, and store it CREATED."""
        model = str(payload.get("model") or "").strip()
        dataset_version = str(
            payload.get("dataset_version") or payload.get("dataset_version_id") or ""
        ).strip()
        config = payload.get("config")
        if not dataset_version:
            raise HTTPException(
                status_code=422,
                detail="dataset_version is required (name@version).",
            )
        result = nova.create_rlhf_run(
            model,
            dataset_version,
            config=config if isinstance(config, dict) else None,
            name=str(payload.get("name") or ""),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=422,
                detail=str(result.get("reason", "the run could not be created")),
            )
        return result

    @app.post("/rlhf/runs/start")
    async def start_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Start an RL run in a worker thread (simulated/dry-run by default)."""
        result = await nova.start_rlhf_run(
            _required_field(payload),
            override=bool(payload.get("override", False)),
            confirm=bool(payload.get("confirm", False)),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be started")),
            )
        return result

    @app.post("/rlhf/runs/pause")
    async def pause_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Pause a running RL run at its next step boundary."""
        return _training_refused(nova.pause_rlhf_run(_required_field(payload)), "pause")

    @app.post("/rlhf/runs/cancel")
    async def cancel_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """End an RL run: a live one at its next step, a stored one now."""
        return _training_refused(
            nova.cancel_rlhf_run(_required_field(payload)), "cancellation"
        )

    @app.post("/rlhf/runs/resume")
    async def resume_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resume an interrupted RL run from its newest valid checkpoint."""
        result = await nova.resume_rlhf_run(
            _required_field(payload),
            checkpoint_id=str(payload.get("checkpoint_id") or ""),
        )
        if not result.get("ok"):
            raise HTTPException(
                status_code=409,
                detail=str(result.get("reason", "the run could not be resumed")),
            )
        return result

    @app.post("/rlhf/runs/re-estimate")
    async def estimate_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Re-price a stored RL run against the current machine reading."""
        return _training_refused(
            nova.estimate_rlhf_run(_required_field(payload)), "estimate", status_code=404
        )

    @app.post("/rlhf/runs/evaluate")
    async def evaluate_rlhf_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare base, SFT, preference and RL candidate on held-out data."""
        result = await nova.evaluate_rlhf_run(
            _required_field(payload),
            base=payload.get("base"),
            candidate=payload.get("candidate"),
            sft=payload.get("sft"),
            preference=payload.get("preference"),
            dataset_version=str(payload.get("dataset_version") or ""),
            split=str(payload.get("split") or "test"),
            tolerance=payload.get("tolerance"),
        )
        return _training_refused(
            result, "evaluation", status_code=404 if _is_missing(result) else 409
        )

    @app.post("/rlhf/compare")
    async def compare_rlhf_models(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare up to four models on a reward dataset, without needing a run."""
        dataset_version = str(
            payload.get("dataset_version") or payload.get("dataset_version_id") or ""
        ).strip()
        base = payload.get("base")
        candidate = payload.get("candidate")
        if not dataset_version or base is None or candidate is None:
            raise HTTPException(
                status_code=422,
                detail="dataset_version, base and candidate are required.",
            )
        return nova.compare_rlhf_models(
            dataset_version,
            base=base,
            candidate=candidate,
            sft=payload.get("sft"),
            preference=payload.get("preference"),
            split=str(payload.get("split") or "test"),
            tolerance=payload.get("tolerance"),
            run_id=str(payload.get("run_id") or ""),
        )

    @app.get("/rlhf/runs/{run_id}/checkpoints")
    async def rlhf_checkpoints(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """A run's checkpoints with their validity and loadability."""
        result = nova.rlhf_checkpoints(run_id)
        if not result.get("ok", True):
            raise HTTPException(status_code=404, detail=str(result.get("reason") or "no such run"))
        return result

    @app.get("/rlhf/runs/{run_id}")
    async def rlhf_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One RL run: mode, algorithm, config, progress and checkpoints."""
        try:
            return nova.rlhf_run(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/rlhf/evaluations")
    async def rlhf_evaluations(
        limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Stored RL comparisons with their readings and regression checks."""
        return nova.rlhf_evaluations(limit=limit)

    @app.get("/rlhf/models")
    async def rlhf_models(
        status: str = "",
        mode: str = "",
        limit: int = 50,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Registered RL models — the same registry, filtered by mode."""
        return nova.rlhf_models(status=status, mode=mode, limit=limit)

    @app.get("/rlhf/models/{model_id}")
    async def rlhf_model(
        model_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One registered model, with the RL mode that produced it."""
        try:
            return nova.rlhf_model(model_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # ── Phase 19: RLVR + critique-based learning ────────────────────────────
    # Same discipline as /rlhf: reads do not start anything, a refused action
    # is its own status, a missing thing is a 404, and real runs need explicit
    # confirmation and an unsafe override. RLVR is OFF by default, never loads
    # a model, and a verifier can be disabled but never edited into passing.

    @app.get("/rlvr/status")
    async def rlvr_status(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """RLVR state: verifiers, critiques, corrections, datasets, runs."""
        return nova.rlvr_status()

    @app.get("/rlvr/summary")
    async def rlvr_summary(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """The same, plus the newest critiques, corrections and datasets."""
        return nova.rlvr_summary()

    @app.get("/rlvr/verifiers")
    async def rlvr_verifiers(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Registered verifiers, their categories, versions and integrity state."""
        return nova.rlvr_verifiers()

    @app.post("/rlvr/verifiers/disable")
    async def disable_rlvr_verifier(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Stop a verifier supporting rewards. Disabling is the only "edit"."""
        result = nova.disable_rlvr_verifier(
            str(payload.get("verifier_id") or ""),
            reason=str(payload.get("reason") or ""),
        )
        if not result.get("ok"):
            raise HTTPException(status_code=404, detail=str(result.get("reason")))
        return result

    @app.post("/rlvr/verifiers/enable")
    async def enable_rlvr_verifier(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Let a previously disabled verifier support rewards again."""
        result = nova.enable_rlvr_verifier(str(payload.get("verifier_id") or ""))
        if not result.get("ok"):
            raise HTTPException(status_code=404, detail=str(result.get("reason")))
        return result

    @app.post("/rlvr/verify")
    async def verify_rlvr(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Verify checkable questions; each expectation is frozen first."""
        return nova.verify_rlvr(payload)

    @app.post("/rlvr/reward")
    async def rlvr_reward(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Turn verifications into a reward, with its integrity audit."""
        return nova.rlvr_reward(payload)

    @app.post("/rlvr/critiques")
    async def record_rlvr_critiques(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Generate structured critiques from recorded evidence and store them."""
        return nova.record_rlvr_critiques(payload)

    @app.get("/rlvr/critiques")
    async def rlvr_critiques(
        trajectory_id: str = "",
        category: str = "",
        severity: str = "",
        source: str = "",
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Stored critiques, newest first, filterable by what failed and how badly."""
        return nova.rlvr_critiques(
            trajectory_id=trajectory_id,
            category=category,
            severity=severity,
            source=source,
            limit=limit,
        )

    @app.get("/rlvr/corrections")
    async def rlvr_corrections(
        status: str = "",
        pending_only: bool = False,
        limit: int = 100,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Corrected examples and their verdicts; held ones are reviewable."""
        return nova.rlvr_corrections(status=status, limit=limit, pending_only=pending_only)

    @app.post("/rlvr/corrections")
    async def propose_rlvr_corrections(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Propose corrections for stored critiques; unverified ones are held."""
        return nova.propose_rlvr_corrections(payload)

    @app.get("/rlvr/datasets")
    async def rlvr_critique_datasets(
        name: str = "", limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Critique dataset versions, newest first, filtered by name."""
        return nova.rlvr_critique_datasets(name=name, limit=limit)

    @app.post("/rlvr/datasets")
    async def create_rlvr_critique_dataset(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Build a critique dataset version; it is immutable once stored."""
        return nova.create_rlvr_critique_dataset(payload)

    @app.get("/rlvr/datasets/{dataset_version_id}/validate")
    async def validate_rlvr_critique_dataset(
        dataset_version_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Whether a critique dataset can train anything, and what is missing."""
        try:
            return nova.validate_rlvr_critique_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/rlvr/datasets/{dataset_version_id}/held")
    async def rlvr_held(
        dataset_version_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Corrections a dataset held back, so a person can settle them."""
        return nova.rlvr_held(dataset_version_id)

    @app.get("/rlvr/datasets/{dataset_version_id}/pairs")
    async def rlvr_preference_pairs(
        dataset_version_id: str,
        verified_only: bool = True,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """The Phase 17 preference pairs a critique dataset yields."""
        try:
            return nova.rlvr_preference_pairs(
                dataset_version_id, verified_only=verified_only
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/rlvr/datasets/{dataset_version_id}")
    async def rlvr_critique_dataset(
        dataset_version_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One critique dataset version with its splits and statistics."""
        try:
            return nova.rlvr_critique_dataset(dataset_version_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/rlvr/estimate")
    async def estimate_rlvr(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Validate an RLVR configuration and price it; trains nothing."""
        raw = payload.get("config")
        cfg = raw if isinstance(raw, dict) else {}
        return nova.estimate_rlvr(cfg)

    @app.post("/rlvr/pipeline")
    async def rlvr_pipeline(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """The ten-stage RLVR plan for this configuration and task set."""
        cfg = payload.get("config") if isinstance(payload.get("config"), dict) else None
        tasks = payload.get("tasks")
        return nova.rlvr_pipeline(
            cfg,
            tasks=[dict(item) for item in tasks if isinstance(item, dict)]
            if isinstance(tasks, (list, tuple))
            else (),
            dataset_version=str(payload.get("dataset_version", "")),
        )

    @app.post("/rlvr/dry-run")
    async def dry_run_rlvr(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Walk all ten stages on deterministic inputs; starts nothing."""
        cfg = payload.get("config") if isinstance(payload.get("config"), dict) else None
        tasks = payload.get("tasks")
        labels = payload.get("labels")
        return nova.dry_run_rlvr(
            cfg,
            tasks=[dict(item) for item in tasks if isinstance(item, dict)]
            if isinstance(tasks, (list, tuple))
            else (),
            dataset_version=str(payload.get("dataset_version", "")),
            labels={
                str(key): str(value) for key, value in labels.items()
            }
            if isinstance(labels, dict)
            else None,
        )

    @app.get("/rlvr/runs")
    async def rlvr_runs(
        status: str = "", limit: int = 50, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """RLVR runs, newest first, filtered by status."""
        return nova.rlvr_runs(status=status, limit=limit)

    @app.post("/rlvr/runs")
    async def create_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Create an RLVR run from a critique dataset (never starts it)."""
        result = nova.create_rlvr_run(
            str(payload.get("model") or ""),
            str(payload.get("dataset_version") or ""),
            config=payload.get("config") if isinstance(payload.get("config"), dict) else None,
            name=str(payload.get("name") or ""),
        )
        if not result.get("ok"):
            raise HTTPException(status_code=422, detail=str(result.get("reason")))
        return result

    @app.post("/rlvr/runs/start")
    async def start_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Start an RLVR run; unsafe estimates and unconfirmed real runs refused."""
        return await nova.start_rlvr_run(
            str(payload.get("run_id") or ""),
            override=bool(payload.get("override")),
            confirm=bool(payload.get("confirm")),
        )

    @app.post("/rlvr/runs/pause")
    async def pause_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Pause a running RLVR run at the next step boundary."""
        return nova.pause_rlvr_run(str(payload.get("run_id") or ""))

    @app.post("/rlvr/runs/cancel")
    async def cancel_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Cancel an RLVR run; its checkpoints are kept."""
        return nova.cancel_rlvr_run(str(payload.get("run_id") or ""))

    @app.post("/rlvr/runs/resume")
    async def resume_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Resume an interrupted RLVR run from its newest valid checkpoint."""
        return await nova.resume_rlvr_run(
            str(payload.get("run_id") or ""),
            checkpoint_id=str(payload.get("checkpoint_id") or ""),
        )

    @app.post("/rlvr/runs/re-estimate")
    async def estimate_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Re-estimate a run's resources against the current machine reading."""
        return nova.estimate_rlvr_run(str(payload.get("run_id") or ""))

    @app.post("/rlvr/runs/evaluate")
    async def evaluate_rlvr_run(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Compare base, SFT and preference models against the RLVR candidate."""
        return await nova.evaluate_rlvr_run(
            str(payload.get("run_id") or ""),
            base=payload.get("base"),
            candidate=payload.get("candidate"),
            sft=payload.get("sft"),
            preference=payload.get("preference"),
            dataset_version=str(payload.get("dataset_version") or ""),
            split=str(payload.get("split") or "test"),
            tolerance=payload.get("tolerance")
            if isinstance(payload.get("tolerance"), (int, float))
            else None,
        )

    @app.post("/rlvr/evaluate")
    async def rlvr_evaluation(
        payload: dict[str, Any], _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """Verifier-side metrics against labels recorded before the call."""
        def rows(key: str) -> list[dict[str, Any]]:
            value = payload.get(key)
            if not isinstance(value, (list, tuple)):
                return []
            return [dict(item) for item in value if isinstance(item, dict)]

        labels = payload.get("labels")
        categories = payload.get("expected_categories")
        return nova.rlvr_evaluation(
            verifications=rows("verifications"),
            labels={str(key): str(value) for key, value in labels.items()}
            if isinstance(labels, dict)
            else None,
            critiques=rows("critiques"),
            expected_categories={
                str(key): str(value) for key, value in categories.items()
            }
            if isinstance(categories, dict)
            else None,
            integrity=rows("integrity"),
            dataset_version=str(payload.get("dataset_version") or ""),
            run_id=str(payload.get("run_id") or ""),
        )

    @app.get("/rlvr/runs/{run_id}/checkpoints")
    async def rlvr_checkpoints(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """An RLVR run's checkpoints with their validity and loadability."""
        return nova.rlvr_checkpoints(run_id)

    @app.get("/rlvr/runs/{run_id}")
    async def rlvr_run(
        run_id: str, _principal: str = Depends(require_auth)
    ) -> dict[str, Any]:
        """One RLVR run: configuration, metrics, verifier snapshot."""
        try:
            return nova.rlvr_run(run_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/brain/decide")
    async def brain_decide(payload: BrainDecideRequest, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Trace an utterance through the routing gates with a rung preview.

        The routing explorer in the web UI posts here while the server is up:
        the response carries the landing intent plus the full gate trace and a
        small preview of what the user would actually see (scratch answer text,
        research headline, or plan outline). The UI's embedded mirror is only a
        fallback for when this server is unreachable.
        """
        routed = nova.brain.route_utterance(payload.text)
        # The trace is the contract; a preview failure must never break it.
        try:
            routed["preview"] = _routing_preview(nova, payload.text, routed["intent"])
        except Exception as exc:
            routed["preview"] = {"kind": "info", "text": f"Preview unavailable: {type(exc).__name__}"}
        return routed

    @app.get("/explore/trending")
    async def explore_trending(
        count: int = 6,
        exclude: str = "",
        refresh: bool = False,
        _principal: str = Depends(require_auth),
    ) -> dict[str, Any]:
        """Current daily research topics from live top-story news.

        The pool refetches at most every 30 minutes and is invalidated by day;
        the visible window rotates hourly, so the Explore panel offers a
        different slice of what's happening in the world each visit — never a
        hardcoded list. ``exclude`` (comma-separated) lets the UI hide topics
        already shown elsewhere on the page.

        ``refresh=true`` is the panel's Refresh control: it bypasses the 30-min
        TTL so a reader can pull today's headlines on demand instead of only
        seeing new ones after a relaunch. A refresh with the network down keeps
        the pool it already had (see TrendingTopicsProvider.refresh).
        """
        bounded = max(1, min(count, 12))
        if refresh:
            trending.refresh()
        excluded = tuple(part.strip() for part in exclude.split(",") if part.strip())
        return trending.topics(count=bounded, exclude=excluded)

    @app.post("/explore")
    async def explore(payload: ExploreRequest_, _principal: str = Depends(require_auth)) -> dict[str, Any]:
        last_topic = payload.last_topic or None
        prior_topics = tuple(payload.prior_topics)
        if last_topic and not prior_topics:
            prior_topics = (last_topic,)
        report = await nova.explore.research(
            ExploreRequest(
                topic=payload.topic,
                depth=payload.depth,
                include_videos=payload.include_videos,
                max_sources=payload.max_sources,
                max_videos=payload.max_videos,
                prior_topics=prior_topics,
                # Run-scoped correlation: the client's id comes back on every
                # explore.progress frame so concurrent researches interleave
                # cleanly in the UI. Blank → the request mints its own.
                id=str(getattr(payload, "correlation_id", "") or "") or uuid4().hex,
            )
        )
        # The service announces explore.completed on the bus for live tabs; the
        # journal record happens here where the request (and its topic) lives.
        nova.activity.record("research", "Research complete", payload.topic)
        return report.to_dict()

    @app.get("/activity")
    async def activity(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        """Recent completed actions, newest first — seeds the web timeline."""
        return {"activity": nova.activity.recent()}

    @app.get("/events/stream")
    async def events_stream(
        request: Request,
        token: str | None = None,
        authorization: str | None = Header(default=None),
    ) -> Any:
        """Single live activity channel: relay the application EventBus as SSE.

        The web UI keeps ONE EventSource open here and receives every bus event
        (explore.progress research steps, command.progress action lines, ...)
        while an operation is running. Browser EventSource cannot set an
        Authorization header, so when token auth is enabled the token is accepted
        as a query parameter (`?token=`) as well as via the header for non-browser
        clients.
        """
        import asyncio

        from fastapi.responses import StreamingResponse

        result = authenticator.authenticate(authorization)
        if not result.authenticated and token:
            result = authenticator.authenticate(f"Bearer {token}")
        if not result.authenticated and local_sessions.validate(
            request.cookies.get(LOCAL_SESSION_COOKIE)
        ):
            result = AuthenticationResult(True, principal="local-session")
        if not result.authenticated:
            raise HTTPException(status_code=401, detail=result.reason)

        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=256)

        async def forward(event: Event) -> None:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass  # slow client: drop the event rather than stall the bus

        async def stream() -> Any:
            await nova.event_bus.subscribe("*", forward)
            try:
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    except TimeoutError:
                        yield ": keep-alive\n\n"  # comment frame; ignored by EventSource
                        continue
                    yield sse_frame(event)
            finally:
                await nova.event_bus.unsubscribe("*", forward)

        return StreamingResponse(stream(), media_type="text/event-stream", headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        })

    @app.get("/plugins")
    async def plugins(_principal: str = Depends(require_auth)) -> dict[str, Any]:
        return {"plugins": [], "marketplace_enabled": False}

    @app.websocket("/ws/events")
    async def events(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_json({"type": "connected", "service": "novacontrol"})
        try:
            while True:
                message = await websocket.receive_json()
                if message.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                else:
                    await websocket.send_json({"type": "echo", "payload": message})
        except WebSocketDisconnect:
            return

    logging.getLogger(__name__).info(
        "create_app ready in %.2fs", time.perf_counter() - _create_started
    )
    return app


# Module-level app for uvicorn: novacontrol.api.app:app
app = create_app()
