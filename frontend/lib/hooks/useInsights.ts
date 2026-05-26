"use client";

import { useQuery } from "@tanstack/react-query";
import { getInsights } from "../api/insights";
import { usePortfolioStore } from "../store/portfolioStore";

export function useInsights() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  return useQuery({
    queryKey: ["insights", sessionId],
    queryFn: () => getInsights(sessionId as string),
    enabled: !!sessionId,
    staleTime: 60_000,
  });
}
