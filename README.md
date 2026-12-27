# Weather-Aware Truck Routing

**Live demo:** <https://spotter-nas.duckdns.org>

Full-stack assessment for **Spotter** — React + Django. Given an origin,
destination, departure time, and load weight, the app generates three truck
routes, samples weather at checkpoints along each one, classifies risk per
the spec, and recommends the safest route.

- **Backend**: Django 5 + DRF. Three apps (`routing`, `weather`, `recommend`).
- **Frontend**: Vite + React + TypeScript + MUI (Material UI) + Leaflet.
- **Routing provider**: [TomTom](https://developer.tomtom.com/) (truck profile with vehicle weight, up to 3 alternatives per call).
- **Weather provider**: [Open-Meteo](https://open-meteo.com/) (no API key).

---

## Quick start

```bash
# 1. Get a free TomTom developer key: https://developer.tomtom.com/user/me/apps
cp backend/.env.example backend/.env
# then edit backend/.env and paste TOMTOM_API_KEY=...

# 2. Run the stack
docker compose up --build
```

Open <http://localhost:5173>. API is at <http://localhost:8000/api/>, Swagger at
<http://localhost:8000/api/docs/swagger/>.

### Local dev (no Docker)

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export TOMTOM_API_KEY=your-key
python manage.py migrate
python manage.py runserver

# Frontend (in another shell)
cd frontend
npm install
npm run dev
# open http://localhost:5173 — vite proxies /api to :8000
```

---

## How it works

### How is the truck's arrival time at each checkpoint computed?

TomTom returns a `travelTimeInSeconds` for the whole route that already folds
in their traffic + road-speed model. For each checkpoint we apportion that
total by the checkpoint's fraction of total distance:

```
eta = departure + total_duration * (cumulative_mi_at_checkpoint / total_mi)
```

Cumulative distance is a haversine integral along the polyline vertices, so
checkpoints land at real positions on the road rather than "straight-line
distance from origin." The ETA is linear in distance within the trip — a
simplification against per-segment traffic — TomTom can also return
per-point travel times, which would be more accurate. See
[`routing/utils/services.py`](backend/routing/utils/services.py) —
`point_at_mile` and `eta_at_mile`.

### How do the load rules change the risk level?

Base tier at a checkpoint is `worst_of(wind, rain, snow)` using the brackets
below. Then the load rules can **only raise** the tier, never lower it (we
take `worst_of(base_tier, promoted_tier)`):

- `wind ≥ 55 mph` → **No Travel** for any load (and the wind bracket itself
  already returns No Travel at ≥55, so this always holds)
- `wind 45–54 mph + load > 30,000 lb` → **No Travel**
- `wind 35–44 mph + load > 40,000 lb` → **Severe** (floor; a base tier
  already worse than Severe is kept as-is)

Boundaries are strictly greater-than, so a 30,000 lb payload at 50 mph stays
at its base tier, while 30,001 lb promotes to No Travel.
[`weather/utils/functions.py`](backend/weather/utils/functions.py).

**Risk thresholds** (verbatim from the brief):

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind      | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 mph |
| Rain      | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow      | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

Checkpoints whose ETA falls past the 48-hour forecast horizon get an
**Unknown** tier — they count toward `unknown_miles` and are excluded from
the weighted average. Known limitation: a route with more unknown miles can
still rank higher, so the app says how many miles had a forecast.

### How does it choose between routes, and what breaks a tie?

Routes are sorted lexicographically on six keys, in this order:

1. `no_go` routes sink to the bottom
2. Fewest **No-Travel miles** (tiebreaker among `no_go` routes — stops a
   route with 300 NoTravel miles from being called "least bad" over one with 10)
3. Fewest **Severe miles**
4. Fewest **High miles**
5. Lowest **mileage-weighted average** risk score (not the unweighted mean —
   a 10-mile High patch on a 1000-mile route shouldn't dominate the score)
6. Shortest **duration**

All three routes use the same sampling interval — picked from the
*longest* route — so the miles-in-tier counts are apples-to-apples.

The reason text compares the winner only to the **runner-up** (sorted
index 1), naming the first rule where they differ. This avoids
misreporting on cases like `A=0 High, B=0 High, C=25 High` — the A-vs-B
tiebreaker is avg risk, not High miles, even though A beats C at High.
[`recommend/utils/functions.py`](backend/recommend/utils/functions.py).

### Why one weather call for many points, and why doesn't the slider hit the API?

**Batched fetch.** Open-Meteo accepts comma-separated `latitude` /
`longitude` lists and returns parallel hourly forecasts for every point in
one HTTP call. Across 3 routes × ~22 checkpoints = ~66 points, that's one
request instead of 66. Chicago → Denver dropped from **57 s to ~6 s** cold.
Repeat trips skip the weather call thanks to a Django LocMem cache (15-min TTL)
keyed `wx:<lat_3dp>:<lon_3dp>` — 3 decimal places (≈110 m) is finer than
Open-Meteo's own grid, so cached lookups rarely drift into a neighbour cell.
[`weather/utils/services.py`](backend/weather/utils/services.py) —
`fetch_forecasts_batch`.

**Slider has zero round-trips.** The `/recommend/` response pre-computes,
for every segment between consecutive checkpoints, a
`intensities_by_hour: [i_0, i_1, ..., i_48]` array — the worse of the two
endpoints' tier scores at each hour. The slider just indexes into that
array and recolours the map. No debounce, no network — scrubbing through
all 49 hours is pure DOM work. The segment polylines are the actual road
slice between checkpoints, so the hazard band follows the road instead of
cutting corners. [`recommend/views.py`](backend/recommend/views.py) —
`_corridor_segments`.

---

## Project structure

```
spotter-weather-routing/
├── backend/
│   ├── weather_routing/     # project (settings, urls, wsgi, asgi)
│   ├── routing/             # TomTom wrapper: geocode, typeahead search, 3-route
│   │   ├── views.py         #   generator, mile interpolation
│   │   └── utils/{services.py, constants.py}
│   ├── weather/             # Open-Meteo wrapper + risk engine
│   │   ├── utils/{choices.py, constants.py, services.py, functions.py}
│   │   └── tests/           # test_classify.py, test_services.py
│   ├── recommend/           # orchestrator + ranking + corridor segments
│   │   ├── utils/functions.py
│   │   └── tests/           # test_ranking.py, test_serializer.py
│   ├── manage.py  requirements.txt
│   └── Dockerfile  start.sh  .env.example
├── frontend/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/      # TripForm (MUI Autocomplete), RouteMap,
│   │   │                    #   RouteCard, ForecastSlider,
│   │   │                    #   RouteHazardLayer, Legend
│   │   └── lib/             # api, types, format, colors, theme
│   ├── Dockerfile  nginx.conf  vite.config.ts
├── docker-compose.yml
└── README.md
```

---

## API

### `POST /api/recommend/`

```jsonc
// request
{
  "origin": "Chicago, IL",
  "destination": "Denver, CO",
  // Optional — if present (from autocomplete pick), backend skips geocoding
  // and uses the exact coordinates. Resolves the "Springfield IL vs MO" case.
  "origin_lat": 41.883229, "origin_lon": -87.632398,
  "destination_lat": 39.738453, "destination_lon": -104.984853,
  "departure_at": "2027-01-15T08:00:00Z",   // rejected if in the past
  "load_lb": 42000,
  "sample_mode": "auto"        // or "10" | "25" | "50"
}
```

```jsonc
// response (abbreviated)
{
  "requested": { "origin": {...}, "destination": {...},
                 "sample_interval_mi": 50, ... },
  "routes": [
    {
      "id": "R2",
      "label": "Route B",
      "distance_mi": 1004.3,
      "duration_hr": 14.6,
      "polyline": [[41.88, -87.63], ...],
      "sample_interval_mi": 50,
      "checkpoints": [
        { "idx": 0, "lat": 41.88, "lon": -87.63,
          "mile_marker": 0,
          "eta_utc": "2027-01-15T08:00:00Z",
          "eta_local": "Jan 15, 2:00 AM UTC-6",     // route-local display
          "weather": { "wind_mph": 12, "rain_in_hr": 0,
                       "snow_in_hr": 0, "temp_f": 28 },
          "risk": "Low" }
      ],
      "summary": {
        "low_miles": 776, "moderate_miles": 180, "high_miles": 48,
        "severe_miles": 0, "no_travel_miles": 0,
        "unknown_miles": 0,                 // past the 48h forecast horizon
        "avg_risk_score": 0.27,             // mileage-weighted
        "no_go": false
      },
      // One entry per consecutive checkpoint pair. The polyline is a real
      // slice of the route (not a straight line between checkpoints), and
      // is elided entirely when the segment is Low across all 49 hours —
      // keeps the payload off the floor on clear-weather trips.
      "corridor_segments": [
        { "polyline": [[41.88, -87.63], ...],
          "intensities_by_hour": [0.25, 0.25, 0.5, ... ] }  // length 49, -1 = unknown
      ]
    }
  ],
  "recommended_id": "R2",
  "ranking_reason": "Fewest Severe miles.",
  "forecast_window_hr": 48
}
```

### `GET /api/places/?q=<query>`

Typeahead place search, US-only, up to 5 results. Returns `{results: [{label, lat, lon}, ...]}`. Proxied through the backend so the TomTom key never reaches the browser. Empty results on provider error — the Autocomplete input stays usable in freeSolo mode.

---

## Tests

```bash
cd backend
python manage.py test
# Ran 60 tests in 0.005s — OK
```

Tests cover:

- Every bracket boundary for wind / rain / snow (`24.99` vs `25`, `0.0999` vs `0.10`; `1.00` rain / `3.0` snow are Severe, strictly-above is No Travel)
- Load rules at exact crossovers — 34/35, 44/45, 54/55 mph; 30,000/30,001 and 40,000/40,001 lb; plus the "heavy load in the lower wind band stays Severe, doesn't leak to No Travel" case
- `worst_of` combination; the "load rule can't downgrade" invariant
- Checkpoint risk with missing / `None` weather fields
- Sample-interval picker (10 / 25 / 50)
- Snowfall unit regression (Open-Meteo returns inches when `precipitation_unit=inch`, not cm); `rain + showers` combined (convective rain reported separately); `rain` vs `precipitation` (to avoid double-counting melted snow); past-horizon returns `None`
- `summarize` with mileage-weighted avg; Unknown tier excluded from the average
- `rank` — all tie-break rules in lex order, including the new `no_travel_miles` tiebreaker among no-go routes and the "Avoids No-Travel conditions" reason when only the runner-up has NoTravel miles; "compare winner to runner-up, not to every other route" case; no-forecast explanation path
- Serializer rejects past departures with a friendly 400

The risk engine has **zero network dependencies** — correctness is proven without any API calls.

---

## License

MIT.
