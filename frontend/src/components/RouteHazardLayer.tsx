import { useEffect } from "react";
import { Polyline, useMap } from "react-leaflet";
import { TIER_COLOR } from "../lib/colors";
import type { RiskTier } from "../lib/types";

export interface HazardSegment {
  polyline: [number, number][];
  intensity: number;
}

interface Props {
  segments: HazardSegment[];
}

// score/4 encoding on the wire → round-to-nearest gives an unambiguous tier.
const TIERS: RiskTier[] = ["Low", "Moderate", "High", "Severe", "NoTravel"];
function intensityToTier(i: number): RiskTier | null {
  if (i < 0) return null;
  const idx = Math.max(0, Math.min(4, Math.round(i * 4)));
  return TIERS[idx];
}

// Live between overlayPane (400, main route polylines) and markerPane (600,
// where we route checkpoint markers). This way the hazard band paints over
// the route polyline but never covers the markers, so popups stay clickable
// after the slider moves.
const HAZARD_PANE = "hazard-band";
const HAZARD_Z = 450;

function useHazardPane() {
  const map = useMap();
  useEffect(() => {
    if (!map.getPane(HAZARD_PANE)) {
      const p = map.createPane(HAZARD_PANE);
      p.style.zIndex = String(HAZARD_Z);
      p.style.pointerEvents = "none";   // never swallow clicks headed to markers
    }
  }, [map]);
}

export function RouteHazardLayer({ segments }: Props) {
  useHazardPane();
  if (!segments.length) return null;

  return (
    <>
      {segments.map((s, i) => {
        const tier = intensityToTier(s.intensity);
        // Low segments stay unpainted — the map background reads as "clear".
        if (!tier || tier === "Low" || s.polyline.length < 2) return null;
        return (
          <Polyline
            key={`hz-${i}`}
            positions={s.polyline as any}
            pathOptions={{
              color: TIER_COLOR[tier],
              weight: 22,
              opacity: 0.55,
              lineCap: "round",
              lineJoin: "round",
              interactive: false,
              pane: HAZARD_PANE,
            }}
          />
        );
      })}
    </>
  );
}
