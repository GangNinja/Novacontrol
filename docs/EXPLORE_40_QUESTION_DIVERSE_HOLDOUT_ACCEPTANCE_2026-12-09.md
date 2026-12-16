# Explore 40-Question Diverse Holdout Acceptance — 2026-12-09

**Final verdict: PARTIAL.** The campaign ran 40 new questions across 10 categories in
isolated and shared mode. The system gave a substantive answer to 37 questions, with correct
or partly correct evidence, made 2 honest abstentions, and gave 1 wrong answer (q14). One
isolated request and one shared request missed the 5 s target. Six shared requests
had no sources. This is not a clean acceptance.

## Scope and rules

- 40 questions, 4 per category, fixed in `tmp/explore_40q_2026-12-09/corpus.json`.
- These questions are new. They do not reuse or paraphrase the earlier 12-question holdout.
- Same corpus in both modes.
- Isolated mode: one fresh uvicorn process and empty cache per question.
- Shared mode: one uvicorn process, all 40 questions in sequence, empty cache at start.
- Live free search providers and page reads. No mocks, fixtures, saved responses or replays.
- Target: <5.0 s per request.
- No question, entity, date, answer, URL, country, mission or query exception was added to the code.
  A source search found corpus words only in general comments and test examples, not in
  a corpus-specific branch.
- No commit, push, deploy, migration or NovaMarket change.

## Scorecard

`V` = independently checked against a named source in the verification section.
`I/S` = isolated/shared sources. `Cov I/S` = coverage ratio reported by the engine.
`n/a*` = the rerun trace kept the answer and sources but not the HTTP elapsed time.

