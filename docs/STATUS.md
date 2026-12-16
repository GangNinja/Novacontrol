# Project Status

## Current status (2026-12-16)

- **API and docs:** `docs/API.md` is in sync at **667 routes**.
- **Latest full suite:** three non-overlapping batches over 193 files reported **7,187 passed, 4 skipped, 0 failed, 4,767 subtests** (7,191 collected). The 4,767 vs 4,769 subtest gap remains OPEN (finding 38.34). The later Group 3 Package A and Explore Phase 2 edits were checked with focused suites only: Package A **177 passed, 667 subtests**, web API **80 passed, 75 subtests**, Explore/provider/startup/LLM **372 passed, 39 subtests**; mypy clean on changed files.
- **Phase 39:** PASS WITH LIMITATIONS (49 `/portfolio*` routes, Portfolio workspace, advisory records only).
- **Group 3 (Phases 35–38):** **NOT PASS**. Package A (local source-grounded synthesis and internal READY-task scheduler) is **PARTIAL — NOT CLOSED**; open blockers are untested external/live discovery, unresolved Ollama test flake, no approval-revoke route, and the Package D subtest gap. Packages B/C are not started; live Explore (35.24) remains BLOCKED. Details at the bottom of this file (`Group 3 Package A final closure pass`, 2026-12-15) and in [GROUP3_PACKAGE_A_IMPLEMENTATION_AND_ACCEPTANCE_2026-12-15.md](GROUP3_PACKAGE_A_IMPLEMENTATION_AND_ACCEPTANCE_2026-12-15.md).
- **Group 2 (Phases 32–34):** **52 PASS / 0 PARTIAL / 1 BLOCKED**; 33.C cloud completion is blocked on external authorization.
- **Group 1 (Phases 27–31):** **NOT CLOSED**, **87 PASS / 2 PARTIAL / 1 BLOCKED of 90**. DF-6 is PARTIAL: UIA live-verified 23/23 checks, isolated session BLOCKED (`no_session_transport`), interactive keyboard injection BEST_EFFORT. Remaining rows: Phase 29 #16 (BLOCKED), #20 (PARTIAL, accepted), #29 (PARTIAL, derived).
- **Explore Phase 2:** **PARTIAL — not closed**. Shared latency met the target (p50 3.926 s, p95 4.202 s, max 4.375 s, 0/40 over 5 s) with 0 invalid citations and 0 unsupported-claim passes; answer quality remains limited (q25 failed; q29/q39/q24/q19/q03 incomplete; provider abstentions remain). Details at the bottom of this file (`Explore Phase 2 final remediation`, 2026-12-15) and in [EXPLORE_PHASE2_FINAL_REMEDIATION_2026-12-15.md](EXPLORE_PHASE2_FINAL_REMEDIATION_2026-12-15.md).

## Group 3 complete remediation and closure — PASS WITH LIMITATIONS (2026-12-10)

Group 3 (Phases 35–38) now stands at **103 PASS / 7 PARTIAL / 1 BLOCKED / 0
NOT TESTED / 0 FAIL / 1 NOT APPLICABLE** across 112 rows. The five visual rows,
the canonical roadmap gap and the post-fix full-suite row are closed. Two
detail-click freezes, one product mutation-refresh defect, the phone top-deck
height defect and long-evidence overflow were fixed with regressions.

The four workspaces were clicked and captured at **1440×900** and **390×844**,
including filter-empty, loading, error, product launch-readiness, customer stage
advance and finance health/forecast/report journeys. The real cross-phase flow
passes 8/8; 146/146 routes are declared and authenticated; mypy, API reference,
compile and diff checks pass. The post-fix full suite ran in three
non-overlapping batches over 193 test files: **7,165 passed, 4 skipped, 0
failed** (4,769 subtests); logs are
`tmp/group3_complete_remediation_2026-12-09/suite_batch_1_final.log`,
`suite_batch_2_final2.log` and `suite_batch_3_final.log`.

The 7 PARTIAL rows are explicit scope/provider limits: autonomous synthesis
(anti-fabrication), model-backed code generation (no authorized model),
dependency installation (out of scope), non-pytest gate execution (recorded
results/runner), scheduler autonomy (not authorized), live communication (no
sender) and the full finance mutation click-through. Live Explore remains
BLOCKED. Payment/banking execution remains NOT APPLICABLE.

Report: [GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md](GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md).
Group 2 stays **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL**. No
commit, push, deploy, paid call or Group 4 work was performed.

## Group 2 final full-repository regression — 2026-12-09

The complete suite was exercised: **7,127 tests in 191 files** in eight
non-overlapping batches, with **7,123 passed, 4 skipped (optional PySide6), 0
failed, 0 errors**. The combined Group 2/cross-phase/NovaForge suite passed
**407 tests + 105 subtests**; mypy was clean on **563 files** in default and
win32 views; API reference, compile and diff checks passed.

The Group 2 53-row result is unchanged: **52 PASS / 0 PARTIAL / 1 BLOCKED / 0
NOT TESTED / 0 FAIL**. **33.C cloud completion** remains BLOCKED on external
authorization; no cloud or paid call was made. **T-01** is a test-only timing
fix: two NovaForge autonomy waits now allow 15 s for a measured 3.763 s cold OCR
pass, with all assertions unchanged. No new Group 2 product defect was found.

The earlier “full repository suite not run” statements are superseded. Report:
[GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md](GROUP2_FINAL_FULL_REPOSITORY_REGRESSION_2026-12-09.md);
evidence `tmp/group2_final_regression_2026-12-09/`. No commit, push, deploy,
paid call, cloud execution or Group 3 work.

## Group 3 initial baseline audit — PASS WITH LIMITATIONS (2026-12-09)

Group 3 is **Phases 35–38** (Phase 39 is Group 4 and was not audited). The
baseline is **97 PASS / 13 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL / 1 NOT
APPLICABLE** across 112 consolidated requirement rows. Group 2 remains frozen at
**52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0 FAIL** (33.C BLOCKED).

One real defect was fixed: **D-G3-1**, the Phase 38 finance venture accepted a
Phase 35 opportunity reader but never read it. Linked products now expose
`links.opportunities` with the opportunity id, title, stage and verdict; the
record is read-only and is not copied. A regression was added. **D-G3-2** is a
low-severity documentation count error: the current `/customer*` surface has 45
routes, not 41. The report and matrix now carry 45.

Verification: **144** Group 3 tests passed; the disposable real-service
Phase 35→36→37→38 flow passed **8/8** checks (`VALIDATED` →
`APPROVED_FOR_LAUNCH` → authorized customer workspace → linked finance revenue);
route counts are 17 / 35 / 45 / 49 (146 total; all declared, all authenticated,
401/200 status checks pass); `mypy src` is clean on **563 files**; the API
reference, `py_compile` and `git diff --check` pass. No live Explore, email,
payment or bank provider exists; the cross-phase run uses deterministic evidence
and runner fixtures, not external calls. The full repository suite was not rerun
after the one-file fix; the prior full run was **7,123 passed, 4 skipped**.

Reports: [GROUP3_INITIAL_BASELINE_AUDIT_2026-12-09.md](GROUP3_INITIAL_BASELINE_AUDIT_2026-12-09.md),
[GROUP3_REQUIREMENT_MATRIX_2026-12-09.md](GROUP3_REQUIREMENT_MATRIX_2026-12-09.md),
[GROUP3_DEFECT_REGISTER_2026-12-09.md](GROUP3_DEFECT_REGISTER_2026-12-09.md),
[GROUP3_REMEDIATION_PLAN_2026-12-09.md](GROUP3_REMEDIATION_PLAN_2026-12-09.md).
No Group 2, NovaMarket, Explore or Group 4 file was changed; no commit, push,
deploy or paid call was made.

## Group 2 complete remediation — SOFTWARE REMEDIATION COMPLETE, ENVIRONMENTAL ACCEPTANCE PENDING (2026-12-08)

Phases 32–34 are closed at **52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED /
0 FAIL** across the 53 Group 2 rows (Phase 32 16, Phase 33 17 + 33.C, Phase 34
19). **33.C cloud completion** is the only external blocker: no cloud
authorization, API key or paid provider was available, and none was attempted.
**32.V** is PASS as not applicable because no external vector store is
configured; personal retrieval uses the tested lexical path and does not claim
vector success.

This pass found and fixed three additional defects: **D9** (router took a second
activity reference, so every completed local request stayed permanently active),
**D10** (`acquire` left a phantom active model after a refused/failed load) and
**D11** (consolidation orphaned relations pointing at a merged duplicate). The
Group 2 acceptance matrix, defect register, audit, Phase 32/33/34 reports and
full closure report now carry the final status and exact tests.

Verification: **180** Group 2 tests passed; **519** affected Phase 27–31/model/
web tests plus **108** subtests passed; **11** security/API tests passed;
`mypy src` clean on **560** files in default and win32 views; API reference in
sync; `git diff --check` clean. No live 4B/8B load was forced: measured free RAM
was 2.67 GB, below 4B's 2.58 GB + 512 MiB headroom. Lifecycle was verified with
the real manager over a deterministic runtime. No commit, push, deploy, paid
call or NovaMarket change was made.

Report: [GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md](GROUP2_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-08.md).

Current phase: **Phase 39 — Portfolio Manager for Multiple AI-Run Ventures (PASS WITH LIMITATIONS)**

