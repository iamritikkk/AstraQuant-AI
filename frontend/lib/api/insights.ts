import { apiClient } from "./client";
import type { InsightsResponse } from "../types/api";

export async function getInsights(sessionId: string): Promise<InsightsResponse> {
  const { data } = await apiClient.get<InsightsResponse>(`/api/v1/insights/${sessionId}`);
  return data;
}