| # | ID | Category | Type | Iso s | Shared s | Src I/S | Cov I/S | V | Verdict | Reason |
|---|----|----------|------|------:|---------:|--------:|--------:|---|---------|--------|
| 1 | q01 | Science/Tech | How/why explanatory | 4.358 | 4.162 | 6/6 | 1.00/1.00 | - | **PASS** | Correct refrigeration-cycle explanation; exact COP figures not required by the answer. |
| 2 | q02 | Science/Tech | Comparison | 2.825 | 2.140 | 4/2 | 1.00/0.50 | - | **PARTIAL** | Comparison is thin; includes the unsupported claim that only COVID-19 vaccines use mRNA. |
| 3 | q03 | Science/Tech | Cause-and-effect | 5.560 | 4.505 | 6/6 | 1.00/1.00 | - | **PASS** | Faulty Falcon update, broad Windows reach, and recovery are covered. |
| 4 | q04 | Science/Tech | Direct factual | 4.227 | 3.316 | 6/6 | 1.00/1.00 | V | **PARTIAL** | 2034 first plasma and 2039 D-T stated; research-operation start is omitted. |
| 5 | q05 | Space | Why explanatory | 4.145 | 3.223 | 6/6 | 1.00/1.00 | - | **PARTIAL** | Dynamo shutdown is correct; the lead is ad boilerplate, not evidence. |
| 6 | q06 | Space | Comparison | 3.919 | 3.726 | 6/6 | 0.50/0.50 | V | **PARTIAL** | Artemis III LEO demonstration is correct, but the Artemis II profile and crews are missing. |
| 7 | q07 | Space | Direct factual | 4.059 | 4.198 | 6/6 | 1.00/1.00 | V | **PASS** | April 2030 Jupiter arrival and instrument set match NASA. |
| 8 | q08 | Space | Direct factual | 2.804 | 3.516 | 4/3 | 0.50/0.50 | - | **PARTIAL** | L2 and MIRI temperature are present; main science results are not covered. |
| 9 | q09 | Current | Multi-part | 3.237 | 3.680 | 6/6 | 0.67/0.67 | - | **PARTIAL** | Climate-finance and theme outcomes present; debt and Africa commitments are incomplete. |
| 10 | q10 | Current | Numerical | 3.645 | 3.260 | 0/0 | 0.00/0.00 | - | **ABSTAIN** | Provider and relevance filters returned no usable sources; no answer was fabricated. |
| 11 | q11 | Current | Uncertainty | 3.921 | 2.066 | 0/0 | 0.00/0.00 | - | **ABSTAIN** | No usable current sources; time-sensitive claims were not asserted. |
| 12 | q12 | Current | Premise challenge | 3.875 | 2.296 | 0/0 | 0.00/0.00 | - | **PASS** | Correct premise challenge; five unrelated candidates were rejected. |
| 13 | q13 | Economics | Comparison | 4.022 | 2.018 | 6/0 | 1.00/0.00 | - | **PASS** | QE/QT balance-sheet channels are explained correctly. |
| 14 | q14 | Economics | Numerical | 3.977 | 3.313 | 6/5 | 1.00/1.00 | V | **FAIL** | Wrong period and figures: September 3.7% is called most recent; November 2.7% is absent. |
| 15 | q15 | Economics | Cause-and-effect | 4.017 | 1.786 | 6/0 | 1.00/0.00 | - | **PASS** | Rate differential and carry-trade pressure explain yen weakness in 2024. |
| 16 | q16 | Economics | Numerical | 2.753 | 1.820 | 6/0 | 1.00/0.00 | - | **PARTIAL** | NVIDIA lead and December 2026 market cap present; no past-year ranking change. |
| 17 | q17 | Geography | Why | 3.991 | 4.025 | 6/6 | 1.00/1.00 | - | **PARTIAL** | Names climate and human pressure but gives no rainfall/land-use interaction mechanism. |
| 18 | q18 | Geography | Cause-and-effect | 2.609 | 2.833 | 6/6 | 1.00/1.00 | - | **PARTIAL** | Names ENSO as the driver but does not explain El Nino and La Nina rainfall phases. |
| 19 | q19 | Geography | Numerical | 4.113 | 3.527 | 6/6 | 1.00/1.00 | V | **PASS** | 5,731 km2 in 2025 and a 12.07% fall from 2024 match INPE. |
| 20 | q20 | Geography | Direct factual | 3.070 | 2.143 | 6/6 | 0.50/0.50 | - | **PARTIAL** | Six basin countries and a mandate sentence appear; status is missing. |
| 21 | q21 | Health | How explanatory | 4.110 | 3.729 | 6/6 | 0.50/0.50 | - | **PARTIAL** | GLP-1 appetite mechanism correct; injectable versus oral differences are missing. |
| 22 | q22 | Health | Comparison | 2.132 | 2.173 | 6/6 | 1.00/1.00 | - | **PARTIAL** | Effectiveness agreement is stated; the trial versus real-world comparison is incomplete. |
| 23 | q23 | Health | Numerical | 3.749 | 3.916 | 6/6 | 1.00/1.00 | V | **PARTIAL** | 282 million cases and 610,000 deaths match WHO, but a 634,000-death bullet conflicts. |
| 24 | q24 | Health | Uncertainty | 4.431 | 4.487 | 6/6 | 1.00/1.00 | - | **PARTIAL** | Trial disagreement is noted, but the reconciliation is not explicit. |
| 25 | q25 | History | Cause-and-effect | 4.101 | 3.155 | 5/5 | 0.50/0.50 | - | **PARTIAL** | Link from colonial war to the 1974 coup is present; causes are thin. |
| 26 | q26 | History | Cause-and-effect | 4.230 | 3.670 | 6/6 | 0.67/0.67 | - | **PARTIAL** | State control and production are covered; foreign participation is incomplete. |
| 27 | q27 | History | Comparison | 3.905 | 3.732 | 6/6 | 0.20/0.20 | - | **PARTIAL** | Marshall Plan is covered; Molotov Plan goals, methods and effects are largely absent. |
| 28 | q28 | History | Historical explanation | 4.330 | 3.857 | 5/5 | 1.00/1.00 | - | **PASS** | Bandung's decolonization and Non-Aligned significance is correctly explained. |
| 29 | q29 | Sports | How explanatory | 4.461 | 3.749 | 6/6 | 1.00/1.00 | V | **PARTIAL** | $215m 2026 cap appears in supporting detail; penalties and mechanics are incomplete. |
| 30 | q30 | Sports | Direct factual | 4.204 | 4.358 | 6/6 | 1.00/1.00 | V | **PASS** | Spain beat Argentina 1-0 after extra time on 19 July 2026; independently confirmed. |
| 31 | q31 | Sports | Why | 3.913 | 3.398 | 6/6 | 0.50/0.50 | - | **PARTIAL** | Fan and club pressure are present; UEFA and national-league roles are incomplete. |
| 32 | q32 | Sports | Direct factual | 3.933 | 3.929 | 6/6 | 0.50/0.50 | V | **PARTIAL** | 36 teams and eight matches are correct; the top-eight/play-off path is missing. |
| 33 | q33 | Policy | How explanatory | 3.874 | 3.907 | 3/3 | 1.00/1.00 | - | **PARTIAL** | Debt-limit mechanics and recent increase are present; default consequences are thin. |
| 34 | q34 | Policy | Multi-part | 3.929 | 3.948 | 6/6 | 0.50/0.50 | - | **PARTIAL** | Six gatekeepers and the 10 service categories appear; obligations are incomplete. |
| 35 | q35 | Policy | Why | n/a* | 2.719 | 6/6 | 0.00/0.00 | - | **PARTIAL** | Cost and scope-change evidence is present; why the route was cut and current sections are missing. |
| 36 | q36 | Policy | Uncertainty | 4.332 | 3.551 | 6/6 | 0.00/0.50 | - | **PARTIAL** | Current operation and absence of a binding deal are stated; disputed claims are incomplete. |
| 37 | q37 | Computing | How explanatory | 3.262 | 4.304 | 6/6 | 1.00/1.00 | - | **PASS** | Self-attention and multi-head specialisation are correctly explained. |
| 38 | q38 | Computing | Comparison | 4.617 | 4.242 | 6/6 | 0.60/0.60 | - | **PARTIAL** | Key management and performance are covered; typical use cases are missing. |
| 39 | q39 | Computing | Cause-and-effect | n/a* | 5.074 | 6/6 | 0.50/0.50 | - | **PARTIAL** | Stolen credentials and ALPHV/BlackCat are present; the security failures are missing. |
| 40 | q40 | Computing | Multi-part | n/a* | 3.866 | 6/6 | 0.50/1.00 | V | **PARTIAL** | Requirements and the 11 Sep 2026 / 11 Dec 2027 dates are present; coverage says dates are missing. |

