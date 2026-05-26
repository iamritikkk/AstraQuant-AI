"use client";

import { AlertTriangle, Info, ShieldAlert } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useInsights } from "@/lib/hooks/useInsights";
import { useChat } from "@/lib/hooks/useChat";
import { cn } from "@/lib/utils";

const ICONS = {
  critical: <ShieldAlert className="h-4 w-4 text-rose-500" />,
  warning: <AlertTriangle className="h-4 w-4 text-amber-500" />,
  info: <Info className="h-4 w-4 text-sky-500" />,
};

const VARIANTS = {
  critical: "destructive" as const,
  warning: "warning" as const,
  info: "info" as const,
};

export function ProactiveInsightCard() {
  const insights = useInsights();
  const chat = useChat();

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <ShieldAlert className="h-4 w-4 text-primary" /> Proactive insights
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {insights.isLoading && (
          <>
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
          </>
        )}
        {insights.error && (
          <p className="text-sm text-muted-foreground">Could not load insights right now.</p>
        )}
        {insights.data?.insights.length === 0 && (
          <p className="text-sm text-muted-foreground">No alerts. Your portfolio looks balanced.</p>
        )}
        {insights.data?.insights.map((i) => (
          <div
            key={i.code}
            className={cn(
              "rounded-lg border p-3",
              i.severity === "critical" && "border-rose-500/40",
              i.severity === "warning" && "border-amber-500/40"
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-start gap-2">
                {ICONS[i.severity]}
                <div>
                  <p className="text-sm font-medium leading-tight">{i.title}</p>
                  <p className="mt-1 text-xs text-muted-foreground">{i.message}</p>
                </div>
              </div>
              <Badge variant={VARIANTS[i.severity]} className="capitalize">{i.severity}</Badge>
            </div>
            {i.suggested_prompt && (
              <Button
                variant="ghost"
                size="sm"
                className="mt-2 h-7 px-2 text-xs"
                onClick={() => chat.mutate(i.suggested_prompt)}
                disabled={chat.isPending}
              >
                {i.suggested_prompt}
              </Button>
            )}
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
