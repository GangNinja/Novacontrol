# NovaMarket

**Paper-only financial intelligence, portfolio, risk and simulated-execution desk.**

NovaMarket is a standalone web application for market research, portfolio construction, independent risk assessment, strategy proposals, **simulated** paper execution, backtesting, shadow observation and controlled adaptive learning.

> **Safety boundary:** NovaMarket has no broker client, no live-order route and no real-money trading path. `GET /market/execution/status` reports `paper_only: true`, `live_trading: false` and `broker_connected: false`. Paper fills are simulation results, not exchange executions. Market-data availability does not imply live trading capability.

**Status (2026-12-16): PARTIAL.** The paper-only software is implemented and has isolated acceptance evidence. Production actions are not authorized, and forecasting accuracy targets are not met. No model is deployed.

- **Autonomy core:** NM-AUD-01 through NM-AUD-04 PASS on isolated copies. NM-AUD-03's fresh path ran in a controlled clock. The full 18-defect campaign is not closed; NM-AUD-05 through NM-AUD-18 remain open or partial.
- **Capability separation and XBOM:** isolated acceptance PASS. The production XBOM remediation package passed dry-run and copy tests, but production repair is **NOT AUTHORIZED**. Market-open monitoring is **NOT VERIFIED**.
- **Notifications:** durable history, read/unread state, per-channel consent, browser notifications, authenticated APIs and signed HTTPS webhook delivery are implemented. Isolated restart and UI acceptance passed. Live email delivery was verified only in the authorized 2026-12-04 test; no live external webhook was called.
- **Forecasting data foundation:** Phase 6 rebuilt the price panel from official NSE/BSE bhavcopy: 275 verified sessions, 150 instruments, 41,093 bars, 2025-10-29 to 2026-12-09. Phase 7 added verified cash-dividend adjustment, a corporate-action review ledger, universe history, holdout reservation and a fundamentals/news feasibility decision. All 254 actions (11 split/bonus and 243 cash dividends) passed ex-date gap checks.
- **Forecasting evaluation:** Phase 7 baselines used validation data only. No model meets the 70% accuracy target or the strict 90/90 gate. The untouched holdout is **NOT YET EVALUABLE**; the verified panel ends on 2026-12-09. Point-in-time universe coverage is incomplete, and fundamentals/news are disabled. No model is deployed.
- **Stage C:** C1–C6 PASS. C7 natural paper lifecycle remains **NOT VERIFIED** because no natural eligible signal closed the full paper path. Stage C remains OPEN.

The earlier NM-01…NM-14 baseline (9 November 2026) and PI-01…PI-24 prediction-intelligence stack remain documented in the reports below. See the [Phase 7 report](docs/NOVAMARKET_FORECASTING_PHASE7_EVALUATION_INTEGRITY_2026-12-15.md), [Phase 6 report](docs/NOVAMARKET_FORECASTING_PHASE6_DATA_FOUNDATION_2026-12-15.md), [Phase 1 acceptance](docs/NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md), [XBOM production readiness](docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md), the [final PI closure and readiness report](docs/FINAL_PI01_PI24_CLOSURE_AND_READINESS_REPORT.md), the [NM-14 final report](docs/NM14_FINAL_ACCEPTANCE_REPORT.md) and the [PI-24 final report](docs/PI24_FINAL_COMPLETION_REPORT.md). External WCAG certification and independent penetration testing are **not** claimed.

![NovaMarket dashboard](docs/screenshots/dashboard-desktop.png)

*Dashboard captured in the isolated acceptance environment. It is evidence of the implemented interface, not a current quote or a recommendation.*

## What NovaMarket is

NovaMarket combines one backend service with one React frontend:

