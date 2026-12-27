import { useEffect, useMemo, useRef } from "react";
import { MapContainer, TileLayer, Polyline, CircleMarker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import { Box, Stack, Chip, Typography, Divider, Paper } from "@mui/material";
import type { Route } from "../lib/types";
import { TIER_COLOR, TIER_LABEL } from "../lib/colors";
import { RouteHazardLayer, type HazardSegment } from "./RouteHazardLayer";
import { formatMph, formatInHr, formatTemp } from "../lib/format";

interface Props {
  routes: Route[];
  recommendedId: string | null;
  focusedId: string | null;
  hazardSegments: HazardSegment[];
  conditionsClear: boolean;
}

function FitToRoutes({ routes, focusedId }: { routes: Route[]; focusedId: string | null }) {
  const map = useMap();
  useEffect(() => {
    if (!routes.length) return;
    const target = routes.find(r => r.id === focusedId) || routes[0];
    if (!target.polyline.length) return;
    const bounds = L.latLngBounds(target.polyline.map(p => L.latLng(p[0], p[1])));
    map.fitBounds(bounds.pad(0.1), { animate: true, duration: 0.6 });
  }, [routes, focusedId, map]);
  return null;
}

export function RouteMap({ routes, recommendedId, focusedId, hazardSegments, conditionsClear }: Props) {
  const center = useMemo<[number, number]>(() => {
    const first = routes[0]?.polyline?.[0];
    return first ? [first[0], first[1]] : [39.8283, -98.5795];
  }, [routes]);

  const containerRef = useRef<L.Map | null>(null);

  return (
    <Box sx={{ position: "absolute", inset: 0 }}>
      <MapContainer
        center={center}
        zoom={5}
        style={{ width: "100%", height: "100%" }}
        scrollWheelZoom
        ref={containerRef as any}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <RouteHazardLayer segments={hazardSegments} />

        {routes.map(r => {
          const isReco = r.id === recommendedId;
          const isFocus = r.id === focusedId;
          const base = isReco ? "#16A34A" : "#64748B";
          return (
            <Polyline
              key={r.id}
              positions={r.polyline as any}
              pathOptions={{
                color: base,
                weight: isFocus ? 7 : isReco ? 5 : 3,
                opacity: isFocus ? 0.95 : isReco ? 0.85 : 0.55,
                dashArray: isReco ? undefined : "8,6",
              }}
            />
          );
        })}

        {routes
          .filter(r => r.id === (focusedId || recommendedId))
          .flatMap(r => r.checkpoints.map(cp => (
            <CircleMarker
              key={`${r.id}-${cp.idx}`}
              center={[cp.lat, cp.lon]}
              radius={cp.idx === 0 || cp.idx === r.checkpoints.length - 1 ? 8 : 6}
              // pane / interactive have to be top-level props — react-leaflet
              // applies pathOptions after Leaflet has already picked a pane.
              pane="markerPane"
              pathOptions={{
                color: "#FFFFFF",
                weight: 2,
                fillColor: TIER_COLOR[cp.risk],
                fillOpacity: 0.95,
              }}
            >
              <Popup>
                <Stack spacing={0.75} sx={{ minWidth: 200, fontFamily: "inherit" }}>
                  <Stack direction="row" alignItems="center" justifyContent="space-between">
                    <Chip
                      label={TIER_LABEL[cp.risk]}
                      size="small"
                      sx={{ bgcolor: TIER_COLOR[cp.risk], color: "#fff", fontWeight: 700 }}
                    />
                    <Typography variant="caption" color="text.secondary">
                      mile {Math.round(cp.mile_marker)}
                    </Typography>
                  </Stack>
                  <Divider />
                  <PopRow label="ETA" value={cp.eta_local} />
                  <PopRow label="Wind" value={formatMph(cp.weather.wind_mph)} />
                  <PopRow label="Rain" value={formatInHr(cp.weather.rain_in_hr)} />
                  <PopRow label="Snow" value={formatInHr(cp.weather.snow_in_hr)} />
                  <PopRow label="Temp" value={formatTemp(cp.weather.temp_f)} />
                </Stack>
              </Popup>
            </CircleMarker>
          )))}

        <FitToRoutes routes={routes} focusedId={focusedId} />
      </MapContainer>

      {conditionsClear && (
        <Paper
          elevation={2}
          sx={{
            position: "absolute", top: 12, right: 12, zIndex: 1000,
            px: 1.5, py: 0.75, borderRadius: 2,
            display: "flex", alignItems: "center", gap: 1,
          }}
        >
          <Box sx={{ width: 10, height: 10, borderRadius: "50%", bgcolor: TIER_COLOR.Low }} />
          <Typography variant="caption" sx={{ fontWeight: 600 }}>
            Conditions clear for this hour
          </Typography>
        </Paper>
      )}
    </Box>
  );
}

function PopRow({ label, value }: { label: string; value: string }) {
  return (
    <Stack direction="row" justifyContent="space-between">
      <Typography variant="overline" color="text.secondary">{label}</Typography>
      <Typography variant="body2">{value}</Typography>
    </Stack>
  );
}
