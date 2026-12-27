"""
POST /api/recommend/

Orchestrator:
  1. Geocode origin + destination (TomTom). Validate they're not the same place.
  2. Request 3 truck alternatives from TomTom with the user's load weight.
  3. Pick ONE sample interval for all three routes (based on the longest route)
     so the per-route averages are comparable.
  4. Collect every unique sample point across all three routes, batch into
     one Open-Meteo multi-location call (with cache lookup first).
  5. For each checkpoint, sample weather at the ETA and compute risk. Also
     pre-compute per-hour intensity for the entire 48h slider window so the
     frontend slider has zero network calls.
  6. Summarize + rank.
"""

from datetime import timedelta
import logging

from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.response import Response

from recommend.serializers import RecommendRequestSerializer
from recommend.utils.functions import summarize, rank
from routing.utils.services import (
    geocode,
    request_routes,
    point_at_mile,
    eta_at_mile,
    TomTomConfigError,
    TomTomError,
)
from weather.utils.services import (
    fetch_forecasts_batch,
    sample_at,
    FORECAST_HOURS,
)
from weather.utils.functions import checkpoint_risk, pick_sample_interval_mi, tier_score

log = logging.getLogger(__name__)

CACHE_TTL_S = 15 * 60                  # per-cell weather cache
SAME_PLACE_MIN_MI = 1.0                # reject origin==destination
FORECAST_SLIDER_WINDOW_HR = 48         # UI slider range
WEATHER_FETCH_TIMEOUT_S = 25


