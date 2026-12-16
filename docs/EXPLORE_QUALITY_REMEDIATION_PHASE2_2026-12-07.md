# Explore Quality Remediation — Phase 2

**Date:** 2026-12-07
**Scope:** the quality defects reproduced by the 36-query real-world acceptance campaign
(`docs/EXPLORE_36_QUERY_REAL_WORLD_ACCEPTANCE_2026-12-06.md`, preserved unchanged).
**Worktree:** `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl`, branch `main`, uncommitted work preserved.
**Not done:** no commit, push, deploy, reset, stash or revert; NovaMarket and its worktree were not touched;
no second 36-query campaign was started.

---

## 1. Reproduced root causes

The pre-fix reproduction is stored verbatim in
`tmp/explore_quality_remediation_phase2/repro_before.txt`; the admission probe is
`probe_admission.py`. The confirmed causes were:

1. **Wikipedia snippets were not the page.** The content-search API's snippet can be cut
   from related links or page chrome. The provider then accepted the snippet as evidence
   even when the title and article lead were about another subject. The automotive page
   passed both relevance gates for the semiconductor question because its related-links
   text contained “semiconductor manufacturing”.
2. **The title probe trusted a raw API URL.** It built `.../Automotive+industry+in_India`;
   the `+` segments are not canonical Wikipedia URLs, and the page title was not checked
   against the requested subject.
3. **Query cleaning deleted the subject.** The trailing prepositional clipper turned
   `what caused the fall of the Roman Empire` into `what caused fall`, so the correct
   historical pages could not pass relevance.
4. **Evidence was ranked, not answered.** The composer took highly scored sentences with
   no intent filter: a Nobel biography led a CRISPR mechanism answer, 1883 selenium led a
   solar-panel explanation, and an unrelated Singapore company appeared in an NVIDIA
   cause answer.
5. **Coverage was source count.** A one-sided India/China comparison reported
   `evidence_sufficient: true` because six sources existed, not because both sides did.
   The phrasing “How does India's market compare with China's?” was not even classified
   as a comparison.
6. **Time was words, not a window.** “Last 24 hours”/“last 7 days” were not resolved to
   timestamps; publication dates were not parsed or applied; there were no temporal
   diagnostics. A stale UFO/disclosure page was accepted as current.
7. **A future-schedule answer was not built from scheduled dates.** Even when the page
   contained a valid date, the answer could open with an undated blurb or a past event.
8. **Bot-check pages were read as prose.** A live technology-news query quoted
   “Please wait while your request is being verified…”, which passed the HTML prose test.
9. **A dangling sentence could lead.** “If the invader tries to attack again…” opened a
   CRISPR explanation although its antecedent was on a different page; page headings
   (“What Is the Working Principle…?”) and pronunciation/etymology asides were also
   served as answer prose.

---

## 2. Files changed

| File | Change |
|---|---|
| `src/novacontrol/explore/web_search.py` | Wikipedia `generator=search` + `prop=extracts|info` lead retrieval; canonical underscore URLs; subject validation; compact question search; early exit on 429/403/503 |
| `src/novacontrol/explore/query.py` | possessive handling; generic-subject list; subject anchors; acronym/expansion matching; named-subject guard on the clipper; comparison-aware validation; title-entity rules |
| `src/novacontrol/explore/temporal.py` | **new**: temporal scope detection, UTC windows, publication parsing, source filtering, schedule evidence, diagnostics |
| `src/novacontrol/explore/coverage.py` | **new**: required components (sides, dimensions, subquestions, aspects), evidence-based coverage and missing-component diagnostics |
| `src/novacontrol/explore/evidence.py` | intent-aware scoring/cues, biography/history filtering, causal filtering, acronym-homonym filtering, global score floor |
| `src/novacontrol/explore/synthesizer.py` | partial-answer labelling; lead/support floors; mechanism-led how-answers; self-contained lead; heading/question rejection; pronunciation/etymology and bot-check cleanup; preferred schedule evidence |
| `src/novacontrol/explore/explainer.py` | coverage and temporal integration; schedule sentences as validated lead evidence; tentative-schedule warning; verification diagnostics |
| `src/novacontrol/explore/service.py` | temporal filter before/after page reads; deduplicated temporal notes; Wikipedia subject defence and current-events downweight; candidate-pool fix; bounded Wikipedia fallback budget |
| `src/novacontrol/explore/source_helpers.py` | publication date ignores update/modified timestamps; verification carries `coverage` and `temporal` |
| `src/novacontrol/explore/page_reader.py` | bot-check/challenge pages are not prose |
| `src/novacontrol/explore/models.py` | additive `snippet_source` field |
| `src/novacontrol/explore/providers.py` | Google News RSS preserves `pubDate` as `published_at`; marks `snippet_source="rss"` |
| `tests/test_explore_quality_phase2.py` | 47 focused regressions (Wikipedia admission, synthesis, coverage, temporal, schedule, service integration) |
| `tests/test_page_reading.py` | bot-check page regression |
| `tmp/explore_quality_remediation_phase2/` | reproduction, admission/temporal probe, live traces, server log |

