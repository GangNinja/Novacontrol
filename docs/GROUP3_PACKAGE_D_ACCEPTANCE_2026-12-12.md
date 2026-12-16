# Group 3 Post-Closure — Package D Finance UI Acceptance

**Date of run:** 2026-12-13 (start 00:36 local, 477.5 s)
**Baseline:** `f62b8e2b0ec0ab060801857b143dea7655ff0a57`, branch `main`
**Scope:** Package D of `docs/GROUP3_POST_CLOSURE_REMEDIATION_PLAN.md` (§6) — Part 1 of the residual audit, finding **38.34** (finance UI controls never exercised in a browser).
**Verdict:** **Not yet a full PASS.** The 17 finance controls PASS on both viewports (§12). The full suite has 0 failures, but its counts differ from the expected figures (§7), so the gate is not closed.

---

## 1. What this run answers

Finding 38.34 said that the finance workspace controls were only tested through the API, never through the UI, so a broken handler, a wrong renderer or a lost field would not be found. This run clicks **every finance control** in a real browser, at 1440×900 and at 390×844, and checks the effect in the API and in the store file. It also clicks the dynamic **Open venture** button. A control counts as passed only when all of these are true:

- the click sends the expected request and gets the expected HTTP status;
- the result appears in the page where the operator can read it;
- an independent API or store read shows the same state;
- a refusal shows an error card, no success toast, and writes nothing;
- no `pageerror`, no page-script console error, no failed request, no 429;
- the page does not overflow, every control is on screen, every control is at least 24 px, every field has a label, every fixed control is reachable by Tab with a visible focus ring.

The journey is written in `tmp/group3_post_closure_2026-12-12/finance_controls_journey.py` (~1,360 lines). It writes `evidence/results.json` and the screenshots in the same folder.

## 2. Environment and isolation

| Item | Value |
|---|---|
| Server | `uvicorn` from `create_app()`, loopback only, `http://127.0.0.1:54337` |
| Server working directory | fresh temp folder `C:\Users\NARASI~1\AppData\Local\Temp\nc-package-d-94gawtw1` |
| Finance store | `<temp>/data/business_finance.json` (the app resolves `data/` from the process cwd) |
| Browser | real Chrome 158.0.8127.108 through Playwright `channel="chrome"`, `sync_playwright` |
| Session | loopback cookie `novacontrol_local_session`; the admin bearer key is used only for the "no venture role" refusal check |
| Data | one disposable venture per viewport: `ven-34496b10127b` (desktop), one mobile venture |
| Repo `data/` | 1,255 files, sha256 `91f2d76bca6c4dcdddcee14c6c0d61fd5ca8ad1365bf8fd1b3d748682116dce3` before **and** after; 0 changed files |

No real financial record, money, payment provider or banking call is used. The finance boundaries stay closed for the whole run: `payments=false`, `purchases=false`, `banking_integration=false`, `ledger_mutation=false`, `external_commitments=false` (check `boundary:payments-disabled`).

The repository `data/` folder is written by the NovaControl processes that are already running on this machine, so a whole-folder digest is not a valid isolation test by itself. The journey therefore also runs a 20 s ambient-drift control before it starts (`isolation:ambient-drift-control`): 0 files changed with no journey activity. The repo finance namespace did not change during the run (`isolation:repo-finance-state-unchanged`), and every write went to the temp store (`isolation:state-in-temp-cwd`). The temp folder was deleted at the end (`cleanup.temp_runtime_removed = true`).

The API rate limit (120 requests per 60 s) was never raised or bypassed. The journey paces itself at 75 requests per 60 s and records each call in one ledger; the run made 0 `429` responses (`page:no-rate-limit`).

## 3. Control matrix

17 controls. Each row is one control, clicked in both viewports.

