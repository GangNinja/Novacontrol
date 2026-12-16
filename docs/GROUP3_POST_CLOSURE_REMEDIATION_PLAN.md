# Group 3 — Post-Closure Residual Remediation Plan

**Date:** 2026-12-11
**Scope:** Phases 35–38 only
**Mode:** Plan only. No remediation was implemented.
**Baseline:** `f62b8e2`, branch `main`, 103 PASS / 7 PARTIAL / 1 BLOCKED / 1 NOT
APPLICABLE, 7,165 passed + 4 skipped, 0 failed, 4,769 subtests.
**Audit:** [`GROUP3_POST_CLOSURE_RESIDUAL_AUDIT.md`](GROUP3_POST_CLOSURE_RESIDUAL_AUDIT.md)

## 1. Rules for every package

1. Preserve all 189 existing dirty entries. Never clean, reset, stash, revert or
   broadly check out.
2. Do not touch Group 2, Phase 39 or NovaMarket.
3. Do not reopen or weaken an accepted PASS row.
4. Every package carries its own focused tests. The full suite runs only after
   the package's last code change, in three non-overlapping batches.
5. A status changes only after recorded acceptance evidence. A probe, a mock, a
   fixture or a UI presence check is not acceptance.
6. No commit, push, deploy, migration or paid service is part of this plan.
7. New external calls need explicit operator approval and a recorded
   authorization note.

## 2. Priority order

| Order | Package | Why first |
|---:|---|---|
| 1 | **D — finance click-through** | No external dependency, high certainty, closes one row quickly. |
| 2 | **A — synthesis and scheduler** | Fully local, closes two rows, highest design sensitivity. |
| 3 | **E — live Explore acceptance** | One BLOCKED row; code exists, needs a live acceptance run. |
| 4 | **B — code generation, installs, gates** | Largest scope; needs a model and package installation approval. |
| 5 | **C — live communication delivery** | Needs external credentials and a consenting recipient. |

The letters stay as the user defined them. The order is a recommendation, not a
change of scope.

## 3. Work package A — autonomous synthesis and scheduler autonomy

### A.1 Scope

Requirements: **35.22** and **36.22**.

Two related capabilities:

1. A source-bound synthesis path that turns explicitly stated source material
   into a draft opportunity, without inventing a problem or solution.
2. An opt-in autonomous tick that runs ready product tasks or skills under
   budgets, approvals and a stop switch.

### A.2 Files likely to change

| File | Change |
|---|---|
| `src/novacontrol/business/service.py` | New `synthesize_candidates()` over source records; keep `scan_signals()` as the signal-only path. |
| `src/novacontrol/business/analysis.py` | Source-span extraction and refusal helpers if they do not belong in the service. |
| `src/novacontrol/business/models.py` | A synthesis draft record with source spans, confidence and refusal reason. |
| `src/novacontrol/scheduler/scheduler.py` | Optional recurring schedule entry, or a small worker module beside it. |
| `src/novacontrol/application.py` | Wire an opt-in product/skill ticker; reuse the automation ticker lifecycle pattern. |
| `src/novacontrol/api/app.py` | Enable/disable/status route for the scheduler and a synthesis trigger. |
| `src/novacontrol/api/models.py` | Declare the new routes. |
| `src/novacontrol/api/route_consumers.py` | Consumer declarations. |
| `docs/API.md` | Regenerate. |
| `tests/test_phase35_business_opportunity.py` | Synthesis and refusal tests. |
| `tests/test_remaining_modules.py` | Recurring scheduler tests. |
| `tests/test_phase36_product_pipeline.py` | Product task run through the scheduler. |
| `tests/test_web_api.py` | Status/enable/disable and authentication. |

### A.3 Design constraints

- Synthesis may only quote or paraphrase a problem/solution that the source
  states. A search title alone cannot produce a draft.
- Every extracted claim carries `source_url`, `quote` or `span`, `retrieved_at`
  and a confidence. A draft is not an opportunity until the existing evidence
  rules accept it.
- A source set with no explicit problem or solution returns a refusal record.
  That refusal is a required test, not a failure.
