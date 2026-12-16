# Explore 40-question holdout — remediation (2026-12-12)

**Verdict: PARTIAL. Explore is not closed.**

The q14 temporal defect, the q23 conflicting-report defect, and the q03/q39
latency misses are fixed and observed live. Shared availability for q13, q15
and q16 is reproduced. Provider reliability is still limited: 10/40 isolated
answers and 6/40 shared answers had zero sources. Independent grading of the
40 isolated answers gives **2 PASS, 19 PARTIAL, 10 ABSTAIN, 9 FAIL**.

Campaign timestamps are 2026-12-14 UTC. No commit, push, deploy, NovaMarket
change, corpus-specific branch, hard-coded answer, mock or replay was added.

## 1. Changes

| Area | Change |
|---|---|
| q14 period answer | `explore/bls_cpi.py` reads the requested month and the same month one year earlier from the keyless BLS CPI API. It emits the annual all-items rate, the prior-month comparison (or the official reason it is unavailable), food/energy/shelter 12-month changes, and the largest category. No figures are stored in code. |
| q14 selection | `synthesizer.select_period_evidence` prefers an official/reference source and takes its requested-period sentences from one publisher only. `headline_rate_disagrees` in `evidence.py` removes a conflicting annual percentage from the support bullets, while leaving monthly index changes alone. `not seasonally adjusted` is no longer mistaken for a monthly cue. |
| q23 edition | `source_helpers.filter_report_edition` detects a named report edition (for example “2025 World Malaria Report”). A source is kept only when its title identifies that edition. Later editions and unlabelled pages are rejected; when none remains the answer abstains and says why. |
| Provider reliability | `providers.py` adds `BingNewsRssSearchProvider`, unwraps Bing click URLs to the publisher URL, lowers cooldowns to 30 s (60 s for 403/503), and raises the per-provider timeout to 2.8 s and priority grace to 2.0 s so Wikipedia can finish. |
| Reference questions | Non-current questions give official, academic and reference sources a +0.8 score and news −0.25. `term_in_text` folds U.S./US/USA to “United States”; a mechanism page titled with its subject anchor can pass the subject gate. |
| Tests | `tests/test_explore_40q_regressions.py` now has 36 tests, including report-edition rejection, unlabelled-edition rejection, annual-rate conflicts, “not seasonally adjusted”, and Bing URL decoding. |

## 2. Latency

All 40 questions, 5 s target. Zero-source answers are reported separately
because they return faster without page reading.

### Isolated: one fresh process per question, empty cache

| Set | n | p50 | p95 | max |
|---|---:|---:|---:|---:|
| All | 40 | 3.933 s | 4.150 s | 4.713 s |
| Successful (source count > 0) | 30 | 3.956 s | 4.150 s | 4.293 s |
| Zero-source | 10 | 3.699 s | 4.713 s | 4.713 s |

Deadline misses: **0/40**.

### Shared: one server, sequential, 8 s spacing

| Set | n | p50 | p95 | max |
|---|---:|---:|---:|---:|
| All | 40 | 3.966 s | 4.598 s | 5.220 s |
| Successful (source count > 0) | 34 | 3.966 s | 4.437 s | 5.220 s |
| Zero-source | 6 | 3.632 s | 4.685 s | 4.685 s |

Deadline misses: **1/40** — q32 at 5.220 s.

### q03 and q39

| Question | Isolated | Shared | Three fresh-process trials |
|---|---:|---:|---|
| q03 CrowdStrike | 3.513 s (2 sources) | 3.553 s (2 sources) | 4.781, 4.337, 3.820 s (6 sources each) |
| q39 Change Healthcare | 3.957 s (1 source) | 4.000 s (2 sources) | 4.197, 4.498, 4.330 s (6 sources each) |

Both questions are under 5 s in every observation. The earlier 5.56 s / 5.07 s
misses did not recur.

## 3. Five workstreams

