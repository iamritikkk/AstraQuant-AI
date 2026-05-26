"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import type { CorrelationData } from "@/lib/types/api";

function colorFor(value: number): string {
  // Blue (-1) -> white (0) -> red (+1).
  const v = Math.max(-1, Math.min(1, value));
  if (v >= 0) {
    const intensity = Math.round(v * 255);
    return `rgb(${intensity}, ${Math.round(intensity * 0.25)}, ${Math.round(intensity * 0.25)})`;
  }
  const intensity = Math.round(Math.abs(v) * 255);
  return `rgb(${Math.round(intensity * 0.25)}, ${Math.round(intensity * 0.25)}, ${intensity})`;
}

export function CorrelationHeatmapWidget({ data }: { data: CorrelationData }) {
  const n = data.symbols.length;
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Correlation matrix
          <Badge variant="info">avg {data.average_correlation.toFixed(2)}</Badge>
        </CardTitle>
        <CardDescription>
          Pairwise Pearson over last {data.lookback_days} trading days
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-auto">
          <table className="border-separate border-spacing-0 text-xs">
            <thead>
              <tr>
                <th className="sticky left-0 z-10 bg-card p-1.5" />
                {data.symbols.map((s) => (
                  <th key={s} className="rotate-[-30deg] whitespace-nowrap p-1.5 text-left font-medium text-muted-foreground">
                    {s}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.matrix.map((row, i) => (
                <tr key={data.symbols[i]}>
                  <th className="sticky left-0 z-10 whitespace-nowrap bg-card pr-2 text-right font-medium text-muted-foreground">
                    {data.symbols[i]}
                  </th>
                  {row.map((v, j) => (
                    <td
                      key={`${i}-${j}`}
                      className="h-8 w-10 border border-background text-center font-mono text-[10px] tabular-nums"
                      style={{
                        background: colorFor(v),
                        color: Math.abs(v) > 0.5 ? "white" : "hsl(var(--foreground))",
                      }}
                      title={`${data.symbols[i]} vs ${data.symbols[j]} = ${v.toFixed(2)}`}
                    >
                      {v.toFixed(2)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {n > 1 && (
          <p className="mt-3 text-xs text-muted-foreground">
            Red = positively correlated, blue = negatively correlated, neutral near zero.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