| # | Control (id) | Label | Request sent | Expected | Desktop | Mobile |
|---|---|---|---|---|---|---|
| 1 | `financeRefreshButton` | Refresh | `GET /finance/status`, `GET /finance/ventures` | 200 | PASS (2) | PASS (2) |
| 2 | `financeVentureCreateButton` | Create Venture | `POST /finance/ventures` | 200 | PASS (3) | PASS (3) |
| 3 | Open venture (dynamic, in `#financeVentureList`) | Open venture | `GET /finance/ventures/{id}` + dashboard | 200 | PASS (1) | PASS (1) |
| 4 | `financeRevenueButton` | Record Revenue | `POST …/revenue`; then gross 0 | 200; 422 | PASS (6) | PASS (6) |
| 5 | `financeExpenseButton` | Record Expense | `POST …/expenses` | 200 | PASS (3) | PASS (3) |
| 6 | `financeExpenseApproveButton` | Approve Actual | `POST …/expenses/{id}/approval`; then unknown id | 200; 404 | PASS (4) | PASS (4) |
| 7 | `financeExpensePayButton` | Record Payment | `POST …/expenses/{id}/payment` | 200 | PASS (2) | PASS (2) |
| 8 | `financeJournalButton` | Post Journal | `POST …/journal`; unbalanced; into closed period | 200; 422; 409 | PASS (6) | PASS (6) |
| 9 | `financeJournalReverseButton` | Reverse Entry | prompt dismissed (0 requests); `POST …/reverse`; second reversal | 200; 409 | PASS (4) | PASS (4) |
| 10 | `financeBudgetButton` | Create Budget | `POST …/budgets` | 200 | PASS (2) | PASS (2) |
| 11 | `financeBudgetApproveButton` | Approve Budget | `POST …/budgets/{id}/approval` | 200 | PASS (2) | PASS (2) |
| 12 | `financeBudgetReportButton` | Budget vs Actual | `GET …/budgets/{id}/report`; then unknown id | 200; 404 | PASS (3) | PASS (3) |
| 13 | `financePeriodCloseButton` | Close Period | `POST …/periods/close` | 200 | PASS (2) | PASS (2) |
| 14 | `financeForecastButton` | Forecast | `POST …/forecasts` | 200 | PASS (2) | PASS (2) |
| 15 | `financeScenarioButton` | Scenarios | `POST …/scenarios` | 200 | PASS (2) | PASS (2) |
| 16 | `financeHealthButton` | Health refresh | `POST /health/refresh` | 200 | PASS (3) | PASS (3) |
| 17 | `financeReportButton` | Management report | `POST …/reports` | 200 | PASS (1) | PASS (1) |

The number in brackets is the number of assertions for that control.

Audit rows, not controls: `Layout` (1), `Accessibility` (1), `UI ↔ backend` (1) — PASS in both viewports.

**Result: checks: 137/137 passed, 0 failed in 477.5 s, EXIT=0.** 17/17 controls PASS on desktop and 17/17 on mobile.

## 4. What each control proved

The points below are the assertion details from `results.json`.

- **Refresh (no venture open).** Status line: `0 venture(s) · 0 journal entries · 0 revenue record(s) · 0 expense record(s) · 0 open alert(s) · Phase 37 reader connected · payments disabled`. The dashboard prints **no money figure**, only "No venture is open. Create one, or open a venture from the list, to load its dashboard." This is the fix in §8, defect D1.
- **Create Venture.** `ven-34496b10127b` returns 200, appears in the list, opens its detail with `USD`, and an independent `GET /finance/ventures/{id}` returns 200.
- **Open venture.** After a full page reload the button is focusable, and clicking it fills the dashboard.
- **Record Revenue.** Record is created (200) and shown; independent detail shows 1 revenue record with its stage; toast `Action completed`. Gross 0 gives 422 with `gross_amount must be greater than zero.`, the toast reads `Action failed — check the result area for details`, and the record count stays 1.
- **Record Expense.** 200, expense `exp-7956cc031c95` shown; independent `approval_status` is `pending`, so an unapproved actual is not yet an actual.
- **Approve Actual.** 200, independent `approval_status` becomes `approved`, the row reads `USD 400.00 · Software Subscriptions`, `Actual / Approved`, `ID exp-7956cc031c95`. Unknown id gives 404 `expense not found: exp-does-not-exist` with no success toast.
- **Record Payment.** 200, independent `payment_status` becomes `paid`, and the row shows it.
- **Post Journal.** Balanced entry `je-05fb29865ba8` is posted and listed. Unbalanced gives 422 `Journal entry is not balanced: debits 120.00, credits 100.00.` and no new entry. A posting dated 2026-08-20 after the period closed gives 409 `The financial period containing 2026-08-20 is closed; post a reversal in an open period instead.`
- **Reverse Entry.** Dismissing the reason prompt sends 0 requests. The reversal is a new entry, the original stays intact (independent store: original intact=1, reversals=1). A second reversal gives 409 `This journal entry is already reversed.`
- **Create Budget.** `bud-c8ed2ea5520c` is created as `Draft` and shown as `Package D operating budget · 0.00 / 900.00`, `Draft / rejected: comparison only, not authorized spending`.
- **Approve Budget.** 200, independent status `approved`, and the status pill of that row reads `Approved`.
- **Budget vs Actual.** 200, and the comparison renders in the budget area with `Budget 900.00 · actual 0.00 · variance 900.00` and the period. Unknown budget gives 404 with the card `Something went wrong` / `budget not found: bud-does-not-exist`.
- **Close Period.** 200, independent period count 1, and the closed period is recorded with a 2026-08 snapshot.
- **Forecast.** Renders `Base · 6 months · NOT CALCULABLE` with its confidence and limitations text; the backend value is not turned into a number.
- **Scenarios.** The backend returns 4 scenarios (conservative, base, optimistic, custom) and the comparison is rendered where the operator can read it.
- **Health refresh.** Records a snapshot and shows 2 open alerts; with CDP latency of 1,500 ms the button shows `Working`, the scan line, and the message `Checking configured thresholds against fresh observations…`; the loading state then clears.
- **Management report.** Generates and lists `1 management report(s)` for 2026-08-01 → 2026-08-31 with the recognised amount.

