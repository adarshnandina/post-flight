export interface HealthResponse {
  status: string;
  version: string;
}

export async function getHealth(baseUrl = "http://localhost:8000"): Promise<HealthResponse> {
  const res = await fetch(`${baseUrl}/api/health`);
  if (!res.ok) throw new Error(`Backend returned ${res.status}`);
  return (await res.json()) as HealthResponse;
}
