# DF-6 — UI Automation Element Discovery (implementation and verification)

Date: 2026-11-28 (later pass)
Repository `main` @ `dc01bca`; all work below is uncommitted, for operator review.
Environment: Windows 11 Home `10.0.26300`, Python 3.13.0, `PYTHONPATH=src`,
`NOVACONTROL_DISABLE_OLLAMA=1`.

> **Group 1 is not closed.** This closes one software-only gap inside DF-6. Phase 29
> stays **PARTIAL** (its remaining rows are hardware/operator-gated), and no
> requirement row moved to PASS.

---

## 1. The gap, traced stage by stage

Before this pass, the path from a description to an executed control stopped at the
second stage:

| Stage | Before | Now |
| --- | --- | --- |
| Intent / description | caller's sentence, outside the system | unchanged — still the caller's job |
| Typed target request | **missing** (nothing between prose and `UiaTarget`) | `UiaDiscoveryRequest` |
| Tree enumeration | **missing** — `UiaBackend` had only `resolve(target)`, which needs a selector already | `UiaBackend.enumerate_window(handle, pid)` |
| Candidate identification | **missing** | `rank_candidates()` |
| Ambiguity resolution | **missing** — `resolve` returning 2 elements was refused downstream, with no way to see them | `AMBIGUOUS` with every candidate |
| Fresh element validation | existed inside `_perform` (re-resolve + runtime-id compare) | kept, and added a reacquisition step inside discovery |
| `DesktopAction` creation | caller had to hand-build `window_handle`/`window_pid`/`automation_id` | `UiaDiscovery.action_parameters()` |
| UIA action dispatch | existed (`UIA_SET_VALUE`/`INVOKE`/`SELECT`/`TOGGLE`) | unchanged, now reachable from a discovery result |
| Containment checks | existed (`_ownership_problem`, pattern check, `UIA_CALL_TIMEOUT_SECONDS`) | unchanged and re-run independently |
| Transport ledger | existed (dispatch ledger) | unchanged |

**Root cause, stated precisely:** the transport could *address* a control but could not
*find* one. `resolve()` requires `name`/`automation_id` up front, `enumerate_window` did
not exist, and there was no operation that carried the inspection through the action
layer — so a human-readable description had no way in.

## 2. Implementation

All of it extends the existing module; nothing parallel was created.

### `src/novacontrol/desktop/uia.py`

* `UiaElement` gained `class_name`, `framework_id` and `ancestors` (nearest-first,
  ending with the top-level window). All defaults are `""`/`()`, so every existing
  construction keeps working.
* `UiaBackend.enumerate_window(window_handle, window_pid)` — the new seam. The COM
  backend implements it with `ElementFromHandle(handle).FindAll(TreeScope_Descendants,
  TrueCondition)` and `_describe()` per element; one unreadable control is skipped
  rather than hiding the tree. `window_pid` is deliberately **not** used to filter: the
  caller judges ownership, so a foreign tree is reported as a refusal instead of
  quietly looking empty.
* `ComtypesUiaBackend._ancestors()` walks `RawViewWalker` upward, collecting names and
  stopping at the first ancestor with a native window handle (the top-level window,
  whose name is the "dialog" a description mentions) or at the desktop root.
* `ComtypesUiaBackend._text()` reads a string property, returning `""` when the
  provider raises.
* `UiaDiscoveryOutcome` — exactly seven outcomes: `unique_match`, `no_match`,
  `ambiguous`, `unavailable`, `stale`, `unsupported`, `refused`.
* `UiaDiscoveryRequest` — typed request (`window_handle`, `window_pid`, `name`,
  `automation_id`, `control_type`, `context`, `operation`, `exact_name`,
  `require_enabled`) with `from_parameters()` for the action layer.
* `rank_candidates()` — filtering + additive, explainable scoring (see §3).
* `UiaDiscovery` — outcome, detail, request, candidates, chosen, inspected count,
  rejected entries, backend, plus `target()` and `action_parameters()`.
