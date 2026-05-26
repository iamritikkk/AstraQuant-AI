"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Sparkles } from "lucide-react";
import { BenchmarkWidget } from "./widgets/BenchmarkChart";
import { CorrelationHeatmapWidget } from "./widgets/CorrelationHeatmap";
import { DrawdownWidget } from "./widgets/DrawdownChart";
import { HoldingsTableWidget } from "./widgets/HoldingsTable";
import { RiskSummaryWidget } from "./widgets/RiskSummaryCard";
import { SectorPieWidget } from "./widgets/SectorPie";
import { WhatIfWidget } from "./widgets/WhatIfPanel";
import { useCanvasStore } from "@/lib/store/canvasStore";
import { usePortfolioStore } from "@/lib/store/portfolioStore";
import type { HoldingsData } from "@/lib/types/api";

export function DynamicCanvas() {
  const payload = useCanvasStore((s) => s.payload);
  const portfolio = usePortfolioStore((s) => s.portfolio);

  // First-load default: no chat has happened yet but a portfolio is loaded.
  // Show the holdings table so the user can see exactly what they uploaded.
  if (!payload) {
    if (portfolio) {
      const holdingsData: HoldingsData = {
        rows: portfolio.holdings.map((h) => ({
          symbol: h.symbol,
          name: h.name,
          sector: h.sector,
          weight: h.weight,
          quantity: h.quantity,
        })),
        total_holdings: portfolio.holdings.length,
      };
      return <HoldingsTableWidget data={holdingsData} />;
    }
    return <EmptyCanvas />;
  }

  switch (payload.type) {
    case "risk_summary":
      return <RiskSummaryWidget data={payload.data} />;
    case "drawdown":
      return <DrawdownWidget data={payload.data} />;
    case "sector":
      return <SectorPieWidget data={payload.data} />;
    case "correlation":
      return <CorrelationHeatmapWidget data={payload.data} />;
    case "benchmark":
      return <BenchmarkWidget data={payload.data} />;
    case "holdings":
      return <HoldingsTableWidget data={payload.data} />;
    case "what_if":
      return <WhatIfWidget data={payload.data} />;
    default:
      return <EmptyCanvas />;
  }
}

function EmptyCanvas() {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Sparkles className="h-4 w-4 text-primary" /> Dynamic canvas
        </CardTitle>
      </CardHeader>
      <CardContent className="grid place-items-center text-center text-sm text-muted-foreground">
        <div className="max-w-sm py-12">
          <p>
            Charts and metrics will appear here as you chat. Try asking about{" "}
            <em>risk vs Nifty 50</em>, <em>sector diversification</em>, or run a what-if.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
