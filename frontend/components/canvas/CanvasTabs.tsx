"use client";

import * as React from "react";
import {
  Activity,
  BarChart3,
  Briefcase,
  LineChart,
  PieChart,
  Sparkles,
  TableProperties,
  TrendingDown,
} from "lucide-react";

import { cn } from "@/lib/utils";
import { useCanvasStore } from "@/lib/store/canvasStore";
import { usePortfolioStore } from "@/lib/store/portfolioStore";
import type { CanvasPayload } from "@/lib/types/api";

type CanvasType = NonNullable<CanvasPayload>["type"];
type TabKey = CanvasType | "holdings";

const LABELS: Record<TabKey, string> = {
  holdings: "Holdings",
  risk_summary: "Risk",
  sector: "Sectors",
  drawdown: "Drawdown",
  benchmark: "vs Benchmark",
  correlation: "Correlation",
  what_if: "What-if",
};

const ICONS: Record<TabKey, React.ComponentType<{ className?: string }>> = {
  holdings: TableProperties,
  risk_summary: Activity,
  sector: PieChart,
  drawdown: TrendingDown,
  benchmark: BarChart3,
  correlation: LineChart,
  what_if: Sparkles,
};

/**
 * Compact tab strip above the canvas. Each tab corresponds to a canvas view
 * the user has either always (holdings) or has generated at least once in
 * this session. Clicking a tab swaps the canvas instantly — no API call.
 */
export function CanvasTabs() {
  const payload = useCanvasStore((s) => s.payload);
  const history = useCanvasStore((s) => s.history);
  const showFromHistory = useCanvasStore((s) => s.showFromHistory);
  const portfolio = usePortfolioStore((s) => s.portfolio);

  if (!portfolio) return null;

  const active: TabKey = payload?.type ?? "holdings";

  // Always offer holdings; then list every type the user has generated.
  const tabs: TabKey[] = [
    "holdings",
    ...(Object.keys(history) as CanvasType[]),
  ];

  if (tabs.length === 1) {
    // Only holdings available — no point showing a single-tab strip.
    return (
      <div className="flex items-center gap-2 px-1 text-xs text-muted-foreground">
        <Briefcase className="h-3.5 w-3.5" />
        <span>Showing your holdings. Ask a question to load a chart.</span>
      </div>
    );
  }

  return (
    <div
      role="tablist"
      aria-label="Canvas views"
      className="flex flex-wrap gap-1.5 rounded-lg border bg-card/50 p-1.5"
    >
      {tabs.map((t) => {
        const Icon = ICONS[t];
        const isActive = t === active;
        return (
          <button
            key={t}
            role="tab"
            aria-selected={isActive}
            onClick={() => showFromHistory(t)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors",
              isActive
                ? "bg-primary text-primary-foreground shadow-sm"
                : "text-muted-foreground hover:bg-muted hover:text-foreground"
            )}
          >
            <Icon className="h-3.5 w-3.5" />
            {LABELS[t]}
          </button>
        );
      })}
    </div>
  );
}