- **Market intelligence:** NSE/BSE instruments, stored OHLCV, quotes with provenance, official NSE/BSE bhavcopy data foundations, combined NSE+BSE Top 20 / Bottom 20 rankings, market events, discovery candidates and watchlists.
- **Research:** measured probabilistic forecasts with model provenance and uncertainty.
- **Portfolio management:** short-, medium- and long-term books, explicit funding, holdings, valuation and performance.
- **Risk:** an independent, versioned policy engine that can approve, restrict, reject or require review; it never executes the action it evaluates.
- **Strategies:** catalogue-backed signal engines, lifecycle state and risk-gated proposals.
- **Paper execution:** a manual paper order ticket plus simulated orders, partial/full fills, fees, slippage, reservations, positions and reconciliation.
- **Backtesting:** isolated point-in-time replay with costs, risk decisions and reproducibility checks.
- **Shadow mode:** hypothetical decisions and projections with no wallet, ledger, portfolio or execution gateway.
- **Adaptive learning:** evidence, experiments, candidate evaluation, governance, versioning and rollback.
- **Event intelligence:** ingestion, normalization, classification, verification, instrument/sector mapping, impact, timeline and outcome tracking over NM-04 evidence.
- **Prediction intelligence:** point-in-time datasets, features and regimes; statistical, gradient-boosting and LSTM models; ensembles with calibration, disagreement and uncertainty; chronological evaluation, research, filings and event-aware outcomes.
- **Multi-timeframe intelligence:** 20-minute market context, 5-minute setup confirmation and 1-minute entry/exit timing, combined by an explicit conflict matrix; a real 1-minute forecast cycle; day-trading entries are gated before risk while swing and long-term logic stay unchanged.
- **Forecast optimization:** PI-23 selection, reliability, calibration, drift and fallback records, exposed to decisions as **read-only evidence**.
- **Autonomous management and risk intelligence:** PI-21 review cycles, capital allocation and advisory proposals; PI-22 explainable position, concentration, correlation, volatility, scenario and liquidity risk.
- **Notifications:** durable alert history and unread state across in-app, email, browser and signed HTTPS webhook channels with per-channel consent and bounded retries.
- **Host and monitoring:** persistent per-exchange host, session orchestration, autonomy lease and scheduler, monitoring/ingestion/execution separation and a read-only official bar bridge.
- **Scheduling and dashboards:** PI-09/PI-10 lifecycle checkpoints, PI-16 drift and degradation monitoring, and consolidated dashboard and alert surfaces.

NovaMarket does **not** provide real-money execution, a brokerage connection, bank rails, investment advice or guaranteed returns.

## Project objectives

1. Make market observations auditable: every stored value carries source and time, and unavailable data is shown as unavailable.
2. Separate books: the wallet, each portfolio, paper execution, backtests, shadow sessions and learning records have explicit boundaries.
3. Make risk independent: strategies and execution cannot bypass the risk decision.
4. Keep every financial mutation deterministic and explainable, using exact decimal accounting and an append-only ledger.
5. Keep the product honest: empty, stale, blocked and unverified states are displayed as such.

## Major capabilities

| Area | What is implemented |
|---|---|
| Market data | Yahoo, CoinGecko and optional Alpha Vantage adapters; official NSE/BSE bhavcopy import scripts and historical data foundation; append-only SQLite observations and bars; freshness/quality checks |
| Rankings | Combined NSE + BSE Top 20 / Bottom 20 across one company universe with dual-listing dedupe, selected-source disclosure and shortfall reporting |
| Discovery | Event radar, candidate scoring, watchlist lifecycle and membership history |
| Forecasting | Probabilistic point forecasts, official-source datasets, calendar, corporate actions/dividends, calibration and model lifecycle; research models are not deployed |
| Portfolios | Three horizons, funding from a NovaCoin wallet, valuation, holdings, performance, rebalance proposals and reconciliation |
| Risk | Independent policy gates, decisions, alerts, stress scenarios and versioned limits |
| Strategies | Catalogue, configuration versions, signals, conflicts and proposals |
| Paper execution | Manual paper order ticket plus simulated market/limit/stop/stop-limit orders, fills, fees, slippage, reservation and expiry |
| Backtesting | Historical replay, costs, risk, walk-forward, sensitivity, data quality and verification |
| Shadow | Non-executing sessions, decisions, projections, outcomes, comparisons and health |
| Learning | Evidence, experiments, candidate evaluation, approval, promotion, rollback and monitoring |
| Operations | Health, capabilities, activity, audit, notifications and lifecycle controls |
| Notifications | Durable history and unread state, per-channel consent, in-app/email/browser/HTTPS webhook delivery, bounded retries, dead letter and HMAC signatures |
| Host and monitoring | Per-exchange persistent host, session orchestration, autonomy lease, PM scheduler, monitoring-only acceptance and read-only official bar bridge |
| Event intelligence | Event ingestion, normalization, classification, verification, instrument/sector mapping, impact, timeline and outcomes |
| Prediction intelligence | Datasets, features/regimes, statistical, gradient and LSTM models, ensembles, chronological evaluation and event-aware outcomes |
| Multi-timeframe intelligence | 20m context, 5m setup, 1m timing, conflict resolution, one-minute cycle and day-trading proposal gate |
| Forecast optimization | PI-23 selection, reliability, calibration, drift and fallback records, surfaced as read-only decision evidence |
| Portfolio management | PI-21 review cycles, allocation, rebalance proposals, attribution and advisory hand-off |
| Risk intelligence | PI-22 position, concentration, correlation, volatility, scenario, stress and liquidity analytics with explicit evidence gaps |
| Research and filings | Company research, filing ingestion and evidence libraries |
| Scheduling and dashboard | Lifecycle checkpoints, drift monitoring, consolidated dashboards, alerts and notifications |

