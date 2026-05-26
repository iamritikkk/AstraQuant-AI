import { apiClient } from "./client";
import type { ChatRequest, ChatResponse } from "../types/api";

export async function sendChat(req: ChatRequest): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>("/api/v1/chat", req, {
    headers: { "x-session-id": req.session_id },
  });
  return data;
}
