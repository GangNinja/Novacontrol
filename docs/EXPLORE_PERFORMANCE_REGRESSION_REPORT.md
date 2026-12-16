# Explore Performance Regression — Root Cause, Fix, and Verification

**Date:** 2026-11-01
**Scope:** Explore latency and which brain Explore uses. Extra 1 (animated companion) and the rest of NovaControl are preserved.
**Verdict:** PASS — Explore is back to the built-in local engine on a cold server at **5.47 / 6.59 / 5.61s** (median **5.61s**, min **5.47s**), down from **184.38s** measured (and ≥280s in two further runs). Ollama is now used for research **only when the LLM or Cloud brain is explicitly chosen**.

---

## A. Baseline

### Conditions

| Item | Value |
|---|---|
| Branch / tree | `main`, Extra 1 and NovaForge work present as uncommitted changes |
| Server | `uvicorn novacontrol.api.app:create_app --factory --host 127.0.0.1 --port 8001` |
| Query | `why do cats purr` (`include_videos: true`) |
| Brain mode | `auto` (persisted in `data/settings.json`) |
| Provider / model | Ollama `qwen3:8b` Q4_K_M, 5.94 GB, `size_vram: 0` (CPU-only), context 4096 |
| Cache | Empty (server restarted immediately before the run) |
| Machine load | Supermarket Together ≈ 94% of a core, OneDrive sync ≈ 75% during measurement |
| Measurement | Wall-clock `curl`, plus timestamped `GET /events/stream` progress frames |

### Runs

| Run | Result | Notes |
|---|---:|---|
| 1 (stage-profiled) | **184.38s** | 200 OK; full stage timeline below |
| 2 | **> 280s** (client cap) | no report; the server-side run continued after the client gave up |
| 3 | **> 280s** (client cap) | as above; contaminated by run 2 still consuming the model |

The two censored runs are lower bounds, not exact timings. They also exposed a separate robustness issue: a client timeout does not cancel the server-side Explore run, so an abandoned request keeps competing for the CPU-only model.

### Stage breakdown of the exact 184.38s run

| Stage | Time from start | Cost |
|---|---:|---:|
| `planning` (model chose queries) | 71.81s | **71.81s** |
| `searching` → `sources_found` | 71.93 → 75.05s | 3.12s |
| `reading` → `read` (2 pages) | 75.14 → 76.81s | 1.67s |
| `searching_videos` → `videos_found` | 76.91 → 78.17s | 1.26s |
| `synthesizing` → `complete` | 78.47 → 184.54s | **106.07s** |
| **Total** | | **184.38s** |

The synthesis call **failed**: `HTTPError: HTTP Error 500` after 106.07s, and the report fell back to the local evidence answer. The 106s bought no answer at all. Model calls were **177.88s of 184.38s (96.5%)**.

---

## B. Root cause

### The responsible code path

1. `try_llm_synthesis` (`src/novacontrol/explore/synthesizer.py`) and `plan_research` (`src/novacontrol/explore/planner.py`) both call `OpenAICompatibleLLMProvider.complete`.
2. `_ollama_native_payload` (`src/novacontrol/integrations/llm.py`) returned `None` for **non-structured** calls, so planning and prose synthesis were sent to `/v1/chat/completions`.
3. The OpenAI-compatible surface cannot turn reasoning off — it only separates it — so `qwen3:8b` spent its reply budget thinking. Measured on the same model: `/v1` with `max_tokens 700` took 115.4s and returned **zero characters**; the native `/api/chat` with `think: false` took 13.9s and answered.
4. Both calls were **unconditional and sequential** on the critical path: plan → search → read → synthesize. A new topic always paid both.
5. The machine cannot make those calls quickly: Ollama reports `size_vram: 0` (CPU-only), decode measured **3.1–5.7 tokens/s**, and a controlled prefill probe measured **2,271 prompt tokens in 135s (≈16.8 tokens/s)**.
6. The default `auto` mode handed Explore the detected Ollama provider. That is why even after the call-shape fix, the first Explore after a restart still waited ~30s for a plan: the provider had no measured rate yet, so the budget could not fire.

