"""
Risk thresholds and load rules.

Each bracket is (tier, upper_bound, inclusive). A value matches the first
bracket whose upper bound is greater than it (or equal to, when inclusive).
The final NoTravel bracket has upper=None and catches anything higher.

Wind's NoTravel starts AT 55 (Severe is <55 strict), so 55 mph is NoTravel.
Rain's NoTravel starts ABOVE 1.00 (Severe is <=1.00 inclusive), so 1.00 in/hr
is still Severe. Snow is the same shape: Severe includes 3.0, NoTravel starts
strictly above.
"""

WIND_MPH_BRACKETS = [
    ("Low",      25,   False),
    ("Moderate", 35,   False),
    ("High",     45,   False),
    ("Severe",   55,   False),
    ("NoTravel", None, None),
]

RAIN_IN_HR_BRACKETS = [
    ("Low",      0.10, False),
    ("Moderate", 0.25, False),
    ("High",     0.50, False),
    ("Severe",   1.00, True),
    ("NoTravel", None, None),
]

SNOW_IN_HR_BRACKETS = [
    ("Low",      0.5,  False),
    ("Moderate", 1.0,  False),
    ("High",     2.0,  False),
    ("Severe",   3.0,  True),
    ("NoTravel", None, None),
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