## Architecture at a glance

```mermaid
flowchart LR
    U["Operator browser"] --> W["React 19 + Vite UI<br/>9 workspaces · 44 routes"]
    W -->|"/market/* via Vite proxy or exact CORS origin"| A["FastAPI application"]
    A --> S["NovaMarketService"]
    S --> MD["Market data"]
    S --> R["Event radar"]
    S --> D["Discovery + watchlists"]
    S --> F["Forecasting"]
    S --> P["Portfolios"]
    S --> K["Independent risk"]
    S --> ST["Strategies"]
    S --> EX["Paper execution"]
    S --> BT["Backtesting"]
    S --> SH["Shadow"]
    S --> L["Adaptive learning"]
    S --> NO["Notifications + webhook"]
    S --> HO["Host + session orchestrator"]
    S --> AU["Activity + shared audit"]
    MD --> DB[("data/novamarket.sqlite3")]
    R --> DB
    D --> DB
    F --> DB
    P --> DB
    K --> DB
    ST --> DB
    EX --> DB
    BT --> DB
    SH --> DBS[("novamarket_shadow.sqlite3")]
    L --> DBL[("novamarket_learning.sqlite3")]
```

NovaMarket composes the existing NovaControl runtime, event bus, state store and audit logger. It does not create a second runtime or database engine. The host keeps per-exchange state under `data/service/`; notifications use the shared JSON state store. See [Architecture](docs/ARCHITECTURE.md) for boundaries and data ownership.

## Technology stack

Verified from `pyproject.toml`, `web/package.json` and the running application:

| Layer | Technology |
|---|---|
| Backend | Python 3.12+, FastAPI 0.141.1, Starlette 1.6.0, Uvicorn, Pydantic 2 |
| Persistence | Python standard-library SQLite, WAL mode, append-only financial histories |
| Runtime | NovaControl application/module lifecycle, event bus, state store, audit logger |
| Frontend | React 19.1, TypeScript 5.8, Vite 6, lucide-react |
| Tests | pytest, mypy strict, Node test runner, Vite build |
| HTTP documentation | FastAPI OpenAPI at `/docs`, `/redoc`, `/openapi.json`, plus [generated API.md](docs/API.md) |

The acceptance machine ran Python 3.13, Node 24 and npm 11. Python 3.12 is the declared minimum. Node 18+ is Vite 6's minimum; Node 20/22 LTS is recommended.

## Installation

The repository's verified local path is Windows PowerShell. The launcher expects the virtual environment **one directory above `novamarket/`**.

```powershell
# From the parent NovaControl directory
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

cd novamarket
..\.venv\Scripts\python.exe -m pip install -e ".[dev]"
# Full test environment: gradient and LSTM backends (optional by design)
..\.venv\Scripts\python.exe -m pip install -e ".[prediction,lstm]"
# On Windows CPU-only machines install torch from the CPU index first:
# ..\.venv\Scripts\python.exe -m pip install "torch>=2.2,<3" --index-url https://download.pytorch.org/whl/cpu

cd web
npm install

cd ..
.\start.ps1
```

The launcher starts the API on `http://127.0.0.1:8011`, the web UI on `http://127.0.0.1:5173`, waits for readiness and opens the browser. Use `.\start.ps1 --dry-run` to see the chosen ports, or `.\start.ps1 --no-open` to suppress the browser.

