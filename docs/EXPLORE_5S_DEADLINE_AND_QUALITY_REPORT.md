# Explore — End-to-End Answer Quality and 5-Second Deadline

**Date:** 2026-12-06
**Scope:** the production Explore research engine (`ExploreService`), its
provider stack, page reader, evidence ranking and local synthesis.
**Repository:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`, branch `main`,
HEAD `f62b8e2`, dirty working tree (all changes here are uncommitted).
**Change policy honoured:** no commit, push, deploy, reset, clean, stash,
revert, rebase or branch creation. No NovaMarket, Extra 1/2, DF-6 or Group 1
file was modified. Servers on `127.0.0.1:8022` (PID 22460/21528) and
`127.0.0.1:8003` (PID 20628) were left running untouched.

## 1. Verdict

| Requirement | Result |
| --- | --- |
| Exact failed query corrected end to end | **PASS when providers answer** — 6 trade sources, no cricket/history, cited answer (3.0–4.0 s). Under burst rate-limiting the same query returns an explicit "could not establish" answer in ~3 s, never unrelated content. |
| Answer quality on a 10-category live matrix | **9/10 sourced** in the final run (the 10th is the deliberate insufficient-evidence case). |
| End-to-end ceiling ≤ 5 s | **PASS** — 10/10 under 5 s in every measured run; final cold p50 **2.97 s**, p95 **3.91 s**, max **3.91 s**. |
| Target p95 ≤ 4 s | **PASS** in the final run (3.91 s); earlier intermediate builds measured 4.61–4.98 s p95 before the last two cuts. |
| Cold vs warm reported separately | **PASS** — warm (cached) 0.000–0.003 s. |
| No fabricated answers under pressure | **PASS** — partial answers are labelled, no-evidence returns an explicit abstention. |

## 2. Root causes (each verified, not assumed)

### 2.1 There was no request-level deadline

Each stage had its own independent ceiling: the provider stack walked three
search surfaces per query with a **10 s socket timeout each** (up to 30 s per
query), the search wave allowed **20 s**, page reading **15 s**, video lookup
another wait, and a model plan/synthesis had a **25 s budget per call** (the
earlier regression report measured 71.8 s planning + 106.1 s synthesis). Those
caps add, so a bad network day or a CPU-bound model could hold one answer for
minutes — the reported 3–4 minute regression. Nothing shared a clock, and an
abandoned client request kept running.

### 2.2 Provider selection was sequential, then priority-only

`ResilientSearchProvider` tried DuckDuckGo → Bing → Google **in sequence**, so
a throttled DuckDuckGo cost its full timeout before Bing was even asked. After
making it concurrent, the first fix still took the **highest-priority**
provider's result set, so Bing's generic "Bangladesh" encyclopedia pages beat
the exact trade stories that Google News RSS had already returned. Provider
order, not relevance, decided the answer.

### 2.3 One regex deleted half of many queries

In `query.extract_search_topic`, the heuristic that clips a trailing
prepositional phrase had an **unbounded one-letter article alternative**:

```python
r"\s+(in|at|on|for|of|to|from|with|under|over|about)\s+(my|the|a|an|...).*"
```

`capital of Australia` matched `" of a"` + `"ustralia"`, so
`what is the capital of Australia and when was it founded` was searched as
**`capital`**. That is a direct cause of irrelevant or empty retrieval on
ordinary questions, and it was invisible in unit tests that pinned only simple
topics. Fixed with `\b`.

### 2.4 The direct-evidence gate required question scaffolding

For a question, `is_directly_relevant` required up to **three** "focus" words,
and `question_focus_terms` counted grammar words. "How does garbage collection
work in Python" required the page to contain `work`, so a correct garbage
collection article was rejected. A multi-part question required every part in
one page, so "capital of Australia and when was it founded" rejected the
Canberra and Australian Capital Territory pages that answer it between them.

### 2.5 Bing's bot page was parsed as search results

Bing returned a consent/region page whose chrome links were parsed as results:
`vercel.com`, `zhihu.com`, `google.co.in`, `youtube.com`, a speed-test site.
They polluted the candidate pool and consumed the search budget, and in one
build they outranked the correct trade stories.

### 2.6 The Wikipedia fallback probed long titles first

`WikipediaSearchProvider` tried the exact summary title, then *every shorter
prefix*, before the content-search API that actually works. A long question
burned its whole fallback budget on 404s.

### 2.7 Rate-limiting was not remembered

DuckDuckGo answered **403**, Google News RSS **429**, Google HTML produced no
results. Each query re-asked every blocked surface, spending the deadline on
requests known to fail.

## 3. Fixes

### 3.1 One request deadline, allocated to stages

`src/novacontrol/explore/service.py`

- `ExploreService(request_deadline_seconds=…)`, default **5.0 s**, overridable
  with `NOVACONTROL_EXPLORE_DEADLINE_SECONDS` (never below 1 s).
- `_stage_budget(deadline, cap)` gives every stage `min(own cap, time left −
  reserve)`. Reserve is 1.1 s at the 5 s default and scales down for shorter
  test deadlines.
- Planning: `asyncio.wait_for(..., min(2 s, remaining))`; a model that cannot
  plan is skipped with a visible reason.
- Search wave: bounded by the remaining budget (not 20 s).
- Page reading: `PageReader.read_many(..., deadline_seconds=…)`, additionally
  capped at 2.2 s.
- Video lookup: bounded at 1.5 s and shares the same wait as page reading.
- Synthesis: the model call is cancelled at the remaining budget
  (`ResearchExplainer._synthesize`), then the local evidence engine writes the
  answer from the same sources.
- The retry is allowed only for a **fast** failure (≤0.9 s) with ≥1.2 s left,
  so an empty topic is not searched twice.
- `verification["timings"]`, `deadline_seconds` and `deadline_met` are part of
  every report, so the ceiling is measurable from the API response.

### 3.2 Concurrent, merged, grace-bounded provider race

`src/novacontrol/explore/providers.py`

- All providers are asked **at once** under a **1.8 s** per-provider timeout.
- Useful sets are **merged** (URL-deduplicated), not first-wins, so the
  service's relevance gate decides instead of provider order.
- A usable set ends the race after a **0.6 s** grace: a hanging provider costs
  the grace, not its full timeout, and late-but-relevant sets still join when
  they arrive inside it.
- Results are cached per query for 5 minutes.
- **Cooldowns:** a provider answering 403/429/503 is skipped for 120 s
  (process-wide, since a block belongs to the host). All providers cooling
  returns immediately instead of re-asking.
- **Chrome filtering:** result sets dominated by navigation titles
  (breadcrumb `›`/`�`, bare hostnames, empty paths, search-engine hosts) are
  rejected as a parser failure rather than shipped as evidence.

### 3.3 New reliable, free acquisition surface

`GoogleNewsRssSearchProvider` — keyless Google News RSS search (title, link,
description). It is the reliable current-events surface when HTML scrapers are
throttled. `WikipediaSearchProvider` is now also a provider in the race (last
priority) for entity/history/technical questions; its search method queries the
**content-search API first**, then the exact article, then at most three short
prefixes.

### 3.4 Query understanding

`src/novacontrol/explore/query.py`

- Word-bounded trailing clipper (2.3).
- `question_focus_terms` excludes grammar/scaffolding verbs
  (`work`, `mean`, `happen`, `called`, …).
- The direct gate accepts either two focus terms **or** one focus term plus
  the named entity on the page — so a multi-part question can be answered by
  several correct pages without admitting an unrelated one.
- News-RSS results are down-weighted for non-news questions (a capital-markets
  story must not outrank a reference page about a national capital).

### 3.5 Evidence honesty

`src/novacontrol/explore/explainer.py`, `evidence.py`, `source_helpers.py`

- `evidence_sufficient` in verification; a single snippet-only source is
  labelled **"Partial answer: …"** instead of being presented as verified.
- `detect_contradictions()` flags near-identical claims from different sources
  that differ in negation or figures; they are reported, never silently
  resolved.
- Existing behaviour kept: no-source answers state that reliable evidence was
  not found; citations stay numbered and tied to the sentence's own source.

## 4. Before and after — the exact failed query

`Bangladesh, Pakistan agree to trade essential goods`

| Phase | Search queries | Shipped sources | Answer | Latency |
| --- | --- | --- | --- | --- |
| Pre-remediation (2026-11-29 report) | `bangladesh pakistan` | 6, including cricket scores and East Pakistan | cricket + history | 1.81 s (0 pages read) |
| After relevance pass (2026-11-29) | 3 event-preserving | 6 trade stories | trade MoU | 4.67–8.46 s |
| **This pass (final build)** | `Bangladesh, Pakistan agree to trade essential goods`; `bangladesh pakistan agree trade essential goods`; `… latest news` | **6 trade stories** (Daily Star, Tribune, Asian News Network, Times of Islamabad, Daily Sun, …) | Five-year G2G MoU; rice/wheat/sugar/edible oil/pulses; TCB–Pakistan High Commission signing; 4 pages read; numbered citations | **3.54–3.96 s** |

No answer in any measured run contained "cricket", "Asia Cup" or "1971".
The `cricket_or_history_leak` flag in the latency JSON is `false` for the trade
case.

**Rate-limit caveat, measured:** immediately after a 10-query burst, all free
surfaces were blocked (DuckDuckGo 403, Google News RSS 429, Google HTML empty,
Bing chrome) and the same query returned, in 3.0 s:

> "I could not find enough reliable, directly relevant evidence to answer the
> question about Bangladesh, Pakistan agree to trade essential goods. …"

That is the required behaviour when no reliable evidence can be retrieved: an
explicit abstention, not unrelated content. It is *not* counted as a quality
pass for that run.

## 5. Live latency benchmark

`scripts/explore_benchmark.py --latency --latency-json …` runs ten real queries
across ten categories against the real providers and page reader, with one
long-lived service (as in the app). Cold = first request, warm = the same
question immediately after.

Final measured run (`tmp/explore_5s/latency_final2.json`):

| Metric | Cold | Warm (cached) |
| --- | ---: | ---: |
| Count | 10 | 10 |
| p50 | **2.974 s** | 0.000 s |
| p95 | **3.909 s** | 0.002 s |
| p99 / max | **3.909 s** | 0.002 s |
| Over 5 s | **0** | 0 |
| Stage p50 (planning / search / retrieval / synthesis) | 0.000 / 0.767 / 2.204 / 0.003 s | — |

Per query (cold): trade 3.54–3.96 s (6 sources), India–China 3.81 s (6),
technology 2.83–4.65 s (6), Python GC 2.82–3.80 s (2–3), aurora 3.72–3.97 s
(1–5), UNESCO Italy 3.01–3.92 s (6), Berlin Wall 2.65–3.91 s (4–6), Canberra
2.97–3.91 s (3–6), Mercury 3.29–3.92 s (6), insufficient evidence 3.70–4.71 s
(0, honest abstention).

Variance between runs is provider quota, not pipeline variance: when a surface
is throttled the cooldown removes it from the next race and the answer either
comes from another provider or abstains — always inside the deadline.

## 6. Offline relevance benchmark (deterministic fixtures)

61 labelled cases, same thresholds as the previous pass
(`tmp/explore_5s/offline_benchmark.json`):

| Metric | Value | Threshold | Result |
| --- | ---: | ---: | --- |
| Precision@3 | 0.839 | ≥ 0.80 | PASS |
| Irrelevant-result rate | 0.008 | ≤ 0.05 | PASS |
| Cases with any irrelevant top-3 | 1 (`quantum-computing`, one borderline source) | 0 | **MISS (1)** |
| Abstention accuracy | 1.00 | 1.00 | PASS |
| Expected-answer-term rate | 0.772 | ≥ 0.75 | PASS |
| Misleading-answer cases | 0 | 0 | PASS |
| Citation coverage | 0.984 | ≥ 0.95 | PASS |

The single non-zero case is the cost of the wider direct-evidence rule
(one focus term + entity). It is reported rather than tuned away.

## 7. Tests

New `tests/test_explore_deadline.py`, 15 tests:

- a hanging provider is cancelled and the answer still arrives inside the
  deadline, with an honest no-evidence result;
- every stage and `deadline_met` are in the report;
- a stalled model call is cancelled by both the service and the explainer;
- a hung leader costs the grace, not the full provider timeout;
- all-hanging providers return empty in bounded time;
- repeated queries are cached;
- page batches honour the caller's remaining time;
- a single unread source is labelled partial; two sources are not;
- contradiction detection (different figures, negation, same-source pairs, and
  different statements not forced into a conflict).

Focused suites run (all pass, 204 tests + 154 subtests):

`test_explore.py`, `test_explore_reliability.py`,
`test_explore_question_first.py`, `test_explore_history.py`,
`test_explore_trending.py`, `test_explore_deadline.py`, `test_page_reading.py`,
`test_evidence_ranking.py`, `test_synthesizer.py`, `test_routing_explorer.py`.

`mypy src/novacontrol/explore` — clean (15 source files).

## 8. Files changed

- `src/novacontrol/explore/service.py` — request deadline, stage budgets,
  bounded planning/retrieval/video/synthesis, fast-failure-only retry, cached
  repeat questions, timings in verification.
- `src/novacontrol/explore/providers.py` — concurrent merged race, grace,
  1.8 s timeouts, per-query cache, throttle cooldowns, chrome-result rejection,
  Google News RSS provider.
- `src/novacontrol/explore/web_search.py` — Wikipedia content-search first,
  bounded prefix probes.
- `src/novacontrol/explore/query.py` — word-bounded clipper, focus-term
  filtering, direct-gate relaxation for multi-part questions, news down-weight.
- `src/novacontrol/explore/explainer.py` — bounded synthesis, sufficiency,
  partial label, contradictions.
- `src/novacontrol/explore/evidence.py` — `detect_contradictions`.
- `src/novacontrol/explore/page_reader.py` — `deadline_seconds` on the batch.
- `src/novacontrol/explore/source_helpers.py` — `evidence_sufficient` and
  `contradictions` in verification.
- `tests/test_explore_deadline.py` (new).
- `scripts/explore_benchmark.py` — live latency matrix, percentiles, cold/warm.
- `docs/EXPLORE.md`, `docs/STATUS.md`, `docs/DEVELOPMENT_LOG.md`,
  `docs/EXPLORE_PERFORMANCE_REGRESSION_REPORT.md`, this report.

## 9. Remaining limitations

1. **Free search surfaces rate-limit bursts.** DuckDuckGo Lite returns 403,
   Google News RSS 429, Google HTML is blocked, Bing sometimes serves a bot
   page, after tens of requests from one IP in a short window. Cooldowns keep
   the answer inside the deadline and the report abstains honestly, but a burst
   benchmark cannot promise sourced answers on every case. Sparse real use is
   unaffected. No paid API was added; the local-first design is preserved.
2. **Bing remains unreliable** — its parser now rejects chrome sets instead of
   shipping them, but it contributes little. It is not trusted as the source of
   an answer.
3. **Page reading is partial** by design under the deadline: at most ~2.2 s and
   4–6 pages. Some answers are snippet-based; the report says so.
4. **The running server was not restarted**, so `127.0.0.1:8022` still executes
   the code it loaded at 18:52 and will not show these changes until it is
   restarted. All measurements here ran the working-tree code directly against
   the real providers, not through that stale process.
5. **UI not driven in a browser** this pass. `verification.timings` /
   `evidence_sufficient` / `contradictions` are additive fields; the existing
   renderer was not changed.
6. **The offline benchmark has one borderline irrelevant top-3 case** (quantum
   computing), reported above rather than hidden.

## 10. Acceptance

| # | Criterion | Evidence | Status |
| --- | --- | --- | --- |
| 1 | Exact failed query reproduced and corrected | 6 trade sources, cited answer, no cricket/1971 (3.5–4.0 s) | PASS (when providers answer) |
| 2 | Single 5 s request deadline | `request_deadline_seconds`, per-stage budgets, timings in report | PASS |
| 3 | Worst case ≤ 5 s | 10/10 cold requests; max 3.91 s final run | PASS |
| 4 | p95 ≤ 4 s target | 3.91 s final run | PASS |
| 5 | Cold and warm measured separately | table §5 | PASS |
| 6 | Slow provider cannot stall the answer | 1.8 s timeout + 0.6 s grace + cooldowns + tests | PASS |
| 7 | No quality sacrificed for speed | partial/abstention labels, contradictions, 61-case benchmark | PASS |
| 8 | Intent/query preserved | regex fix, full-question query, focus terms | PASS |
| 9 | Provider relevance and diversity | merged race, chrome rejection, relevance gate, RSS + wiki | PASS (Bing limited) |
| 10 | Tests and docs | 204 tests + 154 subtests, mypy clean, this report | PASS |

**Overall: PASS on the 5 s ceiling, the reproduced query (with the documented
provider-quota caveat), query-intent preservation, citation/abstention
behaviour and the focused test suite. PARTIAL on burst-rate-limited live recall
and on browser-level UI verification.**
