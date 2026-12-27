"""
Open-Meteo adapter — free, no API key.

Docs: https://open-meteo.com/en/docs

Hourly fields we read:
  wind_speed_10m     : mph  (because we pass wind_speed_unit=mph)
  rain               : in   (because we pass precipitation_unit=inch) — steady rain
  showers            : in   (ditto) — convective / thunderstorm rain, reported separately
  snowfall           : in   (ditto — snowfall respects precipitation_unit)
  temperature_2m     : °F

IMPORTANT:
  - rain_in_hr = rain + showers. Open-Meteo reports convective/thunderstorm
    rainfall under `showers` separately from steady `rain`; using only `rain`
    under-counts storm conditions.
  - Do NOT use `precipitation` — it adds liquid-equivalent snow on top, which
    would double-count a snowstorm as rain and promote the rain tier wrongly.
  - When precipitation_unit=inch, snowfall is already in inches; don't
    second-convert it from cm.
"""

from datetime import datetime, timezone
import logging

import requests

log = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Forecast horizon the brief asks for. +1 so the slider's top tick (hour 48)
# is actually in the response.
FORECAST_HOURS = 49

# Open-Meteo multi-location per-request ceiling (safe side).
MAX_POINTS_PER_CALL = 100


def _parse_hourly_block(hourly):
    """Turn Open-Meteo's parallel arrays into {iso_hour -> observation}."""
    if not hourly:
        return {}
    times = hourly.get("time", []) or []
    winds = hourly.get("wind_speed_10m", []) or []
    rains = hourly.get("rain", []) or []
    showers = hourly.get("showers", []) or []
    snows = hourly.get("snowfall", []) or []
    temps = hourly.get("temperature_2m", []) or []
    out = {}
    for i, t in enumerate(times):
        iso = t if t.endswith("Z") else t + "Z"
        rain_val = float(rains[i]) if i < len(rains) else 0.0
        showers_val = float(showers[i]) if i < len(showers) else 0.0
        out[iso] = {
            "wind_mph":  float(winds[i]) if i < len(winds) else 0.0,
            # Combine steady rain with convective showers — Open-Meteo splits them.
            "rain_in_hr": rain_val + showers_val,
            # Already in inches thanks to precipitation_unit=inch above
            "snow_in_hr": float(snows[i]) if i < len(snows) else 0.0,
            "temp_f":     float(temps[i]) if i < len(temps) else None,
        }
    return out


def fetch_forecast(lat, lon, timeout=10):
    """Fetch a 48-hour hourly forecast for one point. Returns {iso_hour: obs}.

    Kept for completeness / tests; the orchestrator should use
    fetch_forecasts_batch() instead for speed.
    """
    params = {
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "hourly": "wind_speed_10m,rain,showers,snowfall,temperature_2m",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "temperature_unit": "fahrenheit",
        "timezone": "UTC",
        "forecast_hours": FORECAST_HOURS,
    }
    r = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
    r.raise_for_status()
    return _parse_hourly_block((r.json() or {}).get("hourly"))


def fetch_forecasts_batch(points, timeout=20):
    """Fetch forecasts for many points in one HTTP call.

    `points` is a list of (lat, lon) tuples. Open-Meteo accepts
    comma-separated latitude/longitude and returns either a dict (single
    location) or a list of dicts (multiple locations). We split into chunks
    of MAX_POINTS_PER_CALL and merge the results.

    Returns a list of {iso_hour: obs} dicts, same length and order as `points`.
    """
    results = [None] * len(points)
    for start in range(0, len(points), MAX_POINTS_PER_CALL):
        chunk = points[start:start + MAX_POINTS_PER_CALL]
        lats = ",".join(f"{round(p[0], 4)}" for p in chunk)
        lons = ",".join(f"{round(p[1], 4)}" for p in chunk)
        params = {
            "latitude": lats,
            "longitude": lons,
            "hourly": "wind_speed_10m,rain,showers,snowfall,temperature_2m",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "UTC",
            "forecast_hours": FORECAST_HOURS,
        }
        r = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        r.raise_for_status()
        body = r.json() or {}
        # Open-Meteo returns a list when latitude is comma-separated with
        # >1 value, otherwise a single object.
        blocks = body if isinstance(body, list) else [body]
        for i, b in enumerate(blocks):
            results[start + i] = _parse_hourly_block(b.get("hourly"))
    # Fill any `None` (should not happen but defensive) with empty dict
    return [r or {} for r in results]


def sample_at(forecast_by_hour, when_utc):
    """Return the hourly observation nearest to when_utc.

    Returns None if when_utc is past the forecast horizon so callers can mark
    the checkpoint as Unknown instead of silently showing stale data.
    """
    if not forecast_by_hour:
        return None

    if when_utc.tzinfo is None:
        when_utc = when_utc.replace(tzinfo=timezone.utc)
    floored = when_utc.replace(minute=0, second=0, microsecond=0)

    key = floored.strftime("%Y-%m-%dT%H:%MZ")
    if key in forecast_by_hour:
        return forecast_by_hour[key]

    # If the requested hour is before the forecast window (shouldn't happen —
    # routes depart "now or later" — but guard anyway) use the first hour.
    sorted_keys = sorted(forecast_by_hour.keys())
    if not sorted_keys:
        return None
    if key < sorted_keys[0]:
        return forecast_by_hour[sorted_keys[0]]
    # Past the forecast horizon: return None so the caller shows Unknown.
    return None
