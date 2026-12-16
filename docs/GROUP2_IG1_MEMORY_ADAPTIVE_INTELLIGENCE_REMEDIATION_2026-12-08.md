# Group 2 IG-1 — Memory → Adaptive Intelligence Integration

**Date:** 2026-12-08
**Scope:** connect Phase 32 personal knowledge to Phase 33 model/execution
selection without weakening Phase 32 privacy or Phase 34 authorization.
**Status at start:** IG-1 open; Phase 33 did not read Phase 32 memory.

## 1. Original defect

The Group 2 audit found that a stored personal preference such as “prefer local
models” had no effect on adaptive routing. Phase 33 had its own configuration
preferences (`prefer_local`, `preferred_model`, cost/latency caps), but no
memory input. The integration scenario in the audit therefore remained PARTIAL.

This is not a request to let memory make routing decisions. Memory is one
bounded, subordinate input; capability, availability, resource safety,
privacy and authorization remain authoritative.

## 2. Contract (defined before implementation)

### Source

`PersonalKnowledgeService` — the existing Phase 32 service over the shared
`MemoryManager`/SQLite store. No second preference database, memory engine or
retrieval index is introduced.

### Eligible records

A record may produce a routing preference only when **all** of these hold:

- `category` is `preference` or `communication`;
- `kind` is `preference`;
- effective status is `current` (not superseded, contradicted, expired,
  archived or merged);
- `verified` is true;
- source type is `user` or `correction` — explicit user evidence;
- privacy is `public` or `personal` (private and sensitive are excluded);
- its content/predicate maps to one of the supported routing keys below.

Inferred/agent/conversation preferences, unverified observations, assumptions,
private/sensitive records and superseded versions never enter the routing
context.

### Supported keys

| Key | Values | Effect |
|---|---|---|
| `execution_location` | `local`, `local_only`, `cloud` | `local`/`cloud` adjust score only; `local_only` makes cloud endpoints ineligible |
| `preferred_model` | a model name | score bonus only if that model is already eligible and compatible |
| `latency_priority` | `latency`, `quality` | bounded score adjustment after all eligibility gates |
| `resource_priority` | `low_resource` | bounded score preference for smaller models; never bypasses hardware rejection |

Optional scope (`for coding`, `for research`, `for vision`, `for chat`) limits
the signal to the matching task category. A global preference applies to all
model-routed tasks.

### Bounded context

The router receives at most **6** signals and only these fields:

```json
{
  "available": true,
  "query": "<task, truncated>",
  "preferences": [
    {
      "id": "<record id>",
      "key": "execution_location",
      "value": "local",
      "content": "<bounded excerpt, max 240 chars>",
      "confidence": 0.96,
      "source": "chat",
      "source_type": "user",
      "version": 1,
      "project": "",
      "scope": "",
      "verified": true
    }
  ],
  "ignored": [{"key": "execution_location", "reason": "not explicit verified user evidence"}],
  "reason": "",
  "retrieval_ms": 0.0
}
```

No full store and no unrestricted record dump is passed to Phase 33.

### Decision precedence

1. Deterministic task → no model call; memory signals cannot change the
decision. A bounded projection may still be reported for explanation, but no
full memory retrieval or model load occurs.
2. Provider registration, enablement, availability.
3. Capability and context compatibility.
4. Privacy/local-only and cloud authorization.
5. Hardware/resource rejection.
6. Cost, latency-budget and context-limit controls.
7. Memory preference score adjustments (only among already eligible endpoints).
8. Measured performance, learned policy and benchmark evidence.

A memory preference is therefore never able to make a rejected endpoint
eligible. It also cannot grant cloud permission, authorize a tool, change a
permission, or override a safety policy.

### Explanation

Every decision carries `memory_context` with the bounded signals, ignored
candidates and a reason. Winner rationale names applied preferences. A preferred
model that is unavailable or incompatible is reported as not applied; it is not
silently treated as a selection.

### Failure behaviour

- Memory index not loaded → `available: false`, no preferences, routing proceeds
  on existing evidence.
- Memory read/parsing error → same safe context; no exception reaches routing.
- No relevant preferences → available true, empty signals.
- Correction/deletion → no cache; the next read sees the current records.
- Memory content is data. It is never executed, used as a prompt instruction, or
  allowed to authorize an action.

## 3. Implementation plan

- `memory/routing.py`: supported-key parser and bounded context builder.
- `PersonalKnowledgeService.routing_preferences()`: read-only projection over
  loaded records.
- `AdaptiveModelRouter.route/complete`: accept an optional memory context;
  apply subordinate score/rejection rules; include it in `RouteDecision`.
- `NovaControlApplication`: build the context once per route; fail safely; pass
  it to preview and completion.
- `NovaBrain`: pass the same context into adaptive chat routing.
- Fast NLU: add deterministic recall phrasings so a simple “what do you
  remember…” does not invoke the 8B model.
- `/ask`: reuse the personal context already retrieved for the request in the
  memory handler instead of retrieving the same records twice.