No unrelated module was modified. The original 36-query report and its traces were not
edited.

---

## 3. Before and after

| Case | Before (`repro_before.txt`) | After (`repro_after.txt`, `probe_after.txt`) |
|---|---|---|
| Semiconductor vs automotive Wikipedia | automotive page admitted; `+` URL | automotive rejected; canonical semiconductor page admitted |
| RAG vs fine-tuning | slang/glossary contamination | slang and glossary rejected; retrieval/fine-tuning page admitted (acronym expansion) |
| CRISPR lead | “Doudna won the Nobel Prize…” | technique + Cas9 mechanism; biography filtered |
| Solar lead | “In 1883, Charles Fritts…” | mechanism (photovoltaic conversion) + efficiency; history filtered |
| NVIDIA lead | founded + Megaspeed + causal | causal GPU sentence only; unrelated company filtered |
| India/China coverage | `evidence_sufficient: True` from source count | required `India`, `China`; missing side makes the answer partial |
| Last 24 hours | old page accepted; no window | `last 24 hours` UTC window; stale page rejected; diagnostics present |
| Future schedule | no date validation | explicit date required; tentative/confirmed flag; date-led answer |
| Bot-check page | quoted as news | rejected as non-prose |

The raw helper `verification()` still returns `evidence_sufficient: True` if called with no
coverage/temporal arguments; that is the legacy signature, not the service path. The
service and `ResearchExplainer` now pass both, and the integration tests below pin the
service behaviour. Do not use the raw helper alone as a coverage proof.

---

## 4. Wikipedia admission improvements

- One API call per search: `generator=search` + `prop=extracts|info` returns each hit's
  title, **lead extract** and canonical URL. The validator sees the article's own opening
  paragraph, never a related-links snippet.
- Canonical URLs are rebuilt from the title with underscores; `+` path segments and
  malformed title-probe URLs are not admitted.
- Admission validates title **and** lead against distinctive subject anchors; an acronym
  may be established by its expansion (`RAG` → “Retrieval-augmented generation”).
- Question scaffolding is removed for the Wikipedia search only (`What is the difference
  between RAG and fine-tuning?` → `rag fine-tuning`), which fixed the API returning
  Gregory Peck and a music glossary. Admission is still judged against the original
  question, so the compact query cannot relax the subject test.
- A mechanism question must name its subject in the title before its lead can admit a
  page; a biochemist's biography that mentions “CRISPR gene editing” is not how CRISPR
  works.
- 403/429/503 exits the provider immediately instead of probing the exact title and three
  prefixes; the provider stack's 120 s cooldown still applies.
- Wikipedia is down-weighted for current-event queries and is not a substitute for
  reporting. Historical/evergreen pages remain admitted (automated Rome/CRISPR/solar
  controls).

---

## 5. Synthesis quality improvements