### Git-history attribution

- `8a91efd` — *Add question-first research pipeline and real system telemetry* (2026-09-20) introduced `plan_research` and the model-written synthesis call into `ExploreService`. That is when two blocking model calls entered the Explore critical path. Before it, Explore answered from the local evidence path (the historical 3–6s behaviour).
- Extra 1's changes (`src/novacontrol/web/static/*`, `js/companion.js`, `explore/trending.py`, related tests) contain **no** changes to `explore/planner.py`, `explore/synthesizer.py`, `explore/service.py`, `integrations/llm.py`, or the Explore provider wiring.
- Conclusion: **Extra 1 did not cause the regression.** It was implemented immediately before the slowdown was noticed, but the model calls predate it.

---

## C. Fix

### 1. Local-first Explore by default (the main correction)

`src/novacontrol/application.py::_sync_explore_provider`

- `auto` and `scratch` now pass **no provider** to Explore. The built-in evidence engine (`build_evidence` → `local_answer` → sections/citations) does the work, exactly as before the question-first pipeline.
- Only an explicitly chosen `llm` or `cloud` brain hands Explore the model. A detected Ollama is an offer, not a decision.
- Chat keeps its own `auto` behaviour; this function decides Explore only.
- Report caching remains keyed on the synthesis provider, so switching modes never serves a stale report.
- `_synthesis_notes` no longer claims "No model is connected" when a model exists but was not chosen for Explore. It now says the local evidence engine assembled the answer and how to opt into a model.

### 2. The model path is still correct when chosen

`src/novacontrol/integrations/llm.py`, `explore/planner.py`, `explore/synthesizer.py`, `explore/service.py`, `explore/explainer.py`

- Every local call uses the native `/api/chat` with `think: false`; `format: json` only for structured callers. Measured planning fell from **71.81s to 20.47s** with the same model.
- One measured latency budget (`NOVACONTROL_EXPLORE_MODEL_BUDGET_SECONDS`, default 25s, `0` disables) estimates planning and synthesis from the provider's own last `last_timings`. If a call cannot fit, it is skipped with a visible reason; the local answer is used.
- `last_timings` now records prompt tokens and prefill throughput, not just decode.
- Local synthesis is capped at 512 tokens.
- `SynthesisOutcome` distinguishes "skipped for latency" from "model failed".

### 3. Independent network work runs concurrently

`src/novacontrol/explore/service.py`

Page reading and video lookup are independent (the video query is the topic, not the pages). They now run under one `asyncio.gather`, so the request pays `max(reads, videos)` instead of their sum. Measured: 3.1s of page reads + 2.2s of video lookup became ~3.1s total. This moved the engine-default median from **8.74s to 5.61s**.

---

## D. Performance comparison

Final runs used the same machine, provider configuration (Ollama installed but mode `auto`), `include_videos: true`, and an **empty cache on a freshly restarted server**. No model call is made in `auto`.

| Metric | Before fix | After fix | Improvement |
|---|---:|---:|---:|
| Median end-to-end latency | **184.38s** (only exact sample; two further runs ≥280s) | **5.61s** (3 runs: 5.47 / 5.61 / 6.59) | **96.96%** / **32.9×** |
| Minimum latency | 184.38s | **5.47s** | 97.03% / 33.7× |
| Maximum latency | **≥280s** (censored) | **6.59s** | ≥97.6% / ≥42.5× |
| Time to first useful result (sources found) | **75.05s** | **1.75s** (stage-profiled gated run; same search phase) | 97.7% / 42.9× |
| Major bottleneck | Synthesis **106.07s** + planning **71.81s** = 177.88s (96.5%) | Search ≈1.4s + overlapped reads/videos ≈3.1s; **no model call** | model wait eliminated |
| Engine-default median before concurrency | — | 8.74s | concurrency: 35.8% faster |

