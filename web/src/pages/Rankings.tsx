import { useMemo, useState } from "react";
import {
  Layers3,
  ListChecks,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import { apiDelete, apiPost } from "../api";
import { useApi, useDocumentTitle } from "../hooks";
import { arrayFrom, dateTime, money, num, pct, timeAgo, title } from "../lib";
import {
  coverageText,
  feedDescription,
  feedTitle,
  feedTone,
  knownUnsupportedText,
  lastCycleText,
  latestOperationText,
  slotShortfallText,
} from "./rankingsHealth";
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
  SearchInput,
  SelectInput,
  useToast,
} from "../components/ui";

type Row = Record<string, any>;

function Score({ value }: { value: unknown }) {
  const score = num(value, 0);
  const tone = score > 0 ? "positive" : score < 0 ? "negative" : "neutral";
  return (
    <span className={`score ${tone}`}>
      {score > 0 ? "+" : ""}
      {score.toFixed(1)}
    </span>
  );
}

function listingsOf(row: Row): Row[] {
  if (Array.isArray(row.listings) && row.listings.length) return row.listings;
  return [row.nse, row.bse].filter(Boolean);
}

function ListingBadges({ row }: { row: Row }) {
  const listings = listingsOf(row);
  if (!listings.length) {
    return <Badge tone="neutral">{String(row.exchange || "unknown")}</Badge>;
  }
  return (
    <>
      {listings.map((listing) => (
        <Badge
          key={`${listing.exchange}-${listing.instrument_id}`}
          tone={
            listing.selected
              ? "info"
              : listing.eligible === false
                ? "warn"
                : listing.exchange === "NSE"
                  ? "good"
                  : "neutral"
          }
        >
          {listing.exchange}
          {listing.selected ? " source" : ""}
        </Badge>
      ))}
    </>
  );
}

function ListingSymbols({ row }: { row: Row }) {
  const listings = listingsOf(row);
  if (!listings.length) return null;
  return (
    <span>
      {listings
        .map((listing) => `${listing.exchange}: ${listing.symbol || listing.instrument_id}`)
        .join(" · ")}
    </span>
  );
}

function exclusionReasonsOf(row: Row): Row[] {
  if (Array.isArray(row.exclusion_reasons) && row.exclusion_reasons.length) {
    return row.exclusion_reasons;
  }
  const reasons: Row[] = [];
  for (const listing of listingsOf(row)) {
    if (listing.eligible !== false) continue;
    const text = String(listing.eligibility || "").trim();
    if (!text) continue;
    for (const part of text.split(";")) {
      const cut = part.indexOf(":");
      const code = (cut >= 0 ? part.slice(0, cut) : part).trim();
      const detail = cut >= 0 ? part.slice(cut + 1).trim() : "";
      if (!code) continue;
      reasons.push({
        code,
        detail,
        exchange: listing.exchange,
        symbol: listing.symbol,
      });
    }
  }
  if (!reasons.length && row.eligibility) {
    reasons.push({ code: "EXCLUDED", detail: String(row.eligibility), exchange: "" });
  }
  return reasons;
}

function exclusionCodesOf(row: Row): string[] {
  if (Array.isArray(row.exclusion_codes) && row.exclusion_codes.length) {
    return Array.from(new Set(row.exclusion_codes.map((item: unknown) => String(item))));
  }
  return Array.from(new Set(exclusionReasonsOf(row).map((item) => String(item.code || "EXCLUDED"))));
}

function exclusionCoverageOf(row: Row): "DUAL" | "NSE_ONLY" | "BSE_ONLY" | "UNKNOWN" {
  const exchanges = new Set(
    listingsOf(row)
      .map((listing) => String(listing.exchange || "").toUpperCase())
      .filter(Boolean),
  );
  if (exchanges.has("NSE") && exchanges.has("BSE")) return "DUAL";
  if (exchanges.has("NSE")) return "NSE_ONLY";
  if (exchanges.has("BSE")) return "BSE_ONLY";
  return "UNKNOWN";
}

function companyLabel(row: Row): string {
  return String(row.company_name || row.name || row.symbol || row.instrument_id || "Unknown company");
}

