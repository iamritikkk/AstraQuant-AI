"use client";

import * as React from "react";
import { toast } from "sonner";
import { MessageBubble } from "./MessageBubble";
import { ChatInput } from "./ChatInput";
import { SmartPromptChips } from "./SmartPromptChips";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Bot, Loader2 } from "lucide-react";
import { useChat } from "@/lib/hooks/useChat";
import { useChatStore } from "@/lib/store/chatStore";

export function ChatPanel() {
  const messages = useChatStore((s) => s.messages);
  const pending = useChatStore((s) => s.pending);
  const suggested = useChatStore((s) => s.suggestedPrompts);
  const chat = useChat();
  const viewportRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    viewportRef.current?.scrollTo({ top: viewportRef.current.scrollHeight, behavior: "smooth" });
  }, [messages.length, pending]);

  const handleSend = (text: string) => {
    chat.mutate(text, {
      onError: (err: unknown) => {
        const msg = err instanceof Error ? err.message : "Chat failed";
        toast.error(msg);
      },
    });
  };

  return (
    <div className="flex h-full flex-col rounded-xl border bg-card">
      <div className="flex items-center gap-2 border-b px-4 py-3">
        <span className="grid h-7 w-7 place-items-center rounded-full bg-primary/10 text-primary">
          <Bot className="h-4 w-4" />
        </span>
        <div>
          <p className="text-sm font-medium leading-none">Portfolio copilot</p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Ask about risk, returns, diversification, or run a what-if.
          </p>
        </div>
      </div>

      <div className="flex-1 overflow-hidden">
        <ScrollArea className="h-full">
          <div ref={viewportRef} className="flex h-full flex-col gap-4 p-4">
            {messages.length === 0 && (
              <EmptyState onPick={handleSend} prompts={suggested} disabled={pending} />
            )}
            {messages.map((m) => (
              <MessageBubble key={m.id} message={m} />
            ))}
            {pending && (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" /> Thinking and computing...
              </div>
            )}
          </div>
        </ScrollArea>
      </div>

      <div className="space-y-3 border-t p-3">
        {messages.length > 0 && (
          <SmartPromptChips prompts={suggested.slice(0, 3)} disabled={pending} onSelect={handleSend} />
        )}
        <ChatInput pending={pending} onSend={handleSend} />
      </div>
    </div>
  );
}

function EmptyState({
  prompts,
  disabled,
  onPick,
}: {
  prompts: string[];
  disabled: boolean;
  onPick: (p: string) => void;
}) {
  return (
    <div className="my-auto flex flex-col items-center gap-4 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl bg-primary/10 text-primary">
        <Bot className="h-6 w-6" />
      </span>
      <div>
        <p className="text-base font-medium">Ready when you are</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Pick a question to get started, or type your own.
        </p>
      </div>
      <SmartPromptChips prompts={prompts} disabled={disabled} onSelect={onPick} />
    </div>
  );
}
