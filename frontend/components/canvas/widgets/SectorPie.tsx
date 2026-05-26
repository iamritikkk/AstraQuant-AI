"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { SectorData } from "@/lib/types/api";
import { formatPercent } from "@/lib/utils";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip, Legend } from "recharts";

const PALETTE = [
  "hsl(160 84% 45%)",
  "hsl(217 91% 60%)",
  "hsl(45 90% 60%)",
  "hsl(280 75% 60%)",
  "hsl(0 84% 60%)",
  "hsl(195 70% 50%)",
  "hsl(28 80% 55%)",
  "hsl(140 60% 50%)",
  "hsl(330 70% 55%)",
  "hsl(60 50% 55%)",
];

export function SectorPieWidget({ data }: { data: SectorData }) {
  const chartData = data.slices.map((s, i) => ({
    name: s.sector,
    value: Number((s.weight * 100).toFixed(2)),
    fill: PALETTE[i % PALETTE.length],
    symbols: s.symbols,
  }));

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Sector exposure
          <Badge variant="info">HHI {data.hhi.toFixed(2)}</Badge>
        </CardTitle>
        <CardDescription>
          Top sector: <strong>{data.top_sector}</strong> ({formatPercent(data.top_sector_weight)})
        </CardDescription>
      </CardHeader>
      <CardContent className="h-[440px]">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              innerRadius="55%"
              outerRadius="80%"
              paddingAngle={2}
              stroke="hsl(var(--card))"
            >
              {chartData.map((entry, i) => (
                <Cell key={i} fill={entry.fill} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                background: "hsl(var(--popover))",
                border: "1px solid hsl(var(--border))",
                borderRadius: "0.5rem",
                fontSize: "0.8125rem",
              }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const item = payload[0];
                const slice = item.payload as { name: string; value: number; symbols: string[] };
                return (
                  <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
                    <div className="flex items-center gap-2 font-medium">
                      <span
                        className="inline-block h-2 w-2 rounded-full"
                        style={{ background: item.color as string }}
                      />
                      {slice.name}
                    </div>
                    <div className="mt-1 tabular-nums text-muted-foreground">
                      {slice.value.toFixed(2)}% · {slice.symbols.length}{" "}
                      {slice.symbols.length === 1 ? "holding" : "holdings"}
                    </div>
                    {slice.symbols.length > 0 ? (
                      <div className="mt-1 max-w-[14rem] truncate text-[11px] text-muted-foreground">
                        {slice.symbols.join(", ")}
                      </div>
                    ) : null}
                  </div>
                );
              }}
            />
            <Legend formatter={(v: string) => <span className="text-xs">{v}</span>} />
          </PieChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
