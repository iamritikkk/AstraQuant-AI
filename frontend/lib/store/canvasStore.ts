"use client";

import { create } from "zustand";
import type { CanvasPayload } from "../types/api";

type CanvasType = NonNullable<CanvasPayload>["type"];

interface CanvasState {
  /** Currently displayed payload. `null` means show the default holdings view. */
  payload: CanvasPayload | null;
  /**
   * Most-recent payload per type. Lets the user revisit a chart they already
   * generated without re-asking the agent. One slot per type keeps memory
   * bounded — a new payload of the same type overwrites the older one.
   */
  history: Partial<Record<CanvasType, CanvasPayload>>;
  /** Set the active payload and remember it in history under its type. */
  setPayload: (p: CanvasPayload | null) => void;
  /** Switch active to a previously-seen type. No-op if not in history. */
  showFromHistory: (type: CanvasType | "holdings") => void;
  /** Reset everything (used on session change). */
  clear: () => void;
}

export const useCanvasStore = create<CanvasState>((set, get) => ({
  payload: null,
  history: {},
  setPayload: (payload) =>
    set((s) => {
      if (!payload) return { payload: null };
      return {
        payload,
        history: { ...s.history, [payload.type]: payload },
      };
    }),
  showFromHistory: (type) => {
    if (type === "holdings") {
      // Holdings is rendered from the portfolio store; null payload triggers
      // the canvas's built-in fallback.
      set({ payload: null });
      return;
    }
    const next = get().history[type];
    if (next) set({ payload: next });
  },
  clear: () => set({ payload: null, history: {} }),
}));