function aggregateListingExclusions(rows: Row[]): Row[] {
  const companies = new Map<string, Row>();
  for (const row of rows) {
    const key = String(row.symbol || row.instrument_id || "unknown");
    const existing = companies.get(key) || {
      company_key: key,
      company_name: String(row.symbol || row.instrument_id || "Unknown company"),
      symbol: String(row.symbol || row.instrument_id || ""),
      market_data_at: String(row.market_data_at || ""),
      listings: [],
      exclusion_codes: [],
      exclusion_reasons: [],
    };
    existing.listings.push({
      ...row,
      eligible: false,
      eligibility: `${row.code || "EXCLUDED"}: ${row.detail || ""}`,
    });
    if (!existing.exclusion_codes.includes(String(row.code || "EXCLUDED"))) {
      existing.exclusion_codes.push(String(row.code || "EXCLUDED"));
    }
    existing.exclusion_reasons.push({
      code: String(row.code || "EXCLUDED"),
      detail: String(row.detail || ""),
      exchange: String(row.exchange || ""),
      symbol: String(row.symbol || ""),
    });
    companies.set(key, existing);
  }
  return Array.from(companies.values());
}

function RankingList({
  rows,
  empty = "No fresh ranking-eligible company",
  shortfall,
  onRemove,
}: {
  rows: Row[];
  empty?: string;
  shortfall?: string;
  onRemove: (row: Row) => void;
}) {
  if (!rows.length) return <EmptyState title="No fresh ranking-eligible company" description={empty} />;
  return (
    <div className="rail-list">
      {shortfall ? <p className="rail-note rail-shortfall">{shortfall}</p> : null}
      {rows.map((row, index) => (
        <div className="rail-row" key={row.company_key || row.instrument_id}>
          <div className="rail-main">
            <div className="rail-title">
              <span className="rail-rank">{index + 1}</span>
              <strong>{row.company_name || row.name || row.symbol || row.instrument_id}</strong>
              <span className="rail-symbol">{row.symbol || row.instrument_id}</span>
              <ListingBadges row={row} />
              {row.order_block_status && (
                <Badge tone={row.order_block_status === "confirmed" ? "good" : "neutral"}>
                  {title(row.order_block_status)} block
                </Badge>
              )}
            </div>
            <div className="rail-meta">
              <span>{money(row.price)}</span>
              <span className={num(row.change_pct, 0) >= 0 ? "positive" : "negative"}>
                {pct(row.change_pct)}
              </span>
              <ListingSymbols row={row} />
              <span>{row.market_data_at ? `bar ${timeAgo(row.market_data_at)}` : "bar undated"}</span>
              {row.sector && <span>{row.sector}</span>}
            </div>
            <p className="rail-note">{row.explanation}</p>
          </div>
          <div className="rail-side">
            <Score value={row.score} />
            {row.user_selected && (
              <Button
                size="sm"
                variant="ghost"
                icon={<Trash2 size={13} />}
                onClick={() => onRemove(row)}
                aria-label={`Remove ${row.symbol} from additional selections`}
              >
                Remove
              </Button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export function RankingsPage() {
  useDocumentTitle("Combined Top 20 / Bottom 20");
  const toast = useToast();
  const status = useApi<any>("/market/universe/status");
  const rankings = useApi<any>("/market/universe/rankings");
  const universe = useApi<any>("/market/universe");
  const dataHealth = useApi<any>("/market/data/status");
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<Row[]>([]);
  const [busy, setBusy] = useState(false);
  const [exclusionsOpen, setExclusionsOpen] = useState(false);
  const [exclusionQuery, setExclusionQuery] = useState("");
  const [exclusionExchange, setExclusionExchange] = useState("ALL");
  const [exclusionReason, setExclusionReason] = useState("ALL");
  const [exclusionCoverage, setExclusionCoverage] = useState("ALL");
  const [exclusionPage, setExclusionPage] = useState(0);

  const ranking = rankings.data?.combined || rankings.data?.rankings?.COMBINED || {};
  const coverage = ranking.coverage || {};
  const top: Row[] = Array.isArray(ranking.top) ? ranking.top : [];
  const bottom: Row[] = Array.isArray(ranking.bottom) ? ranking.bottom : [];
  const excludedListings: Row[] = Array.isArray(ranking.excluded) ? ranking.excluded : [];
  const combinedUniverse = universe.data?.combined || {};
  const excludedCompanies = useMemo<Row[]>(() => {
    // Without a stored ranking there is no ranked exclusion context; do not
    // pair a universe-only count with a zero listing total on an error page.
    if (!ranking.generated_at) return [];
    if (Array.isArray(ranking.excluded_companies) && ranking.excluded_companies.length) {
      return ranking.excluded_companies;
    }
    if (Array.isArray(combinedUniverse.companies) && combinedUniverse.companies.length) {
      return combinedUniverse.companies.filter((row: Row) => row.eligible === false);
    }
    return aggregateListingExclusions(excludedListings);
  }, [ranking.generated_at, ranking.excluded_companies, universe.data, excludedListings]);
  const exclusionCodeCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const row of excludedCompanies) {
      for (const code of exclusionCodesOf(row)) {
        counts[code] = (counts[code] || 0) + 1;
      }
    }
    return counts;
  }, [excludedCompanies]);
  const exclusionReasonOptions = useMemo(
    () => Object.keys(exclusionCodeCounts).sort((a, b) => a.localeCompare(b)),
    [exclusionCodeCounts],
  );
  const filteredExclusions = useMemo(() => {
    const needle = exclusionQuery.trim().toLowerCase();
    return excludedCompanies
      .filter((row) => {
        const searchable = [companyLabel(row), row.symbol, ...listingsOf(row).flatMap((listing) => [listing.symbol, listing.instrument_id])]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        if (needle && !searchable.includes(needle)) return false;
        if (exclusionExchange !== "ALL") {
          const wanted = exclusionExchange.toUpperCase();
          if (!listingsOf(row).some((listing) => String(listing.exchange || "").toUpperCase() === wanted)) {
            return false;
          }
        }
        if (exclusionCoverage !== "ALL" && exclusionCoverageOf(row) !== exclusionCoverage) {
          return false;
        }
        if (exclusionReason !== "ALL" && !exclusionCodesOf(row).includes(exclusionReason)) {
          return false;
        }
        return true;
      })
      .sort((a, b) => companyLabel(a).localeCompare(companyLabel(b), "en", { sensitivity: "base" }));
  }, [excludedCompanies, exclusionQuery, exclusionExchange, exclusionCoverage, exclusionReason]);
  const exclusionPageSize = 10;
  const exclusionPageCount = Math.max(1, Math.ceil(filteredExclusions.length / exclusionPageSize));
  const currentExclusionPage = Math.min(exclusionPage, exclusionPageCount - 1);
  const exclusionPageRows = filteredExclusions.slice(
    currentExclusionPage * exclusionPageSize,
    currentExclusionPage * exclusionPageSize + exclusionPageSize,
  );
  const slot = ranking.slot_report || {};
  const combinedReady = Boolean(ranking.generated_at);
  const companyCount = num(coverage.considered_companies, num(coverage.companies, num(ranking.considered, 0)));
  const excludedCompanyCount = excludedCompanies.length;
  const excludedListingCount = num(coverage.excluded_listings, excludedListings.length);
  const nseListings = num(coverage.nse_listings, 0);
  const bseListings = num(coverage.bse_listings, 0);
  const listingCount = num(coverage.listing_count, nseListings + bseListings);
  const eligibleCompanyCount = num(coverage.fresh_ranking_eligible_companies, num(coverage.eligible_companies, top.length));
  const dualListed = num(coverage.dual_listed_companies, 0);

  const members = useMemo(
    () =>
      arrayFrom(universe.data, "exchanges").flatMap((snapshot: Row) =>
        Array.isArray(snapshot.members) ? snapshot.members : [],
      ),
    [universe.data],
  );
  const selections = useMemo(
    () => members.filter((row: Row) => row.user_selected),
    [members],
  );
  const summary = useMemo(() => {
    const counts = status.data?.exchanges || {};
    return {
      nse: counts.NSE || {},
      bse: counts.BSE || {},
      combined: status.data?.combined || {},
      method: status.data?.combined_methodology_version || status.data?.methodology_version || "—",
    };
  }, [status.data]);

  const refreshAll = () => {
    rankings.refresh();
    universe.refresh();
    status.refresh();
    dataHealth.refresh();
  };

  const refreshRanking = async () => {
    setBusy(true);
    try {
      await apiPost("/market/universe/refresh", {});
      toast.push("Combined rankings recalculated from stored closed bars.", "success");
      refreshAll();
    } catch (error: any) {
      toast.push(error?.detail || "The ranking could not be refreshed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const search = async () => {
    setSearching(true);
    try {
      const body = await apiFetchSearch(query);
      setResults(body);
      if (!body.length) toast.push("No loaded NSE or BSE instrument matched that search.", "info");
    } catch (error: any) {
      toast.push(error?.detail || "Instrument search failed.", "error");
    } finally {
      setSearching(false);
    }
  };

  const add = async (row: Row) => {
    try {
      await apiPost("/market/universe/selections", {
        instrument_id: row.instrument_id,
        exchange: row.exchange,
      });
      toast.push(
        row.ranking_membership?.length
          ? `${row.symbol} was already ranked; both sources are now recorded on one instrument.`
          : `${row.symbol} added to the additional monitored universe.`,
        "success",
      );
      refreshAll();
    } catch (error: any) {
      toast.push(error?.detail || "The instrument could not be selected.", "error");
    }
  };

  const remove = async (row: Row) => {
    try {
      await apiDelete(`/market/universe/selections/${encodeURIComponent(row.instrument_id)}`);
      toast.push(
        row.ranking_membership?.length
          ? `${row.symbol} keeps its automatic ranking membership.`
          : `${row.symbol} removed from the additional universe.`,
        "success",
      );
      refreshAll();
    } catch (error: any) {
      toast.push(error?.detail || "The selection could not be removed.", "error");
    }
  };

  const feed = dataHealth.data?.ingestion_health || {};
  const feedErrors: string[] = Array.isArray(feed.errors) ? feed.errors : [];
  const feedState = String(feed.state || "");
  const healthTone = feedTone(feedState);
  const unsupported = knownUnsupportedText(feed);
  const sourceCounts = coverage.selected_sources || {};
  const snapshotMixed = Boolean(coverage.snapshot_mixed);
  const partial = Boolean(coverage.partial_coverage);
  const overlap = num(coverage.top_bottom_overlap, 0);

  return (
    <div className="page">
      <PageHeader
        eyebrow="Markets / Ranked universe"
        title={<>One universe, <em>one Top 20 and Bottom 20.</em></>}
        description="Both lists are cut from the same deduplicated NSE + BSE company universe, using the same composite score over the same stored closed daily bars. A ranking is a candidate list, never an instruction."
        meta={
          <>
            <span className="meta-item"><Layers3 size={13} /> methodology {summary.method}</span>
            <span className="meta-item"><ShieldAlert size={13} /> paper only</span>
            <span className="meta-item"><ListChecks size={13} /> {eligibleCompanyCount} fresh ranking-eligible companies · {companyCount} companies considered</span>
            <span className="meta-item"><ListChecks size={13} /> Top {top.length}/20 · Bottom {bottom.length}/20</span>
          </>
        }
        actions={
          <>
            <Button variant="ghost" icon={<RefreshCw size={14} />} onClick={refreshAll}>
              Refresh
            </Button>
            <Button variant="primary" icon={<RefreshCw size={14} />} loading={busy} onClick={refreshRanking}>
              Recalculate
            </Button>
          </>
        }
      />

      <Banner tone="info" title="Combined NSE + BSE universe, company counted once">
        A company listed on both exchanges appears once. Its NSE and BSE identifiers are preserved
        and both symbols are shown, but only one listing supplies the score. The source listing is
        chosen by data quality and freshness, never by its score, and the two exchanges&apos; prices
        and volumes are never blended. Only companies whose selected closed bar passes the five-day
        freshness gate are ranked; the validated historical listings shown on OrderBlock and
        TradingWatch are a different, broader population.
      </Banner>

      {snapshotMixed && (
        <Banner tone="warn" title="Mixed bar timestamps">
          The fresh ranking-eligible companies do not all share one bar timestamp. Each row carries its own
          <code> market_data_at</code>; the lists are still produced from the same snapshot refresh,
          but the lag is disclosed rather than hidden.
        </Banner>
      )}
      {overlap > 0 && (
        <Banner tone="warn" title="Top and Bottom overlap">
          {`${overlap} compan${overlap === 1 ? "y appears" : "ies appear"} in both lists because fewer than 40 companies passed the five-day freshness gate in this snapshot. Each list is still internally unique; the overlap is disclosed rather than hidden.`}
        </Banner>
      )}
      {partial && (
        <Banner tone="warn" title="Partial universe coverage">
          {excludedCompanyCount}{" "}
          {excludedCompanyCount === 1 ? "company" : "companies"} had no fresh ranking-eligible listing in this
          snapshot ({excludedListingCount} listing observations). They are excluded consistently
          from both lists; expand the exclusion register below to inspect each reason.
        </Banner>
      )}

      {dataHealth.error && (
        <ErrorBlock message={dataHealth.error.detail} onRetry={dataHealth.refresh} />
      )}
      {feedState && (feedState !== "healthy" || unsupported) && (
        <Banner
          tone={healthTone}
          title={feedTitle(feed)}
          action={
            <Button size="sm" variant="ghost" icon={<RefreshCw size={13} />} onClick={refreshAll}>
              Refresh health
            </Button>
          }
        >
          {`${feedDescription(feed)} ${coverageText(feed)} ${lastCycleText(feed, timeAgo)} ${latestOperationText(feed, timeAgo)}${unsupported ? ` ${unsupported}` : ""}${feedErrors.length > 0 ? ` ${feedErrors.join(" ")}` : ""}`}
        </Banner>
      )}

      <div className="metric-row">
        <Metric
          label="Fresh ranking-eligible companies"
          value={eligibleCompanyCount}
          help={`${companyCount} companies considered · ${top.length} top · ${bottom.length} bottom`}
          loading={rankings.loading && !combinedReady}
        />
        <Metric
          label="NSE / BSE listing observations"
          value={`${nseListings} / ${bseListings}`}
          help={`${dualListed} dual-listed companies are one company but two listings`}
          loading={rankings.loading && !combinedReady}
        />
        <Metric
          label="Excluded companies"
          value={excludedCompanyCount}
          help={`${excludedListingCount} listing observations had no fresh ranking-eligible listing`}
          tone={excludedCompanyCount ? "warn" : "good"}
          loading={rankings.loading && !combinedReady}
        />
        <Metric
          label="Selected source"
          value={`${num(sourceCounts.NSE, 0)} NSE / ${num(sourceCounts.BSE, 0)} BSE`}
          help="one listing per company; never blended"
          loading={rankings.loading && !combinedReady}
        />
        <Metric
          label="Snapshot bar"
          value={ranking.market_data_at ? timeAgo(ranking.market_data_at) : "not ranked"}
          help={ranking.market_data_at ? dateTime(ranking.market_data_at) : "run Recalculate"}
          loading={rankings.loading && !combinedReady}
        />
        <Metric
          label="List overlap"
          value={overlap}
          help="same company in both lists only when fewer than 40 pass the freshness gate"
          loading={rankings.loading && !combinedReady}
        />
      </div>

      {combinedReady && (
        <div className="methodology-grid">
          <div>
            <h4>Ranking metric</h4>
            <p>{ranking.ranking_metric || "Composite score (uni-1 weighted sum)"}</p>
          </div>
          <div>
            <h4>Period</h4>
            <p>{ranking.ranking_period || "Latest stored closed daily bar (1d)"}</p>
          </div>
          <div>
            <h4>Snapshot policy</h4>
            <p>{ranking.snapshot_policy || "One snapshot per refresh; stale bars excluded"}</p>
          </div>
        </div>
      )}

      {rankings.error && <ErrorBlock message={rankings.error.detail} onRetry={rankings.refresh} />}
      {status.error && <ErrorBlock message={status.error.detail} onRetry={status.refresh} />}

      {rankings.loading && !combinedReady ? (
        <Card>
          <CardHeader title="Reading the combined ranking" subtitle="One NSE + BSE universe and one stored snapshot" />
          <LoadingBlock rows={8} label="Reading fresh ranking-eligible companies and exclusions…" />
        </Card>
      ) : !combinedReady ? (
        <Card>
          <CardHeader
            title="Combined ranking not generated yet"
            subtitle="The stored snapshot predates the combined NSE + BSE universe"
            action={<Badge tone="warn">not ready</Badge>}
          />
          <EmptyState
            title="Run Recalculate"
            description="This rebuilds one combined NSE + BSE snapshot from stored closed bars. No live market or broker action is triggered."
          />
        </Card>
      ) : (
        <div className="dashboard-grid two">
          <Card>
            <CardHeader
              title="Combined Top 20"
              subtitle="Highest composite scores across NSE + BSE"
              action={<Badge tone="good">{top.length}</Badge>}
            />
            {rankings.loading ? (
              <LoadingBlock rows={5} label="Reading combined rankings…" />
            ) : (
              <RankingList
                rows={top}
                empty={slot.top?.reason || "Run a combined ranking refresh."}
                shortfall={slotShortfallText(slot.top)}
                onRemove={remove}
              />
            )}
          </Card>
          <Card>
            <CardHeader
              title="Combined Bottom 20"
              subtitle="Lowest composite scores across NSE + BSE"
              action={<Badge tone="bad">{bottom.length}</Badge>}
            />
            {rankings.loading ? (
              <LoadingBlock rows={5} label="Reading combined rankings…" />
            ) : (
              <RankingList
                rows={bottom}
                empty={slot.bottom?.reason || "Run a combined ranking refresh."}
                shortfall={slotShortfallText(slot.bottom)}
                onRemove={remove}
              />
            )}
          </Card>
        </div>
      )}

      <Card>
        <CardHeader
          title="Coverage reconciliation"
          subtitle="Company coverage and listing observations share one combined universe; dual-listed companies are not counted twice in the company total"
          action={<Badge tone="neutral">{companyCount} unique companies</Badge>}
        />
        <div className="coverage-table">
          <DataTable
            rows={[
              {
                exchange: "NSE",
              companies: num(summary.nse.combined_members, nseListings),
              listings: nseListings,
              eligible: num(summary.nse.combined_eligible_listings, num(summary.nse.slot_report?.top?.eligible, 0)),
              selected: num(sourceCounts.NSE, 0),
            },
            {
              exchange: "BSE",
              companies: num(summary.bse.combined_members, bseListings),
              listings: bseListings,
              eligible: num(summary.bse.combined_eligible_listings, num(summary.bse.slot_report?.top?.eligible, 0)),
              selected: num(sourceCounts.BSE, 0),
            },
          ]}
          rowKey={(row) => String(row.exchange)}
          columns={[
            { key: "exchange", label: "Exchange", render: (row) => <strong>{row.exchange}</strong> },
            { key: "companies", label: "Companies covered", align: "right" },
            { key: "listings", label: "Listing observations", align: "right" },
            { key: "eligible", label: "Fresh eligible listings", align: "right" },
            { key: "selected", label: "Selected scoring source", align: "right" },
          ]}
          />
        </div>
        <p className="rail-note coverage-reconciliation">
          {`${nseListings} NSE + ${bseListings} BSE listing observations = ${listingCount} total; ${companyCount} unique companies after deduplication. `}
          {`Dual-listed: ${dualListed} · NSE-only: ${num(coverage.nse_only_companies, 0)} · BSE-only: ${num(coverage.bse_only_companies, 0)}. `}
          {combinedReady
            ? `Snapshot bar ${dateTime(ranking.market_data_at)} (${timeAgo(ranking.market_data_at)}); generated ${dateTime(ranking.generated_at)}.`
            : "No combined snapshot is stored yet."}
        </p>
      </Card>

      <Card>
        <CardHeader
          title="Additional monitored universe"
          subtitle="Operator selections are listing-level; the combined ranking above still counts each company once"
          action={<Badge tone="neutral">{selections.length}</Badge>}
        />
        <div className="form-row additional-search">
          <SearchInput
            value={query}
            onChange={setQuery}
            placeholder="Search loaded NSE and BSE instruments"
          />
          <Button icon={<Search size={14} />} loading={searching} onClick={search}>
            Search
          </Button>
        </div>
        {results.length > 0 && (
          <DataTable
            rows={results}
            rowKey={(row) => row.instrument_id}
            columns={[
              { key: "symbol", label: "Instrument", render: (row) => <strong>{row.symbol}</strong> },
              { key: "name", label: "Name" },
              { key: "exchange", label: "Exchange" },
              { key: "price", label: "Last", render: (row) => money(row.price) },
              {
                key: "ranking_membership",
                label: "Ranking",
                render: (row) =>
                  row.ranking_membership?.length
                    ? row.ranking_membership
                        .map((item: Row) => `${title(item.list)} #${item.position}`)
                        .join(", ")
                    : "outside",
              },
              {
                key: "eligible",
                label: "Fresh ranking eligibility",
                render: (row) =>
                  row.eligible ? (
                    <Badge tone="good">fresh eligible</Badge>
                  ) : (
                    <Badge tone="warn">{row.eligibility}</Badge>
                  ),
              },
              {
                key: "action",
                label: "",
                render: (row) =>
                  row.user_selected ? (
                    <Badge tone="info">selected</Badge>
                  ) : (
                    <Button size="sm" icon={<Plus size={13} />} onClick={() => add(row)}>
                      Add
                    </Button>
                  ),
              },
            ]}
          />
        )}
        {selections.length > 0 ? (
          <RankingList rows={selections} onRemove={remove} />
        ) : (
          <p className="rail-note additional-empty">
            No operator-selected instrument yet. Search above to add one to this page.
          </p>
        )}
      </Card>

      <Card className="exclusion-card">
        <CardHeader
          title="Exclusion register"
          subtitle="One row per company, not per listing. Freshness eligibility is checked before scoring; a stale or incomplete company is never ranked."
          action={<Badge tone={excludedCompanyCount ? "warn" : "good"}>{excludedCompanyCount} companies</Badge>}
        />
        <div className="exclusion-summary">
          <p>
            <strong>{excludedCompanyCount} of {companyCount}</strong> companies have no fresh ranking-eligible listing in this snapshot.
            {" "}The {excludedListingCount} excluded listing observations collapse to the company rows below.
          </p>
          <div className="exclusion-codes" aria-label="Exclusion reasons">
            {exclusionReasonOptions.map((code) => (
              <Badge key={code} tone="warn">
                {code} · {exclusionCodeCounts[code]}
              </Badge>
            ))}
          </div>
        </div>
        {excludedCompanyCount ? (
          <details
            className="exclusion-disclosure"
            open={exclusionsOpen}
            onToggle={(event) => setExclusionsOpen(event.currentTarget.open)}
          >
            <summary>
              <span>Review excluded companies</span>
              <span className="exclusion-summary-count">{filteredExclusions.length} matching</span>
            </summary>
            <div className="exclusion-body">
              <div className="form-row exclusion-controls">
                <SearchInput
                  value={exclusionQuery}
                  onChange={(value) => {
                    setExclusionQuery(value);
                    setExclusionPage(0);
                  }}
                  placeholder="Search excluded company, symbol or instrument"
                />
                <SelectInput
                  value={exclusionExchange}
                  aria-label="Filter excluded companies by exchange"
                  onChange={(event) => {
                    setExclusionExchange(event.target.value);
                    setExclusionPage(0);
                  }}
                >
                  <option value="ALL">All exchanges</option>
                  <option value="NSE">Has NSE listing</option>
                  <option value="BSE">Has BSE listing</option>
                </SelectInput>
                <SelectInput
                  value={exclusionCoverage}
                  aria-label="Filter excluded companies by listing coverage"
                  onChange={(event) => {
                    setExclusionCoverage(event.target.value);
                    setExclusionPage(0);
                  }}
                >
                  <option value="ALL">All coverage</option>
                  <option value="DUAL">Dual-listed</option>
                  <option value="NSE_ONLY">NSE-only</option>
                  <option value="BSE_ONLY">BSE-only</option>
                </SelectInput>
                <SelectInput
                  value={exclusionReason}
                  aria-label="Filter excluded companies by reason"
                  onChange={(event) => {
                    setExclusionReason(event.target.value);
                    setExclusionPage(0);
                  }}
                >
                  <option value="ALL">All reasons</option>
                  {exclusionReasonOptions.map((code) => (
                    <option key={code} value={code}>
                      {code}
                    </option>
                  ))}
                </SelectInput>
              </div>
              {filteredExclusions.length ? (
                <>
                  <DataTable
                    rows={exclusionPageRows}
                    rowKey={(row) => String(row.company_key || row.symbol || row.instrument_id)}
                    compact
                    columns={[
                      {
                        key: "company",
                        label: "Company",
                        render: (row) => (
                          <div className="exclusion-company">
                            <strong>{companyLabel(row)}</strong>
                            <span>{row.symbol || row.instrument_id}</span>
                            <ListingSymbols row={row} />
                          </div>
                        ),
                      },
                      {
                        key: "coverage",
                        label: "Listings",
                        render: (row) => (
                          <div className="exclusion-badges">
                            {listingsOf(row).map((listing) => (
                              <Badge key={`${listing.exchange}-${listing.instrument_id}`} tone="warn">
                                {listing.exchange} · {listing.symbol || listing.instrument_id}
                              </Badge>
                            ))}
                          </div>
                        ),
                      },
                      {
                        key: "code",
                        label: "Reason",
                        render: (row) => (
                          <>
                            <div className="exclusion-badges">
                              {exclusionCodesOf(row).map((code) => (
                                <Badge key={code} tone="warn">
                                  {code}
                                </Badge>
                              ))}
                            </div>
                            <div className="exclusion-inline-detail">
                              {Array.from(
                                new Map<string, Row>(
                                  exclusionReasonsOf(row).map(
                                    (reason): [string, Row] => [
                                      `${reason.code}|${reason.detail}`,
                                      reason,
                                    ],
                                  ),
                                ).values(),
                              ).map((reason) => (
                                <span key={`${reason.code}-${reason.detail}`}>
                                  {reason.detail || "No further detail was recorded."}
                                </span>
                              ))}
                            </div>
                          </>
                        ),
                      },
                      {
                        key: "detail",
                        label: "Why it cannot be ranked",
                        render: (row) => (
                          <ul className="exclusion-reasons">
                            {Array.from(
                              new Map<string, Row>(
                                exclusionReasonsOf(row).map(
                                  (reason): [string, Row] => [
                                    `${reason.code}|${reason.detail}`,
                                    reason,
                                  ],
                                ),
                              ).values(),
                            ).map((reason) => (
                              <li key={`${reason.code}-${reason.detail}`}>
                                <span>{reason.detail || "No further detail was recorded."}</span>
                                {reason.exchange ? <em>{reason.exchange}</em> : null}
                              </li>
                            ))}
                          </ul>
                        ),
                      },
                    ]}
                  />
                  <div className="exclusion-footer">
                    <span>
                      Showing {currentExclusionPage * exclusionPageSize + 1}–
                      {Math.min(currentExclusionPage * exclusionPageSize + exclusionPageRows.length, filteredExclusions.length)} of{" "}
                      {filteredExclusions.length}
                    </span>
                    <div className="exclusion-pager">
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={currentExclusionPage === 0}
                        onClick={() => setExclusionPage((page) => Math.max(0, page - 1))}
                      >
                        Previous
                      </Button>
                      <span>Page {currentExclusionPage + 1} of {exclusionPageCount}</span>
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={currentExclusionPage >= exclusionPageCount - 1}
                        onClick={() => setExclusionPage((page) => Math.min(exclusionPageCount - 1, page + 1))}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                </>
              ) : (
                <EmptyState
                  title="No exclusion matches these filters"
                  description="Clear the search or choose another exchange, coverage or reason filter."
                />
              )}
            </div>
          </details>
        ) : (
          <EmptyState
            title="Nothing excluded"
            description="Every company in the combined universe had a fresh ranking-eligible NSE or BSE listing."
          />
        )}
      </Card>
    </div>
  );
}

async function apiFetchSearch(query: string): Promise<Row[]> {
  const { apiGet } = await import("../api");
  const body = await apiGet<any>(
    `/market/universe/instruments?query=${encodeURIComponent(query)}&limit=25`,
  );
  return arrayFrom(body, "instruments");
}
