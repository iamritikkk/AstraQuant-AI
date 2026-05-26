"use client";

import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";

export function SmartPromptChips({
  prompts,
  disabled,
  onSelect,
}: {
  prompts: string[];
  disabled?: boolean;
  onSelect: (p: string) => void;
}) {
  if (!prompts?.length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {prompts.map((p) => (
        <Button
          key={p}
          variant="outline"
          size="sm"
          disabled={disabled}
          onClick={() => onSelect(p)}
          className="rounded-full text-xs"
        >
          <Sparkles className="mr-1.5 h-3 w-3" /> {p}
        </Button>
      ))}
    </div>
  );
}
