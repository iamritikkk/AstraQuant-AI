"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import type { HoldingsData } from "@/lib/types/api";
import { formatPercent } from "@/lib/utils";

export function HoldingsTableWidget({ data }: { data: HoldingsData }) {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          Holdings
          <Badge variant="secondary">{data.total_holdings} positions</Badge>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[460px] pr-2">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-card text-left text-xs uppercase text-muted-foreground">
              <tr>
                <th className="py-2 pr-2">Symbol</th>
                <th className="py-2 pr-2">Sector</th>
                <th className="py-2 pr-2 text-right">Weight</th>
                <th className="py-2 pr-2 text-right">Qty</th>
              </tr>
            </thead>
            <tbody>
              {data.rows
                .slice()
                .sort((a, b) => b.weight - a.weight)
                .map((r) => (
                  <tr key={r.symbol} className="border-t">
                    <td className="py-2 pr-2 font-medium">{r.symbol}</td>
                    <td className="py-2 pr-2 text-muted-foreground">{r.sector ?? "—"}</td>
                    <td className="py-2 pr-2 text-right tabular-nums">{formatPercent(r.weight)}</td>
                    <td className="py-2 pr-2 text-right tabular-nums text-muted-foreground">
                      {r.quantity ?? "—"}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </ScrollArea>
      </CardContent>
    </Card>
  );
}
