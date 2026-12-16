# Group 3 Package A — Implementation and Acceptance (2026-12-15)

Scope: Phase 35 row 22 (autonomous synthesis) and Phase 36 row 22 (scheduler
autonomy). Specification: `docs/GROUP3_PACKAGE_A_SPECIFICATION_AND_PLAN.md`.
Group 3 remains **NOT PASS**. Package B, Package C, Phase 35 row 24, Phase 36
rows 11, 13 and 15, and the Phase 37 PARTIAL row were not started.

## 1. Verdicts (reported separately)

| Item | Verdict | Basis |
|---|---|---|
| Phase 35 row 22 — autonomous synthesis | **PARTIAL** | S-1..S-8 met by 17 deterministic tests. Synthesis reads injected sources only; live discovery is outside Package A. |
| Phase 36 row 22 — scheduler autonomy | **PARTIAL** | A-1..A-5 met by 18 tests and the integration run. Code generation (36.11) is still not closed; the ticker only runs READY tasks. |
| Package A integration acceptance | **PARTIAL** | 18/18 isolated checks pass (`tmp/group3_package_a_2026-12-15/integration_acceptance.json`). The check was run from a script, not through the full HTTP launcher, and the sensitive-role check is weak (see §5). |
| Package A overall | **PARTIAL** | Requirements and integration are not both PASS. |

A PARTIAL verdict here means the work is complete for its stated scope, but a
limit remains that the operator has not accepted. Group 3 stays NOT PASS.

## 2. Requirement record

### 2.1 Phase 35 row 22 — autonomous synthesis

- Previous verdict: PARTIAL (no local synthesis path that refuses unsupported claims).
- Root cause: no deterministic, source-grounded synthesis gate existed.
- Implementation: `src/novacontrol/business/synthesis.py` (`synthesise_source_draft`).
  Reuses `SourceRef.stale()` (90 days) from `business/models.py`. No numeric
  confidence score; the basis label is categorical (`explicit_statement`).
- Files changed: `src/novacontrol/business/synthesis.py` (new).
- Tests: 17 named synthesis tests in `tests/test_group3_package_a_autonomy.py`.
- Result: pass.

### 2.2 Phase 36 row 22 — scheduler autonomy

- Previous verdict: PARTIAL (no autonomous dispatch of READY product tasks).
- Root cause: scheduling required a manual run call.
- Implementation:
  - `src/novacontrol/product/autonomy.py` (`ProductAutonomy`, `SENSITIVE_ROLES`, states).
  - `src/novacontrol/product/service.py`: `autonomy_status`, `start_autonomy`,
    `stop_autonomy`, `autonomous_tick`, per-product claims (`_autonomy_claims`)
    so one tick owns a product at a time.
  - `src/novacontrol/core/config.py`: `ProductAutonomySettings` (enabled=True,
    tick_seconds=30.0), env overrides `NOVACONTROL_PRODUCT_AUTONOMY_ENABLED` and
    `NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS`.
  - `src/novacontrol/application.py`: product ticker started in `start()`,
    stopped in `stop()`, ticks sleep first and never run at boot.
- Defect fixed during work: concurrent ticks double-counted dispatched tasks
  (`A 2 B 2` for three tasks). Fixed by claims; each task now runs once.
- Operator decision: local autonomy on by default (D2). This overrides
  `docs/GROUP3_POST_CLOSURE_REMEDIATION_PLAN.md`, which said the loop is off by default.
- Tests: 18 named scheduler tests, plus two wiring tests (19–20).

## 3. Test results

| Command | Result | Exit |
|---|---|---|
| `PYTHONPATH=src python -m pytest tests/test_group3_package_a_autonomy.py -q` | 37 passed | 0 |
| Focused: `test_phase35_business_opportunity.py test_phase36_product_pipeline.py test_phase36_product_api.py test_remaining_modules.py test_group3_package_a_autonomy.py` (`-p no:randomly`) | **145 passed**, 27.48 s | 0 |
| `tests/test_web_api.py` | **80 passed, 75 subtests**, 143.50 s | 0 |
| Integration script `tmp/group3_package_a_2026-12-15/integration_acceptance.py` | **18 checks, 0 failed** | 0 |
| `python -m mypy synthesis.py autonomy.py` | no issues in 2 files | 0 |
| `python -m ruff check` on the 3 new files | all checks passed | 0 |
| `python -m compileall` on touched src | ok | 0 |
| `git diff --check` | clean (CRLF warnings only) | 0 |

Frontend tests, TypeScript check and frontend build were not run: the API
contract and UI were not changed in this package.

### 3.1 Unexplained first-run failure (not erased)

