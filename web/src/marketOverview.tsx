import { createContext, useContext, type ReactNode } from "react";
import type { ApiState } from "./hooks";

/**
 * One overview snapshot for the whole shell.
 *
 * NovaMarket's top bar already polls /market/overview. The Atrium and the
 * companion used to poll the same document again, so opening the extras tripled
 * the request count. The provider carries the shell's existing state down; it
 * does not fetch, poll or merge anything itself.
 */
const MarketOverviewContext = createContext<ApiState<any> | null>(null);

export function MarketOverviewProvider({
  value,
  children,
}: {
  value: ApiState<any>;
  children: ReactNode;
}) {
  return <MarketOverviewContext.Provider value={value}>{children}</MarketOverviewContext.Provider>;
}

export function useMarketOverview(): ApiState<any> {
  const value = useContext(MarketOverviewContext);
  if (!value) throw new Error("useMarketOverview must be used inside MarketOverviewProvider");
  return value;
}
