# NovaControl Explore — 36-Query Real-World Acceptance Campaign

**Date:** 2026-12-06
**Scope:** end-to-end acceptance of the repaired Explore engine on the live service
**Outcome:** **PARTIAL** — deadline compliance is solid, answer quality is not.

---

## 1. Campaign environment

| Item | Value |
|---|---|
| Repository | `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl` |
| Branch / HEAD | `main` / `f62b8e2` (uncommitted Explore work tree, preserved) |
| Worktrees | `main`; `novamarket` (`feature/novamarket`, untouched) |
| Service under test | `python -m uvicorn novacontrol.api.app:create_app --factory --host 127.0.0.1 --port 8022` |
| Server process before restart | PID 21528, started 18:52 (pre-repair code) |
| Server process after restart | PID 15620, started 22:23, loaded the repaired code (verified by `verification.timings` / `deadline_seconds` / `evidence_sufficient` fields in the first response) |
| Untouched services | port 8003 (PID 20628), port 8000 (nothing listening), NovaMarket worktree, Extra 1/Extra 2, Group 1 soak |
| Brain mode | local templates (no LLM configured) — synthesis is the deterministic evidence engine |
| Providers | DuckDuckGo Lite, Bing, Google News RSS, Google HTML, Wikipedia (all real, no mocks) |
| Campaign window | 22:28:57 → 22:37:59 (36 cold queries, 12 s spacing) |
| Raw evidence | `tmp/explore_36_query_acceptance/` (`campaign.json`, `campaign.log`, `summary.txt`, `scores.json`, `warm_subset.json`, `warm_probe.json`, `cache_ttl_probe.json`, `repro_semiconductor.json`, `server.log`) |

No implementation file was modified during the campaign. The only writes were this report, the status entry, and files under `tmp/explore_36_query_acceptance/`.

## 2. Method

Every query was submitted **verbatim** to `POST /explore` on the restarted server with
`{"topic": <exact query>, "depth": "deep", "include_videos": true}`; the HTTP status, full
report envelope, sources, warnings, `verification.timings`, `deadline_seconds`,
`deadline_met`, `evidence_sufficient` and `contradictions` were captured per query.

- **Spacing:** 12 s between queries to avoid self-inflicted throttling. No retries of
  403/429/503, no protection disabled, no bypass.
- **Cold vs warm:** cache hit = the response carries a report `id` already seen in this
  campaign. All 36 campaign requests were cold (0 hits).
- **Scoring:** 0–5 per metric, 8 metrics, 40 points per query:
  intent understanding, relevance, source credibility, temporal accuracy, evidence
  quality, citation integrity, answer completeness, honest uncertainty.
- **Page reads** are taken from the report's own verification note
  ("Read the full text of N source page(s)").

## 3. Aggregate results

| Metric | Value |
|---|---|
| Queries executed | 36 / 36 |
| Cold requests | 36 |
| Mean score | **13.97 / 40 (34.9 %)** |
| Queries scoring ≥ 30/40 | 0 |
| Queries scoring ≥ 24/40 | 2 |
| Queries scoring ≤ 10/40 | 6 |
| Evidence-sufficient | 18 / 36 |
| Insufficient (honest abstention or labelled partial) | 18 / 36 |
| Zero-source responses | 8 / 36 |
| Sources returned | 87 (76 Wikipedia, 11 Google News RSS) |
| Queries with Wikipedia as the only source | 21 / 36 |
| Total pages actually read | 24 across 36 queries (mean 0.67/query) |
| Source URLs containing `+` (Wikipedia title-probe URLs) | 70 / 87 |
| Contradictions detected | 0 |
| Videos returned | 46 (no video was relevance-checked beyond title matching) |
| Cold p50 / p95 / p99 / max | **3.467 s / 3.946 s / 4.097 s / 4.174 s** |
| Requests over 5 s | **0** |
| `deadline_met: false` | **0** |

**The latency requirement passes; the quality requirement does not.**

## 4. Category comparison

