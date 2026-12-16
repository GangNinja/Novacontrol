# Group 1 — final defect remediation and closure report

Date: 2026-12-07 (IST). Tree: `main` @ `f62b8e2` plus the uncommitted working tree
(120 entries from earlier work, plus this campaign's `desktop/controller.py` change
and two new test files). Another session was editing `src/novacontrol/explore/*`
and its tests throughout; nothing under that subtree was touched here.

## 1. Defect #5 — root cause

The `/desktop/plan` → `/desktop/execute` path planned a chain (open → type → press)
without ever carrying the opened window's identity into the input steps:

- the plan actions for `TYPE_TEXT`/`KEYBOARD_SHORTCUT` contain no
  `expect_handle`/`expect_pid`;
- `_open_application` verified a window title appeared but returned no handle/pid;
- `_type_text` enforces its handle/pid guard only when those parameters exist;
- `_keyboard_shortcut` had no identity check at all.

So the only remaining check was "some foreground window has a title", and the
2026-12-05 paste into Brave followed from that. It was a missing binding, not a
missing guard.

## 2. Defect #5 — implementation

`src/novacontrol/desktop/controller.py`:

- `_window_records()`: one coherent probe returning name, pid, handle and title.
- `_wait_for_window(identify=True, exclude_handles=...)`: returns the live
  identity and excludes pre-existing windows by **handle** (a reused title cannot
  masquerade as the new window).
- `_open_application`: returns `window_handle`/`window_pid` for a verified launch.
- `execute_workflow`: binds that identity into every later `TYPE_TEXT` and
  `KEYBOARD_SHORTCUT`; if the open produced no identity, the input step is
  refused with `targeting: "unverified"` and zero events. Standalone "type X"
  (no open in the workflow) keeps its dictation-into-focus intent.
- `_type_text`: attempts a handle-verified focus before the guarded paste.
- `_keyboard_shortcut`: accepts the identity, re-checks the foreground
  immediately before the first key, refuses with `TargetingError` and 0 events.
- `_focus_identity`: handle + owning-pid check (stale/recycled handles refused),
  restore, `SwitchToThisWindow`, `SetForegroundWindow`. Never title-based,
  never "whatever is in front".
- `_focus_window`/`_send_draft`: the confirmed foreground identity is passed to
  the send shortcut.

New tests: `tests/test_phase29_targeting_binding.py` (13),
`tests/test_phase29_dev_workflow.py` (6). Updated `ProbingRunner` in
`tests/test_desktop.py` for the identity-bearing probe.

## 3. Targeting verification evidence

Live through the real API on 127.0.0.1:8004 (port 8003 untouched):

- **Success**: `open cmd and type <run12.cmd> and press enter` — 3/3 actions;
  the opened window was `Git CMD` handle 7734618 pid 29096; the type step bound
  `[7734618, 29096]`, observed the same destination, `identity_match true`,
  4 checks, 1 input event; the two-stage script created `artifact.txt` = `sum=15`
  and `build.log` = `PREPARE`.
- **Safe refusals** (4 runs): when the foreground was the operator's app
  (`198704/21176` Brave or `131724/17648` Freebuff), each run refused with
  `foreground_not_target`, `input_events: 0`, `aborted: true` — including a
  same-pid/different-handle Windows Terminal window and a Notepad window.
- Focused automated coverage includes wrong pid, wrong window, stale/closed
  handle, missing identity, foreground change and no-input rejection.

Full detail: `docs/evidence/group1_operator_closure/targeting/`.

## 4. Defect #12 retest — two-stage workflow

Disposable `devws/` runner: stage 1 prepares and refuses duplicates; stage 2
builds only with stage 1's evidence; `run12.cmd` chains them.

- Live desktop chain: created `sum=15` (the run above).
- Direct `.cmd` runs: first exit 0 `BUILD OK sum=15`; second exit 1
  `BUILD FAILED: artifact already exists`; artifact and build.log md5 unchanged.
- Product runner (`_execute_script`) tests: creation, modification, output,
  stage-2-alone failure then recovery, duplicate refusal, stderr/exit code.

Limitation: a second end-to-end desktop chain could not be completed because the
foreground stayed with the operator's own application; the guard refused that
attempt (recorded) rather than typing elsewhere. Duplicate prevention is proven
at the script and product-runner levels. No editor was driven.

## 5. Focused regression

`NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest` over `test_phase29_targeting_binding.py`,
`test_phase29_dev_workflow.py`, `test_desktop.py`, `test_d12_targeting.py`,
`test_desktop_input.py`, `test_df6_dispatch_ledger.py`,
`test_df6_jarvis_discovery.py`, `test_lim2_recovery.py`:
**310 passed, 69 subtests passed** for that set; the two new files together hold
19 tests (13 + 6). The full suite below is the authoritative run.
`mypy src/novacontrol/desktop/controller.py`: clean.

## 6. Stable full regression

`NOVACONTROL_DISABLE_OLLAMA=1 python -m pytest -q` on the stable tree:
**7,015 passed, 1 skipped, 0 failed, 4,761 subtests passed**, exit **0**, 3,246.96 s
(0:54:06), Python 3.13.0 / pytest 9.1.1.

- HEAD `f62b8e2`; 129 uncommitted entries at start (the other session's
  `explore/*` work included), 130 at end after this campaign's evidence files.
- Served `ui_version` before `8e753ee0cb5c`, after `8e753ee0cb5c` — unchanged.
- Window 2026-12-07T15:25:46Z → 16:20:01Z; `--collect-only` succeeded (7,015
  collected) immediately before the run, which is what made the baseline usable
  while the other session was still writing.
- Log, exit code and metadata:
  `docs/evidence/group1_operator_closure/regression/pytest_stable_2026-12-07.*`.

The 2026-12-06 run (6,951 passed, `ui_version` changed mid-run) remains as
history and is superseded by this stable run.

## 7. Acceptance matrix

| Row | Before | After | Basis |
| --- | --- | --- | --- |
| 29 #5 Focus/target verification | PARTIAL | **PASS** | binding + live success and refusals |
| 29 #12 Development/system workflows | PARTIAL | **PASS** | two-stage file effects + live chain |
| 29 #16 Second display | BLOCKED | BLOCKED | no second physical display |
| 29 #20 Isolated recovery | PARTIAL | PARTIAL | limitation accepted by the operator |
| 29 #29 Overall acceptance 1–15 | PARTIAL | PARTIAL | derived: #16 and #20 remain |

Totals: **87 PASS / 2 PARTIAL / 1 BLOCKED / 0 FAIL of 90** (was 85/4/1).

## 8. Remaining environmental limitations

- **#16** requires a physical second display; not claimed.
- **#20** Windows Home has no Sandbox/vmconnect; TermService is stopped and
  `fDenyTSConnections=1`; the operator accepted the limitation, so the row is
  unchanged rather than reopened.
- **#29** is derived and follows the two rows above.

## 9. Cleanup and state

- 8003 service (PID 20628) untouched; port 8000 untouched.
- Campaign server on 8004 used only for the live runs; stopped at the end.
- Probe objectives still 0; no Startup wrapper, no `NCWakeTest` task.
- No commit/reset/stash/push; nothing under `novamarket/` or the other
  session's `explore/` files was modified.

## 10. Verdict

All software-actionable Group 1 defects are resolved: **#5 and #12 pass**, with
live evidence and automated coverage. Group 1 is **NOT fully closed** as an
environmental acceptance: #16 stays blocked on hardware and #20 stays an accepted
limitation, so #29 (derived) stays PARTIAL. Final counts **87/2/1 of 90**.
