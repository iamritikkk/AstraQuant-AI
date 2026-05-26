import { apiClient } from "./client";
import type { SimulateRequest, ToolOutput } from "../types/api";

export interface ToolEnvelope {
  tool: string;
  ok: boolean;
  data: Record<string, unknown> | null;
  error: { code: string; message: string; details: Record<string, unknown> } | null;
  meta: Record<string, unknown>;
}

export async function runSimulation(req: SimulateRequest): Promise<ToolEnvelope> {
  const { data } = await apiClient.post<ToolEnvelope>("/api/v1/analysis/simulate/run", req);
  return data;
}

export async function runTool(
  toolName: string,
  sessionId: string,
  args: Record<string, unknown> = {}
): Promise<ToolEnvelope> {
  const { data } = await apiClient.post<ToolEnvelope>(`/api/v1/analysis/${toolName}`, {
    session_id: sessionId,
    ...args,
  });
  return data;
}

export type { ToolOutput };
