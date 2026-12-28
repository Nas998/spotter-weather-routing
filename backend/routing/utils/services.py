"""
TomTom adapter.

Why TomTom over OpenRouteService:
  - Native truck profile with `travelMode=truck` + vehicle weight/dimensions
  - Alternative routes in one call (`maxAlternatives`)
  - Generous free tier (2.5k requests/day)

Docs:
  https://developer.tomtom.com/routing-api/documentation/routing/calculate-route
  https://developer.tomtom.com/geocoding-api/documentation/geocode

We ask for `routeRepresentation=polyline` (default) which returns legs[].points
as `[{"latitude":..., "longitude":...}, ...]`. We flatten that to [[lat,lon],...]
and integrate haversine distances for mile-marker interpolation, same way we
drive ETAs off `summary.travelTimeInSeconds`.
"""

from datetime import timedelta

import requests
from django.conf import settings

from routing.utils.constants import (
    TOMTOM_BASE,
    TOMTOM_ROUTING_PATH,
    TOMTOM_GEOCODE_PATH,
    TOMTOM_SEARCH_PATH,
    TOMTOM_MAX_ALTERNATIVES,
    ROUTE_LABELS,
    TOMTOM_TIMEOUT_S,
    LB_TO_KG,
    M_TO_MI,
)


class TomTomConfigError(RuntimeError):
    """Raised when the TomTom API key isn't configured."""


class TomTomError(RuntimeError):
    """Raised on TomTom HTTP failure (geocode, search, or routing)."""


def _key():
    k = getattr(settings, "TOMTOM_API_KEY", "") or ""
    if not k:
        raise TomTomConfigError(
            "TOMTOM_API_KEY not set. Get a free one at developer.tomtom.com "
            "and add it to backend/.env"
        )
    return k


def geocode(place, timeout=TOMTOM_TIMEOUT_S):
    """Place name -> {"lat", "lon", "label"}. Returns the first result."""
    # TomTom geocode wants the query URL-encoded in the path, requests handles that.
    url = f"{TOMTOM_BASE}{TOMTOM_GEOCODE_PATH}/{place}.json"
    # countrySet pins results to the US so free-text "Cheyenne, WY" can't
    # resolve to e.g. "Cheyenne Way, Ottawa". Autocomplete uses the same filter.
    r = requests.get(url, params={"key": _key(), "limit": 1, "countrySet": "US"},
                     timeout=timeout)
    if r.status_code != 200:
        raise TomTomError(f"geocode {place!r} failed: {r.status_code} {r.text[:200]}")
    body = r.json()
    results = body.get("results", []) or []
    if not results:
        raise TomTomError(f"no geocode match for {place!r}")
    pos = results[0].get("position") or {}
    addr = results[0].get("address") or {}
    if "lat" not in pos or "lon" not in pos:
        raise TomTomError(f"geocode result for {place!r} missing position")
    return {
        "lat": float(pos["lat"]),
        "lon": float(pos["lon"]),
        "label": addr.get("freeformAddress", place),
    }


def search_places(query, limit=5, timeout=TOMTOM_TIMEOUT_S):
    """Typeahead search, US-only. Returns list of {label, lat, lon} dicts.

    Proxied through the backend so the TomTom key never leaves the server.
    """
    url = f"{TOMTOM_BASE}{TOMTOM_SEARCH_PATH}/{query}.json"
    r = requests.get(url, params={
        "key": _key(),
        "typeahead": "true",
        "countrySet": "US",
        "limit": limit,
    }, timeout=timeout)
    if r.status_code != 200:
        raise TomTomError(f"search {query!r} failed: {r.status_code}")
    body = r.json()
    out = []
    for item in body.get("results", []) or []:
        pos = item.get("position") or {}
        addr = item.get("address") or {}
        if "lat" not in pos or "lon" not in pos:
            continue
        label = addr.get("freeformAddress")
        if not label:
            continue
        out.append({"label": label,
                    "lat": float(pos["lat"]),
                    "lon": float(pos["lon"])})
    return out