See [Installation and Setup](docs/INSTALLATION.md) for prerequisites, manual startup, database creation, provider configuration and troubleshooting.

## Startup URLs

| Service | Default URL |
|---|---|
| NovaMarket UI | http://127.0.0.1:5173/#/dashboard |
| API | http://127.0.0.1:8011 |
| API health | http://127.0.0.1:8011/health |
| OpenAPI / Swagger | http://127.0.0.1:8011/docs |
| ReDoc | http://127.0.0.1:8011/redoc |
| Legacy read-only workspace page | http://127.0.0.1:8011/market/workspace |

The Vite UI is the primary interface. The FastAPI root (`/`) belongs to NovaControl, not to the React NovaMarket desk.

## Configuration and data

NovaMarket configuration is validated, versioned and persisted in `data/novamarket.json`; its live view is `GET /market/config`. The default mode is `observe`; `live` is refused and `paper` is reserved by the contract. Runtime financial state lives in:

- `data/novamarket.sqlite3` — market data, radar, discovery, forecasts, wallets, ledger, portfolios, risk, strategies, decisions and paper execution.
- `data/service/xnse/novamarket.sqlite3` and `data/service/xbom/novamarket.sqlite3` — per-exchange authoritative host stores for campaign, scheduler, decisions and paper state. `data/service/service.lock` keeps one host process active.
- `data/novamarket_shadow.sqlite3` — shadow sessions and decisions.
- `data/novamarket_learning.sqlite3` — learning evidence, experiments, candidates and versions.
- `data/novamarket_forecast_intelligence.sqlite3` — PI-23 selection, reliability and fallback evidence.
- `data/novamarket_risk_intelligence.sqlite3` — PI-22 risk assessments and snapshots.
- `data/novamarket_portfolio_management.sqlite3` — PI-21 review cycles, capital and snapshots.
- `data/novamarket_event_intelligence.sqlite3` — PI-24 event evidence and outcomes.
- `data/novamarket_evaluation.sqlite3`, `data/novamarket_research.sqlite3`, `data/novamarket_rl.sqlite3`, `data/novamarket_adaptive.sqlite3`, `data/novamarket_multiagent.sqlite3`, `data/novamarket_optimization.sqlite3`, `data/novamarket_dashboard.sqlite3` — PI-11 evaluation, research, RL, adaptive learning, multi-agent, optimisation and dashboard stores.
- `data/audit/audit.jsonl` — shared NovaControl audit trail.

Notification history, read/unread state and channel consent use the existing JSON state store. The isolated `.ui_audit/` directory contains acceptance evidence and a separate SQLite database. It is **not** the normal runtime database.

See [Configuration Reference](docs/CONFIGURATION.md) for environment variables, all major settings, provider credential references, SMTP, webhook and database boundaries.

## Paper-only safety

- No broker client is implemented.
- No live-order execution path exists.
- No real-money trading is supported.
- `paper_only = true`, `live_trading = false` and `broker_connected = false` are reported by `GET /market/execution/status`.
- Shadow and learning status endpoints report `real_money: false` and `execution_connected: false`.
- Backtesting is isolated from paper books; shadow mode is non-executing.
- The risk gate cannot be bypassed from the UI or API.
- A paper fill is a simulated result, not a market fill.
- Notifications and webhooks send alerts only; they cannot create orders or change financial state.

Read [Paper Trading Guide](docs/PAPER_TRADING_GUIDE.md) before creating a paper order.

## Market-data scope and limitations

Phase 6 and Phase 7 forecasting research uses a separate official NSE/BSE bhavcopy panel: 275 verified sessions, 150 instruments and 41,093 bars from 2025-10-29 to 2026-12-09. It includes 254 verified corporate actions (11 split/bonus and 243 cash dividends). The panel still covers current listings only; 416 official delisted records are metadata-only, and BSE delisted/suspension histories are unavailable. See the [Phase 7 report](docs/NOVAMARKET_FORECASTING_PHASE7_EVALUATION_INTEGRITY_2026-12-15.md).

The 9 November acceptance evidence uses an **isolated audit database**, not the default runtime database:

- 4,535 of 4,535 eligible instruments were scanned: 0 skipped, 0 failed, 0 duplicates, 0 synthetic bars.
- 667 official NSE futures contracts across 224 underlyings.
- 6,625 official NSE index-option contracts; the reported NIFTY snapshot has 147 strikes and PCR 1.6528.
- Options IV is **model-derived with Black-Scholes**, not provider-reported IV.
- 99 BSE instruments have no bar because their symbols were absent from the downloaded BSE session; 151 recent listings have only 3–29 bars.
- The official derivatives snapshot is EOD data for 6 November 2026, not a live intraday feed.
- Yahoo and CoinGecko are delayed/unofficial sources with their own coverage limits; Alpha Vantage is optional and requires a credential reference.

**Do not treat screenshots, audit snapshots or historical bars as current market data.** See the [NM-14 report](docs/NM14_FINAL_ACCEPTANCE_REPORT.md) for the full evidence and dates.

## Testing and verification

Run from `novamarket/` with the parent virtual environment:

```powershell
$env:PYTHONPATH = "src"
..\.venv\Scripts\python.exe -m pytest tests/test_forecast_phase7_evaluation_integrity.py -q
..\.venv\Scripts\python.exe -m pytest tests/test_novamarket*.py tests/test_market_screener.py -q
..\.venv\Scripts\python.exe -m pytest tests/ -q
..\.venv\Scripts\python.exe -m mypy src
..\.venv\Scripts\python.exe -m mypy src --platform win32
..\.venv\Scripts\python.exe scripts\generate_api_reference.py --check
..\.venv\Scripts\python.exe scripts\verify_novamarket_chain.py
cd web
node --test tests/*.test.ts
npm run build
```

Latest measured checks:

- **Phase 7 focused suite:** 14 passed. Focused mypy was clean over 16 data-foundation and evaluation source files; Ruff passed on the new package and test file. `scripts/generate_api_reference.py --check` reported `docs/API.md` in sync at **966 routes**.
- **Phase 6 focused batch:** 163 passed with 35 subtests passed, including the 25 new Phase 6 data-foundation tests.
- **Phase 1 final acceptance:** 81 test files ran in 7 batches with **2,619 passed, 2 skipped, 0 failed**. This was 81 of 232 `test_*.py` files, not the full suite.
- **Capability/XBOM isolated closure:** all 71 `tests/test_novamarket_*.py` files ran with **2,300 passed, 2 skipped, 466 subtests passed, 0 failed**. The two skips are live-provider tests guarded by `NOVAMARKET_LIVE_TESTS=1`.
- **Frontend:** the last measured Node test run passed **171 tests**; `tsc -b` and `npm run build` passed. No UI source changed in the Phase 6/7 work.

The full `tests/` suite has **not** been completed in one pass; the counts above cover the stated batches, not the whole repository. Full `mypy src` has one pre-existing forecasting error, and full Ruff reports pre-existing legacy findings outside the changed files. Without the optional `.[prediction,lstm]` extras, LSTM and gradient tests fail honestly instead of skipping — install the extras before treating those suites as green.

These checks verify software behavior. They do **not** constitute an external accessibility audit, penetration test or investment-performance validation.

## Documentation

