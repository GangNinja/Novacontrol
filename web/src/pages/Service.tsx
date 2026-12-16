import { useState } from "react";
import {
  AlarmClock,
  CalendarClock,
  KeyRound,
  Power,
  RefreshCw,
  ScrollText,
  Server,
  ShieldCheck,
  Square,
} from "lucide-react";
import { apiPost, LOCAL_ADMIN_PROXY } from "../api";
import { useApi, useDocumentTitle } from "../hooks";
import { dateTime, timeAgo, title } from "../lib";
import {
  Badge,
  Banner,
  Button,
  Card,
  CardHeader,
  ConfirmDialog,
  ErrorBlock,
  Field,
  KeyValue,
  LoadingBlock,
  Metric,
  PageHeader,
  StatusBadge,
  TextInput,
  useToast,
} from "../components/ui";

type Row = Record<string, any>;

const CONTROL_PATHS = {
  start: "/market/service/start",
  stop: "/market/service/stop",
  restart: "/market/service/restart",
} as const;

export function ServicePage() {
  useDocumentTitle("Service");
  const toast = useToast();
  const [operatorToken, setOperatorToken] = useState("");
  const [busy, setBusy] = useState("");
  const [confirmStop, setConfirmStop] = useState(false);
  const [showLogs, setShowLogs] = useState(false);
  const status = useApi<any>("/market/service/status", {
    refreshMs: 10_000,
    operatorToken,
  });
  const logs = useApi<any>(showLogs ? "/market/service/logs?lines=200" : null, {
    refreshMs: 0,
    operatorToken,
  });
  const data = status.data || {};
  const service = data.service || {};
  const autostart = data.autostart || {};
  const exchanges: Row[] = data.exchanges || [];
  const events: Row[] = data.events || [];
  const errors: Row[] = data.recent_errors || [];
  const nextOperation = data.next_operation || {};
  const preparation: Record<string, Row> = data.preparation || {};
  const grants = data.authorization?.grants || {};
  const nextSession = exchanges
    .map((row) => String(row.market?.next_session_open || ""))
    .filter(Boolean)
    .sort()[0];
  const effective = String(service.effective_status || "unknown");
  const running = effective === "running";
  const configured = Boolean(data.configured);
  const leaseRows = exchanges.map((row) => row.runtime?.lease || {});
  // Zero reported or zero valid leases is not a healthy lease set.  The old
  // check returned true for an empty array and for an array of empty lease
  // objects, so it printed "Consistent" while the autonomy lease was expired.
  const leaseReported = leaseRows.some((lease) => Object.keys(lease).length > 0);
  const validLeaseCount = leaseRows.filter((lease) => lease.valid).length;
  const leaseHealthy =
    leaseReported &&
    validLeaseCount > 0 &&
    leaseRows.every((lease) => lease.valid || !lease.held);

  const control = async (action: keyof typeof CONTROL_PATHS) => {
    setBusy(action);
    try {
      const result = await apiPost(
        CONTROL_PATHS[action],
        { reason: `operator ${action} from the Service page` },
        undefined,
        { operatorToken, timeoutMs: 60_000 },
      );
      toast.push(
        result?.already_running || result?.already_stopped
          ? `Service was already ${action === "start" ? "running" : "stopped"}.`
          : `Service ${action} completed.`,
        "success",
      );
      status.refresh();
    } catch (error: any) {
      toast.push(error?.detail?.message || error?.detail || `Service ${action} was refused.`, "error");
    } finally {
      setBusy("");
      setConfirmStop(false);
    }
  };

  const autostartControl = async (enabled: boolean) => {
    setBusy(enabled ? "enable" : "disable");
    try {
      await apiPost("/market/service/autostart", { enabled }, undefined, {
        operatorToken,
        timeoutMs: 30_000,
      });
      toast.push(`Automatic startup ${enabled ? "enabled" : "disabled"}.`, "success");
      status.refresh();
    } catch (error: any) {
      toast.push(error?.detail?.message || error?.detail || "The startup trigger was refused.", "error");
    } finally {
      setBusy("");
    }
  };

  const revoke = async (authorizationId: string) => {
    setBusy(`revoke-${authorizationId}`);
    try {
      await apiPost(
        "/market/service/authorization/revoke",
        { authorization_id: authorizationId, reason: "operator revoked from the Service page" },
        undefined,
        { operatorToken },
      );
      toast.push("Authorization revoked. The next tick must refuse activation.", "success");
      status.refresh();
    } catch (error: any) {
      toast.push(error?.detail?.message || error?.detail || "Revocation failed.", "error");
    } finally {
      setBusy("");
    }
  };

  const toggleLogs = () => setShowLogs((value) => !value);

  return (
    <div className="page">
      <PageHeader
        eyebrow="System / Service"
        title={<>The host that <em>owns the day.</em></>}
        description="One persistent, paper-only orchestration process. It classifies each exchange, runs readiness, activates only authorized sessions, supervises them, stops at the close, reconciles, ingests official data and prepares the next session. The UI reads persisted state and never reports RUNNING because a configuration exists."
        meta={
          <>
            <span className="meta-item"><ShieldCheck size={13} /> Paper only</span>
            <span className="meta-item"><Server size={13} /> {title(effective)}</span>
            <span className="meta-item"><AlarmClock size={13} /> {autostart.enabled ? "Autostart on" : "Autostart off"}</span>
          </>
        }
        actions={<Button variant="ghost" icon={<RefreshCw size={14} />} onClick={status.refresh}>Refresh</Button>}
      />

      {status.error && <ErrorBlock message={status.error.detail} onRetry={status.refresh} />}
      {status.loading && !status.data && <LoadingBlock label="Reading persisted service state" />}

      {!configured && (
        <Banner tone="warn" title="The host is not configured">
          {data.reason || "No host configuration exists."} The service is not installed and cannot start from the UI until the operator creates its configuration.
          <code>python -m novacontrol.novamarket.host init --store XNSE=... --store XBOM=...</code>
        </Banner>
      )}

      {configured && !running && (
        <Banner tone="warn" title="The persistent host is not running">
          Service state is <code>{effective}</code>. Starting it here starts the same locked process the operating system starts at logon; a second instance is refused by the host lock.
        </Banner>
      )}
      {effective === "unresponsive" && (
        <Banner tone="bad" title="The host process is not heartbeating">
          A process holds the service lock but has not refreshed its heartbeat. Stop it safely, inspect the log, then start it again. No trading decisions are assumed.
        </Banner>
      )}
      {errors.length > 0 && (
        <Banner tone="bad" title={`Recent service errors (${errors.length})`}>
          {errors[0]?.detail?.error || errors[0]?.detail?.reason || "Inspect the lifecycle journal below."}
        </Banner>
      )}

      <div className="metric-grid metric-grid-four">
        <Metric label="Service" value={<StatusBadge value={effective} />} help={service.last_successful_start ? `Last start ${timeAgo(service.last_successful_start)}` : "No successful start"} tone={running ? "good" : effective === "unresponsive" ? "bad" : "warn"} icon={<Server size={16} />} />
        <Metric label="Autostart" value={autostart.enabled ? "Enabled" : "Disabled"} help={autostart.mechanism || "Native supervisor not installed"} tone={autostart.enabled ? "good" : "neutral"} icon={<Power size={16} />} />
        <Metric label="Next session" value={nextSession ? dateTime(nextSession) : "—"} help={nextOperation.action ? `Next operation: ${title(nextOperation.action)}${nextOperation.at ? ` · ${dateTime(nextOperation.at)}` : ""}` : "No scheduled session recorded"} tone="neutral" icon={<CalendarClock size={16} />} />
        <Metric label="Leases" value={!leaseReported ? "Not reported" : leaseHealthy ? "Consistent" : "Attention"} help={!leaseReported ? "No exchange lease was read" : `${validLeaseCount} valid of ${leaseRows.length}`} tone={!leaseReported ? "neutral" : leaseHealthy ? "good" : "warn"} icon={<KeyRound size={16} />} />
      </div>

      <div className="dashboard-grid">
        <Card>
          <CardHeader
            title="Operator permission"
            subtitle="Separate from the ordinary API bearer token"
            action={<Badge tone={operatorToken || LOCAL_ADMIN_PROXY ? "good" : "neutral"}>{operatorToken || LOCAL_ADMIN_PROXY ? "Presented" : "Not presented"}</Badge>}
          />
          <div className="settings-fields">
            <Field label="Autonomy operator token" hint={LOCAL_ADMIN_PROXY ? "The local admin proxy already authorizes this session; no token is needed here." : "Sent as X-Autonomy-Operator-Token. Held in memory for this page only."}>
              <TextInput type="password" value={operatorToken} onChange={(event) => setOperatorToken(event.target.value)} placeholder={LOCAL_ADMIN_PROXY ? "Local admin session active" : "Paste the dedicated operator token"} autoComplete="off" />
            </Field>
            <div className="row-actions">
              <Button size="sm" variant="ghost" onClick={() => setOperatorToken("")} disabled={!operatorToken}>Forget token</Button>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader title="Service controls" subtitle="Server-enforced; visibility is not authorization" />
          <div className="row-actions">
            <Button size="sm" icon={<Power size={14} />} onClick={() => control("start")} disabled={running || busy === "start"} loading={busy === "start"}>Start</Button>
            <Button size="sm" variant="ghost" icon={<RefreshCw size={14} />} onClick={() => control("restart")} disabled={!running || busy === "restart"} loading={busy === "restart"}>Restart</Button>
            <Button size="sm" variant="danger" icon={<Square size={14} />} onClick={() => setConfirmStop(true)} disabled={!running}>Stop safely</Button>
          </div>
          <div className="row-actions" style={{ marginTop: 10 }}>
            <Button size="sm" variant="ghost" onClick={() => autostartControl(!autostart.enabled)} disabled={!configured || busy === "enable" || busy === "disable"} loading={busy === "enable" || busy === "disable"}>
              {autostart.enabled ? "Disable automatic startup" : "Enable automatic startup"}
            </Button>
            <Button size="sm" variant="ghost" icon={<ScrollText size={14} />} onClick={toggleLogs}>{showLogs ? "Hide log" : "View log"}</Button>
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Exchange session state" subtitle="NSE and BSE are classified and operated independently" />
        <div className="rail-list">
          {exchanges.length === 0 && <p className="muted">No exchange status is available.</p>}
          {exchanges.map((row) => {
            const day = row.day || {};
            const runtime = row.runtime || {};
            const authorization = row.authorization || {};
            const pipeline = row.pipeline || {};
            const cycle = pipeline.monitoring?.last_cycle || null;
            const decision = pipeline.decision?.last_run || null;
            // The host pipeline predates the AT-03 freshness fields.  Do not
            // render an old completed run as current success: apply the same
            // 3,600-second rule the decision pipeline uses.
            const decisionAgeMs = decision?.finished_at
              ? Date.now() - Date.parse(String(decision.finished_at))
              : Number.POSITIVE_INFINITY;
            const decisionStale =
              decision?.status === "completed" &&
              (!Number.isFinite(decisionAgeMs) || decisionAgeMs > 3_600_000);
            const cycleAgeMs = cycle?.finished_at
              ? Date.now() - Date.parse(String(cycle.finished_at))
              : Number.POSITIVE_INFINITY;
            const cycleStale =
              cycle?.status === "completed" &&
              (!Number.isFinite(cycleAgeMs) || cycleAgeMs > 3_600_000);
            const executionCounts = (pipeline.execution?.counts || {}) as Record<string, number>;
            const executionTotal = Object.values(executionCounts).reduce(
              (total, value) => total + Number(value || 0),
              0,
            );
            return (
              <div className="rail-row" key={row.exchange}>
                <div className="rail-main">
                  <strong>{row.exchange}</strong>
                  <span className="muted">{title(day.lifecycle || row.plan?.lifecycle || "idle")} · {title(day.state || row.plan?.state || "unknown")}</span>
                  <span className="muted">{row.plan?.reason || day.market_reason || ""}</span>
                </div>
                <div className="rail-meta">
                  <Badge tone={authorization.allowed ? "good" : "warn"}>{authorization.code || "no authorization"}</Badge>
                  <Badge tone={runtime.lease?.valid ? "good" : "neutral"}>{runtime.lease?.valid ? "lease valid" : "no lease"}</Badge>
                  <Badge tone={cycleStale ? "warn" : cycle?.status === "completed" ? "good" : cycle?.status === "failed" ? "bad" : "neutral"}>{cycle ? `cycle ${cycleStale ? "stale" : cycle.status}` : "no cycle"}</Badge>
                  <Badge tone={decisionStale ? "warn" : decision?.status === "completed" ? "good" : decision?.status === "failed" ? "bad" : "neutral"}>{decision ? `decision ${decisionStale ? "not current" : decision.status}` : "no decision"}</Badge>
                  {decision?.finished_at && <span className="muted">{`last decision ${timeAgo(decision.finished_at)}`}</span>}
                  <span className="muted">{`orders ${executionTotal}`}</span>
                  <span className="muted">{day.next_action_at ? `next ${timeAgo(day.next_action_at)}` : "no next action"}</span>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Autonomous preparation"
          subtitle="Automated evidence from the persistent host; this is not operator approval"
          action={<Badge tone="accent">automated</Badge>}
        />
        <div className="rail-list">
          {Object.keys(preparation).length === 0 && (
            <p className="muted">No pre-market preparation evidence has been recorded for the current sessions.</p>
          )}
          {Object.entries(preparation).map(([exchange, raw]) => {
            const prep = raw || {};
            const reasons: string[] = prep.reasons || [];
            const readiness = prep.readiness || {};
            const counts = readiness.counts || {};
            const refresh = prep.refresh || {};
            const proposals = prep.proposals || {};
            const proposalRows = proposals.proposals || [];
            const evaluated = proposals.evaluated || [];
            const source = (refresh.source_timestamps || [])[0] || {};
            const verdict = String(prep.verdict || "UNKNOWN");
            const tone =
              verdict === "READY"
                ? "good"
                : verdict === "READY_WITH_WARNINGS"
                  ? "warn"
                  : verdict === "WAITING_FOR_DATA"
                    ? "warn"
                    : verdict === "MARKET_CLOSED"
                      ? "neutral"
                      : "bad";
            return (
              <div className="rail-row" key={exchange}>
                <div className="rail-main">
                  <strong>{exchange} · <Badge tone={tone}>{title(verdict)}</Badge></strong>
                  <span className="muted">
                    {prep.generated_at ? `Prepared ${dateTime(prep.generated_at)}` : "Preparation time not recorded"}
                    {" · automated result, not an operator approval"}
                  </span>
                  {reasons.slice(0, 4).map((reason) => (
                    <span className="muted" key={reason}>{reason}</span>
                  ))}
                  {reasons.length > 4 && <span className="muted">+{reasons.length - 4} more blockers or warnings</span>}
                </div>
                <div className="rail-meta">
                  <Badge tone={prep.retryable ? "warn" : "neutral"}>{prep.retryable ? "retry scheduled" : "no automatic retry"}</Badge>
                  <span className="muted">{`readiness ${counts.pass ?? 0} pass · ${counts.warn ?? 0} warn · ${counts.blocking ?? 0} block`}</span>
                  <span className="muted">{`data ${refresh.available ?? 0}/${refresh.requested ?? 0} usable · ${refresh.skipped ?? 0} skipped · ${refresh.fixtures ?? 0} fixtures`}</span>
                  <span className="muted">{`strategies ${evaluated.length} evaluated · ${proposalRows.length} proposals · ${proposals.awaiting_operator ?? 0} awaiting review`}</span>
                  <span className="muted">{`orders submitted by preparation: ${proposals.orders_submitted ?? 0}`}</span>
                  {prep.window_status && (
                    <Badge tone={prep.window_status === "late" ? "warn" : prep.window_status === "missed" ? "bad" : "good"}>
                      {prep.window_status === "late"
                        ? `late by ${Math.round(Number(prep.lateness_seconds || 0) / 60)} min`
                        : prep.window_status === "on_time"
                          ? "on time"
                          : title(String(prep.window_status))}
                    </Badge>
                  )}
                  {prep.recovery_reason && <span className="muted">{`recovery: ${prep.recovery_reason}`}</span>}
                  <span className="muted">{source.observed_at ? `source ${timeAgo(source.observed_at)}` : "no source timestamp"} · {source.retrieved_at ? `ingested ${timeAgo(source.retrieved_at)}` : "no ingestion timestamp"}</span>
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <div className="dashboard-grid">
        <Card>
          <CardHeader title="Authorization" subtitle="Recurring, scoped, revocable; never created by the service" />
          {Object.entries(grants).flatMap(([exchange, rows]) =>
            (rows as Row[]).slice(0, 3).map((grant) => (
              <div className="rail-row" key={`${exchange}-${grant.authorization_id}`}>
                <div className="rail-main">
                  <strong>{exchange} · {grant.authorization_id}</strong>
                  <span className="muted">by {grant.granted_by || "unknown"} · {grant.reason || "no reason recorded"}</span>
                  <span className="muted">expires {grant.expires_at ? dateTime(grant.expires_at) : "never"}{grant.revoked_at ? ` · revoked ${dateTime(grant.revoked_at)}` : ""}</span>
                </div>
                <div className="rail-meta">
                  <Badge tone={grant.revoked_at ? "bad" : grant.active ? "good" : "warn"}>{grant.revoked_at ? "revoked" : grant.active ? "active" : "inactive"}</Badge>
                  <Button size="sm" variant="ghost" onClick={() => revoke(String(grant.authorization_id))} disabled={Boolean(grant.revoked_at) || busy === `revoke-${grant.authorization_id}`} loading={busy === `revoke-${grant.authorization_id}`}>Revoke</Button>
                </div>
              </div>
            )),
          )}
          {Object.values(grants).every((rows) => (rows as Row[]).length === 0) && (
            <p className="muted">No authorization is stored. Activation will fail closed until the operator grants the recurring paper-only scope once.</p>
          )}
        </Card>

        <Card>
          <CardHeader title="Close and data" subtitle="Last reconciliation and official-ingest attempt" />
          <dl className="key-values">
            <KeyValue label="Last cycle">{service.last_cycle_at ? dateTime(service.last_cycle_at) : "—"}</KeyValue>
            <KeyValue label="Last stop">{service.last_stop_at ? dateTime(service.last_stop_at) : "—"}</KeyValue>
            <KeyValue label="Recovery">{service.recovered_at ? `${dateTime(service.recovered_at)} (${service.recovery_count})` : "none"}</KeyValue>
            <KeyValue label="Reconciliation">{(data.reconciliation || [])[0]?.occurred_at ? dateTime((data.reconciliation || [])[0].occurred_at) : "—"}</KeyValue>
            <KeyValue label="Official ingestion">{(data.ingestion || [])[0]?.outcome ? title((data.ingestion || [])[0].outcome) : "—"}</KeyValue>
            <KeyValue label="Last error">{service.last_error || "none"}</KeyValue>
          </dl>
        </Card>
      </div>

      {showLogs && (
        <Card>
          <CardHeader title="Lifecycle log" subtitle={logs.data?.path || "Persisted JSON lines"} action={<Button size="sm" variant="ghost" onClick={logs.refresh}>Reload</Button>} />
          {logs.error && <ErrorBlock message={logs.error.detail} onRetry={logs.refresh} />}
          {logs.loading && <LoadingBlock label="Reading log tail" />}
          <pre className="code-block">{(logs.data?.lines || []).join("\n") || "No log lines yet."}</pre>
        </Card>
      )}

      <Card>
        <CardHeader title="Lifecycle journal" subtitle="Append-only host events; trading events remain in the exchange stores" />
        <div className="rail-list">
          {events.slice(0, 15).map((event) => (
            <div className="rail-row" key={event.event_id}>
              <div className="rail-main">
                <strong>{event.kind}</strong>
                <span className="muted">{event.exchange || "service"} · {dateTime(event.at)}</span>
              </div>
              <div className="rail-meta"><span className="muted">{event.detail?.reason || event.detail?.error || ""}</span></div>
            </div>
          ))}
          {events.length === 0 && <p className="muted">No lifecycle events have been recorded.</p>}
        </div>
      </Card>

      <ConfirmDialog
        open={confirmStop}
        title="Stop the persistent host?"
        description="The host stops new decisions, releases its AT-01 leases and exits. It does not cancel or reverse any accepted NM-10 paper order, and automatic startup remains configured."
        confirmLabel="Stop safely"
        tone="danger"
        busy={busy === "stop"}
        onConfirm={() => control("stop")}
        onClose={() => setConfirmStop(false)}
      />
    </div>
  );
}