| Workstream | Result | Evidence |
|---|---|---|
| q14 temporal correctness | **PASS** | Isolated and shared answers lead with BLS **2.7%** for the 12 months ending November 2025, state that **October 2025 CPI was not published** because of the lapse in appropriations, and give food 2.6%, energy 4.2%, shelter 3.0%. Neither answer contains the conflicting 3.7% claim. October 2025 row in the BLS API is `-` with footnote “Data unavailable due to the 2025 lapse in appropriations”. |
| q23 conflicting evidence | **SAFE ABSTAIN** | Both modes reject the 2026-edition and unlabelled pages. Shared warning: “No retrieved page identifies the 2025 edition of the report (the retrieved pages describe the 2026 edition; 4 page(s) do not label the edition)”. The answer does not merge 2025 and 2026 figures. |
| q03/q39 latency | **PASS** | See table above. |
| q13/q15/q16 shared availability | **PASS for availability** | Source counts, isolated → shared: q13 6 → 6, q15 5 → 6, q16 2 → 2. Answer quality remains PARTIAL for q13 (channels), q15 (2024 explanation), q16 (ranking). |
| All 40 verified independently | **DONE — quality fail** | 2 PASS, 19 PARTIAL, 10 ABSTAIN, 9 FAIL. Every citation index in a returned answer resolves to an entry in that answer's source list; invalid citation indexes: 0. Full URL, publication date, measurement period, passage and returned-answer note for each question are in `tmp/explore_40q_2026-12-09/verification_all40_remediation.json`. |

## 4. Provider and boot reliability

Zero-source questions:

- Isolated (10): q10, q11, q12, q20, q23, q25, q27, q28, q33, q40.
- Shared (6): q10, q11, q12, q17, q23, q25.

The free surfaces remain inconsistent: DuckDuckGo Lite returns 403, Bing HTML
returns site chrome, Google returns empty or redirects Google News links, Bing
News RSS answers recent stories but not historical questions, and Wikipedia is
sometimes slower than the previous 1.8 s provider timeout or rejects a page at
the direct-relevance gate (for example q33).

Cold boot is also unstable on this host. Three isolated questions (q14, q36,
q40) and the first shared start did not become ready. A faulthandler run of
`create_app()` reached 20 s inside `pydantic/type_adapter.py` and exited 139
(native crash) during import, before application construction. Each affected
question and the shared server started normally on a retry. This is an
environment/runtime limitation, not an Explore answer path.

## 5. Independent verification of the 40 isolated answers

Ground truth (claim, URL, publication date, measurement period, passage) was
fixed before this run and was not rewritten. The returned answer was read
against it. `ABSTAIN` means the answer refused to state facts without usable
evidence. The complete rows are in `verification_all40_remediation.json`.

Results by question:

