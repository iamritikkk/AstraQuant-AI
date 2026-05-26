"use client";

import Link from "next/link";
import { AppShell } from "@/components/layout/AppShell";
import { PortfolioUpload } from "@/components/upload/PortfolioUpload";
import { PortfolioPasteInput } from "@/components/upload/PortfolioPasteInput";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ArrowRight, BarChart3, MessageSquareText, ShieldCheck, Sparkles } from "lucide-react";
import { usePortfolioStore } from "@/lib/store/portfolioStore";

export default function HomePage() {
  const sessionId = usePortfolioStore((s) => s.sessionId);

  return (
    <AppShell>
      <section className="grid gap-10 py-6 md:grid-cols-2 md:py-12">
        <div className="space-y-5">
          <Badge variant="outline" className="gap-1">
            <Sparkles className="h-3 w-3" /> MVP
          </Badge>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight md:text-4xl">
            A conversational copilot for your Indian equity portfolio.
          </h1>
          <p className="max-w-prose text-muted-foreground">
          Upload your portfolio, ask questions in plain English, and get intelligent investment insights through a dynamic AI-powered analytics workspace.
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <Feature icon={<MessageSquareText className="h-4 w-4" />} title="Chat" body="Plain English Q&A" />
            <Feature icon={<BarChart3 className="h-4 w-4" />} title="Dynamic canvas" body="Charts update with intent" />
            <Feature icon={<ShieldCheck className="h-4 w-4" />} title="Golden rule" body="LLM never computes" />
          </div>
          {sessionId && (
            <div className="flex items-center gap-2 pt-2 text-sm">
              <span className="text-muted-foreground">You already have a session loaded.</span>
              <Button asChild size="sm">
                <Link href="/analyzer">
                  Open analyzer <ArrowRight className="ml-1 h-4 w-4" />
                </Link>
              </Button>
            </div>
          )}
        </div>

        <Tabs defaultValue="upload" className="w-full">
          <TabsList className="grid grid-cols-2">
            <TabsTrigger value="upload">Upload file</TabsTrigger>
            <TabsTrigger value="paste">Paste portfolio</TabsTrigger>
          </TabsList>
          <TabsContent value="upload" className="mt-4">
            <PortfolioUpload />
          </TabsContent>
          <TabsContent value="paste" className="mt-4">
            <PortfolioPasteInput />
          </TabsContent>
        </Tabs>
      </section>
    </AppShell>
  );
}

function Feature({ icon, title, body }: { icon: React.ReactNode; title: string; body: string }) {
  return (
    <div className="rounded-lg border bg-card p-3">
      <div className="flex items-center gap-2 text-sm font-medium">
        <span className="grid h-7 w-7 place-items-center rounded-md bg-primary/10 text-primary">{icon}</span>
        {title}
      </div>
      <p className="mt-1 text-xs text-muted-foreground">{body}</p>
    </div>
  );
}
