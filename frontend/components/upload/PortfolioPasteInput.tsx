"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ClipboardPaste, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { usePastePortfolio } from "@/lib/hooks/usePortfolio";
import { toast } from "sonner";

const SAMPLE = `Symbol,Weight
RELIANCE,0.20
HDFCBANK,0.15
INFY,0.15
TCS,0.15
ICICIBANK,0.10
ITC,0.10
LT,0.10
SUNPHARMA,0.05`;

export function PortfolioPasteInput() {
  const [text, setText] = React.useState("");
  const router = useRouter();
  const paste = usePastePortfolio();

  const submit = async () => {
    if (!text.trim()) {
      toast.error("Paste your portfolio first");
      return;
    }
    try {
      await paste.mutateAsync(text);
      toast.success("Portfolio loaded");
      router.push("/analyzer");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Could not parse";
      toast.error(msg);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ClipboardPaste className="h-4 w-4" /> Paste portfolio
        </CardTitle>
        <CardDescription>
          One position per row. Columns: Symbol, then Weight OR Quantity (with optional Price).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <Textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={SAMPLE}
          className="min-h-[220px] font-mono text-xs"
        />
        <div className="flex items-center justify-between">
          <Button variant="ghost" size="sm" onClick={() => setText(SAMPLE)} type="button">
            Insert sample
          </Button>
          <Button onClick={submit} disabled={paste.isPending}>
            {paste.isPending ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading...
              </>
            ) : (
              "Load portfolio"
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