- The autonomous loop is off by default. When enabled it runs a bounded number
  of tasks per tick, records every transition, parks sensitive work for
  approval, and stops cleanly.
- The loop must never call an external deploy, payment or send path.

### A.4 Risks

| Risk | Mitigation |
|---|---|
| Fabricated customer problem | Source-span requirement; refusal path; no model-only claims. |
| Runaway autonomy | Opt-in flag, max tasks/tick, max attempts, stop switch, audit. |
| Duplicate work | Reuse the existing task state machine and idempotent run guards. |
| Tick loop dies on one error | Catch per tick, record the failure, continue; same pattern as the automation ticker. |
| Existing dirty `application.py` / `api/*` | Additive edits only; never restore from HEAD. |

### A.5 Tests and acceptance

Minimum focused set: **102 collected tests** from
`test_phase35_business_opportunity.py`, `test_remaining_modules.py` and
`test_phase36_product_pipeline.py`, plus the new tests.

Acceptance for 35.22:

- A three-document source set with one explicit problem/solution yields a draft
  with a quote, URL and timestamp.
- A source set with no explicit statement yields a refusal and no opportunity.
- The draft cannot reach `VALIDATED` without the existing evidence rules.

Acceptance for 36.22:

- With the scheduler enabled, ready tasks run without a manual run API call.
- Events and audit records show each run; disabling the scheduler stops it.
- A sensitive task parks for approval and does not execute.

Expected evidence: test log, synthesis draft JSON, scheduler tick log, task
transition history.

**Operator approval:** yes. Design review for the anti-fabrication rule, and an
explicit enable for the autonomous loop.

## 4. Work package B — code generation, dependency installation, quality gates

### B.1 Scope

Requirements: **36.11**, **36.13**, **36.15**.

1. A real model-backed coding executor for product tasks.
2. An isolated dependency installation path.
3. Real execution adapters for non-pytest quality tools.

### B.2 Files likely to change

| File | Change |
|---|---|
| `src/novacontrol/product/service.py` | Accept a real executor and an installer; keep the deterministic seam for tests. |
| `src/novacontrol/product/` (new module, e.g. `execution.py` / `toolchain.py`) | Model-call adapter, workspace writer, install runner, quality-tool runner. |
| `src/novacontrol/agents/developer.py` | Reuse the code-change model only if it can be rooted at the product workspace; otherwise keep it out of this path. |
| `src/novacontrol/application.py` | Wire the executor, installer and quality runner. |
| `src/novacontrol/api/app.py` | Optional install/execute route with approval. |
| `src/novacontrol/api/models.py`, `route_consumers.py`, `docs/API.md` | Route surface if a route is added. |
| `pyproject.toml` | Optional dev extras for `bandit`, `pip-audit`, `radon`; do not make them runtime dependencies. |
| `tests/test_phase36_product_pipeline.py` | Generated-file and install tests with a fake model/installer. |
| `tests/test_phase36_product_api.py` | HTTP contract and refusal tests. |
| `tests/test_agents.py` / `tests/test_integrations_llm.py` | Model adapter and provider-failure tests. |

### B.3 Design constraints

- The executor writes only through `ProductWorkspace.write`; no repository-root
  writes.
- A task completes only with `verified=True` and recorded evidence. Model output
  alone is never verification.
- Installation runs in a workspace-local virtual environment or package prefix,
  with pinned versions, an allowlist, a timeout and a log. It never changes the
  global interpreter.
- Quality adapters run only declared tools with constrained arguments. A missing
  tool is `not_run`, never `passed`.
- `ruff` and `mypy` are already installed; add `bandit`, `pip-audit` and `radon`
  only if the operator approves the install.

### B.4 Risks

| Risk | Mitigation |
|---|---|
| Model cost or data leak | Local model preferred; privacy policy; redact before send; token budget. |
| Generated code escapes the workspace | Existing traversal/overwrite/secret checks; add an escape test. |
| Supply-chain install | Allowlist, pinned versions, isolated environment, no global install. |
| Arbitrary command execution | Tool allowlist, no shell, constrained arguments. |
| False green from a missing tool | Explicit `not_run`; never relabel pytest as security. |
| Model unavailable | Task goes to `NEEDS_REVIEW`; no fabricated completion. |

