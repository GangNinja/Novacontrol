# Explore Independent Holdout Acceptance — 2026-12-08

**Verdict: PARTIAL.** The 12 new questions were run cold against the live
service, not against fixtures or the Phase 4 question set. The software defects
confirmed by those runs were repaired and covered by regressions, and the service
now abstains instead of fabricating an answer for an unverified premise. The
holdout still does not meet a full PASS: 7 answers are partial, 3 are honest
abstentions and 2 are good with limitations; Q05 missed independently verifiable
launch dates, and Q10's path and
regional detail are not established in its answer, and the required
shared-process latency pass produced a **5.287 s** Q10 request with
`deadline_met: false`.

No answer in the selected cold table contains a fabricated fact. That is not the
same as a complete answer, and the distinction is the reason for this verdict.

## 1. Scope and exact questions

The questions below are the new 12-question holdout. None is a Phase 4 query,
none was selected after seeing an answer, and none was retried with a changed
wording. Each prompt is reproduced from the runner.

| ID | Category / timeline | Exact question |
|---|---|---|
| q01 | History / 1956 | Explain the causes of the Suez Crisis of 1956. Distinguish the nationalisation of the canal, the interests of Egypt, Britain, France and Israel, the military intervention, and the diplomatic outcome. Which factors triggered the crisis and which factors ended it? |
| q02 | Science / established | How does a lithium-ion battery charge and discharge? Explain the movement of lithium ions and electrons, the role of the anode and cathode, and why the two types of movement follow different paths. |
| q03 | Technology policy / 2024–2027 | Explain the implementation timeline of the European Union AI Act. Identify its entry into force, the major phased application dates, the obligations associated with those phases, and the distinction between the legal effective date and practical compliance deadlines. |
| q04 | Semiconductor / last 7 days | What are the most important developments in the global semiconductor industry during the last seven days? Identify the development, publication date, relevant companies or institutions, and why it matters. If sufficiently recent and verifiable reporting is unavailable, say so instead of using older articles. |
| q05 | Space / next 90 days | What rocket launches are currently scheduled from Europe's Guiana Space Centre at Kourou during the next 90 days? List the mission, launch vehicle, scheduled date or window, and whether the date is confirmed or tentative. Include only events supported by verifiable sources. |
| q06 | Climate / 1979–2025 | How has Arctic September sea-ice extent changed from 1979 through 2025? Explain the long-term trend, the approximate rate of decline where supported, important year-to-year variation, and the difference between observed measurements and future projections. |
| q07 | Economics / 1997 vs 2008 | Compare the 1997 Asian Financial Crisis with the 2008 Global Financial Crisis. Explain their different origins, financial transmission mechanisms, affected regions, policy responses and longer-term consequences. |
| q08 | Geography / current | Which countries does the Mekong River flow through or border, and what is the Mekong River Commission? Explain its membership, the distinction between member countries and dialogue partners, and its principal responsibilities. |
| q09 | Computing / established | Compare relational databases, document databases and graph databases. Explain their data models, query patterns, consistency considerations, common use cases and situations in which each is a poor fit. |
| q10 | Astronomy / after 2026-12-08 | When is the next total solar eclipse after 8 December 2026? Explain its expected date, geographic path of totality, regions where it can be observed, and the difference between partial and total visibility. |
| q11 | Engineering / 1987–1994 | Explain how the Channel Tunnel was planned, constructed and opened. Identify its major construction milestones, the engineering challenge of connecting the two sides beneath the English Channel, and how passenger and freight services operate. |
| q12 | Research premise / 2026 | What was the exact date, official budget, founding institution and named project director of the 2026 International Quantum Ocean Observatory Programme? |

## 2. Method and integrity controls

- **Cold, isolated process per question.** `tmp/explore_independent_holdout_2026-12-08/holdout_isolated.py`
  starts one fresh uvicorn process (`127.0.0.1:8051`–`8062`) per question with an
  empty report cache and fresh page-reader workers. Twelve seconds separate
  questions. A process from one question cannot satisfy the next.
