"use client";

import { create } from "zustand";
import type { ChatResponse, ToolOutput } from "../types/api";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  toolCalls?: number;
  intent?: string | null;
  toolOutputs?: ToolOutput[];
}

interface ChatState {
  messages: ChatMessage[];
  pending: boolean;
  suggestedPrompts: string[];
  pushUser: (text: string) => void;
  applyResponse: (resp: ChatResponse) => void;
  setPending: (v: boolean) => void;
  reset: () => void;
}

const uid = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  pending: false,
  suggestedPrompts: [
    "What is my portfolio risk vs Nifty 50?",
    "Show my sector diversification",
    "What is my Sharpe ratio?",
  ],
  pushUser: (text) =>
    set((s) => ({
      messages: [
        ...s.messages,
        { id: uid(), role: "user", content: text, createdAt: new Date().toISOString() },
      ],
      pending: true,
    })),
  applyResponse: (resp) =>
    set((s) => ({
      messages: [
        ...s.messages,
        {
          id: uid(),
          role: "assistant",
          content: resp.assistant_message,
          createdAt: new Date().toISOString(),
          toolCalls: resp.meta.tool_calls,
          intent: resp.meta.intent,
          toolOutputs: resp.tool_outputs,
        },
      ],
      pending: false,
      suggestedPrompts: resp.suggested_prompts.length ? resp.suggested_prompts : s.suggestedPrompts,
    })),
  setPending: (v) => set({ pending: v }),
  reset: () =>
    set({
      messages: [],
      pending: false,
      suggestedPrompts: [
        "What is my portfolio risk vs Nifty 50?",
        "Show my sector diversification",
        "What is my Sharpe ratio?",
      ],
    }),
}));
