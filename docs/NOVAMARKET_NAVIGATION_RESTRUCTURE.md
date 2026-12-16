# NovaMarket Navigation Restructure

Status: **IMPLEMENTED IN CODE — BUILD PASSED; VISUAL REVIEW NOT PERFORMED**  
Audit timestamp: 2026-12-02T08:41:17Z  
Changed files: `web/src/nav.ts`, `web/src/App.tsx`, `web/src/styles.css`

## 1. Problem

Before this pass, `web/src/nav.ts` exposed **44 page entries under 7 group
labels**, and `App.tsx` rendered every page as a flat sidebar button. The
sidebar was a list of backend screens rather than a map of user tasks.

## 2. Result

The sidebar now exposes **nine workspaces**. Each workspace has one level of
contextual tabs above the page content. Every previous page remains reachable;
no route, page component or backend capability was deleted.

| Workspace | Purpose | Default page | Tabs |
|---|---|---|---|
| **Dashboard** | Overall market and desk state | `dashboard` | Overview, Atrium, Market Overview |
| **Markets** | Discovery, ranking and market structure | `rankings` | Top 20 / Bottom 20, OrderBlock, TradingWatch, Watchlists |
| **Research & Predictions** | Models, forecasts and evidence | `predictionworkspace` | Prediction Workspace, Forecasts, Prediction Intelligence, Forecast Optimization, Prediction Evaluation, Financial Research, Multi-Agent Intelligence |
| **Trading** | Manual and automated paper execution | `manualtrading` | Manual Trading, Paper Trading, Strategies, Risk Management, Backtesting |
| **Portfolio** | One cash view, holdings, P&L and books | `wallet` | NovaCoin Wallet, Day Trading, Swing Trading, Long-Term, Autonomous Management, Risk Intelligence, Analytics, Optimization, Transactions, Ledger |
| **Strategies & Automation** | Runtime, shadow/learning and RL | `autonomy` | Autonomy, Shadow Mode, Adaptive Learning, Adaptive Intelligence, RL Research, Reward Evaluation, RL Training |
| **Data & Intelligence** | Events and discovery inputs | `discovery` | Asset Discovery, Market Events, Event Intelligence |
| **Notifications** | Delivery and audit trail | `notifications` | Notifications, Activity and Audit |
| **Settings & System** | Configuration, service and health | `settings` | Settings, Service, System Health |

The sidebar's active state follows the workspace, not the individual page. The
workspace tab row shows which page is active and is horizontally scrollable on
narrow screens.

## 3. Old-to-new mapping

Every old sidebar entry is listed exactly once below.

