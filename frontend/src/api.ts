import type { AnalysisResult } from "./types";

/** Empty = same origin (/api/...). In dev, Vite proxies /api to the backend; set VITE_API_URL to override. */
export const API_URL: string = import.meta.env.VITE_API_URL ?? "";

/** Thrown with a message that is safe to show to the user as-is. */
export class ApiError extends Error {}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // body was not JSON; fall through
  }
  // Not JSON: e.g. the reverse proxy rejected an oversized upload before it reached the API.
  if (res.status === 413) return "This file is too large. The demo accepts logs up to 50 MB.";
  return `The server returned an error (${res.status}).`;
}

async function request(url: string, baseUrl: string, init?: RequestInit): Promise<AnalysisResult> {
  let res: Response;
  try {
    res = await fetch(`${baseUrl}${url}`, init);
  } catch {
    const where = baseUrl ? ` at ${baseUrl}` : "";
    throw new ApiError(`Could not reach the backend${where}. Is it running?`);
  }
  if (!res.ok) throw new ApiError(await errorMessage(res));
  return (await res.json()) as AnalysisResult;
}

/** Upload one .ulg file and return the analysis. Throws ApiError with a readable message. */
export function analyzeLog(file: File, baseUrl: string = API_URL): Promise<AnalysisResult> {
  const form = new FormData();
  form.append("file", file);
  return request("/api/analyze", baseUrl, { method: "POST", body: form });
}

/** Analyse the sample flight bundled with the backend. */
export function loadSample(baseUrl: string = API_URL): Promise<AnalysisResult> {
  return request("/api/sample", baseUrl);
}
