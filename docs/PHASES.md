# Delivery Phases

> **Two numbering schemes share numbers.** The phases on this page are the original
> fifteen-phase build-out plan — Phase 8 is browser automation, Phase 9 is vision. The
> *staged-build* phases that followed are also numbered 1–11 with different meanings
> (Phase 7 model/hardware manager, Phase 8 reliability, recovery and safety, Phase 9
> internal event bus and capability registry, Phase 10 plugin SDK, Phase 11 local
> knowledge and project awareness, Phase 12 specialized agents); those are recorded in [STATUS.md](STATUS.md)
> and [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) and extend these layers in place rather
> than adding a parallel architecture.

NovaControl should be built incrementally. Each phase must end with passing tests and updated documentation.

## Phase 1: Project Foundation

Complete in this repository state.

- Package layout
- Runtime contracts
- Event bus
- Configuration scaffold
- Security approval primitives
- Documentation scaffold
- Standard-library test suite

## Phase 2: Core Engine

Complete in this repository state.

- Runtime service container
- Durable event journal
- Lifecycle management
- Structured logging integration
- Error boundaries and retries
- Core diagnostics

## Phase 3: Memory

Complete in this repository state.

- Conversation memory
- Project memory
- Knowledge memory
- Short-term and long-term stores
- Vector database adapter interface
- Summarization and cleanup policies

## Phase 4: Tool System

Complete in this repository state.

- Tool registry
- Tool schemas
- Permission scopes
- Human approval flow
- Mock tool execution for tests

## Phase 5: Agents

Complete in this repository state.

- Coordinator agent
- Specialized agent contracts
- Agent message bus
- Delegation and progress tracking

## Phase 6: Planning

Complete in this repository state.

- Task decomposition
- Workflow graph execution
- Recovery strategies
- Clarification requests

## Phase 7: Desktop Automation

Complete in this repository state.

- Approved command execution
- Application launch adapters
- File organization workflows
- Audit logging

## Phase 8: Browser Automation

Complete in this repository state.

- Playwright adapter
- Navigation and extraction workflows
- Browser approval policy
- Web app testing harness

## Phase 9: Vision

Complete in this repository state.

- OCR adapters
- Screen understanding
- Document/image understanding interfaces

## Requested Feature: Explore

Complete in this repository state.

- Online research workflow
- Understandable explanations
- Source links
- Related video links
- GUI tab named `Explore` (web platform and desktop GUI)

## Phase 10: Voice

Complete in this repository state.

- Speech recognition
- Text to speech
- Wake word hooks
- Interruptible conversations

## Phase 11: GUI

Complete in this repository state.

- Dashboard
- Chat interface
- Task manager
- Memory explorer
- Plugin manager
- Settings, logs, and performance views
- Explore tab

## Phase 12: API

Complete in this repository state.

- REST API
- WebSockets
- Authentication
- Plugin API

## Phase 13: Plugin Marketplace

Complete in this repository state.

- Plugin packaging
- Discovery
- Installation
- Versioning
- Trust and permissions

## Phase 14: Performance Optimization

Complete in this repository state.

- Metrics
- Profiling
- Caching
- Load testing

## Phase 15: Documentation and Release

Complete in this repository state.

- Architecture guide
- Developer guide
- Plugin guide
- API documentation
- Deployment guide
- Release readiness checker

## Phase 35: Business Opportunity Validation

Complete in this repository state. Source-backed discovery, evidence, market/customer/competitor analysis, feasibility, explainable scoring, validation reports, experiments, lifecycle, audit and read-only API/frontend. Live external Explore research is blocked without an authorized provider; source-backed candidate scan and failure paths are implemented.

## Phase 36: Product Development and Launch Pipeline

Complete in this repository state. Validated-opportunity intake, PRD and architecture approval, plan, isolated workspace, agent task orchestration, QA evidence, defects, release preparation and launch readiness. No deployment, publish, commit or push. Real LLM code generation and non-pytest tool execution need an authorized provider or configured runner; dependency installation is out of scope.

## Phase 37: Customer Acquisition, Sales and Support

Complete in this repository state. One workspace per launch-authorized product, segments/ICPs, leads, qualification, pipeline, consent-aware communication approval, grounded support, feedback, onboarding and explicit-unavailable analytics. No sender is configured; delivery stays `not_configured` and is never claimed.

## Phase 38: Business Operations and Financial Intelligence

Complete in this repository state. Isolated ventures, operations, staged revenue, approved actual expenses, append-only double-entry ledger, statements, reconciliation, period close, budgets, forecasts, health alerts and management reports. Read-only Phase 35/36/37 links. Payments, banking and external financial execution are prohibited.

## Phase 39: Portfolio Manager for Multiple AI-Run Ventures

Implemented and verified with limitations (PASS WITH LIMITATIONS). One portfolio intelligence and coordination layer over existing Phase 38 ventures: evidence-gated lifecycle, consolidated analytics with explicit FX/period/completeness rules, coverage-penalised evaluation, portfolio risk, recommendation-only allocation, deterministic scenarios, advisory decisions, stale-aware alerts and frozen reports. It has 49 authenticated `/portfolio*` routes and a Portfolio workspace; it cannot transfer funds, mutate ledgers, launch products or delete records.

## Post-phase remediation and current gates (2026-12-16)

- **Group 1 (Phases 27–31): NOT CLOSED** — 87 PASS / 2 PARTIAL / 1 BLOCKED of 90. DF-6 containment is PARTIAL: UIA live-verified (23/23 checks), isolated session BLOCKED (`no_session_transport`), interactive keyboard injection BEST_EFFORT. Remaining rows: Phase 29 #16, #20, #29.
- **Group 2 (Phases 32–34): 52 PASS / 0 PARTIAL / 1 BLOCKED** — 33.C cloud completion remains blocked on external authorization.
- **Group 3 (Phases 35–38): NOT PASS** — Package A (local source-grounded synthesis and internal READY-task scheduler) is PARTIAL — NOT CLOSED; external/live discovery is untested, the Ollama test flake is unresolved, there is no approval-revoke route, and the Package D subtest gap (4,767 vs 4,769) is open. Packages B/C are not started; live Explore (35.24) is BLOCKED.
- **Explore:** Phase 2 remediation is PARTIAL — NOT CLOSED (shared latency target met; answer quality and provider limits remain).
- **Latest recorded full suite:** 7,187 passed, 4 skipped, 0 failed across 193 files (4,767 subtests; 4,769 gap open). API reference in sync at 667 routes.

## Verification

Each phase ends with passing tests and updated documentation, and the staged
intelligence build (foundation → understanding/context → decision engine → planner →
tool discovery → vision → model/hardware manager) has been re-verified against the
running request path: every claim was re-derived from the code and driven through
`handle_request`/`run_plan` on a machine with no model installed, rather than read
off the layer that makes it. [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md) §25 carries the
clause-by-clause result, the two live-path defects the pass found and fixed (context
references now reach the plan that acts on them; a plan's `run_tests`/`run_command`
steps have a real, approval-gated executor), and the residuals that remain open.

CI enforces four checks on every push: the test matrix on Python 3.12 and 3.13, the
API-reference sync check, and mypy in both the linux and windows platform views.