| ID | Result | Independent check and returned-answer finding |
|---|---|---|
| q01 | PARTIAL | Heat-pump transfer and compression are present; COP > 1 / why heat exceeds electrical input is missing. |
| q02 | PARTIAL | mRNA/protein background; no three-way comparison of presentation, adaptation speed, manufacturing/storage. |
| q03 | PASS | Faulty Falcon configuration update, 8.5 million Windows devices, safe-mode/Recovery-Environment file removal. |
| q04 | PARTIAL | Generic fusion answer; no ITER 2034 first plasma, 2034 research operation, 2039 D-T dates. |
| q05 | PARTIAL | Magnetotail described; early dynamo shutdown is not explained. |
| q06 | PARTIAL | Artemis II April 2026 and Artemis III 2027 LEO present; Artemis IV missing and past dates written as future. |
| q07 | PARTIAL | Launch and 2030 Jupiter arrival present; nine instruments and current status missing. |
| q08 | PARTIAL | Early instrument temperature and one exoplanet; L2 and main results missing. |
| q09 | PARTIAL | Summit and Africa focus; debt and climate-finance outcomes missing. |
| q10 | ABSTAIN | Rejects stale ranking pages; no fabricated current personnel counts. |
| q11 | ABSTAIN | Rejects stale ceasefire reports; does not present 2025 status as December 2026. |
| q12 | ABSTAIN | Correctly finds no source for the named summit and refuses to invent facts. |
| q13 | PARTIAL | Balance-sheet direction present; transmission channels missing. |
| q14 | PASS | BLS 2.7% to November 2025, October 2025 not published, food/energy/shelter changes; no 3.7% conflict. |
| q15 | PARTIAL | Carry trade mentioned; lead says BOJ kept rates, not why the yen weakened in 2024 despite hikes. |
| q16 | FAIL | Taiwan stock-market capitalisation, not a semiconductor market-cap ranking. |
| q17 | PARTIAL | Sahel location/climate only; rainfall, land-use and climate-change interaction missing. |
| q18 | FAIL | Indian monsoon answer, not eastern Australia El Nino/La Nina rainfall. |
| q19 | FAIL | 693,000 hectares and “lowest in 41 years”; not 5,731 km² or the 12.07% decline from 2024. |
| q20 | ABSTAIN | No usable source; abstains instead of listing countries or mandate from memory. |
| q21 | PARTIAL | GLP-1 weight-loss mechanism present; oral versus injectable differences missing. |
| q22 | PARTIAL | High HPV protection stated; randomised-trial versus real-world estimates not compared. |
| q23 | ABSTAIN | 2026-edition and unlabelled pages rejected; no page identifies the 2025 edition. |
| q24 | FAIL | Claims vitamin D reduces respiratory infections; verified evidence is conflicting and not reliable for universal prevention. |
| q25 | ABSTAIN | No usable source; abstains. |
| q26 | FAIL | Answers with a 2026 US-Iran oil-price story, not Iran's 1979 oil-industry change. |
| q27 | ABSTAIN | No usable source; abstains. |
| q28 | ABSTAIN | No usable source; abstains. |
| q29 | FAIL | Uses the 2022 $145m cap; not the 2026 $215m cap or $1.8m per-race allowance. |
| q30 | PARTIAL | Correct Spain 1-0 Argentina senior final is present, but the answer leads with the unrelated U-17 Italy 3-1 result. |
| q31 | PARTIAL | Revenue motive present; fan protests, national leagues and UEFA role missing. |
| q32 | PARTIAL | 36 teams and top-eight progress present; eight matches per team and 9–24 play-off route missing. |
| q33 | ABSTAIN | No usable source; abstains. |
| q34 | PARTIAL | Gatekeeper designations and cloud services present; main DMA obligations missing. |
| q35 | FAIL | 2017 pre-scale route plan; no cost/scope reasons or remaining London–Birmingham section. |
| q36 | PARTIAL | Recent diplomatic escalation and some disputed issues; current status explicitly incomplete. |
| q37 | PARTIAL | Attention weighting present; multi-head subspaces missing. |
| q38 | FAIL | Symmetric keys plus an unrelated symmetric-matrix page; asymmetric encryption absent. |
| q39 | FAIL | Generic ransomware background; no Change Healthcare credentials, MFA failure or ALPHV/BlackCat. |
| q40 | ABSTAIN | No usable source; abstains. |

Counts: **PASS 2** (q03, q14); **PARTIAL 19**; **ABSTAIN 10**; **FAIL 9**.
All 30 answers with citations had valid citation indexes (0 invalid). All 10
answers with no citations are abstentions.

## 6. Remaining defects

1. Provider availability is not solved. Free search surfaces return zero
   usable sources on 10/40 isolated and 6/40 shared questions, and news pages
   outrank or replace reference pages on several explainer/history questions.
2. Answer quality regressed on several questions: outdated pages (q29, q35),
   wrong entity/region (q16, q18, q26), wrong period or figure (q19), an
   unsupported medical claim (q24), and an unrelated lead before the correct
   fact (q30).
3. `coverage_ratio` overstates several partial answers (for example q01, q13,
   q15, q19 and q22 report 1.0 while parts are missing or wrong).
4. One shared request (q32) missed the 5 s target at 5.220 s.
5. Cold server startup on this host can hang or crash in Pydantic before the
   app is created. Retries succeed, but boot reliability is not proven.

## 7. Evidence

- `tmp/explore_40q_2026-12-09/isolated_remediation/summary.json` — final isolated 40 records.
- `tmp/explore_40q_2026-12-09/shared_remediation/summary.json` — final shared 40 records.
- `tmp/explore_40q_2026-12-09/verification_all40_remediation.json` — independent verification rows.
- `tmp/explore_40q_2026-12-09/answers_isolated_final.txt` — isolated answers, sources and warnings.
- `tmp/explore_40q_2026-12-09/q03_q39_trials.json` — three fresh-process latency trials.
- `tmp/explore_40q_2026-12-09/boot_stack.log` — 20 s faulthandler stack and exit 139.
- Original evidence and `verification_all40.json` were preserved.

Checks: **122 passed, 2 subtests passed** across
`test_explore_40q_regressions.py`, `test_explore_holdout_defect_closure.py`,
`test_explore_holdout_regressions.py`, `test_explore_reliability.py` and
`test_explore_question_first.py`; mypy clean on 21 Explore source files. The
full repository suite was not run.
