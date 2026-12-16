# Explore Reliability Audit and Remediation

**Date:** 2026-11-29  
**Scope:** the production Explore research engine (`ExploreService`), its
deterministic and model-assisted paths, the `/explore` and Chat Explore
surfaces, and a reproducible evaluation set.  
**Repository:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl` (branch `main`,
HEAD `f62b8e2`).  
**Change policy:** no commit, push, deploy, reset, stash, revert, rebase or
branch creation. Uncommitted DF-6/UI work in the tree was left untouched.

## 1. Initial repository state

- The worktree was already dirty with unrelated DF-6, UIA, web/UI and Extras
  work. No Explore source or Explore test file was dirty when the audit began,
  so there was no concurrent Explore edit to stop for.
- Existing services on `127.0.0.1:5174` and `127.0.0.1:8001`, and the existing
  Python processes, were left running. The audit invoked the service directly
  rather than restarting or replacing those servers.
- No NovaMarket trading, risk, execution, portfolio or market-data file was
  modified. No Extra 1/Extra 2 file was modified.
- The audit uses the real `ExploreService` path shared by `/explore`, Chat
  Explore routing, agentcore research and business research. The frontend is a
  renderer of `ExploreReport`; it is not the source of retrieval relevance.

Evidence directory for this pass:
`tmp/explore_audit_2026-11-29/` (trace JSON, benchmark JSON, timed trace).

## 2. Verified production architecture

The executing path is:

```
ExploreRequest
  → ExploreService.research
      → follow-up resolution (query.resolve_followup_topic)
      → optional model planning (planner.plan_research)
          fallback: query.build_search_queries
      → one concurrent search wave
          → ResilientSearchProvider (DuckDuckGo Lite → Bing → Google)
          → relevance gate + scoring + cutoff
      → optional Wikipedia fallback
      → page reading (PageReader) and YouTube video lookup concurrently
      → ResearchExplainer.explain
          → evidence.build_evidence (ranked sentences)
          → try_llm_synthesis, else local_answer
          → ExploreReport (answer, citations, warnings, verification)
  → API response → render-explore.js
