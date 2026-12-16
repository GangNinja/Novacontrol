import { useEffect, useState } from "react";
import {
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Coins,
  History,
  Landmark,
  Plus,
  RefreshCw,
  Scale,
  ShieldCheck,
  WalletCards,
} from "lucide-react";
import { apiPost, newIdempotencyKey } from "../api";
import { useApi, useDocumentTitle, navigate } from "../hooks";
import {
  arrayFrom,
  dateTime,
  money,
  num,
  shortId,
  timeAgo,
  title,
} from "../lib";
import {
  Badge,
  Banner,
  Button,
  Card,
  CardHeader,
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorBlock,
  Field,
  LoadingBlock,
  Metric,
  Modal,
  Money,
  PageHeader,
  StatusBadge,
  TextInput,
  useToast,
} from "../components/ui";
import { walletOverviewState, walletRoleLabel } from "./walletOverview";

function walletBalance(wallet: any): string {
  return wallet?.balance?.available ?? wallet?.available_balance ?? wallet?.balance ?? "—";
}

export function WalletPage() {
  useDocumentTitle("NovaCoin Wallet");
  const toast = useToast();
  const overview = useApi<any>("/market/wallet/overview");
  const allWallets = useApi<any>("/market/wallets?limit=100");
  const [operation, setOperation] = useState<"deposit" | "withdraw" | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [label, setLabel] = useState("Primary operator wallet");
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const [saving, setSaving] = useState(false);
  const [reconcileOpen, setReconcileOpen] = useState(false);
  const [showInternal, setShowInternal] = useState(false);

  // Only the backend's explicit needs_primary flag may show "no wallet". A
  // slow, failed or shape-less response must never offer wallet creation.
  const walletState = walletOverviewState({
    data: overview.data,
    loading: overview.loading,
  });
  const primary = walletState === "ready" ? overview.data?.primary_wallet || null : null;
  const primaryId = primary?.wallet_id || "";
  const totals = overview.data?.totals || {};
  const allocations = arrayFrom(overview.data, "allocations");
  const books = arrayFrom(overview.data, "books");
  const recent = arrayFrom(overview.data, "recent_transactions");
  const reconciliation = overview.data?.reconciliation;
  const reconciliationStatus = String(overview.data?.reconciliation_status || "not_run");
  const walletCounts = overview.data?.wallet_counts || {};
  const walletRows = arrayFrom(allWallets.data, "wallets");
  const internalRows = walletRows.filter((wallet) => !wallet.is_primary_operator);
  const sourceKind = (book: any): string => String(book.funding_kind || "internal");
  const operatorFunded = num(totals.operator_allocated_capital);
  const clearingFunded = num(totals.clearing_funded_capital);
  const sourceLabel = (book: any): string => {
    if (book.funding_label) return String(book.funding_label);
    const source = walletRows.find((wallet) => wallet.wallet_id === book.funding_wallet_id);
    if (!source) return "Unknown source";
    return source.label || (source.role === "primary_operator" ? "Primary operator wallet" : source.owner) || source.wallet_id;
  };
  const sourceNote = (book: any): string => {
    const kind = sourceKind(book);
    return kind === "operator" ? "Operator-funded" : kind === "clearing" ? "Clearing liquidity · internal" : "Internal transfer";
  };
  const transactions = useApi<any>(
    primaryId ? `/market/wallets/${encodeURIComponent(primaryId)}/transactions?limit=10` : null,
  );

  useEffect(() => {
    if (!primaryId) setShowInternal(false);
  }, [primaryId]);

  const createPrimary = async () => {
    setSaving(true);
    try {
      const result = await apiPost<any>("/market/wallets", {
        owner: "operator",
        label: label.trim() || "Primary operator wallet",
      });
      toast.push("Primary operator wallet created.", "success");
      setCreateOpen(false);
      overview.refresh();
      allWallets.refresh();
      if (result?.wallet?.wallet_id) {
        transactions.refresh();
      }
    } catch (error: any) {
      toast.push(error?.detail || "The primary wallet could not be created.", "error");
    } finally {
      setSaving(false);
    }
  };

  const runOperation = async () => {
    if (!operation || !primaryId) return;
    setSaving(true);
    try {
      await apiPost(`/market/wallets/${encodeURIComponent(primaryId)}/${operation}`, {
        amount,
        reference,
        description: `${operation} from the standalone NovaMarket desk`,
        idempotency_key: newIdempotencyKey(`web-${operation}`),
      });
      toast.push(`Simulated ${operation} posted to the primary wallet.`, "success");
      setOperation(null);
      setAmount("");
      setReference("");
      overview.refresh();
      transactions.refresh();
      allWallets.refresh();
    } catch (error: any) {
      toast.push(error?.detail || `The ${operation} was refused.`, "error");
    } finally {
      setSaving(false);
    }
  };

  const reconcile = async () => {
    setSaving(true);
    try {
      const result = await apiPost<any>("/market/wallet/reconcile", {});
      toast.push(
        result?.ok === false
          ? "Reconciliation reported an issue."
          : "All wallets reconciled against their ledger entries.",
        result?.ok === false ? "error" : "success",
      );
      setReconcileOpen(false);
      overview.refresh();
    } catch (error: any) {
      toast.push(error?.detail || "The reconciliation could not run.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="page" data-wallet-state={walletState}>
      <PageHeader
        eyebrow="Financial records / Wallet"
        title={<>One primary wallet, <em>with its books below it.</em></>}
        description="The primary operator wallet is the only spendable account. Portfolio books are accounting records under it; each book's funding source is explicit, and clearing-funded book capital is not operator cash."
        meta={
          <>
            <span className="meta-item"><WalletCards size={13} /> {walletState === "ready" ? "Primary wallet" : walletState === "empty" ? "No primary wallet" : walletState === "loading" ? "Checking wallet…" : "Wallet data unavailable"}</span>
            <span className="meta-item"><Scale size={13} /> {overview.data?.wallet_total ?? (walletState === "loading" ? "…" : "—")} ledger accounts</span>
            <span className="meta-item"><ShieldCheck size={13} /> {reconciliationStatus === "ok" ? "Reconciled" : reconciliationStatus === "issue" ? "Reconciliation issue" : "Reconciliation not run"}</span>
          </>
        }
        actions={
          <>
            <Button variant="ghost" icon={<RefreshCw size={14} />} onClick={() => { overview.refresh(); allWallets.refresh(); transactions.refresh(); }}>Refresh</Button>
            <Button variant="secondary" icon={<Scale size={14} />} onClick={() => setReconcileOpen(true)} disabled={!primaryId}>Reconcile</Button>
            {walletState === "empty" && <Button variant="primary" icon={<Plus size={15} />} onClick={() => setCreateOpen(true)}>Create primary wallet</Button>}
          </>
        }
      />
      <Banner tone="info" title="One spendable account, separate accounting books">
        Cash in the primary wallet is available to fund a portfolio. Allocated capital sits in the portfolio's own book. Clearing-funded book capital is internal paper liquidity, not operator cash. The screen adds the records for reporting, but it does not merge them into one legal or accounting wallet.
      </Banner>
      {walletState === "ready" && overview.error && (
        <ErrorBlock message={`${overview.error.detail} The wallet shown is the last good response.`} onRetry={overview.refresh} />
      )}

      {walletState === "loading" ? (
        <LoadingBlock rows={3} label="Reading the primary wallet…" />
      ) : walletState === "unavailable" ? (
        <Card>
          <EmptyState
            icon={<WalletCards size={24} />}
            title="The primary wallet could not be confirmed"
            description={`${overview.error?.detail || "The API did not return a readable wallet overview."} This is not proof that no wallet exists, so no create action is offered. Retry before you change anything.`}
            action={<Button variant="secondary" icon={<RefreshCw size={14} />} onClick={() => overview.refresh()}>Retry the wallet</Button>}
          />
        </Card>
      ) : walletState === "empty" ? (
        <Card>
          <EmptyState
            icon={<WalletCards size={24} />}
            title="No primary operator wallet"
            description="The backend confirms that no primary wallet exists. Create one primary wallet. Portfolio books and test accounts are not funding sources."
            action={<Button variant="primary" onClick={() => setCreateOpen(true)}>Create primary wallet</Button>}
          />
        </Card>
      ) : primary ? (
        <>
          <div className="wallet-summary-grid">
            <Card className="wallet-hero-card">
              <div className="hero-topline"><span className="eyebrow">Available cash</span><StatusBadge value={primary.status} /></div>
              <div className="wallet-balance">{money(walletBalance(primary))}<small>NC</small></div>
              <div className="wallet-owner">{primary.label || "Primary operator wallet"} <span>·</span> {primary.wallet_id}</div>
              <div className="wallet-actions">
                <Button variant="primary" icon={<ArrowDownLeft size={14} />} onClick={() => setOperation("deposit")}>Deposit</Button>
                <Button variant="secondary" icon={<ArrowUpRight size={14} />} onClick={() => setOperation("withdraw")}>Withdraw</Button>
                <Button variant="ghost" icon={<BookOpen size={14} />} onClick={() => navigate("ledger")}>Open ledger</Button>
              </div>
              <div className="wallet-facts">
                <div><span>Currency</span><strong>INR / NC</strong></div>
                <div><span>Balance model</span><strong>Double-entry</strong></div>
                <div><span>Last updated</span><strong>{timeAgo(primary.updated_at)}</strong></div>
              </div>
            </Card>
            <Metric label="Operator capital" value={money(totals.operator_capital ?? totals.total_capital)} help={`Primary cash plus operator-funded book value. ${money(clearingFunded)} of separate clearing-funded paper liquidity is excluded.`} tone="accent" icon={<Landmark size={16} />} />
            <Metric label="Allocated operator capital" value={money(totals.operator_allocated_capital ?? totals.allocated_capital)} help={`Current operator-funded book value across ${books.length} book${books.length === 1 ? "" : "s"}; clearing-funded books are separate`} icon={<WalletCards size={16} />} />
            <Metric label="Unallocated cash" value={money(totals.unallocated_cash)} help="Available in the primary wallet" icon={<Coins size={16} />} />
          </div>

          <div className="wallet-detail-grid">
            <Card>
              <CardHeader title="Allocation by horizon" subtitle="Book cash and value by horizon; funding provenance is explicit" />
              <div className="wallet-allocation-list">
                {allocations.map((row) => (
                  <div className="wallet-allocation-row" key={row.horizon}>
                    <div><strong>{row.label}</strong><small>{row.count} book{row.count === 1 ? "" : "s"} · cash {money(row.cash)}</small></div>
                    <div><span>Initial</span><strong>{money(row.allocated)}</strong></div>
                    <div><span>Book value</span><strong>{money(row.value)}</strong></div>
                    <div><span>Operator / clearing</span><strong>{money(row.operator_allocated)} / {money(row.clearing_allocated)}</strong></div>
                  </div>
                ))}
              </div>
              <div className="funding-balance-row"><div><span>Operator-funded book capital</span><strong>{money(operatorFunded)}</strong></div><div><span>Clearing-funded book capital</span><strong>{money(clearingFunded)}</strong><small className="table-sub">Internal paper liquidity; not operator cash</small></div></div>
            </Card>
            <Card>
              <CardHeader title="Portfolio books" subtitle="Accounting records with explicit funding provenance" action={<Badge tone="neutral">{books.length}</Badge>} />
              <DataTable
                rows={books}
                rowKey={(row) => row.portfolio_id}
                empty={<EmptyState title="No portfolio books" description="A funded book appears here after the primary wallet funds it." />}
                columns={[
                  { key: "name", label: "Book", render: (row) => <div><strong>{row.name || row.portfolio_id}</strong><small className="table-sub">{title(row.horizon)}</small></div> },
                  { key: "source", label: "Funding source", render: (row) => <div><strong>{sourceLabel(row)}</strong><small className="table-sub">{sourceNote(row)}</small></div> },
                  { key: "allocated", label: "Initial capital", align: "right", render: (row) => <Money value={row.allocated} /> },
                  { key: "value", label: "Book value", align: "right", render: (row) => <Money value={row.value} /> },
                  { key: "cash", label: "Cash", align: "right", render: (row) => <Money value={row.cash} /> },
                  { key: "status", label: "State", render: (row) => <StatusBadge value={row.status} /> },
                ]}
              />
            </Card>
          </div>

          <div className="dashboard-grid">
            <Card>
              <CardHeader title="Recent transactions" subtitle="Latest movements in the primary wallet" action={<button type="button" className="text-link" onClick={() => navigate("transactions")}>All transactions <ArrowRight size={13} /></button>} />
              {transactions.loading ? <LoadingBlock rows={3} label="Reading transactions…" /> : (
                <DataTable
                  rows={recent}
                  rowKey={(row) => row.transaction_id}
                  empty={<EmptyState title="No transactions" description="Deposits and funding transfers appear only after the ledger posts them." />}
                  columns={[
                    { key: "created_at", label: "When", render: (row) => dateTime(row.created_at) },
                    { key: "transaction_type", label: "Type", render: (row) => <Badge tone={row.transaction_type === "deposit" ? "good" : row.transaction_type === "withdrawal" ? "bad" : "info"}>{title(row.transaction_type)}</Badge> },
                    { key: "amount", label: "Amount", align: "right", render: (row) => <Money value={row.amount} /> },
                    { key: "reference", label: "Reference", render: (row) => row.reference || row.description || "—" },
                  ]}
                />
              )}
            </Card>
            <Card>
              <CardHeader title="Balance reconciliation" subtitle="The ledger is the source of truth" action={<Badge tone={reconciliationStatus === "ok" ? "good" : reconciliationStatus === "issue" ? "bad" : "neutral"}>{reconciliationStatus === "ok" ? "Reconciled" : reconciliationStatus === "issue" ? "Issue" : "Not run"}</Badge>} />
              <div className="contract-list">
                <div><CheckCircle2 size={15} /><span>Every wallet balance is recomputed from its immutable ledger entries.</span></div>
                <div><CheckCircle2 size={15} /><span>Funding is one atomic transfer from the selected wallet to the selected book.</span></div>
                <div><CheckCircle2 size={15} /><span>Acceptance and service wallets are excluded from normal funding choices.</span></div>
              </div>
              <div className="wallet-reconcile-footer">
                <span>{reconciliation?.checked_at ? `Last checked ${dateTime(reconciliation.checked_at)}` : "No reconciliation has been run in this process."}</span>
                <Button size="sm" variant="secondary" icon={<Scale size={13} />} onClick={() => setReconcileOpen(true)}>Run reconciliation</Button>
              </div>
            </Card>
          </div>
        </>
      ) : null}

      {overview.data ? (
      <Card>
        <CardHeader
          title="Internal accounts"
          subtitle="Diagnostic view. Acceptance, clearing and portfolio-book accounts stay intact but are not normal funding sources."
          action={<Button size="sm" variant="ghost" onClick={() => setShowInternal((value) => !value)}>{showInternal ? "Hide" : "Show"} internal accounts</Button>}
        />
        {showInternal ? (
          <DataTable
            rows={internalRows}
            rowKey={(row) => row.wallet_id}
            empty={<EmptyState title="No internal accounts" description="Only the primary wallet exists." />}
            columns={[
              { key: "label", label: "Account", render: (row) => <div><strong>{row.label || row.owner || "Account"}</strong><small className="table-sub">{shortId(row.wallet_id, 16)}</small></div> },
              { key: "owner", label: "Owner", render: (row) => row.owner || "—" },
              { key: "role", label: "Role", render: (row) => <Badge tone={row.role === "acceptance" ? "warn" : "neutral"}>{walletRoleLabel(row.role)}</Badge> },
              { key: "balance", label: "Available", align: "right", render: (row) => <Money value={walletBalance(row)} /> },
              { key: "status", label: "State", render: (row) => <StatusBadge value={row.status} /> },
            ]}
          />
        ) : (
          <div className="wallet-internal-summary">
            <span>{walletCounts.primary_operator || 0} primary</span>
            <span>{walletCounts.portfolio_book || 0} portfolio books</span>
            <span>{walletCounts.acceptance || 0} acceptance/test</span>
            <span>{walletCounts.clearing || 0} clearing</span>
            <span>{walletCounts.user || 0} other user</span>
          </div>
        )}
      </Card>
      ) : null}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create the primary operator wallet"
        description="The primary wallet is unique. It opens with a zero balance; funds enter only through an explicit simulated deposit."
        footer={<><Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button><Button variant="primary" loading={saving} onClick={createPrimary}>Create primary wallet</Button></>}
      >
        <Field label="Label"><TextInput value={label} onChange={(event) => setLabel(event.target.value)} placeholder="Primary operator wallet" /></Field>
        <div className="inline-warning">No real money, bank account or broker is connected.</div>
      </Modal>

      <Modal
        open={!!operation}
        onClose={() => setOperation(null)}
        title={operation === "deposit" ? "Deposit simulated NovaCoin" : "Withdraw simulated NovaCoin"}
        description="The backend validates precision, idempotency and available funds before posting the ledger transaction."
        footer={<><Button variant="ghost" onClick={() => setOperation(null)}>Cancel</Button><Button variant="primary" loading={saving} disabled={!amount.trim()} onClick={runOperation}>{operation === "deposit" ? "Post deposit" : "Post withdrawal"}</Button></>}
      >
        <Field label="Amount (NC / INR)" hint="Up to 2 decimal places; floats are never accepted by the ledger."><TextInput value={amount} onChange={(event) => setAmount(event.target.value)} inputMode="decimal" placeholder="0.00" /></Field>
        <Field label="Reference"><TextInput value={reference} onChange={(event) => setReference(event.target.value)} placeholder="Optional reference" /></Field>
        <div className="inline-warning">This operation posts to the simulated ledger and is recorded in the audit trail.</div>
      </Modal>

      <ConfirmDialog
        open={reconcileOpen}
        title="Reconcile every wallet?"
        description="The backend recomputes each wallet from its ledger entries and checks that NC is conserved. It does not move funds."
        confirmLabel="Run reconciliation"
        tone="primary"
        busy={saving}
        onConfirm={reconcile}
        onClose={() => setReconcileOpen(false)}
      />
    </div>
  );
}

export function TransactionsPage() {
  useDocumentTitle("Transaction History");
  const wallets = useApi<any>("/market/wallets?purpose=operator&limit=100");
  const [walletId, setWalletId] = useState("");
  const [type, setType] = useState("");
  const rows = arrayFrom(wallets.data, "wallets");
  useEffect(() => { if (!walletId && rows.length) setWalletId(rows[0].wallet_id); }, [rows, walletId]);
  const transactions = useApi<any>(walletId ? `/market/wallets/${encodeURIComponent(walletId)}/transactions?limit=200` : null);
  const txRows = arrayFrom(transactions.data, "transactions").filter((row) => !type || row.transaction_type === type);
  return (
    <div className="page">
      <PageHeader eyebrow="Financial records / Transactions" title={<>Every posted movement, <em>with its reference.</em></>} description="Transaction history is read from the wallet ledger. Reversals are visible as mirrored records and never rewrite the original." actions={<Button variant="ghost" icon={<RefreshCw size={14} />} onClick={transactions.refresh}>Refresh</Button>} />
      <Banner tone="info" title="Normal operator accounts only">Acceptance and isolated-service wallets are hidden here. Use the wallet diagnostic view when you need the full ledger inventory.</Banner>
      <div className="filter-row"><select className="select-input" value={walletId} onChange={(event) => setWalletId(event.target.value)} aria-label="Wallet"><option value="">Choose a wallet…</option>{rows.map((wallet) => <option key={wallet.wallet_id} value={wallet.wallet_id}>{wallet.label || wallet.owner} · {money(walletBalance(wallet))}</option>)}</select><select className="select-input" value={type} onChange={(event) => setType(event.target.value)} aria-label="Transaction type"><option value="">All types</option>{["deposit", "withdrawal", "transfer", "reversal", "adjustment"].map((item) => <option key={item} value={item}>{title(item)}</option>)}</select><Badge tone="neutral">{txRows.length} shown</Badge></div>
      <Card><CardHeader title="Transactions" subtitle={walletId ? `Wallet ${walletId}` : "Select a wallet"} />{transactions.loading ? <LoadingBlock rows={5} label="Reading transaction history…" /> : transactions.error ? <ErrorBlock message={transactions.error.detail} onRetry={transactions.refresh} /> : <DataTable rows={txRows} rowKey={(row) => row.transaction_id} empty={<EmptyState icon={<History size={22} />} title="No transactions" description="The selected wallet has no posted movements." />} columns={[{ key: "created_at", label: "Posted", render: (row) => dateTime(row.created_at), sortable: true }, { key: "transaction_id", label: "Reference", render: (row) => <span className="mono-small">{shortId(row.transaction_id, 18)}</span> }, { key: "transaction_type", label: "Type", render: (row) => <Badge tone={row.transaction_type === "deposit" ? "good" : row.transaction_type === "withdrawal" ? "bad" : "info"}>{title(row.transaction_type)}</Badge> }, { key: "amount", label: "Amount", align: "right", render: (row) => <Money value={row.amount} /> }, { key: "status", label: "State", render: (row) => <StatusBadge value={row.status || "posted"} /> }, { key: "reference", label: "Reference / note", render: (row) => row.reference || row.description || "—" }, { key: "reversed_by", label: "Reversed by", render: (row) => (row.reversed_by_transaction_id || row.reversed_by) ? shortId(row.reversed_by_transaction_id || row.reversed_by, 14) : "—" }]} />}</Card>
    </div>
  );
}

export function LedgerPage() {
  useDocumentTitle("Ledger");
  const toast = useToast();
  const wallets = useApi<any>("/market/wallets?purpose=operator&limit=100");
  const [walletId, setWalletId] = useState("");
  const [reconcileOpen, setReconcileOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const rows = arrayFrom(wallets.data, "wallets");
  useEffect(() => { if (!walletId && rows.length) setWalletId(rows[0].wallet_id); }, [rows, walletId]);
  const ledger = useApi<any>(walletId ? `/market/wallets/${encodeURIComponent(walletId)}/ledger?limit=200` : null);
  const wallet = rows.find((row) => row.wallet_id === walletId);
  const reconcile = async () => {
    setSaving(true);
    try {
      await apiPost(`/market/wallets/${encodeURIComponent(walletId)}/reconcile`, {});
      toast.push("Wallet reconciled against its immutable entries.", "success");
      setReconcileOpen(false);
      ledger.refresh();
    } catch (error: any) { toast.push(error?.detail || "Reconciliation failed.", "error"); } finally { setSaving(false); }
  };
  return (
    <div className="page">
      <PageHeader eyebrow="Financial records / Ledger" title={<>An append-only record, <em>not an editable balance.</em></>} description="Every entry has a direction, amount, running balance and sequence. Reconciliation is a read of the ledger, not a rewrite of the balance." actions={<><Button variant="ghost" icon={<RefreshCw size={14} />} onClick={ledger.refresh}>Refresh</Button><Button variant="secondary" icon={<Scale size={14} />} onClick={() => setReconcileOpen(true)} disabled={!walletId}>Reconcile wallet</Button></>} />
      <Banner tone="info" title="Normal operator accounts only">Acceptance and isolated-service wallets are hidden here. Portfolio books remain visible because they hold allocated capital.</Banner>
      <div className="filter-row"><select className="select-input" value={walletId} onChange={(event) => setWalletId(event.target.value)} aria-label="Wallet"><option value="">Choose a wallet…</option>{rows.map((item) => <option key={item.wallet_id} value={item.wallet_id}>{item.label || item.owner} · {money(walletBalance(item))}</option>)}</select><Badge tone="info">1 NC = ₹1</Badge></div>
      {wallet && <div className="metric-grid metric-grid-four"><Metric label="Available" value={money(walletBalance(wallet))} icon={<Coins size={16} />} tone="accent" /><Metric label="Reserved" value={money(wallet.balance?.reserved)} help="NM-03 holds no reserves" /><Metric label="Entries" value={ledger.data?.total ?? arrayFrom(ledger.data, "entries").length} help="Append-only" /><Metric label="Status" value={<StatusBadge value={wallet.status} />} help={wallet.owner} /></div>}
      <Card><CardHeader title="Ledger entries" subtitle="Oldest first, with running balance" />{ledger.loading ? <LoadingBlock rows={5} label="Reading immutable entries…" /> : ledger.error ? <ErrorBlock message={ledger.error.detail} onRetry={ledger.refresh} /> : <DataTable rows={arrayFrom(ledger.data, "entries")} rowKey={(row) => row.entry_id} empty={<EmptyState icon={<BookOpen size={22} />} title="No ledger entries" description="A newly created wallet has no entries until funds are deposited." />} columns={[{ key: "created_at", label: "Posted", render: (row) => dateTime(row.created_at), sortable: true }, { key: "sequence", label: "Seq", align: "right", render: (row) => row.sequence ?? "—" }, { key: "entry_type", label: "Type", render: (row) => <Badge tone="neutral">{title(row.entry_type)}</Badge> }, { key: "direction", label: "Direction", render: (row) => <Badge tone={row.direction === "credit" ? "good" : "bad"}>{title(row.direction)}</Badge> }, { key: "amount", label: "Amount", align: "right", render: (row) => <Money value={row.amount} /> }, { key: "signed_amount", label: "Signed", align: "right", render: (row) => <Money value={row.signed_amount} /> }, { key: "balance_after", label: "Balance after", align: "right", render: (row) => <Money value={row.balance_after} /> }, { key: "reference", label: "Reference", render: (row) => row.reference || row.description || "—" }, { key: "entry_id", label: "Entry", render: (row) => <span className="mono-small">{shortId(row.entry_id, 14)}</span> }]} />}</Card>
      <ConfirmDialog open={reconcileOpen} title="Reconcile this wallet?" description="The backend recomputes the balance from every entry and reports any difference. It does not alter posted entries." confirmLabel="Reconcile" tone="primary" busy={saving} onConfirm={reconcile} onClose={() => setReconcileOpen(false)} />
    </div>
  );
}
