# Group 3 Requirement Matrix

**Date:** 2026-12-09
**Scope:** Phases 35–38
**Baseline:** `f62b8e2b0ec0ab060801857b143dea7655ff0a57`

This is a consolidated requirement matrix. Each row states a requirement from
the phase specification and the evidence used for the result. A PASS means the
code path exists and the cited focused test or runtime check passed. It does not
mean every control was clicked in a browser or that an external provider was
used.

**Evidence abbreviations**

- `T35` — `tests/test_phase35_business_opportunity.py`, 55 passed.
- `T36` — `tests/test_phase36_product_pipeline.py` and
  `tests/test_phase36_product_api.py`, 35 passed.
- `T37` — `tests/test_phase37_customer_service.py` and
  `tests/test_phase37_customer_api.py`, 24 passed.
- `T38` — `tests/test_phase38_finops_service.py` and
  `tests/test_phase38_finops_api.py`, 30 passed after the audit regression.
- `X` — disposable real-service cross-phase run,
  `tmp/group3_initial_audit_2026-12-09/cross_phase_live_after_fix.json`; 8/8
  checks true.
- `S` — runtime surface check,
  `tmp/group3_initial_audit_2026-12-09/group3_surface.json`.
- `M` — `mypy src` clean on 563 files; Group 3 packages clean on 42 files.
- `A` — `generate_api_reference.py --check` exit 0.
- `Z` — independent auth/surface check: 146/146 routes declared in `ApiSurface`
  and `ROUTE_CONSUMERS`, all authenticated, 401/200 status checks pass.
- `C` — `py_compile` and `git diff --check` exit 0.
- `V` — browser acceptance at 1440×900 and 390×844: clicked lists, detail
  workspaces, filter-empty, loading and error states, product launch readiness,
  customer stage advance and finance health/forecast/report. Screenshots and
  records are under `tmp/group3_complete_remediation_2026-12-09/`.

## Phase 35 — Business Opportunity Validation

| # | Requirement | Result | Evidence |
|---:|---|---|---|
| 1 | Repository reconnaissance and reuse of existing seams | PASS | Real composition uses `JsonStateStore`, `EventBus`, audit, memory, knowledge, hardware and `AgentRegistry`; no duplicate stack. `S`, `T35`. |
| 2 | Sourced discovery and exact/near duplicate refusal | PASS | Discovery and duplicate tests; real cross-phase record created with a source-backed brief. `T35`, `X`. |
| 3 | Market research with source, date and measured/estimated/unavailable labels | PASS | Market fields and provenance tests; incomplete search is not reported as no competitors. `T35`. |
| 4 | Customer problem validation without fabricated interviews | PASS | Severity, frequency, alternatives, willingness-to-pay and primary-evidence gates. `T35`. |
| 5 | Competitive intelligence and pricing evidence | PASS | Sourced competitor, pricing, features and positioning tests. `T35`. |
| 6 | Feasibility across technical, operational, financial, market, legal, resource, execution and dependency dimensions | PASS | Eight-dimension validation; measured hardware snapshot; missing reasons. `T35`. |
| 7 | Financial and business economics | PASS | Investment, CAC, pricing, margins, break-even, revenue, cash, three scenarios and formulas. `T35`. |
| 8 | Explainable ten-dimension scoring | PASS | Explicit weights, coverage, missing reasons and disqualifiers; high score cannot bypass evidence. `T35`. |
| 9 | Validation/experiment planner with approval and no external execution | PASS | Full experiment specification; approval recorded; outcome requires approval; no external action. `T35`, `S`. |
| 10 | Fifteen-section validation report and evidence-derived verdict | PASS | Report has 15 ordered sections; `VALIDATED` derived from recorded evidence. `T35`, `X`. |
| 11 | Opportunity lifecycle and terminal immutability | PASS | Validated transitions, pause/resume/reject/archive, history and terminal-state refusal. `T35`. |
| 12 | Advisory agent with no approval authority | PASS | Read-only specialist through the existing agent registry. `T35`. |
| 13 | Durable history, memory and knowledge ingestion | PASS | JSON persistence, reload, report ingestion and 90-day stale handling. `T35`. |
| 14 | Authenticated business API | PASS | 17 `/business*` routes; authentication and contract tests. `S`, `Z`, `T35`, `A`. |
| 15 | Business workspace frontend | PASS | List, filter-empty state, detail, loading/error paths and the Open-workspace journey were clicked at 1440×900 and 390×844; screenshots and records are in `tmp/group3_complete_remediation_2026-12-09/`. `T35`, `V`. |
| 16 | Opportunity-traceable events and audit | PASS | Lifecycle, research, evidence, score, experiment and report events/audit tests. `T35`. |
| 17 | Reliability, security, concurrency, cancellation and budgets | PASS | Locks, cancellation, recovery, provenance enforcement, no model load and no external action. `T35`. |
| 18 | Focused tests and static checks | PASS | 55 phase tests; current application-wide mypy is clean. `T35`, `M`. |
| 19 | Documentation | PASS | Guide, report, status, log, architecture, agents and README were updated at phase closure. |
| 20 | Preserve prior phases and execute no external action | PASS | No external action path; existing compose and prior-phase tests pass. `S`. |
| 21 | No commit, push or deployment | PASS | No such command was run by the audit; worktree preserved. |
| 22 | Fully autonomous problem/solution synthesis | PARTIAL | Deliberate anti-fabrication constraint: a sourced operator brief is required before an opportunity exists. No safe synthesis was added because it would invent the customer problem or solution. `T35`. |
| 23 | Application-wide type check | PASS | Historical `VisionProvider` block is obsolete; `mypy src` is clean on 563 files. `M`. |
| 24 | Live external Explore research | BLOCKED | No authorized/configured provider. Success and failure paths use injected providers only. `T35`, `X` (no network). |

