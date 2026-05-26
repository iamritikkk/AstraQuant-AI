"use client";

import Link from "next/link";
import { LineChart, RotateCcw, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useClearPortfolio } from "@/lib/hooks/usePortfolio";
import { usePortfolioStore } from "@/lib/store/portfolioStore";
import { useChatStore } from "@/lib/store/chatStore";
import { useCanvasStore } from "@/lib/store/canvasStore";
import { toast } from "sonner";

export function AppHeader() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  const portfolio = usePortfolioStore((s) => s.portfolio);
  const resetChat = useChatStore((s) => s.reset);
  const clearCanvas = useCanvasStore((s) => s.clear);
  const clear = useClearPortfolio();

  const handleReset = async () => {
    try {
      await clear.mutateAsync(sessionId);
    } catch {
      // best effort; cleared locally either way
    }
    resetChat();
    clearCanvas();
    toast.success("Session cleared");
  };

  return (
    <header className="sticky top-0 z-30 w-full border-b bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container flex h-14 items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2">
          <span className="grid h-8 w-8 place-items-center rounded-lg bg-primary text-primary-foreground">
            <LineChart className="h-4 w-4" />
          </span>
          <span className="flex items-baseline gap-1.5 font-semibold tracking-tight">
            AstraQuant
            <span className="text-muted-foreground font-normal">Portfolio Analyzer</span>
          </span>
          <Badge variant="outline" className="ml-2 hidden gap-1 md:inline-flex">
            <Sparkles className="h-3 w-3" /> Agent
          </Badge>
        </Link>
        <div className="flex items-center gap-3 text-sm">
          {portfolio && (
            <span className="hidden text-muted-foreground md:inline">
              {portfolio.holdings.length} holdings • session {sessionId?.slice(0, 8)}
            </span>
          )}
          {sessionId && (
            <Button variant="ghost" size="sm" onClick={handleReset}>
              <RotateCcw className="mr-2 h-4 w-4" />
              Reset
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
