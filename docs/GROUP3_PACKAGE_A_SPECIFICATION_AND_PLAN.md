# Group 3 Package A — Specification and Plan

Date: 2026-12-15. Scope: Package A only (requirements 35.22 and 36.22).
Source documents: `docs/GROUP3_POST_CLOSURE_REMEDIATION_PLAN.md` §3 (Package A),
`docs/GROUP3_POST_CLOSURE_RESIDUAL_AUDIT.md` §4.1 and §4.5,
`docs/GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md` (lines 37 and 41),
`docs/PHASE35_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`,
`docs/PHASE36_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`,
`docs/GROUP3_PACKAGE_D_ACCEPTANCE_2026-12-12.md`.

## 1. Operator decisions (from the brief, 2026-12-15)

- D1: Local autonomous synthesis is enabled by default, within the bounds below.
- D2: Local scheduler autonomy is enabled by default, within the bounds below.
- D3: An anti-fabrication design is approved (§3.3).

No other approval is implied. Excluded: Package B, Package C, live Explore
(35 row 24), 36.11, 36.13, 36.15, 37.x PARTIAL row, external providers.

## 2. Requirements

### 2.1 Phase 35 row 22 — Autonomous problem/solution synthesis

- **Original requirement text (Group 3 matrix, row 22):** autonomous
  problem/solution synthesis, which turns source material into a draft
  opportunity without inventing a problem or solution.
- **Original acceptance (residual audit §4.1):** three source documents, one with
  an explicit customer problem and proposed solution. The draft must contain the
  quote, URL and timestamp. The other two sources cannot supply the claim. A
  second run with no explicit statement returns a refusal and creates no
  opportunity. Test home: `tests/test_phase35_business_opportunity.py`.
- **Previous verdict:** PARTIAL (residual audit §4.1).
- **Observed incomplete behaviour:** `scan_signals()` returns candidates with
  empty `customer_problem` and `proposed_solution`. No code extracts a stated
  problem or solution from source text.
- **Root cause:** Synthesis was never built. The Phase 35 design stopped at
  sourced candidates. `EvidenceQuality.SYNTHESIS` exists but nothing produces it.
- **Affected files:** `src/novacontrol/business/analysis.py` (extractor),
  `src/novacontrol/business/service.py` (`synthesize_candidates`),
  `src/novacontrol/business/models.py` (no change planned; the draft is a mapping).
- **Required implementation:** A deterministic extractor that splits source text
  into sentences. It accepts a sentence as a problem only if it states the
  problem in an explicit form (for example "The problem is ...", "Customers
  struggle with ..."). It accepts a solution only in an explicit form (for
  example "The proposed solution is ..."). A draft needs both in the same source
  sentence window. The service returns a draft with `source_url`, `quote`,
  `retrieved_at` and `basis` (the explicit-statement label). It never returns
  `VALIDATED`. It never persists an opportunity.
- **Dependencies:** None external. Source records are injected (live Explore is
  excluded).
- **Safety boundaries:** No model call. No network. A draft is never an
  opportunity. Existing `discover()` evidence rules still apply to any later
  opportunity.

### 2.2 Phase 36 row 22 — Scheduler / autonomous skills loop

- **Original requirement text (matrix row 22):** scheduler or autonomous skills
  loop.
- **Original acceptance (residual audit §4.5, and remediation plan §3.5):** with
  the scheduler enabled, ready tasks run without a manual run API call. Events and
  audit show each run. Disabling the scheduler stops it. A sensitive task parks
  for approval and does not execute.
- **Previous verdict:** PARTIAL (residual audit §4.5).
- **Observed incomplete behaviour:** `scheduler/scheduler.py` is an in-memory
  one-shot store. The application starts three tickers (automation, operations,
  self-management). None runs product tasks. Product development is triggered
  only by `POST .../tasks/run-ready` and `.../tasks/{id}/run`.
- **Root cause:** No autonomous product tick exists. `ProductService.run_ready_tasks`
  is never called by a background loop.
- **Affected files:** `src/novacontrol/product/service.py` (`autonomous_tick`),
  `src/novacontrol/core/config.py` (`ProductAutonomySettings`),
  `src/novacontrol/application.py` (ticker start, stop, status, tick seam).
- **Required implementation:** A product autonomy ticker that mirrors the
  automation ticker pattern: it sleeps first, then ticks; each tick catches its
  own errors. A tick runs at most N ready tasks across projects in active,
  started, non-cancelled state. A task whose role is in the sensitive set is
  set to `needs_review` with the reason "Parked for operator approval" and is
  not executed. The ticker can be disabled by config. Status is reported through
  the existing status surfaces.
