"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { RiskSummaryData } from "@/lib/types/api";
import { formatNumber, formatPercent } from "@/lib/utils";
import { Activity, Gauge, ShieldAlert, TrendingDown, TrendingUp } from "lucide-react";

export function RiskSummaryWidget({ data }: { data: RiskSummaryData }) {
  const metrics = [
    {
      label: "Annualized return",
      value: formatPercent(data.annual_return),
      icon: <TrendingUp className="h-4 w-4 text-emerald-500" />,
    },
    {
      label: "Annualized volatility",
      value: formatPercent(data.annual_volatility),
      icon: <Activity className="h-4 w-4 text-amber-500" />,
    },
    {
      label: "Sharpe ratio",
      value: formatNumber(data.sharpe_ratio),
      icon: <Gauge className="h-4 w-4 text-sky-500" />,
    },
    {
      label: "Max drawdown",
      value: formatPercent(data.max_drawdown),
      icon: <TrendingDown className="h-4 w-4 text-rose-500" />,
    },
    {
      label: "VaR (95%, 1D)",
      value: data.var_95 != null ? formatPercent(data.var_95) : "—",
      icon: <ShieldAlert className="h-4 w-4 text-rose-500" />,
    },
  ];

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>Risk summary</CardTitle>
        <CardDescription>
          Last {data.lookback_days} trading days · {data.symbols_used.length || "—"} symbols
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
          {metrics.map((m) => (
            <div key={m.label} className="rounded-lg border bg-background p-4">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                {m.icon}
                {m.label}
              </div>
              <p className="mt-2 text-2xl font-semibold tabular-nums">{m.value}</p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