**Verdict counts:** PASS **10**, PARTIAL **27**,
FAIL **1**, ABSTAIN **2**, total **40**.

A PASS needs a correct answer to every required part, adequate evidence, honest
uncertainty and the latency target. A PARTIAL has correct core evidence with at
least one missing part, a conflicting statement or a coverage error. ABSTAIN means
no answer was given and no unsupported claim was made. FAIL means a material answer
is wrong for the requested period or premise.

## Latency and availability

- Isolated: 37/40 requests have stored HTTP time. Median **3.977 s**,
  maximum **5.560 s**. q03 missed at **5.560 s** (synthesis 1.689 s).
  q35, q39 and q40 were reruns after harness startup failures; their trace times are
  `n/a*`, and their console times were 3.782, 4.782 and 4.369 s. q14 and q34 reran at
  3.977 and 3.929 s after a stale port was cleared.
- Shared: 40/40 timed. Median **3.675 s**, maximum
  **5.074 s**. q39 missed at **5.074 s** (`deadline_met: false`).
  All other shared requests met the target.
- Isolated zero sources: q10, q11, q12. q12 is the intended premise abstention;
  q10 and q11 had no usable evidence.
- Shared zero sources: q10, q11, q12, q13, q15, q16. q12 is the intended abstention. The other
  five were available in isolated mode or are time-sensitive; this is a shared-mode
  availability regression, not evidence leakage.
- Shared provider attempts: 176. DuckDuckGo returned 36 usable and 4 zero; one request
  hit HTTP 429. Bing returned 40/40 site-chrome errors. Google returned 40/40 empty.
  Google News RSS returned 33/40 unresolved redirects. Wikipedia returned 3 usable
  and 20 zero. Isolated attempts: 165; DuckDuckGo usable 40/40, Bing 40/40 chrome,
  Google 40/40 empty, Google News 39/40 redirects.