```

The default audited run had no completion provider, so planning and answer
synthesis used the deterministic path. The model path shares the same evidence
pool and the same search results; it was not exercised by a live model in this
pass.

## 3. Reproduction of the exact defect

Query:

> `Bangladesh, Pakistan agree to trade essential goods`

### Before remediation (HEAD code, live providers)

Resolved topic was the query itself; parsed kind was `explanation`. The
deterministic planner produced:

- `bangladesh pakistan`
- `bangladesh pakistan explained simply`

Raw DuckDuckGo results included:

- `Bangladesh-Pakistan relations - Wikipedia`
- `Super Fours, Match 5 | Pakistan vs Bangladesh | DP World Asia Cup 2025`
- `Bangladesh vs Pakistan live score, H2H and lineups | Sofascore`
- `East Pakistan - Wikipedia`
- `Pakistan A beat Bangladesh A ...`
- `Bangladesh 0-1 Pakistan ... ESPN`

The report shipped six sources with those titles. The local answer opened with
the ESPN result, the Sofascore “H2H” copy, and East Pakistan history, then added
cricket details. It did **not** mention the trade agreement. The YouTube query
used the full user topic and returned relevant trade videos, which isolated the
failure to the search plan and the search-result gate rather than the video
provider.

Timing: 1.81 s. All six page reads returned `""` (Wikipedia returned HTTP 429;
Reuters 401; other pages were blocked or unreadable), so the answer was a digest
of contaminated snippets. Page-reading failure made the result thinner, but it
was not the origin of the cricket/history content.

### After remediation (same query, live providers)

Planner queries:

- `Bangladesh, Pakistan agree to trade essential goods`
- `bangladesh pakistan agree trade essential goods`
- `bangladesh pakistan agree trade essential goods latest news`

All returned trade-agreement coverage. The shipped sources were:

- The Daily Star — “Bangladesh, Pakistan agree to trade essential goods”
- Mathrubhumi — “Bangladesh and Pakistan sign five-year trade deal …”
- Daily Sun — “Bangladesh, Pakistan sign five-year deal …”
- Dhaka Tribune — “Bangladesh, Pakistan sign 5-year MoU …”
- Asianet Newsable — “Bangladesh and Pakistan Sign Five Year Trade Framework …”
- BSS — “Bangladesh, Pakistan sign 5-year MoU to stabilise …”

The answer described the five-year government-to-government MoU, essential
commodities (rice, wheat, sugar, edible oil, pulses), state trading agencies
(TCB/TCP), and supply-chain/food-security intent. It contained no cricket,
East Pakistan history, scoreline or “1971”. A later live run read full text from
3 of 6 pages and produced the same answer shape with numbered citations. Videos
were restricted to the two trade-related results.

## 4. Root cause, with evidence

This was a pipeline failure, not a synthesis-prompt failure.

### 4.1 The query planner deleted the event

`query.extract_search_topic()` sends non-question headlines through
`_headline_core()`, which returns only capitalized proper nouns for headlines
longer than six words. For the query:

```
Bangladesh, Pakistan agree to trade essential goods
→ extract_search_topic → "bangladesh pakistan"
```

The `build_search_queries()` fallback then added `explained simply`, not the
event. DuckDuckGo correctly answered the query it was given: a two-country
query with no event is dominated by cricket and bilateral history.

### 4.2 The relevance gate accepted entity overlap as relevance

`is_relevant()` for non-question headlines returned true when **any** proper
noun matched:

```python
proper = [...]
return any(w in combined for w in proper)
```

The direct probe showed all three candidates below scored exactly `3.0`:

| Candidate | `relevance_score` | `is_relevant` |
| --- | ---: | --- |
| Bangladesh–Pakistan relations (history) | 3.0 | true |
| Bangladesh/Pakistan trade agreement story | 3.0 | true |
| Pakistan vs Bangladesh cricket highlights | 3.0 | true |

A result naming both countries could not be distinguished from a result naming
both countries **and** the event. The Wikipedia fallback applied the same weak
gate.

### 4.3 Evidence ranking had no event-relation gate

`evidence.build_evidence()` ranked sentences by question-term coverage,
informativeness, agreement, specificity and position. It had no notion of
whether the sentence described the queried event. Once cricket/history sources
survived retrieval, their entity-heavy sentences ranked normally.

### 4.4 What was not the root cause

- The provider stack itself was answering queries faithfully; the query was
  wrong.
- YouTube used the full topic and returned relevant trade videos in the
  baseline, so the video provider was not the contaminating path.
- Synthesis did not invent the cricket facts: it quoted retrieved snippets.
- Cache did not create the result; the cache key includes the topic and a fresh
  run reproduced it.

## 5. Remediation

### Search planning (`src/novacontrol/explore/query.py`)

- Added event/relationship cues and inflections (`agree/agrees/agreed`,
  `trade`, `sign/signs/signed`, `launch`, `impose`, `imposes`, `cuts`,
  `raises`, `announces`, `earthquake`, `tsunami`, etc.).
- Event headlines keep the event:
  - full headline when ≤12 words,
  - `_event_search_core()` (entities + event words in original order) for long
    headlines,
  - a `latest news` variant.
- Entity-only headlines retain the existing proper-noun spine and existing
  tests.
- `_proper_tokens()` no longer treats a leading common noun such as
  `Economy`, `History`, `Causes` or `Effects` as a named entity. This fixes
  queries such as `Economy of the Roman Empire`, where “Roman Empire” alone
  used to pass.
- Added `question_focus_terms()` so question-shaped topics require the focus
  (e.g. `fall`, `1989`) rather than only a named place.

### Relevance (`query.is_directly_relevant`, `relevance_score`)

- Event query: require at least two event terms and the named subjects.
- Headline: require its non-entity subject words (up to two).
- Question: require up to three focus terms; a quote/title match alone is not
  enough.
- One-word definition: the source title must start with the defined term, so
  `Cheap flights inflation` is not a definition of inflation.
- `relevance_score()` adds event coverage and caps entity-only scores when the
  event is absent.
- The same gate is applied to the Wikipedia fallback and video results.
- Service relevance cutoff remains “at least half the best candidate, absolute
  floor 1.0”. No source is added just to hit a count.

### Evidence (`src/novacontrol/explore/evidence.py`)

- Event sentences must mention at least one query event term. A page about the
  right event can no longer contribute an unrelated visit or sports sentence.
- Existing sentence ranking, deduplication, page/blurb distinction and
  disjoint answer/highlight/key-point slices are preserved.

### Synthesis and citations (`synthesizer.py`, `explainer.py`)

- Local claims get a numbered marker (`…[2]`) tied to `Sentence.source_index`;
  the `Sources:` block resolves those numbers to domains and URLs through the
  report's source list.
- The no-evidence fallback now says it could not find reliable, directly
  relevant evidence. It no longer produces confident generic advice for an
  unsupported topic.
- Numbered/domain attribution is added only from the source that supplied the
  sentence, never from another page.

### Provenance and confidence (`models.py`, `source_helpers.py`, `service.py`)

- `ResearchSource` gained optional additive fields: `source_class`,
  `publisher`, `published_at`, `retrieved_at`. They are included in
  `to_dict()`.
- `classify_source()` distinguishes official government, academic /
  institutional, news, reference, video, blog and web.
- `publication_date()` accepts explicit dates only; it never invents one.
- Verification confidence reaches `medium` only when at least two pages were
  actually read. If no page could be read, the report says it is based on
  search summaries, not verified full text.

### UI (`render-explore.js`)

- Source rail shows `source_class` and publication date where present.
- Existing warnings/degraded state and confidence pills remain.
- Medium confidence is the maximum; weak evidence is not rendered as a healthy
  green result. No visual redesign was made.

## 6. Benchmark

### Dataset

`tests/fixtures/explore_benchmark.json`:

- **61 cases** (59 with at least one relevant retrieval positive; 2 required
  abstentions).
- Categories: current news, historical research, economic developments and
  policy, technology, technology policy, computer science, academic research,
  named entities, comparisons, multi-hop, political economy, definition,
  shopping, how-to, ambiguous, insufficient evidence, adversarial keyword
  overlap, and two-country unrelated-topic cases.
- Each case records the query, intended category, labelled candidates
  (`relevant: true/false`), expected answer terms, misleading terms and whether
  abstention is required.
- The exact Bangladesh–Pakistan query is `bd-pk-trade`, with two direct trade
  stories and cricket/East Pakistan distractors.
- The candidate pages are audited fixtures, not live-web claims. This makes the
  suite deterministic and safe to run offline; it measures this pipeline's
  planner/relevance/answer logic, not today's global search recall.

### Metrics and thresholds

Retrieval metrics: precision@3, recall@3, MRR, nDCG@3, relevant-source coverage,
irrelevant-result rate, cases with any irrelevant top-3 result, and abstention
accuracy. Answer metrics: expected-answer-term rate, misleading-term cases and
citation coverage. Citation precision/faithfulness and answer completeness for
the exact live query were also inspected manually.

Thresholds set before accepting the remediation (not lowered to fit a pass):

| Metric | Threshold |
| --- | ---: |
| Precision@3 | ≥ 0.80 |
| Recall@3 | ≥ 0.80 |
| MRR | ≥ 0.80 |
| nDCG@3 | ≥ 0.80 |
| Irrelevant-result rate | ≤ 0.05 |
| Wrong-padding cases (any irrelevant top-3) | 0 |
| Abstention accuracy on required cases | 1.00 |
| Misleading-answer cases | 0 |
| Expected-answer-term rate | ≥ 0.75 |
| Citation coverage | ≥ 0.95 |

### Before and after (same labels, same cutoff)

| Metric | Baseline (HEAD logic) | Remediated | Threshold | Result |
| --- | ---: | ---: | ---: | --- |
| Cases | 61 | 61 | 61 | — |
| Retrieval cases | 59 | 59 | 59 | — |
| Precision@3 | 0.681 | **0.831** | ≥ 0.80 | PASS |
| Recall@3 | 0.881 | 0.831 | ≥ 0.80 | PASS |
| MRR | 0.873 | 0.831 | ≥ 0.80 | PASS |
| nDCG@3 | 0.875 | 0.831 | ≥ 0.80 | PASS |
| Relevant-source coverage | 0.881 | 0.831 | ≥ 0.80 | PASS |
| Irrelevant-result rate | 0.260 | **0.000** | ≤ 0.05 | PASS |
| Cases with any irrelevant top-3 | 26 | **0** | 0 | PASS |
| Abstention accuracy (2 cases) | 0.00 | **1.00** | 1.00 | PASS |
| Expected-answer-term rate | 0.827 | 0.755 | ≥ 0.75 | PASS |
| Misleading-answer cases | 18 | **0** | 0 | PASS |
| Citation coverage | not comparable* | 0.984 | ≥ 0.95 | PASS |

\*The baseline harness uses the current composer, so its citation column is not
a valid before/after measure. Citation improvement is evidenced by the live
exact trace: before remediation the answer ended with domain names only; after,
six numbered source references appeared, all resolving through the report's
source list. Manual spot checks of the lead/support sentences found each cited
sentence in the named source.

Trade-off: strict direct evidence costs about 5 points of recall and 7 points of
expected-term completeness. That is deliberate: the removed material was
generic background or cross-topic padding. No report is padded to preserve
recall.

### Exact-query live check

- 3 search queries, all event-preserving.
- 6 relevant sources, 0 cricket/history/cross-topic sources.
- 3 of 6 pages read successfully; the rest were blocked (HTTP 429/401/empty).
- Answer: trade MoU, essential commodities, state trading agencies, food
  security; no cricket, no “1971”, no scoreline.
- 2 trade-related videos; no generic cricket video.
- Verification: `medium` (6 domains, 3 pages read).
- Warning correctly says this is a local evidence answer, not a model-written
  one.

## 7. Performance

Live exact-query measurements on this machine:

| Run | Total | Search wave | Page reads | Video lookup | Synthesis |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline (contaminated, 0 pages readable) | 1.81 s | 0.88–0.97 s | ~0.0–0.8 s | concurrent | <0.1 s |
| Remediated trace, 3 pages readable | 4.67–4.79 s | 1.3 s | ~1.1 s | concurrent | ~0.03 s |
| Remediated timed trace, slower network | 8.46 s | 2.96 s | 5.47 s | 5.24 s (concurrent) | 0.034 s |

The normal target is 5–15 s. The remediated runs are inside it; the 8.46 s run
is dominated by page reads and video lookup running concurrently, not by a
retry storm or sequential model calls. The baseline's 1.81 s is not a healthy
baseline: it returned a bad answer by failing to read any page.

The existing cache split is unchanged: normal 15 minutes, degraded 30 seconds.
The cache key still includes topic, depth, video/source limits, prior topics and
synthesis provider. No stale cached answer is presented as fresh research.

## 8. Tests and regression coverage

New `tests/test_explore_reliability.py` (10 tests, 2 subtests):

- event keywords survive search planning;
- event terms are extracted;
- cricket and East Pakistan pages pass the broad gate but fail direct evidence;
- the trade story passes direct evidence;
- a two-country football query rejects a trade story;
- a Berlin Wall question rejects a visitor guide;
- the service ships only the trade source when cricket/history are also served;
- a no-direct-evidence run returns no sources rather than padding;
- local claims carry numbered citations;
- the benchmark has ≥50 unique labelled cases and the required categories.

Regression checks:

- `tests/test_explore.py`, `test_explore_question_first.py`,
  `test_explore_history.py`, `test_explore_trending.py`,
  `test_routing_explorer.py`, `test_evidence_ranking.py`,
  `test_explore_reliability.py`: **158 passed, 89 subtests passed, 0 failed**.
- `tests/test_api_reference_sync.py`: **6 passed, 666 subtests passed** after
  regenerating the API reference for the additive source fields.
- Combined focused run: **164 passed / 755 subtests, exit 0**.
- Benchmark: **61/61 cases, 0 failures** on the remediated logic.
- No changes to follow-up resolution tests; they pass.
- No paid search API and no mandatory local LLM were introduced.

## 9. Files changed

Runtime:

- `src/novacontrol/explore/query.py`
- `src/novacontrol/explore/service.py`
- `src/novacontrol/explore/evidence.py`
- `src/novacontrol/explore/synthesizer.py`
- `src/novacontrol/explore/explainer.py`
- `src/novacontrol/explore/models.py`
- `src/novacontrol/explore/source_helpers.py`
- `src/novacontrol/web/static/js/render-explore.js`
- `src/novacontrol/api/models.py` (the `/explore` route description now names
  the additive source provenance fields)

Evaluation and tests:

- `tests/test_explore_reliability.py` (new)
- `tests/fixtures/explore_benchmark.json` (new, 61 cases)
- `scripts/explore_benchmark.py` (new, offline runner with `--baseline`)

Documentation:

- `docs/EXPLORE_RELIABILITY_AUDIT_AND_REMEDIATION_REPORT.md` (this file)
- `docs/EXPLORE.md`
- `docs/STATUS.md`
- `docs/DEVELOPMENT_LOG.md`
- `docs/API.md` (additive source fields)

No NovaMarket/Extra file was changed. Existing unrelated dirty files were
preserved.

## 10. Remaining limitations

1. **Benchmark is fixture-based.** It is repeatable and manually labelled, but
   it is not a 61-query live crawl. Search-engine index drift, anti-bot blocks
   and provider ranking are only measured on the exact query live. Broad live
   precision is therefore not claimed.
2. **Page reading is partial.** In the final live trace 3 of 6 pages were
   readable; Wikipedia returned HTTP 429 and some news sites 401/empty. The
   answer correctly labels snippet-only material, but full-text coverage remains
   an infrastructure limitation. A compliant reader/UA and allowed-source
   policy would be a separate change.
3. **Publication dates are best-effort.** They are extracted only from explicit
   date forms in title/snippet/page text; many pages have none. No publisher
   metadata API exists.
4. **No model-path live evaluation.** The audited runs used the deterministic
   brain. The LLM prompt/evidence path shares the same direct-evidence pool but
   was not exercised against a live local or cloud model.
5. **Confidence is coarse.** It is capped at `medium`; the UI does not claim
   high confidence. It still cannot prove a claim beyond the listed source.
6. **Ambiguous one-word queries** legitimately have several answers; the
   benchmark labels those interpretations relevant and does not force a single
   disambiguation.
7. **UI was source-inspected, not browser-clicked in this pass.** The existing
   design was preserved; the added provenance line and confidence treatment
   were not visually driven in a browser.

## 11. Acceptance decision

| Criterion | Status | Evidence |
| --- | --- | --- |
| Exact reproduced defect resolved | **PASS** | live trace: all 6 sources trade-relevant; no cricket/1971 |
| At least 50 benchmark cases | **PASS** | 61 cases |
| No critical cross-topic contamination in benchmark | **PASS** | 0 irrelevant top-3; 0 misleading-answer cases |
| Retrieval measured separately | **PASS** | precision/recall/MRR/nDCG/irrelevant rate |
| Answer grounding/citations measured separately | **PASS (benchmark + exact manual)** | misleading cases 0; citation coverage 0.984; exact citations all resolve |
| Honest abstention | **PASS** | 2/2 required cases; no-evidence fallback rewritten |
| Provider failure/fallback verified | **PASS** | existing Explore retry/offline tests pass in the 158-test run |
| Performance investigated/measured | **PASS** | per-stage trace; 4.7–8.5 s normal |
| Follow-up resolution regression-free | **PASS** | existing tests pass |
| No paid search API / mandatory local LLM | **PASS** | standard library providers; deterministic path preserved |
| All relevant tests passing | **PASS** | 164 passed / 755 subtests |
| Documentation/evidence updated | **PASS** | this report, EXPLORE, STATUS, DEVELOPMENT_LOG, API |

**Overall: PASS for the reproduced defect and the labelled benchmark. PARTIAL
for broad live-web generalization, full-text source coverage, publication-date
metadata and visual UI verification.** Those are recorded as limitations, not
hidden as passes.