- **Dependencies:** Existing `ProductService.run_task`, the task state machine,
  the per-task lock and the event/audit trail. The configured `AutomationSettings`
  style is reused.
- **Safety boundaries:** Bounded tasks per tick. No deploy, payment, send, order
  or financial path. Sensitive roles park. No new external provider. The ticker
  does not run at boot (same as the automation ticker), so a restart is not a
  burst.

## 3. Design decisions (new, justified)

### 3.1 Thresholds
- Stale evidence: reuse the existing rule `SourceRef.stale()` in
  `src/novacontrol/business/models.py` (default `max_age` **90 days**). A stale
  source yields a qualified draft, not a refusal. No new freshness number is
  invented.
- No numerical confidence score is added. The `basis` label is categorical
  (`explicit_statement`), so no new threshold is invented.

### 3.2 Sensitive roles
- Default sensitive product roles: `browser` and `desktop_automation`. They can
  act on a real UI or desktop. Parking them is the safe default. The list is a
  constant in `product/service.py`, not configuration.

### 3.3 Anti-fabrication design (approved)
- A synthesis result has exactly one status: `draft`, `refused`, `conflicting`,
  `insufficient`, or `retrieval_failed`.
- Every claim quotes the exact source sentence and gives its URL and timestamp.
- A citation may refer only to a source that was in the input set. The service
  rejects any claim whose URL is not in that set (test 4).
- A source with no timestamp is kept as `missing_metadata` and cannot produce a
  draft (test 8).

## 4. Acceptance criteria

| ID | Criterion |
|---|---|
| S-1 | Three sources, one explicit: a draft has quote, URL, timestamp. The other two do not supply the claim. |
| S-2 | No explicit statement: status `refused`, no opportunity created. |
| S-3 | A draft never reaches `VALIDATED`; no opportunity is created by synthesis. |
| S-4 | Duplicate URLs collapse to one source. |
| S-5 | Two sources with different explicit solutions: `conflicting`, both shown. |
| S-6 | A source with a timestamp older than `max_age_days` is `stale`. |
| S-7 | A source with no timestamp is `missing_metadata` and yields no draft. |
| S-8 | A retrieval exception yields `retrieval_failed`, not a draft. |
| A-1 | With the autonomy ticker enabled, ready non-sensitive tasks run with no run API call. |
| A-2 | Each run writes events and audit. Disabling the ticker stops further runs. |
| A-3 | A sensitive task is parked as `needs_review` and does not execute. |
| A-4 | Repeated start does not create a second ticker. Stop cancels it cleanly. |
| A-5 | A tick error is recorded and does not stop the ticker. |

## 5. Regression tests planned

File: `tests/test_group3_package_a_autonomy.py` (new; covers both requirements).
Synthesis: the 17 required names from the brief, mapped to S-1..S-8 and the
refusal/abstention cases.
Scheduler: the 18 required names, mapped to A-1..A-5 and the safety cases.
Existing tests that must still pass: `test_phase35_business_opportunity.py`,
`test_phase36_product_pipeline.py`, `test_phase36_product_api.py`,
`test_remaining_modules.py`, `test_web_api.py`.

## 6. Remaining limitations (known in advance)

- Synthesis reads only injected source records. Live discovery is package E.
- The autonomy ticker runs only READY tasks. Code generation (36.11) stays
  PARTIAL: default agents return text only, so tasks fail verification and stay
  `needs_review`. That is truthful, but 36.11 is not closed.
- The product tick does not install dependencies or call models (package B).

## Closure pass note (2026-12-15)

- Local autonomy is on by default by operator approval. This overrides the remediation plan's default-off wording.
- Package A verdict after this pass: PARTIAL, NOT CLOSED. Open items: §9 of the implementation report.

## Final closure note (2026-12-15)

- Architecture decision: the product autonomy tick is **internal** (started in `NovaControlApplication.start()`, stopped in `stop()`, same pattern as the automation ticker). No HTTP tick route: the persisted store is authoritative, and an HTTP trigger would add an unnecessary way to start sensitive work. Proven through the real application lifecycle in `ProductAutonomyApplicationTests` (`NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS=0.5`).
- Acceptance criteria status: S-1..S-8 proven at the application boundary with local providers (4 app tests; external providers untested); A-1..A-5 proven through the real ticker (2 app tests, tests 06/12/45); sensitive approval tests 30–45 and the HTTP tests.
- Verdict: PARTIAL, NOT CLOSED. Blockers: Ollama root cause unproven; external providers untested; no revoke route; Package D subtest gap open. Details: §10 of the implementation report.
