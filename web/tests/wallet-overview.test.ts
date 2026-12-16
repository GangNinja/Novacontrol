import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  activePortfolioRows,
  fundingPreview,
  fundingSources,
  selectedFundingWallet,
  walletOverviewState,
  walletRoleLabel,
} from "../src/pages/walletOverview.ts";
import { horizonApi, horizonSlug } from "../src/lib.ts";
import {
  activePageId,
  portfolioSectionId,
  titleForRoute,
  workspaceForPage,
} from "../src/nav.ts";

const wallets = [
  {
    wallet_id: "wal_portfolio",
    role: "portfolio_book",
    owner: "novamarket:portfolio",
    funding_eligible: false,
    is_primary_operator: false,
    balance: { available: "20000.00" },
  },
  {
    wallet_id: "wal_acceptance",
    role: "acceptance",
    owner: "acceptance",
    funding_eligible: false,
    is_primary_operator: false,
    balance: { available: "30000.00" },
  },
  {
    wallet_id: "wal_user",
    role: "user",
    owner: "house",
    funding_eligible: true,
    is_primary_operator: false,
    balance: { available: "20000.00" },
  },
  {
    wallet_id: "wal_primary",
    role: "primary_operator",
    owner: "operator",
    funding_eligible: true,
    is_primary_operator: true,
    balance: { available: "5000.00" },
  },
];

test("funding choices exclude portfolio books, acceptance accounts and clearing", () => {
  const sources = fundingSources(wallets);
  assert.deepEqual(
    sources.map((wallet) => wallet.wallet_id),
    ["wal_primary", "wal_user"],
  );
  assert.equal(selectedFundingWallet(wallets, "wal_acceptance"), null);
  assert.equal(selectedFundingWallet(sources, "wal_primary")?.role, "primary_operator");
  assert.equal(walletRoleLabel("portfolio_book"), "Portfolio book");
  assert.equal(walletRoleLabel("acceptance"), "Acceptance test");
});

test("normal portfolio lists hide test and closed books", () => {
  const rows = activePortfolioRows([
    { portfolio_id: "pf_active", status: "active" },
    { portfolio_id: "pf_closed", status: "closed" },
    { portfolio_id: "pf_acceptance", status: "active", is_test: true },
  ]);
  assert.deepEqual(
    rows.map((row) => row.portfolio_id),
    ["pf_active"],
  );
});

test("selected-wallet balance alone decides the funding request", () => {
  const refused = fundingPreview("5000.00", "8000.00");
  assert.equal(refused.valid, false);
  assert.match(refused.error, /5000\.00/);
  assert.equal(refused.remaining, "5000.00");

  const accepted = fundingPreview("5000.00", "5000.00");
  assert.equal(accepted.valid, true);
  assert.equal(accepted.remaining, "0.00");

  const otherWallet = fundingPreview("20000.00", "8000.00");
  assert.equal(otherWallet.valid, true);
  assert.equal(otherWallet.remaining, "12000.00");
});

test("funding rejects zero, negative, NaN, comma and over-precision values", () => {
  for (const value of ["0", "-1", "NaN", "1,000", "10.001", ""]) {
    assert.equal(fundingPreview("5000.00", value).valid, false, value);
  }
  assert.equal(fundingPreview("5000.00", "10.01").valid, true);
});

test("the swing route alias resolves to the medium-term API horizon", () => {
  assert.equal(horizonApi("swing"), "medium_term");
  assert.equal(horizonApi("medium"), "medium_term");
  assert.equal(horizonApi("long-term"), "long_term");
});

test("the portfolio page requests only eligible funding wallets", () => {
  const source = readFileSync(new URL("../src/pages/Portfolios.tsx", import.meta.url), "utf8");
  assert.match(source, /\/market\/wallets\?purpose=funding/);
  assert.match(source, /fundingSources\(/);
  assert.match(source, /fundingPreview\(/);
  assert.match(source, /activePortfolioRows\(/);
  assert.match(source, /Available in selected wallet/);
  assert.match(source, /Remaining after funding/);
  assert.doesNotMatch(source, /funding_wallet_id: selectedWallet\.wallet_id/);
});

test("only a confirmed backend empty flag may show the create-wallet state", () => {
  const primary = { wallet_id: "wal_primary", role: "primary_operator" };
  assert.equal(walletOverviewState({ data: null, loading: true }), "loading");
  assert.equal(walletOverviewState({ data: null, loading: false }), "unavailable");
  assert.equal(walletOverviewState({ data: {}, loading: false }), "unavailable");
  assert.equal(
    walletOverviewState({
      data: { primary_wallet: primary, needs_primary: false },
      loading: false,
    }),
    "ready",
  );
  assert.equal(
    walletOverviewState({
      data: { primary_wallet: null, needs_primary: true },
      loading: false,
    }),
    "empty",
  );
  // A real wallet is never hidden behind a contradictory empty flag.
  assert.equal(
    walletOverviewState({
      data: { primary_wallet: primary, needs_primary: true },
      loading: false,
    }),
    "ready",
  );
  // A wallet object without an id cannot fund or render a hero card.
  assert.equal(
    walletOverviewState({ data: { primary_wallet: { label: "x" }, needs_primary: false }, loading: false }),
    "unavailable",
  );
});

test("a portfolio deep link never falls back to Dashboard tabs", () => {
  assert.equal(portfolioSectionId("swing"), "medium");
  assert.equal(activePageId("portfolios", "swing"), "portfolios/medium");
  assert.equal(workspaceForPage("portfolios", "swing").id, "portfolio");
  assert.equal(workspaceForPage("portfolios", "short").id, "portfolio");
  assert.equal(workspaceForPage("portfolios", "long").id, "portfolio");
  assert.equal(workspaceForPage("portfolios", "").id, "portfolio");
  assert.equal(workspaceForPage("portfolios", "unexpected").id, "portfolio");
  assert.equal(titleForRoute("portfolios", "swing"), "Swing Trading Portfolio");
  assert.equal(titleForRoute("portfolios", "short"), "Day Trading Portfolio");
  assert.equal(titleForRoute("portfolios", "long"), "Long-Term Portfolio");
  assert.equal(titleForRoute("portfolios", "unexpected"), "Portfolio");
});

test("portfolio route aliases match the page content horizon", () => {
  // Tab bar and page content share horizonSlug, so every alias lands on a tab.
  for (const [section, expected] of [
    ["swing", "medium"],
    ["swing-trading", "medium"],
    ["medium-term", "medium"],
    ["medium_term", "medium"],
    ["day", "short"],
    ["short-term", "short"],
    ["long-term", "long"],
    ["LONG", "long"],
    ["unexpected", "unexpected"],
    ["", "short"],
  ]) {
    assert.equal(portfolioSectionId(section), expected, section);
    // Nav and page content must agree for every alias, known or unknown.
    assert.equal(portfolioSectionId(section), horizonSlug(section) || "short", section);
    if (section) assert.equal(horizonApi(section), horizonApi(expected), section);
  }
});

test("the wallet page uses the consolidated overview and hides test accounts", () => {
  const source = readFileSync(new URL("../src/pages/Records.tsx", import.meta.url), "utf8");
  assert.match(source, /\/market\/wallet\/overview/);
  assert.match(source, /Internal accounts/);
  assert.match(source, /purpose=operator/);
  assert.match(source, /Acceptance and service wallets are excluded from normal funding choices/);
});