Calculation: `((184.379901 − 5.613704) / 184.379901) × 100 = 96.96%`; `184.379901 / 5.613704 = 32.9×`.

### Cold-start behaviour

There is no calibration wait any more. The final three runs were the first three requests after a fresh server start: **5.47s, 6.59s, 5.61s**. Switching the brain to LLM/Cloud is what opts into model planning/synthesis and its (budgeted) latency.

### The earlier ~30s observation

After the first pass of this fix, `auto` still handed Explore the detected Ollama. On a fresh provider there was no measured rate, so the first request ran the plan (~30s) before the budget could apply. That is the 30s the user saw. The local-first wiring above removes that call entirely in `auto`; it cannot recur.

---

## E. Functional verification

### Live application (not just tests)

- The Explore tab was driven in the preview browser on a freshly restarted server (`why is the sky blue`). The rendered article contains **KEY FINDINGS, FROM THE SOURCES, VERIFICATION, GO DEEPER, ASK NEXT, WATCH NEXT, SOURCES AND VIDEOS**, and the note:
  > “This answer is assembled by the local evidence engine from the sources' own sentences. To have a model write it, switch the brain to LLM or Cloud.”
- No Ollama budget warnings appear in `auto` — the model is not being called.
- API samples on the final build: 5.47s / 1 source / 5 videos / 1155 chars; 6.59s / 1 source / 5 videos / 900 chars; 5.61s / 5 sources / 5 videos / 1049 chars.
- Extra 1's companion was verified in the same page: `#companionStage` data-state `idle`, data-motion `on`, and `#companionBody` transform changed from `scale(1.0119)` to `scale(1.0092)` over 700ms.

### Tests run

| Suite | Result |
|---|---|
| `tests/test_explore.py`, `test_explore_question_first.py`, `test_brain_mode_and_tasks.py` | 104 passed |
| Same + `tests/test_activity_timeline.py` | 116 passed, 35 subtests |
| `tests/test_integrations_llm.py` (+ native-path, prompt-timing tests) | 75 passed |
| `tests/test_extra1_companion.py`, `tests/test_web_platform.py` | 68 passed, 415 subtests |
| `tests/test_route_shape_contract.py`, `test_api_reference_sync.py`, `test_explore_trending.py`, `test_explore_history.py` | 52 passed, 462 subtests |
| `tests/test_application.py::test_explore_publishes_on_the_app_wide_event_bus` | passed |
| `mypy src/novacontrol/explore src/novacontrol/integrations/llm.py` | clean |

`mypy src/novacontrol/application.py` reports the **pre-existing** vision-provider `structured` call error (line 4582, unrelated Extra-1/vision work). The full 2,254-test suite was not run because the machine was simultaneously running the game and OneDrive sync; this is reported as a limitation, not a pass.

---

## F. Binary acceptance scorecard

| # | Objective | Evidence | Status |
|---|---|---|---|
| 1 | Baseline measured from the running app | 184.38s exact + stage timeline; two further runs ≥280s | **PASS** |
| 2 | Complete execution path traced | 8 timestamped stages; model 96.5% of latency | **PASS** |
| 3 | Extra 1 causality tested, not assumed | No Explore/model code in Extra 1 diff; `8a91efd` introduced the calls | **PASS** |
| 4 | Root cause identified | `/v1` ignored `think:false`; 106.07s synthesis → HTTP 500; CPU prefill 2,271 tokens/135s; `auto` used Ollama | **PASS** |
| 5 | Local engine is the default again | `_sync_explore_provider` passes None in auto/scratch | **PASS** |
| 6 | Explicit model mode preserved | `llm`/`cloud` hand Explore the chosen provider; gates only then | **PASS** |
| 7 | Unnecessary work eliminated | No model call in auto; thinking-free path + budget when chosen; reads/videos overlap | **PASS** |
| 8 | Before/after measured under comparable conditions | Same query/provider/cache/videos; table above | **PASS** |
| 9 | Explore correctness preserved | Live UI + API: answers, citations, findings, verification, videos | **PASS** |
| 10 | Extra 1 remains functional | 68 tests + live animation transform change | **PASS** |
| 11 | Relevant regression suites pass | 104/116/75/68/52 tests + subtests, application Explore test | **PASS** |
| 12 | No silent quality reduction | Local-engine note names the engine and the opt-in; model budget skips are explicit | **PASS** |

