/**
 * NM-AUD-10 regression: the Markets page must not start provider ingestion
 * on mount, on a timer, or on navigation. Ingestion runs only from the two
 * explicit operator buttons.
 *
 * Runs with Node's built-in runner (`node --test tests/*.test.ts`), the same
 * runner as the other web tests. The browser acceptance is recorded separately.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = readFileSync(
  new URL("../src/pages/MarketOverview.tsx", import.meta.url),
  "utf8",
);

/** Return the body of the React effect that contains the given snippet, if any. */
function effectBodies(text: string): string[] {
  const bodies: string[] = [];
  const pattern = /useEffect\(\(\)\s*=>\s*\{/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(text))) {
    let depth = 1;
    let index = match.index + match[0].length;
    while (index < text.length && depth > 0) {
      const char = text[index];
      if (char === "{") depth += 1;
      if (char === "}") depth -= 1;
      index += 1;
    }
    bodies.push(text.slice(match.index, index));
  }
  return bodies;
}

test("no effect on the Markets page calls the provider ingestion endpoint", () => {
  for (const body of effectBodies(source)) {
    assert.doesNotMatch(body, /\/market\/data\/ingest/);
    assert.doesNotMatch(body, /refresh=true/);
  }
});

test("no effect or timer on the Markets page triggers a provider fetch", () => {
  for (const body of effectBodies(source)) {
    assert.doesNotMatch(body, /apiPost|apiGet\([^)]*refresh=true/);
  }
});

test("automatic quote polling reads the stored quote only", () => {
  const quoteLine = source.match(/const quotePath = [^;]+;/)?.[0] ?? "";
  assert.ok(quoteLine, "quotePath must be defined");
  assert.doesNotMatch(quoteLine, /refresh=true/);
  assert.match(quoteLine, /\/market\/data\/quote\//);
});

test("ingestion is reachable only from the explicit fetch handler", () => {
  const sites = source.split("/market/data/ingest").length - 1;
  assert.equal(sites, 1, "exactly one ingest call site is expected");
  const fetchLatest = source.indexOf("const fetchLatest = async");
  const ingest = source.indexOf("/market/data/ingest");
  assert.ok(fetchLatest > 0 && ingest > fetchLatest, "ingest must sit inside fetchLatest");
});

test("the quote refresh button is the only provider quote fetch", () => {
  const sites = source.split("refresh=true").length - 1;
  assert.equal(sites, 1, "exactly one ?refresh=true call site is expected");
  const refreshQuote = source.indexOf("const refreshQuote = async");
  const refreshCall = source.indexOf("refresh=true");
  assert.ok(refreshQuote > 0 && refreshCall > refreshQuote, "refresh=true must sit inside refreshQuote");
});