Results, measurements and scenario evidence will be appended after the
implementation loop.

## 4. Implementation

### Modified/new source

| File | Change |
|---|---|
| `src/novacontrol/memory/routing.py` | New bounded parser/projection; supported keys, scope, explicit/current/privacy gates, conflict ranking, ignored reasons, content cap, no cache |
| `src/novacontrol/memory/personal.py` | `PersonalKnowledgeService.routing_preferences()` read-only synchronous projection; safe unloaded/error contexts; records `retrieval_ms` |
| `src/novacontrol/models/adaptive.py` | `RouteDecision.memory_context`; optional `memory_preferences`/`memory_context` on `route`/`complete`; memory score/rejection rules after all eligibility gates; explanation notes |
| `src/novacontrol/application.py` | `_routing_preferences()` safe provider; context passed to preview/complete; brain provider installed; personal context hits reused by `_handle_memory`; `context_for` failure fallback |
| `src/novacontrol/brain/brain.py` | Read-only routing preference provider; context passed into adaptive chat completion; `memory_context` in `model_routing` payload |
| `src/novacontrol/intelligence/rules.py` | Deterministic `RECALL` prefixes for “what do you remember…”, “what have I told you…”, “do you remember…”, etc. |
| `tests/test_group2_ig1_integration.py` | 30 focused contract/router/application/API/brain/restart tests |

No second database, memory engine, model catalogue or routing engine was added.

### Contract shape returned by `routing_preferences()`

```json
{
  "available": true,
  "query": "answer this question",
  "preferences": [],
  "ignored": [],
  "reason": "no routing preference recorded",
  "retrieval_ms": 0.305,
  "warning": ""
}
```

Each preference carries `id`, `key`, `value`, bounded `content`, `confidence`,
`source`, `source_type`, `version`, `project`, `scope` and `verified`.

### Selection placement

The memory score/rejection helper runs only after provider registration,
enablement/availability, capability, context, privacy/local-only, cloud
permission, cost and hardware checks. `execution_location=local_only` can only
reject an already-eligible cloud endpoint; `execution_location=cloud` only adds a
small score to an already-eligible cloud endpoint; `preferred_model` adds a score
only after exact/family match on an eligible endpoint. No memory signal enables
a disabled provider, supplies a missing capability, bypasses a cost cap, changes
permissions, or calls a provider.

### Relevance

A stored preference is only projected when it maps to a supported routing key.
An unrelated preference such as “prefer a dark dashboard theme” produces no
signal and no ignored entry. A scoped preference (“for coding”, “for research”,
“for vision”, “for chat”) applies only to that task category. A preference
stored against a named project is excluded unless that project is named in the
current task; this prevents one project's local/cloud choice from silently
leaking into another project's work.

### Retrieval reuse

`handle_request` already retrieved `context_for(text)` for the response. The
memory handler now reuses that result’s hits instead of calling
`PersonalKnowledgeService.retrieve` a second time. The focused test observes
exactly one personal retrieval for a memory request.

## 5. Scenario results (actual application paths)

All automated scenarios are in `tests/test_group2_ig1_integration.py`; the live
A–D/G path used the isolated 8027 server with its own data directory. Raw
responses are under `tmp/group2_ig1_remediation_2026-12-08/`.

| Scenario | Result | Evidence |
|---|---|---|
| A — explicit preference | **PASS** | Live `POST /memory/personal` stored verified `execution_location=local_only`; `POST /models/routing/route` returned `local`, rationale `personal preference execution_location=local_only permits this local provider`; `/ask` returned the record in 337 ms. A live `preferred_model=qwen3-vl:4b` changed selection from `qwen3:8b` to `qwen3-vl:4b`. |
| B — irrelevant preference | **PASS** | Live stored dark-theme preference; routing context `preferences: []`; no personal rationale. |
| C — corrected preference | **PASS** | Live correction produced version 2 `local_only`; routing context contained only that value; old `cloud` value was not used. |
| D — explicit vs inferred | **PASS** | Live explicit `local_only` remained the only signal; the inferred cloud record appeared only in `ignored` as `not explicit verified user evidence`, with no content echoed. |
| E — missing memory service | **PASS** | Isolated application with `personal_memory = None` still selected a local model and reported `personal memory is unavailable`; no crash/retry loop. |
| F — resource constraints | **PASS (isolated application path)** | With the router monitor set to 1 GiB and a stored `preferred_model=coder:7b` (4 GiB), `coder:7b` was rejected and a safe alternative selected. Live RAM-pressure selection remains **BLOCKED** because the host had ~3 GB free. |
| G — authorization | **PASS** | Cloud preference with the cloud slot closed selected local; the cloud candidate was ineligible. A counting cloud adapter was never called by a local-only completion. No paid provider exists or was charged. |
| H — restart durability | **PASS** | Stopped and restarted the isolated server on the same data directory: memory loaded 2 records (1 current, 1 unverified), the current `local_only` preference was applied, and `/ask` recalled it in 260 ms. |

