import { useEffect, useRef, useState, FormEvent } from "react";
import {
  Stack, TextField, Button, Typography, InputAdornment,
  Autocomplete, CircularProgress,
} from "@mui/material";
import SendIcon from "@mui/icons-material/Send";
import { defaultDepartureIso, localToIsoUtc } from "../lib/format";
import { searchPlaces, type PlaceSuggestion } from "../lib/api";

interface SubmitValues {
  origin: string;
  destination: string;
  origin_lat?: number;
  origin_lon?: number;
  destination_lat?: number;
  destination_lon?: number;
  departure_at: string;
  load_lb: number;
}

interface Props {
  onSubmit: (values: SubmitValues) => void;
  loading: boolean;
}

export function TripForm({ onSubmit, loading }: Props) {
  const [originText, setOriginText] = useState("Chicago, IL");
  const [originPick, setOriginPick] = useState<PlaceSuggestion | null>(null);
  const [destText, setDestText] = useState("Denver, CO");
  const [destPick, setDestPick] = useState<PlaceSuggestion | null>(null);
  const [departureLocal, setDepartureLocal] = useState(defaultDepartureIso());
  const [load, setLoad] = useState("42000");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const load_lb = Number(load);
    const origin = originText.trim();
    const destination = destText.trim();
    if (!origin || !destination || !Number.isFinite(load_lb)) return;
    onSubmit({
      origin,
      destination,
      origin_lat: originPick?.lat,
      origin_lon: originPick?.lon,
      destination_lat: destPick?.lat,
      destination_lon: destPick?.lon,
      departure_at: localToIsoUtc(departureLocal),
      load_lb,
    });
  }

  return (
    <Stack component="form" onSubmit={handleSubmit} spacing={2}>
      <PlaceAutocomplete
        label="Origin"
        text={originText}
        onTextChange={setOriginText}
        picked={originPick}
        onPick={setOriginPick}
      />
      <PlaceAutocomplete
        label="Destination"
        text={destText}
        onTextChange={setDestText}
        picked={destPick}
        onPick={setDestPick}
      />
      <TextField
        label="Departure"
        type="datetime-local"
        value={departureLocal}
        onChange={(e) => setDepartureLocal(e.target.value)}
        required
        fullWidth
        InputLabelProps={{ shrink: true }}
        helperText={departureTzHint()}
      />
      <TextField
        label="Load weight"
        type="number"
        value={load}
        onChange={(e) => setLoad(e.target.value)}
        required
        fullWidth
        inputProps={{ min: 0, step: 1000 }}
        InputProps={{ endAdornment: <InputAdornment position="end">lb</InputAdornment> }}
        helperText="30,000 and 40,000 lb thresholds trigger load rules."
      />
      <Button
        type="submit"
        variant="contained"
        size="large"
        disabled={loading}
        endIcon={!loading ? <SendIcon fontSize="small" /> : undefined}
      >
        {loading ? "Planning route…" : "Plan route"}
      </Button>
      <Typography variant="caption" color="text.secondary" sx={{ mt: -1 }}>
        Powered by TomTom (routing + search) + Open-Meteo (weather).
      </Typography>
    </Stack>
  );
}

interface PlaceAutocompleteProps {
  label: string;
  text: string;
  onTextChange: (v: string) => void;
  picked: PlaceSuggestion | null;
  onPick: (v: PlaceSuggestion | null) => void;
}

const MIN_QUERY = 3;
const DEBOUNCE_MS = 300;

function departureTzHint(): string {
  // Spell out the browser's timezone so viewers don't think a UTC-6 ETA
  // next to an 8:03 AM Pakistan departure is a bug.
  try {
    const parts = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" })
      .formatToParts(new Date());
    const zone = parts.find(p => p.type === "timeZoneName")?.value;
    return zone ? `Your local time (${zone})` : "Your local time";
  } catch {
    return "Your local time";
  }
}

function PlaceAutocomplete({ label, text, onTextChange, picked, onPick }: PlaceAutocompleteProps) {
  const [options, setOptions] = useState<PlaceSuggestion[]>([]);
  const [searching, setSearching] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Clean up any in-flight request on unmount so we never set state on a gone component.
  useEffect(() => () => {
    if (abortRef.current) abortRef.current.abort();
    if (debounceRef.current) clearTimeout(debounceRef.current);
  }, []);

  function queueSearch(q: string) {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (abortRef.current) abortRef.current.abort();
    if (q.trim().length < MIN_QUERY) {
      setOptions([]);
      setSearching(false);
      return;
    }
    debounceRef.current = setTimeout(async () => {
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setSearching(true);
      try {
        const results = await searchPlaces(q, ctrl.signal);
        if (!ctrl.signal.aborted) setOptions(results);
      } catch {
        // Network / abort / provider failure — leave previous options, don't surface.
      } finally {
        if (!ctrl.signal.aborted) setSearching(false);
      }
    }, DEBOUNCE_MS);
  }

  return (
    <Autocomplete<PlaceSuggestion, false, false, true>
      freeSolo
      options={options}
      filterOptions={(x) => x}      // backend already filtered
      loading={searching}
      inputValue={text}
      // When the user picked a suggestion we keep the PlaceSuggestion object
      // in the "value"; when they're free-typing it's a bare string.
      value={picked ?? text}
      isOptionEqualToValue={(opt, val) =>
        typeof val !== "string" && opt.label === val.label
      }
      getOptionLabel={(opt) => (typeof opt === "string" ? opt : opt.label)}
      onInputChange={(_e, newInput, reason) => {
        onTextChange(newInput);
        if (reason === "input") {
          // User is editing after a pick → coords are stale, drop them.
          if (picked) onPick(null);
          queueSearch(newInput);
        }
      }}
      onChange={(_e, newVal) => {
        if (newVal && typeof newVal !== "string") {
          onPick(newVal);
          onTextChange(newVal.label);
        } else if (typeof newVal === "string") {
          onPick(null);
          onTextChange(newVal);
        } else {
          onPick(null);
          onTextChange("");
        }
      }}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          required
          fullWidth
          InputProps={{
            ...params.InputProps,
            endAdornment: (
              <>
                {searching && <CircularProgress color="inherit" size={16} />}
                {params.InputProps.endAdornment}
              </>
            ),
          }}
        />
      )}
    />
  );
}
