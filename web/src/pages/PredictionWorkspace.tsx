import { useState } from "react";
import {
  Activity,
 BrainCircuit,
  Clock3,
  RefreshCw,
  Search,
  ShieldQuestion,
  TrendingUp,
} from "lucide-react";
import { apiGet, apiPost } from "../api";
import { useApi, useDocumentTitle } from "../hooks";
import { arrayFrom, dateTime, money, num, pct, timeAgo, title } from "../lib";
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

const HORIZONS = ["5m", "15m", "20m", "1h", "1d", "3d", "5d", "30d", "90d"];

function pick(row: Row, ...keys: string[]): any {
  for (const key of keys) {
    const value = row?.[key];
    if (value !== undefined && value !== null && value !== "") return value;
  }
  return null;
}

export function PredictionWorkspacePage() {
  useDocumentTitle("Prediction Workspace");
  const toast = useToast();
  const [exchange, setExchange] = useState("NSE");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Row[]>([]);
  const [searching, setSearching] = useState(false);
  const [instrument, setInstrument] = useState<Row | null>(null);
  const [horizon, setHorizon] = useState("1d");
  const [engine, setEngine] = useState("statistical");
  const [running, setRunning] = useState(false);
  const [forecast, setForecast] = useState<Row | null>(null);
  const [error, setError] = useState("");

  const history = useApi<any>(
    instrument
      ? `/market/forecasts?instrument_id=${encodeURIComponent(instrument.instrument_id)}&limit=25&engine=${encodeURIComponent(engine)}`
      : null,
  );
  const historyRows = arrayFrom(history.data, "forecasts");

  const search = async () => {
    const needle = query.trim();
    setSearching(true);
    try {
      const params = new URLSearchParams({
        exchange,
        limit: "25",
      });
      if (needle) params.set("q", needle);
      const body = await apiGet<any>(`/market/instruments?${params.toString()}`);
      const rows = arrayFrom(body, "items");
      setResults(rows);
      if (!rows.length) toast.push(`No ${exchange} instrument matched that search.`, "info");
    } catch (caught: any) {
      toast.push(caught?.detail || "The instrument catalogue could not be searched.", "error");
    } finally {
      setSearching(false);
    }
  };

  const request = async () => {
    if (!instrument) {
      toast.push("Select an instrument first.", "error");
      return;
    }
    setRunning(true);
    setError("");
    try {
      const body = await apiPost<any>("/market/forecasts", {
        instrument_id: instrument.instrument_id,
        horizon,
        engine,
        exchange: String(instrument.exchange || exchange).replace(/^X/, ""),
      });
      setForecast(body.forecast || body);
      toast.push("Forecast generated and stored with its model identity.", "success");
      history.refresh();
    } catch (caught: any) {
      setError(caught?.detail || "The prediction could not be generated.");
      toast.push(caught?.detail || "The prediction could not be generated.", "error");
    } finally {
      setRunning(false);
    }
  };

  const predicted = forecast ? pick(forecast, "predicted_price", "point_price", "predicted_close", "point") : null;
  const actual = forecast ? pick(forecast, "reference_price", "current_price", "last_price", "spot") : null;
  const low = forecast ? pick(forecast, "interval_low", "lower", "lower_bound", "lower_price") : null;
  const high = forecast ? pick(forecast, "interval_high", "upper", "upper_bound", "upper_price") : null;
  const direction = forecast ? String(pick(forecast, "predicted_direction", "direction") || "") : "";
  const confidence = forecast ? pick(forecast, "confidence", "probability") : null;
  const notes = forecast
    ? Array.isArray(forecast.notes)
      ? forecast.notes.map(String)
      : forecast.notes
        ? [String(forecast.notes)]
        : []
    : [];
  const predictedNumber = num(predicted, NaN);
  const actualNumber = num(actual, NaN);
  const movement =
    Number.isFinite(predictedNumber) && Number.isFinite(actualNumber) && actualNumber !== 0
      ? ((predictedNumber - actualNumber) / actualNumber) * 100
      : null;

  return (
    <div className="page">
      <PageHeader
        eyebrow="Intelligence / Prediction workspace"
        title={<>One instrument, <em>one measured forecast.</em></>}
        description="A prediction is advisory evidence. It never creates an order, never bypasses strategy or risk, and is stored with the model and input timestamps it actually used."
        meta={
          <>
            <span className="meta-item"><BrainCircuit size={13} /> model identity stored</span>
            <span className="meta-item"><ShieldQuestion size={13} /> advisory only</span>
            <span className="meta-item"><Clock3 size={13} /> input timestamps</span>
          </>
        }
        actions={
          <Button variant="ghost" icon={<RefreshCw size={14} />} onClick={() => history.refresh()}>
            Refresh history
          </Button>
        }
      />

      <Banner tone="info" title="Predicted price is not a target price">
        The predicted price is a model output. A strategy entry, stop-loss, take-profit or executed
        price is a different number produced by a different control. No prediction guarantees a
        return, and no confidence is shown unless the model reported one.
      </Banner>

      <div className="dashboard-grid two">
        <Card>
          <CardHeader title="Request a prediction" subtitle="User-initiated; nothing starts trading" />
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
            <Button icon={<Search size={14} />} onClick={search} loading={searching}>
              Search
            </Button>
          </div>

          {results.length > 0 && (
            <DataTable
              rows={results}
              rowKey={(row) => row.instrument_id}
              onRowClick={(row) => setInstrument(row)}
              columns={[
                { key: "symbol", label: "Instrument", render: (row) => <strong>{row.symbol}</strong> },
                { key: "exchange", label: "Exch" },
                { key: "name", label: "Name" },
                {
                  key: "pick",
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
              <span>Horizon</span>
              <SelectInput value={horizon} onChange={(event) => setHorizon(event.target.value)} aria-label="Horizon">
                {HORIZONS.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </SelectInput>
            </label>
            <label className="field">
              <span>Engine</span>
              <SelectInput value={engine} onChange={(event) => setEngine(event.target.value)} aria-label="Engine">
                <option value="statistical">Statistical baseline</option>
                <option value="gradient">Gradient model</option>
                <option value="ensemble">Ensemble</option>
              </SelectInput>
            </label>
          </div>
          <div className="form-actions">
            <Button variant="primary" icon={<TrendingUp size={14} />} loading={running} onClick={request} disabled={!instrument}>
              Generate prediction
            </Button>
          </div>
          {error && <ErrorBlock message={error} />}
        </Card>

        <Card>
          <CardHeader
            title="Prediction output"
            subtitle="Actual price, predicted price and horizon are distinct fields"
            action={forecast ? <Badge tone="info">{title(direction) || "direction not reported"}</Badge> : null}
          />
          {!forecast ? (
            <EmptyState
              title="No prediction requested"
              description="Pick an instrument and horizon. A stored prediction appears here with its model identity and input timestamp."
            />
          ) : (
            <>
              {notes.length > 0 && (
                <Banner tone="warn" title="Research forecast — not promoted">
                  {notes.join(" · ")}
                </Banner>
              )}
              <div className="metric-row">
                <Metric label="Actual reference" value={Number.isFinite(actualNumber) ? money(actualNumber) : "—"} help={pick(forecast, "reference_price_timestamp", "reference_at", "underlying_data_timestamp", "data_observed_at") ? dateTime(pick(forecast, "reference_price_timestamp", "reference_at", "underlying_data_timestamp", "data_observed_at")) : undefined} />
                <Metric
                  label="Predicted"
                  value={Number.isFinite(predictedNumber) ? money(predictedNumber) : "—"}
                  help={movement === null ? "movement not reported" : `${movement >= 0 ? "+" : ""}${movement.toFixed(2)}% vs actual`}
                  tone={movement === null ? "neutral" : movement >= 0 ? "good" : "bad"}
                />
                <Metric label="Horizon" value={String(pick(forecast, "horizon", "forecast_horizon") || horizon)} />
                <Metric
                  label="Uncertainty"
                  value={low !== null && high !== null ? `${money(low)} – ${money(high)}` : "not reported"}
                />
              </div>
              <dl className="kv-grid">
                <div><dt>Model</dt><dd>{String(pick(forecast, "model_id", "model") || "—")}</dd></div>
                <div><dt>Version</dt><dd>{String(pick(forecast, "model_version", "version") || "—")}</dd></div>
                <div><dt>Forecast at</dt><dd>{dateTime(pick(forecast, "created_at", "forecast_generation_timestamp", "generated_at", "forecast_at", "as_of"))}</dd></div>
                <div><dt>Input data at</dt><dd>{dateTime(pick(forecast, "underlying_data_timestamp", "data_observed_at", "input_data_at", "data_timestamp", "source_market_data_at"))}</dd></div>
                <div><dt>Freshness</dt><dd>{title(pick(forecast, "data_freshness_status", "data_freshness", "freshness") || "not reported")}</dd></div>
                <div><dt>Confidence</dt><dd>{confidence === null ? "not reported" : pct(num(confidence, 0) * 100)}</dd></div>
                <div><dt>Data / artifact validity</dt><dd>{title(pick(forecast, "forecast_validity", "validity", "status", "state") || "stored")}</dd></div>
              </dl>
              <p className="rail-note">
                Stored values only. A field the model did not report is shown as “not reported”, never
                filled in.
              </p>
            </>
          )}
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Prediction history"
          subtitle="Every stored forecast for this instrument, newest first"
          action={<Badge tone="neutral">{historyRows.length}</Badge>}
        />
        {history.loading ? (
          <LoadingBlock rows={4} label="Reading stored forecasts…" />
        ) : historyRows.length ? (
          <DataTable
            rows={historyRows}
            rowKey={(row) => String(pick(row, "forecast_id", "id", "created_at"))}
            columns={[
              { key: "created_at", label: "Created", render: (row) => dateTime(pick(row, "created_at", "forecast_generation_timestamp", "generated_at", "as_of")) },
              { key: "horizon", label: "Horizon", render: (row) => String(pick(row, "horizon", "forecast_horizon") || "—") },
              { key: "direction", label: "Direction", render: (row) => title(pick(row, "predicted_direction", "direction") || "—") },
              { key: "predicted_price", label: "Predicted", render: (row) => money(pick(row, "predicted_price", "point")) },
              { key: "model", label: "Model", render: (row) => String(pick(row, "model_id", "engine") || "—") },
              { key: "age", label: "Age", render: (row) => timeAgo(pick(row, "created_at", "forecast_generation_timestamp", "generated_at", "as_of")) },
            ]}
          />
        ) : (
          <EmptyState
            title="No stored forecast for this instrument"
            description="Generate one above; it is persisted with its model version and never overwritten by a later request."
          />
        )}
      </Card>
    </div>
  );
}
