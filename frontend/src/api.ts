import type { AnalysisResult } from "./types";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

/** Thrown with a message that is safe to show to the user as-is. */
export class ApiError extends Error {}

async function errorMessage(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // body was not JSON; fall through
  }
  return `The server returned an error (${res.status}).`;
}

/** Upload one .ulg file and return the analysis. Throws ApiError with a readable message. */
export async function analyzeLog(file: File, baseUrl: string = API_URL): Promise<AnalysisResult> {
  const form = new FormData();
  form.append("file", file);
  let res: Response;
  try {
    res = await fetch(`${baseUrl}/api/analyze`, { method: "POST", body: form });
  } catch {
    throw new ApiError(`Could not reach the backend at ${baseUrl}. Is it running?`);
  }
  if (!res.ok) throw new ApiError(await errorMessage(res));
  return (await res.json()) as AnalysisResult;
}