The 5 s deadline is a wall-clock target, not a guarantee. The synchronous local
synthesis stage cannot be interrupted by the outer `asyncio.wait_for`, so a slow
synthesis can overrun after retrieval returns.

## Independent verification record

| ID | Claim checked | Independent source | Result |
|----|---------------|--------------------|--------|
| q04 | ITER research operation 2034; D-T 2039 | [IPP ITER baseline](https://www.ipp.mpg.de/5434926/ITER_baseline_2024) | Agrees, but answer omits research-operation start. |
| q06 | Artemis II flew April 2026; Artemis III is a 2027 LEO demonstration | [NASA Artemis II](https://www.nasa.gov/mission/artemis-ii/), [NASA Artemis III](https://www.nasa.gov/mission/artemis-iii) | Agrees; answer omits Artemis II profile/crew. |
| q07 | Europa Clipper arrives at Jupiter April 2030 | [NASA mission timeline](https://science.nasa.gov/mission/europa-clipper/mission-timeline/) | Agrees. |
| q14 | November 2025 annual CPI 2.7%; October 2025 unavailable | [BLS archived CPI release](https://www.bls.gov/news.release/archives/cpi_12182025.htm) | **Disagrees.** Answer says September 3.7% is most recent and leads with 0.2% over two months. |
| q19 | PRODES 2025: 5,731 km2, -12.07% from 2024 | [INPE notice](https://www.gov.br/inpe/pt-br/assuntos/ultimas-noticias/sistema-do-inpe-aponta-5-731-km2-de-desmatamento-na-amazonia-em-2025) | Agrees. |
| q23 | 282 million cases and 610,000 deaths in 2024 | [WHO World Malaria Report 2025 summary](https://cdn.who.int/media/docs/default-source/malaria/world-malaria-reports/world-malaria-report-2025-executive-summary-eng.pdf) | Agrees, but answer also prints a conflicting 634,000-death bullet. |
| q29 | 2026 cost cap $215m; +$1.8m per race above 24 | [FIA 2026 financial regulations](https://www.fia.com/system/files/documents/fia_2026_f1_regulations_-_section_d_financial_-_f1_teams_-_iss_08_-_2026-10-01.pdf) | Agrees; penalties are not answered. |
| q30 | Spain beat Argentina 1-0 after extra time, 19 July 2026 | [NPR report](https://www.npr.org/2026/07/19/nx-s1-5899071/2026-world-cup-fifa-argentina-spain-final-championship) | Agrees. |
| q32 | 36 teams, 8 matches, top 8 to R16, 9-24 play-off | [UEFA format](https://www.uefa.com/uefachampionsleague/news/02a8-215821715a96-9a3b43fad585-1000--uefa-champions-league-league-phase-draw) | Agrees; answer omits the advancement path. |
| q40 | Reporting 11 Sep 2026; main obligations 11 Dec 2027 | [European Commission CRA summary](https://digital-strategy.ec.europa.eu/en/policies/cra-summary) | Agrees; dates appear only in supporting detail and coverage wrongly says they are missing. |

q12 has no external proof of a negative. The corpus premise is not present in the
retrieved candidates; the engine rejected five unrelated pages and abstained. That
is the required behavior for an unverified premise.

## Defects found

| ID | Defect | Effect | Status |
|----|--------|--------|--------|
| D1 | Month-year answer selection keeps a release-date sentence that also names September; coverage credits any annual percent, including core inflation. | q14 gives the wrong period and reports coverage 1.0. | **OPEN.** A period filter and annual-quantity guard were added, but q14 still failed after them. |
| D2 | Isolated q03 took 5.560 s. | One isolated deadline miss. | **OPEN.** Contradiction token sets were precomputed after the run; no clean live q03 rerun was possible because providers returned zero sources. |
| D3 | Shared q39 took 5.074 s. | One shared deadline miss. | **OPEN.** |
| D4 | Shared mode lost sources for q10, q11, q13, q15 and q16. | Five avoidable abstentions/partials in shared mode. | **OPEN.** One DuckDuckGo 429 and a process-global 120 s cooldown are the likely cause; no query-level contamination was seen. |
| D5 | Coverage false negatives: q35 0.0, q36 0.0, q40 0.5. | Honest answers look worse than they are. | **OPEN.** |
| D6 | Ad/boilerplate lead in q05 and q16; conflicting q23 death figures are not reconciled. | Presentation and consistency defects. | **OPEN.** |
| D7 | Harness left a stale server on port 8314 after a failed start. | q14/q34 could not start until the port was cleared. | **FIXED in the harness.** A stale campaign server was killed and the reruns passed. |

Defects fixed in the Explore code during this campaign (general mechanisms, not
question cases):

- Month-window schedule handling and schedule-row selection.
- "Today"/current schedule/status asks classified as current, not one-day news.
- Explicit month-year scope filtering, including abbreviation-safe sentence splitting.
- Subject tails, comparison sides, Roman-numeral side identifiers and keyword queries.
- Unresolved Google News redirects are dropped so a direct provider can win.
- Wikipedia fallback budget and keyword variation.
- Contradiction detection precomputes token/number sets.
- Historical period filter keeps year-less month mentions and drops other months.
- Annual quantity coverage requires an annual cue.

## Before and after

| Measure | Before reruns | Final campaign |
|---------|--------------:|---------------:|
| Isolated questions executed | 35/40 | **40/40** |
| Harness startup failures | 5 | **0** |
| Isolated zero-source questions | 3 | **3** (q10, q11, q12) |
| Isolated coverage 1.0 | 21 | **21** |
| Shared questions executed | not run | **40/40** |
| Shared zero-source questions | not run | **6** |
| Isolated median / max | 3.93 / 5.560 s | **3.977 / 5.560 s** |
| Shared median / max | not run | **3.675 / 5.074 s** |

The executed count improved because the stale port was cleared and the failed starts
were rerun. Answer quality did not improve enough for acceptance: q14 remains wrong.
These metrics come from the campaign run. The late period and annual-coverage fixes
were checked by focused tests and one direct q14 observation, not by a new 40-question
run.

## Checks

- Focused Explore suite: **185 passed, 35 subtests passed**.
- mypy: **clean on 20 Explore source files**.
- `git diff --check`: exit 0 (CRLF warnings only).
- No corpus-specific strings or query exceptions in the Explore source beyond
  general comments/examples.
- No duplicate answer text and no identical source set across questions in either mode.
- No commit, push, deploy, migration, or NovaMarket edit.

## Artifacts

- Corpus: `tmp/explore_40q_2026-12-09/corpus.json`
- Isolated final: `tmp/explore_40q_2026-12-09/isolated_final2/` (`summary.json`,
  `isolated_combined.json`, `reruns.json`, `traces/`, `server_logs/`)
- Shared final: `tmp/explore_40q_2026-12-09/shared/` (`summary.json`, `traces/`,
  `server.log`)
- Runners: `run_isolated.py`, `run_shared.py`, `rerun_failed.py`, `merge_isolated.py`
- Provider records: `provider_attempts` in both summaries.
- This report: `docs/EXPLORE_40_QUESTION_DIVERSE_HOLDOUT_ACCEPTANCE_2026-12-09.md`

## Limits

- Free search surfaces were unstable. A zero-source result is not proof that no
  evidence exists, and a 429 is not a product defect by itself. It still limits
  acceptance because the user sees an abstention.
- Ten claims were checked against independent sources. The other 30 were graded from
  the retrieved evidence and general domain knowledge; they are not all independently
  verified.
- The isolated rerun traces for q35, q39 and q40 do not store HTTP elapsed time.
  Their console times are reported, but the machine-readable median uses 37 timed
  requests.
- q14 was observed wrong on the final code. The later period/annual changes did not
  fix it, and no claim is made that they did.
- This campaign does not prove a p50/p95 latency distribution. It is a bounded
  acceptance sample.
