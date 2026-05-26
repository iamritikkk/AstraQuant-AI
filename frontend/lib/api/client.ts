import axios, { AxiosError } from "axios";

const baseURL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export const apiClient = axios.create({
  baseURL,
  timeout: 60_000,
  headers: { "Content-Type": "application/json" },
});

export class ApiClientError extends Error {
  code: string;
  status: number;
  details: Record<string, unknown>;
  constructor(message: string, code: string, status: number, details: Record<string, unknown> = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

apiClient.interceptors.response.use(
  (r) => r,
  (err: AxiosError<{ error?: { code: string; message: string; details: Record<string, unknown> } }>) => {
    const status = err.response?.status ?? 0;
    const body = err.response?.data;
    if (body?.error) {
      return Promise.reject(new ApiClientError(body.error.message, body.error.code, status, body.error.details));
    }
    return Promise.reject(new ApiClientError(err.message || "Network error", "NETWORK_ERROR", status));
  }
);
