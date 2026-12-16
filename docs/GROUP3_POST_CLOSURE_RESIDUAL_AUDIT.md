# Group 3 — Post-Closure Residual Capability Audit

**Date:** 2026-12-11
**Scope:** Phases 35–38 only
**Mode:** Read-only audit and planning. No remediation was implemented.
**Baseline:** `f62b8e2b0ec0ab060801857b143dea7655ff0a57`, branch `main`
**Accepted verdict:** PASS WITH LIMITATIONS

## 1. Result of this audit

| Result | Count |
|---|---:|
| PASS | 103 |
| PARTIAL | 7 |
| BLOCKED | 1 |
| NOT TESTED | 0 |
| FAIL | 0 |
| NOT APPLICABLE | 1 |
| **Total** | **112** |

The audit found no new verified acceptance evidence. The matrix is therefore
unchanged. The seven PARTIAL rows remain PARTIAL, and live external Explore
remains BLOCKED. A provider-reachability probe is not acceptance evidence.

## 2. Immutable baseline

### 2.1 Repository state

| Item | Value |
|---|---|
| HEAD | `f62b8e2b0ec0ab060801857b143dea7655ff0a57` |
| Branch | `main` |
| Dirty entries | 189 (92 modified, 97 untracked) |
| Group 3 closure report | `docs/GROUP3_COMPLETE_REMEDIATION_AND_CLOSURE_2026-12-09.md` |
| Requirement matrix | `docs/GROUP3_REQUIREMENT_MATRIX_2026-12-09.md` |
| Defect register | `docs/GROUP3_DEFECT_REGISTER_2026-12-09.md` |
| Baseline capture | `tmp/group3_post_closure_audit/baseline_status.txt` |

The full dirty-file list is recorded in `baseline_status.txt`. It was captured
before this audit wrote anything. The worktree was not cleaned, reset, stashed,
reverted or checked out.

Baseline hashes recorded at capture time:

| File | SHA-256 |
|---|---|
| Closure report | `89668294eb6215235f083e7ed90837e1b4e666216fc07628f4231b1f08a87adb` |
| Requirement matrix | `624281cebf6b4cb6428b67754079cfaea105f9941ce1043d3781aad7d669f55a` |
| Defect register | `58a9c9042f25253780176d97ab58ac45bfd317bc30b740e3117d3e7375f8a96e` |
| Batch 1 log | `a9d82ad178dcbd70968198b5dc0fb50ca3d2b10f1d94fd930976c76abe50942c` |
| Batch 2 log | `8c4a6b67ed4d8bb6bdfb86a858d9ed8c1123657357add0852b24f285d5015934` |
| Batch 3 log | `78855733494bf9300cfb54bc623e208db842a88b77a1ce5c079b2854bfeb2703` |

### 2.2 Accepted full-suite baseline

The full suite ran after the last Group 3 code change, in three non-overlapping
batches over 193 test files.

| Batch | Files | Passed | Skipped | Failed | Subtests |
|---|---:|---:|---:|---:|---:|
| 1 | 65 | 1,908 | 0 | 0 | 2,473 |
| 2 | 65 | 2,829 | 4 | 0 | 1,095 |
| 3 | 63 | 2,428 | 0 | 0 | 1,201 |
| **Total** | **193** | **7,165** | **4** | **0** | **4,769** |

Collected total: 7,169 tests. The four skips are the optional PySide6 tests.
Batch 2 took 4:43:07; batches 1 and 3 took 10:54 and 21:38.

The earlier single-pass log stopped at 31% and is retained as
`full_suite_aborted_at_31pct_2026-12-10.log`. It is not baseline evidence.

### 2.3 Group 3 defects

The closure report records seven fixes: D-G3-1 through D-G3-7. The defect
register has six defect sections and its summary says **Closed 6**; D-G3-7
(long-evidence overflow) is folded into the D-G3-6 fix there. This is a
bookkeeping inconsistency, not an open defect: the register shows zero open
critical, high, medium or low defects. The closure report remains the authority
for the PASS rows; this audit does not reopen them.

### 2.4 Preservation state

