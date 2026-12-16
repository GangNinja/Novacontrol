# Group 2 — Default-Config NLU and 8B Verification

**Date:** 8 December 2026
**Scope:** default NLU escalation, fast recall, timeout/cancellation, real 8B
**Verdict:** Stage 1 **PASS**; Stage 2 **PASS**; Stage 3 **NOT RUN (resource-**
**blocked)**; default-config real-8B latency remains **unverified**.

## 1. Default configuration

`NluSettings()` and `NluThresholds.from_environment({})` both default:

- `allow_llm = True`
- `fast_confidence = 0.90`
- `semantic_matching = True`
- `verify_confidence = 0.70`
- `multiple_attempts` are bounded by the engine’s two-attempt strict retry

No default was changed to make this test easier. The live server used
`NOVACONTROL_NLU_ALLOW_LLM=false` only for the safe cross-phase run; the
default-config evidence below was collected separately with a counting provider.

## 2. Stage 1 — static/configuration and fast-path evidence

Script:
`tmp/group2_residual_closure_2026-12-08/probe_default_nlu.py`
Output:
`default_nlu_stage1.json`, `default_nlu_stage1.out`

Defaults printed by the script:

```json
{
  "NluSettings.allow_llm": true,
  "NluThresholds.allow_llm": true,
  "fast_confidence": 0.9,
  "semantic_matching": true
}
```

Recall phrases (counting provider; zero calls expected):

| Phrase | Intent | Strategy | Provider calls | requires_llm |
|---|---|---|---|---|
| what do you remember about local models | recall | fast_path | 0 | false |
| what have I told you about the Atlas standup | recall | fast_path | 0 | false |
| what did I tell you about the deploy | recall | fast_path | 0 | false |
| do you remember the standup | recall | fast_path | 0 | false |
| tell me what you remember about Atlas | recall | fast_path | 0 | false |
| remind me what I said about the database | recall | fast_path | 0 | false |
| please reconcile the flarn with the gribble | chat | semantic | 1 | true |

This proves the deterministic fast path handles the supported recall intents
with **zero model calls**, while an unknown phrase genuinely escalates once.
The two shadowing defects are fixed:

- `RECALL` is declared before the broader `ANSWER_QUESTION` and
  `SCHEDULE_TASK` rules, so “tell me what you remember …” no longer matches
  “tell me what …” or “remind me …” first.
- The recall prefixes now include the explicit memory phrasings that previously
  fell through to the 8B model.

## 3. Stage 2 — controlled escalation, timeout, failure, cancellation

Command:

```text
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest \
  tests/test_group2_residual_closure.py::DefaultNluEscalationTests -v
```

Result: **5 passed** (`default_nlu_tests_verbose.log`):

| Test | Behaviour |
|---|---|
| `test_recall_phrasings_never_escalate_to_the_model` | six phrasings, `fast_path`, 0 calls, `requires_llm=false` |
| `test_unknown_phrase_escalates_once_and_honours_the_reply` | exactly **1** call; valid JSON intent adopted |
| `test_escalation_failure_falls_back_without_raising` | provider raises `TimeoutError`; the engine makes the bounded strict retry (2 calls total) and returns `clarify`, not an exception |
| `test_outer_cancellation_is_not_swallowed` | outer `asyncio.wait_for` cancellation propagates |
| `test_allow_llm_false_never_calls_the_provider` | 0 calls and a clarification fallback |

Duplicate retrieval is covered separately by
`test_memory_recall_retrieves_personal_knowledge_once`: the memory path calls
`context_for` **once** and `retrieve` **once** and returns the stored content in
the answer.

## 4. Stage 3 — real 8B live verification

### Conditions checked before any load

- total RAM 15.37 GB; free RAM **3.88 GB** at the best point of the live probes
  (2.92–3.18 GB at the tight points);
- `qwen3:8b` requires **5,153,960,755 bytes** (4.8 GiB + 512 MiB headroom);
- `qwen3:8b` was **not** loaded; Ollama `/api/ps` remained empty;
- the real router rejected it with the exact reason above even when an explicit
  `preferred_model=qwen3:8b` preference was stored;
- no model load was forced, no process was killed, and no memory was
  deliberately exhausted.

### Result

**NOT RUN — resource-blocked.** The machine never had the ~5.7 GB free needed
for the 8B plus headroom, so a real default-config 8B latency measurement would
have required forcing a load the application’s own gate refuses. That would
violate the brief’s safety rule and the resource gate. The test was stopped at
that point.

Consequences:

- load time, 8B inference time, total `/ask` latency, memory delta and selected
  route for a real 8B escalation are **not measured**;
- recovery after a real 8B timeout/failure is **not measured** (the controlled
  timeout path passes);
- the historical 49,955 ms measurement is **not** re-validated or refuted;
- no claim is made that the default-config 8B path now meets the latency budget.

### NLU provider wiring note

The NLU escalation uses the brain’s completion provider, not
`AdaptiveModelRouter`. The new router resource gate therefore protects adaptive
routing, not NLU model inference. With `allow_llm=True`, an unknown phrase can
still ask Ollama to load a model; Ollama’s own memory management is the final
guard. This is recorded as a limitation, not silently “fixed” by changing the
user’s default or by adding an unrequested cross-layer gate.

## 5. Acceptance impact

- Fast deterministic recall: **PASS** with default thresholds and zero calls.
- Unknown-phrase escalation: **PASS** with a controlled provider (one call,
  bounded retry, fallback).
- Real default-config 8B: **BLOCKED by available RAM**; reported as a residual
  verification gap.
- Rows:
  - **33.8 Cost/latency/quality** remains **PARTIAL** (no live completion under
    the new gate).
  - **33.7 Local model lifecycle** remains **PARTIAL** (no real load/unload).
  - **L-1** is mitigated for the added recall phrasings; the underlying
    8B-on-CPU latency is unchanged and unmeasured in this pass.
- Group 2 cannot be called PASS while this real-model evidence is absent.

## 6. Reproduction commands

```text
PYTHONPATH=src python tmp/group2_residual_closure_2026-12-08/probe_default_nlu.py
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest \
  tests/test_group2_residual_closure.py::DefaultNluEscalationTests -v
```

Raw evidence:
`tmp/group2_residual_closure_2026-12-08/default_nlu_stage1.json`,
`default_nlu_stage1.out`, `default_nlu_tests_verbose.log`,
`live_preferred_resource_evidence.json`.

No default configuration was changed. No paid provider was called. No model was
loaded for this report.
