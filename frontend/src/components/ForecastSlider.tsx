import { useEffect, useState } from "react";
import { Stack, Typography, Slider, Box, useMediaQuery, useTheme } from "@mui/material";

interface Props {
  value: number;
  max: number;
  onChange: (v: number) => void;
}

export function ForecastSlider({ value, max, onChange }: Props) {
  const [local, setLocal] = useState(value);
  const theme = useTheme();
  const narrow = useMediaQuery(theme.breakpoints.down("sm"));

  useEffect(() => {
    // Keep local state in sync with upstream resets (e.g. new trip planned)
    setLocal(value);
  }, [value]);

  // The heatmap is driven entirely from pre-computed intensities in the
  // frontend now, so there's no debounce cost — call parent synchronously.
  function handleChange(v: number) {
    setLocal(v);
    onChange(v);
  }

  const when = new Date(Date.now() + local * 3600 * 1000).toLocaleString(undefined, {
    weekday: "short", hour: "numeric", minute: "2-digit",
  });

  const marks = narrow
    ? [{ value: 0, label: "now" }, { value: Math.round(max / 2), label: `+${Math.round(max/2)}h` }, { value: max, label: `+${max}h` }]
    : [
        { value: 0, label: "now" },
        { value: 12, label: "+12h" },
        { value: 24, label: "+24h" },
        { value: 36, label: "+36h" },
        { value: max, label: `+${max}h` },
      ];

  return (
    <Stack spacing={0.5}>
      <Stack direction="row" alignItems="baseline" justifyContent="space-between">
        <Typography variant="subtitle2">Forecast time</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ fontVariantNumeric: "tabular-nums" }}>
          +{local}h · {when}
        </Typography>
      </Stack>
      <Box sx={{ px: 0.5 }}>
        <Slider
          value={local}
          min={0}
          max={max}
          step={1}
          marks={marks}
          valueLabelDisplay="auto"
          valueLabelFormat={(v) => `+${v}h`}
          onChange={(_, v) => handleChange(v as number)}
          aria-label="Forecast hour offset"
        />
      </Box>
      <Typography variant="caption" color="text.secondary">
        Map shows weather at this hour; checkpoints show weather when the truck arrives.
      </Typography>
    </Stack>
  );
}