Group 2 remains frozen at 52 PASS / 0 PARTIAL / 1 BLOCKED / 0 NOT TESTED / 0
FAIL. Phase 39 and NovaMarket were not modified by this audit. No commit, push,
deploy, migration, clean, reset, stash or revert was performed.

## 3. Overlap with existing uncommitted work

Remediation would touch files that already carry uncommitted work. Those files
must be edited additively. They must never be restored from HEAD.

| Area | Already dirty | Clean files a package may touch |
|---|---|---|
| Application/API | `application.py`, `api/app.py`, `api/models.py` | `api/route_consumers.py`, `docs/API.md` |
| Business | none | `business/service.py`, `business/models.py`, `business/analysis.py` |
| Product | none | `product/service.py`, `product/agent.py`, `product/quality.py`, `agents/developer.py` |
| Customer | none | `customer/service.py`, `customer/models.py` |
| Scheduler | none | `scheduler/scheduler.py`, `scheduler/models.py` |
| Finance UI | `finops/service.py` | `web/static/js/render-finance.js` |
| Explore | 9 modified `explore/*.py`, 5 untracked `explore/*.py` | `explore/README`-level docs |
| Tests | `test_phase35_business_opportunity.py`, `test_phase36_product_api.py`, `test_phase38_finops_service.py`, `test_web_platform.py` | `test_phase36_product_pipeline.py`, `test_phase37_customer_service.py`, `test_phase38_finops_api.py` |
| Tooling | `pyproject.toml` | none |

The 92 modified files include pre-existing Phase 27–34, DF6, Explore and Extra
work. None of it belongs to this audit. A package must touch only its named
files and add new tests; it must not reformat or revert a neighbour.

Group 3's own code changes were limited to `web/static/app.js`,
`web/static/js/render-product.js`, `web/static/styles.css`, three test files and
the Group 3 documentation. None of the seven residual rows requires changing
those visual fixes. The residual packages overlap the dirty set mainly through
`application.py`, `api/app.py`, `api/models.py`, `explore/*` and
`pyproject.toml`.

## 4. The seven PARTIAL requirements

Each subsection states the existing implementation, the exact missing
capability, dependencies, boundaries, a reproducible acceptance test, the
evidence a PASS would need, and whether the work is safe without live external
services.

### 4.1 Requirement 35.22 — autonomous problem/solution synthesis

**Accepted status:** PARTIAL.

**Existing implementation.** `BusinessOpportunityService.scan_signals()`
(`src/novacontrol/business/service.py`) asks Explore for source-backed signals
and returns candidates whose `customer_problem` and `proposed_solution` are
deliberately empty. The note says a candidate is not an opportunity. Creating an
opportunity requires a brief and a source reference; an unsourced idea is
refused. `EvidenceQuality.SYNTHESIS` exists as a quality label with weight
`0.25`, but no code produces synthesis evidence. `analysis.py` generates
experiment hypotheses, not opportunity problems or solutions.

**Exact missing capability.** There is no autonomous pipeline that reads source
text, extracts a problem and a solution that the source actually states, and
creates a citation-bound draft opportunity without an operator-written brief.
There is also no refusal test for sources that do not state a problem or
solution.

**Dependencies and environment.** Source documents, either from a live Explore
run (package E) or an injected document set. An optional local/cloud model can
help extraction, but a deterministic extraction path is possible. No external
action is required.

**Security and authorization boundaries.** The design must stay anti-
fabrication: every extracted claim needs a source URL, a quote or span, a
retrieval timestamp, and a confidence label. A synthesis draft must never
become `VALIDATED` without recorded evidence. It must not create an opportunity
from a search title alone. Model use must respect the privacy policy.

**Reproducible acceptance test.** Feed three source documents, one of which
explicitly states a customer problem and a proposed solution. Assert that the
draft contains the quote, URL and timestamp; that the other two sources cannot
supply the claim; and that a second run with no explicit statement returns a
refusal and creates no opportunity. Run in
`tests/test_phase35_business_opportunity.py`.

**Expected PASS evidence.** A committed test log plus a JSON draft showing the
exact source spans and citations, and a refusal record for the unsupported set.

**Safe without live external services?** Yes, with injected source documents.
Autonomous live discovery additionally needs package E.

**Audit verdict.** Remains PARTIAL. The current code intentionally stops at
sourced candidates; that is honest, but it is not synthesis.

