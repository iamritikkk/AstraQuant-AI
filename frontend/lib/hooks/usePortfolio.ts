"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  deletePortfolio,
  getPortfolio,
  pastePortfolio,
  uploadPortfolio,
} from "../api/portfolio";
import { usePortfolioStore } from "../store/portfolioStore";
import { useChatStore } from "../store/chatStore";
import { useCanvasStore } from "../store/canvasStore";
import type { UploadResponse } from "../types/api";

/**
 * Resets every per-session client store. Called whenever a new portfolio
 * session is created OR when the user clears the current one — without this,
 * messages and chart tabs from a previous portfolio would leak into the next.
 */
function resetClientSession() {
  useChatStore.getState().reset();
  useCanvasStore.getState().clear();
}

export function usePortfolioQuery() {
  const sessionId = usePortfolioStore((s) => s.sessionId);
  return useQuery({
    queryKey: ["portfolio", sessionId],
    queryFn: () => getPortfolio(sessionId as string),
    enabled: !!sessionId,
    staleTime: 60_000,
  });
}

export function useUploadPortfolio() {
  const setSession = usePortfolioStore((s) => s.setSession);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => uploadPortfolio(file),
    onSuccess: (resp: UploadResponse) => {
      resetClientSession();
      setSession(resp.session_id, resp.portfolio, resp.warnings);
      qc.invalidateQueries({ queryKey: ["portfolio"] });
      qc.invalidateQueries({ queryKey: ["insights"] });
    },
  });
}

export function usePastePortfolio() {
  const setSession = usePortfolioStore((s) => s.setSession);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (text: string) => pastePortfolio(text),
    onSuccess: (resp: UploadResponse) => {
      resetClientSession();
      setSession(resp.session_id, resp.portfolio, resp.warnings);
      qc.invalidateQueries({ queryKey: ["portfolio"] });
      qc.invalidateQueries({ queryKey: ["insights"] });
    },
  });
}

export function useClearPortfolio() {
  const clear = usePortfolioStore((s) => s.clear);
  return useMutation({
    mutationFn: async (sessionId: string | null) => {
      if (sessionId) await deletePortfolio(sessionId);
    },
    onSuccess: () => {
      resetClientSession();
      clear();
    },
  });
}