**Phase 35 total: 24 rows — 22 PASS, 1 PARTIAL, 1 BLOCKED.**

## Phase 36 — Product Development and Launch Pipeline

| # | Requirement | Result | Evidence |
|---:|---|---|---|
| 1 | Reconnaissance and reuse of Phase 35, agent, state and UI seams | PASS | Real composition and no duplicate database, event bus or frontend framework. `S`, `T36`. |
| 2 | Reject invalid Phase 35 verdicts and unknown/absent state | PASS | `INSUFFICIENT_EVIDENCE`, `NOT_VIABLE`, `REQUIRES_FURTHER_RESEARCH`, unknown and absent refused. `T36`. |
| 3 | Conditional validation rules | PASS | Named note, retained conditions, API 422 without approval and evidence-bound resolution. `T36`. |
| 4 | Retain the opportunity and validation report reference | PASS | Project stores opportunity id, verdict, report version, rationale and snapshot. `T36`, `X`. |
| 5 | PRD structure and requirement traceability | PASS | Vision through exclusions, requirement ids, traceability and missing-information list. `T36`. |
| 6 | PRD revision history, approval and downstream invalidation | PASS | Bounded history, revision request, human approval and stale architecture/plan refusal. `T36`. |
| 7 | Planning, dependencies, estimates, milestones and critical path | PASS | Cycle/self-dependency refusal, critical path and labelled estimates; no committed dates. `T36`. |
| 8 | Resource-aware planning | PASS | Live hardware snapshot and configured parallelism recorded. `T36`. |
| 9 | Architecture, ADRs and approval | PASS | Components, contracts, data, security, deployment, observability and human approval. `T36`. |
| 10 | Development orchestration with verified outcomes | PASS | Agent task dispatch, dependencies, parallel-safe batches, retry and recovery. `T36`, `X`. |
| 11 | Real code generation by default agents | PARTIAL | Execution/file-write seam is tested with a deterministic executor; built-in agents are advisory. `T36`, `X` uses the deterministic runner. |
| 12 | Workspace isolation and user-file protection | PASS | Traversal, symlink, secret, overwrite and cleanup refusals; isolated root. `T36`. |
| 13 | Environment and dependency management | PARTIAL | Workspace/runtime validation and build/test commands exist; no dependency installation or global change. `T36`. |
| 14 | Testing and QA evidence | PASS | Unit, integration, API, end-to-end, acceptance, regression and static gates; failures and coverage recorded. `T36`. |
| 15 | Security, static, dependency and performance execution | PARTIAL | Gates and records exist, but non-pytest tools require a configured runner or real recorded output. `T36`. |
| 16 | Defect lifecycle and bounded iteration | PASS | Evidence-bound resolution, trace links, corrective tasks and bounded loops. `T36`. |
| 17 | Release preparation | PASS | Version, notes, source bundle and hash, configuration, deployment, rollback and security docs, approval. `T36`. |
| 18 | Launch-readiness evaluation | PASS | Explicit checks, blockers, warnings, score and conservative unavailable values. `T36`. |
| 19 | Human approval enforcement | PASS | PRD, architecture, plan, release and launch require named approval; failed gates cannot be bypassed. `T36`, `X`. |
| 20 | Persistent project, lifecycle and restart recovery | PASS | Full JSON record, reload and multiple-product isolation. `T36`. |
| 21 | Agent, platform, event, audit, memory and knowledge integration | PASS | Real application wiring and capability module. `S`, `T36`. |
| 22 | Scheduler or autonomous skills loop | PARTIAL | Existing tools/skills can be used; no new scheduler job or autonomous loop was added. `T36`. |
| 23 | Authenticated product API | PASS | 35 `/product*` routes; validation, contract and error mapping. `S`, `Z`, `T36`, `A`. |
| 24 | Product Development frontend | PASS | Product list, detail, mutation refresh and the Evaluate Launch Readiness action were clicked at 1440×900; the product workspace was inspected at 390×844. Two click-freeze defects were fixed and regression-tested. `T36`, `V`. |
| 25 | Events and audit for every major transition | PASS | Project-scoped, bounded and redacted events/audit tests. `T36`. |
| 26 | Security, cancellation, recovery and budgets | PASS | Auth, isolation, approvals, cancellation, persistence and bounded retries. `T36`. |
| 27 | No external launch, deployment, paid campaign, commit or push | PASS | No such code path; release records external deployment false. `T36`, `X`. |
| 28 | Required documentation | PASS | Phase guide/report, API reference, status, log, README, architecture and agents. |
| 29 | Full phase verification | PASS | 35 phase tests plus focused and neighbour groups passed at phase closure; current `T36` green. `T36`. |
| 30 | Full repository suite | PASS | Post-fix suite in three non-overlapping batches over 193 files: batch 1 1,908; batch 2 2,829 + 4 skipped; batch 3 2,428; total 7,165 passed, 4 skipped, 0 failed (4,769 subtests). |