### 4.2 Requirement 36.11 — real code generation by default agents

**Accepted status:** PARTIAL.

**Existing implementation.** `ProductService._execute_task()` uses an injected
`task_executor` first, then the agent registry. The application wires the
registry but no task executor (`application.py::_build_product_pipeline`).
`build_default_agents()` registers `SpecializedAgent` objects whose
`handle_task()` returns a text sentence only: no files, no `verified` metadata.
A generated-file path exists (`_write_task_files`, isolated workspace), and the
API can record an external executor result with files.

A separate `DeveloperAgent` exists for self-improvement. It can propose and
apply `CodeChange` records through `SelfImprovementEngine`, with an approval
gateway, but it is rooted at the repository (`Path.cwd()`), not at a product
workspace, and it is not wired to product tasks.

**Exact missing capability.** A real model-backed coding executor that receives
a product task, writes source files inside that product's isolated workspace,
runs the product's tests, and returns `TaskOutcome(verified=True, files=...,
evidence=...)`. The default advisory agents cannot do this, and no model-backed
executor is configured in production.

**Dependencies and environment.** An authorized local (Ollama) or cloud model
with enough context and token budget; the existing workspace and test runner;
operator approval for model calls. No paid provider is required if a local model
is used.

**Security and authorization boundaries.** Writes must stay inside the product
workspace (`ProductWorkspace.write` already refuses traversal, overwrite and
secret-shaped content). The executor must not reuse the repository-rooted
`DeveloperAgent` unchanged. Model output is untrusted input. Every task must
remain `NEEDS_REVIEW` unless the test evidence is recorded. No external deploy
or commit.

**Reproducible acceptance test.** Create a product with one coding task and a
real executor. Run the task. Assert a generated file exists in
`workspace_path`, its test command passes, the task is `completed`, and no file
appears outside the workspace. Repeat with no model and assert the task becomes
`NEEDS_REVIEW`, not `completed`. Add tests in
`tests/test_phase36_product_pipeline.py` and `tests/test_phase36_product_api.py`.

**Expected PASS evidence.** A real model call record (provider, model, tokens,
timestamp), the generated file hash, the passing test output, and a workspace
scan showing no escape.

**Safe without live external services?** No. A deterministic executor proves the
seam, which is already proven. PASS needs a real model-generated file and a real
test outcome.

**Audit verdict.** Remains PARTIAL.

### 4.3 Requirement 36.13 — environment and dependency management

**Accepted status:** PARTIAL.

**Existing implementation.** `_build_environment()` stores `language`,
`dependencies`, `build_command`, `test_command`, `run_command`, `services` and
`configuration`. `validate_environment()` calls an injected probe. The
production probe (`application.py::_probe_product_environment`) checks only that
the workspace directory exists and that the Python/Node runtime exists. It
explicitly states that dependencies and the build are validated separately. No
install, virtual-environment creation, lockfile or allowlist exists.

**Exact missing capability.** Installing declared dependencies into an isolated
per-product environment, recording the exact commands and output, verifying the
import/build, and refusing unapproved packages and global changes.

**Dependencies and environment.** Network access to a package index, `pip` or
`npm`, disk space, and an operator-approved allowlist. A local wheelhouse could
support an offline test but would not prove live installation.

**Security and authorization boundaries.** Dependency installation executes
third-party code and changes the machine. It must run in a disposable
workspace-local environment, never globally, with pinned versions, an allowlist,
a timeout and redacted logs. It must not inherit the project's credentials or
install a package with arbitrary install scripts without approval.

**Reproducible acceptance test.** Create a product that declares one safe
package. Install it into the workspace environment. Assert the import works
inside that environment, the global interpreter is unchanged, and an unlisted
package is refused. Record the install log.

**Expected PASS evidence.** Install command, resolved versions, hash/lockfile,
import output, and a before/after global-environment check.

**Safe without live external services?** No for live installation. A local
wheelhouse can prove the mechanics, but not the external dependency path.

**Audit verdict.** Remains PARTIAL.

### 4.4 Requirement 36.15 — security, static, dependency and performance execution

**Accepted status:** PARTIAL.

**Existing implementation.** `product/quality.py` defines six required gates and
validates recorded test results. `run_quality_checks()` calls the configured
test runner for each gate. The production runner
(`application.py::_run_product_tests`) accepts only `python -m pytest`; for
`security`, `dependency`, `secret_scan`, `static_analysis`, `type_check`,
`lint` and `performance` it records `not_run` with an explicit message. Real
results can be recorded through `POST /product/projects/{id}/tests`.

`ruff 0.16.5` and `mypy` are installed. `bandit`, `pip-audit` and `radon` are
not installed. `node` 24 is available.

**Exact missing capability.** Built-in execution adapters that run the
non-pytest tools, parse their real output into gate results, and mark a gate
failed or passed from that output. Tool detection must report a missing tool
honestly instead of inventing a result.

**Dependencies and environment.** Installed tools. `ruff` and `mypy` are already
available; `bandit`, `pip-audit` and `radon` need installation or an operator
configuration. `pip-audit` needs a vulnerability database.

**Security and authorization boundaries.** The adapter must not accept arbitrary
shell commands. It may run only declared tools with constrained arguments inside
the product workspace. Output must be redacted and bounded. A missing tool is
`not_run`, never `passed`.

**Reproducible acceptance test.** Plant a lint/type error in a product
workspace. Run the `static_analysis` gate. Assert the real tool output is
recorded and the gate fails. Fix it and assert the gate passes. Run the
`security` gate with a known bad pattern and assert a real finding. Verify that
no pytest count is relabelled as a security result.

**Expected PASS evidence.** Raw tool command, exit code, parsed counts, recorded
result id, and the gate transition from failed to passed.

**Safe without live external services?** Mostly yes for `ruff`/`mypy`; dependency
audit needs a database and possibly network.

**Audit verdict.** Remains PARTIAL.

### 4.5 Requirement 36.22 — scheduler or autonomous skills loop

**Accepted status:** PARTIAL.

**Existing implementation.** `scheduler/scheduler.py` provides an in-memory
one-shot scheduler with `schedule_once`, `due_tasks`, `run_due` and JSON
persistence. The application constructs it and persists it, and reports the task
count in `/status`. It is not used to schedule product or skill work; the only
`schedule_once` call is a CLI demo.

The application does have background tickers: the automation ticker (default
15 s, enabled by default), the operations ticker, and the self-management
ticker. The automation ticker runs stored `AutomationEngine` automations, not
product tasks. Product development is operator-triggered through
`POST /product/projects/{id}/development/start`,
`POST /product/projects/{id}/tasks/run-ready` and
`POST /product/projects/{id}/tasks/{task_id}/run`.

**Exact missing capability.** An opt-in autonomous loop that selects ready
product tasks or skills, runs them under budgets and approvals, records events
and audit, and can be paused or stopped. No such loop or schedule surface
exists.

**Dependencies and environment.** None external. The existing scheduler,
automation ticker pattern, event bus and audit trail can be reused.

**Security and authorization boundaries.** Autonomy must be opt-in and bounded:
maximum tasks per tick, maximum attempts, a stop switch, no external actions,
and approval parking for sensitive tasks. A scheduler must never bypass an
approval gate.

**Reproducible acceptance test.** Start a disposable application with the
product scheduler enabled at a short interval. Create ready tasks and do not
call the run endpoints. Assert the tasks run, events and audit records exist,
and disabling the scheduler stops further runs. Add a sensitive task and assert
it parks for approval instead of running.

**Expected PASS evidence.** Scheduler tick log, task transitions without a
manual API call, audit records, and a clean stop.

**Safe without live external services?** Yes.

**Audit verdict.** Remains PARTIAL.

### 4.6 Requirement 37.10 — customer communication, consent and approval

**Accepted status:** PARTIAL.

**Existing implementation.** The customer service enforces consent, named
approval, a narrow daily policy, audit and event records. `send_communication`
re-reads consent, checks the daily limit, and calls the injected `Sender`
callable. With no sender it sets `not_configured` and sends nothing. With a
sender it marks `sent` only when the response is `{sent: true}`. The UI reports
`not configured (sends stay blocked)`.

No SMTP, SMS or provider adapter exists in `src`. No sender setting or
environment variable exists. The application builds `CustomerService` without a
sender.

**Exact missing capability.** A real outbound adapter (SMTP with TLS, or a
provider API) configured from environment or settings, with a message id,
timeout, failure classification, redaction and rate limits. Delivery must be
proven, not assumed from a callback.

**Dependencies and environment.** An SMTP server or provider credentials, a
consenting recipient, and network access. A local SMTP capture server can prove
the transport without external delivery.

**Security and authorization boundaries.** Consent and approval stay mandatory.
Credentials belong in environment variables, never in records or logs. No bulk
sending, no purchased lists, no sending after consent withdrawal. A live send
needs explicit operator approval and a named recipient.

**Reproducible acceptance test.** Start a local SMTP capture server. Configure
the sender to it. Approve a draft and send. Assert the captured message matches
the approved subject/body/recipient, the record is `sent` with a message id, and
an unapproved draft is refused. For external delivery, repeat once with
operator-supplied credentials and record the provider response.

**Expected PASS evidence.** Local capture transcript plus a real external
message id and timestamp. The local capture alone proves wiring, not external
deliverability.

**Safe without live external services?** The local capture is safe. External
delivery is not, without operator credentials and recipient approval.

**Audit verdict.** Remains PARTIAL.

### 4.7 Requirement 38.34 — full browser click-through of every finance control

**Accepted status:** PARTIAL.

**Existing implementation.** `render-finance.js` binds 16 controls plus the
dynamic "Open venture" button:

1. Refresh
2. Create venture
3. Record revenue
4. Record expense
5. Approve expense
6. Record payment
7. Post journal
8. Reverse journal
9. Close period
10. Create budget
11. Approve budget
12. Budget report
13. Forecast
14. Scenarios
15. Health refresh
16. Management report
17. Open venture (list)

The closure journey `tmp/group3_complete_remediation_2026-12-09/control_journey.py`
opened a venture and clicked **Health** only. The other controls were verified
by service/API tests, not by a browser click. The static panel test in
`tests/test_phase38_finops_api.py` only checks that the panel and renderer are
served.

**Exact missing capability.** One reproducible browser journey that clicks every
control against real disposable state and asserts the resulting UI state, with
no page errors. Controls that need an id (expense, journal, budget) must use the
ids returned by the preceding create call.

**Dependencies and environment.** Local FastAPI runtime on `127.0.0.1`, a
disposable seeded state, installed Chrome and Playwright. No external service.

**Security and authorization boundaries.** Synthetic data only. No payment,
bank, purchase or external commitment path exists. The journey must not enable
payments. It must not mutate the user's real data directory.

**Reproducible acceptance test.** Playwright at 1440×900 and 390×844:
create a venture; record revenue; record an expense; approve it; record a
payment; post a balanced journal; reverse it; close a period; create, approve
and report a budget; generate a forecast and scenarios; refresh health; generate
a management report. Assert each response renders, no raw JSON appears and
`pageerror` stays empty. Capture screenshots.

**Expected PASS evidence.** Script log, screenshots, API snapshots and the
control-to-result map.

**Safe without live external services?** Yes.

**Audit verdict.** Remains PARTIAL.

## 5. The BLOCKED row — live external Explore research

**Accepted status:** BLOCKED. This audit did not change it.

### 5.1 Existing implementation

`ExploreService` defaults to `ResilientSearchProvider`, which asks five keyless
providers concurrently: DuckDuckGo Lite, Bing HTML, Google News RSS, Google HTML
and Wikipedia. Each provider has a short timeout; bot/challenge pages are
rejected; a 403/429/503 puts a provider into cooldown. `PageReader` fetches a
result URL, extracts prose, follows Markdown alternates and caches for five
minutes. The default end-to-end deadline is 5 s; it can be raised with
`NOVACONTROL_EXPLORE_DEADLINE_SECONDS`.

External search is behind `PrivacyPolicy` (`PrivacyAction.EXTERNAL_SEARCH`).
`UserSettings.privacy_allow_external_search` defaults to `True`, and the
execution mode defaults to `balanced`. A closed policy returns a warning and no
network call; a broken policy is treated as closed.

### 5.2 Live probe, 2026-12-11

These probes used no fixtures and no cache. They are reachability evidence, not
acceptance.

| Probe | Result | Time |
|---|---|---:|
| DuckDuckGo Lite | 3 sourced results; relevant cash-flow pages | 0.96 s |
| Bing HTML | 3 results, but unrelated `smallpdf.com` pages | 0.39 s |
| Google News RSS | 3 results, but `news.google.com/rss/articles/...` redirects | 0.89 s |
| Google HTML | 0 results | 0.27 s |
| Explore request, 5 s deadline | 1 source; page unread; 0 citations | 3.92 s |
| Explore request, 20 s deadline | 1 source; page unread; 0 citations | 4.61 s |
| PageReader: Xero guide | 12,000 chars of prose | pass |
| PageReader: Wikipedia | HTTP 429 bot block | fail |
| PageReader: kelliworks.com | TLS handshake timeout | fail |

The live Explore answer was honest: it warned that the page could not be read
and that the result was a search-summary digest, not a researched answer. It did
not fabricate citations.

### 5.3 Finding

The blocker is **not** a missing provider adapter. Network egress works, the
keyless provider stack works, the privacy default allows external search, and
the page reader works on at least one live publisher. The block is an
authorization and acceptance gap:

- no live acceptance run was authorized or recorded against the required
  source/citation bar;
- one query produced only one usable source, with no page text and no citations;
- third-party rate limits and bot blocks are real (Wikipedia 429, one TLS
  timeout, Google HTML empty);
- Bing and Google News returned junk or redirect URLs that the relevance gate
  correctly rejected.

A PASS needs a fixed query set, readable publisher sources, extracted page text,
and citations with retrieval timestamps. A single cherry-picked query is not
enough.

### 5.4 Reproducible live acceptance criteria

Run five pre-declared queries, one at a time, with `NOVACONTROL_DISABLE_OLLAMA=1`
and a recorded deadline. For each query:

1. At least three relevant, distinct publisher URLs (not search-engine
   redirects).
2. At least two pages read successfully, with extracted prose.
3. At least one citation tied to a page span and a retrieval timestamp.
4. No fixture, cache hit or replayed response.
5. Warnings are reported when the bar is not met.
6. A second run with external search disabled returns the closed-policy warning
   and makes no network call.

Record the query, provider statuses, source URLs, page-read character counts,
retrieval timestamps and the report hash. A live acceptance run needs operator
approval because it contacts third parties and may hit their terms and rate
limits.

**Audit verdict.** BLOCKED remains correct. The code path is present; acceptance
evidence is not.

## 6. Cross-cutting findings

1. **No status can move from this audit.** The probes prove reachability and
   expose limits; they do not prove any requirement's acceptance bar.
2. **The cheapest real closure is 38.34.** It needs no external service and no
   product-code change unless a control is broken.
3. **The highest-risk closure is 35.22.** Autonomy can fabricate a customer
   problem; the current refusal is a deliberate safety property, not a bug.
4. **36.11 and 36.13 are coupled.** A generated file is not useful unless its
   declared dependencies can be installed and its tests can run.
5. **36.15 is partly available today.** `ruff` and `mypy` are installed; the
   missing piece is execution and parsing, not the tools themselves.
6. **37.10 is a transport gap, not a policy gap.** Consent and approval already
   pass; only a sender adapter and credentials are missing.
7. **Explore is closer than BLOCKED suggests.** The provider stack, privacy
   switch and reader exist. The gap is a reproducible live acceptance run and
   better source selection, not a new research engine.

## 7. Evidence produced by this audit

| File | Purpose |
|---|---|
| `tmp/group3_post_closure_audit/baseline_status.txt` | HEAD, branch, full dirty list, baseline hashes |
| `tmp/group3_post_closure_audit/provider_probe.py` | Keyless provider reachability probe |
| `tmp/group3_post_closure_audit/live_explore_probe.py` | One live Explore request; sourced-output probe |
| `tmp/group3_post_closure_audit/page_read_probe.py` | Direct page-reader probe on three URLs |

No production file, test, matrix row or status was changed. The remediation plan
is in
[`GROUP3_POST_CLOSURE_REMEDIATION_PLAN.md`](GROUP3_POST_CLOSURE_REMEDIATION_PLAN.md).
