# Group 1 — Remediation Report (interim; Group 1 NOT CLOSED)

Date: 2026-11-28 (later pass)
Repository: `https://github.com/GangNinja/Novacontrol.git`
Branch / HEAD: `main` @ `dc01bca75dc545f75841da467ec5dd70c6e15b61` (`origin/main` identical, ahead 0 / behind 0)
Environment: Windows 11 Home (`CoreSingleLanguage`) build 26300.9974, session id 1, Python 3.13.0, Git Bash, `PYTHONPATH=src`, `NOVACONTROL_DISABLE_OLLAMA=1`

> **This report is not a closure statement.** It records one remediation sprint of
> a multi-sprint campaign. Group 1 remains **NOT CLOSED**; eight requirement rows
> remain PARTIAL and four remain BLOCKED on operator, hardware or platform
> dependencies. Nothing was committed, pushed or deployed.

---

## A. Repository integrity

| Check | Value |
| --- | --- |
| Branch | `main` |
| HEAD | `dc01bca` — *feat(df6): live-verify the UIA profile and fix the four defects it exposed* |
| `origin/main` | `dc01bca` |
| Ahead / behind | `0 0` |
| Working tree at start | 8 modified files: 6 audit documents from the previous pass, `computer/session.py`, `tests/test_df6_dispatch_ledger.py` |
| Reset / clean / stash | **not run** |
| Concurrent sessions | two `uvicorn` processes on **port 8011** (PID 15596, 22608) — another session's preview server; **not touched**, port 8000 left free for the operator |
| NovaMarket | not read, not modified |
| Commit / push / deploy | **none** — not authorized |

All previously modified files were preserved and extended additively; no existing
modification was overwritten or reverted.

## B. Initial Group 1 baseline (before any change in this sprint)

| Suite | Command | Result |
| --- | --- | --- |
| Phase 29 operator + Phase 30 + Phase 31 + DF-6 ledger + UIA defects + desktop | `pytest tests/test_phase29_computer.py tests/test_phase30_operations.py tests/test_phase31_skills.py tests/test_df6_dispatch_ledger.py tests/test_df6_uia_live_defects.py tests/test_desktop.py tests/test_desktop_input.py -q` | **322 passed, 50 subtests**, exit 0 |
| Phase 27 + Phase 28 | `pytest tests/test_continual_learning.py tests/test_multi_agent_collaboration.py -q` | **111 passed**, exit 0 |

Recorded statuses at baseline: Phase 27 **PASS**, 28 **PASS**, 29 **PARTIAL**,
30 **PARTIAL**, 31 **PARTIAL**, DF-6 **PARTIAL**, keyboard **BEST_EFFORT**,
isolated session **BLOCKED**, Group 1 **NOT CLOSED**.

## C. Defects found in this sprint, and what was done

### C.1 `no_session_credentials` was recorded as a gap, not implemented (carried from the previous brief)

* **Class:** missing implementation (documentation already promised it).
* **What was wrong:** `feasibility()` could only say `no_session_transport`, folding
  the missing *identity* into the missing *channel*. The real dependency on this host
  is both: there is no transport, and no credential with which one could be opened.
* **Fixed:** `IsolatedSessionAdapter.credentials_available` (appended last, so no
  positional construction changes) plus `_missing_credentials_blocker()`. The new
  `no_session_credentials` blocker is emitted **only on Windows, only when no
  transport is configured, and only when no credential is declared**. Order is
  unchanged (`no_session_transport` first), so `start()` still raises that code and
  the profile stays `blocked`. No credential is read, stored, requested or serialized.
* **Tests:** 4 new in `IsolatedSessionTests`.

### C.2 The live-verified UIA profile had no action-layer door *(new finding — the highest-impact defect of the sprint)*

