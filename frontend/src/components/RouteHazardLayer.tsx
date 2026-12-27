import { Pane, Polyline } from "react-leaflet";
import { TIER_COLOR } from "../lib/colors";
import type { RiskTier } from "../lib/types";

export interface HazardSegment {
  polyline: [number, number][];
  intensity: number;
}

interface Props {
  segments: HazardSegment[];
}

const TIERS: RiskTier[] = ["Low", "Moderate", "High", "Severe", "NoTravel"];
function intensityToTier(i: number): RiskTier | null {
  if (i < 0) return null;
  const idx = Math.max(0, Math.min(4, Math.round(i * 4)));
  return TIERS[idx];
}

// zIndex 450 sits between Leaflet's overlayPane (400) and markerPane (600).
// The band paints over the route polyline but under the checkpoint markers,
// so popups stay clickable after the slider moves.
export function RouteHazardLayer({ segments }: Props) {
  if (!segments.length) return null;

  return (
    <Pane name="hazard-band" style={{ zIndex: 450, pointerEvents: "none" }}>
      {segments.map((s, i) => {
        const tier = intensityToTier(s.intensity);
        if (!tier || tier === "Low" || s.polyline.length < 2) return null;
        return (
          <Polyline
            key={`hz-${i}`}
            positions={s.polyline as any}
            pane="hazard-band"
            interactive={false}
            pathOptions={{
              color: TIER_COLOR[tier],
              weight: 22,
              opacity: 0.55,
              lineCap: "round",
              lineJoin: "round",
            }}
          />
        );
      })}
    </Pane>
  );
}