## 6. Latency and resource measurements

Baseline from the Group 2 audit: **49,955 ms** memory recall and **12,744 ms**
opt-out phrasing, both because the fast NLU missed and `qwen3:8b` was used.

| Measurement | Result |
|---|---|
| Live `/ask` memory recall, initial 3 samples | **297.6 ms, 292.9 ms, 275.8 ms** HTTP end-to-end |
| Live scenario-A recall | **337.2 ms** |
| Live `/ask` memory recall, final-code 3 samples | **252.3 ms, 241.3 ms, 254.8 ms** HTTP end-to-end |
| Final-code routing preview HTTP | **44.6 ms** (including fast NLU; router selection alone 1.01–1.23 ms) |
| Restart recall | **260.0 ms** |
| Fast NLU stage | **0.7–0.8 ms**, `Fast NLU`, `used_model: false` |
| Routing selection | **1.01–1.23 ms** |
| Memory routing-context construction | **0.305 ms** |
| Personal retrieval calls in one memory request | **1** (focused test) |
| Telemetry RAM delta for the measured recall | **-4.67 MB** (no model allocation) |
| Ollama loaded models after tests | **none** (`{"models":[]}`) |

The live measurement ran with `NOVACONTROL_NLU_ALLOW_LLM=false` because only
~3 GB RAM was free; this guarantees the observed latency did not hide an 8B load.
The automated fast-path test and telemetry independently show the new recall
phrases match the deterministic path with `used_model: false`. Therefore the
50-second live default-NLU reproduction is **not claimed as re-run**; the speedup
for the tested recall path is measured, while a future default-config load under
sufficient RAM remains a verification gap, not a regression.

## 7. Security and authorization results

- Private and sensitive records are excluded before parsing; their content is
  never included in the context or ignored reasons.
- Inferred, unverified, historical, superseded, contradicted, expired, archived
  and merged records are excluded; an inferred conflict is reported by key and
  reason, never silently promoted.
- Malformed records are skipped per-record; an unloaded service returns
  `available: false`; a projection failure returns the same safe context.
- `local_only` privacy, disabled cloud, closed cloud slot and capability gates
  remain authoritative. A memory preference never changes `allow_cloud`,
  `brain.cloud_allowed`, provider registration or permissions.
- A counting cloud adapter was not called when a local-only completion had a
  cloud preference. No external provider, financial action, shell, deletion or
  self-modification path is reachable from routing memory.
- No new Critical or High defect was introduced.

## 8. Tests and verification

| Check | Result |
|---|---|
| IG-1 focused suite | **30 passed** |
| Phase 32 memory + API, Phase 33, GIL, interactive learning, IG-1 | **152 passed** |
| Phase 34 | **47 passed** |
| `test_web_platform.py` | **75 passed / 712 subtests** |
| `test_web_api.py` | **79 passed / 75 subtests** |
| mypy on changed source modules | **clean** |
| live isolated server | ready on 8027; scenarios A–D/G, restart and a final-code smoke recorded (`final_live_smoke.json`) |

The full repository suite was not run; the affected Phase 32/33/34 and web
suites were run, as required for this remediation. No test was skipped or
weakened to obtain a pass.

## 9. Remaining limitations

1. **Live low-RAM selection is BLOCKED:** the host had ~3 GB free, so the
   resource scenario used an injected monitor in an actual application instance.
   The gate itself is proven; a real pressure event was not induced.
2. **Live default-NLU latency is not re-measured:** the safe live run disabled
   NLU LLM escalation. The deterministic path is measured and automated; an 8B
   load was not forced under low RAM.
3. **Live cloud completion remains authorization-BLOCKED:** no key/paid provider
   exists. Denial, local-only and no-call behavior were tested; paid cloud was
   not activated or charged.
4. Retrieval quality still uses Phase 32's existing two-overlap relevance rule;
   a query with only one shared content token may return no personal hit. This
   is existing behavior and outside the IG-1 routing contract.
5. No visual screenshot was taken; the routing explanation is verified through
   API payloads and focused renderer-independent tests, not a screenshot.
6. The isolated server log contained one unrelated EvaluationService
   `PermissionError` while renaming its temporary evaluations JSONL file. It is
   outside the routing path, was not reproduced, and was not repaired in this
   scoped remediation; no claim is made that evaluation persistence is healthy.

## 10. Verdict

**IG-1: PASS** — Phase 33 demonstrably consumes relevant, current, verified,
explicit Phase 32 preferences; ignores irrelevant and inferred material;
respects corrections/supersession, capability, resource safety and cloud
authorization; fails safely when memory is missing; and survives restart.

**Group 2: still PARTIAL.** This remediation closes IG-1 and updates the
cross-phase memory/relevance and correction scenarios. It does not upgrade the
other PARTIAL/BLOCKED/NOT TESTED Group 2 rows, and it does not authorize cloud
completion or a live low-RAM load. No commit, push or deployment was made.