### B.5 Tests and acceptance

Minimum focused set: **116 collected tests** from
`test_phase36_product_pipeline.py`, `test_phase36_product_api.py`,
`test_agents.py` and `test_integrations_llm.py`, plus the new tests.

Acceptance for 36.11:

- One real model run generates a file inside the product workspace.
- The product's test command passes and the task is `completed` with the file
  hash and test evidence.
- A no-model run leaves the task `NEEDS_REVIEW`.

Acceptance for 36.13:

- A declared package installs into the workspace environment and imports.
- The global interpreter is unchanged.
- An unlisted package is refused.

Acceptance for 36.15:

- `ruff` and `mypy` run and record real pass/fail results.
- A planted defect fails the gate; fixing it passes the gate.
- A security tool produces a real finding or an honest `not_run` when absent.

**Operator approval:** yes. Model provider authorization, network access for
package installation, and tool installation.

## 5. Work package C — live communication delivery

### C.1 Scope

Requirement: **37.10**.

A real outbound sender behind the existing consent, approval and policy gates.

### C.2 Files likely to change

| File | Change |
|---|---|
| `src/novacontrol/customer/` (new `sender.py`) | SMTP/TLS adapter (or a provider adapter) with timeout, message id and classified errors. |
| `src/novacontrol/application.py` | Build the sender from environment/settings; keep the no-sender default. |
| `src/novacontrol/settings/models.py` / `manager.py` | Non-secret sender settings; credentials from environment only. |
| `src/novacontrol/api/app.py` | Optional sender status route. |
| `src/novacontrol/api/models.py`, `route_consumers.py`, `docs/API.md` | Route surface if added. |
| `src/novacontrol/web/static/js/render-customer.js` | Show the real sender state if the status surface changes. |
| `tests/test_phase37_customer_service.py` | Local SMTP capture and failure tests. |
| `tests/test_phase37_customer_api.py` | Status/auth contract. |

### C.3 Design constraints

- Consent, approval and the daily cap stay mandatory. The sender is a transport,
  not a policy bypass.
- Credentials live in environment variables, never in JSON state, records, logs
  or chat.
- The adapter has a timeout, TLS verification, a bounded message size, a
  message-id and a clear failure record.
- No bulk path, no purchased lists, no send after consent withdrawal.
- A live external send needs a named recipient and explicit operator approval.

### C.4 Risks

| Risk | Mitigation |
|---|---|
| Unsolicited or duplicate mail | Existing consent/approval; idempotent send; daily cap. |
| Credential leak | Environment-only secrets; redaction; no echo in errors. |
| Deliverability failure | Record provider response; `failed` is honest, not `sent`. |
| Spam/terms violation | Named recipient, approval, rate limit, no bulk. |
| Local capture mistaken for live delivery | Report local capture as wiring evidence only. |

### C.5 Tests and acceptance

Minimum focused set: **24 collected tests** from
`test_phase37_customer_service.py` and `test_phase37_customer_api.py`, plus the
new tests.

Acceptance:

- A local SMTP capture receives the exact approved message and the record is
  `sent` with a message id.
- An unapproved or consent-withdrawn draft is refused.
- One external send, with operator credentials and a consenting recipient,
  returns a real provider message id and timestamp.

A local capture alone is a milestone, not a PASS for live delivery.

**Operator approval:** yes. Credentials, recipient, and external send.

## 6. Work package D — finance mutation click-through

### D.1 Scope

Requirement: **38.34**.

A real browser journey over every finance control, with disposable data.

### D.2 Files likely to change

| File | Change |
|---|---|
| `tmp/group3_post_closure_2026-12-11/finance_controls_journey.py` | New Playwright script; creates its own seeded runtime. |
| `tests/browser/` (optional) | A committed browser test if the repository keeps one. |
| `tests/test_phase38_finops_api.py` | Only if the panel contract needs a new assertion. |
| `tests/test_web_platform.py` | Only if a renderer defect is found. |
| `docs/PHASE38_IMPLEMENTATION_AND_VERIFICATION_REPORT.md` | Add the click-through evidence. |
| `docs/GROUP3_REQUIREMENT_MATRIX_2026-12-09.md` | Only after the evidence passes. |