**Phase 36 total: 30 rows — 26 PASS, 4 PARTIAL.**

## Phase 37 — Customer Acquisition, Sales and Support

| # | Requirement | Result | Evidence |
|---:|---|---|---|
| 1 | Repository reconnaissance and architecture assessment | PASS | Existing client, state, event, audit, knowledge and UI seams; no duplicate CRM. `T37`. |
| 2 | Preserve earlier phases and reuse their services | PASS | Phase 35/36 services remain intact; real composition. `S`, `T37`. |
| 3 | Product context and Phase 36 launch authorization | PASS | Workspace creation reads the real launched product and refuses revoked authorization. `T37`, `X`. |
| 4 | Segmentation and ICP management | PASS | Segment/ICP tests with evidence/inference separation. `T37`. |
| 5 | Market and customer research with provenance | PASS | Source, verification and public-versus-direct validation tests. `T37`. |
| 6 | Lead management and lawful sources | PASS | Source/lawful-basis tests; no scraping or bulk endpoint. `T37`. |
| 7 | Explainable lead qualification | PASS | Weighted score, missing information, intent separation and disqualification override. `T37`. |
| 8 | Sales pipeline, stages and deal analytics | PASS | Stage transitions, estimates, realized revenue and conversion tests. `T37`. |
| 9 | Sales intelligence and assistance | PASS | Traceable sales brief; no invented discounts, terms or capability. `T37`. |
| 10 | Customer communication, consent and approval | PARTIAL | Consent update/withdrawal, re-check, approval, policy and audit pass; live delivery is blocked without a sender. `T37`, `S`. |
| 11 | Customer support ticket system | PASS | Ticket lifecycle, categories, messages, reopen and escalation. `T37`. |
| 12 | Grounded support and human review | PASS | Approved/verified knowledge only; ungrounded and sensitive cases escalate. `T37`. |
| 13 | Customer knowledge and feedback | PASS | Feedback links/rating/source and approved knowledge ingestion. `T37`. |
| 14 | Onboarding and retention intelligence | PASS | Checklist evidence, adoption, success reasons and churn tests. `T37`. |
| 15 | Sales/support analytics without fabrication | PASS | Explicit unavailable CAC, satisfaction and revenue values. `T37`. |
| 16 | Integration with NovaControl seams | PASS | Application, events, audit, memory, capability module and advisory agent. `S`, `T37`. |
| 17 | Persistent customer and business data model | PASS | Workspace serialization, reload and isolation tests. `T37`. |
| 18 | Authenticated API and Customer & Growth frontend | PASS | 45 `/customer*` routes and panel are wired and tested; the stage editor was clicked (qualified → discovery) and the workspace was inspected at 1440×900 and 390×844. `S`, `Z`, `T37`, `A`, `V`. |
| 19 | Security, privacy and operational safety | PASS | Auth 401, isolation 404, consent blocks, erasure, budgets and no spending. `T37`. |
| 20 | Reliability and comprehensive tests | PASS | 24 focused tests plus dependency/API/web/reference groups at phase closure; current suite green. `T37`. |
| 21 | Documentation and API reference | PASS | Guide and report; 45-route count corrected by this audit. |
| 22 | No external spend, commit, push or deployment | PASS | No external action path; no such command was run. `S`, `X`. |

