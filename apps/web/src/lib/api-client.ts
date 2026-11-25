/// <reference types="vite-plus/client" />
export const API = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export class HttpError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(API + path, init);
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new HttpError(res.status, typeof detail === "string" ? detail : res.statusText);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}
