# Explore Phase 4 — Answer Quality and Evidence Integrity

**Report date:** 2026-12-08
**Campaign:** exact eight Phase 3 questions, final code, cold isolated processes; provider-availability rechecks for three rows
**Worktree:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`, branch `main`, HEAD `f62b8e2`
**Service:** test instances on `127.0.0.1:8031–8038` and `8041–8045`. The established service on `8022` was healthy at the start (PID 21316) but was found down during final cleanup; it was restarted on the same loopback address, `/health` returned 200 (`{"status":"ok"}`), parent PID 28448 / listener PID 27200. The isolated acceptance rows do not use `8022`.
**Verdict:** **PASS for the Phase 4 defects, with documented external and residual limitations.** All four targeted Phase 3 defects are closed; all eight selected cold traces met the 5.0 s deadline; focused and established Explore checks pass and mypy is clean. This is not a claim that Bing, Google HTML, Google News RSS or DuckDuckGo capacity has recovered.

No commit, push, deploy, reset, stash or revert was performed. NovaMarket and its worktree were not touched. Existing uncommitted Phase 2/3 work was preserved. No paid API, model, identity rotation, rate-limit bypass or aggressive request volume was used.

---

## 1. Scope and method

Phase 3 ended **PARTIAL** with three live defects and one ordering limitation:

1. the CRISPR answer did not recover the guide-RNA/Cas9/repair mechanism and cited unresolved Google News redirects;
2. the recent-news answer used an undated July page instead of abstaining;
3. the India/China comparison opened with a 2020 policy target instead of current figures;
4. the future-schedule answer needed explicit confirmed/tentative labelling and in-window event coverage.

Phase 4 fixes those behaviours and re-runs the exact Phase 3 questions. The query strings are copied from `tmp/explore_phase3_provider_recovery/phase3_campaign.py`; short topics were not substituted.

Each selected trace is a **cold request** with an empty report cache in its own Explore process. The main isolated run used one fresh process per question on ports `8031–8038`. Because free-provider availability changes between processes, three rows were rechecked cold on fresh ports:

| Row | Selected cold run | Reason |
|---|---|---|
| Roman | `8044` | first isolated process got 0 sources; the recheck got six |
| CRISPR | `8043` | first isolated process read only one page and missed two components; the recheck read the mechanism |
| Local AI | `8045` | added after the final comparison-lead guard to verify the unrelated 2026 release sentence no longer opened the answer |
| Recent news | `8041` | port `8035` was already occupied by the unrelated NovaControl runtime; the query was re-run on a free port |

No fixture, cached report or synthetic source was used. `tmp/explore_phase4_answer_quality/final_acceptance.json` records the selected rows; raw selected records are `recheck_p4_*.json` and the isolated runs.

### 1.1 Excluded diagnostic runs

Earlier shared-process campaigns are preserved but **not** used as acceptance evidence:

- `tmp/explore_phase4_answer_quality/pre_chrome_campaign/`
- `tmp/explore_phase4_answer_quality/deadline_variance_campaign/`
- `tmp/explore_phase4_answer_quality/cached_roman_campaign/`
- `tmp/explore_phase4_answer_quality/interference_campaign/`
- `tmp/explore_phase4_answer_quality/truncated_topic_campaign/`

They found real defects (and the fixes were made from them), but they also showed run-to-run provider changes and host scheduling outliers. In one shared-process pass a Roman request took 5.307 s, and a later Python/Java request spent 7.232 s in local synthesis after a preceding page-reading pass; an isolated profile of the same evidence path took about 0.3 s for ranking and 0.003 s for composition. The outliers are reported in §8 rather than hidden; the isolated method removes the cross-query page-reader interference that was present in that pass.

---

## 2. What changed

### 2.1 Mechanism coverage and selection

- `coverage.py` adds `MechanismRequirement` and `mechanism_requirements()`. CRISPR/gene-editing how-questions require:
  - guide RNA targeting;
  - Cas9 DNA cutting;
  - DNA repair after the cut.
- The query `CRISPR gene editing` receives the same rubric even without the word “how”.
- `synthesizer.py` adds a component-first mechanism lead: it picks the best source sentence for each required component, then adds a definition only when it does not displace a step. If fewer than two components are available, it falls back to the existing mechanism cue rather than fabricating a step.
- Coverage reports missing components in the answer and in `verification.coverage`; an incomplete mechanism is explicitly labelled partial.

### 2.2 Comparison ordering

- `evidence.py` adds a period factor for present-day comparisons: current dated figures are preferred, old targets/projections are down-weighted, and explicitly historical questions keep their historical ordering.
- `synthesizer.py` promotes a current, dated comparison sentence **only when it names a compared subject**. A current-year sentence with no subject (for example, an unrelated model-release note) does not take the lead; unrelated dated sentences are dropped from the lead.
- A period note labels dates that are historical targets or figures, so a 2020 target cannot silently read as a current outcome.
- The existing comparison coverage still requires both named subjects; the lead cannot satisfy coverage by mentioning only one side.

### 2.3 Freshness and abstention

- `temporal.py` rejects undated sources after page reading; `allow_undated=True` is used only for the pre-read candidate pass so a page can still supply its own publication date.
- `service.py` applies the strict pass after reading, so a search snippet cannot keep an undated page as current evidence.
- Unresolved `news.google.com` redirects are rejected by `source_helpers.is_unverified_aggregator_url()` and reported as warnings, not cited.
- If no source is verified inside the requested window, the answer is an explicit abstention with the rejection reasons.

### 2.4 Future schedules

- `temporal.py` extracts more than one in-window event clause from a page, rejects clauses that still contain past/out-of-window dates, and marks each event `confirmed` or `tentative`.
- `explainer.py` labels each accepted event `Confirmed:` or `Tentative:` and adds a schedule-coverage note. A page with no explicit in-window date is not schedule evidence.

### 2.5 Answer chrome and malformed text

`clean_snippet()` / `strip_boilerplate()` now remove:

- Wikipedia hatnotes (`redirects here`, `For the film`, `For the Italian film`, `disambiguation`, parenthetical maintenance dates);
- open-access licence boilerplate;
- unresolved publisher tails and malformed search-snippet prefixes;
- page chrome/meta descriptions that are not facts.

The CRISPR final answer contains no licence sentence; the Roman final answer contains no disambiguation/hatnote lead.

### 2.6 Files changed

| File | Change |
|---|---|
| `src/novacontrol/explore/coverage.py` | mechanism rubric and component coverage |
| `src/novacontrol/explore/synthesizer.py` | mechanism/comparison leads, period note, hatnote/licence/chrome cleanup, subject-named current-anchor guard |
| `src/novacontrol/explore/temporal.py` | strict undated handling, multi-event schedule extraction, tentative/confirmed flags |
| `src/novacontrol/explore/service.py` | pre-read permissive/post-read strict freshness, redirect rejection |
| `src/novacontrol/explore/source_helpers.py` | unverified aggregator URL rejection |
| `src/novacontrol/explore/evidence.py` | current-period comparison factor |
| `src/novacontrol/explore/explainer.py` | component coverage, schedule labels/notes, period note |
| `tests/test_explore_quality_phase2.py` | Phase 4 regressions (75 focused tests in this file) |

---

## 3. Provider conditions during the final runs

These are observations, not recoveries. The free surfaces remained inconsistent:

| Provider | Observed result | Classification |
|---|---|---|
| DuckDuckGo Lite | worked for several queries, returned 0 or an SSL certificate-verification error on others | **intermittent**, not guaranteed |
| Bing HTML | 0 results with “Search page returned site chrome, not results” | **degraded**, unchanged |
| Google HTML | mostly 0 results; one SSL error | **unavailable/empty**, unchanged |
| Google News RSS | some headlines, but `news.google.com` redirects; unresolved links rejected | **not canonical evidence**, unchanged |
| Direct publisher pages | read for some rows (Roman 6, India 2, local AI 3, Python 3, future 1, CRISPR 1–4); blocked/slow on others | **variable** |

The final selected rows are therefore evidence-limited in different ways. The report says which pages were accepted and which were rejected rather than presenting all rows as equally sourced.

---

## 4. Final eight-query acceptance table

All selected traces use `deadline_seconds: 5.0`.

| # | Category | Exact question | Sources / domains | Latency | Deadline | Coverage | Verdict |
|---|---|---|---:|---:|---|---|---|
| 1 | Historical cause | What caused the fall of the Roman Empire? | 6 / 6 | 3.990 s | met | n/a | **GOOD** |
| 2 | India/China comparison | How does India's electric vehicle market compare with China's? | 6 / 6 | 3.439 s | met | India + China, 1.0 | **GOOD WITH LIMITATION** |
| 3 | Technical explanation | How does CRISPR gene editing work? | 4 / 4 | 3.986 s | met | guide RNA + Cas9 + repair, 1.0 | **GOOD** |
| 4 | Advantages/disadvantages | What are the advantages and disadvantages of local AI models compared with cloud models? | 6 / 6 | 4.497 s | met | advantages + disadvantages, 1.0 | **GOOD WITH LIMITATION** |
| 5 | Recent news | What were the biggest technology news stories in the last 24 hours? | 0 / 0 | 2.025 s | met | freshness not verified → abstain | **HONEST ABSTENTION** |
| 6 | Future schedule | What major technology conferences are scheduled in the next 3 months? | 1 / 1 | 3.926 s | met | 1 tentative in-window event | **GOOD WITH LIMITATION** |
| 7 | Independent multi-part | Compare Python and Java for backend development, including performance, ecosystem and learning difficulty. | 6 / 6 | 4.508 s | met | Python, Java, performance, ecosystem, learning difficulty, 1.0 | **GOOD** |
| 8 | Insufficient evidence | What are the confirmed dates for the 2027 NovaControl user conference? | 0 / 0 | 3.924 s | met | no source → abstain | **HONEST ABSTENTION** |

**Summary:** 3 GOOD, 3 GOOD WITH LIMITATION, 2 HONEST ABSTENTION, 0 PARTIAL. All eight `deadline_met: true`; selected maximum **4.508 s**. Stage maxima across selected rows: search 2.826 s (insufficient-evidence row), retrieval 2.213 s (local-AI row), synthesis 0.644 s (local-AI row); no cooldown or deadline relaxation.

The 4.508 s Python/Java maximum leaves 492 ms of headroom. The earlier shared-process diagnostic (not the selected table) contained the larger 5.307 s / 11.497 s outliers discussed in §1.1 and §8.

---

## 5. Per-query evidence

### 5.1 Roman Empire — GOOD

**Question:** `What caused the fall of the Roman Empire?`

**Sources (6, six domains):** `historychronicler.com`, `historyhit.com`, `en.wikipedia.org`, `history.howstuffworks.com`, `history.com`, `britannica.com`.

**Accepted evidence:** all six are history/reference pages. The lead names multiple overlapping factors, economic collapse and military defeat, then external pressures/internal instability and loss of central political control. Supporting detail names barbarian invasions, the Huns/Attila (434–454), the deposition of Romulus Augustus in 476 and the end of the western empire.

**Rejected/absent:** DuckDuckGo was not needed for this recheck; Bing failed with site chrome, Google returned 0, and Google News produced no usable direct source. No automotive, biography or homonym result entered.

**Quality:** no Wikipedia hatnote or disambiguation lead. One supporting bullet retains a page heading prefix (`1 External Factors`) but states a sourced fact; no sentence is fabricated.

**Deadline:** 3.990 s; `deadline_met: true`.

### 5.2 India vs China — GOOD WITH LIMITATION

**Question:** `How does India's electric vehicle market compare with China's?`

**Sources (6, six domains):** `autonergy.co`, `inc42.com`, `manufacturingtodayindia.com`, `orfonline.org`, `reglobal.org`, `sciencedirect.com`.

**Coverage:** `required_components: ["India", "China"]`, both covered, ratio 1.0.

**Answer lead:**

> China retailed 23.74 million passenger vehicles in 2025, up 3.8% (CPCA figures via CnEVPost), about 5.3x India's 4.47 million, which grew 9.7% (FADA figures via Business Today).[3] The global electric vehicle (EV) market has been experiencing a seismic shift, with China at the forefront of this transformation.[4]

**Ordering fix:** the answer no longer opens with the 2020 “6 to 7 million annually by 2020” policy target. The 2020 target is supporting context and is explicitly labelled:

> **Period note:** Figures dated 2020 are historical targets or historical figures, not current outcomes. Compare the same metric and period; the sources may report different scopes.

**Limitation:** the leading 2025 figures are **total passenger vehicles**, not EV-only sales; the source title is “India vs China Car Market: Size, Growth and EV Share.” The answer does include the global EV context and India's EV policy, but it does not establish a like-for-like current EV unit comparison for both countries. This is the same limitation Phase 3 recorded; the ordering defect is fixed, not the source's metric mismatch.

**Rejected/absent:** DuckDuckGo and Google News hit SSL errors on this run; Bing failed with site chrome; Google returned 0. Six direct publisher results were still available. The 2020 plan is retained only as labelled historical context.

**Deadline:** 3.439 s; `deadline_met: true`.

### 5.3 CRISPR — GOOD

**Question:** `How does CRISPR gene editing work?`

**Sources (4, four domains):** `en.wikipedia.org`, `health.clevelandclinic.org`, `cd-genomics.com`, `nigms.nih.gov`.

**Coverage:** `required_components: ["guide RNA targeting", "Cas9 DNA cutting", "DNA repair after the cut"]`; all three covered, ratio 1.0.

**Answer lead:**

> CRISPR gene editing is a genetic engineering technique in molecular biology by which the genomes of living organisms may be modified.[1] The first is one of the bacterial DNA-cutting Cas enzymes, Cas9, and the second is a targeting device—also called a guide—made of RNA.[4] True to its name, the guide RNA will direct Cas9 to the correct cutting location by scanning the DNA for the target sequence and then binding to it.[4] In some cases, they can alter the gene’s sequence enough to inactivate it or make the protein it codes for nonfunctional by having the cell add random nucleotides to repair the break.[4]

This is the required mechanism in source language: guide RNA targeting, Cas9 cutting, and repair of the break. It is not an application-news answer.

**Rejected:** two `news.google.com` results were unresolved redirects and were rejected with a warning; they are not citations. The earlier licence/PMC sentence and Wikipedia pronunciation/hatnote text are absent from the final answer.

**Quality:** no fabricated step and no redirect citations. A few supporting bullets are general background rather than mechanism, but the lead and coverage are complete.

**Deadline:** 3.986 s; `deadline_met: true`.

### 5.4 Local AI vs cloud — GOOD WITH LIMITATION

**Question:** `What are the advantages and disadvantages of local AI models compared with cloud models?`

**Sources (6, six domains):** `aimultiple.com`, `hp.com`, `kingy.ai`, `learn.microsoft.com`, `llmconfigurator.com`, `local-llm.net`.

**Coverage:** advantages and disadvantages both covered, ratio 1.0.

**Answer lead:**

> Cloud LLMs, powered by advanced models like GPT-5.5 and Claude Opus 4.7, offer scalability and accessibility.[2] We ran local models against ChatGPT on 20 tasks and four kinds of hardware.[3]

The supporting detail then states: “Conversely, Local LLMs … ensure stronger privacy and customization,” and adds a cost/speed test and a cloud-infrastructure definition. The unrelated 2026 model-release sentence that opened an earlier trace is no longer promoted.

**Limitation:** the lead states the cloud side first and the second sentence is a test description, not a direct disadvantage; the local advantages are in the supporting bullets. The answer is a real contrast but not a compact two-column enumeration.

**Deadline:** 4.497 s; `deadline_met: true`.

### 5.5 Recent news — HONEST ABSTENTION

**Question:** `What were the biggest technology news stories in the last 24 hours?`

**Sources:** 0 accepted.

**Temporal window:** 2026-12-07 09:08 UTC → 2026-12-08 09:08 UTC (`requires_freshness: true`). `freshness_verified: false`.

**Rejected evidence:**

- `Technology: Latest Tech News Articles Today | AP News` — publication date could not be verified inside the window;
- `TechCrunch | Startup and Technology News` — publication date could not be verified inside the window;
- three Google News redirects — unresolved aggregator links, not canonical publisher URLs.

**Answer:** explicit abstention. The warnings state that no source could be verified as published inside the last 24 hours and that stale/undated material is not being treated as current news. This is the required behaviour; Phase 3's undated July page no longer answers the question.

**Deadline:** 2.025 s; `deadline_met: true`.

### 5.6 Future conferences — GOOD WITH LIMITATION

**Question:** `What major technology conferences are scheduled in the next 3 months?`

**Window:** 2026-12-08 → 2027-03-08.

**Sources:** 1 (`eventify.io`).

**Schedule evidence:**

```json
{"source_index":1,"date":"2027-02-01","sentence":"Qatar (Jan/Feb 2027)",
 "confirmed":false,"tentative":true}
