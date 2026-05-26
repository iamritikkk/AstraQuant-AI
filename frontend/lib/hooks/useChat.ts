"use client";

import { useMutation } from "@tanstack/react-query";
import { sendChat } from "../api/chat";
import { useCanvasStore } from "../store/canvasStore";
import { useChatStore } from "../store/chatStore";
import { usePortfolioStore } from "../store/portfolioStore";

export function useChat() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  const pushUser = useChatStore((s) => s.pushUser);
  const applyResponse = useChatStore((s) => s.applyResponse);
  const setPending = useChatStore((s) => s.setPending);
  const setCanvas = useCanvasStore((s) => s.setPayload);

  return useMutation({
    mutationFn: async (message: string) => {
      if (!sessionId) throw new Error("No active portfolio session");
      pushUser(message);
      const resp = await sendChat({ session_id: sessionId, message });
      return resp;
    },
    onSuccess: (resp) => {
      applyResponse(resp);
      if (resp.canvas_payload) setCanvas(resp.canvas_payload);
    },
    onError: () => {
      setPending(false);
    },
  });
}
