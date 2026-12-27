import type { RecommendResponse, ApiError } from "./types";

const BASE = (import.meta.env.VITE_API_BASE as string) || "";

export interface RecommendInput {
  origin: string;
  destination: string;
  // Optional coords from autocomplete — if present, backend skips geocoding.
  origin_lat?: number;
  origin_lon?: number;
  destination_lat?: number;
  destination_lon?: number;
  departure_at: string;   // ISO
  load_lb: number;
  sample_mode?: "auto" | "10" | "25" | "50";
}

export interface PlaceSuggestion {
  label: string;
  lat: number;
  lon: number;
}

export class ApiClientError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, detail: string) {
    super(detail);
    this.status = status;
    this.code = code;
  }
}

export async function recommend(input: RecommendInput): Promise<RecommendResponse> {
  const r = await fetch(`${BASE}/api/recommend/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });

  if (r.ok) return r.json();

  // Backend returns {error, detail} for 4xx/5xx; surface the friendly string.
  let detail = `Request failed (${r.status})`;
  let code = "unknown";
  try {
    const body = (await r.json()) as ApiError;
    if (body?.detail) detail = body.detail;
    if (body?.error) code = body.error;
  } catch {
    // body wasn't JSON; keep generic detail
  }
  throw new ApiClientError(r.status, code, detail);
}

export async function searchPlaces(q: string, signal?: AbortSignal): Promise<PlaceSuggestion[]> {
  const r = await fetch(`${BASE}/api/places/?q=${encodeURIComponent(q)}`, { signal });
  if (!r.ok) return [];
  const body = await r.json();
  return (body?.results as PlaceSuggestion[]) || [];
}