The first focused run (`tmp/group3_package_a_2026-12-15/focused.log`) exited 1
with 2 failures in `tests/test_remaining_modules.py`:
`test_detect_ollama_returns_models_when_running` and
`test_build_ollama_provider_returns_provider_when_running`. Reruns of the same
file (3 of 3) and of the whole focused set (run 2) all passed. The cause is not
proven. The tests use real local sockets, so a timing or host-state flake is the
likely cause. HEAD passed on its single run, so I cannot show my change caused
it. This is recorded as an open risk, not as resolved.

## 4. Integration acceptance (isolated)

Script: `tmp/group3_package_a_2026-12-15/integration_acceptance.py`. Uses a
temp store and deterministic fixtures. No provider, network or financial call.

Checks (all ok): strong evidence drafts; citations traceable; no external call;
insufficient evidence refused; conflict flagged; retrieval failure not success;
project started; scheduler running; schedule registered; repeat init adds no
schedule; due work dispatched (3 tasks, no manual run); no duplicate execution
(each attempts = 1); sensitive roles parked; restart recovers the persisted
project; restart does not rerun work; clean shutdown to `stopped`; status shows
no financial action and no external provider.

## 5. Limits and weak points

- The sensitive-role check confirms only that no sensitive task is `running`.
  It does not prove a parked task has the `needs_review` status with a reason.
- The launcher path (`application.py` ticker) is covered by two wiring tests,
  not by a full launch through the HTTP server in this run.
- Live Explore (35.24), Phase 36 rows 11/13/15 and Package B work remain out of scope.
- Code generation (36.11): default agents return text only, so tasks fail
  verification and stay `needs_review`. This is truthful, but 36.11 is not closed.

## 6. Safety verification

- Isolated temp stores only. No production store, data, or financial state touched.
- No external provider, paid API, cloud, order, transfer or deploy action.
- No commit, push, reset, clean, stash, revert, production restart or migration.
- Package D work preserved. Its subtest discrepancy (4,767 vs 4,769) is **not resolved**.
- Pre-existing lint issues in `service.py` and `config.py` were not fixed (not in scope).

## 7. Files changed

- New: `src/novacontrol/business/synthesis.py`, `src/novacontrol/product/autonomy.py`,
  `tests/test_group3_package_a_autonomy.py`, `docs/GROUP3_PACKAGE_A_SPECIFICATION_AND_PLAN.md`,
  this report, `tmp/group3_package_a_2026-12-15/`.
- Modified: `src/novacontrol/product/service.py`, `src/novacontrol/core/config.py`,
  `src/novacontrol/application.py`.

## 8. Operator decisions