- Evidence ranking is intent-aware: mechanism, cause, comparison and definition have
  different cue weights. Biography/history material is dropped for technical questions
  when enough non-biographical sentences remain; cause answers are restricted to causal
  sentences when a cause exists; acronym homonyms are filtered unless the expansion or a
  subject anchor is present.
- A global 0.70 score floor keeps a weak third sentence out of the lead; support uses
  0.35. The lead is at most three complete sentences when page text exists.
- How-questions promote the best mechanism sentence to the lead. Efficiency definitions
  that merely say “is converted into electricity” no longer count as the mechanism.
- A lead cannot be a question heading, and a sentence starting with a conditional or
  pronoun (“If…”, “This…”, “It…”) is moved behind a self-contained sentence.
- Pronunciation/IPA and etymology asides are stripped from quoted prose; page headings
  that survive are no longer used as facts.
- Every quoted sentence keeps its source index, and the sources line resolves only the
  indices actually used. Missing components are named in the answer itself, not only in
  diagnostics.
- Explicit schedule evidence is passed into the answer as a preferred lead, so a future
  events answer opens with validated dates rather than an undated blurb. Tentative dates
  produce a warning distinguishing them from confirmed events.

---

## 6. Coverage-validation results

`coverage.analyze_coverage` identifies:

- both sides of a comparison, including “compare with”, “versus”, “vs.” and
  “difference between”;
- both sides of an advantages/disadvantages question (aspect split takes precedence over
  a product comparison);
- dimensions named after “including / in terms of / across / on” plus known dimension
  words;
- independent sub-questions split on `, and what/why/how/...`;
- missing components and a coverage ratio computed from **evidence sentences**, not
  source count.

The live India/China EV request returned:

```json
{"required_components":["India","China"],"covered_components":["India","China"],
 "missing_components":[],"coverage_ratio":1.0,"sufficient":true,"kind":"comparison"}
```

The focused one-sided regression (only China evidence) returns `India` in
`missing_components`, `sufficient: false`, and writes “Not covered by the available
evidence” into the answer. Automated tests cover India/China, advantages/disadvantages,
three dimensions, two independent questions and partial labelling.

---

## 7. Temporal-validation results

Recognized scopes: latest/recent (30 days), last 24 hours, last 7/30 days, last 12 months,
upcoming (90 days), next 3 months, explicit 2027 and historical years. Relative ranges are
resolved against the request time in UTC; a date-only publication date means end of day,
a month-only date means end of month.

- Recent windows reject stale sources, reject reference material as current reporting,
  and keep undated non-reference pages only with an explicit “publication date could not
  be verified” note. `freshness_verified` is false unless every surviving source has a
  date inside the window.
- Future windows require an explicit scheduled date inside the window. A bare year is
  evidence only for a full-year window; a date must sit in a sentence with a scheduling
  cue. `tentative` is true when the sentence says planned/expected/aimed and lacks a
  strong confirmed cue.
- Diagnostics: `temporal_scope`, `temporal_kind`, `interpreted_start`, `interpreted_end`,
  `requires_freshness`, `requires_schedule`, `source_publication_dates`,
  `freshness_verified`, `schedule_verified`, `schedule_evidence`, `notes`.
- Update timestamps are never used as publication dates.

Live results: the semiconductor request was interpreted as “recent (last 30 days)” with
explicit start/end and all six sources marked `unknown`; the answer was correctly marked
`evidence_sufficient: false` rather than presented as current. The recent-news request
rejected a July 2026 story as stale and abstained with 0 sources. The future-schedule
request had no source with a date inside the window in the degraded run and abstained
instead of inventing one.

---

## 8. Automated test results

Command:

```bash
PYTHONIOENCODING=utf-8 PYTHONPATH=src .venv/Scripts/python.exe -m pytest \
  tests/test_explore_quality_phase2.py tests/test_explore.py \
  tests/test_explore_deadline.py tests/test_explore_reliability.py \
  tests/test_explore_question_first.py tests/test_explore_history.py \
  tests/test_explore_trending.py tests/test_page_reading.py \
  tests/test_evidence_ranking.py tests/test_synthesizer.py \
  tests/test_routing_explorer.py -q
```