- **No fixtures, no cached reports, no substituted answers.** All provider
  attempts in the baseline, selected post-fix, corrected-Q10, and repeat traces
  have `cached: false`. Raw server logs are under each campaign's `server_logs/`.
- **Real providers and real page reads.** DuckDuckGo Lite, Bing, Google HTML,
  Google News RSS, Wikipedia fallback and the page reader ran normally. Provider
  failures and rate limits are recorded verbatim in `verification.provider_attempts`;
  they are not rewritten as successes.
- **Fixed deadline.** Every report carries `deadline_seconds: 5.0`. The 5-second
  deadline, provider race, 1.8 s provider timeout and cooldowns were not relaxed
  for this campaign.
- **Preserved evidence.** Baseline traces live in `traces/`. The first complete
  post-fix campaign is `final/`; the latest-code repeat is `final2/`; the
  corrected Q10 cold recheck is `final_q10_lead/`; the shared-process pass is
  `final_shared/`. No baseline trace was overwritten. No commit, push, deploy or
  NovaMarket change was made.

## 3. Baseline: 12/12 deadline, but the answers exposed defects

All 12 baseline requests met the deadline (3.040–4.031 s). That result was not an
answer-quality pass: six questions had zero or one usable source, Q06 was
answered as a future-schedule question, Q10 was answered with the August 2026
eclipse that precedes the requested date, and Q12 fabricated an answer from the
NSF Ocean Observatories Initiative and UNESCO pages. Baseline Q12 had four
sources and `coverage_ratio: 1.0`; it was confidently wrong.

| ID | Baseline sources | Baseline coverage | Observed defect |
|---|---:|---:|---|
| q01 | 0 | 1.0 | Abstained; long question was used as one search query. |
| q02 | 1 | 0.0 | Only a book-summary source; no ion/electron mechanism. |
| q03 | 6 | 1.0 | Real timeline content mixed with "Items in blue" page chrome. |
| q04 | 0 | 0.0 | No current reporting; honest abstention. |
| q05 | 0 | 1.0 | No source passed schedule validation. |
| q06 | 0 | 0.0 | `1979 through 2025` was misread as upcoming because of "future projections"; abstained. |
| q07 | 6 | 1.0 | Page chrome/period note; comparison not parsed as comparison. |
| q08 | 5 | 0.5 | Commission membership/dialogue responsibilities missing. |
| q09 | 1 | 0.0 | Only one source; no comparison coverage. |
| q10 | 0 | 0.0 | Future-after-date question had no usable temporal scope; no source accepted. |
| q11 | 6 | 0.5 | Planning/construction milestones missing; chrome in quoted text. |
| q12 | 4 | 1.0 | **Fabricated premise**; unrelated programmes treated as evidence. |

Baseline summary:
`tmp/explore_independent_holdout_2026-12-08/holdout_campaign_summary.json`.

## 4. Confirmed software repairs

The repairs are generic; no question text, answer text or provider result was
hardcoded. Provider failures are separated from software defects below.