| Document | Purpose |
|---|---|
| [Status](docs/STATUS.md) | Current verified status, verdicts and open limits by workstream |
| [Development log](docs/DEVELOPMENT_LOG.md) | Chronological record of changes, evidence and checks |
| [User Guide](docs/USER_GUIDE.md) | Every screen, control, workflow, expected output and limitation |
| [Installation](docs/INSTALLATION.md) | Prerequisites, setup, startup, database initialization and provider configuration |
| [Architecture](docs/ARCHITECTURE.md) | Backend/frontend structure, data boundaries, engines and integrations |
| [API Guide](docs/API_GUIDE.md) | Authentication, route groups, conventions and examples |
| [Generated API reference](docs/API.md) | Complete registered route inventory, generated from the API surface |
| [Configuration](docs/CONFIGURATION.md) | Environment variables, settings, providers, SMTP, webhooks and database paths |
| [Paper Trading](docs/PAPER_TRADING_GUIDE.md) | Full simulated life cycle, fees, fills, ledger, reconciliation and learning |
| [Developer Guide](docs/DEVELOPER_GUIDE.md) | Development, adding routes/pages, tests, builds and safe financial changes |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Symptoms, supported causes, diagnostics and safe resolutions |
| [Release Notes](docs/RELEASE_NOTES.md) | NM-14 acceptance baseline, evidence, performance and limitations |
| [NovaMarket Workbench](docs/NOVAMARKET_WORKBENCH.md) | Rankings, screeners, combined NSE+BSE Top/Bottom 20 and methodology |
| [Phase 7 evaluation integrity](docs/NOVAMARKET_FORECASTING_PHASE7_EVALUATION_INTEGRITY_2026-12-15.md) | Holdout reservation, universe history, dividend adjustment, feasibility and validation-only baselines |
| [Forecasting defect register](docs/NOVAMARKET_FORECASTING_DEFECT_REGISTER.md) | Open, blocked, partial and resolved forecasting data defects |
| [Phase 6 data foundation](docs/NOVAMARKET_FORECASTING_PHASE6_DATA_FOUNDATION_2026-12-15.md) | Official NSE/BSE history, calendar, corporate actions, labels, features and baselines |
| [Autonomous forecasting improvement (Phase 5)](docs/NOVAMARKET_AUTONOMOUS_FORECASTING_IMPROVEMENT_2026-12-14.md) | 76-experiment chronological campaign and locked-holdout results |
| [Phase 1 final acceptance](docs/NOVAMARKET_PHASE1_FINAL_ACCEPTANCE.md) | NM-AUD-01 to NM-AUD-04 isolated acceptance, UI and production hash state |
| [Capability separation and XBOM closure](docs/CAPABILITY_SEPARATION_XBOM_REMEDIATION_2026-12-13.md) | Isolated XBOM repair, monitoring-only acceptance and regression evidence |
| [XBOM production readiness](docs/CAPABILITY_SEPARATION_XBOM_PRODUCTION_READINESS.md) | Drift attribution, zero-write dry run, repair package and operator approval gate |
| [Notification acceptance (Phase 3.2)](docs/NOVAMARKET_NOTIFICATION_PHASE32_ACCEPTANCE_2026-12-13.md) | Isolated restart and desktop/mobile UI acceptance for notification history and webhooks |
| [Autonomy core remediation](docs/AUTONOMY_CORE_REMEDIATION_2026-12-10.md) | Lease keeper, PM scheduler, fresh-decision guard and official bar bridge |
| [PI-24 final report](docs/PI24_FINAL_COMPLETION_REPORT.md) | PI-01 through PI-24 reconciliation, event-aware intelligence, verdict and limitations |
| [Final closure and readiness report](docs/FINAL_PI01_PI24_CLOSURE_AND_READINESS_REPORT.md) | Full regression closure, O-1 fix, model/strategy/risk/RL/paper-trading evidence and A–D readiness verdicts |
| [Stage C master remediation report](docs/STAGE_C_MASTER_REMEDIATION_REPORT.md) | R-01…R-10 root causes, fixes, measurements, verification and open operator decisions |
| [Stage C remediation matrix](docs/STAGE_C_REMEDIATION_MATRIX.md) | Per-defect status plus the criterion-by-criterion before/after table |
| [Stage C final test report](docs/STAGE_C_FINAL_TEST_REPORT.md) | Complete 216-file suite matrix, failure classification and verification limits |
| [Stage C forecast readiness report](docs/STAGE_C_FORECAST_READINESS_REPORT.md) | Horizon mapping fix, trained NSE model consumed by PI-12, BSE history block |
| [Stage C acceptance readiness checklist](docs/STAGE_C_ACCEPTANCE_READINESS_CHECKLIST.md) | Prepared after-close procedure, evidence per criterion and abort rules |
| [Stage C C7 30 November reassessment](docs/STAGE_C_C7_2026_11_30_ACCEPTANCE_REPORT.md) | Data-availability blocker, no-lifecycle decision and next eligible condition |
| [Stage C C7 natural lifecycle](docs/STAGE_C_C7_NATURAL_LIFECYCLE_ACCEPTANCE_REPORT.md) | 27 November HOLD/NO-SIGNAL evidence and stop decision |
| [Stage C REL-02 completed-bar guard](docs/STAGE_C_REL02_COMPLETED_BAR_GUARD_REPORT.md) | Guard behavior, pipeline integration and regression evidence |
| [Stage C REL-03 session binding](docs/STAGE_C_REL03_CYCLE_SESSION_BINDING_REPORT.md) | Cycle/bar-session binding, idempotency and timezone evidence |
| [Multi-timeframe trading intelligence](docs/MULTITIMEFRAME_TRADING_INTELLIGENCE.md) | 20m/5m/1m hierarchy, conflict rules, 1m cycle, failure handling, evaluation and benchmarks |
| [Prediction Intelligence architecture](docs/PREDICTION_INTELLIGENCE_ARCHITECTURE.md) | Datasets, models, ensembles, evaluation, forecast optimisation and decision evidence |
| [Filings](docs/FILINGS.md) | Filing ingestion, evidence and research integration |
| [Documentation Completion Report](docs/DOCUMENTATION_COMPLETION_REPORT.md) | What was documented, verified and left open |

