"use client";

import * as React from "react";
import { Loader2, Wand2 } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";
import { runSimulation } from "@/lib/api/analysis";
import { useCanvasStore } from "@/lib/store/canvasStore";
import { usePortfolioStore } from "@/lib/store/portfolioStore";

export function WhatIfRunner() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  const portfolio = usePortfolioStore((s) => s.portfolio);
  const setCanvas = useCanvasStore((s) => s.setPayload);

  const [symbol, setSymbol] = React.useState("");
  const [weight, setWeight] = React.useState("");
  const [pending, setPending] = React.useState(false);

  const submit = async () => {
    if (!sessionId) return;
    const wn = Number(weight);
    if (!symbol.trim() || Number.isNaN(wn) || wn < 0 || wn > 1) {
      toast.error("Enter a symbol and a weight between 0 and 1.");
      return;
    }
    setPending(true);
    try {
      const env = await runSimulation({
        session_id: sessionId,
        changes: [{ symbol: symbol.trim().toUpperCase(), new_weight: wn }],
      });
      if (!env.ok || !env.data) {
        throw new Error(env.error?.message || "Simulation failed");
      }
      setCanvas({ type: "what_if", data: env.data as never });
      toast.success("Simulation complete");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Simulation failed";
      toast.error(msg);
    } finally {
      setPending(false);
    }
  };

  if (!portfolio) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Wand2 className="h-4 w-4 text-primary" /> Quick what-if
        </CardTitle>
        <CardDescription>Override one symbol&apos;s weight; the rest re-normalize.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-3 gap-2">
          <div className="col-span-2 space-y-1">
            <Label className="text-xs">Symbol</Label>
            <Input
              placeholder="e.g. GOLDBEES"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label className="text-xs">New weight</Label>
            <Input
              placeholder="0.10"
              value={weight}
              onChange={(e) => setWeight(e.target.value)}
              inputMode="decimal"
            />
          </div>
        </div>
        <Button onClick={submit} disabled={pending} size="sm" className="w-full">
          {pending ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Running...
            </>
          ) : (
            "Run simulation"
          )}
        </Button>
      </CardContent>
    </Card>
  );
}