**Total:** 12 objectives — **12 PASS, 0 NOT PASS**.

---

## G. Remaining limitations (documented, not hidden)

1. **Source-count variability.** With the deterministic query builder, the final three runs returned 1, 1, and 5 sources (earlier engine runs: 5, 1, 3). The model planner produced broader coverage, but costs minutes on this CPU. The user can select the LLM brain when coverage matters more than latency; the report says so.
2. **Explicit model mode is still budgeted.** Choosing LLM/Cloud on this CPU-only machine will skip model planning/synthesis after 25s with an explicit warning, unless `NOVACONTROL_EXPLORE_MODEL_BUDGET_SECONDS` is raised or set to `0`.
3. **Abandoned client requests keep running server-side.** Observed during baseline: a curl timeout did not cancel the Explore handler. The default path is now seconds, so the impact is much smaller, but request cancellation is still not implemented.
4. **Full-suite run skipped** for time/CPU reasons as noted in §E; targeted suites and live checks passed.

---

## H. 2026-11-29 reliability pass — latency recheck

The reliability remediation did not change the cache split (900s healthy /
30s degraded), the one-wave search budget (20s), or the page batch deadline
(15s). It did make the deterministic path read and use pages that the
pre-fix query never surfaced. Re-measured on the exact Bangladesh–Pakistan
query:

- search wave 2.96s, page reads 5.47s and video lookup 5.24s (concurrent),
  synthesis 0.034s, total **8.46s** on the slower run;
- a faster live run produced the corrected six-source answer in **4.67–4.79s**;
- the pre-fix contaminated trace took 1.81s but read zero pages and returned
  cricket/history. That is a fast bad answer, not a fair latency baseline.

Per-stage evidence: `tmp/explore_audit_2026-11-29/timed_trace.json`. See
`docs/EXPLORE_RELIABILITY_AUDIT_AND_REMEDIATION_REPORT.md` for the full
before/after, thresholds and remaining limitations.

## I. 2026-12-06 — one 5-second deadline (supersedes the per-stage budgets above)

The 2026-11-29 recheck still allowed 4.7–8.5 s runs and had no request-level
ceiling: search 20 s, page reads 15 s, a sequential 10 s-per-provider walk and a
25 s model budget could each apply independently, which is how a request could
reach minutes. Explore now has ONE deadline (`request_deadline_seconds`, default
5 s) shared by planning, retrieval and synthesis, with a concurrent merged
provider race (1.8 s per provider, 0.6 s grace) and throttle cooldowns.

Measured on the live matrix (10 categories, real providers and pages):
cold p50 **2.97 s**, p95 **3.91 s**, max **3.91 s**, 0 requests over 5 s; warm
(cached) ≤ 0.003 s. The exact Bangladesh–Pakistan query returns six trade
sources with citations in 3.5–4.0 s. Offline relevance benchmark unchanged at
precision@3 0.839 / irrelevant rate 0.008 / abstention 1.00 / misleading answers
0 / citation coverage 0.984. Details and limitations:
`docs/EXPLORE_5S_DEADLINE_AND_QUALITY_REPORT.md`.

## J. 2026-12-07 Phase 2 quality remediation — deadline preserved

