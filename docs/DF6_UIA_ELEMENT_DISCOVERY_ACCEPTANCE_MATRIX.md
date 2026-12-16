# DF-6 — Element Discovery Acceptance Matrix

Date: 2026-11-28 (later pass). Repository `main` @ `dc01bca`, uncommitted.

Legend for **Evidence**: `MOCK` = simulated transport in a unit test; `LIVE` = the
disposable Windows probe, recorded under `docs/evidence/df6_uia_discovery_20261128T233613/`;
`CODE` = direct source inspection. A requirement is never marked PASS on MOCK alone when
the live environment could have shown it.

## A. Discovery correctness

| # | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| A1 | Exact accessible-name match | MOCK (`test_exact_name_resolves_one_control`) | PASS |
| A2 | Exact Automation ID match | MOCK + LIVE D1/D2 (`txtMessage`) | PASS |
| A3 | Control-type filtering | MOCK (`test_control_type_filters_out_the_lookalike`) | PASS (simulated values only — live control types are numeric ids, see report §8.2) |
| A4 | Parent/dialog context disambiguation | MOCK (`test_dialog_context_disambiguates_same_named_controls`) + LIVE ancestor capture (`ancestors: [NovaUiaProbe]`) | PASS |
| A5 | Unique candidate resolution | MOCK + LIVE D1 | PASS |
| A6 | No candidate → `NO_MATCH` | MOCK + LIVE D7 | PASS |
| A7 | Multiple candidates → `AMBIGUOUS` | MOCK + LIVE D6 (duplicate automation id, 2 candidates) | PASS |
| A8 | Disabled control | MOCK + LIVE D8 | PASS |
| A9 | Unsupported control pattern | MOCK + LIVE D9 (canvas panel) | PASS |
| A10 | Missing UIA backend | MOCK (`test_missing_backend_is_unavailable`) | PASS |
| A11 | Stale element | MOCK (`test_changed_element_before_return_is_stale`) | PASS |
| A12 | Changed window identity | MOCK (`test_foreign_only_tree_is_refused_not_empty`, tampered window) | PASS |
| A13 | Foreign window or session | MOCK + LIVE D10 | PASS |
| A14 | Element reacquisition failure | MOCK (`test_a_stale_target_cannot_execute`) | PASS |
| A15 | Bounded inspection (hung provider) | MOCK (`test_a_hung_tree_read_is_unavailable_within_the_bound`) | PASS |

## B. Safety and containment

| # | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| B1 | Ambiguous discovery cannot create an executable action | MOCK (`test_ambiguous_discovery_raises_before_any_dispatch`, `test_the_action_engine_does_not_turn_ambiguity_into_success`) | PASS |
| B2 | Failed discovery cannot reach transport dispatch | MOCK (every refusal asserts `transport_events == []`) | PASS |
| B3 | Stale target cannot be executed | MOCK `_perform` stale refusal + `stale_after_first_resolve` | PASS |
| B4 | Foreign target is refused | MOCK + LIVE D10 | PASS |
| B5 | Unsupported pattern is refused | MOCK + LIVE D9 | PASS |
| B6 | Disabled control is refused | MOCK + LIVE D8 | PASS |
| B7 | Every refusal leaves the transport ledger empty | MOCK (explicit assertions) | PASS |
| B8 | No keyboard or mouse fallback | MOCK (transport records only pattern calls) + LIVE D11 (probe counters `0/0/0`) | PASS |
| B9 | Controller-side authorization and containment still apply | CODE (`execute_action` → approval gateway → audit) + MOCK (`test_a_tampered_window_is_refused_by_the_controller`) | PASS |
| B10 | Revalidation immediately before dispatch | CODE (`_perform` re-resolve + runtime-id compare; discovery reacquires before returning) + MOCK (call order) | PASS |
| B11 | Discovery does not bypass `UIA_CALL_TIMEOUT_SECONDS` | MOCK (two timeout tests) | PASS |
| B12 | Discovery scoped to one window | CODE (`window_handle`/`window_pid` mandatory; `ActionEngine` refuses without them) + LIVE | PASS |

## C. Integration

| # | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| C1 | `UIA_SET_VALUE` uses the discovery result | MOCK (subtest, `ValuePattern`) | PASS (Mock; live execution of `SetValue` is already covered by the earlier DF-6 run) |
| C2 | `UIA_INVOKE` uses the discovery result | MOCK + LIVE D5 discovery for the invokable control | PASS |
| C3 | `UIA_SELECT` uses the discovery result | MOCK (subtest) | PASS (Mock) |
| C4 | `UIA_TOGGLE` uses the discovery result | MOCK (subtest) | PASS (Mock) |
| C5 | Agentic layer uses the same safe interface | MOCK (`ActionEngine.uia_action`, `discover_element`) + CODE | PASS |
| C6 | Approved plans / skills can carry the action | CODE (`UIA_DISCOVER` is a `DesktopActionType`; `_run_desktop` accepts it) — **no plan or skill currently emits it** | PARTIAL → **PASS** (2026-11-29 JARVIS addendum) |
| C7 | A failed upstream discovery is not completion | MOCK (`test_a_missing_control_is_not_reported_as_completed`, engine ambiguity test) | PASS |
| C8 | Natural-language translation of a description | not implemented; owner named in the report §5/§8 | NOT BUILT |

## D. Quality gates

| Gate | Command | Result |
| --- | --- | --- |
| Discovery tests | `pytest tests/test_df6_uia_discovery.py -q` | 26 passed, 4 subtests |
| DF-6 + Phase 29 + desktop + input | `pytest test_df6_dispatch_ledger test_df6_uia_live_defects test_phase29_computer test_desktop test_desktop_input -q` | 240 passed, 57 subtests |
| Phase 27/28/30/31 | `pytest test_phase30_operations test_phase31_skills test_continual_learning test_multi_agent_collaboration -q` | 199 passed |
| Ruff (new/changed files) | `ruff check uia.py models.py test_df6_uia_discovery.py` | clean |
| Ruff (`actions.py`, `controller.py`) | pre-existing findings only | 57 = 57 for `actions.py` vs `git show HEAD:`; 61 = 61 for `controller.py` (measured in the previous pass) |
| Types | `mypy src`, `mypy src --platform win32` | "Success: no issues found in 555 source files" |
| API reference | `python scripts/generate_api_reference.py --check` | in sync (no route added) |

## E. Group 1 effect

No requirement row changed status. This closes the internal DF-6 software gap listed in
`GROUP1_REMAINING_BLOCKERS_AND_OPERATOR_ACTIONS.md` §8; Phase 29 remains **PARTIAL**
because rows 2/12/16/20/21/27/29 need hardware, an operator decision, or the isolated
session. Group 1 remains **NOT CLOSED**: 78 PASS / 8 PARTIAL / 4 BLOCKED of 90.

## Addendum 2026-11-29 — control types and the producer

| # | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| A3 | Control-type filtering | `test_df6_uia_control_types.py` (18 tests) + LIVE M1–M5 (Edit/CheckBox/Button on real elements) | PASS (was "simulated values only") |
| C6 | Approved plans / skills can carry the action | `UIA_DISCOVER` is a `DesktopActionType`; **no plan or skill emits it yet** | PARTIAL → **PASS** (2026-11-29 JARVIS addendum) |
| C8 | Natural-language translation of a description | `intelligence/control_target.py` + planner `StepKind.DISCOVER` + orchestrator dispatch; LIVE M6a/M6b | PASS |

Discovery's own contract is unchanged (seven outcomes, no first-match selection, empty
transport ledger on every refusal). The reacquisition pass is now selector-scoped:
373 ms → 262 ms, 22 → 12 elements described on the live probe, with the same
runtime-id/name/pid/window comparison and the same `STALE` outcome.

Counts do not move: Phase 29 **PARTIAL**, Phase 30 **PARTIAL**, Phase 31 **PARTIAL**,
DF-6 **PARTIAL**, Group 1 **78 PASS / 8 PARTIAL / 4 BLOCKED of 90, NOT CLOSED**.

## Addendum 2026-11-29 (third pass) — JARVIS parser, renderer and stored-plan execution

Report: [DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md).
This addendum **supersedes the two C6 rows above**.

