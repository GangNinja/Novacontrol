import {
  Activity,
  ArrowLeftRight,
  Bell,
  BookOpen,
  Brain,
  BrainCircuit,
  BriefcaseBusiness,
  CalendarClock,
  ChartNoAxesCombined,
  ChartPie,
  Coins,
  Eye,
  FileSearch,
  FlaskConical,
  Gauge,
  HeartPulse,
  History,
  LayoutDashboard,
  Layers3,
  ListChecks,
  Network,
  Newspaper,
  Radar,
  ReceiptText,
  Settings2,
  SlidersHorizontal,
  Server,
  ShieldCheck,
  Target,
  TrendingUp,
  WalletCards,
  Waypoints,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type NavItem = {
  id: string;
  label: string;
  icon: LucideIcon;
  keywords?: string;
};

export type NavGroup = {
  label: string;
  items: NavItem[];
};

export type Workspace = {
  id: string;
  label: string;
  icon: LucideIcon;
  defaultPage: string;
  pages: NavItem[];
};

/**
 * The product is navigated by workspace, not by every backend screen.
 *
 * Nine workspace entries stay visible in the sidebar.  Screens that belong to
 * the same user task live in the workspace's secondary navigation, so all
 * existing capabilities remain reachable without a 40-button sidebar.
 */
export const WORKSPACES: Workspace[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    icon: LayoutDashboard,
    defaultPage: "dashboard",
    pages: [
      { id: "dashboard", label: "Overview", icon: LayoutDashboard },
      { id: "atrium", label: "Atrium", icon: Network, keywords: "isometric map facility ingestion forecast risk paper audit" },
      { id: "market", label: "Market Overview", icon: ChartNoAxesCombined },
    ],
  },
  {
    id: "markets",
    label: "Markets",
    icon: ChartNoAxesCombined,
    defaultPage: "rankings",
    pages: [
      { id: "rankings", label: "Top 20 / Bottom 20", icon: TrendingUp, keywords: "ranking universe top bottom nse bse selection" },
      { id: "orderblock", label: "OrderBlock", icon: Layers3, keywords: "order block structure liquidity" },
      { id: "tradingwatch", label: "TradingWatch", icon: Activity, keywords: "momentum heatmap replay watchlist" },
      { id: "watchlists", label: "Watchlists", icon: ListChecks },
    ],
  },
  {
    id: "research",
    label: "Research & Predictions",
    icon: FlaskConical,
    defaultPage: "predictionworkspace",
    pages: [
      { id: "predictionworkspace", label: "Prediction Workspace", icon: TrendingUp, keywords: "prediction workspace predicted price horizon instrument" },
      { id: "forecasts", label: "Forecasts", icon: TrendingUp },
      { id: "predictionintel", label: "Prediction Intelligence", icon: Network, keywords: "dashboard explainability model comparison uncertainty lifecycle regimes agents evidence replay" },
      { id: "forecastoptimization", label: "Forecast Optimization", icon: TrendingUp, keywords: "forecast optimization selection calibration uncertainty disagreement drift degradation reliability fallback weights" },
      { id: "evaluation", label: "Prediction Evaluation", icon: FlaskConical, keywords: "backtest accuracy calibration regime walk-forward" },
      { id: "financialresearch", label: "Financial Research", icon: FileSearch, keywords: "company fundamentals statements valuation news events peers thesis evidence" },
      { id: "multiagent", label: "Multi-Agent Intelligence", icon: Network, keywords: "agents coordinator evidence conflict research recommendation" },
    ],
  },
  {
    id: "trading",
    label: "Trading",
    icon: ArrowLeftRight,
    defaultPage: "manualtrading",
    pages: [
      { id: "manualtrading", label: "Manual Trading", icon: ArrowLeftRight, keywords: "manual buy sell paper order ticket" },
      { id: "paper", label: "Paper Trading", icon: Gauge },
      { id: "strategies", label: "Strategies", icon: Target },
      { id: "risk", label: "Risk Management", icon: ShieldCheck },
      { id: "backtesting", label: "Backtesting", icon: ChartNoAxesCombined },
    ],
  },
  {
    id: "portfolio",
    label: "Portfolio",
    icon: BriefcaseBusiness,
    defaultPage: "wallet",
    pages: [
      { id: "wallet", label: "NovaCoin Wallet", icon: WalletCards },
      { id: "portfolios/short", label: "Day Trading", icon: BriefcaseBusiness },
      { id: "portfolios/medium", label: "Swing Trading", icon: Waypoints },
      { id: "portfolios/long", label: "Long-Term", icon: ChartNoAxesCombined },
      { id: "portfoliomanagement", label: "Autonomous Management", icon: BriefcaseBusiness, keywords: "portfolio management positions opportunities capital cash exposure rebalancing decisions autonomy" },
      { id: "riskintelligence", label: "Risk Intelligence", icon: ShieldCheck, keywords: "risk intelligence concentration correlation volatility drawdown liquidity var cvar scenarios stress alerts recommendations" },
      { id: "analytics", label: "Analytics", icon: ChartPie },
      { id: "optimization", label: "Optimization", icon: SlidersHorizontal, keywords: "capital allocation weights covariance diversification rebalancing scenarios backtest" },
      { id: "transactions", label: "Transactions", icon: ReceiptText },
      { id: "ledger", label: "Ledger", icon: BookOpen },
    ],
  },
  {
    id: "automation",
    label: "Strategies & Automation",
    icon: ShieldCheck,
    defaultPage: "autonomy",
    pages: [
      { id: "autonomy", label: "Autonomy", icon: ShieldCheck },
      { id: "shadow", label: "Shadow Mode", icon: Eye },
      { id: "learning", label: "Adaptive Learning", icon: Brain },
      { id: "adaptive", label: "Adaptive Intelligence", icon: Brain, keywords: "market regime drift suitability degradation retraining adaptation" },
      { id: "rlresearch", label: "RL Research", icon: FlaskConical, keywords: "reinforcement learning environment simulation experience replay" },
      { id: "rewards", label: "Reward Evaluation", icon: FlaskConical, keywords: "reward policy evaluation baseline attribution simulation" },
      { id: "rltraining", label: "RL Training", icon: BrainCircuit, keywords: "reinforcement learning dqn training checkpoint hyperparameter policy artifact" },
    ],
  },
  {
    id: "data",
    label: "Data & Intelligence",
    icon: Radar,
    defaultPage: "discovery",
    pages: [
      { id: "discovery", label: "Asset Discovery", icon: Radar },
      { id: "events", label: "Market Events", icon: Newspaper },
      { id: "eventintelligence", label: "Event Intelligence", icon: CalendarClock, keywords: "event intelligence verified events earnings macro relevance impact warnings outcomes" },
    ],
  },
  {
    id: "notifications",
    label: "Notifications",
    icon: Bell,
    defaultPage: "notifications",
    pages: [
      { id: "notifications", label: "Notifications", icon: Bell },
      { id: "activity", label: "Activity and Audit", icon: Activity },
    ],
  },
  {
    id: "system",
    label: "Settings & System",
    icon: Settings2,
    defaultPage: "settings",
    pages: [
      { id: "settings", label: "Settings", icon: Settings2 },
      { id: "service", label: "Service", icon: Server },
      { id: "health", label: "System Health", icon: HeartPulse },
    ],
  },
];