Result: **252 passed, 154 subtests passed** (67 s).
`python -m mypy src/novacontrol/explore`: **Success: no issues found in 17 source
files**.

The Phase 2 file alone is 47 tests. It covers:

- Wikipedia related-links contamination, misleading snippets, malformed title-probe URLs,
  plus-sign normalization, irrelevant rejection, historical/evergreen admission;
- CRISPR, solar mechanism, NVIDIA cause, RAG/fine-tuning, introductory-paragraph
  rejection, citation indices, no fabrication when evidence is incomplete;
- India/China (including “compare with” phrasing), advantages/disadvantages, three
  dimensions, missing subquestion, partial labels;
- last 24 h / 7 d / 30 d / 12 months, upcoming 3 months, 2027, old page with recent
  update metadata, unknown dates, bot-check pages, schedule date evidence.

The focus suite `tests/test_explore_quality_phase2.py` is **47 passed** in 0.4 s.

---

## 9. Live-provider results

Service: `127.0.0.1:8022`, started from this worktree. Traces:

- `tmp/explore_quality_remediation_phase2/live_01_semiconductor.json` … `live_08_...json`
- `live_batch_summary.json`
- `live_focus_crispr.json`, `live_focus_solar.json`, `live_focus_solar_final.json`
- `server.log`, `repro_before.txt`, `repro_after.txt`, `probe_after.txt`

### Final eight-query batch

| Query | Sources | Sufficient | Scope | Latency | Result |
|---|---:|---|---|---:|---|
| Semiconductor latest | 6 | false (undated freshness) | recent 30 d | 2.175 s | relevant Indian semiconductor sources; no automotive page |
| RAG vs fine-tuning | 6 | true | none | 2.109 s | IBM/explainer sources; correct difference |
| India vs China EV | 6 | true | none | 1.446 s | both components covered; comparison answer |
| CRISPR mechanism | 5 | true | none | 1.079 s | degraded: News-RSS application headlines; lead is an application, not mechanism |
| Solar mechanism | 4 | false | none | 1.115 s | degraded: off-angle “underwater solar cells” lead; missing-component label |
| Last 24 h tech news | 0 | false | last 24 h | 0.005 s (cache) | stale story rejected; honest abstention |
| Next 3 months conferences | 0 | false | next 3 months | 1.064 s | no explicit in-window date; honest abstention |
| Bangladesh–Pakistan trade | 0 | false | none | 2.674 s | provider returned nothing usable; honest abstention |

All eight returned `deadline_met: true` with `deadline_seconds: 5.0`; maximum observed
latency 2.674 s. The 0.005 s row is a cached identical request and is not a cold result.

### Focused live checks (fresh process)

- CRISPR: 3.933 s, 6 sources, `evidence_sufficient: true`; answer opened with a CRISPR
  mechanism sentence after the pronunciation/aside cleanup and no longer with the
  biography. It still contained a later conditional sentence; the automated
  dangling-lead test pins the current rule.
- Solar: 3.517 s, 6 sources, `evidence_sufficient: true`; answer opened with “solar panels
  are made up of solar cells, which absorb sunlight” rather than the 47.6% efficiency
  record. The mechanism lead is present but shallow; this is a remaining quality limit,
  not a deadline failure.
- The final solar micro-fix (exclude “converted into electricity” from the mechanism-lead
  cue) is covered by the focused test; it was made after the focused traces and is not
  claimed as live-verified.

### Provider throttling (external, reported separately)

The final runs were degraded by the free search surfaces, not by an Explore crash:

- `DuckDuckGoLiteSearchProvider` returned **0 results in ~0.2 s** for repeated queries
  (direct provider probes confirmed), although earlier runs returned six.
- `BingSearchProvider` returned “Search page returned site chrome, not results”.
- `GoogleSearchProvider` returned 0.
- Wikipedia answered a direct probe but `HTTP 429` appeared repeatedly; the process-wide
  120 s cooldown then skipped it for later queries.