class RecommendView(generics.GenericAPIView):
    serializer_class = RecommendRequestSerializer

    def post(self, request, *args, **kwargs):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        payload = s.validated_data

        # 1. Resolve origin + destination. If the UI passed lat/lon from an
        # autocomplete pick, trust them and skip the geocode. Otherwise
        # geocode the string.
        def _resolve(label_key, lat_key, lon_key):
            lat = payload.get(lat_key)
            lon = payload.get(lon_key)
            if lat is not None and lon is not None:
                return {"lat": float(lat), "lon": float(lon),
                        "label": payload[label_key]}
            return geocode(payload[label_key])

        try:
            origin = _resolve("origin", "origin_lat", "origin_lon")
            destination = _resolve("destination", "destination_lat", "destination_lon")
        except TomTomConfigError as e:
            return Response({"error": "config", "detail": str(e)},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except TomTomError:
            return Response(
                {"error": "not_found",
                 "detail": "Couldn't find one of those places. Try a more specific city, state."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if _haversine_mi(origin["lat"], origin["lon"],
                         destination["lat"], destination["lon"]) < SAME_PLACE_MIN_MI:
            return Response(
                {"error": "too_close",
                 "detail": "Origin and destination are the same place."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        departure = payload["departure_at"]
        load_lb = payload["load_lb"]

        # 2. Three truck alternatives
        try:
            routes = request_routes(origin, destination, load_lb=load_lb)
        except TomTomError as e:
            return Response({"error": "routing", "detail": str(e)},
                            status=status.HTTP_502_BAD_GATEWAY)

        # 3. One sample interval for ALL routes (brief rule on the longest one),
        # unless the user pinned an interval explicitly.
        longest_mi = max(r["distance_mi"] for r in routes)
        sample_mode = payload.get("sample_mode", "auto")
        interval = pick_sample_interval_mi(longest_mi) if sample_mode == "auto" \
                   else int(sample_mode)

        # 4. Lay out checkpoints for every route and batch-fetch weather in
        # one Open-Meteo call for the union of unique points.
        #
        # Cell precision is 3dp (~110m) so we hit the right Open-Meteo grid
        # cell. The grid is ~11km; coarser bucketing (e.g. 0.1° / ~11km) can
        # drift us into a neighbouring cell with meaningfully different
        # weather — notable on mountain checkpoints where the gradient is
        # steep.
        route_layouts = []
        unique_cells_order = []        # [(lat3dp, lon3dp), ...]
        unique_cells_set = {}          # (lat3dp, lon3dp) -> index

        def cell_of(lat, lon):
            return (round(lat, 3), round(lon, 3))

        for route in routes:
            total = route["cumulative_mi"][-1] if route["cumulative_mi"] else route["distance_mi"]
            cps = []
            marker = 0.0
            idx = 0
            while marker < total:
                lat, lon, actual = point_at_mile(route, marker)
                eta = eta_at_mile(route, marker, departure)
                cell = cell_of(lat, lon)
                if cell not in unique_cells_set:
                    unique_cells_set[cell] = len(unique_cells_order)
                    unique_cells_order.append(cell)
                cps.append({"idx": idx, "lat": lat, "lon": lon, "mile_marker": actual,
                            "eta": eta, "cell": cell})
                marker += interval
                idx += 1
            # Terminal checkpoint at the destination
            lat, lon, actual = point_at_mile(route, total)
            eta = eta_at_mile(route, total, departure)
            cell = cell_of(lat, lon)
            if cell not in unique_cells_set:
                unique_cells_set[cell] = len(unique_cells_order)
                unique_cells_order.append(cell)
            cps.append({"idx": idx, "lat": lat, "lon": lon, "mile_marker": actual,
                        "eta": eta, "cell": cell})
            route_layouts.append({"route": route, "checkpoints": cps, "total_mi": total})

        # Cache-first fetch. Any cell we've never seen (or whose cache entry
        # expired) goes into the batched call.
        forecast_by_cell = {}
        to_fetch = []
        for cell in unique_cells_order:
            cached = cache.get(_cache_key(cell))
            if cached is not None:
                forecast_by_cell[cell] = cached
            else:
                to_fetch.append(cell)

        if to_fetch:
            try:
                fetched = fetch_forecasts_batch(to_fetch, timeout=WEATHER_FETCH_TIMEOUT_S)
            except Exception as e:
                log.warning("Open-Meteo batch failed (%d points): %s", len(to_fetch), e)
                fetched = [{}] * len(to_fetch)
            for cell, obs in zip(to_fetch, fetched):
                forecast_by_cell[cell] = obs
                if obs:
                    cache.set(_cache_key(cell), obs, CACHE_TTL_S)

        # 5. Build the response-shaped routes
        enriched = []
        for layout in route_layouts:
            cps_out = []
            for cp in layout["checkpoints"]:
                weather = sample_at(forecast_by_cell.get(cp["cell"], {}), cp["eta"])
                if weather is None:
                    tier = "Unknown"
                    weather_out = {"wind_mph": None, "rain_in_hr": None,
                                   "snow_in_hr": None, "temp_f": None}
                else:
                    tier = checkpoint_risk(weather, load_lb)
                    weather_out = {
                        "wind_mph": round(weather.get("wind_mph", 0), 1),
                        "rain_in_hr": round(weather.get("rain_in_hr", 0), 3),
                        "snow_in_hr": round(weather.get("snow_in_hr", 0), 3),
                        "temp_f": weather.get("temp_f"),
                    }
                cps_out.append({
                    "idx": cp["idx"],
                    "lat": round(cp["lat"], 5),
                    "lon": round(cp["lon"], 5),
                    "mile_marker": round(cp["mile_marker"], 1),
                    "eta_utc": cp["eta"].isoformat().replace("+00:00", "Z"),
                    # Pre-formatted route-local display string. We format on
                    # the server so the wire value is the display value —
                    # no client-side offset math that could silently fall
                    # back to the viewer's own timezone.
                    "eta_local": _format_local(cp["eta"], cp["lon"]),
                    "weather": weather_out,
                    "risk": tier,
                })

            summary = summarize(cps_out, total_mi=layout["total_mi"])

            # Corridor segments: one entry per consecutive checkpoint pair,
            # carrying the polyline slice that actually follows the road
            # (so the hazard band doesn't cut corners) plus the per-hour
            # intensity (max of the two endpoints' tier scores).
            corridor_segments = _corridor_segments(
                layout["route"], layout["checkpoints"],
                forecast_by_cell, load_lb,
                hours=FORECAST_SLIDER_WINDOW_HR + 1,
            )

            route = layout["route"]
            enriched.append({
                "id": route["id"],
                "label": route["label"],
                "distance_mi": route["distance_mi"],
                "duration_hr": route["duration_hr"],
                "polyline": route["polyline"],
                "sample_interval_mi": interval,
                "checkpoints": cps_out,
                "summary": summary,
                "corridor_segments": corridor_segments,
            })

        recommended_id, reason, sorted_routes = rank(enriched)

        return Response({
            "requested": {
                "origin": origin,
                "destination": destination,
                "departure_at": departure.isoformat().replace("+00:00", "Z"),
                "load_lb": load_lb,
                "sample_interval_mi": interval,
            },
            "routes": sorted_routes,
            "recommended_id": recommended_id,
            "ranking_reason": reason,
            "forecast_window_hr": FORECAST_SLIDER_WINDOW_HR,
        })


def _cache_key(cell):
    return f"wx:{cell[0]}:{cell[1]}"


def _haversine_mi(lat1, lon1, lat2, lon2):
    import math
    R_MI = 3958.7613
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    h = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return 2 * R_MI * math.asin(math.sqrt(h))


def _format_local(utc_dt, lon):
    """Format a UTC datetime in approximate route-local time, labelled with
    the offset. Longitude-derived offset is within an hour of the real local
    everywhere — missing DST and the half-hour zones is a fair trade for
    "always shows a reasonable driver-local time, without a tz library".
    """
    offset_hours = round(lon / 15)
    local = utc_dt + timedelta(hours=offset_hours)
    sign = "+" if offset_hours >= 0 else "-"
    label = f"UTC{sign}{abs(offset_hours)}"
    # %-d / %-I strip the leading zero on Linux (the deploy target).
    return local.strftime(f"%b %-d, %-I:%M %p {label}")


def _slice_polyline(route, start_mi, end_mi):
    """Polyline slice between start_mi and end_mi. First and last point are
    the interpolated positions at the mile markers themselves; everything
    between is the original polyline vertices that fall strictly in the
    interval. This makes the hazard band follow the actual road.
    """
    poly = route["polyline"]
    cum = route["cumulative_mi"]
    if not poly or end_mi <= start_mi:
        return []
    start_lat, start_lon, _ = point_at_mile(route, start_mi)
    end_lat, end_lon, _ = point_at_mile(route, end_mi)
    out = [[round(start_lat, 5), round(start_lon, 5)]]
    for i, c in enumerate(cum):
        if start_mi < c < end_mi:
            out.append([round(poly[i][0], 5), round(poly[i][1], 5)])
    out.append([round(end_lat, 5), round(end_lon, 5)])
    return out


def _corridor_segments(route, checkpoints, forecast_by_cell, load_lb, hours):
    """For each consecutive checkpoint pair, return:
      {
        "polyline":           [[lat, lon], ...],      # slice following the road
        "intensities_by_hour":[float, ...]            # length == hours
      }

    Intensity is tier_score/4 in [0, 1]; -1 means both endpoints are past the
    forecast horizon. If only one endpoint is past, the known endpoint's
    intensity is used (so partial-horizon segments still colour sensibly).
    """
    from datetime import datetime, timezone
    now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    per_cp_hours = []
    for cp in checkpoints:
        fc = forecast_by_cell.get(cp["cell"], {})
        hrs = []
        for h in range(hours):
            when = now_hour + timedelta(hours=h)
            w = sample_at(fc, when)
            if w is None:
                hrs.append(-1.0)
            else:
                hrs.append(tier_score(checkpoint_risk(w, load_lb)) / 4.0)
        per_cp_hours.append(hrs)

    segments = []
    for i in range(len(checkpoints) - 1):
        a_hrs = per_cp_hours[i]
        b_hrs = per_cp_hours[i + 1]
        combined = []
        for a, b in zip(a_hrs, b_hrs):
            if a < 0 and b < 0:
                combined.append(-1.0)
            elif a < 0:
                combined.append(b)
            elif b < 0:
                combined.append(a)
            else:
                combined.append(max(a, b))
        # Only ship the geometry if this segment actually paints at some
        # hour in the slider range. Clear-everywhere segments don't render,
        # so their 1k+ polyline points would just bloat the payload.
        has_weather = any(v > 0 for v in combined)
        polyline = _slice_polyline(route,
                                   checkpoints[i]["mile_marker"],
                                   checkpoints[i + 1]["mile_marker"]) if has_weather else []
        segments.append({
            "polyline": polyline,
            "intensities_by_hour": combined,
        })
    return segments