- D1 local autonomous synthesis on by default: approved.
- D2 local scheduler autonomy on by default: approved (overrides the remediation plan's default-off wording).
- D3 anti-fabrication design: approved.
- Still required: acceptance of the PARTIAL limits in §5 before Package A can be PASS.

## 9. Closure pass update (2026-12-15)

Verdict after this pass: **PARTIAL — NOT CLOSED.** Group 3 stays NOT PASS.

| Requirement | Verdict | Evidence |
|---|---|---|
| Synthesis integration (acquisition → evidence → synthesis) | PARTIAL | Bridge in `research()`; 58 Phase 35 tests pass (exit 0). Live discovery and external providers NOT tested (no credentials, not allowed). |
| Evidence integrity, provenance, citations | PASS (fixtures) | `integration_acceptance.py` synthesis cases; 17 synthesis tests. Fixture-based only. |
| Safe synthesis: abstention, conflict, stale, malformed, provider down | PASS (fixtures) | Same script; conflicting/partial, retrieval_failed cases. |
| Scheduler integration (startup → tick → persisted result) | PARTIAL | Isolated service path verified: 20/20 checks, exit 0 (`integration_acceptance_run2.log`). No HTTP launcher route for product autonomy tick. |
| Persistence, restart, recovery, no double execution | PASS | Restart recovers project; no re-run after restart (`restart_idempotent_no_rerun`). |
| Sensitive-role authorization (positive and negative) | PASS | Gate in `ProductService.run_task`; tests 30–41; HTTP approval test. `autonomy_boundary_run4.log` 49 passed. |
| Auditability (authorized vs refused, no secrets) | PASS | `sensitive_task_refused` / `sensitive_task_approved` events; secret scan in tests. |
| Ollama flake | UNRESOLVED | Original failure kept (`focused.log`). Not reproduced: 5 isolated runs and neighbour run passed. No production change. |
| Regression | PASS | focused_run3: 166 passed, 667 subtests, exit 0. web_api_run2: 80 passed, 75 subtests, exit 0. |
| Static checks | PARTIAL | mypy exit 0; compileall exit 0; `git diff --check` exit 0 (line-ending warnings only). Ruff: 3 findings, all on lines already in HEAD (`ruff_final2.log`). |

Changed in this pass:
- `tests/test_phase36_product_api.py`: wrapped one long line I added (assertion on refused/approved order).
- `tmp/group3_package_a_2026-12-15/integration_acceptance.py`: added `task_states_observed` and `sensitive_tasks_not_executable` checks.
- Earlier in this pass: `product/service.py` clears `review_reason` at task start; sensitive approval HTTP route (`api/app.py`, `api/models.py`, `api/route_consumers.py`, `docs/API.md` regenerated, 667 routes).

Open blockers for PASS:
1. Live discovery / external providers: blocked (no credentials; not allowed).
2. Scheduler HTTP launcher path for the product autonomy tick: no route; only service and startup path verified.
3. Ollama root cause: unresolved flake.
4. Expired and blocked states are not reached as separate end-to-end tasks on the isolated path.
5. Package D subtest gap (4,767 vs 4,769): unreconciled, documented separately.

No commit, push, deploy, or production change was made.

## 10. Final closure pass (2026-12-15)

Verdict after this pass: **PARTIAL — NOT CLOSED.** Group 3 stays NOT PASS.

### 10.1 Architecture decision: the product autonomy tick is internal

The tick is started in `NovaControlApplication.start()` and stopped in `stop()`
(same pattern as the automation ticker). No HTTP tick route is added. A tick is
not an operator action: the persisted store is the single source of truth, a
restart re-creates the ticker from configuration, and an HTTP trigger would add
one more way to start sensitive work. The product works without it: local
autonomy is on by default and READY tasks run with no HTTP call. This is proven
through the real application lifecycle with
`NOVACONTROL_PRODUCT_AUTONOMY_TICK_SECONDS=0.5` in
`ProductAutonomyApplicationTests` (2 tests). No route changed, so `docs/API.md`
stays at 667 routes (`generate_api_reference.py --check` in sync, exit 0).

### 10.2 Requirement verdicts after this pass

| Requirement | Verdict | Tested scope and evidence |
|---|---|---|
| Synthesis at the real application boundary | PASS (local providers); external limit recorded | `ApplicationResearchIntegrationTests` (4 tests): real `NovaControlApplication`, `create_app()` + `TestClient`, real Explore pipeline via `research()`, local deterministic search/wiki providers and `OfflinePageReader`. Proves: draft from acquired evidence with citations and metadata only (no new evidence, no stage change), weak source refused, conflicting sources flagged, provider failure gives no fabrication. Plus `integration_acceptance.py` synthesis cases. External and live providers NOT tested (no credentials, network not allowed). |
| Scheduler lifecycle through the real product path | PASS | `ProductAutonomyApplicationTests`: real ticker thread (0.5 s) runs READY tasks with no run call; sensitive task parked; `/product/status` shows autonomy; repeated ticks do not double-run; stop freezes ticks (`stopped`); restart on the same store changes nothing; HTTP approval, retry and tick run the task once. `test_45`: interrupted RUNNING task recovers to PENDING ("interrupted by a restart"), runs once on retry, attempts bounded, no re-run after completion. |
| Sensitive authorization end to end | PASS for the tested cases; no revoke route | Tests 30–45 and the HTTP approval test: missing approval, manipulated READY row, approval for another task / role / product, missing actor, expired (35), malformed expiry (36), on-disk approval row not self-authorizing (33), restart does not extend validity (43, clock +2 h), stale `review_reason` cleared (42), valid named approval passes and is audited (38). Blocked state is in `GET /product/projects/{id}` (`review_reason`) and rendered by `render-product.js` (static JS assertion only; not viewed in a browser). Event fields: `sensitive_task_refused` (`actor: autonomy`, `authorized: false`), `sensitive_task_approved` (`actor`, `product_id`, `task_id`, `at`, `authorized: true`). |
| Tick must not bypass the gate | fixed | `autonomous_tick` parks a READY sensitive task only when `_sensitive_task_refusal` returns a reason. Approved tasks stay READY and `run_task` re-checks the gate. Refusal writes an event and persists. |
| Ollama flake | UNRESOLVED (retained blocker) | Original failure kept in `focused.log` (2 failures: `test_build_ollama_provider_returns_provider_when_running`, `test_detect_ollama_returns_models_when_running`). 10 loop runs: 160 passed each, exit 0 (`ollama/loop_1..10.log`, `loop_summary.log`). 5 isolated runs: 7 passed each (`ollama/isolated_ollama_x5.log`). No assertion or timeout was changed. No root cause found, so no fix is claimed. |
| Regression and static checks | PASS | See §10.3. |
| Package D subtest count | OPEN (separate item) | See `docs/GROUP3_PACKAGE_D_ACCEPTANCE_2026-12-12.md` §7.2. Current authoritative full-suite count: 7,187 passed, 4 skipped, 4,767 subtests. |

### 10.3 Commands and results

Run in the repo root (Git Bash), `PYTHONPATH=src`.

| Check | Command | Result |
|---|---|---|
| Focused Package A (6 files) | `python -m pytest tests/test_phase35_business_opportunity.py tests/test_phase36_product_pipeline.py tests/test_phase36_product_api.py tests/test_remaining_modules.py tests/test_group3_package_a_autonomy.py tests/test_api_reference_sync.py -q -p no:randomly` | **177 passed, 667 subtests passed**, exit 0 (`focused_final.log`). Files: 62 + 29 + 10 + 17 + 53 + 6. |
| Web API | `python -m pytest tests/test_web_api.py -q -p no:randomly` | **80 passed, 75 subtests passed**, exit 0 (`web_api_final.log`). |
| App-path tests (verbose) | `python -m pytest tests/test_phase35_business_opportunity.py::ApplicationResearchIntegrationTests tests/test_phase36_product_api.py::ProductAutonomyApplicationTests tests/test_phase36_product_api.py::ProductApiTests::test_task_review_reason_is_rendered_in_the_workspace -v -p no:randomly` | **7 passed**, exit 0 (`app_path_tests.log`). |
| Isolated integration acceptance | `PYTHONPATH=src:tests python tmp/group3_package_a_2026-12-15/integration_acceptance.py` | **27 checks, 0 failed**, exit 0 (`integration_acceptance_run3.log`, `integration_acceptance.json`). New checks: `initial_ready_tasks_present`, `unapproved_sensitive_parked`, `unapproved_sensitive_reason`, `unapproved_sensitive_not_run`, `approved_sensitive_runs_via_tick`, `approved_sensitive_single_attempt`, `refusal_then_approval_then_start`. |
| mypy | `python -m mypy src/novacontrol/business/service.py src/novacontrol/business/synthesis.py src/novacontrol/product/service.py src/novacontrol/product/autonomy.py src/novacontrol/api/app.py` | Success: no issues, exit 0 (`mypy_final.log`). |
| Ruff on touched files | `python tmp/group3_package_a_2026-12-15/ruff_classify.py` (calls `ruff check` on the 9 touched files, classifies each finding against added lines) | 164 findings, **0 on added lines**, 164 on pre-existing HEAD lines (`ruff_delta.log`; HEAD copy: `ruff_head_baseline.log`). The 3 findings in `tests/test_phase36_product_api.py` (E501, E501, SIM117) are unchanged HEAD lines (now lines 24, 231, 354). |
| compileall | `python -m compileall -q src` | exit 0 |
| `git diff --check` | `git diff --check` | exit 0 (CRLF warnings only) |
| API reference sync | `python scripts/generate_api_reference.py --check` | in sync, exit 0 |

### 10.4 Changes in this pass (code and tests, uncommitted)

- `src/novacontrol/product/service.py`: tick parks a READY sensitive task only when the gate refuses it; refusal writes `sensitive_task_refused` and persists; approval event adds `authorized: true`; `status()` adds `autonomy`.
- `src/novacontrol/web/static/js/render-product.js`: renders `task.review_reason`.
- `tests/test_group3_package_a_autonomy.py`: test_16 message, `FUTURE` clock, test_38 event checks, tests 42–45.
- `tests/test_phase36_product_api.py`: extended HTTP sensitive test, `ProductAutonomyApplicationTests` (2 tests), `test_task_review_reason_is_rendered_in_the_workspace`.
- `tests/test_phase35_business_opportunity.py`: `ApplicationResearchIntegrationTests` (4 tests).
- `tmp/group3_package_a_2026-12-15/`: acceptance script, logs, JSON, ruff classifier.

### 10.5 Remaining blockers for PASS

1. **Ollama root cause unproven** (retained blocker): no assertion, timeout or product change; the two Ollama detect/build tests in `tests/test_remaining_modules.py` can still fail intermittently. Original failure kept in `focused.log`.
2. **External / live discovery providers not tested** (no credentials, network not allowed). Synthesis is proven at the application boundary with local deterministic providers only.
3. **No revoke route** for sensitive approvals. Invalidation is proven by expiry, malformed expiry, role/task/product mismatch and restart re-checks.
4. **Package D subtest gap** (4,767 vs 4,769): separate reconciliation item, still open (§7.2 of the Package D report).

No commit, push, deploy, or production change was made.