* **Class:** missing implementation / unreachable feature.
* **Evidence:** `ContainmentProfile.UIA` was passed only from `tests/`. `src/` had
  exactly one reader of `action.parameters["containment"]` (`desktop/controller.py:1337`)
  and **no writer**: nothing outside the controller ever set `containment`, no
  `DesktopActionType` carried an element-scoped operation, and searches for `uia`
  in `src/novacontrol/api/` and `src/novacontrol/intelligence/` returned **0 matches**.
  `UiaOperation.SELECT`/`TOGGLE` were implemented with `_PATTERN_FOR` rows and backend
  methods but had **no caller at all**.
* **Consequence:** the 23/23 live verification proved the transport, not a capability.
  No plan, skill step, agent action or route could ask for guaranteed containment.
* **Fixed:** `DesktopActionType.UIA_SET_VALUE`, `UIA_INVOKE`, `UIA_SELECT`, `UIA_TOGGLE`;
  `LocalDesktopRunner._uia_action(operation, target, text="")`; and
  `UiaContainmentError(VerificationError, ContainmentError)` carrying the refusal
  record. Every refusal path (no window identity, unavailable backend, stale,
  ambiguous, disabled, foreign-owned, pattern-less control) raises and leaves the
  transport ledger empty — **no keyboard fallback exists on this path**.
* **Tests:** `UiaActionTests` — 5 tests with per-operation subtests.

### C.3 A hung UIA provider could block forever *(new finding)*

* **Class:** software defect (reliability / fail-closed).
* **Evidence:** `uia.py` had exactly one concurrency construct —
  `await asyncio.to_thread(self._perform, …)` at line 263 — and **no timeout anywhere**
  (single hit for `to_thread|wait_for|timeout`). A target application whose automation
  provider stops responding parks the worker thread and the awaiting request
  indefinitely, and each retry leaks another thread.
* **Fixed:** `UIA_CALL_TIMEOUT_SECONDS = 10.0`, an injectable
  `UiaAdapter(timeout_seconds=…)`, `asyncio.wait_for` around the worker call, and a new
  `UiaRefusal.TIMED_OUT`. The refusal states plainly that the thread is **abandoned,
  not killed** (a blocking COM call cannot be cancelled) — the cost is reported, not
  hidden. Nothing is retried through the keyboard.
* **Tests:** `test_a_hung_provider_refuses_instead_of_hanging_the_request`.

## D. What was verified, and how

| Check | Command | Result |
| --- | --- | --- |
| DF-6 ledger + UIA defects | `pytest tests/test_df6_dispatch_ledger.py tests/test_df6_uia_live_defects.py -q` | **59 passed, 7 subtests**, exit 0 |
| Phase 29 + desktop + DF-6 (post-fix) | `pytest tests/test_df6_dispatch_ledger.py tests/test_df6_uia_live_defects.py tests/test_phase29_computer.py tests/test_desktop.py -q` | **190 passed, 31 subtests**, exit 0 |
| Phase 29/30/31 + desktop (post action-layer) | `pytest tests/test_phase29_computer.py tests/test_phase30_operations.py tests/test_phase31_skills.py tests/test_desktop.py -q` | **218 passed, 24 subtests**, exit 0 |
| Phase 27 + 28 | `pytest tests/test_continual_learning.py tests/test_multi_agent_collaboration.py -q` | **111 passed**, exit 0 |
| Lint (changed files) | `ruff check src/novacontrol/desktop/uia.py src/novacontrol/computer/session.py src/novacontrol/desktop/models.py tests/test_df6_dispatch_ledger.py` | clean, exit 0 |
| Lint (`controller.py`) | `ruff check src/novacontrol/desktop/controller.py` | **61 findings — identical count on a `git show HEAD:` copy**, so this sprint added none |
| Types (both CI views) | `mypy src` and `mypy src --platform win32` | "Success: no issues found in 555 source files", exit 0 both |

No live desktop input was produced by any test in this sprint: every UIA test drives
`SimulatedUiaBackend`, whose `DispatchLedger` is an independent per-event record, and
the timeout test bounds the adapter rather than the host.

