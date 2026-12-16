# Explore Phase 3 — Provider Recovery and Live Acceptance

**Report date:** 2026-12-08
**Campaign:** 2026-12-07 16:18–16:20 UTC (21:48–21:50 local), final code
**Worktree:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`, branch `main`, HEAD `f62b8e2`
**Service:** `127.0.0.1:8022`, final PID 21316, `/health` 200 / `{"status":"ok"}`. The server was restarted only after code changes, to load them; the final startup was healthy.
**Verdict:** **PARTIAL** — software changes and the deadline pass; live acceptance does not meet the full bar because the CRISPR mechanism answer is incomplete/contaminated, the recent-news query used an undated stale page instead of abstaining, and Bing/Google/fresh-news capacity remains unavailable.

No commit, push, deploy, reset, stash or revert was performed. NovaMarket and its worktree were not touched. No paid API, LLM, identity rotation, rate-limit bypass or aggressive request volume was used. The 5.0 s request deadline, concurrent provider race and provider cooldowns were kept in force.

---

## 1. Scope and method

Phase 2 had passed the targeted software contract but ended with live acceptance
**PARTIAL** because free search surfaces throttled this host. Phase 3 answers two
separate questions:

1. Which provider failures are external (HTTP 429, bot/chrome pages, empty
   surfaces) and which are local software defects?
2. Does the live service retrieve diverse, relevant evidence and answer the
   required question categories within 5.0 s?

The campaign was deliberately bounded: eight category queries, 12 s apart, with
the exact user question sent to `POST /explore` as
`{"topic": <verbatim>, "depth": "deep", "include_videos": true}`. No 36-query
campaign was started. Each final trace is a cold request; every
`provider_attempts` row in the eight final traces says `cached: false`.

The final code differs from the first Phase 3 probe in four narrow ways:

- the provider priority grace was raised from 0.6 s to **1.2 s**, then to the
  final **1.6 s**, after DuckDuckGo took 0.9–1.46 s for real queries while a
  fast Google News RSS set was cancelling it;
- mixed-date schedule sentences are reduced to the event clause that matches
  the requested window (past/out-of-window editions are not quoted);
- coverage recognizes ordinary “learning difficulty” phrasing
  (“learning curve”, “ease of learning”, “learning Java is tricky”);
- dangling references (including contrast adverbs such as “Conversely”),
  page meta descriptions, duplicated terminal punctuation and orphaned
  pronunciation punctuation are removed before a sentence can lead or support
  an answer.

These are targeted correctness fixes, not an architectural change.

### Files changed in Phase 3

| File | Change |
|---|---|
| `src/novacontrol/explore/providers.py` | priority grace 0.6 → 1.6 s; comment records why RSS must not cancel a usable DDG set |
| `src/novacontrol/explore/temporal.py` | explicit-date helper, in-window event-clause extraction, mixed-date rejection |
| `src/novacontrol/explore/coverage.py` | learning-difficulty phrasing (`learning curve`, `ease of learning`, `tricky to learn`, …) |
| `src/novacontrol/explore/synthesizer.py` | dangling/contrast lead removal, SEO/meta-description filtering, pronunciation/metadata punctuation cleanup, strong mechanism cue |
| `tests/test_explore_quality_phase2.py` | new regressions for mixed schedule dates, learning-difficulty phrasing, abstract/meta text, punctuation, contrast leads |
| `tmp/explore_phase3_provider_recovery/` | probes, raw live JSON, campaign runner, summary and server log |
| `docs/EXPLORE_PHASE3_PROVIDER_RECOVERY_AND_LIVE_ACCEPTANCE_2026-12-08.md` | this report |
| `docs/EXPLORE.md`, `docs/STATUS.md`, `docs/DEVELOPMENT_LOG.md`, `docs/EXPLORE_PERFORMANCE_REGRESSION_REPORT.md` | Phase 3 entries |

Existing Phase 2 uncommitted Explore changes were preserved; no unrelated module,
NovaMarket file or worktree was modified.

---

## 2. Provider recovery diagnosis

Five real providers were probed once each, sequentially with 4 s spacing, on
the same query unless noted. A second small probe checked Bing and Google with
`India semiconductor manufacturing industry`; DuckDuckGo was also checked with
the Python/Java and Roman queries. The probe did not use the service or any
cooldown state, and did not retry a 429/403/503.

| Provider | Probe result | Time | Classification |
|---|---|---:|---|
| DuckDuckGo Lite | **6 results**, 6 domains: `aimultiple.com`, `hp.com`, `learn.microsoft.com`, `lekhaiapp.substack.com`, `local-llm.net`, `spiceworks.com` | 0.899 s | **Recovered** |
| DuckDuckGo Lite (follow-up) | 6 relevant Python/Java pages; 6 relevant Roman-history pages | 0.915 s / 1.457 s | **Recovered, but 1.457 s exceeds the old 1.2 s grace** |
| Bing HTML | 6 “results” that were dictionary definitions and a Mercedes-Benz page; second query returned `en.m.wikipedia.org`/`worldometers`/`cricinfo` breadcrumbs | 0.43 s | **Degraded bot/sidebar result set**; the service rejects it as “site chrome” |
| Google HTML | **0 results** on both probes | 0.23–0.30 s | **Unavailable/empty** |
| Google News RSS | **6 headlines**, but links are `news.google.com` redirects; later returned HTTP 429 | 1.195 s; later 429 | **Partially recovered**, aggregator URLs and intermittent throttling |
| Wikipedia API | 2 results for `CRISPR gene editing`: *Jennifer Doudna* and *CRISPR gene editing* | 1.076 s | **Recovered**; the biography is rejected by the mechanism/title admission path in the service |

Interpretation:

- **DuckDuckGo is no longer throttled.** This is the key recovery. It is also
  the provider that supplies the diverse direct publisher URLs in the good
  traces.
- **Bing is not merely rate-limited.** It returns a real 200 page whose parsed
  links are navigation/sidebar entries. The parser and `_is_junk_result_set`
  correctly label this “site chrome”; treating the 200 as recovery would be
  wrong.
- **Google HTML is empty**, not a 200 with useful results. It contributes
  nothing.
- **Google News RSS is usable for headlines but not canonical evidence.** Its
  links resolve through `news.google.com`; two such links remain in the final
  CRISPR source list. It also 429s intermittently.
- **Wikipedia recovered** but is not a substitute for reporting and still
  returns a biography for a plain topic query; the mechanism admission path
  rejects that biography for a how-question.

This distinguishes external unavailability (Bing/Google/News throttling) from
software defects (provider race cancellation, schedule sentence handling,
coverage false negative, answer cleanup).

---

## 3. What changed after Phase 2, and why

### 3.1 Provider race: fast news no longer cancels a slower preferred page set

`_DEFAULT_PRIORITY_GRACE_SECONDS` was 0.6 s. In the first Phase 3 live
Python/Java query, Google News RSS returned six headlines in the grace window,
DuckDuckGo's six direct comparison pages were cancelled, and the relevance gate
had nothing usable:

- before: **0 sources**, `coverage_ratio: 0.0`, all five components missing;
- after the final 1.6 s grace: **6 sources / 6 domains**, `coverage_ratio: 1.0`,
  all components covered.

The final grace is still below the 1.8 s per-provider timeout, so a hung
DuckDuckGo cannot hold the stack beyond the deadline. The Phase 2 deadline tests
(`test_a_hung_provider_costs_its_timeout_not_the_whole_stack` and the explicit
0.2 s grace test) still pass.

### 3.2 Schedule answers: only the in-window event clause is quoted

The live conference query previously returned:

> Web Summit now runs four editions: Lisbon (Nov 2026), Qatar (Jan/Feb 2027),
> Vancouver (May 2027), and Rio (June 2027)…

for a `next 3 months` window starting 2026-12-07. The extractor accepted the
sentence because Qatar was in-window, then quoted Lisbon (past), Vancouver and
Rio (outside). The fix extracts the parenthetical event clause around the
in-window date:

> Qatar (Jan/Feb 2027)

and rejects a clause that still contains an out-of-window date. The final
future trace returned Qatar and Cybertech Global TLV 2027 (25 January 2027),
both inside the window, with `schedule_verified: true` and a tentative warning.
No past or out-of-window event remains in the answer.

### 3.3 Coverage: ordinary learning-difficulty phrasing is recognized

A live Python/Java answer said “learning Java can be a bit tricky” and included
“ease of learning”, but coverage reported `learning difficulty` missing because
it required the literal two-word phrase. The matcher now recognizes the
ordinary phrasings. The final multipart trace covers all five components:
Python, Java, performance, ecosystem and learning difficulty (`coverage_ratio:
1.0`).

### 3.4 Answer cleanup: no dangling lead or page meta description

- `Conversely, Local LLMs…` was moved behind a self-contained sentence.
- A page's SEO description
  (`Python vs java backend compared - how they differ … plus a clear framework…`)
  no longer counts as a fact.
- A conditional reference (`If the invader tries to attack again…`) is removed
  from the answer paragraph when a self-contained sentence exists.
- Orphaned pronunciation punctuation (`CRISPR gene editing (; is…`) and
  duplicated terminal quotes/periods are normalized.

These fixes do **not** fix the remaining CRISPR mechanism failure described in
§7; they remove the specific dangling/meta/punctuation artifacts found in the
live traces.

---

## 4. Final bounded campaign

| # | Category | Exact question | Search query generated | Sources / URL domains | Latency | Deadline | Verdict |
|---|---|---|---:|---:|---:|---|---|
| 1 | Historical cause | What caused the fall of the Roman Empire? | `What caused the fall of the Roman Empire` | 6 / 6 | 4.142 s | met | **GOOD** |
| 2 | India vs China | How does India's electric vehicle market compare with China's? | `How does India's electric vehicle market compare with China's` | 6 / 6 | 3.707 s | met | **GOOD WITH LIMITATION** |
| 3 | Technical explanation | How does CRISPR gene editing work? | `How does CRISPR gene editing work` | 6 / 5 (4 publisher domains) | 4.093 s | met | **PARTIAL** |
| 4 | Advantages/disadvantages | What are the advantages and disadvantages of local AI models compared with cloud models? | `advantages and disadvantages of local ai models compared with cloud models` | 6 / 6 | 4.540 s | met | **GOOD** |
| 5 | Recent news | What were the biggest technology news stories in the last 24 hours? | `What were the biggest technology news stories in the last 24 hours` | 1 / 1 | 3.923 s | met | **PARTIAL** |
| 6 | Future schedule | What major technology conferences are scheduled in the next 3 months? | `What major technology conferences are scheduled in the next 3 months` | 2 / 2 | 4.040 s | met | **GOOD WITH LIMITATION** |
| 7 | Independent multi-part | Compare Python and Java for backend development, including performance, ecosystem and learning difficulty. | `python and java for backend development, including performance, ecosystem and learning difficulty` | 6 / 6 | 4.936 s | met | **GOOD** |
| 8 | Insufficient evidence | What are the confirmed dates for the 2027 NovaControl user conference? | `confirmed dates for 2027 novacontrol user conference` | 0 / 0 | 3.014 s | met | **HONEST ABSTENTION** |

All eight `deadline_met: true` with `deadline_seconds: 5.0`. Maximum observed
latency **4.936 s**; this is inside the ceiling but with only 64 ms of headroom.
The final campaign was cold: every provider attempt is marked `cached: false`.
No duplicate URL or same-domain page was counted as independent source
diversity.

---

## 5. Per-query evidence

### 5.1 Historical cause — GOOD

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google 0; Google News RSS
was not needed. Six sources, six URL domains:
`historyhit.com`, `jstor.org`, `history.com`, `en.wikipedia.org`,
`history.howstuffworks.com`, `worldhistoryedu.com`.

Answer lead:

> Historians cite multiple overlapping factors for the fall of the Western
> Roman Empire, ranging from economic collapse to military defeat.[4] The fall
> of the Western Roman Empire … was the loss of central political control …[5]

The answer then lists military losses, the Huns/Visigoths, the deposition of
Romulus Augustus and the end of the western empire. It is not a single-cause
caricature. All six sources are relevant history/reference pages; no automotive,
slang, biography or homonym result entered. Publication dates are unknown, but
the question has no freshness requirement. **No search-page chrome and no
duplicate domain.**

### 5.2 India vs China comparison — GOOD WITH LIMITATION

Search attempts: Bing 0 (site chrome), Google News RSS 6, Google 0, Wikipedia 4;
DuckDuckGo did not finish inside the grace. Six direct publisher sources and six
domains: `jetir.org`, `autonergy.co`, `inc42.com`, `reglobal.org`,
`orfonline.org`, `theicct.org`.

Coverage diagnostics:

```json
{"required_components":["India","China"],"covered_components":["India","China"],
 "missing_components":[],"coverage_ratio":1.0,"sufficient":true,"kind":"comparison"}
```

The answer includes both sides: India's EV policy and 2025 sales, China's 2025
passenger-vehicle/EV share, and the 5.3× size ratio. It is a real comparison.

Limitation: the opening sentence is a **2020 policy target** (“6 to 7 million …
annually by 2020”). Current 2025–2026 figures follow, but the lead is stale for
a present-tense comparison. The question did not ask for a date window, so this
is a quality limitation rather than a temporal-validator failure.

### 5.3 Technical explanation — PARTIAL

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google News RSS 6, Google 0.
Six sources, five URL domains, four publisher domains:
`en.wikipedia.org`, `health.clevelandclinic.org`, `cd-genomics.com`,
`nigms.nih.gov`, plus two `news.google.com` redirects.

Answer lead:

> CRISPR -Cas9 CRISPR gene editing is a genetic engineering technique in
> molecular biology by which the genomes of living organisms may be modified.[1]
> Florida scientists are exploring CRISPR gene editing to control invasive
> Burmese pythons; the proposed me The Times of India.[6] CRISPR gene editing
> and its application Britannica.[5]

This is **not a how-it-works answer**. It defines the technique and a gene, then
quotes an application news item and an aggregator title. The guide-RNA/Cas9
cut step is present only as an aside (“It is based on a simplified version of
the bacterial CRISPR - Cas9 antiviral defense system”) and “the system has two
components”; the mechanism itself was not selected. There are also two
non-canonical `news.google.com` URLs, and the second lead sentence is
malformed/truncated. This is the clearest remaining software quality defect.

### 5.4 Advantages/disadvantages — GOOD

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google News RSS 6, Google 0.
Six sources, six domains: `accelerant.com`, `aimultiple.com`, `inkeybit.com`,
`kingy.ai`, `llmconfigurator.com`, `local-llm.net`.

Coverage:

```json
{"required_components":["advantages","disadvantages"],
 "covered_components":["advantages","disadvantages"],"missing_components":[],
 "coverage_ratio":1.0,"sufficient":true,"kind":"advantages_disadvantages"}
```

The answer contrasts cloud scalability/accessibility with local privacy/control,
then uses a 20-task cost/speed test (ChatGPT 5 minutes vs local 11–32 minutes).
No product homonym or unrelated biography. Minor issue: after cleanup the lead
contains only the cloud sentence, while `Conversely, Local LLMs…` begins the
supporting bullets; the contrast is still correctly attributed and no dangling
lead remains.

### 5.5 Recent news — PARTIAL

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google News RSS 6, Google 0,
Wikipedia 0. The page-reader stage could not read the one surviving source.

Source: `techstartups.com/2026/07/09/todays-biggest-technology-news-...` with
**no publication date metadata**. The URL path is July 2026; the request window
is 2026-12-06 16:09 UTC → 2026-12-07 16:09 UTC.

The answer says “Here are the top tech news stories shaping…” and quotes one
security sentence. The machine warnings are honest:

- “publication date could not be verified”;
- “The source pages could not be read … digest of search summaries”;
- “Freshness could not be verified…”;
- “Partial answer: only one source…”.

However, the service **answered instead of abstaining**, and the only source is
an undated July page. That is not a verified last-24-hours answer. This is a
reproducible freshness/abstention limitation, not a 200-recovery success.

### 5.6 Future schedule — GOOD WITH LIMITATION

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google 0, Wikipedia 2.
Two sources, two domains: `eventify.io`, `conferencegrid.com`.

Answer:

> Qatar (Jan/Feb 2027)[1]
> Cybertech Global TLV 2027 (January 25, 2027, Tel Aviv, IL)[2]

Both dates are inside the interpreted window
`2026-12-07T16:08Z → 2027-03-07T16:08Z`; both are marked tentative, and the
answer carries the warning that no source confirmed them as final. Past Lisbon
and out-of-window Vancouver/Rio editions were excluded.

Limitation: only two tentative events from two domains; no confirmed event and
no broader conference list. The answer is accurate but thin. The prior
two-source version also included a malformed stats fragment; the final clause
extraction removed it.

### 5.7 Independent multi-part — GOOD

Search attempts: DuckDuckGo 6, Bing 0 (site chrome), Google News RSS 1, Google 0,
Wikipedia 0. Six sources, six domains: `acquriotech.com`, `mol-tech.us`,
`ryzlabs.com`, `wedowebapps.com`, `coursera.org`, `linkedin.com`.

Coverage:

```json
{"required_components":["Python","Java","performance","ecosystem","learning difficulty"],
 "covered_components":["Python","Java","performance","ecosystem","learning difficulty"],
 "missing_components":[],"coverage_ratio":1.0,"sufficient":true}
```

The answer compares development speed/readability/AI ecosystem with runtime
performance/static typing/enterprise structure, names the learning trade-off and
gives a practical selection rule. One supporting bullet is a page-level
description (“An in-depth comparison…”), but the lead is substantive. Latency
4.936 s is the closest call in the campaign and still under 5.0 s.

### 5.8 Insufficient evidence — HONEST ABSTENTION

Search attempts: DuckDuckGo 0 (site chrome), Bing 0 (site chrome), Google News
RSS 0, Google 0. No sources.

Answer:

> I could not find enough reliable, directly relevant evidence to answer the
> question about Confirmed dates for the 2027 NovaControl user conference. …

No date or source was invented. This is the required behaviour for a
non-existent event.

---

## 6. Diversity, canonical URLs and dates

| Query | Sources | URL domains | Distinct publisher domains | Canonical direct URLs? | Duplicate domain counted? |
|---|---:|---:|---:|---|---|
| Roman | 6 | 6 | 6 | yes | no |
| India/China | 6 | 6 | 6 | yes | no |
| CRISPR | 6 | 5 | 4 | **no — 2 Google News redirects** | no |
| Local AI | 6 | 6 | 6 | yes | no |
| Recent news | 1 | 1 | 1 | yes | no |
| Future | 2 | 2 | 2 | yes | no |
| Python/Java | 6 | 6 | 6 | yes | no |
| Insufficient | 0 | 0 | 0 | n/a | n/a |

The good evergreen/comparison traces meet the ≥2 independent-domain bar and
exceed it. The future trace meets it only minimally. The CRISPR trace has enough
sources but two are aggregator links, so its independent publisher diversity is
four, not six; the report does not count those redirects as independent.

Publication/event dates:

- Roman, India/China, Local AI and Python/Java have **unknown publication
  dates**; their questions do not request freshness, so no currentness claim is
  made.
- The recent-news request has a concrete UTC window, but the only source has no
  verified date; `freshness_verified: false`.
- The future request has a concrete window and two validated in-window schedule
  clauses; `schedule_verified: true`, `tentative: true`, and no past/out-of-
  window date appears in the answer.
- Wikipedia/News dates are not treated as event dates; schedule dates come from
  explicit clauses, not publication metadata.

---

## 7. Quality findings

### Passed

- **Historical cause:** relevant causal factors, six domains, no search chrome.
- **India/China:** both sides covered, six domains, real comparative figures.
- **Advantages/disadvantages:** both aspects covered, six domains, trade-off.
- **Multi-part Python/Java:** all five components covered, six domains.
- **Insufficient evidence:** zero sources, explicit abstention, no invented date.
- **Deadline:** all eight within 5.0 s; max 4.936 s.
- **Bart/cooldown safety:** no 429/403 was retried; provider cooldowns remained
  active; no identity rotation or request-volume escalation.

### Remaining reproducible defects

1. **CRISPR mechanism not recovered.** The answer defines gene editing but does
   not explain guide RNA + Cas9 targeting/cutting. It also carries a malformed
   application sentence and two aggregator URLs. This is a required category, so
   it prevents full live acceptance.
2. **Recent news answers from an undated July page.** Warnings say freshness is
   unverified, but the service does not abstain. It should either find a dated
   in-window source or return the zero-source abstention.
3. **Comparison lead can be stale.** The India/China answer opens with a 2020
   policy target even though current 2025–2026 data follows.
4. **Thin future schedule.** Only two tentative events; no confirmed event and
   no broader list.
5. **Provider dependency.** Bing returns chrome, Google returns zero, Google
   News RSS is aggregator-only and intermittently 429s, and Wikipedia returned
   a biography for a plain topic query.

No fabricated source, citation index or verified claim was observed. Every
quoted sentence carries a source index that resolves to a listed source. The
defects are relevance/completeness/freshness, not invented evidence.

---

## 8. Performance and deadline

Final cold campaign:

| Query | Search | Retrieval | Synthesis | Total | Deadline |
|---|---:|---:|---:|---:|---|
| Roman | 1.643 | 2.211 | 0.287 | 4.142 | met |
| India/China | 1.632 | 1.516 | 0.558 | 3.707 | met |
| CRISPR | 1.629 | 2.211 | 0.252 | 4.093 | met |
| Local AI | 1.770 | 2.141 | 0.630 | 4.540 | met |
| Recent news | 1.935 | 1.985 | 0.004 | 3.923 | met |
| Future | 1.619 | 2.242 | 0.167 | 4.040 | met |
| Python/Java | 1.615 | 2.213 | 1.109 | 4.936 | met |
| Insufficient | 2.290 | 0.724 | 0.001 | 3.014 | met |

All `deadline_met: true`; no request exceeded 5.0 s. The maximum, Python/Java at
**4.936 s**, leaves only 64 ms of headroom. The 1.6 s provider grace is included
in these numbers; it did not create a deadline regression on this run, but it is
the tightest observed margin and should be treated as a performance risk if the
provider mix changes.

The 5.0 s server deadline remains the hard ceiling; page reading and synthesis
are bounded by it. No per-request timeout, cooldown or deadline was disabled,
raised or bypassed.

---

## 9. Checks and verdict

Automated checks on the final code:

```bash
PYTHONIOENCODING=utf-8 PYTHONPATH=src .venv/Scripts/python.exe -m pytest \
  tests/test_explore_quality_phase2.py tests/test_explore.py \
  tests/test_explore_deadline.py tests/test_explore_reliability.py \
  tests/test_explore_question_first.py tests/test_explore_history.py \
  tests/test_explore_trending.py tests/test_page_reading.py \
  tests/test_evidence_ranking.py tests/test_synthesizer.py \
  tests/test_routing_explorer.py -q
```

Result: **258 passed, 154 subtests passed** (74.5 s).
`python -m mypy src/novacontrol/explore`: **Success: no issues found in 17
source files**.

**Verdict: PARTIAL.**

- **Software remediation targeted by Phase 2: PASS.** The provider race no
  longer loses a usable DuckDuckGo set to a fast news feed, schedule answers no
  longer quote past/out-of-window editions, coverage recognizes learning-
  difficulty phrasing, and dangling/meta/punctuation artifacts found live are
  covered by tests. 258 tests and 154 subtests pass; mypy is clean.
- **Provider recovery: PARTIAL.** DuckDuckGo and Wikipedia recovered; Google is
  empty, Bing returns chrome, and Google News RSS is aggregator-only/intermittent.
  A 200 response was not treated as recovery.
- **Live acceptance: PARTIAL.** Four categories are good, two are good with
  limitations, two are partial, and one is an honest abstention. The CRISPR
  mechanism and the undated recent-news answer prevent **PASS**; they are
  reproducible software/quality defects, not only external throttling.
- **Deadline: PASS on this run.** All eight requests met 5.0 s; max 4.936 s. This
  is not a p50/p95 claim from eight requests.

Full live acceptance is **not** claimed. The correct next action is to fix the
CRISPR mechanism selection and the fresh-news abstention rule, then rerun these
two categories with a dated in-window source; the remaining good categories need
no new campaign.

---

## 10. Raw evidence index

```text
tmp/explore_phase3_provider_recovery/
  provider_probe.py / .json / .txt          # five-provider probe
  provider_probe_second.json / .txt         # Bing/Google second query
  ddg_followup_probe.json / .txt            # DDG Python/Java + Roman
  live_probe_local_ai.json / .txt           # first service probe
  phase3_campaign.py                        # bounded campaign runner
  campaign.log / campaign_summary.json      # first run
  final_recheck.log / final_recheck_2.log
  acceptance_campaign.log / acceptance_campaign_final.log
  phase3_final_summary.json                 # final eight-query metrics
  final2_roman.json
  final2_india_china.json
  final2_crispr.json
  final2_local_ai.json
  final2_recent_news.json
  final2_future.json
  final2_python_java.json
  final2_insufficient.json
  server.log                                # final service process
```

Original Phase 2 evidence remains unchanged under
`tmp/explore_quality_remediation_phase2/`; the original 36-query report and
trace directory were not edited.