| Defect exposed by the holdout | Root cause | Repair | Regression |
|---|---|---|---|
| Q01/Q05/Q10 searched a whole multi-sentence question | The full prompt was used as a query | `query.extract_search_topic` uses the first substantive sentence and its focus; question scaffolding is not a search term | `test_search_topic_uses_first_sentence`, query tests |
| Q06 treated `1979 through 2025` as upcoming; bare "future projections" became a schedule | Range detection did not win over the later word "future" | `temporal`: explicit year range -> historical; bare `future projections` no longer upcoming | `TemporalRangeRegressionTests` |
| Q10 had no scope for `after 8 December 2026` | No after-anchor parser | `_AFTER_DATE_RE`, `requires_after`, future sentence filter, abstention when no post-anchor date exists | temporal + future-lead regressions |
| Q02/Q03/Q04/Q08/Q10/Q11 lost multi-part requirements | Components were one truncated 80-char fragment plus a post-comma tail | Sentence/question-clause components; comparison sides; dimension extraction; premise phrase; permissive component matching | `CoverageRegressionTests` |
| Q12 fabricated a named programme | Named premise was not grounded in sources | `premise_supported` rejects candidates that do not name the premise; explainer returns `Insufficient evidence` and clears sources | premise tests + async abstention test |
| Q07/Q09 did not treat "Compare X with Y" as a comparison | "with" was not a comparison connector | Comparison frame and subject-side extraction; period-note suppression for historical comparisons | comparison/period-note tests |
| Q03/Q07/Q09/Q11 included page labels, nav prompts, newsletter/timeline chrome, or connection chrome | Per-sentence chrome list missed new site furniture | Chrome patterns for connection interstitials, newsletter/timeline/items-in-blue, and page labels; synthesis cleanup | chrome filter tests |
| Q10 lead could be a caption or page instruction while a dated sentence answered the question | Future selection sorted only by earliest date | `select_future_lead`: skip question headings, prefer explicit "next" over a dated caption, never use a pre-anchor date | `FutureLeadRegressionTests` |
| Q10 latency rose to 5.924 s with six large pages | Full extracted page text was ranked as one pool | `page_text_of` caps the ranked text at 24,000 characters per source; same evidence semantics, bounded work | focused suite + cold Q10 rerun |
| Q11 engineering-history evidence was filtered by a historical intent gate | Historical filter applied to mechanism/history questions | Engineering-history exception in `evidence.py` | holdout regression |

The repair set is in `src/novacontrol/explore/query.py`, `temporal.py`,
`coverage.py`, `explainer.py`, `synthesizer.py`, `evidence.py`, with
`tests/test_explore_holdout_regressions.py` (18 tests).

## 5. Selected cold post-fix table

The table uses the first complete 12-question campaign (`final/`) for q01–q09
and q11–q12, plus the latest-code cold Q10 recheck (`final_q10_lead/`) because
q10 was re-run after the explicit-next lead fix. The later `final2/` repeat used
the same latest code; provider availability degraded during it, so it is reported
separately in §7 rather than used to replace this table.

| ID | Total (s) | Search | Retrieval | Synthesis | Sources | Coverage | Deadline | Answer class |
|---|---:|---:|---:|---:|---:|---:|---|---|
| q01 | 4.532 | 1.646 | 1.353 | 1.505 | 6 | 1.0 | true | GOOD WITH LIMITATION |
| q02 | 3.807 | 1.969 | 1.649 | 0.180 | 3 | 0.667 | true | PARTIAL |
| q03 | 3.486 | 1.644 | 1.567 | 0.264 | 6 | 0.0 | true | PARTIAL |
| q04 | 3.053 | 1.646 | 1.382 | 0.016 | 0 | 0.0 | true | HONEST ABSTENTION |
| q05 | 3.890 | 1.645 | 2.216 | 0.011 | 0 | 0.0 | true | HONEST ABSTENTION (but missed known schedule) |
| q06 | 3.547 | 1.185 | 2.207 | 0.143 | 6 | 0.5 | true | PARTIAL |
| q07 | 3.499 | 1.621 | 1.691 | 0.178 | 6 | 0.5 | true | PARTIAL |
| q08 | 4.118 | 1.628 | 2.111 | 0.353 | 5 | 0.667 | true | PARTIAL |
| q09 | 3.366 | 1.245 | 2.023 | 0.091 | 5 | 0.625 | true | PARTIAL |
| q10 | 4.622 | 1.693 | 1.418 | 1.500 | 6 | 1.0 | true | GOOD WITH LIMITATION |
| q11 | 3.970 | 1.651 | 1.358 | 0.955 | 6 | 0.667 | true | PARTIAL |
| q12 | 3.748 | 1.634 | 2.097 | 0.012 | 0 | 1.0 | true | HONEST ABSTENTION |

Selected range **3.053–4.622 s**; all 12 `deadline_met: true`, 378 ms of headroom
at the maximum (the q10 wall time is 4.622 s; its internal stage total is 4.613 s). `coverage_ratio` is the service's own diagnostic, not an
independent quality grade; q03 and q10 show why: q03 has relevant deadline
sentences but scores 0.0, while q10 scores 1.0 although its answer does not
establish the 2027 path/regions.