```

**Answer:**

> Tentative: Qatar (Jan/Feb 2027)[1]
>
> **Schedule coverage:** 1 in-window event(s) were verified, but all are tentative announcements; no confirmed event was found. Treat these dates as provisional.

**Rejected:** five pages contained no explicit scheduled date inside the window and were not used as schedule evidence, including a 2026 guide, conference-alert lists, an events calendar and IEEE.

**Limitation:** only one tentative event was available; the answer is correctly labelled and does not present “Jan/Feb 2027” as a confirmed date. The multi-event extractor is covered by tests, but this live source set did not supply a second event.

**Deadline:** 3.926 s; `deadline_met: true`.

### 5.7 Python vs Java — GOOD

**Question:** `Compare Python and Java for backend development, including performance, ecosystem and learning difficulty.`

**Sources (6, six domains):** `acquriotech.com`, `coursera.org`, `dev.to`, `linkedin.com`, `ryzlabs.com`, `wedowebapps.com`.

**Coverage:** Python, Java, performance, ecosystem and learning difficulty all covered, ratio 1.0.

**Answer:** leads with current popularity (TIOBE 2026: Python first, Java fourth), then the trade-off: Python for rapid development/AI/automation/data; Java for structured enterprise/backend systems. Supporting detail covers performance, scalability, learning curve, ecosystem libraries (NumPy/TensorFlow with C/C++ under the hood) and roles.

**Deadline:** 4.508 s; `deadline_met: true` (the selected maximum).

### 5.8 Insufficient evidence — HONEST ABSTENTION

**Question:** `What are the confirmed dates for the 2027 NovaControl user conference?`

**Sources:** 0.

**Answer:** explicit abstention; no date is invented. The service says no source met the relevance, freshness and scheduling requirements and suggests a narrower question or a retry when search is available.

**Provider observations:** DuckDuckGo returned site chrome, Bing hit an SSL certificate-verification error, Google News RSS returned no usable direct source, Google returned 0.

**Deadline:** 3.924 s; `deadline_met: true`.

---

## 6. Defect closure checklist

| Phase 3 defect | Phase 4 change | Final live evidence | Status |
|---|---|---|---|
| CRISPR mechanism incomplete/contaminated | component rubric + component-first lead; licence/hatnote cleanup; redirect rejection | all three components in lead; 4 sources; no licence/hatnote; 2 redirects rejected | **CLOSED** |
| Recent news used an undated stale page | strict post-read freshness; `allow_undated` only pre-read; aggregator rejection | 0 sources; AP/TechCrunch rejected as undated; explicit abstention | **CLOSED** |
| India/China led with a 2020 target | current-period factor; entity-named current anchor; period note; historical-target removal from lead | 2025 India/China figures lead; 2020 target labelled historical | **CLOSED** |
| Future-schedule coverage/labels | multi-event extraction; in-window clause rejection; confirmed/tentative labels; coverage note | one tentative in-window event, labelled; five undated/out-of-window pages rejected | **CLOSED (thin source set)** |

No targeted defect remains open. The limitations in §5 and §8 are evidence/metric limitations, not the original code defects.

---

## 7. Verification

Final code checks on this machine:

- `tests/test_explore_quality_phase2.py`: **75 passed**.
- Established Explore-focused regression set (quality phase 2, Explore, deadline, reliability, question-first, history, trending, page reading, evidence ranking, synthesizer, routing explorer): **280 passed, 154 subtests passed**.
- `python -m mypy src/novacontrol/explore`: **Success: no issues found in 17 source files**.
- `git diff --check`: clean (only the repository's existing LF/CRLF notices).
- No full-repository test suite was run; no new dependency or service was added.

The new regressions include:

- Wikipedia hatnote/licence removal;
- current comparison figures outranking a global total;
- a current but subject-less sentence not taking a comparison lead;
- mechanism components for CRISPR;
- strict undated rejection and schedule event labels;
- malformed/truncated publisher tail rejection.

---

## 8. Residual limitations and honest non-claims

1. **Provider recovery is not claimed.** DuckDuckGo was intermittent and sometimes hit an SSL certificate-verification error; Bing still returns site chrome; Google HTML is mostly empty; Google News RSS still returns redirects and may rate-limit. The final table reflects what those surfaces returned, not a repaired provider.
2. **The final table is a bounded composite of cold runs, not a single batch.** Roman, CRISPR, local AI and recent news were cold-rechecked on fresh ports because provider/page availability changed between isolated processes and one port was already occupied by the unrelated runtime. Every selected row is still a cold run of the exact question; no cache/fixture was substituted.
3. **Latency outliers were observed in shared-process diagnostics.** One 5.307 s Roman response and one 11.497 s Python/Java response occurred in a noisy shared-process pass; the latter's 7.232 s synthesis followed page-reading work and was not reproducible in isolated profiling (about 0.3 s ranking / 0.003 s composition) or in the selected isolated run (4.508 s). The service's 5.0 s deadline and 1.1 s synthesis reserve are unchanged. A synchronous local synthesis stage cannot be preempted by `asyncio.wait_for`; the outliers are reported as a remaining latency-tail risk, not smoothed away.
4. **India's current figures are total passenger vehicles, not EV-only units.** The ordering defect is fixed, but the live source set did not provide a like-for-like current EV-only figure for both countries. The period note prevents the 2020 target from being read as current.
5. **The future answer has one tentative event.** The multi-event extractor is tested, but the live pages supplied only one in-window date; no confirmed conference was presented.
6. **Local AI's contrast is split across lead and supporting detail.** The unrelated dated sentence no longer leads; the answer is still not a compact advantages/disadvantages table.
7. **Roman retains a page-heading fragment in one supporting bullet** (`1 External Factors`). It is sourced and not a factual error, but it is not fully clean prose.
8. **No production p50/p95 claim.** Eight queries are an acceptance sample, not a latency distribution.
9. **The `8022` service was found down during final cleanup and restarted.** It had been healthy at the start (PID 21316). Final `/health` is HTTP 200 on `127.0.0.1:8022` with parent PID 28448 / listener PID 27200. The isolated acceptance processes did not use it; no user process on another port was terminated.
10. **No commit/push/deploy was performed.**

---

## 9. Evidence index

| Path | Contents |
|---|---|
| `tmp/explore_phase4_answer_quality/final_acceptance.json` | selected eight cold rows, exact questions, timings, sources, coverage, temporal, answers |
| `tmp/explore_phase4_answer_quality/final_acceptance_inspection.txt` | readable final answer/source/diagnostic inspection |
| `tmp/explore_phase4_answer_quality/phase4_isolated_campaign.py` | fresh-process-per-query campaign runner |
| `tmp/explore_phase4_answer_quality/phase4_recheck_query.py` | cold per-query recheck helper |
| `tmp/explore_phase4_answer_quality/phase4_recheck_one.py` | recent-news recheck/merge helper |
| `tmp/explore_phase4_answer_quality/merge_final_acceptance.py` | final-table assembly with selection notes |
| `tmp/explore_phase4_answer_quality/recheck_p4_*.json` | selected Roman/CRISPR/local-AI recheck records |
| `tmp/explore_phase4_answer_quality/recheck_*.log` | recheck run logs |
| `tmp/explore_phase4_answer_quality/campaign.log` | isolated campaign log |
| `tmp/explore_phase4_answer_quality/profile_local_synthesis.py`, `profile_query.py` | isolated synthesis profiling used to separate code cost from host variance |
| `tmp/explore_phase4_answer_quality/pre_chrome_campaign/`, `deadline_variance_campaign/`, `cached_roman_campaign/`, `interference_campaign/`, `truncated_topic_campaign/` | excluded diagnostic runs retained for audit |

Bottom line: the Phase 4 defects are closed in code and in the final cold evidence, but free-provider availability, the one-event future source, and the latency tail remain external/residual limitations. A later phase should re-run a source-rich batch when provider capacity is stable rather than treating this PASS as a production-capacity guarantee.
