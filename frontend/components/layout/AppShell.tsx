import * as React from "react";
import { cn } from "@/lib/utils";
import { AppHeader } from "./AppHeader";

export function AppShell({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <AppHeader />
      <main className={cn("container py-6", className)}>{children}</main>
    </div>
  );
}
