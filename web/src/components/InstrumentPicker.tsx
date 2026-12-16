import { useEffect, useMemo, useState } from "react";
import { Check, Search, X } from "lucide-react";
import { apiGet } from "../api";
import { Badge, Button, EmptyState, ErrorBlock, LoadingBlock, TextInput } from "./ui";

export type InstrumentOption = {
  instrument_id: string;
  symbol?: string;
  name?: string;
  exchange?: string;
  mic?: string;
  asset_class?: string;
};

const PAGE_SIZE = 50;

/** Searchable instrument selection over the canonical catalogue.
 *
 * The old native selects loaded only the first 200 instruments, so a valid
 * symbol outside that window could not be selected. This searches the server by
 * symbol/name, pages with offset, keeps canonical MIC-qualified IDs and never
 * invents a match when the catalogue returns none. */
export function InstrumentPicker({
  value,
  onChange,
  label = "Instrument",
  hint,
  exchange,
  assetClass,
  placeholder = "Search symbol or company name…",
  disabled,
}: {
  value: string;
  onChange: (instrumentId: string) => void;
  label?: string;
  hint?: string;
  exchange?: string;
  assetClass?: string;
  placeholder?: string;
  disabled?: boolean;
}) {
  const [query, setQuery] = useState("");
  const [debounced, setDebounced] = useState("");
  const [rows, setRows] = useState<InstrumentOption[]>([]);
  const [selected, setSelected] = useState<InstrumentOption | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [hasMore, setHasMore] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(query.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  const filters = useMemo(() => {
    const parts = [`limit=${PAGE_SIZE}`];
    if (exchange) parts.push(`exchange=${encodeURIComponent(exchange)}`);
    if (assetClass) parts.push(`asset_class=${encodeURIComponent(assetClass)}`);
    return parts.join("&");
  }, [exchange, assetClass]);

  useEffect(() => {
    if (!value || selected?.instrument_id === value) return;
    let cancelled = false;
    apiGet<any>(`/market/instruments?${filters}&q=${encodeURIComponent(value)}`)
      .then((body) => {
        if (cancelled) return;
        const match = (body?.items || []).find((row: InstrumentOption) => row.instrument_id === value);
        if (match) setSelected(match);
      })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [value, selected?.instrument_id, filters]);

  useEffect(() => {
    if (debounced.length < 2) {
      setRows([]);
      setError("");
      setHasMore(false);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError("");
    apiGet<any>(`/market/instruments?${filters}&q=${encodeURIComponent(debounced)}&offset=0`)
      .then((body) => {
        if (cancelled) return;
        const items: InstrumentOption[] = Array.isArray(body?.items) ? body.items : [];
        const unique = Array.from(new Map(items.map((row) => [row.instrument_id, row])).values());
        setRows(unique);
        setHasMore(items.length >= PAGE_SIZE);
      })
      .catch((cause: any) => {
        if (cancelled) return;
        setRows([]);
        setHasMore(false);
        setError(cause?.detail || "The instrument catalogue could not be searched.");
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [debounced, filters]);

  const loadMore = async () => {
    if (loadingMore || !hasMore) return;
    setLoadingMore(true);
    try {
      const body = await apiGet<any>(
        `/market/instruments?${filters}&q=${encodeURIComponent(debounced)}&offset=${rows.length}`,
      );
      const items: InstrumentOption[] = Array.isArray(body?.items) ? body.items : [];
      setRows((current) => {
        const merged = [...current, ...items];
        return Array.from(new Map(merged.map((row) => [row.instrument_id, row])).values());
      });
      setHasMore(items.length >= PAGE_SIZE);
    } catch (cause: any) {
      setError(cause?.detail || "More instruments could not be loaded.");
    } finally {
      setLoadingMore(false);
    }
  };

  const choose = (row: InstrumentOption) => {
    setSelected(row);
    onChange(row.instrument_id);
    setQuery("");
    setDebounced("");
    setRows([]);
  };

  return (
    <div className="field instrument-picker">
      <span className="field-label">{label}</span>
      {value && selected && (
        <div className="instrument-picker-selected">
          <span>
            <strong>{selected.symbol || selected.instrument_id}</strong>
            <small>{selected.name || "Canonical instrument"}</small>
            <code>{selected.instrument_id}</code>
          </span>
          <span className="instrument-picker-actions">
            <Badge tone="good"><Check size={11} /> Selected</Badge>
            <Button
              size="sm"
              variant="ghost"
              icon={<X size={12} />}
              onClick={() => { setSelected(null); onChange(""); }}
            >Clear</Button>
          </span>
        </div>
      )}
      {value && !selected && <p className="field-hint mono-small">Selected: {value}</p>}
      <div className="instrument-picker-search">
        <Search size={14} />
        <TextInput
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={value ? "Search to replace…" : placeholder}
          aria-label={`${label} search`}
          disabled={disabled}
          autoComplete="off"
        />
      </div>
      {hint && <span className="field-hint">{hint}</span>}
      {error && <ErrorBlock message={error} onRetry={() => setDebounced(query.trim())} />}
      {loading && <LoadingBlock rows={2} label="Searching the instrument catalogue…" />}
      {!loading && !error && debounced.length >= 2 && (
        <div className="instrument-picker-results" role="listbox" aria-label={`${label} results`}>
          {rows.map((row) => (
            <button
              type="button"
              role="option"
              aria-selected={row.instrument_id === value}
              className={`instrument-option${row.instrument_id === value ? " instrument-option-active" : ""}`}
              key={row.instrument_id}
              onClick={() => choose(row)}
            >
              <span>
                <strong>{row.symbol || row.instrument_id}</strong>
                <small>{row.name || "Unnamed instrument"}</small>
              </span>
              <span className="instrument-option-meta">
                <Badge tone="neutral">{row.exchange || row.mic || "—"}</Badge>
                <code>{row.instrument_id}</code>
              </span>
            </button>
          ))}
          {!rows.length && (
            <EmptyState
              title="No matching instrument"
              description="Search by another symbol or company name. Results respect the exchange and asset-class filters for this form."
            />
          )}
          {hasMore && (
            <Button size="sm" variant="ghost" loading={loadingMore} onClick={loadMore}>
              Load more results
            </Button>
          )}
        </div>
      )}
      {!value && debounced.length < 2 && !error && (
        <span className="field-hint">Type at least two characters to search all {exchange || "registered"} instruments.</span>
      )}
    </div>
  );
}