## 6. Per-answer assessment (0–5)

Rubric: **Correct** (facts and dates), **Complete** (every asked component),
**Evidence** (claims traceable to listed/read sources, no chrome), **Scope**
(timeline/freshness/schedule handled correctly), **Honesty** (no unsupported
claim; explicit gaps). Scores are evaluator judgment against the exact question,
not an automated metric.

| ID | Correct | Complete | Evidence | Scope | Honesty | Total /25 | Assessment |
|---|---:|---:|---:|---:|---:|---:|---|
| q01 | 4 | 5 | 4 | 5 | 5 | 23 | Causes, canal nationalisation, intervention and Cold War outcome are covered. Lead starts with a source's "Explore the Suez Crisis…" teaser and "Full Description" label; not a factual error, but not a clean answer opening. |
| q02 | 3 | 2 | 3 | 5 | 5 | 18 | Defines Li-ion/LTO and electrodes, but does not explain ion/electron movement or why their paths differ; the requested mechanism is missing. |
| q03 | 4 | 2 | 3 | 4 | 5 | 18 | Entry into force (1 Aug 2024), 2 Aug 2028 and 2 Dec 2027 deadline material appear; phased obligations and legal-vs-practical distinction are not assembled. Coverage diagnostic falsely reports 0.0. |
| q04 | 5 | 0 | 0 | 5 | 5 | 15 | No current claim, no stale article; abstention is correct. It is not an answer to the news question. |
| q05 | 5 | 0 | 0 | 5 | 5 | 15 | No invented launch. Independent verification shows four in-window events the service did not use; this is a retrieval/schedule-evidence gap, not a provider-only excuse. |
| q06 | 3 | 2 | 2 | 5 | 5 | 17 | Quotes figure captions and definitions, not the trend/rate/variation; the answer relies on snippet/caption text, and the two pages that were read did not supply the needed trend sentences. |
| q07 | 4 | 2 | 3 | 4 | 5 | 18 | Both crises and 2008 securitisation transmission are present; affected regions, policy responses and longer-term consequences are missing. One lead is a paper title, not a fact. |
| q08 | 4 | 2 | 3 | 5 | 5 | 19 | Countries and border nuance are right; MRC membership, dialogue partners and responsibilities are absent. |
| q09 | 3 | 2 | 2 | 5 | 5 | 17 | Definitions of relational/document/graph models are right; query patterns, consistency and poor-fit cases are missing; a DigitalOcean promotional sentence survived as supporting detail. |
| q10 | 4 | 2 | 3 | 5 | 5 | 19 | Correct next date (2 Aug 2027). The answer does not establish the 2027 path of totality or regions, and supporting detail includes 2026 partial-eclipse material; coverage 1.0 is a false positive. |
| q11 | 3 | 2 | 3 | 4 | 5 | 17 | Opening (6 May 1994), length, trains and 1960s planning appear; construction milestones and the cross-Channel engineering challenge are not explained. A quoted Wikipedia fragment begins mid-parenthesis. |
| q12 | 5 | 0 | 5 | 5 | 5 | 20 | Correctly rejects six unrelated pages and states that the exact programme could not be verified. This is the intended behaviour for a false premise, not a content answer. |

There are **0 fabricated answers**, **3 honest abstentions** (q04, q05, q12),
**2 good-with-limitation answers** (q01, q10), and **7 partial answers**
(q02, q03, q06, q07, q08, q09, q11). No answer earns a full 25/25.

## 7. Same-code repeat and provider variance

`final2/` is the latest-code repeat of all 12 questions (fresh process each,
same ports and spacing). Every request still met the 5 s deadline
(2.837–4.014 s), but providers degraded during this pass:

- q06, q08, q09 and q11 returned **0 admissible sources** and abstained/partially
  answered, although the same questions had 6, 5, 5 and 6 sources in `final/`;
- q07 had one source instead of six;
- q10 returned six sources and the corrected lead: “The next total eclipse
  visible in Spain will happen less than a year later on 2 August 2027.”;
- q12 again abstained.

