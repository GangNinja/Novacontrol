export type WalletRow = Record<string, any>;

/**
 * Whether the wallet overview is safe to render as "no primary wallet".
 *
 * A missing payload is not proof that a wallet does not exist. Only the
 * backend's explicit `needs_primary` flag may show the empty state and the
 * create action; loading, an error or an unrecognised body must fail closed.
 */
export type WalletOverviewState = "loading" | "empty" | "ready" | "unavailable";

export function walletOverviewState(input: {
  data: unknown;
  loading: boolean;
}): WalletOverviewState {
  const body = input.data;
  if (body && typeof body === "object") {
    const overview = body as WalletRow;
    const primary = overview.primary_wallet;
    // A real wallet wins over the empty flag: never offer to create one over an
    // id that already exists. A wallet object without an id is not usable.
    if (primary && typeof primary === "object" && String(primary.wallet_id || "").trim()) {
      return "ready";
    }
    if (overview.needs_primary === true) return "empty";
    return "unavailable";
  }
  return input.loading ? "loading" : "unavailable";
}

export function walletRoleLabel(role: unknown): string {
  switch (String(role || "")) {
    case "primary_operator":
      return "Primary operator";
    case "portfolio_book":
      return "Portfolio book";
    case "clearing":
      return "Clearing account";
    case "acceptance":
      return "Acceptance test";
    case "service_environment":
      return "Service environment";
    case "system":
      return "System";
    case "user":
      return "User wallet";
    default:
      return "Other";
  }
}

export function activePortfolioRows(rows: WalletRow[]): WalletRow[] {
  return rows.filter(
    (row) =>
      row?.is_test !== true &&
      String(row?.status || "").trim().toLowerCase() !== "closed",
  );
}

export function fundingSources(wallets: WalletRow[]): WalletRow[] {
  return wallets
    .filter((wallet) => wallet?.funding_eligible === true)
    .filter((wallet) => ["primary_operator", "user"].includes(String(wallet?.role || "")))
    .sort((left, right) => {
      const leftPrimary = left?.is_primary_operator === true ? 0 : 1;
      const rightPrimary = right?.is_primary_operator === true ? 0 : 1;
      if (leftPrimary !== rightPrimary) return leftPrimary - rightPrimary;
      return String(left?.wallet_id || "").localeCompare(String(right?.wallet_id || ""));
    });
}

export function selectedFundingWallet(
  wallets: WalletRow[],
  walletId: string,
): WalletRow | null {
  return (
    wallets.find(
      (wallet) =>
        String(wallet?.wallet_id || "") === walletId && wallet?.funding_eligible === true,
    ) || null
  );
}

function parsePaise(value: unknown): bigint | null {
  const text = String(value ?? "").trim();
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return null;
  const [whole, fraction = ""] = text.split(".");
  return BigInt(whole) * 100n + BigInt((fraction + "00").slice(0, 2));
}

function formatPaise(value: bigint): string {
  const whole = value / 100n;
  const fraction = value % 100n;
  return `${whole}.${fraction.toString().padStart(2, "0")}`;
}

export type FundingPreview = {
  valid: boolean;
  available: string;
  requested: string;
  remaining: string;
  error: string;
};

export function fundingPreview(available: unknown, amount: unknown): FundingPreview {
  const availablePaise = parsePaise(available);
  const requestedPaise = parsePaise(amount);
  const availableText = availablePaise === null ? "0.00" : formatPaise(availablePaise);
  if (requestedPaise === null) {
    return {
      valid: false,
      available: availableText,
      requested: "",
      remaining: availableText,
      error: "Enter a positive amount with at most 2 decimal places.",
    };
  }
  if (requestedPaise <= 0n) {
    return {
      valid: false,
      available: availableText,
      requested: formatPaise(requestedPaise),
      remaining: availableText,
      error: "The funding amount must be greater than zero.",
    };
  }
  if (availablePaise === null) {
    return {
      valid: false,
      available: availableText,
      requested: formatPaise(requestedPaise),
      remaining: availableText,
      error: "The selected wallet has no readable available balance.",
    };
  }
  if (requestedPaise > availablePaise) {
    return {
      valid: false,
      available: availableText,
      requested: formatPaise(requestedPaise),
      remaining: availableText,
      error: `The selected wallet has ${availableText} NC available. It cannot fund ${formatPaise(requestedPaise)} NC.`,
    };
  }
  return {
    valid: true,
    available: availableText,
    requested: formatPaise(requestedPaise),
    remaining: formatPaise(availablePaise - requestedPaise),
    error: "",
  };
}