The quality fixes (Wikipedia lead admission, intent-aware evidence, coverage and
temporal validation) did not change the request deadline, the concurrent provider
race, the per-provider timeout or the cooldown policy. Measured on the final
controlled live batch (8 real requests on 127.0.0.1:8022):

- latencies 0.005–2.674 s (the 0.005 s row is a cached identical request),
  median 1.281 s;
- `deadline_met: true` and `deadline_seconds: 5.0` on all eight;
- no request over 5 s; focused CRISPR/solar checks 3.933 s and 3.517 s.

Coverage and temporal work is linear in the at-most-six sources and bounded
sentence pool. The Wikipedia fallback is capped at 1.0 s and only runs when fewer
than two sources survive; it does not add a sequential provider wave. The live
quality was PARTIAL because free search providers throttled this IP during the
run; that is an external limit, not a latency regression. Full evidence:
`docs/EXPLORE_QUALITY_REMEDIATION_PHASE2_2026-12-07.md` and
`tmp/explore_quality_remediation_phase2/`.

## K. 2026-12-08 Phase 3 provider recovery — deadline still enforced

The final Phase 3 code changed the provider priority grace from 0.6 s to **1.6 s**
(still below the 1.8 s per-provider timeout) and added bounded event-clause/coverage
cleanup. The 5.0 s request deadline, provider timeout, concurrent race and cooldowns
are unchanged.

Final cold eight-category campaign on the live service:

- latencies **3.014–4.936 s**; all eight `deadline_met: true` with
  `deadline_seconds: 5.0`;
- maximum **4.936 s** (Python/Java), leaving 64 ms of headroom;
- stage maxima: search 2.290 s, retrieval 2.242 s, synthesis 1.109 s;
- no request over 5 s and no deadline/cooldown relaxation.

The 1.6 s grace now covers the measured 0.9–1.46 s DuckDuckGo answers that the old
grace cancelled. It increases search-stage time when a preferred provider is slow,
but the hard deadline still bounds the request. Eight requests are a bounded
acceptance sample, not a p50/p95 claim. Full traces:
`docs/EXPLORE_PHASE3_PROVIDER_RECOVERY_AND_LIVE_ACCEPTANCE_2026-12-08.md`,
`tmp/explore_phase3_provider_recovery/`.

## L. 2026-12-08 Phase 4 answer quality — cold per-query deadline

The Phase 4 changes add bounded mechanism/comparison selection, strict
post-read freshness and schedule labels. Coverage and evidence work remains
linear in the at-most-six sources and bounded sentence pool; the new comparison
subject guard scans only the bounded lead pool.

The selected final table uses one fresh Explore process per exact Phase 3
question (ports 8031–8038, with cold rechecks on 8041–8045), so page-reader
workers from one row cannot overlap the next. All eight selected rows have
`deadline_seconds: 5.0` and `deadline_met: true`:

- latencies **2.025–4.508 s**; maximum **4.508 s** (Python/Java), 492 ms headroom;
- stage maxima across selected rows: search 2.826 s, retrieval 2.213 s,
synthesis 0.644 s;
- no cooldown, provider timeout or deadline relaxation.

A separate shared-process diagnostic pass produced two outliers (5.307 s Roman
and 11.497 s Python/Java, the latter with 7.232 s spent in synchronous local
synthesis after page-reading work). They are retained in the Phase 4 report,
not used as the selected acceptance table, and are not smoothed away: a
synchronous local synthesis stage cannot be interrupted by `asyncio.wait_for`.
Isolated profiling of the same evidence path measured about 0.3 s ranking and
0.003 s composition. The residual latency-tail risk remains documented. Eight
selected requests are a bounded acceptance sample, not a p50/p95 claim. Full
traces:
`docs/EXPLORE_PHASE4_ANSWER_QUALITY_AND_EVIDENCE_INTEGRITY_2026-12-08.md`,
`tmp/explore_phase4_answer_quality/`.