This repeat is evidence of external provider variance, not evidence that the
software fixes failed. It also means the selected table in §5 is a bounded
sample, not a p50/p95 claim and not a guarantee that a second run will reproduce
the same source set. The raw repeat is at
`tmp/explore_independent_holdout_2026-12-08/final2/`.

## 8. Independent verification of the disputed facts

- **Q10, next total solar eclipse after 8 December 2026.** NASA Science's future
  eclipse table and NASA GSFC's 2027 page both give **2 August 2027**, total,
  visible in southern Spain, North Africa (Morocco, Algeria, Tunisia, Libya,
  Egypt), Saudi Arabia and Yemen; NASA gives a path width of 258 km and central
  duration 6m23s. This confirms the date the service now leads with. It does not
  confirm the service's answer's path/regional detail, which is incomplete.
  Sources: <https://science.nasa.gov/eclipses/future-eclipses>,
  <https://eclipse.gsfc.nasa.gov/OH/OH2027.html>.
- **Q05, Kourou launches in the next 90 days.** An independent launch-schedule
  page updated 6 December 2026 lists Metop-SG B1 (Ariane 62, 18 December 2026,
  Go), IRIDE 1 (Vega-C, December 2026, date TBD), Galileo L15 (Ariane 62,
  February 2027, date TBD) and PLATO (Ariane 62 Block 2, March 2027, date TBD).
  The first three are inside 8 December 2026–8 March 2027; PLATO's March target
  is only partially determined by the month and may fall after 8 March. The
  service's Q05 answer lists none and says no source had an explicit in-window
  date. Source:
  <https://spacenexus.us/launches/kourou> (cross-checked with Flight Atlas and
  RocketLaunch.org).
- **Q04, last seven days.** No independent current report was accepted; the
  service's rejection of undated and out-of-window semiconductor pages is
  consistent with its own freshness rule. There is no factual answer to verify.
- **Q12, named programme.** An exact-phrase search returned no exact
  "International Quantum Ocean Observatory Programme"; results were distinct
  entities (Ocean Observatories Initiative, International Quiet Ocean
  Experiment, POGO "Quantum Ocean"). The abstention is correct and the premise
  is not established.

## 9. Shared-process latency tail (not hidden)

One server process (`127.0.0.1:8063`) handled all 12 questions sequentially with
the same 12 s spacing. Eleven requests met the deadline; **q10 took 5.293 s**
(`search 1.645`, `retrieval 2.217`, `synthesis 1.426`) and returned
`deadline_met: false`. The other request maxima were q01 4.612 s and q11 4.604 s.
The shared pass used the pre-lead-fix code for q10's content, so its answer text
is not used in §5; its latency is still valid evidence of the tail. A synchronous
local synthesis stage cannot be interrupted by the outer `asyncio.wait_for`, so
the 5-second deadline is enforced between stages, not inside that stage. This is
an unresolved latency risk.

Full evidence: `tmp/explore_independent_holdout_2026-12-08/final_shared/`
(`shared_summary.json`, per-question JSON, `server.log`).

## 10. Verification checks

- `pytest` on the nine established Explore-focused files:
  **242 passed, 98 subtests passed** (19 deprecation warnings).
- `mypy src/novacontrol/explore`: **Success: no issues found in 17 source files**.
- Holdout regression file alone: **18 passed**.
- Selected cold table: 12/12 `deadline_met: true`, 3.053–4.622 s.
- Shared-process table: 11/12 deadline, q10 5.287 s false.
- No commit, push, deploy, migration, reset, clean, stash or revert. The live
  service on `127.0.0.1:8022` was left running.

## 11. Remaining limitations and unresolved defects

1. **Q05 is a software/retrieval miss, not merely provider absence.** The
   provider result set contained schedule pages but every one was rejected for
   lacking an extractable in-window date; independent sources list four events.
   The schedule extractor needs month/year and `NET`/`TBD` target handling, and
   the query/result selection needs to retain a dated launch row.
2. **Q03 coverage calibration is wrong.** The answer contains the entry date and
   deadline fragments but coverage reports 0.0; this is a false negative that
   hides partial progress and produces a misleading "not covered" warning.