The JARVIS desktop parser now emits the typed action, the panel renders it as an
inspection, the plan survives serialization/persistence/reload, and the production
orchestrator executes it against the window the runner observes. The previously listed
gaps ("no plan or skill emits it", "JARVIS not integrated") no longer apply to JARVIS and
approved desktop plans; skills still do not emit desktop actions (§Limits).

| # | Requirement | Evidence | Result |
| --- | --- | --- | --- |
| C6 | Approved plans / skills can carry the action | Parser emits `UIA_DISCOVER`: MOCK (`tests/test_df6_jarvis_discovery.py`, 27 tests) + LIVE J1/J2. Renderer card and typed result: renderer source-contract tests (not browser-driven). Plan → JSON file → reload → `_mint_approval`/`_consume_approval` → `_workflow_from_plan`: MOCK + LIVE J3/J4. Production dispatch with the OBSERVED binding: LIVE J5/J6 | **PASS** |
| C9 | JARVIS discovery is read-only and identity-free | MOCK (every test asserts `transport_events == []`; the no-pattern test also asserts `input_events == []`) + LIVE J7 (keyboard events 0), J11 (follow-up action DENIED), J12 (probe counters 0/0/0), J13 (inspected tree = observed window) | PASS |
| C10 | A plan cannot supply a window handle/pid | CODE (`_plan_scoped_action` drops `window_handle`/`window_pid`/`expect_*` at `execute_workflow`) + MOCK (`test_plan_supplied_identity_is_dropped_before_dispatch`) + LIVE J2/J6 | PASS |
| C11 | Discovery is not an executed action in the UI | CODE (`renderDiscoveryResult`; source contract asserts no "Action completed successfully" wording) | PASS (source-level) |

Quality gates for this pass:

| Gate | Command | Result |
| --- | --- | --- |
| New JARVIS suite | `pytest tests/test_df6_jarvis_discovery.py -q` | 27 passed, 12 subtests |
| DF-6 + desktop + JARVIS | `pytest test_df6_uia_control_types test_df6_uia_discovery test_df6_uia_producer test_desktop test_jarvis_desktop_vision_fixes -q` | 185 passed, 192 subtests |
| Consolidated regression (16 suites) | DF-6 (6) + desktop (2) + JARVIS + agentcore + Phase 29/30/31 + application + web API + route shape | 598 passed, 417 subtests, exit 0 |
| Ruff | `controller.py` 60 vs 61 at `HEAD:f62b8e2`; `control_target.py` and the new test file clean | no new findings |
| Types | `mypy src`, `mypy src --platform win32` | Success: no issues found in 557 source files |
| API reference | `python scripts/generate_api_reference.py --check` | in sync |
| Live Windows | `tmp/campaign1/verify_jarvis_discovery_live.py` | 16/16 PASS; evidence `docs/evidence/df6_jarvis_discovery_20261129T211705/` (sha256 `220d2fb7…`) |

**Limits (not PASS-by-assumption):** the renderer was not driven in a browser; the
inspected window is the one observed as focused at execution; the plan store is the
in-memory approval store (TTL, single use); skills still cannot emit a `DesktopAction`.
DF-6 remains **PARTIAL** overall (isolated-session transport and the hardware rows), and
Group 1 remains **NOT CLOSED** with unchanged counts.

---

## Browser verification of C6 (2026-11-29, later pass)

C6 stays **PASS**, and its renderer half is no longer source-level only: the card,
the approval and the typed outcomes were observed in the browser.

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

C6 does not gain new authority from this: the approval is still the plan's
single-use token, discovery is still read-only, and acting after a discovery still
needs its own plan/approval. DF-6 overall stays **PARTIAL** (isolated-session
transport and the hardware/operator rows are untouched).

---

## Browser verification of C6 (2026-11-29, later pass)

C6 stays **PASS**, and its renderer half is no longer source-level only: the card,
the approval and the typed outcomes were observed in the browser.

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

C6 does not gain new authority from this: the approval is still the plan's
single-use token, discovery is still read-only, and acting after a discovery still
needs its own plan/approval. DF-6 overall stays **PARTIAL** (isolated-session
transport and the hardware/operator rows are untouched).
