import { createTheme } from "@mui/material/styles";

// Spotter brand (teal header, red accent dots) — pulled from their PDF
export const theme = createTheme({
  palette: {
    mode: "light",
    primary:   { main: "#0A3D4A", light: "#145A6B", dark: "#062832", contrastText: "#FFFFFF" },
    secondary: { main: "#E94560", light: "#F56D83", dark: "#B02A43", contrastText: "#FFFFFF" },
    success:   { main: "#16A34A" },
    warning:   { main: "#F97316" },
    error:     { main: "#DC2626" },
    background: { default: "#F7F8FA", paper: "#FFFFFF" },
    text:       { primary: "#0F172A", secondary: "#64748B" },
    divider: "#E2E8F0",
  },
  shape: { borderRadius: 10 },
  typography: {
    fontFamily: `-apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, Arial, sans-serif`,
    h6: { fontWeight: 700 },
    button: { textTransform: "none", fontWeight: 600 },
    overline: { letterSpacing: "0.06em", fontWeight: 700, fontSize: "0.68rem" },
  },
  components: {
    MuiButton:    { defaultProps: { disableElevation: true } },
    MuiPaper:     { styleOverrides: { root: { backgroundImage: "none" } } },
    MuiCard:      { styleOverrides: { root: { border: "1px solid #E2E8F0" } } },
    MuiCardActionArea: { styleOverrides: { focusHighlight: { opacity: 0 } } },
    MuiTextField: { defaultProps: { size: "small" } },
  },
});