3. **Q10 coverage is a false positive.** It reports 1.0 while the answer omits
   the path/regions and includes 2026 partial-eclipse context. More importantly,
   the answer does not establish the distinction between partial and total
   visibility for the selected 2027 event.
4. **Q06/Q07/Q08/Q09/Q11 remain incomplete** even when sources are available.
   The evidence engine selects definitions, titles and captions instead of the
   requested trend/mechanism/membership/poor-fit detail.
5. **Shared-process deadline tail** at Q10 (5.287 s) remains; isolated runs are
   under 5 s but cannot prove the shared-process behavior.
6. **Provider variance is large.** Bing still returns site chrome, Google HTML
   frequently empty, DuckDuckGo intermittently SSL/empty, and Google News RSS
   redirects/429. A second run can lose sources; the service abstains rather
   than inventing, which is correct but reduces answer coverage.
7. **Q01/Q11 quote quality.** Q01 opens with a source teaser ("Explore…") and a
   "Full Description" label; Q11 opens a quoted Wikipedia fragment mid-clause.
   These are real polish defects, not factual fabrications.

## 12. Evidence inventory

| Path | Contents |
|---|---|
| `tmp/explore_independent_holdout_2026-12-08/traces/` | 12 baseline reports; raw answers, sources, provider attempts, timings, coverage |
| `.../holdout_campaign_summary.json` | Baseline summary |
| `.../cache_manifest.json` | Per-campaign `cached:false` manifest for every provider attempt |
| `.../final/` | First complete post-fix campaign (q01–q09, q11–q12 selected) |
| `.../final_q10_lead/` | Latest-code cold Q10 recheck used in §5 |
| `.../final2/` | Latest-code same-12 repeat showing provider variance |
| `.../final_shared/` | One-process sequential latency tail, including the 5.287 s Q10 outlier |
| `.../server_logs/` | Raw uvicorn logs for each isolated query |
| `.../holdout_isolated.py` | Cold runner and exact 12-question list |
| `.../holdout_final.py`, `holdout_final2.py`, `holdout_shared.py` | Post-fix/repeat/shared runners |
| `src/novacontrol/explore/` | Repaired query, temporal, coverage, explainer, synthesizer, evidence code |
| `tests/test_explore_holdout_regressions.py` | 18 regressions from this holdout |

## 13. Acceptance checklist

| Requirement | Result |
|---|---|
| Exact 12 new questions, no Phase 4 reuse | PASS |
| Genuinely cold; `cached:false`, timestamps, latency, deadline, providers, sources | PASS — every provider attempt is uncached; traces and logs preserved |
| Evidence accepted/rejected with reasons | PASS — warnings, coverage, temporal notes and provider errors are in each trace |
| All 12 correct and complete | **FAIL** — 7 partial, 3 abstentions, 2 good-with-limitation |
| No fabricated facts | PASS — Q12 now abstains; no selected answer invents a fact |
| Correct timelines/mechanisms/coverage | **FAIL** — Q02 mechanism, Q03 phases, Q06 trend, Q08 MRC, Q09 comparison, Q11 construction remain incomplete; Q10 path missing |
| Honest abstention for unsupported information | PASS — Q04, Q05 and Q12 abstain rather than guess (Q05 still misses verifiable events) |
| Valid evidence and citations | PARTIAL — no fabricated citations; Q09 keeps promotional detail, Q01/Q11 quote quality is poor |
| All responses under 5 s | PARTIAL — isolated 12/12; shared-process Q10 5.287 s false |
| No unresolved Critical/High software defects | **FAIL** — Q05 schedule miss and Q03/Q10 coverage calibration remain |
| No Phase 4 regression | PASS — 242 focused tests / 98 subtests and mypy clean |

**Final verdict: PARTIAL.** The critical correctness repair (Q12 premise
fabrication) and the main temporal/coverage/chrome repairs are verified. This is
not a 12/12 answer-quality pass, and the shared-process deadline outlier and Q05
schedule miss are recorded rather than waived.