def request_routes(origin, destination, load_lb=0, timeout=TOMTOM_TIMEOUT_S):
    """Request up to TOMTOM_MAX_ALTERNATIVES + 1 truck routes.

    `origin`, `destination`: {"lat":, "lon":} dicts.
    `load_lb`: passed as vehicleWeight (kg) so TomTom can route around
    weight-restricted roads.

    Returns a list of normalized route dicts with id, label, polyline,
    cumulative_mi, distance_mi, duration_s, duration_hr — exact shape the
    orchestrator and frontend already consume.
    """
    locations = f"{origin['lat']},{origin['lon']}:{destination['lat']},{destination['lon']}"
    url = f"{TOMTOM_BASE}{TOMTOM_ROUTING_PATH}/{locations}/json"

    params = {
        "key": _key(),
        "maxAlternatives": TOMTOM_MAX_ALTERNATIVES,
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "routeType": "fastest",
        # Omit `instructionsType` — TomTom returns no turn-by-turn by default,
        # which is what we want; passing it with any value forces inclusion.
    }
    if load_lb and load_lb > 0:
        # TomTom expects kg as an integer
        params["vehicleWeight"] = int(round(load_lb * LB_TO_KG))

    r = requests.get(url, params=params, timeout=timeout)
    if r.status_code != 200:
        raise TomTomError(f"TomTom routing failed: {r.status_code} {r.text[:300]}")

    body = r.json()
    raw_routes = body.get("routes", []) or []
    if not raw_routes:
        raise TomTomError("TomTom returned no routes")

    out = []
    for i, route in enumerate(raw_routes[: TOMTOM_MAX_ALTERNATIVES + 1]):
        summary = route.get("summary", {}) or {}
        legs = route.get("legs", []) or []

        # Flatten all leg points into one polyline. Two-point A->B request
        # usually yields a single leg, but we don't hard-assume that.
        latlon = []
        for leg in legs:
            for p in leg.get("points", []) or []:
                latlon.append([float(p["latitude"]), float(p["longitude"])])
        if not latlon:
            continue

        cumulative_mi = _cumulative_miles(latlon)
        # Prefer TomTom's reported distance when available, but trust the
        # polyline integral if it is longer (TomTom occasionally under-reports
        # by <1% vs the geometry we actually draw).
        length_m = float(summary.get("lengthInMeters", 0.0))
        distance_mi = max(length_m * M_TO_MI, cumulative_mi[-1])
        duration_s = float(summary.get("travelTimeInSeconds", 0.0))

        out.append({
            "id": f"R{i + 1}",
            "label": ROUTE_LABELS[i] if i < len(ROUTE_LABELS) else f"Route {i+1}",
            "polyline": latlon,
            "cumulative_mi": cumulative_mi,
            "distance_mi": round(distance_mi, 2),
            "duration_s": duration_s,
            "duration_hr": round(duration_s / 3600.0, 2),
        })

    if not out:
        raise TomTomError("TomTom routes had no polyline points")
    return out


def _cumulative_miles(latlon):
    """Haversine integral along a polyline. Cumulative miles per vertex,
    starting at 0.0.
    """
    import math
    R_MI = 3958.7613
    out = [0.0]
    for i in range(1, len(latlon)):
        a_lat, a_lon = latlon[i - 1]
        b_lat, b_lon = latlon[i]
        phi1 = math.radians(a_lat); phi2 = math.radians(b_lat)
        dphi = math.radians(b_lat - a_lat)
        dlam = math.radians(b_lon - a_lon)
        h = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
        d_mi = 2 * R_MI * math.asin(math.sqrt(h))
        out.append(out[-1] + d_mi)
    return out


def point_at_mile(route, target_mi):
    """Return (lat, lon, actual_mi) at target_mi along the route polyline."""
    poly = route["polyline"]
    cum = route["cumulative_mi"]
    if not poly:
        return (0.0, 0.0, 0.0)
    if target_mi <= 0:
        return (poly[0][0], poly[0][1], 0.0)
    if target_mi >= cum[-1]:
        return (poly[-1][0], poly[-1][1], cum[-1])

    for i in range(1, len(cum)):
        if cum[i] >= target_mi:
            seg = cum[i] - cum[i - 1]
            if seg <= 0:
                return (poly[i][0], poly[i][1], cum[i])
            t = (target_mi - cum[i - 1]) / seg
            lat = poly[i - 1][0] + t * (poly[i][0] - poly[i - 1][0])
            lon = poly[i - 1][1] + t * (poly[i][1] - poly[i - 1][1])
            return (lat, lon, target_mi)
    return (poly[-1][0], poly[-1][1], cum[-1])


def eta_at_mile(route, target_mi, departure_utc):
    """Return the datetime at which the truck reaches target_mi.

    We scale cumulative duration by fraction of distance. TomTom's
    travelTimeInSeconds reflects their traffic + road-speed model, so the
    scaled ETA is as good as what their map UI would show.
    """
    total_mi = route["cumulative_mi"][-1] if route["cumulative_mi"] else route["distance_mi"]
    if total_mi <= 0:
        return departure_utc
    frac = max(0.0, min(1.0, target_mi / total_mi))
    return departure_utc + timedelta(seconds=route["duration_s"] * frac)