No finance service change is expected unless a control is broken.

### D.3 Controls to click

Create venture, record revenue, record expense, approve expense, record payment,
post journal, reverse journal, close period, create budget, approve budget,
budget report, forecast, scenarios, health refresh, management report, refresh,
open venture.

### D.4 Risks

| Risk | Mitigation |
|---|---|
| Mutating real data | Disposable runtime under `tmp/`, seeded synthetic state. |
| Payment expectation | No payment/bank route exists; assert the boundary stays disabled. |
| Prompt-based reversal blocks automation | Stub `window.prompt` in the page for the journey. |
| Ids unavailable | Read ids from create responses; never hardcode. |
| UI-only defect hides a service defect | Assert both the rendered text and the API snapshot. |

### D.5 Tests and acceptance

Minimum focused set: **106 collected tests** from
`test_phase38_finops_service.py`, `test_phase38_finops_api.py` and
`test_web_platform.py`.

Acceptance: every control above is clicked at 1440×900; the workspace is
inspected at 390×844; each action produces the expected rendered state; no
`pageerror`; screenshots and API snapshots are recorded.

**Operator approval:** none external. Use a disposable local runtime only.

## 7. Work package E — live external Explore research

### E.1 Scope

Requirement: **35.24** (the one BLOCKED row).

Close it with a reproducible live acceptance run, not with a new engine.

### E.2 Files likely to change

Only if the live run exposes a defect:

| File | Change |
|---|---|
| `src/novacontrol/explore/providers.py` | Source preference or Google News redirect resolution if the acceptance set fails. |
| `src/novacontrol/explore/service.py` | Source-count or deadline tuning if the acceptance set fails. |
| `src/novacontrol/explore/page_reader.py` | Retry/backoff or user-agent handling for 429/timeouts, without bypassing bot policy. |
| `src/novacontrol/application.py` | A recorded live-acceptance switch, if one is needed. |
| `tests/test_explore.py`, `test_explore_reliability.py`, `test_explore_deadline.py` | Regressions for any change. |
| `docs/EXPLORE.md` | Record the live acceptance result. |

### E.3 Design constraints

- Do not bypass a provider's bot policy, robots policy or rate limit.
- Do not use cached results, fixtures or replayed HTML as live evidence.
- Record the query, provider statuses, publisher URLs, page-read counts,
  retrieval timestamps and report hash.
- Keep the honest fallback: a page that cannot be read leaves the search summary
  and a warning; it never becomes a citation.
- A single query is not acceptance. Use a pre-declared five-query set.

### E.4 Risks

| Risk | Mitigation |
|---|---|
| Rate limits / bot blocks (Wikipedia 429, TLS timeout) | Cooldown, retry with backoff, choose readable publishers; never bypass. |
| Search-engine redirects | Reject unresolved `news.google.com/rss/articles` URLs. |
| Junk results (Bing returned unrelated PDF pages) | Relevance gate already rejects them; record the rejection. |
| Cherry-picked success | Fixed five-query set declared before the run. |
| Privacy/terms | Operator approval; privacy policy stays the gate. |

### E.5 Tests and acceptance

Minimum focused set: **132 collected tests** from `test_explore.py`,
`test_explore_reliability.py`, `test_explore_deadline.py` and
`test_phase35_business_opportunity.py`.

Acceptance (per query and across the set):

- At least three relevant, distinct publisher URLs.
- At least two pages read with extracted prose.
- At least one citation tied to a page span and a retrieval timestamp.
- No fixture or cache hit.
- A closed-policy run makes no network call and returns the warning.

**Operator approval:** yes. Outbound network calls to third-party providers.

## 8. Regression protection

### 8.1 Current baseline to preserve

| Metric | Value |
|---|---:|
| Files | 193 |
| Passed | 7,165 |
| Skipped | 4 |
| Failed | 0 |
| Subtests | 4,769 |
| Collected | 7,169 |