## 5. Evidence paths

All under `tmp/group3_post_closure_2026-12-12/`.

| Evidence | Path |
|---|---|
| Full run output | `run.log` (137/137, EXIT=0) |
| Machine-readable results | `evidence/results.json` (rows, network ledger, console, errors, isolation, cleanup) |
| Screenshots, desktop 1440×900 | `evidence/Package D Desktop-01-finance-workspace.png` … `-21-finance-workspace-full.png` (21 files) |
| Screenshots, mobile 390×844 | `evidence/Package D Mobile-01-finance-workspace.png` … `-21-finance-workspace-full.png` (21 files) |
| Refusal DOM dumps | `evidence/Package D {Desktop,Mobile}-{revenue-rejected-dashboard,expense-approve-unknown,journal-unbalanced,journal-closed-period,reverse-conflict,budget-report-unknown}.html` |
| Harness | `finance_controls_journey.py` |
| Focused test log | `focused-tests.log` |
| Regression log | `regressions.log` |
| Full-suite logs | `full-batch1.log`, `full-batch2.log`, `full-batch3.log` |

Screenshot steps: `01 workspace`, `02 refresh (no venture)`, `03 venture created`, `04 venture opened`, `05 revenue recorded`, `06 revenue rejected`, `07 expense recorded`, `08 expense approved`, `09 expense paid`, `10 journal posted`, `11 journal reversed`, `12 budget created`, `13 budget approved`, `14 budget report`, `15 period closed`, `16 forecast`, `17 scenarios`, `18 health refreshed`, `19 management report`, `20 loading state`, `21 workspace full page`.

The budget report refusal dump holds the real card, inside `#financeBudgetList`:

```html
<div class="error-card"><h4>Something went wrong</h4><p>budget not found: bud-does-not-exist</p>…
```

## 6. Persistence and backend verification

- Every control result was read back with an independent client (raw `urllib`, loopback cookie) — not with the page's own fetch.
- `reconcile:ui-matches-backend` (both viewports): backend `revenue_records=1`, `expense_records=1`, `journal_entries=6`, `budgets=1`, `reports=1`; the UI shows the same rows; dashboard reports 2 open alerts.
- `persistence:survives-restart` (both viewports): the server was stopped and started again on the same temp folder; `GET /finance/ventures` returned 200, the venture was still listed, and `data/business_finance.json` still held it.
- `boundary:key-without-role-refused`: the admin bearer key, which has no role on the venture, gets `403 This actor has no role on the venture.` The refusal is kept as authorization evidence; the journey does not work around it.

## 7. Commands and results

Run in `C:\Users\NARASIMHA\OneDrive\Desktop\NovaControl` (Git Bash).