## Known limitations

- **Production repair is not authorized.** Production XBOM still lacks three official BSE bars and has two unresolved conflicts. The repair package is ready and dry-run checked, but it has not been applied to production data.
- **Market-open monitoring and C7 natural lifecycle are NOT VERIFIED.** After-close runs deferred outside the trading session are not a market-open pass. The isolated 2026-12-16 market-open environment is prepared but was not run. C7 requires a natural eligible signal through the complete paper path; Stage C remains OPEN.
- **The full autonomy audit campaign is not closed.** NM-AUD-01 through NM-AUD-04 pass on isolated copies, but NM-AUD-05 through NM-AUD-18 remain open or partial in the defect register.
- **Forecasting performance fails its targets.** No model meets the 70% accuracy target or strict 90/90 precision/recall. Phase 6 reused-holdout results were up to 41.94% / 51.60% / 55.41% for learned models; Phase 7 validation-only baselines also failed. No model is deployed, and no accuracy or profitability claim is made.
- **The untouched forecasting holdout is NOT YET EVALUABLE.** The verified panel ends on 2026-12-09, and only four official NSE/BSE sessions after that date were probed. The 5-session horizon needs at least six verified sessions. Phase 7 did not score those sessions or reuse the Phase 6 holdout.
- **The forecasting universe is not point-in-time complete.** It covers 150 current listings. The 416 official delisted records are metadata-only and have no price history; BSE delisted/suspension history is unavailable, 49 BSE listing dates are bounded by first observed sessions, and no structured suspension records exist. Survivorship bias remains.
- **Fundamentals and point-in-time news are disabled.** No free bulk point-in-time archive with original and revision timestamps was available. The forecasting dataset remains price/volume based.
- **External notification delivery has limits.** Isolated tests verify email and webhook retry, dead-letter, consent, HMAC signing, SSRF checks and restart recovery. Live email was verified only in the 2026-12-04 authorized send; no live external webhook was sent.
- **The 20m → 5m → 1m hierarchy has a small real-data sample.** It is implemented and tested, but the chronological comparison covers two stored sessions and two enhanced simulated trades; no accuracy or profitability improvement is claimed.
- **The full test suite needs optional ML backends and was not completed in one pass.** A base install fails LSTM and gradient tests by design; install `.[prediction,lstm]` for a green run. Full `mypy src` retains one pre-existing forecasting error, and full Ruff reports legacy findings outside changed files.
- **Paper-only by design.** There is no broker integration and no real-money path.
- **Runtime data coverage is incomplete.** The full audit catalogue is not the default store; earlier acceptance data found 99 BSE instruments with no bar and 151 recent listings with short histories. Freshness must be checked before use.
- **Derivatives coverage is an official EOD snapshot.** There is no live option-chain or provider IV feed.
- **Model-derived IV.** Black-Scholes output is not an exchange-reported implied volatility.
- **EOD/delayed market data.** Quotes are observations at their timestamps; Yahoo/CoinGecko availability and rate limits are outside NovaMarket's control.
- **Internal reviews only.** Accessibility and security results are automated or internal, not certifications.
- **No investment advice.** Backtests and forecasts are research outputs, not promises.

## License and ownership

The package metadata declares a proprietary license. This documentation does not grant rights to redistribute the application or market data.
