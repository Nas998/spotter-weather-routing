import { ThemeProvider, CssBaseline, Box, Typography } from "@mui/material";
import { theme } from "./lib/theme";

export default function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ p: 4 }}>
        <Typography variant="h4" color="primary">Spotter · Weather-Aware Truck Routing</Typography>
      </Box>
    </ThemeProvider>
  );
}
