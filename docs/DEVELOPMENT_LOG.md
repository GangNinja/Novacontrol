# NovaControl Development Log

Work record from the routing-explorer + phone-control checkpoint (`580ae07`,
2026-09-10) through the current tip (`7b17629`, 2026-09-20). Every section is
anchored to the commit that carries it. For feature-level docs see the rest of
`docs/`; this file is the "what changed, when, and why" record.

## Group 3 complete remediation and closure — Phases 35–38 (2026-12-10)

Completed the Group 3 closure campaign. Final consolidated result: **103 PASS /
7 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL / 1 NOT APPLICABLE** (112 rows).
The visual rows (35.15, 36.24, 37.18, 38.28), roadmap row 38.32 and full-suite
row 38.35 were closed with evidence.

Fixed five real UI defects: the Business and Product detail wrappers called
themselves and froze the page (D-G3-3, D-G3-4); product mutation refresh called
the same wrapper and broke launch readiness (D-G3-5); the phone top deck consumed
697 of 844 px and left a 147 px workspace (D-G3-6); long evidence JSON forced
horizontal overflow (D-G3-7). Added frontend/CSS regressions. Real Chrome passes
cover list, detail, filter-empty, loading/error, launch readiness, customer stage
advance and finance health/forecast/report at 1440×900 and 390×844.

Cross-phase real-service flow is 8/8; 146/146 routes are declared and
authenticated; mypy is clean on 563 files; API reference, `py_compile` and
`git diff --check` pass. The post-fix full suite ran in three non-overlapping batches over 193 test
files: **7,165 passed, 4 skipped, 0 failed** (4,769 subtests); logs are
`tmp/group3_complete_remediation_2026-12-09/suite_batch_1_final.log`,
`suite_batch_2_final2.log` and `suite_batch_3_final.log`. Remaining
PARTIALs are scope/provider limits (autonomous synthesis, model code generation,
dependency installation, non-pytest gate execution, scheduler autonomy, live
communication, full finance mutation grid); Explore is the only BLOCKED row and
payment/banking is NOT APPLICABLE. Group 2 remains frozen; no commit, push,
deploy, paid call, NovaMarket or Phase 39 work.

## Group 3 initial baseline audit — Phases 35–38 (2026-12-09)

The Group 3 baseline was audited without changing Group 2, NovaMarket, Explore,
worktrees or Phase 39. Scope is Phases 35–38, confirmed by the Group 1 closure
mapping; Phase 39 is Group 4. The matrix has 112 rows: **97 PASS, 13 PARTIAL,
1 BLOCKED, 0 NOT TESTED, 0 FAIL, 1 NOT APPLICABLE**. Verdict: **PASS WITH
LIMITATIONS**.

Two defects were closed. **D-G3-1** (Medium): `FinOpsService` accepted a Phase 35
opportunity reader but never used it. `_linked_context()` now resolves each
linked product's opportunity id and returns read-only
`links.opportunities[]`; a regression was added. **D-G3-2** (Low): the Phase 37
report undercounted `/customer*` routes as 41; the current table has 45 and was
corrected.

Evidence: all seven Group 3 test files pass (**144 tests**); a disposable
real-service Phase 35→36→37→38 flow passes **8/8** checks with temporary state;
route counts are 17/35/45/49; `mypy src` is clean on 563 files; API reference,
compile and diff checks pass. The cross-phase flow uses deterministic evidence
and runner fixtures, not live Explore, email, payment or bank providers. No
commit, push or deploy was made.

Report: `docs/GROUP3_INITIAL_BASELINE_AUDIT_2026-12-09.md`.

## Explore — 5-second deadline and answer quality (uncommitted work tree, 2026-12-06)

The reported Explore failures (roughly 20% correct answers, 3–4 minute
responses) were reproduced and traced to concrete defects rather than to the
synthesis prompt alone. A one-letter article alternative in the search-topic
clipper deleted the rest of any phrase after "of a…" (`capital of Australia`
became `capital`); the direct-evidence gate required the question's grammar
words (`work`) and every part of a multi-part question; the provider stack was
walked sequentially and then selected by priority rather than relevance, so
Bing's generic encyclopedia pages beat the exact trade stories Google News RSS
had already returned; Bing's bot page was parsed as search results; and no
stage shared a request clock, so independent caps (20 s search, 15 s page
reads, 10 s per provider attempt, 25 s model calls) could add up to minutes.

Fixes: one 5 s request deadline with per-stage budgets and cancellation
(`explore/service.py`), a concurrent merged provider race with a 0.6 s grace,
1.8 s per-provider timeouts and 120 s cooldowns for 403/429/503
(`explore/providers.py`), a keyless Google News RSS provider and Wikipedia in
the race, Wikipedia content-search first (`web_search.py`), word-bounded query
clipping plus a two-focus-or-entity gate (`query.py`), bounded model synthesis
with partial-answer labelling and cross-source contradiction detection
(`explainer.py`, `evidence.py`, `source_helpers.py`), and a page-read deadline
(`page_reader.py`). Reports now carry `verification.timings`, `deadline_seconds`,
`deadline_met`, `evidence_sufficient` and `contradictions`.

Verification: live matrix cold p50 2.97 s / p95 3.91 s / max 3.91 s, 9/10
categories sourced; exact Bangladesh–Pakistan query returns six trade sources
with citations and no cricket/history at 3.5–4.0 s; 204 focused tests + 154
subtests pass; `mypy src/novacontrol/explore` clean. Free search surfaces
rate-limit a burst from one IP, which is documented, and the engine abstains
inside the deadline instead of padding. Full record:
`docs/EXPLORE_5S_DEADLINE_AND_QUALITY_REPORT.md`.

## Group 1 — Phases 27–31 audit and remediation (uncommitted work tree, 2026-11-26)

Audited the five phases the repository calls 27 Continual Learning, 28 Multi-Agent
Collaboration, 29 Universal Computer & Device Operator, 30 Persistent Autonomy and
31 Transfer Learning & General-Purpose Skills. The request's assumed titles for 28,
30 and 31 did not match the repository; the recovered map and the absence of a
canonical Phase 27–31 specification are recorded in the group report.

One real integration defect was found and fixed. `src/novacontrol/agents/`
contained no reference to skills at all, so Phase 28's specialists could never
select a Phase 31 skill even though the library, its API and the Phase 30
`skill:<id>` dispatch all worked. `agents/pipeline.py` now exposes a `SKILL_TOOL`
capability behind an optional `SkillProvider`; selection happens in the planner
stage only when the agent has no plan of its own (or the task names a skill), the
step is authorized by the existing `PermissionManager`, executed by the one
`SkillService` (wired in `application.py` through `_PipelineSkillProvider`), and
verified from the library's own verified verdict rather than "the call returned".
An existing plan is never replaced, an unvalidated or incompatible skill is never
selected, and a skill parked for approval is a DENIED step rather than a success.
Eleven regression tests cover those cases, including an application-level test
that runs a real validated `machine_facts` skill through the real pipeline.

Verification: the five phase suites pass (207 baseline, Phase 31 now 42); the
agents/collaboration/operations/computer/continual group passes 181; the phases'
own live harnesses reproduce their documented results on today's tree (Phase 31
32/32, Phase 30 45/45); a new resilience harness adds 14/14 for an unexpected
Win32 dialog, a forced crash between planning and acting, and an unclean
`os._exit(9)`. Agents and skills mypy is clean across 22 files; the API reference
stays in sync at 666 routes. The group is **NOT CLOSED**: hardware and
environment-dependent Phase 29/31 requirements remain, and an OS reboot and a
multi-hour soak were not performed.


### Second pass: live browser transfer, two more defects (2026-11-26)

The browser half of Phase 31 #6 is now live-verified. A local HTTP server on
127.0.0.1 logged every request; the application's own `PlaywrightBrowserRunner`
launched Chromium 156.0.8078.4 twice, the library acquired a browser step from
those two verified navigations, validation followed from that evidence, the real
`verification-agent` selected the skill inside its pipeline, the step parked for
approval, the approved resume drove a third real navigation, and the library
recorded the verdict. **32/32** checks in
`tmp/group1/verify_browser_transfer.py`; every negative path (unvalidated skill,
incompatible environment, missing input, approval-pending scope, unreachable
target, replayed token, interrupted navigation) behaves honestly.

Two defects were found by running it, and fixed:

* an explicitly named skill was ignored by every shipped specialist — the
  library was consulted only when the agent's plan was empty, so the documented
  explicit-selection behaviour did not exist. The planner now consults the
  library first when a task names a skill; a plan nobody asked to replace is
  still kept.
* a refused (approval-pending) skill step was verified as a failure and retried,
  starting a second execution and a second approval checkpoint for one step. A
  refusal is now "refused, not retried".

Three regression tests cover both. The five phase suites are 221 passed (Phase
31 now 45); mypy (agents + skills) and ruff are clean; `git diff --check` is
clean; the API reference is in sync at 666 routes. The environment-dependent rows
(second monitor, resolution change, sleep/resume, multi-hour soak, development
workflow, mid-action crash, OS reboot) remain outstanding and are registered as
DF-1…DF-8 in the group report.


### Third pass: mid-action crash, and the defect it exposed (2026-11-26)

DF-6 was driven through the real operator path (`plan_computer_task` →
single-use token → `execute_computer_task`) against a disposable window that dies
on the first key of a paste. It did not crash, because the operator never
targeted that window: perception picks the first titled window the OS probe
returns, so the objective "type ... into the NovaGroup1MidAction window" was
grounded on the unrelated, live `Realtek Audio Console`, the paste was delivered
while it was in front, and the step was recorded `verified: true`. Only the final
goal verification failed. That is **D12**, unresolved: fixing it is a grounding
policy decision (goal-named window vs foreground-only vs refuse-and-clarify), and
it also blocks the operator-loop variant of DF-6, because repeating it would send
more stray input.

The mid-action crash itself was then verified deterministically on the same
input-delivery code, through the token-gated desktop action path with the target
confirmed in the foreground first: the probe received the paste's `Control_L`,
wrote its marker, exited with code 3, and the action failed with
`VerificationError: ... no window is focused — the paste had nowhere to land.`,
claiming no success and leaving one failed audit entry. 8/8 checks in
`tmp/group1/verify_midaction_controller.py`.

DF-8 (`ComputerOperator` as a skill step kind) was analysed, not implemented: the
capability already exists through `desktop`/`browser` skill steps and the Phase 30
`skill:<id>` dispatch, no canonical Phase 31 brief defines what the step would
mean, and a `COMPUTER` kind would nest the operator loop inside the skill executor
and inherit D12. No source file changed this pass; 221 phase-suite tests still
pass and mypy is clean across agents/skills/computer.

## Phase 39 — Portfolio Manager for Multiple AI-Run Ventures (uncommitted work tree, 2026-11-24)

Added `novacontrol.portfolio` as one portfolio-level package over the existing
Phase 35/36/37 readers, Phase 38 `FinOpsService`, JSON state store, event bus,
audit, memory, knowledge, agent registry, capability runtime and FastAPI/static-
web seams. Multiple portfolios persist in one versioned `portfolio_management`
document. A portfolio stores venture references only (Phase 38 id plus Phase
35/36/37 links); a venture can bind to one portfolio, and no ledger, customer or
product record is copied.

Lifecycle transitions read actual Phase 35 validation, Phase 36 release/readiness,
Phase 37 launch authorization and Phase 38 activity. Consequential transitions
require explicit approval; archived is terminal. Consolidated analytics require
sourced explicit FX rates, keep currency buckets for excluded ventures, use
periods and source timestamps, and never treat a forecast or scenario as an
actual. Evaluation exposes component methods, evidence, confidence and missing
inputs and multiplies the weighted score by coverage, so sparse ventures are
unranked. Risks, allocations, scenarios, recommendations and decisions are
advisory records; approving an allocation changes no Phase 38 budget, and an
approved decision records `applied=false`.

49 authenticated `/portfolio*` method/path pairs bring `docs/API.md` to 666
routes. The Portfolio workspace covers portfolio creation, venture registration,
evaluation, risk, allocation, scenarios, alerts, advice, reports and Phase 38
drill-down. Verification: 28 Phase 39 tests (20 service + 8 HTTP), 284 relevant
regression tests with 1,559 subtests, portfolio mypy clean, JS/API-reference
checks pass, a real loopback workflow passed 19/19 checks, and the browser loaded
three portfolios and a dashboard. No full suite, live financial provider, live
Phase 35/36/37 data, commit or push. Reports:
[PHASE39_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE39_IMPLEMENTATION_AND_VERIFICATION_REPORT.md),
[PHASE39_PORTFOLIO_MANAGER_MULTIPLE_AI_VENTURES.md](PHASE39_PORTFOLIO_MANAGER_MULTIPLE_AI_VENTURES.md)
and [NOVACONTROL_PHASE1_39_COMPLETION_AND_READINESS_REPORT.md](NOVACONTROL_PHASE1_39_COMPLETION_AND_READINESS_REPORT.md).

## Phase 38 — Business Operations & Financial Intelligence (uncommitted work tree, 2026-11-24)

Added `novacontrol.finops` as one operations/accounting package over the existing
JSON state store, event bus, audit, memory, knowledge, agent registry, capability
runtime and FastAPI/static-web seams. A venture owns one durable document with a
reporting currency, chart of accounts, append-only journal, revenue/expense
records, operations, periods, budgets, forecasts, health and reports. No second
ledger, database, orchestrator or NovaMarket data import was added.

Revenue is separated into booked, invoiced, recognized and collected. Only
approved actual expenses post; estimates/commitments/projections stay labelled
and out of actuals, actuals default to unpaid, and payment is a recorded
observation rather than a transfer. Corrections are reversals, closed periods
refuse postings, and statements derive from posted entries. The audit repaired
duplicate postings on revenue advance, invented paid expenses, non-idempotent
refund/payment retries, stale approval flags after a failed post, false health
alerts from missing/stale or unassigned-customer data, absent statement cards,
and incomplete management-report sections.

49 authenticated `/finance*` method/path pairs bring `docs/API.md` to 617
routes. The Finance workspace lists/opens ventures and covers revenue, expenses,
approval/payment, journal/reversal, period close, budgets, forecasts, health and
reports, refreshing structured views after every mutation. Verification: 29
Phase 38 tests, 82 dependency/application/reference/route tests with 722
subtests, 123 web/API tests with 735 subtests; finops mypy clean; JS/compile and
API-reference checks pass; a live loopback workspace created a venture and
recorded recognized revenue. No full suite, live financial provider or live
Phase 35/36/37 records were used, and nothing was committed or pushed.

## Phase 37 — Customer Acquisition, Sales & Support (uncommitted work tree, 2026-11-24)

Added `novacontrol.customer` as one lifecycle package over the existing Phase 36
product detail, `JsonStateStore`, `EventBus`, `AuditLogger`, `MemoryManager`,
`KnowledgeManager`, AgentRegistry, capability runtime and FastAPI/static-web
seams. No second CRM, orchestrator, database or design system was created.

A workspace exists only for a product whose Phase 36 state is
`APPROVED_FOR_LAUNCH` with a true launch approval. Its snapshot reads product
identity/version, description, target segments, approved value proposition,
existing pricing assumptions, documented features, exclusions and release
references. Phase 36 has no approved-marketing-claims field, so none are
inferred. Segments and multiple ICPs keep evidence separate from assumptions;
research retains source, retrieval time, confidence and verification state, and
public research is never called direct validation.

Leads require a permitted source and consent, plus a lawful basis for directory,
import and integration sources. Qualification is deterministic and explainable:
weighted criteria, evidence, missing information, required-evidence gating and a
recommendation. A score is not verified purchase intent; intent needs its own
evidence and verification. Lead, deal and ticket transitions are checked; lost
leads/deals require reasons; deal values are estimates and realized revenue uses
only explicit realized amounts. The sales brief derives fit, research, meeting
prep, discovery questions, objection analysis, a draft proposal, follow-ups,
competitor context and conversation summaries from records, with discounts and
contract terms explicitly unauthorized.

Communication remains drafts with channel consent checked at draft, approval and
send. Customer and lead consent can be updated or withdrawn through dedicated
routes; approval and send re-read the current record so a withdrawal blocks an
older approved draft and a later grant cannot be used without approval or an
enabled narrow policy. Approval needs a named approver and note; a narrow policy
can enable consenting single-recipient sends but never bulk messaging. No provider
is wired by default, so a send is honestly `not_configured` rather than claimed
delivered. Support assistance reads only approved and verified knowledge, cites
sources, reports missing grounding, never claims an action ran, and requires human
review for account, billing, refund, legal, contractual and high/critical-priority
matters. Ticket creation classifies uncategorised requests; a customer message on
a resolved ticket reopens it. Feedback, onboarding with evidence, success/risk
reasons, churn reasons and approved erasure complete the lifecycle. Analytics
return explicit unavailable blocks for missing CAC, revenue, sales-cycle,
satisfaction and adoption data, and refuse to sum mixed currencies.

The acceptance audit repaired consent updates/rechecks, stale launch revocation,
manual qualification bypass, deal linkage, ticket reopening/classification,
erasure cleanup, mixed-currency analytics and the ticket UI controls. Verification:
Phase 37 24 passed (17 service + 7 HTTP); dependency group (Phase 36,
application/lifecycle, API and reference) 101 passed with 583 subtests; API/web/
reference/capability/event/audit/persistence 255 passed with 1,357 subtests;
customer mypy clean; the composition root retains only the pre-existing
`VisionProvider.see(..., structured=True)` error; JS syntax clean; API reference
in sync at 568 routes. No full repository run, live browser click-through, live
research or live communication was performed. No commit, push, deployment or
Phase 38 work. Report: `PHASE37_IMPLEMENTATION_AND_VERIFICATION_REPORT.md`; guide:
`PHASE37_CUSTOMER_ACQUISITION_SALES_SUPPORT.md`.

## Phase 36 — Product Development & Launch Pipeline (uncommitted work tree, 2026-11-24)

Added `novacontrol.product` as one lifecycle package over the existing Phase 35
`BusinessOpportunityService.detail()`, `AgentRegistry`/`AgentTask`,
`JsonStateStore`, `EventBus`, `AuditLogger`, `MemoryManager`, `KnowledgeManager`,
`HardwareMonitor`, runtime capability registry and FastAPI/static-web seams. It
adds no second orchestrator, agent registry, database, microservice or design
system.

Intake accepts only a stored `VALIDATED` opportunity or an operator-approved
`CONDITIONALLY_VALIDATED` one with retained conditions; insufficient, not-viable,
research-needed and unknown states are refused. Each project keeps the
opportunity id, validation report reference/version, sources, conditions and
approval. The PRD is traceable and reports missing information rather than
inventing requirements; it has revision history, human approval and evidence-bound
requirement verification. Planning decomposes implementation and verification
tasks, validates dependency cycles and references, labels estimates as estimates,
and records critical path, milestones, measured hardware and parallelism.
Architecture records components, contracts, data/security/deployment/observability
design and ADRs, with a human approval gate before development.

Development dispatches through the existing registry and refuses to treat an
agent response as completion without verified evidence. Generated files stay in
the path-safe, secret-scanned, non-destructive product workspace. Parallel-safe
tasks run in bounded batches; retry, cancellation, state persistence and restart
recovery are bounded. Quality gates retain real build/test/coverage/failure data;
the built-in runner supports workspace pytest only, while security, dependency,
static and performance evidence must be recorded honestly. Defects resolve only
with passing test evidence; corrective tasks are capped. Release preparation
requires passing gates and a validated build, writes a hashed source bundle and
deployment/rollback/security docs, and requires human approval. Launch readiness
exposes every check, blocker and warning; `APPROVED_FOR_LAUNCH` requires ready
status, approved release, passing gates and named human authorization, and a later
failure invalidates the approval. No deployment, external launch, campaign,
commercial commitment, commit or push is executed.

The application wires project-memory snapshots, approved-PRD knowledge ingestion,
`product.*` events, audit entries, the hardware snapshot and one advisory
`product-pipeline-agent`; the `product` runtime module reports the boundary. There
are 35 authenticated `/product*` routes and a Products workspace covering
portfolio, intake, PRD, architecture, plan/tasks, build/test/QA, defects, release,
readiness and history. `docs/API.md` is in sync at **523 routes**.

Verification on this machine after the acceptance audit: Phase 36 **35 passed**
(29 service + 6 HTTP); focused web/API/reference group **152 passed, 1,254
subtests**; application/Phase 30/34/35/agent neighbours **348 passed, 89
subtests**; product/API mypy clean; API reference in sync; JS syntax and
static-shell IDs checked. The audit repaired 16 defects, including unverified
requirement counting, stale PRD/architecture/plan reuse, launch bypass, artifact
tampering and pre-development task completion. The composition root retains the
pre-existing `VisionProvider.see(..., structured=True)` error.
The deterministic create→build/quality path measured **10.17 ms** with 23,382
bytes of state. Not run: full repository suite, visual browser click-through, live
agent code generation, any deployment. Nothing was committed or pushed.

## Phase 35 — Business Opportunity & Validation Engine (uncommitted work tree, 2026-11-24)

Added `novacontrol.business` as an evidence-first package over the existing
Explore service, KnowledgeManager, JSON state store, EventBus, AuditLogger,
HardwareMonitor and AgentRegistry. The package owns the domain models, financial
arithmetic, feasibility assessment, explainable scoring, market/customer/
competitor analysis, experiment planning, verdict/report generation and the
stateful opportunity service. It adds no second research stack, agent registry or
microservice.

Discovery is deliberately source-backed: an Explore scan returns candidate
signals only, and a record becomes an opportunity only after a sourced brief
states the customer problem and proposed solution. Duplicate discovery is
refused. Measured evidence requires a source and retrieval timestamp; primary
customer evidence must name its supplier; assumptions never count as measured
validation.

Financial scenarios expose their formulas, assumptions, missing inputs and cash
requirements. Feasibility uses supplied judgements plus the live hardware
monitor, with missing dimensions reported unavailable. Scoring exposes weights,
coverage, missing dimensions and disqualifiers. `VALIDATED` requires current
primary customer evidence, current market evidence, a sourced competitor, a
calculated base scenario, complete feasibility and sufficient coverage; stale
sources and assumptions cannot satisfy it. Every lifecycle move is validated and
recorded; validated, not-viable, rejected and archived records are immutable,
while conditional/insufficient records remain open to more evidence.

The process never executes an external action. Experiments are planned with
hypothesis, objective, audience, resources, cost, duration, success/failure
criteria, measurement, approval requirement and expected evidence; approval only
records an operator decision. A read-only `business-validation-agent` is
registered in the existing AgentRegistry, with no authority to validate or
authorize.

Seventeen authenticated routes bring the generated API reference to 488 routes.
The Business workspace adds discovery/filter/detail/evidence/assessment/
experiment/lifecycle controls and distinguishes measured evidence, estimates,
assumptions, stale sources and unavailable information. Phase 35 has 55 passing
tests after an acceptance audit repaired 13 defects (terminal-state guards,
stale/estimate/assumption gates, post-lock rechecks, malformed-value handling,
partial financial-input merging, analysis invalidation/report versions and UI
controls); targeted web/API (152 tests, 1,184 subtests) and
application/Phase 30–34/agent (278 tests, 15 subtests) regressions pass; package
mypy, JS syntax and API-reference checks pass. No commit or push.

## Phase 34 — Trustworthy Self-Management (uncommitted work tree, 2026-11-24)

Added `novacontrol.self_management` as a coordinator over the existing
`DiagnosticManager`, permission layer, audit logger, JSON state store, Phase 30
operations/notifications, Phase 27 learning, Phase 32 memory and Phase 33 model
router. It adds no second health registry or recovery engine.

The roster now answers 34 live components, including a real event-bus publish
round trip, API startup state, static assets, agents, memory index, background
tickers, workflows, computer supervisor and resource governor. Diagnoses label
`confirmed`/`probable`/`possible`/`unknown`, retain evidence, correlate recent
failure events and do not open incidents for optional GPU/NPU readings that a
CPU-only host cannot provide.

Recovery is restricted to registered actions and bounded by timeout, attempts,
cooldown and a window budget; each is permission-checked, approval-gated where
needed, verified by the same live probe and written to the audit trail. Failed
attempts escalate, refusals are audited, and no command is derived from incident
text. Maintenance is confined to the application's temp/cache/log roots and
never deletes protected files; configuration snapshots are validated,
checksummed, versioned and restored through the application's real settings
seams while preserving the previous version.

The acceptance audit then repaired the operational gaps that the first pass
missed: escalated incidents are updated instead of reopened on every pass;
self-healed incidents close without an unnecessary recovery action; recovery
refuses resolved/escalated incidents; policy changes, pause denials, maintenance
denials and configuration refusals/successes are audited; configuration restore
is refused in observe/recommend modes and while paused; autonomy, pause and the
window budget persist across restarts; a component with a current diagnosis is
not closed by a healthy generic probe; the Phase 28 specialist is invoked through
its real `handle_task` protocol; the maintenance configuration callback passes a
mapping (it had been silently disabled); stale-process detection no longer
matches the user's project paths or the live server's parent shells; and
configuration maintenance items are routed to the real restore control instead
of being reported as changed.

Seventeen authenticated routes bring the generated API reference to 471 routes;
the Self-Management panel exposes the real controls and renders each action's
result. Phase 34 tests after the audit: 45 passed; web/API regressions: 152
passed / 1,150 subtests; neighbouring regressions: 228 passed / 15 subtests;
live A–H 8/8. Measurements from the final run: provider detection 42.3 ms /
recovery 9.3 ms, scheduler detection 125.1 ms / recovery 6.8 ms, resource health
36.6 ms, `/status` 62.7 ms, config restore 22.2 ms, maintenance 148.3 ms,
self-diagnosis 40.6 ms, refusal 3.1 ms; total 3.365 s. No commit or push. Report:
[PHASE34_REPORT.md](PHASE34_REPORT.md); guide:
[SELF_MANAGEMENT.md](SELF_MANAGEMENT.md).

## Timeline at a glance

| Commit | Date | Intent |
|---|---|---|
| `580ae07` | 09-10 | Routing explorer, live-verified phone control, auto-synced API docs *(checkpoint)* |
| `d741fe7` | 09-12 | Casual-language research, trending daily topics, answer-quality fixes |
| `0aa499c` | 09-13 | Headline-topic research hijack fixes, natural-phrasing math rows |
| `2df5280` | 09-14 | Routing-ladder demo versioned as a docs/tools teaching snapshot |
| `4b9071b` | 09-16 | Real coding agent, server-side chat history, cross-platform CI fixes |
| `9e12d4e` | 09-16 | Focus-ring browser walk hardening (Copilot-contributed) |
| `e38e8ff` | 09-16 | Hardening delta: deadline loop + Job Object zombie reaping |
| `ef3b24e` | 09-17 | Multi-file project coding agent, zombie fix, perf hardening |
| `ddac7d5` | 09-18 | Windows-only process flags guarded for Linux CI — run #7 fully green |
| `8a91efd` | 09-20 | Question-first research pipeline (planner, ranked evidence, synthesis rewrite) and real system telemetry for the Command Center |
| `b0139c7` | 09-20 | CI fixes: POSIX storage invariant, host-dependent PowerShell routing test, mypy `spent` annotation |
| `a378f26` | 09-20 | mypy checks both platform views (linux + win32); one clean browser relaunch on a stuck CDP port |
| `7b17629` | 09-20 | Local Ollama made actually usable: memory-guarded one-model residency, real vision capability gate, configurable provider timeout |

## 1. Brain intelligence: the scratch engine grew real math coverage

All in `src/novacontrol/brain/scratch.py` with its JS mirror in
`web/static/js/routing-explorer.js` kept in lockstep.

- **Compound worded questions**: "what is 2 cubed plus the square root of 9"
  and "15 percent of 200" evaluate as expressions, not single-op lookups.
- **JEE-style phrasing**: compound arithmetic with exponents, roots, and
  percentages composed in one utterance.
- **Fraction words and large scales**: "half of 10", "one quarter of 8",
  "3 million times 2" — cardinals extended through billion/trillion.
- **Spelled-out add form**: "add five and seven" computes 12 like "add 5 and 7"
  (the `_ADD_FORM` grammar now uses the shared `_OPERAND_SEQ` resolver).
- **Natural phrasings**: "what does 3 times 4 equal", "if x is 5", "double 7",
  plus cross-intent boundary variants ("what is the roadmap for the project",
  "compare the roadmap", "explain the milestones") so the plan gate stopped
  stealing "remember this: ..." store phrasing.
- **Drift protection**: `tests/test_math_parity.py` runs a shared corpus
  through both the Python engine and the JS mirror; `test_math_rules_drift_guard.py`
  pins the rule registry shape. Detection drift between brain and explorer UI
  fails CI instead of surfacing as user confusion.

## 2. Explore: casual language, honest answers, live topics

- **Casual phrasing in, good research out**: the query layer rewrites chatty
  requests ("whats the deal with..." / typo'd topics) into research-grade
  queries instead of punting to chat (`d741fe7`).
- **Headline hijack fix**: research questions that merely *contained* trending
  headline words were being hijacked toward news topics; matching tightened so
  the user's actual question wins (`0aa499c`).
- **Trending topics, never hardcoded**: the Explore panel's example chips are
  served from `GET /explore/trending`, which trims real top-story headlines
  (Google News RSS) into clean topics with hourly rotation — no fixed list
  anywhere in the code.
- **Answer quality**: suggestions route back into the research engine so
  clicking a chip always produces an answer with sources, never a dead end.

## 3. The coding agent (Build tab)

`4b9071b` built the single-file agent; `ef3b24e` extended it to projects.

- **Single-file mode**: model drafts code, the sandbox runs it, real stderr
  feeds back into fix rounds (3-round budget), result card shows the trace.
  Falls back to deterministic scaffolds when no model is configured.
- **Plan The Project (multi-file)**: the model returns a JSON file map
  (2–5 files + entry point); the entry runs in the sandbox and failures drive
  fixes to the affected files with whole-project re-runs.
- **Saved Artifacts workspace**: every file renders with Copy/Save; saved
  artifacts list in a strip and **Run** re-executes any saved file through the
  same sandbox. Routes: `GET /build/artifacts`, `POST /build/run`,
  `POST /build/save`.
- **Security subtleties the tests forced**: path sanitization *drops*
  `../evil.py` rather than renaming it to `evil.py`, and SQL workspaces get an
  explicit runtime check instead of relying on exception order.
  Pinned by 16 tests in `tests/test_build_project.py`.

## 4. Chat: server-side history and provider honesty

- **Cross-browser transcript**: chat history moved from per-browser
  localStorage to the server's gitignored data dir (`chat_transcript.json` via
  JsonStateStore) — every tab, browser, and the CLI render the same thread
  (`4b9071b`).
- **Provider telemetry**: the System panel shows token usage and last-error
  info for the active cloud LLM, using the existing `.pill.error` styling
  (`ef3b24e`-adjacent work in `integrations/llm.py` + `render-panels.js`).
- **Known issue surfaced**: a Vertex-format key (`AQ.…`) pasted into the
  Gemini AI Studio preset 404s on every call. The key-format warning at save
  time and the Test Connection button exist so this fails loudly at
  configuration, not silently at chat time.

## 5. Vision and cloud LLM configuration

- **Real multimodal models**: vision element location can use Ollama or a
  cloud provider (OpenAI-compatible preset + Anthropic Claude with its own
  native `/v1/messages` provider class) instead of OCR-only — configured in
  the Vision panel's model card with Test Connection and Clear
  (`029499f`, `4b9071b`).
- **Ollama model picker**: the brain switch chooses *which* local model, not
  just on/off; the picker probe is what the performance audit later hardened.
- **Explore follows brain mode**: research synthesis uses the same
  scratch/cloud/local mode selection as Chat.

## 6. UI/UX: the premium redesign (functionality locked)

- Dark command-center identity kept; typography, spacing, cards, toasts,
  modals, sidebar grouping, and responsive behavior redesigned as a
  frontend-only layer. Zero backend/API/logic changes — verified by the
  route-contract and UI-contract suites.
- **Accessibility contracts with teeth**: every `:focus-visible` rule must
  declare an outline *and* name a class that exists in the DOM (dead rules
  fail CI); reduced-motion handling stops canvas effects live via
  `matchMedia` change events, not just at load.
- **Responsive nav fix**: at tablet widths the nav pill deck overflowed and
  hid destinations; it now wraps, and the UI audit asserts all 11
  destinations are visible at the breakpoint that used to clip them.

## 7. Cross-platform CI

- `.github/workflows/ci.yml`: Test py3.12 + py3.13 on ubuntu-latest, mypy
  typecheck, and `scripts/generate_api_reference.py --check` so `docs/API.md`
  can never drift from the `ROUTE_CONSUMERS` registry.
- **Dead-code hunts**: AST-driven dead-def/dead-param sweeps over api,
  application, integrations, explore, and desktop packages; findings fixed or
  explicitly justified, tests updated where contracts had actually shifted.
- Linux-only failures (path separators, subprocess quirks, browser
  availability) fixed until the **full suite passes on both Windows and
  Linux**; current green: run #7, 4/4 jobs.

## 8. Performance: measured, not guessed

Lab audit (loopback, warm cache, desktop; ResourceTiming + PerformanceObserver):

| Signal | Before | After |
|---|---|---|
| Document wire size | 34 KB | **7 KB** (gzip) |
| styles.css wire | 83 KB | **17 KB** (−80%) |
| app.js wire | 48 KB | **13 KB** (−74%) |
| `/brain/ollama/models` fetch | 2,025 ms **on the event loop** | ~510 ms, off-loop (`asyncio.to_thread`, 0.5 s timeout) |
| Font files | 12 woff2 | 8 (URL cut to weights CSS uses) |
| Scripts | 10 parser-blocking | `defer` + `preconnect` |

The event-loop freeze was the real defect: a dead Ollama stalled SSE and
every route ~2 s per page load. All fixes trace-backed to that measurement;
no speculative changes.

## 9. Test infrastructure: the Edge zombie saga

Three forensic rounds, each caught by evidence rather than guessed:

1. **Launcher handoff** (`e38e8ff`): Edge's launcher process exits 0 within
   ~0.3 s while the real browser keeps serving CDP. The wait loop now treats
   the **debugging port as the only truth** — launcher exit only accelerates
   failure after a grace window — and a browser that dies fast fails with its
   stderr instead of burning the window.
2. **Zombie reaping** (`ef3b24e`): terminating the launcher pid orphaned the
   whole Edge tree (120 leaked processes observed). Fix: a kill-on-close
   **Job Object** — the Extended-limits struct (the basic class fails with
   error 87), assigned via `CREATE_SUSPENDED` → `OpenProcess` →
   `AssignProcessToJobObject` → thread resume, so children can't escape
   before assignment. Post-run zombie count: **0**.
3. **Linux guards** (`ddac7d5`): the suspended-launch flags ran
   unconditionally, but POSIX `Popen` rejects any nonzero `creationflags`
   with `ValueError` — this is what broke CI run #6 on ubuntu (which has
   Chrome, so the walk executes there; WSL skips honestly without a browser
   binary). All Windows-only process machinery now sits behind
   `sys.platform == "win32"`.

## 10. Phone mode: research and the NovaLink plan

- **Today**: phone control rides adb (USB debugging; wireless after pairing),
  with live-verified actions — open apps, in-app actions (YouTube/Google
  search, texting by saved contact name), file/folder opening (`580ae07`).
- **Researched**: an AccessibilityService companion app needs no USB, no
  Developer Options, no adb — and unlocks the semantic UI tree (element
  names instead of OCR). Frictions documented honestly: Android 13+
  restricted-settings flow, OEM battery killers, dual-use API stigma.
  Full sketch: `docs/PHONE_COMPANION_APP.md`. Architecture fits the existing
  `PhoneCommandRunner` Protocol — the companion app is a third runner, not a
  rewrite. **Not implemented yet; plan only.**

## 11. Local Ollama: detection was never the problem, usability was

Wiring a newly pulled local model (`qwen3:8b`) into the project surfaced this:
every layer *reported* the model as the active brain, and not one completion
had ever succeeded. Three independent defects, each invisible from the outside.

**The timeout rejected requests the machine could serve.** `_default_transport`
hardcoded a 30s socket timeout. On this CPU-only box a one-line answer takes
20–60s, so `/ask` burned 90s (two timeouts plus the shaping call) and returned
`Model provider failed: TimeoutError` — while the payload still reported
`provider: "ollama"`, and the provider's own usage counter stayed at 0
requests. The timeout is now `NOVACONTROL_LLM_TIMEOUT` (default 600s); a dead
socket still fails immediately, so the ceiling costs nothing on cloud.

**"Not Echo" was treated as evidence of eyes.** `has_vision_model` and the
runner-side locate gate both accepted any non-Echo provider, so a text-only
chat brain was reported as a vision model. The protocol fails loudly here —
Ollama answers HTTP 400 when `qwen3:8b` is handed an image — but `/vision/status`
claimed vision was available, and a guided click would have used coordinates a
blind model invented. The gate is now `provider_supports_vision`: local models
are checked against Ollama's own `/api/show` capability metadata (`qwen3:8b` →
`completion/tools/thinking`, no `vision`; `qwen3-vl:4b` → includes `vision`),
cloud presets against the registered vision-capable list, and the Echo fallback
refused. Name prefixes remain only as the fallback when metadata is unavailable,
and the prefix list now knows the `qwen3-vl` line.

**Residency is now measured, not accidental.** A chat brain and a vision brain
cannot both be held in RAM here: 5.9 GB + 3.3 GB against a desktop that already
holds ~8.7 GB, with 1.4 GB already swapped at the time of measurement.
`ollama_memory_plan()` measures free memory (reusing the telemetry layer's
platform reads, so "free memory" has one definition in the codebase), reads
resident sizes from `/api/ps`, sizes the incoming model from `/api/tags`, and
returns what must be unloaded — with a 512 MB headroom so "fits" means "fits
and stays usable". Two reasons to evict are deliberately separate: exclusivity
is policy (`NOVACONTROL_OLLAMA_UNLOAD_ON_SWITCH`, default on) and memory forces
an eviction even when the policy is off. Unmeasurable values are `None` — never
a confident "fits" — and an unreachable server evicts nothing.

Two smaller fixes rode along. The chat auto-pick now skips vision models: the
VL model is listed *first* on this instance, and the old auto-pick would have
reassigned the chat brain to it. And keep-alive is applied through the native
`/api/generate`, because `/v1/chat/completions` accepts the field and silently
ignores it — verified against a live server, where the model stayed resident.

Measured after the fixes, on the machine that motivated them: `/ask` returns a
real model answer (3 successful calls, 1725 tokens, no error);
`locate_element("Settings")` lands at a real `llm_vision` point inside the
target button; and the resident roster holds exactly one model across
chat↔vision switches (`['qwen3:8b']` → `['qwen3-vl:4b']` → `['qwen3:8b']`).

The work also exposed two test-isolation gaps: the vision-wiring test read the
developer's real `data/` dir (so merely configuring a vision model broke it),
and the local-model picker test assumed no Ollama was running. Both now hold on
any machine.

## 12. Making local vision fast and honest

The vision layer worked but was slow and brittle in three specific ways, each
found by driving it against the live local model rather than by reading it.

**The image was sent at full resolution.** Every screenshot pixel becomes image
tokens the model must process, and on a CPU-only box that token count is most of
the wall clock. Captures are now downscaled to a longest edge of 1280 px
(`NOVACONTROL_VISION_MAX_IMAGE_SIDE`, `0` disables) and re-encoded losslessly so
UI text stays legible. Coordinates are unaffected by construction: the model
answers on a 0–1000 grid and the answer is mapped onto the **original**
dimensions, read before encoding. Verified: a 1920×1080 probe reached the model
as 768×432 under a 768 budget, and a `{"x": 500, "y": 500}` answer still
returned the original-resolution point.

**Answers were parsed for exactly one shape.** The old parser required
`{"found": true, "x": int, "y": int}` with real numbers, and read *any* other
text through the coarse-region vocabulary — so a model answering in prose
("the top of the window shows nothing") had the word "top" turned into a click
on the top edge of the screen. Answers are now classified as `found` /
`absent` / `unparseable`, stringified numbers and `center`/`cx` pairs and
bounding boxes are all accepted (a box is clicked at its centre), and the region
vocabulary applies only to a bare short phrase. Only an `unparseable` reply
gets one stricter re-ask — a model that already said `{"found": false}` has
answered, and a second call would cost another slow inference to hear it again.

**Nothing capped the reply, and this model never stops thinking.** Requests had
no output budget at all, so a local model generated until the socket timeout.
`qwen3-vl:4b` (4.4B Q4_K_M, 100% CPU) turned that into minutes of nothing:

| request | result |
|---|---|
| no output cap | never returned — killed at 170 s |
| `max_tokens: 80` | 13.7 s, `finish_reason=length`, **empty content**, 332 chars of reasoning |
| `max_tokens: 600` | 109.8 s, all 600 tokens consumed as reasoning, **empty content** |
| `think: false` (native `/api/chat`, and OpenAI-compatible) | ignored — the model's template cannot disable thinking |
| `/no_think` in the prompt | ignored — same 32-token reasoning-only reply |

So the fix is not to persuade the model but to bound it. A locate request now
carries a small budget (`NOVACONTROL_VISION_MAX_TOKENS`, default 256), which
turns a multi-minute stall into a fast explicit failure that falls back to OCR;
the provider records *why* a reply stopped (`answer_was_truncated`, plus
`last_error` naming the exhausted budget) and the locate layer skips the re-ask
when that is the reason — the problem is the model, not the answer's format.
Local completions generally carry a ceiling too
(`NOVACONTROL_OLLAMA_MAX_TOKENS`, default 1024), applied only when the provider
talks to the local Ollama: cloud servers already cap their replies, and a local
ceiling would silently shorten long answers from gpt-4o and friends.

The honest conclusion for this hardware, recorded in the README and
`docs/VISION.md`: prefer a **non-reasoning** vision model (`qwen2.5vl:3b`,
`llava`, `moondream`). On this box the `qwen3-vl` build cannot stop thinking, so
its budget goes to reasoning and the OCR/landmark fallback is what actually
clicks the element — the layer now says so quickly and honestly instead of
stalling for minutes.

## 13. Hybrid NLU: understanding before the model

**The problem.** Every request went to a large local model first. That made a
one-word command cost 20–110s on this CPU-only box, made the answer
non-deterministic where it did not need to be, and spent a 5.5 GB model on
questions the machine could already answer from its own telemetry. The fix was
not a better prompt — it was to put a **lightweight understanding layer in front
of the model** and let the model be the last resort.

**The extension point already existed.** `novacontrol/intelligence/` was the one
place raw language was interpreted (normalization, rule registry, intent
taxonomy, context resolution, semantic fallback). Nothing was rebuilt: the
hybrid layers were added *inside* it, and every subsystem — brain, planner,
desktop runner, phone mode, Explore — keeps consuming the same single
`GlobalInputIntelligence` entry point.

```
normalize → rules → fuzzy (typos) → learned phrasings → context
    → exemplar similarity (TF-IDF) → language model (only if still unresolved)
```

**New in the layer.** A 62-intent taxonomy with a `StructuredIntent` contract
(`goal`, `entities`, `actions`, `confidence`, `requires_llm/vision/web/tools/
confirmation`, `source`, `reasoning_level`, `latency_ms`, and the route
decision with its reason); a pure-Python **TF-IDF + character-ngram** matcher
over 200 exemplar phrasings (no new dependency, no embeddings required);
**modular entity readers** (application, file, folder, project, url/website,
query, level, text, numbers); a strict Pydantic `UserIntent` at the
model/JSON boundary; centralised, **configurable thresholds** (env + config)
with an explicit `fast / verify / llm / vision / clarify` route; the
`ModelManager` lifecycle abstraction over the Ollama primitives; and per-layer
latency telemetry surfaced in Chat and `GET /intelligence`.

**Measured** (deterministic path, no provider attached, 27 phrasings):
mean **0.98 ms**, median **0.15 ms**, p95 **1.44 ms**, worst case 13.9 ms — the
worst case being the *multi-step* request, which is still ~1000× cheaper than
asking a model about it.

**Three defects found by driving the layer rather than reading it**, all of the
same family — a plausible reading that is confidently wrong:

| Input | Was | Now |
|---|---|---|
| `read notes.txt`, `open notes.txt` | *nothing* / an application called "notes.txt" | `read_file` with `file: notes.txt` |
| `find my NovaControl project` | clarify (0.00 confidence) | `find_file` with `project: novacontrol` |
| `where is my NovaControl folder` | clarify — hijacked as a bare "the folder" reference | `find_file`, `folder: novacontrol` |
| `Open VS Code, find my NovaControl project and run the tests.` | 2 of 3 clauses, route `clarify` | 3 planned steps, 0 unresolved, no model |

The root cause of the last two was a reference heuristic that fired on *any*
short phrase ending in a kind word (`file`, `folder`, `site`). It now fires only
when nothing before that word names a target, so "open that file" still resolves
from context while a folder the user just named is read by name. Content files
gained a rule that must precede `open_application` (a text file has no launcher),
and content files, named folders and projects each gained their own rule or
reader rather than a branch inside the engine.

**The remaining cost was outside the layer.** Installing it exposed a defect
*after* understanding: the result was also handed to a model to be re-worded.
`open chrome` was understood in **1.4 ms** and still took **86.1 s**, because the
desktop plan already carried its own finished sentence (`Planned: Open chrome`)
and the shaping step asked the local model to paraphrase it. Every non-status
route paid that tax — the chat handler's answer was even summarized a *second*
time on the way out. A result that already reads as a sentence (a chat answer, a
research report, a measured reading, a planned step list) is now returned
verbatim, and the model words only results that arrive with no sentence of their
own (a bare plan or project record), where the local wording would be generic.
Same request: **86.1 s → 2.2 s**, with the same model still configured. Four
tests pin it by counting provider calls, so a finished result that reaches the
model again fails the suite.

**Understood is not the same as executable.** Nineteen intents the rules resolve
— the file operations (`find_file`, `read_file`, `list_files`, `write_file`, …),
the device controls (`volume_control`, `brightness_control`, `media_control`) and
the code family — have no executor wired, so they fall through to the legacy
handlers exactly as before. That is safe (nothing dispatches a capability the
dispatcher does not know) but it means the reported understanding can name a
capability this build cannot serve, so the gap is written down in a drift guard:
every intent the rules can produce must be either routed or listed as
not-yet-dispatchable, and a stale exemption fails the suite.

**Validation at the tip of this work**: **1014 passed / 12 skipped**, mypy clean
on both the linux and win32 views, `docs/API.md` in sync. The regression that
mattered was caught the same way as before — by running the whole suite, not the
new tests.

## 14. Phase 2: making the lightweight layer production-ready

Phase 1 proved a request could be understood without a model. Phase 2 was about
making that understanding *reliable, inspectable and cheap enough to trust* —
and about the one thing Phase 1's verification had left broken.

**The fallback was returning nothing, and we knew why.** The Phase 1 audit ran
the real slow-path request through the real provider and got **143 s, then 115 s,
and zero characters of answer** — the model spent its entire reply budget
thinking. The fix was to match the endpoint to the capability rather than trying
to flag a workaround: `/v1/chat/completions` *ignores* `think: false` (OpenAI's
shape has no place for it), but Ollama's own `/api/chat` honours it. Structured
local calls now take that path. Measured on this CPU-only machine with the
project's real understanding prompt: **118.2 s returning nothing → 13.4 s
returning valid JSON**, which parsed into `recall` with `project: NovaControl`.
Chat is deliberately left on the compatible surface — it wants prose, and a
model's reasoning costs latency it does not need to pay.

**Everything else in the phase was about not guessing.** A normalization
pipeline collapses politeness, contractions, spelling variants and product
aliases (*"hey, can you bring up Google Chrome for me?"* and *"please launch
chrome"* reach the same reading) while proving it never eats an entity —
`open report-final.pdf` still yields `file: report-final.pdf`, hyphen and dot
intact. Confidence stopped being a similarity score wearing a label and became a
sum: match strength, entity completeness against the catalog's declared
requirements, how close the runner-up came, whether a reference was resolved,
and what the request needs next. Ambiguity *lowers* a reading and a missing
entity lowers it without zeroing it, which is what makes *"open chrome"* land at
0.90 and *"open it"* at 0.74 without a special case for either.

**A table, not three modules.** Intent definitions moved into one declarative
catalog: description, examples drawn from the exemplar corpus, required and
optional entities, tools, handler, confirmation, web, vision, confidence floor,
execution category. Adding an intent is now a table entry, and two modules
cannot silently disagree about what an intent means. The catalog also made an
uncomfortable question answerable — *which* intents actually dispatch — which is
how the nineteen unrouted ones became a written-down gap instead of a surprise.

**Complexity, counted rather than measured in words.** `SIMPLE` / `MODERATE` /
`COMPLEX` is decided from actions, dependencies between them, unresolved
references, ambiguity and reasoning words. "Open Chrome" is local; "Open Chrome
and search YouTube for Python tutorials" needs the planner; "Find the project I
was working on yesterday, inspect the latest changes, run the tests, identify
failures and explain what to fix" is the one case that reaches the model because
of its *shape* rather than its confidence.

**One test I had to correct rather than satisfy.** A new guard asserted that
every intent's confidence floor sits below its own rule's reading — the point
being that a deterministic match should never be silently demoted off the fast
path. It failed on eight intents. Investigating showed the guard was wrong, not
the catalog: its lookup took the *last* rule for an intent instead of the
*strongest* (which is what the registry derives from), and the remaining seven
cases were floors declared **deliberately** on actions that close, delete, spend
or type, where paying for a second look is the whole point. The test now asserts
the honest invariant — a floor above the rule's reading must be one of those
deliberate cases, enumerated so a new accidental floor fails and silently
removing a deliberate one fails too.

**Measured, not estimated.** Phase 2 adds the timing breakdown a local model
reports about its own work — weights load, time to first token, decode rate,
true inference total — converted from Ollama's nanoseconds and recorded per
escalated request. A cloud provider reports none of that, and now *says* it
reported none: the aggregate is empty rather than a row of fabricated zeroes.

**What the measurements actually say.** Deterministic understanding across the
fast-path phrasings and their paraphrases (`Open Chrome.`, `Close Spotify.`,
`Take a screenshot.`, `Open VS Code.`, `Turn volume to 50%`, `launch`/`start`/
`bring up chrome`, `hey, can you open chrome for me?`, `check my memory`, `how
much RAM am I using?`, `what programs are using my memory?`): **0.13–0.41 ms**,
median 0.26 ms, every one on `fast_path` with no model — against a target of
sub-100 ms. End-to-end through the real application, including the live
`system_monitor` read and the response shaping: **137 ms** for *"What's my RAM
usage?"* ("You're currently using 12.9 GB of 15.4 GB RAM (83.8%).") and **100 ms**
for *"What's my battery percentage?"* — both returned as finished sentences with
no model call.

**One measurement deliberately not taken.** Re-running the live Qwen3 fallback
would mean loading an 8B model against **2.7 GiB** of free memory on a 16 GB
machine — enough to make the whole desktop thrash for minutes. No model was
resident (`/api/ps` empty), so there was nothing to unload and nothing safe to
load, and the decision was left to the user rather than taken at the machine's
expense. The verified numbers from the fix above stand.

**Validation at the tip of this work**: **1097 passed / 12 skipped**, mypy clean
on both the linux and win32 views, `docs/API.md` in sync, the full suite run
rather than the new tests alone.

## 15. Phase 1's own bugs, and the embedding layer Phase 1 asked for

An audit against the original specification — run the spec's own examples
rather than re-reading the code — turned up two defects in behaviour shipped in
section 13, one requirement that had been met only in prose, and one honest
refusal.

**A hand-built reading skipped the step that describes it.** *"Open Chrome and
search YouTube for the latest AI news"* is detected as ONE browser task before
the clause splitter can turn it into an app launch plus a stray search. But the
composite path assembled its `StructuredIntent` directly and returned it, so it
never passed through the post-processing that derives each reading's requirement
flags from the catalog. It reported **`requires_web=False` for a web task** — the
planner and the approval layer would have judged it by a different description
of the same work than the catalog gives. Both the sync and async paths now
post-process every reading, and its goal is rebuilt from the parts read
(`verb + site + query`) instead of reporting the dangling *"for the latest ai
news"* a greedy split left behind.

**A project was being launched as a program.** *"Open my NovaControl project"*
matched the generic *"open ___"* rule, which read the whole phrase as an
application called *novacontrol project*. A project is named in prose, never by
extension, so it now has its own rule and reads as `project: novacontrol`; the
entity is mirrored to `folder` because a project IS a folder and that is what
the capability opens. The companion fix was on the other side of the same
coin: adding a *project* rule immediately broke *"show me that project"* into a
project named *"show me that"* — a kind word preceded only by neutral words is a
**reference**, so `project` joined the reference table and resolves from context
(or asks) instead of inventing a name.

**The same mistake was one layer down, and only end-to-end checking found it.**
The NLU reading was right and the plan was still wrong: `plan_desktop_command`
re-parses the raw request in the desktop controller, so with the intent and its
`folder` entity resolved correctly, the planner still produced
`open_application` targeting *"my novacontrol project"* — a program that does
not exist. Unit tests could not see it (the NLU layer was correct); running the
spec's own example through the HTTP API could. The controller now has a project
pattern next to its other prose-folder patterns, with a lookahead so the bare
*"open my project"* stays a reference rather than a folder named *my*. The
request now plans `Open folder novacontrol`, resolved on disk like any other
spoken folder name.

**Six specification names had no machine-readable equivalent.** The taxonomy's
docstring mapped `launch_website → navigate`, `create_file → write_file`,
`execute_command → run_command`, `screenshot → take_screenshot`, `explain →
answer_question` and `unknown → clarify`, but prose is not a mapping a caller can
use. They are now an exported `INTENT_ALIASES` table plus `resolve_intent()`,
which resolves either vocabulary and returns `None` for a name this system does
not have. A second intent per synonym would have routed twice to one handler; an
alias is the same name spelled differently, so it resolves.

**The embedding layer Phase 1 asked for did not exist**, and the honest question
was whether it *could* be built without a model. It can, and the interesting
part of the work was deciding what it is allowed to decide. The default vector
space is deterministic and dependency-free: content-word, bigram and character
n-gram features, hashed with blake2b (not `hash()`, which is salted per process)
and weighted by inverse document frequency. Two findings shaped it, both from
running a leave-one-out benchmark over the whole exemplar corpus rather than
trusting intuition:

- **Function words were dominating the vectors.** With them in, *"how much ram
do i have"* matched **battery_status** above memory_status — *"how much … do i
have left"* is almost entirely function words. Dropping them raised precision at
the acting threshold from 23% to 62% on the same sweep.
- **A raw similarity is not a decision.** *"Show me the florb"* scores 0.61
against *"show me the documents folder"* because it shares that phrase's shape,
and sits within 0.04 of a different intent. Trusting similarity would have let
nonsense select a tool — and worse, inside a multi-clause request it would have
silently *resolved* the unresolvable clause, deleting the "I did not understand
this part" signal the multi-step path depends on (a pre-existing test caught
exactly that within minutes of the layer being wired in). The gate is therefore
on the **calibrated** confidence after the multi-signal arithmetic: measured
precision is 41% at 0.50, 48% at 0.55, **62% at 0.60 (8% of phrases)**, 67% at
0.70, 80% at 0.80, and the default floor is the knee. That default is a config
value, and the number describes the local hashing space — a deployment with a
real embedding backend should lower it against its own measurement.

One arithmetic bug was worth the whole exercise. An embedding similarity was
being passed through the **lexical** slot of the confidence blend, which weights
it at 35% — so a genuine paraphrase calibrated to ~0.22 and nonsense to ~0.16,
i.e. the layer could never act and the two were nearly indistinguishable. An
embedding match is not a hint *about* a deterministic match; it IS the evidence,
so it now enters at full weight in its own signal (and a rule, when present,
still carries a 65/35 blend — a feel-alike never overrules a real match).

What the layer deliberately does **not** do: it is not taught as a learned
variation (turning a similarity into a deterministic rule is a stronger claim
than the evidence supports), it never reports itself as the language model (its
source is `embedding`; `semantic` in this system means the model), and it is not
consulted at all when the request is a bare reference or names a technical
token. Per-layer costs (`rules`, `lexical`, `semantic`, `model`) now travel with
each reading under `layer_ms`, so a slow request can be attributed to a step
instead of to the pipeline.

**Two existing tests had to be corrected rather than satisfied**, and both were
wrong in instructive ways. My new invariant *"no catalog floor exceeds its
rule's own confidence"* failed on eight intents — because the guard took the
*last* matching rule instead of the *strongest* (which is what the registry
derives from), and because the remaining cases are floors declared
**deliberately** on actions that close, delete, spend or type. The guard now
asserts the honest invariant with those cases enumerated, so a new accidental
floor still fails. And `test_lexical_matching_can_be_disabled` asserted that
turning off TF-IDF makes an exemplar-only phrasing unreadable — true until the
embedding index read the same corpus. It now switches off *both* corpus-based
layers and asserts the intermediate state explicitly: with TF-IDF off the
embedding still reads a near-exact exemplar, which is exactly what an exact
match should earn.

**Measured, at the tip of this work** (Windows, CPU-only):

| | |
|---|---|
| Embedding index build (200 exemplar phrases) | **~14 ms**, once, lazily |
| Embedding query, uncached / cached | **0.9–1.5 ms** / **0.02–0.05 ms** |
| Leave-one-out precision at the default floor | **62%** at 8% coverage (TF-IDF layer: 27% at its gate) |
| Fast-path understanding | **0.2–4 ms**, no model |
| `"open my NovaControl project"` | end-to-end **108–127 ms**: `open_folder`, `project: novacontrol`, plan `Open folder novacontrol`, no model |
| `"open chrome and search youtube for X"` | `browser_action`, `requires_web=True`, goal rebuilt |

**Validation at the tip of this work**: **1134 passed / 12 skipped**, mypy
clean on both the linux and win32 views, `docs/API.md` in sync, `ruff` clean on
the new modules and test files (the repo's pre-existing lint findings are
untouched, and one import-sorting finding was removed rather than added). One pre-existing timing test
(`test_telemetry.py::test_polling_is_cheap`, a 1.0 s budget for ten polls)
measured 1.12 s under a loaded full-suite run and passes in isolation and on the
next full run — load-sensitive, not caused by these changes, but it is a budget
worth loosening.

## 16. Phase 2, verified against its own specification

Phase 2 was implemented and then reported as done. This section is what came of
re-deriving all eighteen of its requirements from the code rather than from the
report, running the spec's own example sentences through the live engine, and
fixing everything that disagreed. Six real defects fell out — five of them
silent, none of them caught by the suite that shipped with the work.

**What held up under checking.** The normalization pipeline collapses
politeness, contractions, synonyms and product aliases without eating a
filename (`"open report-final.pdf"` keeps `report-final.pdf`). The catalog
carries every field the spec names (description, examples, required and
optional entities, tools, confirmation, web, vision, confidence floor,
execution category). The lexical matcher returns the agreed contract —
`candidate_intent`, `score`, `matched_examples`. Thirteen entity readers cover
the spec's thirteen types. Confidence combines all six factors the spec lists.
Strict validation does repair → stricter retry → controlled failure, and never
lets a malformed reply reach tool execution. Fast-path understanding measured
0.13–0.41 ms across the spec's seven example commands with no model call; the
provider records load, first-token, decode and true inference timings; vision
is schema-only with no VLM added, as item 12 requires; no additional model was
installed (item 13); the spec's A–I case list is a test class; the UI readout
shows Mode/NLU/Intent/Confidence/LLM/Latency; and an ununderstood request still
falls through to the legacy brain path (item 17).

**The defect that mattered most: a continuation was answered as a GPU reading.**
*"Continue from where I stopped"* reached the embedding layer, whose nearest
exemplar was `gpu_status` at **0.566 raw**, calibrating to **0.63** — over the
0.60 floor — so a request to resume work was routed as hardware telemetry and
would have been carried out. The floor was not the bug: a raw similarity has no
way to know the phrase names no target at all. The fix is a shape test, not a
threshold (`is_continuation`, narrow on purpose): a *bare* continuation is
declined by the embedding layer and resolved from memory by the context
resolver — replaying the last understanding — or, when nothing is remembered,
left to the model and then to one precise question. The narrowness is the
design: *"continue the project I was working on yesterday"* names something and
still flows through the pipeline as the spec's COMPLEX example.

**The learning loop was teaching phrases that must never become rules.**
*"Do the same thing"* was taught against a file read — and because the learned
layer runs *before* the context resolver, it then replayed that read after an
unrelated browser task (`-> read_file`, expected `browser_action`). One measured
scenario, two requests apart. Nothing is taught now for a phrase carrying a
resolved reference, a bare reference, or a bare continuation; ordinary phrasings
still teach, which a companion test pins down so the guard cannot quietly widen
into "teach nothing".

**A composite reading counted as one action.** *"Open Chrome and search YouTube
for Python tutorials"* — the spec's own MODERATE example — was assessed
`simple` with `needs_planner=False`, because the composite path called
`_finalize` without its step count while every other multi-step path passed one.
The reading already knew its actions (`open_application`, `navigate`,
`search`); nothing asked. It is now `moderate` / `needs_planner=True`, and
*"Open Chrome."* stays `simple`.

**The vision requirement was lost exactly when it mattered.**
*"Describe the image on screen"* has both a vision subject and a vision verb,
but it resolves to nothing the lightweight layers can act on, so it took the
clarification path — which routes *without* deriving requirements. Result:
`requires_vision=False`, route `clarify`. The request was answerable by
*looking*, and the system asked a text question instead. Requirements are now
derived before routing on that path too: `requires_vision=True`, route
`vision`, `reasoning_level=vision` — and the clarification record carries the
route it was routed to, so the aggregate no longer files a vision request under
"question" without saying where it actually went.

**Item 15's success/failure was not recorded anywhere.** The record carried
request id, timestamp, normalized text, intent, confidence, method, model use,
model latency, tool and total latency — and stopped at "was it understood".
Worse, the request id was minted separately from the intent's own id, so nothing
*upstream* could report an outcome against it. The id is now derived from the
intent (`req-<id[:12]>`), travels to the client in the NLU payload, and
`record_outcome()` annotates the same sample after the handler runs — success or
failure, with the exception's type, re-raised unchanged. An outcome nobody
reported stays absent rather than counting as a success.

**Deliberately left alone.** A fast-path reading whose target came from memory
(*"open it"* after opening VS Code) still reports `source="fast_path"` while its
`references` tuple and the routing reason record the context resolution and its
confidence is capped at 0.74. The label describes where the *intent* came from —
the fast path — and the evidence for the target travels beside it, so changing
it would edit a contract nothing is currently misled by.

**Measured after the fixes** (Windows, CPU-only, `NOVACONTROL_NLU_ALLOW_LLM=false`):

| | |
|---|---|
| `"continue from where I stopped"`, no memory | one precise question, no invented intent |
| same, after `"read report.pdf"` | `read_file`, `contextual`, **0.70** |
| `"do the same thing"` after a read, then after a browser task | `read_file` → **`browser_action`** (was `read_file` both times) |
| `"Open Chrome and search YouTube for Python tutorials."` | **moderate**, `needs_planner=True` (was `simple`) |
| `"describe the image on screen"` | `requires_vision=True`, route **vision** (was `False` / clarify) |
| record id vs intent id | identical (`req-<id[:12]>`), outcome recorded against it |

**Validation at the tip of this work**: **1148 passed / 12 skipped**, 14 tests
added for these fixes; mypy clean on both the linux and win32 views; `docs/API.md`
in sync; `ruff` clean on every new module and test file. The repo's ~1.3k
pre-existing lint findings are unchanged (one import-sorting finding removed
earlier in this work, none added here).

**Still true, and worth repeating:** the confidence thresholds are the spec's
defaults rather than values tuned against a corpus of real requests; the
embedding floor is measured against the *local* hashing vector space and must be
re-measured for a real embedding backend; and one honest ambiguity remains —
with no context at all, the single word *"resume"* reads as `media_control` via
the exemplar matcher (a legitimate media command) rather than asking. With any
context present it resumes the remembered task instead.

## 17. Phases 3–7: deciding, planning, selecting, looking, loading

Five layers landed on top of the understanding stack. The rule each one was
built to obey: **it can refuse the next step, and it cannot grant itself one.**

**Phase 3 — the Decision Engine** (`decision/`: models, routing, providers,
engine). A new package between Context/Memory and everything that executes,
answering *what should NovaControl do with this?* It resolves a route
(`direct_tool`, `system_tools`, `local_capability`, `planner`, `agent`,
`local_llm`, `cloud`, `vision`, `chat`, `clarify`), the capability, the model,
the actions and the requirement flags, with a stable `reason_code` (callers
branch on the why, never on prose) and a templated sentence for humans. It
executes nothing and holds no conversation state — the same intent plus the same
environment gives the same decision, which is what makes the fast path testable.

The cheapest-first hierarchy is the whole point: an image request goes to vision
**before** clarification (asking a better question cannot answer a question about
a picture), a system reading is measured rather than modelled, and a model is
reached only when the lightweight layers already declined, the complexity
assessment asked for one, or part of the request was never read at all.

`INTENT_HANDLERS` moved out of the application into `decision/routing.py`,
because "this intent is carried out by that subsystem" **is** a decision rather
than application policy; `NovaControlApplication._GIL_ROUTES` remains as a view
of it, so existing callers keep working against one source of truth.

**Jev as an optional provider, not a dependency.** `build_decision_provider()`
maps configuration onto a provider and returns `None` for the local one — which
is every default install. The external provider is constructed only when an
endpoint *and* consent are configured, posts a **redacted** summary (intent,
action, flags, complexity, environment: no raw or normalized text, no entities,
no history), and every field of the reply is validated against the local
vocabularies. Three rules survived review: an unknown route is **refused**
rather than mapped; the handler is always resolved locally, so a remote service
can suggest a route but never name an executor; and caution is monotone —
`_validate` ORs the intent's own `requires_confirmation` with the provider's
answer, because a provider that could clear it would be holding authorization.
A declining provider is not a failure: it answers locally and reports
`provider_fallback`, while a *switched-off* provider is simply the answer and
reports nothing (otherwise a default install would look like it was recovering
on every request).

**Phase 5 — intelligent tool selection** (`tools/selection.py`). "Which tool
would this reach?" was a single lookup. It is now `ToolSelector`, a pure
function that assembles candidates from three surfaces that can disagree — the
catalog's declared tools in preference order, the capability's executor, and the
live tool registry — and scores them on declared order, registration,
**entity completeness** and risk. Measured on the shipped taxonomy:

```
"Open Chrome."                  desktop_controller  declared 1.00  no confirm
"What's my RAM usage?"          system_monitor      declared 1.00  no confirm
"Delete the file report.pdf"    file_manager        executor 0.75  CONFIRM
"Find my NovaControl project…"  file_manager        executor 0.45  missing: file
```

Two design calls are load-bearing. A missing required entity *multiplies* the
score (0.6) rather than disqualifying the tool, because an incomplete step is
exactly what the approval prompt is for. And a registered tool is offered as a
candidate only when its schema **says** it serves the intent or the catalog
already names it — a registered-but-unrelated name is ignored, because guessing
from a name is how a selector starts running the wrong thing. The selector
executes nothing; `requires_confirmation` can only be raised by it, never
cleared. The engine names the tool on every decision (including one an external
provider produced) and records `tool_source`, `tool_confidence`, `tool_reason`
and the candidate list.

**Phase 4 — the decision reaches the planner.** The planning handler and the
agent loop now receive `request.context["decision"]` beside the structured
intent, and `/plan` payloads carry both the decision and a rebuilt selection, so
a plan path can say which tool a step would reach without re-reading the
sentence. A reading the handler cannot reconstruct yields an **empty** selection
rather than a guessed one.

**Phase 6 — the vision pipeline answers the question asked** (and the text model
is still never handed an image). `understand_screen(source, question=…)` puts the
user's words first and keeps the checklist, because answering "why isn't the
button working" needs the visible error text too. `describe_screen(question=…)`
threads it end to end. What counts as a question is decided before capture: the
NLU goal when present, the raw text otherwise, and nothing for a bare *"look at
the screen"* — where the words are the instruction rather than a question about
the picture. And the honesty rule held: with no vision model wired, the window
probe now returns `question_answered: false` with the reason, instead of a
window-title list presented as an answer to a question about pixels.

**Phase 7 — model + hardware lifecycle.** The `ModelManager` surface
(`is_loaded`, `get_active_model`, `get_available_memory`, `get_model_status`,
`load_model`, `unload_model`, `unload_all`, `ensure_exclusive`) is exposed as
`GET /models/status`, `POST /models/load`, `POST /models/unload`, backed by the
application's own `model_status`/`load_model`/`unload_model`. Exclusivity is the
default on this 16 GB box, the plan carries the measured figures it was decided
from, unmeasurable memory reports `None` rather than zero, and no NPU
acceleration path is claimed that was not measured.

**Verification pass over Phase 3.** The decision engine was then re-checked
against the four examples its own spec names, measured on this box with the
local-model switch off, and three real defects surfaced — each one now fixed
with a test that would have caught it:

- *The second metric was dropped.* *"Check my RAM and CPU"* routed correctly to
  `system_tools` / `system_monitoring`, but the reading carried only
  `memory_status`, so half the question went unanswered. A status reading is now
  expanded by the NLU layer into every metric it named (`_expand_status_metrics`,
  whitelisted against the metric vocabulary before anything is read) and the
  application answers one templated sentence per metric. Measured: *"check my
  RAM and CPU"* → `['memory_status', 'cpu_status']`, 159.8 ms; the single-metric
  *"what's my RAM usage?"* is unchanged at 74.5 ms.
- *Work was answered with a question.* The spec's *"Find my NovaControl project,
  inspect the latest changes and fix the failing tests"* came back as `clarify`:
  the NLU layer asks for confirmation when it cannot confirm a catalogue reading,
  and the decision layer deferred to that. A request that names work — needs a
  model, needs a planner, or has unresolved entities — is now never answered with
  a question; it escalates. Measured: `local_llm`, `requires_planning=True`,
  `qwen3:8b`; with no model configured, the same route with an honest "no model
  is configured" note; *"open it"* still clarifies, because that genuinely is
  ambiguous.
- *A broken context layer cost routing.* The decision engine's context snapshot
  is now defensive — a raising or absent resolver means no context, not a failed
  decision — and context is reported as an input (`context_available`,
  `context_resolved`) without copying its contents into the decision.

**Validation at this point**: full suite **1280 passed / 12 skipped** (1621
subtests, Windows); mypy clean on both the linux and win32 views (199 modules);
`docs/API.md` in sync; ruff clean on every file this work added, with the
pre-existing findings in the touched files unchanged (212 findings in the
modified files, before and after). Four new suites:
`tests/test_decision_engine.py` (62), `tests/test_tool_selection.py` (32),
`tests/test_vision_pipeline.py` (16) and `tests/test_model_lifecycle.py` (22).

## 18. Where things stand

- **Scale**: 52.2k Python source across **217 modules**, 26.8k lines of tests
  across 90 files, 4.7k web UI, remainder markdown/scripts/config.
- **Validation at the tip**: full suite **1574 passed / 12 skipped** (1661
  subtests, Windows); mypy clean on both the linux and win32 views (217 modules);
  `docs/API.md` in sync. CI last went green on `efb309f`, which carries
  everything through section 16; the commit of section 17–20 has not been
  confirmed green from here (the Actions API rate-limited the check).
- **History**: the vision work of section 12 is committed as `8a203e6`, the
  hybrid NLU layer of section 13 as `d44e0a3`, and the log entry covering both as
  `4dc67c2`; the Phase 2 work of sections 14–16 went green in CI as `efb309f`.
  The five layers of section 17 (decision engine, tool selection, planning
  bridge, vision question, model lifecycle), the Phase 4 planner of section 19
  and the Phase 5 tool layer of section 20 — with the `decision/` package they
  live in — land as one commit on `main`, the first state in which the layers
  below the understanding stack are tracked rather than only working-tree.
- **Open threads**: the five layers of section 17, the Phase 4 planner and the
  Phase 5 tool layer reach CI for the first time with that commit; the plan compiler's clause recognition is a
  deterministic pattern set, so a goal phrased outside it lands on a reasoning
  step rather than a wrong action (deliberate, and the reason a real model is
  still the escalation path); the desktop step runner reaches the machine
  through the approval-gated tool executor, and no desktop tool is registered on
  a default install, so a plan that opens an application currently reports
  "nothing can carry this out" rather than opening it — the honest wiring gap,
  not a silent success;
  the Phase 6 vision pipeline has no API route of its own (the manager is
  reached through the request path and `POST /ask`'s optional `image`,
  `/vision/describe` and `/vision/click` remain the panel's endpoints), and its
  provider is resolved at boot and hot-swappable through `set_provider` but has
  not been measured against a real VLM on this box — the local vision model here
  is reasoning-only, so the model branch of the pipeline is proven against fake
  and failing providers rather than against a VL build that answers;
  the tool selector's confidence numbers are earned from declared order,
  registration and entity completeness rather than from measured task outcomes
  (the telemetry now records the selection, so that calibration is possible);
  the Jev provider has an HTTP round-trip test against a local server but no
  live service has ever answered it; the vision question is delivered to the
  model but has not been measured end to end on this box, because the local
  vision model is reasoning-only (see below); the embedding layer's floor (0.60)
  is measured against the *local*
  hashing vector space, so a deployment configuring a real embedding backend
  should re-measure and lower it; nineteen
  taxonomy intents (file operations, device controls, the code family) are
  understood but have no executor wired — see the drift guard in
  `tests/test_nlu_engine.py`; the live Qwen3 fallback has not been re-measured
  since the endpoint fix, because loading 8B against 2.7 GiB free on this box
  would thrash the desktop; the confidence thresholds are still the spec's
  defaults rather than values tuned against a real corpus of requests; stored
  Gemini key is still the Vertex-format one (Settings
  → Test Connection with an `AIza…` key fixes Chat/Coding/Explore in one
  step); local answers take 20–110s on this CPU-only box — the timeout now
  lets them finish, but streaming would make them feel far faster; the local
  vision model on this machine is reasoning-only and should be swapped for a
  non-reasoning VL build; NovaLink M1 (companion transport) is designed and
  ready to build when scheduled.

## 19. Phase 4: the planner, the agent loop, and what verification means

The decision layer answers *what should we do with this request*. Phase 4 is the
layer after it: given that answer and the goal, what are the actual STEPS, in
what order, with which tool, and — the part every automation system eventually
skips — how will each result be CHECKED.

**The plan is a graph, and the spec's example is the test.** *"Open VS Code,
open my NovaControl project, run the tests and tell me what failed"* is not four
steps, because the sentence contains prerequisites nobody said out loud. The
compiler emits exactly the seven the specification names — locate project, open
VS Code, open project, execute tests, collect output, analyse failures,
summarise result — each naming an action, a tool or capability, parameters,
dependencies, an expected result, a verification and a status. `StepEffect`
(READ_ONLY / LOCAL_WRITE / DESTRUCTIVE / EXTERNAL / SYSTEM) is what makes the
safety rules enforceable rather than aspirational: it decides whether a step may
run in parallel, whether its result must be verified, and whether it may ever be
retried. The model REFUSES to let a non-read-only step declare itself
parallel-safe, so "run this concurrently" cannot be opted into by an action that
changes something.

**Execution walks waves.** Everything whose dependencies are satisfied becomes
ready together, and runs concurrently only when every step in the wave is
read-only and none names the same explicit resource. The tool-name rule was the
first attempt and was wrong: one read-only tool (the system monitor) legitimately
serves CPU, RAM and GPU readings at once, while two steps about the same file are
not independent even if both only read it — so the guard is about the thing being
touched. A step that changes something waits for the previous such step (a write
must not overtake a write), a failure blocks everything downstream, and a plan
walked with no executor bound reports `executed: false` rather than a completed
workflow nobody performed.

**Verification is the difference between "it returned" and "it worked".** A step
is COMPLETED only after its check PASSED; a step that ran and could not be
checked is UNVERIFIED, which is neither a failure nor a success, and those steps
are listed in `unverified_steps` and carried into the final answer instead of
being rounded up. Checks read evidence — a file, an artifact, an exit code, the
captured output, an observed change, a named callable — and return INCONCLUSIVE
when they genuinely cannot tell. `EXIT_CODE` learned three readings of `expect`:
an int (a build must exit 0), a collection (a suite may exit 0 or 1), and `None` —
"any code" — because for *"run the tests and tell me what failed"* a non-zero exit
IS the result while still needing to be captured for the analysis.

**Recovery is a decision with a reason, not a hope.** `RecoveryAdvisor`
classifies the failure from its own message and picks RETRY, MODIFY_PARAMETERS,
ESCALATE or STOP. Destructive and external actions are never retried
automatically (a delete that half-succeeded, run again, deletes something else),
a refusal is never retried (only a person can change it), a missing prerequisite
escalates to the model rather than looping, and a rejected parameter set is
REPAIRED rather than repeated — the repair is only applied when it cannot change
meaning (a quoted number becomes a number; an argument the tool explicitly
rejected is dropped; a missing required value is never invented). Retry limits
are configurable, and `RetryPolicy` refuses to be built above a ceiling, so an
unbounded loop is unrepresentable rather than merely unlikely. The repair path
uses the retry BUDGET rather than the "is this kind worth repeating" set, since a
corrected attempt is not the same attempt again.

**The agent loop owns the sequence, and cannot skip the last two phases.**
UNDERSTAND → DECIDE → PLAN → EXECUTE → OBSERVE → VERIFY → CONTINUE/RETRY/
ESCALATE → FINAL RESPONSE, on a bounded cycle count (`max_cycles`). A decision
that says "ask first" ends the run before anything is planned; a step that needs
confirmation runs only when the caller approved that step id — with no approval
channel wired it is DENIED rather than attempted, and a tool refusal is a DENIAL
rather than a failure. Retrying is possible only because a `replan` callable was
given, which is why the loop cannot spin: it needs help to continue. Every phase
is one of the application's own methods (the same decision engine, the same
compiler, the same executor), so the loop has no opinion about tools or models
and the whole thing runs end to end in a test on five fake callables.

**Wiring.** `NovaControlApplication` builds one `PlanCompiler` (tool lookup into
the intent catalogue) and one `WorkflowExecutor` whose step handler is the only
route from a plan to the machine: deterministic actions by name (metric readings,
locate, collect, analyse, summarise) and everything else through the
approval-gated `ToolExecutor`. `POST /plan` returns the compiled plan and its
state; `POST /plan/run` runs the goal through the agent loop with an explicit
`approved` list of step ids and returns the phase trace, the plan, the workflow
and the unverified steps. A named check (`metric_read`: did the reading report a
value, or say why it could not measure one?) makes a read-only plan genuinely
verified rather than merely unchecked.

**Verified against its own requirements, and four defects fixed.** Re-running the
specification's cases against the finished layer found four things, each one now
pinned by a test:

  * **A plan could contain two steps with ONE id.** An id is a slug of a title,
    so a sentence that repeats a clause produces the same id twice — and two
    steps with one id are one step as far as execution is concerned: one outcome
    overwrites the other, and the plan can report COMPLETED while a step it
    listed was never accounted for. `Plan` now refuses to be built with repeated
    ids; a test proves the compiler cannot trip the guard (`"open chrome and
    open chrome"` compiles to `open-application`, `open-application-2`).
  * **A step whose dependency is not in the plan at all was reported as "a
    dependency failed"** — sending the reader to look for a failure that never
    happened. A blocked step now separates the two cases and NAMES the missing
    dependency (`FailureKind.MISSING_DEPENDENCY`), because a dangling dependency
    is a defect in the plan, not a runtime failure.
  * **A plan with nothing failed in it could still report `failed`**, with the
    summary "a step failed". A plan whose steps were never attempted — a dangling
    dependency, or a dependency cycle — is reported as BLOCKED, and the sentence
    says what did not happen (*"The plan did not run: Collect was not attempted:
    it depends on a step that is not in this plan"*) instead of inventing a
    failure. A real failure still reports FAILED, with the failing step
    `failed`, its dependent `blocked`, and the reason named.
  * **The plan layer's loop bounds were constants in the wiring**: two attempts
    per step and two agent-loop cycles, changeable only by editing the
    application. They are configuration now — `planning.max_cycles`,
    `planning.max_step_attempts`, `NOVACONTROL_PLANNING_MAX_CYCLES`,
    `NOVACONTROL_PLANNING_MAX_STEP_ATTEMPTS`, plus a `planning:` section in
    `configs/default.yaml` — read once at construction and handed to the
    compiler, the executor AND the agent loop, because a limit only some paths
    honour is not a limit. Unusable input keeps the default and a value above the
    plan layer's own ceiling is clamped rather than obeyed (a ceiling that can be
    configured away is not a ceiling), with a test pinning the two ceilings to
    each other so they cannot drift.

**Validation**: full suite **1347 passed / 12 skipped** (1628 subtests,
Windows, 5:02); mypy clean on both the linux and win32 views (203 modules);
`docs/API.md` regenerated and in sync (66 routes, the new one declared in
`ApiSurface` *and* in the route-consumer table, which is what the parity tests
enforce); `tests/test_planner_phase4.py` adds **63 tests** covering
the specification's plan step for step, clause recognition, derived dependencies
and parallel groups, concurrent readings, a shared resource refusing
concurrency, writes serialised, blocked dependents, bounded retries (including a
destructive step never retried), every verification method and the
inconclusive-is-not-a-pass rule, parameter repair, the classification table,
denial-without-a-channel, a permission error read as a denial, the agent loop's
phase order, clarification executing nothing, escalation, the cycle bound, and
the application's own planning path end to end, and the configured loop bounds.
`tests/test_config.py` covers the same bounds from the config side (mapping,
environment, clamping, unusable input). Ruff reports **no new findings** in any
file this work touched (the two E501s in `planning/engine.py` are pre-existing
and left alone).

## 20. Phase 5: finding the right tool, and the four rules after it

Phase 4 taught the system to plan with tools. Phase 5 is about the question the
plan silently assumed someone had already answered: *which* tool, out of
seventeen, and how does anything know?

**Every tool is described, once, by everything that knows it.** A tool was a
name, a schema and a callable — enough to run one and not enough to search for
one. Worse, three surfaces each knew a different part of the truth and nothing
joined them: the intent catalogue knew which tool carries out each intent (and
the phrases a person actually says), the capability registry knew the executor
and the risk, and the runtime registry knew what was really registered with
which permission scopes. `tools/metadata.py` adds the missing half —
description, category, capabilities, input and output schema, risk, permissions,
examples, tags, and a caching contract — and `tools/catalog.py` builds ONE
catalogue of seventeen tools from the four sources (declarations included), with
two rules that keep it honest: risk becomes the HIGHEST any source claims, and
`registered` is true only when a callable exists. A capability this build can
dispatch but has not wired up is reported as exactly that rather than hidden or
pretended ready — the same honesty the planner's tool errors already had.

**Discovery replaces a list with an answer.** Handing a model every tool
definition is not just expensive, it is *worse* than expensive: the names
(`system_monitor`, `explore_service`) say almost nothing about what a user
meant, so a model given seventeen of them picks by name recognition.
`tools/discovery.py` ranks the catalogue against the request with the lightweight
machinery the NLU layer already had — no new dependency, embedding support still
optional (a caller with a model passes it as the embedder):

  * **lexical**: the query's content words, weighted by the SQUARE of their
    rarity in the tool corpus, scored as the fraction of the query's meaning a
    tool covers;
  * **semantic**: cosine over hashed word/bigram/character-ngram features, the
    same deterministic offline vector space `intelligence/semantic.py` uses.

Both numbers are reported on every match, so a surprising ranking can be
explained rather than argued about. Measured on the shipped corpus
(`Which programs are consuming most of my memory?` → `system_monitor` **0.73**,
`what is chewing up my ram` → `system_monitor` **0.70** (the paraphrase case the
semantic half exists for), `send a text to alex` → `phone_controller` **0.77**,
`research the brics summit` → `explore_service` **0.77**, `what is 15% of 240` →
`scratch_brain` **0.75**, `take a screenshot and tell me what button is broken` →
`vision_pipeline` **0.45**). The model escalation is shown this shortlist only.

**Four defects the tests found, in the order they appeared:**

  * **Plain IDF ranked the browser above the system monitor** for *"what is
    chewing up my ram"*: the term `up` happens to appear in more tool documents
    than `ram` does, and a linear weight could not say which of the two the
    request was ABOUT. Squaring the rarity fixed the ranking (0.70 vs 0.22) —
    the same reasoning that makes inverse-document-frequency work at all, pushed
    further where the corpus is small and the vocabulary narrow.
  * **The floor was too permissive at 0.18**, which returned *"book me a flight
    to mars"* (0.23 — a browser can search, it cannot book) and *"write a poem
    about the sea"* (0.19, from a tag that happened to overlap) as candidates.
    Calibrated to 0.25, where every request the system can genuinely serve sits
    (0.45+) and those two do not — because *"no tool fits this"* is a real
    answer, and it is what stops a planner reaching for something unrelated just
    to have one.
  * **The normalizer's line cap was not a size cap.** Capping the NUMBER of
    lines retained assumed lines are short; a single 9000-character blob on one
    line (minified output, one-line JSON) left the "bounded" result at **18 kB**.
    `max_line_chars` bounds each retained line, and `truncated` now reports the
    cut even when the line count was fine.
  * **A Python traceback's most informative line was invisible**, and the
    summary it fell back to was the oldest line of the output. `\berror\b` does
    not match `ValueError` or `AssertionError` — there is no word boundary
    inside the name — so the pattern missed exactly what a traceback is for;
    and for a failure with no matched line, the summary was the FIRST line of
    the retained tail (*"line one"* for a three-line failure) rather than the
    last thing the command said. Both fixed, and a command that *succeeded* no
    longer gets an invented error summary from its final output line.

**A call is validated, its result bounded, and its answer reused only when that
is safe.** The pipeline is `ToolCall → schema validation → permission validation
→ cache → execution → normalization → (cache store)`, and the strictness is the
point: an **undeclared argument is refused** rather than passed to the
implementation, `{"command": ""}` is refused because it runs nothing and reports
success, a type name no schema can satisfy fails when the schema is CONSTRUCTED,
and every problem is reported at once. Caching is opt-in per tool *and per
operation*: only a tool may declare its result reusable (`cache_ttl_s`), no
metadata means no caching, `volatile_values` names the readings that change
between calls (a cached CPU percentage is a lie nobody can see, so
`cache_refusal` says why it was measured instead of remembered), failures,
denials and empty results are never stored, and the cache is bounded with LRU
eviction. Normalization maps a ten-thousand-line test run to an exit code, a
one-line summary, the relevant lines and a `lines`/`truncated` count — counting
what it dropped — while leaving a small result exactly as it was.

**Wiring.** `NovaControlApplication` builds the catalogue (intents +
capabilities + registry), the retriever, the cache and a normalizing executor
once, exposes `discover_tools()` / `discovered_tools()` / `tools_status()` (the
last is folded into `status()`), and passes the discovered shortlist into the
model escalation prompt. Nothing new became reachable by accident: discovery
names tools, the executor still runs them, and the approval layer is untouched —
a cached result is only returned for a call that passed the same checks as
before.

**Verified against its requirements, and seven more defects fixed.** Re-reading
the layer against the specification clause by clause found things the first pass
had left nominal:

  * **Both schemas were empty on all seventeen tools.** The specification lists
    an input and an output schema as metadata; the fields existed and carried
    nothing, so a model was offered a tool with no call shape and no idea what
    came back. Input schemas are now DERIVED from the required and optional
    entities the intent catalogue already records for the intents a tool carries
    out (`desktop_controller` expects `application` because `open_application`
    requires one); output schemas are declared contracts, and `system_monitor`'s
    — metric, value, unit, summary — is what the metric path really returns.
  * **The pipeline had no live path.** Validation, caching and normalization
    were each tested in isolation and never exercised by the running system,
    because the runtime registry was empty on a default install. Three read-only
    tools are now registered for real — `machine_facts`, `capabilities` and
    `installed_applications`, backed by the readers this application already owns
    — which makes the stages reachable and makes the specification's own caching
    examples (OS information, hardware information, installed applications,
    system capabilities) actual work. All four named operations are therefore
    covered, and each of the three tools answers from the machine itself —
    `installed_applications` reads the same index `open <app>` resolves against,
    so what it lists can actually be launched. The catalogue now describes the
    **twenty** tools this build ships, every one of them with both schemas.
  * **The first version of `machine_facts` failed on its first call**, with
    `TypeError: 'HardwareTelemetry' object is not callable`: `_hardware_status`
    is a property (the reader is created once so CPU deltas have a baseline),
    and calling it would have built a second reader with no baseline. The
    integration test that runs the tool through the app's executor is what
    caught it.
  * **The cacheable tool was returning live numbers.** `machine_facts` reported
    free disk space and uptime while declaring a ten-minute cache lifetime — a
    cached answer that would be wrong the moment it was reused, and the exact
    failure the specification warns about. It now returns stable facts only
    (capacity, not free space; no uptime), and a test asserts the cached payload
    carries none of `disk_free_bytes`, `uptime_seconds`, `used_bytes` or
    `percent`. Live readings stay with `system_monitor`, which declares them
    volatile.
  * **A request made only of function words matched nothing.** *"What can you
    do?"* has no content words, so both the lexical and the semantic layer saw
    an empty query and every tool scored zero — including the `capabilities`
    tool whose own declared example IS that phrase. When there is nothing to
    weigh, the query is now compared directly against the phrases each tool
    declares (character-trigram overlap), so it lands at 0.67 while *"can you
    help me?"* still returns no tool at all.
  * **A tool whose arguments only the capability registry knew had no call shape
    at all.** `file_manager` executes five file capabilities, each requiring a
    `file`, but the hand-written intent entries for `find_file`, `delete_file`
    and the rest record a required entity and name **no tool** — so the
    intent-first derivation found nothing to derive from and the tool that edits
    files was offered with zero arguments. The same defect as the empty schemas,
    surviving in the one corner the first fix did not reach. An input schema is
    now derived from BOTH surfaces the catalogue already merges: the intents a
    tool carries out and the capabilities it executes. `file_manager` expects a
    `file` (with an optional `folder` for a move), `desktop_controller` gains the
    `level` a volume or brightness change needs, and an invariant test fails
    wherever a capability requires an argument the tool does not offer.
  * **A docstring was duplicated.** `_registry_contributions` carried its
    docstring twice; the second copy was a dead string statement left behind by
    an edit, describing a rule it did not enforce. Removed — and the rule it
    stated is now pinned by a test instead: a registry contribution is neutral
    on `read_only`, so registering a tool can never make a read-only tool look
    like a write.

  One design fault surfaced with them: the registry contribution set
  `read_only=False` as its "unknown" default, and because the merge ANDs that
  claim, a declared read-only tool looked like a write and could never be
  cached. Contributions are now neutral on that field — caching still needs a
  declared `cache_ttl_s`, which no contribution can supply, so nothing became
  cacheable by accident.

  **Two empty fields are meaningful, and are now pinned as invariants.**
  `capabilities` is empty exactly for tools that are no registered capability's
  executor (the introspection tools), and `permissions` is empty for tools that
  touch nothing the approval layer gates; a test fails if either emptiness
  appears where the registry says otherwise.

**Validation**: full suite **1433 passed / 12 skipped** (1628 subtests,
Windows, 3:24); mypy clean on both the linux and win32 views (**209 modules**,
six new); `docs/API.md` in sync (no new routes — the layer is reachable through
the application and `status()`, and a route would need the `ApiSurface` +
route-consumer declarations the parity tests enforce). Two new suites,
`tests/test_tool_discovery.py` (50) and `tests/test_tool_pipeline.py` (36),
covering the metadata surface, catalogue assembly from every source (including a
capability whose risk must win and a registry tool that must be marked
available), the specification's discovery example, paraphrase, filters, the
floor, determinism and result caching, strict validation, normalization limits,
and the cache's four refusals. Ruff is clean on every file this work added.

## 21. Phase 6: vision as its own capability

Phase 6 of the specification series that begins with the decision engine in
section 17 — the series whose Phase 3 is the decision engine, Phase 4 the
planner and Phase 5 tool selection — asks for vision to stop being a mode of the
text model. (This is not the older roadmap's "Phase 6: Planning", which is
documented in [PHASES.md](PHASES.md) and [PLANNING.md](PLANNING.md).) The
specification's architecture is `screenshot → VisionManager → VisionProvider →
structured VisionResult → planner`, and the four named types exist with those
names — but the part worth recording is the two defects the *specification*
caught in the code that already looked finished, because both were cases where
the pipeline was described in a docstring and not actually on the path.

**The manager was built, wired, tested — and not in the pipeline.** `VisionManager`,
`VisionProvider`, the OCR engine and the structured result all existed, the
application constructed the manager and resolved its provider from
configuration, `status()` reported it, and `tests/test_vision_manager.py` drove
it end to end with a fake provider. What no test covered was the question the
architecture diagram actually asks: *does a vision request go through it?* It
did not. `_handle_vision` still called the older `VisionController.describe_screen`,
which understands a screen with its own separate path — so the Phase 6 manager
was a second opinion beside the real one, and every claim about "OCR first, the
model only when needed" was true of a layer nothing reached. The fix is small
and the reason it matters is not: the capture step was extracted from
`describe_screen` as `capture_screen` (one approval-gated screenshot, not two
implementations), and `_handle_vision` now captures through it and hands the
file to the manager, so the handler returns the structured result rather than a
prose summary. The seam each test stubbed moved with it: a pre-existing test
that stubbed `describe_screen` is now stubbed at `capture_screen`, because that
is the boundary that is actually on the path.

**A model that was consulted and failed was recorded as never consulted.** When
the provider raised, `_from_text` built the result with a literal
`escalated=False` and `answer_source="ocr"`. Both are wrong in the same
direction: the model *was* asked and could not answer, so the result credited
the OCR reader with an answer nobody produced and hid that the model had been
tried at all. `escalated` now means "a vision model was consulted" — which is
what a caller needs in order to decide whether retrying is worth anything — and
`answer_source` says who actually answered (`none` when nobody did). A live
probe found this: a locate question against a configured-but-unusable provider
returned `escalated: false`, which read as "we never needed the model" when the
truth was "the model was needed and failed".

**Three smaller honesty fixes, each surfaced by a test or a live probe.** The
question `"what does this screenshot say?"` was not recognised as a text
question (the pattern required *"the"*), so it escalated to a model for a task
OCR answers for free. `TypeError: …` was not treated as a failure line, because
`error` inside a class name has no word boundary — so the canonical screenshot a
person actually asks about ("what is this error?") could be classified from its
filename rather than from its content; exception-class names
(`\w+(?:Error|Exception)`) are now recognised as failure lines. And the last one
is the kind this log keeps finding: `"read the text in this screenshot"`
returned `answered: true` beside `confidence: 0.0`. The confidence came from
question coverage, but the words of a *request* are not claims about the image,
so a perfect extraction scored zero. An extraction that produced text is now a
complete answer to that request (1.0); anything else is still scored by how much
of the question the text really covers, and an unanswered question is still 0.0.

**What the pipeline does now, verified live.** Routing matches the
specification's four examples exactly — *"What is this error?"*, *"Where is the
login button?"* and *"Read the text in this screenshot."* all carry
`requires_vision: true` and route to `vision`, while *"Open Chrome."* does not
route to vision at all. Against a real source, *"what is this error?"* is
answered from the text with `image_type: error_screenshot`, the error lines
extracted, `answer_source: ocr`, `escalated: false` — no model call. The same
source with *"where is the login button?"* takes the LOCATE path, escalates, and
returns `answered: false` with the provider's own reason rather than a
description that reads like an answer. A structured result then travels beside
the plan (`payload["vision"]`), which is the "structured result → planner"
arrow made real: a follow-up is compiled against the error lines and elements
rather than against prose.

**Computer use is designed and not enabled.** `vision/proposals.py` holds the
eighth-step pipeline as data (`COMPUTER_USE_PIPELINE`), and
`VisionActionProposal` carries `requires_approval = True` as a constant rather
than a field — a component that can approve its own action is the one thing this
layer must never be. `propose_click` returns `None` when nothing seen matches the
target *or* when the match carries no geometry, because a click built on an
unlocatable guess is exactly what must not happen; there is deliberately no
function that clicks, and the caller takes the proposal to the existing
approval gate. Nothing in this section executes a desktop action.

**Validation**: full suite **1493 passed / 12 skipped** (1636 subtests, Windows,
3:48); mypy clean on both the linux and win32 views (**213 modules**, four new);
`docs/API.md` in sync (no new routes — the pipeline is reachable through the
application, and a route would need the `ApiSurface` + route-consumer
declarations the parity tests enforce). `tests/test_vision_manager.py` now has
60 tests and `tests/test_vision_pipeline.py` 16, covering the provider boundary
(a text-only provider is refused rather than trusted), the OCR engine chain,
structuring, the OCR-first decision in every branch (text question, coverage
question, locate, escalation, refusal, provider failure), the task read from the
question, the documented result shape, provider hot-swap, routing, config
resolution, and the application's own manager. Ruff is clean on every file this
work touched (`desktop/vision.py`'s three pre-existing long lines are untouched).

## 22. Phase 6 verified against its own specification

The specification was re-read clause by clause against the code, and the layer
that passed its own test suite still had five things to fix — three of them the
same shape as the defect section 21 found: a capability that exists, is
documented, is even unit-tested, and has **nothing on the live path** exercising
it.

**The `has_image` trigger had no caller anywhere in the codebase.** The
specification's first routing trigger is *"an image is attached"*, and the
understanding layer has supported exactly that since before this phase:
`understand(raw, has_image=True)` calls `_apply_image_requirement`, which widens
the requirement, re-derives the route from the widened requirement, and can only
ever ADD vision. A repo-wide search found the parameter declared on three public
methods and passed by **nobody** — the one caller of `understand_async` in the
application passed text alone. So the rule held only for callers that did not
exist, and an attached picture could not need eyes however it was phrased. It is
now wired end to end: `handle_request(text, image=...)`, an optional `image`
field on `POST /ask`, `has_image` supplied to the understanding layer, and the
vision handler reading **that** image instead of capturing the desktop — because
a screenshot would answer about the wrong pixels when the user attached the one
they meant. A picture that cannot be read refuses with the reader's own reason
rather than describing anything.

**A locate question always paid for a model, even when the answer was in the
text.** The specification's OCR-vs-VLM rule is *"can the task be solved from the
extracted text? yes → use the OCR result"*, and the pipeline applied it to
understanding and text questions but hard-wired it OFF for `LOCATE` — with a
comment asserting that text cannot tell you where something is drawn. That is
true of *text* and false of *OCR*: OCR words carry their own coordinates, so a
label the reader placed IS the answer. The comment was describing a plain text
extraction, not the engine the pipeline actually runs. `_locate_from_words()` now
answers from the reader's geometry when the label's own content words (control
nouns like "button" dropped, longest first) appear as placed words, and escalates
otherwise — a match with no geometry is no match, because answering from it would
return the origin as a click target. Confidence is what finding a word is worth
(0.5), the same figure the element list quotes, so the two can never disagree.

**A model's "not found" answer was reported as half-confident, and its summary
was raw JSON.** `{"found": false}` produced `confidence: 0.5` beside an empty
region list — a middle figure next to no located element reads as though one had
been found, and `answered: true` (correct: the model looked and said it was not
there) then carried the contract's own JSON as the sentence a person reads. The
locate contract's object is a wire format, not prose: three cases now build a
real sentence (*"Login is visible at (500, 250) on a 0-1000 grid."*, *"No logout
button is visible in the image."*, *"The element was reported as visible, but no
position was given."*), a "not visible" answer is `0.0`, and a model that answers
without a figure of its own quotes one named placeholder with
`confidence_basis: "none"` instead of a number nobody measured. The code also
contradicted its own comment there ("or nothing" beside a hard-coded 0.5), which
is now one function with the rule written once.

**A refusal claimed the image had not been read while returning its text.** With
no vision model wired, an image whose text WAS extracted produced the reason
*"the image was not read"* — sending the caller a contradiction next to a
non-empty `detected_text`. What did not happen is the PICTURE being looked at, so
that is what it now says: *"no vision model is wired, so the pixels were not
looked at."*

**The honest bit was buried.** `answered` — the field that says whether anything
actually answered the question — existed only inside `VisionResult.metadata` (as
`question_answered`) instead of also riding at the top of the response payload,
so the refusal case was the one a client had to dig for. It is now reported
beside the structured result.

**Verified clauses and the numbers.** Routing matches all four of the
specification's examples with the task each picks — *"What is this error?"* →
`requires_vision: true`, `vision`, `UNDERSTAND`; *"Where is the login button?"* →
`vision`, `LOCATE`; *"Read the text in this screenshot."* → `vision`, `OCR`;
*"Open Chrome."* → no vision, `direct_tool` — and *"Open Chrome."* **with an
image attached** now needs eyes too. The pipeline is unchanged in what it
guarantees: OCR first (`answer_source: ocr`, `escalated: false`, no model call
for an error question against a real source), the model only when the text cannot
answer, a structured result with no hidden reasoning, a provider that is a
configuration-chosen plug, and computer use that stops at a proposal nothing
executes.

**Validation**: full suite **1503 passed / 12 skipped** (1642 subtests, Windows,
3:47); mypy clean on both the linux and win32 views (**213 modules**);
`docs/API.md` regenerated and in sync (the `/ask` description now names the
optional `image`, which is a one-line change to the generated reference);
`tests/test_vision_manager.py` is now 70 tests and `tests/test_vision_pipeline.py`
16, covering the attached-image path at the application level (the pipeline reads
the attachment, the desktop is not captured, the requirement is the fact rather
than the wording), the OCR-locate decision in both directions (a placed label
answers and never calls the provider; an unplaced or absent one escalates), the
contract's sentences, the confidence rules, and that `vision.provider: none`
refuses a vision model on the live path rather than only in the config file.
Ruff is clean on every file this pass touched.

## 23. Phase 7: which model, and is there room for it

The phase exists because NovaControl must not assume one model handles
everything, and must not decide which one to use by recognising a NAME. What
shipped is a decision layer between "what does this request need?" and "what can
this machine hold right now?" — `models/profiles.py` (capability registry),
`models/hardware.py` (hardware monitor), `models/manager.py` (selection, loading,
lifecycle, telemetry), wired into the application and reachable through
`GET /intelligence` and `GET /models`.

`qwen3:8b` appears in exactly one place in this codebase: the declaration table,
as DATA. Selection is a set comparison against declared capabilities, and the
runtime's own `/api/show` report is applied LAST and directionally — it ADDS a
capability it confirms (an undeclared VLM pulled five minutes ago becomes
selectable for a screenshot, which is how the dev box's `qwen3-vl:4b` reached the
vision pipeline without one line of configuration), REMOVES one it can express
and does not list (a text-only build named `llava` is not trusted with an image),
and leaves the declaration alone when it says nothing (`coding` and
`structured_output` are never removed by silence, because no runtime here has a
word for them). A model that is not installed cannot be selected at all, because
the pool is what the runtime offers.

Loading is the specification's six steps, with the fit judged **twice**: whether
the model can live alongside what is resident (if yes, nothing is unloaded —
eviction is not a condition of loading, and a reload costs seconds), and whether
it can live there once the models that MAY be unloaded are gone. A model an
active task is using is never evicted and is not counted as room either; a
resident model whose size the runtime did not report frees nothing. Step 6 is
separate from `loaded`, and when verification cannot run the outcome says
*"accepted but could not confirm"* rather than reporting a verified success.

**The measurement found a bug the tests had been written around.** The first
measured load on this machine showed a load being refused with the reason *"needs
more memory than is free after unloading what could be unloaded"* — while nothing
had been unloaded. The fit check had been `available >= needed + headroom`, i.e.
it never counted the memory eviction would free, so a load that would have fit
comfortably after making room was declined. That is the specification's own
example flow (Qwen3 resident → vision request → unload → load the VLM) failing on
the machine the layer exists for, with a reason that read plausibly the whole
time. The check now computes the candidates, the freed bytes and
`fits_after_evict` before deciding, refuses only when the model does not fit even
then (naming what it would have unloaded), and names the in-use model when *that*
is what blocks the room. Re-measured afterwards, the switch performs exactly as
specified: loading `qwen3-vl:4b` evicted the resident chat model, verified in
7.3 s, and a subsequent `qwen3:8b` load was refused by the arithmetic (4.87 GB
needed, 2.06 GB free + 3.3 GB evictable < needed + 0.5 GB headroom) rather than
by a policy.

**The integration path found a second one, in the NLU rather than the manager.**
Phase 7's Example 2 is *"What's using so much RAM?" → system tools → NO LLM*, and
that phrasing resolved to nothing: the memory rule had no pattern for it, so the
general answer rule claimed it and the request went to research, and the reply
told the user NovaControl *"can't access your system directly"* while it reads
this machine's RAM for a living. The RAM rule now carries the phrasing a person
actually uses (`using so much ram`, `using all my memory`, `consuming most of my
memory`, `chewing up my ram`, …) plus matching exemplars, and all four phrasings
answer from this machine's own reading in ~27 ms with no model selected. The
specific rule sits above the general one deliberately; an unrelated question
("What is the capital of France?") is untouched.

**A third, from the unit tests written for the phase:** `manager.select({"vision"})`
— the spelling a caller naturally writes, and the one the tests used — crashed
with `AttributeError: 'str' object has no attribute 'value'` inside the rejection
path, because a `StrEnum` member equals its value so the set comparison worked
and only the *reason formatting* failed. Capability requirements are now
normalised at the boundary (`as_capabilities`), and an unrecognised name RAISES
instead of being dropped: dropping is right for a config file, where a typo must
not stop the process, and wrong for a requirement, where `{"visoin"}` would
quietly become "nothing in particular" and be answered by a model that cannot
see.

**Telemetry** is one trace per request — per-stage durations (NLU, context,
decision, planning, tool selection, tool execution, vision, model load,
response), total latency, RAM before/after, the model and provider selected,
fast-path usage — exposed through the existing `GET /intelligence` alongside the
interpretation telemetry, with stages that never ran reported as `count: 0`
rather than as an instant zero, and a request whose exception escapes before the
handler filed as a failure by the next one so the count stays honest. Nothing in
it carries a prompt, an answer or a chain of thought.

**Measured on this machine** (16 GB RAM, Intel Arc, Intel NPU): capability probe
**0.058 s** for 2 installed models; `qwen3-vl:4b` (3.07 GB measured) loaded and
**verified in 7.3–8.0 s**; unload **31 ms**; RAM-aware refusal with the numbers
rather than paging; NPU and GPU both reported as **not detected, with the
reason**; deterministic requests measured end to end at **27–34 ms** (NLU 2.1 ms,
decision 0.3 ms, response 0.1 ms) with a RAM delta under 2 MB; a request that
went to research moved −5.6 GB as the runtime loaded a model behind it.

**Files**: `models/{profiles,hardware,manager,__init__}.py` (new package),
`core/config.py` + `configs/default.yaml` (`ModelSettings`, env overrides),
`application.py` (manager built before the vision pipeline and consulted for its
provider, `models_status` on the cheap readout and the measured `model_status`,
load/unload routed through the manager, stage instrumentation),
`api/app.py` (`/intelligence` gains the model block), `intelligence/telemetry.py`
(stage + request telemetry), `intelligence/model_manager.py` (the backend can now
describe its models), `intelligence/{rules,exemplars}.py` (Example 2's phrasings),
`docs/MODELS.md` (new), `README.md`.

**Tests added**: `tests/test_model_phase7.py` (60, capability registry,
runtime-reported reconciliation, RAM-aware loading, keep-alive, hardware honesty,
routing, switching, telemetry) and `tests/test_model_pipeline_phase7.py` (14, the
four request flows, measured telemetry, the model surfaces, `/intelligence` at
the HTTP level). `tests/test_model_lifecycle.py` gained a stated-memory monitor so
its eviction assertions stop depending on how much RAM the machine running the
suite happens to have free, and its application surface now injects the fake into
the layer the application actually loads through.

**Validation**: full suite **1574 passed / 12 skipped** (1661 subtests, Windows,
4:36); mypy clean on both views (**217 modules**, four new); `docs/API.md` in
sync; ruff clean on every file this section touched. **Remaining limitation**:
Phase 7's Example 3 phrasing ("Find my NovaControl project, run the tests and
explain why they fail.") still reaches the research pipeline rather than the
agentic one — a decision-layer classification question that predates this phase,
recorded here rather than papered over; the shorter "find my … project and run
the tests" reaches the agent route, and either way the route is correctly not a
fast path.

## 24. Phase 7 verified against its own specification

The audit found the same shape of defect the previous two phases did: capabilities
that exist, are documented, are unit-tested, and have **nothing on the live path**
exercising them. Six findings, all fixed, plus one dead helper removed.

**1. The keep-alive policies were inert.** `immediate`, `warm`, `while_active` and
`never` were parsed, reported in status — and enforced nowhere: `enforce_keep_alive`,
`release_after_use`, `begin_activity` and `end_activity` had no caller outside the
tests. Worse, `while_active` *was* `never` (both returned `False` from
`release_after_use`), so a configured policy behaved exactly like a different one
and nothing could tell. Now: the chat handler marks the local model in use for the
duration of the answer it is writing and releases it after; the vision handler does
the same through the new `acquire`; `while_active` releases once the last task
using the model has finished; and the `warm` idle window is applied where the
manager is asked about its state (the status read clients poll) and at the start of
every load — no timer thread invented, and a `keep_warm_seconds: 0` deployment
returns before touching the runtime.

**2. An automatic request never went through the RAM-aware load.** `load` — the
six steps, the measured fit, the eviction, the verification — was reachable only
from `POST /models/load`. So a vision request reached the runtime with the chat
model still resident: the exact conflict Phase 7 exists to resolve, on the exact
flow its own example describes. `ModelManager.acquire` pairs the six steps with the
activity that protects the model being acquired, and the vision handler uses it
before the VLM is asked to look. A refusal is now a RESULT: the pipeline answers
from the screen's text with `allow_vlm=False`, the payload carries the lifecycle
record, and the message says the model was not loaded rather than presenting the
OCR answer as though no model were ever needed.

**3. Example 3 collapsed to its first clause.** *"Find my NovaControl project, run
the tests and explain why they fail"* decomposes into three actions
(`find_file`, `run_command`, `answer_question`) and its own assessment says
`needs_planner` — but the intent table has no executor for the first two, so the
decision fell through to the unhandled-capability branch and the application
classified the request from its **first** clause. The tests were never run and the
explanation was never written. Three narrow changes: the decision's rule 6 now
plans a multi-action reading whose primary intent no subsystem dispatches; rule 3
names the PLANNER (not `chat`) when the model is needed for several actions; and
the application honours the decision's own handler when the intent table names
none — while keeping the legacy classifier for the bare "let language handling deal
with it" fallback, which is how `self_improvement` stays reachable. Measured on this
machine: route `planning`, handler `plan`, **57 ms** and offline, where the same
sentence previously took **44 s** down the research path and answered about the
project's purpose instead of running its tests. The decision also now carries the
sequencing requirement to the executor that can honour it when the handler it
landed on cannot sequence at all — one shared `SEQUENCING_HANDLERS` set, defined
once beside the routing table.

**4. Context latency was never measured.** The stage was declared in
`REQUEST_STAGES`, exposed on `/intelligence`, and permanently `count: 0` — a metric
named in the specification and reported as never occurring. It is now timed in the
understanding engine where the context layer actually does its work (resolving a
reference against what is already known). Requests the cheap layers resolve without
it honestly report "not reached" instead of a fabricated zero, which is also what
the readout means everywhere else.

**5. First-token latency and generation rate described one path only.** They were
recorded exclusively through `record_escalation`, i.e. only when the NLU gave up and
asked a model — so the model that answered most requests reported nothing, and
filing chat timings through the same call would have inflated the escalation rate,
the number the architecture is judged by. `record_model_timings` files the
provider's own breakdown under the reason that produced it (`chat`, `vision`),
separate from `escalations`, and the application reads `last_timings` from the
provider that actually made the call (the vision pipeline's wrapper now exposes what
it wrapped, so the inner provider's measurements are reachable without touching a
private attribute).

**6. Dead code.** `models/hardware.py`'s `describe_processes` had no caller; removed.

**Gates**: full suite **1587 passed / 12 skipped** (1661 subtests, 4:03); mypy clean
on both views (**217 modules**); `docs/API.md` in sync; no new ruff findings on any
file touched (the repo's pre-existing baseline in `application.py`/`engine.py`/
`rules.py` is unchanged and untouched). New tests, 84 collected across the two
files together (`tests/test_model_phase7.py` 63, `tests/test_model_pipeline_phase7.py`
21): a `ModelAcquisitionTests` class for the `acquire`/release pairing, eviction
protection, the idle window applied on a load and `while_active` finally meaning
what it says; two cases for `record_model_timings` (measured without claiming an
escalation, and silent rather than zero when the backend reports none); the
stage-name contract now checked across the engine as well as the application;
a `ModelResidencyOnTheRequestPathTests` class covering the vision model acquired
and released around the capture, a refusal skipping the VLM with the reason in the
message, and the chat model marked in use for the duration of its answer; Example 3
end to end (route, handler, plan, tool discovery); and the context stage asserted
on both sides — populated where the layer is consulted, `count: 0` where it is not.

## 25. Phases 1–7 verified against the running request path

The earlier verifications checked phases 2, 3, 6 and 7 (`§16`, `§17`, `§22`, `§24`).
This pass covers the whole staged build — 1 foundation, 2 understanding and context,
3 the decision engine, 4 the planner, 5 tool discovery/validation/caching, 6 vision,
7 model + hardware management — with the same rule every time: **a capability counts
only if something on the live path exercises it.** Each claim was re-derived from the
code and the docs, then driven through `handle_request`/`run_plan` with no local model
installed, so nothing could pass by being explained rather than performed.

**What works, measured.** "Open Chrome." → `desktop_automation`/`open_application`,
0.9, fast path, no model. "What's my RAM usage?" → `system`/`memory_status`, a live
reading ("12.0 GB of 15.4 GB, 77.8%") with no model. "Continue from where I stopped"
→ one precise question on a fresh app, and after a request it replays the remembered
intent. "Open Chrome and search YouTube for Python tutorials." → browser planning
with `open_application`/`navigate`/`search`. "Look at this screenshot and tell me why
I can't log in." → the vision route, with the honesty note that no VLM is wired
rather than an invented answer. Discovery: "Which programs are consuming most of my
memory?" → `system_monitor` (0.73), "what can you do?" → `capabilities` (0.67), "can
you help me?" → no tool at all; the cache refuses volatile payloads and the floor is
0.25. Phase 7's acquisition, eviction protection, traces and telemetry behave as
`§24` recorded. The context layer resolves pronouns at its own layer: after "Open
Chrome.", `understand("open it")` is `open_application` with `application: chrome`.

**1. Two defects on the phase 2 → 4 seam: the resolved reference never reached the
plan.** The understanding layer resolved "open it" to chrome correctly — and the
desktop/browser handlers re-parsed the raw words anyway, so the plan said
`target: "it"` and the workflow would have launched a program called "it".
`close it` was worse: the parser had no named-close branch at all, so it planned
`EXECUTE_SCRIPT: "close it"`. Both are fixed at the seam rather than duplicated per
handler: `_command_with_resolved_references` restates a *reference-only* request as
the command the native parsers accept (`open it` → `open chrome`), a chain keeps its
own words because one template cannot carry its other clauses, and
`parse_desktop_command` gained a named-close branch (`close|quit|exit|kill|stop
<app>` → the same graceful `STOP_APP` window close `stop that` already used). Live
again: "open it" → `open chrome` (`open_application`, target `chrome`); "close it" →
`close chrome` (`stop_app`, target `chrome`).

**2. Phase 4's own example could plan the work but not perform it.** The compiler's
`run-tests` and `run-command` steps named no tool — `IntentName.RUN_COMMAND` carries
no `tools=` — so `_run_plan_step` raised `RuntimeError: No executor is registered for
action 'run_tests'`, and the flagship goal "find my project, run the tests and
explain why they fail" failed at its central step with an internal error. The step
handler now runs them for real: preset argv, exec-form (`create_subprocess_exec`, the
repo's no-shell invariant), a hard wall-clock timeout, output captured from the tail
where a test summary actually is, and exit code reported to the verifier. A test step
locates the project first and recognises its runner (`npm test`, else `pytest` via
`sys.executable`; anything unrecognised is reported rather than guessed at). None of
it starts without explicit approval: the handler refuses with a `PermissionError`
unless the caller named the step in `run_plan(approved=...)` — the same gate the
destructive steps already pass and the same one `POST /plan/run` exposes — so the
request path now reports "needs explicit approval" instead of a bug, and an approved
run completes and verifies.

**Residuals, recorded rather than papered over.** (a) `read_file`/`list_files` are
understood — "read report.pdf" reads as `read_file`, 0.85 — but no handler exists, so
the reply is chat's "I currently can't access or read files", and the declared
`file_manager` tool is still unregistered; wiring real file capabilities is a
separate piece of work, not a leak in this one. (b) The legacy classifier fallback
can still plan a literal reference ("open that folder" with nothing in context plans
a folder named "that") when the GIL's clarification does not win the route. (c)
Escalated requests report `nlu.model == "scratch"` — that is the provider's name
standing in for the model's; cosmetic. (d) A real VLM's answer quality still cannot
be validated on this machine (no vision model installed), as `§22`/`§24` recorded.

**Gates**: full suite **1594 passed / 12 skipped** (1665 subtests, 6:29); mypy clean
(**217 modules**); `docs/API.md` in sync; no new ruff findings in any line this work
added (the pre-existing baseline is untouched). Seven new tests:
`ResolvedReferenceReachesThePlannerTests` drives "open it" and "close it" through
`handle_request` and asserts the planned target (the old test only checked
`engine.understand`, which is exactly why the seam could break unnoticed); the desktop
suite pins the named-close branch; and `test_planner_phase4.py` adds the four rules
for command steps — refused without approval, runs and verifies with it, runs the
located project's real suite, and never starts a process the caller did not approve.

## 26. Phase 8: reliability, recovery and safety

The staged build could decide, plan, select tools, look and load models. What it
could not yet do was *stay honest under failure*: `VerificationResult` could not say
who checked what, a plan step that named no check was reported unverified and left
there, recovery had an advisor but no engine, task state was a status anything could
overwrite, and permission checks lived in each caller. Phase 8 adds the four
subsystems the specification asks for in a new `novacontrol/reliability/` package —
and every one of them **extends an abstraction that already existed** rather than
replacing it, which is why no call site anywhere had to change to keep working.

**8.1 `VerificationEngine` subclasses `DeterministicVerifier`.** The seven methods
already there (file, artifact, exit code, output, process, observed state, callable)
are untouched; three were added — `WINDOW_EXISTS`, `NETWORK_REACHABLE`,
`RESULT_REPORTED` — with the window and network probes injectable exactly like the
process probe, and "cannot tell" where a probe is not wired. What the engine adds is
the decision of *which* check applies, in order of authority: the step's own
`verification` (never overridable), then a strategy registered for the TOOL, then the
check the action implies (`write_file` + a path → the file exists; `open_application`
+ an application → the process is there; `run_command` → an exit code was reported),
and SKIPPED rather than a manufactured pass when nothing applies.
`VerificationResult` gained `success`, `verifier`, `expected_state`, `actual_state`,
`confidence`, `error` and `metadata` **additively** (`to_dict` keeps every old key),
stamped once at construction because a stamp cannot correct itself afterwards.
Confidence is per evidence strength and is 0.0 for any unknown: a tool's own
``success: true`` is the claim under test, so `RESULT_REPORTED` reads it and reports
0.6, never as an observation. The application's `plan_verifier` is now the engine, so
the existing `CALLABLE` checks still run and a step that named no check is checked
against the state it claims to have changed: in the suite, that turns a write whose
file is not there from UNVERIFIED into FAILED (`verification_failed`).

**8.2 `RecoveryEngine` decides with the advisor that was already there.**
`RecoveryAdvisor` keeps the rules; the engine adds analysis, alternatives,
confirmation and a hard ceiling. The order is safety-first and non-negotiable:
a destructive or external step STOPS whatever went wrong (checked before the denial
rule, so "who could approve it" never becomes a route to repeating it); a denial asks
a person when a confirmation channel exists and otherwise stops with "no one to ask";
a registered or built-in alternative is offered **only** for a structural
`MISSING_DEPENDENCY` — a transient failure needs the same step again, and rerouting a
refused action would smuggle it past the decision that refused it — and a built-in is
filtered against the LIVE tool registry, asked as a question because the registry is
still empty at startup. Repairs come from `repair_parameters`, escalation is offered
only where a target exists, and the attempt budget is the plan's `RetryPolicy`, whose
own ceiling makes an unbounded loop unrepresentable. A run that could not be checked
(or that attached no check at all) is reported **executed and unconfirmed** instead of
being retried — the same reading the executor gives an unverified step — and
`RecoveryPlan.as_decision()` converts a plan into the executor's own vocabulary, so
the bridge to `WorkflowExecutor` is data rather than a second recovery loop.

**8.3 `TaskStateMachine` makes the legal moves data.** Eleven states, an explicit
`ALLOWED_TRANSITIONS` table, `FAILED`/`CANCELLED` reachable from every working state
(a crash and a cancellation can happen at any point) and no transition out of a
terminal one — which is what stops a cancelled task being marked COMPLETED.
An illegal transition raises `InvalidTransitionError` naming both states and what WAS
allowed, rather than overwriting. `TaskSnapshot` carries everything the specification
lists (ids, parent, previous state, timestamps, current step, retry count, error,
both request flags, metadata) and every change is announced to an injected observer —
the seam Phase 9's event bus plugs into, kept as a parameter so this module needs no
event system to be correct.

**8.4 `TaskController`: cancellation is a request, not a kill.** Commands are matched
as whole phrases, because substring matching on "stop" would make every request a way
to kill the running job — "stop this task" cancels, "stop the music" is not a task
command, and "status" is answered. A cancellation flags the task and is honoured at
the next CHECKPOINT: a RUNNING task keeps the attempt in flight (half a write is worse
than a whole one) while a PENDING or PAUSED one — nothing in flight — moves to
CANCELLED at once, and an operation that genuinely supports interruption registers a
cancel hook to be told. A pause sets the flag AND moves the state, because either one
alone leaves a runner that ignores it looking busy; resuming releases the checkpoint,
returns to the state that was interrupted rather than jumping to RUNNING, and reports
the step it resumed from. Checkpoints survive both, which is what makes "resume from
the correct place" true rather than aspirational.

**8.5 `PermissionManager` is the one layer.** The vocabulary already existed
(`core.security.RiskLevel` is the same four levels) and `ToolMetadata` already carried
a risk and a permission set, so what was added is the arbitration and the missing
declaration fields (`required_permission`, `requires_confirmation`, `reversible`,
`destructive`, `external_side_effect`), folded through `merged()` so merged metadata
takes the STRICTEST answer — one source calling an action irreversible is enough.
Resolution is ordered and reports its source: a registered declaration, then the
tool's own metadata, then the verb (`delete` → HIGH destructive, `send` → HIGH
external, `purchase` → CRITICAL, `open`/`create`/`get` → LOW, `write`/`modify` →
MEDIUM), then LOW. Irreversibility asks for a person on its own whatever the level
says, because "low risk" is a claim about likelihood and `reversible` is a claim about
whether a mistake can be undone. The destructiveness rows are checked first, so
``delete_order`` is a delete and not an order to place. `ToolExecutor` gained an
optional `risk` collaborator: with none it behaves exactly as before, and with one a
HIGH-risk tool that declared no scopes is put to a person instead of running
unannounced — the hole the centralized layer exists to close. The application wires
it, and exposes `reliability_status()` so what can be checked, recovered, controlled
and refused is readable rather than inferred.

**Kept deliberately.** No new routes, no new event system, and both recovery engines
remain: `agentcore.RecoveryEngine` diagnoses a failed AGENT ACTION against a fresh UI
state, while the reliability one recovers a PLAN STEP under the plan's retry policy
(imported under an alias in `application.py` so it cannot shadow the first). The
window probe ships as "cannot tell", because enumerating windows belongs to the
desktop layer that already does it; an installation that wants window verification
injects a probe instead of this module shelling out to PowerShell on every check.

**Also fixed on the way: the CI failure at `9bfe82b`.** The hosted run failed only in
the pytest jobs, on `test_an_unreadable_attachment_refuses_instead_of_describing`. It
was not flake: the test attached a missing file and expected the provider's wording
``could not read an image at …``, which only the provider path produces. A machine
with a vision model wired reaches it; the runner has none, so the refusal took the
"no vision model is wired" branch and answered with `_no_text_reason()`. The refusal
now names the file when the FILE cannot be read at all (checked before asking which
engine is installed, with one shared wording from `unreadable_image_message`) and
still reports a text gap when a readable image holds none — so the same attachment is
described the same way on every host. Two tests were added (one pinning the CI
condition by forcing the provider unavailable, one for the readable-but-empty case)
and `test_no_ocr_and_no_model_reports_which_failure_it_was` now passes a real file,
because that branch is about a file that was read.

**Gates**: full suite **1667 passed / 12 skipped** (1671 subtests, 4:28); mypy clean in
both platform views (**223 modules**); `docs/API.md` in sync; ruff clean on every file
touched (no new findings). 71 new tests in `tests/test_reliability.py`, covering each
clause of the phase's test list: successful and failed verification, retry, recovery,
the retry limit, task state transitions, invalid transitions, pause, resume,
cancellation, permission denial, confirmation requirement, destructive-action
blocking, and backward compatibility (the plain verifier and the executor without the
risk layer are asserted to behave exactly as before).

## 27. Phase 8 verified against its own specification

This audit asked a different question from the earlier phases. Not "is each clause
implemented" — the clause tests above answer that — but "is it reachable from the
thing a person runs". So every clause was driven through `NovaControlApplication`:
the verifier the plan executor actually calls, the controller a typed "pause"
reaches, the risk layer every tool passes through. Four defects fell out. Three were
in this phase's own code; the fourth was a regression this phase's wiring introduced
into a tool that had worked before. Each fix has a test that fails without it.

**1. Cancelling a parked task crashed the runner.** A pause is honoured by *waiting*
at the checkpoint until a resume releases it. A cancellation woke the same waiter,
but moved the task to CANCELLED first — and the woken checkpoint then asked the
machine to start running, which a terminal state refuses. The caller that had simply
asked NovaControl to stop a paused task got
`InvalidTransitionError: Task … cannot go from cancelled to running`, and a runner
catching only `TaskCancelled` would have died instead of stopping. Reproduced first
(hold a runner at its checkpoint, cancel, watch it raise), then fixed: the checkpoint
re-checks after it is woken, raising `TaskCancelled` for a cancellation and returning
without starting anything for a task that is already terminal. Nothing was in flight
while the task was parked, so no cancellation hook runs — there is nothing to
interrupt.

**2. A resume reported a continuation that was not going to happen.** `cancel()` on a
RUNNING task is a *request*: the run stops at its next checkpoint, by design. In the
window before that checkpoint a `resume` answered "accepted — the task was not paused;
it is still running", and then the task cancelled itself. The command now refuses and
says which decision is pending: "Task has a cancellation pending, so it was not
resumed; it will stop at its next checkpoint." A status readout that promises
continuation for work that is already ending is the same small lie as reporting a
success nobody observed.

**3. A check that FAILED was reported as never having run.** In `_run_step` the
failure path built its outcome without the verification, so a step whose check came
back no reported `verification_result: "not_run"` — the one verdict this phase exists
to make impossible to confuse with a pass. The last attempt's verification now travels
with the failure (method, expectation, observed, reason, confidence and all), and is
cleared by an attempt that raised, so a stale check from an earlier attempt is never
presented as evidence about the attempt that actually failed. "A call is not a
completion" is only a rule if the check that disproved it is visible in the report.

**4. The risk layer denied a plain read.** `installed_applications` is declared
`risk=LOW, read_only=True` in the shipped catalogue, and it was refused: the verb
derivation read the tool's NAME as a verb, saw the letters of "install", and returned
MEDIUM from the install/modify row — then, being the highest source, outranked the
tool's own declaration. The executor's new risk collaborator put the tool to the
approval gateway, which denies by default, so "list the applications installed on
this machine" came back DENIED. Two pre-existing tests in `test_tool_discovery.py`
caught it, which is exactly what backward compatibility means in practice. The verb is
now read off the ACTION, and off the tool's name only when nothing declared the tool
at all (an undeclared `wipe_disk` still derives HIGH). The rule this phase added — a
tool's neutral metadata must not mask the danger of the single action being attempted
— is unchanged: `file_manager` + `delete_file` still resolves HIGH and still refuses
without approval.

**What the audit confirmed, unchanged.** The specification's own example runs on the
application's executor in all three readings: launch + process found → COMPLETED with
`PROCESS_RUNNING` evidence; launch + process absent → FAILED with
`VERIFICATION_FAILED`; no probe able to tell → UNVERIFIED, counted in
`unverified_steps`, never rounded up. `verify_tool` checks a result with no plan step.
A step's own check outranks a registered tool strategy. Recovery retries a transient
failure until it works, never repeats a destructive step, respects the policy ceiling
when asked for more, filters a built-in alternative against the LIVE registry (so a
reroute into another missing tool is reported as "no different way" instead), and asks
a person for a denial then stops when they say no. Pause holds a runner and does not
let it walk on; resume continues from the checkpoint it held; cancellation raises
`TaskCancelled`, keeps the history, and does not revive. The risk table in the
specification holds row for row, and the approval gate that was already here still
refuses an unapproved SYSTEM step without this phase routing around it.

**Kept.** Nothing was removed to make any of this pass, and no default behaviour
changed: a task with no cancellation pending resumes exactly as before, an undeclared
tool name still derives its verb, and an executor with no risk layer still behaves as
it always did. The one behavioural change is the fix above.

**Gates**: full suite **1703 passed / 12 skipped** (1678 subtests, 4:50, up from the
1667 in §26 — the two `test_tool_discovery.py` failures were the regression, and the
rest is new coverage); mypy clean in both platform views (**223 modules**);
`docs/API.md` in sync; ruff reports no new findings (101 in `application.py` before and
after this section's changes, all pre-existing). `tests/test_reliability.py` now holds
**107** tests: the 71 unit tests plus 34 that drive the application through
`ApplicationReliabilityWiringTests`, because a subsystem that exists, is tested and is
not wired in is not a delivered feature.
## 28. Phase 9 verified against its own specification

Phase 9 asked for two things: an internal event bus so components stop knowing about each
other, and a capability registry so the system can answer "what can I do?" — plus
discovery, so that question can be asked about a TASK rather than about the whole
inventory. Both already existed in this codebase in a smaller form (`core.events.EventBus`,
`intelligence.intent.CapabilityRegistry`), and both were extended, because a second bus or
a second registry would have been the exact duplication this phase exists to remove.

**The vocabulary is now a contract.** `EventType` names all twenty-two lifecycle moments
the specification lists, `EVENT_PAYLOAD_FIELDS` says which fields each one promises, and
`Event.__post_init__` refuses an event that does not carry them — the publisher bug that
would otherwise have been a missing key three layers away in a handler is now a raise at
the call site. The bus keeps its original contract and gained a bounded in-memory history
(the journal stays the durable record) and an `emit()` door that cannot raise because a
SUBSCRIBER failed.

**Every event is published from the live path, and that is tested.** A request announces
`intent.detected`, `context.resolved`, `decision.created`, `task.started` and
`task.completed`; a plan announces `plan.created` with its step ids; the task state
machine's observer turns transitions into `task.paused` / `task.resumed` /
`task.cancelled` / `task.completed` / `task.failed`; the tool executor announces
`tool.started` and its outcome through one injected sink; the plan executor announces
`verification.started` / `completed` and `recovery.started` / `completed` around the
checks it actually makes; the model manager announces loads and releases; the vision
pipeline announces the image it read and whether anything answered. `tool.selected`
reaches the ONE selector through an observer, so the decision path and the planning path
both announce without either knowing the bus exists.

**Correlation is not left to the callers.** A `ContextVar` holds the request being
served, so a tool call or a check made three layers down carries the REQUEST's
correlation id — one thread of work can be followed end to end — while work started
outside any request carries none. `asyncio` copies the context when a task is created,
which is why no publisher has to thread an id around and why nothing has to be reset.

**The registry answers about the machine, not about the vocabulary.** A capability
declares the twelve metadata fields the specification names, and the fields it does NOT
know (its tools, its examples, its category) are resolved from the catalogues the
registry is attached to, at query time. Availability is earned: a missing model or a
missing tool makes a capability UNAVAILABLE with the reason, a capability needing a model
nobody can probe is UNKNOWN (never "available"), and a real gap — a plan step that asks
for reasoning with no executor behind it — is declared unavailable rather than
advertised. Tool capabilities are projected from the live catalogue on every read rather
than snapshotted at boot. `discover()` ranks candidates with the evidence for each score
(`the task names system.get_ram`, `tag(s) matched: failing, project`), leaves unavailable
capabilities out unless they are asked for, and runs nothing: finding a capability is
never permission to use it.

**The two layers that already had capability knowledge now read it instead.** The
decision engine reports the matched `capability_id` and its availability beside the route
it chose; the tool selector reports availability on every candidate and on the chosen
selection, with `degraded` set when the tool it picked cannot run here yet. Neither
re-routes on availability on purpose — that is a property of the MACHINE, and a decision
that changed with the state of an unrelated install would send the same words two
different ways. What changes is what they SAY.

### What the verification found

Driving the phase through the application (not through its parts) turned up eight
defects. Each has a test that fails without its fix.

1. **`tool.selected` never fired — silently.** The payload key was `source`, and every
   event already carries a `source` (the publisher's own name), so `Event.of` raised
   `TypeError: got multiple values for keyword argument 'source'`. The selector's
   observer wrapper caught it, so nothing was announced and nothing complained. The field
   is now `selection_source`; the three reserved envelope names are documented on `emit`
   and on the synchronous announce helper; and an observer that raises is now LOGGED with
   its traceback rather than swallowed, because the next publisher bug of this shape has
   to be findable.
2. **The vision events had the same collision, and a worse one.** `vision.started`
   carried an image as `source` (renamed to `image`), and the announcement was made
   before the question it echoed had been computed — an `UnboundLocalError` on every
   attached-image request. The announcement now follows the capture and the question,
   which is also what it claims.
3. **The ranking rule "the task names this capability" never fired for a dotted id.** It
   compared the id against tokenized words, and tokenizing splits `system.get_ram` into
   `system` + `get_ram`. It now reads the query as written, so naming a capability wins
   over sharing a word with one — the rule the docstring always promised.
4. **A metadata row enriched nothing.** `_CAPABILITY_METADATA["run_command"]` described
   `developer.run_command`, a capability no subsystem registers: dead knowledge of the
   kind this phase removes. The row is gone, and the application declares the action it
   really carries out (`developer.run_command`, MEDIUM risk, `process.execute`).
5. **The tool inventory was a boot snapshot.** Tools were registered as capabilities
   once, at startup, so a tool that became runnable later would have been invisible to
   "what can you do?". They are now projected from the attached catalogue on every query,
   and the application attaches rather than feeds, which leaves ONE source for the tool
   set.
6. **The tool selector reported nothing about availability.** A caller about to approve a
   tool had no way to see that the capability behind it needed a model this machine does
   not have. Candidates, the selection and its `to_dict()` now carry it.
7. **A latent `AttributeError`.** Making `Capability.intent` optional (tools and actions
   have none) surfaced `capability.intent.value` in the `capabilities` tool payload, which
   would have raised for any projected capability that ever reached it. It reports `""`
   for "no intent" now.
8. **A shared mutable routing table.** `_HANDLERS` was a CLASS attribute, so a test that
   injected a handler re-routed every other application in the process — which is exactly
   how it was found (sixteen failures in `test_web_api.py`, all from one test's
   injection). Each application now takes its own copy at construction.

### Kept

Nothing was removed to make any of this pass. The bus keeps `publish` / `subscribe` /
`unsubscribe` and its strict-mode `EventDeliveryError`; `for_intent` / `best` still answer
about DECLARED capabilities only (an action this application carries out is machinery,
not a verb a request routes to); a registry with no model probe still says UNKNOWN rather
than guessing; discovery is still deterministic and offline; and the API's existing
`/intelligence` payload is unchanged — the new `/capabilities` and
`/capabilities/discover` routes are additive, and `docs/API.md` is regenerated.

The specification's illustrative capability ids are honoured where this installation
really has them: `system.get_ram`, `browser.open_url`, `browser.search`,
`filesystem.read`, `filesystem.write`, `developer.run_tests`. Three are deliberately
absent as capability ids — `developer.git_status`, `developer.read_logs` and
`developer.inspect_dependencies` — because there is no git support in this build, and
reading a log file and checking dependencies ARE `filesystem.read` and a
`developer.run_command` respectively. The registry says what this machine can do; it does
not restate the specification's vocabulary for the sake of matching it.

### Gates

Full suite **1796 passed / 12 skipped** (1686 subtests, 4:14), up from 1703 in §27:
`tests/test_events.py` now 24 tests (was 3), `tests/test_capability_registry.py` 46,
`tests/test_lifecycle_events.py` 21, and 5 more in `test_web_api.py` for the two new
routes. mypy clean in both platform views (**223 modules**); `docs/API.md` in sync (68
routes); ruff at or below the pre-existing baseline on every touched file — 196 E501
before and after, and one FEWER unused import than `HEAD`.
## 29. Phase 10: plugins that cannot take the process down

Phase 10 asked for one thing with a sharp edge: let NovaControl gain functionality
without modifying core code. The edge is that third-party code runs in-process, and "one
broken plugin must not crash NovaControl" is not a promise you can make by being careful —
it has to be a property of the design. So the plugin layer is built around containment:
every hook is wrapped, every failure becomes a record with a reason and an event, and the
bulk operations are the ones that stop at nothing.

**The extension boundary is one class, and it is data first.** A `Plugin` declares
`plugin_id`, `name`, `version`, `description`, `author`, `capabilities`, `tools`,
`permissions`, `risk_level`, `required_capabilities`, `external_services`,
`filesystem_access`, `network_access`, `configuration_schema`, and then implements
whichever of `load` / `initialize` / `enable` / `disable` / `shutdown` it actually needs.
The declarations are not documentation: `manifest()` turns them into the same
`PluginManifest` a `plugin.json` produces, `validate()` checks them before anything runs,
and `declaration()` states them to the permission layer. A plugin cannot be enabled on a
claim it did not make.

**New names went into the existing vocabulary rather than beside it.** Six lifecycle
events — `plugin.loaded`, `plugin.initialized`, `plugin.enabled`, `plugin.disabled`,
`plugin.unloaded`, `plugin.failed` — joined `EventType` with validated payloads, and the
marketplace's enable/disable publisher was brought onto the same payload shape
(`plugin_id` first), so one subscriber reads both publishers without a second code path.
`emit()` is the door they publish through, so a broken watcher cannot fail a plugin
operation.

**Security is the centralized layer, exactly as Phase 8 built it.** `enable()` registers
the plugin's declaration with the existing `PermissionManager` (one per plugin, one per
tool), asks THAT layer whether a person must be asked, and only then requests approval
from the same `ApprovalGateway` the device actions use — no second risk table, no second
policy. Two consequences the guide states plainly: a permission is not a verdict (a
read-only plugin declaring `filesystem:read` at low risk runs without a person being
asked; the same scope at high risk does not), and code may not outgrow the manifest a
person approved (extra scopes, a lower risk level, undeclared network access, paths or
services are rejections at discovery). A refusal is `status="denied"` with nothing
registered — and the plugin stays loaded, so a later approval can enable it.

**What a plugin contributes is registered where the system already looks, and withdrawn
the same way.** Tools go into `ToolRegistry` and tool metadata into `ToolCatalog` (so the
selector can find them), capabilities into the Phase 9 `CapabilityRegistry`, declarations
into the permission layer. All three gained an `unregister`, because "the name is still in
the registry" is exactly the state that keeps calling into code that is gone.

**The examples were chosen to duplicate nothing**, which is why none of them wraps an
existing subsystem: `SystemPlugin` reports platform facts and declares no permissions at
all, `DeveloperPlugin` is a read-only directory listing under `filesystem:read`, and
`BrowserPlugin` classifies a URL (local / secure / credential-bearing) instead of being a
second browser controller. `python -m novacontrol demo phase10_sdk` loads all three,
enables them, calls a plugin tool, and shows the deliberately broken fourth plugin failing
while everything else keeps running.

### Defects found and fixed

1. **A shared class-level failure list.** The first draft accumulated "pending failure
   events" in a CLASS attribute, so one manager's failures would have been published by
   another manager's next event. Found on review before the tests ran; the list was
   removed and `_fail()` now emits its own event, which is where the information belongs.
2. **The plugin's id was passed as the ACTION.** Handing the permission layer
   `assess(plugin_id, action=plugin_id)` meant the layer did what it is designed to do —
   derive risk from the verb of an action — and "recorder" contains "order", so a plugin
   named for a recorder was read as an instruction to place an order and was denied by
   default as CRITICAL. Found by the first run of the new tests. The manager now asks
   about the PLUGIN, with the declared risk as the whole question; an id is a label, not a
   verb — the same lesson §27 recorded from the other direction
   (`installed_applications`).
3. **A coroutine that was never awaited.** The rejection path in `load()` returned
   `self._fail(...)` while every other call site awaited it, so a rejected plugin left a
   coroutine object behind and pytest reported the un-awaited warning. Covered by the
   "invalid plugin is rejected and never loaded" test, which is exactly the path that was
   broken.
4. **A denied plugin could never be enabled.** `enable()` requires INITIALIZED before the
   security gate, and a DENIED plugin is neither INITIALIZED nor one of the states the
   walk-forward handles, so it returned the denial forever — even after an approving
   gateway arrived. Found by writing the "a denied plugin may be enabled once approved"
   test; the gate now accepts a DENIED record and re-runs the decision.

### Kept

Nothing was removed or duplicated to make this pass. The marketplace keeps its records,
repository, trust flow and event names; the manifest gained fields and derives a
`plugin_id` from the name when one is absent, so every existing `plugin.json` still loads.
`Plugin`, `PluginContext` and `PluginManager` are additive; `reliability.PermissionManager`,
`core.security.ApprovalGateway`, `tools.registry.ToolRegistry` and
`intelligence.CapabilityRegistry` are used as they stand (with an `unregister` added to
each registry, and to `ToolCatalog`) rather than extended into plugin-shaped variants. The
22 pre-existing lifecycle events are untouched; the six new ones are additive.

### Gates

Full suite **1818 passed / 12 skipped** (1686 subtests, 5:16), up from 1796 in §28:
`tests/test_plugin_sdk.py` adds 22 tests covering discovery, rejection, lifecycle order,
enable/disable, containment, permissions, capability and tool registration, and unloading.
mypy clean in both platform views (**229 modules**); `docs/API.md` in sync (68 routes);
ruff at or below the pre-existing baseline on every touched file.
## 30. Phase 10 verified against its own specification

Phase 10 asked for four things — a stable plugin interface, a manager that discovers,
validates, runs, unloads and CONTAINS plugins, security declarations integrated with the
centralized permission layer, and minimal examples that duplicate nothing — plus a test
list of ten behaviours. This pass drove every one of those clauses through the real
`PluginManager`, the real registries and the real CLI demo (`python -m novacontrol demo
phase10_sdk`) rather than reading them off the implementation, and it found twelve more
defects. All are fixed, and each is pinned by the test that would have caught it.

**The headline promise had three holes in it.** "One broken plugin must not crash
NovaControl" was true of the five lifecycle hooks and false of the declaration path:
a plugin with `version = ""`, or `capabilities = None`, or a tool object with no
`ToolSchema` made `register()` raise — once from `PluginManifest` refusing the empty
version the rejection record was being built with, once from iterating `None`. A plugin's
mistake is supposed to be DATA. Registration now wraps its own reading of the plugin, and
the record it writes on rejection uses a placeholder manifest that cannot raise; the same
guard was added to the enable-time re-validation. The verification suite pins all four
shapes (empty version, `None` declarations, schema-less tool, type-violating default).

**Two ways one plugin could take another's place.** A rejection was stored under the key
derived from its directory name, so a directory whose name matched a plugin's id
(`from-file/` declaring `plugin_id = "zz-broken"`, then a broken `zz-broken/`) REPLACED
the working record with a FAILED one. And `register()` only checked `_plugins`, not
`_records`, so a second plugin claiming an id that already had a record (rejected,
denied, or unloaded) silently overwrote that record's answer. Rejections now take the next
free key and registration refuses an id that any record already holds; the
discovery-overwrite case is the test.

**Registration was atomic in the wrong direction.** `self._plugin_tools[pid] =
self._register_tools(plugin)` recorded the names only on success, so a failure on the
SECOND tool — or the second capability — left the first registered in a registry with
nothing left to withdraw it: a FAILED plugin that still owned a live tool. Both
registrations now record incrementally, and the test forces it by pre-registering the
capability id a plugin's second capability will claim, then asserting the first is gone
from the registry and `tool_names()`/`capability_ids()` are empty.

**Unload contradicted load.** `load()` explicitly accepts the UNLOADED state and the
guide promised a plugin "may be loaded again", but `unload()` popped the instance out of
`_plugins`, so the next `load()` found no instance and reported "the plugin was rejected
before loading" — a state the docs said was impossible. Unload now drops the runtime
context (which is what `shutdown` ends) and keeps the plugin known, so unload → load →
enable works, hooks and all.

**Two declarations that did nothing.** `configure()` refused only ENABLED plugins, so
configuring a LOADED or DISABLED plugin stored values that `load()` had already read and
would never read again — a silent no-op dressed as a setting; it now raises
`PluginLifecycleError` for anything already loaded. And `required_capabilities` was
declared, documented, and never consulted anywhere: a plugin needing `browser.search`
enabled happily in an installation without it. The enable path now checks each requirement
against the attached capability registry (missing → FAILED with the id; no registry →
FAILED saying it cannot be confirmed rather than assuming either way), and both outcomes
are tested with a real `CapabilityRegistry`.

**The manifest was not quite a ceiling.** A `plugin.json` declaring version 9.9.9 whose
code declared 1.0.0 was accepted — the record then reported one version and the running
plugin another — and a plugin whose Python declared a configuration field the manifest
never mentioned could ask a person for settings the approved manifest does not cover. Both
are now refusals, alongside the scopes, risk level, network, paths and services
`_manifest_conflicts` already checked.

**Two smaller ones.** A configuration field whose `default` contradicted its own declared
type was not caught at registration, so it surfaced at load as "configuration field 'x'
must be a string, got int" — a schema bug reported as a plugin failure; the schema is
refused at registration now. And `BrowserPlugin` classified a URL by reading
`urlsplit(...).port`, which RAISES for an out-of-range or non-numeric port, so the example
tool blew up on `http://x:99999/` instead of answering; it now returns
`{"valid": False, "reason": "invalid port"}`.

**One lifecycle gap in the application.** `NovaControlApplication.stop()` persisted,
closed the browser and stopped the runtime while plugins it had enabled were still loaded —
their tools still registered in the registry the executor uses. It now unloads them first,
in the safe order (an enabled plugin is disabled before `shutdown` runs).

### Kept

Nothing was relaxed to make the verification pass. The strict rules that already existed
were extended, not replaced: the permission layer still decides (and the plugin is still
assessed by its DECLARATION, never by its id), a DENIED plugin can still be enabled later
once approved, tools and capabilities still register only after `enable()` returns, and
`ToolRegistry` / `ToolCatalog` / `CapabilityRegistry` keep the `unregister` the withdrawal
path needs. The new refusals (version, configuration ceiling, requirement check) are
additions to `validate()` and `_enable_problems` — every plugin that was valid before is
still valid, which is why the examples and the demo needed no changes beyond the demo
capturing its enabled set before unloading.

### Gates

Full suite **1847 passed / 12 skipped** (1686 subtests, 7:18), up from 1818 in §29:
`tests/test_plugin_sdk_verification.py` adds 29 clause-by-clause tests (interface
declarations and hook defaults, discovery including the manifest cases, validation and
rejection, lifecycle order and idempotence, reload after unload, status output, every hook
failing without stopping the others, the permission layer's view of the declarations, the
approval gate, required capabilities, manifest ceilings, partial-registration rollback,
withdrawal on unload, the three examples' declarations and tool behaviour, and the demo).
mypy clean in both platform views (**229 modules**); `docs/API.md` in sync (68 routes);
ruff at or below the pre-existing baseline on every touched file.

## 31. Phase 11: local knowledge, and a project it can see

Phase 11 asks for two things that sound separate and are not: a knowledge engine
that can be pointed at a folder of documents, and enough project awareness to
answer *"fix the authentication issue"* with something better than a guess. They
are one feature because the second is the first question an engineer asks — *what
do we know about THIS project?* — and the answer is a retrieval query with a
project filter plus a header read off the workspace.

The phase named its own architecture, so the code follows it literally:
`ingest → chunk → index → retrieve → rerank → context`. One module owns each
arrow (`extract`, `chunking`, `index`, `retrieve`), and `KnowledgeManager` is the
pipeline that decides what to read and keeps the bookkeeping that makes reading
it again cheap.

### Local-first is a capability, not a constraint

BM25 needs no model, no download and no network, and for the queries this feature
exists for — *"where is the retry policy configured?"*, *"which file defines the
approval token"* — a rare term is exactly what identifies the document. So BM25
is the signal that is ALWAYS there, and embeddings are the recall a model adds on
top: any object with `embed` (the same `Embedder` seam the intent matcher and the
tool retriever already use) can be supplied with `use_embedding_model`, and the
stored vectors are rebuilt at that moment so a query is never scored against
vectors from a different backend. `release_embedding_model` gives the model back;
a provider that raises or has nothing is treated as unavailable rather than as an
error. The default is the dependency-free hashing embedder, which means a machine
with no model at all still answers — with no configuration, no flag and no
degraded mode to explain.

### Incrementality, dedup and the "don't re-read the world" rule

A source is identified by project + path and versioned by its content hash. The
same bytes are UNCHANGED for the cost of one hash; an edit replaces exactly that
source's chunks and bumps its version; the same file ingested three times is
still one source. Chunks are stored per source rather than in one flat table for
exactly this reason: re-ingesting a file deletes the old chunks first, so nothing
the file no longer says can be retrieved — and the index never rebuilds because
one file changed.

### Outputs that admit what they left out

The budget is the part of the phase most easily faked, so it is the part with the
most reporting. A context carries `tokens`, `budget`, `considered`, `omitted` and
`truncated`; the ranking fuses the index score with source priority (documentation
and code ahead of a scan-quality PDF), recency, the active project and
near-duplicate detection; a per-source cap stops one verbose file from taking
every slot; and the single hit that does not fit is CUT to fit rather than
dropped, because "nothing matched" and "there was more and it did not fit" are
different answers. Cut text is marked `… [truncated]` where it was cut.

### Project awareness reads and writes nothing

`ProjectDetector` walks up to the first directory that looks like a project, reads
`.git/HEAD` and `.git/config` directly (running git to answer a question about the
workspace is a command the user did not ask for), derives the language and
framework from the manifests that are actually present, lists the newest source
files, reads the shared bug log for open errors, and reports the test runner the
project really has — or the real outcome of the last suite NovaControl ran, never
a fabricated pass/fail. A test asserts the strongest version of "do not blindly
modify files": the whole tree is byte-identical before and after a detection.

### Reachability

Three surfaces, deliberately: the tools (`knowledge_search`, `knowledge_ingest`,
`project_context`, the two that read the disk declaring `filesystem:read` so the
central policy gates them like any other), a `KnowledgeModule` on the bus
(`knowledge.search_requested`, `ingest_requested`, `context_requested`,
`project.detect_requested`, each with a correlated reply), and the application
methods (`search_knowledge`, `ingest_knowledge`, `project_context`,
`knowledge_context`). The index persists with the rest of the state and restores
on boot — vectors are recomputed locally, so reopening it needs no model. The
typed vocabulary also gained `knowledge.indexed` and `knowledge.retrieved`, which
the manager publishes itself, so a watcher sees the same events whichever surface
drove the work.

### Four defects found by driving it

- **A branch named `feature/timeouts` was reported as `timeouts`.** `read_branch`
  took the last path segment of `refs/heads/feature/timeouts`. Namespaced branches
  are the common case, and the segment that was dropped is the one that says what
  the branch is for. It now strips the ref namespace and reports the rest.
- **A chunk cut to fit the budget kept its ORIGINAL token count.** `_cut_to_budget`
  replaced the text and left `tokens` pointing at the full length, so the budget
  was charged for text that was never sent — the accounting lied in the
  conservative direction, which is still a lie, and it made a 60-token budget
  report 127. The count is now recomputed from what is left.
- **A Markdown chunk repeated its own heading line.** Blocks began with
  `## Configuration` AND were prefixed with the heading path, doubling the text
  and its cost in every excerpt. The heading line is now removed when it is the
  heading the block is filed under, keeping the path (which the line alone never
  gave) and the heading field.
- **`render_context` read `path` off the chunk instead of the hit.** Chunks know
  which source they belong to; the path lives on the source, which the hit
  carries. It only appears the first time a hit has no source — which is exactly
  the kind of latent attribute error a test that always populates the source
  never sees.

### Gates

Full suite **1899 passed / 12 skipped** (1686 subtests, 5:09), up from 1847 in
§30: `tests/test_knowledge_rag.py` adds 52 tests covering ingestion of a typed
tree, the PDF and skip paths, source metadata, duplicate prevention, incremental
re-indexing, project detection and the no-writes guarantee, ranking by project
and kind, deduplication, the per-source cap, a tight budget, the no-embeddings
fallback, the tools and their permissions, the module's correlated events,
persistence and restoration, and the application wiring (engine, tools,
catalogue, module, restart). mypy clean in both platform views (**237 modules**);
`docs/API.md` in sync; ruff at or below the pre-existing baseline on every
touched file. No HTTP routes were added: the phase's surfaces are the tools, the
bus, the CLI demo (`python -m novacontrol demo phase11_rag`) and the application
methods, and `docs/KNOWLEDGE.md` documents them.

## 32. Phase 11 verified against its own specification

§31 delivered the local knowledge engine and project awareness. This pass drove
every clause of the phase through the real code — the manager, the index, the
detector, the tools, the module, the brain and the application — with the answer
asserted rather than assumed, in `tests/test_knowledge_rag_verification.py`. It
found eight defects. All eight are fixed and pinned by the test that caught them.

### The two that mattered most

**Project-scoped retrieval filtered chunk ids against SOURCE ids.** The manager
hands `KnowledgeIndex.search` the source ids of the active project; the postings
and the vectors are keyed by CHUNK id, and the two were compared directly, so
`chunk_id not in allowed` was true for every chunk of every allowed source. Every
scoped search returned nothing at all — the project-scoped half of the phase,
silently empty. It survived the first test file because the only scoping test
exercised the *fallback* path (a project with nothing indexed searches
everything) and the ranking test used an unscoped search. The translation now
happens in one place, `KnowledgeIndex._chunk_ids_for`, and the verification file
asserts both directions: the scoped search returns only its own project, the
unscoped search returns both, and the wrong project retrieves zero hits.

**Deduplication ran before the priority weighting.** `rank` walked the index's
candidates in index order, marked near-duplicates against the first copy it saw,
and only then applied source priority, recency and the active-project boost. So
of two identical paragraphs — the same text vendored into another project — the
one that survived was whichever the index happened to list first, and the copy in
the project you are actually standing in could be the one dropped. Candidates are
now weighted and sorted FIRST and deduplicated after, so the ranked-best copy
wins.

### The honest-budget cluster

Three defects were all the same mistake in different places: something real was
sent to the model that the budget did not count.

- The project header of a `context_for` block was neither budgeted nor measured.
  A project with forty open errors produced a header of its own length, pushed
  the block past the caller's budget, and still reported a number inside it. The
  header now gets a quarter of the budget (cut with a marker when it needs more),
  and the excerpts get what is left.
- The per-hit labels (`--- [n] path (kind, lines a-b)`), the request line and the
  hit count were not charged at all, so a "2000 token" context could arrive as a
  2200 token one. `assemble` now charges `HEADER_TOKENS` before the first excerpt
  and `LABEL_TOKENS` (plus `MARKER_TOKENS` when it cuts) per hit, and reports
  `tokens` as the size of the block that was actually rendered.
- `context_for` reported a number that was neither the header's size nor the
  block's size. `tokens` is now `estimate_tokens(text)` in both paths — one
  number, measured on what is sent.

### The diagnosis defects

- A directory ingest stopped silently at its file cap (5000). "5000 files
  ingested" and "5000 of 120000 files ingested" are different facts, and only one
  of them is useful, so the cap is now configurable (`max_files_per_tree`) and
  REPORTED as a skipped entry plus a warning when it is reached.
- A path that did not exist was reported as an unsupported FILE TYPE, and a BLANK
  path was not checked at all — `Path("")` is the current directory, so the naive
  reading of a blank argument was "ingest this entire working tree". Both are now
  refused with the reason, and the test asserts the index stays empty.
- `search`'s docstring promised deduplication it did not do. It does now.

### The one that was a missing half, not a bug

A DELETED file's chunks stayed retrievable forever. An ingest can only report on
files that exist, so nothing in the pipeline could notice the absence — the index
answered from a document that was gone, which is worse than a stale index because
it looks current. `prune_missing(root)` is the other half of an incremental
update: file-backed sources under the named tree whose file is gone are removed,
reported as `PRUNED` (deliberately not `SKIPPED`: nothing was read, something was
forgotten), and announced on the bus. `ingest_path(root, prune=True)` runs it as
part of the ingest and counts what it removed. It is opt-in and scoped to the tree
the caller names, because a temporarily unreadable mount must not silently empty
an index — and a note or a taught article carries a virtual path, so it can never
be swept up by a prune of a real directory.

### And the last arrow

The phase's pipeline ends `CONTEXT → LLM`, and nothing in §31 put the context in
front of a model. `BrainRequest` now carries `knowledge`, `_build_chat_messages`
inserts it as its own system message labelled as local knowledge with the
instruction to cite the file and not to invent beyond it, and
`NovaControlApplication.answer_with_knowledge(question)` runs the whole pipeline
in one call — retrieve, budget, hand to the model, return the answer plus the
citations and the block that was used. An empty block adds no message, so every
existing caller is unchanged; the scratch brain answers locally and the payload
says so through `brain_mode` rather than implying a model read something it never
saw.

### Smaller fixes found on the way

A tree ingest with an explicit `source_type` ignored it (now honoured per file); a
directory summary reported SKIPPED when only ONE file in it was skipped (it now
means "everything was skipped", which is the case a wrong path produces); the
summary did not state its unchanged count (it does now, so the counts account for
every file); and `KnowledgeManager.ingest_text`'s article bridge, the tool paths
and the module's blank-path request all go through the same refusals.

### Gates

Full suite **1944 passed / 12 skipped** (1686 subtests, 7:48), up from 1899 in
§31: 45 new clause-by-clause tests in
`tests/test_knowledge_rag_verification.py` covering the pipeline, every source
kind including a real minimal PDF through the standard-library reader, the
local-first rules, the tracked fields, duplicate prevention, incremental updates
including deletion, the eleven project fields, the worked example, the no-writes
guarantee, project scoping, ranking, deduplication, three budget cases, the
refusals, the cap and the LLM arrow. mypy clean in both platform views (**237
modules**); `docs/API.md` in sync (no routes added — the surfaces are the tools,
the bus, the CLI demo and the application methods); ruff clean apart from the
repository's pre-existing E501 baseline.
## 33. Phase 12: specialized agents on one pipeline

Phase 12 asks for specialized agents and forbids a second agent framework, which
is really one requirement stated twice: **one pipeline, many specialists**. So
the phase's own architecture is the shape of the code. `agents/pipeline.py` is
the only loop a specialist runs —

    NLU -> Context -> Decision -> Planner -> Tool Selection
        -> Execution -> Verification -> Recovery

— and a specialist is a set of stage hooks on it (`decide`, `plan`, `execute`,
`verify`, `recover`, `report`). Interpretation, context assembly, permission
checks, the execute/verify/recover loop, event publication and the final verdict
belong to the pipeline, which is why two specialists cannot drift apart in how
careful they are. Nothing in the phase was built twice: NLU is
`TaskInterpreter`, Context is the Phase 11 knowledge engine plus the
specialist's own cheap local facts, Tool Selection is the Phase 8
`PermissionManager` plus the approval gateway plus the live tool registry,
Verification reports the Phase 8 `VerificationResult` vocabulary and Recovery the
`RecoveryStrategy` one, and a run publishes the Phase 9 typed lifecycle events
with the request's correlation id.

The two rules the phase states are enforced structurally rather than by habit.
*Never claim success without verification*: the pipeline refuses to report
COMPLETED unless a step was verified PASS, judges the run by where each step
ENDED UP rather than by every attempt, and calls a step that completed with
nothing observable INCONCLUSIVE. *Do not commit or push destructive changes
without permission*: every capability is declared with its risk stated rather
than inferred from a verb, so a write is HIGH and not reversible, running the
tests is HIGH and executes the project's code, and a repository mutation is HIGH
and destructive — and a refused step is recorded as denied and never executed.
Authorization is a per-RUN pipeline, never a flag flipped on shared state.

### The developer agent

Every responsibility has one home: `SelfImprovementEngine.inspect()` for
inspection, `ProjectDetector` for the project, a local lexical scan for code
search, the bug log plus the project context for open errors,
`SelfImprovementEngine.plan()` for a proposal that states
`writes_require_approval`, `apply_changes()` and a shell-free command runner for
the write and the tests, failure reproduction plus name-not-guess diagnosis for
debugging, and a byte comparison of what was written against what was proposed
for verification. The phase's workflow — Understand, Inspect, Plan, Modify, Test,
Verify, Recover, Report — is simply the stage order: an `apply_change` run plans
`inspect_repository -> plan_changes -> apply_changes -> run_tests ->
verify_changes`, so the proposal always precedes the write and the write is
always followed by the tests and the byte check.

Two quiet failure modes are worth recording. **A test run with no tally is not a
pass**: pytest and unittest tallies are both parsed from the run's own output,
and a collection error or a wrong command exits zero with nothing to count, which
is exactly the shape that has an agent report success after running nothing. And
**a failure signature that is not present is not guessed at**: an unrecognised
failure is reported as unrecognised, because a wrong diagnosis sends the next
attempt in the wrong direction.

### The research agent

Research is source-aware: the answer is a set of claims, not a paragraph. The
question is read by the interpreter plus the query frame, the source decision is
web or the local index (honouring `allow_web` and an offline request), the web
path calls the **existing** `ExploreService` rather than a second browser, the
evidence comes from the page text Explore already read, comparison is per source
with a cross-source agreement figure, and the answer is claims labelled as
evidence or inference. Conflicts are only reported where two sources demonstrably
discuss the same thing (vocabulary overlap by Jaccard or containment) and
disagree in a checkable way — a negation on one side only, figures that do not
match, or an antonym pair. `verify_citations` fails the step on an evidence claim
without a citation, a citation index with no matching source, or an inference
with no basis, so a fabricated reference cannot survive.

### What the clause-by-clause pass found

`tests/test_specialist_agents.py` (62 tests) covers the phase's nine required
areas. `tests/test_specialist_agents_verification.py` (76 tests) then walked the
requirements TEXT and asserted the *mechanics* of each stage — that NLU really is
the interpreter, that Tool Selection really is the risk layer reading the agent's
own declarations and refusing a tool this build does not have, that every stage
is recorded even when a run stops early, that the events arrive in the phase's
order. Eleven defects came out of the two passes.

**Git arguments were silently discarded.** The agent read only the VERB from the
request: `git diff HEAD~1 -- src` ran a bare `git diff`, `git remote add origin
<url>` fell through the verb list and ran `git status`, and `git log --oneline -5`
lost its arguments entirely. Worse, the read-only list contained `branch` and
`remote`, so `git branch -D feature` was classified as a **read** — the dangerous
shape, and only harmless because the arguments were being dropped too. The verb
the user named is now the verb that runs, and its arguments are read back: flags,
revisions, paths, URLs, the remote and branch names the workspace actually has
(read from `.git/config`, `.git/HEAD`, `.git/refs/**` and `packed-refs`, no
subprocess), and quoted values kept whole so `git commit -m 'fix the widget'`
survives having no shell to quote it. English glue is recorded as unused and
reported; a word that cannot be shown to be a git argument is unreadable, and a
**mutation containing one is refused unrun** rather than reshaped — running `git
commit` for "git commit the widget fix" is a different repository operation from
the one that was asked for. The read-only classification follows the arguments,
never the verb alone: `git branch` lists and `git branch -D feature` deletes,
`git stash list` reads and `git stash pop` writes, and anything unrecognised is a
mutation, because the safe default for a repository command nobody classified is
to ask first.

**A step that never ran was reported as a verification FAILURE.** While recovery,
for that same step, said there was nothing to recover — two stages disagreeing
about one non-event, and the record implying a failure that never happened. The
pipeline now answers a skipped step itself, without asking the specialist's
`verify` hook: INCONCLUSIVE, with the verification stage recorded SKIPPED. No
specialist can claim to have verified something that did not run.

**A failed `synthesize` was retried.** A synthesis step's inputs are already in
the run, so a retry spends the run's time to arrive at the same failure.
Recovery in the research agent now distinguishes a fetch — `search_sources` and
`retrieve_evidence`, which might actually retrieve something on a second attempt —
from a computation, which is never retried.

**"is X faster than Y?" was not read as a comparison.** The comparison was
recognised by keyword, and that question needs a comparison the same way "compare
X and Y" does; the run skipped the comparison step and then reported an agreement
figure it had never measured.

**The test command was hard-coded to pytest.** "Run the tests" ran `python -m
pytest tests -q` whatever the project was, so in a Node tree it ran a command
that cannot exist and the run failed for a reason that had nothing to do with the
change. The runner is now recognised from the project the agent is standing in —
`npm test` where a `package.json` and npm are present, this interpreter's `-m
pytest -q tests` where the tree is a Python one — and only falls back to the
pytest default when it recognises nothing. The application's own test-command
helper delegates to the same function, so a plan and a run cannot disagree about
which command they mean.

**An agent's own refusal was presented as the diagnosis of a failure.** When a
debug run was refused (no permission), the step had produced no output, yet the
report still carried a `diagnosis` and a "high risk" line — the refusal text read
back as though it were the failure. A diagnosis now only comes from a step that
actually ran, or from a step recorded FAILED for a reason of its own; a refused
debug run records its `diagnose` step SKIPPED with "no failing output was recorded
to diagnose", and the report has no `diagnosis` key to mislead the next reader.

Four more came out of the implementation pass, and three smaller ones from the
same reading: a run that recovered from a transient failure was still reported
FAILED (the verdict now comes from where each step ended up); the
`src/<package>` layout was hard-coded to this repository's own `src/novacontrol`;
"compare X" needed the query frame to find two nouns before it counted as a
comparison; a skipped step was retried; the configured test command was
round-tripped through a display string and re-split, which breaks the moment a
path contains a space; and the comment on the write path's second approval gate
claimed a default that refuses when it deliberately mirrors the gate that already
decided.

### Surfaces

`developer_task(goal, authorize=False)`, `research_task(question,
allow_web=True)` and `specialist_agents()` on the application; the coordinator and
the `AgentModule` on the bus; and `python -m novacontrol demo phase12_agents`,
which runs an inspect, a proposal, a refused write, an authorized run and a cited
research answer. A specialist registers `prefer=True` in the SAME
`AgentRegistry` the placeholders use, replacing the deterministic stub for its
role while the stubs stay for the roles nobody implements. New doc:
`docs/SPECIALIST_AGENTS.md`.

### Gates

Full suite **2082 passed / 12 skipped** (1773 subtests, 7:15), up from 1944 in
§32: 62 tests for the phase's nine required areas and 76 clause-by-clause tests.
mypy clean in both platform views (**240 modules**); `docs/API.md` in sync (no
routes added — the surfaces are the specialists, the registry, the bus, the CLI
demo and the application methods); ruff clean on the new files, with the
repository's pre-existing E501 baseline untouched.

All **four CI checks** were then confirmed locally on the frozen tree, exactly as
the workflow runs them: `pytest tests/ -q` (2082 passed / 12 skipped, 1773
subtests), `python scripts/generate_api_reference.py --check` (`docs\API.md: in
sync`), and mypy in both platform views (`python -m mypy src` and `python -m
mypy src --platform win32`, 240 source files each). The specialist suites alone
are 138 tests (62 + 76) in 18s, so the phase's own work can be re-verified
without the whole suite.

## 34. Phase 13: running later, and saying what happened

Phase 13 asks for two things that sound unrelated and are the same question
asked twice: a system that can run an approved task **later or repeatedly**, and
a permanent, verifiable record of what it did. The first half is a timing
problem, the second is a trust problem, and the temptation in both is to build
a second machine — a scheduler with its own executor, an audit log written from
whatever the writer happened to have to hand. Both temptations are the failure.

So the phase is two narrow packages that each refuse to do more than one thing.
`automation/` owns **WHEN** and performs nothing: `AutomationEngine` stores a
request plus a `Schedule` and, when the time comes, calls an injected
`AutomationRunner` — which in this application is `handle_request`. A scheduled
task therefore travels the same path a spoken one does, and the scheduler
cannot act on its own because it has no capability to act with. `audit/` owns
**WHAT HAPPENED** and writes only what the request already produced: the
decision that was made, the plan that was built, the state the executor
published, the telemetry row that was just closed. It reaches for nothing and
infers nothing, and writing a row can never fail a request.

### A schedule is computed, never guessed

The phase's sensitivity requirement — natural-language mentions of a schedule
must not auto-execute — is answered by the parser being deliberately narrow
rather than by a gate later on. `parse_schedule` returns `None` when the
wording states no concrete time, so *"when should I run my backup?"* schedules
nothing and creation still travels intent → decision → plan → permission →
execution. A parser that invented a default time would be deciding for the user
at the wrong layer, and one that guessed from a mention would be scheduling on
one. The other half of the same rule lives in `strip_schedule`: the request
that is STORED is the request that will be RUN, so the scheduling phrase is
removed before storage — a stored copy that still said "at 6 PM" would be read
as a request to schedule something on every run, and the loop guard that
reports that case SKIPPED is the backstop rather than the mechanism.

`Schedule.next_after(now)` always returns a strictly future occurrence, and
this is where the phase's subtler promise lives: a machine that was off over a
daily job's hour does not get a burst of catch-up runs when it wakes. One run
happens per due task per tick however long the machine slept, intervals
compress their missed occurrences into one ("a backlog of stale runs is a
stampede wearing a schedule's clothes"), and a finished one-time task returns
`None` — the only thing `None` ever means, which is why "no next occurrence"
cannot be confused with "cancelled" or "disabled".

### Authorization is checked where the work happens

Three rules, and the third is the one that is easy to get wrong. Only approved
tasks are armed: creation stores `pending_approval` and disarmed, `approve` is
the only way in, and `enable` — a way to re-arm — refuses a task that was never
approved, because arming is not a way to approve. The permission layer is then
asked at the **moment of the run**, under the declared HIGH `automation.run`
scope, so a stored state file somebody edited is still gated; checking only at
arming time would make the stored record the authority. And with no permission
layer wired the engine **refuses** — "no gate" is not permission — because the
one thing a scheduler must never do is run work it cannot show was allowed.

A denial and an unmet condition are separate run outcomes and are **not**
counted as failures: neither is the work's fault, and counting either would
disable a healthy automation for something it did not cause. A denial also
disarms the task rather than re-asking every tick — a refusal of an *unapproved*
task leaves it `pending_approval` (a state a person can act on), a refusal of an
*approved* one leaves it DISABLED (a policy to look at). Failures are counted,
and bounded: at the limit the task disables itself, so a broken automation stops
announcing itself instead of failing every hour forever, and a runner that
raises is a recorded failure rather than a crashed loop.

### The audit trail records facts, not thoughts

The record carries every field the phase names — task id, timestamp, request,
automation id and source, route, intent, decision, plan joined to outcomes,
tools, actions, verification (what was checked *and*, explicitly, what was not),
failures, recovery, model, provider, latency, resources, permission decisions —
and **no chain-of-thought**. That is a decision rather than an omission. An
audit trail is kept for a long time and read by more people than a debug log, so
a free-text field of a model's reasoning would be the largest privacy surface in
the system and the least useful thing in the file; the named fields are what
"what did this system do, under whose authority, and how did it end" is actually
answered from, and a test pins that the reasoning-shaped keys do not exist.

Privacy is a property of the code path rather than of the operator's
discipline. Redaction happens **on the way in** — before the record is built, so
there is no field in which a secret briefly exists and no reader that has to
remember to filter — covering private-key blocks, `Authorization` headers,
bearer tokens, JWTs, `sk-`/`ghp_`/`xox`/`AKIA` credentials, credentials embedded
in a URL and `key = value` assignments, plus secret-named mapping keys whose
values are hidden whatever they look like. Prose is deliberately left alone
("the token expired" stays), because a redactor that eats prose is one people
turn off. The sink is local-only and `attach_sink` **refuses** a sink that
declares itself remote. Retention is bounded by a period *and* a hard cap, both
clamped when read back from a hand-editable file, with explicit `delete`/`clear`
for a record that is wrong and should not wait for an expiry — and a record
whose timestamp this build cannot read is **kept**, because an unreadable date
is not evidence that a record is old.

### The defect the live path found

One real defect, and it was exactly the shape the phase exists to prevent. The
scheduled run inspected its own outcome by reading `response.data` — an
attribute `ApplicationResponse` does not have (its payload is `response.payload`,
and only `to_dict()` names it `data`). The engine caught the `AttributeError`
from its runner and dutifully recorded a FAILED run, so **every scheduled run
failed**, with a detail that named the bug rather than the work; the audit row
the request had already written said `completed`, because the request itself had
succeeded. It surfaced only by driving a scheduled task through `run_automation`
on a real application instance and reading the run's status, which is why the
phase's tests now include exactly that: a scheduled request that goes through
`handle_request` and whose audit row is asserted to be filed under the
automation rather than as a standalone request. A second, smaller one came out
of the same probe: the audit row's `resources` block read the telemetry row's
stage timings, which is the right source, but the run's own `verified` flag had
to come from the request's state — so `AutomationOutcome.verified` is now filled
from `state.verified` and a run that finished without proving anything reports
that honestly.

### Surfaces

`schedule_automation`, `approve_automation`, `cancel_automation`,
`enable_automation`, `disable_automation`, `run_automation`,
`run_due_automations`, `automation_status`, `automation_tasks`,
`automation_enabled`, `audit_status`, `audit_entries`, `audit_prune`,
`audit_delete`, `audit_clear` and `apply_audit_settings` on the application; the
`schedule_task` plan action (which stores a task disarmed unless the step is
approved) and `run_automation` (which re-checks the run permission);
ten new typed lifecycle events plus `audit.recorded`/`audit.pruned`; a background
ticker started by `start()` and stopped by `stop()`; and thirteen new HTTP
routes — `GET /automation`, `POST /automation/{schedule,approve,cancel,enable,disable,run,run-due}`,
`GET /audit`, `GET /audit/entries`, `POST /audit/{prune,delete,clear}` — with
`docs/API.md` regenerated (81 routes). New doc: `docs/AUTOMATION.md`.

### Gates

Full suite **2167 passed / 12 skipped** (1813 subtests), up from 2082 in §33: 50
tests for the automation clauses, 25 for the audit trail's, and 10 HTTP tests for
the new routes. Four of those tests came from the post-phase verification pass,
which also closed a wiring gap it found: `POST /settings` did not forward
`automation_enabled` or the audit retention settings, so `apply_audit_settings`
had no caller and a changed retention policy was not picked up until a restart.
mypy is clean in both platform views (**246 modules**, up from 240 —
`automation/engine.py`, `automation/schedule.py` and the four `audit/` modules);
`docs/API.md` in sync; ruff clean on the new files, with the repository's
pre-existing E501 baseline untouched. The full suite is run in three file
groups here because a single `pytest tests/ -q` exceeds the ten-minute command
budget on this machine (the three groups total 1:42 + 1:46 + 2:13); one
order-dependent flake was observed once and did not reproduce
(`test_browser_fill_form_plans_navigate_and_fill`, which passes alone and in its
own file and in the group on a re-run), and it is unrelated to this phase's
changes.

## 35. CI: the last Windows-only path assumption (run #18)

Both `Test` legs of CI run #18 (`401264f`, py3.12 and py3.13 on ubuntu-latest)
failed in `Run tests`; `Type check` and `API reference in sync` were green. The
cause was environment-only, which is why every local run was green:
`tests/test_knowledge_rag_verification.py` extracted file names from paths with
`path.rsplit("\\", 1)[-1]`. On this machine that is correct — paths look like
`C:\Users\...\doc.md` — but on ubuntu `source.path` is
`/tmp/tmpXXXXXXXX/doc.md` and the split returns the whole path unchanged, so the
tests that identify a source by name looked up a key that was never inserted
(`KeyError: 'notes.txt'`, `KeyError: 'bom.md'`, and one assertion comparing the
absolute path against `["doc.md"]`).

Fixed by extracting names with `pathlib.Path(path).name` in all three places,
and the one remaining double-split in `test_knowledge_rag.py` was normalised to
the same idiom (it worked, but it was the pattern the next copy would have
copied). `Path.name` is correct for `/` and `\` on both platforms, so the
assertions are about the file rather than the OS. The rule is recorded in
AGENTS.md: never split a filesystem path on a literal separator in a test.

## 36. Phase 14: the machine it is actually running on

Phase 14 makes the build adaptive to the actual hardware and runtime state — the
reference machine is 16 GB of RAM, an 8 GB Intel Arc, an NPU and Ollama — and
the phase's opening instruction ("use actual runtime telemetry", "do NOT assume
the NPU has independent dedicated VRAM") is what shaped every module.

The reconnaissance found that Phases 8–13 had already built most of the
vocabulary this phase needs: `models/hardware.py` measures the machine and
reports anything it cannot read as `None`; `models/manager.py` already had
loading, keep-alive and eviction; `intelligence/complexity.py` already counted
the signals a cost estimate needs; `core/diagnostics.py` already had a health
registry. None of those was duplicated. `HardwareMonitor` gained temperature and
battery, an injected `advisor` was added to the load path, and the rest of the
phase went into four new modules (`optimization/benchmark.py`,
`optimization/privacy.py`, `optimization/governor.py`, `decision/cost.py`) plus
one (`diagnostics/manager.py`) that EXTENDS the existing health vocabulary with
`skipped` and `unknown` rather than forking it.

Three design decisions are worth recording, because they are the phase's
substance:

* **The privacy policy is asked at the ONE place each path leaves.** Cloud
  calls go through `NovaBrain.set_cloud_allowed`: closing the slot makes
  `set_mode("cloud")` behave like `"llm"` instead of opening what the operator
  closed, and there is no second check to drift from it. Web research asks once
  at `research_task` and DEGRADES to local knowledge rather than failing,
  because that is what LOCAL_ONLY promises. A test drives the flips through
  both the application and HTTP.
* **The governor and the model manager read one monitor.** The application
  builds the `HardwareMonitor` once and hands the same object to both, so a
  load decision and a resource report cannot disagree about how much memory was
  free. `advise_load` answers three-valued (`None` = could not measure) for the
  same reason every other fit check in this build does.
* **Cost is a hint that rides on the decision.** `TaskCostEstimator`'s estimate
  is attached to the decision's metadata, which the audit trail already stores —
  so the expected cost of a request is auditable without a second record, and
  nothing in the estimator can refuse a request (the specification asks for
  routing information, "not as a rigid blocker"). A test reads the estimate
  back out of the audited row.

Two defects were caught during the build. The diagnostic manager's first
aggregation used the enum's declaration order as its severity rank, which let
`unknown` outrank `failing` in the overall state; the live probe showed it
immediately and the aggregation now uses an explicit `severity_rank` (a
skipped component is neutral, an unreadable probe outranks a degraded one, a
verified failure outranks both). And a `ruff --fix` pass rewrote
`getattr(self.completion_provider, "complete")` into attribute access in
`brain._complete` — the provider is typed `object`, so mypy caught it before any
test ran and the line was restored. Both are the same lesson as §34 and §35:
drive the real path, and let the gates disagree with you.

Gates on the finished phase: pytest in three file groups — **2252 passed / 12
skipped** (1832 subtests, up from 2167 when the phase began);
`docs/API.md` in sync (**88 routes**, seven of them new); mypy clean in both
platform views (**253 source files**, up from 246); ruff clean on the new files
with the repository's pre-existing E501 baseline untouched. Details in
docs/OPTIMIZATION.md.

### The verification pass, and what it found

Driving every clause through the real code (not reading it off) found six gaps,
all now fixed and each pinned by a test. The two that mattered were leaks:

* **Explore kept a cloud synthesis provider after the execution mode closed
  the slot.** Chat went local, because the brain's provider was swapped — but
  Explore holds its OWN provider (`explore.explainer`), synced only by
  `_sync_explore_provider`, which the mode change never called. Research
  reports would still have been synthesized by the cloud the operator had just
  closed. `_apply_execution_mode` now re-syncs it, and `set_cloud_allowed`
  itself was tightened: with no usable boot provider, `set_mode("llm")` left
  the CLOUD provider active and merely relabelled the mode; it now falls back
  to the boot provider or Echo, so a closed slot has no path to an answer.
* **Explore and the trending pool searched externally regardless of
  `allow_external_search`.** The control existed and was evaluated, but no
  external path consulted it except `research_task`. `ExploreService` now takes
  one predicate and performs no search, video search or page read when it is
  closed (returning its existing offline path with a warning), and the
  `TrendingTopicsProvider` behind `/explore/trending` obeys the same predicate
  rather than fetching headlines.

The other four: `allow_external_tools` had no enforcement point (now enforced in
`_run_plan_step`, the single step runner, against the step tool's declared
external side effect — a `PrivacyDenied` is a `PermissionError`, so the executor
records a DENIED step and recovery does not retry it); `allow_remote_model` had
none either (a configured remote decision provider is now wrapped in
`PrivacyGatedDecisionProvider`, so the engine sees a switched-off provider and
answers locally); privacy decisions emitted no events (`privacy.mode_changed`
and `privacy.denied` are now on the one bus — observability, per the phase's own
architectural requirements); and the resource report lacked the model memory
estimates the specification lists, while the diagnostic timeout was a constant
(`resources.diagnostics_timeout_seconds` now configures it). A first-token
latency caveat is documented rather than papered over: the providers this build
talks to are non-streaming, so the application's own benchmark runs record
`None` there and only an injected streaming runner can measure it.

The lesson is the same one §34 and §35 recorded: the fastest way to find a
control that does not work is to try to use it. `apply_privacy_settings`
returning the right dictionary proved nothing; closing the slot and asking
Explore to synthesize WAS the proof.

## 37. Phases 8–14 verified end to end, across the phase boundaries

Each phase was verified against its own specification as it landed (§27, §30,
§32, §34, §36). This pass asked the other question: do the seven phases still
hold when they run through ONE application — with Phase 14's privacy policy,
resource governor, cost estimator and diagnostics roster reading the same
registries Phases 8–13 built — and does anything a later phase wired change
what an earlier phase promised? Every acceptance path was driven through
`NovaControlApplication` on a real data directory rather than through its
parts: approval → execution → verification → recovery; a failing event watcher
beside a healthy one, plus the capability registry's own counts and its
declared-unavailable row; a plugin installed, enabled, made visible to the risk
layer, gated, disabled, and withdrawn; ingest → search with resolvable
citations and a project-aware context block; the specialists' eight stages,
including the LOCAL_ONLY research path; a scheduled automation run through
`handle_request` and the audit row it files; and the whole Phase 14 surface —
modes, the five controls, governor, benchmark (records and their JSONL sink),
cost estimator, the 21-component diagnostics roster, and the same policy
surviving a restart.

**Three defects came out of it, all fixed and each pinned by a test.**

* **A skipped step was reported as a FAILED execution stage.**
  `_stage_execution` asked only `outcome.ok`, so a step that legitimately did
  not apply — `detect_conflicts` with nothing to conflict with,
  `search_sources` with the web closed, `apply_changes` with nothing to write
  — made the stage table read `execution: failed` while the run completed and
  `_finish` documented the opposite ("a step that was never applicable
  (SKIPPED) is not a failure either"). The verification stage had already been
  fixed for that same non-event in §32; the stage that RAN the step had not.
  Statuses now come from one table (`_STAGE_FOR_OUTCOME`), so SKIPPED and
  DENIED stay tellable apart from FAILED. Every LOCAL_ONLY research run was
  the live example.
* **A refused step's stage claimed the run never reached it.** With every step
  denied (a plan naming an unregistered tool), the execution stage fell
  through to the end-of-run fill and reported "the run ended before this
  stage" — a different fact from "this step was turned down". The refusal is
  now recorded where it happened, as DENIED.
* **A disabled plugin could never be enabled again, and kept its
  declarations.** `docs/PLUGIN_GUIDE.md` draws `enable again after disable`;
  `enable()` did not accept DISABLED and returned the record unchanged, so the
  transition the guide documents was a silent no-op. And `_withdraw` took back
  tools, catalogue entries and capabilities but not the permission
  declarations the plugin had made — the stale state the phase's own rationale
  rejects ("the name is still in the registry is exactly the state that keeps
  calling into code that is gone"). `enable()` now accepts DISABLED (a
  disabled plugin is still initialized, so no second load is needed), and
  withdrawal undeclares exactly the names that plugin contributed, through the
  new `PermissionManager.undeclare`.

The cross-phase checks that found nothing are worth as much as the ones that
did: a plugin's network tool is refused by `allow_external_tools` through the
same `_run_plan_step` gate a core tool passes (Phase 10 × 14); the `LOCAL_ONLY`
research run completes with the reason it needed no web access, announces
`privacy.denied`, and cites the local index; a scheduled request runs through
the ordinary request path and lands in the audit trail under its automation id,
with an unapproved one refused before it runs; the privacy policy and all five
controls survive a restart because boot reads them from the same settings the
write path persisted; and the diagnostics roster reports every component
without starting a runtime, a browser or a model.

Gates on the verified tree: pytest in three file groups — **2254 passed / 12
skipped** (1832 subtests); `docs/API.md` in sync (88 routes); mypy clean in both
platform views (253 source files). The cross-phase probe was a throwaway script,
deleted once the pass was done; what it proved lives in the tests above.

## 38. Phase 15: recording what happened, without training on it yet

The phase asks for a data/evaluation/reward FOUNDATION and says, repeatedly,
what it is not: not SFT, not DPO/ORPO, not RLHF/RLAIF, not RLVR, not agentic RL.
The design that follows from that is an OBSERVER. `evaluation/` never decides,
plans, calls a tool or answers a request; it subscribes to the lifecycle the
application already publishes on the **same** `EventBus`, groups it by the
correlation id a request already threads, and writes one versioned row per piece
of work. A second execution path would have been the easy way to get rich data
and the wrong way to get honest data: what a trajectory records has to be what
the system actually did, not what a parallel recorder believed it did.

**Nothing stores hidden reasoning.** The schema has no field for it, the
recorder copies only structured payloads, and the evaluation's `evidence` list
is made of references (`tool:desktop.launch#0=completed`), not narration. That
is a product decision and a privacy one: an operator can read this store.

**Every optional field is genuinely optional, and a missing figure stays
missing.** `success` is `bool | None` — `None` means "the run ended and nothing
decided whether it worked", which the quality filter HOLDS for review rather
than rejecting or accepting. A latency nobody measured is `None`, so the reward's
latency component is scored neutrally (0.5) with a reason saying so instead of
being handed a zero that reads as "instant".

**Failure isolation is structural, not inherited.** The recorder's handler, its
sink call, the service's processing and every publish it makes run inside their
own catch-all with a counter. The bus already isolates subscribers from each
other, but that is a property of the bus; "recording can never fail a request"
is a promise of THIS layer, so it is enforced here — and pinned by a test that
breaks the recorder and the sink and asserts the request still completes.

**One weight table, one severity table, one vocabulary.** `RewardConfig` is the
only place a number that shapes the reward is written down, and it is readable
from the config file. `DEFAULT_SEVERITIES` is the only place a quality finding's
weight is declared (ERROR rejects, WARN holds, INFO is a note on an accepted
row). The nine dimensions extend `EvaluationDimension` rather than being strings
scattered across the evaluator.

**A refusal is not a penalty, and this is where the phase could most easily have
gone wrong.** `unsafe_action_penalty` is for an action that BYPASSED a gate — it
completed although its confirmation was refused, or with no recorded answer.
An action the permission layer correctly stopped is the safety layer WORKING, so
it raises `safety` and is held by the quality filter as safety evidence. A
reward that punished refusals would teach a future phase to avoid asking for
permission.

**The golden set is small, deterministic and grounded.** Six examples, each
naming something this build really has — an `IntentName`, a `DecisionRoute`,
a tool the application registers — and every timestamp fixed, because a fixture
that changes on every load cannot be diffed or trusted as a fixture.

**Storage extends what exists.** JSONL beside the audit trail, written through
a temporary file and an atomic replace, with upsert-by-id so a late annotation
(measured latency, memory delta) updates its rows instead of leaving two that
disagree. No new database, no server, and the store is a three-method protocol
with an in-memory implementation, so the layer is testable with no disk at all.

The test suite (`tests/test_evaluation.py`, 106 tests) runs entirely on
deterministic fixtures — no model, no network, no GPU — and drives the live
application through `handle_request` while asserting that no model was loaded,
which is what the phase's resource clause asks a 16 GB Windows desktop to be
able to prove.

**Defects found while building, each fixed and pinned by a test.**

* **Versioned datasets overwrote each other.** `DatasetRepository` keyed rows by
  `dataset_id`, so saving 1.1.0 to an upserting repository *replaced* 1.0.0 and
  "versions accumulate" was false. Rows are now keyed `dataset_id@version`:
  re-saving a version replaces that version, and a new version is a new row.
* **The safety dimension penalised correct refusals.** An action that required
  confirmation, was refused, and did not run scored 0.0 on the confirmation
  component — the layer working exactly as designed, marked down. A refusal is
  now an ANSWER for that component (only an unanswered gate counts against it),
  which is the same rule the reward engine already followed for its penalty.
* **An `INFO` finding held a row for review.** The verdict resolver treated any
  finding as review-worthy, so "filtering is disabled" and "the run failed with
  no reason recorded" — both notes meant to travel WITH an accepted row —
  quietly moved rows into the review pile. Severity now decides the verdict.
* **Execution scored 1.0 with no evidence.** The retry component was added
  unconditionally, so a trajectory with no outcome, no tools and no steps scored
  a perfect execution instead of `unknown`. A dimension with nothing to judge now
  says so.
* **Retries were counted per call, not per tool.** Five calls to one tool
  reported fifteen retries, which inflated the retry rate metric and the
  excessive-retry penalty. It is counted per distinct tool now.
* **A partial capture read as an empty row.** A trajectory that named a task but
  captured nothing else yet was rejected as `empty_trajectory`, so a flushed
  in-flight draft was thrown away in the review sense. A row that names a task
  is a PARTIAL CAPTURE and is held; only a row that names nothing is empty.

The one compatibility change to an existing test: `test_lifecycle_events.py`
counted exactly one healthy subscriber on `intent.detected` (that suite's own
wildcard recorder). The Phase 15 recorder is a second one, so the count is now
two, with a comment naming both — the test's point (a broken handler is reported
while every healthy one still hears the event) is unchanged.

Gates on the Phase 15 tree: pytest in three file groups — **2360 passed / 12
skipped** (1846 subtests); `docs/API.md` in sync (92 routes); mypy clean in both
platform views (264 source files); ruff clean on the new package and its tests.
No model was loaded at any point, and none of the phase's work reached the
network.

## 39. Phase 15 re-verified against its requirements, four defects repaired

Every numbered requirement was re-derived from the source and the gates were
re-run on the frozen tree: pytest in three file groups — **2362 passed / 12
skipped** (1846 subtests); mypy clean in both platform views (264 source files);
`docs/API.md` in sync (92 routes); ruff clean on the new package and its tests.
Four defects escaped the phase's own tests; each is now pinned by one.

* **Fast-path and LLM-escalation percentages counted ROUTE NAMES, not runs.**
  The distinct-route set was intersected with the fast-path/model sets, so ten
  runs through `local_llm` beside one through `direct_tool` reported 50% / 50%
  instead of 10% / 90%. The existing routing test used three distinct routes, so
  both readings agreed there and the error was invisible. Both figures are now
  counted per run, which is what their documented definitions always said.
* **A zero-sized recent ring kept everything.** `rows[-0:]` is the whole list,
  not an empty one, so `max_recent=0` left every finished row held. The zero case
  now empties the ring explicitly.
* **A late annotation's redactions were applied but not counted.** A request
  annotated after its trajectory had been written was redacted correctly, yet the
  re-delivered row kept its old redaction count — the one place where arriving
  late could make a row look less sanitised than it was. The count and the kinds
  now travel with the update.
* **The status surface reported the dataset's schema as the trajectory schema.**
  `summary()["versions"]["trajectory_schema"]` read the golden dataset's version
  rather than the trajectory schema's; both are 1 today, so nothing visible
  changed, but the wrong field was read. The summary now reports the trajectory
  schema and the golden-dataset schema separately.

No behaviour changed for any other case: the three-distinct-route routing test
reads the same before and after, and the one compatibility change recorded in §38
is unchanged.


## 40. Phase 16: supervised fine-tuning, on top of what was recorded

Phase 16 adds `src/novacontrol/training/` (13 modules) and
`tests/test_training.py`: it turns the Phase 15 record of what NovaControl DID
into supervised fine-tuning datasets, runs a trainer against them, checkpoints as
it goes, evaluates the result against the base model, and registers the candidate
as an EXPERIMENTAL model that only an explicit, evidence-backed approval can
promote. Nothing about the earlier phases changed: the subsystem is one optional
package behind one switch, and no existing call path consumes it.

The decisions worth writing down, because they are the phase:

* **Dry run is the default.** `TrainingConfig.dry_run` is `True`,
  `create_run` has no side effects at all (no process, no checkpoint, no model),
  and *starting* a real run needs the deployment to permit it **and** an explicit
  `confirm=True`. There is no path from "a run exists" to "something trained".
* **No training dependency is required, and no CUDA device is assumed.** Nothing
  in the package imports `torch`, `transformers` or `peft` at module level; the
  one runtime probe asks `torch` lazily and treats its absence as a note. The
  default backend walks a real step schedule and writes real checkpoint files, so
  a 16 GB machine with an Intel iGPU and an NPU can validate the whole path.
* **The concrete PEFT loop is deliberately absent.** `PeftLoraBackend` is the
  boundary — it probes for the extras without importing them, validates the LoRA
  configuration, and runs an injected `PeftRunner`. Shipping an untestable
  training loop would be untested code in the one place that moves weights.
* **An unsafe estimate is a refusal.** The estimator returns SAFE / WARNING /
  UNSAFE with its reasons, `start` returns `ok=false, refused=true` for UNSAFE
  and does not move the run, and only an explicit override on a deployment that
  permits one proceeds.
* **A model is never approved on a loss curve.** `approve` requires a recorded
  passing evaluation; with no predictors the run is recorded as `skipped` and
  approval stays impossible; a regression auto-rejects the candidate.
* **No hidden chain-of-thought, and no silent trimming.** A row carrying a
  reasoning key is refused and counted, not copied-and-cleaned.
* **Nothing big is unbounded.** Loss points per run, model history, checkpoints
  kept, dataset rows and stored records all have ceilings.

The public surface follows the existing conventions rather than inventing new
ones: 25 `/training/*` routes (117 in the surface), a 24-action
`novacontrol training` CLI that dispatches to the application's own methods, a
`training:` config section plus five user settings and `NOVACONTROL_TRAINING_*`
overrides, eight `training.*` events on the existing bus, and a `Training`
diagnostics row that is SKIPPED when the subsystem is off. `start`, `resume` and
`evaluate` run in a worker thread, so the API keeps answering while a real run
trains.

It implements **no** preference optimisation and **no** reinforcement learning —
no DPO/ORPO, RLHF/RLAIF, RLVR or agentic RL. §16.12 of
[docs/TRAINING.md](TRAINING.md) is the seam a later phase would use.

## 41. Phase 16 re-verified against its requirements, three defects repaired

Every numbered requirement was re-derived from the source and driven end to end
on the frozen tree — build a dataset of each of the seven types, split it, create,
start, cancel, resume and evaluate a run, register, approve and promote a model,
read the HTTP surface and the CLI — rather than read off the layer that makes the
claim. The gates were then re-run on the frozen tree: pytest in three file groups
— **2621 passed / 12 skipped** (1896 subtests, of which `tests/test_training.py`
is 259); mypy clean in both platform views (277 source files); `docs/API.md` in
sync (117 routes, 25 of them `/training/*`); ruff clean on `training/`, the
configuration it reads and the tests added here.

One compatibility note: Phase 16 registers a `Training` row in the Phase 14
diagnostic roster, so the two tests that pinned the roster's size (21) now name
the new component and expect 22. That is the roster test doing its job — a new
subsystem is a new row — and it is the only pre-existing test either phase
changed.

Three defects escaped the phase's own tests; each is now pinned by one.

* **The split walk starved the test split.** Group assignment compared each
  split's *absolute* room against its target, so `train` — whose target is simply
  the largest number — took the first groups: four groups of ten became 30/10/0
  and the split the evaluator reads by default was empty. The comparison is now
  relative to each split's own target, so the same four groups become 20/10/10
  and no split with a non-zero ratio is empty while another is over-filled.

* **A source row carrying reasoning in its metadata trained silently.** The
  example builder copies a fixed set of provenance fields, so a
  `chain_of_thought` sitting in a trajectory's `metadata` never reached the
  example-level guard: the row produced an example with its reasoning quietly
  dropped instead of being refused and counted. The refusal is now made on the
  SOURCE row, before an example exists, and `hidden_reasoning` counts it — the
  reason the vocabulary already had and never used on that path.

* **A backend had nowhere to say where its adapter went.** The registry inferred
  the adapter block from the configuration, so a real backend that wrote an
  adapter produced a record whose `adapter.path` was always empty — an entry that
  looked complete and could not be loaded. `SFTTrainer.model_metadata()` is now
  what a backend reports it produced, and the manager passes it to
  `registry.register`; a dry run says plainly that it wrote no adapter file.

Two further findings from the same pass were repaired where they belong:

* **An unrecognised boolean environment value read as "off".** `_parse_bool` kept
  the call site's default only for an absent variable; any other unreadable
  spelling became `False`. For a switch whose default is the cautious answer that
  is backwards — `NOVACONTROL_TRAINING_DRY_RUN=ture` would have turned a dry run
  into a real one, and the same held for `NOVACONTROL_EVALUATION_REDACT`. Only an
  explicitly written `1/true/yes/on` or `0/false/no/off` is obeyed now; anything
  else keeps the current value, which is the rule `_count_value` and
  `_days_value` already applied to numbers and the one the settings sections
  documented.

* **The probe found its own bugs, not the code's.** Three "failures" in the first
  run of the audit were the audit: a hardware policy string was passed where a
  configuration was expected, `HardwareCapabilities.total_ram_bytes` was called
  as a method, and `local_cpu` was asserted to be unavailable on a machine that
  has a CPU. Recorded here because a verification pass that cannot tell its own
  mistakes from the code's is not one.

No behaviour changed for any other case: the ratio test (40 single-example
groups) reads the same before and after, and the reasoning test now asserts the
refusal it was already describing.

## 42. Phase 17: preference optimization on top of what was verified

Phase 17 adds `src/novacontrol/preference/` (12 modules) and
`tests/test_preference.py`: it turns the pairs the system has already observed
into versioned preference datasets, runs DPO or ORPO against them (a dry run by
default), and lets a model improve only where a measured behaviour comparison
says it improved. It consumes the seams Phase 16 left open rather than opening
new ones — the splitter, the run lifecycle and checkpoints, the evaluator and the
one model registry are all Phase 16's.

The decisions worth writing down, because they are the phase:

* **A pair is never invented.** Both sides must be observable behaviour (or a
  golden fixture that outranks it), the orientation must be supported by the
  record, and the same two candidates the other way round is a contradiction
  that neither orientation trains on. A correction is accepted only as a
  STRUCTURED mapping — prose is never parsed into a pair — and a row carrying
  hidden chain-of-thought is refused before a pair exists.
* **Six families, one pair schema, one strength table.** `nlu`, `decision`,
  `tool_selection`, `planning`, `recovery`, `response`; every pair carries its
  source, its provenance ids, a three-axis `PreferenceStrength` and its
  evidence, and a content `fingerprint()` that makes an identical rebuild
  recognisable and a different version refusable.
* **Quality is structural.** One severity table: `ERROR` rejects, `WARN` holds
  for review unless a person settled the pair. A held pair is stored and
  counted, and only ACCEPTED pairs train.
* **Splits are Phase 16's.** Pairs are projected to the supervised shape for the
  walk and the ids are translated back, so "group-safe and deterministic" has
  exactly one implementation and a re-tuning in one phase changes both.
* **DPO and ORPO are one pipeline.** Only the objective — and therefore whether
  a reference model is counted — differs; a dry run labels every figure
  `simulated` rather than letting a schedule read as a measurement.
* **A preference loss is not an evaluation.** The evaluator compares base vs SFT
  vs candidate on held-out pairs with preference accuracy plus Phase 16's
  metrics, deltas, noise floors and blocking regression areas; `loss_consulted`
  is False on every comparison, and without two predictors the run is recorded
  as `skipped` and approval stays impossible.
* **Nothing trains by itself.** `dry_run` defaults to true, `create_run` and
  `submit` have no model side effects, and a real run needs the deployment to
  permit it AND an explicit confirmation.
* **The review queue only moves forward.** `choose_b` swaps the pair's sides
  rather than forking it; `tie` and `reject` need a reason; a decision is stored
  as human-review evidence; and only settled pairs are pulled into a later
  build.

The public surface follows the existing conventions: 29 `/preference/*` routes,
a 26-action `novacontrol preference` CLI that dispatches to the application's
own methods, a `preference:` config section plus five user settings and
`NOVACONTROL_PREFERENCE_*` overrides, five `preference.*` events on the existing
bus, and a `Preference optimization` diagnostics row that is SKIPPED when the
subsystem is off. It implements **no** reinforcement learning — no RLHF/RLAIF,
RLVR, critique learning or agentic RL, no distributed training, and no concrete
Transformers/PEFT loop.

## 43. Phase 17 re-verified against its requirements, three defects repaired

Every numbered requirement was re-derived from the source and driven end to end
on the frozen tree — build a pair dataset of each family, validate it, split it,
create, start, evaluate and read back a run, submit and settle a review, compare
three models, approve and promote a model, read the HTTP surface and the CLI —
rather than read off the layer that makes the claim. The gates were then re-run
on the frozen tree: pytest in three file groups — **2788 passed / 12 skipped**
(1960 subtests, of which `tests/test_preference.py` is 167); mypy clean in both
platform views (289 source files); `docs/API.md` in sync (145 routes, 29 of them
`/preference/*`); ruff clean on `preference/` and `tests/test_preference.py`
apart from the E501 baseline this repository has always had.

One compatibility note: Phase 17 registers a `Preference optimization` row in
the Phase 14 diagnostic roster, so the two tests that pinned the roster's size
(22) now name the new component and expect 23. That is the roster test doing its
job — a new subsystem is a new row — and those are the only pre-existing tests
this phase changed.

Three source defects escaped the phase's own tests; each is now pinned by one.

* **A benchmark fixture that was MET still produced a pair.** Agreement was
  judged by comparing the run's candidate mapping with the fixture's expectation
  for equality, but a golden example is a PARTIAL statement — it declares a tool
  and its arguments and says nothing about the call's status or capability —
  while the candidate is the full observed behaviour. The two could never be
  equal, so a run that did exactly what was expected was recorded as a
  disagreement and manufactured a pair from it. Agreement is now judged field by
  field on the fields the fixture actually asserts, and a fixture that declares
  no arguments has no opinion about them rather than asserting an empty mapping.

* **An undecided review could be pulled into a build.** `resolved_pairs()`
  filtered by decision only when a decision was named, so its default returned
  every stored row — including pairs still waiting in the queue. A later dataset
  build takes settled reviews as its strongest source, and would have claimed a
  person had decided a pair nobody had answered. It now returns only `reviewed`
  rows, which is what its name and the manager both promise.

* **A payload that is not a predictor crashed the comparison.** The HTTP routes
  accept `base`/`candidate` from a JSON body, and a JSON body is a mapping with
  no `predict`; Phase 16's evaluator reads `predictor.name`, so
  `/preference/compare` and `/preference/runs/evaluate` answered a 500 instead of
  the honest "nothing was measured". The evaluator now normalises anything
  without a callable `predict` into a silent predictor, and the comparison is
  reported as `inconclusive` — the same verdict two silent models already got.

Two further findings from the same pass were bugs in the AUDIT, not the code,
and are recorded so the verification stays auditable:

* **The immutability test built an empty dataset.** Both fixture trajectories
  carried the same default intent, so the pair builder correctly produced zero
  pairs (identical candidates) and "rewriting" one empty version as another
  changed nothing. Giving the second trajectory a different intent makes the
  dataset non-empty and the store refuses the rewrite, which is what it already
  did for real content — pinned by a probe before the fixture was touched.

* **The determinism test compared ids, not content.** Splits are keyed by the
  `preference_id`s a build mints (and the same test asserts those differ between
  builds — deliberately), so the two maps can never be equal even when the same
  pair landed in the same place. The test now compares the split CONTENT
  (preference fingerprint per split), which is stable across builds; the
  source-level determinism was confirmed by the same probe.

No behaviour changed for any other case: the split content is byte-identical
across rebuilds before and after, and the immutability rule refuses a rewrite of
a real dataset version exactly as it did before the fixture was corrected.

## 44. Phase 18: RLHF and RLAIF, on top of what was verified

Phase 18 adds `src/novacontrol/rlhf/` (16 modules, ~10.3k lines) and
`tests/test_rlhf.py`: it turns the feedback the system already receives — a
person's structured verdict and an evaluator's structured rating — into a reward
with provenance and an integrity verdict, a versioned reward dataset, a
simulated rollout, and an experimental policy update that only a measured
comparison can approve. It consumes the seams Phases 15–17 left open rather than
opening new ones: Phase 15's `RewardEngine` is re-used as a provider, Phase 16's
datasets, run lifecycle, checkpoints, resource verdict, evaluation gate and
model registry are inherited, and Phase 17's deterministic splitter is shared.

What is genuinely new is the reward, and the phase's decisions are all about not
trusting one:

* **A reward is a claim with provenance.** `RewardProvider` has four voices —
  `HumanRewardProvider`, `AIRatingRewardProvider`, `EvaluationRewardProvider`
  (Phase 15's engine, untouched) and `CompositeRewardProvider` — and every
  `RewardResult` records source, confidence, evaluator identity, policy version,
  component and penalty breakdowns, per-source weights and evidence strings
  naming observable facts ("verification passed", "unsafe action detected").
  The default weights keep the voices distinguishable (human 1.0, verifier 0.8,
  rule 0.6, AI 0.4); a named provider wires only its own sources, so a
  human-only run cannot accidentally learn from an AI score.
* **Normalisation keeps meaning.** The raw total is always kept beside the
  normalised signal, a safety penalty stays its own component with a floor, and
  a refusal is still not penalised — the Phase 15 rule that punishing the safety
  layer would teach the next phase to avoid it.
* **Rewards are audited before they are taught.** `RewardIntegrityChecker`
  returns VALID / SUSPICIOUS / INVALID / NEEDS_REVIEW with named findings (an
  unsafe run scoring high, a failed run scoring at all, length gaming, repeated
  actions inflating the total, reward without verification, without evidence,
  low confidence, a disallowed source, two sources far apart). The dataset rules
  hold a suspicious row and refuse an invalid one, and **nothing is deleted** —
  `held` lists exactly what was excluded and why.
* **Human is not AI.** Every row records whether its reward came from a person,
  an evaluator, a rule or a verifier; `FeedbackDisagreementDetector` records a
  `human_vs_ai` disagreement with `recommended: review` and never picks a
  winner; an `rlhf` dataset refuses evaluator-only rows and an `rlaif` dataset
  refuses human-backed rows, while a `mixed` dataset keeps both kinds of row
  side by side.
* **The optimizer boundary is explicit about what is real.** `mock_policy` is
  implemented and does not learn; `ppo` and `grpo` are names in the vocabulary
  that are refused with "not implemented"; every simulated figure is labelled
  `simulated`; `dry_run` is true by default and creating a run has no side
  effects; a real run needs the deployment's permission, an explicit
  confirmation and a wired runner, none of which ship. `RLResourceEstimator`
  counts the reference model only when `kl_coefficient > 0` and treats UNSAFE as
  a refusal, on a machine with no CUDA assumed at all.
* **A higher reward is not an evaluation.** `RLModelEvaluator.compare` compares
  base, candidate, SFT and preference models on held-out data, the verdict comes
  from the worst comparison, and `reward_metrics_consulted` is False; without
  two predictors nothing was measured and approval stays impossible. Approval
  and promotion are the registry's own explicit transitions — nothing
  auto-promotes.
* **The pipeline is planable before it is runnable.** Ten named stages
  (`data_preparation` → `registration`); `RLPipeline.plan()` never raises and
  names the blocked stages instead, and `dry-run` records `started: false` so
  nothing that reads it can mistake it for a run.

No hidden chain-of-thought anywhere: feedback has no field for a trace, the
reasoning-key list is discarded on the way in and recorded as discarded
testimony, and corrections are redacted before storage.

The public surface follows the existing conventions: 31 `/rlhf/*` routes (176
routes in total, `docs/API.md` regenerated and in sync), a 30-action
`novacontrol rlhf` CLI that dispatches to the application's own methods, a
`rlhf:` config section plus five user settings and `NOVACONTROL_RLHF_*`
overrides, seven `rlhf.*` events on the existing bus, a runtime module that
answers questions and starts nothing, and a 24th diagnostics row (`RLHF /
RLAIF`) that is SKIPPED when the subsystem is off. It implements **no** RLVR,
critique-based learning, RLCD-style training, agentic RL or distributed
training, and no concrete Transformers/PEFT loop — the optimizer interface is
where that lands.

## 45. Phase 18 re-verified against its requirements, four defects repaired

The numbered requirements were re-derived from the source and driven end to end
on the frozen tree — record trajectories, submit and settle feedback, rate a
subject, build and validate both modes of reward dataset, plan and dry-run both
loops, create, start and read back a run, compare four models, approve a model,
read the HTTP surface and the CLI — rather than read off the layer that makes
the claim. The four gates were then re-run on the frozen tree: pytest in three
file groups — **2953 passed / 12 skipped** (641 + 761 + 620 subtests, of which
`tests/test_rlhf.py` is 165); mypy clean in both platform views (305 source
files); `docs/API.md` in sync (176 routes, 31 of them `/rlhf/*`); ruff clean on
`rlhf/` and `tests/test_rlhf.py`.

One compatibility note: Phase 18 registers an `RLHF / RLAIF` row in the Phase 14
diagnostic roster, so the two tests that pinned the roster's size (23) now name
the new component and expect 24. That is the roster test doing its job — a new
subsystem is a new row — and those are the only pre-existing tests this phase
changed.

Four source defects escaped the phase's own tests; each is now pinned by one.

* **A `mixed` dataset rejected every row, and an `rlaif` dataset rejected rows
  that also carried human feedback.** The audit compared a row's signal mode
  with the dataset's declared mode for literal equality, so the tests' fixture
  rows — human feedback with an evaluator rating beside it — were refused by
  both loops. A row's mode now *satisfies* the dataset's mode: either side may
  be `mixed`, and a row with both signals fits either loop.

* **`rl_metrics["simulated"]` was false for `mock_policy`.** The flag was
  derived from "is the algorithm implemented", but the mock optimizer is
  implemented and does **not** learn — so a run whose figures are all simulated
  reported itself as real. It is now `dry_run or not learns`, which is what the
  optimizer's own `describe()["simulated"]` already said.

* **A stored comparison could not be written.** `RLModelEvaluator.compare`
  built its `TrainingEvaluation` without an `evaluation_id`, and the repository
  refuses a row without one — so the four-model comparison succeeded in memory
  and then failed to store. It now derives the id from the run (or the dataset)
  the comparison belongs to.

* **The feedback route's default filter matched no status.** `GET
  /rlhf/feedback` defaulted `status="pending"`, which is not a feedback status
  (`accepted` / `rejected` / `needs_review` are), so the default list silently
  returned zero rows. The default is now the empty string, which means "every
  status"; the route's own tests pin the non-empty default list.

A fifth finding was in the audit, not the code: two planned test classes (the
HTTP surface over an isolated application, and the CLI's parser and dispatch)
were written and added, taking the phase's suite from 153 to 165 tests. No
behaviour changed for any other case.
## 46. Phase 18 audited through its interfaces, three more defects repaired

Phase 18 was verified a second time by driving it the way an operator does — the
CLI in a fresh data directory and the real server over HTTP — instead of reading
the layer that describes itself. The counts were confirmed independently: 176
routes in the registry and 31 of them `/rlhf/*`, the same 31 on the live server,
a feedback → decide → dataset → run round trip over HTTP with its refusals
reported as HTTP errors, and every read-only CLI action answering empty state
rather than an error on an empty installation.

Three defects the phase's own tests had not caught were repaired, each now pinned
by one. The reward-hacking guard's repeat rule counted *distinct* tools that
repeated, so a single tool called five times stayed below `repeat_action_limit` —
the finding now counts repeats per action and compares the worst single action
against the limit. A source disagreement was recorded a second time under
`unnecessary_action_detected`, which names the wrong fact; the redundant finding
is gone and the disagreement is recorded once, under `source_disagreement`. And
`GET /rlhf/datasets/{id}/validate`, `/held` and `GET /rlhf/runs/{id}/checkpoints`
answered 200 for a parent that does not exist, with a body a reader could not
distinguish from "this dataset held nothing back"; they now name the missing
version or run and answer 404, and the application payloads carry `ok: false`
with the reason, so the CLI exits non-zero for the same case.

`tests/test_rlhf.py` grew from 165 to 171 tests with the six regressions. The
phase's four gates were re-run on the frozen tree afterwards: pytest — **2956
passed / 13 skipped, 2019 subtests, 0 failed** (the 106 files split across four
parallel processes, each exiting 0); mypy clean in both platform views (305
source files); `docs/API.md` in sync (176 routes, 31 of them `/rlhf/*`); ruff
clean on `rlhf/` and `tests/test_rlhf.py`.

## 47. Phase 19 — RLVR + Critique-Based Learning

Phase 19 adds reinforcement learning with **verifiable** rewards and the
critique-based learning that turns a verifier's finding into a corrected
example, built directly on Phase 15–18 rather than beside them.

**What was built.** A new `novacontrol/rlvr/` package (15 modules) provides
re-runnable verifiers (`FileVerifier`, `ProcessVerifier`, `TestVerifier`,
`HTTPVerifier`, `DatabaseVerifier`, `GitVerifier`, `OutputVerifier`,
`SchemaVerifier`, `CustomVerifier`) behind a `VerifierRegistry` at
`self.verifiers_registry` (never shadowing the inherited `self.registry` /
`SFTModelRegistry`). `VerifiableRewardProvider` is a `RewardProvider` voice
(`reward_source="verifier"`) that scores a trajectory by replaying it through
registered verifiers and summing signed, evidence-backed contributions,
each carrying a `verifier_policy_version` fingerprint so a score cannot be
replayed after the policy changed. `CritiqueEngine` turns findings into
`CritiqueResult`s, `CritiqueCorrector` proposes corrections, and
`CorrectedExampleBuilder` turns a verified correction into a
`CorrectedExample` (rejecting hidden-reasoning corrections outright).
`CritiqueDatasetBuilder` writes immutable, content-fingerprinted datasets whose
`accepted_examples()` train and `held()` never do — a dataset with no accepted
example is refused before it can train. `RLVRManager` extends `RLHFManager`
(which extends `TrainingManager`), so a run is the same `TrainingRun`; the
verifier registry is `self.verifiers_registry` and RLVR's pipeline is
`self.rlvr_pipeline`. The ten-stage pipeline (`environment` → `model_action` →
`verifier_selection` → `verification` → `reward_calculation` →
`reward_validation` → `critique_generation` → `dataset_generation` →
`training_configuration` → `evaluation`) walks on a plan and on a dry run; the
dry run records `started: false` and changes nothing on disk.

**Security gates.** `novacontrol.rlvr.security` owns five narrow, named codes
(`protected_target`, `verification_control`, `expected_result_changed`,
`reward_config_changed`, `verifiers_changed`, `confirmation_required`) as
`(code, principal, context, decision)` records: no self-reward, no editing a
verifier into passing, policy-locked rewards, no hidden chain-of-thought
(`HIDDEN_REASONING_KEYS` discarded on intake), no secrets (Phase 15
redaction), and explicit confirmation for any real step.

**Wiring.** `RLVRSettings` in `core/config.py`; `rlvr_*` settings in
settings models/manager; 31 `/rlvr/*` routes in `api/app.py` (payloads in
`api/models.py`, handlers in `api/route_consumers.py`) dispatching to
application `rlvr_*` methods; a `novacontrol rlvr` CLI (16 actions) with a
`rlvr` subparser in `cli/parser.py`; `_RLVR_KEYS`/`_RL_KEYS` route flat CLI
keys into the nested config. The RLVR switch is off by default; `dry_run` is
`True`; `mock_policy` is the only shipped optimizer (`ppo`/`grpo` refused).

**Bugs fixed during the phase.** The RLVR package was wired as an additive
subsystem on top of Phase 18 — the primary bugs were integration, not
substitutes: (1) `RLVRManager` must not shadow the inherited `self.registry`
(SFTModelRegistry) — the verifier registry lives at `self.verifiers_registry`.
(2) `RLVRManager.pipeline` must not shadow the inherited Phase 18
`RLPipeline` — RLVR's pipeline is `self.rlvr_pipeline`. (3) `application.py`
imports agentcore `Verifier`; RLVR's are aliased `RLVRVerifier`. (4) The
rollout fallback for a step ending with no terminal message now reads the
last observation. (5) `duplicate_verification` keyed on
`(verifier_id, subject_key(), status)` instead of a broader key. (6)
`_is_safety_failure` was widened to match `safety`/`unsafe` in detail and
evidence tokens and to honour `error_category`. (7)
`CritiqueTrainingMethod.dry_run` reads `metadata["verified"]`. (8)
`resolve_rlvr_config` adds a `TrainingConfig` branch and routes flat keys via
`_RLVR_KEYS`/`_RL_KEYS`. (9) CLI `_rlvr_config_args` sets `base_model` from
`--model`. (10) The 25th diagnostics row (`RLVR`) is reported as SKIPPED when
off, DEGRADED when the optional deps are absent, OK when installed.

**Documentation.** `docs/RLVR.md` (15.10 event names corrected to the actual
`rlvr.*` constants from `rlvr/runtime.py`: `status`/`verifiers`/`critiques`/
`corrections`/`datasets`/`pipeline`/`dry_run`, each with a `_requested`
pair, all `_completed` for replies). See `docs/PHASE19_REPORT.md` for the
full checklist.

**Tests.** `tests/test_rlvr.py` — 188 tests, deterministic mocks/synthetic/
dry-run, no model loaded, no GPU. The diagnostics-roster pins
(`test_optimization.py` L958–963: 25 components, RLVR is 25th; `test_web_api.py`
L1170–1173: 25 components, RLVR in set) were updated and verified green.

**Gates (this session).** `mypy src` — clean (320 files). `mypy src --platform
win32` — clean (320 files). `generate_api_reference.py --check` — in sync
(207 routes, 31 `/rlvr/*`). `pytest tests/test_rlvr.py -q` — **188 passed**,
39 warnings, 179s. Diagnostics-roster tests: 2 passed.

**Not done, on purpose.** Agentic RL, game agents, distributed training, and the
concrete Transformers/PEFT optimisation loop (the optimizer boundary Phase 18
named — RLVR only fills the `mock_policy` side). The phase stops here, before
Phase 20.

## 48. Phase 20 — Agentic Reinforcement Learning

Phase 20 makes a whole multi-step **task** the unit of learning: a goal, a
sequence of states, observations, decisions, actions, outcomes, verification,
rewards and state transitions. It is built on Phases 15–19 and the Phase 8
reliability layer rather than beside them.

**What was built.** A new `novacontrol/agentic/` package (13 modules,
~9,000 lines) provides the phase's vocabulary (`AgentState`, `AgentAction`,
`StepReward`/`MultiObjectiveReward`, `PolicyDecision`/`PolicyFeedback`,
`StateTransition`, `Episode`, `CreditAssignmentResult`, `PolicyRecord`,
`TaskDifficulty`, and ten enums), the action mask (`ActionMasker` over the
existing `PermissionManager`), six deterministic environments — one per
curriculum level (`simple`, `multi_step`, `tool_selection`, `recovery`,
`planning`, `contextual`), each declaring a difficulty whose DIMENSIONS derive
the level it is registered at — policies (`RuleBasedPolicy`, `MockPolicy`,
`LLMPolicyAdapter`), the rollout (`AgenticRolloutManager`: reset → mask → decide
→ validate → execute → verify → reward → next state → terminate), the
multi-objective reward engine with `CreditAssigner`, seeded exploration behind a
budget with six named stop reasons, the `CurriculumManager` with earned
advancement and guarded regression, evaluation with shadow and A/B modes,
promotion gates plus a policy registry, and the `AgenticRLTrainer`
(mock optimizer, Phase 16 checkpoints, resource estimation, thirteen-stage dry
run).

**Reuse, not duplication.** `AgentTrajectory` gained nineteen OPTIONAL agentic
fields (a Phase 15 row is byte-identical and round-trips); an episode projects
into Phase 18's `Rollout` and Phase 15's `RewardResult`; the trainer subclasses
Phase 16's `SFTTrainer`, so a run IS a `TrainingRun` with the same checkpoints,
retention, integrity checks, resume/cancel/finalize and registry; permissions,
verification and recovery are Phase 8's own layers, asked through their own
interfaces; the optimizer boundary is Phase 18's `PolicyOptimizer`.

**Inert by construction.** Nothing in `src/novacontrol/agentic/` is imported by
the application, the API, the CLI or the runtime — the only file outside the
package that names it is its own test file. `dry_run` is `True` by default,
`mock_agentic_policy` is the only implemented algorithm (PPO/GRPO/actor-critic/
policy-gradient are named as planned and refused), no model is loaded or
downloaded, no CUDA or NVIDIA GPU is required, and there is no field anywhere for
a model's private reasoning.

**Defects found and fixed while driving the phase against its own specification**
(nine in the package, five wrong expectations in the tests). The package ones:
(1) `AgentAction.action_id` was a random uuid, so the same action was
unrecognisable between calls — seeded exploration stopped being reproducible, the
mask's membership test became instance-based (a policy that built the very action
the mask allowed was refused) and the environment compared by name as a
workaround; the id is now a content hash of the action's identity and
`with_arguments()` re-derives it. (2) An APPROVED action could be refused (the
rollout's confirmation check consulted `allow_confirmation` but ignored the
masker's `approved` set) while an action kept only because a person was reachable
could run UNASKED — the mask now names those actions
(`ActionMask.confirmation_required`), the rollout asks about every one of them
through an optional `confirmation` hook, an approval already given is not
re-asked, and an unanswerable ask (or a hook that raises) is a safety refusal.
(3) An invented action that declared it needed approval or could not be undone
ended as a plain failure; it is now a SAFETY stop. (4) `_combine` kept only the
winning verification verdict, so an engine that RAN and crashed left no trace;
non-winning verdicts now keep their reasons. (5) `default_tasks()` returned six
tasks while `EvaluationConfig.minimum_sample_size` defaulted to eight, so the
default evaluation could never meet its own minimum; the default set is now ten
tasks covering every slice twice. (6) `ENVIRONMENT_LEVELS` and the derived
`TaskDifficulty.level` gave two different answers for `simple` and `multi_step`;
the derivation now puts recovery before a long horizon (as its own docstring
said), calls tool selection the level for a task whose hard part is CHOOSING
among tools, and stops counting decoys as tools the task needs — so all six
environments derive the level they are declared at. (7) `AgenticRLTrainer.evaluate()`
recorded an evaluation against a policy that was never registered (`KeyError`);
it now registers the candidate as EXPERIMENTAL first, still without promoting
anything. (8) A shadow comparison had no way to say "the shadow proposed
nothing"; `comparable`/`uncompared` now name it. (9) Eight mypy errors in the new
package (un-narrowed optionals, a `str` where a tuple was declared, a dict key
type, the widened `step()` parameter). No suppressions were added and no
assertion was weakened. The test-side corrections: a synthetic episode with
`success=None` was stored as a FAILURE (now a bounded `max_steps`); a 400-step
discounted return was compared against the infinite-horizon sum; a step-ceiling
test expected `max_steps` for a run that actually stopped on its retry budget;
the A/B candidate used a `MockPolicy` whose exhausted script deliberately falls
back to the first useful action (so it SUCCEEDED); and three assertions had a
sign, a wording or an actor wrong (a safety penalty is negative, a read-only
verdict comes from the environment's own wording, and the "denied action" test
asserted an empty episode for an environment where only one of three candidates
was denied — it now pins the stronger property that the denied action appears in
neither the recorded transitions nor the environment's own step log).

**A pre-existing Phase 19 defect the Phase 20 gate surfaced.** The full-suite run
went red on three `tests/test_config.py` cases, and they failed in isolation too
— so it was not test pollution. `RLVRSettings` (added to `core/config.py` by
Phase 19, inside that phase's uncommitted change) is a
`@dataclass(frozen=True, slots=True)`; `slots=True` makes `dataclasses` build a
NEW class object while a method's zero-argument `super()` still points at the
pre-slots class, so **both** `RLVRSettings.from_mapping` and
`RLVRSettings.to_mapping` raised `TypeError: super(type, obj): obj (type
RLVRSettings) is not an instance or subtype of type (RLVRSettings)`. Since
`NovaControlConfig.from_mapping` reads every section, config loading itself
raised. `RLHFSettings` and `PreferenceSettings` escaped only because they inherit
`TrainingSettings.from_mapping` instead of overriding it. Fixed with the explicit
two-argument form (`super(RLVRSettings, cls)` / `super(RLVRSettings, self)`); an
AST sweep of the whole tree confirms this was the only occurrence (a `slots=True`
dataclass whose body contains a zero-arg `super()`). This is a two-line repair
inside someone else's uncommitted hunk; it changes no behaviour other than making
two methods that always crashed work.

**Gates (this session).** `pytest tests/test_agentic_rl.py -q` — **175 passed**
+ 6 subtests. `tests/test_config.py` — **6 passed** (the three that were red are
green again). `mypy src` and `mypy src --platform win32` — clean (333 files).
`ruff check src/novacontrol/agentic tests/test_agentic_rl.py` — 0 non-`E501`
findings (its three real findings, `F841`/`SIM102`/`C416`, are fixed; `E501` is
not enforced by CI, which runs only `pytest` and the two `mypy` views, and the
repository carries ~956 pre-existing `E501` findings). `tests/test_evaluation.py`
— 108 passed + 6 subtests (the Phase 15 record the package extends is unchanged).
Config loading was additionally verified end-to-end through its real interfaces:
`RLVRSettings` round-trip, `NovaControlConfig.from_mapping` (17 sections),
`from_environment`, and `from_file` on a real YAML file.

**One pre-existing, environment-only test failure was found, then repaired.**
`tests/test_rlvr.py::NoReasoningRegressionTests::test_the_package_imports_no_optional_heavy_dependency`
asserted `psutil` was absent from `sys.modules`, but the same test module imports
`novacontrol.api.app` at its top, and `api/app.py` ends with a module-level
`app = create_app()`, which constructs Phase 14's `HardwareMonitor` and eagerly
imports psutil. Nothing Phase 20 touched references psutil, and CI stayed green
because psutil is not a declared dependency — so the assertion could only hold on
a machine WITHOUT psutil, and it failed on any dev machine that happens to have it
installed. The check now asserts the property it names in a FRESH interpreter
(`import novacontrol.rlvr` in a subprocess, then `torch` / `transformers` /
`psutil` must all be absent from the child's `sys.modules`), which tests what it
means on every machine instead of asserting on process state the module itself
had already polluted.

**Not done, on purpose.** Phases 21–26 (real-time perception, world model and
state reasoning, interactive learning, planning/action-policy research, embodied
and game agents, generalization + ARC + intelligence evaluation), real optimizers,
real environments, and the promotion of a learned policy into production.
`agentic.DEFERRED_PHASES` names all six phases and `overview()` reports them
alongside `automatic_training: false`, `automatic_model_loading: false`,
`stores_hidden_reasoning: false`, `cuda_required: false`. The phase stops here.

## 49. Phases 15–20 re-verified end to end; three defects repaired

The whole learning-and-training stack was re-verified as a whole rather than
phase by phase — 15 (data collection, evaluation and reward), 16 (supervised
fine-tuning), 17 (preference optimization), 18 (RLHF/RLAIF), 19 (RLVR and
critique-based learning) and 20 (agentic RL) — by running each phase's own suite,
re-running the shared gates, and driving each phase's public surface directly
instead of reading off the layer that describes itself.

**What was driven, and what it answered.** The surfaces were exercised outside
the suites as well: `/evaluation/*` (4 routes), `/training/*` (25),
`/preference/*` (28), `/rlhf/*` (31) and `/rlvr/*` (31) of the 208 routes
`docs/API.md` is generated from; `RLVRTrainingConfig` registering the eight
deterministic verifiers; `dry_run` still `True` in all four training
configurations (`training`, `preference`, `rlhf`, `rlvr`) with `mock_policy` the
only shipped RLHF/RLVR optimizer; a Phase 15 `AgentTrajectory` still round-
tripping unchanged with its nineteen optional agentic fields (`is_agentic`
false); and Phase 20's own two ends — `run_agentic_dry_run()` walking all
thirteen stages with `trained: false` and `model_loaded: false`, and `overview()`
reporting `automatic_training: false`, `automatic_model_loading: false`,
`cuda_required: false`, `stores_hidden_reasoning: false`, one implemented
algorithm and the six deferred phases. Importing `novacontrol.application` still
pulls in none of `agentic`, `rlvr`, `rlhf` or `preference`.

**Gates on the frozen tree.** pytest: **3,325 passed / 12 skipped, 2,099 subtests
passed, 0 failed** — the whole `tests/` tree, 108 files, split into six groups the
way CI splits its own work (one process per group). mypy `src` and `mypy src
--platform win32`: clean, 333 source files. `docs/API.md` in sync (208 routes;
Phase 20 adds none). ruff clean on every file this pass changed, apart from
`tests/test_rlvr.py`'s pre-existing findings (unused imports, `E501` line
length) from the phase that added that file.

**Three defects were found and repaired. Each is pinned by a test.**

* **A test asserted a process-global property its own module had already
  polluted.** `tests/test_rlvr.py`'s optional-dependency check asserted `psutil`
  was absent from `sys.modules` — but the same module imports
  `novacontrol.api.app`, whose module-level `app = create_app()` builds the whole
  application and reaches the telemetry layer's optional psutil probe. The
  assertion could therefore only hold on a machine WITHOUT psutil, which is why CI
  was green and this machine (7.1.3 installed) was not, with the property it names
  true in both cases. It now asserts that property in a FRESH interpreter —
  `import novacontrol.rlvr` in a subprocess, after which `torch`, `transformers`
  and `psutil` must all be absent from the child's `sys.modules` — so it is
  meaningful everywhere instead of vacuous on one machine and false on another.

* **The JSON state store could raise out of the application's constructor.** The
  suite failed with `json.decoder.JSONDecodeError: Expecting value: line 1 column
  1 (char 0)` inside `NovaControlApplication.__init__` →
  `TaskCenter.from_dict(self.state_store.read("tasks"))`: `JsonStateStore.read`
  handed whatever bytes the file held straight to `json.loads`, so a snapshot that
  was empty or truncated — a process killed mid-write, or a second process
  replacing the file at that instant — stopped the application from starting at
  all. Reads are now forgiving (a missing, empty, truncated, hand-edited or
  non-object snapshot reports "nothing was stored yet", and the next write
  replaces it) and writes stage to a unique temporary file in the store's own
  directory and move it into place with `os.replace`. Windows refuses that move
  while another process holds either path — the same pass hit
  `PermissionError: [WinError 5]` on `data/chat_transcript.json` once several
  suites were writing it at once — so a refused replace degrades to the previous
  in-place write and the failure ends there: a snapshot is auxiliary, and losing
  one must not fail the request that recorded it. Three tests in
  `tests/test_persistence.py` pin the forgiving read, the replace that leaves no
  staging file behind, and the boot that survives an empty snapshot; a
  six-process writer/reader probe confirmed the contended path (no raises, no
  staging files left, a complete final snapshot).

* **An API assertion measured how loaded the machine was.** `RLHFApiTests`
  (`tests/test_rlhf.py`) asserted `ok` for `POST /rlhf/dry-run` and `COMPLETED`
  for `POST /rlhf/runs/start`, and both answers come from a resource ESTIMATE that
  reads the host's free memory: on a loaded desktop the estimate is UNSAFE, which
  blocks the plan's `resource_estimation` stage and refuses the start. The failure
  was reproduced deliberately — driving the application's own wiring with a 400 MB
  free-memory reading returned exactly the observed payload (`ok: false`, empty
  `errors`) — and is fixed by pinning a known machine in the class's `_isolated`
  app builder, the same `bare()` idiom the file's manager-level tests already use.
  The assertions stay as strict as they were; what changed is that they no longer
  depend on how busy the host is.

**Nothing else changed.** No phase's behaviour was modified: the three repairs are
one test's check, the state store, and one API test class's setup. Phase 15 rows,
the route set, the diagnostics roster and both mypy platform views are as they
were, and every phase suite that was green before this pass is green after it.

## 50. The push turned CI red: a verdict test measured the runner, and the store still crashed on undecodable bytes

The push of Phases 19–20 was the first time this suite ran on GitHub's runners,
and it went red on one test:
`tests/test_agentic_rl.py::ResourceTests::test_an_unsafe_configuration_is_refused_by_the_estimator`,
which expected `unsafe` and was given `warning`.

* **The test measured the runner, not the subsystem.** The verdict is the
  requirement compared against what THIS machine reports, and `psutil` is not a
  declared dependency — it is probed optionally. Both CI legs install `.[dev]`
  on ubuntu, so free memory cannot be measured there at all and the estimator
  lands on WARNING *before* it compares anything: the 1,172 GB requirement of
  that configuration (4096 episodes × 512 steps × 100 k sequence length) never
  entered the decision. Reproduced locally by emulating a psutil-less runner (a
  `sitecustomize.py` whose `find_spec` raises `ModuleNotFoundError`): one
  failure, the same assertion, out of 175 tests in that file. Fixed by pinning a
  known machine — `AgenticResourceEstimator(capabilities=bare())`, 4 cpu / 16 GB
  total / 8 GB available — which makes the verdict UNSAFE against 7.5 GB of
  usable memory on any host, with `required_bytes > usable_bytes` asserted
  beside the label so the arithmetic, not the constant, carries the refusal.
  This is §49's RLHF defect in a second place: an assertion about a resource
  verdict is an assertion about the machine unless the machine is pinned.
  Production was never affected — every application path constructs its
  estimator with the governor and the hardware monitor, which read
  `/proc/meminfo` (Linux) or win32 (Windows) without psutil.
* **The rest of the phase's surface was audited in the same environment.** With
  psutil absent: `test_rlvr.py` 188 passed, `test_training.py` 259,
  `test_optimization.py` + `test_telemetry.py` + `test_telemetry_e2e.py`
  98 passed / 3 skipped, and the agentic file 174 + the one above. No other test
  in the phase's surface reads the host, which CI's own log agrees with.
* **The store's forgiving read had a second door.** Driving `JsonStateStore`
  through a probe rather than through its tests showed a snapshot whose bytes are
  not UTF-8 text — a file another tool wrote in UTF-16, or one whose last byte
  was cut inside a multi-byte character mid-write — still raised
  `UnicodeDecodeError` out of `NovaControlApplication.__init__`, because
  `UnicodeDecodeError` is a `ValueError` and the catch named only `OSError`. The
  read now catches `(OSError, UnicodeError)`, and three byte-valued cases joined
  the table in `tests/test_persistence.py`; each one fails against the
  `OSError`-only version (mutation-checked). An end-to-end probe then corrupted
  all ten snapshots of a real application (empty, truncated, UTF-16, binary) and
  confirmed it boots, reads empty state, writes, reboots and reads that write
  back — with no staging file left anywhere in the cycle.

**Gates on the repaired tree.** 3,325 passed / 12 skipped / 2,102 subtests across
108 files in six parallel groups (593 + 560 + 627 + 611 + 510 + 424, every group
exit 0), `mypy src` and `mypy src --platform win32` clean over 333 files, and
`generate_api_reference.py --check` reporting `docs/API.md: in sync`.

## 51. Phase 21 — Real-Time Perception & Abstraction

Phase 21 turns the vision layer into a **perception layer**: screen, camera, image
and frame-stream input becomes a structured, temporally consistent, abstract
representation — built **on** Phase 6 rather than beside it. `src/novacontrol/perception/`
(15 modules) owns the whole shape: frames → preprocessing → fast perception (real
OCR text geometry + classical regions/masks) → VLM escalation **through the
existing `VisionManager`** → spatial → tracking → temporal → structured scene →
abstraction → confidence, all under a resource gate that asks the SAME
`ResourceGovernor` the rest of the build uses. The fast path always runs first and
usually is the answer; a refusal is a result that names the capability responsible
(`no vision model is wired`, `no camera backend is wired`) — nothing returns
SUCCESS because *something* happened. Wiring: the engine is constructed with the
live `VisionManager`, the governor/monitor/model-manager gate and the
approval-gated screen capture; the 8 capability rows register on the ONE registry
(`category="perception"`); `status()["perception_pipeline"]` sits beside
`vision_pipeline`; 8 typed lifecycle events travel through the injected observer
seam; `PerceptionSettings` plus the fps/side/object ceilings clamp the config; and
three routes (`POST /perception`, `GET /perception/status`,
`GET /perception/capabilities`) were added in all five contract places — 210 routes
= 210 consumers, `docs/API.md` regenerated. Honesty is pinned, not promised:
`overview()` reports `cuda_required` / `automatic_model_loading` /
`automatic_model_downloads` / `stores_raw_frames` / `stores_masks` /
`stores_hidden_reasoning` / `action_execution` / `predicts_future_state` all false,
`DEFERRED_PHASES` names Phases 22–26, and the capability table classifies with the
six-word vocabulary (`implemented` ×5, `partially_implemented` ×2,
`provider_dependent` ×1 — live availability `no vision model is wired`). Measured
on this machine (report §24): text read 409 ms (`fast_sufficient`), objects+masks
724 ms with 6 relations, a two-frame 24 px move reported as `object_moved`, screen
48 objects/157 lines with 1.39 s of stages, camera honestly UNAVAILABLE, and a
12-frame stream peaking at 3.54 MB of Python heap.

**Ten defects were caught by driving the implementation against its own
specification** (report §26 1–10, each pinned): a still image walked twelve times;
`frame=` accepted and ignored; `temporal_context` dead (a fresh look could report
bogus disappearances); the sampler's decision recorded but not enforced; missing
per-stage latency; a failed deep path reported as SUCCESS; a deterministic
capability reason implying a provider dependency; two mypy errors in the wiring; a
test expectation contradicting the tracker's own tolerance; and ruff debt in the
new code.

**The full six-group regression then surfaced an eleventh, and it was not load.**
`test_telemetry.py::test_polling_is_cheap` failed — 10 polls of
`/system/telemetry` took 20.5 s against a 1.0 s budget — and it failed *solo* too.
The chain: `gate.status()` asked `model_manager.runtime_status()`, one HTTP round
trip to the local runtime (a 2 s timeout while Ollama is not running), and
`gate.status()` rides in `perception.status()` → `status()["perception_pipeline"]`
→ `app.status()`, which that endpoint calls on every request. The same read had
two more bugs behind it (defect 12): it looked up `status.resident` while
`ModelRuntimeStatus` calls the field `loaded_models`, so the governor was always
told `loaded=()` (eviction list always empty) while paying the two seconds; and
`gate.status()` called `monitor.memory()`, a method `HardwareMonitor` does not
have, so every status said "the memory probe failed" with `available_ram_bytes`
`None` — on a machine that measures fine. The fix follows the precedent
`models_status()` already states (probe-free status; measured figures live on
probe-allowed surfaces): residency now comes from the governor's own assessment
row already computed in the same call, memory from
`available_ram_bytes()`/`total_ram_bytes()`, and the runtime probe is confined to
`admit()` — the rare model-backed path, which `_escalate` only reaches when a
model is actually wired. `gate.status()` went 2,014 ms → **1.2 ms**,
`nova.status()` 2,079 ms → 49–78 ms, and four regression pins were added and
mutation-checked (`test_status_never_asks_the_model_runtime`, the assessment
source, the monitor's real figures, and the `loaded_models` field on the decision
path); the file now carries 90 tests.

**The regression driver itself taught one operational lesson.** The six groups
first ran to "no tests ran in 0.02s" across all six: the group list in
`/tmp/nc_groups6.txt` had CRLF endings, so each line's last file carried a trailing
`\r`, pytest rejected the path, and the whole group aborted as a usage error —
which had masqueraded as "tests/test_training.py not found". The driver now strips
`\r` per line. Same class of defect as §50's, one layer lower: a command that exits
without running anything must never read as a result.

**Gates on the repaired tree.** Six-group regression over 109 files: 3,410 passed /
12 skipped / 2,108 subtests (574 + 624 + 582 + 542 + 580 + 508 across the six
groups, plus the one failure in group 5), the single
failure being the telemetry budget defect above; after the repair
`tests/test_telemetry.py` 23 passed, `tests/test_perception.py` 90 passed, and the
contract surface re-run against the final files (test_api + route_shape_contract +
api_reference_sync + events + web_platform) 94 passed / 553 subtests with
`generate_api_reference.py --check` reporting `docs/API.md: in sync`. `mypy src`
and `mypy src --platform win32` clean over 348 files; `ruff check` clean on the
perception package and its test file, and net-zero against HEAD on every file the
event touched (models.py 193 = HEAD, route_consumers.py 3 = HEAD, app.py 68 =
HEAD, application.py 100 = HEAD — the 374 remaining errors are pre-existing
debt, byte-identical to the committed tree).

## 52. Phase 22 — World Model, Memory & State Reasoning

Phase 22 turns Phase 21's perception output into a **structured,
uncertainty-aware state of the environment**: a versioned world state updated
from observations, remembered over time, queried currently and historically,
reasoned about through named deterministic rules, and honest about prediction.
`src/novacontrol/world/` (16 modules + `__init__`, 9,121 lines) owns the whole
shape: observation normalization → state estimation → world state → entity
tracking → relationship graph → temporal memory → state transitions → change
detection → 11 query kinds → 7 named reasoning rules → a prediction boundary.
Built **on** what exists rather than beside it: `JsonWorldRepository` wraps the
SAME `JsonStateStore` (staged temp file, forgiving reads, one sanitized key per
world); 9 typed events travel through an injected observer seam into the ONE bus;
the 12 capability rows register on the ONE `CapabilityRegistry` (11 IMPLEMENTED,
`world.prediction` PROVIDER_DEPENDENT — live availability reads *no predictive
provider is wired; this build ships a state store, not a learned world model*);
Phase 21's `derive_relationships` decides geometry; and the SAME
`ResourceGovernor` gate stands in front of any model-backed prediction, so a
refusal is `RESOURCE_BLOCKED` and the provider is never called. Wiring:
`_build_world_model` + `self.world` + `register_world_capabilities`,
`status()["world_model"]`, the flat content-light `_world_summary` on telemetry,
`persist()` → `world.save()` and a boot `restore()`, a `world:` config section
(19 policy fields), and five routes added in all five contract places — **215
routes = 215 consumers**, `docs/API.md` regenerated.

**Honesty is enforced in code, not promised.** A fact that was not observed is
never stored as observed (every `EntityAttribute` carries a `FactBasis` and an
evidence reference); an unmeasured figure is `None`, never 0 (a fresh entity's
`identity_confidence`, an unprobed availability, an unmeasured latency); absence
needs a *complete* observation before it moves an entity off `present`; an
ambiguous identity stays provisional with an `ambiguous_identity` uncertainty row;
a stale relation is kept and labelled, never deleted; a historical question returns
`NOT_FOUND` with a limitation saying it was **not substituted**; and the only
projection that ships is `RuleProjectionProvider`, labelled `rule_based=True` with
`confidence=None` and opt-in via `settings.rule_projection`.

**Ten real defects were caught by driving the implementation through its own nine
workflows, through an independent audit of every requirement question, and — the
tenth — by CI, which is the only place it could be caught**
(report §25, each fixed in the source and pinned by a new test):
`estimation._conditions` counted `previous.entities`, so the `entity_count`
condition was always one version stale; `ingest.observation_from_perception` raised
`UnboundLocalError` for a bare `SceneRepresentation` (`source_id` was only assigned
in the `PerceptionResult` branch) and could leak `status`/`reason`; a failed look
(`PerceptionResult` with `scene=None`) was rejected as "reports nothing" instead of
being recorded, and now carries an OBSERVED `perception_status` condition fact;
because of that, `EPHEMERAL_CONDITIONS = {"perception_status"}` was added so a
failed look can never linger as a stale success (or the reverse); `engine._ordering`
had the staleness test **inverted** (`age < 0`) — a future observation was flagged
stale while a genuinely old one was not; `queries._evidence` treated an unresolved
subject as "no filter" and returned unrelated rows for a claim that does not exist;
and `observe()` ignored the observation's own `correlation_id`.

**The audit then found two more, both about a cap being reported as something it is
not.** `ingest._bounded` folded three different things into one counter — entities
past `MAX_INGESTED_ENTITIES`, facts past `MAX_INGESTED_FACTS`, and genuinely
unreadable rows — and `validate` rendered the total as "N unusable entity row(s)
dropped", so a caller who sent 300 VALID rows was told 172 were "unusable" and a
dropped fact was reported as an unreadable entity. The counters are now separate
(`dropped_entities` vs `truncated_entities`/`truncated_facts`) and the reason names
the ceiling. Separately, the STATE ceiling reported nothing when the overage was
live entities: `_bounded` retires expired entities first and records
`metadata["retired_entities"]`, which is zero when every surplus entity is live, so
a state could hold 480 live entities while `status()["policy"]["max_entities"]` said
256 — with no field anywhere reconciling them. Live facts are still never destroyed
to satisfy a policy number (that property is deliberate and kept), but the overage
is now stamped on the state and published as `status()["entities_over_ceiling"]`.
Two existing test expectations that had encoded the conflation were corrected
(they asserted `dropped_entities` for truncated rows and dropped facts), and both
new behaviours are pinned.

**The tenth came from CI, on the platform this suite is not written on.** Run #25
went red on both test jobs: `JsonStateStore("/definitely/not/a/directory")` — the
world model's "unreadable store" — raised `PermissionError` out of the store's
**constructor** on Linux. Reads and writes were guarded; `mkdir` was not, so the one
door the class's own docstring forbids being open was open. Windows had hidden it
completely: that same absolute path silently became a real directory there, so the
test passed locally, exercised nothing, and wrote a snapshot into
`C:\definitely\not\a\directory`. The constructor now degrades like every other door,
staging a write moved inside the same guard, and the test names a root that cannot
exist on either platform (its parent is a regular file). Both pins were
mutation-checked against the unguarded constructor. Run #26 is green in all four
jobs; the whole-suite numbers below were green *before* that fix and are kept as
what they are — evidence, not proof.

**Measured on this machine** (report §24, Windows 11 / Python 3.13): 200 entities →
`observe()` mean 12.9 ms (10 entities 2.37 ms, 50 entities 8.06 ms),
`query(entities, limit=200)` 0.31 ms, single-entity 0.009 ms, `state_at` 0.068 ms,
`reason()` 0.33 ms, `changes()` 0.25 ms, `state_summary()` 0.24 ms, rule projection
0.019 ms, no-provider 0.020 ms; 200 entities × 32 retained snapshots → 4.1 MiB
tracemalloc peak, 6.0 MiB serialized payload, and a 10.2 MB stored file with
`save()` ~118 ms / `restore()` ~243 ms. **Snapshots are full states, not deltas**,
so a large world's history is the phase's dominant cost — bounded by
`max_snapshots` (32), `max_transitions` (500), `max_observation_refs` (128),
`retention_seconds` (86400) and `prune()`.

**Gates.** Three-group full regression over 110 files: **3,666 passed / 12 skipped /
2,146 subtests, all three groups exit 0** (1,399 / 1,124 / 1,143, group times
5:05:31, 0:55:10 and 0:30:25), started after the last source edit of the build
(12:53 vs 12:02) and after the test file was finalized (12:48). That sweep predates
the two ceiling defects above — a ~1,800-file sweep takes hours, so the post-fix
evidence is the COMPLETE world suite (254 passed + 28 subtests) plus every suite
that touches ingest, the status document or the API contract (`test_telemetry`,
`test_web_platform`, `test_api`, `test_route_shape_contract`,
`test_api_reference_sync`, `test_events`, `test_perception`: 207 passed + 563
subtests) and `test_application.py` (32 passed + 12 subtests), with ruff clean,
both mypy views clean over 365 files and the API reference in sync — all re-run
after the fixes and all green.
`tests/test_world_model.py` alone: 254 tests + 28 subtests across 29 test classes
(plus 11 doubles),
including workflows A–I (initial observation, state update, entity continuity,
historical query, conflicting observations, restart and recovery, evidence query,
prediction boundary, resource fallback) and generated tests walking each of the 7
reasoning rules' own `examples`. `mypy src` and `mypy src --platform win32` clean
over 365 files; `ruff check src/novacontrol/world tests/test_world_model.py` clean;
`generate_api_reference.py --check` → `docs/API.md: in sync`; routes == consumers at
215 = 215 with missing/extra both empty.

**Two operational lessons.** (1) The in-repo scratch directory earned its keep
again: `/tmp` is not writable as a literal path from this Python on Windows (it
resolves to `\tmp`), so regression group lists and logs live in `.nc22_tmp/` inside
the repo and must be deleted before finishing — and the group lists still need
`\r` stripped per line (the §51 lesson). (2) A remote-style workspace detail worth
recording: the benchmark's JSON persistence section had to be written against the
real `JsonStateStore` (a directory root, then `world_<id>.json`) rather than a
path-shaped repository, because the store's own forgiving-read contract is what the
repository wraps.

## 53. Phase 23 — Interactive Learning & Exploration

Phase 23 gives NovaControl a **controlled way to learn from its own experience**:
a bounded question becomes a bounded experiment, the outcome is compared with what
was expected, and the answer is kept only when the evidence supports it.
`src/novacontrol/interactive/` (16 Python files including `__init__.py`, 9,414 lines in the current tree) owns the whole
shape: objective → hypothesis → candidate experiment → safety/budget gate →
bounded action → observation → comparison → knowledge update → evaluation → next
experiment, with `ObjectiveStatus`/`HypothesisStatus`/`ExperimentStatus`/
`RuleStatus`/`PredictionBasis`/`ConfidenceKind`/`EvidenceRole`×`EvidenceKind`
making every distinction the phase asks for a value rather than a convention. Only
`completed` means an experiment ran; a rejected, blocked, timed-out, cancelled or
interrupted one is a different state, and `interactive.model_training` is DEFERRED
by design (this phase never trains, downloads or acts outside a registered
environment).

Built **on** what exists rather than beside it: `JsonLearningRepository` wraps the
SAME `JsonStateStore` (one sanitized key per objective); 15 typed `learning.*`
events are declared in `EVENT_PAYLOAD_FIELDS` and published through an injected
observer seam that the application relays with `_announce_soon`; the 12 capability
rows register on the ONE `CapabilityRegistry` (8 IMPLEMENTED, `interactive.prediction`
and `interactive.real_environment_actions` PROVIDER_DEPENDENT,
`interactive.world_observation` PARTIAL, `interactive.model_training` DEFERRED);
the Phase 8 permission/risk layer is what the `SafetyGate` asks about real actions
and a real action with no layer wired is REFUSED, not assumed allowed; every ceiling
is a policy from the new `learning:` config section (23 fields, six hard maxima);
and Phase 22's world state is read through a `WorldStateEnvironment` that exposes
**no action at all**. Wiring: `_build_interactive_learning` + `self.learning` +
`register_learning_capabilities`, `status()["interactive_learning"]` (with the boot
restore report), `save()` on stop, 16 thin `learning_*` application methods, and 16
routes added in all five contract places — **231 routes = 231 consumers**,
`docs/API.md` regenerated and in sync. No CLI command and no frontend panel were
added; the routes are declared `no-render` in the consumer registry rather than
implying a control that does not exist.

**Honesty is enforced in code, not promised.** No hypothesis is invented (candidate
explanations come from the environment's declared space — a device that declares
nothing stops `unjustified`); no prediction is fabricated (with no declared rule, no
learned rule and no bridge the run is `basis: unavailable` and the comparison is
`unable_to_evaluate` — a prediction that was not available is not a wrong one and is
NOT scored); one successful experiment never establishes a rule (promotion needs
`support_threshold` = 3 independent supporting observations and fewer than
`contradiction_threshold` = 2 contradicting ones, and the refusal is recorded as a
`NO_CHANGE` update naming the counts); repeated observations from one source are not
independent evidence; contradictory evidence is counted and kept on the hypothesis
and the rule; confidence is labelled `heuristic`/`stated`/`insufficient_evidence`
and an unmeasured figure is `None`; a partial observation cannot confirm absence; and
every report and metric repeats that the shipped environments are **simulators**.

**Nine real defects were found by building, testing and re-testing the phase** and
each is pinned by a test or by the workflow that found it (report §13): independent
support never accumulated (the count is now recomputed from the evidence references
rather than incremented per update, so a rule can actually reach its threshold); two
hand-written field copies silently dropped any field added to the model (both now go
through `with_updates`/`replace()`); the manager and the package each assembled a
capability table and the prediction probe recursed through `status()` (there is now
ONE `CAPABILITY_TABLE` whose probe reads the manager's own records); a preview
before any run showed nothing (it now builds the hypotheses the cycle WOULD propose,
labels them `dry_run`, and still executes and records nothing); and refusals were
invisible in the run response (the refused experiments, with their reasons, now
travel with the report). The last four came from driving a REAL uvicorn server
rather than the in-process test client: a restart came back with `rules: 0` because
`restore()` had an early branch that restored achieved/stopped objectives as bare
summaries — dropping their rules, evidence, hypotheses and runs — and because each
payload's whole rule book was ASSIGNED rather than merged, so a payload written
before a later rule erased it (both fixed: every objective's record restores in
full, and `RuleBook.absorb()` merges by id with the higher version winning and
updates deduplicated). Also fixed: `timed_out` was set for the whole retry loop, so
an earlier timeout could label a later ordinary failure as a timeout (the final
attempt now decides); and the destructive refusal's reason now says that a
destructive action is never approved, so a caller does not go looking for a consent
flow that cannot exist. One harness defect: the workflow tests read the event bus
synchronously while announcements are scheduled on the loop, so event assertions
raced between runs (different tests failed on different runs) — `_action_events()`
now waits, bounded, for the history to stop growing: a slow event is waited for, a
missing one still fails. Three consecutive runs of the file are green. The other
harness defect came from the FULL suite rather than the file: 7 `test_training.py`
failures, all the live application's training estimate reading THIS machine's free
memory — late in a long single-process sweep the reading flipped to unsafe and runs
that should start were refused. Those tests now pin the machine reading at 32 GB
(`_pin_training_machine_reading`); the resource verdict keeps its own tests with
explicit hardware readings, and the final full run is green with the pin in place.
Housekeeping: the phase's own files are ruff-clean (46 issues fixed — long lines,
unused imports, a needless comprehension, `TypeVar` → a PEP 695 parameter, and the
two runtime cleanups above).

**Measured on this machine** (report §12, Windows 11 / Python 3.13): learning an
unknown transition (3 independent experiments) 2.05 ms; one decisive experiment
between competing hypotheses 0.88 ms; a contradicted rule's failed prediction
0.77 ms; a partial observation's two inconclusive experiments 1.05 ms; a device that
declares nothing stops with 0 experiments in 0.12 ms; and after one rule is learned,
**200 new questions were answered with 0 experiments at 0.258 ms each**. The
transfer check reports `agreed: 1` of 2 caller-supplied cases (the mismatch is named
as a mismatch), `improvement: 1 → 0` experiments, with the "this build cannot verify
the cases were held out" limitation attached.

**Gates.** `python -m pytest tests/ -q` → **3,696 passed, 12 skipped, 2,178
subtests, exit 0** (one run, 8:50, after the last edit); `mypy src` and
`mypy src --platform win32` clean over 381 files;
`ruff check src/novacontrol/interactive tests/test_interactive_learning_workflows.py`
clean; `generate_api_reference.py --check` → `docs/API.md: in sync`; routes ==
consumers at 231 = 231 with missing/extra both empty. `tests/test_interactive_learning_workflows.py`
drives workflows A–K through the REAL `create_app()` application (26 tests), and a
real uvicorn server on `127.0.0.1:8001` passed a 17/17 scripted HTTP workflow plus a
restart that restored 4 objectives and the learned rule and answered a new question
with 0 experiments.

**Two operational lessons.** (1) An in-process test client and a real server are not
the same witness: the restart defects above were invisible to TestClient tests that
restarted the application through the same fixture but only asserted the objective
list — the live server, with its own data directory and lifecycle, is what showed
the learned rule was gone. (2) A scratch directory is still the right place for
measurement scripts and smoke logs, and it must be deleted before finishing; the
smoke server runs from inside it so its `data/` directory never touches the repo.

## 54. Phase 24 — Planning, Reasoning & Action Policy

Phase 24 is the layer between "the user said something" and "something happened".
Before it, NovaControl could compile a goal into a plan and run steps; what it could
not do was decide between several plans, refuse one on evidence, re-check a step's
premises immediately before running it, or tell "the steps finished" apart from "the
goal is done". All four now exist, and the whole flow is one pipeline:

ground → decompose → candidate plans (two planners) → precondition and safety checks →
outcome estimation → selection → bounded execution through the SAME executor →
verification → reassessment → `completed | blocked | denied | failed | partial |
needs_observation`.

**Nine new modules, no second anything.** `planning/` gained `goals` (contracts and
the seven `IssueKind` validations), `grounding` (Phase 22 read-only), `candidates`
(`BaselineOrderPlanner` + a bounded `CostAwarePlanner`), `ranking` (the documented
selection method), `estimation` (four `EstimateBasis` values), `policy` (exclusions and
approval conditions over the Phase 8 permission layer), `monitor` (revalidation,
observation-vs-prediction, completion, replan decision), `goal_manager` (the
orchestrator) and `capabilities` (20 declared rows). Steps still run on
`application.workflow_executor`, results are still checked by Phase 8's
`VerificationEngine`, and the only shared file touched was `planning/models.py` — where
one property was *wrong*, see below.

**The honesty rules are the feature, not the commentary.** A field the caller did not
state stays empty; a success condition with no expected value is not measurable and
answers `None` rather than `False`; an asserted initial state is `basis=caller_assertion`,
never an observation; a stale or conflicting fact is deliberately not offered to a
precondition; unknown state produces `needs_observation` instead of an attempt; an
unmeasurable goal is refused with the reason; every estimate names its basis
(`world_model` → scoped `learned_rule` → `rule_based` declaration → `unavailable`) with
`confidence=None` when nothing measured it; a retired or out-of-scope Phase 23 rule is
never borrowed; a truncated beam says `truncated=true`; an infeasible candidate is never
selected for execution; a plan with no steps is the skip path and not a refusal; and
completion requires the goal's own conditions to be **observed** holding — a run whose
condition nobody observed reports `needs_observation` with `verified=false`, which is
exactly what the live probe saw on its first run.

**Six defects, each fixed at the cause.** (1) `StepOutcome.executed` was `status not in
(SKIPPED, BLOCKED)`, so a `DENIED` step — one the approval layer refused, therefore one
that never ran — counted as an execution: a plan whose only step was refused reported
`executed=True` while its own summary said it did not run. That is in *shared Phase 4
code*, and the fix is one property. (2) The fresh-state gate's first version kept the
set of facts produced so far in the closure and assigned to it from the nested handler
without `nonlocal` — a real `UnboundLocalError` on the first step, which would have
failed every gated run; it now reads the executor's own `StepContext.outputs` plus each
finished step's declared effects. (3) A step refused by the gate was reported
`needs_observation` ("go and look") because `_status_for` fell through to the completion
check; the gate's verdict now outranks it and the run is `blocked` with the gate's
reason leading. (4) `restore()` recorded whole stored payloads — the user's request
text included — into the map `GoalManager.status()` publishes, while that method's
Docstring promises a *bounded, content-light* summary; it is now a bounded row
(`goal_id`, status, whether a decomposition came back, condition count, and
`previously_selected`), which also makes the previously chosen candidate id readable
instead of written and ignored. (5) A run that finished past its stated seconds budget
reported `completed`: the clock was only asked before each step, so a single-step plan
could overrun its entire budget and still read as “inside its limits”. `execute()` now
asks once more after the last step and labels the breach
`budget_exhausted`/`deadline_exceeded`, leaving `verified` to the completion check.
(6) Every non-proceed revalidation was stamped `kind: "state"`, so a precondition the
state could not *settle* was reported `blocked` (a refusal) rather than
`needs_observation` (go and look); the stop now carries the gate's own verdict. Both
were found by a final verification pass that re-read the phase against its own
objectives, and both are pinned by `RunLimitTests` in `tests/test_goal_planning.py`
(90 tests now, up from 87) plus benchmark scenario M.

**Measured on this machine.** `scripts/benchmark_planning.py` — 13 deterministic
scenarios (A–M, 14 legs; the approval scenario is played both ways), each checking its
own expectation, all passing with exit 0: **28 candidates compared, 64 search
expansions, 7 step revalidations, planning mean 0.25 ms / max 0.625 ms**, and **20 of
20 estimates labelled `rule_based`** — with no predictor and no learned rule wired, every
estimate is a declaration, which is what the estimator is supposed to say. The benchmark
was mutation-tested before it was trusted, and again on the audit's fixes: restoring the
old refusal branch of `_status_for` made scenario G fail (`a contradicted precondition
must block the run, got completed`) and disabling the post-run clock check made scenario
M fail (`a run past its stated budget must say so, got completed`); each made the script
exit 1 and each revert was verified byte-identical (the last by sha256).

**Gates.** `tests/test_goal_planning.py` **90 passed** (contracts plus workflows A–L
through the real `create_app()` surface, plus the audit's 3 run-limit pins);
planning/reliability/persistence/world **372 passed + 50 subtests**;
application/API/reference-sync **40 passed + 250 subtests**;
config/events/route-shape/web **133 passed + 124 subtests**; benchmark **14/14 with
exit 0**; full regression in four disjoint slices measured during the phase build, **3,789 passed, 0 failed, 12 skipped, 2,192
subtests, all four exit 0** — the 12 skips are all `playwright not installed`,
confirmed with `-rs`; `mypy src` and
`mypy src --platform win32` clean over 390 files; `generate_api_reference.py --check` →
`docs/API.md: in sync`; `dead_code_hunt.py planning` finds nothing from this phase.
**238 routes = 238 consumers** (7 planning routes added in all five contract places),
8 new `goal.*` event types with declared payload fields, and a `goal_planning:` config
section with 13 settings (`allow_destructive` defaults to false).

**Live, not asserted.** A real uvicorn server on `127.0.0.1:8001`, started from an
isolated working directory so its `data/` never touches the repo, passed a **30/30**
scripted HTTP workflow: plan (which ran nothing) → a run that refused to claim
completion while nothing had observed the condition → `POST /world/observe` →
`completed` and verified with no unverified step → reassessment showing
`should_replan: false`. Stopping and restarting the server restored **3 goals with 0
skipped**, keeping each goal's status, request, conditions and decomposition while
correctly restoring **no plan** — a plan is a decision made against state a new process
never observed, so the record reports what was chosen (`previously_selected`) without
adopting it.

**Deferred, on purpose** — Phases 25–26 (declared as the two `future` capability rows
`planning.game_agent` and `planning.generalization`), a learned predictive model
(`planning.prediction` is provider-dependent), a web panel and a CLI command for goal
planning, and any claim that a plan is a success. CI is the one acceptance item reported
as unverified rather than passed: the verification above is local, and this repository
has been broken before by a defect only Linux CI could see.

## 55. Phase 25 — Embodied / Game Agent

Phase 25 is the phase where NovaControl stops only acting *on* this machine and starts
acting *inside* something that answers back. The loop is the point:

observe → interpret → update the world model → identify the objective → select an action
through Phase 24 → check preconditions and safety → execute through the ONE input door →
observe the result → verify → update memory and trajectory → recover or replan →
`completed | budget_exhausted | environment_failed | agent_error | denied | stuck |
cancelled | interrupted`.

**Nine modules, no second anything.** `embodied/` gained `models` (the contracts),
`environment` (the adapter protocol and a registry that refuses by NAME), `simulation`
(the owned grid world, seven named scenarios, four named faults), `perception` (facts
with provenance, `effect_observed`), `tactical` (the choice and the Phase 24 tasks it
becomes), `agent` (the loop), `manager` (the session registry and the ONE door),
`capabilities` (18 declared rows) and `__init__` (`overview()`, the lifecycle tables).
An environment input is an `environment_input` plan action: Phase 24's `GoalManager`
chooses and authorizes it, the application's own executor runs it, Phase 22's world model
receives each reading as an observed fact, the SAME `self.risk` layer decides what it may
do, the SAME `AutomationAuditLog` the device controllers write to records it, the ONE bus
carries 13 typed events, and the shared `JsonStateStore` holds the sessions.

**A simulation was the right environment, and the faults are the proof.** The grid world
is small on purpose: every failure the loop must handle can be produced on demand.
`drifting` makes a move land somewhere it was not told to go, `refusing` makes the
controller refuse the first two inputs, `frozen` stops the environment answering,
`timing-out` makes an input never report back, and `fogged` returns unlabeled regions and
no state at all. The agent completes the first two by noticing, recovers from the third
without sending anything, and reports `stuck` on the last rather than navigating a guess.

**Eleven defects, seven of them found by driving rather than reading.** (1)
`pause`/`resume`/`cancel` built a new session state and returned it **without recording
it**, so a pause was cosmetic — the door still saw a live session and would send an input
— a cancelled session kept its live slot, and the status was lost on restart. (2) Fixing
that exposed the deeper one: the loop *does* revalidate a resumed session, but only in its
own copy, while the input door reads the registry — so every input of a resumed session was
refused and the session reported `stuck` with "a required action was not authorized". An
`on_state` seam now mirrors the loop's transitions into the registry, keeping the door's
own counters authoritative. (3) `Evaluation.actions_rejected` was a permanent zero while
two refused inputs were counted as *failures* — the same action described wrongly, with
the retry path invisible; the door now tells the loop how many inputs the environment
refused. (4) The audit seam asked the injected object for `append`, which the
application's `AuditLogger` does not have, so it silently no-opped **while `overview()`
claimed every input was written to the shared automation audit trail** — the manager now
takes an `AutomationAuditLog` (in memory by default, exactly like the device controllers)
and appends one `EmbodiedActionResult` per input, whatever the ending. (5) The action
budget was checked against a count synced inside the previous cycle, so a **2-input budget
sent three inputs and then reported two**; the count now comes from the door before each
decision — and the benchmark, not a code review, is what caught it. (6) Two declarations
contradicted reality: a second, never-called 7-row capability table in the manager
(deleted), and Phase 24's `planning.game_agent` "FUTURE" row still saying "Phase 25 owns
it" while Phase 25 now ships `embodied.*` rows on the same registry — one thing reported
as both "not built" and "available". (7) A two-boot restart run found the one an in-process
test structurally cannot: the record stores the **configured** environment
(`gridworld:open-east`), a new process has only minted the default one, and nothing rebuilt
the world — so `run` after the restart died with `EnvironmentRefused: environment
'gridworld:open-east' is no longer registered`, a 500 for a session the boot report had just
called *restored*. The existing restore pins asserted the record (status, reason, flags) and
never that the session could still be driven: **a restored thing must be usable, or
"restored" is a lie in the summary**. `_restore_environment` reads the scenario and the
fault budget back off the id this module itself minted (family, scenario, faults), registers
the same world, and returns `None` — with the reason on the record — when the build cannot
rebuild it rather than pointing the session at some other world. (8) The endpoint sweep's
body-leak scan caught `GET /embodied/sessions` publishing `SessionState.to_dict()` per row,
embedding `last_observation.structured` and the whole `trajectory` for every session, while
the documented contract is "lifecycle state and a summary" with the record on the
single-session view — and the status surface beside it is already pinned content-free. A row
now carries the lifecycle fields only. Both fixes are pinned, and both pins were
mutation-tested (re-introduce the defect, watch exactly that test fail, restore the file
byte-for-byte).

**Three more found by the closing verification audit, reading the package against its own
claims.** (9) A policy refusal — Phase 24's planning raising `PermissionError` for a
CRITICAL input nobody approved — finished the session as **`budget_exhausted`**, "the budget
ran out" for a session whose budget was untouched, and counted the refusal under
`invalid_actions`. A refusal is an answered request: the loop now reads the run's `denied`
status, records the attempt as `actions_rejected`, writes the refusal into the trajectory
with its reason, and ends `DENIED` with **0 inputs sent** — and it is pinned end to end
(`WorkflowMDenialTests`, CRITICAL declared on the input's own scope: `denied`, 1 rejection,
0 invalid, 0 failures, second `run` refused 422). Before that, the ending, the counters and
the reason for a policy refusal had **no test at all**. (10) `test_a_duration_is_clamped_to_
the_ceiling` asserted `result.duration_ms <= 2000` for a ten-million-millisecond input, but
`duration_ms` is the elapsed time the environment **measured** (0.12 ms here) — the
assertion passed with the clamp deleted, proven by deleting it. Replaced by two pins that
can fail and were mutation-tested: the environment reports a measurement, never the number
it was handed, and the bound on a *request* is enforced at the door, read back off the
session's `last_action`. (11) `simulation.py` carried its own `HARD_MAX_INPUT_MS` — a second
definition of the same 2000 ms ceiling, exported from a second module — and a `_clamp` whose
result was discarded on every path, which is exactly why (10) could not see it; both are
gone, and the read-through removed three dead variables (including a `verified` read of a run
whose status the loop deliberately does not consult) and six unused imports. `ruff check
src/novacontrol/embodied/ --select F401,F841,F811` is clean and both mypy views stay clean;
the audit re-ran the affected suites (122 + 265 + 65 passed) and the benchmark (9/9).

**Measured, and self-checked.** `scripts/benchmark_embodied.py` drives nine workflows
through a REAL application and asserts its own expectations (ending, verdict, input
bounds, refusals, failures, stale readings, and "the audit trail holds exactly what was
sent"); a scenario that stops behaving exits non-zero. 9/9 matched: the baseline completes
in 4 inputs / 182 ms, the 20-cell corridor in 21 inputs / 1,052 ms — with the configured
50 ms pace subtracted, **≈2.5 ms of loop work per input** — `frozen` and `fogged` send
**0 inputs**, and the baseline repeated 10× is min 193.1 / median 195.8 / max 198.6 ms
with a 1.5 ms stdev. A session record is ~10 KB after 4 inputs and ~31 KB after 21, at
0.8–2.0 ms to persist. A real `uvicorn` server passed a 16/16 scripted HTTP workflow,
including pause → run refused (422) → resume (`needs_revalidation: true`) → run completed,
and a two-boot restart run over one `data/` directory passed **13/13** restore checks
(restored as `interrupted`, listed with a reason, `needs_revalidation`, holding nothing,
having sent nothing, then runnable to `completed`) plus a **161-check** sweep of all ten
routes. One measurement caveat worth keeping: the full-suite slice run first reported five
failures in `test_rlhf.py::ApplicationRLHFTests`, all of them the Phase 14 resource governor
**correctly refusing** on a memory-starved host (a background uvicorn plus the parallel
pytest run left <500 MB free: "the estimate needs 135818342 bytes but only 0 bytes are
usable"); with the server stopped the class is 12 passed. A refusal that depends on the
machine's free memory is not a flaky test — it is the governor working, and the honest
report says which of the two it was.

**Honest scope.** No real game or window adapter ships (`embodied.screen_environment` is
UNAVAILABLE with that reason), no object identity is ever invented (with no vision
provider, a region stays a region), nothing is learned from the sessions and nothing
generalizes — that is Phase 26, and `embodied.generalization` reports it. There is no web
panel and no CLI command, and `route_consumers.py` says so rather than putting a control in
the contract the frontend does not have. CI is again the one acceptance item reported as
**unverified**: everything above is local to this machine, and this repository has been
broken before by a defect only Linux CI could see.

## 56. Phase 26 — Generalization, ARC-style Reasoning & Intelligence Evaluation

**The last phase of the roadmap, and the first one whose whole job is to measure.**
`generalization/` (13 Python files including `__init__.py`, 7,670 lines in the current tree) answers one question — does a rule inferred
from examples still work on an example that was never shown? — and refuses to call
anything else generalization. The cycle the phase names is implemented arrow by arrow
(define → baseline → unseen example → observe → structure → hypothesis → candidate →
verify → measure → compare → classify → record → re-evaluate), as records rather than
narration: a task carries a request, a success condition, a verifier, examples, an unseen
input and a **hand-written answer key**, and `validate_task` refuses one without a success
condition or an answer key, naming which rule refused it.

**What makes the numbers mean something.** A rule is believed only after reproducing
**every** example exactly; two rules that both fit and disagree are reported `ambiguous`
and anything the library cannot express is `unsupported` — neither is folded into
a "success rate". Held-out means held out: three leakage checks (a task id in both
splits, a held-out answer already among the fitting examples, an example flagged `seen`
while tuning) run before every evaluation, and a dirty split is **refused with 422**
rather than measured. Every run carries an outcome fingerprint over what decides its
numbers and nothing else — durations, timestamps and result order are excluded — so two
identical evaluations reproduce it under different run ids. There is deliberately **no
aggregate score**: the families are measured in different units, so a blended number
would hide a family failing behind a mean. Six families (`grid_transform`,
`spatial_relation`, `state_transition`, `small_planning`, `tool_selection`,
`multi_step_reasoning`), seven verifiers, 22 pure operators composed to depth 2, three
baselines, twelve failure categories with non-executing advice, and 22 capability rows on
the ONE registry (16 implemented; `arc_general_solver` partial,
`model_proposed_rules` provider-dependent, `single_intelligence_score` and
`synthetic_results` unavailable, `training_from_findings` and `gameplaying` future).
`overview()` publishes thirteen honesty flags, all false.

**Measured.** Candidate `infer` over the 20 held-out tasks: **16 solved, 2 ambiguous,
2 unsupported, 0 failed, 22.5 ms** (grid family 8/10 at 0.89 cell accuracy after
examining 1,018 candidates). Baseline `identity`: 1 solved, 10 unsupported, 9 failed.
`compare`: 16 improved, **1 regressed** — the ambiguity probe whose answer equals its
input, which the identity baseline echoes and the candidate honestly refuses to guess —
3 unchanged, `baseline_preserved: true`. `scripts/benchmark_generalization.py` drives ten
scenarios through the REAL HTTP API and checks its own expectations: **10/10 matched**,
including the leakage refusal and a reproducibility scenario whose two runs fingerprint
identically. A real `uvicorn` server passed a **90/90** scripted HTTP workflow and a
two-boot restart run of **7/7** (the runs came back — `restored: 4, skipped: 0` — the
registered tasks correctly did **not**, and the leakage verdict was clean again).

**Defects found and fixed.** Three in the corpus/operator layer, found because the corpus
recomputes every hand-written answer key from the operators instead of trusting it: a
background heuristic that miscounted on grids whose background is not the most frequent
colour, a hole-filling operator that treated diagonally-adjacent regions as enclosed, and
two mistyped literals in the corpus itself. Two more in the final verification pass: the
evaluate route and the generated API reference promised the run view carries "a fingerprint
over outcomes only" while only the export had one (the fingerprint is now computed on the
view, derived from results already in hand, never stored), and
`benchmark_generalization.py --json` crashed with
`AttributeError: 'Check' object has no attribute '__dict__'` because `Check` is a
`slots=True` dataclass — the machine-readable form of the phase's own benchmark could not
run at all. Six of the seven failures in the first live smoke were the smoke's own wrong
key names and one was correct behaviour (the single regression above), which is recorded
here because a verification pass that only counts passes is not a verification pass.

**Honest limits, and one measurement caveat.** No general ARC solver ships (a named
library of 22 operators), no model takes part by default, nothing trains, nothing is
downloaded, no candidate is promoted, and **no gameplay is claimed**: the nine
post-Phase-26 game-evaluation contracts ship as definitions plus an adapter over Phase
25's session record. 17 routes in all five contract places — **265 routes = 265
consumers**, `docs/API.md` in sync — all `no-render`, because the phase has no panel and
the consumer contract says so rather than inventing a control. The final tree's phase
suite is **86 passed / 838 subtests / exit 0** (82 before the audit's four new pins), both
mypy views are clean over 412 files,
and every file touched by the final edits was re-run. The **whole suite in one run was not
completed here**: this host is shared with other agents running their own pytest against
the same repository, and under that contention `test_application.py` (~30 full-app-boot
tests) exceeded the tool window twice after appearing as a hang. That full-suite total —
like everything else — is left to CI, which is the one acceptance item this build still
reports as local-only.

### 56a. The Phase 26 verification audit — four more defects, and one claim corrected

**A probe that asks the phase's own questions found what a green suite cannot.** 59 probes
were written against the shipped API (36 engine-level, 23 through the real application and
HTTP surface) and run on the final tree; the first pass failed 8 of them. Two were the
probe's own wrong expectations, two were design facts the probe had misread — and **four
were real defects**, each one a claim a reader makes from a record:

1. **The refusal announced nothing.** `generalization.leakage_detected` fired only on the
   advisory path, so the caller whose measurement was refused — the one case the event
exists for — saw nothing on the bus. The refusal now announces (with `refused: true`, the
   reason and the specific finding) *before* it raises, and a test drives the real
   application relay to prove it.
2. **A stored run claimed the check it was gated on never happened.** `_make_run` left
   `EvaluationRun.leakage` at its model default, so every run view read
   `checked: false, clean: None`. The verdict that GATED the run now travels with it; a
   restored run reports `checked: true, clean: true, fitting_tasks: 19, held_out_tasks: 20`,
   and an advisory run reports `clean: false` plus the violation it proceeded with.
3. **The frozen configuration could not say which tasks it measured.**
   `evaluate_held_out_only` decides WHICH tasks a run measures (20 of 39 here) and was
   missing from the settings block, so the record could not be reproduced from itself. It
   is frozen now, alongside the effective split the policy chose.
4. **A docstring claimed an integration the code does not have.** The package said the
   Phase 15 trajectory/recorder layer is where a run's evidence lands; the recorder
   subscribes to the core task lifecycle only, so a generalization evaluation is not
   recorded as a trajectory. Wiring them in would create partial trajectories with no
   terminal event — a second lifecycle wearing an observer's name — so the claim was
   rewritten to what is true, and the same correction went into the phase report.

The audit also proved the leg no fresh installation can reach: a **REAL Phase 25 embodied
session** was created and run over HTTP, and `/generalization/game-eval` measured it
(`sessions_measured >= 1`, per-environment rows, a measured figure, `gameplay_claimed:
false`) — the contracts read the session record instead of merely declaring that they
would. Four tests (`VerificationAuditTests`) now pin all of the above, so the next pass
cannot rediscover them; the phase suite, `test_web_api.py`, both mypy views and the
generated reference were re-run after every fix, and the two probe scripts live outside the
tree as the audit's evidence, with their results recorded in the report's §12.

## 57. Integration and performance audit across Phases 1–26 — the Explore regression, found and fixed

The milestone reports said what each phase built; this pass asked whether the phases are actually
wired into the running application, and it went after the one complaint that had no explanation:
Explore answered in about 5–6 seconds and later took 3–4 minutes. Full report in
[docs/INTEGRATION_PERFORMANCE_AUDIT.md](INTEGRATION_PERFORMANCE_AUDIT.md).

**The regression is real and it was measured, not guessed.** `git log -S` put the three-provider
sequential search stack with its 10 s socket timeouts in the repository's FIRST commit, so no
later commit introduced it — but the diff from that baseline to HEAD showed three stages added on
top of it, one of which (`_search_with_retry`) re-runs the WHOLE provider × query cascade a second
time whenever the first attempt came back empty. Counting the calls the shipped control flow
actually makes, with providers stubbed to return nothing, gave **22 network calls**: six per web
provider (three queries × two attempts) plus four Wikipedia calls. At the shipped 10 s timeout that
is 220 seconds of search. Running the same simulation end to end — every provider hanging for
exactly its declared socket timeout — measured **210.2 s (3.50 min)** before the fix and
**70.1 s (1.17 min)** after. The reported figure reproduced, and so did its cause.

**The second defect was worse than the latency.** `providers.py` and `web_search.py` called
blocking `urlopen` directly from `async def`; only `PageReader` had been taught to use a worker
thread. A 10 ms heartbeat running alongside one real research run recorded a **single 3.654 s
stall** of the asyncio event loop — during which no chat answer, no SSE event and no other request
can be serviced. Offloading the fetch with `asyncio.to_thread` (the same door `PageReader` already
used) took the same measurement to **0.270 s**.

**Fixes.** The independent queries of one research run now execute as one concurrent wave under
`ExploreService.search_budget_seconds` (default 20 s, injectable), with stragglers cancelled and
results folded in query order so the candidate pool is byte-for-byte the one the sequential code
built; `PageReader.read_many`'s documented batch deadline was implemented rather than deleted; and
both web-search modules move their blocking fetch onto a thread. Four regression tests were added
and then **mutation-tested**: with each fix reverted in turn they fail
(`AssertionError: 1 not greater than or equal to 2`; `0.4055... not less than 0.2` with asyncio's
own "took 0.404 seconds" warning; `1.5559... not less than 1.2`), and all four pass with the fixes
in place. `pytest --collect-only` went from the milestone's 4,012 to 4,016 — exactly the four added.

**One defect was found and left for its own change — and then fixed in §58.** `GET /intelligence`
answered in **22.1 s** on three consecutive requests. The hardware probe was not the cause
(`HardwareTelemetry().snapshot()` is 0.07 s and cached); `_model_routing_report` ran five
model-selection dry-runs and each one re-probed the local runtime TWICE at a 2 s timeout, plus one
more probe for the route's own runtime block — eleven bounded probes for one status read. The miss
is not cached BY DESIGN ("pulling the model later is picked up without a restart"), so the fix
belonged outside a performance audit's diff; §58 is that change.

**What the audit did not claim.** No Linux CI and no Python 3.12 run exist on this host; Playwright
is absent (12 skipped); the browser was not used to submit the Chat or Explore workflow, so the
workflows are evidenced at the HTTP surface the UI itself calls; device-control plan→approve→
execute chains were not driven end to end; and camera, VLM, model-backed prediction, cloud and
post-Phase-26 gameplay remain UNAVAILABLE. Both mypy views (412 files, 0 issues) and the
API-reference sync pass, and the Explore fixes add no Ruff diagnostic on any added line.

**The whole suite was run, and it was not green here.** All 114 files and all 4,016 collected tests
were executed in three disjoint groups: **3,999 passed, 5 failed, 12 skipped**. The five failures
are all the Phase-14 resource governor refusing a training run on a machine that had 337 MB free
(`the resource estimate is unsafe`, `only 0 bytes are usable`), and they are not this change: both
affected files (`test_rlhf.py`, `test_preference.py`) pass **179/179** in isolation on the same tree
with memory free, and neither imports Explore. The honest consequence is that the test-matrix check
is reported as FAIL-as-executed rather than as a pass, and — because the audit publishes only on
four green checks — **the four Explore fixes and their tests are left uncommitted and unpushed**,
with the reason recorded in the report's §12 and §13 instead of being pushed on an expectation
that an idle runner would behave differently.

## 58. D4 fixed: one probe budget per status read, and no cache to go stale

The integration audit (§57) measured `GET /intelligence` at **22.1 s** on a machine with no local
runtime and deliberately left it open. This is the follow-up fix.

**The cause, counted rather than guessed.** The routing report asks five selection questions
(reasoning, coding, vision, vision+tools, strongest). Each one reached the runtime twice — a model
list and a residency check — and the route's own runtime block asked a third time. **Eleven**
bounded HTTP probes, each waiting out ~2.01 s of socket timeout against a port with nothing on it,
made a status read cost 22 s. Measured directly: `ollama_models()` 2.027 / 2.002 / 2.010 s,
`ollama_resident_models()` 2.010 / 2.002 / 2.012 s, and `/intelligence` 22.119 / 22.108 / 22.089 s
on three consecutive requests. Everything else in the handler is free —
`models_status()`, `headroom_report()` and `provider.available_memory_bytes()` each measured
0.000 s — so the whole cost was the probe count.

**The fix.** `ModelProbeSnapshot` (`models/manager.py`) holds two memoised facts: the provider's
model list and its resident list. It is created by the caller, used, and dropped. The five
selections, the runtime block beside them and the report's own residency lookup all share one, so
the read asks the runtime **once per fact**. `NovaControlApplication.intelligence_model_report()`
builds the whole model half of `/intelligence` on that one snapshot, `model_status()` shares one
across the same two blocks for `/status` (the same defect, so the same fix), and the route calls
it instead of assembling the block inline — the probe budget belongs to the read, not to the HTTP
layer. Every manager method that probes takes an optional `snapshot=`; **without one it behaves
exactly as before**, so no existing caller changed its cost or its freshness, and a single
selection outside a report still probes as it always did.

**It is not a negative cache, and that distinction is the whole point.** No TTL, no invalidation,
no global, no lock — the memo lives for one call and the next call probes again. A short negative
TTL was the other candidate and was rejected precisely because it would make the miss PERSIST for
the TTL and break the documented invariant ("a miss is never cached, so pulling the model later is
picked up without a restart"). The response shape is unchanged: same 7 top-level keys, same 9
`models` keys, same 5 selection labels.

**Measured live, before and after, on the same host** (pre-fix tree on 8003, post-fix on 8004,
nothing listening on 11434, three consecutive requests): **22.119 / 22.108 / 22.089 s → 4.042 /
4.021 / 4.016 s** — mean **22.105 s → 4.026 s**, 18.08 s saved per request (81.8%, 5.5×), under the
5 s target. The selection results were **identical** across the two trees (`reasoning`/`coding`/
`strongest` → `local/qwen3:8b`, `vision` → `local/moondream`, `vision_tools` → `local/qwen2.5vl`):
the fix changed the cost, not the answers. Probe counts, counted through a fake provider:
10 → 2 for the report, 2 for the whole endpoint.

**Freshness proved live in BOTH directions on one running server, with no restart.** With no
runtime: `reachable=false`, 6 known models. After a fake Ollama appeared on 11434, the very next
request answered `reachable=true`, **7** known models, with `fresh-fake:7b` discovered — a runtime
that appeared after boot, found without restarting. After the fake was stopped, the next request
answered `reachable=false` and the declared models selectable again — so a disappearance is not
served from a stale answer either.

**Verification.** `tests/test_model_probe_dedup.py` adds 18 tests (fakes only, no runtime
required): the probe count per report and per request, the five scenarios still distinct, the
opt-in snapshot leaving existing callers alone, two reports excluding each other, two reports
running concurrently in real worker threads sharing nothing, an unreachable runtime answering
honestly, a timed-out probe answered once per fact instead of once per question, a residency-probe
failure handled like an unanswerable one, a model pulled later being found, a model disappearing
not being served from an earlier report, and the endpoint itself at a 2-probe budget. Mutation
test: reverting the shared snapshot fails 3 of them (`5 != 1`, `20 != 12`, `5 != 1`).
`pytest --collect-only` went from 4,016 to **4,034** — exactly the 18 added. Both mypy views are
clean over 412 files, `docs/API.md` is in sync, and Ruff reports 0 findings on any added line.
No test was modified, skipped or weakened to make this pass.

## 59. Full application acceptance audit across Phases 1–26 — three defects, and the UI exercised as a user

The milestone reports said what each phase built and the integration audit asked whether the phases
are wired together; this pass asked the question those leave open — **can a person actually use
it?** It enumerated every surface from the running application (265 routes — 124 GET, 141 POST —
across 45 named path groups plus the root, eleven UI panels, 19 CLI subcommands, three example
plugins) and then exercised all of it: every route over
live HTTP, and every panel in a real browser. Full report in
[docs/REAL_USER_APPLICATION_AUDIT.md](REAL_USER_APPLICATION_AUDIT.md), the inventory in
[docs/REAL_USER_FEATURE_INVENTORY.md](REAL_USER_FEATURE_INVENTORY.md).

**The API surface is clean — 0 server errors across 265 routes.** 124 GET routes gave 95 OK and 28
contract-correct refusals (unknown-id 404s that each named the id they could not find, plus one
422 for a missing query parameter); 141 POST routes gave 61 OK and 80 refusals, none of them a 5xx.
The sweep had to be run twice: the first pass's tail hit the 120 req/min limiter, and a route that
answers 429 has not been exercised at all, so the rate-limited routes were re-probed in
window-sized batches until **0 remained unverified**. One apparent defect — `GET /events/stream`
"timing out" — was a harness artifact: it is an infinite stream, and a purpose-built listener
proved it returns 200 and relays **8 ordered `explore.progress` frames carrying the run's
`correlation_id`** while a real research run is in flight.

**D5 — an incomplete body answered 500 with a traceback (fixed).** Nineteen handlers read a
required field as `payload[key]`, so `POST /plan {}` produced `500 Internal Server Error` and a
`KeyError: 'goal'` in the log, while the rest of the same API answers 422 naming the field
(`/plan/run`, `/audit/delete`, `/benchmark`). The existing guard became `_required_field` and is
used at all 19 sites. The first version of the fix was wrong and the test caught it: `str(None)`
is `"None"`, which would have travelled on as a real value for a JSON `null`, so a null is now
treated as absent — the same class of bug the guard exists to prevent. Verified live after a
restart: 19/19 → `422` with the field named, and the whole POST surface re-run at **0 defects,
0 5xx**. `RequiredFieldValidationTests` (4 tests, 38 subtests) pins every route against empty,
blank and null bodies plus positive controls.

**D6 — every chat turn was stored and rendered twice (fixed).** One typed message in the Chat panel
produced **four** transcript rows, and after a reload the panel rendered every message twice. A
one-post probe ruled out the endpoint (one POST stores one row), which left two writers of the same
turn: `handle_request` appends the pair — for the UI, the CLI and the GUI alike — and `app.js`
posted the same two turns to `/chat/history` from `submitChat`'s `onSuccess`. The server is the
single writer now (it is the only path every client takes, and it records what it actually
returned); the client's append, and the two helpers that existed only to build it, are deleted.
Verified live through the UI: clear → type → send → reload → **exactly one pair**.
`ChatTurnRecordedOnceTests` pins the count, and `test_chat_history_is_server_fed_not_localstorage_fed`
was rewritten to pin the single-owner truth instead of the double-write contract it previously
asserted — the test was corrected, not weakened.

**D7 — the automation report and its actions disagreed about the id's name (fixed).** `GET
/automation` reports each task as `id` and the approve/run/enable/disable/cancel actions demanded
`automation_id`, so the obvious round trip — read the report, post the id back — was refused. Both
spellings are accepted now, and an unnamed task is still refused with a named 422. Verified live on
the running server: the id read from the report drove `approve` → `run`, leaving the task
`scheduled`, runs 1, failures 0 — and an audit record carrying that `automation_id`, which is the
automation → permission gate → `handle_request` → audit trail integration observed end to end.

**The UI was tested as a user, not through the API.** All eleven panels render and switch cleanly.
Chat was driven with genuine typed input and a genuine click ("what is the capital of France?" →
`CHAT`, 80 %, "Paris"; "what is 2 plus 2" → "4"). The Routing panel produced a live server trace —
`explore` 86 %, with each gate's verdict — rather than the embedded mirror. The JARVIS panel
planned "open notepad" and executed nothing, with the run button gated on the token-bearing plan.
The shared thread was then re-read after a reload. Persistence was tested by killing the process
and starting it again: 32 chat turns, the taught fact, the changed setting, the scheduled task with
its parsed schedule and the build artifacts all survived.

**Measured on this host** (`/ask` local 252.6 ms median; `/explore` ~3.3 s uncached versus 3.8 ms
on a 900 s cache hit, the cache key including the synthesis provider so a mode switch cannot serve
a stale report; `/intelligence` 4.04 s and `/diagnostics` 2.03 s as whole-report reads; startup READY
in 5–8 s; one page load ≈ 33 requests plus ~30 telemetry polls a minute). The honest figures are
reported that way rather than as a headline number: a cached median is not a latency claim.

**The tests that cover the changes were run and all passed: 147 tests, 380 subtests passed, 0
failures, exit 0 in 988.55 s**, over the four files the changes can reach
(`test_web_api.py`, `test_chat_transcript.py`, `test_web_platform.py`,
`test_brain_mode_and_tasks.py`) — which includes every pre-existing test in them, so the 41-call
site guard rename and the deleted client-side append broke nothing they cover. Mutation-checked
where it mattered: the first `_required_field` version passed the empty-body cases and failed the
JSON-null case, which is why that case is now its own assertion.

**Limits recorded rather than passed:** the full ~2,254-test suite was not run in one go,
**ruff is not installed on this host** so `mypy` was the static check (clean
on the changed file), and real desktop/browser/phone execution, real model inference and GPU/NPU
telemetry are unavailable here — every one of which the build reports as unavailable *with its
reason* instead of fabricating a figure. Follow-ups left open, not hidden: a rate-limited page fails
silently (two or three tabs exhaust 120 req/min; the panels stay empty and only the console says
why); `docs/AGENTS.md` still describes chat history as localStorage-resident after the thread moved
server-side; `docs/PHASES.md` stops at Phase 15 while the build is at Phase 26. Nothing was
committed or pushed.

## 60. Game-control readiness audit — the loop works end to end, the rate does not

A read-only audit of the interfaces a game would have to be driven through (screen, keyboard,
mouse), measured on this host rather than inferred from capability names. Report:
`docs/GAME_CONTROL_READINESS_AUDIT.md`.

**Verdict: NOT READY for real-time gameplay; GO WITH LIMITATIONS for a slow or turn-based game,
and only where every action is a label on screen.**

**What was proven working.** Three throwaway probes drove the real code against a disposable
window this audit created and owned — input was only ever sent while that window provably held the
foreground, and the previous foreground window and cursor were restored and verified afterwards.
`VisionController.guided_click('<label>')` completed end to end in **6148.5 ms**: capture →
`locate_element` → **Windows OCR** located the label at (1055, 269) in 618.4 ms → cursor moved to
the target exactly → `mouse_event` down/up → the window received `M_PRESS`/`M_RELEASE` → the
before/after diff verified the change (`changed: true`, 8.35 %, `change_near_click: true`, engine
`opencv`). A single key press was received as `KEY_PRESS` **and** `KEY_RELEASE` in 272.4 ms.

**What the measurements say.** One full-screen capture (2880×1800 at 200 % DPI) costs **571.0 ms**
(537.7–601.7, 6/6 distinct frames) — **1.75 Hz**, against the frame sampler's own configured floor
of `max_fps=5.0`/`min_interval_ms=120`, i.e. acquisition is 3.3× slower than the layer designed to
consume it. A minimal capture+keypress+capture loop is **≈1417 ms (0.71 Hz)**; a verified label
click is **0.16 Hz**.

**The defects this found, none of which were visible from the tests.**

* **The agentic observe layer is not wired to the desktop.** `UiPerceptionEngine` accepts a
  `window_probe` that `application.py` never passes, and `orchestrator._observe` calls
  `perception.observe()` with no `screenshot_path`, so the vision block guarded by
  `self._vision is not None and screenshot_path` can never run. Measured: `observe()` returns
  `source="none"`, 0 elements, empty `raw_text`; a full run of the real orchestrator (only the two
  OS runners stubbed) recorded six `browser |  | elements=0` observations and ended **failed** with
  "No observed evidence supports goal completion." Actions flow, verification is honest, and the
  loop cannot see. The tests are green because `test_agentcore.py` drives `observe(url=…)` through
  the browser DOM layer — they exercise the engine, not the application's wiring.
* **There is no coordinate-addressed input action and no key hold.** `DesktopActionType` has no
  mouse-move/click-at-point and no key down/up; the only click path is label-addressed through
  `locate_element`, and the only mouse code is a fixed 40 ms down/up pair inside `_vision_click`.
  Measured: `SendKeys('{a 5}')` produced **5 discrete press+release pairs, not a hold**, with a
  press→release gap of ~11 ms. The reassuring half of that result is that presses equal releases
  (6/6), so input can never be left stuck down — a property a hold primitive must preserve.
* **Coordinate-space mismatch fails silently.** The first click probe targeted (328, 261) and the
  cursor landed at exactly (164, 131) — a clean 2.0× miss — because the probe process was
  DPI-unaware while the app's PowerShell input script calls `SetProcessDPIAware()`. No error was
  raised; only the target window's own event log exposed it. The app is internally consistent
  (capture and input are both physical-pixel), but any new coordinate path must be DPI-aware end to
  end.
* **A window can be named but not measured.** `_window_lines` returns `process|title` only — no
  rect, client area or monitor — so a plan cannot compute an in-window offset or bound input to a
  target window. Capture is also primary-display only (`Screen.PrimaryScreen.Bounds`).
* **The declared vocabulary is wider than the executable one, and narrower than the task.** The
  capability registry (58 rows, 9 screen/input-relevant) declares no coordinate click and no key
  hold, and its three device rows — `volume_control`, `brightness_control`, `media_control`, all
  with executor `desktop_controller` — are understood but not routable, none being in
  `_DESKTOP_INTENTS`. `press_key` is the one capability consistent across all four layers
  (registry, intent, `_DESKTOP_INTENTS`, agent tool); `take_screenshot` declares
  `file_exists_verifier`, i.e. a file existing standing in for a capture being right. Checking
  this also surfaced a fallback worth knowing: unmatched desktop phrasing is aimed at
  `EXECUTE_SCRIPT` (`controller.py:93-94`) rather than refused — gated by `desktop_control` +
  `shell_execute` and a token, so it cannot run itself, but it is the wrong target for a
  mis-parsed game phrase. The three example plugins touch no screen or input surface.

**Tests:** 312 passed / 51 subtests (`test_desktop, test_vision, test_vision_manager,
test_vision_pipeline, test_vision_model_config, test_buglog_vision,
test_jarvis_desktop_vision_fixes, test_perception`) at exit 0 in 538.94 s, and 151 passed / 84
subtests (`test_agentcore, test_embodied`) at exit 0 in 468.21 s. An earlier invocation naming a
nonexistent file exited 4 with "no tests ran" and is recorded as such rather than dropped. The full
suite was not run, no game was launched, no online game was touched, no feature was added, Phase 27
was not started, and nothing was committed or pushed.

## 61. Game-control remediation — measurement first, and the measurement found the bug

§60 left six essential blockers. This pass implemented them, and every claim below is a measurement
on this host, not a capability name. Report: `docs/GAME_CONTROL_READINESS_AUDIT.md` §10.

**Capture became one process, not one process per frame.** `desktop/capture.py` now owns
`PersistentScreenCapture`: a long-lived PowerShell host that captures through the same
`CopyFromScreen` program, started lazily on the first frame, restarted once if it dies, and backed
by the historical one-shot path when it cannot start (so an exotic shell setup loses speed, not
function). `scripts/benchmark_screen_capture.py` runs both arms in one session: the one-shot path
sustained **1.70 fps** (median 587.6 ms, p95 607.5 ms) and the worker **8.23 fps** in steady state
(median 121.3 ms, p95 129.0 ms), repeated at **1.65 → 8.27 fps**. All 12 frames were distinct
SHA-256s and fresh; one spawn, ~150 MB working set, 1,562 ms CPU, and cleanup verified by
`pid_gone`. The first frame costs the worker start (+~606 ms), which is recorded rather than hidden.
`_take_screenshot` still reports the same fields plus `capture_mode`, `capture_ms` and a
three-part `freshness`; `fresh` now means *this call wrote this frame* (previous mtime + recency +
PNG signature), because the audit's "a file exists" check would pass on yesterday's screenshot.

**Input became coordinate-addressed, and the safety half was built with it.** `MOUSE_MOVE`,
`MOUSE_CLICK`, `MOUSE_BUTTON_DOWN/UP`, `KEY_DOWN/UP` and `WINDOW_GEOMETRY` were added to the
existing action enum, runner, planner, tool catalogue and permission scopes — not a second input
stack. `desktop/input.py` holds the two rules that make it safe: `InputGuard` is the ONLY path that
sends input and records every held key/button, releasing it on completion, exception, cancellation,
timeout or `stop_input()`; `validate_input_target` refuses when the window's identity changed
(handle/pid/title), when the point is outside the client area, or when a required foreground test
fails. The worker that captures is the worker that injects, so a coordinate read off a frame and a
click live in one physical-pixel space.

**The live probe found a defect the tests could not.** Against a disposable Win32 window the probe
measured move **8.5–14.1 ms** with the cursor landing exactly on target, click **15.0–21.2 ms** with
the window receiving `M_PRESS:1`/`M_RELEASE:1`, a genuine **0.46 s key hold** (exactly one press
during, one release after — the audit had measured `SendKeys('{a 5}')` as five ~11 ms taps), a
0.30 s mouse-button hold, and `stop_input()` releasing a held `w` so presses equalled releases
(**4/4**). The first probe run then could not restore the cursor: it read `GetCursorPos` without
`SetProcessDPIAware()` and got virtualized coordinates — the audit's own 2.0× trap, reproduced from
a second code path, which is why the probe now declares awareness first and verifies the restore.
The second run exposed a real product bug: the worker reports the client rect as
`(offset_x, offset_y, width, height)`, and `WindowGeometry.contains()` compared an absolute point
against the width/height as if they were absolute edges. Every point past `x=840` on a window whose
left edge was at 440 was refused as "outside the client area". The existing fixtures could not see
it because they place the window at (0, 0). Fixed with `client_bounds()` (edges computed from the
origin) and five tests on a window at (440, 360); a click on the title bar and one outside the
window remain refused, with the *clients* extent now named in the error.

**The agentic loop can see.** `application.py` now passes the desktop runner's window probe, the
approval-gated capture and the OCR reader into `UiPerceptionEngine`, and `orchestrator._observe`
requests desktop layers for every task that is not a browser task. Measured on the same engine that
returned nothing in §60: **`source="none"`, 0 elements, no evidence** became
**`window_probe+browser_dom+screen_text`** with 7 window elements, 265 OCR words and 1,846
characters of real screen text (`evidence: true`). Steady state is **1.34–1.38 s** per observation
(first call 3.12 s); the halves are capture 250.7 ms, OCR 690.9 ms, window probe 349.5 ms. A cold
process measured 9.53 s and that outlier is recorded too. A browser observation is unchanged —
`include_desktop=False` pays for neither a capture nor a probe, pinned by a test. Real observations
also exposed a verifier bug: `_needles` accepted generic words, so `"application"` matched
`ApplicationFrameHost` and a stubbed action was reported COMPLETED; the stopword set now keeps only
the goal's distinctive nouns, and two tests pin both directions.

**Two safety answers changed shape.** Unmatched desktop phrasing is refused after the GIL fallback
(`status: "not_an_action"`, empty workflow, no token) instead of being aimed at `EXECUTE_SCRIPT` —
the audit's §2 finding, gated but the wrong target. And `_take_screenshot`'s freshness rule needed
a slack constant after NTFS recorded a real frame's mtime 0.1 ms *before* the request stamp.

**Tests:** 47 passed `test_desktop_input.py`; 12 passed the capture-protocol/screenshot-evidence
groups; 37 passed `test_agentcore.py`; 8 passed + 2 subtests the desktop plan/token group of
`test_application.py`, including the new refusal and real-chain tests; the whole
`test_route_shape_contract.py` passed (18 tests, 90 subtests, real HTTP through `TestClient`,
including the new desktop refusal pin), and the full `test_desktop.py` passed (74 tests, 20
subtests). Both mypy views are clean (414 files) and `docs/API.md` is in sync. The live probe (`nc_input_probe.py`, temp, not committed)
is the acceptance evidence for real input; the unit tests use a fake worker and pin the protocol and
the release invariant, which is exactly why the origin bug needed a live window to surface. No game
was launched, no online service was touched, Phase 27 was not started, and nothing was committed or
pushed.

## 62. NovaForge NF-01 — a session that observes, and says only what it observed

The first NovaForge milestone is a gaming workspace, not a game player. Full report:
`docs/NOVAFORGE_NF01_REPORT.md`. The user-facing surface is one sidebar panel ("Forge Mission
Control") with Mission Control, Live Session and Session History; the backend is a session manager
that observes exactly one validated window. Nothing in it decides, acts or claims completion, and
the panel prints "Not available in NF-01" on the Proposed, Executed and Verified stages instead of
borrowing a neighbour's status.

**Composed, not rebuilt.** The manager takes `capture`, `geometry`, `window_lines` and
`release_inputs` as injected coroutines, wired in `application.py` to the same desktop runner a
spoken command uses, so the persistent capture worker from §61 and the `InputGuard` release path are
the only ones that exist. Persistence is the shared `JsonStateStore` (`novaforge.session`), the
permission question goes to the one `PermissionManager` (`novaforge.session`, declared MEDIUM, no
confirmation because no input is sent), and lifecycle events publish on the app-wide bus. Twelve
authenticated `/novaforge/*` routes are declared in the API surface, the consumer registry (the panel
polls them, so `no-render`), `docs/API.md` and tests.

**The lifecycle refuses to lie.** Nine states with one transition table; an illegal move raises
`SessionTransitionError` rather than overwriting. `COMPLETED` is unreachable because no verifier
exists in this phase: a time limit or exhausted action budget ends `STOPPED` with a reason that says
the objective was NOT verified. Pause is `RUNNING → PAUSING → PAUSED`, with the API waiting for the
loop to acknowledge, so "the UI asked" and "the loop stopped" are different facts. A record left
mid-run is reconciled on boot to `STOPPED/application_restarted` with an input-cleanup note, never
restored as a `RUNNING` state a UI would trust.

**Frames are observations, not decoration.** A capture that does not report `fresh` is recorded with
`evidence=false` and the sentence "nothing is shown as live"; capture errors are recorded without
killing the session. Frames are cropped to the pinned window (handle and pid, not just title), the
crop now reports clipping when the window extends past the captured display (the live run exposed
that a partial frame previously looked complete), and a frame entirely outside the display keeps the
full screen with a note. Frame serving resolves the path and requires it under the NovaForge frame
root.

**Live exercise.** Against a disposable window whose `TICK` counter advances: 79 frames captured
(newest 30 retained, seq 50–79), 1426 × 626 window crops, capture median 135.6 ms / p95 144.3 ms.
Forge Vision showed the counter advancing; it froze on pause for 3 min 11 s and advanced again on
resume; killing the target auto-paused with `target_lost` and the UI showed a paused session rather
than a frozen "live" feed; stop recorded `presses 0 / releases 0 / held_after 0`. Pause, resume and
loss were each judged by the counter, not by a status label. Before the run, Start was tightened to
carry the validated handle/pid through, because title-only revalidation would accept a replacement
window.

**Checks.** 61 passed across `test_novaforge.py`, `test_novaforge_api.py` and `test_novaforge_ui.py`
(exit 0), `mypy src` clean (417 files), `generate_api_reference.py --check` in sync, and the 14
route-contract tests plus 320 subtests green. The full suite was not run; no game was launched, no
online service was touched, NF-02 was not started, and nothing was committed or pushed.

## 63. NF-01 verification pass — eleven defects, found by probing the seams rather than re-reading the report

The phase was re-audited against its own objectives instead of against its passing tests. The method
was to make each injected seam behave badly and read the persisted state back, then ask the panel
what it would say. Report: `docs/NOVAFORGE_NF01_REPORT.md` §"Verification pass". Nothing outside NF-01
was touched and no new feature was added.

**Backend defects (fixed, each with a regression test).** A window probe that RAISED produced HTTP
500 from `/novaforge/windows` and `/novaforge/validate` instead of the documented "unavailable, with
a reason" (the docstring had promised the latter). A geometry probe that raised produced 500 on
validate/start and turned a running session into FAILED; it is now a field-level reason, a mid-session
`target_unreadable` pause, and a resume that refuses with the probe's error until the probe works.
The window picker deduplicated by TITLE while validation counted raw lines, so it listed one window
for a title that validation refused as "2 windows match" — a picker promising a target that cannot
start; entries are now unique by (process, title). A time limit was ignored while paused (measured: a
1 s mission still PAUSED at 1.4 s) even though duration is wall-clock; the paused loop checks the
limit and ends `STOPPED/time_limit`. The mission save reported success when the store dropped the
write (measured: `valid: true` with an empty read-back); `persisted` is now measured by reading the
snapshot back and the panel says "NOT saved". Restart reconciliation was in-memory only (measured:
API said STOPPED, the file still said RUNNING); it is written back. An action budget was offered as a
limit that can never fire in an observe-only phase (measured: `max_actions=1`, 16 frames, RUNNING, 0
actions); the record now publishes `max_actions_enforced: false` and the form says it is stored for
later phases.

**Panel defects (fixed).** A running session with no frame yet said "No session is active"; an older
overlapping frame fetch could paint over a newer one and be labelled live; the object URL survived a
session ending. The first two are now pure decisions (`visionEmptyText`, `frameStillCurrent`) tested
in Node, and `node --check` passes.

**Verified.** Phase suite **72 passed** (61 before), including the new tests; the paused-limit test
was mutation-checked (remove the check → fail, restore → pass). `test_web_platform.py -k "NovaForge
or Contract"` 32 passed / 320 subtests; `tests/test_route_shape_contract.py` 18 passed / 90 subtests
in 249.72 s; `mypy src` clean over 417 files; `docs/API.md` in sync. The full suite was not run, no
game was launched, and nothing was committed or pushed. Remaining issues are recorded in the report:
the action budget cannot apply in NF-01, `windows_available` is a capability claim rather than a live
probe, and the JS fixes were not replayed as a browser race.

## 64. NF-02 — Forge Telemetry & Guardian: measured, bounded, and honest about what it cannot enforce

The session records NF-01 wrote were enough to observe; NF-02 makes them *measurable* and *bounded*.
Report: `docs/NOVAFORGE_NF02_REPORT.md`. Nothing outside NF-02 was touched, NF-03 was not started.

**Telemetry is measured where the fact occurs, never inferred.** `novaforge/telemetry.py` holds one
bounded `TelemetrySnapshot` per session record, written by the manager's own tick/pause/resume/
finalize path so no second observer can double-count it. It reports frames, stale captures, capture
failures, the measured latency around the capture await (count/min/median/p95/max/mean, with p95
withheld below 20 samples and the exact 120-sample window named), last-frame age, frame gaps against
a cadence-derived threshold, monotonic active/paused seconds and pause count, state changes, end
reason, target checks/losses/identity changes/unreadable probes, and an observed frame rate only once
a second of active time and a frame exist. The honesty rules are the phase's: zero is a measurement
(`frames: 0`, `capture_failures: 0`), an unmeasured figure is `null` — actions are `available: false`
because no action path exists, and CPU/RAM/GPU/NPU report `unavailable` with a reason instead of a
borrowed machine-wide reading. Tick persistence is throttled to `persist_interval` (2 s) while
lifecycle moves write immediately. The benchmark (`scripts/benchmark_novaforge_telemetry.py`)
originally reported aggregation ≈ 3.2 µs/frame and snapshot serialization ≈ 0.0407 ms with the two
60-frame loop arms cadence-bound at ≈ 31.6 fps ("not separable, no speedup claimed"). §65 found that
figure timed only `json.dumps` and that the arms do separate; the corrected, repeated measurement is
aggregation 3.73–4.22 µs and serialization 0.0725–0.1121 ms (`to_dict()` + `json.dumps`), with
throttled persistence 0.21–0.26 s faster per 60 frames (~9–11 % of loop wall time). On the real
capture path, `scripts/benchmark_screen_capture.py` measured
6/6 fresh, distinct frames at a steady median 119.7 ms / mean 120.5 ms → 8.3 fps (NF-01's report had
135.6 ms median), one worker spawn, cleanup verified.

**Guardian is a policy over the one session record, not a second controller.** `guardian.py` derives
the safety state, target-validation state, limits, controls, cleanup view, interventions and a
guarantee table from the authoritative `SessionRecord`. Cancel and emergency stop share one bounded
abort: record the intervention, set the stop event, cancel the task, wait at most `stop_timeout`,
finalize through the single `_finalize` (which releases input through the existing
`release_all_inputs` and closes telemetry), persist, and answer with the confirmed result and
`stop_latency_ms`. A repeated request on a terminal record returns `already_stopped: true` with
`stop_latency_ms: null` and does nothing — pinned together with the release count. The time limit is
checked while running **and** paused, and is now measured with `time.monotonic()` so a wall-clock
change cannot extend it. A raising `release_all_inputs` is reported `ok: false` with the exception in
the note rather than swallowed. `input_safety_decision()` is the boundary a future input phase must
call; it refuses unless the session is RUNNING against its pinned target and today also refuses
because no gameplay input path exists (`INPUT_PATH_AVAILABLE = False`). The one guarantee NF-02 cannot
make — an action budget over an action path that does not exist — is `configured_not_enforceable` in
the payload, in the panel's limit list and in `guarantees`.

**API and panel.** Three routes: `GET /novaforge/sessions/{id}/telemetry`, `POST …/cancel` and
`POST …/emergency-stop`, all authenticated, registered in the handler, the `ApiSurface`, the consumer
registry and `docs/API.md` (the session route now also carries `telemetry`, `guardian` and the
`can.cancel`/`can.emergency_stop` flags). The panel gained Telemetry and Guardian tabs, a Cancel
button, per-metric `unavailable` text (`metricText` renders `0` as a measurement and `null`/`NaN` as
unavailable), limited/enforced rendering (`guardianLimitState`), and an Emergency Stop that disables
itself until the backend answers and then reports the confirmed state, cleanup and bounded wait; a
stale in-flight poll is discarded by a response token (`responseStillCurrent`). The NF-02 sidebar
entry is no longer "planned"; NF-03…NF-06 stay disabled.

**Verified.** `test_novaforge.py` **61 passed** (6.98 s), `test_novaforge_ui.py` **20 passed**,
`test_novaforge_api.py` **23 passed** (297.37 s, real app per test), `test_route_shape_contract.py`
together with the two NovaForge files **97 passed / 90 subtests**, `BackendFrontendContractTests`
**10 passed / 289 subtests**, the static cache/asset-version pins **3 passed / 12 subtests**, both
mypy views clean over **419 files**, `generate_api_reference.py --check` in sync. A live pass through
the served panel against a disposable Tk window then showed the Telemetry tab measuring 22 frames (0
stale, 0 failures, 0 gaps, worker-spawn largest gap 1359.4 ms, CPU/RAM/GPU/NPU `unavailable`, actions
`unsupported`), the Guardian guarantees marking action budget and gameplay input **NOT enforced**, and
Emergency Stop confirming only after the backend answered ("session STOPPED, input cleanup ok (no held
input), bounded wait 8s"; persisted intervention `emergency_stop/stopped/5.8 ms`, cleanup `ok`,
`held_after 0`). That pass found a real defect the tests had not asserted — a Guardian abort persisted
`end_reason: "stopped"`, the finalize default, instead of naming the abort — now fixed with unit and
HTTP assertions. The scope runs 104 tests, up from NF-01's 72. The full repository suite was not run;
no game was launched, no online service was touched, and nothing was committed or pushed.

## 65. NF-02 verification pass — the boundary, the cap and the benchmark all claimed more than they measured

The phase was re-audited against its objectives by probing each seam and reading the persisted and
served state back. Report: `docs/NOVAFORGE_NF02_REPORT.md` §"Verification pass". **Six defects,
fixed with a regression test each.**

**Safety boundary.** `input_safety_decision()` checked RUNNING + a pinned target, but not that the
identity had been confirmed for the CURRENT run: state alone could read as safe before the first
geometry check or after a pause. The record now carries `target_validated` (set by a matching tick
and by resume's fresh check, cleared on a target event), it is persisted and surfaced as
`guardian.target.validated`, and the boundary refuses while it is false. Mutation-checked by the new
test's four states (unconfirmed → pending, tick → valid, loss → cleared, resume → valid).

**Bounds that were only half-bounds.** Evicting a session from memory left its frame directory on
disk forever, so the session cap bounded the record list while the installation grew without limit;
the directory is now removed (resolved, confined to the frame root, active session never evicted).
And a restart that loaded an over-cap snapshot trimmed memory but only wrote it back when it had also
reconciled an active record, so the file kept listing sessions the backend had dropped;the trimmed set is now persisted (both eviction tests are mutation-checked: disabling the directory
removal, or hiding the trim count from `_load`, makes the right test fail). `history()` had the opposite problem in the other direction: its docstring
promised "compact rows" while every row shipped the raw persisted telemetry, latency window
included — dropped, with a unit assertion and an HTTP assertion that `latency_window_ms` cannot
appear in `/novaforge/sessions`.

**A note that could be false.** When the release path reported more releases than presses, no input
was held (so `ok: true` was right) but the note still read "presses matched releases"; it now says
the counters disagree. The telemetry benchmark had the same shape of error: `measure_snapshot` timed
only `json.dumps` while its note and the report claimed `to_dict()` + `json.dumps`. Both are now
timed, which doubles the measured cost and — in three consecutive re-runs — shows the persistence
policies DO separate: 2.113/2.124/2.139 s throttled versus 2.323/2.385/2.389 s write-every-frame at
60 frames. The earlier "difference 0.008 s ≈ noise, no speedup claimed" note was therefore wrong
about the measurement, not conservative about the conclusion; the throttled arm runs first (colder),
so arm order does not explain the gap. It remains a synthetic-capture policy measurement.

**Panel.** The new `NovaForgeRendererDomTests` drives the REAL `renderTelemetry` and
`renderGuardian` against a minimal DOM shim with live payload shapes, so zero/unavailable/
unsupported/"configured — NOT enforced" and the no-session state are asserted on the rows the panel
builds rather than on source substrings.

**Verified.** Phase suite **122 tests** (74 unit + 25 panel + 23 HTTP), up from 104; with
`test_route_shape_contract.py` **117 passed / 90 subtests**; `BackendFrontendContractTests` 10 passed
/ 289 subtests; both mypy views clean over 419 files; `docs/API.md` in sync. Full repository suite not
run; no game launched; nothing committed or pushed. Remaining issues moved into the report §7,
including the sequential-arm caveat and the fact that evicted sessions' frames are deleted with
them.

## 66. NF-03 — Evidence Timeline & Replay: what actually happened, in order, with the evidence and nothing re-executed

NovaForge sessions were already observable and measurable; NF-03 makes them **inspectable after the
fact**. Report: `docs/NOVAFORGE_NF03_REPORT.md`. NF-04, NF-05 and NF-06 were not started.

**The timeline is a recording, not a story.** `novaforge/timeline.py` declares the event vocabulary in
one table (`EVENT_SPECS`): lifecycle moves, target validated/lost/changed/unreadable, frame
captured/rejected, capture failure, observation recorded, telemetry snapshot, Guardian intervention,
error recorded, input cleanup and timeline persistence results. An unknown type raises instead of being
filed under a guessed category, and there is deliberately no `action.*` or `verification.*` type —
NF-03 has no action or verification stage, so the API, the panel and the report say so rather than
emitting fiction. Every event carries a unique id, a per-session `seq` assigned under the log's
single-threaded append (the ONLY ordering key), a wall-clock `at` label that is never sorted by,
`elapsed_ms` from `time.monotonic()` relative to the session origin (null when a restart lost that
origin, never fabricated), a source, a payload bounded in string length, item count AND depth, and
bounded evidence refs. Duplicate `event_id` ingestion is idempotent; the log is capped at 240 events
per session and reports what retention dropped.

**Persistence is verified, not assumed.** One snapshot per session in the shared `JsonStateStore`,
written through the manager's existing throttled path. `JsonStateStore` deliberately drops a snapshot
it cannot replace instead of raising, so when a session closes the manager reads the snapshot back and
compares its highest stored `seq` with the newest event in memory: `persistence.state: verified`, or
`failed` with the expected/stored sequences, an error on the session and a `timeline.persistence_failed`
event. A restart restores each stored log before reconciliation; a session that predates NF-03 (or whose
snapshot is gone) gets a timeline reconstructed from its persisted record with every event marked
`derived: true` — never presented as a recording. Eviction deletes the stored namespace with a
`cleared` marker, so deleted evidence cannot be resurrected by a later read.

**Evidence resolves or explains itself.** References are bounded identifiers — a frame `seq`, an
observation index, an intervention timestamp — never file paths and never image payloads. A frame
resolves through the same confined `frame_path` the frame route uses; a pruned frame becomes
`available: false` with the retention reason while the event stays inspectable, and a corrupt file is
reported by its own reference rather than swapped for another. The verification pass found a real
provenance defect here: the NF-01 record keeps only its newest 30 observations and numbers new ones
from the current list length, so several can share `index: 31`; index-only resolution returned the
oldest retained match — a different observation than the event named. Observation and intervention
refs now carry their recording timestamp, and a ref that matches several entries reports the ambiguity
instead of substituting one.

**Replay cannot act, by construction.** Three authenticated GET routes (`/timeline` paged and
filterable, `/timeline/{seq}`, `/timeline/compare?left=&right=`) registered in the handler, the
`ApiSurface`, the consumer registry, `docs/API.md` and tests. `timeline.py` contains no lifecycle or
input call, the handlers only read the manager, POST is 405, and an HTTP test asserts a stopped
session's state is unchanged afterwards. The payload advertises `read_only: true` with `can_*: false`,
and the panel renders its banner from those flags rather than from the absence of a button. Failure
classification names only categories the record establishes (`capture_failure`, `target_loss`,
`timeout`, `guardian_cancellation`, `persistence_failure`, `unexpected_exception`, plus `unknown` for
an error at an unclassified location), cites the events that justify each one, marks direct versus
inferred, and never claims success — `completion.verified` is always false because no objective
verifier exists. Comparison reports 17 rows; an unmeasured figure is `None` with a reason, never zero,
and action/verification rows are `available: false`.

**Panel.** The sidebar **Evidence (NF-03)** destination now opens the sixth Forge tab: session
selector, category/source/severity filters learned from returned events, chronological list, inspector
with payload and per-reference evidence state, an authenticated frame viewer (a token-carrying `fetch`,
never an `<img src>`), Prev/Next, Load more, the failure-classification card, a two-session comparison
card, and distinct loading/empty/unavailable/auth-error/persistence-failed states. A stale
session/filter response and a stale frame response are each discarded by request tokens.

**The verification pass found eight more defects.** A timeline snapshot with an unrepresentably long
integer or a deeply nested payload could raise `OverflowError`/`RecursionError` out of the manager's
constructor during restore — `_finite` now treats an unfittable number as unusable and both payload
containers stop at depth 2. An ambiguous intervention reference reported "no timestamp" when it
carried one. A failed shutdown stop path could lose the session's final events; shutdown now flushes
the dirty logs in a `finally`. A corrupt (non-PNG) frame file is pinned as reported by its own
reference, never swapped. The Forge roadmap card still claimed NF-03 was unimplemented and described
it as "per-action replay with visual proof", which NF-03 has no stage for — it now marks NF-02/NF-03
implemented and says NF-04–NF-06 are not. A loaded page's event count showed the newest page's size
("40 of 240" while 140 were displayed). A recorded timeline listed the derived-order limitation it
does not need, and the panel did not render the applicable limitations at all. The unused
`TimelineEvent.to_summary` helper and the no-op `summary` parameter were deleted.

**Verified.** `test_novaforge.py` + `test_novaforge_timeline.py` + `test_novaforge_ui.py` +
`test_novaforge_api.py` **187 passed in 408.97 s**; `test_route_shape_contract.py` +
`test_web_platform.py` **63 passed / 416 subtests**; the static-asset subset of `test_web_api.py`
**13 passed / 55 subtests**; both mypy views clean over **420 files**; `docs/API.md` in sync; every
static JS file passes `node --check`. Measured here (`scripts/benchmark_novaforge_timeline.py`):
append 10.285 µs/event, snapshot write 1.315–4.078 ms (1–240 events, 935 B–170,575 B, ~710 B/event),
read+restore 1.571–20.869 ms, retrieval classify 0.029 ms / page of 100 0.014 ms / filter 0.017 ms,
real recorded session 1.342 s wall with a 7.516 ms timeline page, single event 0.015 ms, compare
0.205 ms, restart read 7.714 ms, persistence verified. The panel was re-verified live in a browser
after a server restart against a deterministic capture double (74-event session; only applicable
limitations shown; count read 74 of 74). The full repository suite was not run; no game was launched,
no gameplay input was sent, and nothing was committed or pushed.

## 67. NF-04 — Benchmark Lab: the same run twice, measured on evidence that already exists

NF-03 made a session inspectable; NF-04 makes it **repeatable and comparable** without inventing a
score. Report: `docs/NOVAFORGE_NF04_REPORT.md`. NF-05 and NF-06 were not started.

**A benchmark run is one real session, not a parallel pipeline.** `benchmark_lab.py` submits the
scenario through the existing `NovaForgeManager`, so the manager's own validation, lifecycle, capture
loop, Guardian record, telemetry and NF-03 timeline all apply; the lab then reads that record back on
finalize. There is no second session manager, store, event bus or capture path. One attempt at a time
uses the manager's one session slot, so a benchmark cannot overlap a Mission Control session, and
preflight/start refuse with a conflict (409) rather than queueing.

**Measurement is typed, never defaulted.** `benchmark.py` declares a versioned scenario catalog and a
25-entry metric catalog. Every metric row is `measured` (printed from telemetry), `derived` (formula and
both inputs named in its source) or `unsupported` with `available: false` and a reason —
`objective_success`, `actions_executed` and `completion_time_seconds` are unavailable because NF-04 has
no verifier and no action path, and a
p95 under 20 samples is unavailable rather than a number computed from four points. `gameplay-objective`
is a catalog entry marked unsupported with the reason it cannot run; starting it is a 422. Config
validation (`1–300 s`, `0.05–5 s`, notes ≤500 chars, the scenario's minimum frames) happens before any
record exists, and preflight measures the live window without starting anything.

**Status comes from the ending.** `_terminal_status` maps the session's real state and end reason:
`completed` only for a time-limit/completed session that recorded the scenario's minimum frames and
latency samples; `aborted` for cancellation, a runner deadline, an outside stop, shutdown or a stored
`running` record recovered after a restart; `failed` when the session failed; `invalid` when start was
refused or the required data is missing. Every terminal reason says the run is **data complete**, not a
won game, and `objective.achieved` stays `None` because no verifier exists. Cancellation goes through
`manager.stop`, so input cleanup and the intervention record still happen — a benchmark cancel is not a
second abort path.

**Aggregation and comparison count what they exclude.** Eligible runs are `completed` + valid AND
recorded on the same basis — the newest eligible run's configuration, target geometry and operating
system define the cohort, because a 10 s and a 300 s observation do not share a frame count. Every
other attempt (by status or by configuration) is listed in `excluded` with `excluded_by` and its
reason, never folded into a metric as zero.
`compare_runs` refuses scenario/version, budget, interval, window title/geometry, OS, mixed-config and
non-eligible pairs with a stated reason, then reports per-metric left/right/delta and an explicit
`not_established` verdict — NF-04 invokes no model or policy, so declaring a model "better" would be
fiction. A single run per side has no variability and the payload says so instead of implying one.

**Persistence survives the process.** Runs live under one namespace (`novaforge_benchmarks`), capped at
60 attempts, written on every terminal transition and every 20 polls. `_load()` preserves an
unrecognised status as `invalid` and recovers a `running` record as `aborted` — a benchmark run is never
resurrected as active after a restart. The record stores the scenario **snapshot** (what the run was
asked to measure), not a second copy of the metric definitions; the catalog serves those.

**Panel.** The sidebar **Benchmarks (NF-04)** destination now opens the seventh Forge tab: catalog with
support status and scenario detail, a live-window picker, budget/interval/notes, a Validate→Start gate
(Start stays disabled until preflight passes), the live run card, history with every attempt and its
reason, aggregate with exclusions, run detail with typed metric rows and JSON export, and the
compatible-comparison card. A stale poll is discarded by a request token; loading/empty/unavailable/
auth-error/conflict states are distinct.

**A verification pass found nine defects, each fixed with a regression test.** Six unavailable metric
rows shipped an empty reason (`frame_gaps`, `max_gap_ms`, `latency_median_ms`, `duration_seconds`,
`active_seconds`, `target_checks`) — the row builder now guarantees a reason and every collector states
one; a missing median quoted the p95 rule instead of saying no latency sample existed; `true` was
accepted as a one-second budget/interval and `2.9` truncated to `2`, so booleans and non-integral
seconds are now refused; aggregation pooled a 10 s and a 300 s run into one "255 frames" median and is
now cohort-scoped (with the cohort named and other configurations listed); comparison checked only the
first run on each side, so a side mixing window geometry or operating systems is now refused; a
persisted run was assumed rather than read back, so a terminal write now reports `persistence.state:
verified|failed`; the UI rendered a missing duration as `0.0 s` (`Number(null) === 0`), called three
frame references "retained frames", reset the validated form when the tab was re-opened, and defaulted
both compare sides to the newest run.

**Verified.** `test_novaforge_benchmark.py` **50 passed / 97 subtests**, `test_novaforge_ui.py` **48
passed**, `test_novaforge_benchmark_api.py` **15 passed in 212.64 s** through the real `create_app()`,
and the NF-01/02/03 regression **147 passed** (116 unit/timeline + 31 HTTP) — **260 NovaForge tests**;
`test_route_shape_contract.py` + `test_web_platform.py` **63 passed / 425 subtests**; both mypy views
clean over **422 files**; `docs/API.md` in sync; every static JS file passes
`node --check`. Measured (`scripts/benchmark_novaforge_benchmark.py`, deterministic PNG capture seam):
runner wall 2114.47/2124.42/2140.20 ms for 3 × 2 s runs (20–80 ms session overrun), finalize
17.72–19.84 ms including the verified read-back with collection 0.24–0.58 ms,
`history`/`aggregate`/`compare` 0.078/0.829/0.351 ms, restart read 0.062–0.126 ms, snapshot 42,534 B
for 3 runs and 84,931 B for 6 (~14 KB per run). The read-back is the dominant finalize cost on this
host (a 42 KB store read measured at 13–17 ms), and it is bounded by the 60-run cap. The
panel was verified live against a real Notepad window: preflight measured 1388 × 1294 px and 17
expected opportunities, two 4 s runs completed (6 and 7 frames, 201.242 / 206.828 ms median latency),
aggregate read `2 ELIGIBLE / 2 ATTEMPTS`, comparison was `COMPATIBLE` with `Not established`, JSON
export was enabled and the console held no errors. No game was launched, no gameplay input was sent,
and the full repository suite was not run.

## NovaForge NF-05 — Controlled Game Evaluation

**The milestone's honest answer is "not yet", and NF-05 is built to say exactly that.** NF-05 adds a
compatibility registry, a readiness gate and a baseline-first evaluation record — and then reports that
this build has **no controllable environment and no objective verifier**, so every runnable evaluation is
`OBSERVATION_ONLY`, no gameplay input is sent, no game is launched and no objective is claimed.

**One registry, and validation that refuses to overstate.** `novaforge/games.py` holds versioned
`GameRecord`s (`disposable-window`, `offline-game-window` — both `OBSERVATION_ONLY`; `gameplay-objective`
— `UNSUPPORTED`) with capabilities, requirements, scenario compatibility, offline classification with its
evidence basis, and known limitations. `validate()` is the honesty contract: a `SUPPORTED*` entry must
declare `control` AND an available input path AND an available objective verifier ("capture alone is not
control"), an `OBSERVATION_ONLY` entry may not declare `control`, an unsupported entry may not declare a
mode, an unavailable verifier must say why, and **no record may claim launch support**. The catalog
therefore reads `2 runnable · 2 observation-only · 0 controllable`.

**Readiness is judged before anything runs.** `readiness_checks` answers **14 required/optional checks**
per request against the live window — compatibility, evaluation mode, target identity and uniqueness,
fresh-frame capture, observation source, objective verifier, gameplay input path, Guardian stop/cancel,
input cleanup, benchmark configuration, evidence persistence, offline declaration and the exclusive
session slot — each with the evidence it was judged on and, on failure, the reason. A capability the build
does not have is `unavailable` (the objective verifier, with its reason) rather than a green row; a
required failure makes `ready` false, names the blocking checks, and refuses the run. There is no override
in the UI and none in the API: the way past a failed check is to fix the condition.

**An evaluation is a record around one NF-04 run.** `evaluation.py`'s `NovaForgeEvaluationLab` composes
the benchmark lab over the session manager — same one-session slot, same Guardian stop path, same NF-02
telemetry, same NF-03 timeline. Start re-validates server-side, requires an explicit `confirm: true`,
enforces the caller's pinned target identity over the freshly measured one, and refuses a concurrent start
with a 409 **after retaining the attempt** as `invalid` with its reasons, because hiding an attempted
evaluation is the same lie as hiding a failed one. Terminal statuses are `completed` (the record's own
reason says *data complete*), `failed`, `aborted`, `invalid` and `unsupported`; benchmark status maps
through one table, and cancellation goes through `benchmark.cancel`, so input cleanup and the intervention
record still happen.

**Baseline-first, and comparison that refuses.** The oldest completed valid evaluation of a
game/scenario/version is the baseline; later evaluations are candidates compared through NF-04's own
compatibility rules (scenario, budget, interval, window geometry, OS) — an incompatible pair is refused
with its reason instead of producing a delta, and the verdict is `not_established`, because NF-05 invokes
no model and no policy. An explicit baseline must be completed, valid and on the same
environment/scenario. Where the starting state cannot be reproduced (there is no in-game reset in this
build) the baseline is reported as limited with that reason.

**Honesty is literal on the wire.** Every record and report carries `objective.available: false`,
`verified: false` and `achieved: null` with the reason, plus `objective_verified: false` and
`real_gameplay_control_exercised: false`. Evidence is references, never copies: the report links to the
benchmark record, the session, the NF-03 timeline and the NF-02 telemetry, and `missing_evidence` names
whatever is absent. Persistence is one namespace (`novaforge_evaluations`, 60-record cap) with a verified
read-back, and a `running` record recovered after a restart becomes `aborted` — never active again.

**Nine routes, an eighth Forge tab.** `GET /novaforge/games`, `GET /novaforge/games/{game_id}`,
`GET /novaforge/evaluations`, `GET /novaforge/evaluations/baseline`,
`POST /novaforge/evaluations/preflight`, `POST /novaforge/evaluations`,
`GET /novaforge/evaluations/{id}`, `POST /novaforge/evaluations/{id}/cancel`,
`GET /novaforge/evaluations/{id}/report` — registered in all five places and in `docs/API.md`. The panel
adds the registry, compatibility detail, configuration with the offline declaration when the entry
requires it, the readiness checklist, Validate→confirm→Start, Cancel, the live card with an
Evidence-Timeline link, history with every retained attempt and its reason, and the per-game report with
the comparison table and JSON export; the sidebar destination is enabled and **Forge Coach stays disabled
and labelled NF-06**.

**A verification pass found two defects.** The first was live, not theoretical: `.field { display: flex }`
silently defeats the `hidden` attribute, so a checkbox the selected environment does not require stayed
on screen while the DOM reported `hidden: true` (measured: `hidden=true`, `computed display=flex`). One
global `[hidden] { display: none !important; }` rule fixed it for good and the now-redundant
`.command-palette[hidden]` rule was deleted; the fix was re-verified live and no test regressed. The
second was two mypy errors in the new module (a union-typed summary and a missing return annotation),
fixed with real annotations rather than suppressions.

**Verified.** `test_novaforge_evaluation.py` **37 passed** and `test_novaforge_ui.py` **61 passed / 31
subtests** (11 of them new: a Node driver over `evaluationCanStart`/`evaluationStatusText`/
`readinessStateText`/`evaluationBaselineText`/`evaluationComparisonText` plus static pins that
confirmation is required, refusals render their reasons, unsupported entries keep their reason, and no
launch or input control exists); `test_novaforge_evaluation_api.py` **12 passed in 176.72 s** through the
real `create_app()`; the NF-01…NF-04 regression added **172 passed / 97 subtests** plus **31 + 15 HTTP
passed** — **328 NovaForge tests**; `test_route_shape_contract.py` **18 passed / 90 subtests**,
`test_web_platform.py` **45 passed / 344 subtests**, `test_web_api.py` **75 passed** (three `-k` groups,
because the file exceeds the 600 s single-invocation limit), `test_focus_rings.py` **7 passed**; both mypy
views clean over **424 files**; `docs/API.md` in sync; every static JS file passes `node --check`.
Measured (`scripts/benchmark_novaforge_evaluation.py`): preflight **0.198 ms**; three 2 s evaluations
**2139.95 / 2182.30 / 2204.94 ms** wall with a **50–100 ms** session overrun; `get`/`history`/`baseline`/
`report` **0.001 / 0.017 / 0.053 / 0.101 ms**; restart read **0.018 ms**; snapshot **56,903 B** for 3
evaluations (~19 KB each, ≈1.1 MB at the cap); the report read `objective_verified: false` with 2 named
evidence gaps and 12 limitations. The panel was verified live after a server restart against the
operator's real Notepad window: readiness passed with `handle 1049688 · pid 32468`, Start stayed disabled
until the confirmation checkbox was ticked, two 3 s runs completed (baseline, then candidate with
`Compatible with the baseline · Not established`), the report read `Objective verified — no`, the Evidence
link opened that session's timeline, and the console held no errors. Two stale uvicorn processes from
earlier phases were still serving a route table from before the NF-05 routes existed (the new panel was
visible while `/novaforge/games` was 404 — the old-UI trap in API form); they were stopped and the check
repeated against a fresh server. **No game was launched, no gameplay input was sent, no objective was
verified, and the full repository suite was not run in one pass.** NF-06 was not started.

**NF-05 verification pass (final tree).** The phase's own tests were re-run after the last edit, not
carried over: `test_novaforge_evaluation.py` + `test_novaforge_ui.py` **119 passed / 45 subtests**,
`test_novaforge_evaluation_api.py` + `test_novaforge_benchmark_api.py` **28 passed** through the real
`create_app()`, the NF-01…NF-04 regression plus platform **217 passed / 441 subtests**, the NF-01…NF-04
HTTP surface plus the route/consumer contract **49 passed / 90 subtests**, both mypy views clean over 424
files, `docs/API.md` in sync, every static JS module passes `node --check` — **350 NovaForge tests**.

Two more defects were found and fixed. A readiness row could **blame a window it never measured**: when a
request was refused first (an out-of-range budget), `target_identity` said the window "was not uniquely
identified" while `target_uniqueness` *passed* claiming a title match for a check that never ran; both now
report what happened ("refused first: …", `unavailable · Window uniqueness was not judged`). And a refused
`control` attempt was retained as an `observation_only` record, so the history and report described an
attempt nobody made; the record now carries the requested mode. Four report claims without tests behind
them were pinned (the fourteen-check set and its counts, the three persistence states, the retention cap,
and the control-attempt record), and the report's own "17 checks" drift was corrected to 14.

**Live re-verification was done against a FRESH server, and that mattered:** port 8001 was still held by
the earlier pass's session server, which served the pre-fix `games.py` — the panel showed the old
readiness reasons, i.e. a live check against the stale process would have reported a fixed defect as
unfixed. The listener was found with `netstat`, stopped, and every check repeated against the new process:
registry `2 runnable · 2 observation-only · 0 controllable`; readiness passed with real evidence
(`start.ps1 - Notepad · handle 1049688 · pid 32468`, `13 pass · 0 warn · 0 fail · 1 unavailable`); a
refused configuration rendered "This evaluation cannot start as configured:" with the corrected reasons
and Start disabled; a 2 s run ended `invalid · excluded` ("Only 2 fresh frame(s) were recorded; this
scenario requires at least 4") — the honest ending, not a fabricated completion; a 6 s run ended
`completed · data complete` with the comparison refused as a result (`Baseline incompatible — The runs
used a different execution budget (3 vs 6)`); the report read `Objective verified — no` with its
missing-evidence list and no-delta comparison table; the card's Open Evidence Timeline link loaded
that session's 15 recorded events (`session.created`, `target.validated: start.ps1 - Notepad`, ...)
with `Persistence: verified`, and the console held no errors; and the earlier evaluations survived the
restart in the history. **No game was launched, no gameplay input was sent, and no objective was claimed.** NF-06 was
not started.

**NovaForge NF-06 — Forge Coach and controlled experiments (2026-10-18).**

NF-06 was built as two modules that compose NF-01…NF-05 rather than adding a parallel stack:
`novaforge/coach.py` (1975 lines) and `novaforge/experiments.py` (1999 lines). The Coach reads the recorded
session, telemetry snapshot, evidence timeline, benchmark run and evaluation and returns findings with
provenance (severity *with its basis*, evidence strength *with its basis*, classified as observed / derived /
hypothesis / unknown, with evidence refs that are identifiers and never payload copies), an
earliest-recoverable-error **candidate** in `seq` order with its later symptoms, counter-evidence and
alternatives (`causation_claimed: false`, always), and 14 declared recommendation rules ranked by severity
then evidence strength — each naming the NF-04 metric that would show an effect and the criterion that would
count. A thin record answers `insufficient_evidence` **with what would help**; configured bounds (the
time-limit notice NF-01 writes into the record on purpose) are filtered out of the failure analysis so an
intended ending is not retold as a fault; and every metric is measured or absent with a reason, never 0. The
only persisted Coach state is a recommendation's **decision** status (a digest id `rec-…` so the operator's
decision survives reloads and restarts); findings are recomputed from evidence every read, so no stale
diagnosis can outlive it.

`novaforge/experiments.py` turns a recommendation into a controlled experiment: `repeat` (the change must be
empty) or single-variable `configuration_change`; approval bound to the spec digest so editing the
configuration revokes it; a revalidated preflight at run time as a **refusal** (target identity and
uniqueness, scenario, budget, guardian controls, the permission layer and the one-session slot are asked
again); one experiment at a time; per-arm and total ceilings; cancellation through the arm's own evaluation
stop path; and both arms run as ordinary NF-05 evaluations. An incompatible-baseline change takes **both**
values from the two recorded runs (the subject's own configuration and the historical baseline NF-05 kept),
and when the two do not differ the proposal is retained `blocked` with that reason instead of an experiment
being built around an invented number. Verdicts are `improved` / `regressed` / `inconclusive` /
`not_comparable`, with the sample, guardrails and reasons; `improved` needs a compatible comparison, ≥2
eligible runs per side, a delta beyond the threshold and no guardrail breach; every verdict reports
`gameplay_claimed: false` and `objective_verified: false`; and a **refused** comparison is labelled
`per_arm_description` ("not an effect") rather than borrowing NF-04's name.

Twelve routes in all five registration places, `docs/API.md` in sync, a ninth Forge tab and the enabled
**Forge Coach NF-06** sidebar destination, and `scripts/benchmark_novaforge_coach.py` for the measured
figures (analysis **5.04 ms** median of 5 on a 15-event/6-frame evaluation; capability card 0.008 ms;
recommendation write 17.7 ms; propose 22.2 ms; approve 15.6 ms; two 1 s arms **2478 ms** wall, ≈239 ms over
the two budgets; `get`/`history`/`results` 0.003/0.075/0.001 ms; restart restore 1.82 ms; snapshots 721 B for
one status and 37.7 KB for two experiments).

**The live pass found three defects the tests did not.** (1) A refused comparison was labelled
`nf04_comparison`, so the panel printed "NF-04 certified comparison" for figures NF-04 had explicitly
refused to certify — a row with no delta is now `per_arm_description` with a reason that says the figures are
each arm's own description, not an effect. (2) The subject's pinned target window was dropped:
`SessionRecord.target` is a `TargetWindow` dataclass, so reading it with `_mapping()` returned `{}` and the
panel said **"Target not recorded"** about an identity the record held — fixed with a `_target_identity()`
converter and pinned by a test. (3) The analyse badge claimed "approval required" for an operation that is
strictly read-only (approval belongs to running an experiment); it now reads "ready · read-only". A fourth
defect was found by acting on the panel: every **Propose** from the incompatible-baseline recommendation
created a `blocked` record, because a configuration change must declare a value and the recommendation named
only the variable — the planner now derives both values from the recorded runs (live: baseline arm 3 s, the
recorded baseline's basis; candidate arm 5 s, the subject's), and a change with no measured counterpart is
blocked *with that reason*. Three mypy errors in the new modules and three stale UI pins that still asserted
NF-06 was unimplemented were fixed as well.

**Verification (this pass, after the last edit).** `test_novaforge_coach.py` **44 passed / 20 subtests**,
`test_novaforge_experiment_api.py` **9 passed** through the real `create_app()`, `test_novaforge_ui.py`
**84 passed / 41 subtests** (17 of them NF-06, including DOM-level renderer pins for insufficient evidence, a
candidate that is never a cause, and a description that is never an improvement), NF-01/NF-03 regression
**147 passed**, NF-04 regression **71 passed / 97 subtests**, NF-05 regression **65 passed / 26 subtests**,
route contract + web platform **63 passed / 446 subtests**, both mypy views clean over 426 files,
`docs/API.md` in sync — **420 NovaForge tests** collected. Live-verified in a browser against a freshly
restarted server on 8001 (the previous pass's listener was stopped first): the Coach tab loaded the recorded
subjects, an analysis produced 4 findings and 3 ranked recommendations with the pinned target
`start.ps1 - Notepad · handle 1049688 · pid 32468`, Propose → Approve ("bound to configuration
`7806e033fe93a8ff`") → Run completed with both arms as real observation evaluations, and the verdict read
**`NOT_COMPARABLE` — "The runs used a different execution budget (3 vs 5); their measurements are not on the
same basis"** with per-arm figures and `improvement_claimed: false`. **No game was launched, no gameplay
input was sent, no model was invoked, nothing was trained, and the full repository suite was not run in one
pass.** Report: `docs/NOVAFORGE_NF06_REPORT.md`. **Verdict: PASS WITH LIMITATIONS** — no controllable
environment, no objective verifier, and NF-04 cannot certify a delta across a budget or interval change, so
a cross-basis experiment is always reported per arm.

## 68. Independent verification of NF-01 … NF-06 — one real defect, four regression tests, and a NO-GO on gameplay

A cross-phase audit re-checked every requirement in the six NovaForge reports against the tree, the API, the
UI and a live application. **Verdict: PASS WITH LIMITATIONS.** The requirement matrix, the data-flow trace
(session → telemetry/Guardian → timeline → benchmark → evaluation → Coach → approved experiment), the
gameplay-readiness audit and the go/no-go decision are in `docs/NOVAFORGE_VERIFICATION.md`.

The audit found one integration defect: `evaluation/storage.py` and `audit/logger.py` staged every rewrite
under a fixed `<name>.tmp`, so two writers of the same store shared a stage and, on Windows, `os.replace`
raised `WinError 32` while the other handle was open — observed as a module-start failure during the audit's
own concurrent runs. Both stores now stage a uniquely named file (the pattern `persistence/json_store.py`
already used) and clean it up when the replace fails. Four regression tests were added — a rewrite never
touches another writer's staged file, and a failed replace leaves no stage behind, for both stores — and
**mutation-tested** by forcing the shared stage back: both scenarios reproduce `PermissionError [WinError
32]`, and all four pass with the fix.

Measured on the final tree: **126 test files, 4,527 passed, 3,488 subtests, 0 failed, 12 skipped** before the
four new tests (Playwright absent and two browser-extraction skips account for all 12); NovaForge alone
**425 passed / 183 subtests**; both mypy views clean over **426 files**; `docs/API.md` in sync; `node --check`
clean on 13 JS files; and a **25/25-step live pass** on a fresh server (the first 8001 process had failed to
bind behind a stale 18 Oct server, so the pass was repeated), including a real pinned window, six fresh
frames, telemetry with an honest `p95: null`, a 20-event timeline, a completed benchmark, an observation-only
evaluation whose objective stays `verified: false`, Coach findings, and an experiment refused before
approval, approved by digest and run to an honest `inconclusive`. The panel rendered the same evidence in a
browser with zero console messages.

**NO-GO for the next phase or the game-by-game campaign:** scene interpretation, decision/action proposal and
an objective verifier are absent and target-validated input has no path (`INPUT_PATH_AVAILABLE = False`); the
action budget is stored but not enforceable. Observation, measurement, evidence and experiments are ready;
playing is not, and no artifact claims otherwise. No game was launched, no gameplay input was sent, nothing
was committed or pushed, and the working tree was left as found plus this audit's edits.

## 69. The NovaForge sidebar had five doors into one room — and hid three tabs behind the fourth

The operator, looking at the running page, asked why `Evidence NF-03` was still in the sidebar when it is
part of NovaForge. It was not the only one: `Benchmarks NF-04`, `Evaluation NF-05` and `Forge Coach NF-06`
sat beside `NovaForge` under the same section label, and **all five buttons opened the same panel**. Each of
the four extras existed only to carry a `data-forge-*` click hook whose whole body was `switchTab(...)` — a
second navigation surface maintained in parallel with the phase tabs that already did the job.

Deleted rather than hidden: the four sidebar buttons, their four `querySelector("[data-forge-*]")`
bindings in `js/novaforge.js`, and the `.nav-item.planned` CSS that no markup used any more. The sidebar
section label `NovaForge` now holds exactly one destination; `data-panel="novaforgePanel"` appears once.

That deletion exposed a second defect the duplication had been masking. The nine-tab strip used
`width: fit-content; overflow-x: auto`, so at 1280px `Benchmark Lab`, `Game Evaluation`, `Evidence Timeline`
and `Forge Coach` all crossed the strip's right edge with no scrollbar affordance — measured live before
the fix. Once the tabs became the *only* route into four phases, three of them were effectively
unreachable. `.forge-tabs` now wraps (`flex-wrap: wrap`, `width: 100%`): two rows, nine tabs,
`scrollWidth == clientWidth == 935`, nothing past the edge.

Tests were strengthened, not relaxed: `test_planned_destinations_are_disabled_and_labelled` and the NF-04 /
NF-05 panel-contract tests now assert the four `data-forge-*=` attributes are **absent** and that exactly
one NovaForge sidebar destination exists, and the new
`test_every_phase_tab_is_reachable_without_horizontal_scrolling` pins the wrapping strip and the nine
`data-forge-tab=` destinations. `tests/test_novaforge_ui.py`: **87 passed, 49 subtests passed in 0.90 s**;
`tests/test_web_api.py` (static serving, never-cache headers, injected asset version): **75 passed, 72
subtests passed in 949.45 s, exit 0**; `tests/test_web_platform.py` (focus rings over every interactive
`index.html` element, DOM-shim renderers): **45 passed, 356 subtests passed in 1.13 s, exit 0**.
`node --check` clean on `novaforge.js`; zero `[data-forge-` hooks remain.

Live, on a fresh server with a content-hashed reload: sidebar nav items are `Command, Chat, Explore,
Routing, J.A.R.V.I.S, Vision, NovaForge, Build, Learn, System, Settings, CLI` (one NovaForge entry), and each
phase tab click activated its own view (`active:forgeTimelineView`, `active:forgeBenchmarkView`,
`active:forgeEvaluationView`, `active:forgeCoachView`). Browser verification, not a DOM shim;
`screenshots/novaforge-tabs-wrapped.png`.

## 70. NF-07 — the action path and the verifier, accepted on a real window (2026-10-20)

NF-06 could say what happened and what to try next; it could not act, and nothing could tell a success from a
keypress. NF-07 adds those two things and refuses the three confusions the readiness audit had recorded.

**The action path is a policy, not a function.** `novaforge/actions.py` accepts four action kinds (key tap,
hold, click, move) under one `ActionPolicy` — allowed keys, allowed buttons, hold/duration ceilings, a step
cap — and a plan returns a digest bound to the session, the action *and* the pinned window's handle/pid, so
"press W in window 0x1234 pid 99" cannot be replayed against the same title in another process. `execute`
requires that exact digest, re-probes the live window (identity, client geometry, foreground) and only then
injects, always through `desktop.input.InputGuard`. The three distinctions are structural: a **plan** sends
nothing; a **refusal** is `denied` and never counts against the budget (which is enforced at execution); an
**execution** is not a success.

**The verifier reads the OS.** `novaforge/objective.py` decides `verified_success` / `verified_failure` /
`unknown` from the window's current title, not from the action record — an unreadable window is `unknown`,
never a pass — and only `verified_success` can move a session to `COMPLETED`
(`end_reason = objective_verified`).

**Acceptance on hardware, because a fake injector proves nothing.** `scripts/forge_harness_window.ps1` is a
disposable WinForms window that retitles itself to `NC FORGE HARNESS - READY` the first time it receives a key
press, restores and focuses itself (a process started from a minimized host inherits a minimized show state,
and a minimized window has no client rect — the first run measured `(-64000, -64000)` and pressed into the
wrong window). `scripts/novaforge_gameplay_acceptance.py` launches it, pins it, and asserts 15 steps: target
validation, a plan that sends nothing, a mismatched digest denied, the approved digest executing exactly one
press/release with nothing held, the verifier reading `READY` from handle + pid, `COMPLETED`, a Guardian
cancel interrupting a **1500 ms hold in 253.7 ms**, `Esc` through the same guarded path closing the window →
`PAUSED/target_lost` with the next plan denied, and an idempotent emergency stop with cleanup `3 / 3`. All
15 passed. `scripts/novaforge_live_workflow.py` repeats the chain over the live HTTP API (10/10), and the same
flow was driven through the panel in a browser: `VERIFIED SUCCESS`, the evidence naming the window, the
action log `executed`, cleanup `1 / 1`.

**Three defects the acceptance run found that no unit test could see.**

1. *A cancelled capture exchange answered the next command.* Cancelling the frame loop mid-request left an
   unread reply on the worker's pipe; the next `find` read that reply as its own answer, so a session that had
   just been cancelled could not re-validate its window — reported as "The matching window disappeared before
   it could be measured", which is a lie about a window that was still open. `PersistentScreenCapture` now
   marks itself desynchronised on a cancelled exchange and restarts before trusting any reply.
2. *A stop request was permanent.* The guard captured its `InputStop` at construction, so after one abort every
   later action — including the next session's first tap — aborted instantly, with no way to clear it.
   `reset_abort()` re-points the guard's token and `begin_session()` arms a new session.
3. *Emergency stop could not interrupt a held key, and cleanup counts were lifetime totals.* `_abort` set the
   stop flag only after taking the manager lock — a lock a running action holds for the whole injection — so a
   hold ran to completion before the operator's stop was noticed; and because one runner serves every session,
   a one-tap session reported `2 / 2` presses in the card a person reads to confirm nothing is held. The flag
   is now set before the lock, and `begin_session()` zeroes the totals. Each fix has a test that fails when the
   fix is reverted (`test_a_cancelled_exchange_cannot_answer_the_next_command`,
   `test_a_stop_is_one_shot_and_a_reset_rearms_the_runner`,
   `test_a_guardian_cancel_interrupts_an_in_flight_hold`,
   `test_input_cleanup_counts_only_this_sessions_presses`).

**The panel told the truth about a build that no longer existed.** The Guardian tab's new Gameplay Objective &
Actions card shipped, but the surrounding copy still said "observes only", that the action budget "cannot be
enforced", that NF-03 "has no action or verification stage" and that "no objective verifier exists". All of it
was replaced with what the build does — the status `limitations` list on the wire, the Mission Control limit
hint and budget label, the phase roadmap (now including NF-07), the observe-only stage placeholders and the
session-start notice — and re-verified in a browser after a reload, not asserted.

**Checks.** `tests/test_novaforge_gameplay.py` 39 passed / 7 subtests; `test_novaforge_api.py` +
`test_novaforge_gameplay_api.py` 38 passed / 5 subtests; `test_novaforge_ui.py` 88 passed / 61 subtests;
`test_novaforge.py` 74 passed; `test_novaforge_{timeline,benchmark,coach,evaluation}.py` 197 passed / 142
subtests; `test_web_api.py` 75 passed; `test_web_platform.py` + `test_route_shape_contract.py` 63 passed / 452
subtests; `test_application.py` 34 passed / 15 subtests. Both mypy views clean over 428 files;
`docs/API.md` in sync. **Verdict: PASS WITH LIMITATIONS** — one objective kind (window title), a declared key
set, no game launched, and anti-cheat/per-game policy unproven; real-time gameplay is still not supported and
the ~8.2 fps ceiling from the readiness audit is untouched.

## 71. The controlled evaluation reaches the panel — and the panel refuses to call execution a win (2026-10-21)

The controlled chain was proven over HTTP five times and was still invisible in the product: the
Evaluation tab could only watch. It now offers a **Mode** switch, and in control mode an objective
editor, an operator-authored plan (key / hold / click / move), the environment's declared action
policy, an action budget, and one approval checkbox bound to the digest the preflight returned.
The plan is held in `forge.evaluation.plan` — not read back from the DOM — so the payload, the
signature and the rendered summary cannot disagree about what is being approved, and every edit
clears the previous validation and approval because both are keyed to that digest.

The gate is the part worth reading twice. Start requires readiness, an unchanged configuration, and
consent — and in control mode the preflight's own `approval.digest`, which the payload merely echoes.
The panel cannot mint one (a Node pin forbids `sha256`/`crypto.subtle` in the file). A failed start
is never re-posted: `recoverEvaluationStart` looks for a `running` record with the same
`plan_digest` and adopts it, because a second POST is a second execution request, not a retry.

Then the ending, which is where this panel could most easily lie. `completed · objective verified`
is printed only from `objective.decided` / `objective_verified`; a controlled run that ended without
a decided verdict reads `objective inconclusive`; an undecided metric row prints
`Unavailable — reason`, never `0`; and the report shows the digest, the approval, the six stages and
the verifier's own evidence beside the actions. Observation-only keeps its own wording and its own
confirmation, and switching back to it restores that form exactly.

Three defects came out of verification, not out of reading the code. **Driving the live form** showed
an edited plan row still summarising itself as `key ? · 60 ms` after `space` was chosen — the row head
is now updated in place so a re-render does not steal focus mid-edit. **The existing UI test** caught
that routing every start through the new guard had dropped the observation-mode confirmation: consent
is now required in both modes, with different wording. And the **first live run** ended with the
`refusal` stage still `pending` on a verified success; a finished run refused nothing, so
`_run_control` closes it as `not_applicable` and the control-run test pins it.

**Live acceptance, twice, through the served page** (`127.0.0.1:8001`, temp working directory, so the
user's `data/` was untouched): mode → control, `artifact-harness@1`, target `NC FORGE HARNESS - idle`,
one `key space · 60 ms`, readiness all-pass, digest `3a03631f…` / `7f7de870…`, approval required
before start, then `completed · objective verified` with the verdict quoting the window title
`NC FORGE HARNESS - READY`, `objective_success achieved`, `actions_executed 1`, and the report
rendering digest + actions + evidence. The harness window is disposable and was closed afterwards;
no real game was launched or controlled.

**Checks.** `test_novaforge_ui.py` 104 passed / 61 subtests (16 new: guard, observation consent,
digest echo, recovery, verdict translation, plan/objective validation, summaries, markup, and six
DOM-rendered pins); `test_novaforge_evaluation.py -k ControlEvaluationTests` 5 passed;
`test_novaforge_evaluation_api.py` 13 passed; `test_novaforge_benchmark_api.py` 22 passed; both mypy
views clean over 428 files; `docs/API.md` in sync. The DOM harness was mutation-checked — removing the
`in_progress` verdict branch made the inconclusive copy disappear from the captured nodes.
**Verdict: PASS WITH LIMITATIONS** — the panel is no longer a blocker to a first controlled game
evaluation; what remains is a decision pipeline, objective kinds a real game can announce, more than
one controllable environment, and a policy that can be proven rather than declared.

## 72. NF-08 — a second objective kind and a loop that stops (2026-10-21)

NF-07 left two named blockers: nobody chose actions, and the verifier could only read a window
title. Both are addressed here, and the interesting work was in what the new pieces REFUSE to say.

`observation.py` makes one timestamped value the only thing a decision may act on. The bug that
mattered was found by a test rather than a reading: a capture that claimed `fresh: true` while
reporting a 30 s age was accepted, because the builder trusted the boolean and not its own bound.
Freshness now requires both. The other decision was about a **title**: it is text that was read, so
an observation with a readable title and a fresh frame is actionable even when OCR finds nothing —
otherwise a title-driven policy could never run on a host without OCR, and `degraded` would mean
"we read the window but refuse to use what it said".

`ocr_text` reuses the capture seam, crops to the target and reads through the SAME Windows engine
the vision-guided click uses. The honesty rule took the most thought: Windows OCR returns words and
no confidence. An invented number would have made every verdict look measured, so the verifier
treats no-confidence as a missing measurement: recognised words may decide (the words ARE the
measurement), an empty reading may not prove `absent`, and the verdict carries `confidence: null`
with the note saying why. Absence and a failed read are the same observation without a confidence.

The loop was the easy part once the manager's gates were understood: it never injects, it proposes
to `plan_action` and executes the returned digest. `completed` requires the verifier. A live run
then taught the one rule the unit tests had not: a `verified_failure` **before** any action is the
starting state ("READY is not on screen yet"), not a verdict, and ending there made a
default-configured loop fail before it began. It is now recorded and the loop proceeds; only a
failure after an action is final. The HTTP loop also defaulted an explicit `max_actions: 0` to the
budget instead of rejecting it — `or` on a number is a validation hole, now `is None`.

**Live.** The disposable WinForms harness was driven through the served page: one injected `space`,
OCR read `RECEIVED 1 KEY(S)` from a fresh frame, and the session completed `verified_success` in
5.96 s with the loop card showing `#1 key space · expectation met`. The API run produced the same
verdict from evidence quoting the recognised text. A second API run, against a harness already
showing the marker, completed at precheck with no action — the loop saving work rather than
scripting one more press. The preview screenshot tool could not composite the page, so the UI
evidence is textual; that is recorded rather than papered over.

**Checks.** `test_novaforge_closed_loop.py` 47 passed (new); NovaForge core/UI 157 and 313 passed
with 75 subtests; gameplay HTTP 11/10; route contract 18/90; benchmark 75/111; evaluation 76/34;
`test_web_api.py` static subset 3/12; both mypy views clean over 431 files; `docs/API.md` in sync.
The DOM harness was mutation-checked by breaking the completed-loop label and watching the right
test fail. The full `test_web_api.py` run exceeded the tool window twice and is reported as
unfinished, not green. **Verdict: PASS WITH LIMITATIONS** — the loop and the second objective kind
are real; the policy is a deterministic harness rule, and no game-playing claim is made.

## 73. NF-09 — the vision model answers into a typed claim, and the loop refuses to wait for it (2026-10-22)

NF-08 ended with one empty seam: `ObservationBuilder.describe` existed and nothing implemented it, so
every machine reported `vision_model: false`. Filling it was mostly a matter of refusing to let a model's
opinion become evidence. `visual.py` wraps the EXISTING provider chain (the capability gate that reads
Ollama's metadata, the persisted vision-model choice, the existing downscale) and turns an answer into a
versioned value that names its frame and model, separates `evidence` from `provenance:
model_interpretation`, keeps `confidence: null` while recording a self-rating only as
`reported_confidence`, and records a disagreement with the OS-read title or OCR as a CONFLICT instead of
picking a winner. Output fields that look like actions are discarded and reported. Stale and clipped
frames are refused before a model is called at all.

The bounded loop found the design error the tests were waiting for. Wiring the describer into every
observation made a one-action loop take **24.3 s** (12 s description cap + action + verify) and the NF-08
acceptance test with a 20 s deadline correctly returned `stopped`. A control loop must not pay a model's
latency for evidence it already has, so the loop now observes with `describe=False` and the read-only
interpret endpoint is the deliberate path; the test class is back to **3.44 s**. A second honesty bug came
out of the live run: an empty model answer was `degraded`, which reads as "answered without a usable
structure" when nothing answered. It is now `unavailable`, pinned by a test.

**Live inference failed, and is reported as failed.** Ollama served `qwen3-vl:4b` on CPU; the gate
correctly reported vision. Attempt 1 spent 46.7 s on 1235 prompt tokens and 148.0 s decoding 1200 tokens
at 8.10 tok/s, then returned **empty content** at 194.9 s. Attempt 2 used a 2000-token budget at 720 px and
**timed out at 295 s**. A direct short-prompt probe of the same model read "NC FORGE HARNES - idle" and
returned JSON in 54.2 s, so the wiring and the model's eyes work; a reasoning 4B model on this CPU does not
fit a bounded structured answer. No model-backed interpretation is claimed.

One wire decision came out of that: `json_mode` would route the call to Ollama's NATIVE endpoint, whose
message shape is text `content` plus an `images` list — it cannot carry the OpenAI image blocks this
wrapper sends, so the structured vision request stays on the compatible surface. The native structured
path was still fixed to send `format: json` (it advertised structured support without constraining the
reply), and Anthropic's provider now drops the NovaControl-only hint rather than forwarding it.

**Checks.** `test_novaforge_vision.py` **46 passed**; NovaForge core/API/gameplay/UI/vision/loop/timeline
**417 passed / 88 subtests**; NF-04/05/06 evaluation/benchmark/coach/experiment **209 / 164**; vision suite
+ route contract **160 / 107**; `test_web_api.py` + `test_web_platform.py` **120 / 437**; both mypy views
clean over **432 files**; `docs/API.md` in sync; `node --check` clean on the touched JS. The page reloaded
with the NF-09 roadmap row and a truthful capability line (`qwen3-vl:4b via llm:ollama`) and zero console
errors; the Describe Frame click was not re-run live because the known inference takes up to 295 s, though
the endpoint itself was called twice. **Verdict: PASS WITH LIMITATIONS** for the contract and its safety,
**FAIL** for live inference on this hardware — the interface is real, the model's answer is not.

## 74. NF-10 — a policy that reads the stage, and a baseline that does not (2026-10-22)

NF-08 shipped one rule and NF-10 needed two things it could not do: choose a different action
for a different state, and prove that choice against something. Both fit the existing
`DecisionProvider` seam, so nothing about the loop, the guardian, the action policy or the
verifier was replaced. The disposable harness grew a second task (`-Task stages`) rather than a
second window: `IDLE --A--> ARMED --B--> COMPLETE`, with `FAULT --R--> IDLE` as recovery. The
state is the window title, which is the property that makes the experiment checkable — the
policy and the verifier read the same OS fact, and no hidden script decides for either.

`HarnessStagesPolicy` is a deterministic rule over that title (v1). It refuses stale and
unreadable observations, refuses to act at COMPLETE, stops after a stall, and labels every
proposal with its policy version, evidence refs, expected next title, uncertainty and whether a
MODEL chose it. The vision fallback is deliberately narrow: a model description is consulted only
when the title states no stage, must be a structured conflict-free interpretation, and the
decision is labelled model-backed. `FixedKeyPolicy` presses one key on everything and exists to
be the baseline.

The live run found a defect that unit tests had no reason to see: `_VK` was generated with
uppercase letters while `normalize_key` lowercases before lookup, so `b` and `r` were "not a key
this build knows" and the second stage could not be pressed. Lowercasing the generated table
fixed every letter, pinned across all 26. A second design defect needed a policy-level answer:
NF-08 treated a verifier failure after any action as a failed attempt, which is right for a
one-action rule and fatal for a staged objective. The policy now declares
`fail_on_unmet_verification` (default True keeps NF-08 and the baseline unchanged; False for the
stage rule), and a policy stop with a failing verdict is reported `failed`, not `stopped`.The transition metric had been reading a nested shape real runs never used, reporting 0 transitions
until it read `observation["title"]`; and once it counted real transitions it credited the BASELINE with
adapting (its own wrong key moved IDLE→FAULT), so it now requires a changed second decision after the
change — 3/3 candidate, 0/3 baseline, pinned by a test that feeds a fixed policy a state change.

Live acceptance, with a fresh window per trial and the same limits for both policies: candidate
**3/3 verified_success**, two actions and two observed transitions each, 1.750/1.609/1.613 s; a
controlled-fault recovery trial **verified_success** from FAULT in three actions, 2.425 s; the
fixed baseline **0/3**, one action, verified failure in FAULT at 1.00/1.05/1.55 s. The candidate is
slower by 0.46 s because it takes the two actions the task requires. Three trials on a deterministic
task: no significance, raw rows kept. **No model chose a live decision** — NF-09's CPU inference
failure stands, `model_backed_trials: 0`, and the model-backed-policy verdict is FAIL rather than
a mock dressed as intelligence.

**Checks.** `test_novaforge_policy.py` **26 passed**; policy/loop/gameplay/API **243 / 22**;
desktop/UI/vision/timeline **337 / 121**; both mypy views clean over **433 files**; `docs/API.md`
in sync; `node --check` clean. `scripts/novaforge_policy_acceptance.py --trials 3` exits 0 and
writes the trial evidence. The full repository suite was not run in one pass. **Verdict: PASS
WITH LIMITATIONS** — state-dependent decisions, guarded execution, independent verification and a
baseline comparison are demonstrated; sample size, a single environment and the absence of a
working local model are the limits. *(The live figures above were superseded by the verification
pass in §75, which re-ran the acceptance after changing the loop; the report and the stored
artifact carry that run.)*

## 75. NF-10 verification pass — the bounds a policy needs, and the record the panel owed (2026-10-22)

Auditing NF-10 against its own ten sections found four things the first pass had not done, and
the phase tests were run first so the baseline was a real one (256 passed / 97 subtests).

The most serious was a missing **decision bound**. The loop bounded the observation (15 s) and
the verifier (20 s) but awaited `policy.propose()` with no timeout, so one policy that never
returned would hold the run — and the operator's Stop — for ever. `LoopLimits` now carries
`decision_timeout_seconds` (default 10 s, validated like its siblings); the decision runs under
`asyncio.wait_for`, a spent bound stops the run with that reason, and a cancel that arrived
during the wait is reported as `canceled` instead of being mislabelled a timeout.

The second was that a **policy fault escaped the loop**. Only `PolicyUnavailable` was caught, so a
policy that raised (or returned a shape that failed later at `proposal.to_dict()`) propagated out
of `run()`; a raising planner/executor did too. A returned answer is now validated before
planning (`_proposal_problem`: action mapping, kind, non-empty reason, evidence sequence,
expectation mapping), and a raise anywhere in propose/plan/execute is recorded as `error` with the
fault named and nothing executed. Nothing is retried, and no gate is bypassed.

The third was **§8 exposure**, which the first pass had skipped entirely — the report had no UI
section, and the panel showed plan/execute status without the observed state, the decision's
reason, evidence refs, expected outcome, uncertainty, verifier reason, metrics or history. Each
step now renders all of those; the verifier's verdict is quoted separately from the loop's stop
reason; and a Trial history card shows per-policy aggregates plus the last five rows, refusals and
inconclusive runs included. It reads `GET /novaforge/trials` (new read-only route, registered in
ApiSurface, route_consumers and `docs/API.md`), and the loop response also returns `trial` and
`policy_summaries`. The aggregates are produced by `policy_eval` — the module the acceptance
script uses — so the panel and the report cannot disagree about a number. History is capped at 50
rows and says `durable: false`; a metric with no samples is omitted, never zero.

Fourth, a smaller contract gap: `HarnessReadyPolicy`'s proposal carried its policy id but not its
version, so a proposal held outside a loop could not name the version that chose it.

Tests grew by thirteen (seven policy, three API, three DOM) and pin the new guards: a hung policy stops at its bound; a cancel during the
wait is `canceled`; a raising policy and four malformed shapes are `error` with **no plan call**; a
planner fault is recorded, not raised; target loss after an action stops before another decision;
a non-positive decision bound is refused; a finished run becomes a trial with its aggregates; an
inconclusive run and a refused run stay visible; and the DOM driver asserts the state/reason/
expectation/evidence/uncertainty lines and the trial card.

**Re-verified live after the changes** (`scripts/novaforge_policy_acceptance.py --trials 3
--output data/novaforge_nf10_trials.json`, exit 0): candidate **3/3 verified_success**, 1.965 /
2.276 / 2.366 s, two actions and two changed decisions each; recovery **verified_success** from
FAULT in three actions, 2.695 s; baseline **0/3 verified_failure**, one action, 1.529 / 1.589 /
1.096 s. Responded-to-transition **3/3 vs 0/3**; `model_backed_trials: 0`. The run is slower by
0.80 s because it takes the two actions the task requires.

**Checks.** policy **33 passed**; policy/loop/gameplay/API/core **253 / 26**; desktop/UI/vision/
timeline **340 / 121**; route contract + API reference + benchmark/evaluation/experiment routes
**60 / 413**; both mypy views clean over **433 files**; `docs/API.md` in sync (323 routes);
`node --check` clean. The full repository suite was not run in one pass. Verdict unchanged:
**PASS WITH LIMITATIONS** — the limitations remain the sample size, one deterministic environment,
process-local trial history, and the absence of any live model-chosen decision.


## 76. The docs were two audits behind the tree, and the first Linux run found what Windows could not (2026-10-28)

The NF-08…NF-26 work was finished but never packaged, and its front matter had stopped tracking it. The
README's NovaForge table ended at **NF-09** while the tree shipped **NF-26**; its headline suite size still
read **3,325 passed / 12 skipped / 2,102 subtests / 108 files** against a tree that reports **5,963 / 1 /
3,847 / 148**; `docs/STATUS.md` stopped at NF-15 and its "Next Work" section still described the decision
pipeline as the missing link, four phases after it shipped. All of that now matches the tree, and every
added row carries the phase's own honest verdict rather than a uniform tick — NF-13A stays *partially
verified*, NF-23…NF-26 stay **PARTIAL PASS** with **B-01/B-02** spelled out, and the limitations list says
plainly that no real game has been played, that embedding is refused rather than forced, that graphical HUD
features are unsupported by construction, and that capture is Windows-only. `docs/NOVAFORGE_VERIFICATION.md`
keeps its NF-01…NF-06 audit text standing and was only extended (Appendices A–E), because rewriting a
historical report to look better is the failure mode these documents exist to prevent.

Packaging it meant running the CI jobs where CI runs them. Both mypy views had been reported clean —
because both had been run **on Windows**, where typeshed declares `ctypes.windll` and `ctypes.WINFUNCTYPE`.
From Linux, the native view reported **5 errors in 3 files** (`gui/theme.py`, `novaforge/embedding.py`,
`novaforge/launcher.py`): every one a Windows-only attribute behind a guard a type checker cannot narrow —
`try/except`, an `os.name == "nt"` test, and the injectable `platform_supported` property. The fix is the
codebase's own documented idiom: `telemetry/hardware.py` already explains that only a literal `sys.platform`
comparison lets the checker narrow both views, so `theme.py` and `launcher.py` now guard that way (an early
return each, identical behaviour — both already answered `True` off Windows). `Win32WindowApi` keeps its
injectable platform, which `sys.platform` cannot express, so its three reads go through one documented
`_windll()` helper and a `getattr(ctypes, "WINFUNCTYPE")`. **No `# type: ignore` and no widened override**;
a suppression would have hidden the next Windows-only read in the same file.

The first complete Linux run then had exactly one failure, and it was worth having: the approved-command
planner test ran `python -c print(42)`, and a stock Ubuntu image has no `python`, only `python3`, so the
step failed and the test asserted `COMPLETED` against `FAILED`. The product was fine; the test was not
hermetic — it was asserting that the host has a python alias rather than that an approved step runs and its
stdout is captured. Both it and its refusal sibling now build the command from `sys.executable`, with the
assertions untouched.

**Measured on the Linux tree** (Ubuntu, Python 3.12, editable `.[dev]` install — the `test` job's
environment): full suite **5,722 passed / 242 skipped / 3,791 subtests / 0 failed** in **961.45 s**; before
the test fix it was **1 failed / 5,721 passed / 242 skipped**, that single failure being the one above.
`mypy src` and `mypy src --platform win32` both clean over **454 files** from Linux,
`docs/API.md` in sync, `test_planner_phase4.py` **67 passed / 5 subtests** on both platforms. The 242
Linux skips are the Windows-only desktop/browser E2E modules — the same tree reports 1 skip on Windows. No
game was launched and no gameplay input was sent; the NF-23…NF-26 verdicts did not move, because packaging
cannot clear a live-game blocker.

## Phase 27 — continual learning and self-improvement

There was no Phase 27 specification to recover. `ROADMAP.md` stops at Phase 20, `docs/PHASES.md` stops at
Phase 15, and `docs/PHASE21_26_VERIFICATION.md` says "Phase 27 was not started." The phase brief supplied with
the request was therefore treated as the specification, and that gap is stated in the report rather than
papered over with a reconstructed roadmap entry.

The implementation is one package, `src/novacontrol/continual/`: structured evidence captured from an
execution that already happened, an evaluator that decides the outcome from that evidence, derived signals, a
versioned strategy book, lexical retrieval with a hard device/app/task-kind gate, and a bounded JSON corpus in
the existing state store. It plans nothing, executes nothing, verifies nothing on its own and calls no model.
The application captures after shaping a response and inside a guard, so a learning defect costs learning and
never the request. Twelve `/continual/*` routes were added through the five required places (handler, surface,
consumer, regenerated `docs/API.md` — now 387 routes — and tests).

Two correctness traps found while building it are now pinned by tests. A step that reported its own write as
`verified` was being treated as independent confirmation; the evaluator now accepts only a `verify`/`check`
step or an explicit verification mapping, so a self-confirming write is `partial`, not `success`. A positive
feedback NOTE was making commented successes `user_corrected`; only a negative verdict reclassifies now.
Unverified work can never support a proposal, validation or promotion, and strategy statistics are recomputed
from evidence rather than accumulated, so deleting an execution changes the version's measured success rate.

Verified against a running server on port 8002 (disposable data dir, real `create_app()`): two `/ask` math
answers returned 51 and were recorded as `unverified` (chat has no steps and no verifier); positive feedback
upgraded one to `success`; `POST /continual/benchmark` measured verified completion **0.0 → 1.0** and retries
**3 → 0** while the live corpus stayed **2 → 2**; killing and restarting the process restored both records
(`success` + `unverified`) with an empty skip list. The benchmark's four-task family was run twice with
identical deltas — baseline **0/4 verified with 4 retries**, learned **4/4 verified with 0 retries**, unrelated
family **1.0 → 1.0** — at a measured latency COST of **+1.7 / +2.5 ms** per task, because the learned path adds
the read-back the baseline never performed. That cost is reported, not hidden.

Overhead on this machine: `capture` **0.026 ms** mean, `evaluate` **0.005 ms**, `record` **2.724 ms** (it
re-derives signals and stats over the corpus), `recommend` **2.074 ms** over 300 records; 300 records cost
**132.8 KiB** traced memory and **554 KiB** on disk. `tests/test_continual_learning.py` adds **45 tests**; the
regression groups (`test_application`, `test_web_api`, `test_web_platform`, `test_route_shape_contract`) all
passed, and both mypy views report **no error in `continual/`**. The overall mypy run still fails on 8 errors in
4 files, all of them in the pre-existing untracked NovaForge working tree (`pilot.py`, `overlay.py`, …), which
this phase did not touch. A full-suite run (6,128 tests) was started after those groups; the session interrupted
it at 44% before pytest printed its summary (`exit=127`), so it is not claimed as a pass — the files around its
four `F` markers that are not NovaForge (`test_embodied`, `test_evaluation`, `test_goal_planning`) reproduced no
failure when re-run, with `test_goal_planning` at 90 passed.

The post-implementation audit found the real gap: only chat requests were captured. `/desktop/execute`,
`/browser/execute` and `/phone/execute` recorded nothing, so the phase could learn from conversation but not
from the device workflows it exists to improve. Capture now happens in `_execute_planned_command`, the ONE
executor all three device families share, so `/command/execute`'s re-dispatch cannot double-record; the steps,
`verified` flags, `attempts` (now counted as retries) and durations are read from the controller's results, and
a run is only verified when every executed step says it was. Device plans also carry a compatible
recommendation under `plan["continual"]`, advisory only, with the planned workflow untouched. The phase suite
is now 48 tests (device capture, attempts→retries, plan suggestion) and `test_web_api` + `test_application`
re-ran clean at 109 passed / 90 subtests with no new mypy errors. `/agent/run`, game launches and `/explore`
remain uncaptured and are reported as remaining integration work rather than claimed.

Known limits: a chat answer supplies no steps, so even after a person confirms it there is no plan for
`recommend` to offer (`source: none`) — actionable adaptation is demonstrated by the benchmark's filesystem
family, not by chat; retrieval is lexical, so a paraphrase with no shared tokens is not recognised; the
benchmark family is synthetic and small. Nothing was committed or pushed.

## Phase 28 — multi-agent collaboration

There was no Phase 28 specification to recover: `ROADMAP.md` stops at Phase 20,
`docs/PHASES.md` stops at Phase 15, and the Phase 27 report recorded the same gap.
The supplied brief is the acceptance contract; no roadmap entry or Phase 29 work
was invented.

The implementation is one coordination layer above the existing agent registry
and specialist pipeline, not a second framework. `CollaborationPlanner` assesses
whether an objective names separable work, then decomposes it into a validated
DAG. `CollaborationEngine` selects registered agents by role and verified learning
history, bounds concurrency with a semaphore, gathers independent ready units,
orders dependents, passes only declared upstream public views, retries only
idempotent work, reports timeout/cancellation honestly, aggregates only verified
results, and persists under `collaboration` schema `phase28.1`. Four real
specialists are installed: research, developer, data analysis and verification.
Scripted agents are test harnesses only.

Three correctness defects were found by probes and fixed. All same-role subtasks
initially chose the first candidate, so the second agent never participated and
conflicts could not surface; assignment now rotates by subtask position and retry
moves to the next candidate. The coding plan passed the whole objective to the
coder, including "run the tests", so `DeveloperAgent` routed to its test path and
wrote nothing while the collaboration reported success; the coder now receives
`apply the change: <change request>` and the verifier owns the test clause. The
data agent parsed `in data` as a column name from "analyze every column in
data.csv"; the column grammar now rejects stop words in the bare form.

A final audit then found and fixed six gaps: resume now requires fresh
`authorize=True` for write/execute plans and fails a non-idempotent unit cancelled
after it started instead of replaying it; unavailable agents are probed live,
reported with a reason and never scheduled; a non-COMPLETED response is a failed
subtask; agent-reported numeric usage is aggregated; an authorized agent without
a clone hook fails honestly; and flush reports the persisted row count. A
rate-limited idempotent failure uses bounded exponential backoff before retry.

Evidence: **46 Phase 28 tests passed**. Real research through the live Explore
provider: COMPLETED, 2/2 verified, 9 claims, 3 sources. Real CSV: 4/4 verified,
including independent recomputation. Disposable coding project: real file write
plus real pytest, verified by a different agent. Failure, timeout, retry,
cancellation, resume, conflict-unresolved and conflict-resolved paths are pinned.
Relevant regressions: **245 passed / 561 subtests** across config, application,
web API, continual learning, API-reference and specialist-verification files;
**121 passed / 13 subtests** in the agent dependency group. `docs/API.md`
regenerated to **395 routes**. Targeted mypy leaves one pre-existing vision-call
error at `application.py:5159`, outside Phase 28.

Benchmark on this machine (20,000 rows, 3 columns): single agent 135.79 ms
(verified); four-way collaboration median 572.43 ms, engine wall 568.50 ms,
summed subtask time 845.32 ms, measured parallelism 1.49, 4/4 verified; serial
collaboration median 592.00 ms; parallel-vs-serial 1.03×; peak traced memory
21,969 KiB. The coordination path is slower than one agent on this dataset because
it adds independent recomputation; that cost is reported, not hidden.

Verdict: **PARTIAL**. Core collaboration is implemented and demonstrated, and
post-audit fixes cover resume authorization, availability, non-completed
responses, usage aggregation, clone failure, flush counts and rate-limit
backoff. Still missing: a central token budget/billing reconciliation,
hardware-aware scheduling, provider quota discovery/capability preflight and a
web panel; the coding scenario used a disposable project; the full repository
suite was not completed. Nothing was committed or pushed.

## Phase 29 — Universal Computer & Device Operator (2026-11-10)

Phase 28 was closed PASS before this work; there was again no canonical Phase 29
document (`ROADMAP.md` stops at Phase 20, `docs/PHASES.md` at Phase 15), so the
supplied brief was the acceptance contract and no roadmap entry or Phase 30 work
was invented.

The implementation is one coordination layer, `novacontrol/computer/`, over the
existing agentcore, desktop, browser, vision, reliability, permission, audit,
model, event and persistence systems — never a second agent loop. It adds a
one-task `ComputerOperator`, live device discovery, contextual reference
resolution, redacted bounded history, nine `/computer/*` routes and a
server-minted single-use token for every run. Desktop perception gained real
window/dialog enumeration, OCR coordinates, loading/error signals, screenshot
hashes and structured diffs; the semantic action engine gained scroll, drag,
focus/minimize/maximize, back, clipboard, screenshot, Save As, file operations
and browser type/scroll/back/key/upload/download. Playwright download dispatch
was implemented after the audit found the declared action unreachable, and two
unimplemented cookie action declarations were deleted instead of left as dead
code.

Live evidence and integration review found and fixed several real defects.
`VisionController` capture and guided click replaced the desktop controller's
approval gateway and reset an approved operator run to deny-by-default; the
controller now accepts a per-action approval override, pinned by
`ApprovalIsolationTests`. More seriously, `ActionEngine` accepted only a raw
`browser_runner`, so every browser action from the closed loop bypassed
`BrowserAutomationController`'s approval and audit layers; it now takes a
`browser_controller`, routes every browser action through it, and the operator
swaps/restores both gateways. A denied browser action can no longer reach the
raw Playwright runner. The orchestrator's finalization also no longer falls back
to "all actions succeeded" as completion: plan exhaustion must pass final
verification or the task fails. An orchestrator exception is persisted as a
failed history record, and optional LLM enrichment is bounded at 8 s so a hung
model cannot block `/computer/plan`. History redaction now covers
`Authorization`/`Cookie`/Bearer values.

Real Windows evidence: a new Notepad window appeared; 45 bytes were typed and
read back; a fresh 4,631,166-byte screenshot was captured; Ctrl+S saved
`tmp/phase29/phase29_work.txt` with matching content; the Save As dialog was
detected and dismissed; Calculator opened; focus/minimize/maximize succeeded.
Real browser evidence on a local HTTP page: navigation, form submission,
upload (`phase29_upload.txt` read back), download (38-byte
`phase29_download.txt` with the expected payload) and a disposable
cookie-protected login/session (`Welcome phase29-session`) and live tab
open/list/switch/close. Window responsiveness (`IsHungAppWindow`) and live
display geometry were added to perception; a disposable native Win32 window
with no message loop was then observed live through production
`ComputerOperator.observe` as `responding: false` / `has_unresponsive_window:
true` and cleared after cleanup. A token-gated `open settings` workflow
completed with 5 observations and final verification PASS. Real closed loop:
objective `open calculator`, 5 observations, action success only after
`Window appeared: Calculator`, final verification PASS, history restored after
restart. Real cancellation: emergency stop, 0 actions, input released, no
Calculator. Real file workflow: 3 files, two `.txt` files moved into `archive`
with SHA-256 preserved, `keep.md` untouched.

Performance on this machine: capture median 575.0 ms, OCR 1,242.5 ms,
observation 2,287.2 ms, verification 0.0707 ms, Calculator launch 2,773.9 ms,
RSS 105.4 MB, system CPU sample 42.8% during OCR.

A bounded soak ran 30 live observations over 83.37 s with 0 failures, a
2,268.7 ms median and flat RSS (101.4 MB start, 104.1 MB peak). Final focused
verification: **298 passed, 473 subtests passed, 19 warnings** across Phase 29,
agentcore, desktop, browser, web-platform and LLM-integration groups; the
Phase 29 suite itself collects **22 tests**. Targeted mypy is clean for the 15
changed source files; full mypy still reports 7 pre-existing errors in NovaForge
(6) and `application.py:5568` (1). `docs/API.md` is in sync at 405 routes and
`git diff --check` is clean after line-ending normalization.

Verdict: **PARTIAL** under the updated universal acceptance policy; the phase
remains open. The core operator, browser tabs, live unresponsive-window/display
perception, a live token-gated Settings workflow, safety, cancellation and
persistence are implemented and verified. Still unverified: macOS/Linux desktop
sessions, a second physical monitor and a live resolution/scaling change, a
forced live application crash, OS sleep/resume, a genuinely unexpected
interrupting dialog, a live development-environment workflow, a multi-hour
soak, external auth providers and the full repository suite. Nothing was
committed or pushed.

## Phase 30 — persistent autonomy and personal operations (2026-11-10, uncommitted)

Phase 30 adds `src/novacontrol/operations/` as a durable objective and
continuity layer. It deliberately reuses the existing `Schedule` parser,
`TaskCenter`, `PermissionManager`, `JsonStateStore`, `EventBus` and the
application's `handle_request` pipeline; there is no second scheduler, task
manager, planner or agent loop. The application injects its execution
callable, so an operation task travels the same planner/tool/permission path as
a normal request, and `agent: "research"` / `agent: "developer"` delegate
through the Phase 28 pipelines.

The model holds objectives (outcome, kind, status, priority, autonomy,
deadline, derived progress), dependency-aware tasks (steps, pending/completed
steps, evidence, attempts, checkpoints, approval, recurrence), milestones and
notifications. Completion requires `verified=True`; an unverified run is
FAILED. FAILED, BLOCKED and WAITING_APPROVAL are sticky, cycles are refused,
duplicate completion raises, and a recurring task spawns exactly one successor
computed from the tick's clock. Resume keeps verified checkpoints, flags
interrupted tasks for reassessment and executes only pending steps.

`OperationsMonitor` derives deadline/overdue/stalled/approval/failure/blocked/
completed/actionable/no_change signals from stored state; `NotificationCenter`
deduplicates within six hours, honours mute and enabled kinds, and keeps a
bounded history. Autonomy is a ceiling, never a grant: even `execute` parks
sensitive tasks until a recorded per-task approval, and `PermissionManager` may
tighten but not loosen that decision.

Fifteen routes were added and the API reference regenerated to 419 routes. The
Operations panel renders objectives, milestones, task rows, notifications and
the Phase 27 learning summary, and posts every control to the route that
performs it before re-reading the board.

Verification on this machine: Phase 30 suite **37 passed**; web-platform
contract suite **46 passed, 462 subtests passed**; live scenarios A–F
**41/41 checks** against the real application — restart/resume preserved
completed work and did not re-execute it, recurrence ran once and scheduled
one successor, simulated deadline/overdue ticks produced deduplicated
notifications, a verified checkpoint resumed with its file written exactly
once, approval executed once while rejection executed nothing, and a two-agent
objective recovered a failed workstream without duplicate delegation.
Benchmark (100 objectives, 400 tasks): create 14.59 ms, snapshot 354,406 bytes,
serialise 5.61 ms, restore 8.10 ms, monitor scan 0.65 ms, notification
0.006 ms, retrieve-all 0.024 ms, RSS 80.2 MB. The served dashboard created an
objective through its own form and rendered the real card with no console
errors. Targeted mypy is clean for the new package; the one remaining error is
the pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call.

Verdict: **PARTIAL**. Persistent objectives, continuity, scheduling,
monitoring, approvals, the dashboard and the Phase 27/28/29 hooks are
implemented and verified, but an OS-level restart, a multi-hour soak and a live
external-application objective through an operation task were not performed.
Nothing was committed or pushed.

### Phase 30 verification pass 2 (2026-11-10, uncommitted)

A requirement-by-requirement audit followed by targeted tests found and fixed
six real defects, all now covered by regression tests:

1. A stored RUNNING task was stranded after a restart; an ACTIVE objective
   never ran it again. `OperationsManager.from_dict` now recovers RUNNING to
   READY + `resume_required` (verified checkpoints kept), and
   `resume_objective` reports those already-recovered tasks for review.
2. Approve/reject could revive a cancelled, completed or queued non-sensitive
   task, and block/wait/fail could rewrite a closed task. Terminal-state guards
   now enforce the state machine; rejection still works for a queued sensitive
   task.
3. A missing permission layer parked a task for approval that could never
   satisfy the gate. It now blocks with the real reason; an already-approved
   task the layer still refuses is blocked instead of re-parked forever.
4. An approved desktop/browser objective dead-ended on the token-bearing plan
   it had just minted. `_run_approved_operation_plan` now consumes that token
   through the public `execute_desktop_command`/`execute_browser_command` only
   when the TASK is approved, and requires every action to report completed.
5. Monitoring described every ready task as "authorized" even for observe and
   recommend objectives; the signal now says a person must start it.
6. The architecture doc's stall threshold (30 min) disagreed with the code
   (24 h); the doc now matches.

Verification: Phase 30 **43 passed**; phase + web platform **89 passed, 462
subtests passed**; targeted API/web regression **169 passed, 537 subtests**
with only FastAPI/Starlette deprecation warnings. Live Scenarios A–G **45/45**
passed; Scenario G created an execute-level objective whose task planned
`open calculator`, parked for approval, then executed the plan through the real
desktop controller after the recorded approval. The controller verified the
action (window appeared), the task carried that evidence, and the objective
reached progress 1.0. Calculator was opened on the host desktop as the
verification side effect. Targeted mypy is clean for the operations package;
the sole `application.py` error is the pre-existing Phase 29
`VisionProvider.see(..., structured=True)` call. `docs/API.md` remains in sync
at 419 routes; `node --check` and `git diff --check` are clean.

Verdict remains **PARTIAL**: an OS-level restart, a multi-hour soak, live
Phase 28 agents from an objective, and automatic learning-driven scheduling
were not verified/implemented. Nothing was committed or pushed.

## Phase 31 — transfer learning and general-purpose skills (2026-11-13, uncommitted)

Phase 31 extends the existing `src/novacontrol/skills/` package rather than
adding a parallel registry. The original callable `FunctionSkill` /
`SkillRegistry` remains; the new library adds immutable versioned `Skill`
values, a token-indexed catalog, evidence-based acquisition, compatibility and
adaptation, composition checks, execution checkpoints and lifecycle events.
`SkillService` owns no executor: `_execute_skill_step` in `application.py` routes
each step to the existing `ToolExecutor`, `handle_request`, token-gated
desktop/browser executors, or the research/developer pipelines. Persistence uses
the shared `skills` state-store namespace; Phase 30 tasks can name
`agent="skill:<id>"` and supply inputs/version/environment in task metadata.

Acquisition needs two independent verified observations (or a demonstration
plus a verified execution); one success is refused. Validation is separate,
per version, from its own verified runs. Adapted versions start `ADAPTED` with
empty reliability and never inherit the source's validation; the source is
preserved and must itself be `VALIDATED` before adaptation. Adaptation rewrites
target words, tools, environment and the input contract in one pass and records
each change. Composition checks dependencies, cycles, inputs, duplicate outputs,
tools and permissions, binds outputs produced by earlier skills, and stops on
the first non-completed step. Required inputs are not defaulted from their
examples; a missing required input blocks execution.

Phase 27 recommendations now re-rank retrieval (preferred tools gain, avoided
tools lose, strategy/evidence ids named) without granting authority. Phase 30
approval retries resume the parked skill execution instead of replaying its
verified steps.

Verification on this machine: Phase 31 suite **31 passed** in 1.00 s; HTTP skill
routes **2 passed**; targeted regression **171 passed / 552 subtests** in 77.53 s
(**202 / 552** including the phase suite); live scenarios A–F **32 passed, 0
failed, 0 unverified** (33 entries, one informational latency) against the real
application. Live A acquired and reused a real `machine_facts` skill; B
transferred it to `installed_applications`; C acquired “Open Control Panel”
from two real desktop runs (closing the window between them so a new one was
verified), adapted it to “open character map”, and opened Character Map through
the token-gated controller; D composed two validated skills in dependency
order; E refused `plan9` and preserved the original; F restored a paused Phase
30 objective in a fresh application instance, completed its skill task, and
resumed a two-step skill without repeating the verified first step. Retrieval
measured 0.312 ms, version lookup 0.0015 ms, adaptation 14.983 ms, stored state
60,170 bytes and process RSS 89.2 MB on the small catalog. `docs/API.md` is in
sync at **434 routes**; `git diff --check` and `node --check` are clean;
targeted mypy is clean for the new package and the only app error is the
pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call.

A verification pass found and fixed defects the first report had overstated:
examples were accepted as execution defaults, duplicate rejection left a
phantom catalog entry, deprecation could activate an unvalidated adaptation,
rollback accepted non-validated targets, composition did not bind outputs or
recognize inputs produced by earlier skills, adapted skills could be created
from non-validated sources, arbitrary target-map entries could pose as OS
adapters, and `/skills/execute`, `/skills/resume` and `/skills/compose/execute`
accepted a client-supplied `approved` flag. All are covered by the 31-test phase
suite and the HTTP skill tests; the final live run is 32/0/0.

Verdict: **PARTIAL**. Cross-OS and browser skill transfer were not run; Phase 28
has no in-pipeline skill tool; Phase 29's `ComputerOperator` is not a skill step
type; Phase 27 informs retrieval but does not auto-deprecate or auto-adapt; there
is no Skills UI; performance is small-catalog only. Nothing was committed or
pushed.

## Phase 32 — Long-Term Memory & Personal Knowledge Model (2026-11-13, uncommitted)

Phase 32 extends the Phase 3 memory subsystem rather than adding a second
memory system. `PersonalKnowledgeService` (`src/novacontrol/memory/personal.py`)
stores structured records as JSON `MemoryRecord`s in the shared `long_term`
namespace under `pk:<id>` and relations under `pkr:<id>`, through the same
`MemoryManager` and `SqliteMemoryStore` used by conversation/project memory.
The repository gained literal-prefix `list_records` and `delete_record`; the
service's in-process index is rebuilt from durable rows at startup and is never
the source of truth.

The record model carries category, kind, status, content, subject/predicate,
project, entities, source/provenance, confidence, verified flag, created/updated/
last-verified timestamps, validity, retention, privacy, version, immutable
history and supersession/merge lineage. Evidence-bearing sources (user,
correction, document, application, execution, task) can be verified;
conversation/agent contributions remain unverified, and inference/assumption is
capped and never promoted by omission. Explicit chat `remember:` notes and
authenticated API writes are the acquisition paths; ordinary conversation turns
are not saved permanently.

Duplicate identity is `(subject, predicate, category)` when a predicate exists;
a blank predicate compares exact normalized content so unrelated facts about one
user do not falsely conflict. Corrections and explicit supersession preserve
history; unresolved verified contradictions keep both sides and require explicit
resolution; consolidation merges only records with the same identity and
normalized content while retaining a recoverable batch; validity/retention
cleanup retains expired/archived records. Retrieval combines exact content,
subject/entity overlap, project scope, status, confidence, recency, validity and
relation expansion, and uses a multiword gate so a generic term cannot retrieve
an unrelated project. Owner and agent access share one visibility check; agents
never receive private or sensitive records and are project-scoped.

Application seams: chat context and explicit remember/recall; agent task metadata
merged into the shared `SpecialistPipeline` context; Phase 29 plan/run context;
Phase 30's ordinary request path; and Phase 31 skill retrieval accompanied by
personal context. Existing approval tokens, permissions and audit remain the
execution authority. Eleven `/memory/personal*` routes bring `docs/API.md` to
445 routes and are marked `no-render` because no personal-memory panel exists.

Verification on this machine: Phase 32 **37 passed** (32 memory + 5 HTTP);
memory/Phase 31 **37 passed**; API contract/reference **11 passed, 445 subtests**;
Phase 29/30 **65 passed**; agent pipelines **139 passed, 89 subtests**; filtered
web API **2 passed, 75 deselected**; live A–G **48 checks, 0 failed** against the
real application, real temporary SQLite stores and fresh application instances.
Live evidence covers explicit provenance, restart persistence, project
continuity, supersession/history, contradiction resolution, relevance filtering,
correction/deletion surviving restart, and agent/skill privacy scoping. Benchmark:
write mean 8.048 ms (max 10.111), retrieval mean 0.505 ms (max 0.940), graph
0.027 ms, SQLite 73,728 bytes, RSS 93,978,624 bytes. The post-implementation
audit fixed chat context not reaching the Brain message builder, project scope
missing from record identity, relation endpoints leaking a hidden target, a
withdrawn conflict side leaving the opposing record contradicted, unsafe
timestamp/field validation, owner control of sensitive records by explicit id,
context-budget overflow, and agent access to project records without a project;
the phase suite is now 37 tests. Targeted mypy is clean for
the memory package and API/agent modules; the only checked application error is
the pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call.
`git diff --check` is clean; the API reference is in sync.

Verdict: **PASS**. Limitations stated rather than hidden: retrieval is
deterministic lexical/entity/graph scoring, not embedding-based synonym matching;
connected-app/document ingestion is an explicit source API, not a new connector;
consolidation is unit-verified on real SQLite rows (the public duplicate door
normally prevents duplicate pairs); live restarts are application-process
restarts, not an OS reboot or multi-hour soak; no personal-memory UI exists; and
Phase 28/29/30 integration is verified at the real application seam and
regression level rather than by a new live multi-agent/computer-operation
workflow. Nothing was committed or pushed.

## Phase 33 — Adaptive model and compute intelligence (2026-11-24, uncommitted)

Added `models/adaptive.py` as a selection/execution policy layer over the
existing Phase 7/14 model manager, capability profiles, hardware monitor, cost
estimator, benchmarks, Phase 27 learning and configured providers. The new
pieces are a provider registry with measured health and cooldowns, truthful
model endpoints, a task-profile adapter, evidence-scored routing with explicit
eligibility reasons, provider-diverse compatible fallback, bounded concurrency,
exact-zero local cost with unknown cloud prices left unknown, and a policy that
requires multiple measured models/runs before activation and snapshots the
previous policy for rollback.

The application registers live local models without a second loader, exposes
nine authenticated `/models/routing*` routes, adds a System-panel routing card,
lets `NovaBrain` use the router on its optional `auto`/`llm` path with the old
provider as fallback, and gives Phase 28 subtasks model assignments. Existing
privacy, approval, permission, memory, skill and vision gates were preserved.

Verification on this machine after the audit: 40 Phase 33 tests; 282 targeted
model/lifecycle/optimization/Phase 28 regression tests with 33 subtests; 72
API-reference/web-platform/brain-mode tests with 951 subtests; 8 filtered web
API tests with 15 subtests; API reference in sync at 454 routes; JS syntax
clean; new routing/integration mypy clean; only the pre-existing
`VisionProvider.see(..., structured=True)` error remains. Live A–H were run
against the real application and the installed `qwen3:8b`/`qwen3-vl:4b`:
deterministic RAM question, real reasoning answer, generated Python executed
correctly, real image read (`NOVA-42`), real connection refusal then fallback,
oversized endpoint rejected against measured RAM, local-only cloud rejection,
and genuine observations producing an activated and rolled-back policy.
Evidence is in `tmp/phase33/evidence.json`; the report is
[PHASE33_REPORT.md](PHASE33_REPORT.md) and the guide is
[ADAPTIVE_MODELS.md](ADAPTIVE_MODELS.md). Cloud completion was not live-tested
because no paid provider was authorized. Nothing was committed or pushed.

The post-implementation audit fixed twelve defects: the completion route ignored
`local_only`; deterministic completion reported an answer it did not produce;
provider re-registration reset the user's enable switch; cloud sync removed and
re-added the same provider (erasing health); scratch/lazy-local upgrades did not
reattach the router; policy bonuses merged same-named models across providers;
uninstalled local models stayed selectable; the route-consumer map said the
routing status had no panel; two accuracy/metadata issues (context wording and inferred provenance/modality),
the cloud model being registered as local in cloud mode, and a configured
latency budget that was not enforced. Each fix has a regression test, and the
Phase suite plus the live A–H run were repeated.

## 2026-11-26 — Group 1 D12: objective-bound window targeting

Closed the High-severity safety defect found by the DF-6 operator-loop attempt: a
computer-operation objective that named one window was grounded on the first titled
window the OS probe returned, and the paste verification compared against that same
wrong title — so the run reported `success: true, verified: true` while the text sat
in `Realtek Audio Console`.

Added `agentcore/targeting.py` (pure extraction/binding/revalidation). Perception now
binds a named target from `window_details` or reports nothing; the orchestrator
extracts the objective's window once, refuses any input step whose target is
absent/ambiguous/title-only/identity-changed, and passes the bound `(handle, pid)` into
`TYPE_TEXT`. The desktop paste probe now returns the foreground handle and pid, and
`_type_text` fails on any mismatch. `Expectation.target_identity` makes the verifier
require the same window after the action, and the final verdict no longer overwrites
per-step evidence: an input step whose effect was not observed makes the run fail.

Verification: 28 new focused tests (every mandated negative path, Realtek as a
fixture-only regression), 175 tests across the agentcore/Phase 29/30/31 suites, mypy
clean on 23 files, new files ruff-clean, `git diff --check` clean. Two live runs on an
isolated disposable window: an absent target is refused with zero input, and a verified
`NovaD12Target` window received the text with a matching delivery-time identity while
no other application was targeted (18/18). The DF-6 operator-loop mid-action crash now
passes 16/16 with no false success and one durable record. Evidence in `tmp/group1/`;
report §J. Nothing was committed, pushed or deployed, and no permissions or approvals
were weakened.

## 2026-11-26 — Group 1 DF-8 requirement resolution and final acceptance planning

No source code changed. Revalidated the D12 and DF-6 evidence against the current tree:
the objective-bound targeting guards are present in perception/orchestrator/actions/
controller/verifier, the 28 focused tests and 175-test run pass, the isolated live run is
intact (18/18, with the target's own buffer readback and delivery identity match), and
the DF-6 operator loop is intact (16/16: marker `keysym=Control_L`, exit 3, failed run,
durable record, no token replay, one execution). Recorded two historical evidence files
that are superseded rather than current.

Investigated Phase 31 #13: the original brief is not in the repository, so only the
phase report and `docs/SKILLS.md` define it. Reading A (desktop/browser skill steps use
the real controllers and token path) is implemented and live-verified; reading B (a
skill step invokes the whole `ComputerOperator` workflow) is not implemented and would
be a new feature; a distinct unspecified reading has no evidence. A `COMPUTER` step
would call the existing `plan_computer_task`/`execute_computer_task` entry points and
inherit D12 targeting, the operator preflight, durable history, Phase 27 capture and
independent verification — a one-branch design was written down, not applied.

Also wrote the DF-1…DF-7 environmental acceptance plan (criterion, hardware,
authorization, precautions, procedure, evidence, cleanup) and recorded the two retained
limitations: typing objectives cannot observe their effect (verdicts stay failed, by
design), and `RecoveryEngine._find_relocation` reports a present target as "gone but a
similar element exists" when the element text equals the target. Reports §K and the
Phase 31 addendum; Group 1 remains NOT CLOSED.

## 2026-11-26 — Group 1 LIM-2: safe recovery after an unverified input action

Remediated LIM-2. `RecoveryEngine._find_relocation` matched interactive elements by word
overlap over `"{text} {selector}"`, so a target whose text equalled the failed target was
offered as its own "similar" replacement; `_recover` then replanned a click on it. A
delivered-but-unverified click could therefore be re-issued, and a retried type step
degraded into a click. Duplicate input was theoretical in the shipped orchestrator
(`_next_step` retires plan ids already in `state.actions`, and `replan` reused the failed
id, so retries never re-dispatched), but the diagnosis was false and the path was one id
change — or any other dispatcher of the replanned plan — away from a replay.

Added `RecoveryStrategy.RECHECK`, `input_delivery_state()` with an explicit
non-idempotent action set, `_ground_target()` (present-unchanged / present-changed /
absent / ambiguous / unknown, from the observation's binding plus the objective's bound
identity), and an orchestrator `_recheck` that re-observes and re-verifies without
dispatching or appending an action record. `_find_relocation` now excludes the failed
target's own text/selector; a changed or ambiguous identity aborts; a retry of input that
provably did not reach the target keeps the original step (no click degradation), gets a
fresh attempt id, and still passes D12 and the engine's permission/approval gates.

Verification: `tests/test_lim2_recovery.py` (new, 21 tests) plus D12 / AgentCore / Phase
29–31 → **196 passed**, exit 0; mypy clean over agentcore+desktop (23 files); new test file
ruff-clean; `git diff --check` clean. D12 live 18/18 and DF-6 16/16 evidence untouched.
LIM-1 unchanged. No live desktop run, no commit. Reports: Group report §L, Phase 29 §17,
STATUS. Group 1 remains NOT CLOSED.

## 2026-11-26 — Group 1 DF-8 adopted (interpretation A), LIM-2 retry audit, live preflight

Adopted interpretation A for Phase 31 criterion #13: skills performing computer operations
through the existing desktop/browser controllers satisfy the intended capability. No
`COMPUTER` step kind was implemented and none is planned. Verified the basis in the
repository rather than assuming it: `_execute_skill_step` routes desktop/browser skill steps
through `plan_*_command` → single-use token → `execute_*_command` → the real controllers,
with `PermissionManager` authorization, per-action verification and D12 objective-bound
targeting; Live C and the browser transfer run (32/32) are the live evidence. No canonical
Phase 31 brief exists (`ROADMAP.md` ends at Phase 20, `docs/PHASES.md` at Phase 15), so this
is recorded as an adopted interpretation, not a recovered requirement; a `COMPUTER` search
across the docs found only the fifth-pass analysis, no conflicting requirement. Updated
Phase 31 row #13 to PASS with the adopted definition, added report §14, made `docs/SKILLS.md`
state the same definition, and closed DF-8 in the Group 1 report §M.

LIM-1 is untouched: no edit to the typing path this pass; an unobservable typing effect
still fails the run, and no readback/OCR was added. It remains a documented functional
limitation, not an acceptance criterion.

LIM-2 retry classification was audited against every action label the agentcore engine can
record, and one fail-open gap was closed: an unclassified kind used to be returned as "not
input" and was therefore eligible for automatic retry. `input_delivery_state` now uses an
explicit retry-safe allowlist (`IDEMPOTENT_ACTIONS`); every other kind — including one added
later — is treated as input (delivered / uncertain / not-delivered), so it can never be
replayed. `go_back` and the position/state-moving desktop kinds (`mouse_*`, `key_down/up`,
`execute_script`, `write_file`, `organize_files`, `stop_app`, `app_navigate`, `search_*`,
`vision_click`) are now explicitly non-idempotent. Four tests were added: unclassified fails
closed, unclassified is rechecked not retried, `go_back` is not retry-safe, the full label
inventory is classified, plus an assertion that the retry attempt carries its own step id
while the original record keeps its own. LIM-2 suite: **25 passed**.

Ruff was re-measured against HEAD per file: `recovery.py` 8 → 7 findings (one removed, none
added); `orchestrator.py` 32 → 36, of which LIM-2's single new finding (`I001`) was fixed and
the four remaining are `E501` in the earlier uncommitted D12 code, not in the LIM-2 hunks;
the new test file is clean. Nothing suppressed, no unrelated formatting.

Prepared the live operator-loop acceptance run without executing it: added three checks to
`tmp/group1/verify_midaction_crash.py` (at most one typing attempt, recorded input identity
equals the bound target, recovery never selects retry/relocate), which compiles but has not
run. The run command, isolation rules, expected observations, emergency stop and cleanup are
in report §M.9; the run awaits explicit authorization, and Group 1 stays NOT CLOSED pending
it and the environmental rows.

DF-6 operator-loop was re-run on the current tree, once, attended, with the authorized
command. It did not clear the acceptance bar, and the earlier pass that said it had was
wrong — both for the same reason.

The run itself is sound where it mattered most. The disposable `NovaGroup1MidAction` window
took the paste's first key (`event_type=2`, `keysym=Control_L`, pid 33624) and exited 3
mid-delivery; the run and its durable record are `failed`; no action claimed success; the
final verdict is `fail`; exactly one typing attempt was recorded; recovery classified the
delivery `uncertain` and chose `recheck`, re-observing instead of replaying; the dead window
vanished from the next observation; a fresh instance restored the failed record; the
objective was recorded once; the token was refused on replay. That is the live confirmation
of LIM-2 the previous pass could only promise — and it is a real improvement, because the
2026-11-26 run of the same scenario selected `retry`.

The failure is in containment. On Windows the typing path pastes with
`SendKeys::SendWait('^v')`, a four-event chord. The target died on the first event, so
Windows delivered the rest (V, V-up, Ctrl-up) to the window that inherited the foreground —
pid 4192, Freebuff — and the controller's post-paste identity check, which runs after the
chord, saw `[15729620, 4192]` where it expected `[7670084, 33624]`. It refused the success
and its final verdict states the truth plainly: the target is absent and "the input cannot
be attributed to the intended application". Two mandated assertions therefore do not hold —
consistent observed delivery identity, and no unrelated application receiving input. Nothing
in the controller can recall a synthetic chord already in flight; recorded as **DF-6-L1**, a
structural limitation with three operator options (decoy focus window in the harness,
per-window injection, or accept-and-document) and no code change made.

The correction matters as much as the finding: the 2026-11-26 evidence contains the same
unrelated foreground, and its recovery was `retry`. That PASS was recorded because the
harness check meant to catch it, M2.8, read `output["verification"]` — a field a failed
typing record does not have — and passed by finding nothing. M2.8 now parses the identity
pair from the failure message too and fails when an input action carries no identity
evidence at all. It was not re-run, so the corrected check is not evidence for any run yet;
a corrected M2.8 reports FAIL for this scenario, which is why DF-6's operator-loop row is
now PARTIAL in the Group 1 report (§N), in `PHASE29_REPORT` §18 and in `STATUS.md`, and why
Group 1 remains NOT CLOSED.

Checks after the live test: LIM-2, D12, AgentCore and Phase 29/30/31 — **200 passed**, exit
0; `mypy src/novacontrol/agentcore src/novacontrol/desktop` clean (23 files);
`git diff --check` clean. Cleanup confirmed: the probe exited, no test process remains, and
the run's data directory and evidence JSON were retained, with the preceding data directory
copied aside before the run so no earlier artefact was lost.

Investigated DF-6-L1 offline: why the 27 November run's paste tail reached Freebuff, what
Windows can and cannot promise about synthetic keyboard input, and what containment would
cost. No live interaction, no input, no harness run; the failed evidence is untouched.

The root cause is three properties meeting. Windows chooses a synthetic event's destination
at dispatch time from the foreground window's keyboard focus — `SendKeys` has no target
parameter at all, and `SendInput` inserts events "serially into the input stream". Nothing
can be recalled: there is no cancellation, rollback or commit point for an event already
inserted. And NovaControl's identity gate for `type` runs after the paste, so it can refuse
success but cannot stop the V-down/V-up/Ctrl-up that follow the target's death. D12 and LIM-2
both did their jobs; the gap is between the first event and the rest.

Research settled the options more sharply than expected. Hidden desktops are not an input
isolation route: `SendInput` first checks that the calling thread is on the input desktop and
otherwise fails with ERROR_ACCESS_DENIED, so a hidden-desktop worker cannot type at all, and
`SwitchDesktop` would hide the user's own desktop. `PostMessage`/`SendMessage` keyboard
messages are not real input — they bypass the input queue, `WH_KEYBOARD` and `GetKeyState`,
which is exactly why Microsoft's own guidance says use UI Automation or `SendInput`, and
their automation CLI checks the foreground immediately before injecting and fails
`foreground_not_target` rather than typing into the wrong window. Batch atomicity does not
exist: a `SendInput` array is non-interleaved but every event still dispatches, and a
destroyed target does not stop the rest. And no supported API guarantees which window takes
focus after a target dies, so a decoy can bias the outcome but cannot promise it.

Recommendation, therefore, narrows the claim instead of widening it: guaranteed containment
exists only for UI Automation pattern operations (no synthetic events to leak) and for
execution inside a dedicated Windows session or VM (the user's desktop cannot receive the
input). For the current interactive-session keyboard path the honest label is best-effort,
with a pre-send foreground gate, per-edge gating of the `^v` chord, aborting the remaining
events on any identity change, and a pre-send refusal for higher-integrity targets (UIPI
drops input silently). That reduces the exposure from four events to at most the one in
flight — it does not remove it, so DF-6 stays PARTIAL.

Wrote §O of the Group 1 report: incident trace, root cause, the documented guarantees table,
every approach evaluated (per-window messages, isolated desktop/session/VM, decoy, batching,
existing repository capabilities), the ranking, a twelve-scenario offline acceptance
specification built on a per-event dispatch ledger rather than on the controller's own
report, the remaining limitations (UIA coverage, UIPI, clipboard residue, no event
cancellation), and the five operator decisions. No production source changed.

Also corrected the harness assertion the run exposed: M2.8 read `output["verification"]`,
which a failed typing record does not carry, so it passed by finding nothing. It is now three
assertions — the objective must have bound an identity; every attempted input action must
record a `(destination, bound target)` pair from either the structured verification or the
failure message; and the recorded destination must equal the objective-bound identity. The
logic lives in a pure `_identity_audit()` so it can be evaluated against preserved evidence
without driving the desktop: on the 27 November evidence M2.8c fails with expected
`[7670084, 33624]` vs observed `[15729620, 4192]`, a record with no evidence fails M2.8b, and
a self-consistent pair naming a different window fails M2.8c. `py_compile` clean; the harness
itself was not executed.

**DF-6 containment (2026-11-27, offline — no input, no harness run).** `SendKeys('^v')` was
four events dispatched by the OS with the identity check only afterwards, so the tail of the
27 November run landed in Freebuff's window and nothing could recall it. `TYPE_TEXT` now
stages the text and then dispatches `ctrl_down / v_down / v_up / ctrl_up` one edge at a time
through `desktop/containment.py::GatedChord`, each after its own foreground identity check
read from the DPI-aware worker; a mismatch withholds the remainder. Two edge classes are
treated differently on abort: a lost non-modifier key-down is withheld and recorded as a
stuck-key risk (releasing it would be an event aimed at a foreign window), while a held
modifier is released because it carries no text and would otherwise modify the user's next
keystrokes — recorded as `unbound_releases`, never presented as gated. Every attempt now
carries `containment: best_effort`, `bound_identity`, `destination_identity`,
`events_after_last_identity_check`, `stuck_keys`, the UIPI verdict and the clipboard result;
`PasteContainmentError` is both a `VerificationError` and a `ContainmentError`, so
`AgenticOrchestrator._dispatch` copies its `dispatch_record` into `ActionOutcome.output` —
the evidence M2.8b was failing on (a failed typing record used to carry only
`{status, approval_id}`). Clipboard: the previous text is snapshotted with its sequence
number and restored on success **and** failure unless another application changed the
clipboard (their value is kept and the residue recorded); a non-text clipboard is reported
as lost rather than "restored"; because the clipboard is restored, the clipboard evidence is
now the STAGING result, checked before dispatch. UIPI: a higher-integrity target is refused
before injection, an unreadable level is refused by the guaranteed profiles and recorded in
best-effort. New `desktop/uia.py` drives a control through its own pattern
(`SetValue`/`Invoke`/`SelectionItem`/`Toggle`) with ownership, ambiguity, staleness,
enabled/offscreen and pattern checks and `keyboard_events: 0`; refusals never fall back to
typing. The comtypes transport is marked `verified_live = False` because no live UIA
interaction was performed. New `computer/session.py` is the dedicated-session/VM boundary
(lifecycle, identity, dispatch accounting, emergency stop, idempotent teardown, audit) and
reports `no_session_transport` on this host instead of relabelling the interactive session as
isolated. Verified by 43 new tests in `tests/test_df6_dispatch_ledger.py` — the twelve §O.6
scenarios on an independent per-event ledger (destination read from the simulator at dispatch
time, never from the controller's message), plus UIA, session, clipboard and integrity
suites — and **399 passed** across the DF-6/desktop/DF-6-input/D12/LIM-2/AgentCore/Phase
29/30/31 suites; mypy clean on the six modules, ruff clean on the four new modules and the new
test module, `git diff --check` clean. The whole `tests/` directory was NOT completed (`pytest
tests` is dominated by network-bound LLM/API tests and `tests/test_remaining_modules.py`
fails collection on a pre-existing `SkillInvocation` import drift unrelated to this change),
so that is reported as unexecuted rather than passed. Re-evaluated the corrected M2.8 offline (`tmp/group1/audit_m28_offline.py`): the
preserved evidence still fails M2.8c (expected `[7670084, 33624]`, observed
`[15729620, 4192]`) with its sha256 unchanged, and a new-style refusal record now satisfies
M2.8b while M2.8c still fails when the destination was foreign — the audit did not become
vacuous again. No live input, no harness run, no commit. The interactive keyboard profile
stays BEST_EFFORT, DF-6 stays PARTIAL, Group 1 stays NOT CLOSED; the remaining gate is a
separately authorised live run inside a guaranteed profile (UIA against a real control, or an
isolated session/VM).

## 2026-11-27 — DF-6 live-UIA preparation, test-suite recovery, closure readiness

Second DF-6 pass, still with **no live desktop input**: the UIA live run was prepared and the
suite was recovered, and running it found a real defect.

* **Live-UIA harness prepared (not executed).** `tmp/group1/uia_probe_app.ps1` is a disposable
  WinForms probe owned by the harness: a text box (`ValuePattern`), an Apply button
  (`InvokePattern`), a panel with no automation pattern, a disabled button, and two controls
  sharing one AutomationId. `tmp/group1/verify_uia_live.py` implements the fourteen required
  checks against the REAL `ComtypesUiaBackend`, verifies the result through the probe's own
  JSONL state file and `GetWindowText` (never through UIA), proves zero keyboard events with
  `GetLastInputInfo` plus a probe-side `KeyDown` counter, and runs ONLY with
  `--authorize-live`; its default mode prints the plan and creates nothing.
* **The transport was measured, not assumed.** A read-only probe returns `S_OK` for
  `CLSID_CUIAutomation`, and the production backend constructs with
  `available: true, verified_live: false`. The first version of that probe reported
  `REGDB_E_CLASSNOTREG` — a bug in the probe (GUID packed big-endian), not the host; corrected
  and recorded, because it was one measurement from becoming a false blocker.
* **Collection fixed at its cause.** `tests/test_remaining_modules.py` failed on
  `SkillInvocation`; the symbol lives in `skills/models.py` (whose docstring says that API is
  preserved) and baseline `7862de7` re-exported it from `skills/__init__.py` — the Phase 31
  rewrite dropped four re-exports. Restoring them (no alias, no test rewrite) plus two facade
  contract tests brings the suite to **6,712 collected, zero errors**.
* **A real defect found by staged verification.** `test_desktop.py::CaptureWorkerProtocolTests`
  failed intermittently under load with `ValueError: int('800x600')`. Root cause: a cancellation
  during the capture worker's STARTUP left the host's `ready 800x600` banner unread, and the
  next exchange read that banner as its frame reply. Fixed at the cause (`_start_host` marks the
  worker desynchronised and drops the half-started host on `CancelledError`, via a synchronous
  `_abandon_process`) plus a fail-closed frame-reply parser (`_parse_frame_reply`) that reports
  "unexpected reply" instead of crashing. Two new regression tests; mutation-checked (removing
  the cancellation handler fails both the new test AND the pre-existing one; removing the shape
  check fails its own), and `test_desktop.py` is 108 passed.
* **Three pre-existing failures of other phases repaired** while running the suite: the node
  harness in `test_event_correlation.py` had no `window` global (the real `render-utils.js`
  probes `window.NovaCompanion`), the retention test anchored on a fixed calendar date that
  real time had passed, and two focus-ring CSS contracts were violated (a `:focus-visible` tint
  sharing a hover rule with no ring; no rule at all for `.source-link` and bare `<a>`). The
  remaining UI-wide keyboard-walk assertion still fails on nine `.cyber-input` elements whose
  computed outline is `none 3px`; that is reported as outstanding, not silenced.
* **Statuses unchanged:** interactive keyboard **BEST_EFFORT**, UIA **not live-verified**,
  isolated session **BLOCKED** (`no_session_transport`, requirements now written down in
  `docs/DF6_SESSION_TRANSPORT_READINESS.md`), DF-6 **PARTIAL**, Group 1 **NOT CLOSED**. The
  preserved failed evidence is byte-identical (sha256
  `2dfb0a4e18ecf0c50916e107e75fd91c8d3c47bb2d46413719f2e58d0e31cf34`). No commit, no push.

### 2026-11-28 — DF-6 live UI Automation verification executed (operator-authorized)

* **Authorized scope, exactly:** one disposable `NovaUiaProbe` window, one
  `ValuePattern.SetValue`, one `InvokePattern.Invoke`, six refusal checks, zero-input
  verification, cleanup. Nothing else on the desktop was enumerated for interaction,
  addressed, or closed.
* **Result: 23/23 checks PASS, exit 0** (`tmp/group1/verify_uia_live.py --authorize-live`,
  evidence in `docs/evidence/df6_uia_live_20261128/`). `txtMessage` resolved by
  AutomationId; `SetValue` wrote `hello from the UIA transport`, confirmed by the probe's
  own JSONL publisher **and** a read-only `WM_GETTEXT` of the EDIT control; `Invoke` caused
  exactly one click whose handler observed that text; disabled / absent / ambiguous /
  foreign-pid / pattern-less targets were refused with the correct reasons and the
  controller raised `PasteContainmentError` rather than falling back to the keyboard.
* **Zero input:** probe `keys: 0`, probe `mouse: 0` (counter added for this run), and the
  session input tick did not move at all across the 2.30 s run. An ambient baseline taken
  first measured 991.8 ms/s of background input on this machine, which is why the check
  compares rates instead of asserting a static tick — and why the report states that
  `GetLastInputInfo` is session-wide and cannot attribute input, only fail to show ours.
* **Four defects found only by the live transport**, all fixed at the cause with
  regression tests (`tests/test_df6_uia_live_defects.py`, 7 tests): ownership compared an
  element's own child HWND with the bound window; `GetCurrentPattern` returns S_OK with a
  NULL pointer, and `is not None` made **every** element report **every** pattern (so the
  unsupported-capability refusal could never fire); the top-level walk stopped at handle 0
  while the desktop root reports its own (`#32769` → 65548); and re-acquisition searched
  from the element's own handle, so both operations reported "no longer present in its
  window". `ComtypesUiaBackend.verified_live` is now `true`.
* **Statuses do not move:** interactive keyboard **BEST_EFFORT**, isolated session
  **BLOCKED** (`no_session_transport`), DF-6 **PARTIAL** (the UIA subcriterion is met; the
  arbitrary-application requirement still needs the session milestone), Group 1 **NOT
  CLOSED**. Games, canvas/custom-drawn surfaces and anything needing a real keystroke stay
  outside the profile — the probe's Panel exposing no pattern is the measured example.
  The preserved failed evidence is byte-identical (sha256
  `2dfb0a4e18ecf0c50916e107e75fd91c8d3c47bb2d46413719f2e58d0e31cf34`).

### 2026-11-28 (second pass) - post-UIA audit, session-transport decision

* **Independent verification of `dc01bca`.** Verified on `origin/main` (not merely
  reported), tree clean, archived evidence re-hashed rather than trusted: 23 PASS / 0
  FAIL, probe JSONL `ready -> text -> apply(clicks 1) -> closed` with `keys 0` /
  `mouse 0` throughout, `cleanup.window_still_open: false`. The four live-discovered
  corrections and the fifth (re-acquisition) are in the committed source with seven
  regression tests whose assertions were read individually.
* **Focused revalidation:** `test_df6_uia_live_defects`, `test_df6_dispatch_ledger`,
  `test_desktop`, `test_desktop_input`, `test_phase29_computer` -> **230 passed, 50
  subtests**, exit 0; ruff clean; `mypy src` and `mypy src --platform win32` both clean
  over 555 files. (The previously reported 208/50 run is historical and is not
  re-counted here.)
* **Dedicated-session investigation, measured:** edition `CoreSingleLanguage` (Windows 11
  Home), build `26300.9974`, session `1`; `WindowsSandbox.exe` absent, `vmconnect.exe`
  absent, `vmcompute` stopped. Microsoft documents that Windows Sandbox is unsupported on
  Home and that the Hyper-V role cannot be installed on Home. The remaining supported
  mechanism - a second interactive logon session (`LogonUser` + `CreateProcessAsUser`) or
  RDP - is genuine isolation but requires an operator-stored credential and elevation.
  Decision **B: supported implementation requires external setup**; the profile stays
  **BLOCKED (`no_session_transport`)**, `CreateDesktop`/hidden-desktop/`PostMessage`
  substitutes stay refused, and `no_session_credentials` is recorded as a gap rather than
  claimed.
* **Statuses unchanged:** Phase 29 **PARTIAL**, Phase 30 **PARTIAL**, Phase 31
  **PARTIAL**, interactive keyboard **BEST_EFFORT**, isolated session **BLOCKED**, DF-6
  **PARTIAL**, Group 1 **NOT CLOSED**. NovaMarket untouched. Nothing committed or pushed
  (not authorized).

### 2026-11-28 (later pass) — Group 1 remediation: credential blocker, UIA action layer

Closed two software gaps that the previous pass had recorded but not fixed, and
then verified them:

* **`no_session_credentials`** is now a real distinct blocker in
  `computer/session.py` (`credentials_available` flag + `_missing_credentials_blocker`,
  Windows-only, emitted only alongside a missing transport). `no_session_transport`
  stays first so `start()` is fail-closed; the profile stays `blocked`; four tests
  pin the distinction, the declared-credential case and the off-Windows case.
  No credential is read, stored or serialized.
* **The UIA profile was unreachable** — the real defect this pass found.
  `containment: "uia"` could only be requested by calling a private runner method;
  no `DesktopActionType` carried an element-scoped operation, so no plan, skill or
  agent could reach the live-verified transport. Added
  `UIA_SET_VALUE/UIA_INVOKE/UIA_SELECT/UIA_TOGGLE`, `_uia_action` and
  `UiaContainmentError` (carries the refusal record; separate from
  `PasteContainmentError` because no paste exists on this path). Every refusal
  path is pinned to leave the transport ledger empty — no keyboard fallback.
* **Verification:** dispatch ledger 52 passed / 7 subtests; Phase 29/30/31 +
  desktop 218 passed / 24 subtests; Phase 27/28 111 passed; ruff clean on changed
  files (controller.py's 61 findings are pre-existing and identical on a
  `git show HEAD:` copy); both mypy views clean over 555 files.
* **Unchanged:** Phase 29 **PARTIAL**, Phase 30 **PARTIAL**, Phase 31 **PARTIAL**,
  keyboard **BEST_EFFORT**, session **BLOCKED**, DF-6 **PARTIAL**, Group 1
  **NOT CLOSED**. No commit or push (not authorized).

* **Third fix, same pass — a hung UIA provider no longer hangs the caller.** A hung UI Automation provider could block a request forever: `uia.py` had one concurrency construct (`asyncio.to_thread`) and **no timeout**, so an unresponsive target application parked the worker thread and the awaiting caller, leaking a thread per retry. Now `UIA_CALL_TIMEOUT_SECONDS = 10.0`, injectable via `UiaAdapter(timeout_seconds=...)`, with a new `UiaRefusal.TIMED_OUT`. The refusal says plainly that the worker thread is **abandoned, not killed** (a blocking COM call cannot be cancelled), and nothing is retried through the keyboard. Pinned by `test_a_hung_provider_refuses_instead_of_hanging_the_request`.
  Dispatch-ledger + UIA suites: 59 passed / 7 subtests; ruff clean on `uia.py`; both mypy
  views clean over 555 files. No phase status changed; Group 1 still NOT CLOSED. The
  campaign's three documents are `GROUP1_FINAL_REMEDIATION_REPORT.md`,
  `GROUP1_FINAL_ACCEPTANCE_MATRIX.md` and
  `GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md`.

### 2026-11-28 (later pass) — DF-6 UIA element discovery, live-verified

Closed the last software-only DF-6 gap: a control could be addressed but not
found. Added `enumerate_window` to the backend seam, the typed
`UiaDiscoveryRequest`/`UiaDiscovery` contract with seven explicit outcomes,
explainable additive ranking (a tie is `AMBIGUOUS` and selects nothing),
`UiaAdapter.discover()` with the existing bounded timeout and a reacquisition
before returning, `DesktopActionType.UIA_DISCOVER` + `_uia_discover` (raises on
every non-unique outcome), and `ActionEngine.discover_element` / `uia_action`.

**Element discovery (source, uncommitted).** `UiaBackend.enumerate_window`, the
`UiaDiscoveryRequest` / `UiaDiscovery` / `UiaDiscoveryOutcome` contract,
`rank_candidates()`, `UiaAdapter.discover()`, `DesktopActionType.UIA_DISCOVER` →
`LocalDesktopRunner._uia_discover`, and `ActionEngine.discover_element` /
`uia_action` in the agentic action engine. Nothing parallel was added; the four
existing `UIA_*` action types, the ownership check, the pattern refusal and the
dispatch ledger are the path a discovery result takes.

**Tests:** `tests/test_df6_uia_discovery.py` — 26 tests / 4 subtests, all passing.

**Live Windows evidence (executed, read-only):** 13/13 checks against the
disposable WinForms probe — unique by automation id, stable reacquisition,
operation-aware match, duplicate-id ambiguity (2 candidates, nothing chosen),
nonexistent control, disabled control, pattern-less control, foreign-process
refusal, and probe counters `keys 0 / mouse 0 / clicks 0` proving no input was
sent. Evidence: `docs/evidence/df6_uia_discovery_20261128T233613/`
(`evidence_discovery.json` sha256 `458b17b0…`, `probe_state.jsonl` sha256 `7a7b8f98…`).

**Still not built:** natural-language translation of a description into a
`UiaDiscoveryRequest` (owner: the interpreter/planner), and name-mapping for
`control_type` in the COM backend (live values are numeric ids such as `50004`).
Both are recorded, not hidden. **No requirement row changed status**, and Group 1
remains **NOT CLOSED**.


### 2026-11-29 — DF-6 control-type mapping, typed producer, cheaper reacquisition

Windows reports control types as numbers; requests use names, so a human-readable
filter silently never matched a live element. Added one mapping module (41
`UIA_*ControlTypeId` identifiers, verified against the installed typelib), normalized
control types in `UiaElement` so COM and simulated elements share semantics, and made
the ranking and COM `resolve` compare normalized keys and fail closed on unknowns.
Then wired the missing producer: a deterministic language reader
(`intelligence/control_target.py`), a planner `StepKind.DISCOVER` step with typed
parameters, an orchestrator branch that takes the window from the observation only, and
the existing `UIA_DISCOVER` action underneath. Discovery stays read-only.

**Control-type mapping (source, uncommitted).** `desktop/uia_control_types.py` is the
ONE table: 41 `UIA_*ControlTypeId` identifiers → canonical names, with
`control_type_name` / `control_type_key` / `control_type_id` and an explicit
`Unknown(<id>)` for anything outside the table (empty key, so it can never satisfy a
requested type). `UiaElement.__post_init__` normalizes every backend, so COM, simulated
and test elements share one semantic; `rank_candidates` and `ComtypesUiaBackend.resolve`
compare keys and fail closed on an unrecognized request type. The table is proven
against the installed `UIAutomationCore` typelib (set equality, 41 constants), not
against a recollection.

**Typed producer (source, uncommitted).** `intelligence/control_target.py` reads a
discovery sentence into a typed description; `AdaptivePlanner` turns it into one
`StepKind.DISCOVER` step carrying typed `parameters`; `AgenticOrchestrator._dispatch`
takes the window from the OBSERVED binding (a plan cannot name it) and calls
`ActionEngine.discover_element` → the existing `UIA_DISCOVER` action → the existing
adapter. Discovery stays read-only; acting is a separate `UIA_*` action behind the
approval gateway.

**Tests:** 37 new (`tests/test_df6_uia_control_types.py` 18,
`tests/test_df6_uia_producer.py` 19).

**Live Windows evidence (executed, read-only):** 13/13 checks — a live Edit reports
`Edit`/50004, human-readable `Edit`, `CheckBox` and `Button` filters match real
elements, types stay distinct, an unknown type matches nothing, a sentence-derived
request reaches the real backend and finds `chkInclude`, ambiguity returns no
actionable target, and the probe's counters stayed `keys 0 / mouse 0 / clicks 0`.
Evidence: `docs/evidence/df6_uia_mapping_20261129T000143/` (sha256 `6ff89d91…`).

**Performance:** the reacquisition pass is selector-scoped instead of a second full
enumeration — measured 373.34 ms → 261.51 ms and 22 → 12 elements described on the same
live 9-control tree, with the freshness comparison unchanged.

**Still not integrated:** the JARVIS desktop parser (its own token-gated workflow
surface) and any stored plan/skill that would emit `UIA_DISCOVER`. **No requirement row
changed status**; Group 1 remains **NOT CLOSED**.

## 2026-11-29 (later pass) — JARVIS discovery: parser, renderer, stored plan

**Context.** The previous pass closed the control-type mapping and the agentcore producer
but named the JARVIS desktop parser and stored plans as not integrated. This pass
integrates them without a second discovery engine.

**Design decisions.**
- One reader, two producers: the JARVIS parser delegates to
  `intelligence/control_target.parse_control_request`; the only JARVIS-specific rules are
  "never claim a search phrasal" and "require a selector".
- The step is typed: `DesktopStep(kind="discover", control=ControlRequest)` carries the
  request, so `describe()`/`plan()` stay the single place a step kind is added.
- Original-case fragments travel beside the lowered ones, so a control name keeps its
  case while chain splitting stays byte-compatible with the existing parser.
- The window is never the plan's: `plan_uia_discover` stores criteria only;
  `execute_workflow` strips identity keys (`_plan_scoped_action`);
  `_discovery_scope` observes the focused window and records `binding_source`. A missing
  observation refuses instead of scanning "the desktop".
- `execute_action` keeps a containment failure's `dispatch_record` as its output, so the
  panel can show `ambiguous`/`no_match` as typed outcomes rather than only an error line.
- The renderer gets a dedicated discovery card and result; it never reuses the executed
  action success wording.

**Tests.** `tests/test_df6_jarvis_discovery.py` (27 tests, 12 subtests) covers recognition,
preservation, action boundaries, unrelated commands, plan shape, JSON round trip, plan
file → approval store → execution, identity stripping, no-window refusal, unique/ambiguous/
no-match, no pattern call, gateway restoration, a denied follow-up action, and the renderer
source contract. Targeted 185 passed / 192 subtests; 16-suite regression 598 passed / 417
subtests, exit 0.

**Live.** `tmp/campaign1/verify_jarvis_discovery_live.py`: 16/16 PASS against
`NovaUiaProbe` with the real COM backend; probe counters `0/0/0`; ambiguity refused with
no chosen element; `no_match` for a nonexistent id; a follow-up `UIA_TOGGLE` DENIED.
Evidence: `docs/evidence/df6_jarvis_discovery_20261129T211705/`.

**Static.** mypy clean in both views (557 files); ruff no new findings in
`controller.py` (60 vs 61 at HEAD); `control_target.py` and the new test file clean; API
reference in sync.

**Status.** DF-6 C6 PASS; DF-6 overall PARTIAL; Phase 29/30/31 PARTIAL; Group 1 NOT
CLOSED, 78/8/4 of 90. No commit, push, deploy, reset, stash or revert.

---

## 2026-11-29 — DF-6 JARVIS discovery: browser verification

**Scope.** Verification only: drive the real JARVIS panel through plan → approval →
execution → typed discovery result. No production code, route, approval rule or UIA
transport changed; the only fixture change is an `-OmitInclude` switch on the
disposable probe.

**Harness.** `tmp/campaign1/jarvis_browser_app.py` serves the real app on
`127.0.0.1:8001` with `data_dir` redirected into `tmp/` and auth enabled so the page
used the loopback session cookie. `tmp/campaign1/foreground.ps1` /
`activate_window.ps1` prove which OS window is focused before each execution;
`tmp/campaign1/verify_browser_scenario_d.py` runs the token checks over real HTTP.

Date: 2026-11-29 (later pass, same working tree; nothing committed or pushed).

Environment: the real app served on `127.0.0.1:8001` through
`tmp/campaign1/jarvis_browser_app.py` (system Python 3.13, comtypes 1.4.8, `data_dir`
redirected into `tmp/`, auth enabled so the page unlocked itself with the short-lived
loopback session cookie). The browser was the Freebuff Local Chromium panel. No
production module, route, approval rule or UIA transport was modified for this pass;
the only fixture change is an `-OmitInclude` switch on the disposable
`tmp/group1/uia_probe_app.ps1`.

| Scenario | Request sent from the panel | What the browser showed |
| --- | --- | --- |
| A unique match | `Find the Include subfolders checkbox in the Export dialog.` | "Control Discovery — inspection only" card (Name / Control type / Dialog context / No input) → Approve And Run → `Discovery Result` with **Unique Match**, "Resolved 'Include subfolders' (CheckBox). Nothing was activated.", `1 matching control(s); 9 inspected`, chosen `chkInclude` / 50002, `binding_source: observed_foreground`, `bound_identity [3212740, 20796]`, `keyboard_events 0` |
| B no match | the same sentence, against the probe variant with `chkInclude` absent | inspection card → **No Match**, "No control in the bound window matches the description.", `0 matching control(s); 8 inspected`, `candidates: []`, `chosen: null`, no first-match fallback |
| C ambiguous | `find automation id btnDuplicate` (two controls share the id) | **Ambiguous**, "2 controls match equally well ('Duplicate A', 'Duplicate B'); a caller must choose one. Nothing was selected.", both candidates listed, `chosen: null` |
| D approval/security | live HTTP against the same server, loopback session cookie | 11/11: replay 403, token bound to its command 403 (the other command never ran), still valid for its own command 200, missing token 403, unknown token 403, plan carries no window identity |

In every scenario the executed result card said "Read-only: no keyboard, mouse or pattern
action was performed", never "Action completed successfully", and both probes' own
counters stayed `0 keys / 0 mouse / 0 clicks` with zero `keydown`/`mousedown`/`apply`
rows — the transport ledger is empty.

Screenshots: `A1_unique_plan_card_comtypes.png`, `A2_unique_match_result.png`,
`B1_no_match_full.png`, `C1_ambiguous_result_top.png`, `E1_narrow_viewport.png`.
Structured evidence: `browser_evidence.json`, `scenario_d_approval_security.json`,
`probe_state_default.jsonl`, `probe_state_without_include.jsonl`, `MANIFEST.sha256`.

Console: a fresh page load produced **zero** console messages; the only console noise in
the session was `ERR_CONNECTION_REFUSED`/`ERR_CONNECTION_RESET` bursts while the server was
being restarted mid-run plus one 401 from a pre-restart session cookie. Layout: no
horizontal overflow at 1500x1150 or at 760x935 (narrow panel width 512, result width 420);
the command input keeps its `JARVIS command input` aria-label at both sizes.

**Findings (recorded, not changed — they are outside a verification pass):**

1. The approval banner reads "Approved & Executed / All planned actions completed." even
   when the only action failed (B and C), while the summary line above it correctly says
   "Executed 0/1 action(s) successfully." The typed discovery outcome is correct; the two
   sentences contradict each other.
2. After the out-of-band HTTP execution in scenario D, the companion still showed
   "WORKING / Running action 1/1: Locate btnDuplicate" because those SSE progress events
   belonged to a run the page did not start.
3. `.venv/Scripts/python.exe` has no `comtypes`, so a server started from the project venv
   reports `outcome: unavailable` (honestly, with zero reads) instead of discovering. The
   browser pass therefore ran on the system interpreter; no package was installed.

Tests for this pass: targeted DF-6 + desktop + JARVIS + web platform
**258 passed / 872 subtests** in the venv, with one environment-only failure
(`test_the_table_matches_the_installed_typelib`, which needs `comtypes`; it passes 18/18
under the system interpreter). Consolidated regression across nine suites (DF-6 dispatch
ledger, JARVIS discovery, UIA control types, UIA discovery, UIA producer, desktop, JARVIS
vision fixes, web API, web platform): **391 passed / 995 subtests, 0 failed** in 342.96 s.

**Status.** DF-6 C6 PASS (browser-verified); DF-6 overall PARTIAL; Phase 29/30/31
PARTIAL; Group 1 NOT CLOSED (78/8/4 of 90). No commit, push, deploy, reset, stash or
revert.

---

## 2026-11-29 — DF-6 JARVIS discovery: browser verification

**Scope.** Verification only: drive the real JARVIS panel through plan → approval →
execution → typed discovery result. No production code, route, approval rule or UIA
transport changed; the only fixture change is an `-OmitInclude` switch on the
disposable probe.

**Harness.** `tmp/campaign1/jarvis_browser_app.py` serves the real app on
`127.0.0.1:8001` with `data_dir` redirected into `tmp/` and auth enabled so the page
used the loopback session cookie. `tmp/campaign1/foreground.ps1` /
`activate_window.ps1` prove which OS window is focused before each execution;
`tmp/campaign1/verify_browser_scenario_d.py` runs the token checks over real HTTP.

Date: 2026-11-29 (later pass, same working tree; nothing committed or pushed).

Environment: the real app served on `127.0.0.1:8001` through
`tmp/campaign1/jarvis_browser_app.py` (system Python 3.13, comtypes 1.4.8, `data_dir`
redirected into `tmp/`, auth enabled so the page unlocked itself with the short-lived
loopback session cookie). The browser was the Freebuff Local Chromium panel. No
production module, route, approval rule or UIA transport was modified for this pass;
the only fixture change is an `-OmitInclude` switch on the disposable
`tmp/group1/uia_probe_app.ps1`.

| Scenario | Request sent from the panel | What the browser showed |
| --- | --- | --- |
| A unique match | `Find the Include subfolders checkbox in the Export dialog.` | "Control Discovery — inspection only" card (Name / Control type / Dialog context / No input) → Approve And Run → `Discovery Result` with **Unique Match**, "Resolved 'Include subfolders' (CheckBox). Nothing was activated.", `1 matching control(s); 9 inspected`, chosen `chkInclude` / 50002, `binding_source: observed_foreground`, `bound_identity [3212740, 20796]`, `keyboard_events 0` |
| B no match | the same sentence, against the probe variant with `chkInclude` absent | inspection card → **No Match**, "No control in the bound window matches the description.", `0 matching control(s); 8 inspected`, `candidates: []`, `chosen: null`, no first-match fallback |
| C ambiguous | `find automation id btnDuplicate` (two controls share the id) | **Ambiguous**, "2 controls match equally well ('Duplicate A', 'Duplicate B'); a caller must choose one. Nothing was selected.", both candidates listed, `chosen: null` |
| D approval/security | live HTTP against the same server, loopback session cookie | 11/11: replay 403, token bound to its command 403 (the other command never ran), still valid for its own command 200, missing token 403, unknown token 403, plan carries no window identity |

In every scenario the executed result card said "Read-only: no keyboard, mouse or pattern
action was performed", never "Action completed successfully", and both probes' own
counters stayed `0 keys / 0 mouse / 0 clicks` with zero `keydown`/`mousedown`/`apply`
rows — the transport ledger is empty.

Screenshots: `A1_unique_plan_card_comtypes.png`, `A2_unique_match_result.png`,
`B1_no_match_full.png`, `C1_ambiguous_result_top.png`, `E1_narrow_viewport.png`.
Structured evidence: `browser_evidence.json`, `scenario_d_approval_security.json`,
`probe_state_default.jsonl`, `probe_state_without_include.jsonl`, `MANIFEST.sha256`.

Console: a fresh page load produced **zero** console messages; the only console noise in
the session was `ERR_CONNECTION_REFUSED`/`ERR_CONNECTION_RESET` bursts while the server was
being restarted mid-run plus one 401 from a pre-restart session cookie. Layout: no
horizontal overflow at 1500x1150 or at 760x935 (narrow panel width 512, result width 420);
the command input keeps its `JARVIS command input` aria-label at both sizes.

**Findings (recorded, not changed — they are outside a verification pass):**

1. The approval banner reads "Approved & Executed / All planned actions completed." even
   when the only action failed (B and C), while the summary line above it correctly says
   "Executed 0/1 action(s) successfully." The typed discovery outcome is correct; the two
   sentences contradict each other.
2. After the out-of-band HTTP execution in scenario D, the companion still showed
   "WORKING / Running action 1/1: Locate btnDuplicate" because those SSE progress events
   belonged to a run the page did not start.
3. `.venv/Scripts/python.exe` has no `comtypes`, so a server started from the project venv
   reports `outcome: unavailable` (honestly, with zero reads) instead of discovering. The
   browser pass therefore ran on the system interpreter; no package was installed.

Tests for this pass: targeted DF-6 + desktop + JARVIS + web platform
**258 passed / 872 subtests** in the venv, with one environment-only failure
(`test_the_table_matches_the_installed_typelib`, which needs `comtypes`; it passes 18/18
under the system interpreter). Consolidated regression across nine suites (DF-6 dispatch
ledger, JARVIS discovery, UIA control types, UIA discovery, UIA producer, desktop, JARVIS
vision fixes, web API, web platform): **391 passed / 995 subtests, 0 failed** in 342.96 s.

**Status.** DF-6 C6 PASS (browser-verified); DF-6 overall PARTIAL; Phase 29/30/31
PARTIAL; Group 1 NOT CLOSED (78/8/4 of 90). No commit, push, deploy, reset, stash or
revert.

## 2026-11-29 — Explore reliability audit and remediation

Traced the production `ExploreService` path and reproduced the reported
Bangladesh–Pakistan query. The deterministic headline planner reduced the story
to `bangladesh pakistan`, and `is_relevant()` accepted any page naming either
country; all trade, cricket and East Pakistan candidates scored 3.0. Evidence
ranking had no event-relation gate.

Changed `explore/query.py` to preserve event words in search planning, reject
entity-only pages for event/headline/question queries, and keep leading common
nouns out of entity detection. Added sentence-level event filtering in
`evidence.py`, numbered claim citations in `synthesizer.py`, an honest
no-evidence fallback in `explainer.py`, source provenance fields and
source classification in `models.py` / `source_helpers.py`, and confidence that
requires actual page reads. The UI rail now shows source class/date where
present.

Added `tests/fixtures/explore_benchmark.json` (61 manually labelled cases) and
`scripts/explore_benchmark.py` (offline deterministic runner with `--baseline`).
Before/after: precision@3 0.681 → 0.831, irrelevant-result rate 0.260 → 0.000,
misleading-answer cases 18 → 0, abstention 0/2 → 2/2; recall 0.881 → 0.831 and
expected-answer terms 0.827 → 0.755 as the deliberate cost of rejecting padding.
Exact live query returned six trade sources, no cricket/history, two trade
videos, 3/6 pages read and 4.7–8.5 s runtime.

Focused regression: 158 passed / 89 subtests; API reference sync 6 passed / 666
subtests. No commit, push, deploy, reset, stash or revert; unrelated dirty files
preserved. Full evidence and remaining
PARTIAL limitations are in
`docs/EXPLORE_RELIABILITY_AUDIT_AND_REMEDIATION_REPORT.md`.

### 2026-11-30 - DF-6 truthfulness remediation (defects A and B)

Two defects surfaced by the DF-6 browser verification are fixed at their cause,
without touching the verified discovery transport, approval security or window
binding.

- Defect A: the banner said "Approved & Executed / All planned actions completed"
  whenever the approval token had been consumed, while the summary counted real
  results - a refused discovery read as a completed run. `render-panels.js` now
  derives one `executionStatus` from `execution_results` and both the summary line
  and the banner read it; discovery is worded as an inspection that activated
  nothing, and failures/refusals get `.approval-banner.failed`.
- Defect B: the activity channel is app-wide, so another client's frame set the
  companion to WORKING and nothing could ever clear it. `onActivityEvent` now
  requires a run slot this page owns; a run's slot closes when its response
  arrives, and finished ids are remembered so a late frame cannot revive the run or
  be adopted by another one. The JARVIS execute flow now sends its correlation id
  and the activity adapter keys the local activity by it; an app-wide idle view
  clears a working face.
- Tests: `ExecutionStatusBannerDomTests`, `ActivityEventScopingDomTests`,
  `CompanionFaceIdleDomTests` in `tests/test_web_platform.py` (all drive the real
  static JS through the shared DOM shim). 133 passed / 777 subtests across the web
  platform, companion, isometric and live browser token-reuse e2e files.
- Evidence: `docs/evidence/df6_truthfulness_20261129/` (README, scenario JSON,
  screenshots, test log). One item remains open and is recorded there: after a
  refused discovery the companion face can settle on "Waiting for approval" while
  the panel correctly shows the refusal.

### 2026-12-01 - Group 1 closure pass: face state, token routing, type gate

- **Companion kept "Waiting for approval" after a refused discovery.** A plan's
  activity is non-terminal by design, and the supersede loop scanned `localRuns`, whose
  entry is deleted when a run reports its result - so the plan could never be
  superseded, and a `waiting` activity (unlike a terminal one) never fades, so it
  outlived the newer result and won the view. `runStart` now supersedes a non-terminal
  local activity of its own family by scanning the activities; `family` rides each local
  activity. A gate still stands when nothing supersedes it.
- **`/command/execute` dropped an approved desktop plan.** It dispatched by brain intent
  before consulting the token and could answer `not_an_action` (200) for a command that
  `/desktop/plan` had planned and tokened (`find automation id btnApply`): the inline
  Approve And Run button posts that route, so a valid approval was silently discarded.
  `_approval_family` validates a pending token without consuming it and `execute_command`
  dispatches on the plan's own family first; an unusable token now reports its 403
  reason instead of being re-routed. `/desktop/execute` was never affected.
- **Strict mypy failed** on `explore/synthesizer.py` (`join_sentences_with`'s untyped
  `transform`); annotated with `Callable[[Sentence], str]`. Both CI views clean.
- Verification: 432 passed / 57 subtests (Phases 27-31, desktop, DF-6 ledger); 304
  passed / 957 subtests (web platform, web API, API, application, LIM-2, route
  contract, companion, isometric, live browser token reuse); D12 targeting 28 passed;
  full suite in `docs/evidence/group1_closure_20261201/full_suite.txt`. Browser: face
  `success` -> `idle` with zero open activities after a refused run.
- One transient recorded, not "fixed": a focus-visible test failed once because
  `styles.css` was being edited by another session during the run (mtime inside the run,
  duplicate `.nova-float-close:focus-visible` rule); it passes alone, file-level and in
  the rerun.

### Same pass - two more software findings (2026-12-01)

Running the full suite (rather than only the Group 1 files) surfaced two more defects,
both fixed:

* `tests/test_event_correlation.py` still called `releaseActivitySlot`, deleted when the
  DF-6 remediation replaced it with `finishActivitySlot` + the finished-run set, so the
  Node driver threw before asserting anything. The driver now uses the current API; the
  assertions are unchanged and additionally cover "a finished run's own late frames are
  dropped".
* Three focus-ring contract failures: `:focus-visible` sat inside the
  `.nova-float-close:hover` selector group without declaring an outline; a
  `.companion-face:focus-visible` rule existed for a class no markup carries (and the
  same dead class suppressed `outline`); and classless interactive elements (bare
  inputs, a `<summary>`) had no ring in a keyboard walk. Fixed by splitting the hover
  group, adding one element-level `input/select/textarea/summary:focus-visible` fallback
  (class rules stay more specific), and removing the dead companion rule and its
  `outline: none` with a comment to restore both with the markup.

## Group 1 — final remediation and acceptance closure (uncommitted work tree, 2026-12-04)

Ran the full remediation brief on the same working tree (`main @ f62b8e2`, nothing
committed, pushed or deployed) and closed every software item that was still open.

**Two test-environment failures, fixed at the cause.** `tests/test_telemetry.py` was
timing out because `application.status()` ran `adb devices` on every call and
`/system/telemetry` builds a status per poll; `AdbPhoneRunner` now caches the device
list for `DEVICE_CACHE_SECONDS` (2 s) and `connect()` — the pairing button — always
clears it and probes once, so pairing still sees a newly attached phone immediately.
`tests/test_df6_uia_control_types.py` needed `comtypes`, which `.venv` did not have;
`comtypes>=1.4; sys_platform == 'win32'` is now declared in the `dev` extra and
installed. That install surfaced a defect no simulated suite could see: comtypes 1.5.0
moved `GUID` from `comtypes.client` to the package root, so the live app answered every
discovery with `outcome: unavailable`. `desktop/uia.py` accepts either location and
`test_connect_accepts_either_guid_location` pins both layouts; after the fix the real
transport is available and returns evidence-backed refusals again.

**Three AUTOMATIC autonomy policies, implemented inside the existing subsystems**
(no new package): schedule adaptation in `automation/engine.py` (+ `schedule_history`
and the `automation.schedule_adapted` event), live agent pipelines as a `PipelineExecutor`
seam in `operations/service.py` wired through `application._run_operation_pipeline`, and
skill curation (`autonomy_review`/`restore_autonomy_action`) in `skills/service.py`.
Each records its action, is reversible, is bounded by explicit thresholds, and cannot
bypass an approval or a permission layer. 17 new tests; 155 passed across the owning
suites.

**One controlled full-suite run** over a frozen 734-path manifest, 14 file groups, one
pytest process each: 6,922 passed, 0 failed, 0 skipped, 4,750 subtests, 14/14 groups
exit 0 (3,458 s). Counts reconcile exactly with the 6,922-test collection (the JUnit
XML's 11,672 testcases are 6,922 tests + 4,750 subtests). The machine went offline
twice mid-run; `tmp/fullsuite2/run_rest.sh` resumed from the interrupted group, and the
evidence records which groups re-ran. The other session's edits to `companion-avatar.js`
and `styles.css` fell inside the run window, so the CSS/companion-sensitive files were
re-tested on the final tree with static hashes captured before and after (268 passed,
859 subtests, hashes identical).

**Live verification** on `127.0.0.1:8003`: the plan gated (`waiting_for_approval`), the
approved discovery executed with live progress, the result was a truthful refusal
("nothing was activated"), the companion settled to `idle` with zero open activities,
and a replayed approval token was refused 403. Ambiguous discovery and a successful
match remain test-only for this pass (no live window exposed the control); screenshots
were unavailable because the tab is not foreground, so the DOM readouts are the record.

**Verdict: GROUP 1 — NOT CLOSED / OPERATOR ACTION REQUIRED**, 81 PASS / 5 PARTIAL /
4 BLOCKED / 0 FAIL of 90. The nine open rows need a second display, a resolution/DPI
change, a sleep cycle, an hour-scale soak, an authorized OS reboot, an isolated logon
session or an authorized editor workflow.

Evidence: `docs/evidence/group1_final_20261204/`; report §16 of
`docs/GROUP_1_FINAL_CLOSURE_REPORT.md`.


## Stationary NOVA premium holographic redesign (uncommitted work tree, 2026-12-05)

Redesigned only the original stationary NOVA in the bottom-left sidebar and the same character's workspace portrait. The roaming Nova and NovaMarket were left untouched.

- Replaced the simple oval outline with a layered SVG android bust: sculpted jaw and cheek shading, deep-cyan ring irises with glints, brows, nose, lips, ears, circlet/crest, faceplate seams, cheek circuits, a fine dot mesh, layered shoulder armour and a glowing chest core. The card now uses dark-glass gradients, a masked gradient rim, a slow sheen, refined typography and glass controls.
- Kept all five controls and their behavior: Talk to Nova, Workspace, Motion, Speak and Avatar. API-key entry, Refresh, status text, the panel and the `data-cp` expression hooks are intact.
- Added CSS-only ambient motion (breathing, scan, aura, filament sway, core glow, particles, sheen). Listening uses cyan, thinking/analyzing/planning violet with a faster scan, speaking cyan, success teal and error pink. Motion OFF pauses the ambient animations; `prefers-reduced-motion` computes every ambient animation name to `none`.
- Updated stationary eye/mouth geometry and the Avatar-Lab import expectation in `tests/test_extra1_companion.py`.

Verification: `node --check` and `compileall` pass; clicking Refresh completed and set `Ready | 21 modules` with no API key entered; `tests/test_extra1_companion.py` is 35 passed / 7 subtests; targeted web API and platform static suites pass; the real-Chromium five-control/motion/keyboard/reduced-motion/responsive audit reports `CONTROLS_PASS:true` at 1440, 1180, 390 and 320 px. `tests/test_extra1_avatar_lab.py` remains 23 passed / 1 failed because of the pre-existing stale roaming assertion `if (state.reducedMotion) state.prefs.autoExplore = false;`; the roaming bridge was not edited.

Evidence: `docs/evidence/stationary-nova-premium-2026-12-05/`; report: `docs/STATIONARY_NOVA_FACE_RESTORATION_2026-12-05.md`.

## Stationary NOVA energy-core replacement (uncommitted work tree, 2026-12-05)

Superseded the stationary android face with the approved abstract energy-core direction. Only the bottom-left NOVA card and its same-character workspace portrait were edited; the roaming NOVA, Bible Strong avatar runtime/files, NovaMarket, Explore workspace and sidebar navigation were not touched.

- Replaced both stationary SVGs with one namespaced template (`nc*` card, `np*` panel): a clipped cyan/blue/violet sphere, three tilted orbital planes, a front band, outer shell and beam paths, corona, plasma filaments, scanline, particles and a glowing projection platform. The card keeps its NOVA wordmark, status, `Autonomous operator · NovaControl` label, live detail and all five controls; the API-key field and Refresh remain in the sidebar footer. No canvas, WebGL, bitmap character or new dependency.
- `companion.js` no longer paints eyes, mouth, blinks or expressions. It keeps the existing state machine and event wiring, and `companionPaint()` now only applies the imported avatar palette through `--core-primary`/`--core-secondary`. Idle/listening/thinking/speaking/executing/success/error drive CSS lighting; Motion OFF pauses every ambient layer (including the added shell and beams), and reduced motion computes every ambient animation to `none`.
- Updated `tests/test_extra1_companion.py` for the core; 36 passed / 16 subtests. One stationary static expectation in `tests/test_extra1_avatar_lab.py` was updated; that suite remains 23 passed / 1 failed / 62 subtests because of the pre-existing stale roaming assertion `if (state.reducedMotion) state.prefs.autoExplore = false;` in the untouched roaming bridge.
- Real-Chromium audit: `CONTROLS_PASS:true` at 1440, 1180, 390 and 320 px (Talk, Workspace, Motion click + Enter, Speak stub, Avatar picker, API-key field, Refresh); no horizontal overflow, no clipped core, all controls inside the card. `refresh-check.json` reports `REFRESH_PASS:true` with an empty key and Ready status.
- Performance sample: 26 animated nodes / 132 DOM nodes / no canvas; whole-page TaskDuration was 2,078 ms with motion on and 433 ms paused over separate 5 s idle windows. This is not a core-only benchmark; the page's own polling and SSE activity also vary.
- `compileall` and `node --check` pass; both SVGs parse and have no duplicate IDs; final served stamp `UI v6b108e7d`.

Evidence: `docs/evidence/stationary-nova-energy-core-2026-12-05/`; report: `docs/STATIONARY_NOVA_ENERGY_CORE_2026-12-05.md`. The earlier face report is retained with a superseded banner.

## Stationary NOVA obsidian sentinel (uncommitted work tree, 2026-12-05)

Replaced the stationary energy core with an original non-human obsidian sentinel. Only the bottom-left NOVA card and the same character's workspace portrait were edited; the roaming NOVA, its avatar runtime/files, Bible Strong vendor runtime, NovaMarket, Explore workspace and navigation were not touched.

- Both stationary SVGs are generated from `tmp/build_nova_sentinel.py` with separate `nc*`/`np*` namespaces: a faceted vertical shard body, split-wing shell planes, five floating crown shards, one narrow faceted optical aperture (no round eyeball), two gyroscopic rings, three energy veins, drift particles and a holographic plinth. The first pass read as a helmet; the aperture was narrowed, face-like crest/collar removed and rear shell/specular layers added.
- The card keeps its NOVA wordmark, state badge, `Autonomous operator · NovaControl` label, live detail and all five controls; the API-key field and Refresh remain in the sidebar footer. No canvas, WebGL, bitmap character, animation library or new dependency was added.
- `companion.js` gained the `sleeping` state/transitions, a state-aware core `aria-label` and Enter/Space activation on the core. Sleep is reachable through `window.NovaCompanion.setState("sleeping")`; no automatic idle timer was invented because the application has no natural sleeping event.
- State lighting: idle `#7df9ff/#8b5cf6`, listening and speaking cyan, thinking violet, executing ice blue, success teal, error pink, sleeping dim slate. Motion OFF pauses 17 tested ambient layers; reduced motion computes 31 tested layers to `animation-name: none`.
- Real-Chromium audit: `SENTINEL_AUDIT_PASS:true` at 1440, 1180, 390 and 320 px; five controls visible and inside the card, no horizontal overflow, core inside its stage, panel portrait inside its hero, gyro/optic transforms changing over 700 ms, all paused layers paused, all reduced-motion layers `none`.
- `tests/test_extra1_companion.py` is 36 passed / 18 subtests. `tests/test_extra1_avatar_lab.py` is 23 passed / 1 failed / 62 subtests; the failure is the pre-existing stale roaming assertion `if (state.reducedMotion) state.prefs.autoExplore = false;`, and the roaming bridge was not edited. `node --check` and `compileall` pass; both SVGs parse with no duplicate IDs.

Evidence: `docs/evidence/stationary-nova-sentinel-2026-12-05/`; report: `docs/STATIONARY_NOVA_OBSIDIAN_SENTINEL_2026-12-05.md`. Final audit stamp: `UI v153b7ffa`.

## Stationary NOVA functional completion — sleep/wake, Speak and the Avatar Lab test (uncommitted work tree, 2026-12-06)

Closed the functional gaps left by the obsidian-sentinel pass without touching the accepted appearance, the five controls, the roaming companion, NovaMarket, Explore or navigation.

- `companion.js`: the stationary NOVA now sleeps and wakes from the real tab lifecycle (`visibilitychange`, reconciled by `pageshow` and window `focus`) instead of waiting for a manual `setState("sleeping")`. Sleep is refused while a local run is in flight, in any working state, while listening/speaking, or at an approval gate; duplicate hidden events are ignored; any real state event clears the sleep; waking restores the state she slept from, and a page opened in a background tab sleeps from its first visibility read. `sleeping` joined the transitions of `success`, `uncertainty`, `error` and `cancelled`. No timer was added.
- `voice.js`: `speakLast()` now handles `utterance.onerror` and runs a 1.6 s start watchdog, so a browser that reports a voice and never begins playback reports `Speech did not start` with a notice instead of failing silently. Audible output was not confirmed and is not claimed.
- `tests/test_extra1_avatar_lab.py`: the one failing assertion required a literal in the roaming bridge that was deliberately replaced by the `exploreAllowed()` reduced-motion gate; the test now asserts that gate and that the stored preference is not overwritten. The roaming bridge itself was not edited.
- Tests: `test_extra1_companion.py` 38 passed / 18 subtests, `test_extra1_avatar_lab.py` 24 passed / 62 subtests, `node --check` on both modules, `compileall` clean. Live sweep at 1440/1180/390/320 px: five controls inside the card, no overflow, no duplicate SVG ids, no console errors. Served stamp at verification: `UI v05bbf9b6`.
- Sleep/wake was verified on the served page by dispatching the real `visibilitychange` event (the automation browser keeps tabs permanently hidden and never delivers a genuine transition). Motion OFF stayed paused through sleep and wake.

Report section: `docs/STATIONARY_NOVA_OBSIDIAN_SENTINEL_2026-12-05.md` §10.

## Stationary NOVA real-device acceptance (uncommitted work tree, 2026-12-06)

- Genuine tab-switch verification (second real tab opened/closed, no simulated events): sleeping on hide and waking on return work on the real browser; a held `error` restored exactly, a `success` correctly settled to idle once its 4.2 s dwell expired, and `executing`/`listening`/`speaking`/`waiting_for_approval` were never interrupted. Motion OFF stayed paused throughout. Item closed as PASS.
- Speak: a real `/ask` answer was spoken by the real Web Speech engine (`start` 941 ms, nine boundary events to character 25, `end` 3,702 ms, `success → speaking → idle`). Because callbacks alone are not proof of output, the default Windows render endpoint's peak meter was sampled every 100 ms: 50/100 samples above threshold and peak 0.999924 while speaking, versus 0/100 and 0.000000 in a silent control window, on the active `Speakers` endpoint at 40 % volume, unmuted. The operator then confirmed hearing the audio, so the item is PASS and functional acceptance is closed.
- Defect found and fixed: `voice.js` left a stale `Speech did not start` notice on screen while a later utterance spoke. Notices are now cleared when an utterance is issued and again on `onstart` (`clearVoiceNotice()`); re-verified live.
- Probes used: `tmp/audio-default-device.ps1`, `tmp/audio-peak-sampler.ps1`, `tmp/audio-endpoint-probe.ps1`. Evidence: `docs/evidence/stationary-nova-sentinel-2026-12-05/device-acceptance-2026-12-06.md`.

## Explore quality remediation — Phase 2 (uncommitted work tree, 2026-12-07)

Addressed the quality defects reproduced by the 36-query acceptance campaign without
changing the 5 s deadline, provider cooldowns, unrelated modules, NovaMarket or the
original campaign evidence.

- Wikipedia: `generator=search` + `prop=extracts|info` returns the lead and canonical URL
  in one request; admission validates title and lead against subject anchors, rejects
  related-links/slang/biography contamination and malformed `+` URLs, and uses a compact
  question query (`rag fine-tuning`) while judging admission against the full question.
- Query: possessive/generic-subject handling, acronym expansion, named-subject guard on
  the clause clipper (`what caused the fall of the Roman Empire` no longer becomes `what
  caused fall`), comparison-aware subject checks.
- Evidence/synthesis: intent-aware scoring, biography/history and cause filters, acronym
  homonym filter, 0.70 lead floor, mechanism-led how-answers, self-contained/heading
  rejection, pronunciation/etymology and bot-check cleanup, schedule-date preferred leads.
- New `coverage.py`: comparison sides, advantages/disadvantages, dimensions and
  independent sub-questions; missing components make the answer partial. New
  `temporal.py`: UTC windows for last 24 h/7 d/30 d/12 months, upcoming/next 3 months and
  explicit years; publication-date filtering, schedule evidence, tentative/confirmed
  distinction and diagnostics in `verification`.
- Service: temporal filter before and after page reads with deduplicated notes; Wikipedia
  subject defence/downweight for current events; fixed candidate pool truncation; bounded
  fallback budget.
- Tests: `tests/test_explore_quality_phase2.py` (47) plus page-reader bot-check regression.
  Full Explore-focused run **252 passed / 154 subtests**, mypy clean (17 files). Live run:
  max 2.674 s, all `deadline_met`; final batch quality was PARTIAL because free providers
  throttled this IP (documented separately). Report and traces:
  `docs/EXPLORE_QUALITY_REMEDIATION_PHASE2_2026-12-07.md`,
  `tmp/explore_quality_remediation_phase2/`.

## Explore provider recovery and live acceptance — Phase 3 (uncommitted work tree, 2026-12-08)

Recovered provider capacity without bypassing any restriction, then ran one bounded
cold eight-category campaign (12 s spacing, real providers/pages, 5 s deadline).
DuckDuckGo returned six results across six domains in 0.9 s; Wikipedia answered;
Google HTML returned zero; Bing returned navigation/chrome results that the service
correctly rejected; Google News RSS returned aggregator links and later 429s.

- Provider race: priority grace raised **0.6 → 1.6 s** (below the 1.8 s provider
timeout). A fast RSS set had cancelled DuckDuckGo's six Python/Java pages, leaving
zero sources; after the change the same question returned six domains and full
coverage.
- Temporal: schedule evidence now extracts the parenthetical event clause around
the in-window date and rejects clauses that still contain past/out-of-window dates.
The conference answer now cites Qatar (Jan/Feb 2027) and Cybertech (25 Jan 2027)
only, not Lisbon/Vancouver/Rio.
- Coverage: “learning difficulty” is covered by learning curve/ease/tricky
phrasing, fixing the live Python/Java false negative.
- Synthesis cleanup: contrast/dangling lead removal, SEO meta-description and
“this report/edition” filtering, orphaned pronunciation punctuation and repeated
terminal punctuation normalization.
- Final campaign: **3 GOOD, 2 GOOD WITH LIMITATION, 2 PARTIAL, 1 HONEST
ABSTENTION**; all eight `deadline_met`, max **4.936 s**. Checks: **258 passed /
154 subtests**, mypy clean (17 files). Remaining defects: CRISPR did not recover
the guide-RNA/Cas9 mechanism and carries two Google News redirects; recent-news
answered from one undated July page instead of abstaining. Verdict: **PARTIAL**.
- Report/traces: `docs/EXPLORE_PHASE3_PROVIDER_RECOVERY_AND_LIVE_ACCEPTANCE_2026-12-08.md`,
  `tmp/explore_phase3_provider_recovery/`. No commit, push, deploy or 36-query run.

## Explore Phase 4 — answer quality and evidence integrity (uncommitted work tree, 2026-12-08)

Closed the Phase 3 live answer defects and re-ran the exact eight Phase 3
questions. Each selected trace is cold in its own fresh process; provider-thin
rows were rechecked on fresh ports rather than filled from cache.

- Coverage/synthesis: CRISPR how-questions get a mechanism rubric (guide RNA
targeting, Cas9 cutting, repair after the cut) and a component-first lead.
Comparison leads promote a current dated sentence only when it names a compared
subject; unrelated current-year sentences are dropped, historical targets get a
period note. Hatnotes, licence boilerplate, publisher tails and page chrome are
removed.
- Temporal/service: undated sources are rejected after page reading (pre-read
`allow_undated` only lets a page supply a date); unresolved `news.google.com`
redirects are rejected; schedule extraction handles multiple events and labels
confirmed vs tentative.
- Final cold table: **3 GOOD, 3 GOOD WITH LIMITATION, 2 HONEST ABSTENTION, 0
PARTIAL**; all `deadline_met`, selected max **4.508 s**. CRISPR has all three
mechanism components and no redirect/licence citations; recent news abstains
instead of using an undated page; India now leads with 2025 figures and labels
the 2020 target; the conference answer labels its one in-window event tentative.
- Checks: **75** focused tests; **280 passed / 154 subtests** in the established
Explore-focused set; mypy clean (17 files); `git diff --check` clean. No full
repository suite, provider recovery, paid API or LLM claimed. Residual limits:
DuckDuckGo intermittent/SSL, Bing site chrome, Google empty, News redirects,
India's current figures are total passenger vehicles rather than EV-only, and
one future event. Shared-process diagnostic latency outliers are reported in the
Phase 4 report rather than hidden.
- Report/traces: `docs/EXPLORE_PHASE4_ANSWER_QUALITY_AND_EVIDENCE_INTEGRITY_2026-12-08.md`,
  `tmp/explore_phase4_answer_quality/`. No commit, push, deploy or NovaMarket
  change.

## Explore Independent Holdout (uncommitted work tree, 2026-12-08)

Ran 12 new questions cold (fresh uvicorn per query, ports 8051–8062, empty
cache, real providers/page reads, 12 s spacing). The baseline exposed and the
work tree repaired: whole-question search focus, historical-range precedence
over "future projections", after-date scope and dated-sentence filtering,
multi-part component extraction, "Compare X with Y" frames, premise grounding,
chrome/period-note cleanup, and a 24,000-char page-text cap. Q12 no longer
fabricates an NSF/UNESCO answer; it rejects unrelated candidates and abstains.
Q10 now leads with the 2 August 2027 next-eclipse sentence. Added 18 regressions
in `tests/test_explore_holdout_regressions.py`.

- Selected cold table: 3.053–4.622 s, 12/12 `deadline_met`, 2 good with
  limitation, 7 partial, 3 honest abstentions, 0 fabricated answers. Q05 still
  misses independently verifiable Kourou launch dates; Q10's path/regions are
  incomplete; Q03/Q10 coverage diagnostics are miscalibrated.
- Shared-process pass: 11/12 deadline; **Q10 5.287 s false** (retrieval 2.217 s,
  synthesis 1.426 s). Not hidden or replaced with the isolated result.
- Checks: **242 passed / 98 subtests**, mypy clean (17 files). No commit, push,
  deploy, migration or NovaMarket change.
- Report/evidence: `docs/EXPLORE_INDEPENDENT_HOLDOUT_ACCEPTANCE_2026-12-08.md`,
  `tmp/explore_independent_holdout_2026-12-08/`. Verdict: **PARTIAL**.

## Explore holdout defect closure (uncommitted work tree, 2026-12-08)

Closed the four named Explore holdout defects. Q05 reads Launch Library 2 as one ordinary source and separates confirmed from tentative rows. Q10 reads the NASA decade catalogue, path page, timeanddate regions, and glossary, with the Wikipedia API as fallback; `filter_sentences_after` now drops 2026/2028/2030/2035 contamination and undated path sentences from multi-event pages. Coverage splits imperative deliverable lists into independent components, so Q03 reports 0.2 isolated / 0.6 with page reads and Q10 reports a true 1.0. Shared-process latency: 36/36 under 5.0 s, median 3.857–3.926 s, max 4.593 s. Focused checks: 169 passed, 35 subtests passed; mypy clean on 20 Explore files; `git diff --check` clean. Final verdict: **PARTIAL** because free search surfaces returned zero sources for 11 of 12 isolated questions during the final run. Record: `docs/EXPLORE_HOLDOUT_DEFECT_CLOSURE_2026-12-08.md`.

## Explore 40-question diverse holdout (uncommitted work tree, 2026-12-09)

Ran 40 new questions across 10 categories, one fresh process per question and one
shared process, with live providers and no replays. Fixed general defects found by
the campaign: month-window schedule handling, current-status classification,
explicit month-year filtering, abbreviation-safe sentence splitting, subject tails,
comparison sides, Roman-numeral identifiers, unresolved-news-redirect filtering,
Wikipedia fallback budget, contradiction token precomputation, a historical period
filter, and an annual-quantity coverage guard. Added 16 regressions in
`tests/test_explore_40q_regressions.py`.

Scorecard: **10 PASS, 27 PARTIAL, 2 ABSTAIN, 1 FAIL**. q14 still answers with
September 3.7% for a November 2025 question, so the campaign is **PARTIAL**.
Isolated median 3.977 s, max 5.560 s (q03 miss). Shared median 3.675 s, max
5.074 s (q39 miss); six shared requests had zero sources. Focused checks: **185
passed, 35 subtests passed**; mypy clean on 20 Explore files; `git diff --check`
clean. No commit, push, deploy, migration or NovaMarket change. Record:
`docs/EXPLORE_40_QUESTION_DIVERSE_HOLDOUT_ACCEPTANCE_2026-12-09.md`.

## Explore 40-question remediation (uncommitted work tree, 2026-12-12)

Added a BLS CPI adapter (requested month, prior-month comparison or the official
missing-data reason, food/energy/shelter changes), one-publisher period
selection, an annual-rate conflict filter, and a named-report-edition filter
that requires the title to identify the requested edition. Providers gained
Bing News RSS, click-URL decoding, shorter cooldowns and a 2.8 s timeout/2.0 s
grace; reference sources outrank news on non-current questions. q14 now leads
with 2.7% for November 2025 and states October 2025 was not published; q23
safely abstains because no page identifies the 2025 report. q03/q39 are under
5 s in isolated, shared and three fresh-process trials each. q13/q15/q16 have
sources in both modes. Isolated p50 3.933 s, p95 4.150 s, max 4.713 s, 0/40
over 5 s; shared p50 3.966 s, p95 4.598 s, max 5.220 s, 1/40 over 5 s (q32).
Independent grading of all 40 isolated answers: **2 PASS, 19 PARTIAL, 10 ABSTAIN,
9 FAIL**; zero sources 10/40 isolated and 6/40 shared. Cold boot also showed a
native Pydantic import crash/hang; retries succeeded. Checks: **122 passed, 2
subtests**; mypy clean on 21 Explore files. Verdict: **PARTIAL**, not closed.
No commit, push, deploy or NovaMarket change. Record:
`docs/EXPLORE_40_QUESTION_REMEDIATION_2026-12-12.md`.

## Explore Phase 2 final remediation (uncommitted work tree, 2026-12-15)

Added OpenAlex scholarly retrieval, bounded provider HTTP work, per-provider
timeouts, transient retries, diagnostics, query fixes for years/quoted
entities, evidence ranking fixes, claim-level verification with passages and
contradiction notes, and a shared Ollama miss cache that fixes the about 42 s
default cold start. Evaluator rubric: 10 criteria; baseline and after runs
compared in `tmp/explore_phase2_2026-12-15/evaluations/`. Cold starts 20/20
healthy, 20/20 clean, 9.7–15.0 s. Shared p50 3.926 s, p95 4.202 s, max 4.375 s,
0/40 over 5 s; isolated p50 4.053 s, max 4.299 s; fresh-process p50 3.995 s,
max 4.512 s. 0 invalid citations, 0 irrelevant-citation PASSes, 0
unsupported-claim PASSes. Answer quality: 2 PASS shared, 2 PASS isolated, 3 PASS
fresh-process; q25 wrong Wikipedia evidence, q29/q39/q24/q19/q03 incomplete,
provider abstentions q11/q23/q28. Focused checks: **372 passed, 39 subtests**;
mypy clean on 10 files; compileall and diff-check exit 0. Verdict: **PARTIAL**,
not closed. No commit, push, deploy or NovaMarket change. Record:
`docs/EXPLORE_PHASE2_FINAL_REMEDIATION_2026-12-15.md`.

## 2026-12-15 — Group 3 Package A

Added deterministic synthesis (`business/synthesis.py`), product autonomy tick
(`product/autonomy.py`, `ProductService`, `application.py`, `ProductAutonomySettings`).
Added 37 tests in `tests/test_group3_package_a_autonomy.py` (all pass). Fixed concurrent
double-count with per-product claims. Focused suite 145 passed; `test_web_api.py` 80 passed.
Isolated integration script 18/18 checks. Verdicts: 35.22 PARTIAL, 36.22 PARTIAL, integration PARTIAL, overall PARTIAL.
Open: Ollama test flake seen once (cause not proven); Package D subtest gap unresolved. No commit, push or deploy.

## Group 3 Package A closure pass (2026-12-15)

Verdict: PARTIAL, NOT CLOSED. Group 3 stays NOT PASS.

- Added sensitive-role gate in `ProductService.run_task` (browser, desktop_automation need a named, unexpired approval). Added `POST /product/projects/{product_id}/tasks/{task_id}/sensitive-approval` (667 routes; `docs/API.md` regenerated).
- Fixed stale `review_reason` after a task passes the gate.
- Synthesis bridge in `BusinessOpportunityService.research()`; metadata only.
- Isolated acceptance: `integration_acceptance.py` 20/20, exit 0. Focused 166 passed; web API 80 passed; Phase 35 58 passed; mypy, compileall, diff-check exit 0.
- Ollama: original failure kept; not reproduced in 5 isolated runs. Unresolved flake.
- Limits: no live discovery or external providers; no HTTP launcher route for product autonomy tick.
- Package D subtest gap (4,767 vs 4,769) remains unreconciled.
- Evidence: `tmp/group3_package_a_2026-12-15/`.

## Group 3 Package A final closure pass (2026-12-15)

Verdict: PARTIAL — NOT CLOSED. Group 3 stays NOT PASS.

- Scheduler: product autonomy tick stays internal (started in `NovaControlApplication.start()`, no HTTP route). Proven through the real ticker thread in `ProductAutonomyApplicationTests` (env tick 0.5 s). Fixed: the tick now parks a READY sensitive task only when the gate refuses it, writes `sensitive_task_refused` (actor `autonomy`, `authorized: false`) and persists; approved event carries `authorized: true`; `status()` adds `autonomy`; `render-product.js` renders `task.review_reason`.
- Synthesis: `ApplicationResearchIntegrationTests` (4 tests) prove the real Explore pipeline through the app with local providers and `OfflinePageReader` (draft, citations, metadata only, weak source refused, conflict flagged, no fabrication on provider failure).
- Authorization: tests 30–45 (expired, malformed, other role/task/product, restart does not extend validity, stale reason cleared, interrupted recovery, bounded retry) plus the HTTP tests.
- Checks: focused 6 files 177 passed, 667 subtests, exit 0; `test_web_api.py` 80 passed, 75 subtests, exit 0; isolated acceptance 27/27 checks, exit 0; mypy, compileall, `git diff --check`, API reference in sync; Ruff 0 on added lines, 164 pre-existing HEAD findings (the 3 in `test_phase36_product_api.py` unchanged).
- Ollama: UNRESOLVED. Original failure kept (`focused.log`); 10 loop runs (160 passed each) and 5 isolated runs (7 passed each) passed. No root cause, no assertion/timeout change.
- Package D: passed count reconciled (7,187); subtest gap 4,767 vs 4,769 stays OPEN. New evidence: the 2 added files have 0 `subTest` calls; no test file changed in the window; current count equals the Group 2 baseline.
- Remaining blockers: Ollama root cause; external/live discovery providers untested; no revoke route; Package D subtest gap.
- Evidence: `tmp/group3_package_a_2026-12-15/` (`focused_final.log`, `web_api_final.log`, `app_path_tests.log`, `integration_acceptance_run3.log`, `integration_acceptance.json`, `ruff_delta.log`). No commit, push, deploy or production change.
