export type RiskTier = "Low" | "Moderate" | "High" | "Severe" | "NoTravel" | "Unknown";

export interface WeatherObs {
  wind_mph: number | null;
  rain_in_hr: number | null;
  snow_in_hr: number | null;
  temp_f: number | null;
}

export interface Checkpoint {
  idx: number;
  lat: number;
  lon: number;
  mile_marker: number;
  eta_utc: string;
  /** Pre-formatted route-local display string, e.g. "Dec 28, 8:00 AM UTC-6". */
  eta_local: string;
  weather: WeatherObs;
  risk: RiskTier;
}

export interface RouteSummary {
  low_miles: number;
  moderate_miles: number;
  high_miles: number;
  severe_miles: number;
  no_travel_miles: number;
  unknown_miles: number;
  avg_risk_score: number;
  no_go: boolean;
}

/** One corridor segment between consecutive checkpoints. The polyline is the
 *  actual road slice (not a straight line), so the hazard band follows the
 *  road instead of cutting corners across lakes. */
export interface CorridorSegment {
  polyline: [number, number][];
  /** tier_score/4 per hour offset from "now" (UTC). -1 means past horizon. */
  intensities_by_hour: number[];
}

export interface Route {
  id: string;
  label: string;
  distance_mi: number;
  duration_hr: number;
  polyline: [number, number][];
  sample_interval_mi: number;
  checkpoints: Checkpoint[];
  summary: RouteSummary;
  corridor_segments: CorridorSegment[];
}

export interface Place {
  lat: number;
  lon: number;
  label: string;
}

export interface RecommendResponse {
  requested: {
    origin: Place;
    destination: Place;
    departure_at: string;
    load_lb: number;
    sample_interval_mi: number;
  };
  routes: Route[];
  recommended_id: string | null;
  ranking_reason: string;
  forecast_window_hr: number;
}

export interface ApiError {
  error: string;
  detail: string;
}
