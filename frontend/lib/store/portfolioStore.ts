"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { PortfolioSnapshot, PortfolioWarning } from "../types/api";

interface PortfolioState {
  sessionId: string | null;
  portfolio: PortfolioSnapshot | null;
  warnings: PortfolioWarning[];
  setSession: (sessionId: string, portfolio: PortfolioSnapshot, warnings: PortfolioWarning[]) => void;
  updatePortfolio: (portfolio: PortfolioSnapshot) => void;
  clear: () => void;
}

export const usePortfolioStore = create<PortfolioState>()(
  persist(
    (set) => ({
      sessionId: null,
      portfolio: null,
      warnings: [],
      setSession: (sessionId, portfolio, warnings) => set({ sessionId, portfolio, warnings }),
      updatePortfolio: (portfolio) => set({ portfolio }),
      clear: () => set({ sessionId: null, portfolio: null, warnings: [] }),
    }),
    { name: "astraquant-portfolio" }
  )
);