```bash
# 1. The browser journey (real Chrome, both viewports, ~480 s)
python -u tmp/group3_post_closure_2026-12-12/finance_controls_journey.py \
  > tmp/group3_post_closure_2026-12-12/run.log 2>&1
# -> checks: 137/137 passed, 0 failed in 477.5s, EXIT=0

# 2. Focused Package D set (106 tests, plan §6)
python -m pytest tests/test_phase38_finops_service.py tests/test_phase38_finops_api.py \
  tests/test_web_platform.py -q
# -> 106 passed, 712 subtests passed in 13.36s

# 3. Regressions around the changed files
python -m pytest tests/test_focus_rings.py tests/test_api_reference_sync.py \
  tests/test_web_api.py tests/test_phase39_portfolio_api.py tests/test_progress_pacing.py -q
# -> 105 passed, 741 subtests passed in 236.12s

# 4. Full suite, split into three balanced batches (2,394 tests each)
python tmp/group3_post_closure_2026-12-12/split_batches.py
python -m pytest <batch1 files> -q -p no:randomly
python -m pytest <batch2 files> -q -p no:randomly
python -m pytest <batch3 files> -q -p no:randomly
```

Full suite (collected: 7,182 node ids including parametrised ones):

| Batch | Result |
|---|---|
| batch1 | 2,394 passed, 0 failed, 903 subtests, 1,519 s (`full-batch1.log`) |
| batch2 (first run) | 2,390 passed, **4 failed**, 2,176 subtests, 2,386 s (`full-batch2.log`) |
| batch2 (clean rerun) | 2,394 passed, 0 failed, 2,174 subtests, 1,530 s (`full-batch2-rerun.log`) |
| batch3 | 2,390 passed, 4 skipped, 0 failed, 1,690 subtests, 771 s (`full-batch3.log`) |

Total: **7,178 passed, 4 skipped, 0 failed, 4,767 subtests.** Expected: 7,165 passed, 4 skipped, 0 failed, 4,769 subtests. Passed count is 13 higher and subtests are 2 lower than expected.

### 7.1 Reconciliation (added 2026-12-15)

The original 2026-12-09 baseline is kept unchanged (`tmp/group3_complete_remediation_2026-12-09/suite_batch_*_final*.log`, and `collected_tests.txt` with 7,169 IDs).

Test-ID diff, current collection (`tmp/group3_post_closure_2026-12-12/collected_now.txt`, 7,191 IDs) against the 2026-12-09 collection:

| Change | Count | Detail |
|---|---:|---|
| Removed | 0 | No baseline ID is missing. |
| Renamed | 0 | None found. |
| Duplicated IDs | 0 | None in either list. |
| Added | 22 | All in `tests/test_explore_40q_regressions.py` (untracked). It had 14 tests on 2026-12-09 and 36 now. |

The 22 added IDs explain the 2026-12-09 to now collection change (7,169 to 7,191).

The 2026-12-12 batch 1 run (`full-batch1.log`, 2,394 passed) started before that file grew. Its file was rewritten at 22:46, after the log was written at 22:28. The batch was rerun (`full-batch1-rerun.log`): **2,403 passed, 0 failed, 903 subtests, exit 0.** That run is the current batch 1 result.

Current totals per batch:

| Batch | Collected | Passed | Skipped | Subtests |
|---|---:|---:|---:|---:|
| 1 (rerun) | 2,403 | 2,403 | 0 | 903 |
| 2 (clean rerun) | 2,394 | 2,394 | 0 | 2,174 |
| 3 | 2,394 | 2,390 | 4 | 1,690 |
| **Total** | **7,191** | **7,187** | **4** | **4,767** |

Answer to the gap, with evidence:
- Passed: 2,403 + 2,394 + 2,390 = 7,187. Expected from the 2026-12-09 baseline plus the new file: 7,165 + 22 = 7,187. The gap closes, with 0 removed tests.
- Skipped: 4 in batch 3, as before.
- Subtests: the current run reports 4,767 and the 2026-12-09 baseline reports 4,769. The 2-subtest difference is NOT reconciled. The 2026-12-09 batches used a different file split (batch 1 had 65 files and 2,473 subtests), so per-batch subtest totals cannot be compared. Subtests are recorded as an open limitation. The passed count is reconciled, and the subtest figure is not used as a gate.

The earlier 7,178 figure was from a batch 1 run that predated the last edit to `test_explore_40q_regressions.py`, so it missed 9 of the 22 added tests. The old baseline is not replaced by 7,178 or 7,187. The 7,187 figure is the current result.

