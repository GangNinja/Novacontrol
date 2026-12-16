import { useMemo, useState } from "react";
import {
  ArrowLeftRight,
  CheckCircle2,
  RefreshCw,
  Search,
  ShieldCheck,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { apiPost } from "../api";
import { useApi, useDocumentTitle } from "../hooks";
import { arrayFrom, dateTime, money, num, title } from "../lib";
import {
  Badge,
  Banner,
  Button,
  Card,
  CardHeader,
  DataTable,
  EmptyState,
  ErrorBlock,
  LoadingBlock,
  Metric,
  PageHeader,
  SelectInput,
  TextInput,
  useToast,
} from "../components/ui";

type Row = Record<string, any>;

const ORDER_TYPES = [
  { value: "market", label: "Market" },
  { value: "limit", label: "Limit" },
  { value: "stop", label: "Stop (market)" },
  { value: "stop_limit", label: "Stop limit" },
];

export function ManualTradingPage() {
  useDocumentTitle("Manual Trading");
  const toast = useToast();
  const portfolios = useApi<any>("/market/portfolios?limit=50");
  const orders = useApi<any>("/market/execution/orders?limit=50");
  const [exchange, setExchange] = useState("NSE");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Row[]>([]);
  const [instrument, setInstrument] = useState<Row | null>(null);
  const [portfolioId, setPortfolioId] = useState("");
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [quantity, setQuantity] = useState("1");
  const [orderType, setOrderType] = useState("market");
  const [limitPrice, setLimitPrice] = useState("");
  const [note, setNote] = useState("");
  const [preview, setPreview] = useState<Row | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [searching, setSearching] = useState(false);
  const [working, setWorking] = useState(false);
  const [result, setResult] = useState<Row | null>(null);

  const portfolioRows = arrayFrom(portfolios.data, "portfolios");
  const orderRows = arrayFrom(orders.data, "orders");
  const selectedPortfolio =
    portfolioRows.find((row: Row) => String(row.portfolio_id) === portfolioId) || portfolioRows[0];

  const stats = useMemo(() => {
    const manual = orderRows.filter((row) => String(row.source) === "MANUAL");
    const filled = orderRows.filter((row) => String(row.status) === "filled");
    return {
      manual: manual.length,
      filled: filled.length,
      rejected: orderRows.filter((row) => String(row.status) === "rejected").length,
    };
  }, [orderRows]);

  const search = async () => {
    setSearching(true);
    try {
      const { apiGet } = await import("../api");
      const found = await apiGet<any>(
        `/market/manual/instruments?query=${encodeURIComponent(query)}&exchange=${exchange}&limit=25`,
      );
      setResults(arrayFrom(found, "instruments"));
      if (!arrayFrom(found, "instruments").length) {
        toast.push("No loaded instrument matched that search.", "info");
      }
    } catch (error: any) {
      toast.push(error?.detail || "Instrument search failed.", "error");
    } finally {
      setSearching(false);
    }
  };

  const runPreview = async () => {
    if (!instrument) {
      toast.push("Select an instrument first.", "error");
      return;
    }
    setWorking(true);
    setPreview(null);
    setConfirmed(false);
    try {
      const body = await apiPost<any>("/market/manual/preview", {
        instrument_id: instrument.instrument_id,
        exchange: instrument.exchange || exchange,
        portfolio_id: portfolioId || selectedPortfolio?.portfolio_id || "",
        side,
        quantity,
        order_type: orderType,
        limit_price: orderType === "limit" || orderType === "stop_limit" ? limitPrice : undefined,
        trigger_price: orderType === "stop" || orderType === "stop_limit" ? limitPrice : undefined,
        note,
      });
      setPreview(body);
      if (!body.execution_allowed) {
        toast.push(
          body.risk?.violations?.[0]?.detail || "Risk controls did not approve this order.",
          "error",
        );
      }
    } catch (error: any) {
      toast.push(error?.detail || "The preview could not be built.", "error");
    } finally {
      setWorking(false);
    }
  };

  const submit = async () => {
    if (!preview || !confirmed) return;
    setWorking(true);
    try {
      const body = await apiPost<any>("/market/manual/orders", {
        instrument_id: instrument?.instrument_id,
        exchange: instrument?.exchange || exchange,
        portfolio_id: preview.order?.portfolio_id,
        side,
        quantity,
        order_type: orderType,
        limit_price: orderType === "limit" || orderType === "stop_limit" ? limitPrice : undefined,
        trigger_price: orderType === "stop" || orderType === "stop_limit" ? limitPrice : undefined,
        note,
        confirm: true,
        preview_id: preview.preview_id,
        idempotency_key: preview.preview_id,
      });
      setResult(body);
      const status = String(body.order?.status || "accepted").toLowerCase();
      toast.push(
        body.ok
          ? `Manual ${side.toUpperCase()} paper order ${status}.`
          : "The paper order was refused by risk or execution validation.",
        body.ok ? "success" : "error",
      );
      orders.refresh();
    } catch (error: any) {
      toast.push(error?.detail || "The manual order was rejected.", "error");
    } finally {
      setWorking(false);
    }
  };

  return (
    <div className="page">
      <PageHeader
        eyebrow="Markets / Manual paper trading"
        title={<>Your hand on the order ticket, <em>the same risk engine underneath.</em></>}
        description="Manual orders become NM-09-style proposals, pass NM-08 risk and are filled by the one NM-10 paper executor. They are labelled MANUAL and never touch a broker."
        meta={
          <>
            <span className="meta-item"><ShieldCheck size={13} /> NM-08 risk</span>
            <span className="meta-item"><ShieldCheck size={13} /> NM-10 execution</span>
            <span className="meta-item"><ArrowLeftRight size={13} /> paper only</span>
          </>
        }
        actions={
          <Button variant="ghost" icon={<RefreshCw size={14} />} onClick={() => orders.refresh()}>
            Refresh orders
          </Button>
        }
      />

      <Banner tone="warn" title="Confirmation is required">
        A preview shows the price, session, fees and risk result. Nothing is submitted until you
        tick the confirmation box. SELL is limited to sellable inventory; short selling is not
        supported.
      </Banner>

      <div className="metric-row">
        <Metric label="Manual orders" value={stats.manual} help="source = MANUAL" />
        <Metric label="Filled" value={stats.filled} />
        <Metric label="Rejected" value={stats.rejected} />
        <Metric label="Portfolios" value={portfolioRows.length} help={selectedPortfolio?.name} />
      </div>

      {portfolios.error && <ErrorBlock message={portfolios.error.detail} onRetry={portfolios.refresh} />}
      {orders.error && <ErrorBlock message={orders.error.detail} onRetry={orders.refresh} />}

      <div className="dashboard-grid two">
        <Card>
          <CardHeader title="Order ticket" subtitle="Search, size and preview before confirming" />
          <div className="form-row">
            <SelectInput value={exchange} onChange={(event) => setExchange(event.target.value)} aria-label="Exchange">
              <option value="NSE">NSE</option>
              <option value="BSE">BSE</option>
            </SelectInput>
            <TextInput
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Symbol or company"
              aria-label="Instrument search"
            />
            <Button icon={<Search size={14} />} loading={searching} onClick={search}>
              Search
            </Button>
          </div>

          {results.length > 0 && (
            <DataTable
              rows={results.slice(0, 8)}
              rowKey={(row) => row.instrument_id}
              onRowClick={(row) => {
                setInstrument(row);
                setPreview(null);
                setResult(null);
              }}
              columns={[
                { key: "symbol", label: "Instrument", render: (row) => <strong>{row.symbol}</strong> },
                { key: "exchange", label: "Exch" },
                { key: "price", label: "Last", render: (row) => money(row.price) },
                {
                  key: "select",
                  label: "",
                  render: (row) => (
                    <Badge tone={instrument?.instrument_id === row.instrument_id ? "good" : "neutral"}>
                      {instrument?.instrument_id === row.instrument_id ? "selected" : "use"}
                    </Badge>
                  ),
                },
              ]}
            />
          )}

          <div className="form-grid">
            <label className="field">
              <span>Instrument</span>
              <TextInput
                value={instrument ? `${instrument.symbol} · ${instrument.instrument_id}` : ""}
                readOnly
                placeholder="Search and pick an instrument"
                aria-label="Selected instrument"
              />
            </label>
            <label className="field">
              <span>Portfolio</span>
              <SelectInput
                value={portfolioId || selectedPortfolio?.portfolio_id || ""}
                onChange={(event) => setPortfolioId(event.target.value)}
                aria-label="Paper portfolio"
              >
                {portfolioRows.map((row: Row) => (
                  <option key={row.portfolio_id} value={row.portfolio_id}>
                    {row.name || row.portfolio_id} · {row.base_currency || "INR"}
                  </option>
                ))}
              </SelectInput>
            </label>
            <label className="field">
              <span>Side</span>
              <SelectInput value={side} onChange={(event) => setSide(event.target.value as "buy" | "sell")} aria-label="Side">
                <option value="buy">BUY</option>
                <option value="sell">SELL</option>
              </SelectInput>
            </label>
            <label className="field">
              <span>Quantity</span>
              <TextInput
                value={quantity}
                inputMode="numeric"
                onChange={(event) => setQuantity(event.target.value)}
                aria-label="Quantity"
              />
            </label>
            <label className="field">
              <span>Order type</span>
              <SelectInput value={orderType} onChange={(event) => setOrderType(event.target.value)} aria-label="Order type">
                {ORDER_TYPES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </SelectInput>
            </label>
            {(orderType === "limit" || orderType === "stop" || orderType === "stop_limit") && (
              <label className="field">
                <span>{orderType === "stop" ? "Trigger price" : "Limit price"}</span>
                <TextInput
                  value={limitPrice}
                  inputMode="decimal"
                  onChange={(event) => setLimitPrice(event.target.value)}
                  aria-label="Price"
                />
              </label>
            )}
            <label className="field">
              <span>Note (optional)</span>
              <TextInput value={note} onChange={(event) => setNote(event.target.value)} aria-label="Note" />
            </label>
          </div>

          <div className="form-actions">
            <Button variant="primary" loading={working} onClick={runPreview} disabled={!instrument}>
              Preview order
            </Button>
          </div>

          {preview && (
            <div className="preview-card">
              <div className="preview-head">
                {preview.execution_allowed ? (
                  <Badge tone="good"><CheckCircle2 size={12} /> risk approved</Badge>
                ) : (
                  <Badge tone="bad"><XCircle size={12} /> blocked</Badge>
                )}
                <strong>
                  {preview.order?.side} {preview.order?.quantity} {preview.order?.symbol}
                </strong>
                <span>{preview.order?.exchange}</span>
              </div>
              <dl className="kv-grid">
                <div><dt>Reference price</dt><dd>{money(preview.quote?.price)}</dd></div>
                <div><dt>Quote time</dt><dd>{dateTime(preview.quote?.as_of)}</dd></div>
                <div><dt>Estimated value</dt><dd>{money(preview.order?.estimated_value)}</dd></div>
                <div><dt>Fees</dt><dd>{money(preview.fees?.total)}</dd></div>
                <div><dt>Order type</dt><dd>{title(preview.order?.order_type)}</dd></div>
                <div><dt>Portfolio</dt><dd>{preview.order?.portfolio_id}</dd></div>
              </dl>
              {!preview.execution_allowed && (
                <ul className="reason-list">
                  {(preview.risk?.violations || []).map((item: Row, index: number) => (
                    <li key={`${item.code}-${index}`}>{item.detail || item.code}</li>
                  ))}
                </ul>
              )}
              <label className="confirm-row">
                <input
                  type="checkbox"
                  checked={confirmed}
                  onChange={(event) => setConfirmed(event.target.checked)}
                />
                <span>
                  I confirm this manual paper order: {preview.order?.side} {preview.order?.quantity}{" "}
                  {preview.order?.symbol} at market reference {money(preview.quote?.price)}.
                </span>
              </label>
              <Button
                variant="primary"
                loading={working}
                disabled={!confirmed || !preview.execution_allowed}
                onClick={submit}
              >
                Submit manual paper order
              </Button>
            </div>
          )}

          {result && (
            <div className={`result-card ${result.ok ? "good" : "bad"}`}>
              <strong>{result.ok ? "Order accepted" : "Order refused"}</strong>
              <span>{result.order?.order_id || result.code || ""}</span>
              <span>
                {result.order?.status ? title(result.order.status) : ""}{" "}
                {result.fills?.length ? `· ${result.fills.length} fill(s)` : ""}
              </span>
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Order and fill history"
            subtitle="Manual and autonomous orders share one validated ledger"
            action={<Badge tone="neutral">{orderRows.length}</Badge>}
          />
          {orders.loading ? (
            <LoadingBlock rows={5} label="Reading paper orders…" />
          ) : orderRows.length ? (
            <DataTable
              rows={orderRows}
              rowKey={(row) => row.order_id}
              columns={[
                {
                  key: "source",
                  label: "Source",
                  render: (row) => (
                    <Badge tone={String(row.source) === "MANUAL" ? "info" : "neutral"}>
                      {row.source || "AUTONOMOUS"}
                    </Badge>
                  ),
                },
                { key: "symbol", label: "Instrument", render: (row) => row.instrument_id?.split(":").pop() },
                { key: "side", label: "Side", render: (row) => String(row.side || "").toUpperCase() },
                { key: "requested_quantity", label: "Qty", render: (row) => num(row.requested_quantity, 0) },
                { key: "status", label: "Status", render: (row) => <Badge tone="neutral">{title(row.status)}</Badge> },
                { key: "created_at", label: "Created", render: (row) => dateTime(row.created_at) },
              ]}
            />
          ) : (
            <EmptyState
              title="No paper order yet"
              description="Preview and confirm a manual order, or let the autonomous engine create one during an eligible session."
            />
          )}
        </Card>
      </div>
    </div>
  );
}
