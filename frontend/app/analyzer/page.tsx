"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/layout/AppShell";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { DynamicCanvas } from "@/components/canvas/DynamicCanvas";
import { CanvasTabs } from "@/components/canvas/CanvasTabs";
import { ProactiveInsightCard } from "@/components/insights/ProactiveInsightCard";
import { WhatIfRunner } from "@/components/canvas/WhatIfRunner";
import { PortfolioSummaryStrip } from "@/components/portfolio/PortfolioSummaryStrip";
import { usePortfolioStore } from "@/lib/store/portfolioStore";

export default function AnalyzerPage() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  const router = useRouter();

  React.useEffect(() => {
    if (!sessionId) router.replace("/");
  }, [sessionId, router]);

  if (!sessionId) {
    return null;
  }

  return (
    <AppShell className="space-y-4 py-4">
      <PortfolioSummaryStrip />
      <div className="grid h-[calc(100vh-11rem)] grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_minmax(0,0.9fr)]">
        <div className="min-h-[480px]">
          <ChatPanel />
        </div>
        <div className="flex min-h-[480px] flex-col gap-2 overflow-hidden">
          <CanvasTabs />
          <div className="min-h-0 flex-1 overflow-auto">
            <DynamicCanvas />
          </div>
        </div>
        <aside className="space-y-4 overflow-auto">
          <ProactiveInsightCard />
          <WhatIfRunner />
        </aside>
      </div>
    </AppShell>
  );
}