### 8.2 Smallest focused suites per package

| Package | Focused files | Collected tests |
|---|---|---:|
| A | `test_phase35_business_opportunity.py`, `test_remaining_modules.py`, `test_phase36_product_pipeline.py` | 102 |
| B | `test_phase36_product_pipeline.py`, `test_phase36_product_api.py`, `test_agents.py`, `test_integrations_llm.py` | 116 |
| C | `test_phase37_customer_service.py`, `test_phase37_customer_api.py` | 24 |
| D | `test_phase38_finops_service.py`, `test_phase38_finops_api.py`, `test_web_platform.py` | 106 |
| E | `test_explore.py`, `test_explore_reliability.py`, `test_explore_deadline.py`, `test_phase35_business_opportunity.py` | 132 |

These are collection counts, not pass counts. They are the smallest existing
sets that cover the changed seams. New tests are added, never substituted.

Command shape:

```bash
PYTHONPATH=src NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest <files> -q
```

### 8.3 Full-suite policy

- Run the full suite only after a package's last code change.
- Use three non-overlapping batches of about 65 files, as in the accepted
  baseline.
- Check free memory before batch 2. The earlier 5-test failure in
  `test_group2_ig1_integration.py` was host memory pressure, not a code defect;
  it passed 30/30 after memory was freed. Do not edit that test to hide it.
- Keep the batch logs and exact summaries. Do not cite a cut-off run.

### 8.4 UI and live checks

- Finance and customer journeys: 1440×900 and 390×844, real Chrome, disposable
  seeded runtime.
- Every UI status claim needs a screenshot plus a page-error check.
- Every live external claim needs a timestamp, a real response and a recorded
  authorization. A local fake server is not a live external provider.

## 9. Approval matrix

| Package | Design review | Operator enable | External credentials | Network | Install |
|---|---|---|---|---|---|
| A — synthesis/scheduler | Yes | Yes | No | No | No |
| B — codegen/install/gates | Yes | Yes | Model key if cloud | Yes | Yes |
| C — communication | Yes | Yes | SMTP/provider + recipient | Yes | No |
| D — finance clicks | No | No | No | No | No |
| E — live Explore | Yes | Yes | No (keyless) | Yes | No |

A package may stop at its milestone if approval is not granted. The matrix row
stays PARTIAL or BLOCKED; it is never relabelled.

## 10. Exit criteria and status rules

| Row | PASS requires | Does not count |
|---|---|---|
| 35.22 | Source-bound draft with quote/URL/time, plus a refusal test | A search title, a model assertion, a UI button |
| 36.11 | Real model-generated file in the workspace and a passing test | A deterministic executor fixture |
| 36.13 | Real install in an isolated environment with a verified import | A declared dependency list |
| 36.15 | Real `ruff`/`mypy`/security output recorded as a gate result | A pytest count relabelled |
| 36.22 | A task run by the tick without a manual API call, with audit | A scheduled task that never runs |
| 37.10 | A real external message id, or an explicitly accepted local-capture milestone | A sender lambda in a test |
| 38.34 | Every control clicked and asserted in a browser | API-only tests |
| 35.24 | Five live queries meeting the source/citation bar | A provider probe, a fixture, a cache hit |

If a package cannot meet the bar, the row stays PARTIAL or BLOCKED and the
report states why. No count is forced.

## 11. Suggested sequence and size

| Step | Package | Size | Main blocker |
|---:|---|---|---|
| 1 | D | Small | None |
| 2 | A | Medium | Design review |
| 3 | E | Small–medium | Network authorization and readable sources |
| 4 | B | Large | Model and install approval |
| 5 | C | Medium | Credentials and recipient |

No dates are promised. Each step ends with its focused tests, evidence, and a
decision to keep or change the row.

## 12. What this plan does not do

- It does not implement any package.
- It does not change the requirement matrix.
- It does not claim a live provider result as acceptance.
- It does not modify Group 2, Phase 39 or NovaMarket.
- It does not discard any existing worktree change.
