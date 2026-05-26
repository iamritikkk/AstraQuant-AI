"use client";

import * as React from "react";
import { ArrowUp, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

interface Props {
  pending: boolean;
  onSend: (text: string) => void;
}

export function ChatInput({ pending, onSend }: Props) {
  const [value, setValue] = React.useState("");

  const submit = () => {
    const text = value.trim();
    if (!text || pending) return;
    onSend(text);
    setValue("");
  };

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
      className="relative flex items-end gap-2 rounded-xl border bg-background p-2 shadow-sm"
    >
      <Textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        placeholder="Ask about risk, returns, sectors, what-if scenarios..."
        className="min-h-[48px] resize-none border-0 bg-transparent p-2 focus-visible:ring-0"
      />
      <Button type="submit" size="icon" disabled={pending || !value.trim()}>
        {pending ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowUp className="h-4 w-4" />}
      </Button>
    </form>
  );
}