## E. Preserved verified work (not re-run, not altered)

The live UIA milestone (23/23, evidence digests unchanged), the five live-discovered
corrections, and the seven regression tests in `tests/test_df6_uia_live_defects.py`
were left intact. `_type_text_uia`, `_stage_and_paste_windows`, the gated chord, the
clipboard lifecycle and the dispatch ledger were **not modified**; the new action types
call `_uia_action`, which is additive. No live re-run was performed, because that needs
a fresh operator authorization and a disposable probe — neither is implied here.

## F. Outcome

* Software-actionable defects found: **3**. Fixed: **3**. Deferred: **0**.
* Requirement rows changed from PARTIAL to PASS: **0** — all three fixes remove real
  gaps *inside* rows that also carry an operator-dependent half, so honesty requires
  them to stay open. `no_session_credentials` does not unblock the session;
  the action-layer door does not make UIA nameable from natural language; the timeout
  does not create long-run evidence.
* Group 1 remains **NOT CLOSED**. See
  [GROUP1_FINAL_ACCEPTANCE_MATRIX.md](GROUP1_FINAL_ACCEPTANCE_MATRIX.md) and
  [GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md](GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md).

### 2026-11-28 (later pass) — UIA element discovery implemented and live-verified

The discovery gap recorded in `GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md`
§8 is closed at the software level: a typed description now resolves to exactly
one validated element, or to an explicit refusal. Report:
[DF6_UIA_ELEMENT_DISCOVERY_REPORT.md](DF6_UIA_ELEMENT_DISCOVERY_REPORT.md);
matrix: [DF6_UIA_ELEMENT_DISCOVERY_ACCEPTANCE_MATRIX.md](DF6_UIA_ELEMENT_DISCOVERY_ACCEPTANCE_MATRIX.md).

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


### 2026-11-29 — control-type mapping and a typed discovery producer

The two software gaps this report listed for DF-6 are closed:
[DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md](DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md) and
[DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md](DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md).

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

### 2026-11-29 (later) — the JARVIS producer and stored-plan execution

[DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md)
closes the last DF-6 software producer gap this report named.

* The JARVIS desktop parser emits a typed `discover` step; it plans one `UIA_DISCOVER`
  action with criteria only and `resolve_window: observed`, so the inspected window is
  the one the runner observes, never one a sentence or a stored plan names.
* The execution boundary (`_plan_scoped_action`) strips identity keys from any discovery
  action; a missing observation is a refusal with zero reads.
* `renderCommand` draws the step as "Control Discovery — inspection only" with its
  criteria and the typed outcome, and never as an executed action's success.
* Evidence: 27 new tests (+12 subtests), 598 passed / 417 subtests across the 16-suite
  consolidated run, mypy clean in both views, ruff no new findings, and 16/16 live checks
  on the disposable probe with the probe's counters `0/0/0`
  (`docs/evidence/df6_jarvis_discovery_20261129T211705/`).

C6 moves to **PASS**; DF-6 stays **PARTIAL** (isolated session, hardware rows), Phase
29/30/31 stay **PARTIAL**, and Group 1 stays **NOT CLOSED** with the same counts (78
PASS / 8 PARTIAL / 4 BLOCKED of 90) — C6 is not a Group 1 row. The renderer was verified
at source level, not in a browser, and skills still do not emit desktop actions; both are
recorded rather than claimed.

---

## Addendum — JARVIS discovery browser verification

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

Group 1 counts are unchanged (**NOT CLOSED**, 78 PASS / 8 PARTIAL / 4 BLOCKED of
90): this pass closed a verification gap on a DF-6 row, it did not close a Group 1
requirement.

---

## Addendum — JARVIS discovery browser verification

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

Group 1 counts are unchanged (**NOT CLOSED**, 78 PASS / 8 PARTIAL / 4 BLOCKED of
90): this pass closed a verification gap on a DF-6 row, it did not close a Group 1
requirement.
