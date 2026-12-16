/**
 * FD-09: stock, listing and fresh-ranking populations are distinct.
 *
 * These source-level contract tests fail if a page goes back to an ambiguous
 * label, stops binding a displayed count to its API field, or starts mixing the
 * historical-listing and fresh-ranking populations.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const market = source("../src/pages/MarketOverview.tsx");
const orderBlock = source("../src/pages/OrderBlock.tsx");
const tradingWatch = source("../src/pages/TradingWatch.tsx");
const rankings = source("../src/pages/Rankings.tsx");

test("Market binds quoted stocks and quoted listings to separate API fields", () => {
  assert.match(market, /summary\.quoted_stocks/);
  assert.match(market, /summary\.quoted_listings/);
  assert.match(market, /summary\.quotes_available_listings/);
  assert.match(market, /Quoted stocks/);
  assert.match(market, /Quoted listings/);
});

test("Market mover counts name both unique stocks and listing observations", () => {
  assert.match(market, /summary\.gainers_stocks/);
  assert.match(market, /summary\.gainers_listings/);
  assert.match(market, /summary\.losers_stocks/);
  assert.match(market, /summary\.losers_listings/);
  assert.match(market, /listing rows match/);
  assert.doesNotMatch(market, /Gainers <strong>\{summary\.quotes_available\}/);
});

test("desk coverage calls the validated-bar population historical listings", () => {
  for (const page of [orderBlock, tradingWatch]) {
    assert.match(page, /validated historical listings/);
  }
  assert.doesNotMatch(orderBlock, /\}\s+eligible\b/);
  assert.doesNotMatch(tradingWatch, /\}\s+eligible\b/);
});

test("rankings reserve eligibility for the fresh ranking population", () => {
  assert.match(rankings, /coverage\.fresh_ranking_eligible_companies/);
  assert.match(rankings, /Fresh ranking-eligible companies/);
  assert.match(rankings, /five-day freshness gate/);
  assert.match(rankings, /fresh ranking-eligible listing/);
  assert.match(rankings, /validated historical listings/);
  assert.match(rankings, /company counted once/);
  assert.doesNotMatch(rankings, /label="Eligible companies"/);
});

test("displayed population values are never hardcoded counts", () => {
  assert.doesNotMatch(rankings, />\s*3\s+eligible\s*</i);
  assert.doesNotMatch(rankings, /value=\{3\}/);
  assert.doesNotMatch(market, />\s*104\s*</);
  assert.doesNotMatch(market, />\s*154\s*</);
});