**Phase 37 total: 22 rows — 21 PASS, 1 PARTIAL.**

## Phase 38 — Business Operations and Financial Intelligence

| # | Requirement | Result | Evidence |
|---:|---|---|---|
| 1 | Isolated venture with reporting currency | PASS | Per-venture isolation and currency tests; separate chart of accounts. `T38`. |
| 2 | Objectives, tasks, milestones, workflows and risks | PASS | Operations dashboard and HTTP task-flow tests. `T38`. |
| 3 | Booked → invoiced → recognized → collected revenue | PASS | Stage tests, HTTP lifecycle and repaired stage-advance regression. `T38`, `X`. |
| 4 | Revenue/expense currency and sourced conversion | PASS | Currency, rate and source validation. `T38`. |
| 5 | Actual/estimated/committed/projected separation | PASS | Estimates never post; approved actuals only. `T38`. |
| 6 | Approval before an actual expense is posted | PASS | Approval, retry and failed-approval tests. `T38`. |
| 7 | Payment recording without moving money | PASS | Partial/full payment and retry; no external transfer. `T38`. |
| 8 | Append-only double-entry ledger | PASS | Balanced entries, immutability and reversal tests. `T38`. |
| 9 | No edit or delete of finalized entries | PASS | No such endpoint; reversal-only correction. `T38`. |
| 10 | Trial balance, income statement, balance sheet and cash flow | PASS | Statement tests and live dashboard check. `T38`. |
| 11 | Period close and immutable closed statements | PASS | Closed-period refusal and snapshot tests. `T38`. |
| 12 | Reconciliation | PASS | Matched and unmatched tests. `T38`. |
| 13 | Working capital and profitability metrics | PASS | Ratio, cash and `NOT_CALCULABLE` tests. `T38`. |
| 14 | Budget creation, approval, revision and actual comparison | PASS | Budget tests and repaired transient-event defect. `T38`. |
| 15 | Forecasts and scenarios with assumptions and limits | PASS | Availability gate, ordering, four scenarios and no revenue contamination. `T38`. |
| 16 | Business health thresholds and evidence | PASS | Empty/stale/fresh/alert/resolve tests and false-alert repairs. `T38`. |
| 17 | Management reports | PASS | Grounded sections, recommendations and authorization flags. `T38`. |
| 18 | Advisory financial agent | PASS | Read-only agent; external action false. `T38`. |
| 19 | Role-based authorization | PASS | Viewer/analyst/approver/admin and HTTP 401/403 mapping. `T38`. |
| 20 | Secret and banking-detail rejection | PASS | Secret-shaped key tests. `T38`. |
| 21 | No payment, purchase, bank or external commitment execution | PASS | No such route; boundary flags false; agent disclaims. `S`, `X`. |
| 22 | No NovaMarket trading or paper-ledger merge | PASS | Separate package and schema; no import path. `T38`. |
| 23 | Phase 35/36/37 as read-only links | PASS | Fixed D-G3-1; real cross-phase product, opportunity and customer links, with no copied records. `X`, regression test. |
| 24 | Durable persistence and recovery | PASS | Store/reload test and corrupt-row isolation. `T38`. |
| 25 | Events, audit, memory and knowledge seams | PASS | Seam test; optional callback failure does not roll back finance. `T38`. |
| 26 | Authenticated finance API | PASS | 49 `/finance*` method/path pairs; auth test. `S`, `Z`, `T38`, `A`. |
| 27 | Route and API reference contract | PASS | Exact method/path equality; `--check` passes. `A`. |
| 28 | Finance frontend workspace | PASS | The venture detail, role authorization, read-only links, forecast, report and health controls were clicked at 1440×900; the workspace was inspected at 390×844. `T38`, `V`. |
| 29 | Focused Phase 38 tests | PASS | 30 passed after the audit regression. `T38`. |
| 30 | Relevant regressions | PASS | 82 + 123 tests with 1,457 subtests at phase closure; current focused suite green. `T38`. |
| 31 | Phase documentation | PASS | Guide and 16-section report; current audit addendum included. |
| 32 | Canonical roadmap entry | PASS | Phase 35–38 entries now exist in `ROADMAP.md` and `docs/PHASES.md`, with the actual scope and limits. |
| 33 | Live external payment/banking verification | NOT APPLICABLE | Explicitly out of scope; no provider or execution path exists. |
| 34 | Full browser click-through of every finance control | PARTIAL | Live create/revenue flow only; other controls verified by HTTP/service tests. `T38`. |
| 35 | Full repository suite after the audit fix | PASS | Three non-overlapping post-fix batches over 193 files: 7,165 passed, 4 skipped, 0 failed (4,769 subtests); logs `suite_batch_1_final.log`, `suite_batch_2_final2.log`, `suite_batch_3_final.log`. `M`, `C`. |
| 36 | Live Phase 35/36/37 linked records | PASS | Disposable real-service chain produced a validated opportunity, launched product, authorized workspace and linked revenue. `X`. |

**Phase 38 total: 36 rows — 34 PASS, 1 PARTIAL, 1 NOT APPLICABLE.**

## Totals

| Phase | Rows | PASS | PARTIAL | BLOCKED | NOT TESTED | FAIL | NOT APPLICABLE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Phase 35 | 24 | 22 | 1 | 1 | 0 | 0 | 0 |
| Phase 36 | 30 | 26 | 4 | 0 | 0 | 0 | 0 |
| Phase 37 | 22 | 21 | 1 | 0 | 0 | 0 | 0 |
| Phase 38 | 36 | 34 | 1 | 0 | 0 | 0 | 1 |
| **Group 3** | **112** | **103** | **7** | **1** | **0** | **0** | **1** |

The one BLOCKED row is live external Explore research. The one NOT APPLICABLE
row is external financial execution, which is prohibited by the phase. The 7
PARTIAL rows are autonomous synthesis, real model-backed code generation,
dependency installation, non-pytest gate execution, scheduler autonomy, live
communication delivery and the full finance control click-through. Visual
click-through, the canonical roadmap gap and the post-fix full-suite rerun are
closed. No functional row FAILED.