| Old group | Old button | New workspace | New tab |
|---|---|---|---|
| Overview | Dashboard | Dashboard | Overview |
| Overview | Atrium | Dashboard | Atrium |
| Overview | Market Overview | Dashboard | Market Overview |
| Trading desks | OrderBlock | Markets | OrderBlock |
| Trading desks | TradingWatch | Markets | TradingWatch |
| Trading desks | Top 20 / Bottom 20 | Markets | Top 20 / Bottom 20 |
| Trading desks | Manual Trading | Trading | Manual Trading |
| Intelligence | Market Events | Data & Intelligence | Market Events |
| Intelligence | Event Intelligence | Data & Intelligence | Event Intelligence |
| Intelligence | Asset Discovery | Data & Intelligence | Asset Discovery |
| Intelligence | Watchlists | Markets | Watchlists |
| Intelligence | Forecasts | Research & Predictions | Forecasts |
| Intelligence | Prediction Workspace | Research & Predictions | Prediction Workspace |
| Intelligence | Prediction Intelligence | Research & Predictions | Prediction Intelligence |
| Intelligence | Forecast Optimization | Research & Predictions | Forecast Optimization |
| Intelligence | Prediction Evaluation | Research & Predictions | Prediction Evaluation |
| Portfolio Management | Day Trading Portfolio | Portfolio | Day Trading |
| Portfolio Management | Swing Trading Portfolio | Portfolio | Swing Trading |
| Portfolio Management | Long-Term Portfolio | Portfolio | Long-Term |
| Portfolio Management | Autonomous Management | Portfolio | Autonomous Management |
| Portfolio Management | Risk Intelligence | Portfolio | Risk Intelligence |
| Portfolio Management | Portfolio Analytics | Portfolio | Analytics |
| Trading Intelligence | Strategies | Trading | Strategies |
| Trading Intelligence | Risk Management | Trading | Risk Management |
| Trading Intelligence | Paper Trading | Trading | Paper Trading |
| Trading Intelligence | Backtesting | Trading | Backtesting |
| Trading Intelligence | RL Research | Strategies & Automation | RL Research |
| Trading Intelligence | Reward Evaluation | Strategies & Automation | Reward Evaluation |
| Trading Intelligence | RL Training | Strategies & Automation | RL Training |
| Trading Intelligence | Adaptive Intelligence | Strategies & Automation | Adaptive Intelligence |
| Trading Intelligence | Multi-Agent Intelligence | Research & Predictions | Multi-Agent Intelligence |
| Trading Intelligence | Portfolio Optimization | Portfolio | Optimization |
| Trading Intelligence | Financial Research | Research & Predictions | Financial Research |
| Trading Intelligence | Shadow Mode | Strategies & Automation | Shadow Mode |
| Trading Intelligence | Adaptive Learning | Strategies & Automation | Adaptive Learning |
| Financial Records | NovaCoin Wallet | Portfolio | NovaCoin Wallet |
| Financial Records | Transaction History | Portfolio | Transactions |
| Financial Records | Ledger | Portfolio | Ledger |
| System | Autonomy | Strategies & Automation | Autonomy |
| System | Service | Settings & System | Service |
| System | Notifications | Notifications | Notifications |
| System | Activity and Audit | Notifications | Activity and Audit |
| System | System Health | Settings & System | System Health |
| System | Settings | Settings & System | Settings |

No capability was removed. No old route was deleted.

## 4. Labels changed

| Old label | New label | Why |
|---|---|---|
| Day Trading Portfolio | Day Trading | The workspace already says Portfolio; shorter tab. |
| Swing Trading Portfolio | Swing Trading | Same. |
| Long-Term Portfolio | Long-Term | Same. |
| Portfolio Analytics | Analytics | Same. |
| Transaction History | Transactions | Clear in the Portfolio workspace. |
| Reward Evaluation | Reward Evaluation | Route title remains “Reward & Policy Evaluation.” |
| RL Training | RL Training | Route title remains “RL Training & Optimisation.” |

## 5. Implementation notes

- `WORKSPACES` is the authoritative product map: id, label, icon, default page
  and pages.
- `ALL_NAV_ITEMS` remains a flat list for the command palette/route search.
- `workspaceForPage(page, section)` resolves portfolio subroutes such as
  `portfolios/short`.
- `WorkspaceTabs` renders only when a workspace has more than one page.
- `ROUTE_TITLES` now includes `manualtrading` and `predictionworkspace`, which
  previously fell back to “NovaMarket.”
- Styling is in `styles.css` under `.workspace-tabs` / `.workspace-tab`; the row
  scrolls horizontally and hides its caption on small screens.

## 6. What is not done

- **No screens were merged.** This pass reduced the primary sidebar from 44 flat
  buttons to 9 workspaces, but the Portfolio workspace still has 10 contextual
  tabs and Research has 7. Further consolidation is possible, but it requires
  deciding which capabilities are genuinely duplicate; deleting screens without
  that review would violate the brief.
- **Visual review was not performed.** The production build and TypeScript
  compile pass, but the page was not opened in a browser at desktop/mobile
  widths during this pass.
- **Command palette search** still searches every page, which is intended.
- **Breadcrumb** still shows `NovaMarket / page` rather than workspace / page
  (tracked as NM-PW-NAV-002).
- **Deep links** continue to work because page ids did not change.

## 7. Verification

| Check | Result |
|---|---|
| `cd web && npm run build` | passed (`tsc -b` + Vite) |
| All 44 old entries mapped | by static table above |
| Missing page titles | fixed for Manual Trading and Prediction Workspace |
| Rendered desktop/mobile inspection | **not performed** |
| Click-through of every tab | **not performed** |
