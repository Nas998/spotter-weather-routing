import { Card, CardActionArea, CardContent, Stack, Box, Typography, Chip } from "@mui/material";
import LocalShippingIcon from "@mui/icons-material/LocalShipping";
import ScheduleIcon from "@mui/icons-material/Schedule";
import PlaceIcon from "@mui/icons-material/Place";
import type { Route } from "../lib/types";
import { TIER_COLOR } from "../lib/colors";
import { formatHours, formatMiles } from "../lib/format";

interface Props {
  route: Route;
  recommended: boolean;
  focused: boolean;
  reason: string;
  onFocus: () => void;
}

export function RouteCard({ route, recommended, focused, reason, onFocus }: Props) {
  const s = route.summary;
  const total = Math.max(
    1,
    s.low_miles + s.moderate_miles + s.high_miles + s.severe_miles + s.no_travel_miles + s.unknown_miles,
  );
  const pct = (mi: number) => (mi / total) * 100;

  return (
    <Card
      variant="outlined"
      sx={{
        borderColor: recommended ? "success.main" : "divider",
        borderWidth: recommended ? 2 : 1,
        boxShadow: focused
          ? (recommended ? "0 0 0 3px rgba(22,163,74,0.18)" : "0 0 0 3px rgba(10,61,74,0.14)")
          : "none",
        transition: "box-shadow .15s, border-color .15s",
      }}
    >
      <CardActionArea onClick={onFocus}>
        <CardContent sx={{ display: "flex", flexDirection: "column", gap: 1.25 }}>
          <Stack direction="row" alignItems="center" spacing={1}>
            <Chip label={route.id} size="small"
                  sx={{ bgcolor: "primary.main", color: "primary.contrastText", fontWeight: 700 }} />
            <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>{route.label}</Typography>
            <Box flex={1} />
            {recommended && (
              <Chip label="Recommended" size="small" color="success" sx={{ fontWeight: 600 }} />
            )}
            {s.no_go && !recommended && (
              <Chip label="No-Travel" size="small" color="error" sx={{ fontWeight: 600 }} />
            )}
          </Stack>

          <Stack direction="row" spacing={2.5}>
            <Stat icon={<PlaceIcon fontSize="inherit" />} label="Distance" value={formatMiles(route.distance_mi)} />
            <Stat icon={<ScheduleIcon fontSize="inherit" />} label="Duration" value={formatHours(route.duration_hr)} />
            <Stat icon={<LocalShippingIcon fontSize="inherit" />} label="Sampled" value={`every ${route.sample_interval_mi} mi`} />
          </Stack>

          <Box sx={{ height: 8, borderRadius: 1, overflow: "hidden", display: "flex", bgcolor: "#F1F5F9" }}>
            {s.low_miles > 0       && <Box sx={{ width: `${pct(s.low_miles)}%`,       bgcolor: TIER_COLOR.Low }} />}
            {s.moderate_miles > 0  && <Box sx={{ width: `${pct(s.moderate_miles)}%`,  bgcolor: TIER_COLOR.Moderate }} />}
            {s.high_miles > 0      && <Box sx={{ width: `${pct(s.high_miles)}%`,      bgcolor: TIER_COLOR.High }} />}
            {s.severe_miles > 0    && <Box sx={{ width: `${pct(s.severe_miles)}%`,    bgcolor: TIER_COLOR.Severe }} />}
            {s.no_travel_miles > 0 && <Box sx={{ width: `${pct(s.no_travel_miles)}%`, bgcolor: TIER_COLOR.NoTravel }} />}
            {s.unknown_miles > 0   && <Box sx={{ width: `${pct(s.unknown_miles)}%`,   bgcolor: TIER_COLOR.Unknown }} />}
          </Box>

          <Stack direction="row" flexWrap="wrap" sx={{ gap: 1 }}>
            {/* Always render every tier so the column layout is stable across routes. */}
            <TierCount color={TIER_COLOR.Low}      label={`${Math.round(s.low_miles)} Low`} />
            <TierCount color={TIER_COLOR.Moderate} label={`${Math.round(s.moderate_miles)} Mod`} />
            <TierCount color={TIER_COLOR.High}     label={`${Math.round(s.high_miles)} High`} />
            <TierCount color={TIER_COLOR.Severe}   label={`${Math.round(s.severe_miles)} Sev`} />
            <TierCount color={TIER_COLOR.NoTravel} label={`${Math.round(s.no_travel_miles)} NT`} />
            {s.unknown_miles > 0 &&
              <TierCount color={TIER_COLOR.Unknown} label={`${Math.round(s.unknown_miles)} unknown`} />}
          </Stack>

          {s.unknown_miles > 0 && (
            <Typography variant="caption" color="text.secondary">
              {Math.round(s.unknown_miles)} mi past the 48h forecast window —
              treated as unknown.
            </Typography>
          )}

          {recommended && (
            <Typography variant="caption" color="text.secondary"
                        sx={{ fontStyle: "italic", bgcolor: "#F1F5F9", p: 1, borderRadius: 1 }}>
              {reason}
            </Typography>
          )}
        </CardContent>
      </CardActionArea>
    </Card>
  );
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <Box flex={1}>
      <Typography variant="overline" color="text.secondary"
                  sx={{ display: "flex", alignItems: "center", gap: 0.5, fontSize: "0.62rem" }}>
        {icon}{label}
      </Typography>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>{value}</Typography>
    </Box>
  );
}

function TierCount({ color, label }: { color: string; label: string }) {
  return (
    <Stack direction="row" alignItems="center" spacing={0.5}>
      <Box sx={{ width: 8, height: 8, borderRadius: "50%", bgcolor: color }} />
      <Typography variant="caption" color="text.secondary">{label}</Typography>
    </Stack>
  );
}
