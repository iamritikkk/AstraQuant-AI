import { apiClient } from "./client";
import type { PortfolioSnapshot, UploadResponse } from "../types/api";

export async function uploadPortfolio(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await apiClient.post<UploadResponse>("/api/v1/portfolio/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function pastePortfolio(text: string): Promise<UploadResponse> {
  const { data } = await apiClient.post<UploadResponse>("/api/v1/portfolio/paste", { text });
  return data;
}

export async function getPortfolio(sessionId: string): Promise<PortfolioSnapshot> {
  const { data } = await apiClient.get<PortfolioSnapshot>(`/api/v1/portfolio/${sessionId}`);
  return data;
}

export async function deletePortfolio(sessionId: string): Promise<void> {
  await apiClient.delete(`/api/v1/portfolio/${sessionId}`);
}
