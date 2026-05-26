"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { BenchmarkData } from "@/lib/types/api";
import { formatNumber, formatPercent, shortDate } from "@/lib/utils";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Legend,
} from "recharts";

export function BenchmarkWidget({ data }: { data: BenchmarkData }) {
  const chartData = data.series.map((p) => ({
    date: p.date,
    Portfolio: Number(p.portfolio.toFixed(2)),
    [data.benchmark_label]: Number(p.benchmark.toFixed(2)),
  }));

  const gap = data.portfolio_return - data.benchmark_return;
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          vs {data.benchmark_label}
          <Badge variant={gap >= 0 ? "success" : "warning"}>
            {gap >= 0 ? "+" : ""}
            {formatPercent(gap, 1)} relative
          </Badge>
        </CardTitle>
        <CardDescription>
          Lookback {data.lookback_days}d · α {formatPercent(data.alpha, 1)} · β {formatNumber(data.beta)} · TE{" "}
          {formatPercent(data.tracking_error, 1)}
        </CardDescription>
      </CardHeader>
      <CardContent className="h-[420px]">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
            <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" />
            <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => shortDate(d)} minTickGap={32} />
            <YAxis tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
            <Tooltip
              contentStyle={{ background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))" }}
              labelFormatter={(l) => shortDate(String(l))}
            />
            <Legend />
            <Line type="monotone" dataKey="Portfolio" stroke="hsl(160 84% 45%)" strokeWidth={2} dot={false} />
            <Line
              type="monotone"
              dataKey={data.benchmark_label}
              stroke="hsl(217 91% 60%)"
              strokeWidth={2}
              dot={false}
              strokeDasharray="5 4"
            />
          </LineChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
