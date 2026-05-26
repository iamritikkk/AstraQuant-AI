"use client";

import { Bot, User, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/lib/store/chatStore";

export function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={cn("flex gap-3", isUser ? "justify-end" : "justify-start")}>
      {!isUser && (
        <span className="mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-primary/10 text-primary">
          <Bot className="h-4 w-4" />
        </span>
      )}
      <div className={cn("max-w-[85%] space-y-1", isUser ? "items-end" : "items-start")}>
        <div
          className={cn(
            "whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-sm",
            isUser
              ? "bg-primary text-primary-foreground rounded-br-sm"
              : "bg-muted text-foreground rounded-bl-sm"
          )}
        >
          {message.content}
        </div>
        {!isUser && (message.toolCalls ?? 0) > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pl-1">
            <Badge variant="outline" className="gap-1 text-[10px]">
              <Wrench className="h-3 w-3" />
              {message.toolCalls} tool call{message.toolCalls === 1 ? "" : "s"}
            </Badge>
            {message.intent && (
              <Badge variant="secondary" className="text-[10px] capitalize">
                {message.intent.replace(/_/g, " ")}
              </Badge>
            )}
          </div>
        )}
      </div>
      {isUser && (
        <span className="mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-secondary text-secondary-foreground">
          <User className="h-4 w-4" />
        </span>
      )}
    </div>
  );
}