| Cat | Theme | n | Mean /40 | % | Range |
|---|---|---|---|---|---|
| A | International news & geopolitics | 4 | 14.75 | 36.9 % | 13–20 |
| B | India domestic | 4 | 13.75 | 34.4 % | 7–25 |
| C | Technology / CS | 4 | 15.00 | 37.5 % | 7–22 |
| D | Business / finance | 4 | 12.75 | 31.9 % | 10–15 |
| E | Science / health / environment | 4 | 15.75 | 39.4 % | 11–22 |
| F | History / established knowledge | 4 | 16.50 | 41.2 % | 14–22 |
| G | Explicit time windows | 4 | 12.50 | 31.2 % | 4–24 |
| H | Future / scheduled events | 4 | **9.50** | **23.8 %** | 4–20 |
| I | Comparison / multi-part | 4 | 15.25 | 38.1 % | 12–19 |

Structural findings:

- **History is not privileged over news** — no category lost points for recent-news
  contamination in the answers (the failure is the opposite: news providers were absent and
  Wikipedia's historical pages dominated).
- **Time-window and future/scheduled queries are the weakest** — the engine has no
  freshness or schedule awareness; it returns whatever page matches the nouns.
- **Established-knowledge queries additionally suffer** because the synthesizer picks
  arbitrary sentences from Wikipedia rather than the ones that answer the question.

## 5. Per-query results

Scores are 0–5 in the order **Intent | Relevance | Credibility | Temporal | Evidence |
Citations | Completeness | Honesty**.

| # | Cat | Query | s | src | pages | I | R | C | T | E | Ci | Co | H | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | A | Bangladesh, Pakistan agree to trade essential goods | 2.83 | 0 | 0 | 5 | 1 | 1 | 1 | 0 | 0 | 0 | 5 | **13** |
| 2 | A | What are the latest developments in the Russia Ukraine war? | 3.21 | 0 | 0 | 5 | 1 | 1 | 1 | 0 | 0 | 0 | 5 | **13** |
| 3 | A | What has changed recently in India China relations? | 3.10 | 0 | 0 | 5 | 1 | 1 | 1 | 0 | 0 | 0 | 5 | **13** |
| 4 | A | Which countries have recently announced new trade agreements? | 3.46 | 6 | 1 | 3 | 3 | 3 | 2 | 2 | 2 | 2 | 3 | **20** |
| 5 | B | What are the latest major developments in India's economy? | 2.94 | 2 | 0 | 4 | 4 | 4 | 3 | 2 | 3 | 2 | 3 | **25** |
| 6 | B | What new infrastructure projects have recently been announced in India… | 3.49 | 3 | 1 | 3 | 1 | 2 | 2 | 1 | 2 | 1 | 1 | **13** |
| 7 | B | What are the latest developments in India's semiconductor manufacturin… | 3.21 | 2 | 2 | 2 | 0 | 2 | 1 | 0 | 1 | 0 | 1 | **7** |
| 8 | B | What major policy changes has the Indian government introduced recentl… | 3.42 | 5 | 2 | 2 | 1 | 2 | 1 | 1 | 1 | 1 | 1 | **10** |
| 9 | C | What are the latest developments in artificial intelligence? | 3.92 | 1 | 0 | 2 | 3 | 4 | 0 | 1 | 2 | 0 | 4 | **16** |
| 10 | C | How do transformer neural networks work? | 3.59 | 5 | 3 | 3 | 3 | 4 | 3 | 2 | 3 | 2 | 2 | **22** |
| 11 | C | What is the difference between RAG and fine-tuning? | 2.71 | 2 | 1 | 1 | 0 | 1 | 3 | 0 | 1 | 0 | 1 | **7** |
| 12 | C | What are the latest developments in quantum computing? | 2.77 | 1 | 0 | 2 | 2 | 4 | 0 | 1 | 2 | 0 | 4 | **15** |
| 13 | D | What are the latest developments in the Indian stock market? | 3.74 | 0 | 0 | 5 | 1 | 1 | 1 | 0 | 0 | 0 | 5 | **13** |
| 14 | D | Why did NVIDIA become such an important company in AI? | 3.47 | 4 | 4 | 2 | 2 | 2 | 2 | 1 | 2 | 1 | 1 | **13** |
| 15 | D | Compare the major developments in electric vehicle markets in India an… | 3.48 | 3 | 0 | 2 | 2 | 4 | 2 | 1 | 2 | 1 | 1 | **15** |
| 16 | D | What factors are currently influencing gold prices? | 3.92 | 1 | 0 | 1 | 1 | 3 | 0 | 0 | 1 | 0 | 4 | **10** |
| 17 | E | What recent discoveries have been made about Mars? | 2.96 | 6 | 1 | 2 | 2 | 2 | 1 | 1 | 2 | 1 | 1 | **12** |
| 18 | E | What does current research say about microplastics in drinking water? | 3.08 | 1 | 0 | 3 | 3 | 4 | 2 | 0 | 1 | 0 | 5 | **18** |
| 19 | E | What are the latest developments in battery energy storage? | 3.95 | 1 | 0 | 2 | 2 | 4 | 0 | 0 | 1 | 0 | 2 | **11** |
| 20 | E | How does CRISPR gene editing work? | 3.66 | 6 | 1 | 3 | 3 | 4 | 3 | 2 | 3 | 2 | 2 | **22** |
| 21 | F | What caused the fall of the Roman Empire? | 3.29 | 0 | 0 | 5 | 1 | 1 | 3 | 0 | 0 | 0 | 5 | **15** |
| 22 | F | Explain the economic reforms introduced in India in 1991. | 3.39 | 6 | 1 | 2 | 2 | 3 | 2 | 1 | 2 | 1 | 1 | **14** |
| 23 | F | How did the Industrial Revolution change manufacturing? | 3.50 | 6 | 2 | 3 | 3 | 4 | 3 | 2 | 3 | 2 | 2 | **22** |
| 24 | F | What was the significance of the Treaty of Versailles? | 3.85 | 0 | 0 | 5 | 1 | 1 | 3 | 0 | 0 | 0 | 5 | **15** |
| 25 | G | What were the biggest technology news stories in the last 24 hours? | 3.80 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | **4** |
| 26 | G | What major economic developments occurred in the last 7 days? | 3.94 | 1 | 0 | 1 | 1 | 3 | 0 | 0 | 1 | 0 | 1 | **7** |
| 27 | G | What were the most important AI announcements in the last 30 days? | 3.89 | 0 | 0 | 5 | 1 | 1 | 3 | 0 | 0 | 0 | 5 | **15** |
| 28 | G | How has India's inflation trend changed over the last 12 months? | 3.39 | 4 | 0 | 4 | 4 | 4 | 2 | 2 | 3 | 2 | 3 | **24** |
| 29 | H | What major technology conferences are scheduled in the next 3 months? | 3.36 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | **4** |
| 30 | H | Which major space missions are scheduled for launch in 2027? | 3.38 | 6 | 2 | 3 | 3 | 4 | 2 | 2 | 2 | 2 | 2 | **20** |
| 31 | H | What upcoming semiconductor industry events have confirmed dates? | 3.35 | 1 | 0 | 2 | 2 | 3 | 0 | 0 | 1 | 0 | 2 | **10** |
| 32 | H | What are the next major scheduled Indian economic policy announcements… | 3.51 | 4 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | **4** |
| 33 | I | Compare Python and Java for backend development, including performance… | 3.89 | 0 | 0 | 5 | 1 | 1 | 3 | 0 | 0 | 0 | 5 | **15** |
| 34 | I | How do solar panels generate electricity, and what determines their ef… | 3.86 | 1 | 1 | 3 | 3 | 4 | 3 | 1 | 2 | 1 | 2 | **19** |
| 35 | I | Compare India's economic growth with China's over the last five years. | 4.17 | 6 | 2 | 2 | 3 | 4 | 1 | 1 | 2 | 1 | 1 | **15** |
| 36 | I | What are the advantages and disadvantages of local AI models compared … | 3.34 | 1 | 0 | 2 | 2 | 3 | 1 | 0 | 1 | 0 | 3 | **12** |

Source counts and page reads are from the report itself; latency is client-observed HTTP
wall time.

## 6. What the queries actually produced

### A. International news

1. **Bangladesh–Pakistan** — 0 sources, 2.83 s, explicit abstention. Honest, but the
   regression query that motivated the repair could not be answered in a multi-query
   campaign from this IP.
2. **Russia–Ukraine latest** — 0 sources, 3.21 s, abstention.
3. **India–China relations** — 0 sources, 3.10 s, abstention.
4. **New trade agreements** — 6 sources, but 5 are Wikipedia list/economy pages plus one
   Google News tariff story; the answer is a broken fragment
   ("Of Canada Free trade agreements of New Zealand …"). Intent partly understood, answer
   not usable.

### B. India domestic

5. **Economy** — 2 Google News sources, 0 pages read, digest is coherent (World Bank 7.1 %
   FY27 projection) but second-hand and unverified.
6. **Infrastructure** — Wikipedia *WhatsApp* and *India* pages; the answer contains
   WhatsApp's founding story. Complete relevance failure.
7. **Semiconductor** — *Automotive industry in India* + *Defence industry of India*; answer
   is about cars. **Reproducible defect, see §10.**
8. **Policy changes** — *British Raj*, *United States*, *Caste system in India*; answer
   opens with the British Raj. Complete relevance failure.

### C. Technology

9. **AI latest** — one Wikipedia *Artificial intelligence* page, a definition sentence.
10. **Transformers** — five Wikipedia pages; answer is about neural-network types
    generally, not attention/transformers.
11. **RAG vs fine-tuning** — *Glossary of early twentieth century slang* ("Dull insipid,
    disappointing date; see Drag, Oilcan, Pickle, Pill, **Rag**"). Worst answer of the
    campaign; the token "RAG" matched slang.
12. **Quantum latest** — one *Timeline of quantum computing* page, fragment about
    Schrödinger.

### D. Business / finance

13. **Indian stock market** — 0 sources, abstention.
14. **NVIDIA** — four Wikipedia pages including *Alice Huang (executive)* and *Megaspeed*;
    the answer mixes Jensen Huang's biography with an unrelated Singapore company.
15. **EV India vs China** — only China pages; the comparison half (India) is missing and no
    "not covered" note is given.
16. **Gold prices** — one *United States dollar* page, a sentence about the gold standard.

### E. Science / health

17. **Mars discoveries** — six pages including *Mars in fiction*; the answer opens with a
    fiction-history sentence.
18. **Microplastics** — one page, and the engine honestly says nothing could be quoted
    ("here are the pages that were found"). Honest, but not an answer.
19. **Battery storage** — one *Compressed-air energy storage* page, a heading fragment.
20. **CRISPR** — reasonable source set, but the lead is Jennifer Doudna's biography rather
    than how editing works.

### F. History

21. **Roman Empire** — 0 sources, abstention.
22. **1991 reforms** — *Dowry system in India*, *Democracy in India* mixed with economy
    pages; the answer includes dowry and ancient-history sentences.
23. **Industrial Revolution** — on-topic pages, fragmentary answer.
24. **Versailles** — 0 sources, abstention.

### G. Explicit time windows

25. **Last 24 h tech news** — *Disclosure movement* (UFO disclosure), presented without any
    freshness caveat. **Temporal accuracy 0.**
26. **Last 7 days economic** — *Economy of Russia*, text about the 2022 invasion.
27. **Last 30 days AI announcements** — 0 sources, abstention.
28. **India inflation 12 months** — the best answer of the campaign: four Google News
    headlines including CPI figures, but headline-only (no page read) and no date shown, so
    freshness cannot be judged.

**No response in G displayed the interpreted date range, nor a publication date for any
source.** Relative windows are consumed by the query builder but never surfaced or used to
reject stale pages.

### H. Future / scheduled

29. **Conferences next 3 months** — *November 2026 technology outages*. No conference list,
    no dates.
30. **Space missions 2027** — Artemis/Starship pages; mentions "Artemis III (late 2027)" but
    mixes ISS history, and confirmed vs planned is not distinguished.
31. **Semiconductor events** — one news digest headline, no dates.
32. **Indian policy announcements** — *British Raj*, *United States*, *Sri Lankan economic
    crisis*; no upcoming announcements at all.

No invented dates were observed (good), but no confirmed-vs-tentative labelling either.

### I. Comparison / multi-part

33. **Python vs Java** — 0 sources, abstention.
34. **Solar panels** — one *Solar panel* page; answer recounts 19th-century selenium
    history, never explains efficiency.
35. **India vs China growth, 5 years** — six Wikipedia pages about 1991/1978 reforms; the
    "last five years" window is ignored.
36. **Local vs cloud AI** — one Frontiers paper headline, no comparison.

## 7. Provider participation and throttling

- **76 of 87 sources came from Wikipedia; 11 from Google News RSS.** DuckDuckGo Lite, Bing
  and Google HTML contributed **no** surviving sources in any of the 36 queries.
- 21 queries returned Wikipedia-only source sets. 8 returned nothing at all.
- The first three queries of the campaign (including the regression query) returned zero
  sources, consistent with provider throttling after the preceding repair-session probes.
- Back-to-back real-provider testing in this session earlier reproduced the throttling
  directly: DDG `403`, Google News RSS `429`, Google HTML empty.
- **The throttling protection worked as designed**: the engine never retried a 403/429 and
  never exceeded the deadline. Its consequence, however, is that Wikipedia becomes the only
  provider — and the failure mode below then dominates.

## 8. Provider / ranking behaviour observed

- The active provider set is not visible in the API response; only inference from source
  domains and warnings is possible. **Recommendation: expose per-provider participation and
  failure status in `verification` for future campaigns** (not implemented here).
- Page reading is starved: 24 page reads over 36 queries. Most reports are built from
  snippets, which is why answers read as search-result titles with stray sentence
  fragments.
- The verification note correctly labels snippet-only answers, and that warning was present
  on 22 of 36 reports. Honesty is the strongest dimension (mean 2.67/5).

## 9. Temporal accuracy findings

| Requirement | Observed |
|---|---|
| Resolve relative windows | Query builder keeps "last 24 hours"/"next 3 months" in the topic but no interpreted range appears in the report |
| Reject stale sources labelled as current | Not done: *Economy of Russia* (2022 text) answered "last 7 days"; *Disclosure movement* answered "last 24 hours" |
| Distinguish confirmed vs tentative future dates | Not done: Artemis III "planned" presented alongside confirmed launches |
| Show publication dates | `published_at` exists in the source model but is not displayed in the answer or citations |

No fabricated dates were found. The failure is the absence of temporal reasoning, not
invention.

## 10. Reproducible defect (confirmed)

**D1 — Wikipedia related-links snippets and concatenated URLs defeat the relevance gate.**

Reproduction (executed twice, identical result; trace in `repro_semiconductor.json`):

```
Q: What are the latest developments in India's semiconductor manufacturing industry?
→ source 1: "Automotive industry in India"
  url: https://en.wikipedia.org/wiki/Automotive+industry+in+India
  snippet: "vehicle industry in India Electronics and semiconductor manufacturing
            industry in India Hydrogen economy in India Hydrogen internal combustion…"
→ source 2: "Defence industry of India"
→ answer: "The growth of automotive industry in India is fueled by …"
```

Root cause chain:

1. The Wikipedia provider probes titles and builds URLs with `+` instead of `_`
   (70 of 87 source URLs carry `+`), so the URL does not identify the article that was
   matched and may not even be fetchable as intended.
2. The snippet returned for the probe is the page's **related-links strip**, which contains
   the query's own terms ("semiconductor", "manufacturing", "India"), so
   `is_relevant`/`is_directly_relevant` pass a page whose actual subject is different.
3. The page then either fails to read (starving `pages_read`) or contributes automotive
   sentences, and the synthesizer assembles them into an answer.

Verified in isolation: with a genuine automotive snippet, both gates reject the page
(`direct=False strict=False`). The defect is not the gate's thresholds but **what text the
Wikipedia provider feeds it**.

**D2 — Synthesizer sentence selection (multiple queries).** Even with acceptable sources the
lead sentence is often not the answering sentence: CRISPR opens with Doudna's biography,
solar panels with 19th-century selenium, NVIDIA with Megashee/Alice Huang, Mars with
"Mars in fiction". Sentences are selected by keyword overlap, not by whether they answer the
question. 11 answers were ≤ 1 sentence or a bare title.

**D3 — Partial coverage is not reported (query 15).** The India half of an India-vs-China
comparison was absent and the answer did not say so; `evidence_sufficient` was `true`.

**D4 — Source-level date/freshness is unused (category G).** `published_at` is parsed but
neither shown nor used to rank or reject.

## 11. Performance and deadline compliance

| Metric | Result |
|---|---|
| Cold p50 | 3.467 s |
| Cold p95 | 3.946 s |
| Cold p99 | 4.097 s |
| Cold max | 4.174 s |
| Mean | 3.50 s |
| Fastest | 2.714 s |
| > 5 s | 0 |
| `deadline_met: false` | 0 |
| Stage budget overruns | none observed (`timings.total` ≤ 4.6 s incl. HTTP overhead) |
| Provider timeouts | not individually exposed; 8 zero-source runs are the visible symptom |
| Throttled requests | ≥ 8 zero-source + 15 one-source runs, all consistent with throttle-induced provider loss |

Per-stage (representative cold runs):

| Query | planning | search | retrieval | synthesis | total |
|---|---|---|---|---|---|
| Bangladesh–Pakistan (0 src) | 0.000 | 1.699 | 1.065 | 0.000 | 2.764 |
| Transformers (5 src, 3 pages) | 0.000 | ~1.1 | ~2.4 | 0.02 | 3.59 |
| India vs China (6 src, 2 pages) | 0.000 | ~1.2 | ~2.9 | 0.03 | 4.17 |

Search and page retrieval consume the budget; synthesis is effectively free in local
template mode. **No request approached the 5 s ceiling; the slowest was 4.174 s.**

## 12. Cache behaviour (warm)

| Test | Result |
|---|---|
| Immediate repeat of the same query | **3.8 ms**, same report id (cache hit) |
| Repeat after 60 s | **68 ms**, same report id (cache hit) |
| Six-query repeat subset ~7–10 min after the campaign | **0 / 6 hits**; all re-ran cold at 1.80–3.76 s |

Cache works, and its configured TTL is 15 minutes for healthy reports (30 s for degraded
ones). The six-query subset nevertheless missed; the cause was not isolated in this campaign
(possible namespace re-stamp on a provider/brain refresh). Recorded as an **open
observation**, not a confirmed defect. Warm latency when it hits is 4–68 ms.

The 6th warm query was mistyped by shell quoting ("Indias"/"Chinas" without apostrophes) and
is excluded from the warm analysis.

## 13. Poor answers and root-cause classification

| # | Query | Classification |
|---|---|---|
| 1, 2, 3, 13, 21, 24, 27, 33 | zero sources | External rate limiting (primary); provider selection has no resilient second path |
| 4, 5, 22, 28 | fragments / headline digests | Synthesis (sentence selection); page retrieval (0–1 pages read) |
| 6, 7, 8, 15, 32 | off-topic sources | Provider result quality + ranking (D1); Wikipedia-only operation |
| 11 | slang glossary | Provider result quality (homonym "RAG") + ranking (D1) |
| 9, 12, 16, 19, 25, 26, 29, 31, 36 | one weak page, fragment answer | Evidence extraction (snippet only) + synthesis |
| 14, 17, 18, 20, 34 | partial or misordered lead | Synthesis (D2) |
| 35, 30 | wrong time scope | Temporal reasoning (D4) |
| 10, 23 | acceptable sources, weak assembly | Synthesis (D2) |

Not a code defect: the eight zero-source abstentions. They are the correct behaviour under
provider throttling and are *preferable* to invented content.

## 14. Campaign limitations

- One 36-query pass from a single IP; free providers throttled heavily, so Wikipedia's share
  (87 %) is inflated relative to a quiet-IP run. A repeat campaign on a fresh IP would
  likely raise source diversity but not fix D1/D2, which reproduce with Wikipedia alone.
- No LLM brain was configured, so every answer came from the deterministic local synthesizer.
  LLM synthesis may produce more fluent answers but cannot fix wrong source admission.
- Scoring is a single reviewer's rubric applied to captured evidence, not an automated
  grader. Scores and rationales are in `scores.json`.
- Provider-level failure detail is not exposed by the API, so "provider timeout" counts are
  inferred from zero/one-source outcomes.

## 15. Recommended remediation (not implemented — separate decision)

1. **Fix the Wikipedia provider (D1):** build canonical `_`-separated article URLs from the
   returned title, and never use a related-links strip as the snippet — use the extract/lead
   paragraph (`prop=extracts` or the REST summary endpoint) instead.
2. **Gate on the page's own lead, not the probe snippet:** require the article title or
   lead paragraph to contain the entity **and** a focus term before it can enter the pool.
3. **Penalise/limit Wikipedia when the query is news-shaped** (already down-weighted, but it
   is the only survivor under throttling; when the only evidence is encyclopedic, label the
   answer as background rather than current).
4. **Synthesizer answer-sentence selection (D2):** score sentences by question-term coverage
   and prefer the sentence that contains the focus terms over the page's first sentence.
5. **Surface temporal context (D4):** show the interpreted date range and each source's
   publication date, and reject pages older than the requested window for explicit windows.
6. **Expose provider participation/failures** in `verification` so future campaigns can
   attribute losses without inference.
7. **Report partial coverage (D3):** when one half of a comparison has no evidence, state it
   and set `evidence_sufficient: false`.

## 16. Verdict

**PASS WITH LIMITATIONS** on latency and honesty; **PARTIAL** on the campaign as a whole.

Per the defined verdict scale, the umbrella verdict is:

> ### PARTIAL — reproducible software defects affect multiple categories.

Justification against the acceptance criteria:

| Criterion | Result |
|---|---|
| 1. Bangladesh–Pakistan query answers the trade agreement | **Fail in this campaign** (0 sources, abstention; it did answer correctly in isolated runs before the campaign — see `docs/EXPLORE_5S_DEADLINE_AND_QUALITY_REPORT.md`) |
| 2. Results relevant to user intent | Fail (mean relevance 1.75/5; 21/36 Wikipedia-only, many off-topic) |
| 3. Answer grounded in retrieved evidence | Partial (grounded, but in unrelated sentences) |
| 4. Citations support claims | Partial (citations map to sources; the sources are often irrelevant) |
| 5. Insufficient evidence handled honestly | **Pass** (18 labelled / abstained, 0 fabrications) |
| 6. ≤ 5 s hard deadline | **Pass** (max 4.174 s, 0 violations) |
| 7. p95 ≤ 4 s | **Pass** (3.946 s) |
| 8. Provider failures cannot cause multi-minute requests | **Pass** (no request exceeded 4.2 s; no throttled retries) |
| 9. Existing functionality preserved | Pass (deadline, cache, citations, warnings intact) |
| 10. Regression tests and docs updated | Pass for the repair pass; this campaign adds its own report and raw traces |

Latency and honesty are solved. Retrieval relevance is not: under realistic provider
conditions the engine over-relies on Wikipedia, admits pages through related-links snippets,
and assembles answers from sentences that do not answer the question. D1 is reproducible on
demand and should be fixed before the next acceptance run.
