"use client";

import * as React from "react";
import { Briefcase, Building2, Crown, Clock } from "lucide-react";

import { Card } from "@/components/ui/card";
import { usePortfolioStore } from "@/lib/store/portfolioStore";
import { cn, formatPercent } from "@/lib/utils";
import type { Holding, PortfolioSnapshot } from "@/lib/types/api";

interface TileProps {
  label: string;
  value: string;
  hint?: string;
  icon: React.ReactNode;
}

function Tile({ label, value, hint, icon }: TileProps) {
  return (
    <Card className="flex items-center gap-3 px-4 py-3">
      <div className="grid h-9 w-9 place-items-center rounded-lg bg-muted text-muted-foreground">
        {icon}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-[11px] uppercase tracking-wide text-muted-foreground">{label}</p>
        <p className="truncate text-base font-semibold tabular-nums">{value}</p>
        {hint ? (
          <p className="truncate text-[11px] text-muted-foreground tabular-nums">{hint}</p>
        ) : null}
      </div>
    </Card>
  );
}

function topSector(p: PortfolioSnapshot): { sector: string; weight: number } | null {
  if (!p.holdings.length) return null;
  const totals = new Map<string, number>();
  for (const h of p.holdings) {
    const key = h.sector || "Unknown";
    totals.set(key, (totals.get(key) ?? 0) + (h.weight ?? 0));
  }
  let best: { sector: string; weight: number } | null = null;
  for (const [sector, weight] of totals) {
    if (!best || weight > best.weight) best = { sector, weight };
  }
  return best;
}

function largestPosition(p: PortfolioSnapshot): Holding | null {
  if (!p.holdings.length) return null;
  return p.holdings.reduce((a, b) => (a.weight >= b.weight ? a : b));
}

function formatRelative(iso: string, now: Date = new Date()): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  const diffSec = Math.max(0, Math.round((now.getTime() - d.getTime()) / 1000));
  if (diffSec < 30) return "just now";
  if (diffSec < 60) return `loaded ${diffSec}s ago`;
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `loaded ${diffMin} min ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `loaded ${diffHr} hr ago`;
  const diffDay = Math.round(diffHr / 24);
  return `loaded ${diffDay} day${diffDay === 1 ? "" : "s"} ago`;
}

export function PortfolioSummaryStrip({ className }: { className?: string }) {
  const portfolio = usePortfolioStore((s) => s.portfolio);

  // Re-render every 30s so the relative timestamp stays fresh without re-fetching.
  const [, force] = React.useReducer((x: number) => x + 1, 0);
  React.useEffect(() => {
    const id = window.setInterval(() => force(), 30_000);
    return () => window.clearInterval(id);
  }, []);

  if (!portfolio) return null;

  const sector = topSector(portfolio);
  const largest = largestPosition(portfolio);
  const holdingsHint = portfolio.holdings.length === 1 ? "position" : "positions";

  return (
    <div
      className={cn(
        "grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4",
        className,
      )}
    >
      <Tile
        icon={<Briefcase className="h-4 w-4" />}
        label="Holdings"
        value={`${portfolio.holdings.length}`}
        hint={`${holdingsHint} · ${portfolio.base_currency}`}
      />
      <Tile
        icon={<Building2 className="h-4 w-4" />}
        label="Top sector"
        value={sector ? sector.sector : "—"}
        hint={sector ? formatPercent(sector.weight) : undefined}
      />
      <Tile
        icon={<Crown className="h-4 w-4" />}
        label="Largest position"
        value={largest ? largest.symbol : "—"}
        hint={largest ? formatPercent(largest.weight) : undefined}
      />
      <Tile
        icon={<Clock className="h-4 w-4" />}
        label="Snapshot"
        value={formatRelative(portfolio.captured_at)}
        hint={portfolio.source ? `from ${portfolio.source}` : undefined}
      />
    </div>
  );
}
