"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { WhatIfData } from "@/lib/types/api";
import { formatNumber, formatPercent } from "@/lib/utils";
import { ArrowDown, ArrowUp, Minus } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

function deltaIcon(d: number | null) {
  if (d == null || d === 0) return <Minus className="h-3.5 w-3.5 text-muted-foreground" />;
  return d > 0 ? <ArrowUp className="h-3.5 w-3.5 text-emerald-500" /> : <ArrowDown className="h-3.5 w-3.5 text-rose-500" />;
}

export function WhatIfWidget({ data }: { data: WhatIfData }) {
  const sectorRows = (() => {
    const map = new Map<string, { sector: string; Before: number; After: number }>();
    data.sector_before.forEach((s) => map.set(s.sector, { sector: s.sector, Before: s.weight * 100, After: 0 }));
    data.sector_after.forEach((s) => {
      const ex = map.get(s.sector);
      if (ex) ex.After = s.weight * 100;
      else map.set(s.sector, { sector: s.sector, Before: 0, After: s.weight * 100 });
    });
    return Array.from(map.values()).sort((a, b) => b.After + b.Before - (a.After + a.Before));
  })();

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          What-if simulation
          <Badge variant="info">{Object.keys(data.after_weights).length} positions</Badge>
        </CardTitle>
        <CardDescription>Hypothetical rebalance versus current portfolio.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {data.metrics.map((m) => (
            <div key={m.label} className="rounded-lg border bg-background p-3">
              <p className="text-xs text-muted-foreground">{m.label}</p>
              <div className="mt-1 flex items-center justify-between gap-2">
                <p className="text-sm text-muted-foreground tabular-nums">
                  {m.label.toLowerCase().includes("ratio") || m.label.toLowerCase().includes("beta")
                    ? formatNumber(m.before)
                    : formatPercent(m.before)}{" "}
                  →
                </p>
                <div className="flex items-center gap-1">
                  {deltaIcon(m.delta)}
                  <p className="text-lg font-semibold tabular-nums">
                    {m.label.toLowerCase().includes("ratio") || m.label.toLowerCase().includes("beta")
                      ? formatNumber(m.after)
                      : formatPercent(m.after)}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>

        <div>
          <p className="mb-1 text-xs font-medium uppercase text-muted-foreground">Sector allocation</p>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sectorRows} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
                <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" />
                <XAxis dataKey="sector" tick={{ fontSize: 10 }} interval={0} angle={-25} textAnchor="end" height={70} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ background: "hsl(var(--popover))", border: "1px solid hsl(var(--border))" }}
                  formatter={(v: number) => `${v.toFixed(1)}%`}
                />
                <Legend />
                <Bar dataKey="Before" fill="hsl(217 33% 50%)" radius={[4, 4, 0, 0]} />
                <Bar dataKey="After" fill="hsl(160 84% 45%)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
