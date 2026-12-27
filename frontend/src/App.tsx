import { useMemo, useState } from "react";
import {
  AppBar, Toolbar, Typography, Box, Stack, Paper, Alert, CircularProgress,
  ThemeProvider, CssBaseline, useMediaQuery, useTheme,
} from "@mui/material";
import { theme } from "./lib/theme";
import { TripForm } from "./components/TripForm";
import { RouteMap } from "./components/RouteMap";
import { RouteCard } from "./components/RouteCard";
import { ForecastSlider } from "./components/ForecastSlider";
import { Legend } from "./components/Legend";
import type { HazardSegment } from "./components/RouteHazardLayer";
import { recommend, ApiClientError, type RecommendInput } from "./lib/api";
import type { RecommendResponse, Route } from "./lib/types";

export default function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AppShell />
    </ThemeProvider>
  );
}

function AppShell() {
  const muiTheme = useTheme();
  const narrow = useMediaQuery(muiTheme.breakpoints.down("md"));

  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [data, setData] = useState<RecommendResponse | null>(null);
  const [focusedId, setFocusedId] = useState<string | null>(null);
  const [hourOffset, setHourOffset] = useState(0);

  async function onSubmit(input: RecommendInput) {
    setLoading(true); setErr(null);
    try {
      const resp = await recommend(input);
      setData(resp);
      setFocusedId(resp.recommended_id);
      setHourOffset(0);
    } catch (e) {
      // ApiClientError carries backend's friendly detail; anything else is a
      // network/JS failure we show verbatim.
      setErr(e instanceof ApiClientError ? e.message : (e instanceof Error ? e.message : "Request failed"));
    } finally {
      setLoading(false);
    }
  }

  const focused: Route | null = useMemo(() => {
    if (!data) return null;
    return data.routes.find(r => r.id === (focusedId || data.recommended_id)) || data.routes[0] || null;
  }, [data, focusedId]);

  // Slice the pre-computed corridor segments to the current slider offset.
  // No backend call — everything's already in memory from /recommend/.
  const hazardSegments = useMemo<HazardSegment[]>(() => {
    if (!focused) return [];
    return focused.corridor_segments.map(seg => {
      const h = Math.min(hourOffset, seg.intensities_by_hour.length - 1);
      return { polyline: seg.polyline, intensity: seg.intensities_by_hour[h] };
    });
  }, [focused, hourOffset]);

  // "Clear" means every segment is ≤0 (Low or Unknown). We show a neutral
  // chip in that case so the user doesn't think the hazard layer broke.
  const conditionsClear = useMemo(() => {
    if (!hazardSegments.length) return false;
    return hazardSegments.every(s => s.intensity <= 0);
  }, [hazardSegments]);

  const sidebarContent = (
    <>
      <TripForm onSubmit={onSubmit} loading={loading} />

      {err && <Alert severity="error" variant="outlined">{err}</Alert>}

      {loading && !data && (
        <Stack alignItems="center" spacing={1} sx={{ py: 4 }}>
          <CircularProgress size={28} />
          <Typography variant="caption" color="text.secondary">
            TomTom routing + Open-Meteo sampling…
          </Typography>
        </Stack>
      )}

      {data && (
        <Stack spacing={1.25}>
          <Typography variant="overline" color="text.secondary">Routes</Typography>
          {data.routes.map(r => (
            <RouteCard
              key={r.id}
              route={r}
              recommended={r.id === data.recommended_id}
              focused={r.id === (focusedId || data.recommended_id)}
              reason={data.ranking_reason}
              onFocus={() => setFocusedId(r.id)}
            />
          ))}
        </Stack>
      )}

      <Legend />
    </>
  );

  const mapAndSlider = data ? (
    <>
      <Box sx={{ flex: 1, position: "relative", minHeight: 0 }}>
        <RouteMap
          routes={data.routes}
          recommendedId={data.recommended_id}
          focusedId={focusedId || data.recommended_id}
          hazardSegments={hazardSegments}
          conditionsClear={conditionsClear}
        />
      </Box>
      <Paper elevation={0} sx={{ p: 2, borderTop: 1, borderColor: "divider" }}>
        <ForecastSlider
          value={hourOffset}
          max={data.forecast_window_hr}
          onChange={setHourOffset}
        />
      </Paper>
    </>
  ) : loading ? (
    <Stack alignItems="center" justifyContent="center" spacing={2}
           sx={{ flex: 1, textAlign: "center", p: 5 }}>
      <CircularProgress size={36} />
      <Typography variant="body2" color="text.secondary">
        Planning routes and sampling weather along the corridor…
      </Typography>
    </Stack>
  ) : (
    <Stack alignItems="center" justifyContent="center" sx={{ flex: 1, textAlign: "center", p: 5 }}>
      <Typography variant="h5" color="primary" sx={{ fontWeight: 700, mb: 1 }}>
        Plan a route
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ maxWidth: 440 }}>
        Enter an origin, destination, departure, and load weight. We'll score 3
        truck alternatives on wind, rain, and snow against your ETA at each
        checkpoint — then recommend the safest.
      </Typography>
    </Stack>
  );

  return (
    <Box sx={{ display: "flex", flexDirection: "column", height: "100vh" }}>
      <AppBar position="static" elevation={0} color="primary">
        <Toolbar variant="dense" sx={{ gap: 2 }}>
          <Stack direction="row" spacing={0.4} alignItems="center" aria-hidden>
            <Box sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: "secondary.main" }} />
            <Box sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: "secondary.main" }} />
            <Box sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: "secondary.main" }} />
          </Stack>
          <Typography variant="h6" sx={{ fontWeight: 700 }}>Spotter</Typography>
          <Typography variant="body2" sx={{ opacity: 0.6, display: { xs: "none", sm: "inline" } }}>·</Typography>
          <Typography variant="body2" sx={{ display: { xs: "none", sm: "inline" } }}>
            Weather-Aware Truck Routing
          </Typography>
          <Box flex={1} />
          {data && (
            <Typography
              variant="body2"
              sx={{ opacity: 0.85, fontVariantNumeric: "tabular-nums",
                    display: { xs: "none", sm: "inline" } }}
            >
              {data.requested.origin.label} → {data.requested.destination.label}
            </Typography>
          )}
        </Toolbar>
      </AppBar>

      {narrow ? (
        // Stacked layout on < md. Page scrolls naturally; map gets a fixed
        // height so it stays visible above the route cards.
        <Box sx={{ flex: 1, overflow: "auto", display: "flex", flexDirection: "column" }}>
          <Box sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider",
                     p: 2, display: "flex", flexDirection: "column", gap: 2 }}>
            <TripForm onSubmit={onSubmit} loading={loading} />
            {err && <Alert severity="error" variant="outlined">{err}</Alert>}
            {loading && !data && (
              <Stack alignItems="center" spacing={1} sx={{ py: 2 }}>
                <CircularProgress size={24} />
                <Typography variant="caption" color="text.secondary">
                  TomTom routing + Open-Meteo sampling…
                </Typography>
              </Stack>
            )}
          </Box>

          {data && (
            <>
              <Box sx={{ height: "55vh", position: "relative", flexShrink: 0 }}>
                <RouteMap
                  routes={data.routes}
                  recommendedId={data.recommended_id}
                  focusedId={focusedId || data.recommended_id}
                  hazardSegments={hazardSegments}
                  conditionsClear={conditionsClear}
                />
              </Box>
              <Paper elevation={0} sx={{ p: 2, borderTop: 1, borderBottom: 1, borderColor: "divider" }}>
                <ForecastSlider value={hourOffset} max={data.forecast_window_hr} onChange={setHourOffset} />
              </Paper>
              <Stack spacing={1.25} sx={{ p: 2, bgcolor: "background.paper" }}>
                <Typography variant="overline" color="text.secondary">Routes</Typography>
                {data.routes.map(r => (
                  <RouteCard
                    key={r.id}
                    route={r}
                    recommended={r.id === data.recommended_id}
                    focused={r.id === (focusedId || data.recommended_id)}
                    reason={data.ranking_reason}
                    onFocus={() => setFocusedId(r.id)}
                  />
                ))}
              </Stack>
            </>
          )}

          <Box sx={{ p: 2 }}><Legend /></Box>
        </Box>
      ) : (
        // Desktop: sidebar left, map right.
        <Box sx={{ flex: 1, display: "grid", gridTemplateColumns: "400px 1fr", minHeight: 0 }}>
          <Box
            component="aside"
            sx={{
              bgcolor: "background.paper",
              borderRight: 1, borderColor: "divider",
              p: 2.5, overflow: "auto",
              display: "flex", flexDirection: "column", gap: 2.5,
            }}
          >
            {sidebarContent}
          </Box>
          <Box component="section"
               sx={{ position: "relative", display: "flex", flexDirection: "column", minHeight: 0 }}>
            {mapAndSlider}
          </Box>
        </Box>
      )}
    </Box>
  );
}
