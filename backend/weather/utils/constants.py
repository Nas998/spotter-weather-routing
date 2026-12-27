"""
Risk thresholds and load rules, transcribed verbatim from the Spotter brief.

Each bracket is [lower_inclusive, upper_exclusive). The NoTravel bracket has no
upper bound. These brackets cover [0, inf) with no gaps.
"""

WIND_MPH_BRACKETS = [
    ("Low",       0,  25),
    ("Moderate", 25,  35),
    ("High",     35,  45),
    ("Severe",   45,  55),
    ("NoTravel", 55, None),
]

RAIN_IN_HR_BRACKETS = [
    ("Low",      0.00, 0.10),
    ("Moderate", 0.10, 0.25),
    ("High",     0.25, 0.50),
    ("Severe",   0.50, 1.00),
    ("NoTravel", 1.00, None),
]

SNOW_IN_HR_BRACKETS = [
    ("Low",      0.0, 0.5),
    ("Moderate", 0.5, 1.0),
    ("High",     1.0, 2.0),
    ("Severe",   2.0, 3.0),
    ("NoTravel", 3.0, None),
]

# Load rules (truck weight in pounds)
NO_TRAVEL_WIND_MIN = 55          # any load above this wind → No Travel
HEAVY_WIND_MIN = 45              # 45-54 mph + heavy load → No Travel
HEAVY_LOAD_LB = 30_000
SEVERE_WIND_MIN = 35             # 35-44 mph + very heavy load → Severe
VERY_HEAVY_LOAD_LB = 40_000

# Checkpoint sampling intervals (miles) by total route distance
SAMPLE_INTERVAL_SHORT_MI = 10    # routes under SHORT_ROUTE_MI
SAMPLE_INTERVAL_MED_MI = 25      # between SHORT_ROUTE_MI and LONG_ROUTE_MI
SAMPLE_INTERVAL_LONG_MI = 50     # above LONG_ROUTE_MI
SHORT_ROUTE_MI = 150
LONG_ROUTE_MI = 600

# Forecast horizon the brief asks for
FORECAST_HORIZON_HR = 48