- `GoogleNewsRssSearchProvider` continued to return six headlines, which is why evergreen
  CRISPR/solar answers degraded to news-application blurbs and pages were unreadable.

This is external rate limiting/bot blocking. No cooldown, timeout or deadline was
disabled or raised to hide it.

---

## 10. Performance impact

- Hard deadline unchanged: **5.0 s** (`deadline_met: true` on every live request).
- Eight final live requests: 0.005–2.674 s, median 1.281 s; no request exceeded 5 s.
- Focused live requests: 3.517 s (solar), 3.933 s (CRISPR).
- Coverage and temporal work is linear in at most six sources and bounded evidence
  sentences; no extra provider wave or page-read stage was added. The Wikipedia fallback
  budget is capped at 1.0 s and only runs when fewer than two sources survive; the
  concurrent provider race and 1.8 s per-provider timeout are unchanged.
- This was a correctness pass, not a new latency campaign; no p50/p95 claim is made from
  eight requests.

---

## 11. Remaining limitations

1. **Free-provider throttling dominates live quality.** With DuckDuckGo/Bing/Google
   blocked, Google News RSS supplies headlines, not page prose. Evergreen mechanism
   answers can then be shallow or off-angle even though they are labelled honestly.
2. **Page reads are often unavailable.** When pages are unread, the local engine can only
   quote search blurbs; the “digest of search summaries” warning is the correct signal.
3. **Schedule data is sparse.** Many conference pages list a year or a range without a
   single in-window date; the engine abstains rather than infer one.
4. **Freshness is often unverifiable.** Many specialist pages/pdfs carry no publication
   date; those answers are marked insufficient rather than presented as current.
5. **Heuristic quality.** Coverage, intent and temporal detection are deterministic
   form rules, not a semantic parser. They fix the reproduced cases; unusual phrasings can
   still be misclassified.
6. **Local no-LLM prose is quotation-based.** It cites every sentence but does not write
   flowing synthesis; that remains the documented trade-off of the local-first path.
7. **No campaign run.** A new 36-query campaign was intentionally not started; it needs
   provider capacity, and the prior report remains historical acceptance evidence.

---

## 12. Updated acceptance verdict

**Software remediation: PASS on the targeted contract.** Every confirmed regression has
a focused automated test; the Wikipedia contamination cases reject, historical retrieval
still admits, the targeted arbitrary-sentence cases are corrected or labelled, missing
coverage is detected, temporal windows are explicit, and the 5 s deadline holds. mypy is
clean and the existing Explore suites pass.

**Live acceptance: PARTIAL, conditional on provider health.** The healthy-provider runs
showed the intended behavior (relevant semiconductor sources, correct RAG comparison,
both EV sides, mechanism-led solar/CRISPR, schedule dates when present). The final
preserved batch was degraded by external DuckDuckGo/Bing/Google/Wikipedia throttling:
CRISPR/solar fell back to news headlines and the last three queries abstained. That is an
external limit, not a reason to relax relevance, freshness or schedule checks.

Do not run the next 36-query campaign until the free search surfaces recover. The
remediation is complete; the next acceptance decision is the operator's.

---

### Evidence index

```
tmp/explore_quality_remediation_phase2/
  repro_before.py / repro_before.txt       # pre-fix reproduction
  repro_after.txt                          # post-fix helper output
  probe_admission.py / probe_after.txt     # admission + temporal probe
  live_01_semiconductor.json
  live_02_rag_finetuning.json
  live_03_india_china_ev.json
  live_04_crispr.json
  live_05_solar.json
  live_06_recent_news.json
  live_07_future_schedule.json
  live_08_bangladesh_pakistan_trade.json
  live_batch_summary.json
  live_focus_crispr.json
  live_focus_solar.json
  live_focus_solar_final.json
  live_acceptance.py
  server.log
```

Original acceptance evidence, unchanged:
`docs/EXPLORE_36_QUERY_REAL_WORLD_ACCEPTANCE_2026-12-06.md`,
`tmp/explore_36_query_acceptance/`.
