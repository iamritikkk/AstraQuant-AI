// API types mirroring backend Pydantic schemas. Keep this file in sync when
// changing backend/app/schemas/*. Names match exactly.

export interface Holding {
  symbol: string;
  quantity: number | null;
  weight: number;
  sector: string | null;
  name: string | null;
}

export interface PortfolioSnapshot {
  holdings: Holding[];
  base_currency: "INR";
  source: "upload" | "paste" | "simulation";
  captured_at: string;
}

export interface PortfolioWarning {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface UploadResponse {
  session_id: string;
  portfolio: PortfolioSnapshot;
  warnings: PortfolioWarning[];
}

export interface HoldingsRow {
  symbol: string;
  name: string | null;
  sector: string | null;
  weight: number;
  quantity: number | null;
}
export interface HoldingsData { rows: HoldingsRow[]; total_holdings: number; }

export interface RiskSummaryData {
  annual_return: number | null;
  annual_volatility: number | null;
  sharpe_ratio: number | null;
  max_drawdown: number | null;
  var_95: number | null;
  var_99: number | null;
  lookback_days: number;
  symbols_used: string[];
}

export interface DrawdownPoint { date: string; drawdown: number; portfolio_value: number; }
export interface DrawdownData {
  max_drawdown: number;
  peak_date: string;
  trough_date: string;
  recovery_date: string | null;
  series: DrawdownPoint[];
  lookback_days: number;
}

export interface SectorSlice { sector: string; weight: number; symbols: string[]; }
export interface SectorData { slices: SectorSlice[]; hhi: number; top_sector: string; top_sector_weight: number; }

export interface CorrelationData {
  symbols: string[];
  matrix: number[][];
  lookback_days: number;
  average_correlation: number;
}

export interface BenchmarkPoint { date: string; portfolio: number; benchmark: number; }
export interface BenchmarkData {
  benchmark_symbol: string;
  benchmark_label: string;
  lookback_days: number;
  portfolio_return: number;
  benchmark_return: number;
  alpha: number;
  beta: number;
  tracking_error: number;
  series: BenchmarkPoint[];
}

export interface WhatIfDelta { label: string; before: number | null; after: number | null; delta: number | null; }
export interface WhatIfData {
  description: string | null;
  before_weights: Record<string, number>;
  after_weights: Record<string, number>;
  metrics: WhatIfDelta[];
  sector_before: SectorSlice[];
  sector_after: SectorSlice[];
}

export type CanvasPayload =
  | { type: "risk_summary"; data: RiskSummaryData }
  | { type: "drawdown"; data: DrawdownData }
  | { type: "sector"; data: SectorData }
  | { type: "correlation"; data: CorrelationData }
  | { type: "benchmark"; data: BenchmarkData }
  | { type: "holdings"; data: HoldingsData }
  | { type: "what_if"; data: WhatIfData };

export interface ToolOutput {
  tool: string;
  ok: boolean;
  input: Record<string, unknown>;
  data: Record<string, unknown> | null;
  error: { code: string; message: string; details: Record<string, unknown> } | null;
  meta: Record<string, unknown>;
}

export interface ChatMeta { latency_ms: number; model: string; tool_calls: number; intent: string | null; }
export interface ChatSessionState { turn_count: number; portfolio_dirty: boolean; }

export interface ChatRequest { session_id: string; message: string; }
export interface ChatResponse {
  session_id: string;
  assistant_message: string;
  canvas_payload: CanvasPayload | null;
  tool_outputs: ToolOutput[];
  suggested_prompts: string[];
  session_state: ChatSessionState;
  meta: ChatMeta;
}

export interface Insight {
  code:
    | "CONCENTRATION_RISK"
    | "SECTOR_OVEREXPOSURE"
    | "LOW_DIVERSIFICATION"
    | "BENCHMARK_UNDERPERFORMANCE"
    | "HIGH_VOLATILITY";
  severity: "info" | "warning" | "critical";
  title: string;
  message: string;
  suggested_prompt: string;
  details: Record<string, number | string | string[]>;
}
export interface InsightsResponse { session_id: string; insights: Insight[]; }

export interface SimulateRequest {
  session_id: string;
  changes: { symbol: string; new_weight: number }[];
  description?: string;
}

export interface ApiError {
  error: { code: string; message: string; details: Record<string, unknown> };
}