Status: **Phase 39 PASS WITH LIMITATIONS (a persistent multi-portfolio registry over existing Phase 38 ventures, evidence-gated lifecycle, consolidated reporting with explicit FX/period/completeness rules, explainable coverage-penalised evaluation and ranking, portfolio risk, recommendation-only allocation, deterministic scenarios, advisory decisions, coordination, provenance-aware knowledge, stale-aware alerts, frozen reports, 49 authenticated `/portfolio*` routes and a Portfolio workspace; 28 phase tests, 284 regression tests with 1,559 subtests, API reference in sync at 666 routes at the Phase 39 checkpoint (667 after the later sensitive-approval route), live loopback 19/19 and a browser dashboard pass; no live Phase 35/36/37 data, payment/bank provider or canonical Phase 39 roadmap entry; no full suite, commit or push). Prior status: **Phase 38 PASS WITH LIMITATIONS (isolated per-venture operations and accounting over the existing JSON state, event, audit, memory, knowledge, agent, capability and FastAPI/static-web seams: operational objectives/tasks/milestones/workflows/risks, booked→invoiced→recognized→collected revenue, approved actual versus estimated/committed/projected expenses, append-only double-entry journal with reversals, trial balance/income statement/balance sheet/cash flow, working capital/profitability, budgets and revisions, deterministic forecasts and four scenarios, evidence-backed health alerts, management reports and an advisory agent; 49 authenticated `/finance*` method/path pairs, a Finance workspace and 617-route API reference; 29 phase tests, 82 dependency/application/route tests with 722 subtests and 123 web/API tests with 735 subtests pass; no payment/bank/purchase/commitment path, no live Phase 35/36/37 records and no canonical Phase 38 roadmap entry; live workspace create + recognized-revenue flow verified; no full suite, commit or push). Prior status: **Phase 37 PASS WITH LIMITATIONS (native customer lifecycle over launch-authorized Phase 36 products: segments/ICPs, sourced research, lawful leads, explainable qualification, sales pipeline and traceable sales briefs, consent-aware communication, grounded support tickets, feedback, onboarding, success/retention and explicit analytics; 45 authenticated `/customer*` routes, a Customer & Growth workspace, an advisory AgentRegistry specialist and shared state/event/audit/memory/knowledge seams; 24 phase tests (17 service + 7 HTTP), 35 Phase 36 neighbour tests, 55 application/event tests (101 dependency tests with 583 subtests) and 255 API/web/reference tests with 1,357 subtests pass; no live communication provider, so sends are honestly `not_configured`; no commit/push/deploy; Phase 38 completed). Phase 36 PASS WITH LIMITATIONS (validated Phase 35 opportunity intake, traceable PRD and requirement verification, dependency-aware planning, architecture/ADRs, isolated workspace execution with verified outcomes, bounded QA/defect iteration, gated release preparation and human launch-readiness authorization; 35 authenticated `/product*` routes, an advisory AgentRegistry specialist, project memory/knowledge/events/audit integration and a Product Development workspace; 35 phase tests, 152 focused web/API tests with 1,254 subtests and 348 lifecycle-neighbour tests with 89 subtests pass after an acceptance audit repaired 16 defects; built-in test execution is pytest-only and no deployment, external launch, commit or push exists); Phase 35 PASS (evidence-first business opportunity validation over the existing Explore, knowledge, state, event, audit, hardware and agent seams; sourced discovery candidates, provenance-enforced evidence, market/customer/competitor/feasibility/financial analysis, explainable scoring, lifecycle and experiment approval, 15-section validation reports, 17 authenticated routes, an advisory AgentRegistry specialist and a Business workspace; 55 phase tests pass after an acceptance audit repaired 13 defects, targeted web/API/agent/Phase 34 regressions pass (152 web/API + 278 neighbours), and the API reference is in sync at 488 routes; no external action is executed); Phase 34 PASS (unified live health over the existing 34-component diagnostic roster, evidence-labelled diagnosis, durable incidents, allowlisted bounded recovery with approvals and loop prevention, bounded maintenance, validated configuration snapshots/rollback, autonomy levels, Phase 27/28/30/32/33 integration, 17 authenticated routes and a real dashboard; 45 phase tests and live A–H pass, after a multi-defect acceptance audit was repaired); Phase 33 PASS after an audit (unified provider/model catalogue, adaptive task profiling, evidence-based routing with bounded compatible fallback, hardware/resource and cost gates, local-model lifecycle reuse, Phase 27 learning with validated activation and rollback, Phase 28 per-subtask assignments, nine authenticated API routes and a live UI card; 40 phase tests, 282 targeted regressions, 72 API/static/brain tests and real A–H runs on installed qwen3:8b and qwen3-vl:4b pass; twelve audit defects fixed, including local-only completion, provider-switch preservation, router reattachment, cloud-mode identity and a real latency budget; cloud completion live testing was not authorized); Phase 32 PASS (structured long-term personal knowledge over the existing memory store, with explicit acquisition, provenance, validity, contradictions, history, graph relations, consolidation, privacy, retention and user control; 37 phase tests, 48 live checks and targeted regressions pass); Phase 31 PARTIAL (same-OS cross-application and live browser skill transfer are verified, and cross-OS transfer is verified to be refused; cross-OS support remains unsupported; Phase 28 in-pipeline skill selection is implemented and verified by the Group 1 audit; #13's "ComputerOperator step kind" is analysed as a product decision — the existing desktop/browser steps already perform computer operations, while a whole-operator step would be a new feature); Phase 30 PARTIAL (strict closure pending an OS-level restart and a multi-hour soak; an unclean process exit is now verified); Phase 29 PARTIAL (environmental verification outstanding; a real unexpected Win32 dialog, a forced application crash and a mid-action crash on the token-gated input path are live-verified, D12 (a window-named objective grounded on an unrelated application) is remediated and CLOSED with objective-bound window targeting, and the operator-loop mid-action crash now passes 16/16); Phase 28 PASS (closed under focused-verification policy); earlier phases complete**

> The original baseline ended at Phase 15; the staged build that followed it — what
> it verified, what it changed, and what remains — is recorded below under
> "Completed Staged-Build Verification (Phases 1–7)" and the Phase 8 … Phase 24
> sections that continue it.

Verified with:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests
python -m novacontrol
```

## Explore Independent Holdout (2026-12-08) — PARTIAL

A new 12-question independent Explore holdout ran cold against the live service
(one fresh process per query, ports 8051–8062, no report cache, real providers
and page reads, every provider attempt `cached:false`). Baseline defects were
repaired generically: whole-question search focus, historical range vs "future
projections", after-date scope, multi-part coverage, comparison "with" framing,
premise grounding, chrome/period-note cleanup, future-event lead selection and a
24,000-character page-text cap. Q12 now abstains on the unverified programme
instead of fabricating an NSF/UNESCO answer. Added 18 regressions in
`tests/test_explore_holdout_regressions.py`.

The selected cold answers are **2 good with limitation, 7 partial, 3 honest
abstentions, 0 fabricated**; isolated latency 3.053–4.622 s, 12/12
`deadline_met`. The required shared-process pass produced a real **Q10 5.287 s**
outlier with `deadline_met:false`. Q05 still misses independently verifiable
Kourou launch dates, Q10 omits the 2027 path/regions, and Q03/Q10 coverage
diagnostics are miscalibrated. Checks: **242 passed / 98 subtests**, mypy clean
(17 files). Verdict: **PARTIAL**; no commit, push, deploy or NovaMarket change.
Report: `docs/EXPLORE_INDEPENDENT_HOLDOUT_ACCEPTANCE_2026-12-08.md`; evidence:
`tmp/explore_independent_holdout_2026-12-08/`.

## Group 1 — Phases 27–31 Audit (2026-11-26)

- Audited Phases 27–31 against the repository rather than against their own reports. Recovered map: 27 Continual Learning, 28 **Multi-Agent Collaboration**, 29 Universal Computer & Device Operator, 30 **Persistent Autonomy & Personal Operations**, 31 **Transfer Learning & General-Purpose Skills** (skills live in Phase 31, not 28). No canonical specification exists for these phases; `ROADMAP.md` ends at Phase 20 and `docs/PHASES.md` at Phase 15.
- **Fixed the one implementation defect found:** specialists could not select a skill inside their own pipeline (Phase 28 ↔ 31). `SpecialistPipeline` now takes an optional `SkillProvider`, selects a validated skill only when the agent has no plan of its own (or the task names one), authorizes it through the existing `PermissionManager`, executes it via the single `SkillService`, and verifies it from the library's own verdict. No second registry, executor or catalog. Phase 31 suite **42 passed** (was 31).
- Re-ran the phases' own live harnesses on today's tree: Phase 31 **32/32**, Phase 30 **45/45**. Added `tmp/group1/verify_resilience.py` (**14/14**): a real Win32 dialog is perceived with `has_dialog`, a forced process kill between planning and acting fails honestly and is recorded, and an `os._exit(9)` still restores the objective and its task.
- **Live browser skill transfer verified (second pass):** `tmp/group1/verify_browser_transfer.py` acquired a browser skill from two real Chromium 156.0.8078.4 navigations of a local page, validated it, had the real `verification-agent` select it in-pipeline, parked it for approval, resumed it after approval, and recorded the verdict — **32/32** checks, with the local HTTP server's request log as evidence independent of Playwright. Two defects were found by running it and fixed: an explicitly named skill was ignored by every shipped specialist (the library was only consulted when an agent had no plan), and a refused skill step was retried, creating duplicate approval checkpoints.
- **DF-6 executed (third pass):** a real target was killed *while* a paste was being delivered (`keysym=Control_L` marker, exit code 3). The action failed with a verification error, claimed no success and was audited once — **8/8** in `tmp/group1/verify_midaction_controller.py`. The operator-loop variant exposed **D12 (open at the time; remediated and closed in the fourth pass, below):** an objective naming one window was grounded on the unrelated `Realtek Audio Console` and the typing was recorded `verified: true`; the fix is a grounding-policy decision. **DF-8** (`ComputerOperator` step kind) is analysed, not implemented: the capability already exists via `desktop`/`browser` steps and the definition needs a product decision.
- **D12 remediated and CLOSED (fourth pass).** A computer-operation objective must name its target, and the target must be independently identified among the OS's observed windows. `agentcore/targeting.py` binds the objective's window by title/handle/pid, refuses absent/ambiguous/similarly-named targets, and the first-titled fallback is gone for objective-bound runs. The bound identity is re-checked immediately before input (focus, then the foreground handle/pid at paste time) and again by the per-action verifier; `TYPE_TEXT` now reports the foreground handle and pid. The final verdict no longer erases per-step evidence, and an input step whose effect was never observed makes the run `fail` instead of `completed`. 28 focused tests cover every mandated negative path (including a fixture-only Realtek reproduction) and the other phase/agent suites pass (175). The isolated live gate typed into a disposable `NovaD12Target` window only — 18/18 — and the DF-6 operator-loop mid-action crash passes 16/16. Report §J.
- **DF-8 resolved as a decision, not code (fifth pass).** No Phase 31 brief exists in the repository, so #13's wording is only the phase report's own. Reading A (skills perform computer operations through the existing desktop/browser controllers, token-gated and per-action verified) is implemented and live-verified; reading B (a skill step that invokes the whole `ComputerOperator` loop) is a genuinely new feature with a prepared, unapplied design in report §K.6. #13 stays PARTIAL pending the product decision. The same pass revalidated D12/DF-6 evidence against the current tree (175 tests, live 18/18, DF-6 16/16) and wrote the DF-1…DF-7 environmental acceptance plan; none of those tests was executed.
- **LIM-2 remediated and PASS (sixth pass).** Recovery no longer treats a present window as a
  relocated one: the engine classifies the target against the fresh observation
  (present-unchanged, present-changed, absent, ambiguous, unknown) and the input's delivery
  (delivered, not-delivered, uncertain) before choosing a strategy. A possibly-delivered
  action is only ever re-observed and re-verified (`RecoveryStrategy.RECHECK`) — never
  replayed — and `_find_relocation` now excludes the failed target itself. Input that
  provably never reached the target may retry the same step through the D12 target gate and
  the engine's permission/approval path, as a new attempt id that leaves the original action
  record intact. 21 focused tests (`tests/test_lim2_recovery.py`) plus D12, AgentCore and
  Phase 29–31: **196 passed**; mypy clean; D12 live (18/18) and DF-6 (16/16) evidence
  unchanged. LIM-1 is unchanged. Report §L.
- **DF-8 decided: Phase 31 #13 is PASS under adopted interpretation A (sixth pass).** Skills
  perform computer operations through the existing desktop/browser controllers —
  `_execute_skill_step` → `plan_*_command` → single-use token → the real executors →
  per-action verification, with `PermissionManager` authorization and D12 objective-bound
  targeting; live evidence is Live C plus the browser transfer run (32/32). No `COMPUTER`
  step kind was added and none is planned. The original Phase 31 brief does not exist in the
  repository, so this is recorded as an explicitly adopted interpretation; no repository
  requirement conflicts with it. Report §M.
- **LIM-2 retry classification hardened (sixth pass).** The audit found a fail-open gap: an
  action kind that nobody classified was returned as "not input" and could therefore be
  retried automatically. Classification is now an explicit retry-safe allowlist
  (`IDEMPOTENT_ACTIONS`), everything else is treated as input, and position/state-moving
  kinds (`go_back`, mouse/key primitives, `execute_script`, `write_file`, `organize_files`,
  `search_*`, …) are listed non-idempotent. 25 LIM-2 tests now pass (4 added). Also fixed the
  one ruff finding LIM-2 itself introduced (`I001`), and prepared — not executed — the live
  operator-loop preflight (`tmp/group1/verify_midaction_crash.py`, +3 checks).
- **DF-6 operator-loop re-run on the current tree (seventh pass, 2026-11-27) — PARTIAL.**
  The authorized attended run executed once (`19/19` harness checks, exit 0, evidence
  `tmp/group1/midaction_crash_evidence_20261127T010222.json`): the disposable target
  received the paste's first key (`keysym=Control_L`, pid 33624), died mid-delivery
  (exit 3), the run and its durable record are `failed`, exactly one typing attempt was
  made, recovery took `uncertain → recheck` (never `retry`/`relocate`), and the token
  could not be replayed. **Two mandated assertions do not hold:** after the target died,
  the `SendKeys` chord's remaining `V`/`Ctrl-up` were dispatched to the window that took
  focus (pid 4192, Freebuff), so the observed delivery identity (`[15729620, 4192]`) is
  not the bound one and "no unrelated application receives input" is not satisfied;
  recorded as **DF-6-L1**. The harness's M2.8 identity check was also found vacuous
  (the identity pair lives only in the failure message) and is now strengthened — so the
  earlier 16/16 PASS (same mismatch, and a `retry` recovery) is retracted. Regression:
  200 passed, mypy clean (23 files), `git diff --check` clean. Report §N.
- **DF-6-L1 containment investigation (2026-11-27, offline — no input, no harness run).**
  The paste tail reaches another window because Windows picks each synthetic event's
  destination at dispatch time from the foreground focus, and offers no cancellation for
  events already inserted; `SendKeys` has no target parameter and the `type` identity gate
  runs after the paste. Hidden desktops cannot receive `SendInput` (it fails unless the
  thread is on the input desktop) and keyboard `PostMessage` is not real input, so no
  in-session mechanism guarantees containment. Recommended: guarantee scope only for UI
  Automation operations and isolated sessions/VM, and label interactive keyboard injection
  `best_effort` with a pre-send foreground gate, per-edge gating and a UIPI refusal. §O has
  the approach ranking, a twelve-scenario dispatch-ledger acceptance spec, and five
  operator decisions; nothing was implemented. The harness's M2.8 was also corrected to
  require real identity evidence (it had passed on an empty scan) and now fails on the
  2026-11-27 evidence when evaluated offline.
- **DF-6 containment implemented (2026-11-27, offline — no input, no harness run).** The
  `SendKeys('^v')` chord is gone: `TYPE_TEXT` now dispatches `ctrl_down, v_down, v_up,
  ctrl_up` one at a time, each preceded by its own foreground identity check, withholding
  the rest on any mismatch (`desktop/containment.py::GatedChord`). A refused or aborted
  paste raises `PasteContainmentError` carrying `bound_identity`, `destination_identity`,
  `events_after_last_identity_check`, `stuck_keys`, integrity verdict and the clipboard
  result, and the orchestrator copies that record into `ActionOutcome.output` — the
  evidence gap M2.8b was failing on. UIPI is preflighted (higher-integrity targets are
  refused); the clipboard is snapshotted and restored unless another application has taken
  it. Two guaranteed profiles exist: UI Automation (`desktop/uia.py`, element-scoped
  patterns, zero keyboard events, refuses unsupported controls) and an isolated
  session/VM boundary (`computer/session.py`) that reports `no_session_transport` on this
  host rather than pretending. 43 dispatch-ledger tests pass (the twelve scenarios plus
  UIA, session, clipboard and integrity suites) and **399 passed** across the DF-6/desktop/
  DF-6-input/D12/LIM-2/AgentCore/Phase 29/30/31 suites with mypy and ruff clean on the new
  modules. **The interactive
  keyboard profile remains BEST_EFFORT and DF-6 remains PARTIAL**: the UIA transport is not
  live-verified and no isolated session exists, so the final gate is a separately
  authorised live run inside a guaranteed profile. Reports: DF6_CONTAINMENT_IMPLEMENTATION_REPORT.md,
  DF6_DISPATCH_LEDGER_TEST_REPORT.md, DF6_WINDOWS_SESSION_ARCHITECTURE.md; report §O.9.
- **DF-6 live-UIA preparation, test-suite recovery and closure readiness (2026-11-27, second
  pass — no live input).** The live UIA run is prepared, not executed: a disposable WinForms
  probe and a 14-check harness behind an explicit `--authorize-live` gate (default mode prints
  the plan and creates nothing). Measured before asking: `CoCreateInstance(CLSID_CUIAutomation)`
  returns `S_OK` and the production `ComtypesUiaBackend` reports available with
  `verified_live: false` — reachable transport, no element acted on. The suite's collection
  failure was a public-facade regression (the Phase 31 rewrite dropped four re-exports that
  `skills/models.py` still advertises); restored, and **6,712 tests collect**. Running the suite
  one file at a time found and fixed a real capture-worker defect (a cancelled startup left the
  `ready WxH` banner unread and the next exchange read it as its frame reply) at the cause plus
  a fail-closed parser, with two regression tests and a mutation check; three pre-existing
  failures of other phases (a node-shim `window` ReferenceError, a date-rotted retention test,
  and focus-ring CSS gaps) were repaired, and one UI-wide keyboard-walk assertion still fails on
  nine `.cyber-input` elements (`outline: none 3px`) and is reported, not silenced. Statuses do
  not move: UIA **not live-verified**, isolated session **BLOCKED**, interactive keyboard
  **BEST_EFFORT**, DF-6 **PARTIAL**. Reports: DF6_LIVE_UIA_VERIFICATION_REPORT.md,
  DF6_TEST_SUITE_RECOVERY_REPORT.md, DF6_SESSION_TRANSPORT_READINESS.md; report §O.10.
- **DF-6 live UIA verification EXECUTED (2026-11-28, operator-authorized).** The disposable
  `NovaUiaProbe` run finished **23/23 PASS, exit 0**: `txtMessage` resolved by AutomationId
  with its pid and top-level window bound, `ValuePattern.SetValue` wrote
  `hello from the UIA transport` (verified by the probe's own JSONL **and** a read-only
  `WM_GETTEXT` of the EDIT control), `InvokePattern.Invoke` produced exactly one click whose
  handler observed that text, and five unsafe targets were refused with the correct reasons
  (disabled, absent, ambiguous, foreign pid, pattern-less) while the controller raised
  `PasteContainmentError` instead of falling back to the keyboard. Zero-input: probe
  `keys: 0`, probe `mouse: 0`, session input tick **0 ms drift** over 2.30 s against a
  measured ambient 991.8 ms/s. The run found **four defects only a live transport could
  expose** — ownership compared an element's own child HWND with the bound window, pattern
  detection treated a NULL COM pointer as a pattern (so every element "exposed" all four and
  the unsupported-capability refusal could never fire), the top-level walk stopped at handle 0
  when the desktop reports its own (`#32769`), and re-acquisition searched from the element's
  own handle — all fixed at the cause with regression tests; `verified_live` is now `true`.
  Statuses do not move: interactive keyboard **BEST_EFFORT**, isolated session **BLOCKED**
  (`no_session_transport`), DF-6 **PARTIAL**, Group 1 **NOT CLOSED**. The preserved failed
  evidence is byte-identical. Report: DF6_LIVE_UIA_VERIFICATION_REPORT.md; matrix §O.11.
- **DF-6 post-UIA audit and session-transport decision (2026-11-28, second pass).** The
  committed UIA milestone was re-derived from the tree, not from the previous report:
  `main` and `origin/main` both `dc01bca` (ahead/behind `0 0`), clean tree, archived
  evidence re-hashed (`evidence_final.json` 23 PASS / 0 FAIL, probe JSONL `keys 0` /
  `mouse 0` on every row, a `closed` event, `cleanup.window_still_open: false`), the
  four reported corrections plus a fifth (element re-acquisition searched from the
  element's own handle) present in the source, and seven regression tests read assertion
  by assertion. This pass's revalidation: **230 passed / 50 subtests**, ruff clean, both
  mypy views clean over 555 files. The **dedicated-session profile stays BLOCKED**: this
  host is `CoreSingleLanguage` (Windows 11 Home) with session `1`, no
  `WindowsSandbox.exe`, no `vmconnect.exe` and no Hyper-V role, and Microsoft does not
  support Sandbox or Hyper-V on Home; the only supported mechanism that would satisfy
  the requirements (a second interactive logon session, or RDP) needs an
  operator-installed credential plus elevation. Recorded as outcome **B - external setup
  required**, with prerequisites and the nine acceptance requirements unchanged; no
  substitute isolation was implemented, and `no_session_credentials` is noted as a
  not-yet-implemented blocker code. Statuses: Phase 29 **PARTIAL**, Phase 30
  **PARTIAL**, Phase 31 **PARTIAL**, DF-6 **PARTIAL**, Group 1 **NOT CLOSED**. Nothing
  committed or pushed in this pass.
- Group verdict: **NOT CLOSED**. Phase 31 #6 is now PASS, #13 is PASS under adopted interpretation A, D12 is closed and LIM-2 is remediated (with retry classification now failing closed); the outstanding environment-dependent rows are **DF-1…DF-5, DF-7** (second display, authorized resolution change, OS sleep/resume, multi-hour soak, development-environment workflow, OS reboot) and **LIM-1** remains a documented functional limitation rather than an acceptance criterion; the live operator-loop gate was executed on 2026-11-27 and confirms LIM-2's `recheck` guard, but DF-6's operator-loop half is **PARTIAL** (identity containment fails; earlier 16/16 PASS retracted). Report: [GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md](GROUP1_PHASES27_31_AUDIT_AND_ACCEPTANCE_REPORT.md).

## Phase 39 — Portfolio Manager for Multiple AI-Run Ventures (2026-11-24)

- Added `novacontrol.portfolio` as one portfolio intelligence/coordination package over the existing `JsonStateStore`, `EventBus`, `AuditLogger`, `MemoryManager`, `KnowledgeManager`, AgentRegistry, capability runtime and FastAPI/static-web seams. No second ledger, orchestrator, database or design system was created, and NovaMarket records are not imported.
- One versioned `portfolio_management` document holds multiple portfolios and their analysis. A portfolio stores references to existing Phase 38 ventures plus Phase 35/36/37 links; it copies no customer, product or financial records. A venture may bind to one portfolio only.
- Lifecycle is `OPPORTUNITY_DISCOVERY → VALIDATION → PRODUCT_DEVELOPMENT → INTERNAL_TESTING → READY_FOR_LAUNCH → CUSTOMER_ACQUISITION → OPERATING`, with review/pause/restructure/wind-down/archive states. Gates read the actual Phase 35 validation, Phase 36 release/readiness, Phase 37 launch authorization and Phase 38 activity; consequential transitions require explicit approval and archived is terminal.
- Consolidated analytics require sourced explicit FX rates, keep currency buckets for excluded ventures, separate actual from committed/estimated/projected values, use periods and source timestamps, and report every missing input. Profitability is `NOT_CALCULABLE` when revenue is unavailable or zero.
- Evaluation is explainable per component (method, confidence, evidence, source metrics, missing inputs) and scales its weighted score by coverage. A venture below the policy minimum is unranked rather than ranked highly on sparse data. Policies are configurable and persisted with the result.
- Risks, allocations, scenarios, recommendations and decisions are advisory records. Allocation approval changes no Phase 38 budget; scenario output is `simulated`; an approved decision records `applied=false`. Shared resources enforce capacity and detect conflicts; cross-venture dependencies detect cycles.
- Knowledge carries provenance and confidentiality; cross-venture promotion needs explicit authorization. Alerts suppress stale sources and update rather than duplicate open alerts. Reports have 12 sections, source timestamps and a frozen hash.
- 49 authenticated `/portfolio*` method/path pairs bring `docs/API.md` to **666 routes**; the Portfolio workspace covers creation, venture registration, evaluation, risk, allocation, scenarios, alerts, advice, reports and Phase 38 drill-down. Verification: Phase 39 **28 passed** (20 service + 8 HTTP); Phase 35–38/application/web/route/reference/event/audit group **284 passed, 1,559 subtests**; portfolio mypy clean; JS/API-reference checks pass; a real loopback workflow passed 19/19 checks and the browser loaded three portfolios and a dashboard. No full suite, live financial provider, live Phase 35/36/37 data, commit or push. Report: [PHASE39_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE39_IMPLEMENTATION_AND_VERIFICATION_REPORT.md); guide: [PHASE39_PORTFOLIO_MANAGER_MULTIPLE_AI_VENTURES.md](PHASE39_PORTFOLIO_MANAGER_MULTIPLE_AI_VENTURES.md); Phase 1–39 readiness: [NOVACONTROL_PHASE1_39_COMPLETION_AND_READINESS_REPORT.md](NOVACONTROL_PHASE1_39_COMPLETION_AND_READINESS_REPORT.md).

## Phase 38 — Business Operations & Financial Intelligence (2026-11-24)

- Added `novacontrol.finops` as one operations/finance package over the existing `JsonStateStore`, `EventBus`, `AuditLogger`, `MemoryManager`, `KnowledgeManager`, AgentRegistry, capability runtime and FastAPI/static-web seams. No second ledger, CRM, database, orchestrator or design system was created; NovaMarket records are not imported.
- One isolated document per venture in the `business_finance` namespace. Each venture owns its reporting currency, chart of accounts, append-only journal, revenue/expense records, operations, periods, budgets, forecasts, health and reports. Amounts are exact decimal strings internally.
- Revenue is staged booked → invoiced → recognized → collected. Booked creates no entry; invoicing establishes AR/deferred/tax; recognition moves deferred to revenue; collection moves AR to cash. Advancing posts only the new stage, refunds are contra-revenue/cash, and pipeline/forecast values never become revenue. Non-reporting currencies need a sourced FX rate.
- Only approved actual expenses post. Estimated, committed and projected records are labelled and excluded from actuals. Actuals default to unpaid; approval posts the accrual once; payment records a partial/full payment without moving money. Retries deduplicate and failed approvals remain retryable.
- Finalized journal entries are never edited. Corrections are reversal entries, reversals cannot be reversed through the route, and closed periods refuse postings dated inside them. Trial balance, income statement, balance sheet and cash flow derive from posted entries only.
- Working capital, margins, CAC/LTV/payback, budgets versus actuals, deterministic forecasts/scenarios, health thresholds, management reports and an advisory agent use explicit `NOT_CALCULABLE` results for missing evidence. Empty/stale ventures create no health alerts.
- 49 authenticated `/finance*` method/path pairs bring `docs/API.md` to **617 routes**. The Finance workspace covers venture create/open, revenue, expenses, journal/reversal, period close, budgets, forecasts, health and reports; every mutation refreshes a structured view rather than raw JSON.
- Verification: Phase 38 **29 passed** (22 service + 7 HTTP); dependency/application/reference/route group **82 passed, 722 subtests**; web/API group **123 passed, 735 subtests**; finops mypy clean; only the pre-existing `VisionProvider.see(..., structured=True)` application error remains; JS and compile checks clean; API reference in sync at 617 routes. A live loopback workspace created a venture, recorded recognized revenue and rendered the updated dashboard. The audit repaired 14 defects, including duplicate revenue on stage advance, invented paid expenses, refund/payment replay, stale approval flags, false health alerts, missing dashboard statements and incomplete management reports. No full suite, live payment/banking provider or live Phase 35/36/37 data was used. Report: [PHASE38_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE38_IMPLEMENTATION_AND_VERIFICATION_REPORT.md); guide: [PHASE38_BUSINESS_OPERATIONS_FINANCIAL_INTELLIGENCE.md](PHASE38_BUSINESS_OPERATIONS_FINANCIAL_INTELLIGENCE.md).

## Phase 37 — Customer Acquisition, Sales & Support (2026-11-24)

- Added `novacontrol.customer` as one lifecycle package over the existing Phase 36 `ProductService.detail`, `JsonStateStore`, `EventBus`, `AuditLogger`, `MemoryManager`, `KnowledgeManager`, AgentRegistry, capability runtime and FastAPI/static-web seams. No second CRM, orchestrator, database or design system was created.
- A workspace is created only for a product whose Phase 36 state is `APPROVED_FOR_LAUNCH` and whose launch approval is true. Its snapshot reads product identity/version, description, target segments, approved value proposition, existing pricing assumptions, documented features, exclusions/missing information and release references. Phase 36 has no approved-marketing-claims field, so none are inferred.
- Segments and multiple ICPs per product keep evidence separate from assumptions. Research requires a source URL/reference, retrieval time, summary, confidence and verification state; only direct validation is labelled direct customer validation. Leads require a permitted source, consent and a lawful basis for directory/import/integration sources. No scraping or bulk messaging exists.
- Qualification is deterministic and explainable: weighted configurable criteria, per-criterion evidence, missing information, required-missing handling and a recommendation. A score is never verified purchase intent; intent is flagged only when its own evidence and verification are recorded. Lead transitions and lost reasons are checked.
- Deals record value/currency/probability, expected close, owner, next action, objections, competitors, proposals, decisions and stage history. Pipeline value is labelled an estimate; realized revenue uses only explicit realized amounts. The sales brief assembles requirements, documented-fit gaps, research, meeting preparation, discovery questions, objections, a draft proposal (discounts/terms unauthorized), follow-ups, competitor alternatives, conversation summaries and source records.
- Communication is always a recorded draft. Consent is per channel and checked at draft, approval and send. Approval needs a named approver and note; a narrow policy can enable consenting single-recipient sends but never bulk messaging. No sender is configured by default, so a send becomes `not_configured` and nothing is claimed as delivered.
- Support tickets cover categories, priority/severity, assignment, internal notes, customer-visible messages, resolution, escalation and reopen. Assistance uses only approved and verified product knowledge, reports missing grounding, cites sources, never claims an action ran, and requires human review for account, billing, refund, legal and contractual matters.
- Feedback links product/version/customer/segment/ticket/feature/requirement/task. Onboarding checklists require evidence; success records explain adoption/risk from recorded observations. Churn requires a reason and creates churn-reason feedback. Erasure requires explicit approval, removes directly related records and audits the action.
- Analytics expose acquisition, sales, support and retention families and return explicit `{available:false, value:null, reason}` blocks for missing CAC, realized revenue, sales cycle, satisfaction or adoption data. No metric is fabricated.
- 45 authenticated `/customer*` routes bring `docs/API.md` to **568 routes**. The Customer & Growth workspace covers workspace list/detail, product context, analytics, segments/ICPs/research, customers/leads, consent updates, pipeline, communication audit, support inbox/ticket detail, sales briefs, feedback, onboarding, success, churn and erasure.
- Verification after the acceptance audit: Phase 37 **24 passed** (17 service + 7 HTTP); dependency group (Phase 36, application/lifecycle, API and reference) **101 passed, 583 subtests**; API/web/reference/capability/event/audit/persistence **255 passed, 1,357 subtests**; customer mypy clean; app/application has only the pre-existing `VisionProvider.see(..., structured=True)` error; JS syntax clean; API reference in sync at **568 routes**. The audit repaired consent-update/recheck, stale launch revocation, manual qualification bypass, deal linkage, ticket re-open/classification, erasure cleanup, mixed-currency analytics and UI ticket controls. No full repository run, live browser click-through, live customer research or live communication was performed. No commit, push, deployment or Phase 38 work. Report: [PHASE37_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE37_IMPLEMENTATION_AND_VERIFICATION_REPORT.md); guide: [PHASE37_CUSTOMER_ACQUISITION_SALES_SUPPORT.md](PHASE37_CUSTOMER_ACQUISITION_SALES_SUPPORT.md).

## Phase 36 — Product Development & Launch Pipeline (2026-11-24)

- Added `novacontrol.product` as one lifecycle package over the existing Phase 35 opportunity detail, AgentRegistry/AgentTask, JsonStateStore, EventBus, AuditLogger, MemoryManager, KnowledgeManager, HardwareMonitor, capability runtime and FastAPI/static-web seams. No second orchestrator, agent registry, database, microservice or design system was created.
- Intake reads the stored Phase 35 verdict. `VALIDATED` and operator-approved `CONDITIONALLY_VALIDATED` opportunities enter; `INSUFFICIENT_EVIDENCE`, `NOT_VIABLE`, `REQUIRES_FURTHER_RESEARCH` and unknown states are refused. Each project retains the opportunity, report version/rationale, sources, conditions and conditional approval.
- The PRD is traceable to the opportunity and explicitly lists missing information instead of inventing copy. It covers vision, problem, users/personas/journeys, functional/non-functional/core/optional requirements, constraints, dependencies, security, performance, accessibility, acceptance criteria, success metrics and exclusions. Revision history and human approval are recorded; requirement acceptance requires evidence.
- Planning validates requirement/agent/dependency references and cycles, decomposes implementation plus verification tasks, records estimates as estimates, identifies the critical path and milestones, and accounts for measured hardware and configured parallelism. Architecture records components, contracts, data/security/deployment/observability design and ADRs; human approval is required before development.
- Development tasks dispatch through the existing registry. Only verified evidence completes a task; an unverified agent response becomes `needs_review`. Generated files are written only into a path-safe isolated workspace and cannot overwrite user files without a reviewed hash. Parallel-safe tasks run in bounded batches; retry, cancellation and restart recovery are persisted and bounded.
- Quality gates cover unit/integration/api/e2e/ui/performance/security/dependency/static/type/regression/acceptance. The built-in runner executes only workspace pytest; other gates require real recorded evidence. Build, coverage, failures, defects, severity, regression status and risks are stored. Defects resolve only with passing test evidence; corrective tasks are capped.
- Release preparation is refused unless every required gate passes and a validated build exists. It writes versioned notes, a hashed source bundle, deployment/config checks, migration checks, rollback plan and security checklist, then requires human release approval. Launch readiness exposes every check, blocker, warning and score; `APPROVED_FOR_LAUNCH` additionally requires a ready status, approved release, passing gates and named human authorization. A later failed gate invalidates approval. No deployment, publication, campaign, commercial commitment, commit or push is executed.
- Integration is live: project-memory snapshots, approved-PRD knowledge ingestion, `product.*` events, audit entries, hardware assumptions, a `product` runtime module and one read-only `product-pipeline-agent`. Workspaces live under the gitignored `build_workspace/products/`.
- 35 authenticated `/product*` routes bring `docs/API.md` to **523 routes**. The Products sidebar workspace covers the portfolio, intake, PRD, architecture, plan, task progress, QA/build evidence, defects, release, readiness, approvals and events, with automated recommendations separated from human decisions.
- Verification on this machine after the acceptance audit: Phase 36 **35 passed** (29 service + 6 HTTP); focused web/API/reference group **152 passed, 1,254 subtests**; application/Phase 30/34/35/agent neighbours **348 passed, 89 subtests**; product/API mypy clean; API reference in sync at 523 routes; JS syntax and static-shell IDs checked. The audit repaired 16 defects, including unverified requirement counting, stale PRD/architecture/plan reuse, launch bypass, artifact tampering and pre-development task completion. The composition root retains the pre-existing `VisionProvider.see(..., structured=True)` mypy error. Deterministic create→build/quality path measured **10.17 ms** with 23,382 bytes of state. Not run: full repository suite, visual browser click-through, live agent code generation, any deployment. No commit or push. Report: [PHASE36_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE36_IMPLEMENTATION_AND_VERIFICATION_REPORT.md); guide: [PHASE36_PRODUCT_DEVELOPMENT_LAUNCH_PIPELINE.md](PHASE36_PRODUCT_DEVELOPMENT_LAUNCH_PIPELINE.md).

## Phase 35 — Business Opportunity & Validation Engine (2026-11-24)

- Added `novacontrol.business` as one evidence-first package on the existing seams: Explore for research, KnowledgeManager for report ingestion, JsonStateStore for persistence, EventBus/AuditLogger for traceability, HardwareMonitor for measured feasibility and AgentRegistry for one advisory specialist. No parallel research stack, registry, microservice or design system was created.
- Discovery is honest by construction: `scan_signals` returns source-backed candidate signals through Explore and never invents a customer problem or solution; `discover` requires a source URL or named brief and rejects exact/near duplicates. Every measured evidence record needs a source and retrieval time, and primary customer evidence must name its supplier. Assumptions are a first-class quality and never count as measured validation.
- Market, customer, competitor, feasibility, financial and scoring analyses are deterministic and transparent. Missing market size is `unavailable`; an incomplete competitor search is not proof of no competitors; financial scenarios expose formulas, assumptions, missing inputs and cash gaps; scoring exposes weights, coverage, missing dimensions and disqualifiers.
- The verdict is derived from recorded evidence, never from an agent recommendation. `VALIDATED` requires current primary customer evidence, market evidence, a sourced competitor, a calculated base scenario, complete feasibility and sufficient current-source coverage; stale sources, assumptions and missing primary evidence cannot qualify. The lifecycle records every validated transition; validated, not-viable, rejected and archived records are immutable, while conditional/insufficient records remain open to more evidence.
- Validation experiments contain hypothesis, objective, audience, resources, cost, duration, success/failure criteria, measurement, approval requirement and expected evidence. Approvals are recorded only; no customer contact, advertisement, purchase, campaign or spending is executed. Outcomes require prior approval where declared.
- 17 authenticated `/business*` routes bring `docs/API.md` to **488 routes**; the Business workspace distinguishes primary/secondary/estimate/assumption/stale evidence, shows unavailable values, scenario estimates, feasibility gaps, score disqualifiers, experiments and the full report, with discovery/filter/detail/assessment/approval/lifecycle controls.
- Verification on this machine after the acceptance audit: Phase 35 **55 passed**; `tests/test_web_platform.py`/`test_web_api.py`/route-contract/reference/API group **152 passed, 1,184 subtests**; application/Phase 30–34/agent neighbours **278 passed, 15 subtests**; package mypy clean; `application.py` has only the pre-existing `VisionProvider.see(..., structured=True)` error; JS syntax and API-reference checks pass. The audit fixed 13 defects, including terminal-state pause/recovery, stale and estimated evidence gates, post-lock terminal rechecks, malformed market/RAM/non-finite values, GPU-only technical requirements, partial financial-input merging and table/UI payload behavior. Measurements from the original implementation run (pre-audit, deterministic path unchanged): discovery 1.19 ms, five evidence writes 5.20 ms, assessment 1.61 ms, evaluation + 15-section report 2.51 ms, state 45,117 bytes. The full repository suite and a browser click-through were not run; no live external Explore call was made in the audit. Report: [PHASE35_IMPLEMENTATION_AND_VERIFICATION_REPORT.md](PHASE35_IMPLEMENTATION_AND_VERIFICATION_REPORT.md); guide: [PHASE35_BUSINESS_OPPORTUNITY_VALIDATION_ENGINE.md](PHASE35_BUSINESS_OPPORTUNITY_VALIDATION_ENGINE.md). No commit or push.

## Phase 34 — Trustworthy Self-Management (2026-11-24)

- Added `novacontrol.self_management` as ONE coordinator over the existing `DiagnosticManager`, `HealthState`, `PermissionManager`, `AuditLogger`, `JsonStateStore`, Phase 30 notifications/objectives, Phase 27 continual learning and Phase 33 model manager/router. No second health registry, recovery runner, scheduler or configuration store was created.
- Unified health reads the real 34-component roster (including live event-bus round trip, API startup signal, static assets, agent registry, memory index, background tickers, scheduled workflows, computer supervisor and the hardware governor). Optional GPU/NPU readings stay `unknown` without opening false incidents. Diagnostics label findings `confirmed`, `probable`, `possible` or `unknown`, carry evidence and rationale, and correlate recent failure events.
- Incidents are durable, deduplicated by fingerprint, redacted, recurrence-aware, and follow an explicit state machine. Recovery is limited to registered actions (`restart-scheduler`, `restart-background-workers`, `reconnect-provider`, `reconnect-model-manager`, `reload-memory`, `reload-context`, `restore-known-good-config`), each timeout-, attempt-, cooldown- and window-budgeted, permission-checked, optionally approval-gated, live-probe-verified and audited. Failed attempts escalate; refusals are audited; no handler is parsed from logs.
- Maintenance is restricted to `data_dir/tmp`, `data_dir/cache` and `data_dir/logs`, previews impact, protects source/credential/settings/audit/database names and suffixes, closes SQLite connections, and refuses unapproved destructive work. Configuration snapshots are validated, checksummed and versioned; corruption is detected from the persisted body, and a known-good restore always writes a new version while preserving the invalid one.
- Integration is real: verified/failed recoveries are recorded as Phase 27 evidence and returned as advisory recommendations (never auto-promoted); investigation can optionally invoke a Phase 28 debug specialist with no authority; Phase 30 levels, notification dedupe and verified checkpoints are reused; Phase 32 memory reload is non-destructive; Phase 33 provider health/reconnect uses the existing manager/router; deterministic monitoring works with no external model.
- 17 authenticated `/self-management*` routes bring `docs/API.md` to **471 routes**; the Self-Management panel exposes health, history, investigation, recommendations, approved recovery, pause/resume, autonomy level, maintenance and configuration controls. Every action now renders its own result (recommendation, investigation, recovery, maintenance, snapshot or restore) instead of only refreshing status; status polling reads cached/stored state.
- Autonomy mode, global pause and the window budget are persisted in the state store (`self_management_policy`), so an operator pause survives a restart and cannot silently re-enable automatic recovery. A component with a current diagnosis is never closed merely because its generic probe row is OK (the invalid-persisted-configuration case).
- Verification on this machine after the acceptance audit: Phase 34 suite **45 passed**; web/API regressions **152 passed, 1,150 subtests**; neighbouring regressions **228 passed, 15 subtests**; API reference/API **in sync at 471 routes**; live A–H **8/8** against real application instances (provider outage + reconnect, scheduler restart, controlled resource pressure, invalid config + approved restore, interrupted workflow + restart/resume with checkpoint preserved and no duplicate step, maintenance with protected file preserved, unauthorized recovery blocked and audited, controlled storage defect diagnosed `confirmed`). Measurements from the final live run: provider detection 42.3 ms / recovery 9.3 ms, scheduler detection 125.1 ms / recovery 6.8 ms, resource health 36.6 ms, `/status` 62.7 ms, config restore 22.2 ms, maintenance 148.3 ms, self-diagnosis 40.6 ms, unauthorized refusal 3.1 ms; total 3.365 s.
- Audit repairs: escalated incidents no longer reopen every monitor pass; self-healed incidents resolve without a recovery attempt; recovery refuses resolved/escalated incidents; policy, maintenance and configuration refusals/successes are audited; configuration restore refuses `OBSERVE`/`RECOMMEND` and pause; the Phase 28 specialist is called through its real `handle_task` protocol; the maintenance configuration callback now passes a mapping (previously silently disabled); stale-process detection no longer flags the user's NovaProject paths or the live server's parent shells; configuration maintenance items are explicitly routed to the real restore control rather than reported as done.
- Limitations recorded: no external application monitoring; environment/file configuration is restart-bound; automatic recovery cannot start an unavailable external provider; boot does not auto-rollback corrupt settings (it detects and offers approved restore); `reinitialize-core`/`reinitialize-event-bus`/`reinitialize-storage` are recommendations only because no genuine registered procedure exists; dependency and background-service HEALTH is provided by the live health roster rather than maintenance; no versioned settings-schema migration runner exists (snapshots are validated against the current validator); the dashboard was manually checked for load, health, history, pause/resume and a real maintenance preview, and the result renderers were exercised live with synthetic payloads rather than every control being clicked end-to-end. Report: [PHASE34_REPORT.md](PHASE34_REPORT.md); guide: [SELF_MANAGEMENT.md](SELF_MANAGEMENT.md). No commit or push.

## Phase 33 — Adaptive Model & Compute Intelligence (2026-11-24)

- Extended the existing Phase 7/14 model stack instead of adding a second registry or scheduler: `models/adaptive.py` owns `ProviderRegistry`/`ProviderRecord`/`ProviderHealth`, `ModelEndpoint`, `AdaptiveTaskClassifier`, `AdaptiveModelRouter`, routing preferences, failure classification, fallback chains, observations and a bounded learned policy. Local endpoints come from `ModelManager.refresh_capabilities()`/`discover()` (throttled to 30 s), and the configured cloud model comes from the existing provider store; no model is downloaded and no key is stored in a provider record.
- Selection is evidence-based and gated: enabled/configured/health/cooldown, local-only/cloud permission, required capabilities, context floor, configured cost cap and measured local RAM fit are checked before scoring; capability/role fit, benchmark and observed success/latency, cost, local preference and the active policy produce the ranking, and every rejected candidate carries its reason. Deterministic estimator results spend no model tokens. Only timeout/rate-limit/overload/connection/malformed/resource failures fall back, and the chain prefers a different provider before another model on the failed one.
- Hardware and compute reuse `ModelManager`: the router acquires and releases the selected local model through the existing measured-fit/residency path, bounds concurrent calls with a real semaphore, and reports inflight/queued state. Cost is estimated from token counts and known per-million prices; local provider charge is zero, unknown cloud pricing is `None`, and a cost cap rejects an unknown cloud price rather than assuming it free. Policy learning requires ≥3 runs per model, ≥2 models in a category and ≥0.05 expected improvement, snapshots the previous policy for rollback and persists through the existing store.
- Integrations: `NovaBrain` has an optional routed `auto`/`llm` path with the existing provider as fallback; Phase 28 `CollaborationEngine` receives per-subtask model assignments in metadata/context and scheduling; Phase 27 receives observations as provider-reliability evidence (`verified: false`); vision, memory, skills, computer-operation, privacy, approval and permission paths keep their existing gates. Nine `/models/routing*` routes bring `docs/API.md` to **454 routes**; the System panel includes a real Adaptive Model Routing card with status, route preview, provider toggles, concurrency/cost controls and policy activation/rollback.
- Verification on this machine after the audit: Phase 33 **40 passed**; phase + model/lifecycle/optimization/Phase 28 regression **282 passed, 33 subtests passed**; API reference/web platform/brain-mode **72 passed, 951 subtests passed**; filtered web API **8 passed, 15 subtests passed, 69 deselected**; `tests/test_api.py` **5 passed**; `docs/API.md` in sync at 454 routes; both modified JS files pass `node --check`; new routing/integration mypy is clean and the only application error is the pre-existing `VisionProvider.see(..., structured=True)` at `application.py:6068`; `git diff --check` is clean. Live A–H **8/8 PASS** against the real application and installed models: deterministic RAM question 0.1 ms; `qwen3:8b` reasoning (26.6 s) and generated-code execution (`ADD_OK`); `qwen3-vl:4b` read `NOVA-42` from a generated image (96.8 s); a real connection refusal fell back to `qwen3:8b`; an oversized declared endpoint was rejected against 0.78 GB available; local-only rejected a cloud endpoint without calling it; six genuine text runs produced provider-qualified policy bonuses (`ollama/qwen3:8b` +0.1181 / `ollama/qwen3-vl:4b` −0.1181) that activated as v1 and rolled back to v0. Hardware baseline 15.37 GB total / 3.91 GB available, no GPU/NPU claimed.
- Audit fixes: `/models/routing/complete` now actually applies `local_only` (tested at HTTP and router level); deterministic completion is not reported as answered; provider enable/disable and health survive status re-syncs; a changed cloud model replaces only its endpoint; the brain router is attached after scratch→LLM and lazy-Ollama upgrades; learned-policy keys are provider-qualified; uninstalled local models are pruned after a successful discovery; the route consumer now names `renderModelRouting`; unknown-context wording and inferred metadata provenance are truthful.
- Limitations recorded, not hidden: no paid cloud provider was activated, so cloud completion is verified at the adapter/API boundary only; live diversity was one local runtime with two models plus the controlled unreachable endpoint; the vision call is slow on this CPU-only box; the routing UI was checked by static/JS tests, not manually viewed; raw routing histories are process-local (the learned policy is persisted); agent assignments are decisions and do not add execution authority. Report: [PHASE33_REPORT.md](PHASE33_REPORT.md); guide: [ADAPTIVE_MODELS.md](ADAPTIVE_MODELS.md). No commit or push.

## Phase 32 — Long-Term Memory & Personal Knowledge Model (2026-11-13)

- Extended the existing Phase 3 memory subsystem rather than adding a second store: `PersonalKnowledgeService` writes structured `MemoryRecord`s through the same `MemoryManager`/`SqliteMemoryStore` in the `long_term` namespace (`pk:<id>` records, `pkr:<id>` relations). `MemoryRepository` gained literal-prefix `list_records` and `delete_record`; the in-process index rebuilds from the durable store at startup.
- `KnowledgeRecord` carries category, kind, status, content, subject/predicate, project, entities, source provenance, confidence, verified flag, timestamps, validity, retention, privacy, version/history and supersession/merge lineage. Evidence-bearing sources can be current; inference/observation/assumption remain unverified with capped confidence. Unresolved contradictions keep both sides, corrections and supersession preserve history, and consolidation only merges records with the same identity and normalized content while retaining recoverable provenance.
- Explicit chat `remember this:` notes and authenticated `/memory/personal*` writes are the automatic acquisition paths; ordinary conversation turns are not promoted. Retrieval is budgeted, entity/project/recency/confidence aware, defaults to current records, and opts in to unverified/historical/contradicted/expired/sensitive data. Owner and agent access share one visibility check; agents never receive private or sensitive records, and project-scoped records require an explicit project. Chat places the permitted context in a labelled system message through `NovaBrain._build_chat_messages`. Eleven routes bring the API reference to **445 routes**; all are authenticated and `no-render` until a panel is authorized.
- Application seams: chat personal context, memory recall/acquisition, agent task metadata plus `SpecialistPipeline` context, Phase 29 plan/run context, Phase 30's ordinary request path, and Phase 31 `retrieve_skills_with_context`. Existing approval-token, permission and audit gates are unchanged; no new execution authority was added.
- Verification on this machine: Phase 32 suite **37 passed** (32 memory + 5 HTTP); memory/Phase 31 **37 passed**; API contract/reference **11 passed, 445 subtests passed**; Phase 29/30 **65 passed**; agent pipelines **139 passed, 89 subtests passed**; filtered web API **2 passed**; live A–G **48 checks, 0 failed** against real application instances and SQLite. Benchmark: write mean 8.048 ms, retrieval mean 0.505 ms, graph 0.027 ms, SQLite 73,728 bytes, RSS ~89.6 MiB. Targeted mypy is clean for the memory package and API/agent modules; the only app error is the pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call. `docs/API.md` is in sync; `git diff --check` is clean.
- Limitations recorded, not hidden: retrieval is deterministic lexical/entity/graph scoring rather than embedding-based synonym matching; connected-app/document ingestion is an explicit source API, not a new connector; consolidation is unit-verified on real SQLite rows (the public duplicate door normally prevents duplicate pairs); live restarts are application-process restarts, not an OS reboot or multi-hour soak; no personal-memory UI exists; Phase 28/29/30 integration is verified at the real application seam and regression level, not by a new live multi-agent/computer-operation workflow. Report: [PHASE32_REPORT.md](PHASE32_REPORT.md); guide: [PERSONAL_KNOWLEDGE.md](PERSONAL_KNOWLEDGE.md). No commit or push.

## Phase 31 — Transfer Learning & General-Purpose Skills (2026-11-13)

- Extended the existing `novacontrol/skills` package (the original `FunctionSkill`/`SkillRegistry` remains) with a versioned, evidence-based library: `Skill`/`SkillStep`/`SkillInput`/`SkillReliability`/`SkillEvidence`/`SkillExecution`, a token-indexed `SkillCatalog`, `SkillAcquisition`, `SkillTransfer`, `SkillComposer` and `SkillService`. No second skill registry, planner or execution engine was created.
- Acquisition needs two independent verified observations (or a demonstration plus a verified execution), rejects mixed procedures and records observation/agent provenance. Retrieval ranks lexical relevance, reliability and compatibility, and Phase 27 validated recommendations re-rank preferred/discouraged tools with strategy and evidence ids named. Adaptation rewrites target words, tools, environment and the input contract in one pass, creates an `ADAPTED` version with zero inherited reliability, preserves the source, and records every change. Composition checks dependencies, cycles, inputs, duplicate outputs, tools and permissions, then returns an ordered plan. Execution routes each step to the existing tool/request/desktop/browser/agent path; permissions and single-use device tokens remain in force; checkpoints skip verified steps.
- Persisted as the `skills` state-store namespace, exposed as `status()["skill_library"]`, 15 API routes (`/skills*`, including promote and composition execution), and Phase 30 `agent="skill:<id>"` tasks with `metadata["skill_inputs"]`. API reference regenerated at **434 routes**. **31 phase tests passed**; HTTP skill routes **2 passed**; targeted regression **171 passed / 552 subtests passed** (202 / 552 with the phase suite); live scenarios A–F **32 passed, 0 failed, 0 unverified** against the real application, including a real Control Panel→Character Map desktop transfer and a paused objective restored across a fresh application instance. Verification fixed examples being used as execution defaults, a phantom catalog entry after duplicate rejection, unvalidated activation/rollback paths, missing composition output binding, and the HTTP self-approval flag. New-package mypy is clean; the one app mypy error is the pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call.
- Limitations recorded, not papered over: cross-OS transfer and browser skill transfer were not run; Phase 28 collaboration has no in-pipeline skill tool; Phase 29 `ComputerOperator` is not a skill step; Phase 27 informs retrieval but does not auto-deprecate/auto-adapt; no Skills UI; performance is small-catalog only. Strict policy therefore records **PARTIAL**; report: [PHASE31_REPORT.md](PHASE31_REPORT.md); guide: [SKILLS.md](SKILLS.md). No commit or push.

## Phase 30 — Persistent Autonomy & Personal Operations (2026-11-10)

- Added the `novacontrol/operations` package as a durable objective/continuity layer over the existing schedule, task center, permission, state-store, event-bus and agent pipelines. An objective keeps its tasks, milestones, deadlines, checkpoints, approvals and notification history across restarts; `OperationsService.tick` runs the eligible work, parks sensitive tasks, and never counts an unverified run as completion. No second scheduler, task manager or agent loop was created.
- Objective lifecycle (create/edit/prioritize/deadline/pause/resume/cancel/delete), dependency-aware tasks, milestones, derived progress, verified checkpoints, sticky failed/blocked/waiting states, cycle refusal, duplicate-completion refusal, and exactly one recurrence successor per completion. The tick clock is injectable, so recurrence and deadline behaviour is deterministic.
- `OperationsMonitor` derives only real signals (approaching deadline, overdue, stalled, approval required, failed, blocked, completed, actionable, no_change); `NotificationCenter` deduplicates inside a 6-hour window, honours mute/enabled kinds, and every notification traces to stored state. Autonomy is a ceiling: `execute` still parks every sensitive task for per-task approval, and `PermissionManager` can only make that stricter.
- 15 routes (`/operations`, `/objectives*`, `/operations/notifications*`) registered in `ApiSurface` and `route_consumers`; `docs/API.md` regenerated and in sync at **419 routes**. The **Operations** tab renders the board, forms, notification rail and learning summary from those routes and re-reads after every mutation.
- Verification: Phase 30 suite **43 passed**; phase + web platform **89 passed, 462 subtests passed**; live scenarios A–G **45/45 checks** against the real application (restart/resume with no re-execution, recurrence due/duplicate ticks, deadline/overdue with dedupe, checkpoint resume with one side effect, approval then rejection, two-agent workstream with one failure recovered, and an approved desktop objective that opened Calculator and completed on the controller's verified action). A second audit pass fixed stored-`RUNNING` recovery on load, terminal-state transition guards, the no-permission-layer approval loop, and dead-ended approved desktop plans. Benchmark (100 objectives/400 tasks): create 14.59 ms, snapshot 354,406 bytes, serialise 5.6 ms, restore 8.1 ms, monitor scan 0.65 ms, notification 0.006 ms, retrieve-all 0.024 ms, RSS 80.2 MB. Targeted mypy is clean for the new package; the only remaining error is the pre-existing Phase 29 `VisionProvider.see(..., structured=True)` call at `application.py:5616`.
- Live dashboard check: created an objective through the served Operations form, saw the real card and persisted notifications, no console errors. Limitations recorded, not papered over: OS-level restart and a multi-hour soak were not performed, and the Phase 28 live agents/Phase 27 learning use remain advisory or controlled. Strict policy therefore records **PARTIAL**; report: [PHASE30_REPORT.md](PHASE30_REPORT.md); guide: [PERSISTENT_OPERATIONS.md](PERSISTENT_OPERATIONS.md). No commit or push.

## Phase 29 — Universal Computer & Device Operator (2026-11-10)

- Added the `novacontrol/computer` operator package — one-task lifecycle, device discovery, contextual references, redacted persisted history and the `ComputerOperator` closed loop — over the existing `agentcore`, desktop, browser, reliability, vision, approval, audit and model layers. No parallel agent loop was created.
- Nine `/computer/*` routes: status, devices, observe, plan, run, stop, history, history clear and reference. A run needs a server-minted, single-use, expiring token for the exact objective; the API reference is in sync at **405 routes**.
- Real desktop evidence: new Notepad window, typed/read-back text, fresh 4,631,166-byte screenshot, `Ctrl+S` saved matching content, Save As dialog detected/dismissed, Calculator opened; focus/minimize/maximize verified. Real browser evidence: local form submission, upload, 38-byte download, a cookie-protected login/session flow, and live tab open/list/switch/close. Real cancellation: 0 actions, input released, no app opened. Real file workflow: 3 files, two `.txt` files moved to `archive` with SHA-256 preserved. Live unresponsive-window probe: a native hung Win32 window was reported by production perception as `responding: false` / `has_unresponsive_window: true` and cleared after cleanup. Live system workflow: token-gated `open settings` completed with 5 observations, `Window appeared: Settings`, and final verification PASS. Bounded soak: 30 live observations over 83.37 s, 0 failures, flat RSS.
- Fixed the browser approval bypass: `ActionEngine` now routes every browser action through `BrowserAutomationController` when wired, the operator swaps/restores the browser gateway alongside the desktop one, and a denied browser action never reaches the raw runner. Also fixed: operator exceptions now persist a failed history record; plan exhaustion cannot complete without final verification; optional LLM enrichment is bounded at 8 s; history redacts `Authorization`/`Cookie`/Bearer values. Retained the earlier live-found approval-isolation fix (vision capture/guided click use a per-action override) and the Playwright download dispatch with live upload/download evidence.
- Performance: capture 575.0 ms median, OCR 1,242.5 ms, observation 2,287.2 ms, verification 0.0707 ms, Calculator launch 2,773.9 ms, RSS 105.4 MB; soak median 2,268.7 ms, max 7,164.9 ms, RSS peak 104.1 MB. Final focused tests: **298 passed, 473 subtests passed**; Phase 29 suite **22 tests**; targeted mypy **15 source files clean**; full mypy still has 7 pre-existing errors in NovaForge plus `application.py:5568`.
- Limitations recorded, not papered over: only Windows 11 and one display were physically exercised; no multi-hour soak, forced live crash, OS sleep or physical resolution change; a genuinely unexpected interrupting dialog and a live development-environment workflow were not induced; external auth providers were not used. A hung local model can still leave recovery research waiting on the configured 600 s socket timeout (optional LLM enrichment itself is bounded at 8 s). Strict policy therefore records **PARTIAL**, not PASS. Report: [PHASE29_REPORT.md](PHASE29_REPORT.md); operating guide: [COMPUTER_OPERATION.md](COMPUTER_OPERATION.md). No commit or push.

## Phase 28 — Resource and Provider Controls (2026-11-09)

- Central `TokenLedger` per collaboration accounts reported prompt/completion/total tokens by agent and subtask, including retries. `token_budget` (0 = unbounded) blocks only not-yet-started work; unreported calls stay visible instead of being charged a fabricated count.
- `ProviderPreflightChecker` checks a subtask's declared capabilities and context/output ceilings against the live provider's declared `capabilities`; an unknown ceiling is a failure, never an assumed value. Built-in Echo/OpenAI-compatible/Claude providers declare text only.
- Idempotent rate-limited retries honor `Retry-After` first, then use capped exponential backoff (`rate_limit_backoff_max_seconds`), with every decision recorded in `task.backoff_events`.
- Hardware-aware scheduling reads a live `ResourceGovernor.assess()` or monitor probes and lowers the semaphore limit (critical → 1, tight → 2); no reading reports `level="unmeasured"` and keeps the policy limit.
- `tests/test_multi_agent_collaboration.py`: **61 passed** (15 new focused control tests included). No commit or push.

## Extra 4 — Intelligent Thinking Orbs (2026-11-04)

- Four real canvas placements — main Chat (216 px), Explore (48 px), voice (74 px) and active task (44 px) — share ONE `activity-state.js` adapter fed by the existing `/events/stream` SSE bus, `run()` lifecycle, Web Speech events and `/status.app.tasks`; no new backend event, route, planner or agent loop.
- Live-verified in the served web workspace: a real Chat request moved through tool selection to a Tokyo answer; two Explore runs followed the real research stages and ended with **“Research complete / The research report is ready.”**; the task scope ended completed with the real request and settled to idle. Four instances averaged **0.476–0.488 ms per draw** over 1,613–3,254 frames (max 6.4 ms; DPR capped at 2).
- **PARTIAL, stated honestly:** the first voice attempt reached **Listening** for ~1.5 s, but this preview then blocked the microphone/speech service, so no completed spoken request is claimed. The before/after long-task window is invalid because the embedded preview suspended `requestAnimationFrame` (1 frame in 5 s); the per-draw cost is measured, total CPU savings are not. Cancellation/tool failure are unit-tested, not live-run.
- Full report with 17 acceptance areas, event mapping, defects found and screenshots: [EXTRA4_THINKING_ORBS_ACCEPTANCE_REPORT.md](EXTRA4_THINKING_ORBS_ACCEPTANCE_REPORT.md). Final combined regression: **169 passed, 512 subtests passed, 457 warnings**. No commit or push.

## Completed Foundation Work

- Repository metadata and dependency declaration
- Source package layout for all requested modules
- Core event bus
- Runtime module contract
- Runtime lifecycle coordinator
- Configuration loader
- Security approval primitives
- FastAPI application factory scaffold
- Architecture, development, plugin, and phase documentation
- Unit tests for configuration, events, runtime, and security

## Completed Core Engine Work

- Runtime service container
- Durable JSONL event journal
- In-memory event journal
- Retry policy helper
- Lifecycle error handling
- Event handler delivery error policy
- Runtime health diagnostics
- Unit tests for diagnostics, journaling, retry, and services

## Completed Memory Work

- Conversation, project, knowledge, short-term, and long-term namespaces
- Typed memory records
- In-memory memory store
- SQLite durable memory store
- Memory manager for remember, recall, retrieve, summarize, and cleanup
- Event-driven memory runtime module
- Vector index interface and local hashing index
- Extractive summarization
- Unit tests for storage, persistence, retrieval, summarization, events, and vector search

## Completed Tool System Work

- Tool schemas and typed parameters
- Tool registry
- Callable tool adapter
- Tool executor with validation
- Permission-to-approval enforcement
- Deny-by-default sensitive tool behavior
- Event-driven tool runtime module
- Unit tests for registration, execution, validation, approval, denial, and events

## Completed Agent Work

- Agent roles for all requested specialized agents
- Deterministic specialized agent implementations
- Coordinator routing by task intent
- Agent registry
- Agent message bus and history
- Event-driven agent runtime module
- Unit tests for routing, delegation, messaging, events, and duplicate protection

## Completed Planning Work

- Clarification policy
- Goal decomposition
- Dependency-aware plan steps
- Workflow executor
- Step retry recovery policy
- Event-driven planning runtime module
- Unit tests for decomposition, clarification, dependency execution, retry, and events

## Completed Desktop Automation Work

- Desktop action and workflow models
- Approval-gated desktop automation controller
- No-op desktop runner for safe default behavior
- Application launch planning
- Script execution planning
- File organization planning
- Automation audit log interface and in-memory implementation
- Event-driven desktop automation module
- Unit tests for denial, approved mock execution, planning, audit logging, and events

## Completed Browser Automation Work

- Browser action and workflow models
- Browser runner adapter interface
- Safe no-op runner
- Navigation workflow
- Extraction workflow
- Form-fill workflow
- Web app test workflow
- Approval policy for sensitive browser actions
- Event-driven browser automation module
- Unit tests for denial, safe extraction, approved execution, and events

## Completed Vision Work

- OCR result model
- Screen understanding model
- Window detection model
- Image understanding model
- Document understanding model
- Vision processor interface
- Dependency-free baseline vision processor
- Event-driven vision runtime module
- Unit tests for OCR, screen understanding, document sections, image labels, and events

## Completed Explore Work

- Online search provider interface
- DuckDuckGo Lite search provider
- Video provider interface
- YouTube related video search link provider
- Clear explanation generator
- Explore report model with sources, videos, learning path, and follow-up questions
- Event-driven Explore runtime module
- CLI command: `python -m novacontrol explore "your topic"`
- Unit tests for report creation and events

## Completed Voice Work

- Speech transcript model
- Text-to-speech request and result models
- Wake word result model
- Conversation state management
- Speech recognizer adapter interface
- Text-to-speech adapter interface
- Wake word detector adapter interface
- Dependency-free speech recognizer baseline
- Safe text-only TTS baseline
- Keyword wake word detector
- Interruptible conversation manager
- Event-driven voice runtime module
- CLI demo: `python -m novacontrol demo phase10`
- Unit tests for transcription, wake word detection, interruption, and events

## Completed GUI Work

- Dashboard tab model
- Dashboard state model
- Dashboard view model
- PySide6 GUI launcher
- Chat, Explore, Tasks, Memory, Projects, Plugins, Settings, Logs, and Performance tabs
- Explore tab connected to the Explore backend
- CLI dry run: `python -m novacontrol gui --dry-run`
- CLI demo: `python -m novacontrol demo phase11`
- Unit tests for dashboard state and Explore tab availability

## Completed API Work

- API route metadata
- Bearer-token authenticator
- REST health endpoint
- REST status endpoint
- REST planning endpoint
- REST Explore endpoint
- REST plugin endpoint scaffold
- WebSocket event endpoint
- CLI demo: `python -m novacontrol demo phase12`
- Unit tests for authentication and route metadata

## Completed Plugin Marketplace Work

- Plugin manifest model
- Plugin capability model
- Plugin install record model
- Plugin discovery from `plugin.json`
- Plugin repository interface
- In-memory plugin repository
- Permission approval for sensitive plugin installation
- Trust, enable, and disable lifecycle
- Event-driven plugin marketplace module
- CLI demo: `python -m novacontrol demo phase13`
- Unit tests for manifests, discovery, denial, approval, enablement, and events

## Completed Performance Work

- Metrics registry
- Metric samples
- TTL cache
- Sync and async profiler
- Async load-test harness
- CLI demo: `python -m novacontrol demo phase14`
- Unit tests for metrics, cache expiration, profiling, and load testing

## Completed Release And App Bootstrap Work

- Release readiness checker
- Deployment and release runbooks
- Integrated `NovaControlApplication`
- Integrated CLI command: `python -m novacontrol ask "your request"`
- Runnable demos through Phase 15
- Remaining baseline modules implemented: skills, scheduler, projects, knowledge, automation, integrations

## Completed Staged-Build Verification (Phases 1–7)

- All seven staged objectives re-derived from the code and the docs, then driven through `handle_request`/`run_plan` with no local model installed
- Phase 2 context resolution reaches execution: "open it" after "open chrome" plans `open chrome`, and a named close ("close it") plans the graceful window close instead of a shell command
- Phase 4's own example now has an executor: `run_tests`/`run_command` steps locate the project, recognise its runner, run exec-form with a timeout, capture the output tail, and report the exit code to the verifier — gated on explicit approval of the step id
- Four CI checks confirmed locally: tests on Python 3.12/3.13 (1594 passed / 12 skipped, 1665 subtests), `docs/API.md` sync, and mypy in both platform views (217 modules)
- Residuals recorded in `DEVELOPMENT_LOG.md` §25: file operations understood but unwired, the legacy-classifier fallback still able to plan a literal reference, `nlu.model` reporting the provider name, and real VLM answer quality untestable without a vision model

## Completed Reliability, Recovery and Safety (Phase 8)

- New `novacontrol/reliability/` package: `VerificationEngine`, `RecoveryEngine`,
  `TaskStateMachine`, `TaskController`, `PermissionManager` — each extending an
  existing abstraction (`DeterministicVerifier`, `RecoveryAdvisor`, `ToolMetadata`,
  `core.security`) instead of replacing one
- Verification: the step's own check wins, then a per-tool strategy, then the check
  the action implies (`write_file` → the file exists, `open_application` → the process
  is there); window/network probes are injectable and report "cannot tell" rather than
  a failure; `VerificationResult` gained `success`/`verifier`/`expected_state`/`actual_state`/`confidence`/`error`/`metadata`, additively
- Recovery: bounded by the plan's retry policy (hard ceiling), never repeats a
  destructive or external action, asks a person for a denial instead of retrying into
  it, offers registered or built-in alternatives only for a structural missing
  dependency, and reports an unverifiable run as executed-and-unconfirmed
- Task control: eleven formally checked states (an illegal transition raises rather
  than overwrites), whole-phrase pause/resume/cancel, and cooperative cancellation
  honoured at checkpoints so nothing in flight is killed and a paused task keeps its state
- Permissions: one ordered layer (declared → tool metadata → action verb → LOW) that
  reports its source, with destructive/external/irreversible rules and an executor
  collaborator that puts an undeclared high-risk tool to a person
- Also fixed the CI failure at `9bfe82b`: the vision refusal now names the file when the
  file itself cannot be read, instead of reporting a text gap that depended on whether
  the host had a vision model installed
- Verified against the phase's own specification by driving every clause through the
  application (`tests/test_reliability.py::ApplicationReliabilityWiringTests`, 34 tests),
  including the specification's own "Open VS Code" example in all three readings
  (verified / failed / nobody can tell)
- Four defects fixed there, recorded in `DEVELOPMENT_LOG.md` §27: cancelling a *parked*
  task crashed the runner with a transition error instead of `TaskCancelled`; `resume`
  reported a continuation for a task whose cancellation was already pending; a step that
  failed its check reported `verification_result: "not_run"` because the failing
  verification was dropped on the way out; and the risk layer denied a plain read —
  `installed_applications` (declared LOW, read-only) derived MEDIUM from the letters of
  "install" in its *name*, which outranked the tool's own declaration
- Gates: **1703 passed / 12 skipped** (1678 subtests), mypy clean in both platform views
  (223 modules), `docs/API.md` in sync, ruff cleanup with no new findings

## Completed Internal Event Bus and Capability Registry (Phase 9)

- Extended the existing `core.events.EventBus` rather than adding a second one: a typed
  `EventType` vocabulary of all twenty-two lifecycle events, a payload schema each event
  is VALIDATED against at the publisher, a bounded in-memory history (`recent()`), and an
  `emit()` door that cannot raise because a subscriber failed
- Published from the live path and covered by tests: `intent.detected`,
  `context.resolved`, `decision.created`, `plan.created`, `task.started`/`paused`/
  `resumed`/`cancelled`/`completed`/`failed`, `tool.selected`/`started`/`completed`/
  `failed`, `verification.started`/`completed`, `recovery.started`/`completed`,
  `model.loaded`/`unloaded`, `vision.started`/`completed`
- Correlation comes from a context variable holding the request being served, so a tool
  call or a check three layers down carries the REQUEST's id; the task state machine's
  observer, the tool executor and the plan executor each take one injected observer or
  sink, so no component has to know the bus exists
- Extended the existing `CapabilityRegistry`: the twelve metadata fields the
  specification names, three sources (declared verbs, projected tools, application
  actions), availability MEASURED against this machine (a missing model or tool is
  UNAVAILABLE with the reason; an unprobeable requirement is UNKNOWN, never "available"),
  and a real gap declared as one (`system.reason`)
- Discovery answers "what capabilities are available for this task?": ranked with the
  evidence for each score, filters for intent/category/tools/models, unavailable matches
  only when asked for, and it executes nothing
- The DecisionEngine reports the matched capability id and its availability beside its
  route; the ToolSelector reports availability on every candidate and `degraded` on a
  choice this machine cannot run yet — neither re-routes on it, because availability is a
  property of the machine, not of the request
- New additive API routes `/capabilities` (the whole inventory) and
  `/capabilities/discover`; `docs/API.md` regenerated
- Eight defects found by driving the phase through the application and fixed, recorded in
  `DEVELOPMENT_LOG.md` §28: `tool.selected` never fired because its payload key shadowed
  the envelope's `source` (and the selector hid the raise); `vision.started` had the same
  collision plus an announcement made before the question existed; the "task names this
  capability" ranking rule never fired for dotted ids; a capability metadata row enriched
  a capability nothing registers; the tool inventory was a boot snapshot; the selector
  reported nothing about availability; a latent `AttributeError` on a capability with no
  intent; and `_HANDLERS` was a CLASS-level dict, so one test's injected handler
  re-routed every other application in the process
- Gates: **1796 passed / 12 skipped** (1686 subtests), mypy clean in both platform views
  (223 modules), `docs/API.md` in sync (68 routes), ruff at or below the pre-existing
  baseline on every touched file

## Completed Plugin SDK (Phase 10)

- Added the stable `Plugin` interface the phase asks for: identity (`plugin_id`,
  `name`, `version`, `description`, `author`), what it contributes (`capabilities`,
  `tools`), what it may touch (`permissions`, `risk_level`, `required_capabilities`,
  `external_services`, `filesystem_access`, `network_access`), how it is configured
  (`configuration_schema`), and the five lifecycle hooks (`load`, `initialize`, `enable`,
  `disable`, `shutdown`) — every hook defaulted, so a plugin implements only what it has,
  and every declaration mirrored into the existing `PluginManifest`
- Added `PluginManager`: discovery of plugin directories (`plugin.json` + `plugin.py`,
  imported by file location), validation of every declaration BEFORE anything runs
  (identity, version shape, core version, capability kinds, duplicate names, tool-name
  collisions, permission-scope honesty, configuration schema), the lifecycle walk, status
  exposure (`PluginRecord` with status, error and approval id) and bulk operations that
  stop at nothing
- Failures are contained, and that is the phase's headline promise: an un-importable
  module, a raising `load`, a raising `enable` and a raising `shutdown` each become a
  FAILED record with the exception named plus a `plugin.failed` event, and every other
  plugin in the same `enable_all()` call still enables. A plugin's mistake is never an
  exception the process has to survive
- Security is the centralized one: the plugin's declarations are registered with the
  existing `PermissionManager` (per plugin and per tool), the policy decides whether a
  person must be asked, and the same `ApprovalGateway` the device actions use is asked
  before `enable` runs — refused means `status="denied"`, nothing registered, and the
  plugin still loaded so the approval can be retried. A plugin whose code claims more
  than its `plugin.json` (extra scopes, lower risk, undeclared network/paths/services) is
  rejected at discovery
- Registration goes where the system already looks: tools into `ToolRegistry` and tool
  metadata into `ToolCatalog` (so the selector finds them), capabilities into the Phase 9
  `CapabilityRegistry`, and each tool's declaration into the permission layer so a plugin
  tool is gated exactly like a core one. All three gained an `unregister` so a disable or
  an unload withdraws what the plugin contributed
- Six `plugin.*` lifecycle events joined the typed vocabulary in `core/events.py`
  (`plugin.loaded`/`initialized`/`enabled`/`disabled`/`unloaded`/`failed`, payloads
  validated), published through the non-raising `emit()`; the marketplace's enable/disable
  events publish the same `plugin_id` field so one subscriber reads both publishers
- Three minimal examples (`SystemPlugin`, `DeveloperPlugin`, `BrowserPlugin`) that
  duplicate no core behaviour, and a runnable demo (`python -m novacontrol demo
  phase10_sdk`) that enables all three and shows the deliberately broken one failing while
  the rest keep working
- Four defects found while building and fixed, recorded in `DEVELOPMENT_LOG.md` §29: a
  shared class-level failure list would have leaked one manager's failures into another's
  events; the plugin's *id* was being passed to the permission layer as the ACTION, so
  `recorder` was derived from the verb "order" as CRITICAL and every low-risk plugin was
  denied; the rejection path created its failure coroutine without awaiting it; and a
  DENIED plugin could never be enabled later because the walk back to the security gate
  did not include that state
- Verified against the phase's own specification by driving each clause through the real
  manager and the demo (`tests/test_plugin_sdk_verification.py`, 30 tests), which found
  twelve more defects — all fixed and pinned by the test that caught each one, recorded in
  `DEVELOPMENT_LOG.md` §30: a plugin whose declarations could not be read (empty version,
  `capabilities = None`, a tool with no schema) RAISED out of `register()` instead of
  becoming a rejected record; discovery could overwrite a working plugin's record with a
  rejection when two names slugged to one id, and a second plugin claiming a taken id
  silently replaced the record; tools and capabilities were recorded only on success, so a
  failure on the second one left the first registered with nothing to withdraw it; unload
  dropped the plugin instance, making the UNLOADED state `load()` accepts unreachable
  ("the plugin was rejected before loading"); `configure()` refused only ENABLED plugins,
  so configuring a loaded or disabled plugin silently did nothing; `required_capabilities`
  was declared and never checked; a configuration default contradicting its own declared
  type became a load failure instead of a rejected schema; a `plugin.json`/code version
  mismatch and a code-declared configuration field the manifest never declared were both
  accepted; `BrowserPlugin` raised out of a tool on an out-of-range port; and
  `NovaControlApplication.stop()` left plugins running after the app stopped
- Two more defects were found later, in the cross-phase pass of §37: `enable()` did
  not accept the DISABLED state, so the `enable again after disable` transition the
  lifecycle guide draws was a silent no-op, and `_withdraw` took back a disabled
  plugin's tools, catalogue entries and capabilities but left its permission
  declarations on file — the same stale state the phase's own rationale rejects
- Gates: **1847 passed / 12 skipped** (1686 subtests), mypy clean in both platform views
  (229 modules), `docs/API.md` in sync, ruff at or below the pre-existing baseline on
  every touched file

## Completed Local Knowledge & Project Awareness (Phase 11)

- Implemented the pipeline as the shape of the code: **ingest → chunk → index →
  retrieve → rerank → context**. `extract.py` reads text, Markdown, documentation
  and code directly (encoding fallbacks, a NUL-byte binary sniff) and PDFs through
  whichever of `pypdf`, `PyPDF2`, `PyMuPDF`/`fitz`, `pdfminer.six` is installed —
  falling back to a standard-library reader that decodes Flate content streams and
  pulls text-showing operators — with an unreadable document reported as skipped and
  a reason rather than indexed as garbage
- `chunking.py` respects the structure that exists (Markdown headings, top-level code
  definitions, prose paragraphs), carries the heading PATH a chunk needs to be
  understood, and removes the heading LINE it would otherwise repeat — the fix that
  stopped every excerpt (and its token cost) from being doubled
- `index.py` fuses BM25 (always available, no model, no network) with optional
  embedding vectors over the same chunks, reports every hit's evidence (`terms:`,
  `bm25=`, `embedding=`), refuses to score a query against vectors from a different
  backend, and updates strictly per source, so re-ingesting one file never rebuilds
  the index and a stale chunk can never be retrieved
- Local-first and model-free by construction: the default backend is the
  dependency-free hashing embedder, `use_embedding_model` accepts any `Embedder` and
  REBUILDS the stored vectors so two backends never mix, `release_embedding_model`
  gives it back, and a provider that fails or has no model is treated as
  unavailable — the lexical signal answers regardless
- Sources carry `source_id`, `source_type`, `path`, `project`, `content_hash`,
  `version`, `chunk_count`, `bytes`, `indexed_at` and `metadata`; chunks carry
  `<source_id>:<ordinal>`, their line range and heading. Identical bytes are
  UNCHANGED for the cost of one hash, an edit replaces exactly that source's chunks
  and bumps its version, and a taught article joins the same index as a NOTE source
- `ProjectContext`/`ProjectDetector` read the active project — root, repository,
  branch, language, framework, configuration, recent files, recent errors, test
  status, active task — from the workspace and write nothing (asserted by comparing
  the tree byte-for-byte before and after a detection)
- The context budget spends itself best-first with source priority, recency,
  near-duplicate detection and a per-source cap, cuts a first hit that does not fit
  rather than dropping it, and reports `tokens`/`budget`/`considered`/`omitted`/
  `truncated` so a short answer cannot be mistaken for a complete one
- Reachable three ways: the `knowledge_search`, `knowledge_ingest` and
  `project_context` tools (the two that read the disk declare `filesystem:read`),
  the `KnowledgeModule` request/reply events, and `search_knowledge` /
  `ingest_knowledge` / `project_context` / `knowledge_context` on the application;
  the index persists with the rest of the state and is restored on boot
- The typed vocabulary gained `knowledge.indexed` and `knowledge.retrieved` (with
  validated payloads), completing 24 lifecycle events
- 52 tests in `tests/test_knowledge_rag.py` walk the phase clause by clause: ingesting
  a typed tree, PDF and skip paths, metadata, duplicate prevention, incremental
  re-indexing, project detection and the no-writes guarantee, ranking by project and
  kind, deduplication, the per-source cap, a tight budget, the no-embeddings
  fallback, the tools, the module's correlated events, persistence and the
  application wiring
- Defects found by driving the phase through its own code and fixed: a branch named
  `feature/timeouts` was reported as `timeouts` (the last path segment instead of the
  ref minus its namespace); a chunk cut to fit the budget kept its ORIGINAL token
  count, charging the budget for text that was never sent; a Markdown block repeated
  its own heading line under the path prefix; and `render_context` read `path` off
  the chunk instead of the hit, which is an `AttributeError` the first time a hit
  has no source
- Gates: **1899 passed / 12 skipped** (1686 subtests), mypy clean in both platform
  views (237 modules), `docs/API.md` in sync, ruff at or below the pre-existing
  baseline on every touched file

### Phase 11 verified against its own specification

- `tests/test_knowledge_rag_verification.py` (45 tests) drives every clause of the
  phase through the real manager, index, detector, tools, module, brain and
  application: the named pipeline stage by stage, every source kind (text,
  Markdown, documentation, code, note, and a PDF read by the standard-library
  reader on an installation with no PDF library), the local-first rules (no model
  at boot, a backend that refuses to embed loses only its own signal), the tracked
  source fields, duplicate prevention, incremental updates including deletion,
  the eleven project fields the phase lists, the worked example end to end, the
  no-writes guarantee, ranking by project and kind, deduplication, the budget,
  and the last arrow — the context reaching the model
- Eight defects found and fixed, each pinned by the test that caught it:
  **project-scoped retrieval filtered CHUNK ids against SOURCE ids**, so a scoped
  search returned nothing at all; deduplication ran BEFORE the priority weighting,
  so a duplicate from another project could knock out the active project's copy;
  the project header of a context was neither budgeted nor counted, and per-hit
  labels were not charged, so `tokens` under-reported what was sent; a directory
  ingest stopped silently at its file cap; a missing or blank path was reported as
  an unsupported file type (and `Path("")` is the current directory, so the naive
  reading of a blank argument was "index this entire tree"); `search`'s docstring
  promised deduplication it did not perform; and a **deleted** file's chunks
  stayed retrievable forever
- Added `prune_missing(root)` — the other half of an incremental update — plus
  `ingest_path(..., prune=True)`, `max_files_per_tree` with a REPORTED cap, the
  `PRUNED` ingest status, and the `CONTEXT → LLM` arrow (`BrainRequest.knowledge`
  as its own labelled system message, and `answer_with_knowledge(question)`)
- Gates after the fixes: **1944 passed / 12 skipped** (1686 subtests), mypy clean
  in both platform views (237 modules), `docs/API.md` in sync, ruff clean on the
  new files

## Completed Specialized Agents (Phase 12)

- The phase's two rules are the same rule, and the implementation says so: **one
  pipeline, many specialists**. `agents/pipeline.py` is the only loop a specialist
  runs — **NLU → Context → Decision → Planner → Tool Selection → Execution →
  Verification → Recovery** — and a specialist is a set of stage hooks on it
  (`decide`, `plan`, `execute`, `verify`, `recover`, `report`). Interpretation,
  context assembly, permission checks, the execute/verify/recover loop, event
  publication and the verdict belong to the pipeline, so two specialists cannot
  drift apart in how careful they are
- No new framework, and no new components: NLU is `TaskInterpreter`, Context is the
  Phase 11 knowledge engine (`context_for`) plus the specialist's own cheap local
  facts, Tool Selection is the Phase 8 `PermissionManager` plus the build's approval
  gateway plus the live tool registry, Verification reports the Phase 8
  `VerificationResult` vocabulary and Recovery the `RecoveryStrategy` one, and a run
  publishes the Phase 9 typed lifecycle events (`task.started`, `intent.detected`,
  `context.resolved`, `decision.created`, `plan.created`, `tool.*`,
  `verification.*`, `recovery.*`, `task.completed`/`failed`) with the request's
  correlation id
- Every run records all eight stages **in order**, including a run that ends early,
  so a stage that FAILED is never confused with a stage that never happened; a stage
  with nothing to do is `SKIPPED` with its reason, and a survivable failure (an index
  still building) degrades to SKIPPED instead of failing the run. A hook that raises
  is contained: the stage is recorded FAILED and the run still ends with a report
- **Success is never claimed without verification.** The pipeline refuses to report
  COMPLETED unless a step was verified PASS, the verdict comes from where each step
  ENDED UP rather than from every attempt (a retry that worked is a success with a
  story), and a step that completed but produced nothing observable is INCONCLUSIVE,
  never a pass
- **The developer agent** (`DeveloperAgent`, role CODING) covers the phase's whole
  responsibility list: `SelfImprovementEngine.inspect()` for repository inspection,
  `ProjectDetector` plus a bounded top level for project structure, a local lexical
  code search, the bug log and project context for open errors (an unreadable log
  costs only the errors), `SelfImprovementEngine.plan()` for a proposal that states
  `writes_require_approval`, `apply_changes()` for a write and a command runner for
  the tests, both behind the risk layer, failure reproduction plus name-not-guess
  diagnosis, read-only-by-default git, and verification of what was written by
  comparing the bytes on disk with the proposal plus the test tally
- Test output is counted, not eyeballed: pytest (`3 passed, 1 skipped`) and unittest
  (`Ran 5 tests` + `OK (skipped=1)`) are both parsed from the run's own output, and a
  run with **no tally at all** is not a pass — that is the quiet failure mode where a
  collection error exits zero and an agent reports success after running nothing. A
  debug run inverts the expectation deliberately, and a suite that passes when a
  failure was reported is verification FAIL
- Recovery is bounded and reasoned: one retry for a transient test failure, ABORT for
  a missing dependency (retrying cannot install it), for a failed write (a
  half-written file is not a state to re-run into) and for a repository command, with
  a finite retry budget and a separately capped execution queue
- **Git operations** are read back word by word instead of guessed from the verb:
  flags, revisions, paths, URLs and the remote/branch names the workspace actually
  has (read from `.git/config`, `.git/HEAD`, `.git/refs/**` and `packed-refs`, no
  subprocess) are passed as argv, quoted values are kept whole, English glue is
  recorded as UNUSED and reported, and a word that cannot be shown to be a git
  argument is UNREADABLE — which refuses a **mutation** unrun rather than reshaping
  it into a different command
- **The research agent** (`ResearchAgent`, role RESEARCH) covers its list: the query
  frame for the question, web-vs-local source selection (honouring `allow_web` and an
  offline request), the **existing** `ExploreService` for search, `build_evidence`
  over the page text it already read, per-source comparison with a cross-source
  agreement figure, conflict detection, claim-based synthesis, 1-based citations and
  the evidence/inference labels. Conflicts are only reported where two sources
  demonstrably discuss the same thing (vocabulary overlap by Jaccard or containment)
  and disagree in a checkable way (negation, figure, antonym); `verify_citations`
  fails the step on an evidence claim without a citation, a citation index with no
  matching source, or an inference with no basis, so a fabricated reference cannot
  survive
- Both specialists register in the SAME `AgentRegistry` the coordinator, the agent
  bus and the chat path already dispatch through, `prefer=True`, replacing the
  deterministic stub for their role while the stubs stay for the roles nobody
  implements. Authorization is a per-RUN pipeline (`agent.clone(pipeline)`,
  `developer_task(goal, authorize=True)`), never a flag on shared state
- Surfaces: `developer_task` / `research_task` / `specialist_agents` on the
  application, the coordinator and `AgentModule`, and
  `python -m novacontrol demo phase12_agents`. New doc: `docs/SPECIALIST_AGENTS.md`
- 63 tests in `tests/test_specialist_agents.py` cover the phase's nine required areas
  (routing, project context, repository inspection, test execution, failure recovery,
  research routing, source handling, citation preservation, permission enforcement)

### Phase 12 verified against its own specification

- `tests/test_specialist_agents_verification.py` (76 tests) walks the requirements
  text and drives every clause through the real specialists, asserting the MECHANICS
  of each stage rather than that a stage is named: NLU really is the interpreter,
  Context really is the Phase 11 engine (and degrades when it breaks), Tool Selection
  really is the risk layer reading the agent's own declarations and refusing a tool
  this build does not have, Verification really is the Phase 8 vocabulary, Recovery
  really is the strategy vocabulary, every stage is recorded even when a run stops
  early, and the events arrive in the phase's order with the request's id
- Eleven defects found across the implementation pass and this one (a twelfth — a
  skipped step making the execution stage read FAILED while the run completed — came
  from the cross-phase pass of §37), each pinned by the test that caught it.
  **Git arguments were silently discarded**: `git diff HEAD~1 --
  src` ran a bare `git diff`, `git remote add …` ran `git status`, and
  `git branch -D feature/x` — whose verb was on a read-only list — was classified as a
  **read**, which is the dangerous shape: a deletion the classifier called a read. A
  step that never ran was reported as a **verification FAILURE** while recovery, for
  that same step, said there was nothing to recover — two stages disagreeing about one
  non-event; it is now INCONCLUSIVE with a SKIPPED verification stage. "is X faster
  than Y?" was not read as a comparison, so the run reported agreement it never
  measured. A failed `synthesize` was retried although its inputs cannot change. The
  test command was hard-coded to pytest, so "run the tests" in a Node project ran a
  command that cannot exist (the runner is now recognised from the project — npm, or
  this interpreter's pytest — and the application's own helper delegates to the same
  function). And an agent's own refusal was read back as the diagnosis of a failure:
  a refused debug run now records its `diagnose` step SKIPPED with "no failing output
  was recorded to diagnose" and the report carries no `diagnosis` key.
  Earlier in the phase: a recovered run was still reported FAILED, the
  `src/<package>` layout was hard-coded to this repository's own `src/novacontrol`, a
  comparison frame needed two nouns, and a skipped step was retried
- Also fixed on the way: the configured test command was round-tripped through a
  display string and re-split, which breaks the moment a path contains a space, and
  the comment on the write path's second approval gate claimed a default that
  refuses when it deliberately mirrors the gate that already decided
- All **four CI checks** confirmed locally on the frozen tree, exactly as the
  workflow runs them: `pytest tests/ -q` — **2082 passed / 12 skipped** (1773
  subtests); `python scripts/generate_api_reference.py --check` — `docs/API.md` in
  sync; `python -m mypy src` and `python -m mypy src --platform win32` — clean in
  both platform views (240 modules). Ruff (not a CI gate) is clean on the new
  files, with the pre-existing E501 baseline elsewhere untouched

## Completed Scheduler, Automation and Audit Trail (Phase 13)

- `automation/` owns **WHEN** a stored request runs and performs nothing itself. An
  `AutomationEngine` stores one request plus a `Schedule` and hands the text to an
  injected runner — in this application `handle_request` — so a scheduled task
  travels the same intent → decision → plan → tool selection → permission →
  execution → verification path a spoken request does. There is no second execution
  path and no way for the scheduler to act on its own
- `Schedule` is a frozen value with a `ScheduleKind` (`once`, `interval`, `daily`,
  `weekly`) whose constructor refuses ambiguous combinations, and `next_after`
  always returns a strictly **future** occurrence: a machine asleep over a daily
  job's hour gets ONE next run rather than a burst of catch-up runs, and intervals
  compress missed occurrences the same way. `parse_schedule` returns `None` when the
  wording states no time — a request that merely *mentions* a schedule is never
  auto-executed, and creation still travels the whole pipeline — and `strip_schedule`
  removes the scheduling phrase from the request that will later be RUN, so a run
  cannot re-schedule itself
- Only approved tasks are armed: creation stores `pending_approval` and disarmed,
  `approve` is the only way in, and `enable` refuses a task that was never approved.
  The permission layer is asked at the moment of the run (under the declared HIGH
  `automation.run` scope), not only when the task was armed, and with no permission
  layer wired the run is **refused** — "no gate" is not permission
- A `denied` run or an unmet **named** condition is not a failure and does not
  increment the failure count; a denial disarms the task instead of retrying into
  the same refusal. Failures are counted and bounded: at the configured limit the
  task disables itself, and a runner that raises is a recorded failure rather than a
  crashed loop. Conditions are named checks (`always`, `path_exists`, `tests_pass`),
  never stored code
- The tracked state is exactly what the phase asks for — `automation_id`, request,
  schedule, status, next and previous execution, failure count, enabled,
  permissions, created timestamp — plus a bounded run history, and it survives a
  restart
- `audit/` records one request or one scheduled run end to end: task id, timestamp,
  request, automation id and source, route, intent, the decision, the plan joined to
  what each step ended up as, tools, actions, verification (what was checked *and*
  what was not), failures, recovery, model, provider, latency, resources and the
  permission decisions — and **no chain-of-thought**, because a free-text reasoning
  field would be the largest privacy surface in a long-kept, widely-read file. A
  test pins that absence
- Privacy is a property of the code path: redaction happens **on the way in**
  (private-key blocks, `Authorization` headers, bearer tokens, JWTs,
  `sk-`/`ghp_`/`xox`/`AKIA` credentials, URL-embedded credentials, `key=value`
  assignments, and secret-named mapping keys whose values are hidden whatever they
  look like), prose is deliberately left alone, the sink is local-only and the
  logger **refuses** a remotely-declared one, and retention is bounded by a period
  *and* a hard cap with explicit `delete`/`clear`. An unreadable timestamp is kept
  rather than deleted. Writing a row is best-effort: it can never fail a request
- Surfaces: application methods (`schedule_automation`, `approve_automation`,
  `cancel_automation`, `enable_automation`, `disable_automation`, `run_automation`,
  `run_due_automations`, `automation_status`, `audit_status`, `audit_entries`,
  `audit_prune`, `audit_delete`, `audit_clear`, …), plan actions (`schedule_task`,
  which stores a task disarmed unless the step is approved, and `run_automation`,
  which re-checks the run permission), ten new typed lifecycle events, a
  background ticker started by `start()`/stopped by `stop()` that ticks only after
  its sleep, and thirteen new HTTP routes (81 total, `docs/API.md` regenerated)
- Verified by driving every clause through the engine, the application, the HTTP
  surface and the request path (`tests/test_automation.py` 50 tests,
  `tests/test_audit.py` 25 tests, plus `AutomationAuditApiTests` in
  `tests/test_web_api.py`). The live probe found and fixed two real defects: the
  scheduled run read its own state from `response.data`, an attribute
  `ApplicationResponse` does not have, so every run failed with an
  `AttributeError` ("the call returned" never became a verified outcome) — the run
  now reads `response.payload`; and `POST /settings` never forwarded
  `automation_enabled` or the audit retention settings, leaving
  `apply_audit_settings` with no caller, so the two settings the phase adds were
  unreachable over HTTP and a changed retention policy was not picked up until a
  restart. Both settings now round-trip through `POST /settings` and take effect
  live. A test drives a spoken schedule *mention* through `handle_request` and
  pins that it is planned and stored pending, never executed, with the audit row
  filed as a request
- All **four CI checks** confirmed locally: `pytest tests/ -q` — **2167 passed / 12
  skipped** (1813 subtests); `python scripts/generate_api_reference.py --check` —
  `docs/API.md` in sync (81 routes); `python -m mypy src` and
  `python -m mypy src --platform win32` — clean in both platform views (246
  modules). Ruff (not a CI gate) is clean on the new files, with the pre-existing
  E501 baseline elsewhere untouched

## Completed Optimization, Resource Governance and Self-Diagnostics (Phase 14)

Phase 14 makes the build adaptive to the machine it actually runs on (the
reference machine: 16 GB RAM, an 8 GB Intel Arc, an Intel NPU, Ollama), using
runtime telemetry rather than assumptions. What was built, clause by clause:

- **14.1 Model benchmarking** (`optimization/benchmark.py`): `ModelBenchmarking`
  records one `BenchmarkRecord` per task — first-token latency, tokens/sec, total
  latency, RAM used, GPU utilization, GPU memory, NPU use where available,
  structured-output success, task success, tool-selection accuracy and failure —
  and a runner that raises produces a FAILED record rather than a missing one,
  because the failure rate is one of the figures. `compare(category)`/`best_for`
  read the measurements; **no model is hard-coded as best**, and an unmeasured
  rate is `None`, never `0.0`. Storage is JSONL with a configured cap.
- **14.2 Execution modes** (`optimization/models.py`): `LOCAL_ONLY`, `BALANCED`,
  `PERFORMANCE` as policy values, with the middle one as the fallback for an
  unrecognised spelling.
- **14.3 Privacy policy** (`optimization/privacy.py`): ONE `PrivacyPolicy` with
  `allow_cloud`, `allow_external_search`, `allow_external_tools`,
  `allow_telemetry`, `allow_remote_model` and `sensitive_data_redaction`, each
  decision carrying the single control that decided it. Enforced at the ONE
  place the cloud provider is selected (`NovaBrain.set_cloud_allowed`, so
  `set_mode("cloud")` lands on the local brain when the slot is closed) and at
  the research entry (web search closed → the run degrades to local knowledge).
- **14.4 Resource governor** (`optimization/governor.py`): AMPLE/TIGHT/CRITICAL
  from free RAM, CPU, GPU utilization, GPU-memory pressure, temperature, battery
  and the resident models, with the figure behind every escalation.
  `advise_load` answers yes/no/unknown and lists what to unload; thresholds are
  configuration (`resources:` in the config file), not constants. The two
  specification examples hold: 2.5 GB free → TIGHT, prefer lightweight, release
  inactive models; high GPU-memory pressure → a vision model's load is refused
  by the fit check.
- **14.5 Model loading policy** (`models/manager.py`): the governor is injected
  as the manager's load advisor; lazy loading, keep-alive with idle eviction,
  priority-ordered eviction, a `max_resident_models` limit, and a model an
  active task is using is never evicted underneath it.
- **14.6 Task cost estimation** (`decision/cost.py`): `TaskCostEstimator`
  returns a five-band estimate with reasons, model/cloud/GPU requirements,
  estimated RAM, expected latency and tool calls. The specification's examples
  are the acceptance test — RAM usage → trivial, a large PDF → medium, build and
  test a full application → very high — and `route_hint` is a preference, never
  a gate. The estimate is attached to the decision's metadata, which the audit
  trail already stores, and a test reads it back from the audited row.
- **14.7 Self-diagnostics** (`diagnostics/manager.py`): `DiagnosticManager`
  returns one structured result per component (component, status, severity,
  message, remediation, metadata) for the whole roster the specification names,
  with `skipped` for a deliberately-off component and `unknown` for a probe this
  platform cannot answer — the NPU reports `unknown` with its reason rather than
  claiming an accelerator it cannot see. A check that throws, times out or
  returns the wrong type becomes a FAILING row; overall state is the worst that
  matters; src checks run off the event loop.
- **API**: seven new routes (`GET`/`POST /privacy`, `GET /resources`,
  `POST /cost/estimate`, `GET /diagnostics` with `?only=`, `GET`/`POST
  /benchmark`), and `POST /settings` now forwards the execution mode and the
  five controls and re-applies the policy live.
- **Tests**: `tests/test_optimization.py` (75 tests / 5 subtests) plus
  `Phase14ApiTests` in `tests/test_web_api.py` (10 tests).
- **Verified clause by clause through the real code after the build**, which
  found and fixed six gaps: Explore kept a cloud synthesis provider after the
  mode closed it (Chat went local, Explore did not) — `_apply_execution_mode`
  now re-syncs it and `set_cloud_allowed` falls back to the boot provider or
  Echo rather than leaving the cloud provider active under a relabelled mode;
  Explore and the trending pool searched externally regardless of
  `allow_external_search` — both now sit behind the policy's one predicate and
  perform no call at all when it is closed; `allow_external_tools` had no
  enforcement point — it is now enforced in `_run_plan_step` against the step
  tool's own declaration; `allow_remote_model` had no enforcement point — a
  configured remote decision provider is now wrapped in
  `PrivacyGatedDecisionProvider`; privacy decisions emitted no events —
  `privacy.mode_changed` and `privacy.denied` are now published on the one
  bus; and the resource report lacked model memory estimates while the
  diagnostic timeout was a constant — both are now present and
  configuration-driven.
- All **four CI checks** confirmed locally: `pytest` in three file groups —
  **2254 passed / 12 skipped** (1832 subtests); `python
  scripts/generate_api_reference.py --check` — `docs/API.md` in sync (88 routes);
  `python -m mypy src` and `python -m mypy src --platform win32` — clean in both
  platform views (253 source files). Ruff (not a CI gate) is clean on the new
  files, with the pre-existing E501 baseline elsewhere untouched. Details in
  [docs/OPTIMIZATION.md](OPTIMIZATION.md).
- **Phases 8–14 verified end to end across their boundaries** against one live
  application (approval → execution → verification → recovery; event isolation
  and the capability registry; a plugin enabled, gated by the risk layer and
  withdrawn; ingest → cited retrieval and project awareness; the specialists'
  eight stages including the LOCAL_ONLY research path; a scheduled automation
  through the ordinary request path and its audit row; and the whole Phase 14
  surface plus a restart). Three defects found and fixed, each pinned by a test:
  a skipped step made the execution stage read FAILED, a fully denied plan's
  execution stage claimed the run never reached it, and a disabled plugin could
  neither be enabled again (the lifecycle the plugin guide draws) nor give back
  its permission declarations. See §37 of
  [docs/DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md).

## Completed Data Collection, Evaluation and Reward Foundation (Phase 15)

**What it delivers.** `evaluation/` records what the system did, scores it, and
puts a weighted price on it — without becoming a second execution path and
without training anything.

* **`models.py`** — a versioned `AgentTrajectory`: identity, request, structured
  intent, decision, plan, execution steps, tool calls, observations,
  verification, recovery, final result, outcome, model information, latency,
  resources, feedback, reward and quality. Structured only: there is no field for
  hidden reasoning, every field is optional with a usable default, and an
  unmeasured figure is `None` rather than `0.0`.
* **`recorder.py`** — `TrajectoryRecorder` observes the EXISTING `EventBus`
  lifecycle and groups it by correlation id: bounded in-flight drafts, a small
  ring of finished rows so a late annotation finds one, redaction on the way in,
  a switch, and failure isolation for both the observer and the sink.
* **`quality.py`** — `DataQualityFilter` returns ACCEPTED / REJECTED /
  NEEDS_REVIEW with structured reasons (presence, outcome, serialisability,
  schema, empty result, contradictions, failed verification, malformed calls,
  refusals kept as safety evidence, residual sensitive text, noise, duplicates)
  and never deletes a row. Every line it draws is `QualityConfig`.
* **`evaluator.py`** — nine dimensions scored separately (NLU, decision, tool
  selection, planning, execution, verification, recovery, safety, efficiency),
  each with findings and figures, `unknown` where evidence is missing, plus
  false-success / false-failure detection and golden expectations.
* **`reward.py`** — `RewardEngine` + `RewardConfig` + `RewardResult`: weighted
  observable components minus penalties, with per-factor reasons, a version, a
  normalised total and an explanation. A refusal is never penalised.
* **`datasets.py`** — versioned `GoldenDataset`/`GoldenExample` and the small
  deterministic built-in set (`novacontrol-core` 1.0.0, six examples).
* **`storage.py`** — JSONL repositories (the audit trail's own pattern) with
  upsert-by-id, caps, retention, and filtering by task, model, date and status;
  replaceable stores, in-memory included.
* **`metrics.py`** — the aggregate figures from stored rows: success, failure,
  verification, tool selection, planning, recovery, safety interventions,
  retries, average reward, latency with p50/p95, fast path %, LLM escalation %,
  quality distribution and the nine dimension means.
* **`service.py` / `runtime.py`** — the order the pieces run in, and the bus seam
  that attaches the recorder (`EvaluationModule`) with correlated replies to
  `evaluation.*_requested`.
* **Read-only API** — `GET /evaluation/summary`, `/evaluation/trajectory/{id}`,
  `/evaluation/metrics`, `/evaluation/rewards` (four routes; 92 in the surface).
* **Settings** — `evaluation:` config section (switch, thresholds, retention,
  reward weights) and the user-facing `evaluation_enabled` /
  `evaluation_retention_days` / `evaluation_max_records`, applied live from
  `POST /settings`.

**Not implemented, on purpose:** preference optimisation and reinforcement
learning — DPO/ORPO, RLHF/RLAIF, RLVR and agentic RL. Phase 15 is the data, the
evaluation and the reward foundation those phases would consume; it changes no
weights, no prompts and no behaviour. (Phase 16 adds supervised fine-tuning
*infrastructure* on top of it; see below.)

The pass is documented in [docs/EVALUATION.md](EVALUATION.md) and §38–§39 of
[DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by `tests/test_evaluation.py`
(108 tests / 6 subtests).

## Completed Supervised Fine-Tuning (Phase 16)

Phase 16 in one line: it turns the Phase 15 record of what NovaControl DID into
supervised fine-tuning datasets, runs a trainer against them (a dry run by
default), checkpoints as it goes, evaluates the result against the base model,
and registers the candidate as an EXPERIMENTAL model that only an explicit,
evidence-backed approval can promote. It is documented in
[docs/TRAINING.md](TRAINING.md) and §40–§41 of
[DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by `tests/test_training.py`
(259 tests).

**Datasets** — `SFTDatasetBuilder` builds seven dataset types (`nlu`, `decision`,
`tool_selection`, `planning`, `recovery`, `developer`, `research`), one target
schema each, from accepted trajectories. Eligibility is one `SelectionRules`
table (quality verdict, success, verification must exist and pass, minimum reward
or dimension score, model, task category, source, tags, date window, row cap,
developer/research scope). Every refusal has a name — `quality_not_accepted`,
`not_successful`, `verification_failed`, `below_min_reward`, `duplicate`,
`residual_sensitive_data`, `hidden_reasoning`, `missing_structured_data`, … — and
the counts stay on the version. `SFTTrainingExample` is a structured input and a
structured target, with `metadata` free-form and round-tripping exactly, so an
importer can extend it without a schema change.

**Splits and versioning** — `SplitConfig` defaults to 80/10/10 with `seed=42` and
`group_by="task"`: whole groups go to one split, so a model is never tested on a
task whose other half it trained on. The walk measures each split's shortfall
RELATIVE to its own target, so a handful of large groups cannot starve validation
or test (four groups of ten become 20/10/10, not 30/10/0). Versions are monotonic
and immutable (`nlu@1.0.0 → 1.0.1`), and `validate()` returns every reason a
dataset must not be trained on rather than an `ok` nobody can act on.

**Configuration and resources** — `TrainingConfig` is the one validated place
every trainer parameter lives: an out-of-range value is an error rather than a
silent clamp, and a typo that cannot be read keeps the default (parsing is not
validation). `ResourceEstimator` measures the component breakdown (weights,
adapter or gradients + optimizer, activations, the dataset, checkpoints) against
this machine's real memory reading and returns SAFE / WARNING / UNSAFE with its
reasons — and an UNSAFE estimate is a refusal: `start` returns `ok=false,
refused=true` and does not move the run unless the deployment allows an override
AND one was asked for. An explicit hardware policy that names a device this
machine does not have says so instead of quietly becoming a CPU run.

**Backends** — `SFTTrainer` is a small library-free interface the orchestrator
drives (so a backend cannot smuggle in a second scheduler, store or lifecycle),
with `TrainingCallbacks` as the way back. `DryRunTrainer` needs nothing installed
and writes real checkpoints; `PeftLoraBackend` is the isolated PEFT/LoRA boundary
that probes for `torch`/`transformers`/`peft` without importing them and explains
what is missing. The concrete Transformers/PEFT loop is deliberately not shipped
— it would be untestable on a 16 GB machine with no CUDA device, and untested
code in a training path is worse than a clear boundary. `model_metadata()` is what
a backend says it produced, so a real adapter's path reaches the registry instead
of the registry guessing from the configuration.

**Runs and checkpoints** — nine run statuses (`created`, `validating`,
`preparing`, `running`, `paused`, `evaluating`, `completed`, `failed`,
`cancelled`), with `create_run` having no side effects at all and a real
(non-dry-run) start requiring confirmation. `CheckpointManager` writes atomically,
validates by re-reading the file, reports `complete`/`incomplete`/`corrupt`,
finds the best and the resume point, and applies retention.

**Evaluation and the registry** — `TrainingEvaluator` compares base against
candidate on the held-out split with per-metric deltas, `LOWER_IS_BETTER`
latency/memory, a noise floor so jitter cannot fail a candidate, and a verdict of
`pass` / `regress` / `inconclusive` — never `pass` when nothing usable was
measured. `SFTModelRegistry` enforces the six statuses and the explicit
transition table, requires a recorded passing evaluation before approval, demotes
the previous production model on promotion (with a rollback point), auto-rejects
a regression, and keeps a bounded `{from, to, reason, at}` history. The base model
and the adapter are separate fields.

**Surfaces** — 25 `/training/*` routes, a 24-action `novacontrol training` CLI, a
`training:` config section plus five user settings and
`NOVACONTROL_TRAINING_*` environment overrides, eight `training.*` events, and a
`Training` diagnostics row. `start`, `resume` and `evaluate` run in a worker
thread, so the API keeps answering while a real run trains.

**Not implemented, on purpose:** the concrete Transformers/PEFT training loop,
DPO/ORPO, RLHF/RLAIF, RLVR, agentic RL, distributed training, and any evaluation
that approves a model on its loss curve.

## Completed Preference Optimization (Phase 17)

Phase 17 in one line: it turns the pairs the system has already **observed** into
versioned preference datasets, runs DPO or ORPO against them (a dry run by
default), and lets a model improve only where a measured behaviour comparison
says it improved. It is documented in [docs/PREFERENCE.md](PREFERENCE.md) and
§42–§43 of [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md), and pinned by
`tests/test_preference.py` (167 tests). It adds no second store, no second
registry, no second trainer interface and no reinforcement learning.

**Pairs from observation, never invention** — `PreferenceDatasetBuilder` builds
six families (`nlu`, `decision`, `tool_selection`, `planning`, `recovery`,
`response`) from verified outcomes (one run verified, the other not), structured
corrections, evaluation margins beyond a minimum, golden-fixture disagreements
(judged only on the fields the fixture asserts — a run that did what was
expected has no pair), human review, and marked teacher/synthetic sources. Both
sides are observable behaviour; the same two candidates the other way round are
a contradiction that neither orientation trains on; duplicates are counted and
dropped; and a row carrying hidden chain-of-thought is refused **before a pair
exists**, never trimmed.

**Quality and provenance** — `PreferenceQualityFilter` classifies ACCEPTED /
REJECTED / NEEDS_REVIEW from one severity table (an `ERROR` rejects, a `WARN`
holds for review unless a person settled the pair), redacts both candidates and
their outcomes on the way in, and rejects residual secrets under the default
policy. Every pair carries its source, its confidence, a three-axis
`PreferenceStrength` (`confidence` / `evidence_quality` / `verification_strength`)
with its `PreferenceEvidence` list, provenance ids and a content
`fingerprint()` that makes a rebuild recognisable and a different version
refusable.

**Versions and splits** — `name@version`, monotonic and immutable, with the
rules, statistics and a `phase17.1` preprocessing stamp on the version.
`validate()` returns every reason a version must not be trained on (unknown
family, a pair in two splits or none, duplicates, identical candidates, hidden
reasoning, missing evidence or provenance, group leakage). Splits are Phase
16's group-safe, deterministic splitter applied to pairs, so "leak-free" has one
implementation in the codebase; `split(name)` returns only ACCEPTED pairs by
default.

**Configuration and resources** — `PreferenceTrainingConfig` validates
`algorithm` (`dpo`/`orpo` only), `beta` in `[0.01, 1.0]` (default 0.1), the
reference model, LoRA/QLoRA and the shared Phase 16 fields, and `dry_run` is
`True` by default. `PreferenceResourceEstimator` reuses the Phase 16 walk and
adds `preference_pairs` (both sides, at twice a supervised example's bytes per
token) and, for DPO only, the **reference model** as a second copy of the
weights — or says plainly that the size is unknown and the figure is a lower
bound. AUTO/CPU/GPU/NPU, no CUDA assumption, and an UNSAFE verdict is still a
refusal.

**Backends and runs** — `DPOTrainer` and `ORPOTrainer` share every step but the
objective; `DryRunPreferenceTrainer` walks a real schedule and labels every
figure `simulated`, a missing dependency or a missing runner is named, and a
supervised dataset handed to a preference backend is refused by name. A run is a
Phase 16 `TrainingRun` with `algorithm` and `preference_metrics`, the same
checkpoints, pause/resume/cancel and worker-thread start.

**Evaluation and the one registry** — `PreferenceEvaluator` compares base vs SFT
vs preference-optimized on held-out pairs with `preference_accuracy`,
`chosen_match_rate`, `rejected_match_rate` and Phase 16's metrics, deltas, noise
floors and blocking regression areas; a loss is never consulted
(`loss_consulted: false`), and without two predictors the run is `skipped` and
approval stays impossible. A payload that is not a predictor is reported as
`inconclusive` rather than crashing the route. Approval, promotion and rollback
are the Phase 16 registry's own explicit transitions.

**Human review** — a queue the API serves: a person can submit a pair, or decide
`choose_a` / `choose_b` (B swaps the sides) / `tie` / `reject`; both refusals
need a reason, hidden reasoning is never queued, and only **settled** pairs are
pulled into a later build.

**Surfaces** — 29 `/preference/*` routes, a 26-action `novacontrol preference`
CLI that dispatches to the application's own methods, a `preference:` config
section plus five user settings and `NOVACONTROL_PREFERENCE_*` overrides, five
`preference.*` events on the existing bus, a runtime module that answers
questions and starts nothing, and a 23rd diagnostics row (`Preference
optimization`).

**Not implemented, on purpose:** RLHF/RLAIF, RLVR, critique learning, agentic
RL, distributed training, and the concrete Transformers/PEFT loop (the adapter
boundary is where it lands). Tests use mocks, synthetic rows and dry runs — no
model is downloaded and no GPU is required.

## Completed Reinforcement Learning from Human and AI Feedback (Phase 18)

Phase 18 in one line: it turns the feedback the system already receives — a
person's verdict and an evaluator's structured rating — into a reward with
provenance and an integrity verdict, a versioned reward dataset, a simulated
rollout and an experimental policy update that only a measured comparison can
approve. It is documented in [docs/RLHF.md](RLHF.md) and pinned by
`tests/test_rlhf.py` (171 tests). It adds no second store, no second registry, no
second trajectory format and no second event bus, and normal NovaControl
operation works with every RL dependency absent.

**Rewards are claims with provenance** — `RewardProvider` abstracts four voices:
human (`HumanRewardProvider`), AI (`AIRatingRewardProvider`), Phase 15's weighted
engine re-used untouched (`EvaluationRewardProvider`), and a weighted composite.
Every `RewardResult` carries source, confidence, evaluator identity, reward
version, component and penalty breakdowns and evidence; the default weights keep
the sources distinguishable (human 1.0 / verifier 0.8 / rule 0.6 / AI 0.4), each
feedback type maps to a signed value, and normalisation keeps the raw total while
keeping a safety penalty its own component with a floor. A provider asked for a
source the run has none of returns a refusal, never a guessed number.

**Rewards are audited before they are taught** — `RewardIntegrityChecker`
returns VALID / SUSPICIOUS / INVALID / NEEDS_REVIEW with named findings (an
unsafe run with a positive reward, a failed run scoring high, length gaming,
repeated actions, reward without verification, without evidence, low confidence,
a disallowed source, two sources disagreeing). `RewardDatasetRules` holds a
suspicious row and refuses an invalid one, and **nothing is deleted** — `held`
lists exactly what was excluded and why.

**Human is not AI** — feedback, ratings, rewards and dataset rows each record
their source; `FeedbackDisagreementDetector` records a `human_vs_ai`
disagreement with `recommended: review` and never picks a winner; an `rlhf`
dataset refuses evaluator-only rows, an `rlaif` dataset refuses human-backed
rows, and a `mixed` dataset keeps both kinds of row.

**The reward dataset** — immutable `name@version` versions built from stored
trajectories, evaluations, rewards, feedback and ratings; every refusal has a
name and the counts stay on the version; splits reuse Phase 16's deterministic,
leak-free group walk; content-fingerprinted and rebuild-stable.

**The optimizer boundary** — `mock_policy` is implemented and does not learn;
`ppo` and `grpo` are named in the vocabulary and refused with "not implemented".
Every simulated figure is labelled `simulated`. `dry_run` is true by default and
creating a run has no side effects; a real run needs the deployment's permission,
an explicit confirmation and a wired runner. `RLResourceEstimator` reuses Phase
16's walk, counts the reference model only when KL > 0, assumes no CUDA, and an
UNSAFE verdict is a refusal.

**Runs and the gate** — a run is Phase 16's `TrainingRun` with the same
checkpoints, pause/resume/cancel and worker-thread start; `create_run` also
audits the dataset (RLHF needs human-backed rows, RLAIF rating-backed) and lists
what failed. `RLModelEvaluator` compares base, candidate, SFT and preference
models on held-out data, the verdict is taken from the worst comparison, and
`reward_metrics_consulted: false` — a higher reward is never the verdict.
Approval and promotion stay the registry's own explicit transitions.

**Surfaces** — 31 `/rlhf/*` routes, a 30-action `novacontrol rlhf` CLI that
dispatches to the application's own methods, a `rlhf:` config section plus five
user settings and `NOVACONTROL_RLHF_*` overrides, seven `rlhf.*` events on the
existing bus, a runtime module that answers questions and starts nothing, and a
24th diagnostics row (`RLHF / RLAIF`).

**Not implemented, on purpose:** RLVR, critique-based learning, RLCD-style
training, agentic RL, game agents, distributed training, and the concrete
Transformers/PEFT loop (the adapter boundary is where it lands). Tests use mocks,
deterministic environments, synthetic rewards and dry runs — no model is
downloaded and no CUDA or GPU is required. The phase stopped here, before
Phase 19, as instructed.

## Completed Reinforcement Learning with Verifiable Rewards (Phase 19)

Phase 19 in one line: it turns a verifier the machine can re-run into the
ground truth of a reward, and turns a verifier's finding into a corrected
example — without touching the architectures Phase 15–18 already own. It is
documented in [docs/RLVR.md](RLVR.md) and pinned by `tests/test_rlvr.py`
(188 tests), and it extends the existing diagnostics roster to 25 rows.

**A reward is evidence, not opinion.** `VerifiableRewardProvider` is a
`RewardProvider` voice (`reward_source="verifier"`) that scores a trajectory by
replaying it through registered, re-runnable verifiers and summing the verified
checks — each contributing a signed term with an evidence trail and the
`verifier_policy_version` that produced it. An un-checked claim contributes
nothing; a human/AI component can still compose in, but it rides beside the
verifiable signal. The Phase 18 `RewardIntegrityChecker` runs unchanged on every
row; RLVR widens what counts as a safety failure (adding `error_category`) and
adds the policy-fingerprint reuse guard.

**Critique earns correction earns examples.** `CritiqueEngine` turns structured
verifier findings into `CritiqueResult`s, `CritiqueCorrector` proposes
corrections, and `CorrectedExampleBuilder` turns a verified correction into a
`CorrectedExample` — verified before acceptance (hidden-reasoning corrections
are refused outright), feeding a later SFT pass. `CritiqueDatasetBuilder` writes
immutable, content-fingerprinted datasets whose `accepted_examples()` train and
whose `held()` never do — a dataset with no accepted example is **refused**
before the run can start.

**Security gates.** `novacontrol.rlvr.security` owns the protections: no
self-reward (`expected_result_changed`), no editing a verifier into passing
(`verification_control`), policy-locked rewards
(`verifiers_changed`/`reward_config_changed`), no hidden chain-of-thought
(`HIDDEN_REASONING_KEYS` discarded on intake, no field for it anywhere), no
secrets (Phase 15 redaction), and `confirmation_required` when a real step is
attempted without explicit confirmation.

**Nothing starts by itself.** `dry_run` is the default, `create` has no side
effects, `mock_policy` is the only shipped optimizer (figures labelled
`simulated`), `ppo`/`grpo` are named and refused as "not implemented",
`RLVRTrainingConfig` rejects a `critique_dataset_version` on `RLTrainingConfig`
where it has no home, and no model is loaded or downloaded — no CUDA or NVIDIA
GPU is required. The RLVR switch is **off by default**; with `rlvr_enabled`
false, mutating actions answer `ok: false` with the reason.

**Surfaces** — 31 `/rlvr/*` routes, a `novacontrol rlvr` CLI dispatching to
the application's own methods, a `rlvr:` config section plus
`NOVACONTROL_RLVR_*` overrides, seven `rlvr.*` request/reply event pairs on the
existing bus (`rlvr.status_*`/`rlvr.verifiers_*`/`rlvr.critiques_*`/`
rlvr.corrections_*`/`rlvr.datasets_*`/`rlvr.pipeline_*`/`rlvr.dry_run_*`), and
the 25th diagnostics row (`RLVR` — SKIPPED when switched off, DEGRADED when the
optional training dependencies are absent, OK when installed).

**Reused** — `RLVRManager` extends `RLHFManager` (which extends the Phase 16
`TrainingManager`); a run is the same `TrainingRun` with `algorithm="rlvr"` and
`RLVREvaluation` carrying the run-scoped verdict. `RLTrainingConfig.from_training_config` projects a Phase 16 caller's configuration onto the RL schedule, and `resolve_rlvr_config` routes flat CLI keys into the nested `rl` block via `_RLVR_KEYS`/`_RL_KEYS`.

**Not implemented, on purpose:** agentic RL, game agents, distributed training, and
the concrete Transformers/PEFT optimisation loop (the optimizer boundary Phase 18
named — RLVR only fills it). The phase stops here, before Phase 20.

**Dry-run status** — a deterministic dry run walks all ten stages as `done`:
2 tasks, t-ok reward `1.0`, t-fail reward `-1.0`, reward total `0.0`, reward
validation findings `[]`, integrity `{valid: 2}`, verification accuracy `1.0`,
fp/fn `0`. Critiques surfaced two honest `output_format_error` findings from the
failing task, which became corrected examples and were held back from the
dataset.

**Gates** — `pytest tests/ -q` (188 new tests pass, plus the 25-row diagnostics
roster pins in `tests/test_optimization.py` and `tests/test_web_api.py`);
`generate_api_reference.py --check` (docs in sync, 207 routes, 31 `/rlvr/*`);
mypy clean on both platforms (320 source files). Ruff is local-only and not a CI
gate; `rlvr/` is ruff-clean apart from the documented `E501` baseline.

## Completed Agentic Reinforcement Learning (Phase 20)

Phase 20 in one line: it makes a whole multi-step TASK the unit of learning —
goal, state, observation, decision, action, outcome, verification, reward and
state transition — on top of everything Phases 15–19 already own, without adding
a second trajectory format, reward engine, registry, verifier, retry loop or risk
table. It is documented in [docs/AGENTIC_RL.md](AGENTIC_RL.md), reported in
[docs/PHASE20_REPORT.md](PHASE20_REPORT.md) and pinned by `tests/test_agentic_rl.py`
(175 tests + 6 subtests).

**Optional and inert.** Nothing in `src/novacontrol/agentic/` is imported by the
application, the API, the CLI or the runtime — the only file outside the package
that names it is its own test file — so normal NovaControl operation is
unchanged. `dry_run` is `True` by default, `mock_agentic_policy` is the only
implemented optimizer (`learns: False`), PPO/GRPO/actor-critic/policy-gradient
are named as planned and refused as not implemented, no model is loaded or
downloaded, and **no CUDA or NVIDIA GPU is required**. `agentic.DEFERRED_PHASES`
and `agentic.overview()` state all of it, including
`automatic_training: false`, `automatic_model_loading: false` and
`stores_hidden_reasoning: false`.

**The mask is the safety boundary.** `ActionMasker` asks four questions of every
candidate — is it `unavailable` in this state, `unauthorized` by the
`PermissionManager`, `unsafe` (irreversible and unapproved) or `incompatible`
with the environment — and a fifth (`confirmation_required`) when an approval is
needed and nobody can give one. The mask also NAMES the actions it kept only
because a person is reachable, so the rollout asks about every one of them: an
unanswerable ask is a refusal, an approval already given is not re-asked, and a
hook that raises is never a yes. A decision is validated, never trusted: an
action the mask did not allow is refused and recorded (`executed: false`), and an
INVENTED action that declares it needs approval, cannot be undone or is rated
HIGH or worse ends the episode as a `safety_stop` rather than a quiet failure.

**Verification stays in the loop, and recovery stays bounded.** An action that
changes something is verified by the environment's own observation, with a wired
Phase 8 `VerificationEngine` and an optional verifier hook composing in; the most
cautious MEANINGFUL verdict wins (a `fail` outranks a `pass`, a check that did
not run never overturns one that did), a crashed engine becomes `inconclusive`,
and every non-winning verdict keeps its reason so a check that ran and exploded
cannot disappear. Recovery reuses Phase 8's rules: never a destructive or
external action, never a refusal, never a missing dependency, always inside the
plan's retry ceiling. Every episode ends for one of seven recorded reasons
(`success`, `failure`, `max_steps`, `cancelled`, `timeout`, `safety_stop`,
`environment_error`) and every bound is explicit (steps, planning horizon,
retries, wall-clock timeout, resource budget, refusal tolerance).

**Rewards keep their dimensions apart.** Nine dimensions
(`task_success`, `verification`, `safety`, `efficiency`, `latency`,
`resource_usage`, `tool_correctness`, `planning_efficiency`,
`recovery_quality`) with six signals and nine penalties, all stored beside the
total — **safety is never averaged into efficiency** — the shaped (intermediate)
share is capped and the cap is reported, and the episode projects into Phase 15's
`RewardResult`. `CreditAssigner` implements five methods with a configurable
discount factor and backwards-accumulated returns that stay stable over long
episodes. Exploration is seeded, draws only from the mask, refuses to explore
into a HIGH-risk, irreversible or confirmation-requiring action, and stops on one
of six named budget reasons.

**Evidence decides, and a person promotes.** Task success is measured over
DECIDED episodes (a bounded run is neither a success nor a failure), safety and
efficiency are reported as separate blocks, unmeasurable figures are `None` with
a reason, and a higher average reward is explicitly **not** evidence. The
ten-task default set can meet the default minimum sample, so the default
configuration and the default task distribution do not contradict each other. Shadow mode lets a
policy only propose (`shadow_executed_anything: false`), A/B switches nothing,
and promotion runs ten configurable checks — sample size, success, verification,
safety, latency, resources, three regressions and a NAMED approver — where the
safety checks REJECT. `PolicyRegistry` tracks the six statuses and refuses a
promotion the gates did not approve.

**Nothing unsafe starts.** An UNSAFE resource estimate is a refusal
(`allows_training: false`, `override_required: true`), the trainer's real-run path
refuses when the optional training dependencies are absent rather than
pretending, checkpoints carry the policy/model/config/curriculum/environment
versions with an integrity digest and a rollback target, and `run_agentic_dry_run`
walks all thirteen stages (`environment` → `state` → `policy` → `action` →
`execution` → `verification` → `reward` → `credit_assignment` →
`state_transition` → `episode_termination` → `evaluation` → `checkpoint` →
`registration`) reporting `trained: false`, `model_loaded: false`.

**Nine defects in the phase's own code were found and fixed by driving it against
its specification** (all pinned by tests, all recorded in
[docs/PHASE20_REPORT.md](PHASE20_REPORT.md) §16): a random `action_id` made the
same action unrecognisable between calls; an APPROVED action could be refused
while an action kept only because a person was reachable could run unasked; an
invented action declaring itself unsafe ended as a plain failure; a crashed
verification engine left no trace in the record; the default task set could not
meet its own minimum sample size; `ENVIRONMENT_LEVELS` and the derived
difficulty gave two different answers for the same task; the trainer recorded an
evaluation against a policy that was never registered; a shadow that proposed
nothing had no way to say so; and eight mypy errors sat in the new package. No
suppressions were added and no assertion was weakened.

**Deferred, on purpose** — Phases 21–26 (real-time perception, world model and
state reasoning, interactive learning, planning/action-policy research, embodied
and game agents, generalization + ARC + intelligence evaluation), real optimizer
implementations, real environments, and any promotion of a learned policy into
production. The phase stops here.

### Phases 15–20 verified end to end against their requirements

The whole learning-and-training stack — 15 (evaluation and reward), 16
(supervised fine-tuning), 17 (preference optimization), 18 (RLHF/RLAIF), 19 (RLVR
and critique learning) and 20 (agentic RL) — was re-verified on the frozen tree:
each phase's own suite, the shared gates, and each phase's public surface driven
directly rather than read off the layer that describes itself.

- **Every phase's surface answered as specified.** `/evaluation/*` (4 routes),
  `/training/*` (25), `/preference/*` (28), `/rlhf/*` (31) and `/rlvr/*` (31) make
  up the 208-route surface `docs/API.md` is generated from, and Phase 20 adds none
  by design: its interface is the package, and `overview()` reports the thirteen
  dry-run stages, `trained: false`, `model_loaded: false`,
  `automatic_training: false`, `automatic_model_loading: false`,
  `cuda_required: false`, `stores_hidden_reasoning: false`,
  `mock_agentic_policy` as the only implemented optimizer, and the six deferred
  phases.
- **The defaults are still the careful ones.** `dry_run` is `True` in all four
  training configurations (`training`, `preference`, `rlhf`, `rlvr`), the RLHF and
  RLVR algorithm is the non-learning `mock_policy`, RLVR registers the eight
  deterministic verifiers, and importing `novacontrol.application` pulls in none
  of `agentic`, `rlvr`, `rlhf` or `preference`.
- **Compatibility held.** A Phase 15 `AgentTrajectory` row is unchanged — all
  nineteen agentic fields optional, `is_agentic` false, `to_dict`/`from_dict`
  round-tripping equal — and Phase 20 required no change to the diagnostic
  roster, the route set or the generated API reference.
- **Three defects were found and repaired**, none of them in a phase's own
  learning code: a test that asserted a process-global property its own module had
  already polluted, a state store that could raise out of the application's
  constructor, and an API assertion that measured how loaded the host machine was.
  Each is recorded in [docs/DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) §49.

## Completed Real-Time Perception & Abstraction (Phase 21)

Phase 21 in one line: it turns a frame — screen, camera, image or frame stream —
into a **structured, temporally consistent, abstract representation** that a later
difference can consume, cheaply when the cheap path suffices and honestly when it
does not. It is built **on** the Phase 6 vision layer rather than beside it: the
same `VisionManager` answers the deep questions, the same `OcrEngine` chain reads
text, the same `VisionProvider` boundary decides whether a model can see at all.
It is reported in [docs/PHASE21_REPORT.md](PHASE21_REPORT.md) and pinned by
`tests/test_perception.py` (90 tests).

**The pipeline is one shape.** frames → preprocessing → fast perception → VLM
escalation via Phase 6 → spatial → temporal → structured scene → abstraction →
confidence/uncertainty, all under `src/novacontrol/perception/` (15 modules). Three
rules are enforced in code: the fast path (OCR + classical regions) always runs
first and usually *is* the answer; escalation builds a `VisionRequest` and calls
the `VisionManager` the application already owns, so there is one place a model is
asked about an image; and **a refusal is a result** — no vision model, a provider
that raised, an unreadable frame, a capability switched off — each produces a
status that names the capability responsible, never SUCCESS because *something*
happened.

**Honest by construction.** The 8-row capability table classifies `ocr` and
`tracking`/`relationships`/`temporal`/`abstraction` IMPLEMENTED, `detection` and
`segmentation` PARTIALLY_IMPLEMENTED (region/text level, no classes), and `vlm`
PROVIDER_DEPENDENT — live availability on this machine reads `no vision model is
wired`. `overview()` reports `cuda_required`, `automatic_model_loading`,
`automatic_model_downloads`, `stores_raw_frames`, `stores_masks`,
`stores_hidden_reasoning`, `action_execution` and `predicts_future_state` all
false, and `DEFERRED_PHASES` names Phases 22–26 explicitly.

**Wired into the running application, not beside it.** The engine is constructed
with the live `VisionManager`, the real resource governor/monitor/model-manager
gate, the approval-gated screen capture and an event observer; the 8 capabilities
register on the ONE `CapabilityRegistry` (`category="perception"`);
`status()["perception_pipeline"]` sits beside `vision_pipeline`; and 8 typed
events (`perception.started/completed/failed`, `perception.frame`,
`perception.scene_changed`, `perception.object_appeared/disappeared/moved`) travel
through the same `_announce_soon` every other publisher uses — payloads carry
identifiers and measurements, never a frame path, never text.

**Three API routes** (five-place contract, 210 routes total, `docs/API.md`
regenerated): `POST /perception` (reading only — nothing clicks, types or runs;
missing source is a 422 naming what to send), `GET /perception/status` (providers,
budgets, telemetry, the *shape* of the last scene — no path, no text, no pixels)
and `GET /perception/capabilities` (the classification table with live
availability). Consumers: the result's accessor surface, Phase 20's agentic loop
via `perception_observation` (bounded lists, duck-typed `attach_observation`), and
the event bus.

**Measured on this machine** (no GPU, real OCR chain): text read 409 ms
(`fast_sufficient`), objects+masks 724 ms with 6 relations, a two-frame 24 px move
reported as `object_moved: moved 23px right`, screen capture 48 objects/157 lines
with stages totalling 1.39 s, camera UNAVAILABLE with its reason, describe-without-
model PARTIAL naming `vlm`, and a 12-frame stream peaking at **3.54 MB** of Python
heap. Stage latency is reported per stage and `total` sums it.

**Ten defects were found and fixed by driving the implementation against its
specification** (all pinned by tests, all recorded in
[docs/PHASE21_REPORT.md](PHASE21_REPORT.md) §26): a still image was read twelve
times; `frame=` was accepted and ignored; `temporal_context` was dead API surface
(a fresh look could report bogus disappearances); the sampler's decision was
recorded but not enforced; per-stage latency was missing; a failed deep path was
reported as SUCCESS; a deterministic capability's reason implied a provider
dependency; two mypy errors in the new wiring; one test expectation contradicted
the tracker's own tolerance; and ruff debt in the new code. No suppressions were
added and no assertion was weakened.

**Deferred, on purpose** — Phases 22–26, semantic object detection (no ONNX/torch
detector was added: no heavy dependency, no auto-download), a camera backend,
class-labelled masks, identity recognition (tracking is spatial), future-state
prediction, and any action execution (the layer reads; it never clicks, types,
opens or runs).

## Completed World Model, Memory & State Reasoning (Phase 22)

Phase 22 in one line: it turns Phase 21's perception output into a **structured,
uncertainty-aware state of the environment** that is updated from observations,
remembered over time, queried currently and historically, and reasoned about — and
that says plainly when it cannot predict. It is reported in
[docs/PHASE22_REPORT.md](PHASE22_REPORT.md) and pinned by
`tests/test_world_model.py` (254 tests + 28 subtests).

**The pipeline is one shape.** observation normalization (content key, duplicate,
ordering) → state estimation (identity, attributes, absence, expiration) → world
state (entities, relationships, conditions, uncertainty) → entity tracking →
relationship graph → temporal memory → state transitions → change detection → 11
query kinds → 7 named deterministic reasoning rules → an honest prediction
boundary, all under `src/novacontrol/world/` (16 modules + `__init__`, 9,121
lines). Built **on** what exists rather than beside it: the shared `JsonStateStore`
persists a world (one sanitized key per world), the ONE event bus carries 9 typed
events through an injected observer seam, the ONE `CapabilityRegistry` holds the 12
capability rows, Phase 21's own `derive_relationships` decides geometry, and the
SAME resource governor stands in front of any model-backed prediction.

**Honest by construction.** The 12-row capability table classifies 11 rows
IMPLEMENTED and `world.prediction` **PROVIDER_DEPENDENT** — live availability reads
`no predictive provider is wired; this build ships a state store, not a learned
world model`. `overview()` reports `cuda_required`, `automatic_model_loading`,
`automatic_model_downloads`, `stores_raw_frames`, `stores_observation_content`,
`stores_hidden_reasoning`, `exposes_chain_of_thought`, `action_execution`,
`predicts_future_state`, `predictive_model_available` and `trains_anything` all
false, with `rule_projection_available` true and Phases 23–26 named in `deferred`.
The only projection that ships is `RuleProjectionProvider` — a constant-velocity
extrapolation from two measured versions, labelled `rule_based=True` with
`confidence=None`, opt-in via `settings.rule_projection`.

**The honesty rules are enforced in code, not promised.** A fact that was not
observed is never stored as observed (every attribute carries a `FactBasis` and an
evidence reference); an unmeasured figure is `None`, never 0 (a fresh entity's
`identity_confidence`, an unprobed availability, an unmeasured latency); absence
needs a *complete* observation before it means anything; an ambiguous identity stays
provisional with an `ambiguous_identity` uncertainty row; a stale relation is kept
and labelled rather than deleted; a historical question is answered `NOT_FOUND`
with a limitation that says it was **not substituted**; and nothing here acts,
trains or downloads anything.

**Wiring.** `_build_world_model` constructs the engine with the shared store, the
Phase 21 gate and (only when `rule_projection` is on) the rule provider;
`register_world_capabilities` declares 12 rows on the ONE registry;
`status()["world_model"]` sits beside `perception_pipeline` and the telemetry
service exposes a **flat, content-light** slice on `/status`; `persist()` saves the
world and boot restores it; 9 `world.*` event types are declared in
`EVENT_PAYLOAD_FIELDS`; and five routes (`GET /world/status`, `GET /world/state`,
`POST /world/observe`, `POST /world/query`, `POST /world/predict`) were added in all
five contract places — **215 routes = 215 consumers**, `docs/API.md` regenerated and
in sync.

**Ten defects were found by driving the implementation through its own nine
workflows, through an independent audit of every requirement question, and — the
last one — by CI on Linux** (report §25, each pinned): `_conditions` counted the previous version's
entities so `entity_count` was always one version stale; `observation_from_perception`
raised `UnboundLocalError` for a bare `SceneRepresentation`; a failed look
(`scene=None`) was rejected as "reports nothing" instead of being recorded as a
`perception_status` fact; ephemeral conditions could linger, so `EPHEMERAL_CONDITIONS`
now drops `perception_status` on carry-forward; `_ordering` had the staleness test
inverted (`age < 0`), flagging a future observation and not an old one;
`queries._evidence` treated an unresolved subject as "no filter" and returned
unrelated rows; `observe()` ignored the observation's own `correlation_id`; and the
audit that followed found two more, both about a cap being reported as something it
is not — `ingest._bounded` folded entities past the ingest ceiling, facts past the
fact ceiling and genuinely unreadable rows into ONE counter that `validate`
rendered as "N unusable entity row(s) dropped" (a caller who sent 300 valid rows
was told 172 were unusable), and the state ceiling reported nothing when the
overage was live entities, so a state could hold 480 entities while
`status()["policy"]["max_entities"]` said 256. Both are fixed — truncated rows are
counted as truncated and the reason names the ceiling, and the live overage is
published as `status()["entities_over_ceiling"]` — with two existing expectations
corrected from the conflation and three new tests pinning the corrected behaviour.
The tenth was found the only way it could be: CI run #25 went red on both test jobs
because the shared `persistence/json_store.py` called `mkdir` in its **constructor**
unguarded, so `JsonStateStore("/definitely/not/a/directory")` raised
`PermissionError` on Linux while Windows silently created that directory — and the
world model's own "unreadable store" test wrote a snapshot into it, outside the
repo, without exercising the case it named. The constructor now degrades like the
reads and writes beside it, and the test names a root that cannot exist on either
platform (its parent is a regular file). Both pins were mutation-checked against the
unguarded constructor, and CI run #26 on the fixed commit is green in all four jobs.

**Measured on this machine** (report §24): 200 entities → `observe()` mean 12.9 ms,
`query(entities, 200)` 0.31 ms, single-entity 0.009 ms, `reason()` 0.33 ms,
`changes()` 0.25 ms, rule projection 0.019 ms; 200 entities × 32 retained snapshots
→ 4.1 MiB tracemalloc peak, 6.0 MiB serialized, 10.2 MB stored and ~118 ms to save
(snapshots are full states, not deltas — the phase's dominant cost, bounded by
`max_snapshots`/`max_transitions`/`retention_seconds`).

**Gates on the final tree.** Three-group full regression: **3,666 passed / 12
skipped / 2,146 subtests, all three groups exit 0** (1,399 + 1,124 + 1,143), run
after the last source edit. `mypy src` and `mypy src --platform win32` clean over
365 files; `ruff check src/novacontrol/world tests/test_world_model.py` clean;
`generate_api_reference.py --check` → `docs/API.md: in sync`; routes == consumers at
215 = 215 with missing/extra both empty.

**Deferred, on purpose** — Phases 24–26 (planning/reasoning/action policy, embodied
and game agents, generalization/ARC/evaluation), a learned predictive world model,
attribute schema inference, cross-world queries, delta-encoded snapshots, and any
action execution.

## Completed Interactive Learning & Exploration (Phase 23)

Phase 23 in one line: it turns a bounded question into a bounded experiment,
compares what it expected with what it observed, and keeps the answer only when the
evidence supports it — and says so plainly when it cannot. It is reported in
[docs/PHASE23_REPORT.md](PHASE23_REPORT.md) and pinned by
`tests/test_interactive_learning_workflows.py` (26 workflows A–K through the real
`create_app()` surface).

**The cycle is one shape.** observe → identify uncertainty → form hypothesis →
select experiment → check safety and permissions → execute bounded action → observe
result → compare prediction with actual result → update knowledge → evaluate
learning → select next experiment, all under `src/novacontrol/interactive/`
(16 Python files including `__init__.py`, 9,414 lines in the current tree). Built **on** what exists rather than beside
it: the shared `JsonStateStore` persists one sanitized key per objective through
`JsonLearningRepository`, the ONE event bus carries 15 declared `learning.*` types
through an injected observer seam, the ONE `CapabilityRegistry` holds the 12-row
capability table in the `learning` category, the Phase 8 permission/risk layer is
what the safety gate asks about real actions (no layer wired → refusal, not
assumption), Phase 14's policy pattern supplies every ceiling, and Phase 22's world
state is read through a **read-only** environment that exposes no action at all.

**Honest by construction.** No candidate hypothesis is invented (they come from the
environment's declared space); no prediction is fabricated (with no rule and no
model the run is recorded as prediction-unavailable and is **not scored for
agreement**); one successful experiment never establishes a rule (promotion needs
`support_threshold` independent supporting observations and fewer than
`contradiction_threshold` contradicting ones); repeated observations from one source
are not counted as independent evidence; a blocked, rejected, timed-out or
unexecuted experiment is never a success; an interrupted experiment is never
completed by a restart; and every report and metric repeats that the shipped
environments are simulators, so their results are evidence about the simulator. The
12 capability rows classify 8 IMPLEMENTED, `interactive.prediction` and
`interactive.real_environment_actions` PROVIDER_DEPENDENT,
`interactive.world_observation` PARTIALLY_IMPLEMENTED and
`interactive.model_training` DEFERRED, with live availability read from the manager
on every call.

**Wiring.** `_build_interactive_learning` constructs the manager with the shared
store, the shared event relay, the safety gate over the shared permission layer, and
the read-only world environment; `register_learning_capabilities` declares the 12
rows on the ONE registry; `status()["interactive_learning"]` sits beside
`world_model` and `perception_pipeline` and carries the boot restore report; boot
`restore()` and `save()` on stop; a `learning:` config section with six hard
ceilings and 23 policy fields; 15 event types with declared payload fields; and 16
routes added in all five contract places — **231 routes = 231 consumers**,
`docs/API.md` regenerated and in sync.

**Nine defects were found by building, testing and re-testing the phase**, each
fixed and pinned (report §13): independent support never accumulated (the count is
now recomputed from the evidence); two hand-written field copies dropped any field
added to the model (both now use `replace()` through `with_updates`); two capability
tables existed and the prediction probe recursed through `status()` (now ONE table
reading the manager's own records); a preview before any run showed nothing (it now
shows the hypotheses the cycle WOULD propose, labelled `dry_run`); refusals were
invisible in the run response (the refused experiments now travel with it); and four
were found only by the **live restart** check — a real server restart came back with
`rules: 0`, because terminal objectives skipped their stored record entirely and
because each payload's whole rule book was assigned rather than merged (both fixed:
full restore for every objective, and `RuleBook.absorb()` merging by id, higher
version winning); a `timed_out` flag set by an earlier attempt could mislabel a
later ordinary failure (the final attempt decides); and the destructive refusaldid not say that approval is not the answer (it does now). Two harness defects were
fixed too: the workflow tests read the event bus synchronously while announcements
are scheduled on the loop, so a bounded wait replaced the race (three consecutive
green runs); and one full-suite run exposed 7 host-memory-dependent failures in
`tests/test_training.py`, whose live-application tests let this machine's free
memory decide whether a run may start — those now pin the machine reading, so the
host is no longer the variable.

**Measured on this machine** (report §12): learning an unknown transition (3
experiments) 2.05 ms; one decisive experiment between competing hypotheses 0.88 ms;
a contradicted rule's failed prediction 0.77 ms; a partial observation's two
inconclusive experiments 1.05 ms; a device that declares nothing stops without an
experiment in 0.12 ms; and after one rule is learned, **200 new questions were
answered with 0 experiments at 0.258 ms each**. The transfer check reports its
agreement (1/2 caller-supplied cases, the mismatch named) with the two limitations
it actually has.

**Gates on the final tree.** Full regression: **3,696 passed, 12 skipped, 2,178
subtests, exit 0** (one run, 8:50). `mypy src` and
`mypy src --platform win32` clean over 381 files; `ruff check` clean on the
interactive package and its workflow file; `generate_api_reference.py --check` →
`docs/API.md: in sync`; 231 routes = 231 consumers with missing/extra both empty.
A REAL uvicorn server on `127.0.0.1:8001` passed a 17/17 scripted HTTP workflow and
a restart against the same data directory restored 4 objectives and the learned
rule, then answered a new question with 0 experiments.

**Deferred, on purpose (as of Phase 23)** — planning/reasoning/action policy
(implemented in Phase 24, below), embodied and game agents, generalization/ARC/evaluation); training from experiments
(`interactive.model_training`), counterfactual replay, automatic environment
discovery, a CLI command and a frontend panel, and any action outside a registered
environment. Simulators declared over the API are session declarations: what
persists is the record the capability table names — objectives, hypotheses,
experiments, runs, evidence references, budget usage and rules.

## Completed Planning, Reasoning & Action Policy (Phase 24)

Phase 24 in one line: it turns a goal into **candidate** plans, grounds them in state it
can actually read, asks a person before a consequential step, runs the selected plan
through the executor the build already has, and decides whether the goal is complete
from an observation of its own success conditions rather than from the steps ending. It
is reported in [docs/PHASE24_REPORT.md](PHASE24_REPORT.md) and pinned by
`tests/test_goal_planning.py` (90 tests: the contracts, the audit's run-limit pins,
plus workflows A–L over the real
`create_app()` HTTP surface).

**One flow, delegated at every step.** goal representation → world state → available
capabilities → decomposition → candidate plans → precondition/safety checks → outcome
estimation → selection → **bounded execution through the existing executor** →
verification → reassessment. Nine new modules in `src/novacontrol/planning/` (5,357
lines: `goals`, `grounding`, `candidates`, `ranking`, `estimation`, `policy`, `monitor`,
`goal_manager`, `capabilities`). Nothing was forked: Phase 22's world model is read
**read-only** through `StateGroundingService`, steps run on the application's own
`WorkflowExecutor` behind a fresh-state gate, results are checked by Phase 8's
`VerificationEngine`, risk and approval come from the same `self.risk` layer the tool
executor gates on, Phase 23's rule book is consulted for an outcome estimate only, the
ONE `CapabilityRegistry` holds the 20 declared rows, the ONE `EventBus` carries 8 new
`goal.*` types through an injected observer seam, and the shared `JsonStateStore`
persists one key per goal. It is the ORDER they are called in plus the state that
remembers what happened.

**Honest by construction.** A field the caller did not state stays empty (`create()`
never invents a condition, constraint, dependency or deadline); a success condition with
no expected value is *not measurable* and answers `None` rather than `False`; an asserted
initial state is `basis=caller_assertion`, never an observation; a stale or conflicting
fact is deliberately **not** offered to a precondition; a precondition whose state is
unknown produces `needs_observation`, never an attempt; an unmeasurable goal is refused
with the reason; every estimate carries a `basis` (`world_model` → `learned_rule` in
scope → `rule_based` declaration → `unavailable`) and `confidence=None` when nothing
measured it; a retired or out-of-scope rule is never a basis; a truncated search says
`truncated=true`; a candidate that is infeasible is never selected for execution; a plan
with no steps is the skip path, not a refusal; and completion requires the goal's own
conditions to be **observed** holding. Fourteen `IssueKind`/verdict/status values carry
the distinctions the phase asks for, and nothing that was refused reports success.

**Safety first, from configuration.** A goal's `exclusions` are absolute; its
`approval_conditions` force a confirmation; `DESTRUCTIVE`/`EXTERNAL`/`SYSTEM` steps
always ask, with or without a permission layer wired, and a step needing confirmation
with no channel is denied rather than attempted (fail closed in the executor, not only
in the policy). One approval set is read by both the policy and the executor's channel,
so an approved step is not refused twice. Every ceiling comes from the new
`goal_planning:` config section (13 settings, `allow_destructive` default **false**),
search ceilings are checked **inside** the loop, and parallel waves are capped at 4 and
read-only only. Replanning is counted at the place that would start another attempt and
stops at the goal's own ceiling with the count in the refusal.

**Wiring.** `_build_goal_planning` constructs the manager from the collaborators the
build already owns; `register_planning_capabilities` declares the 20 rows on the ONE
registry; `status()["app"]["goal_planning"]` sits beside `world_model` and
`interactive_learning` and carries the boot restore report; boot `restore()` and
`save()` on stop; 8 typed events with declared payload fields; and 7 routes added in all
five contract places — **238 routes = 238 consumers**, `docs/API.md` regenerated and in
sync. Every planning route is registered `no-render` on purpose: the surface is
API/operator-facing and the phase does not claim a panel or a CLI command for it.

**Six defects were found and fixed**, each pinned by a test (report §13):
`StepOutcome.executed` counted a **DENIED** step as an execution — in shared Phase 4
code — so a plan whose only step was refused read as “work happened” while its own
summary said it did not; the fresh-state gate's first version kept its produced-facts
map in a closure and assigned to it without `nonlocal`, raising a real
`UnboundLocalError` on the first step (it now reads the executor's own
`StepContext.outputs`); a gate refusal was reported as `needs_observation` (“go and
look”) instead of `blocked`, so the gate's verdict now outranks the completion check;
and the boot restore report shipped whole stored payloads — the user's request text
included — on a status surface whose own docstring promises a content-light summary (it
is now a bounded row that also makes the previously chosen candidate id readable rather
than written and ignored). The final verification pass added two more, both in its own
budget work: a run that finished past its stated seconds budget reported `completed`
(the clock was only asked before each step, so a single-step plan could overrun its
whole budget unnoticed — `execute()` now asks once more after the last step and labels
the breach `budget_exhausted`/`deadline_exceeded` while keeping the completion verdict
it earned), and every non-proceed revalidation was stamped `kind: "state"`, so a
precondition the state could not settle reported `blocked` instead of
`needs_observation` (the stop now carries the gate's own verdict).

**Measured on this machine.** `scripts/benchmark_planning.py`: 13 deterministic
scenarios (A–M, 14 legs — the approval scenario is played with and without approval),
each checking **its own** expectation, all passing with the process exiting 0; **28
candidates compared, 64 search expansions, 7 step revalidations, planning mean 0.25 ms
/ max 0.625 ms**, and **20/20 estimates labelled `rule_based`** — with no predictor and
no learned rule wired, every estimate is a declaration, which is what it should say. The
benchmark was **mutation-tested** before it was trusted, and again on the audit's fixes:
flipping the refusal branch of `_status_for` back to `completed` made scenario G fail,
and disabling the post-run clock check made the new scenario M fail — each made the
script exit 1, and each revert was verified byte-identical (the last by sha256).

**Gates on the final tree.** `tests/test_goal_planning.py` **90 passed** (the build's
87 plus the audit's 3 run-limit pins); planning/reliability/persistence/world **372
passed + 50 subtests**; application/API/reference-sync **40 passed + 250 subtests**;
config/events/route-shape/web **133 passed + 124 subtests**; benchmark **14/14 with
exit 0**; full regression in 4 disjoint slices measured during the phase build, **3,789
passed,
0 failed, 12 skipped, 2,192 subtests, all four exit 0** (708 + 639 + 1,362 + 1,080;
the 12 skips are all `playwright not installed`, confirmed with `-rs`); `mypy src` and `mypy src --platform win32` clean over 390 files;
`generate_api_reference.py --check` → in sync; `dead_code_hunt.py planning` finds
nothing from this phase. A REAL uvicorn server on `127.0.0.1:8001` started from an
isolated data directory passed a **30/30** scripted HTTP workflow — plan (running
nothing) → run that refuses to claim completion while nothing observed the condition →
`POST /world/observe` → `completed` and verified — and a **restart restored 3 goals with
0 skipped**, keeping status, request, conditions and decomposition while correctly
restoring **no plan**. CI is the one item reported as unverified rather than passed
(§19 of the report): the verification above is local, and this repository has been
broken before by a defect only Linux CI could see.

**Deferred, on purpose** — Phases 25–26 (embodied/game agents,
generalization/ARC/intelligence evaluation), declared as the two `future` rows
`planning.game_agent` and `planning.generalization`; a learned predictive model
(`planning.prediction` is provider-dependent); a web panel and a CLI command for goal
planning; and any claim that a plan is a success. Twenty capability rows: 13
IMPLEMENTED, 2 PARTIALLY_IMPLEMENTED, 3 PROVIDER_DEPENDENT, 2 FUTURE, with live
availability read from the manager on every call.

## Phase 28 — Multi-Agent Collaboration (PASS, focused-verification closure)

A coordination layer now sits above the existing Phase 12 `AgentRegistry` and
`SpecialistPipeline`; it does not fork either. Four real pipeline specialists
(research, coding, data-analysis, verification) are registered, and the engine
assesses benefit, decomposes an objective into a validated dependency graph,
assigns candidates, runs independent ready subtasks concurrently under a
bounded semaphore, orders dependents, isolates declared context, records
structured messages, surfaces or evidence-resolves conflicts, and aggregates
only independently verified results. Coding plans require `authorize=True`;
writes are never retried. Tasks persist under `collaboration`; a running task
restores as INTERRUPTED and is never replayed, while completed results survive
and `resume()` is explicit; a resumed write/execute plan needs fresh
`authorize=True`, and a non-idempotent started unit is failed rather than
replayed. A live availability probe keeps an unavailable agent out of the
schedule, an agent response that is not COMPLETED is a failed subtask, and
agent-reported numeric usage is aggregated. Phase 27 captures the evidence as
`collaboration.<mode>`.

Verification: **46 Phase 28 tests passed** (real CSV analysis and independent
recomputation, real file write + pytest in a disposable project, parallel
timing, dependency context, unavailable-agent filtering, non-completed
responses, usage aggregation, rate-limit backoff, retry/reassignment, timeout,
failure isolation, authorized cancellation/resume, conflict surfacing/resolution,
idempotency, persistence, learning and HTTP). Relevant regressions: **245
passed / 561 subtests** across config/application/API/continual/specialist
files, plus **121 passed / 13 subtests** in the agent dependency group. API
reference: **395 routes in sync**. Benchmark on a 20,000-row, 3-column CSV:
single agent **135.79 ms**; four-way collaboration median **572.43 ms**, 4/4
verified, measured parallelism **1.49**; serial collaboration **592.00 ms**,
parallel-vs-serial **1.03×**. Collaboration intentionally costs more on this
small dataset because it adds independent verification.

Remaining gaps are explicit: usage is only the sum of numeric fields agents
report (no central token budget or billing reconciliation), scheduling is not
CPU/GPU/memory-aware, provider quota discovery/capability preflight is absent,
and a collaboration web panel is not implemented; the coding scenario used a
disposable project and controlled change builder; the full repository suite was
not completed. No commit or push was made. Details in
[PHASE28_REPORT.md](PHASE28_REPORT.md) and
[MULTI_AGENT_COLLABORATION.md](MULTI_AGENT_COLLABORATION.md).

## Completed Embodied Agents & Controlled Environments (Phase 25)

`embodied/` (9 Python files including `__init__.py`, 5,705 lines in the current tree) is an embodied-agent framework over a
controlled environment, and the whole cycle runs in the shipping build:
**observe → interpret → update the world model → identify the objective → select an
action through Phase 24 → check preconditions and safety → execute through the ONE
approved input door → observe the result → verify → update memory and trajectory →
recover or replan**, ending as one of `completed`, `budget_exhausted`,
`environment_failed`, `agent_error`, `denied`, `stuck`, `cancelled`, `interrupted`.

**The environment is owned and reproducible.** `GridWorldSimulation` is a
deterministic grid with walls, an agent and one collectible target, with structured
readings, optional fogged readings (unlabeled regions only) and four named fault
injections (`timeout`, `drift`, `reject`, `freeze`). Seven named scenarios
(`open-east`, `detour`, `drifting`, `refusing`, `frozen`, `timing-out`, `fogged`)
cover the happy path, a wall to route around, an environment that disagrees with the
input, a controller that refuses, an environment that stops answering, an input that
never reports back and a reading with no state at all. A scenario is *configuration*,
so `gridworld:detour` is its own environment id and never a mutation of a world
somebody else may be driving.

**One door, and nothing is forked.** Every input leaves through
`EmbodiedManager.execute_step`, reached as an `environment_input` plan action and
deliberately LAST in the step-handler table so every existing gate runs first. The
door checks the session (live, not paused, not awaiting revalidation), the allowlist by
name, the connection, the pace, the duration clamp, the permission layer, and it
records the result on the SAME automation audit trail the desktop, browser and phone
controllers write to. Phase 24's `GoalManager` selects and authorizes what is sent — a
session with no planner wired refuses to run rather than falling back to a private loop
— Phase 22's world model takes each reading as an observed fact with provenance, the ONE
`EventBus` carries 13 typed events, the ONE `CapabilityRegistry` holds 18 declared rows
with live availability, and the shared `JsonStateStore` persists every session under one
key.

**Honesty is enforced in code.** Only a fresh *structured* reading may authorize a
state-dependent action; a stale one is reported and refused. A region detected in a
frame is never given a name nothing supports (`embodied.semantic_perception` reports
UNAVAILABLE with that reason). `effect_observed` distinguishes "confirmed" from "checked
and failed" from "could not check", and `None` is never rounded up. Completion requires
a **fresh reading** of the goal's own conditions, so a budget that runs out, an
environment that stops answering and a stuck position are their own endings with their
own reasons — and an unmeasured rate is `None`, never `0.0`. The action count is what the
**door** sent, a refusal ends the session instead of being retried through, a timed-out
input is re-read before anything else is sent, and a restored session comes back
INTERRUPTED and sends nothing until it has been revalidated against a live reading.

**Verified.** `tests/test_embodied.py` — 122 tests + 84 subtests: the contracts
(objective measurability, provenance, the three-valued verification, the registry's
refuse-by-name, the simulation's bounds, the tactical choice, the door's seven
refusals, the lifecycle and restore rules, the capability table, the config clamps) plus
workflows A–L over the real `create_app()` surface. `scripts/benchmark_embodied.py` — 9
scenarios that **check their own expectations** (9/9 matched): baseline 4 inputs in
182 ms, a 20-cell corridor 21 inputs in 1,052 ms (≈2.5 ms of loop work per input above
the configured 50 ms pace), `frozen` and `fogged` send **0** inputs, and the baseline
repeated 10× is median 195.8 ms with a 1.5 ms stdev. Seven mutation checks were run
against the real source (each re-applied, watched to fail, restored byte-for-byte), and the
closing verification audit added two more: the environment echoing the requested duration
instead of measuring it, and the input door dropping its clamp. A real `uvicorn` server
passed a **16/16** scripted HTTP workflow, and a two-boot restart run passed **13/13**
restore checks plus a **161-check** sweep of all ten routes — which is how the last two
defects were found.
**Eleven defects were found and fixed** (report §13) — the three that matter most were a
pause/resume/cancel that never reached the registry the door reads, the loop's own
revalidation never reaching that registry (so a resumed session could never act again),
and an input budget checked against a count synced a cycle earlier. The last two were
driving-only finds: after a restart a session in a configured world (`gridworld:open-east`)
could be reported RESTORED yet die with "environment … is no longer registered" because
nothing rebuilt the world it was created in, and the sessions list published whole records
(observation and trajectory) where its contract promises the lifecycle only, with the
record on the single-session view. The closing audit's three are the kind only a read
against the phase's own claims finds: a policy refusal that ended the session as
`budget_exhausted` (a budget that never ran out) and counted the refusal as an *invalid*
action, a duration pin that passed with the clamp deleted (the field it asserted on is the
elapsed time the environment measured, so the assertion could not fail), and a second
`HARD_MAX_INPUT_MS` plus a `_clamp` whose result was discarded on every path — which is why
the pin could not see it. Details in
[docs/EMBODIED.md](EMBODIED.md) and [docs/PHASE25_REPORT.md](PHASE25_REPORT.md).

## Completed Generalization, ARC-style Reasoning & Intelligence Evaluation (Phase 26)

`generalization/` (13 Python files including `__init__.py`, 7,670 lines in the current tree) is the last phase of the intelligence
roadmap, and it answers one question: **does a rule inferred from examples still work
on an example that was never shown?** Anything else is not called generalization.

The cycle the phase names is implemented arrow by arrow — define task → establish
baseline → present unseen example → observe input → identify structure → form
hypothesis → generate candidate → verify → measure performance → compare against the
baseline → classify failure → record evidence → re-evaluate — as records rather than
narration. A task is a request, a success condition, a verifier, examples, an unseen
input and a **hand-written answer key**; `validate_task` refuses one with no success
condition (a task nobody can verify), no answer key, an unknown verifier or empty
examples, and the refusal names which rule refused it. The corpus is 39 tasks
(19 fitting, 20 held-out) across six families — `grid_transform`, `spatial_relation`,
`state_transition`, `small_planning`, `tool_selection`, `multi_step_reasoning` — each
with its own success condition and one of seven verifiers.

**A rule is believed only when it reproduces every example exactly.** The grid
capability is a named, enumerated library of 22 pure operators composed to depth 2:
the search proposes parameters from the examples and believes nothing until every
example is reproduced. Two rules that both fit and disagree report `ambiguous`; what
the library cannot express reports `unsupported`; neither is counted as a solve. The
phase's own words are enforced in code — `generalization.arc_general_solver` is
`partially_implemented`, and there is no general ARC solver.

**Held out means held out.** Three leakage checks run before every evaluation — a task
id in both splits, a held-out answer already present among the fitting examples, and an
example flagged `seen` while tuning — and with `require_clean_splits` (the default) a
run over a dirty split is **refused with 422** rather than reported. A run carries an
outcome fingerprint over what decides its numbers (task, status, candidate, source,
prediction, exact match) and nothing else, so two identical evaluations reproduce it
with different run ids.

**Measured on this machine.** Candidate `infer` over the 20 held-out tasks: **16 solved,
2 ambiguous, 2 unsupported, 0 failed, 22.5 ms** (grid family 8/10 at 0.89 cell accuracy
after examining 1,018 candidates). Baseline `identity`: 1 solved, 10 unsupported, 9
failed. `compare`: 16 improved, **1 regressed** — the ambiguity probe whose answer
equals its input, which the identity baseline echoes and the candidate honestly refuses
to guess — 3 unchanged, `baseline_preserved: true`. There is **no aggregate score**
(`aggregate_score: None`): the families are measured in different units, so a blended
number would hide a family failing behind a mean.

**Nothing is forked.** Five typed `generalization.*` events travel the ONE bus through
an injected observer seam; 22 capability rows sit on the ONE registry (16 implemented,
`arc_general_solver` partial, `model_proposed_rules` provider-dependent,
`single_intelligence_score` and `synthetic_results` unavailable, `training_from_findings`
and `gameplaying` future); the runs persist through the shared `JsonStateStore` and a
restart restored 4 runs with 0 skipped while correctly **not** restoring registered
tasks; the game-evaluation contracts read Phase 25's session record; and
`overview()` publishes 13 honesty flags — a general ARC solver, hardcoded benchmark
answers, seeing the held-out answer key during the search, leaking held-out answers into
tuning, a single intelligence score, fabricated scores, labelling a mock result as real,
training anything, downloading models, changing production weights, starting training
automatically, claiming gameplay, and bypassing permissions — all **false**.

17 routes in all five contract places — **265 routes = 265 consumers**, `docs/API.md` in
sync — all `no-render`, because this phase has no panel and the contract says so instead
of inventing a control. Verified by `tests/test_generalization.py`,
`scripts/benchmark_generalization.py` (**10/10 self-checking scenarios**, one of which
refuses a leaked split), and a real `uvicorn` server that passed **90/90** boot-1 HTTP
checks plus **7/7** restart checks.

**Six defects were found and fixed** — two by the first verification pass (the evaluate
route and the API reference promised a fingerprint on the run that only the export carried;
and `--json` in the benchmark crashed on a slots dataclass's missing `__dict__`, so the
machine-readable form of the benchmark could not run at all) and **four by a dedicated
verification audit that drove 59 probes through the shipped API** (36 engine-level, 23
through the real application, HTTP, a real Phase 25 embodied session and a restart): a
refused evaluation announced nothing on the bus although `generalization.leakage_detected`
exists for exactly that case; every stored run reported `checked: false, clean: None` for
the very leakage check that had gated it; the frozen settings omitted
`evaluate_held_out_only`, so a run that measured 20 of 39 tasks could not say why; and a
docstring claimed the Phase 15 trajectory layer consumes these runs when the recorder
observes the core task lifecycle only (the claim was corrected, not the code bent). The
audit also proved the leg a fresh install cannot reach — the game-eval contracts over a
REAL embodied session — and four `VerificationAuditTests` now pin all of it. Details in
[docs/GENERALIZATION.md](GENERALIZATION.md) and [docs/PHASE26_REPORT.md](PHASE26_REPORT.md).

## Integration & Performance Audit (Phases 1–26)

Audited 2026-10-16 against commit `ec03e87` on `main` (clean tree, in sync with `origin/main`).
Full report: [INTEGRATION_PERFORMANCE_AUDIT.md](INTEGRATION_PERFORMANCE_AUDIT.md).

**Verdict: PASS WITH LIMITATIONS.** Every phase surface is reachable on the running application,
and the Explore latency regression is reproduced, explained and fixed. Three confirmed defects
were fixed, each with a mutation-verified regression test:

- **Explore's search stage was an unbounded sequential cascade.** One query at a time across three
  providers, each with a 10 s socket timeout, then the whole cascade retried when the result came
  back empty — **22 network calls**, counted from the shipped control flow. The same simulation
  measured **210.2 s (3.50 min) before and 70.1 s (1.17 min) after**. The independent queries a
  research run issues now run as ONE concurrent wave bounded by
  `ExploreService.search_budget_seconds`.
- **The Explore network stack blocked the asyncio event loop** (`urlopen` called from `async def`
  in `providers.py` and `web_search.py` — only `PageReader` used a worker thread). One research run
  stalled every other task in the process for **3.654 s**; the same heartbeat measures **0.270 s**
  now.
- **`PageReader.read_many` documented a batch deadline it did not have.** It stops at
  `batch_deadline_seconds`, so the property its docstring claimed is now true.

One further confirmed defect was **fixed in a follow-up change on the same tree**:
`GET /intelligence` took **22.1 s** because the routing report asked five selection questions,
every one of them probing an unreachable local runtime twice, and the route's own runtime block
probed it again — **eleven** bounded probes to answer one status read. A request-scoped probe
memo (`ModelProbeSnapshot`) now gives the whole read **one probe budget, two probes**, measured
live at **22.105 s → 4.026 s** (81.8% faster, 5.5×) with the selection results byte-identical.
It is not a negative cache: the memo is created and dropped inside the call, so the invariant
that "a miss is never cached, so pulling the model later is picked up without a restart" still
holds — verified live in both directions on a running server (a runtime appearing after boot was
discovered with no restart; one disappearing was not served from a stale answer). Pinned by
`tests/test_model_probe_dedup.py` (18 tests, mutation-verified).

Measured on the real API after the fixes: `POST /ask` *"What is 9 times 9?"* → 200 in **0.235 s**
(route `chat`, answer 81); `POST /explore` *"why do cats purr"* → 200 in **5.59 s** with 3 sources,
5 videos and a real answer. The historical 5–6 s baseline is **not reproducible** on this host —
the baseline commit itself measured 9.2–10.7 s cold — so the honest statement is that the healthy
path today is ~5.6 s over HTTP while the 3–4 minute path was real and is now ~1.2 min.

The four CI checks: both mypy views (**PASS**, 412 files, 0 issues) and the API-reference sync
(**PASS**, `docs/API.md: in sync`) are green. The test matrix is **FAIL as executed on this host** —
3,999 passed, **5 failed**, 12 skipped across the whole suite (report §10) — and all five failures
are the Phase-14 resource governor refusing a training run on a machine down to 337 MB free; both
affected files pass 179/179 in isolation on the same tree, so none is attributable to this change.
The Python 3.12 matrix leg and Linux CI are **UNAVAILABLE** here. Because the test matrix is not
green, **nothing was committed or pushed**: the four Explore fixes and their tests stay in the
working tree with the reason recorded in the report's §13. Playwright remains absent (12 skipped),
and camera, VLM, model-backed prediction, cloud and real-gameplay capabilities remain UNAVAILABLE.

## Full Application Real-User Acceptance Audit (Phases 1–26)

Audited 2026-10-17 against `ec03e87` on `main`, working tree dirty with the preceding Integration &
Performance Audit (preserved, not committed). Reports:
[REAL_USER_APPLICATION_AUDIT.md](REAL_USER_APPLICATION_AUDIT.md) and
[REAL_USER_FEATURE_INVENTORY.md](REAL_USER_FEATURE_INVENTORY.md).

**Verdict: PASS WITH LIMITATIONS.** Every discovered user-facing feature was exercised through
its real entry point: **265 HTTP routes** (124 GET, 141 POST) called over live HTTP against a real
server, and **all eleven UI panels** driven in a real browser with genuine typed input and clicks.
The API surface answered with **zero server errors** — 156 OK, 108 contract-correct refusals whose
messages each named what was missing. Three defects were confirmed, fixed and pinned:

- **Incomplete bodies returned HTTP 500 with a traceback.** Nineteen handlers indexed a required
  field with `payload[key]`, so `POST /plan {}` answered `500 Internal Server Error` and logged
  `KeyError: 'goal'`. The existing field guard was generalized to `_required_field` (refusing a
  missing, blank **or JSON-null** value) and used at all 19 sites: **19/19 now return `422` naming
  the field, 0 × 5xx**, verified live after a restart. `RequiredFieldValidationTests` (4 tests,
  38 subtests) pins it, including the `str(None) == "None"` case that the first fix got wrong.
- **Every chat turn was stored and rendered twice.** The turn was written by two owners: the server
  appends the pair in `handle_request` (the path the UI, the CLI and the GUI all take) *and* the
  browser posted the same two turns to `/chat/history`. One typed message produced four transcript
  rows, and a reload rendered every message twice. The server is now the single writer (the client
  only reads the thread and migrates a legacy localStorage copy once): verified live — clear, type,
  send, reload → **exactly one pair**. `ChatTurnRecordedOnceTests` pins the count, and the
  source-contract test was rewritten to forbid the client-side append from returning.
- **`/automation` reported `id`, its actions demanded `automation_id`.** Posting the report's own id
  back was refused. Both spellings are now accepted; `AutomationIdSpellingTests` pins it. Verified
  live: the id read from `/automation` drove approve → run, leaving the task `scheduled` with
  runs 1, failures 0, and an audit record carrying its `automation_id`.

Verified end to end, live: Explore research with **8 ordered `explore.progress` frames** on the
SSE channel; routing (six utterance families landing correctly, plus a live gate-by-gate trace
from the Routing panel); planning and the agent loop returning a verification verdict; a code plan,
scaffold, save and re-run; a scheduled automation through the permission gate; teach → recall; and
**persistence across a real restart** (32 chat turns, the taught fact, a changed setting, the
scheduled task with its parsed schedule, and the build artifacts all survived).

Measured on this host: `/ask` local **252.6 ms median**; `/explore` **~3.3 s uncached** and
**3.8 ms** on a 900 s cache hit (the cache key includes the synthesis provider, so a mode switch
cannot serve a stale report); `/intelligence` **4.04 s** and `/diagnostics` **2.03 s** are whole-
report reads; startup READY in 5–8 s. The build stayed honest throughout: no GPU, thermal sensor,
vision model, prediction model or local LLM produced `Unavailable`/`model_unavailable` **with the
reason**, never a fabricated figure.

The four test files my changes can reach (`test_web_api.py`, `test_chat_transcript.py`,
`test_web_platform.py`, `test_brain_mode_and_tasks.py`) were run in full and **passed: 147 tests,
380 subtests, 0 failures, exit 0 (16:28)** — the pre-existing tests in those files pass alongside
the new ones, so the 41-call-site guard rename and the single-owner chat change broke nothing they
cover. Limitations, not passes: the **full 2,254-test suite** was not run in one go;
**ruff is not installed here**, so `mypy` was the static check and is clean;
real desktop/browser/phone execution, real model inference and GPU/NPU telemetry are unavailable on
this machine. Documented follow-ups: a rate-limited page fails silently (two or three tabs exhaust
120 req/min and the panels stay empty with only a console error); `docs/AGENTS.md` still describes
chat history as localStorage-resident while the code moved it server-side; `docs/PHASES.md` stops
at Phase 15 while the build is at Phase 26. Nothing was committed or pushed.

## Game-Control Readiness Audit (Phases 1–26)

A read-only audit of the interfaces a game would have to be driven through, measured on this host
rather than inferred from capability names. Report: `docs/GAME_CONTROL_READINESS_AUDIT.md`.

**Verdict: NOT READY for real-time gameplay. GO WITH LIMITATIONS for a slow or turn-based game,
and only where every action is a label visible on screen.**

What works, proven against a disposable window this audit created and owned: the full
**observe → locate → act → verify** loop completed in **6148.5 ms** — real Windows OCR located the
label at (1055, 269) in 618.4 ms, the cursor moved to the target exactly, the click was received
as `M_PRESS`/`M_RELEASE`, and the before/after diff verified the change (8.35 %,
`change_near_click: true`). A key press was received as `KEY_PRESS` **and** `KEY_RELEASE` in
272.4 ms, and every run ended with presses equal to releases — input can never be left stuck down.

What blocks play: one capture is **571.0 ms** → **1.75 Hz** observation (the frame sampler's own
floor is 5 fps, so acquisition is 3.3× slower than the layer built to consume it); a minimal
capture+keypress+capture loop is **0.71 Hz**; there is **no coordinate-addressed input action** and
**no key hold** (`SendKeys('{a 5}')` is five taps, not a hold); a window can be named but not
measured (no rect/client area); and the **agentic observe layer is not wired to the desktop** —
`window_probe` is never passed and `observe()` runs without a `screenshot_path`, so it returns
`source="none"` with 0 elements and a run verifies against nothing (honestly reporting failure).

## Game-Control Readiness Remediation (Phases 1–26)

All six essential blockers from the audit above were implemented and measured on this host
(2026-10-17). Full evidence and before/after tables: `docs/GAME_CONTROL_READINESS_AUDIT.md` §10.

**Capture (E1).** `desktop/capture.py` now owns a **persistent** PowerShell worker — one process
serves every frame, started lazily, restarted once if it dies, with the old one-process-per-frame
path kept as the fallback. Same-host comparison, both arms in one run: **1.70 → 8.23 fps**
(median 587.6 → 121.3 ms, p95 607.5 → 129.0 ms; repeated 1.65 → 8.27 fps, 566.7 → 120.7 ms).
12/12 frames distinct and fresh, 1 worker spawn, ~150 MB working set, cleanup verified. `fresh`
now means *this call produced this frame* (previous mtime + recency + a real PNG), not "a file
exists".

**Input (E2–E5).** New actions `MOUSE_MOVE`, `MOUSE_CLICK`, `MOUSE_BUTTON_DOWN/UP`, `KEY_DOWN/UP`
and `WINDOW_GEOMETRY`, planned, catalogued, permission-declared, and injected through the same
DPI-aware worker that captures. Live, against a disposable window the probe owned: move **8.5–14.1
ms** (cursor landed exactly), click **15.0–21.2 ms** (window received press+release), a genuine
**0.46 s key hold** (one press during, one release after — not `SendKeys`' five taps), holds
released on `stop_input()` (**presses == releases, 4/4**), and clicks outside the client area or
on the title bar **refused**. `InputGuard` is the only path that sends input, so the release is
structural. The live probe also found a real bug the existing tests could not: the worker reports
the client rect as (offset, size), and containment read the size as an absolute edge — valid
clicks on the right half of any window not at (0, 0) were refused. Fixed, with five tests against a
non-zero-origin window.

**Observation (E6).** The application now passes `window_probe`, an approval-gated capture, and
the OCR reader into `UiPerceptionEngine`, and the orchestrator requests desktop layers for every
non-browser task. Measured on the same engine: **`source="none"`, 0 elements, no evidence** became
**`window_probe+browser_dom+screen_text`**, 7 window elements, 265 OCR words, 1,846 characters,
`evidence=true`. Steady state **1.34–1.38 s** (first call 3.12 s); capture 250.7 ms, OCR 690.9 ms,
window probe 349.5 ms. Browser observation is untouched (a desktop-less observation pays for neither
a capture nor a probe). Verification needles no longer accept generic words like "application" —
with real observations that matched `ApplicationFrameHost` and reported a stubbed action complete.

**Safety fallback.** Unmatched desktop phrasing is now refused (`status: "not_an_action"`, no
token) after the GIL fallback, instead of being aimed at `EXECUTE_SCRIPT`.

**Verdict: real-time gameplay is still NOT ready** — 8.2 fps warm, ~1.35 s per rich observation,
no frame timing, no DXGI duplication, primary display only, and keys are not window-validated. A
**slow or turn-based offline** evaluation is now supportable **without** the old label-addressing
restriction. Nothing was committed or pushed; no game evaluation was run.

## NovaForge NF-01 — Gameplay Workspace & Session Foundation

NovaForge has its first working surface: one sidebar panel, a backend-owned session that OBSERVES one
validated window, and persisted history. Report: `docs/NOVAFORGE_NF01_REPORT.md`. Test and check
results: 61 passed across `test_novaforge*.py`, `mypy src` clean (417 files), `docs/API.md` in sync,
14 route-contract tests + 320 subtests.

**What exists.** A validated mission (name, objective, target, success criteria, optional time limit
and action budget), a nine-state lifecycle whose illegal moves RAISE, and an observation loop that
pins the target's handle/pid (not just its title), captures through the existing persistent desktop
worker, refuses to record a non-fresh frame, crops to the window, records provenance and latency,
and publishes `novaforge.frame.captured`. Sessions persist in `JsonStateStore`; on boot a record left
mid-run is closed as `STOPPED/application_restarted` instead of being restored as a state the UI
would trust. Starting asks the one `PermissionManager` (`novaforge.session`, declared MEDIUM) and
stores which source decided. 12 authenticated routes, all declared in the API surface, the consumer
registry and `docs/API.md`.

**Exercised live**, against a disposable window with a ticking counter: 79 frames captured (newest 30
retained, sequence numbers prove the count), all fresh window crops at 1426 × 626, capture median
135.6 ms / p95 144.3 ms; the counter advanced in Forge Vision, **froze** on pause (3 min 11 s),
advanced again on resume, and killing the window auto-paused with `target_lost` instead of showing a
frozen feed as live. Cleanup on stop reported `presses 0 / releases 0 / held_after 0`.

**Found live and fixed.** The crop clipped a window extending past the captured display without
saying so; the frame note now reports the clipping (two tests). Start also re-validated by title only;
the validated handle/pid are now pinned through start and checked every tick and on resume.

**Verification pass (2026-10-17).** Re-audited against the phase's objectives by probing the seams
with raising doubles and reading the persisted state back. **Eleven defects found and fixed** (nine findings; two covered more than one symptom), each
with a regression test: a raising window probe returned HTTP 500 instead of "unavailable, with a
reason"; a raising geometry probe returned 500 on validate/start and FAILED a running session (now a
validation reason, and a mid-session `target_unreadable` pause that resume refuses honestly); the
window picker hid a second window with the same title while validation refused the mission as
ambiguous; the time limit was ignored while paused; the action budget was offered as a limit that
could never fire; a mission save claimed success when the store dropped the write; restart
reconciliation existed only in memory; and the panel said "No session is active" while running,
could let an older frame response replace a newer one, and leaked its object URL on session end. The
phase now runs **72 tests** (up from 61), with the paused-limit test mutation-checked; `mypy src`
clean, `docs/API.md` in sync, 18 route-shape tests / 90 subtests and 32 contract tests / 320 subtests
passing. Remaining: the action budget is stored but cannot apply in NF-01, `windows_available` is a
capability claim rather than a live probe, and the JS fixes were verified in Node and at HTTP, not
by replaying a browser race.

**Not in NF-01, and visibly not.** No decisions, gameplay input, objective verification, OCR, game
launch, or benchmarking. `COMPLETED` is unreachable because nothing verifies an objective; limits end
as `STOPPED` with a reason that says the objective was not verified. Proposed/Executed/Verified read
"Not available in NF-01", and the later-phase sidebar entries were disabled and labelled NF-02… (NF-02
is now implemented; see the NF-02 section below).

## NovaForge NF-02 — Forge Telemetry & Guardian

Telemetry and safety are now part of every NovaForge session, measured at the one place each fact
occurs rather than inferred. Report: `docs/NOVAFORGE_NF02_REPORT.md`. **Verdict: PASS WITH
LIMITATIONS.** Test and check results: `test_novaforge.py` 74 passed, `test_novaforge_ui.py` 25
passed (Node logic + a DOM-shim renderer suite over the real Telemetry/Guardian renderers),
`test_novaforge_api.py` 23 passed in 294.33 s; together with `test_route_shape_contract.py` 117
passed / 90 subtests; backend/frontend contract 10 passed / 289 subtests; `mypy src` and `mypy src
--platform win32` clean over 419 files; `docs/API.md` in sync.

**Telemetry.** One bounded `TelemetrySnapshot` per session record: frames, stale captures, capture
failures, measured capture latency (count, min, median, p95 only from 20 samples with the reason
otherwise, max, mean, and the exact 120-sample window the percentiles use), last frame age, frame
gaps against a cadence-derived threshold, monotonic active/paused seconds and pause count, state
changes, end reason, target checks/losses/changes/unreadable probes, the configured interval, and an
observed frame rate only when a second of active time and a frame exist. Zero is a measurement;
an unmeasured figure is `null` with a reason — actions are `available: false` (no action path) and
CPU/RAM/GPU/NPU report `unavailable` with their reasons, never an estimate. Tick persistence is
throttled to 2 s while lifecycle moves write at once.

**Guardian.** `guardian.py` derives safety state, target-validation state, limits, controls, cleanup
and a guarantee table from the authoritative record. Cancel and emergency stop share one bounded
abort: record the intervention, cancel the loop, wait at most `stop_timeout`, finalize through the
single path that releases input, persist, confirm — and a repeated request does nothing twice
(`already_stopped: true`). The time limit is checked while running and paused and is measured with
`time.monotonic()`, so a clock change cannot extend it. `input_safety_decision()` is the boundary a
future input phase must call: it refuses unless the session is RUNNING against its pinned target,
and at NF-02 it refused because no gameplay input path existed (`INPUT_PATH_AVAILABLE = False`).
*Superseded by NF-07 (below):* the boundary now admits a RUNNING session whose target identity was
confirmed for this run **and** whose build wires a gameplay input path, and the action budget is
enforced at execution.

**API and UI.** `GET /novaforge/sessions/{id}/telemetry`, `POST …/cancel` and `POST
…/emergency-stop` (authenticated, 404/409 as before, in all five registration places). The Forge
panel gained Telemetry and Guardian tabs, a Cancel button, per-metric `unavailable` rendering, and
an emergency stop that reports only the backend's confirmed result; a stale poll cannot overwrite a
newer render (`responseStillCurrent`). NF-02's sidebar entry is no longer "planned"; only NF-03…NF-06
remain disabled.

**Live-verified** against a disposable window through the served panel: the Telemetry tab showed 22
frames / 0 stale / 0 failures / 0 gaps with CPU-RAM-GPU-NPU `unavailable` and actions `unsupported`,
the Guardian tab showed the enforced limits and marked action budget and gameplay input **NOT
enforced**, and Emergency Stop reported only after the backend answered — "confirmed by the backend:
session STOPPED, input cleanup ok (no held input), bounded wait 8s", with the persisted intervention
`emergency_stop/stopped/5.8 ms` and cleanup `held_after 0`. That pass found one defect the unit tests
had not pinned: a Guardian abort persisted `end_reason: "stopped"` instead of naming the abort; it
now names it, with unit and HTTP assertions.

**Measured on this host** (historical baselines, not targets): persistent capture steady state
median 119.7 ms / mean 120.5 ms → 8.3 fps (NF-01 measured 135.6 ms median); telemetry aggregation
3.73–4.22 µs/iteration and snapshot serialization 0.0725–0.1121 ms, measured over `to_dict()` +
`json.dumps` (the earlier 0.0407 ms timed only `json.dumps` and is superseded). The two 60-frame
persistence arms now separate consistently — throttled 2.113/2.124/2.139 s versus
write-every-frame 2.323/2.385/2.389 s, i.e. 0.21–0.26 s per 60 frames (~9–11 % of loop wall time,
throttled arm always running first). It is a policy measurement on a synthetic capture, not a
gameplay claim.

**Verification pass (2026-10-17).** Six defects found by probing the seams and fixed with regression
tests: the input boundary trusted session state instead of a per-run confirmed identity (now
`SessionRecord.target_validated`, persisted and exposed as `guardian.target.validated`); the session
cap left evicted sessions' frame directories on disk forever; a restart that trimmed an over-cap
snapshot did not write the trimmed set back (both mutation-checked); `history()` shipped the raw persisted telemetry
(latency window) in every row despite promising compact rows; the cleanup note could claim "presses
matched releases" when releases outnumbered presses; and `scripts/benchmark_novaforge_telemetry.py`
timed only `json.dumps` while claiming `to_dict()` + `json.dumps`.

**Limitations.** No action-execution path, so the action budget cannot fire and no
proposed/executed/verified counts exist; no per-session CPU/RAM or GPU/NPU provider; the input
boundary is tested as policy, not against live input; `windows_available` is still a capability
claim; the UI was verified through Node-executed logic, the DOM-shim renderers and the HTTP
contract, not a browser race; the benchmark's two arms run sequentially, so a residual warm-up
effect cannot be fully excluded (arm order works against the measured difference); and an evicted
session's frames are deleted with it, so only the newest `max_sessions_kept` runs stay inspectable.
The full repository suite was not run. **NF-03 was not started.**

## NovaForge NF-03 — Evidence Timeline & Replay

Every NovaForge session now has an ordered, bounded, persisted evidence timeline and a read-only replay
surface. Report: `docs/NOVAFORGE_NF03_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-04, NF-05 and
NF-06 were not started.

**Timeline.** `timeline.py` records a typed event per fact — lifecycle transitions, target validation
and loss, frame capture/rejection/failure, observations, telemetry snapshots, Guardian interventions,
errors, input cleanup and timeline persistence results. Each event carries a unique id, a per-session
`seq` (the only ordering key), a wall-clock `at` label, `elapsed_ms` measured with `time.monotonic()`
from the session origin, its source, a bounded payload and bounded evidence refs. Unknown types are
refused, duplicate `event_id`s are ingested once, and `seq` stays unique and contiguous under
concurrent appends. There is deliberately **no** `action.*` or `verification.*` event: NF-03 has no such
stage and says so rather than emitting fiction.

**Persistence.** One snapshot per session in the shared `JsonStateStore`, written through the manager's
existing throttled path. When a session closes the manager reads the snapshot back and compares its
highest stored `seq` with the newest event in memory: success is `persistence.state: verified`, a
mismatch is `failed` with the expected/stored sequences, an error on the session and a
`timeline.persistence_failed` event. A restart restores the log; a session that predates it gets a
timeline reconstructed from the persisted record and every event is marked `derived: true`. Evicting a
session deletes its stored log so deleted evidence cannot be resurrected. The log is bounded at 240
events per session and reports how many old events retention dropped.

**Evidence.** References are bounded identifiers, never paths or image payloads; frames resolve through
the same confined frame boundary as the existing frame route, and a pruned frame resolves
`available: false` with the retention reason while the event stays inspectable. Verification found and
fixed a real provenance defect: the NF-01 record keeps only its newest 30 observations and numbers new
ones from the current list length, so several can share `index: 31`; index-only resolution returned the
**oldest retained** match — a different observation than the event named. Observation and intervention
refs now carry the recording timestamp, an index-only ref that matches several entries is reported
`ambiguous`, and regression tests pin both.

**Replay and comparison.** Three authenticated GET routes — `GET /novaforge/sessions/{id}/timeline`
(paged, filterable), `GET …/timeline/{seq}` and `GET /novaforge/timeline/compare?left=&right=` — in all
five registration places, with `docs/API.md` in sync. Nothing on the replay path can start, pause,
resume, stop, cancel or send input: `timeline.py` contains no lifecycle call, the handlers only read the
manager, POST is 405, and an HTTP test asserts a stopped session is unchanged afterwards. The replay
payload advertises `read_only: true` and `can_*: false`, and the new Forge **Evidence Timeline** tab
renders that banner from the flags. Failure classification names only evidence-backed categories
(`capture_failure`, `target_loss`, `timeout`, `guardian_cancellation`, `persistence_failure`,
`unexpected_exception`, `unknown`), marks each direct or inferred, cites its events, and never claims
success — `completion.verified` is always false because no verifier exists. Comparison renders 17 rows;
an unmeasured figure is `None` with a reason, never zero, and action/verification rows are
`available: false`.

**Panel.** The sidebar **Evidence (NF-03)** destination is now enabled and opens the sixth Forge tab:
session selector, category/source/severity filters, chronological list, event inspector with payload and
per-reference evidence state, authenticated frame viewer, Prev/Next, Load more, classification card,
two-session comparison card, and distinct loading/empty/unavailable/auth-error/persistence-error
states. A stale session/filter response and a stale frame response are both discarded by request
tokens. Benchmarks, Evaluation and Forge Coach remain disabled.

**Verified (second pass included).** `test_novaforge_timeline.py` + `test_novaforge_ui.py` **83 passed**
in 4.97 s; all four NovaForge files (`test_novaforge.py`, timeline, UI, API) **187 passed** in 408.97 s;
`test_route_shape_contract.py` + `test_web_platform.py` **63 passed / 416 subtests**; both mypy views
clean over 420 files; `docs/API.md` in sync; every static JS file passes `node --check`; the panel was
re-verified live in a browser after a server restart (74-event session; only the limitations that apply
rendered; the event count read 74 of 74). Measured in the latest run: append **10.285 µs/event**,
snapshot write **1.315–4.078 ms** (1–240 events, 935 B–170,575 B), read+restore **1.571–20.962 ms**,
timeline page **7.516 ms**, single event **0.015 ms**, compare **0.205 ms**, restart read **7.714 ms**.
A second verification pass fixed six more things: an oversized persisted integer or deeply nested payload
could raise out of a timeline load (now bounded); an ambiguous intervention reference reported the wrong
"no timestamp" reason; a failed shutdown stop path could lose the final events (now flushed in a
`finally`); the roadmap card claimed NF-03 was unimplemented and called it per-action replay; a loaded
page's event count showed the newest page's size; and a recorded timeline listed the derived-order
caveat it does not need.

**Limitations.** No action or verification stage exists, so the timeline records none and comparison
reports both unavailable; derived timelines order by wall-clock timestamps that can tie and have no
elapsed time; 240 events per session is a hard bound that drops old events (reported); old frames are
deleted by the existing retention policy and their references explain it; observation indexes remain
non-unique at the record level (NF-03 compensates with timestamps, but an index-only ref is
unresolvable); the live UI check used a deterministic capture double rather than a real game; and the
full repository suite was not run.

## NovaForge NF-04 — Benchmark Lab

NovaForge runs are now **measurable on the same basis**: a benchmark run is one real observation session,
measured from its own telemetry and evidence timeline, persisted as a versioned record, aggregated over
eligible attempts and compared only when the configurations match. Report:
`docs/NOVAFORGE_NF04_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-05 and NF-06 were not started.

**Catalog.** `benchmark.py` declares a versioned scenario catalog — `observation-baseline`,
`capture-latency` (percentiles only from 20 samples), `observation-continuity` — and lists
`gameplay-objective` as an **unsupported** entry with the reason it cannot run (no decision pipeline, no
input path, no objective verifier). Every runnable scenario declares `act: false`,
`verify_objective: false` and a verifier `{available: false}`. A 25-entry metric catalog types each row
`measured`, `derived` (formula and both inputs named) or `unsupported` (with `available: false` and a
reason); an unmeasured figure is never zero. Configuration is validated (budget 1–300 s, interval 0.05–5 s, notes ≤500 chars,
scenario minimum frames), and invalid input is a 422 rather than a clamped run.

**Runner.** `benchmark_lab.py` runs one attempt at a time on the manager's one session slot, validates
the scenario and the **live** window in preflight (which starts nothing), bounds the attempt by the
budget plus a hard deadline, and cancels through the session's normal stop path so input cleanup and the
intervention record still happen. The terminal status is decided from the session's real ending —
`completed` only for a time-limit/completed session with the scenario's minimum frames and latency
samples, `aborted` for cancellation/deadline/shutdown, `failed` when the session failed, `invalid` when
start was refused or the minimum data was not recorded. A completed run means **data complete**; every
reason says no objective is claimed. Runs persist in the shared `JsonStateStore` under one namespace with
a 60-attempt cap; a stored `running` record from a dead process is recovered as `aborted`, never
resurrected as active.

**Aggregate and comparison.** Aggregation is cohort-scoped to the newest eligible run's configuration,
target geometry and operating system — a 10 s and a 300 s run are never pooled — names that cohort,
lists completed runs on another basis as `excluded_by: configuration`, and reports per-metric
median/mean/n/min/max/stdev (sample formula, `None` below two samples) over the cohort only. Comparison refuses incompatible pairs with the reason (scenario, version, budget, interval, window
title/geometry, operating system, mixed configurations, non-eligible runs) and returns `not_established`
with its explanation instead of naming a winner — NF-04 invokes no model or policy, so no model can be
declared superior.

**Panel.** The sidebar **Benchmarks (NF-04)** destination is now enabled and opens the seventh Forge
tab: catalog and scenario detail, live window picker, budget/interval/notes, **Validate before Start**,
live run card, history (every attempt, status and reason), aggregate, run detail with typed metric rows
and JSON export, and the compatible-comparison card. Loading, empty, unavailable, auth-error and
conflict states are distinct; a stale poll cannot overwrite a newer render.

**Verified.** `test_novaforge_benchmark.py` **42 passed / 60 subtests**; `test_novaforge_ui.py` **48
passed**; `test_novaforge_benchmark_api.py` **15 passed** (212.64 s) through the real `create_app()`; the NF-01/02/03
regression files added **147 passed** (116 unit/timeline + 31 HTTP) — **260 NovaForge tests** in all;
`test_route_shape_contract.py` + `test_web_platform.py` **63 passed / 425 subtests**; both mypy views
clean over 422 files; `docs/API.md` in sync; every static JS file passes `node --check`.
The panel was verified live against a real Notepad window: preflight reported 1388 × 1294 px and 17
expected opportunities, two identical 4 s runs completed (6 and 7 frames; 201.242 / 206.828 ms median
latency), the aggregate read `2 ELIGIBLE / 2 ATTEMPTS`, comparison was `COMPATIBLE` with a
`Not established` verdict, JSON export was enabled, and the console held no errors. Measured:
finalize **17.72–19.84 ms** including the verified write-back (collection 0.24–0.58 ms),
`history`/`aggregate`/`compare` **0.08 / 0.83 / 0.35 ms**, restart read **0.06–0.13 ms**, snapshot
**42,534 B** for 3 runs and **84,931 B** for 6 (~14 KB per run; ~0.84 MB at the cap), session overrun
**20–80 ms** on a 2 s budget. A second,
adversarial pass found and fixed nine defects (empty reasons on six unavailable rows, a median quoting
the p95 rule, boolean/fractional config coercion, pooled incompatible aggregates, first-run-only
side checks, unverified persistence, `null` duration rendered as `0.0 s`, "retained frames" for three
references, and tab re-entry resetting the form); each has a regression test and the fixed panel was
re-verified live against Notepad.

**Limitations.** No model, policy, action or objective evaluation exists, so `model`/`policy` are
`available: false` and gameplay is an unsupported catalog entry; one run at a time shares the one session
slot; retention is 60 attempts and snapshot size grows linearly (~14 KB each); p95 needs 20 samples and
covers the telemetry's bounded newest window; capture is primary-display and window-cropped; the live
check used Notepad, not a game; and the full repository suite was not run.

## NovaForge NF-05 — Controlled Game Evaluation

NovaControl can now evaluate a compatible environment **one at a time, baseline first, and only what it
can actually observe**: a versioned compatibility registry decides whether an environment may be
evaluated and in which mode, readiness is judged against the live window before anything starts, and the
result is a per-game report that links to the evidence instead of asserting a score. Report:
`docs/NOVAFORGE_NF05_REPORT.md`. **Verdict: PASS WITH LIMITATIONS.** NF-06 was not started.

**The result is negative, and that is the finding.** `games.py` registers three environments —
`disposable-window` and `offline-game-window` (both `OBSERVATION_ONLY`) and `gameplay-objective`
(`UNSUPPORTED`) — and the catalog's own summary is `2 runnable · 2 observation-only · 0 controllable`.
Validation refuses to let that be papered over: a `SUPPORTED*` entry must declare the `control` mode
**and** an available input path **and** an available objective verifier ("capture alone is not
control"), an `OBSERVATION_ONLY` entry may not declare `control`, an unsupported one may not declare a
mode at all, and **no record may claim launch support** — NF-05 never launches or installs a game.

**Readiness is a gate, not a formality.** `readiness_checks` judges 14 checks per request against the
live window — compatibility, evaluation mode, target identity and uniqueness, fresh-frame capture,
observation source, the objective verifier, the gameplay input path, the Guardian stop/cancel paths,
input cleanup, benchmark configuration, evidence persistence, the offline declaration and the exclusive
session slot — each with its evidence and, when it fails, its reason. A capability that does not exist is
`unavailable` (the objective verifier, with its reason) rather than a green row, and a required failure
**refuses the run**: there is no override in the UI and none in the API.

**An evaluation is a record around one NF-04 benchmark run, never a second runner or lifecycle.**
`evaluation.py` composes the benchmark lab over the NF-01 session manager, so one session slot, the
Guardian's stop path, NF-02 telemetry and NF-03 timeline evidence all apply unchanged. Start re-validates
server-side, requires an explicit `confirm: true`, enforces the pinned target identity, refuses (409) a
second concurrent evaluation — and still **retains** the refused attempt as `invalid` with its reasons,
because hiding an attempted evaluation is the same lie as hiding a failed one. Terminal statuses are
`completed` (data completeness, as the record's own reason says), `failed`, `aborted`, `invalid` and
`unsupported`.

**Baseline-first.** The oldest completed valid evaluation of a game/scenario/version is the baseline;
later ones are candidates compared through NF-04's own compatibility rules (scenario, budget, interval,
window geometry, operating system), which refuse an incompatible pair with the reason instead of
producing a delta. The verdict is `not_established` — NF-05 invokes no model and no policy, so declaring
one superior would be fiction.

**Honesty is literal on the wire.** Every record and report carries `objective.verified: false` with the
reason, `objective_verified: false` and `real_gameplay_control_exercised: false`; no frame payloads are
copied (the report links to the benchmark record, the session, the timeline and the telemetry) and
`missing_evidence` names whatever is absent. Nine authenticated routes in all five registration places;
the eighth Forge tab (registry, compatibility detail, readiness checklist, Validate→confirm→Start,
live card, history, report with comparison table and JSON export) is reached from an enabled sidebar
destination while **Forge Coach stays disabled and labelled NF-06**.

**Verified.** `test_novaforge_evaluation.py` **37 passed** and `test_novaforge_ui.py` **61 passed / 31
subtests**; `test_novaforge_evaluation_api.py` **12 passed** (176.72 s) through the real `create_app()`;
the NF-01…NF-04 regression added **172 passed / 97 subtests** plus **31 + 15 HTTP passed** — **328
NovaForge tests** in all; `test_route_shape_contract.py` **18 passed / 90 subtests**, `test_web_platform.py`
**45 passed / 344 subtests**, `test_web_api.py` **75 passed** (run in three `-k` groups; the file exceeds
the 600 s single-invocation limit), `test_focus_rings.py` **7 passed**; both mypy views clean over **424
files**; `docs/API.md` in sync; every static JS file passes `node --check`. Measured
(`scripts/benchmark_novaforge_evaluation.py`, deterministic capture seam): preflight **0.198 ms**, three
2 s evaluations **2139.95 / 2182.30 / 2204.94 ms** wall (50–100 ms session overrun), `get`/`history`/
`baseline`/`report` **0.001 / 0.017 / 0.053 / 0.101 ms**, restart read **0.018 ms**, snapshot **56,903 B**
for 3 evaluations (~19 KB each; ≈1.1 MB at the 60 cap). Live-verified in a browser against a real Notepad
window: readiness passed with the measured identity (`handle 1049688 · pid 32468`), Start stayed disabled
until the confirmation box was ticked, two 3 s runs completed (baseline then candidate, comparison
`Compatible` / `Not established`), the report read `Objective verified — no`, the **Open Evidence
Timeline** link opened the session's timeline, and the console held no errors. A verification pass found
two defects, each fixed: `.field { display: flex }` silently defeated the `hidden` attribute (the
not-required offline declaration stayed on screen while the DOM said it was hidden) — one global
`[hidden] { display: none !important; }` rule fixed it and the redundant `.command-palette[hidden]` rule
was deleted — and two mypy errors in the new module were fixed with real annotations. A later verification pass found two more: a readiness row could blame a window it never measured (a request refused for a bad budget reported `target_identity` as unidentified while `target_uniqueness` passed on a check that never ran), and a refused `control` attempt was retained as an `observation_only` record. Both are fixed and pinned, four report claims that had no test behind them now do, and the final tree re-ran at **350 NovaForge tests** (119 evaluation + panel, 28 HTTP through the real `create_app()`, 217 NF-01…NF-04 + platform, 49 NF-01…NF-04 HTTP and route-contract; both mypy views clean; `docs/API.md` in sync) with a live pass repeated against a fresh server on 8001 after a stale one was found still answering with the pre-fix build.

**Limitations.** No environment is controllable and no objective verifier exists, so real gameplay input
was **not** exercised and no objective was verified; no game was launched and none was evaluated (the live
runs observed a disposable Notepad window, and every artifact says so); the offline/single-player
classification is operator-declared rather than probed; one evaluation at a time; retention is 60
records; capture is primary-display and window-cropped; and the full repository suite was not run in one
pass.

## NovaForge NF-06 — Forge Coach and controlled experiments (2026-10-18)

NF-06 is delivered: `novaforge/coach.py` reads what NF-01…NF-05 recorded and returns evidence-backed
findings, an earliest-recoverable-error *candidate* that never claims causation, and **14** declared
recommendation rules ranked by severity and evidence strength; `novaforge/experiments.py` turns a
recommendation into a controlled experiment (`repeat` or single-variable `configuration_change`) whose
approval is bound to the configuration digest, whose preflight is revalidated at run time as a refusal, and
whose verdicts (`improved` / `regressed` / `inconclusive` / `not_comparable`) always report
`gameplay_claimed: false` and `objective_verified: false`. Twelve routes in all five registration places,
a ninth Forge tab plus the enabled **Forge Coach NF-06** sidebar destination, `docs/API.md` in sync, **425
NovaForge tests** and both mypy views clean over 426 files; a full write-up with the measured figures and
the eleven defects fixed along the way is in `docs/NOVAFORGE_NF06_REPORT.md`. **Verdict: PASS WITH
LIMITATIONS** — no controllable environment and no objective verifier exist, and NF-04 cannot certify a
delta across a budget or interval change, so a cross-basis experiment is always reported per arm.

An acceptance pass over NF-06 (2026-10-18, after the live run) found and fixed four more defects: the
verdict's “≥2 eligible runs per side” gate counted *attempts*, so an arm with two tries and one invalidated
run could claim `improved` from a single value (it now counts eligible runs); a run-time readiness refusal
was a dead end (it moved the record to `blocked`, which `approve` refused and `run` did not accept — the
approval is unchanged, so the same approved experiment can now be retried once the window is back, while a
proposal blocked for its own validation errors still never runs); the refusal reasons were not rendered
after a reload (the card now shows “Why the run was refused”, and Run stays available for the retry); and a
machine-speed-dependent test pinned a 2 s arm against a 20-frame validity floor. Verified by
`tests/test_novaforge_coach.py` (47 tests) + `tests/test_novaforge_ui.py` (86 tests) together
**133 passed / 60 subtests**, the NF-06 HTTP suite **9 passed**, NF-01's API suite **31 passed**, both mypy
views clean, and the served panel re-checked live. See `docs/NOVAFORGE_NF06_REPORT.md` §13a for the exact
results and §14 for the checks that could not be completed.

## NovaForge NF-01…NF-06 independent verification (2026-10-19)

A cross-phase audit re-checked every requirement the six phase reports claim, against the tree and a live
application. **Verdict: PASS WITH LIMITATIONS** — every claimed capability is implemented and evidenced;
the three capabilities nobody has (gameplay input, an objective verifier, a game launch) are reported
UNAVAILABLE rather than approximated. Full report: [NOVAFORGE_VERIFICATION.md](NOVAFORGE_VERIFICATION.md).

Evidence: **126/126 test files executed — 4,527 passed, 3,488 subtests, 0 failed, 12 skipped**; NovaForge
alone **425 passed / 183 subtests** in 10 files; both mypy views clean over **426 files**; `docs/API.md` in
sync; `node --check` clean on 13 JS files; and a **25/25-step live pass** on a fresh server (pin a real
window → session with 6 fresh frames → telemetry/timeline → stop with `verification.unverified` → benchmark
completed → observation-only evaluation → Coach findings → experiment refused before approval, then
approved by digest and run to an honest `inconclusive`). The panel rendered the same evidence with zero
console messages.

One integration defect was found and fixed: the evaluation and audit stores staged writes under a fixed
`<name>.tmp`, so two processes (two app instances, or two test runs) collided with `WinError 32`; both now
stage uniquely named files like `persistence/json_store.py` already did, and **four new regression tests**
pin that another writer's stage is never touched and a failed replace leaves no stage behind. They were
mutation-tested: forcing the shared stage back reproduces `PermissionError [WinError 32]` for both stores.
The NF-06 report's unmeasured "route-contract tests do not finish" implication was corrected with measured
timings (46.1 s / 28.0 s per test). No test was skipped, weakened or deselected, and NF-07 was not started.

**Go/no-go: NO-GO for the next phase and for the game-by-game campaign.** The observation → telemetry →
evidence → benchmark → evaluation → Coach → approved-experiment chain works and is evidenced end to end, but
scene interpretation, decision/action proposal and an independent objective verifier do not exist, and
there is no target-validated input path (`INPUT_PATH_AVAILABLE = False`); the action budget is stored but not
enforceable. The requirement matrix, data-flow trace, gameplay-readiness audit and unverified list are in the
report.

*Superseded in part (2026-10-20):* NF-07 delivered the target-validated input path and the independent
objective verifier, and the budget is enforced at execution. The NO-GO now applies to what is still absent:
scene interpretation and a decision/action proposal pipeline (NF-06 recommends experiments, not actions), plus
any objective kind beyond a window title.

### Sidebar consolidation (2026-10-20, correction found in the live page)

`Evidence NF-03`, `Benchmarks NF-04`, `Evaluation NF-05` and `Forge Coach NF-06` were four extra sidebar
entries that all opened the same `novaforgePanel` as `NovaForge` itself. They are deleted, together with
their `data-forge-*` click hooks in `js/novaforge.js` and the unused `.nav-item.planned` CSS; the sidebar now
has one NovaForge destination and the nine phase tabs inside the panel.

Deleting them exposed why the duplication mattered: the tab strip scrolled horizontally instead of wrapping,
so `Benchmark Lab`, `Game Evaluation`, `Evidence Timeline` and `Forge Coach` sat past the visible edge. With
no sidebar entry left for those phases, an off-screen tab was an unreachable feature. `.forge-tabs` now
wraps (two rows, `scrollWidth == clientWidth`), and `test_every_phase_tab_is_reachable_without_horizontal_scrolling`
plus the tightened destination tests pin both facts. Verified live in a browser: 12 nav items with one
NovaForge entry, nine tabs, each activating its own view. `tests/test_novaforge_ui.py` 87 passed / 49
subtests; `tests/test_web_api.py` 75 passed / 72 subtests; `tests/test_web_platform.py` 45 passed / 356
subtests — all exit 0. This changes presentation only — the
requirement matrix, data flow and the NO-GO verdict below are unchanged.

## NovaForge NF-07 — guarded action path & objective verification (2026-10-20)

NF-07 supplies the two halves every earlier Forge phase had to report as missing — the acting half and the
verifying half — and refuses the confusions the readiness audit called out. `novaforge/actions.py` defines
four bounded action kinds (key tap, hold, click, move) under one `ActionPolicy`, a digest bound to the
session **and** the action **and** the pinned window's handle/pid, and an `ActionRunner` whose only path to
input is the desktop package's `InputGuard` (so every press has a release on success, error, cancellation,
timeout, stop and target loss). `novaforge/objective.py` verifies by reading the OS (`window_title`) and
nothing else: `verified_success` / `verified_failure` / `unknown`, and only the first can complete a
session. The manager keeps the three distinctions: a **plan** injects nothing, a **refusal** is `denied` and
never consumes the action budget (now enforced at execution), and an **execution** is not a success.
Approval is revalidated immediately before injection (identity, geometry, foreground), a vanished or
replaced window pauses instead of injecting, and Guardian cancel/emergency stop interrupts input already in
flight. Five routes (`objective`, `actions/plan`, `actions/execute`, `verify`, `verification`) in all five
registration places; `docs/API.md` in sync; the Guardian tab gains a **Gameplay Objective & Actions** card,
and the panel's status/limits/roadmap copy was corrected — it still told a reader there was "no verifier"
and that the action budget could not be enforced.

**Accepted on real hardware, not a stub.** `scripts/novaforge_gameplay_acceptance.py` launches its own
disposable window (`scripts/forge_harness_window.ps1`, which retitles itself to `READY` only when it receives
a key press) and asserts 15 steps: target pinned, plan sends nothing, a mismatched digest denied, the
approved digest injecting exactly one press/release with nothing held, the verifier reading
`NC FORGE HARNESS - READY` from handle + pid, the session reaching `COMPLETED/objective_verified`, a
Guardian cancel interrupting a 1500 ms hold in **253.7 ms**, an `Esc` through the same guarded path closing
the window → `PAUSED/target_lost` with the next action refused, and an idempotent emergency stop with
cleanup `3 / 3`. `scripts/novaforge_live_workflow.py` repeats the chain over the live HTTP API (10/10) and
the same flow was driven through the panel in a browser: badge `VERIFIED SUCCESS`, evidence naming the
window, action log `executed`, input cleanup `1 / 1`.

Building it against a real window found **three defects no unit test could see**, each fixed and pinned by a
mutation-checked test: a cancelled capture exchange left an unread reply on the worker's pipe so the next
`find` answered for the wrong request (a cancelled session could not re-validate its window); a stop
request was permanent because the guard captured its `InputStop` at construction, so one abort made every
later action — including the next session's — abort instantly; and a Guardian abort could not interrupt an
in-flight hold because it queued behind the lock the action held, while input cleanup reported the process's
lifetime press totals as a per-session number (`2 / 2` for a session that tapped once).

Report: `docs/NOVAFORGE_NF07_REPORT.md`. **Verdict: PASS WITH LIMITATIONS** — only a window-title or a
declared game-state artifact objective is checkable, input is limited to the declared gameplay keys, nothing
launches a game, and anti-cheat and per-game policy remain unproven; the action path was accepted against a
disposable window, not a commercial game.

### NF-07 → NF-05 integration pass (2026-10-21)

The audit's remaining gap — an evaluation that could neither act nor verify — is closed. `mode: "control"`
on `POST /novaforge/evaluations` now parses one operator-authored objective and action plan, judges the
objective/plan/budget/platform checks during preflight, mints a **single-use approval bound to the plan
digest**, attaches the objective to the session it starts, and executes each action through the same
`plan_action` → `execute_action` path the Guardian tab uses. The `artifact-harness` environment declares
`control` (Windows-only, disposable), the `controlled-objective` benchmark scenario measures
`objective_success` / `completion_time_seconds` / `actions_executed` from the session's own verdict, and the
registry's capability blocks are overlaid with the live manager's report (a declaration is kept under
`declared`; it is never mistaken for live capability). The ending rule is documented in
`docs/NOVAFORGE_NF07_INTEGRATION_GAP_AUDIT.md` §11: a plan's own `action_budget` ending and an
`objective_verified` close are both completed controlled runs, an external stop is aborted, and an undecided
run is inconclusive — never success. The frame floor no longer marks a fast decided success invalid, but a
decided run still needs one fresh frame. **No planner was added**: observation-only is still the default,
no real game was launched or controlled, and the real-game verdict remains NO-GO.

The same path was then driven end to end over HTTP by
`scripts/novaforge_controlled_evaluation_acceptance.py`, which starts its own isolated server and disposable
harness: preflight → digest approval → refusal without a digest and for another plan's digest → approved
execution → `verified_success` with `objective_success 1.0`, `actions_executed 1`, a recorded timeline and a
resolved report. **15/15 steps, exit 0**, repeated four times. That run found two real defects, both fixed:
the control runner executed before the session's own observation loop had confirmed the target (a race that
could refuse the first action), and the PowerShell capture/probe helpers were spawned with a console window
that stole the foreground from the guarded target — the same symptom, and the reason the acceptance run was
intermittent. Both now wait/spawn without a console (`_await_target_validated`, `CREATE_NO_WINDOW`), each
pinned by a test.

### Controlled-run UI in the NovaForge panel (2026-10-21)

The controlled chain is reachable from the panel. The Evaluation tab gains a **Mode** selector
(`observation_only` default / `control`), an objective editor (kind, comparison, value, artifact
path, dotted pointer, maximum age), an **operator-authored action plan** (key, hold, click, move)
with per-row editing, the environment's declared `ActionPolicy` shown as keys/buttons/max-hold/
max-actions, an action budget, and an approval checkbox bound to the digest the preflight issued.
Start is disabled until readiness passes, the configuration signature matches, consent is given —
and, in control mode, the preflight's own `approval.digest` exists; the payload echoes that digest
and never mints one. A start that fails ambiguously is never re-posted: the panel adopts a
`running` record whose `plan_digest` matches and polls it.

The ending is rendered as the verifier's, not the action log's: the active card and the report
show the verdict with its tone and reason, the six control stages separately, each approved
action with its status, and the measured metrics where an unmeasured row says `Unavailable —
reason` instead of `0`. `completed · objective verified` requires `objective.decided` (full
record) or `objective_verified` (history row); otherwise the run reads `objective inconclusive`.
Observation-only keeps `completed · data complete` and its own confirmation.

Driving the served UI found three defects, all fixed and pinned: an edited plan row kept its old
summary (now updated in place); the refactor had dropped the observation-mode confirmation from
the gate (caught by `test_start_requires_readiness_and_an_explicit_confirmation_for_this_exact_config`,
the guard now requires consent in both modes); and a decided run left `refusal` at `pending`
(`_run_control` now closes it as `not_applicable`). Two live runs through the browser against
`NC FORGE HARNESS` both ended `completed · objective verified` with a digest-bound approval, one
executed key, `objective_success achieved` and the verdict quoting the window title; the
observation-only workflow was re-checked in the same session. `tests/test_novaforge_ui.py` is
104 passed / 61 subtests (16 new, behavioural and DOM-rendered), both mypy views are clean and
`docs/API.md` is in sync (no route changed). Report: `docs/NOVAFORGE_CONTROLLED_UI_REPORT.md`.
**Verdict: PASS WITH LIMITATIONS** — the UI is no longer a blocker to a first controlled game
evaluation; the missing decision pipeline, the two objective kinds a real game does not announce,
the single controllable environment and the unproven anti-cheat policy remain.

## NF-08 — observation, screen-text objectives and the closed loop (2026-10-21)

**PASS WITH LIMITATIONS.** The two blockers NF-07 named are delivered, and both are exercised live
rather than declared. `novaforge/observation.py` builds one structured, timestamped observation whose
status (`observed | degraded | stale | unavailable`) is the whole contract: a stale frame, an unreadable
window or a screen with nothing interpretable is never actionable, and a readable **title** counts as
text that was read, with every absent source named in `uncertainty`. `ocr_text` is now a verified
objective kind: a fresh frame is captured and cropped to the target, text is read off it with the same
Windows OCR engine the vision layer uses, an optional region bounds the evidence, and the verdict is
**never given an invented confidence** — the engine reports none, so recognised words may decide while an
empty reading cannot prove `absent`. `novaforge/policy.py` + `closed_loop.py` add a bounded loop that
decides one action at a time and executes it through the session's existing plan/digest/Guardian path;
its one shipped policy is a deterministic navigation rule whose capability says `model_backed: false`.
The loop stops on a stale observation, a lost target, a refused plan, the budget, the deadline or an
operator cancel, and `completed` requires the verifier — a `verified_failure` is final only after an
action, because before one it is the starting state. Two routes (`POST …/loop`, `POST …/loop/cancel`)
are in all five registration places, `/novaforge/capabilities` reports the pipeline and its honest
limits, and the Guardian tab gains the OCR objective fields and a Closed Loop card. **73 new tests**
across the loop/observation/policy module (47) and the panel (6) plus the OCR verifier and HTTP paths;
the NovaForge suites are 313 passed / 75 subtests, gameplay HTTP 11 / 10, route contract 18 / 90,
benchmark 75 / 111, evaluation 76 / 34, `test_web_api.py` static subset 3 / 12, both mypy views clean
over 431 files, `docs/API.md` in sync. **Live, on real hardware:** a disposable WinForms harness was
driven with one injected `space`; the OCR verifier read `RECEIVED 1 KEY(S)` from a fresh frame and the
session completed `verified_success` in 5.96 s through the served panel, with the API reporting the same
verdict from its evidence. Limitations: the policy is not a game brain, no vision model is wired into
observation, silent OCR cannot prove absence, the target must be visible on the primary display, one
loop runs per session, and the preview screenshot tool could not composite the page (verified textually).
Report: `docs/NOVAFORGE_NF08_REPORT.md`.

## NF-09 — vision-model integration and evidence-grounded state interpretation (2026-10-22)

**PASS WITH LIMITATIONS — the integration is implemented and exercised; live inference FAILED on this
hardware.** NF-08 left one seam open: `ObservationBuilder` accepted a `describe` step that nothing
implemented, so `/novaforge/capabilities` said `vision_model: false` on every machine. `novaforge/visual.py`
fills it through the EXISTING vision provider — `provider_supports_vision` (Ollama capability metadata,
registered cloud presets) decides what may see, `vision/manager.py` and the persisted `vision_llm`
namespace choose the model, and `_load_image_base64_for_vision` prepares the frame — so no second model
registry, HTTP client or capability gate was added. A model answer becomes a typed, versioned
`VisualInterpretation` (v1) that names its frame and target, the provider and model, the latency, the
attack surface it ignored, its evidence refs and its uncertainty; `confidence` stays `null` (a self-rated
number is kept only as `reported_confidence`), a claimed title or `text_visible: false` that contradicts
OCR is recorded as a **conflict** rather than resolved, and action-shaped fields are dropped and reported.
Stale (>2 s), clipped and unavailable frames are refused BEFORE any inference; the frame is cropped by the
existing capture worker, downscaled by the existing preparation, byte-capped, and awaited under a deadline
with a two-entry frame cache. `POST /novaforge/sessions/{id}/vision/interpret` is read-only and returns the
interpretation beside measured evidence; `/novaforge/capabilities` reports `vision_interpretation` with
the model, deadline and an exact reason when unavailable. The Guardian tab gains a compact **Describe
Frame** section that labels the answer a model claim, never evidence, and cannot act.

**Two defects were found by verification and fixed.** Wiring the describer into the bounded loop
unconditionally cost **24.3 s for a one-action loop** (12 s description cap plus action/verify) and broke
the NF-08 20 s-deadline acceptance test; the loop now observes measured evidence only
(`describe=False`) and the test class runs in **3.44 s** again — the read-only endpoint is the deliberate
way to ask a model. An **empty** model answer was classified `degraded` ("answered without a usable
structure"), which claims an answer that does not exist; it is now `unavailable` with the reason.

**Live, on real hardware:** Ollama served `qwen3-vl:4b` (3.30 GB, CPU), the gate reported vision, and
two attempts were made through the production endpoint against a fresh `NC FORGE HARNESS` crop.
Attempt 1 (1200-token budget, 280 s): 1235 prompt tokens, 46.7 s prompt eval, 1200 decoded tokens at
8.10 tok/s, **194.9 s, empty answer**. Attempt 2 (2000 tokens, 720 px, 295 s): **timed out**. A
direct short-prompt probe of the same model read the harness text and returned JSON in 54.2 s, so the
model can see; its reasoning does not fit the reply budget on this CPU. **Live inference: FAIL** — no
interpretation was produced and none is claimed. Tests: `test_novaforge_vision.py` **46 passed**;
NovaForge core/API/gameplay/UI/vision/loop/timeline **417 passed / 88 subtests**; NF-04/05/06
**209 / 164**; vision + route contract **160 / 107**; `test_web_api.py` + `test_web_platform.py`
**120 / 437**; both mypy views clean over **432 files**; `docs/API.md` in sync; `node --check` clean. The
full repository suite was not run in one pass. The page was re-checked live after a reload: the NF-09
roadmap row rendered and the Guardian tab read `Visual interpretation: qwen3-vl:4b via llm:ollama ·
a model description is a claim, not evidence` with no console errors; the Describe Frame click was not
re-run live because the known inference takes up to 295 s (the endpoint was exercised twice). Report:
`docs/NOVAFORGE_NF09_REPORT.md`.

## NF-10 — adaptive gameplay policy and evidence-based evaluation (2026-10-22)

**PASS WITH LIMITATIONS.** NF-10 replaced neither the loop nor its gates; it added a **state-dependent
policy** and the baseline to measure it against, on a multi-state version of the disposable harness.
`scripts/forge_harness_window.ps1 -Task stages` exposes a title-anchored state machine —
`STAGE IDLE --A--> STAGE ARMED --B--> STAGE COMPLETE`, with `FAULT --R--> IDLE` as recovery — so the same
correct action is never always correct and the next action depends on what the previous one caused. The
default `ready` task is untouched, so the NF-07/NF-08 acceptance still passes unchanged.

`HarnessStagesPolicy` (v1) reads the stage from the measured title, chooses that stage's key, refuses on
stale/unreadable states and after a stall, and leaves COMPLETE to the verifier. Its proposals carry the
action, reason, evidence refs, expected next title, policy id/version, uncertainty and `model_backed`.
Vision is a **fallback only**: a model description is consulted only when the title states no stage, must
be a structured conflict-free claim, and the decision is then labelled model-backed. `FixedKeyPolicy` is
the baseline: one key on every observation, no state reading. `LoopResult` now records policy version,
model-backed provenance and per-step observation age, decision latency and evidence count;
`novaforge/policy_eval.py` turns those results into trial rows and aggregates — it runs nothing and makes
no verdict. The Forge closed-loop card gains a policy selector and reports the policy, its version and
whether any decision was model-backed.

**Live acceptance** (`scripts/novaforge_policy_acceptance.py --trials 3`, real window, real injected keys,
real verifier, identical limits and a fresh window per trial): the candidate **3/3 verified_success**, two
actions and two observed transitions each, 1.965/2.276/2.366 s; a controlled-failure recovery trial
**verified_success** from `FAULT` in three actions and 2.695 s; the fixed baseline **0/3**, one action,
verified failure in `FAULT` at 1.53/1.59/1.10 s. Delta in success rate +1.0; the candidate is slower
because it takes more actions, which the task requires. The adaptation metric is strict: trials where the
policy DECIDED DIFFERENTLY after a state change are **3/3 candidate vs 0/3 baseline** — the baseline moved
IDLE→FAULT with its own wrong key and never made a second decision, which is not a response. N=3 on a
deterministic task: no significance claim, raw rows preserved. **No live model-backed decision exists** — NF-09's CPU inference failure stands, so
`model_backed_trials: 0` and the model-backed-policy verdict is FAIL. The run found and fixed a real input
defect: the key table was generated uppercase while `normalize_key` lowercases, so only a/s/d/w letters
worked — `b` and `r` were "not a key this build knows". Also fixed: NF-08's "failure after an action ends
the run" rule now yields to a multi-step policy (default preserved), a policy stop with a failing verdict
is reported `failed` not `stopped`, and the transition metric read the wrong observation shape (then, on
review, credited the baseline with adapting merely because its own wrong key changed the state — it now
requires a changed second decision).

**Verification pass (same day) closed three gaps the phase's own requirements name.** The loop had no
**decision timeout** — `policy.propose()` was awaited unbounded while the observation and verifier had
limits — so one hung policy could hold the run and the operator's Stop indefinitely; a cancel during the
wait was also unattributable. `LoopLimits.decision_timeout_seconds` (default 10 s, validated) bounds the
decision, a spent bound stops the run, and a cancel that arrives meanwhile is reported as `canceled`. A
**policy fault escaped the loop**: only `PolicyUnavailable` was caught, so a raising policy, a malformed
answer (no action/kind/reason, or a bare dict) or a raising planner/executor propagated out of `run()`;
the answer is now validated before planning and every such fault is recorded as `error` with the fault
named and nothing executed. **§8 exposure was incomplete**: the panel showed plan/execute status but not
the observed state, decision reason, evidence refs, expected outcome, uncertainty or verifier reason, and
exposed no metrics or trial history. Each step now renders all of those, the verifier's own verdict is
quoted separately from the loop's stop reason, and a **Trial history** card shows per-policy aggregates
and the last five rows — refusals and inconclusive runs included — from the new read-only
`GET /novaforge/trials`; `POST .../loop` also returns `trial` and `policy_summaries`. Aggregates come
from `policy_eval`, records are capped at 50 and labelled `durable: false` (process-local), and a metric
with no samples is omitted, never printed as zero. Tests: policy **33 passed**, policy/loop/gameplay/API
**253 / 26**, desktop/UI/vision/timeline **340 / 121**, route/contract/API-reference **60 / 413**; both
mypy views clean over **433 files**;
`docs/API.md` in sync (323 routes); `node --check` clean. The full repository suite was not run in one
pass. Report: `docs/NOVAFORGE_NF10_REPORT.md`.

## NovaForge NF-12 — game discovery & launch workflow integration (2026-10-23)

NF-11's catalog and launch lifecycle are now reachable from the workflow that already exists: a
**Game Library** tab in the NovaForge panel (search, per-title evidence, `Preview Launch` →
`Approve & Launch`, close, attach), five `/novaforge/library*` routes, and `launch <game>` /
`is <game> installed` in chat. `/command/plan` and `/command/execute` route a game phrase through the
same verified path, so one single-use token gates a launch whether it came from chat, the Quick Command
tab or the library. The new surface exposes the four launch facts separately — requested, process,
window, verified — and reports capture availability with `implied_by_launch: false`; a discovered
row only says `tested` when this service actually started and verified that title.

**Live, on this host:** the catalog read 12 titles (3 launchable, 1 running, 5 missing, 3 runtime);
`/ask` answered "already running" from Freedom Fighters' row and returned a concrete launch plan for
Shadow Fight Arena with no process started. A library preview → approve launched SFA (pid 25520,
window verified), a graceful close confirmed its exit; `/command/plan` → `/command/execute` repeated
the cycle (pid 30816); replaying a consumed token returned 403 with nothing launched. The preview also
refuses a second game while a test-owned instance is still tracked (`ANOTHER_GAME_OWNED`, no token,
live-checked against GTA V while SFA was owned, then the owned game was closed and its exit confirmed).
The panel then
rendered 12 rows, previewed SFA, approved through its own button (pid 33168, all four stages true) and
closed it, with no console errors. Every launch stayed inside the existing memory gate (2.37–3.08 GB
free, 80–85 % used); GTA V was not launched.

**Tests:** `test_novaforge_library.py` 40 passed / 19 subtests; `test_novaforge_library_ui.py` 13
passed; launcher/library/library-ui **105 passed / 22 subtests**; application/desktop/JARVIS
**125 passed / 49 subtests**; web/API/route/UI/library group **347 passed / 627 subtests**; both mypy
views clean over **436 files**; `docs/API.md` in sync (328 routes); `node --check` clean. Verdict
**PASS** — the catalog, the plan/execute token path and the library surface share one launch service,
and a launch, a running instance and a capturable frame stay three separate claims. Report:
`docs/NOVAFORGE_NF12_GAME_WORKFLOW_INTEGRATION_REPORT.md`.

## NovaForge NF-13A — embedded game host (2026-10-24)

A dedicated NovaForge dashboard tab now hosts a REAL native game window inside the panel
(`gui/game_host.py` + `novaforge/embedding.py`): the NF-12 catalog and `GameLaunchService` are reused for
launch and close, `(pid, start_time, hwnd)` is tracked and re-checked while embedded, seven host states
are distinguished, and embedding, capture and gameplay are reported as separate axes — a verified parent
is never a verified frame, and no browser panel can host an HWND. **Live:** the disposable window
embedded, resized, focused, detached and restored (parent verified by read-back); **no installed game
could be embedded** — the lightweight titles open borderless-fullscreen, which the host refuses by
design, and hosted-window capture is unavailable on this host. Tests: 60 mocked host tests + 8 GUI tests;
both mypy views clean. Verdict **PARTIAL** — the host is real, exercised and tested; the game half is
blocked on a windowed instance, which is the operator's choice, not host code. Report:
`docs/NOVAFORGE_NF13A_EMBEDDED_GAME_HOST_REPORT.md`.

## NovaForge NF-14 — game embedding compatibility & recovery (2026-10-24)

`novaforge/compat.py` classifies a title's embedding and capture compatibility from EVIDENCE, keeping the
two axes independent, and the host now recovers from window events instead of drifting: a
self-minimized/hidden/re-parented/recreated window is detected and either restored or reported
`SUPPORTED_WITH_LIMITATIONS`, a failed restore stays retryable, a reused HWND is never reported as the
game's window, and a corrupt persisted row cannot crash the panel. A verification pass fixed twelve such
defects, each pinned by a test. **Live:** SFA `UNSUPPORTED` with zero native writes and a recorded
fallback; the disposable fixture `SUPPORTED`, embedded (parent verified), resized, closed,
`process_exited`, cleanup `changed: false`; hosted-window capture failed and the record says
`capture: unavailable`. Tests: phase **110 passed** (embedding 100, GUI 10); host/GUI/capture/desktop-
input/`test_novaforge` **289 passed / 34 subtests**; library/launcher **105 passed / 22 subtests**; both
mypy views clean. Verdict **PASS WITH LIMITATIONS** — refusal, recovery and reporting are verified;
embedding a real game remains unproven. Report:
`docs/NOVAFORGE_NF14_GAME_EMBEDDING_COMPATIBILITY_REPORT.md`.

## NovaForge NF-15 — unified game observation (2026-10-25)

Observation now has ONE pipeline and a record instead of an ad-hoc frame fetch. `novaforge/observer.py`
binds a target by title + pid + process start time + handle, re-reads that identity every tick, captures
through the SAME capability router a session uses (`manager.capture_observation`), validates every frame
with the existing `inspect_frame`/`validate_frame`, and records one of three honest statuses:
`observed` (a validated frame — the only one the panel may show as a live frame), `rejected` (a frame
existed and the verdict refused it; the file is deleted) or `unavailable` (no frame: minimized, hidden,
missing, timed out or failed), with `None` for every unmeasured figure. A minimized or hidden target
pauses without capturing; restore resumes automatically; a user pause never does; a recreated window with
the same pid is re-bound, a different process is never adopted, and an exited process is terminal
(`process_exited`) rather than a missing window. Scheduling is one bounded loop (interval clamped
0.25–5 s, one capture in flight, probe/capture/identity/stop timeouts, 120 history rows, 12 frames per
session, 3 sessions), and the measured rate, latency and scheduling delay are reported as measured — a
slower capture reports the rate it achieved.

Seven routes (`GET /novaforge/observation`, `/start`, `/pause`, `/resume`, `/stop`, `/observe`,
`/frame`) are registered in all five places with `docs/API.md` in sync. The Mission Control panel gains a
**Unified Observation** card: target/interval/label, state-driven Start/Pause/Resume/Stop/Observe Once,
engine facts (target identity, window state, backend, dimensions, rate, latency, delay, failures,
counts), a bounded read history that keeps refusals, and a frame panel that starts hidden with no `src`,
is fetched only after validation, and says **“validated now”** only while observing and fresh (≤ 5 s) —
otherwise it is explicitly a record. The card states that reading a window is not understanding or
controlling it.

**Live** (`scripts/novaforge_nf15_observation_probe.py`, memory gate 3.88 GB free / 74.8 % used, then
2.01 GB / 86.9 %): Shadow Fight Arena (pid 6540, start pinned, `UnityWndClass`, 2880×1800, DPI 192) was
launched through the NF-12 token path and observed at a requested 0.5 s interval — **4/4 validated
frames**, backend `gdi_display` then `printwindow`, one frame at 6.33 MB non-blank, achieved **0.838 Hz**,
latency average **433 ms** (max 447), scheduling delay average 680 ms; minimizing the window paused it
(`target_minimized`, **0 frames** captured while unavailable); restoring resumed it in **1.59 s**; stop
left **0 frames** after the wait; the game was closed gracefully (`CLOSED`, process confirmed gone) and
observation stayed `stopped`. A previous run recorded the refusal path: two ticks rejected as **blank**
(PrintWindow answered a solid fill while the game was not foreground) with the files deleted, then a
validated 2880×1800 window-surface frame.

**Tests (verification pass):** `test_novaforge_observation.py` **49 passed**; `test_capture_backends.py`
**55 passed**; `test_novaforge_ui.py` **133 passed / 75 subtests** (8 Node-executed observation-logic
pins); capture/Forge/vision/route group **194 passed / 90 subtests**; web/desktop group **154 passed /
92 subtests**; gameplay/API/embedding/launcher group **234 passed / 18 subtests**; UI/application/library
group **237 passed / 119 subtests**; both mypy views clean over **440 files**; `docs/API.md` in sync;
`node --check` clean. The pass found and fixed seven defects — a mypy regression, a clipped-frame note
lost through the capture router, a failure-record count lag, a duplicate-loop race after a terminal
failure, the missing window-state fact, a non-Windows identity probe that reported a live process as
exited (it now raises, which the observer records as `unknown`), and a timing-dependent session-isolation
assertion that failed when the observation file ran alone — each pinned by a test. **Post-fix live:** a disposable
painted window (no game launched, `printwindow`, 1312×918, 25–33 ms capture) validated 2/2 frames at a
1.0 s interval (**0.996 Hz** measured), paused `target_minimized` with **0 new frames**, resumed in
**0.54 s**, and stopped with its counts frozen for 2.5 s. Verdict **PASS WITH LIMITATIONS** — one
fullscreen Unity title (game runs recorded before the fixes), ~0.84 Hz on this laptop, live focus-loss
and window recreation `NOT_TESTED`, hosted-window capture still unavailable.
Report: `docs/NOVAFORGE_NF15_UNIFIED_GAME_OBSERVATION_REPORT.md`.

## NovaForge NF-16 — game state understanding (2026-10-25)

A frame becomes a **typed state record** instead of prose: `novaforge/state.py` extracts labelled HUD fields through OCR, classifies each *reading* (recognised / unreadable / absent / unsupported), selects a declared HUD profile **with a version**, and attaches the observation identity and freshness every field rests on. Ambiguity is a first-class `unknown` — an unreadable value is never rewritten as zero, and an absent marker proves neither success nor failure. Profile mismatch is detected rather than assumed compatible. Fixture HUDs only: no commercial-game profile was validated. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF16_GAME_STATE_UNDERSTANDING_REPORT.md`.

## NovaForge NF-17 — objective and progress understanding (2026-10-25)

The objective now has a **type** and an evidence trail: a typed objective model, evidence-backed discovery, progress tracking, and completion/failure verification with bounded history, a panel card and an offline evaluation. Completion is claimed only from evidence that says so. Live-game evaluation `NOT_TESTED`. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF17_OBJECTIVE_PROGRESS_REPORT.md`.

## NovaForge NF-18 — game-specific knowledge and memory (2026-10-25)

Game knowledge is **evidence-first and expiring**: a typed knowledge model over the existing memory subsystem, durable game-scoped storage, explicit verification and contradiction rules, freshness that ages a claim instead of trusting it forever, a retrieval API and a panel card. A stored belief keeps its provenance and can be contradicted by later evidence. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF18_GAME_KNOWLEDGE_MEMORY_REPORT.md`.

## NovaForge NF-19 — game control interface (2026-10-26)

ONE typed, bounded, cancellable and observable input operation at a time, through the desktop package's existing `InputGuard`, so a press has a release on success, error, timeout, cancellation and target loss; effect verification is **not implemented by design** (NF-21 owns it). Live-verified on the disposable Windows harness window (**20/20 checks**, run 5, no game launched). Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF19_GAME_CONTROL_INTERFACE_REPORT.md`.

## NovaForge NF-20 — game planning and action selection (2026-10-26)

A goal becomes a **typed, bounded, evidence-grounded plan** wired to NF-19, exposed over HTTP and the panel: a plan states its preconditions and the evidence it expects, so an unverifiable step is a bug rather than a default. Two independent verification passes found and fixed **five defects**. The only shipped plan rule is the NF-17 labelled fixture, so this is not a game brain; live gameplay planning `NOT_TESTED`. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF20_GAME_PLANNING_REPORT.md`.

## NovaForge NF-21 — outcome verification and bounded recovery (2026-10-26)

The loop closes both ends. A verifier distinguishes **executed** from **completed** and refuses to pass on "actions exist", judging a run by where each step **ended up** (a retried success is a success, with the failure kept in `outcomes`); a step that never ran is `INCONCLUSIVE`, never a pass. Recovery is bounded and declines the retries that cannot work — a destructive action, an irreversible repository step, a refusal, a missing dependency (retry cannot install a package). Live verification `NOT_TESTED`: no game has a verified observable mapping. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF21_OUTCOME_VERIFICATION_RECOVERY_REPORT.md`.

## NovaForge NF-22 — first bounded autonomous gameplay (2026-10-26)

Observe → decide → act → verify → recover runs as ONE bounded loop over the NF-16…NF-21 stack, with every limit, gate and safety stop the phase requires: budget, deadline, cancellation, target loss, stale observation and a refused plan all end the run rather than being retried into. **38 user-level steps** pass through the served application. All of it is on **simulated evidence** — live gameplay is `NOT_TESTED`, and the report says so wherever the distinction matters. Verdict **PASS WITH LIMITATIONS**. Report: `docs/NOVAFORGE_NF22_FIRST_AUTONOMOUS_GAMEPLAY_REPORT.md`.

## NovaForge NF-23 — real-game compatibility and observation (2026-10-27)

Observation against a **real window**, and an honest account of what it cannot see: a ten-stage observation ladder where each stage rests on its own evidence, eight live states on the surface (one label each, none borrowed), capture-backend routing with frame validation, target identity pinned by pid + process start time + handle, freshness and lifecycle, and a dark-frame corruption fix in which **two independent reads must agree** before a blank frame is served as a dark read. The whole path is served on `/novaforge/capabilities?title=…` and mirrored in the panel. **Verdict PARTIAL PASS** — implementation and automated verification pass; the live half is **BLOCKED** on a safe installed offline title that starts (**B-01**). Report: `docs/NOVAFORGE_NF23_REAL_GAME_COMPATIBILITY_REPORT.md`.

## NovaForge NF-24 — real-game state understanding and objective recognition (2026-10-27)

What screen is this, is a change to it **a fact yet**, and which objective does that close — each with its evidence: a scene model (`menu/loading/gameplay/pause/death/victory/defeat/unknown`) where `observed` requires a declared profile rule over a **recognized** field while a generic cue is only `inferred`; N-of-M temporal confirmation where a repeated observation id can never count twice; contradictions recorded rather than resolved; profile compatibility checks; and false-positive / false-completion tests. **Verdict PARTIAL PASS** — no commercial-game profile was validated (**B-01**). Report: `docs/NOVAFORGE_NF24_REAL_GAME_STATE_UNDERSTANDING_REPORT.md`.

## NovaForge NF-25 — real-game objective execution and progress validation (2026-10-27)

One bounded real-game task through the existing NF-19 → NF-22 pipeline, judged from **evidence** rather than from dispatch: `tasks.py` refuses to start without an objective, a **verifiable** success condition, an explicit evidence requirement, permitted action kinds and budgets inside the supervisor's ceilings; **ten preflight gates** refuse by name; completion is `verified_completion` only when the run ended `objective_completed` **and** the declared evidence is present **and** every dispatched action was permitted. A dispatched input is not a game response, a game response is not progress, and progress is not completion. **Verdict PARTIAL** — no live-game objective was executed (no launchable safe title, no operator approval: **B-01**, **B-02**). Report: `docs/NOVAFORGE_NF25_REAL_GAME_OBJECTIVE_EXECUTION_REPORT.md`.

## NovaForge NF-26 — adaptive gameplay, learning and performance (2026-10-27)

A rule this phase exists to enforce: a strategy is not better because it was selected more often, sent more actions or scored well internally. `learning.py` turns NF-25's judged reports into **versioned experience records**, measures each strategy from **decided** trials only, **refuses** to call a difference an improvement without enough decided trials and detached intervals, changes the planner only through a bounded **strategy hint** the NF-20 planner may ignore, groups recurring failures with their counterevidence, and keeps every change traceable and reversible. It captures no frame, interprets no state, verifies no outcome and sends no input; its whole input is NF-25's report and its whole output is a hint. 70 new tests, dependency suites 161 / 170 / 363 / 58, both mypy views clean over 454 files, `docs/API.md` in sync, evaluation 6/6 with **0 false labels and 0 live-evidence claims**. The baseline-versus-adapted demonstration is **fixture-based (simulated)**. **Verdict PARTIAL PASS** — the live half is **NOT RUN**. Report: `docs/NOVAFORGE_NF26_ADAPTIVE_GAMEPLAY_REPORT.md`.

## NovaForge NF-23…NF-26 consolidated acceptance and remediation (2026-10-28)

A cross-phase audit re-verified every NF-23…NF-26 requirement against the tree, the API, the panel and the served application instead of against the reports, then fixed what it found. **Six findings, all fixed** (two high, two medium, two low verification gaps). The consequential one (**R-01**) was a silent data loss: a session-start field the build does not read used to be **dropped without a word**, so an operator who wrote `max_seconds` instead of `time_limit_seconds` got a session with **no time limit** and no warning — `NovaForgeManager.validate` now refuses unknown fields by name and lists the ones it accepts, and the shipped application demonstrably caught this audit's own stale payload that way. Also fixed: autonomy provenance defaulted to `live` when undeclared (now `simulated`, so simulated evidence cannot be promoted into NF-26's real-game ledger), an omitted step list recorded as "zero submitted steps", the manager recording the game's **name** as the run's profile, and two invariants that were true but unpinned ("learning never gates the task", and zero-versus-unmeasured).

**Verdicts, all four: PARTIAL PASS** — PASS on every in-scope requirement this host can demonstrate, BLOCKED on each phase's live-game half (**B-01** a launchable offline title will not start; **B-02** no operator approval for live input). None is FAIL: no safety property is violated, no critical path is broken, and no phase was re-labelled to make the row look better. Full suite **5,963 passed / 1 skipped / 3,847 subtests across 148 files**, both mypy views clean, `docs/API.md` in sync. No game was launched and no gameplay input was sent. Report: `docs/NOVAFORGE_NF23_NF26_CONSOLIDATED_ACCEPTANCE_REPORT.md`; findings register: `docs/NOVAFORGE_NF23_NF26_REMEDIATION_REGISTER.md`.

## Next Work

NovaForge can now observe, decide, act, verify, recover and learn: the decision pipeline NF-06 could not
supply exists (NF-20 plans, NF-22 runs the bounded loop), the input path is Guardian-enforced and
digest-bound (NF-19), the verifier reads the target rather than its own action log (NF-21), and a
finished task is judged from its evidence (NF-25) with adaptation refusing to call anything improved
without decided trials (NF-26). The one thing the build has never done is **play a real game**, and that
is now an environment gap rather than a code gap: no safe installed offline title starts on this host
(**B-01**), and no operator approval for live gameplay input has been requested or granted (**B-02**).
The next honest step is therefore a **preflight**, not a new phase: confirm a launchable offline title
(or accept that only disposable-window negatives are available), obtain explicit approval for one bounded
live run, and re-enter at NF-23's live half — after which NF-24's profile, NF-25's task and NF-26's trials
can each be answered against real evidence instead of fixtures.

Two smaller, self-contained gaps are recorded by NF-06 itself: the panel cannot author an explicit
experiment spec (a change whose value the record cannot supply must be proposed through the API), and
repeats beyond one run per arm — the only way NF-04 will certify anything — have unit coverage but no live
run through the panel yet.

The remediation above removes the essential blockers; what remains before gameplay is measured is
the first honest target — a slow, turn-based, offline game driven through these interfaces — and
the next performance step (GPU duplication + a raw frame path) if the rate is to rise above ~8 fps.
Neither was started in this pass.

The intelligence roadmap ends here, and the one thing Phase 26 deliberately did **not**
start is the dedicated **game-playing evaluation**: `generalization.game_eval` ships the
nine contracts it will be measured on (objective completion, action efficiency,
observation freshness, recovery success, constraint violations, time to completion,
initial-condition spread, reproducibility, resource use) as definitions plus an adapter
over Phase 25's session record, and `GET /generalization/game-eval` already summarises
whatever the embodied sessions measured — per environment, never pooled, with `null` for
an unmeasured figure and an explicit note when there is nothing to measure. A real game, a
real player and real gameplay claims are that milestone's job, and its first honest step
is to name the environment it can actually drive rather than to lower the bar for what
counts as playing.

Everything below is the older queued work, unchanged:

Phase 13 onward: making this architecture carry real work — external adapters, packaging,
and wiring the understood-but-unexecuted file operations (`find_file`, `read_file`,
`list_files`, `write_file`) so "read report.pdf" reads the file instead of apologising.
The specialists are the natural callers for those operations: the developer agent
already declares what it may touch, so a `read_file`/`write_file` step is a declaration
and a handler, not a new permission model. The bus is the seam for a live UI: the events
already carry correlation ids, so a panel can subscribe to one request's whole thread
instead of polling — and a run's eight recorded stages are exactly what such a panel
would show. The capability registry can back a real capability browser and a "why can't
you do that?" answer, using `report()` and `availability_of()` as they stand.

The knowledge engine is the newest of those seams: the tools and the bus already answer
"what do we know about X", "read this in", "where am I", and the budgeted context is
produced but not yet fed into a chat answer automatically, nor is there a Knowledge panel
to ingest a folder and show what a query retrieved and why.

## Group 1 remediation — credential blocker and UIA action layer (2026-11-28, later pass)

Two software gaps recorded earlier in this file were closed without changing any
phase status.

* **`no_session_credentials` is now implemented** in `computer/session.py` as a
  distinct `SessionBlocker`, emitted only on Windows, only when no transport is
  configured and no credential is declared. `no_session_transport` stays first,
  so `start()` is still fail-closed and the profile stays `blocked`; declaring a
  credential removes only the credential reason. Four tests pin the split, the
  declared case and the off-Windows case. No credential is read, stored or
  serialized. The earlier "recorded as a gap" statements in this file describe
  the previous pass.
* **The live-verified UIA profile now has an action-layer door.**
  `DesktopActionType.UIA_SET_VALUE/UIA_INVOKE/UIA_SELECT/UIA_TOGGLE` plus
  `LocalDesktopRunner._uia_action` and `UiaContainmentError` make the verified
  transport requestable by any `DesktopAction` producer (agent engine, skill
  step, approved plan), with refusals that never fall back to the keyboard.
  Before this, `containment: "uia"` was reachable only from tests, and
  `UiaOperation.SELECT`/`TOGGLE` had no caller.
* **Still open, unchanged:** isolated session transport (operator credential +
  elevation; Home edition rules out Sandbox/Hyper-V), DF-1…DF-5 and DF-7
  (hardware/operator), Phase 30 multi-hour soak and reboot durability, Phase 31
  cross-OS transfer (unsupported by design), and natural-language/element
  discovery for UIA control selection.
* **Verification:** `test_df6_dispatch_ledger.py` 52 passed / 7 subtests;
  Phase 29/30/31 + desktop 218 passed / 24 subtests; Phase 27/28 111 passed;
  ruff clean on the changed files (controller.py's 61 findings are pre-existing
  and unchanged); both mypy views clean over 555 files.
* **Statuses:** Phase 27 PASS, Phase 28 PASS, Phase 29 PARTIAL, Phase 30 PARTIAL,
  Phase 31 PARTIAL, DF-6 PARTIAL, Group 1 **NOT CLOSED**. Nothing committed or
  pushed.

### Group 1 addendum — UIA call bound (2026-11-28, same pass)

A hung UI Automation provider could block a request forever: `uia.py` had one concurrency construct (`asyncio.to_thread`) and **no timeout**, so an unresponsive target application parked the worker thread and the awaiting caller, leaking a thread per retry. Now `UIA_CALL_TIMEOUT_SECONDS = 10.0`, injectable via `UiaAdapter(timeout_seconds=...)`, with a new `UiaRefusal.TIMED_OUT`. The refusal says plainly that the worker thread is **abandoned, not killed** (a blocking COM call cannot be cancelled), and nothing is retried through the keyboard. Pinned by `test_a_hung_provider_refuses_instead_of_hanging_the_request`.

Statuses unchanged: Phase 29 **PARTIAL**, Phase 30 **PARTIAL**, Phase 31 **PARTIAL**,
DF-6 **PARTIAL**, Group 1 **NOT CLOSED**. Nothing committed or pushed. This pass's
three fixes and their evidence are consolidated in
[GROUP1_FINAL_REMEDIATION_REPORT.md](GROUP1_FINAL_REMEDIATION_REPORT.md),
[GROUP1_FINAL_ACCEPTANCE_MATRIX.md](GROUP1_FINAL_ACCEPTANCE_MATRIX.md) and
[GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md](GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md).

## Group 1 — UIA element discovery (DF-6, 2026-11-28, later pass)

The discovery gap is closed at the software level and live-verified read-only:
a typed request now resolves one validated element or returns an explicit
outcome (`unique_match`, `no_match`, `ambiguous`, `unavailable`, `stale`,
`unsupported`, `refused`). Ambiguity returns every candidate and chooses
nothing; the controller raises on every non-unique outcome, so a failed
discovery cannot reach dispatch.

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


Statuses unchanged: Phase 29 **PARTIAL**, Phase 30 **PARTIAL**, Phase 31
**PARTIAL**, DF-6 **PARTIAL**, Group 1 **NOT CLOSED**. No commit, push or
deployment.

## Group 1 — DF-6 control types and producer (2026-11-29)

Live control types now carry canonical names (41 identifiers, proven against the
installed UIAutomationCore typelib) and a real producer builds typed discovery
requests: sentence → `intelligence.control_target` → planner `DISCOVER` step →
orchestrator (window from the observed binding) → `UIA_DISCOVER` → adapter. Discovery
is read-only; acting stays a separate approved action.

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


Statuses unchanged: Phase 29/30/31 **PARTIAL**, DF-6 **PARTIAL**, Group 1 **NOT
CLOSED**. No commit, push or deployment.

## Group 1 — DF-6 JARVIS discovery integration (2026-11-29, later pass)

The JARVIS half of DF-6 is implemented and live-verified. Report:
[DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md).

**Repository state.** The pass started at `dc01bca` (0/0 with `origin/main`). During the
session the operator committed `f62b8e2 fix(ci): …` (CI/platform work, not this task);
`main` is now 1 ahead of `origin/main`, unpushed. This pass made no commit, push or
deploy and reused no reset/stash/revert. Its own changes are uncommitted.

**JARVIS parser.** `parse_desktop_command` emits a typed `discover` step
(`DesktopStep.control`) via the existing `intelligence/control_target.parse_control_request`.
It keeps the original-case fragments (the accessible name keeps its case), requires a
selector, and leaves `search`/`google`/`look up`/`browse` phrasings, "click the Save
button" and "set the filename field" on their existing paths.

**Plan and execution.** `plan_uia_discover` stores criteria only
(`name`/`automation_id`/`control_type`/`context`/`operation`/`inspection_only`/
`action_requested`/`resolve_window: observed`) and no window identity. `execute_workflow`
strips `window_handle`/`window_pid`/`expect_*` from any discovery action;
`LocalDesktopRunner._discovery_scope` overwrites the request with the binding it observes
(`_foreground_identity`) and records `binding_source`. No observation is a refusal with
zero reads. The stored plan travels through `_mint_approval` / `_consume_approval` /
`_workflow_from_plan`; the existing `UIA_DISCOVER` path and adapter execute it.

**Renderer.** `renderCommand` draws "Control Discovery — inspection only" with the
criteria and the typed outcome, never as an executed action's success. Verified at source
level; **not** driven in a browser.

**Tests and gates.** 27 new tests (+12 subtests); targeted 185 passed / 192 subtests; the
16-suite consolidated regression **598 passed / 417 subtests, exit 0**; `mypy src` and
`mypy src --platform win32` clean (557 files); ruff no new findings (`controller.py` 60 vs
61 at HEAD); API reference in sync.

**Live Windows evidence (read-only).** 16/16 checks: sentence → typed step → plan file →
reload → approval store → production dispatch → real COM discovery of `chkInclude`;
`binding_source: observed_foreground`; ambiguity refused (2 candidates, no chosen);
`no_match` refusal; keyboard events 0; probe counters `0/0/0`; deny-by-default restored
and a follow-up `UIA_TOGGLE` DENIED. Evidence:
`docs/evidence/df6_jarvis_discovery_20261129T211705/` (sha256 `220d2fb7…`).

**Performance (9-control probe).** Parser 0.649 ms/call; plan 7.849 ms median; serialize +
reload 0.018 ms/call; live discovery 249.969 ms median; full dispatch 288.395 ms. The
renderer was not measured; the small tree is not evidence of broad performance.

**Statuses.** DF-6 C6 moves **PARTIAL → PASS**. DF-6 overall stays **PARTIAL** (isolated
session transport, hardware/operator rows). Phase 29/30/31 stay **PARTIAL**. Group 1
stays **NOT CLOSED**: 78 PASS / 8 PARTIAL / 4 BLOCKED of 90 — C6 is not a Group 1 row.

**Limitations.** Renderer not browser-verified; inspection is scoped to the focused window
observed at execution; the plan store is the in-memory TTL approval store; skills still do
not emit `DesktopAction`s; the full ~2,254-test suite was not run.

---

## DF-6 JARVIS discovery — browser verification (2026-11-29, later pass)

**Browser.** The JARVIS panel was driven in the real browser against the app on
`127.0.0.1:8001` (system Python 3.13 + comtypes, `tmp/` data dir, loopback session
auth, no production code changed): **A** unique match (`chkInclude` / 50002, 9
inspected, `binding_source: observed_foreground`), **B** no match (same request, probe
without the control, 0 candidates), **C** ambiguous (2 candidates, `chosen: null`), and
**D** 11/11 approval/security checks (replay 403, command-bound 403, missing/unknown
token 403, no plan-supplied window identity). Probe counters stayed `0/0/0`.

**Tests.** Targeted 258 passed / 872 subtests (one venv-only `comtypes` failure that
passes 18/18 under the system interpreter); consolidated nine-suite regression
**391 passed / 995 subtests, 0 failed** (342.96 s).

**Statuses.** DF-6 C6 **PASS** (now browser-verified), DF-6 overall **PARTIAL**,
Phase 29/30/31 **PARTIAL**, Group 1 **NOT CLOSED** (78 PASS / 8 PARTIAL / 4 BLOCKED of
90). Evidence: `docs/evidence/df6_jarvis_browser_20261129T231036/`.

**Observations recorded, not changed:** the approval banner says "All planned actions
completed" while the summary says "Executed 0/1" on a failed discovery; the companion
kept a progress line from an out-of-band API run; the project venv lacks `comtypes`.

---

## Explore reliability remediation (2026-11-29)

**Scope.** Explore research path only. No NovaMarket or Extra 1/Extra 2 files
were changed; unrelated dirty DF-6/UI work was preserved. No commit, push or
deploy.

**Defect.** `Bangladesh, Pakistan agree to trade essential goods` was planned
as `bangladesh pakistan` because the headline path kept only proper nouns. The
weak entity-only relevance gate then accepted cricket, East Pakistan history
and generic country pages, and evidence ranking had no event-relation check.

**Fix.** Event-preserving deterministic queries, `is_directly_relevant()` for
event/headline/question focus, sentence-level event alignment, numbered local
citations, honest no-evidence abstention, source class/publisher/date/retrieval
provenance, and confidence capped unless full pages were read.

**Measured.** 61-case labelled offline benchmark: precision@3 0.681 → 0.831,
irrelevant-result rate 0.260 → 0.000, misleading-answer cases 18 → 0,
abstention 0/2 → 2/2. Exact live query: all six shipped sources trade-relevant,
no cricket/1971, two trade videos, 3/6 pages read, 4.7–8.5 s total. Focused
Explore/evidence/routing regression: **158 passed / 89 subtests**, API reference
sync **6 passed / 666 subtests**, plus the benchmark's 61 cases with 0 failures.

**Status.** Exact reproduced defect PASS; labelled benchmark PASS. Broad
live-web generalization, full-text coverage, publication metadata and visual UI
verification remain PARTIAL and are recorded in
`docs/EXPLORE_RELIABILITY_AUDIT_AND_REMEDIATION_REPORT.md`.

- DF-6 truthfulness remediation (2026-11-30): the approval banner and summary now
  read ONE execution verdict (`executionStatus` in `render-panels.js`), so a
  discovery or a failed execution can never claim "All planned actions completed";
  the companion only takes progress from runs this page owns, and a run's frames
  stop counting when its response arrives. Evidence and the one open face-state
  item: `docs/evidence/df6_truthfulness_20261129/`.

- Group 1 closure pass (2026-12-01): three software items closed - the companion no
  longer holds "Waiting for approval" after a refused run (a plan's gate is superseded
  by its own execution), `/command/execute` no longer drops an approved desktop plan as
  `not_an_action`, and strict mypy is clean again. Full suite and both mypy views green;
  the open Phase 29/30/31 rows remain environmental or decision-gated, so Group 1 is
  still NOT CLOSED. Report: `docs/GROUP_1_FINAL_CLOSURE_REPORT.md`.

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

---

## Roaming NOVA final acceptance (2026-12-04)

**Status: CONDITIONALLY ACCEPTED.** Independent audit of the roaming pet in
NovaControl and NovaMarket; the original left-bottom NOVA card and its five
controls were not changed. Five confirmed defects were fixed across the two
passes: reduced-motion restoration in NovaControl (note cleared, exploration
restarted), NovaControl observer/remount lifecycle (observers tracked and
disconnected; remount restores the 120 px avatar), NovaMarket's reduced-motion
effect that forced `autoExplore:false` and never restored it, a click-less drag
that swallowed the next tap in **both** apps, and NovaControl's reduced-motion
boot that rewrote `autoExplore` to `false` in memory.

The final closure pass (report §0d) reproduced the staged 390 px failure at the
event level: the drag emitted no click, so the one-shot suppression flag
survived and discarded the next tap. `startDrag()` now resets it; NovaMarket
uses `createClickGate()` with the same reset-on-pointer-down semantics. The
combined touch audit is now **20/20**, the clean browser regression **19/19**,
and the permanent deterministic harness **42/42**.

Reduced motion **31/31** (boot/restore browser check **7/7**),
persistence/lifecycle **30/30**, populated-chart fixture **6/6**, performance
**14/14** on retry (first run 13/14 on transient app-level hidden-thread time),
NovaControl acceptance **44/44** and NovaMarket **36/36**. Regressions: **220
Python tests / 852 subtests passed**, NovaMarket **141 Node tests passed**,
production build passed. Physical-device touch remains **NOT VERIFIED**;
genuine populated-chart collision remains **BLOCKED** because the market
service is disabled (`lifecycle: disabled, enabled: false`) and NSE is closed,
so the fixture is retained as automated coverage rather than live-market proof.
Market 500s were classified separately as `NotOperationalError` mapped to
generic 500. Evidence: `docs/evidence/extra1-roaming-closure-2026-12-04/`;
report §0d of `docs/EXTRA1_AVATAR_LAB_INTEGRATION_REPORT.md`.

## Group 1 — final remediation pass (2026-12-04, uncommitted work tree)

**Status: GROUP 1 — NOT CLOSED / OPERATOR ACTION REQUIRED.** 81 PASS / 5 PARTIAL /
4 BLOCKED / 0 FAIL of 90 rows (`docs/GROUP1_FINAL_ACCEPTANCE_MATRIX.md`). Every open
row is hardware, OS authorization or the operator's own environment; none is a
software gap.

Software closed in this pass:

* Telemetry timing: `AdbPhoneRunner` caches the ADB device list for 2 s
  (`DEVICE_CACHE_SECONDS`), so a status poll (`application.status()` →
  `/system/telemetry`, the System panel) no longer spawns `adb devices` per read;
  `connect()` always clears the cache and probes once. Pinned by
  `PhoneDeviceCacheTests` (3 tests).
* UIA test environment: `comtypes>=1.4; sys_platform == 'win32'` in the `dev` extra and
  installed into `.venv`. Installing 1.5.0 exposed a live defect — `GUID` moved to the
  package root — so `desktop/uia.py` now accepts either location, pinned by
  `test_connect_accepts_either_guid_location`.
* The three operator-approved AUTOMATIC policies (schedule adaptation, live agent
  pipeline, skill curation) are implemented inside the existing subsystems, bounded,
  reversible and recorded; 17 new tests.

Verification: one controlled 14-group run over a frozen 734-path manifest —
**6,922 passed, 0 failed, 4,750 subtests, 14/14 groups exit 0**, reconciled against the
6,922-test collection (JUnit 11,672 = 6,922 + 4,750 subtests). Final-tree re-run of the
CSS/companion-sensitive files: 268 passed, 859 subtests, identical static hashes before
and after. Both `mypy` views clean (557 files). Live browser run on 127.0.0.1:8003: plan
gates, approved discovery executes and is refused truthfully, companion settles to idle
with zero open activities, token replay 403.

Evidence: `docs/evidence/group1_final_20261204/`; report §16 of
`docs/GROUP_1_FINAL_CLOSURE_REPORT.md`; open rows in
`docs/GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md` §13–14.

## Group 1 — operator-closure pass (2026-12-05, uncommitted work tree)

**Status: GROUP 1 — NOT CLOSED / OPERATOR ACTION REQUIRED.** 82 PASS / 5 PARTIAL /
3 BLOCKED / 0 FAIL of 90. No product code or test was changed in this pass.

Closed this pass: **Phase 29 #27 (long-running stability)** — a genuine 65.1-minute
continuous soak against the live service (3,908 s, 389 samples) with RSS 227.4 → 225.9 MB,
threads 35 → 35, operations ticks 5,947 → 6,197, activity entries bounded at 7, four
`/ask` turns all 200 in 0.93–1.20 s, five induced errors recovered, and three transient
non-200s recorded and explained (two rate-limiter 429s under an overlapping burst, one
client timeout at peak system load). The page still loaded to `idle`/`Present` with no
console output after the run.

Still open (eight rows, unchanged statuses):
Phase 29 #2 (BLOCKED, display mode), #12 (PARTIAL, the editor half of the dev workflow is
unverified — the disposable run planned and executed but produced no file effect), #16
(BLOCKED, no second display), #20 (PARTIAL, isolated session impossible on this Windows
Home host — scope decision prepared), #21 (BLOCKED, sleep/resume), #29 (PARTIAL, derived);
Phase 30 #3 (PARTIAL, OS reboot), #15 (PARTIAL, reboot + 2 h soak).

Evidence: `docs/evidence/group1_operator_closure/` (nine-row reconciliation, environment
probe, second-session scope decision, operator procedures, dev-workflow transcript, soak
run 1 partial + run 2 complete, regression notes); report §17.

## Group 1 — operator-closure pass 2 (2026-12-05, uncommitted work tree)

**Status: GROUP 1 — NOT CLOSED.** 82 PASS / 6 PARTIAL / 2 BLOCKED / 0 FAIL of 90.

* **Phase 29 #2 → PASS.** Two physical modes and two effective scale factors verified live
  (2560×1600@120 at 200 %, 1920×1200@120 at 150 %), no layout overflow, an in-page click at
  150 % worked, UI state survived, native mode restored and verified. Evidence:
  `docs/evidence/group1_operator_closure/resolution/`.
* **Phase 29 #5 → PARTIAL (regression).** Live `/desktop/plan` + `/desktop/execute` run
  pasted text and Enter into the operator's Brave window instead of the PowerShell window
  it had just opened: `focused_window` was the browser, `expected_identity` null,
  `aborted: false`. The identity guard is only engaged when `expect_handle`/`expect_pid`
  are supplied and this path never supplies them. `dev_workflow/FINDING.md` has the
  record and the two-part fix.
* **Phase 29 #12 stays PARTIAL.** Three attempts; no command reached a shell. The
  disposable project (`C:\Users\NARASIMHA\ncdev`: `build.py`, `stage1.cmd`, `stage2.cmd`)
  and expected outputs are ready to re-run once targeting is bound.
* Unchanged: #16 (one display), #20 (no isolation), #21 (no sleep/resume), 30 #3/#15 (no
  reboot), #29 derived.

## Pass 2026-12-06 — sleep/resume (#21) and controlled restart (#30 #3)

**Status: GROUP 1 — NOT CLOSED.** 84 PASS / 5 PARTIAL / 1 BLOCKED / 0 FAIL of 90.

* **Phase 29 #21 → PASS.** A real suspend: `SetSuspendState` by P/Invoke returned True,
  Kernel-Power 42 at 18:38:52 and 107 at 18:38:54, 27 s service gap, first answer 317 ms
  then normal, 1 252/1 255 data files byte-identical, ticks continued 1 732 → 1 738, no
  duplicate work. Evidence: `system_recovery/SLEEP_RESUME_2026-12-06.md`.
* **Phase 30 #3 → PASS.** Controlled restart (Event 1074) at 18:41:53, boot 18:44:21. The
  persistence probe objective and its deferred task survived; ticks 1 741 → 1 756; 1 251/1 255
  data files byte-identical, none missing. Evidence: `system_recovery/pre_restart_clean.json`,
  `post_restart_clean.json`.
* **Phase 29 #20 stays PARTIAL, limitation accepted** by the operator: no isolation surface on
  this Windows Home host; no account was provisioned. Not reclassified.
* **Phase 30 #15 is running.** The 2-hour soak started 18:48 IST (7 260 s, 10 s interval);
  samples land in `soak2h/soak_samples.jsonl`. It closes on a clean completion.
* **Incident, not evidence:** the 12-05 19:06:58 hard reset (Kernel-Power 41 + 6008, no dump)
  followed a no-op `rundll32` suspend call and cost one active objective; it is recorded in
  `system_recovery/post_restart_state.json` and not counted as a restart pass.

Open rows (6): #5, #12, #16 (BLOCKED), #20 (limitation), #29 (derived), 30 #15 (soak running).

### Soak result and cleanup (2026-12-06)

**Phase 30 #15 → PASS.** 7,258.6 s observed of 7,260 s requested, 726 samples, zero HTTP
failures, RSS flat (215.6 → 215.6 MB, max 218.1), threads 24 → 26, ticks 1,760 → 2,235, nine
induced transients all recovered in 37–92 ms, eleven SSE probes clean. Evidence:
`soak2h/`. Phase 30 is now fully PASS.

Cleanup done: probe objective deleted (objectives back to 0, API `{"status":"deleted"}`), once-only
Startup script removed (Startup folder clean), `NCWakeTest` scheduled task deleted. The service on
127.0.0.1:8003 is left running as before, PID 20628.

**Status: GROUP 1 — NOT CLOSED.** 85 PASS / 4 PARTIAL / 1 BLOCKED / 0 FAIL of 90.
Open: #5, #12, #16 (blocked), #20 (limitation), #29 (derived).

### Explore — 5-second deadline and quality (2026-12-06)

Explore now enforces a single 5-second request deadline across planning,
retrieval and synthesis, with per-stage budgets, cancellation of a stalled
model, a concurrent merged provider race (DuckDuckGo Lite, Bing, Google News
RSS, Google HTML, Wikipedia), 1.8 s per-provider timeouts, a 0.6 s grace and
120 s cooldowns for rate-limited surfaces. Measured live: cold p50 2.97 s /
p95 3.91 s / max 3.91 s, 9/10 query categories sourced, exact
Bangladesh–Pakistan trade query correct and cited with no cricket/history.
Partial answers are labelled and contradictions reported. 204 focused tests +
154 subtests pass; mypy clean. Remaining limitation: free search surfaces
rate-limit burst traffic; Explore then abstains inside the deadline instead of
padding. Record: `docs/EXPLORE_5S_DEADLINE_AND_QUALITY_REPORT.md`.

### Full-suite regression (2026-12-06)

`NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest -q` on `f62b8e2`: **6,951 passed, 1 skipped,
0 failed, 4,761 subtests passed**, exit **0**, 52:05. Evidence:
`docs/evidence/group1_operator_closure/regression/`. Caveat: `ui_version` changed mid-run
(other session editing static UI); re-run after that work settles before final sign-off.

Group 1 is **NOT CLOSED** at 85 PASS / 4 PARTIAL / 1 BLOCKED / 0 FAIL; the remaining rows are
29 #5, #12, #16, #20 and #29.

### Explore — 36-query real-world acceptance campaign (2026-12-06)

Ran 36 verbatim queries against the restarted Explore service (port 8022, PID 15620,
repaired code) across nine categories, real providers and real page retrieval. Latency
passes cleanly: cold p50 3.47 s, p95 3.95 s, p99 4.10 s, max 4.17 s, 0 requests over the
5 s deadline, warm cache 3.8–68 ms. Honesty holds: 18/36 labelled partial or explicit
abstention, 0 fabricated dates/claims. Answer quality does **not** pass: mean 13.97/40
(34.9 %), 21/36 queries served Wikipedia-only source sets (76 of 87 sources Wikipedia, 11
Google News; DDG/Bing/Google HTML contributed none under throttling), 24 page reads across
36 queries, and several off-topic answers (semiconductor → automotive, RAG → slang
glossary, policy → British Raj). One confirmed reproducible defect: the Wikipedia provider
returns related-links snippets and `+`-joined URLs, so a page's navigation strip satisfies
the relevance gate (reproduced twice; trace in `tmp/explore_36_query_acceptance/`). Verdict:
**PARTIAL**. Report: `docs/EXPLORE_36_QUERY_REAL_WORLD_ACCEPTANCE_2026-12-06.md`. No code
was changed during the campaign.

### Final defect remediation (2026-12-07)

Phase 29 #5 and #12 are closed **PASS**. The plan/execute path now binds the
launched window's handle/pid into every following type/press step, refuses input
when the identity is missing, and re-checks the foreground before the first key;
a live run typed into the Git CMD window it opened and created `sum=15`, while
four mismatched live runs refused with zero input events. The two-stage workflow
creates, modifies and refuses duplicates with real file effects.

Counts: **87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL of 90** (was 85/4/1). Remaining:
29 #16 (no second display), #20 (accepted limitation), #29 (derived). Group 1 is
**NOT CLOSED** as a full environmental acceptance; all software-actionable defects
are resolved. See `GROUP1_FINAL_DEFECT_REMEDIATION_REPORT.md`.

### Explore quality remediation Phase 2 (2026-12-07)

Implemented and regression-tested the remediation for the 36-query campaign's quality
defects: Wikipedia admission now validates the article lead and canonical URL (no
related-links snippets or `+` URLs), evidence selection is intent-aware with biography/
history/cause/acronym filters, comparison and sub-question coverage is computed from
evidence, and temporal scopes/publication dates/scheduled dates produce structured
diagnostics. The 5 s deadline remains enforced. Checks: **252 passed / 154 subtests**, mypy
clean (17 Explore files); live eight-query run had a 2.674 s maximum, all `deadline_met`.
Live quality was **PARTIAL** because DuckDuckGo/Bing/Google and Wikipedia throttled this
IP during the final batch; CRISPR/solar fell back to news headlines and three queries
abstained honestly. No cooldowns or deadlines were relaxed. Report:
`docs/EXPLORE_QUALITY_REMEDIATION_PHASE2_2026-12-07.md`. Do not start the next 36-query
campaign until provider capacity recovers.

### Explore Phase 3 provider recovery and live acceptance (2026-12-08)

DuckDuckGo recovered (6 results / 6 domains, 0.9 s); Wikipedia answered; Google HTML
returned zero, Bing returned navigation/chrome results, and Google News RSS was
aggregator-only/intermittent. Provider grace is now 1.6 s (under the 1.8 s timeout) so
RSS cannot cancel a usable DDG set; schedule answers quote only in-window event clauses;
coverage recognizes learning-difficulty phrasing; dangling/meta/punctuation cleanup was
extended. Final cold eight-category campaign: **3 GOOD, 2 GOOD WITH LIMITATION, 2 PARTIAL,
1 HONEST ABSTENTION**; all `deadline_met`, max **4.936 s**. The verdict is **PARTIAL**
because the CRISPR mechanism answer is incomplete/contains Google News redirects, and the
recent-news answer used one undated July page instead of abstaining. Checks: **258 passed /
154 subtests**, mypy clean. No paid API, LLM, cooldown bypass or 36-query campaign. Report:
`docs/EXPLORE_PHASE3_PROVIDER_RECOVERY_AND_LIVE_ACCEPTANCE_2026-12-08.md`; traces:
`tmp/explore_phase3_provider_recovery/`. Full live acceptance is not claimed.

### Explore Phase 4 answer quality and evidence integrity (2026-12-08)

Closed the Phase 3 live defects: CRISPR component-first mechanism answers (guide
RNA/Cas9/repair), strict post-read recent-news freshness with abstention, current
India/China figures ahead of labelled historical targets, and confirmed/tentative
schedule labels with in-window coverage. Unresolved Google News redirects and
undated pages are rejected rather than cited; hatnote/licence/chrome text is
removed. Final cold eight-question table: **3 GOOD, 3 GOOD WITH LIMITATION, 2
HONEST ABSTENTION, 0 PARTIAL**; all `deadline_met`, selected maximum **4.508 s**.
Checks: **75** focused Phase 4 tests; **280 passed / 154 subtests** in the
established Explore-focused set; mypy clean (17 files). Verdict: **PASS for the
Phase 4 defects**, with provider and metric limitations documented. Provider
recovery is not claimed. Report: `docs/EXPLORE_PHASE4_ANSWER_QUALITY_AND_EVIDENCE_INTEGRITY_2026-12-08.md`;
traces: `tmp/explore_phase4_answer_quality/`. No commit, push, deploy or
NovaMarket change.

### Group 1 software remediation closure (2026-12-07)

Closure record: `GROUP1_SOFTWARE_REMEDIATION_CLOSURE_2026-12-07.md`. Software
remediation is complete (#5, #12 PASS); full environmental acceptance is pending
(#16 needs a physical second display, #20 is the accepted limitation, #29 is
derived). Matrix unchanged at **87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL of 90**;
stable regression 7,015 passed / 1 skipped / 0 failed, `ui_version` unchanged
before and after. Next milestone, gated by the rows above: **Group 2 acceptance
audit (Phases 32–34)**, not started.

### Group 2 independent acceptance audit (2026-12-08)

Phases 32–34 were independently audited against a real isolated server, the
real UI, restart durability, adverse inputs and the live provider/hardware
state. **Group 2 verdict: PARTIAL — 34 PASS / 17 PARTIAL / 1 BLOCKED / 1 NOT
TESTED / 0 FAIL of 53 requirements.** No open Critical or High defect remains.

Six software defects were found and fixed with regressions:

- **D1 (High)** — non-boolean approvals/`keep` (`"false"`, `"true"`, 0, 1,
  `null`) were truthy and executed configuration restore / memory resolution.
  Four routes now reject non-booleans with 422 and no side effect.
- **D2 (Medium)** — the 1 ms latency budget ignored category-keyed observations
  and selected a model with a recorded 20,049.5 ms timeout. `_latency_for` now
  uses all measured evidence; live retest blocked by RAM.
- **D3 (Medium)** — the routing preview was erased by the catalogue refresh;
  render order fixed.
- **D4 (Medium)** — recommendation marked incidents `recovery_pending` with zero
  actions; transition now requires a real action (live RLVR stays `diagnosed`).
- **D5 (Medium)** — routing preview ignored the fast NLU, so a deterministic RAM
  question previewed as `qwen3:8b`; preview and `/ask` now agree.
- **D6 (Low)** — deterministic preview wrongly said “No compatible model”.

Verified live: memory 8 records with correction/conflict/privacy/delete and
restart **8/8**; real qwen3:8b completion **2,015.8 ms**; deterministic `/ask`
RAM **296 ms**; 34-component health **54.2–69.7 ms** (27 ok / 4 degraded / 2
unknown / 1 skipped, 4 open incidents, config v7/7); concurrent health 3×200;
approval 401/403/422 boundaries. Affected tests: **201 passed / 712 subtests**
(Phase 32 memory 32 + API 6, Phase 33 41, Phase 34 47, web 75); API reference in
sync at 471 routes; mypy and JS checks clean.

Still open: Phase 32 preferences are not consumed by Phase 33 (IG-1); cloud
completion is authorization-**BLOCKED**; live latency-budget re-verification,
adapter-failure fallback and live recovery execution were not reproduced; no
screenshot was obtainable (DOM evidence only); the external-vector-unavailable
scenario is **NOT TESTED** because no external vector store exists.

Group 1 remains **87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL**; NovaMarket was not
touched. Reports:
[GROUP2_ACCEPTANCE_AUDIT_2026-12-08.md](GROUP2_ACCEPTANCE_AUDIT_2026-12-08.md),
[GROUP2_DEFECT_REGISTER_2026-12-08.md](GROUP2_DEFECT_REGISTER_2026-12-08.md),
[GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_ACCEPTANCE_MATRIX_2026-12-08.md);
evidence `tmp/group2_acceptance_2026-12-08/`. Next milestone is gated on owner
acceptance of this PARTIAL verdict and on closing IG-1: **Group 3 not started**;
no commit, push or deploy.

## IG-1 remediation (2026-12-08)

**IG-1: PASS.** Phase 33 now consumes a bounded, read-only projection of current,
verified, explicit Phase 32 preferences through
`PersonalKnowledgeService.routing_preferences()` and optional router
`memory_context`. The supported signals are `execution_location`,
`preferred_model`, `latency_priority` and `resource_priority`; irrelevant,
inferred, superseded, private/sensitive and malformed material is excluded. The
signals are applied only after capability, availability, context, privacy,
cloud-authorization, cost and hardware gates.

Live isolated evidence (port 8027, separate data directory):

- `local_only` was applied and explained; a preferred model changed selection
  from `qwen3:8b` to `qwen3-vl:4b`.
- Correction version 2 was the only current signal; an inferred cloud conflict
  was ignored; the preference survived a server restart.
- Memory recall `/ask` samples were **241.3–337.2 ms** (final-code three
  **241.3–254.8 ms**) versus the historical
  **49,955 ms**; fast NLU, one retrieval per request, no Ollama model loaded.
  The live run set `NOVACONTROL_NLU_ALLOW_LLM=false` because only ~3 GB RAM was
  free, so the default-config 8B escalation path is not claimed as live re-run.
- Cloud completion remains authorization-BLOCKED; no paid provider was called.
  Live low-RAM pressure remains BLOCKED; the resource gate was exercised in an
  actual application instance with an injected monitor.

Verification: IG-1 **30 passed**; focused affected suites **152 passed**; Phase
34 **47 passed**; web platform **75 passed / 712 subtests**; web API **79 passed /
75 subtests**; mypy clean. Evidence:
[GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md](GROUP2_IG1_MEMORY_ADAPTIVE_INTELLIGENCE_REMEDIATION_2026-12-08.md)
and `tmp/group2_ig1_remediation_2026-12-08/`.

**Group 2 remains PARTIAL.** IG-1 closure does not upgrade the other open rows
or authorize cloud execution. Group 3 has not been started; no commit, push or
deploy was made.

## Group 2 residual closure (2026-12-08)

**Group 2 remains PARTIAL.** Final 53-row counts: **36 PASS / 15 PARTIAL /
1 BLOCKED / 1 NOT TESTED / 0 FAIL**. Phase 32 **11/4/0/1**, Phase 33
**11/6/1/0**, Phase 34 **14/5/0/0**. Cross-phase: **8 PASS / 0 PARTIAL**.

Two real defects were fixed this pass:

- **D7** — the adaptive router used a weaker memory estimate than
  `ModelManager.load` and called the adapter after an explicit load refusal.
  It now uses the same `memory_bytes`/parameter estimate plus 512 MiB headroom,
  exempts resident models, and records `resource_exhaustion` without an adapter
  call. Before: `route local qwen3:8b`, 1 adapter call; after: `route none`,
  0 calls.
- **D8** — explicit recall phrasings were shadowed by `ANSWER_QUESTION` /
  `SCHEDULE_TASK`. `RECALL` now precedes both and covers six memory phrasings;
  all six take `fast_path` with 0 model calls, while an unknown phrase still
  escalates once.

Phase 33.12 was re-audited with a real isolated application/API flow on port
8028: preference applied; provider disabled → `none`; forged desktop token →
403; restart reloaded the preference but invalidated the old token; rejected
operation task stayed cancelled; health agreed with routing. **33.12 PARTIAL →
PASS. 33.6 PARTIAL → PASS** on real RAM telemetry: 8B rejected at 3.18/2.92/3.88
GB free, 4B selected only when it fit, recovery observed without a restart, and
a preferred 8B could not override the gate. No model was loaded.

Verification: final 11-file Group 2 command **304 passed**; new residual suite
**19 passed**; default NLU class **5 passed**; brain/NLU regressions **328
passed / 767 subtests**; mypy clean on 560 files (default and win32);
`py_compile`, API-reference sync and `git diff --check` clean. Full repository
suite not run.

Still open: real default-config 8B NLU (needs ~5.7 GB free; machine had ≤3.9 GB),
cloud completion (authorization-BLOCKED), live adapter crash/recovery/learning/
multi-agent scenarios, original Phase 32 A–G and Phase 34 A–H, relation
traversal/consolidation, and external-vector-unavailable. Group 1 remains
**87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL**; NovaMarket and Explore were not
modified. Reports:
[GROUP2_RESIDUAL_CLOSURE_AUDIT_2026-12-08.md](GROUP2_RESIDUAL_CLOSURE_AUDIT_2026-12-08.md),
[GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md](GROUP2_PHASE33_12_CROSS_PHASE_VERIFICATION_2026-12-08.md),
[GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md](GROUP2_RESOURCE_PRESSURE_VERIFICATION_2026-12-08.md),
[GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md](GROUP2_DEFAULT_NLU_8B_VERIFICATION_2026-12-08.md),
[GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md](GROUP2_FINAL_ACCEPTANCE_MATRIX_2026-12-08.md);
evidence `tmp/group2_residual_closure_2026-12-08/`. Group 3 not started; no
commit, push or deploy.

## Explore holdout defect closure — PARTIAL (2026-12-08)

Q05 Kourou launches, Q10 2027 eclipse, coverage calibration, and shared-process latency are fixed and verified. Q05 lists Metop-SG B1 (confirmed, 18 Dec 2026), IRIDE 1 (tentative, Dec 2026), and Galileo L15 (tentative, Feb 2027) at coverage 1.0; PLATO (Mar 2027) is outside the 90-day window. Q10 answers 2 August 2027 with path countries, regions, and the totality/partial distinction at coverage 1.0. Shared-process latency: 36/36 queries under 5.0 s across three trials, median 3.857–3.926 s, max 4.593 s. Focused checks: 169 passed, 35 subtests passed; mypy clean on 20 Explore files; `git diff --check` clean. The final isolated run had a free-search outage (11/12 zero sources), so the benchmark is **PARTIAL**, not a clean 12/12 answer-quality pass. No commit, push, deploy, migration, NovaMarket change, or Group 3 work. Record: `docs/EXPLORE_HOLDOUT_DEFECT_CLOSURE_2026-12-08.md`.

## Explore 40-question diverse holdout — PARTIAL (2026-12-09)

Ran 40 new questions across 10 categories in isolated and shared mode. Scorecard:
**10 PASS, 27 PARTIAL, 2 ABSTAIN, 1 FAIL**. q14 is the failure: it gives
September 3.7% as the most recent rate for November 2025 and omits the 2.7%
November figure. q10/q11 abstained with no usable sources; q12 correctly rejected
an unverifiable summit premise. Isolated median 3.977 s, max 5.560 s (q03 miss).
Shared median 3.675 s, max 5.074 s (q39 miss); six shared requests had zero
sources, including q13, q15 and q16, which worked in isolation. No answer reuse or
corpus-specific code branch found. Focused checks: 185 passed, 35 subtests
passed; mypy clean on 20 Explore files; `git diff --check` clean. Verdict:
**PARTIAL**. Record:
`docs/EXPLORE_40_QUESTION_DIVERSE_HOLDOUT_ACCEPTANCE_2026-12-09.md`.

## Explore 40-question remediation — PARTIAL (2026-12-12)

q14 (BLS 2.7%, October 2025 unpublished, category changes; no 3.7% conflict)
and q23 (2026 edition rejected; safe abstention) are fixed in isolated and
shared mode. q03/q39: 3.513/3.957 s isolated, 3.553/4.000 s shared, and
trials 3.820–4.781 s / 4.197–4.498 s, all under 5 s. q13/q15/q16 source counts:
6/6, 5→6, 2/2. Isolated p50 3.933 s, p95 4.150 s, max 4.713 s, 0 misses;
shared p50 3.966 s, p95 4.598 s, max 5.220 s (q32, 1 miss). Independent grading:
**2 PASS, 19 PARTIAL, 10 ABSTAIN, 9 FAIL**; zero sources 10/40 isolated and
6/40 shared. Cold boot occasionally hangs/crashes in Pydantic before app
creation; retries succeed. Checks: 122 passed, 2 subtests; mypy clean on 21
Explore files. Verdict: **PARTIAL**, not closed. Record:
`docs/EXPLORE_40_QUESTION_REMEDIATION_2026-12-12.md`.

## Group 3 Package A (2026-12-15)

Verdicts: 35.22 PARTIAL; 36.22 PARTIAL; integration acceptance PARTIAL (18/18 isolated checks); Package A overall PARTIAL. Group 3 remains NOT PASS.
Evidence: `docs/GROUP3_PACKAGE_A_IMPLEMENTATION_AND_ACCEPTANCE_2026-12-15.md`, `tmp/group3_package_a_2026-12-15/`.
Checks: 145 focused passed; test_web_api 80 passed + 75 subtests; mypy, ruff (new files), compileall, git diff --check all exit 0.
Open: Ollama test flake (unproven cause); Package D subtest gap 4,767 vs 4,769; 36.11; 35.24. No commit, push or deploy.

## Group 3 Package A closure pass (2026-12-15)

- Verdict: PARTIAL, NOT CLOSED. Group 3 NOT PASS.
- Gate proven on fixtures and isolated service path; regression green (focused 166 passed, web API 80 passed, exit 0).
- Open: live discovery (blocked, no credentials), product tick has no HTTP route, Ollama flake unresolved, expired/blocked end-to-end states, Package D gap 4,767 vs 4,769.
- Details: `docs/GROUP3_PACKAGE_A_IMPLEMENTATION_AND_ACCEPTANCE_2026-12-15.md` §9.

## Group 3 Package A final closure pass (2026-12-15)

- Verdict: **PARTIAL — NOT CLOSED.** Group 3 remains NOT PASS.
- Synthesis proven at the real application boundary with local deterministic providers (4 app tests); scheduler lifecycle proven through the real internal ticker (2 app tests, 0.5 s tick); sensitive authorization tests 30–45 plus HTTP test; isolated acceptance 27/27 checks, exit 0.
- Fixed: the tick skipped approved sensitive tasks and wrote no refusal record; `GET /product/status` now shows `autonomy`; UI renders `task.review_reason` (static check only).
- Checks: focused 6 files **177 passed, 667 subtests**, exit 0; `test_web_api.py` **80 passed, 75 subtests**, exit 0; mypy, compileall, `git diff --check`, API reference check exit 0; Ruff 0 findings on added lines (164 pre-existing HEAD findings).
- Open: Ollama root cause unproven (UNRESOLVED blocker; 10 loop runs + 5 isolated runs passed); external/live discovery providers untested (no credentials); no revoke route for sensitive approvals; Package D subtest gap 4,767 vs 4,769 OPEN (separate item, Package D report §7.2).
- Details: `docs/GROUP3_PACKAGE_A_IMPLEMENTATION_AND_ACCEPTANCE_2026-12-15.md` §10; evidence `tmp/group3_package_a_2026-12-15/`. No commit, push, deploy or production change.

## Explore Phase 2 final remediation (2026-12-15)

- Verdict: PARTIAL, not closed.
- Cold start 20/20 healthy, clean shutdown and port released; default cold start reduced from about 42 s to 14.1 s by sharing one failed Ollama probe.
- Shared latency p50 3.926 s, p95 4.202 s, max 4.375 s, 0/40 over 5 s; isolated max 4.299 s; fresh-process max 4.512 s.
- Evaluator: 0 invalid citations, 0 irrelevant-citation PASSes, 0 unsupported-claim PASSes; q12 justified abstention; provider abstentions separated.
- Limits: answer quality remains partial (2 PASS shared, 2 isolated, 3 fresh-process); q25 failed on wrong Wikipedia evidence; q29/q39/q24/q19/q03 incomplete; provider abstentions q11/q23/q28.
- Checks: 372 passed, 39 subtests; mypy clean on 10 files; compileall and diff-check exit 0. Full repository suite not run.
- Details: `docs/EXPLORE_PHASE2_FINAL_REMEDIATION_2026-12-15.md`; evidence: `tmp/explore_phase2_2026-12-15/`.
