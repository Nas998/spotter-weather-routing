import { Paper, Stack, Typography, Box } from "@mui/material";
import { TIER_COLOR, TIER_LABEL } from "../lib/colors";
import type { RiskTier } from "../lib/types";

const TIERS: RiskTier[] = ["Low", "Moderate", "High", "Severe", "NoTravel"];

export function Legend() {
  return (
    <Paper variant="outlined" sx={{ p: 1.5 }}>
      <Typography variant="overline" color="text.secondary" display="block" sx={{ mb: 0.5 }}>
        Risk tier
      </Typography>
      <Stack spacing={0.5}>
        {TIERS.map(t => (
          <Stack key={t} direction="row" alignItems="center" spacing={1}>
            <Box sx={{ width: 10, height: 10, borderRadius: "50%", bgcolor: TIER_COLOR[t] }} />
            <Typography variant="body2">{TIER_LABEL[t]}</Typography>
          </Stack>
        ))}
      </Stack>
    </Paper>
  );
}