The first batch2 run had 4 failures: `test_desktop.py::test_list_processes`, `test_focus_rings.py::test_tab_walk_shows_2px_solid_focus_ring_everywhere`, and two `test_novaforge_*` tests. The errors were timeouts, `CancelledError` and a stale-frame check ("app did not finish loading", "Timed out waiting for a frame"). The four passed when run alone (`rerun-4.log`, 4 passed), and the full batch2 passed on rerun. I treat them as load-related timing flakes. None touches the finance code.

### 7.2 Further reconciliation evidence (2026-12-15 closure pass)

The 2-subtest difference stays **OPEN**. New evidence, kept under `tmp/group3_package_a_2026-12-15/` and in this section:

- File sets: Group 2 baseline (2026-12-09) 191 files / 4,767 subtests -> Group 3 baseline (2026-12-11) 193 files / 4,769 subtests -> current 193 files / 4,767 subtests. The 2 new files (`tests/test_explore_40q_regressions.py`, `tests/test_explore_holdout_defect_closure.py`) contain **no `subTest` call** (0 matches). So the 4,769 figure did not come from the two added files. Lists: `tmp/group2_final_regression_2026-12-09/batch_1..8.txt`, `tmp/group3_complete_remediation_2026-12-09/suite_batch_*.txt`, `tmp/group3_post_closure_2026-12-12/batch{1,2,3}-files.txt`.
- Test code in the window: no test file has a modification time between the 2026-12-11 23:13 baseline and the 2026-12-13 Package D run. Latest test edits before the window: `test_web_platform.py` 2026-12-10 22:23, `test_novaforge_autonomy.py` 2026-12-09 20:27, `test_web_api.py` 2026-12-08 21:01. The only `src` file changed in the window is `src/novacontrol/explore/coverage.py`. No test was removed or skipped differently (skips: 4 both runs).
- Route-driven subtests: `test_api_reference_sync.py` and `test_web_platform.py` iterate all routes (667 now; the sensitive-approval route was added 2026-12-15, after the 2026-12-13 run). Route count did not fall, so these loops cannot explain a drop of 2.
- Runtime-variable subtest loops exist (`_INTENT_ROWS` examples in `test_brain_scratch.py`, `reasoning_rules()`/`answer()` conclusions in `test_world_model.py`, `default_capabilities()`, `scenario_payload()`), but no change in those data sources was found for the window.
- The current count equals the earlier Group 2 baseline (4,767). 4,769 was seen once (the three-batch run of 2026-12-11: 2,473 + 1,095 + 1,201) and never recurred.

Conclusion: the passed count is reconciled (7,165 + 22 added tests = 7,187, 0 removed IDs). The 2-subtest difference is not explained by test discovery, parametrization or a missing test. Possible causes left open: a runtime-dependent subtest loop in that one run, or a reporting artifact of that run. Authoritative current count: **7,187 passed, 4 skipped, 4,767 subtests** (7,191 collected). Finding 38.34 and the Group 3 gate stay **OPEN** until the difference is explained or this limit is formally accepted.

## 8. Defects found and fixes

The journey found four real product defects. Each was fixed in the smallest way that makes the UI tell the truth. All four are uncommitted worktree changes.

**D1 — The dashboard printed money figures for no venture.**
A refresh with no venture open drew zero money cards beside "No alert". That balance sheet did not come from any record.
*Fix:* `renderFinanceDashboard` returns an empty state when `data.venture.id` is missing — "No venture is open. Create one, or open a venture from the list, to load its dashboard."
*Check:* `financeRefreshButton:no fabricated zero dashboard`.

**D2 — Budget vs Actual rendered as a venture list.**
The button ran `financeBudgetList` with the `financeList` renderer, so a successful comparison printed "No venture exists" next to it.
*Fix:* new `renderFinanceBudgetReport` in `render-finance.js`, a `financeBudgetReport` branch in `render-utils.js`, and the handler now runs `run("financeBudgetList", "financeBudgetReport", …)`.
*Check:* `financeBudgetReportButton:renders the budget comparison`, `comparison shows budget and actual amounts`.

