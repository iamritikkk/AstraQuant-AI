"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { DrawdownData } from "@/lib/types/api";
import { formatPercent, shortDate } from "@/lib/utils";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function DrawdownWidget({ data }: { data: DrawdownData }) {
  const chartData = data.series.map((p) => ({
    date: p.date,
    drawdown: Number((p.drawdown * 100).toFixed(2)),
  }));

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Drawdown
          <Badge variant="destructive">{formatPercent(data.max_drawdown, 1)}</Badge>
        </CardTitle>
        <CardDescription>
          Peak {shortDate(data.peak_date)} → trough {shortDate(data.trough_date)}
          {data.recovery_date ? ` • recovered ${shortDate(data.recovery_date)}` : " • not recovered"}
        </CardDescription>
      </CardHeader>
      <CardContent className="h-[420px]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="ddGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="hsl(0 84% 60%)" stopOpacity={0.35} />
                <stop offset="100%" stopColor="hsl(0 84% 60%)" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11 }}
              tickFormatter={(d) => shortDate(d)}
              minTickGap={32}
            />
            <YAxis
              tick={{ fontSize: 11 }}
              tickFormatter={(v) => `${v}%`}
              domain={["auto", 0]}
            />
            <Tooltip
              contentStyle={{ background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))" }}
              formatter={(v: number) => [`${v.toFixed(2)}%`, "Drawdown"]}
              labelFormatter={(l) => shortDate(String(l))}
            />
            <Area
              type="monotone"
              dataKey="drawdown"
              stroke="hsl(0 84% 60%)"
              fill="url(#ddGrad)"
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
