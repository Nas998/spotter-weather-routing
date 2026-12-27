RISK_TIER_CHOICES = [
    ("Low", "Low"),
    ("Moderate", "Moderate"),
    ("High", "High"),
    ("Severe", "Severe"),
    ("NoTravel", "NoTravel"),
    ("Unknown", "Unknown"),
]

# Order used for worst-of comparisons. Unknown is intentionally NOT in this
# list — Unknown checkpoints are excluded from worst-of and from the mileage-
# weighted score (they're reported separately so the user sees how much of
# the trip is outside the forecast horizon).
TIER_ORDER = ["Low", "Moderate", "High", "Severe", "NoTravel"]

TIER_SCORE = {
    "Low": 0,
    "Moderate": 1,
    "High": 2,
    "Severe": 3,
    "NoTravel": 4,
}