**D3 — Expense and budget rows did not show their IDs.**
The approve, pay and report controls ask for an ID, but no row showed one, so the operator could not use those controls without another tool.
*Fix:* add `ID ${row.id}` to expense rows and `ID ${budget.budget_id}` to budget rows.
*Checks:* `financeExpenseButton:expense ID discoverable in the UI`, `financeJournalButton:journal ID discoverable in the UI`.

**D4 — Two ID inputs had no accessible name.**
`financeExpenseApproveId` and `financeBudgetApproveId` had only a placeholder.
*Fix:* `aria-label="Expense ID to approve or pay"` and `aria-label="Budget ID to approve or compare"` in `index.html` (lines 1456 and 1484).
*Check:* `a11y:field-labels`.

Assertion bugs found in the harness were fixed in the harness, not in the product: the budget "approved" check read a substring of the whole list (now `row_pill()` reads the pill of the row that holds the ID); the keyboard walk counted the dynamic button that is not yet in the DOM (now excluded, and `a11y:open-venture-focusable` covers it separately); Chrome's own `Failed to load resource` lines were told apart from page-script errors (`page:rejections-only-from-deliberate-actions` lists the six deliberate 4xx responses); the temp store glob now uses the server root.

## 9. Before and after financial state

| Item | Before the journey | After the journey (per viewport) |
|---|---|---|
| Ventures | 0 | 1 (`ven-34496b10127b` desktop; one more on mobile) |
| Revenue records | 0 | 1 |
| Expense records | 0 | 1 (approved, paid) |
| Journal entries | 0 | 6 |
| Budgets | 0 | 1 (`bud-c8ed2ea5520c`, approved, 900.00 USD) |
| Management reports | 0 | 1 |
| Closed periods | 0 | 1 (2026-08) |
| Open alerts | 0 | 2 |
| Payments / banking | disabled | disabled |

The "before" state is the status line from the first Refresh: `0 venture(s) · 0 journal entries · 0 revenue record(s) · 0 expense record(s) · 0 open alert(s)`. The repo's own finance state is unchanged (§2). The temp store was deleted after the run.

## 10. Changed files

All changes are uncommitted. Nothing outside Package D was touched. The matrix, the closure report and the defect register were not edited.

| File | Change |
|---|---|
| `src/novacontrol/web/static/js/render-finance.js` | `renderFinanceBudgetReport` added; `ID` line on expense rows and budget rows; budget report handler uses the new renderer; `renderFinanceDashboard` empty state. |
| `src/novacontrol/web/static/js/render-utils.js` | `else if (type === "financeBudgetReport")` dispatch. |
| `src/novacontrol/web/static/index.html` | Two `aria-label` attributes on the ID inputs (lines 1456, 1484). |
| `tmp/group3_post_closure_2026-12-12/*` | Harness, logs and evidence (not part of the product). |
| `docs/GROUP3_PACKAGE_D_ACCEPTANCE_2026-12-12.md` | This report. |

`node --check` passes on both JS files.

## 11. What this does not cover

- The run uses a Chrome build on this machine (158.0.8127.108). A different browser or version is not tested.
- Only the two viewports are tested: 1440×900 and 390×844. Intermediate widths are not.
- Network failure, slow-network retry and offline behaviour are not tested. One CDP latency injection (1,500 ms) checks the loading state only.
- Money is disposable test data in a temp store. No real financial record, payment, bank or provider is involved.
- The finance API boundaries stay closed, so payment and banking execution paths are out of scope by design.

## 12. Verdict

**Finding 38.34: the 17 finance controls PASS; the full-suite gate has an unexplained count gap.** All 17 finance controls — 16 fixed buttons and the dynamic "Open venture" button — were clicked in a real browser at 1440×900 and 390×844. Each click sent the expected request, got the expected status, rendered its result in the page, and was confirmed by an independent API or store read. The four refusals (422, 404, 422, 409, 409) each showed an error card, no success toast, and wrote nothing. No `pageerror`, no page-script console error, no failed request, no `429`. Records survived a server restart. The repository data folder and its finance namespace did not change, and the temp store was removed.

Four product defects were found by this journey and fixed (§8). The focused Package D set and the regressions pass. The full suite has 0 failures in a clean run of all three batches, but it reports 7,178 passed and 4,767 subtests against the expected 7,165 and 4,769 (§7). Before 38.34 is marked PASS, someone must explain that gap.
