# Explore Phase 2 final remediation — 2026-12-15

**Status: PARTIAL.** Provider limits, zero-source answers and some wrong or
incomplete evidence remain. The work is not closed, and no commit, push or
deploy was done. The 2026-12-12 report and baseline evidence were not changed.

## Scope and method

The original 40 questions, expected facts and scoring were kept. The campaign
was reproduced before edits, then fixed and retested in three modes:

- isolated: one fresh server process per question, empty cache, 8 s spacing;
- shared: one server process for all 40 questions, 8 s spacing;
- fresh-process: one fresh server process per question with no inter-question
  sleep, to check cold startup and rapid sequencing.

All runs used live providers, `NOVACONTROL_DISABLE_OLLAMA=1` and videos off.
Evidence is in `tmp/explore_phase2_2026-12-15/`.

## Changes

- Provider stack (`explore/providers.py`, `web_search.py`): descriptive user
  agent, dedicated bounded HTTP pool, per-provider timeouts, bounded priorities,
  transient connection retries with jitter, circuit breaker that does not open
  on timeouts or empty results, OpenAlex scholarly provider for research-cue
  queries, and per-attempt diagnostics (`provider_attempts`) with provider
  errors exposed in verification.
- Query building (`explore/query.py`): years, short symbols and proper phrases
  survive clipping; quoted entity keyword queries are short enough for news
  RSS; official-report and evidence-review queries are added; comparison sides
  are fixed; Wikipedia fallback starts with content words.
- Evidence and ranking (`explore/evidence.py`, `explore/service.py`): boilerplate
  penalty, quantity-fact boost, authority factor, source-title anchor factor,
  relevance/recency ranking, and preservation of provider `source_class`.
- Claim records (`explore/source_helpers.py`, `explainer.py`): each answer claim
  has source ID, passage, publication date, reporting period, status and
  contradiction rows. A visible “Sources disagree” block is added when conflicts
  exist. Verification exposes `claim_verification` and `claim_status_counts`.
- Temporal handling (`explore/temporal.py`, `synthesizer.py`): year-only period
  evidence for multi-year quantity asks; current personnel/contributor wording
  is treated as current state, not a 30-day news window.
- Cold start (`integrations/llm.py`, `api/app.py`): before the fix, a filtered
  localhost Ollama port cost about 42 s across boot call sites (about 20 socket
  connects). A failed detection is now shared for 15 s in the existing detection
  cache, while the short model-picker refresh still asks the runtime. Default
  cold import + app creation measured 14.1 s after the fix. `create_app` now
  enables `faulthandler` and logs creation time.
- Evaluator (`tmp/explore_phase2_2026-12-15/evaluator.py`,
  `EVALUATOR_RUBRIC.md`): transparent rubric for correctness, claim support,
  authority, freshness, citation relevance, contradiction handling,
  completeness, uncertainty/abstention, numbers/dates and topic match. It
  re-checks each recorded claim against its passage and flags invalid or
  irrelevant citations.

## Cold start

`tmp/explore_phase2_2026-12-15/cold_start_20/summary.json`:

- 20/20 fresh starts reached `/health` OK.
- Boot time 9.696–15.049 s.
- 20/20 clean shutdown; port released 20/20.
- Before the Ollama-probe cache fix, default cold start was about 42 s;
  after the fix it was 14.1 s in the default environment.

## Tests and checks

- Explore, provider, startup and LLM focused set: **372 passed, 39 subtests**
  (`test_explore*.py`, `test_startup_cold_boot.py`, `test_integrations_llm.py`).
- New regressions cover short quoted entity queries, timeout not opening the
  provider circuit, claim source/passage/period/contradiction records, and the
  shared Ollama miss cache.
- mypy on 10 modified Explore/LLM files: clean.
- `compileall` and `git diff --check`: exit 0.
- Ruff import-order check on changed files: clean. Full Ruff style check still
  reports pre-existing E501 line-length errors in legacy Explore/test files.
- The full repository suite was not run. Only the Explore/LLM/startup set above
  was run.

## Evaluator results

Counts are from `evaluator.py` over each campaign summary. Baseline runs have no
claim-level rows, so their claims are reported as `legacy_unverified` and cannot
PASS under the new rubric.

| Mode | PASS | PARTIAL | FAIL | ABSTAIN_PROVIDER | ABSTAIN_JUSTIFIED | Zero sources | p50 | p95 | Max | Over 5 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Isolated baseline | 0 | 36 | 0 | 3 | 1 | 4 | 3.997 s | 4.335 s | 4.463 s | 0 |
| Shared baseline | 0 | 34 | 0 | 5 | 1 | 6 | 3.663 s | 4.289 s | 4.511 s | 0 |
| Shared after | 2 | 31 | 3 | 3 | 1 | 4 | 3.926 s | 4.202 s | 4.375 s | 0 |
| Isolated after | 2 | 30 | 1 | 6 | 1 | 7 | 4.053 s | 4.269 s | 4.299 s | 0 |
| Fresh-process after | 3 | 32 | 1 | 3 | 1 | 4 | 3.995 s | 4.299 s | 4.512 s | 0 |

Shared latency meets the target: p50 3.926 s (<4.5 s), p95 4.202 s (<5 s),
max 4.375 s (<5 s), 0/40 over 5 s.

- Invalid citation indexes: **0** in all modes.
- Irrelevant citations: **0** in all modes; irrelevant-citation PASSes: **0**.
- Unsupported/partially supported/contradicted claim PASSes: **0**.
- q12: justified abstention in all three modes.
- Provider abstentions: q11, q23, q28 in all modes; plus q16, q18, q36 in
  isolated mode. These are reported separately from answer quality.
- q14 passes in isolated and fresh-process modes, but shared mode failed it
  because the BLS CPI task returned too late after provider timeouts.
- q25 failed in all modes: three Wikipedia queries timed out, the remaining
  query returned “Causes of World War I”, and the answer was not about the
  Portuguese Colonial War. This is a residual relevance/subject-gate defect.
- q29 still misses the 2026 **$215m** cap; q39 still misses Citrix/stolen
  credentials, missing MFA and ALPHV/BlackCat; q24 still lacks the required
  conflict/heterogeneity cue; q19 selected a different 2025 deforestation
  metric; q03 omits the 8.5 million device count.
- Contradiction checks found app-flagged conflicts on q06/q07 in shared and
  fresh-process runs and q07 in isolated mode. No contradicted claim passed.

## Evidence

- Baseline: `isolated_baseline/summary.json`, `shared_baseline/summary.json`
- After: `shared_after/summary.json`, `isolated_after/summary.json`,
  `fresh_process_after/summary.json`
- Evaluations: `evaluations/*.json`, `evaluations/comparison.json`
- Cold start: `cold_start_20/summary.json`, `cold_start_20/logs/`
- Provider probes: `provider_probe_baseline.log`, `provider_probe2_baseline.log`,
  `provider_probe_after.log`
- Startup profiles: `startup_profile.txt`, `startup_profile2.txt`,
  `default_cold_boot_after.txt`

## Remaining limits

Free search surfaces remain unstable: DuckDuckGo/Bing/Google HTML often return
403, chrome or empty pages; Google News returns unresolved redirects or 429;
Wikipedia and Bing News time out under concurrent provider load. This causes
zero-source provider abstentions and late official-source tasks. The system
honestly abstains or returns partial answers in those cases, but correctness
and completeness are not closed. Status remains **PARTIAL**.