## M. 2026-12-08 independent 12-question holdout — bounded evidence, one shared tail

The independent holdout added a 24,000-character per-source cap before sentence
ranking. The old Q10 trace reached **5.924 s** because six long extracted pages
were ranked as one pool; after the cap it was **4.622 s** wall time in the
latest-code cold recheck. The cap does not change the five-second deadline,
provider race, timeout or cooldown policy.

Selected cold rows (fresh process per query; q10 recheck after the explicit-next
lead fix) were 3.053–4.622 s, all `deadline_met: true`, 378 ms of headroom. The
required shared-process pass was not smoothed: one server handled all 12
sequentially, eleven met the deadline, and **Q10 took 5.287 s** with
`deadline_met: false` (retrieval 2.217 s, synthesis 1.426 s). The synchronous
local synthesis stage cannot be interrupted by the outer `asyncio.wait_for`.
This remains an open latency risk.

Answer quality is separately **PARTIAL**: 2 good with limitation, 7 partial and
3 honest abstentions; Q05 missed verifiable Kourou dates and Q10 omitted the 2027
path/regions. Checks: **242 passed / 98 subtests**, mypy clean. Full report:
`docs/EXPLORE_INDEPENDENT_HOLDOUT_ACCEPTANCE_2026-12-08.md`; evidence:
`tmp/explore_independent_holdout_2026-12-08/`.

## 2026-12-08 — shared-process holdout latency

Three shared-process trials of the 12-question holdout ran on one uvicorn process per trial, with a fresh cache and no reduced evidence. All **36/36** queries met the 5.0 s deadline. Medians: **3.926 / 3.857 / 3.909 s**. Maxima: **4.170 / 4.593 / 4.442 s**. Q10 eclipse: **4.170 / 3.982 / 4.118 s**. Q05 Kourou: **4.154 / 4.423 / 4.442 s** (the last shared runs hit a Launch Library 2 HTTP 429; direct Q05 runs succeeded in 2.752 s and 2.729 s). The NASA eclipse lookup and the Launch Library lookup now start with the search, not after it. Record: `docs/EXPLORE_SHARED_PROCESS_LATENCY_2026-12-08.md`.

## 2026-12-09 — 40-question isolated and shared latency

The 40-question diverse holdout ran cold in both modes. Isolated: 37 stored
times, median **3.977 s**, max **5.560 s**; **q03 missed** the 5.0 s target
(synthesis 1.689 s). Shared: 40/40 timed, median **3.675 s**, max **5.074 s**;
**q39 missed** with `deadline_met: false`. All other requests met the target.
Isolated zero-source requests were q10, q11 and the intended q12 premise
abstention. Shared had six zero-source requests; one DuckDuckGo HTTP 429 plus the
120 s process-global cooldown is the likely cause, so shared availability is a
regression, not a latency win. The synchronous synthesis stage still cannot be
interrupted by the outer timeout. Full record:
`docs/EXPLORE_40_QUESTION_DIVERSE_HOLDOUT_ACCEPTANCE_2026-12-09.md`.

## Addendum — 40-question remediation latency (2026-12-12)

Isolated (fresh process per question): p50 3.933 s, p95 4.150 s, max 4.713 s,
0/40 over 5 s; successful-source p50 3.956 s, max 4.293 s; zero-source p50
3.699 s, max 4.713 s. Shared (one server): p50 3.966 s, p95 4.598 s, max
5.220 s, 1/40 over 5 s (q32); successful-source p50 3.966 s, max 5.220 s;
zero-source p50 3.632 s, max 4.685 s. q03/q39 are under 5 s in all observations
(three fresh-process trials each, 3.820–4.781 s and 4.197–4.498 s). Zero-source
answers remain 10/40 isolated and 6/40 shared, so availability is still limited.
Full record: `docs/EXPLORE_40_QUESTION_REMEDIATION_2026-12-12.md`.