* `UiaAdapter.discover()` — asynchronous, bounded by the existing
  `UIA_CALL_TIMEOUT_SECONDS` (a hung tree read is `UNAVAILABLE` and says the thread was
  abandoned, not killed), then a **reacquisition** pass before returning.

### `src/novacontrol/desktop/models.py`
`DesktopActionType.UIA_DISCOVER` — read-only inspection as an action, so it travels
through the same approval, permission and audit layers as every other desktop action.

### `src/novacontrol/desktop/controller.py`
`_uia_discover(parameters)` builds the request, calls the adapter and **raises**
`UiaContainmentError` unless the outcome is a unique match. A caller therefore never
receives a payload it could mistake for a usable target, and an ambiguous result cannot
be narrowed silently.

### `src/novacontrol/agentcore/actions.py`
* `ActionEngine.discover_element(...)` — typed interface for the agentic layer.
* `ActionEngine.uia_action(...)` — discover, then dispatch one of the four existing
  `UIA_*` action names with the discovery's addressing parameters. Discovery failure
  returns a failed `ActionOutcome` before any action is attempted.

## 3. Ranking and ambiguity rules

Filter first (each rejection is recorded with a reason and the element's identity):

1. `pid` and top-level window must equal the request → else `foreign_window`.
2. `control_type` must match when requested.
3. `automation_id` must match exactly when requested.
4. `name` must match exactly (or case-insensitively; substring only when
   `exact_name=False`).
5. `enabled` when `require_enabled`.
6. The requested operation's pattern must be present when `operation` is set; if no
   candidate has it, the outcome is `UNSUPPORTED` and the detail names both the
   exposed patterns and the missing one.

Then score, recording every contribution in `reasons`:

| Evidence | Points |
| --- | --- |
| automation id exact | +6 |
| accessible name exact | +6 |
| name equal ignoring case | +5 |
| name contains (only with `exact_name=False`) | +3 |
| control type match | +2 |
| each requested context ancestor found in the element's ancestors | +2 |
| requested pattern exposed | +1 |

`survivors.sort(key=(-score, runtime_id))`. **A unique top score is required.**
Two or more candidates sharing the top score → `AMBIGUOUS`, `chosen=None`, every
candidate returned with its evidence, and `action_parameters()` returns `{}`. A score
never authorizes anything: the controller re-derives the target and re-checks
ownership, freshness and the pattern immediately before dispatch.

## 4. Containment and refusal guarantees

* Discovery is scoped to one window: the request carries `window_handle`/`window_pid`,
  and every candidate is checked against them (top-level handle, not the child HWND —
  the live DF-6 defect).
* Discovery never falls back: no keyboard, no coordinates, no `PostMessage`, no hidden
  desktop, no synthetic element.
* The controller raises on every non-unique outcome, and each refusal record carries
  `containment: "uia"`, `guaranteed: true`, `keyboard_events: 0`, the bound identity and
  the full discovery payload.
* The action path is unchanged: `_uia_action` still refuses a stale, ambiguous,
  disabled, foreign-owned or pattern-less element, and the existing dispatch ledger is
  the only place an event can be recorded.
* Bounded timeouts stay bounded (`UIA_CALL_TIMEOUT_SECONDS`, injectable), and a timeout
  is reported as an UNAVAILABLE inspection with the abandoned-thread wording.

## 5. Production call path

| Layer | Entry point | Reachable from |
| --- | --- | --- |
| Discovery core | `UiaAdapter.discover(request)` | the controller and any backend owner |
| Action layer | `DesktopAction(type=UIA_DISCOVER, parameters=…)` → `LocalDesktopRunner.run` → `_uia_discover` | every existing `DesktopAction` producer: approved plans, skill steps, the agentic action engine |
| Agentic layer | `ActionEngine.discover_element(...)`, `ActionEngine.uia_action(...)` | `AgenticActionEngine` instance held by `AgenticOrchestrator` / `ComputerOperator` (Phase 29) |
| Execution | `UIA_SET_VALUE` / `UIA_INVOKE` / `UIA_SELECT` / `UIA_TOGGLE` with `action_parameters()` | the same producers |

**What is deliberately not built:** nothing here parses a sentence. *"The checkbox named
Include subfolders inside the Export dialog"* must be turned into
`UiaDiscoveryRequest(name="Include subfolders", context=("Export",), operation=…)` by
the caller. The component responsible for that translation is the
interpreter/planner (`agentcore.interpreter.TaskInterpreter` +
`agentcore.planner.AdaptivePlanner`, and the desktop command parsers for the JARVIS
path); wiring a phrase grammar into them is a separate, reviewable change and is listed
as remaining work below. The typed interface is what makes that change small.

## 6. Tests

`tests/test_df6_uia_discovery.py` — **26 tests, 4 subtests**, all passing.

| Area | Tests |
| --- | --- |
| Unique by name / by automation id / by control type | 3 |
| Dialog-context disambiguation | 1 |
| No match (and no target returned) | 1 |
| Two equal candidates → `AMBIGUOUS`, nothing selected | 1 |
| Disabled → `UNSUPPORTED`; missing pattern → `UNSUPPORTED` named; no selector → no tree read | 3 |
| Missing backend / unavailable backend / timed-out read | 3 |
| Foreign-only tree → `REFUSED` | 1 |
| Changed element between inspect and return → `STALE` | 1 |
| Ranking additive and explainable | 1 |
| Controller: discovery yields addressing parameters; ambiguous raises; all four operations execute; tampered window refused; stale target cannot execute | 5 (+4 subtests) |
| Upstream: `ActionEngine.uia_action` success/ambiguity; `discover_element` no-match not completion; missing bound window; unsupported operation; session profile still blocked | 6 |

Every refusal test asserts the fake transport's `transport_events` list is **empty**, so
a refusal cannot leave evidence that anything was attempted.

**Mock vs live, stated plainly:** all 26 tests drive `TreeBackend`, a simulated
transport. They prove the decision logic against a tree the test owns. They are *not*
live Windows evidence; that is §7.

## 7. Live Windows verification (executed)

Harness: `tmp/campaign1/verify_discovery_live.py` (gitignored) launching the same
disposable WinForms probe used for the DF-6 input run
(`tmp/group1/uia_probe_app.ps1`). **Read-only**: no input is generated, and the probe's
own JSONL state is the independent check.

**Result: 13 passed, 0 failed.**

| Check | Evidence |
| --- | --- |
| D1 unique by automation id | `txtMessage` → `unique_match`, one candidate |
| D2 chosen element is the probe's control | `automation_id: txtMessage`, `top_level_handle` = the form handle, `patterns: [ValuePattern]`, `class_name: WindowsForms10.EDIT…`, `framework_id: WinForm`, `ancestors: [NovaUiaProbe]` |
| D3 addressing parameters | `window_handle`/`window_pid` equal the bound window and process |
| D4 reacquisition stable | same runtime id `(42, 132898)` across two discoveries |
| D5 operation-aware | `btnApply` + `invoke` → `unique_match`, `reasons: [automation_id_exact, pattern:InvokePattern]` |
| D6 duplicate id | `btnDuplicate` → `ambiguous`, 2 candidates, `chosen: null` |
| D7 nonexistent | `nope_missing` → `no_match` |
| D8 disabled | `btnDisabled` → `unsupported` ("only controls … are disabled") |
| D9 pattern-less | `pnlCanvas` + `toggle` → `unsupported` ("exposes no patterns, not TogglePattern") |
| D10 foreign owner | request with the harness's pid → `refused` |
| D11 no input | probe counters `keys [0,0]`, `mouse [0,0]`, `clicks [0,0]` |
| C1 cleanup | probe process exited |

Evidence: `docs/evidence/df6_uia_discovery_20261128T233613/evidence_discovery.json`
(sha256 `458b17b095b8e7fe24651a87542df7b629d62218f9f1a3965b73af8aa1b33188`) and its
`probe_state.jsonl` (sha256 `7a7b8f98a196516ec20b05f387af35b42107c8d4b6e525a1213718f719f38d89`).

One harness bug was found and fixed before this run: the "foreign pid" check used the
`powershell` launcher's pid, which *is* the probe's pid because PowerShell hosts the
form in-process. The check now uses the harness's own pid. The product behavior was
correct in both runs.

## 8. Limitations and remaining software work

1. **No natural-language producer.** Discovery is reached through a typed request; the
   interpreter/planner still does not extract `name`/`context`/`operation` from a
   sentence. This is the next software step and needs no external dependency.
2. **`control_type` is the numeric UIA id in the COM backend** (the live element
   reported `'50004'` for an Edit). Filtering by a human name like `"CheckBox"` works in
   simulated tests but would not match live until the COM backend maps
   `UIA_ControlTypePropertyId` values to names. Recorded, not hidden — the live checks
   therefore used accessible names and automation ids, which are exact.
3. **Accessible names are not labels.** The live TextBox's accessible name was
   `"Message:"` — the associated label — not the field's automation id. A description
   must use the accessible name, or the automation id.
4. `class_name`/`framework_id` are collected but not yet used in ranking (documented as
   evidence only).
5. Discovery enumerates a whole window per call (two reads per successful discovery).
   A very large tree costs time, bounded by the 10 s timeout, which then yields
   `UNAVAILABLE` rather than a partial answer.

## 9. What this does not change

Isolated-session transport remains **BLOCKED** (`no_session_transport` +
`no_session_credentials`); DF-1…DF-5 and DF-7 remain hardware/operator-gated; Phase 30
soak/reboot and Phase 31 cross-OS remain as recorded. Group 1 remains **NOT CLOSED**
with 78 PASS / 8 PARTIAL / 4 BLOCKED of 90 rows.

## Addendum 2026-11-29 — control-type mapping and a real producer

§8.2 (numeric control types) and §8.1 (no natural-language producer) are now
implemented and live-verified:

* [DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md](DF6_UIA_CONTROL_TYPE_MAPPING_REPORT.md)
* [DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md](DF6_UIA_INTERPRETER_INTEGRATION_REPORT.md)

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

## Addendum 2026-11-29 (third pass) — the JARVIS producer and stored plans

[DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md](DF6_JARVIS_DISCOVERY_INTEGRATION_REPORT.md)
closes the gap this report recorded for JARVIS and for stored plans.

**Parser.** `parse_desktop_command` emits a typed `discover` step
(`DesktopStep.control: ControlRequest`) using the existing
`intelligence.control_target.parse_control_request`; the command splitter carries the
original-case fragments so a control's name keeps its case. A discovery must carry a
selector, and `search`/`google`/`look up`/`browse` phrasings keep their search path, so
"find the Save button" is an inspection while "click the Save button", "set the filename
field" and "search for a good button in flutter" are unchanged.

**Plan.** `plan_uia_discover` stores criteria only (`name`, `automation_id`,
`control_type`, `context`, `operation`, `inspection_only`, `action_requested`,
`resolve_window: observed`). At the plan-execution boundary
`execute_workflow` strips any identity keys a stored plan might carry, and
`LocalDesktopRunner._discovery_scope` overwrites the request's window with the binding it
observes (`_foreground_identity`), recording `binding_source` in the discovery payload. No
observed window is a refusal with zero reads, never a scan of "the desktop".

**Slots.** The renderer draws "Control Discovery — inspection only" with the criteria and
renders the typed outcome (`unique_match`, `ambiguous`, `no_match`, …) with "Read-only",
never an executed-action success line. Otherwise the transport contract is unchanged:
seven outcomes, no first-match selection, empty ledger on every refusal, the 10 s timeout
wording, no keyboard or mouse fallback, and the controller's revalidation before any
action.

**Evidence:** 27 unit tests (12 subtests) + 16/16 live checks on the disposable probe,
with the probe's own counters `0/0/0`; the plan travelled through a JSON file and the
approval store before executing. C6 is now PASS; DF-6 overall stays **PARTIAL** for the
isolated-session and hardware rows, and Group 1 stays **NOT CLOSED** (78/8/4 of 90).
