import type { RiskTier } from "./types";

export const TIER_COLOR: Record<RiskTier, string> = {
  Low: "#16A34A",
  Moderate: "#EAB308",
  High: "#F97316",
  Severe: "#DC2626",
  NoTravel: "#7F1D1D",
  Unknown: "#94A3B8",      // slate — distinctly "we don't know" vs any risk tier
};

export const TIER_LABEL: Record<RiskTier, string> = {
  Low: "Low",
  Moderate: "Moderate",
  High: "High",
  Severe: "Severe",
  NoTravel: "No Travel",
  Unknown: "No forecast",
};

export const BRAND = {
  teal: "#0A3D4A",
  tealLight: "#145A6B",
  accent: "#E94560",
  bg: "#F7F8FA",
  surface: "#FFFFFF",
  text: "#0F172A",
  muted: "#64748B",
  line: "#E2E8F0",
};
