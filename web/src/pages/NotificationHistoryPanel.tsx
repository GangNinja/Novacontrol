import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, BellRing, CheckCheck, ChevronDown, RefreshCw } from "lucide-react";
import { apiGet, apiPost } from "../api";
import { Badge, Button, Card, CardHeader, ErrorBlock, LoadingBlock } from "../components/ui";
import { timeAgo } from "../lib";

type NotificationItem = {
  notification_id: string;
  key: string;
  title: string;
  message: string;
  category: string;
  channel: string;
  status: string;
  attempts: number;
  retry_count?: number;
  created_at: string;
  last_attempt_at?: string;
  read_at?: string;
  error?: string;
};

type HistoryResponse = {
  notifications: NotificationItem[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
  unread: number;
};

type Preferences = {
  channels: Record<string, boolean>;
  webhook: { configured: boolean; url: string; secret_set: boolean; categories: string[] };
  email_recipient_configured: boolean;
  smtp_configured: boolean;
};

const CHANNELS: { name: string; label: string; hint: string }[] = [
  { name: "in_app", label: "In-app history", hint: "Always safe; this page reads it." },
  { name: "email", label: "Email", hint: "Uses the configured SMTP recipient." },
  { name: "browser", label: "Browser", hint: "Needs browser permission; off by default." },
  { name: "webhook", label: "Webhook", hint: "HTTPS only; signed with the endpoint secret." },
];

const SEEN_KEY = "novamarket.seenBrowserNotifications";

function readSeen(): string[] {
  try {
    const raw = window.localStorage.getItem(SEEN_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

export function NotificationHistoryPanel() {
  const [data, setData] = useState<HistoryResponse | null>(null);
  const [preferences, setPreferences] = useState<Preferences | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [limit, setLimit] = useState(25);
  const [permission, setPermission] = useState<string>(
    typeof Notification === "undefined" ? "unsupported" : Notification.permission,
  );
  const [webhookUrl, setWebhookUrl] = useState("");
  const [webhookSecret, setWebhookSecret] = useState("");
  const [webhookCategories, setWebhookCategories] = useState<string[]>(["market_session", "position"]);
  const [webhookMessage, setWebhookMessage] = useState("");
  const announced = useRef<string[]>(readSeen());

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const next = await apiGet<HistoryResponse>("/market/notifications", {
        limit,
        offset: 0,
        category: category || undefined,
        status: status || undefined,
        unread: unreadOnly || undefined,
      });
      setData(next);
      setError("");
      const browserOn = preferences?.channels.browser === true && permission === "granted";
      if (browserOn) {
        const seen = new Set(announced.current);
        for (const item of next.notifications) {
          if (seen.has(item.notification_id) || item.read_at) continue;
          seen.add(item.notification_id);
          try {
            new Notification(item.title || "NovaMarket notification", { body: item.message || "" });
          } catch {
            break;
          }
        }
        announced.current = [...seen].slice(-500);
        try {
          window.localStorage.setItem(SEEN_KEY, JSON.stringify(announced.current));
        } catch {
          // A blocked storage area only disables de-duplication, never history.
        }
      }
    } catch (err: any) {
      setError(err?.detail || "The notification history is unavailable.");
    } finally {
      setLoading(false);
    }
  }, [limit, category, status, unreadOnly, permission, preferences?.channels.browser]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    apiGet<Preferences>("/market/notifications/preferences")
      .then((next) => {
        setPreferences(next);
        setWebhookUrl(next.webhook.url || "");
        setWebhookCategories(next.webhook.categories || ["market_session", "position"]);
      })
      .catch(() => setPreferences(null));
  }, []);

  useEffect(() => {
    if (preferences?.channels.browser !== true) return;
    const timer = window.setInterval(() => void load(), 30_000);
    return () => window.clearInterval(timer);
  }, [preferences?.channels.browser, load]);

  async function markRead(ids: string[], read: boolean) {
    setBusy(read ? "read" : "unread");
    try {
      await apiPost(read ? "/market/notifications/read" : "/market/notifications/unread", { ids });
      await load();
    } catch (err: any) {
      setError(err?.detail || "The read state was not saved.");
    } finally {
      setBusy("");
    }
  }

  async function markAllRead() {
    setBusy("all");
    try {
      await apiPost("/market/notifications/read-all", {});
      await load();
    } catch (err: any) {
      setError(err?.detail || "The read state was not saved.");
    } finally {
      setBusy("");
    }
  }

  async function toggleChannel(name: string, enabled: boolean) {
    if (!preferences) return;
    setBusy(name);
    try {
      const next = await apiPost<Preferences>("/market/notifications/preferences", {
        channels: { ...preferences.channels, [name]: enabled },
      });
      setPreferences(next);
      await load();
    } catch (err: any) {
      setError(err?.detail || "The channel preference was refused.");
    } finally {
      setBusy("");
    }
  }

  async function saveWebhook() {
    setBusy("webhook-save");
    setWebhookMessage("");
    try {
      const next = await apiPost<Preferences>("/market/notifications/preferences", {
        webhook: {
          url: webhookUrl.trim(),
          secret: webhookSecret,
          categories: webhookCategories,
        },
      });
      setPreferences(next);
      setWebhookSecret("");
      setWebhookMessage("Saved. The secret is stored and is never returned again.");
    } catch (err: any) {
      setWebhookMessage(err?.detail || "The webhook settings were refused.");
    } finally {
      setBusy("");
    }
  }

  async function askBrowserPermission() {
    if (typeof Notification === "undefined") {
      setPermission("unsupported");
      return;
    }
    if (Notification.permission === "default") {
      setPermission(await Notification.requestPermission());
    } else {
      setPermission(Notification.permission);
    }
  }

  const rows = data?.notifications || [];
  return (
    <Card>
      <CardHeader
        title="Notification history"
        subtitle="Saved alerts with delivery state and read/unread state"
        action={
          <div className="row-actions">
            <Badge tone={(data?.unread || 0) > 0 ? "warn" : "neutral"}>
              <Bell size={12} /> {data?.unread ?? 0} unread
            </Badge>
            <Button size="sm" variant="ghost" icon={<RefreshCw size={13} />} onClick={() => void load()}>
              Refresh
            </Button>
          </div>
        }
      />
      {error && <ErrorBlock message={error} />}
      {loading && !data && <LoadingBlock label="Loading notification history" />}
      <div className="filter-row">
        <div className="chip-row">
          {[
            ["", "All categories"],
            ["market_session", "Market session"],
            ["position", "Positions"],
            ["test", "Tests"],
          ].map(([value, label]) => (
            <button
              key={value}
              type="button"
              className={category === value ? "chip chip-active" : "chip"}
              onClick={() => setCategory(value)}
            >
              {label}
            </button>
          ))}
          <button
            type="button"
            className={unreadOnly ? "chip chip-active" : "chip"}
            onClick={() => setUnreadOnly((value) => !value)}
          >
            Unread only
          </button>
        </div>
        <select
          aria-label="Delivery status filter"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
        >
          <option value="">Any delivery state</option>
          <option value="pending">Pending retry</option>
          <option value="delivered">Delivered</option>
          <option value="failed">Failed</option>
          <option value="permanently_failed">Dead letter</option>
        </select>
        <Button
          size="sm"
          variant="secondary"
          icon={<CheckCheck size={13} />}
          disabled={!data?.unread || busy === "all"}
          onClick={() => void markAllRead()}
        >
          Mark all read
        </Button>
      </div>
      {rows.length ? (
        <div className="notification-list">
          {rows.map((item) => {
            const unread = !item.read_at;
            return (
              <div
                className="notification-item"
                key={item.notification_id}
                style={unread ? { borderLeft: "3px solid var(--accent, #6ea8fe)" } : undefined}
              >
                <span className="alert-badge alert-info">
                  {unread ? <BellRing size={14} /> : <Bell size={14} />}
                </span>
                <div className="notification-copy">
                  <div>
                    <strong>{item.title}</strong>{" "}
                    <Badge tone={item.status === "delivered" ? "good" : item.status === "pending" ? "warn" : "bad"}>
                      {item.status.replace(/_/g, " ")}
                    </Badge>{" "}
                    {unread && <Badge tone="info">unread</Badge>}
                  </div>
                  <p>{item.message}</p>
                  <p>
                    {item.category.replace(/_/g, " ")} · {item.channel} · {timeAgo(item.created_at)}
                    {item.attempts ? ` · ${item.attempts} attempt(s)` : ""}
                    {item.error ? ` · ${item.error}` : ""}
                  </p>
                </div>
                <div className="row-actions">
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={busy === "read" || busy === "unread"}
                    onClick={() => void markRead([item.notification_id], unread)}
                  >
                    {unread ? "Mark read" : "Mark unread"}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        !loading && <p className="muted">No saved notifications match these filters.</p>
      )}
      {data?.has_more && (
        <Button size="sm" variant="ghost" icon={<ChevronDown size={13} />} onClick={() => setLimit((value) => Math.min(value + 25, 100))}>
          Load more ({data.total - rows.length} older)
        </Button>
      )}
      <CardHeader title="Notification channels" subtitle="Each channel is saved separately. External channels start off." />
      <div className="filter-row">
        {CHANNELS.map((channel) => {
          const enabled = preferences?.channels[channel.name] === true;
          return (
            <label key={channel.name} className="meta-item" title={channel.hint}>
              <input
                type="checkbox"
                checked={enabled}
                disabled={!preferences || busy === channel.name}
                onChange={(event) => void toggleChannel(channel.name, event.target.checked)}
              />{" "}
              {channel.label}
            </label>
          );
        })}
      </div>
      <p className="muted">
        Browser permission: {permission}.{" "}
        <Button size="sm" variant="ghost" onClick={() => void askBrowserPermission()}>
          Enable browser notifications
        </Button>
      </p>
      <div className="stack">
        <p className="muted">
          Webhook: {preferences?.webhook.configured ? `configured (${preferences.webhook.url}), secret ${preferences.webhook.secret_set ? "saved (masked)" : "missing"}` : "not configured"}. HTTPS only; private, loopback and reserved addresses are refused.
        </p>
        <label style={{ display: "grid", gap: 6 }}>
          HTTPS endpoint
          <input
            type="url"
            style={{ width: "100%", maxWidth: 520, boxSizing: "border-box" }}
            value={webhookUrl}
            placeholder="https://hooks.example.com/novamarket"
            onChange={(event) => setWebhookUrl(event.target.value)}
          />
        </label>
        <label style={{ display: "grid", gap: 6 }}>
          Signing secret {preferences?.webhook.secret_set ? "(leave empty to keep the saved secret)" : ""}
          <input
            type="password"
            autoComplete="new-password"
            style={{ width: "100%", maxWidth: 520, boxSizing: "border-box" }}
            value={webhookSecret}
            onChange={(event) => setWebhookSecret(event.target.value)}
          />
        </label>
        <div className="filter-row">
          {[
            ["market_session", "Market session"],
            ["position", "Position alerts"],
            ["test", "Test notifications"],
          ].map(([value, label]) => (
            <label key={value} className="meta-item">
              <input
                type="checkbox"
                checked={webhookCategories.includes(value)}
                onChange={(event) =>
                  setWebhookCategories((current) =>
                    event.target.checked ? [...current, value] : current.filter((item) => item !== value),
                  )
                }
              />{" "}
              {label}
            </label>
          ))}
        </div>
        <Button size="sm" variant="secondary" disabled={busy === "webhook-save"} onClick={() => void saveWebhook()}>
          Save webhook settings
        </Button>
        {webhookMessage && <p className="muted">{webhookMessage}</p>}
      </div>
    </Card>
  );
}