/** Flat list used by the command palette and route search. */
export const ALL_NAV_ITEMS = WORKSPACES.flatMap((workspace) => workspace.pages);

/** Compatibility export for display code that only needs one flat group. */
export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Workspaces",
    items: WORKSPACES.map((workspace) => ({
      id: workspace.id,
      label: workspace.label,
      icon: workspace.icon,
    })),
  },
];

/**
 * A portfolio route section as the same horizon slug the page content uses.
 *
 * `#/portfolios/swing` is a valid deep link for the medium-term book. It must
 * resolve to the Portfolio workspace, not fall back to Dashboard because the
 * nav id happens to be `portfolios/medium`. Sharing `horizonSlug` keeps the tab
 * bar and the page content on one alias set.
 */
export function portfolioSectionId(section: string): string {
  // Mirrors lib.horizonSlug (importing it would break the Node test loader);
  // the parity assertion in wallet-overview.test.ts pins the two together.
  const text = String(section || "").trim().toLowerCase();
  if (text.startsWith("short") || text === "day") return "short";
  if (text.startsWith("medium") || text.startsWith("swing")) return "medium";
  if (text.startsWith("long")) return "long";
  return text || "short";
}

export function activePageId(page: string, section: string): string {
  return page === "portfolios"
    ? `portfolios/${portfolioSectionId(section)}`
    : page;
}

export function workspaceForPage(page: string, section: string): Workspace {
  const active = activePageId(page, section);
  return (
    WORKSPACES.find((workspace) =>
      workspace.pages.some((item) => item.id === active),
    ) ||
    // A portfolio route always belongs to the Portfolio workspace, even for an
    // unknown horizon; it never silently becomes a Dashboard tab.
    (page === "portfolios"
      ? WORKSPACES.find((workspace) => workspace.id === "portfolio")
      : undefined) ||
    WORKSPACES[0]
  );
}

export const ROUTE_TITLES: Record<string, string> = {
  dashboard: "Dashboard",
  atrium: "Atrium",
  market: "Market Overview",
  orderblock: "OrderBlock",
  tradingwatch: "TradingWatch",
  rankings: "Top 20 / Bottom 20",
  manualtrading: "Manual Trading",
  watchlists: "Watchlists",
  events: "Market Events",
  eventintelligence: "Event Intelligence",
  discovery: "Asset Discovery",
  forecasts: "Forecasts",
  predictionworkspace: "Prediction Workspace",
  predictionintel: "Prediction Intelligence",
  forecastoptimization: "Forecast Optimization",
  evaluation: "Prediction Evaluation",
  "portfolios/short": "Day Trading Portfolio",
  "portfolios/medium": "Swing Trading Portfolio",
  "portfolios/long": "Long-Term Portfolio",
  portfoliomanagement: "Portfolio Management",
  riskintelligence: "Risk Intelligence",
  analytics: "Portfolio Analytics",
  strategies: "Strategies",
  risk: "Risk Management",
  paper: "Paper Trading",
  backtesting: "Backtesting",
  rlresearch: "RL Research",
  rewards: "Reward & Policy Evaluation",
  rltraining: "RL Training & Optimisation",
  adaptive: "Adaptive Intelligence",
  multiagent: "Multi-Agent Intelligence",
  optimization: "Portfolio Optimization",
  financialresearch: "Financial Research",
  shadow: "Shadow Mode",
  learning: "Adaptive Learning",
  wallet: "NovaCoin Wallet",
  transactions: "Transaction History",
  ledger: "Ledger",
  autonomy: "Autonomy",
  service: "Service",
  notifications: "Notifications",
  activity: "Activity and Audit",
  health: "System Health",
  settings: "Settings",
};

export function titleForRoute(page: string, section: string): string {
  if (page === "portfolios") {
    return (
      ROUTE_TITLES[`portfolios/${portfolioSectionId(section)}`] || "Portfolio"
    );
  }
  return ROUTE_TITLES[page] || "NovaMarket";
}

export const UTILITY_ICONS = { ArrowLeftRight, Coins, History, ReceiptText };
