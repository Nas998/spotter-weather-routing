"""
Pure risk-classification functions. No I/O. Every input is a number (or dict of
numbers); every output is a tier label from TIER_ORDER.
"""

from weather.utils.choices import TIER_ORDER, TIER_SCORE
from weather.utils.constants import (
    WIND_MPH_BRACKETS,
    RAIN_IN_HR_BRACKETS,
    SNOW_IN_HR_BRACKETS,
    NO_TRAVEL_WIND_MIN,
    HEAVY_WIND_MIN,
    HEAVY_LOAD_LB,
    SEVERE_WIND_MIN,
    VERY_HEAVY_LOAD_LB,
    SAMPLE_INTERVAL_SHORT_MI,
    SAMPLE_INTERVAL_MED_MI,
    SAMPLE_INTERVAL_LONG_MI,
    SHORT_ROUTE_MI,
    LONG_ROUTE_MI,
)


def _classify(value, brackets):
    """Walk the bracket list; return the first tier whose range contains value.

    Brackets are [lo, hi). The final bracket's hi is None (open-ended), so any
    value >= its lo falls into it. Negative or NaN values fall into the Low
    bracket (lo=0) via the >= 0 check — they shouldn't happen in practice but
    we don't want the engine to crash on dirty provider data.
    """
    if value is None or value != value:   # None or NaN
        value = 0.0
    for tier, lo, hi in brackets:
        if hi is None:
            if value >= lo:
                return tier
        elif lo <= value < hi:
            return tier
    return brackets[0][0]    # unreachable; defensive


def classify_wind(mph):
    return _classify(mph, WIND_MPH_BRACKETS)


def classify_rain(in_per_hr):
    return _classify(in_per_hr, RAIN_IN_HR_BRACKETS)


def classify_snow(in_per_hr):
    return _classify(in_per_hr, SNOW_IN_HR_BRACKETS)


def worst_of(*tiers):
    """Return the highest-severity tier in the list."""
    return max(tiers, key=lambda t: TIER_ORDER.index(t))


def apply_load_rules(wind_mph, base_tier, load_lb):
    """Promote the tier when wind + load combination triggers a load rule.

    Per the brief:
      - >= 55 mph        -> No Travel (any load)
      - 45-54 mph + >30k -> No Travel
      - 35-44 mph + >40k -> Severe (floor)

    The 55 mph rule is already enforced by the wind bracket (NoTravel), so this
    function only has to handle the two conditional rules.
    """
    if wind_mph is None:
        return base_tier

    if wind_mph >= NO_TRAVEL_WIND_MIN:
        return "NoTravel"

    if HEAVY_WIND_MIN <= wind_mph < NO_TRAVEL_WIND_MIN and load_lb > HEAVY_LOAD_LB:
        return "NoTravel"

    if SEVERE_WIND_MIN <= wind_mph < HEAVY_WIND_MIN and load_lb > VERY_HEAVY_LOAD_LB:
        return worst_of(base_tier, "Severe")

    return base_tier


def checkpoint_risk(weather, load_lb):
    """Compute the final tier for one checkpoint.

    weather: dict with keys wind_mph, rain_in_hr, snow_in_hr (missing -> 0)
    load_lb: numeric
    """
    wind = weather.get("wind_mph", 0) or 0
    rain = weather.get("rain_in_hr", 0) or 0
    snow = weather.get("snow_in_hr", 0) or 0

    base = worst_of(
        classify_wind(wind),
        classify_rain(rain),
        classify_snow(snow),
    )
    return apply_load_rules(wind, base, load_lb)


def pick_sample_interval_mi(total_distance_mi):
    """Choose a sampling interval per the brief's 10/25/50-mile rule."""
    if total_distance_mi < SHORT_ROUTE_MI:
        return SAMPLE_INTERVAL_SHORT_MI
    if total_distance_mi <= LONG_ROUTE_MI:
        return SAMPLE_INTERVAL_MED_MI
    return SAMPLE_INTERVAL_LONG_MI


def tier_score(tier):
    return TIER_SCORE[tier]
